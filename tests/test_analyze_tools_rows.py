"""`Analyze ▸ Tools`' three remaining rows — #329.

All three refused, by one mechanism, at one statement. **All three run now**, and the file
keeps what it was always for: the reading, and the counting argument the three rows make
together. Findings: `docs/wayfinder/analyze-tools-rows.md`.

    Curve Fitting...       ij.plugin.frame.Fitter        runs (#588)
    ROI Manager...         ij.plugin.frame.RoiManager    runs (#537)
    Synchronize Windows    ij.plugin.frame.SyncWindows   runs (#547)

**`REFUSING` is empty as of [#588](https://github.com/aseeber/PyFiji/issues/588)**, which the
queue paragraph below predicted two landings before it happened and said what to do about:
the three `REFUSING` loops become assertions over nothing and the mirror-image `BUILT` half
is what carries the claim. They are kept rather than deleted, because an empty loop beside a
full one is the shape that goes red the moment a fourth row joins this submenu refusing —
and because `test_each_class_door_says_the_sentence_its_row_door_registers`' `BUILT` arm
asserts the *absence* of the two attributes a refusal would reintroduce, which is a claim
only this file makes.

WHAT A FILE OF THREE REFUSALS CAN ASSERT, AND WHAT IT CANNOT
===========================================================
Written when no row here ran, so there is no arithmetic in it to grade and nothing compared
against a precondition; the two rows that landed brought their own oracles
(`tests/test_roi_manager.py`, `tests/test_sync_windows.py`) and this file kept what it was
always for — the *reading*, and the counting argument the three rows make together.
Three of the six committed cells' keys are `wins` and one is `roiman`, and
`command_survey.snapshot` produces neither — so an assertion that *reproduced* a cell would be
apparatus pretending, and every cell test below grades the committed cell's **shape** instead:
the keys it moves, the window name it quotes, and the digest the second launch agreed on.

What can be graded, and is, is everything the reading rests on. Six sections of this file
derive a claim from the pinned 1.54p tree or from a committed asset rather than restating it:
which of ij1's row-backing frame classes hold an `instance` field and where each assigns it;
which entry of the mechanism vocabulary is itself a row's backing class; how many fork sites
each of the three rows has and how that compares with every other row in the file; which
window remembers its position where. Each of those is a sentence the wayfinder document makes,
and a test that only checked `MENU_GAPS` would have left all of them unguarded.

`build/ij1src` is gitignored, so the tree-reading tests **skip** rather than pass when it is
not unpacked — `tests/test_clipboard.py`'s `needs_tree` idiom, and for its reason: a test that
silently stopped comparing is the shape `tools/check_sweep.py`'s `DECLINES` exists for.
"""
from __future__ import annotations

import collections
import io
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import cell_reproducibility as cr                              # noqa: E402
import command_survey as cs                                    # noqa: E402
import macro_fork as mf                                        # noqa: E402

from pyfiji.ij1 import executer, fitter, roi_manager, sync_windows   # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
FRAMES = IJ1 / "plugin" / "frame"

needs_tree = pytest.mark.skipif(not FRAMES.exists(),
                                reason="build/ij1src is not unpacked")

#: The three labels this ticket owns, exactly as `IJ_Props.txt` spells them. None of the three
#: carries a trailing space, which is worth saying only because the ticket before this one
#: turned on one that did (`ij1/line_width_adjuster.py`).
CURVE = "Curve Fitting..."
MANAGER = "ROI Manager..."
SYNC = "Synchronize Windows"
OURS = (CURVE, MANAGER, SYNC)

#: **Empty as of [#588](https://github.com/aseeber/PyFiji/issues/588)**, which built
#: `ij.plugin.frame.Fitter`. The tuple stays declared and the loops over it stay written; see
#: the module docstring for why an empty population beside a full one is the useful shape.
#:
#: What it used to hold, and when each left. `ROI Manager...` **ran** as of
#: [#537](https://github.com/aseeber/PyFiji/issues/537), which built
#: `ij.plugin.frame.RoiManager`'s model and window — the entry it left is `a non-image
#: top-level window`, and the two `Image ▸ Overlay` rows that left with it were on a
#: different entry entirely — and `Synchronize Windows` as of
#: [#547](https://github.com/aseeber/PyFiji/issues/547), which retired no entry at all.
#: `Curve Fitting...` left with #588, which built the 328 lines of `ij.plugin.frame.Fitter`
#: below the `super(title)` its two neighbours had already made.
#:
#: So this file's claim narrowed three times — *three rows, one mechanism* to two to one to
#: **none** — and what survives it is the counting argument it was always making, which the
#: `BUILT` half now carries whole.
#: `tests/test_roi_manager.py`, `tests/test_sync_windows.py` and `tests/test_fitter.py` are
#: the three rows' oracles.
REFUSING = ()

#: The three that run, in the order they landed. #588 is the third and takes this file's
#: refusing population to zero. What the tuple is for has not changed: every loop below that
#: reads it asserts the **mirror image** of a `MENU_GAPS` declaration — a `MENU_ROWS`, a
#: `MENU_COMMAND`, no gap table and no `NOT_TRANSCRIBED_SENTENCE` — and that is a claim a
#: file which merely stopped looking at a built row could not make.
BUILT = (CURVE, MANAGER, SYNC)

#: `label -> (module, class, the .java file's stem)`. The classes are read back off the
#: inventory below rather than trusted from here.
MODULES = {
    CURVE: (fitter, fitter.Fitter, "Fitter"),
    MANAGER: (roi_manager, roi_manager.RoiManager, "RoiManager"),
    SYNC: (sync_windows, sync_windows.SyncWindows, "SyncWindows"),
}

#: The one mechanism all three name. Spelled as a prefix rather than as the whole sentence,
#: because the sentences differ below the mechanism and it is the mechanism that is pinned.
MECHANISM = "a non-image top-level window"

EFFECTS = {r["label"]: r for r in cs.effects()}
FORKS = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}
AGAIN = {r["label"]: r for r in cs.read_tsv("cell-reproducibility.tsv")}
INVENTORY = [r for r in cs.read_tsv("command-inventory.tsv")]

#: The one row of the three whose cell moves a second key, and the key.
SECOND_KEY = "roiman"

#: `sha256("OK" + NUL + "-")[:16]` — the null digest #316 found 61 rows of
#: `cell-reproducibility.tsv` carrying. Derived here rather than typed, so it cannot drift
#: from `cell_reproducibility.digest`.
NULL_DIGEST = cr.digest("OK" + "\x00" + "-")


def java(stem):
    """One `ij/plugin/frame/<stem>.java` as lines, 1-based when indexed through `at`."""
    return (FRAMES / (stem + ".java")).read_text(encoding="utf-8",
                                                 errors="replace").splitlines()


def frame_classes():
    """Every `ij.plugin.frame.*` class that backs a menu row, from the committed inventory.

    Derived, not listed: a fourteenth arriving is a number that moves rather than a silent
    omission, which is `macro_fork.no_entry_classes`' rule one package over.
    """
    return sorted({r["klass"] for r in INVENTORY
                   if r["klass"].startswith("ij.plugin.frame.")})


#: A `static instance` field declaration, in any of the four shapes the tree writes it:
#: `private static Frame instance;`, `private static SyncWindows instance;`, and the two
#: without a modifier. Anchored at the line start so a *use* of the name cannot match.
INSTANCE_FIELD = re.compile(
    r"^\s*(?:private|protected|public)?\s*static\s+[\w.<>\[\]]+\s+instance\s*(?:=|;)")
INSTANCE_ASSIGN = re.compile(r"^\s*instance\s*=\s*this\s*;")
SUPER_CALL = re.compile(r"^\s*super\s*\(")


def first(lines, pattern):
    """The 1-based line number of the first match, or `None`."""
    for number, line in enumerate(lines, start=1):
        if pattern.match(line):
            return number
    return None


# ===========================================================================
# 1. Three rows, three declarations, one mechanism
# ===========================================================================

def test_all_three_rows_refuse_by_the_one_mechanism_and_none_registers_a_command():
    """Read back off the walk rather than off the modules, so this asserts what a click finds.

    `MENU_GAPS` and no `MENU_ROWS` is what `executer._register_module` reads as *a module
    which registers a refusal and no command*, and `COMMANDS[label][0] is NeedsMechanism` is
    the other end of it.

    **One of the three, since [#547](https://github.com/aseeber/PyFiji/issues/547)** and two
    of them since #537, and the ones that run are asserted here in the mirror-image shape
    rather than dropped: each has `MENU_ROWS`, a `MENU_COMMAND` and **no `MENU_GAPS` at
    all**, which is what `_register_module` reads as a module with no gaps. A test that
    merely stopped looking at them would pass on a module that had declared both — and
    `_claim` would refuse the import, so the thing this half really guards is a module that
    declared the row twice in two spellings.
    """
    for label in REFUSING:
        module, _, _ = MODULES[label]
        assert label in module.MENU_GAPS, label
        assert not hasattr(module, "MENU_ROWS"), label
        assert not hasattr(module, "MENU_COMMAND"), label
        assert executer.MECHANISM_GAPS[label] == module.NOT_TRANSCRIBED_SENTENCE, label
        assert executer.MECHANISM_GAPS[label].startswith(MECHANISM), label
        assert executer.COMMANDS[label][0] is executer.NeedsMechanism, label

    for label in BUILT:
        module, klass, _ = MODULES[label]
        assert module.MENU_ROWS == {label: ""}, label
        assert module.MENU_COMMAND is klass, label
        assert not hasattr(module, "MENU_GAPS"), label
        assert label not in executer.MECHANISM_GAPS, label
        assert executer.is_built(executer.COMMANDS[label][0], label), label


def test_each_class_door_says_the_sentence_its_row_door_registers():
    """One sentence, two doors. **No `_refuse` helper**, which is #301's finding applied:
    `claim_audit.refusing_functions` grades a whole `def`, so a `run` whose body is a *call*
    reads as a transcription. Here the `raise` is the body, so the two doors agree by
    construction rather than by two spellings kept equal.

    `ROI Manager...` left this loop with #537 and `Synchronize Windows` with #547, and each
    took its `NOT_TRANSCRIBED_SENTENCE` with it — there is no sentence to keep in step once
    the `run` is a transcription. The `_refuse`-helper half still applies to the module and
    is asserted below for all three, because a built module acquiring one would be the same
    defect.
    """
    for label in REFUSING:
        module, klass, _ = MODULES[label]
        with pytest.raises(NotTranscribed) as caught:
            klass().run("")
        assert module.NOT_TRANSCRIBED_SENTENCE in str(caught.value), label
    for label in OURS:
        module, _, _ = MODULES[label]
        assert not hasattr(module, "_refuse"), label
    for label in BUILT:
        assert not hasattr(MODULES[label][0], "NOT_TRANSCRIBED_SENTENCE"), label


def test_the_mechanism_queue_gained_three_labels_and_no_name():
    """The queue's largest entry is the one all three join, and the vocabulary does not move.

    Derived off `command_survey`'s own two functions rather than off a pinned total, so this
    survives another ticket adding a fourth row to the same mechanism — what it pins is that
    **these three** are on it and that each names something `MECHANISM_NAMES` declares, which
    is the assertion `report_mechanism_queue` goes red without.
    """
    live = cs.live_refusals()
    for label in REFUSING:
        assert cs.mechanism_named(live[label]) == MECHANISM, label
    # `ROI Manager...` left the entry with #537 and `Synchronize Windows` with #547, and both
    # are asserted *gone* rather than skipped, which is the half of the claim that can still
    # fail: a row that ran and kept a refusal would sit in both tables at once.
    for label in BUILT:
        assert label not in live, label
    ranked = collections.Counter(cs.mechanism_named(s) for s in live.values())
    assert None not in ranked
    # Batch 11 (`B11-1`): `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran,
    # reducing `a non-image top-level window` from 5 to 1 (`Threads`), tying all four surviving entries at 1.
    # PR #660 (#652): `Threads` ran, emptying `MECHANISM_GAPS` (`ranked == {}`).
    assert ranked == {}
    # 21 before this ticket, and the wayfinder document says so — the largest single move
    # this entry has had. A pin rather than a floor, so the next ticket to join it corrects
    # the sentence in the same commit; `tests/test_command_registry.py` pins the total.
    #
    # **24 -> 25 with [#320](https://github.com/aseeber/PyFiji/issues/320)**, and it is the
    # next ticket doing exactly that. `Plugins ▸ Macros ▸ Record...` is
    # `ij.plugin.frame.Recorder`, one more `PlugInFrame` stopping at its constructor's
    # `super(title)` — `docs/wayfinder/macros-rows.md` §2, where that sub-population is derived
    # rather than counted here. One row where this ticket's three arrived together, so the pin
    # moves by one and the vocabulary still does not.
    #
    # **25 -> 24 with [#406](https://github.com/aseeber/PyFiji/issues/406), the first fall this
    # pin has recorded.** Every entry above it is an arrival; that ticket built
    # `ij.plugin.frame.PlugInFrame` as `ui/plug_in_frame.py` and
    # `Image ▸ Adjust ▸ Line Width... ` left. **This ticket's three did not**, and the line
    # above is why they could not: the assertion that survives is that these three are *on*
    # the entry, and all three still are — a frame is not a window's contents, and what
    # `Curve Fitting...`, `ROI Manager...` and `Synchronize Windows` are now short of is 4,523
    # lines of their own classes below a `super(title)` they can finally make.
    #
    # The entry holds 24 labels naming **seven** different window classes, of which
    # `PlugInFrame` is one with six — so a reader taking this number for *rows waiting on the
    # frame* would be over by eighteen. `tests/test_plug_in_frame.py` derives the split.
    #
    # **24 -> 25 with [#356](https://github.com/aseeber/PyFiji/issues/356)**, and the entry is
    # back where #406 found it by a different label: `Plugins ▸ Macros ▸ Edit...` stops at
    # `IJ.runPlugIn("ij.plugin.frame.Editor", "")`, so `Editor` is the group that grew and it
    # is the largest of the seven at nine. The fall #406 recorded is not undone — what is
    # asserted here is still that these three are *on* the entry, and they are — which is
    # ADR 0014's #106 addendum read over one label: the queue behind a mechanism re-forms.
    #
    # `MECHANISM_NAMES` moves too, 34 -> 35, and this is the first time that pin has moved on
    # a commit where these three rows did not. The new name is `ij.gui.MultiLineLabel`, the
    # *other* row of #356's class, and it is declared here only because this line counts the
    # whole vocabulary rather than this submenu's share of it.
    #
    # **25 -> 26 with [#319](https://github.com/aseeber/PyFiji/issues/319)**, whose
    # `Image ▸ Show Info...` joins the entry — and `MECHANISM_NAMES` does **not** move on that
    # commit, which is the first time this pair has parted since the vocabulary pin was added.
    # #319's other row takes `GenericDialog.addToSameRow`, a name #335 declared and
    # `Edit ▸ Selection ▸ Enlarge...` had been the only row on. So a two-row ticket bought two
    # queue labels and no new vocabulary at all, which is what the campaign looks like once
    # the mechanisms are named: the queue grows and the alphabet does not.
    #
    # **26 unmoved and `MECHANISM_NAMES` 35 -> 36 with
    # [#380](https://github.com/aseeber/PyFiji/issues/380)**, which is the pair parting in the
    # *other* direction for the first time: #319 moved this entry and not the vocabulary, and
    # `ij.plugin.ScreenGrabber`'s three rows move the vocabulary and not this entry. They end
    # at `java.awt.Robot` -- a subsystem rather than a window -- so none of the three is a
    # `non-image top-level window` and the largest queue entry does not hear about them. Both
    # halves of this assertion are now known to move independently, which is what the two lines
    # standing together were for.
    # **`MECHANISM_NAMES` falls for the first time with
    # [#352](https://github.com/aseeber/PyFiji/issues/352), 36 -> 35 on top of #380's, and these three rows do
    # not move on that commit either.** `ij.process.FHT` was **paid**: the Fast Hartley
    # Transform landed, the one row naming it ran, and a name with no row refusing on it is
    # dead vocabulary by that table's own rule. So the pair has now parted in both directions
    # — #319 grew the queue without growing the alphabet, #352 shrank the alphabet without
    # touching the queue — which is the clearest statement available that the two count
    # different things.
    # **26 -> 27 and `MECHANISM_NAMES` unmoved with
    # [#333](https://github.com/aseeber/PyFiji/issues/333)**, which is #319's shape again --
    # the queue grows and the alphabet does not -- and the first time this entry has gained a
    # label whose sentence names **two** of its window classes. `File > Save As > Text...`
    # tests the front window against `ij.text.TextWindow` and then against
    # `ij.plugin.frame.Editor` in one method, so `tests/test_plug_in_frame.py`'s partition of
    # this entry by window class stops being a partition on the same commit. These three rows
    # are unaffected either way, which is what the derivation above is for.
    #
    # **26 unmoved again and `MECHANISM_NAMES` 36 -> 37 with
    # [#315](https://github.com/aseeber/PyFiji/issues/315)**, which is the same parting as
    # #380's and reached from the opposite side of the queue: that ticket's rows ended at a
    # subsystem, and this one's end at a *number* -- one missing line of
    # `src/pyfiji/ij1/font_advances.txt`, which is the narrowest absence this vocabulary has
    # ever been asked to name. Its other row joins `a menu bar that gains a row after the
    # build`, which is also not a window, so the largest queue entry sits out a third
    # consecutive ticket.
    #
    # **27 -> 28 and `MECHANISM_NAMES` unmoved with
    # [#338](https://github.com/aseeber/PyFiji/issues/338)**, #319's shape a third time. The
    # sentence's window class is `ij.text.TextWindow`, the entry's fifth, and it is reached
    # by a constructor call rather than by a `super(` -- so these three rows, whose own
    # sentences all stop at `super(title)` in `PlugInFrame`, are again unaffected. The
    # derivation above is what says so rather than this comment.
    #
    # **28 unmoved and `MECHANISM_NAMES` 36 -> 37 with
    # [#318](https://github.com/aseeber/PyFiji/issues/318)**, which is #380's and #315's
    # parting once more and from the side that leaves these three rows alone twice over:
    # `Image > Overlay > Labels...` names `an overlay's label properties`, so the alphabet
    # grows, and the thing it waits on is five fields rather than a window, so this entry does
    # not. Four consecutive tickets have now added a name without touching the largest entry.
    #
    # **28 -> 31 and `MECHANISM_NAMES` unmoved at 37 with
    # [#451](https://github.com/aseeber/PyFiji/issues/451)**, which ends that run of four and is
    # #319's shape at three times the size: three `ij.plugin.frame.ContrastAdjuster` rows join
    # the entry and the alphabet does not move, because `a non-image top-level window` already
    # named what they wait on. These three rows are unaffected again and for a reason worth
    # separating from #338's: the arriving sentences **do** stop at a `super(`, like these
    # three, and at `ij.plugin.frame.PlugInDialog` rather than at `PlugInFrame` -- so the
    # largest entry grew by a subclass for the first time since #406 and still not by this
    # ticket's superclass. The derivation above is what says so rather than this comment.
    #
    # **31 -> 32 and `MECHANISM_NAMES` unmoved at 37 with
    # [#452](https://github.com/aseeber/PyFiji/issues/452)**, which is #451's shape at one
    # label and the same subclass a second time: `Image > Adjust > Threshold...` is
    # `ij.plugin.frame.ThresholdAdjuster`, a fourth `ij.plugin.frame.PlugInDialog` class, so
    # the group behind the entry goes 5 -> 6 over 4 classes and the alphabet still does not
    # move. These three rows are unaffected a sixth time, and the reason has stopped being
    # interesting: every arrival since #406 has been a `PlugInDialog`, and the frame these
    # three wait on is built.
    #
    # **32 unmoved and `MECHANISM_NAMES` 37 -> 38 with
    # [#367](https://github.com/aseeber/PyFiji/issues/367)**, which ends the run of two the
    # entry above began -- and it is the first arrival since #406 that is **not** a window at
    # all. `Analyze > Tools > Grid...` is this submenu's own row, the first to arrive from
    # inside it since these three landed, and it waited on `ij.gui.ShapeRoi` -- a selection
    # class, built and retired by
    # [#548](https://github.com/aseeber/PyFiji/issues/548), which is why the clause is past
    # tense and the entry it names is a strike-through in `MECHANISM_NAMES` now --
    # so the largest entry cannot grow by it however many `Analyze > Tools` rows are left. The
    # alphabet grows and the entry does not, which is #318's signature rather than #451's --
    # and the pair of them is what this assertion is for, because *a row in this submenu* is
    # the one case where a reader would expect both numbers to move.
    #
    # **32 unmoved and `MECHANISM_NAMES` 38 -> 46 with
    # [#482](https://github.com/aseeber/PyFiji/issues/482)**, and it is by a distance the
    # largest move either half of this pair has made. `ij.io.SaveDialog` was **paid** — the
    # first entry of that table retired for being built rather than renamed since #352's
    # `ij.process.FHT`, and unlike that one it took eighteen labels with it — so the alphabet
    # loses one name and gains nine, and the queue's second-largest entry disappears while its
    # largest does not hear about it at all.
    #
    # Which is the sharpest instance yet of what these two lines are for. A reader watching
    # the vocabulary grow by eight would reasonably expect the queue to have grown too; it
    # shrank by five, because four of the eighteen rows **run** and a fifth became an unbuilt
    # arm. Nothing about `a non-image top-level window` moved either way, and these three rows
    # are unaffected a seventh time.
    # **32 -> 31 and `MECHANISM_NAMES` unmoved at 46 with
    # [#483](https://github.com/aseeber/PyFiji/issues/483)**, which is the pair's mirror image
    # of #482 and the reason both halves are pinned here rather than one. #482 moved the
    # vocabulary by eight and left the entry alone; this one moves the entry and leaves the
    # vocabulary alone — `ij.text.TextWindow` is **not** a `MECHANISM_NAMES` name, it is one
    # of seven window classes under the one entry, so building it can only ever move the
    # count. The name dies when its last live refusal leaves, and four of them are still
    # here. These three rows are unaffected an eighth time.
    #
    # **31 unmoved and `MECHANISM_NAMES` 46 -> 44 with
    # [#378](https://github.com/aseeber/PyFiji/issues/378)**, and it is the first time this
    # alphabet has **shrunk on its own row's account**. #482's entry above is the nearest and
    # it is not the same thing: that one retired a name *and* declared nine, so the net was a
    # gain and the shrink was arithmetic. This one retires two and declares none.
    # `Analyze > Tools > Scale Bar...` is this submenu's own row a second time after #367's
    # `Grid...`, and its dialog is a 3x2 checkbox grid with a `Remove Scale Bar` button, so
    # building it built `GenericDialog.addCheckboxGroup` and `GenericDialog.enableYesNoCancel`
    # and `test_no_declared_mechanism_is_dead_vocabulary` retired both.
    #
    # And the entry does not move, a ninth time, for #367's reason rather than #451's: what
    # these three rows wait on is a window, and a widget is not one. So a reader watching two
    # widgets get paid out of this very submenu would reasonably expect the largest entry to
    # notice, and it does not — which is the same asymmetry the entry above records from the
    # growing side, and the previous entry is the one case where it did move: a *window* class
    # built, not a widget.
    #
    # **31 unmoved and `MECHANISM_NAMES` 44 -> 48 with
    # [#493](https://github.com/aseeber/PyFiji/issues/493)**, and the arithmetic is a retirement
    # and five declarations — the **largest single-ticket growth this alphabet has had**, out of
    # a ticket that built something. #482's entry above is the shape it looks like and is not
    # it: that one retired `ij.io.SaveDialog` because eighteen rows moved *past* it onto their
    # own encoders, which is a queue draining one step. This one retired
    # `a displayed ResultsTable` and only **one** of its seven rows ran; the other six turned
    # out to be waiting on six different things that the one name had been standing in front
    # of, two of which already had entries. So a name can be worth four new names, and the
    # ticket that finds that out is the ticket that pays it.
    #
    # The entry does not move, a tenth time, and this is the clearest case of all: `ij.text.
    # TextWindow` — one of this entry's seven window classes — is precisely what #493 spent, and
    # #483 had already built it. A reader watching a *window* get paid would expect the window
    # entry to fall; it does not, because the row that fell was filed under the table.
    #
    # **31 -> 23 and `MECHANISM_NAMES` unmoved at 48 with
    # [#495](https://github.com/aseeber/PyFiji/issues/495)**, and the entry moves for the
    # **second** time in this block after ten landings that left it flat. The pair is the exact
    # inverse of #493's line above: that one fell by one and grew the alphabet by four, this one
    # falls by eight and grows it by none. `ij.plugin.frame.Editor` is the third of the entry's
    # seven window classes and its largest group; everything it stood in front of was either
    # already a declared name (`ij.macro.Interpreter`) or below no row at all.
    #
    # This submenu's own three are unmoved for the eleventh time, which is the claim this
    # assertion has been making throughout: `Curve Fitting...`, `ROI Manager...` and
    # `Synchronize Windows` name `ij.plugin.frame.PlugInFrame`, and neither a widget nor another
    # window class moves them.
    # **The entry is unmoved at 23 and `MECHANISM_NAMES` falls 48 -> 43 with
    # [#494](https://github.com/aseeber/PyFiji/issues/494)**, which is the *third* distinct
    # pairing this one assertion has now recorded and the only one where the alphabet moves
    # alone. #493 moved the entry by one and the alphabet up by four; #495 moved the entry by
    # eight and the alphabet by none; this one moves the entry by none and the alphabet down
    # by five. The six labels it freed are `File ▸ Save As` rows and none of them was ever
    # behind a window, so this entry has no reason to notice — which is the eleventh time it
    # has not, and the first time the second half of the line moved without it.
    # **23 -> 22 with [#499](https://github.com/aseeber/PyFiji/issues/499)**, which builds
    # `ij.plugin.frame.PlugInDialog` -- the entry's fourth window class -- and frees one of
    # the six labels naming it. None of this submenu's three is among them: `Curve Fitting...`
    # and `Synchronize Windows` name `ij.plugin.frame.PlugInFrame` and `ROI Manager...` names
    # the entry of `MECHANISM_NAMES` that is itself a row's backing class. So the entry falls
    # under all three of them for the third time and the claim they pin -- *the queue's largest
    # entry moves where these rows are not* -- holds through a third window class.
    # **22 -> 20 with [#528](https://github.com/aseeber/PyFiji/issues/528)**, which builds the
    # *file* halves of two of the entry's window classes — `ij.text.TextWindow`'s fourth
    # constructor and `ij.plugin.frame.Editor`'s two writers — and frees two of the labels
    # naming it, `File ▸ Import ▸ Text File... ` and `File ▸ Save As ▸ Text...`. Again none of
    # this submenu's three is among them, for the same reason as every entry above: they name
    # `ij.plugin.frame.PlugInFrame` and the entry-that-is-a-class, and neither moved.
    #
    # **What is new is that the fall is not a window class landing.** #493, #495 and #499 each
    # built a *class* and the entry fell by what that class gated; this one builds two
    # **methods** on classes that landed two and four tickets ago. So the entry's twelfth
    # unmoved reading for these three rows comes from a landing of a shape the eleven before it
    # did not have, which is as strong as *the queue's largest entry moves where these rows are
    # not* gets.
    #
    # **20 -> 19 with [#537](https://github.com/aseeber/PyFiji/issues/537), and the label
    # that left is one of this submenu's own three.** Every entry above it records the
    # entry moving where these rows are not; this is the first time it moves *because* of
    # one, and it is the thirteenth reading of a line that had made the opposite claim
    # twelve times. The claim was never that these rows cannot move it — it was that a
    # landing somewhere else does not — and the way this one differs from all twelve is
    # that the class built is the one three of this file's own assertions are about.
    #
    # The ticket moved **three** labels and only this one came out of this entry: `From ROI
    # Manager` and `To ROI Manager` were filed under `ij.plugin.frame.RoiManager`, the
    # entry-that-is-a-class, which retired whole. So a reader taking the fall of one as the
    # size of the landing would be short by two, which is the arithmetic
    # `test_exactly_one_declared_mechanism_is_itself_a_menu_rows_backing_class` below was
    # written to make visible and has now had to make.
    #
    # **19 -> 17 with [#535](https://github.com/aseeber/PyFiji/issues/535)**, and the line
    # goes back to making its original claim: neither `Channels Tool...` nor `Commands...` is
    # one of this submenu's three, so the entry moves where these rows are not for the
    # fourteenth reading and the thirteenth of that kind. #537 remains the single exception,
    # which is the useful shape — a claim that had been true twelve times, false once for a
    # reason its own wording had anticipated, and true again.
    #
    # **17 -> 16 with [#547](https://github.com/aseeber/PyFiji/issues/547)**, and the entry
    # moves because of one of this submenu's own three for the **second** time, so #537 stops
    # being the single exception and becomes the first of a pair. The two are not the same
    # shape and the difference is the whole of what this line is now for: #537's landing also
    # retired a `MECHANISM_NAMES` entry — `ij.plugin.frame.RoiManager`, the one name in that
    # table that is itself a row's backing class — and freed two further labels through it,
    # so a reader taking the fall of one as the size of that landing was short by two. This
    # one retires **no name at all** and frees exactly the one label it is about: sixteen
    # labels still refuse under `a non-image top-level window` and
    # `ij.plugin.frame.PlugInFrame` is still three of them — `tests/test_plug_in_frame.py`
    # derives the split. So the fall of one *is* the size
    # of this landing, and the pair of entries is the cleanest statement available that the
    # two numbers on this line move independently — one landing where the queue and the
    # alphabet both moved and this one where only the queue did.
    #
    # `Curve Fitting...` is now alone on the claim, which is the smallest this file's
    # population can get: a third landing here empties `REFUSING` and the three loops above
    # become assertions about nothing. That is worth saying in advance rather than
    # discovering — the clause to keep is the mirror-image `BUILT` half, which grows as the
    # other shrinks and is already carrying two of the three.
    # **16 -> 13 with [#554](https://github.com/aseeber/PyFiji/issues/554)**, the entry's
    # largest fall and the first of three labels off one object —
    # `ij.plugin.frame.ContrastAdjuster`'s three arguments. `Curve Fitting...` is still
    # alone on this file's claim and is still not what left, which is the eighth
    # consecutive landing to say so.
    # **13 -> 12 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, one label --
    # `Threshold...`, the last `ij.plugin.frame.PlugInDialog` member of the entry.
    # `Curve Fitting...` is still alone on this file's claim and is still not what left, for
    # the **ninth** consecutive landing. The paragraph above is now one landing closer to
    # being tested: `REFUSING` is one label and a tenth fall here that takes it empties the
    # three loops, so the `BUILT` half is where the clause has to go.
    # **12 -> 13 with [#586](https://github.com/aseeber/PyFiji/issues/586)**, which is this
    # entry's **first rise since #562** and the first ever caused by a label coming *back*:
    # `Interactive Interpreter...` left for `ij.macro.Interpreter` at #495, when the Editor
    # was built, and returned when the interpreter was. So a label whose refusal names two
    # mechanisms sits under whichever is still absent, and these two classes have now taken
    # turns — which is a motion this line had no case for, because every previous rise was a
    # row *joining* the backlog.
    #
    # `Curve Fitting...` is still alone on this file's claim and is still not what moved,
    # for the **tenth** consecutive landing — and the paragraph above's warning is one
    # landing further off rather than nearer, because what arrived is not a `BUILT` member.
    #
    # **13 -> 12 with [#588](https://github.com/aseeber/PyFiji/issues/588), and the label
    # that left is the last of this submenu's own three.** The entry moves because of one of
    # these rows for the **third** time, after #537 and #547, and the three are now three
    # different shapes: #537 retired a `MECHANISM_NAMES` entry and freed two further labels
    # through it, #547 retired nothing and freed exactly its one label, and this one retires
    # nothing and frees exactly its one label *and empties this file's refusing population*.
    # So the warning five paragraphs up — *a third landing here empties `REFUSING` and the
    # three loops above become assertions about nothing* — is the thing that happened, two
    # landings after it was written down, and the clause it told us to keep is the one that
    # caught it: the `BUILT` arm is what still fails if a built row reacquires a gap table.
    #
    # `ij.plugin.frame.PlugInFrame` is **two** of the twelve now rather than three, and the
    # entry still names seven window classes — `tests/test_plug_in_frame.py` derives the
    # split. `MECHANISM_NAMES` does not move, which is the pair parting the way #319 and #547
    # parted it: a queue label leaves and the alphabet does not, because eleven other labels
    # still refuse under this name.
    # 12 -> 11 with [#597](https://github.com/aseeber/PyFiji/issues/597), `Record...`.
    # **11 -> 10 with [#607](https://github.com/aseeber/PyFiji/issues/607)**: `Plugins > Macros > Interactive Interpreter...`, which ran at [#607](https://github.com/aseeber/PyFiji/issues/607) -- its class was built at #495 and what it was short of was one statement, `Editor.java:163`'s `ta.addKeyListener(this)`, described by four documents as `keyPressed:1135` when `:1135` is inside `keyReleased:1126-1137`.
    # **10 -> 9 with [#623](https://github.com/aseeber/PyFiji/issues/623)**:
    # `Edit > Options > Fonts...`, and it is the first label to leave this entry **without
    # the entry ever having been the right name for it** -- `Text.showDialog:49` builds a
    # `GUI.newNonBlockingDialog`, an `ij.gui.GenericDialog` subclass that has been in the
    # tree since #536. So the nine that remain are nine sentences that *match the pattern*,
    # and at least one of them matched it wrongly for 87 tickets with no instrument able to
    # say so.
    # **9 -> 7 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, two labels in one
    # landing and neither of them one of this submenu's three. `Control Panel...` ran on
    # `ui/control_panel.TreePanel` and `Open as Panel` re-filed onto `a preference write`,
    # which is the first time a label has left this entry **without its row moving**: the
    # window it named was built and the row stops two statements earlier, at
    # `SimpleCommands.java:189-190`. The entry above says nine sentences matched the pattern
    # and one of them matched it wrongly; this one says a sentence can match it *rightly* and
    # still not name the thing in front of the row.
    # **7 -> 6 with [#657](https://github.com/aseeber/PyFiji/issues/657)**, one label
    # (`Monitor Memory...`) and the entry's `ij.plugin.frame.PlugInFrame` group emptied
    # outright. None of this submenu's rows is involved, which is this pin's standing
    # claim holding for the eighth time.
    # **6 -> 5 with Batch 5 (`B5-6`)**, `Image > Show Info...` ran.
    # **5 -> 1 with Batch 11 (`B11-1`)**, `Text Window`, `Macro`, `Macro Tool`, and `Startup Macros...` ran.
    # **1 -> 0 with PR #660 (#652)**, `Threads` ran, retiring `MECHANISM`.
    assert ranked[MECHANISM] == 0
    # **43 -> 44 with [#500](https://github.com/aseeber/PyFiji/issues/500)**, which retires
    # `IJ.getDirectory's unbuilt arms` and declares `ij.io.DirectoryChooser` and
    # `the JVM's own property table`. None of this submenu's three is involved, which
    # is the fourth time this pin has moved under rows that did not: the claim it holds
    # is that the vocabulary changes where these rows are not.
    # **44 -> 46 with [#507](https://github.com/aseeber/PyFiji/issues/507)**, which retires
    # `ij.gui.MultiLineLabel` and declares three. None of this submenu's three is involved
    # for the fifth time, and this is the first movement of the pin caused by a ticket that
    # built nothing at all: a name gating four labels was driven and found to gate none of
    # them, so one name became three. The claim holds through a re-measurement as well as
    # through four landings.
    # **46 -> 47 with [#508](https://github.com/aseeber/PyFiji/issues/508)**, which retires
    # `ResultsTable.setDefaultHeadings` by **building** it — only the third name this table
    # has lost that way, after #378's two — and declares `ij.gui.Plot` and
    # `ImageStatistics.getCentroid` for the two labels that did not run on it. Still none of
    # this submenu's three, for the sixth time.
    # **47 -> 42 with [#516](https://github.com/aseeber/PyFiji/issues/516)**, the largest
    # single movement this pin has ever had and the first that is negative by more than
    # one: four names retired by **building** them (`ResultsTable.createTableFromImage`,
    # `ResultsTable.getTableAsImage`, `Opener.openResultsTable`, `Opener.openTable`) and a
    # fifth, `ResultsTable.saveAs`, retired for naming an absence that was measured and was
    # not there. Still none of this submenu's three, for the seventh time -- and the seventh
    # is the one that makes the claim worth re-reading, because this is the first ticket
    # that could plausibly have touched them: all five names are `ij.measure.ResultsTable`
    # and `ij.io.Opener`, and `Analyze > Tools` is where the Results table lives. It did not,
    # because what these three wait on is a `PlugInFrame` window and not a table.
    # **42 -> 39 with [#517](https://github.com/aseeber/PyFiji/issues/517)**: `IJ.saveAs`
    # retired by **building** it, and `ij.plugin.JpegWriter` and `ij.plugin.PNG_Writer`
    # retired by **re-filing** onto an entry that was already here (`ImagePlus.flatten`) —
    # the first two names this table has lost that way, and the first movement of this pin
    # that is purely negative. Still none of this submenu's three, for the eighth time, and
    # this one could not have touched them under any reading: all three names are
    # `File > Save` and `File > Save As`.
    # **39 -> 37 with [#519](https://github.com/aseeber/PyFiji/issues/519)**: `ij.gui.ImageRoi`
    # and `OverlayCommands.listRois` both retired by **building** them, which takes the
    # built-retirement count from three in this table's whole history to nine in four tickets.
    # Still none of this submenu's three, for the ninth time -- and like the eighth it could
    # not have touched them: the two names are `Image > Overlay` and `Edit > Selection`, and
    # what these three wait on is a `PlugInFrame` window.
    # **37 -> 35 with [#518](https://github.com/aseeber/PyFiji/issues/518)**: one name
    # retired by **building** it (`ImageStatistics.getCentroid`) and one by **refuting** it
    # (`a processor-level threshold` -- `ImageMath.java:179` latches the read, so the
    # threshold ij1 asks a processor for is the image's). Still none of this submenu's three,
    # for the tenth time, and this one could not have touched them under any reading either:
    # the two names are `Image > Overlay` and `Process > Math`, and what these three wait on
    # is a `PlugInFrame` window.
    # **35 -> 34 with [#525](https://github.com/aseeber/PyFiji/issues/525)**:
    # `GenericDialog.addToSameRow` retired by **building** it, two labels at once. Still none
    # of this submenu's three, for the **eleventh** time, and this is the first entry in the
    # streak where the reason is not *a different menu*: `ij.gui.GenericDialog` is the class
    # `Curve Fitting...` and `ROI Manager...` would both eventually reach, and what stops
    # them is a `PlugInFrame` window that is nowhere near a dialog widget. The streak has
    # survived a name leaving from the very class these three would meet.
    # **35 with [#526](https://github.com/aseeber/PyFiji/issues/526)**, which is the first
    # landing to move this count by paying a name and leaving the queue **bigger in
    # vocabulary than it found it**: `ImagePlus.flatten` retired by being built, and two
    # arrived for the three labels it gated that did not run — `Java2D's antialiased
    # coverage` and `an ImageIO encoder`. One out, two in.
    # **35 -> 34 with [#536](https://github.com/aseeber/PyFiji/issues/536)**:
    # `ij.gui.NonBlockingGenericDialog` retired by **building** it, and **no label freed** —
    # both of its rows re-filed onto `GenericDialog.addPanel`, which this table already had.
    # Still none of this submenu's three, for the **twelfth** time, and this entry is the
    # #525 one sharpened: that name left the very class these three would eventually reach
    # and this one left a *subclass* of it, and what stops `Curve Fitting...` and
    # `ROI Manager...` is still a `PlugInFrame` window. Twelve consecutive names have now
    # retired without touching them, four of those from inside `ij.gui`.
    # **34 -> 33 with [#537](https://github.com/aseeber/PyFiji/issues/537)**, and the
    # streak of twelve ends on the thirteenth: `ij.plugin.frame.RoiManager` retired by
    # **being built**, one out and none in, and the name is one of *this submenu's own
    # three rows' backing classes*. Every entry above records a name leaving from somewhere
    # these rows are not; this one leaves from inside one of them, and `ROI Manager...`
    # still left the queue by the **other** entry — `a non-image top-level window`, one
    # line down. So the one landing that finally touches these rows touches them through
    # the half of the pair this comment had never had to separate.
    # **33 -> 32 with [#539](https://github.com/aseeber/PyFiji/issues/539)**:
    # `Toolbar.repaintTool` retired by **being built**, one out and none in, and the streak
    # this comment keeps counting **resumes** — the name left `ij.gui.Toolbar`, a class none
    # of this submenu's three rows goes near, and none of them moved. What makes the entry
    # worth a line beside the twelve before it is the *size*: this name was declared at #502
    # as the growth pass's replacement and was paid for three tuples and a rectangle, so a
    # mechanism's presence in that vocabulary says where a row stops and nothing at all
    # about what it would cost to free it. The entry above is this
    # comment's one counter-example and it stays the only one: #537's name was a backing
    # class of a row in this submenu, and this one is a class none of them reaches.
    # **32 -> 31 with [#548](https://github.com/aseeber/PyFiji/issues/548)**:
    # `ij.gui.ShapeRoi` retired by **being built**, one out and none in — and the streak this
    # comment keeps counting ends for the second time, because the label it freed is
    # `Analyze > Tools > Grid...`, a row of **this submenu**. #537's entry above is the other
    # end of the same distinction: that name was a *backing class* of one of these three
    # rows, and this one is the backing class of a fourth row beside them. So the submenu has
    # now had both — a name leaving from inside a row that still refuses, and a name leaving
    # with the row it gated — and these three are unmoved either way, which is the point the
    # assertion exists to make: the alphabet's size says nothing about which rows are left.
    # **32 at #545** (one retired, two declared) and **31 at
    # [#546](https://github.com/aseeber/PyFiji/issues/546)**, where the label freed is a
    # `File > Save As` row and not this submenu's at all. Four consecutive landings have
    # now moved this number -- down, down, up, down -- and these three rows are unmoved
    # by every one of them, which is the whole point the assertion exists to make.
    # **31 unmoved at [#547](https://github.com/aseeber/PyFiji/issues/547)**, and it is the
    # first landing in this block where one of this submenu's own three rows **runs** and
    # this half does not move at all. #537's did move it, by retiring the name that was a
    # backing class; this row's backing class was never a name, its mechanism entry keeps
    # sixteen other labels, and what it leaves behind -- `ij.gui.ImageCanvas`' mouse
    # registry -- is a sentence at a site rather than a label's refusal, so it buys no
    # vocabulary either. One row ran, the alphabet did not notice, and the two halves of
    # this assertion have now parted in every direction there is.
    # **31 -> 29 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, and this
    # submenu's three rows are again unmoved -- by a landing in `Process` that retires two
    # entries at once. Five consecutive landings have now moved this number (down, down,
    # up, down, down by two) with these three rows static through all five, which is the
    # assertion's whole claim: the vocabulary is the *tree's* and the rows that hold it up
    # here are backed by `ij.plugin.frame.PlugInFrame`, a name no `Process > Math` or
    # `Process > Noise` landing can reach.
    # **29 -> 28 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, the ordinary
    # direction again and in a menu this block does not own: `Analyze > Set Scale...` is
    # one level up from `Analyze > Tools`. That is a **sixth** consecutive landing with
    # these three static, and the sixth is the one that tests the clause the fifth added --
    # it said the rows here are held up by `ij.plugin.frame.PlugInFrame`, a name
    # `Process` cannot reach, and this one retires a name from `ij.gui.GenericDialog`,
    # which every dialog in the tree reaches and none of these three rows is.
    # **28 -> 27 with [#561](https://github.com/aseeber/PyFiji/issues/561)**, a **seventh**
    # consecutive landing with these three rows static, and the one that answers the sixth's
    # clause rather than repeating it. The fifth said the rows here are held up by
    # `ij.plugin.frame.PlugInFrame`, a name `Process` cannot reach; the sixth retired a
    # `ij.gui.GenericDialog` name, which every dialog reaches and none of these three is.
    # This one retires `ij.io.DirectoryChooser`, reached from `IJ.getDirectory` — and `ij.IJ`
    # is in `mechanism_reach`'s 288-member strongly connected component, so that name was
    # reachable from all three of these rows' backing classes. They still did not move,
    # because what holds them up is a **window** and not a path, which is the sharpest form
    # this assertion's claim has taken.
    # **27 -> 26 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, an **eighth**
    # consecutive landing with these three rows static, and it is the sixth's clause again
    # at the size that settles it: that one retired a `ij.gui.GenericDialog` name and this
    # retires **the last one in the table**. So the entry above's reading — *what holds
    # these three up is a window and not a path* — has now survived the removal of every
    # dialog-widget mechanism this vocabulary ever had, which is as strong as a negative
    # claim about a path gets.
    # **26 -> 25 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, a **ninth**
    # consecutive landing with these three rows static, and this retirement is the one that
    # could not have moved them for a new reason: `ij.gui.ProfilePlot` was never a widget or
    # a dialog at all. The six entries above trace the vocabulary losing every dialog
    # mechanism it had while these three stayed; this one shows the claim holds against a
    # retirement from the other side of the table — a *drawing* class, retired while half of
    # it is still absent. What holds `Curve Fitting...`, `Synchronize Windows` and
    # `ROI Manager... ` up is a `PlugInFrame`, and nine landings have now failed to move it.
    # **25 -> 24 with [#580](https://github.com/aseeber/PyFiji/issues/580)**, a **tenth**
    # consecutive landing with these three rows static, and the retirement is the first that
    # is a *window class*: `ij.gui.ImageWindow's replacing constructor`. So the claim has now
    # survived the vocabulary losing every dialog widget it ever had, a drawing class, and a
    # constructor of the very superclass `ij.plugin.frame.PlugInFrame` sits beside. That last
    # is the nearest miss this assertion will get — `ImageWindow` and `PlugInFrame` are two
    # unrelated `Frame` subclasses — and building one of them moved these three by nothing,
    # which is what *a window and not a path* has meant for ten landings.
    #
    # **24 -> 23 with [#581](https://github.com/aseeber/PyFiji/issues/581)**, an **eleventh** consecutive landing with these three
    # rows static, and the departing name is the first that is not a *user-interface* thing
    # at all: `TiffDecoder.getTiffInfo` is a file-format transport. So the claim has now
    # survived the vocabulary losing every dialog widget it had, a drawing class, a window
    # constructor and a decoder — which is the negative case this assertion most wanted,
    # because nothing about a TIFF header could plausibly have moved a `PlugInFrame` row and
    # the number moved anyway. *A window and not a path*, eleven landings running.
    #
    # **23 -> 22 with [#587](https://github.com/aseeber/PyFiji/issues/587)**, a **twelfth**
    # consecutive landing with these three rows static, and the departing name is
    # `ij.gui.Plot` — a class one of these three rows *mentions*. `Curve Fitting...`'s
    # refusal names the plot `Fitter`'s own window would contain, and it is filed on
    # `a non-image top-level window` because what it waits on is the window and not the
    # plot. So this is the nearest miss the assertion will ever get from the other
    # direction: the vocabulary lost a class these rows' own sentences cite, and the rows
    # did not move, because a mention is not a wait.
    #
    # **22 -> 21 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, a **twelfth**
    # consecutive landing with these three rows static, and the departing name is the first
    # that was never a *thing* at all: `an unmeasured Java2D advance` was one row of
    # `src/pyfiji/ij1/font_advances.txt`, and it retired because an instrument was run. So
    # the claim has now survived the vocabulary losing every dialog widget it had, a drawing
    # class, a window constructor, a decoder, and a row of a data table — and the last is
    # the furthest this assertion can get from a `PlugInFrame`, because the thing that moved
    # the count was not code. *A window and not a path*, twelve landings running.
    #
    # **21 -> 20 with [#598](https://github.com/aseeber/PyFiji/issues/598)**, a
    # **thirteenth** consecutive landing with these three rows static, and the departing
    # name is `ij.gui.HistogramWindow` — a *window*, which is the thing this assertion is
    # about, and the first departure that was paid by **two tickets through two different
    # constructors of the same class**. Twenty-nine tickets separate them and neither
    # needed the other's door. So the claim survives the vocabulary losing a window it had
    # already half-lost, which is as close as this count has come to a near miss and is
    # still not one: a window is not a path.
    #
    # **20 -> 19 with [#599](https://github.com/aseeber/PyFiji/issues/599)**, a
    # **fourteenth** consecutive landing with these three rows static, and the departing
    # name is `java.awt.Robot` -- a *subsystem* rather than a window, which is the pairing
    # #380's entry above recorded when it arrived: that ticket moved the vocabulary and not
    # this entry, and this one moves the vocabulary and not this entry again. So the one
    # name whose arrival and departure both left these three rows untouched is the one
    # furthest from what they want, and the assertion's two halves have now parted in both
    # directions over the same name.
    #
    # **19 -> 18 with [#606](https://github.com/aseeber/PyFiji/issues/606)** and **18 -> 17
    # with [#614](https://github.com/aseeber/PyFiji/issues/614)**, a sixteenth consecutive
    # landing with these three rows static. The second of the two is the strongest version
    # of the #599 entry above: `a listener registry` is not a window, not a class and not
    # even ij1's — six `java.awt.Component` methods — and these three rows, which want
    # `ij.gui.RoiProperties` and `an overlay's label properties`, moved by nothing again.
    #
    # **17 -> 16 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, a seventeenth
    # consecutive landing with these three rows static, and the departing name is
    # `IJ.selectWindow`. This one is *closer* to these rows than the last three were — it is
    # ij1, it is a method, and its whole job is a window — and the gap is still total,
    # because what `IJ.selectWindow` moves is which image the **manager** points at and what
    # these three want is a form on the screen. Seventeen landings is long enough to say the
    # thing this entry keeps circling: proximity in ij1's class graph is not evidence about
    # whether a row's wait is shortened, and this is the nearest miss yet.
    #
    # **15 after [#615](https://github.com/aseeber/PyFiji/issues/615)**, an eighteenth
    # landing and the first whose retiring entry named **one label for its whole life** --
    # `the toolbar's macro-tool slots`, #147 to #615. Nothing about these three moved,
    # which is the entry's own point a last time: the retired name was a toolbar's slot
    # arrays and these three want a form on the screen, and no amount of either brings the
    # other nearer.
    #
    # **14 after [#620](https://github.com/aseeber/PyFiji/issues/620)**, a nineteenth
    # landing, and it is the **nearest miss this entry will ever get** — nearer than the
    # `IJ.selectWindow` one above, which the paragraph called the nearest yet. The retired
    # name is `a modal message box` and the class built for it is `ij.gui.YesNoCancelDialog`,
    # a top-level `java.awt.Dialog` that this port now lays out and shows. So for the first
    # time in nineteen landings the thing that landed **is a form on the screen**, which is
    # the exact words these three have been waiting in — and all three still refuse, because
    # what they want is a `ij.plugin.frame.PlugInFrame` subclass with a `Window`-menu
    # registration and a location preference, and a modal dialog has none of the three.
    # The entry's point survives being tested against its own description: *a form on the
    # screen* was never the specification, it was the shorthand.
    #
    # **13 after [#622](https://github.com/aseeber/PyFiji/issues/622)**, a twentieth landing
    # and the first that moved this number without freeing a label. These three are
    # untouched by it in a way the run above cannot be: the retirement happened in
    # `Analyze ▸ Tools`' own submenu — `Calibration Bar...` gained a second label on its
    # mechanism — and `a non-image top-level window` neither gained nor lost one.
    #
    # **14 after [#631](https://github.com/aseeber/PyFiji/issues/631)**, a twenty-first
    # landing and the first in nineteen to move this number **up**. `a preference write`
    # arrives carrying `Open as Panel`, which came off these three's own entry when
    # `ControlPanel`'s window was built — so for the second landing running this number
    # moves while the three are untouched, and for the first time ever it moves because a
    # label *left* their entry rather than because one of their neighbours gained a name.
    # What the new entry names is a **ruling** and not an absence, which is the one kind of
    # name these three can never be waiting on: ADR 0011 forbids a write, and a form on the
    # screen is not a write.
    #
    # **13 after [#630](https://github.com/aseeber/PyFiji/issues/630)**, a twenty-second
    # landing and a return to the ordinary direction: `ImageJ.quit` is retired because
    # `File > Quit` runs, and that entry never held a second label. The three rows here are
    # untouched a twenty-second time, and the one line it is worth is that the departing
    # name is the first these three have watched go whose *statements* were all true --
    # what kept it in the vocabulary was a clause quoting another ticket's ruling at a site
    # that ruling did not cover.
    #
    # **12 after [#612](https://github.com/aseeber/PyFiji/issues/612)**, a twenty-third
    # landing, and the retiring entry is `ij.macro.Interpreter` -- **the biggest name this
    # table has ever lost**, `ij/macro/`'s 15,000 lines, retired with four fifths of the
    # interpreter unbuilt because its last label stopped on something else. Nothing about
    # these three moved, which the entry now says in its most general form: a mechanism's
    # **size** is not evidence about these rows either. Twenty-three landings have taken away
    # a window-shaped name, a listener registry, a codec, a toolbar's slot arrays, a modal
    # box, a rasteriser and now a whole language, and these three still want a form on the
    # screen.
    # **Twenty-four landings now, and the twenty-fourth took a JDK encoder**
    # ([#628](https://github.com/aseeber/PyFiji/issues/628)): `an ImageIO encoder` leaves with
    # `Jpeg...`, and these three still want a form on the screen. The list of shapes that have
    # gone and not moved them is now a window, a listener registry, a codec, a toolbar's slot
    # arrays, a modal box, a rasteriser, a whole language and an entropy coder.
    #
    # **10 after [#636](https://github.com/aseeber/PyFiji/issues/636)**, a twenty-fifth
    # landing, and it is the second to happen inside `Analyze ▸ Tools`' own submenu --
    # `ij.gui.TextRoi.drawText` leaves because `Calibration Bar...` runs, which is the same
    # neighbour #622 moved this number for and the opposite direction. So this entry has now
    # watched the row two doors down gain a mechanism name and then pay it, and these three
    # are untouched by both halves. The sentence worth one line is not about the shape of
    # the departing name -- it is a drawing method, which belongs beside the rasteriser
    # already on the list -- but about what the landing found *behind* it: the row was also
    # blocked by a thirteen-pixel baseline error in the caller that builds its labels.
    # Twenty-five landings have taught this entry that a mechanism's shape and its size are
    # no evidence about these three; the twenty-fifth adds that a mechanism being the whole
    # answer is not evidence either, and these three still want a form on the screen.
    #
    # **9 after [#637](https://github.com/aseeber/PyFiji/issues/637)**, a twenty-sixth
    # landing, and the departing name is the one shape this list did not have: a **file
    # format**. `AVI_Reader's RIFF demuxer` leaves with `File ▸ Import ▸ AVI...`, 1,634 lines
    # of RIFF walk and eight pixel layouts, paid against 64 AVI files a `jjs` round wrote
    # with ij1's own `AVI_Writer` because the repository held none. The list of shapes that
    # have gone and not moved these three is now a window, a listener registry, a codec, a
    # toolbar's slot arrays, a modal box, a rasteriser, a whole language, an entropy coder, a
    # drawing method and a demuxer. What the twenty-sixth adds is the sharpest version yet of
    # the same point: that landing had to **invent its own evidence** before it could start —
    # the most expensive precondition any of the twenty-six carried — and this file's three
    # rows, which all run now, are untouched by it either way. A mechanism's shape, its size,
    # its being the whole answer and now *what it cost to get evidence for* are four things
    # this number records and none of them is evidence about these three.
    #
    # **8 after [#649](https://github.com/aseeber/PyFiji/issues/649)**, a twenty-seventh
    # landing, and the departing name is a shape this list could not have had before: a
    # **ruling**. `a preference write` leaves with `Help ▸ Examples ▸ Open as Panel`, and
    # nothing of ij1 was transcribed for it — `prefs.set` had been built since #30 and what
    # stood in front of the row was ADR 0011 declining to write a preferences file, which
    # [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed. The list of shapes
    # that have gone and not moved these three is now a window, a listener registry, a
    # codec, a toolbar's slot arrays, a modal box, a rasteriser, a whole language, an
    # entropy coder, a drawing method, a demuxer and a decision. What the twenty-seventh
    # adds is the cheapest counterpart to the twenty-sixth's most expensive: that one had to
    # invent 64 AVI files before it could start and this one needed no evidence about ij1 at
    # all. Cost from one extreme to the other across two consecutive landings, and these
    # three rows are untouched by either — which is as clean a statement as this number can
    # make that it is not measuring anything about them.
    #
    # **7 after [#648](https://github.com/aseeber/PyFiji/issues/648)**, a twenty-eighth
    # landing, and it is the twenty-seventh's shape again on the **very next commit** —
    # #646's R1 where that was its R3, so a second **ruling** leaves this list and the first
    # repeat it has recorded. `the JVM's own property table` goes with
    # `Plugins ▸ Utilities ▸ ImageJ Properties`, and nothing of ij1 was transcribed for it
    # either: `JavaProperties.doFullDump` is **not** built, will not be, and the refusal
    # turned on four characters of the heading at `JavaProperties.java:183`.
    #
    # The list of shapes that have gone and not moved these three is a window, a listener
    # registry, a codec, a toolbar's slot arrays, a modal box, a rasteriser, a whole
    # language, an entropy coder, a drawing method, a demuxer and **two** decisions. What
    # the twenty-eighth adds is that the two decisions are not the same decision: #649's
    # stood in front of a **built** site and this one in front of a site that will never be
    # built, so *a ruling left the vocabulary* covers two different states of the thing
    # ruled about — and these three rows are untouched by either, which is the twelfth
    # distinct shape this number has reported with these three rows flat.
    # **7 -> 6 with [#655](https://github.com/aseeber/PyFiji/issues/655)**, which retired
    # `Menus.uninstallPlugin` and has nothing to do with this row.
    # **6 -> 5 with [#647](https://github.com/aseeber/PyFiji/issues/647)**, which retired
    # `ij.measure.ResultsTable.sort` and has nothing to do with this row either. That is a
    # **thirteenth** distinct shape with these three flat, and it is the first that is a
    # single statement of a class the port already had whole — the list above runs from a
    # window to a whole language and had no entry this small in it.
    # **5 -> 4 with Batch 6 (B6-7)**: retired `ij.gui.RoiProperties` via `OverlayCommands.options`.
    # **4 -> 2 with Batch 22 (B22-1/B22-2)**: retired `a plugins directory PyFiji may write into` (`Install... `) and `java.awt.print.PrinterJob` (`Print...`).
    # **2 -> 1 with Batch 23 (B23-1 / #650)**: retired `an overlay's label properties` (`Labels...`).
    # **1 -> 0 with PR #660 (#652)**: retired `a non-image top-level window` (`Threads`).
    assert len(cs.MECHANISM_NAMES) == 0


def test_the_three_rows_are_registered_at_the_paths_the_inventory_gives_them():
    """The labels are this submenu's, the classes are ij1's, and all three are `PlugInFrame`.

    Also the negative: `Analyze ▸ Tools` holds a `Sync Windows` two rows below
    `Synchronize Windows` and it is a Fiji plugin class rather than ij1's, so a module keying
    on the short name would claim a row this ticket does not own.
    """
    by_path = {r["path"]: r for r in INVENTORY}
    for label in OURS:
        row = by_path["Analyze > Tools > " + label]
        assert row["label"] == label
        assert row["klass"] == "ij.plugin.frame." + MODULES[label][2]
        assert row["iface"] == "PlugInFrame"
        assert row["super"] == "ij.plugin.frame.PlugInFrame"
        assert row["arg"] == ""
    other = by_path["Analyze > Tools > Sync Windows"]
    assert other["klass"] == "Sync_Windows"
    assert cs.kind_of(other) not in cs.IJ1_KINDS


# ===========================================================================
# 2. The six committed cells, and what each of them is worth
# ===========================================================================

@pytest.mark.parametrize("label", OURS)
def test_the_cell_is_the_same_on_both_specimens_and_moves_only_the_window(label):
    """An invariant-tier row measured on a 64x64x17 8-bit stack and a 96x64x16 16-bit one.

    The keys are the assertion. Two of the three move `wins` alone; the third moves `wins`
    and `roiman`, and §4a below is what that second key is.
    """
    row = EFFECTS[label]
    assert row["outcome"] == row["outcome_a"] == row["outcome_b"] == "OK"
    assert row["tier"] == "invariant"
    assert row["after_a"] == row["after_b"], label
    keys = {key for key, _ in cs.cell_keys(row["after_a"])}
    assert keys == ({"wins", SECOND_KEY} if label == MANAGER else {"wins"})


@pytest.mark.parametrize("label", OURS)
def test_the_window_name_in_wins_is_the_frames_title_and_not_the_rows_label(label):
    """`wins` gained exactly one name and it is `super(...)`'s argument.

    **The titles are read out of the pinned tree**, not off the module constants, so a
    constant that drifted from ij1 fails here rather than agreeing with itself.
    """
    module, _, stem = MODULES[label]
    row = EFFECTS[label]
    gained = dict(cs.cell_keys(row["after_a"]))["wins"]
    assert " wins=2 " in row["pre_a"]
    assert gained == "Results|" + module.WINDOW_TITLE
    source = "\n".join(java(stem)) if FRAMES.exists() else None
    if source is not None:
        assert '"' + module.WINDOW_TITLE + '"' in source
    assert (module.WINDOW_TITLE == label) is (label == SYNC)


def test_only_one_of_the_three_windows_is_named_what_its_row_is():
    """The finding §4 is named after, asserted as a count rather than three separate facts.

    A reading that took `wins` for *the row's own name appeared* would be right once in
    three, and one-in-three is what fails the day any of the three titles moves.
    """
    same = [label for label in OURS if MODULES[label][0].WINDOW_TITLE == label]
    assert same == [SYNC]


def test_the_second_key_is_the_roi_managers_static_and_it_says_which_branch_ran():
    """§4a. `roiman=none>0` is `RoiManager.java:99`'s `instance = this`, not the window.

    The `0` is `getCount()` on a live instance, so the constructor passed **both** early
    returns — and the second of them is `IJ.isMacro() && Interpreter.getBatchModeRoiManager()
    != null`, whose left conjunct is true under the harness's `IJ.run`. So one key of one cell
    decides a branch two calls down: had the batch-mode arm been taken, `:99` would not have
    run and the key would have stayed `none`.

    **The last two lines used to read *neither key is one `snapshot` produces* and half of
    that expired with [#537](https://github.com/aseeber/PyFiji/issues/537).** `roiman` is
    produced now, because the object it reads exists; `wins` is not and will not be, for
    the ruling `command_survey.PRODUCED` states. The two had been one clause in that
    constant's comment since it was written, and building the manager is what showed they
    were two — a missing object and a decision. `tests/test_roi_manager.py` is where the
    key is graded against this cell.
    """
    row = EFFECTS[MANAGER]
    terms = dict(cs.cell_keys(row["obs_a"]))
    assert terms[SECOND_KEY] == "none>0"
    assert dict(cs.cell_keys(row["after_a"]))[SECOND_KEY] == "0"
    assert row["obs_a"] == row["obs_b"]
    assert SECOND_KEY in cs.PRODUCED
    assert "wins" not in cs.PRODUCED


@pytest.mark.parametrize("label", OURS)
def test_the_committed_digest_is_the_cells_own_and_none_of_them_is_the_null_one(label):
    """§4b. `cell-reproducibility.tsv`'s digest re-derived from `command-effects.tsv`'s cell.

    `fingerprint` is `digest(outcome + NUL + obs)`, so this asserts the two committed assets
    agree with each other — and it is a derivation rather than three retyped hexadecimal
    strings. `reproduces=yes` is the second launch's own verdict beside it.
    """
    effects, again = EFFECTS[label], AGAIN[label]
    assert again["klass"] == effects["klass"]
    assert again["reproduces"] == "yes"
    # `fingerprint`'s own rule, with the effects file's per-specimen column names: that
    # function reads a run-two row, whose `obs` is one column rather than `obs_a`/`obs_b`.
    assert effects["obs_a"] == effects["obs_b"]
    assert again["run_one_digest"] == cr.digest(
        effects["outcome_a"] + "\x00" + effects["obs_a"])
    assert again["run_one_digest"] != NULL_DIGEST


def test_the_three_digests_are_distinct_because_the_cells_are_not_empty():
    """The contrast #316 drew from the other side: 61 rows of that file share the null digest
    and it says nothing about which row produced it. A window's name keeps these three apart.
    """
    ours = {AGAIN[label]["run_one_digest"] for label in OURS}
    assert len(ours) == 3
    shared = sum(1 for r in AGAIN.values() if r["run_one_digest"] == NULL_DIGEST)
    assert shared > len(ours)


# ===========================================================================
# 3. `Fitter` has no `instance` field, and eleven of its twelve siblings' branches are dead
# ===========================================================================

@needs_tree
def test_exactly_one_row_backing_frame_class_holds_no_instance_field():
    """§3, and the claim `docs/wayfinder/imagej1-ui-inventory.md` used to make about *each*.

    Derived over the committed inventory and the pinned tree together, so the population is
    whatever backs a row today rather than a list somebody kept.
    """
    without = [k for k in frame_classes()
               if first(java(k.rsplit(".", 1)[1]), INSTANCE_FIELD) is None]
    assert without == ["ij.plugin.frame.Fitter"]
    assert len(frame_classes()) == 13


@needs_tree
def test_the_four_statics_fitter_does_have_are_not_a_singleton():
    """The absence read the other way: the class has statics, and none of them is the field.

    A test that only asserted the regex found nothing would pass on a file that had been
    emptied. This names what is there instead.
    """
    field = re.compile(r"^\s*static\s+(?:final\s+)?[\w.<>\[\]]+\s+(\w+)\s*(?:=|;)")
    declared = [match.group(1) for match in
                (field.match(line) for line in java("Fitter")) if match]
    assert sorted(declared) == ["USER_DEFINED", "cf", "equation", "fitType"]
    assert fitter.USER_DEFINED == -1
    assert fitter.DEFAULT_EQUATION == "y = a + b*x + c*x*x"


@needs_tree
def test_every_instance_field_there_is_gets_assigned_below_the_first_super():
    """§3a. #316 read this for two classes; here it is every one of the twelve.

    `if (instance!=null) { WindowManager.toFront(instance); return; }` is dead where PyFiji
    stops, by a statement upstream rather than by a missing feature — and the generalisation
    is what makes `roi_manager` and `sync_windows` declare no `instance` at all.
    """
    for klass in frame_classes():
        lines = java(klass.rsplit(".", 1)[1])
        field = first(lines, INSTANCE_FIELD)
        if field is None:
            continue
        assign, opener = first(lines, INSTANCE_ASSIGN), first(lines, SUPER_CALL)
        assert opener is not None, klass
        assert assign is not None and assign > opener, klass
    assert (first(java("RoiManager"), INSTANCE_ASSIGN),
            first(java("RoiManager"), SUPER_CALL)) == (99, 88)
    assert (first(java("SyncWindows"), INSTANCE_ASSIGN),
            first(java("SyncWindows"), SUPER_CALL)) == (98, 92)


@needs_tree
def test_the_stopping_statement_is_the_first_one_of_each_constructor():
    """`super(title)` is where each module says it stops, read out of the tree.

    The sentence carries the citation, so this is `tools/line_citations.py`'s checkable shape
    made into an assertion: the cited line either holds that `super` or it does not.
    """
    expected = {CURVE: (42, '"Curve Fitter"'),
                MANAGER: (88, '"ROI Manager"'),
                SYNC: (92, "(s)")}
    for label, (line, argument) in expected.items():
        module, _, stem = MODULES[label]
        text = java(stem)[line - 1]
        assert SUPER_CALL.match(text), (label, text)
        assert argument in text, (label, text)
        if label in REFUSING:
            assert stem + ".java:" + str(line) in module.NOT_TRANSCRIBED_SENTENCE
    # `ROI Manager...` has no sentence to carry the citation since
    # [#537](https://github.com/aseeber/PyFiji/issues/537) and `Synchronize Windows` none
    # since [#547](https://github.com/aseeber/PyFiji/issues/547), so those two rows' half of
    # this claim moves to where the statement now is: each `run`'s own docstring, which cites
    # the constructor it transcribes. The `super` line is still asserted above for all three,
    # because that is the fact about ij1 and it does not depend on what PyFiji did.
    assert "RoiManager.java:87-103" in roi_manager.RoiManager.run.__doc__
    assert "SyncWindows.java:87-114" in sync_windows.SyncWindows.run.__doc__


@needs_tree
def test_the_three_classes_run_string_is_the_empty_one_they_inherit():
    """Why the constructor is the command: none of the three declares an entry method, so
    ij1's framework call lands on `PlugInFrame.run(String)`, which is `{}`.

    `macro_fork.no_entry_classes` derives the population and `empty_inherited_runs` reads the
    inherited body; both are asked here rather than restated.
    """
    no_entry = mf.no_entry_classes()
    for label in OURS:
        klass = "ij.plugin.frame." + MODULES[label][2]
        assert no_entry[klass] == "PlugInFrame", klass
    opens_at, is_empty = mf.empty_inherited_runs()["PlugInFrame"]
    assert is_empty and opens_at == 27


# ===========================================================================
# 4. The one mechanism in the vocabulary that is also a row
# ===========================================================================

def test_no_declared_mechanism_is_itself_a_menu_rows_backing_class_any_more():
    """§2's finding, **discharged** by [#537](https://github.com/aseeber/PyFiji/issues/537).

    The vocabulary is free text a human wrote per refusal; the inventory's `klass` column is
    generated. Intersecting them is what turned *"the ROI Manager is a special case"* into a
    count, and the count was **one** from #329 until #537 built the class. It is zero now,
    and that is a stronger reading than it looks: the special case was not a quirk of
    naming, it was a *two-step* — two rows waiting on a class whose own row waited on a
    third thing — and nothing in the queue could show it, because the queue ranks
    mechanisms and has no edges.

    The intersection is kept rather than deleted, because a ticket that files a future
    refusal under another row's backing class rebuilds the shape, and this is the only
    instrument that would notice.
    """
    backing = {r["klass"] for r in INVENTORY if r["klass"]}
    assert len(backing) == 609
    named = [name for name, _ in cs.MECHANISM_NAMES if name in backing]
    assert named == []
    manager_rows = [r["path"] for r in INVENTORY
                    if r["klass"] == "ij.plugin.frame." + "RoiManager"]
    assert manager_rows == ["Analyze > Tools > " + MANAGER]


def test_the_two_rows_that_were_waiting_on_this_class_run_with_it():
    """The other half of the two-step, discharged with it.

    `Image ▸ Overlay`'s pair named the class and this row named the window; three labels,
    two tables, one absence. All three run, and they did **not** leave one bucket — which is
    the arithmetic the ticket that pays a two-step owes, because the queue's own counts
    cannot show it.
    """
    live = cs.live_refusals()
    assert not any(cs.mechanism_named(sentence) == "ij.plugin.frame." + "RoiManager"
                   for sentence in live.values())
    for label in (MANAGER, "From ROI Manager", "To ROI Manager"):
        assert label not in live, label
        assert executer.is_built(executer.COMMANDS[label][0], label), label


def test_the_class_that_may_not_be_named_can_be_named_now():
    """The mechanical consequence that *was*, and why it has stopped being one.

    `mechanism_named` takes the first pattern that matches and the patterns are asserted
    disjoint over every live refusal, so while `ij.plugin.frame.RoiManager` was a declared
    mechanism this row's own sentence could not spell its own class — it would have been
    filed under the entry its two customers used. The constraint is gone with the entry,
    and what replaces the assertion is the fact that made it necessary: **no pattern in
    `MECHANISM_NAMES` matches the class's dotted name at all now**, so the next module that
    needs to write it may.

    `ij1/calibrator.py` and `generic_dialog.SAME_ROW_ABSENT` state the general rule from the
    other side and are unaffected; it is this one instance that expired.
    """
    dotted = "ij.plugin.frame." + "RoiManager"
    hits = [name for name, pattern in cs.MECHANISM_NAMES if re.search(pattern, dotted)]
    assert hits == []
    # And the row's own module says the class's name freely, where it could not before.
    assert dotted in roi_manager.__doc__


# ===========================================================================
# 5. Where each window remembers it was, and why no cell says so
# ===========================================================================

@needs_tree
def test_the_three_windows_remember_their_position_in_three_different_places():
    """§5. One reads a preference, one writes a static `Point`, one does neither.

    Read out of the tree per class, so this is three readings rather than a table.
    """
    manager, sync, fit = java("RoiManager"), java("SyncWindows"), java("Fitter")
    assert any("Prefs.saveLocation(LOC_KEY" in line for line in manager)
    assert any("Prefs.getLocation(LOC_KEY)" in line for line in manager)
    assert '"' + roi_manager.LOC_KEY + '"' in "\n".join(manager)
    assert any(re.match(r"^\s*location\s*=\s*getLocation\(\)\s*;", line) for line in sync)
    assert not any("Prefs.saveLocation" in line for line in sync)
    assert not any("Prefs.getLocation" in line or "Prefs.saveLocation" in line
                   for line in fit)
    assert any("GUI.centerOnImageJScreen(this)" in line for line in fit)


def test_the_managers_location_key_is_in_the_teams_file_where_line_widths_is_not():
    """#316's evidence inverted. `.line.loc`'s absence said `LineWidthAdjuster.close` had
    never run on that desktop; `.manager.loc`'s presence says this window has been shut there.

    And the cell still moves no `prefs` term, for `Line Width... `'s reason: `saveLocation` is
    inside `close()`, and a sweep records before it dismisses.
    """
    fixture = (ROOT / "docs" / "wayfinder" / "ij-prefs-fixture.txt").read_text(
        encoding="utf-8")
    assert "." + roi_manager.LOC_KEY + "=793,443" in fixture
    assert ".line.loc=" not in fixture
    assert "." + roi_manager.MULTI_CROP_DIR + "=" not in fixture
    for label in OURS:
        assert "prefs=" not in EFFECTS[label]["after_a"], label


# ===========================================================================
# 6. The fork table: 18, 1 and 0
# ===========================================================================

def test_the_roi_manager_is_the_fork_tables_largest_row_and_all_of_it_is_class_level():
    """§6. 18 sites over five families, the most of any row in that file.

    The maximum is derived over every row rather than asserted about this one, so a later
    re-take that gave some other row more would fail here instead of leaving a superlative
    standing.
    """
    def sites(row):
        return [] if row["sites"] == "-" else row["sites"].split("|")

    counts = {r["label"]: len(sites(r)) for r in FORKS.values()}
    assert counts[MANAGER] == 18
    assert counts[CURVE] == 1
    assert counts[SYNC] == 0
    assert max(counts.values()) == counts[MANAGER]
    assert sorted(counts.values())[-2] == 12
    mine = sites(FORKS[MANAGER])
    assert all(s.startswith("class-level:") for s in mine)
    assert set(FORKS[MANAGER]["families"].split("+")) == {
        "checkbox", "macro-running", "open-dialog", "save-dialog", "yes-no-cancel"}
    every = [s for r in FORKS.values() for s in sites(r)]
    assert sum(1 for s in every if s.startswith("class-level:")) == 18 + 10


def test_the_constructor_seed_reaches_none_of_them_and_the_pin_says_zero():
    """The tool's own reading beside the transcription's, and they agree.

    `macro_fork.CTOR_SEED_PRICE` was 14, then 11, and has been 0 since #226 took the seed:
    with the constructor seeded the walk reaches no fork-site method at all. A hand
    transcription that stops at `super("ROI Manager")` says the same thing from the other
    side, and the two readings did not consult each other.
    """
    assert mf.CTOR_SEED_PRICE == {"attributions": 0, "rows": 0, "classes": 0}
    assert mf.ctor_seed_price() == mf.CTOR_SEED_PRICE
    assert FORKS[SYNC]["verdict"] == "no fork site"
    assert FORKS[CURVE]["sites"] == "class-level:open-dialog@Fitter.open:206"


@needs_tree
def test_the_row_with_six_checkboxes_is_the_row_with_no_fork_site():
    """§6a. A frame's `java.awt.Checkbox` is not a dialog's `addCheckbox`.

    `macro_fork`'s `checkbox` family matches the `GenericDialog` call, whose `getNextBoolean`
    discards the widget's state under macro options. `SyncWindows` builds six checkboxes and
    none of them through that call, which is why the row with the most visible checkboxes in
    this submenu is the one with no fork at all.
    """
    lines = java("SyncWindows")
    made = re.compile(r'new Checkbox\("([^"]*)"\s*,\s*(true|false)\s*\)')
    built = [match.groups() for match in
             (made.search(line) for line in lines) if match]
    assert [(name, state == "true") for name, state in built] == \
        list(sync_windows.CONTROL_CHECKBOXES)
    assert sum(state for _, state in sync_windows.CONTROL_CHECKBOXES) == 5
    assert not any(".addCheckbox(" in line for line in lines)
    family = dict((name, pattern) for name, pattern, _, _ in mf.FAMILIES)["checkbox"]
    assert not any(re.search(family, line) for line in lines)
    # And the contrast: the manager's three are inside a real `GenericDialog`.
    manager = java("RoiManager")
    assert sum(1 for line in manager if ".addCheckbox(" in line) >= 3


# ===========================================================================
# 7. The sizes, and the reading they are the limit case of
# ===========================================================================

@needs_tree
def test_the_roi_manager_is_the_largest_class_backing_any_row_in_the_tree():
    """§1. 2,987 lines against `ij.plugin.AVI_Reader`'s 1,634, over the row-backing classes
    whose source the pinned tree holds.

    #301 found that pricing a row by its class's size gets the answer upside down, over four
    classes of 1244, 486, 209 and 191 lines. This is that reading's limit case: the biggest
    file in the population reaches statement one, and costs what the smallest does.
    """
    sizes = {}
    for row in INVENTORY:
        klass = row["klass"]
        if not klass.startswith("ij."):
            continue
        path = IJ1.parent / (klass.replace(".", "/") + ".java")
        if path.exists():
            sizes[klass] = len(path.read_text(encoding="utf-8",
                                              errors="replace").splitlines())
    assert len(sizes) == 155
    ranked = sorted(sizes.items(), key=lambda pair: -pair[1])
    assert ranked[0] == ("ij.plugin.frame.RoiManager", 2987)
    assert ranked[1][1] == 1634
    assert sizes["ij.plugin.frame.SyncWindows"] == 1208
    assert sizes["ij.plugin.frame.Fitter"] == 328
    assert sum(sizes["ij.plugin.frame." + MODULES[label][2]] for label in OURS) == 4523


@needs_tree
def test_the_declared_widget_constants_are_the_ones_the_tree_writes():
    """The handful of constants these three modules do declare, checked against the source.

    None of them is reached by a click — the point of declaring them is that a later reader
    finding them absent would have to guess whether that was a reading or an oversight
    (`line_width_adjuster.SLIDER_RANGE`'s rule) — so the tree is the only thing that can say
    whether they are right.
    """
    manager, sync, fit = java("RoiManager"), java("SyncWindows"), java("Fitter")
    # `BUTTONS = 11` counts grid cells: nine buttons and two checkboxes.
    assert any(re.search(r"BUTTONS\s*=\s*11\s*;", line) for line in manager)
    added = [line.split('"')[1] for line in manager
             if re.match(r"^\s*addButton\(\"", line)]
    assert len(added) == 8 and added == list(roi_manager.BUTTON_LABELS[:8])
    assert any("addButton(moreButtonLabel)" in line for line in manager)
    assert roi_manager.BUTTON_LABELS[8] == "More " + "»"
    assert len(roi_manager.BUTTON_LABELS) + 2 == roi_manager.BUTTONS
    assert any('"' + roi_manager.MULTI_CROP_DIR + '"' in line for line in manager)
    assert any(re.search(r"\brows\s*=\s*15\s*;", line) for line in manager)
    assert roi_manager.LIST_ROWS == 15
    # SyncWindows' two buttons and its cursor triple.
    for label in sync_windows.CONTROL_BUTTONS:
        assert any('new Button("' + label + '")' in line for line in sync)
    assert any(re.search(r"RSZ\s*=\s*16\s*;", line) for line in sync)
    assert (sync_windows.CURSOR_BOX, sync_windows.CURSOR_HALF,
            sync_windows.CURSOR_SCALE) == (16, 8, 3)
    # Fitter's one literal item and its demo data.
    assert any('"' + fitter.USER_DEFINED_ITEM + '"' in line for line in fit)
    assert len(fitter.DEMO_DATA) == 6
    assert [x for x, _ in fitter.DEMO_DATA] == [0, 1, 2, 3, 4, 5]
    assert [y for _, y in fitter.DEMO_DATA] == [0, .9, 4.5, 8, 18, 24]


@needs_tree
def test_sync_windows_is_one_of_four_classes_in_its_own_file():
    """The sibling-class shape #301 taught `mechanism_reach.Tree` to read.

    One class per path answered `None` for a class declared beside its neighbour, so the
    module's cited range is the class's extent and not the file's.
    """
    lines = java("SyncWindows")
    declared = [(number, line.split()[line.split().index("class") + 1])
                for number, line in enumerate(lines, start=1)
                if re.match(r"^(?:public\s+)?(?:abstract\s+)?class\s", line)]
    assert [name for _, name in declared] == [
        "SyncWindows", "DisplayChangeEvent", "IJEventMulticaster"]
    assert declared[0][0] == 33
    assert lines[1061].strip().startswith("}")
    assert len(lines) == 1208
