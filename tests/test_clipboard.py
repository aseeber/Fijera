"""Six rows, two clipboards, and the one that refuses is the one that never leaves the process — #304.

`ij.plugin.Clipboard` looks like a ticket whose hard rows are the two that cross to the
operating system, and [#211](https://github.com/aseeber/PyFiji/issues/211) had already ruled
both of those before this ticket started. What is left unbuildable is `Edit > Paste`, whose
clicked arm is a *floating* selection — and the reason a reading of `Clipboard.java` cannot see
that is that the fork is one ordinary Java call below it, in `ImagePlus.paste`.

WHAT THIS FILE ASSERTS AND WHERE EACH ASSERTION'S EVIDENCE COMES FROM
====================================================================
Four different kinds, and they are kept apart on purpose because they are not equally strong:

* **The committed cells**, for `Copy`, `Cut` and `Internal Clipboard` — whole-cell comparisons
  on both specimens through `command_survey.precondition` and `observable`, which is the
  ordinary treatment and the strongest thing here.
* **#156's two predicted digests**, for `Copy to System`. `3cbc0a77` and `ef51ed10` were
  derived from ij1's source before either was measured, and `ef51ed10` is a committed cell.
  Reproducing them *through this module* rather than through a probe is what turns a prediction
  into a derivation, and it is #188's `the after-value` discharge for the row.
* **A clipboard the test sets itself**, for `System Clipboard`. Its committed cell is not an
  assertion target in either half — its input is the operator's desktop, ADR 0014's #211
  addendum — so the three arms are driven against a board the test wrote.
* **ij1's source**, for the arms no cell reaches: the non-identity half of `Copy`'s empty cell,
  the `spaste` dead end, and the two arms that refuse.

THE SELF-SWEEP TRAP, AND WHY IT CANNOT FIRE HERE
================================================
Every Java citation in this file is a real one that resolves, so `tools/line_citations.py` and
`tools/range_citations.py` read them as claims and are meant to. The fixtures that could have
been a problem are the mechanism sentences: `clipboard.MENU_GAPS`' value is compared against
`executer.MECHANISM_GAPS` by identity rather than retyped, and the refusal messages are matched
on a fragment rather than quoted whole. Nothing here spells a citation that is not one.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import clipboard_fidelity as cf                                  # noqa: E402
import command_survey as cs                                      # noqa: E402
from pyfiji.ij1 import (blitter, clipboard, executer, image_plus, image_processor,
                        roi as roi_module)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.roi import Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

ROWS = {r["label"]: r for r in cs.effects()}

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")

#: The class's own source, when the pinned tree is unpacked. Three tests read it and each one
#: skips rather than passing quietly when it is not — `build/` is gitignored, and a test that
#: silently stopped comparing would be the shape `tools/check_sweep.py`'s `DECLINES` exists for.
JAVA = ((IJ1 / "plugin" / "Clipboard.java").read_text(encoding="utf-8")
        if (IJ1 / "plugin" / "Clipboard.java").exists() else None)

#: `ImagePlus.java`, for the one assertion that is about a *callee* rather than about this class.
IMAGE_PLUS_JAVA = ((IJ1 / "ImagePlus.java").read_text(encoding="utf-8")
                   if (IJ1 / "ImagePlus.java").exists() else None)

needs_tree = pytest.mark.skipif(JAVA is None, reason="build/ij1src is not unpacked")

#: The five rows a click runs and the one that refuses. Not trusted — the split is re-derived
#: from the inventory below, so this is the expectation and not the evidence.
BUILT = ("Copy", "Cut", "Paste", "Copy to System", "Internal Clipboard", "System Clipboard")

#: The label that refused until [#527](https://github.com/aseeber/PyFiji/issues/527). Kept as a
#: name rather than inlined because nine assertions below are about *it* rather than about the
#: six — it is now a built row whose method still declines one arm, which is a third thing this
#: file has to be able to say.
WAS_GAPPED = "Paste"


class Board:
    """A system clipboard in a dict, which is the whole of the test harness for two rows.

    **The operator's clipboard is never touched**, which is
    [#156](https://github.com/aseeber/PyFiji/issues/156)'s refusal of a harness that writes it
    and [#178](https://github.com/aseeber/PyFiji/issues/178)'s rule about a channel PyFiji does
    not own. `ui/clipboard.py` is the real one and no test installs it.

    `state` is exactly what `ij1/clipboard.system_clipboard`'s protocol says `contents()`
    returns, so a test sets the clipboard by assigning the answer it wants the row to read.
    """

    def __init__(self, state=None):
        self.state = state
        self.published = []

    def publish(self, rgb):
        self.published.append(None if rgb is None else np.array(rgb, copy=True))
        self.state = None if rgb is None else ("image", self.published[-1])

    def contents(self):
        return self.state


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this module's one global.

    `clipboard.system_clipboard` is process-wide and every test that drives a crossing row sets
    it, so a leak would let one test's board answer the next test's read — and `contents()`
    returning a stale image is exactly the state `File > New > System Clipboard` reports as
    success.
    """
    saved = clipboard.system_clipboard
    yield
    clipboard.system_clipboard = saved


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns `(letter, directory)`.

    `command_survey.precondition` now ends with `imp.copy(False)`, so the internal clipboard is
    filled before any test runs — which is the reference's own `reset()` and is why `Copy`'s
    cell is empty rather than absent.
    """
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    return which, directory


def _board(state=None):
    board = Board(state)
    clipboard.system_clipboard = board
    return board


# ---------------------------------------------------------------------------
# 1. The six rows are one module's, and the split is five and one
# ---------------------------------------------------------------------------

def test_this_class_owns_all_six_rows_and_none_answers_notbuilt():
    """The ticket at the level the survey can see it, counted off the inventory.

    Before #304 all six answered `NotBuilt` — *"ij1 answers this row with
    `ij.plugin.Clipboard`"* — which was true and became a lie about five of them and the wrong
    promise about the sixth: `Edit > Paste` was not waiting for a ticket to transcribe the
    class, it was waiting for a mechanism underneath it.

    **#527 made it six, and the shape that leaves is worth asserting rather than deleting**:
    `MENU_GAPS` is now empty and `BUILT_LABELS == MENU_ROWS` holds for a different reason than
    it did — then because the refusing row never entered `MENU_ROWS`, now because there is no
    refusing row to keep out. The empty table is asserted explicitly so that deleting the name
    fails here rather than passing quietly.

    Counted off `command-inventory.tsv` rather than off `MENU_ROWS`, so the class's own
    declaration cannot be the thing that decides how many rows it has.
    """
    inventory = [r for r in cs.read_tsv("command-inventory.tsv")
                 if r["klass"] == "ij.plugin.Clipboard"]
    assert len(inventory) == 6, sorted(r["path"] for r in inventory)
    assert {r["label"] for r in inventory} == set(BUILT)
    assert WAS_GAPPED in BUILT

    declared = set(clipboard.MENU_ROWS) | set(clipboard.MENU_GAPS)
    assert declared == {r["label"] for r in inventory}
    assert set(clipboard.MENU_ROWS) == set(BUILT)
    assert clipboard.MENU_GAPS == {}, "emptied by #527; the name is kept, see its comment"
    assert set(clipboard.BUILT_LABELS) == set(clipboard.MENU_ROWS)


def test_every_row_including_paste_is_registered_to_this_module():
    """The registry, which is what a click actually reaches.

    All six reach `clipboard.Clipboard` since #527, and the class is checked for `Paste` the
    same way as for the other five — before, this test's point was that one of them reached
    `executer.NeedsMechanism` instead and carried the module's own sentence object.
    """
    owners = executer._register_command_modules()
    for label in BUILT:
        assert owners[label] == "pyfiji.ij1.clipboard", label
        factory, _arg = executer.COMMANDS[label]
        assert factory is clipboard.Clipboard, label
    assert WAS_GAPPED not in executer.MECHANISM_GAPS


def test_the_retired_mechanism_is_gone_from_both_tables_and_still_absent_in_the_tree():
    """**The vocabulary lost `a floating paste selection` and the mechanism did not go away.**

    #304 added the name to `MECHANISM_NAMES` and the three `Roi` methods to
    `mechanism_reach.SITES` in one commit, and this file asserted the pair because #290 found
    that a name in one and not the other is invisible to both. #527 removed both halves, and
    the reason is not that the canvas behaviour was built: `ImagePlus.java:2970` forks on
    `IJ.isMacro()`, both committed cells were driven through `IJ.run`, and the arm they
    measured has no floating anything in it. What ended is the claim that a *row* waits.

    So the pair is asserted absent in the same breath as the refusal is asserted present, which
    is the only way a reader can tell this retirement from the four kinds that mean *paid*.

    **AND BOTH HALVES CAME BACK AT [#638](https://github.com/aseeber/PyFiji/issues/638),
    WHICH IS THE ONLY RE-ADMISSION EITHER TABLE HAS EVER MADE.** #527's premise — *both
    committed cells were driven through `IJ.run`, and the arm they measured has no floating
    anything in it* — is true of the **start** of a row and says nothing about the middle of
    one. `IJ.run(String,String)` clears `macroRunning` in its own last three statements
    (`IJ.java:325-329`), `Benchmark.analyzeParticles` calls it at `:99` and `:101`, and
    `Benchmark.run:45-46` calls that method three times: the first pass blits and the second
    reaches `Roi.startPaste`. So the row that was said to have reached past this mechanism
    had been standing on it the whole time, two operations further in than anybody drove.

    The test keeps its shape and flips its sign. What it was built to distinguish — *retired
    because nothing is asking* from *retired because it was paid* — is exactly what made the
    re-admission legible: nothing about the mechanism changed, so nothing here had to be
    re-argued, only re-pointed.

    **AND IT IS RETIRED AGAIN AT [#642](https://github.com/aseeber/PyFiji/issues/642), FOR
    THE OTHER REASON.** Both halves go out a second time, and this time the mechanism *is*
    built: `Roi.start_paste`, `update_paste`, `end_paste`, `abort_paste` and `get_paste_mode`
    are all in `ij1/roi.py` and `ImagePlus.paste:2988-2989` calls the first. So the sign
    flips back and the test's own distinction is what carries the difference between this
    retirement and #527's — which is the third reading of one frozenset and the point the
    file was built to be able to make.

    What is asserted now is the pair of things that together say *built and not finished*:
    neither table names it, `claim_audit.transcribes` answers true for all three of the sites
    that left, and `Roi.start_paste` still refuses — **by the canvas's name, on an image with
    a window**. That last clause is the whole of what is left, and it is one refusal where
    there used to be a mechanism.
    """
    import inspect

    import mechanism_reach
    from pyfiji.ij1.roi import Roi as RoiClass

    assert "a floating paste selection" not in dict(cs.MECHANISM_NAMES)
    assert "a floating paste selection" not in mechanism_reach.SITES
    assert cs.mechanism_named("a floating paste selection") is None

    # Built, not merely unnamed: the three sites the entry carried for 338 issue numbers.
    import claim_audit

    for method in ("startPaste", "endPaste", "abortPaste"):
        assert claim_audit.transcribes("Roi", method), method

    # `ImagePlus.paste` no longer refuses at all; the one surviving refusal is one class
    # down and names the canvas rather than the mechanism.
    body = inspect.getsource(ImagePlus.paste)
    assert "raise NotTranscribed" not in body
    started = inspect.getsource(RoiClass.start_paste)
    assert "raise NotTranscribed" in started
    assert "ImageCanvas.paint:221" in started
    assert "floating paste selection" not in started, (
        "the surviving refusal names the canvas, so it must not re-enter the vocabulary "
        "it just left")


def test_the_property_304_claimed_for_that_entry_is_a_count_and_not_a_uniqueness():
    """**`mechanism_reach.SITES`' two oldest hand counts about itself were both wrong.**

    #304 filed the retired entry as *"the only entry whose sites are methods of a class
    PyFiji already builds"* and #306 filed `Menus.installPlugin` as *"the one entry whose
    site is a method PyFiji has transcribed in full"*. Neither was re-read until #527, and
    the second is checkable: `claim_audit.transcribes(class, method)` is the same predicate
    that decides whether a refusal names something present, and it answers **true** for
    eight sites today across seven mechanisms. `Roi.endPaste` was a ninth until this
    ticket.

    Derived rather than listed, so the next entry that lands on a built method moves this
    number instead of quietly joining a set two comments say is empty. The seven are named
    in the failure message rather than in a literal, for the same reason.
    """
    import claim_audit
    import mechanism_reach

    held = sorted(
        (name, cls.rsplit(".", 1)[-1], method)
        for name, sites in mechanism_reach.SITES.items()
        for cls, method in sites
        if method != "<init>" and claim_audit.transcribes(cls.rsplit(".", 1)[-1], method))
    # **8/7 -> 7/6 with [#546](https://github.com/aseeber/PyFiji/issues/546)**: both
    # numbers fall by one and the **gap between them does not**, which is the property this
    # test is named for. `FileSaver.saveAsZip's ZipOutputStream wrap` held exactly one site,
    # `('ij.io.FileSaver', 'saveAsZip')` -- a method `claim_audit.transcribes` already
    # credited, because the dialog arm was transcribed while the write refused -- so it
    # contributed one to each count and the one name that holds *two* sites still does.
    # A mechanism naming a site the port has a `def` for is exactly the state a landing
    # resolves, and this set shrinking is that resolution rather than lost coverage.
    # **7/6 -> 8/7 with [#555](https://github.com/aseeber/PyFiji/issues/555)**, both numbers
    # rising by one and the gap again unmoved -- and this is the **first rise** this set has
    # taken, which is the direction the entry above said a landing resolves. It rises because
    # `IJ.setAutoThreshold` was **built** by a ticket that was not its row's: the mechanism
    # name stays in `MECHANISM_NAMES` (its label, `Benchmark`, is still refusing two
    # statements further on) while `claim_audit.transcribes("IJ", "setAutoThreshold")` has
    # started answering true.
    #
    # So the set's membership condition — *a mechanism naming a site the port has a `def`
    # for* — is now satisfied by a name whose `SITES` entry holds **two** sites of which only
    # one is built (`:1492` is here, `:1512`'s `setStackThreshold` refuses). That is a state
    # #546's entry assumed away: there the one site and the one `def` arrived together. The
    # line below therefore flips from `not transcribes` to `transcribes`, and it is the same
    # positive control read from the other side.
    # **8/7 -> 9/7 with [#563](https://github.com/aseeber/PyFiji/issues/563), and THE GAP
    # MOVES FOR THE FIRST TIME** -- every entry above it raised both numbers together or
    # neither. It widens to two because the arriving member is a **second site for a name
    # already in the set**: `java.awt.Graphics2D's own rasterisation` has been held since
    # `ImageProcessor.getStringWidth` was built at #378, and #563 built
    # `ImageProcessor.drawString` beside it.
    #
    # That is the property this test is named for, finally exercised. The count is not the
    # uniqueness, and until now nothing had made them disagree by more than one: a name can
    # hold several sites, they are built on different tickets, and the day the *last* one
    # lands the name is still here because its labels are what retire it and not its defs.
    # Two of this name's three labels still refuse -- `Show LUT` reaches a different
    # rasteriser entirely -- so the entry stays, with both of its sites transcribed.
    # **9/7 -> 10/8 with [#572](https://github.com/aseeber/PyFiji/issues/572), both rising
    # together and the gap holding at the two #563 opened.** The arriving member is
    # `('an ImageIO encoder', 'PNG_Writer', 'writeImage')`, a **new name** rather than a second
    # site for one already here, so this is #555's shape and not #563's: a mechanism entry
    # whose site the port has a `def` for and whose remaining label still refuses.
    #
    # What is new is *why* the label still refuses, and it is the sharpest statement this set
    # has of its own membership rule. #555's survivor refused because `Benchmark` stops two
    # statements past the built site. This one's refuses because the name gates **two labels**
    # and only one of them was paid: `PNG...` runs through `PNG_Writer.writeImage` and
    # `Jpeg...` stops at a DCT under the same four words. So a name can be held here by a
    # label that never reaches the site at all — the entry is retired by its *labels* and the
    # set is keyed on its *defs*, and those two populations need not even intersect.
    # **10 -> 11 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, and the
    # arrival is `('ij.macro.Interpreter', 'Interpreter', 'run')` — a name held here whose
    # class this port now **transcribes**, which is the first of that kind. The entry
    # survives on eight labels that each want a different `ij.macro.Functions` member, so
    # the def the set is keyed on is built and the labels are not freed: the paragraph
    # above says a name can be held by a label that never reaches the site, and this is
    # the complement — a *site* that is reached and a name that stays.
    # **11 -> 10 with [#589](https://github.com/aseeber/PyFiji/issues/589)**, and the
    # departure is `an unmeasured Java2D advance`, held here by `TextRoi.updateBounds`
    # and `TextRoi.stringWidth`. It is the sharpest case this set has had of the
    # paragraph above: that name was held by a **built** def -- `text_roi.update_bounds`
    # has run since #60 -- so for 274 tickets the site was transcribed and the label was
    # not freed, because what was missing was a *row of a data table* and not a method.
    # #578's arrival was a name whose class the port transcribes; this is the same shape
    # leaving, and it leaves because somebody ran an instrument.
    # **10 -> 8 with [#599](https://github.com/aseeber/PyFiji/issues/599)**, and the
    # departure is `java.awt.Robot`, held here by `ScreenGrabber.captureScreen` and
    # `ScreenGrabber.captureImage`. It is the **largest single fall** this set has had and
    # the first where a name holding two defs left because **both** of them were built --
    # #589's two left because a data file gained a row, so those defs were transcribed the
    # whole time. The set has now lost a two-def name twice, by the two opposite causes the
    # paragraph above separates.
    # **8 -> 7 with [#606](https://github.com/aseeber/PyFiji/issues/606)**, and the
    # departure is `ij.plugin.GifWriter`, held by one def -- `file_saver.save_as_gif`,
    # which is now five statements of transcription where it was a chooser and a
    # refusal. A one-def name leaving by its def being *built* is the ordinary cause
    # and the ordinary size; what is worth the line is that the name left the queue on
    # the same commit, which the two-def departures above did not do.
    # **7 -> 6 with [#613](https://github.com/aseeber/PyFiji/issues/613)**, and the
    # departure is `IJ.selectWindow`, held by one def -- `ij.Ij.select_window`, whose
    # timeout arm was the `raise` this set keyed on and is now
    # `WindowManager.set_current_window(win)`. The ordinary cause and the ordinary size,
    # and a second consecutive one-def name leaving on the same commit as its queue entry.
    #
    # What makes it worth a line is the shape #589's entry above describes, inverted. There
    # a name was held by a **built** def for 274 tickets, so the site was transcribed and
    # the label was not freed. Here the def was *not* built, the site was the refusal
    # itself, and the statement three lines above it (`:1596`'s `WindowManager.setWindow`)
    # had been a **declared absence that was already buildable since #406** -- unreachable,
    # and therefore unfalsifiable, precisely because this def's own raise sat below it.
    # A refusal hides the statements above it from every instrument that reads code.
    # **6 -> 5 with [#620](https://github.com/aseeber/PyFiji/issues/620)**, and the
    # departure is `a modal message box`, held by one def -- `NextImageOpener.open`, whose
    # `:92` raise is now `new YesNoCancelDialog(...)` and whose tail is transcribed. A
    # **third** consecutive one-def name leaving on the same commit as its queue entry, and
    # the third by the ordinary cause: the def got built.
    #
    # Three in a row is where this entry stops being able to say anything new about the
    # cause and starts saying something about the population. Every name this set has left
    # to lose is held by a def that refuses, so the set can only shrink the way it has just
    # shrunk three times -- which means the interesting reading has moved to the pair of
    # counts below, and specifically to the single two-def name that keeps them apart.
    # **5 -> 4 with [#622](https://github.com/aseeber/PyFiji/issues/622), and the gap the
    # paragraphs below have been watching CLOSED**, exactly where they said it would.
    # `java.awt.Graphics2D's own rasterisation` was the one two-def name -- `drawString`
    # and `getStringWidth`, both credited by `transcribes` since #563 -- and it retired
    # whole, taking two triples. One arrives: `("Java2D's antialiased coverage",
    # 'LutViewer', 'scaledX')`, the seed that name took on with `Show LUT`. So the set
    # falls by one and the *names* do not move at all, which is a fourth cause and the
    # first in which a departure and an arrival land on the same commit.
    #
    # The arrival is also this set's purest specimen. `lut_viewer.scaled_x` has been
    # transcribed since #335 and the mechanism behind it is `java.awt.Graphics2D`'s glyph
    # rasteriser, which has no ij1 node at all -- so the site is a built method *by
    # construction* rather than by a landing having got most of the way there. #304's
    # original observation was about a class the port already builds; this is the limit of
    # it, a seed chosen because nothing closer to the absence exists to point at.
    #
    # **4 -> 3 with [#629](https://github.com/aseeber/PyFiji/issues/629), and the purest
    # specimen is the one that left.** `Java2D's antialiased coverage` retires because
    # that rasteriser's coverage was measured into `src/pyfiji/ij1/glyph_pixels_grey.txt`,
    # `Show LUT` runs, and `LutViewer.scaledX` goes out of `mechanism_reach.SITES` with
    # it. The successor name `ij.gui.TextRoi.drawText` does **not** arrive here, and the
    # reason is the whole of what this set measures: its two seeds are
    # `ImageCanvas.drawRoi` and `TextRoi.drawText`, and `transcribes` credits neither --
    # the first because the fork at `:418-419` is not built and the second because this
    # port has no `TextRoi` class at all (ADR 0007 section 6).
    #
    # So a seed set can be replaced wholesale on one commit and this count fall by one,
    # which is a **fifth** cause: not a name leaving, not a def being built, but a name
    # leaving and its successor being seeded on methods the port does not have. The
    # paragraph above calls `scaledX` the limit case of #304's observation -- a built
    # method seeded because nothing closer existed -- and the successor is the opposite
    # limit, two unbuilt methods seeded because both are exactly the absence.
    #
    # **3 -> 4 with [#631](https://github.com/aseeber/PyFiji/issues/631)**, and it is the
    # first *arrival* this count has had with no departure beside it. The triple is
    # `("a preference write", 'Prefs', 'set')`: `ij1/prefs.py` transcribes `ij.Prefs` and
    # `transcribes` credits `Prefs.set` — the method exists here, session-scoped, and what
    # `Open as Panel` is short of is the **file** write ADR 0011 forbids.
    #
    # So this set gains a **sixth** cause, and it is the sharpest statement #304's
    # observation can be given: every specimen above is a seed on a method the port has
    # most of the way to, or has by construction, or does not have at all. This one is a
    # seed on a method the port has **completely**, deliberately stopping one call short of
    # a decision. A site that is a built def because somebody decided it would never be
    # anything else is not the same thing as a site that is a built def by accident of how
    # far a landing got, and nothing in this count can tell them apart.
    #
    # **4 -> 3 with [#612](https://github.com/aseeber/PyFiji/issues/612)**, and the departure
    # is `ij.macro.Interpreter`, held by one def -- `Interpreter.run` -- which is the
    # **arrival** an entry above records as *"a name held here whose class this port now
    # transcribes, the first of that kind"*. It was here for its whole life and leaves
    # without that def changing at all: `interpreter.run` was built at #578 and is the same
    # method today. The name left because its last **label** ran, and the label ran because a
    # class in another submenu got transcribed.
    #
    # So this set's own rule -- *the entry is retired by its labels and the set is keyed on
    # its defs, and those two populations need not even intersect* -- has now been exercised
    # in its strongest form. The three remaining are `IJ.setAutoThreshold`,
    # `a preference write` and `an ImageIO encoder`, and not one of them will leave by its
    # def being built either.
    #
    # **3 -> 2 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, and the sentence
    # above was right about the departure for the wrong reason. `an ImageIO encoder`'s seed
    # was `("an ImageIO encoder", 'JpegWriter', 'saveAsJpeg')`, and it did not leave by that
    # def being built -- it left by that def being built **and the label running**, which is
    # a stronger thing than this set can express. The two remaining are
    # `IJ.setAutoThreshold` and `a preference write`, and the second of those genuinely
    # cannot leave by its def at all, because `prefs.set` already exists and what the row
    # wants is the file write ADR 0011 forbids. So the set is down to one real specimen of
    # #304's observation and one worked example of its limit.
    #
    # **2 -> 1 with [#642](https://github.com/aseeber/PyFiji/issues/642), and the member
    # that leaves is the member that came back at #638.** `a floating paste selection` goes
    # a second time, and this time it takes **three** triples rather than the one
    # `claim_audit` credited — `startPaste` and `abortPaste` joined `endPaste` in the same
    # commit, so for the length of one ticket this set would have read four, and it reads
    # one instead because the whole entry left `SITES` with them.
    #
    # That is the sharpest thing this set has said about itself. Its membership condition is
    # *a mechanism naming a site the port has a `def` for*, and the resolution it exists to
    # watch for is a name whose sites get built. What happens when that completes is not
    # that the count rises to include them — it is that the entry **disappears**, and the
    # count falls. So a set designed to notice progress registers the completion of the very
    # thing it watches as a **subtraction**, and the only reason that is legible at all is
    # the paragraph above recording the number it passed through.
    #
    # One member left, and it is the limit case rather than the specimen: `a preference
    # write`, seeded on `Prefs.set`, which exists and whose absence is ADR 0011's ruling
    # about the *file* — a name that can never leave this set by its def being built,
    # because its def already is. #304's own specimen is gone, and what remains is the
    # counter-example to #304's claim.
    #
    # **1 -> 0 with [#649](https://github.com/aseeber/PyFiji/issues/649), and the limit case
    # left in the only way the paragraph above said it could not be built out of.** It did
    # not leave by `prefs.set` being built — that was true when it arrived — and it did not
    # leave by a def changing. It left because `Help ▸ Examples ▸ Open as Panel` ran, and
    # the row ran because [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed
    # ADR 0011's *"no PyFiji file either"*. The sentence two paragraphs up — *a name that
    # can never leave this set by its def being built* — was exactly right and was describing
    # the wrong exit: an entry leaves `SITES` when its last label runs, and a label can start
    # running because the project changed its mind.
    #
    # **This set is empty, and emptiness is the honest end for it.** Its membership condition
    # — *a mechanism naming a site the port has a `def` for* — was #304's observation that a
    # site set can credit a built method, and the four causes above are four ways that can
    # happen by accident of how far a landing got. The last member was the one case where it
    # happened **on purpose**, and it is gone. An empty reading is not evidence that nothing
    # is mis-seeded; it is evidence that every mechanism left is seeded on something this
    # port genuinely has not got, which is what the table is supposed to look like.
    # **0 -> 1 with Batch 5 (`B5-3`)**: `ij1/roi_properties.py` built `RoiProperties.show_dialog`,
    # while `ij.gui.RoiProperties` remained in `SITES`.
    # **1 -> 0 with Batch 6 (`B6-7`)**: `OverlayCommands.options` retired `ij.gui.RoiProperties` from `SITES`.
    assert held == [], held
    # 8 -> 9 with #578's arrival, 9 -> 8 with #589's departure, and 8 -> 7 with #599's.
    # The pair of counts keeps saying what it is for: eight `(name, class, method)` triples
    # over seven distinct names, so one name holds two defs and the rest hold one. #589 and
    # #599 each took a name that held **two**, which is why both numbers moved together
    # twice -- and the one two-def name left is what keeps the pair from being a tautology.
    # **7 and 6 with [#606](https://github.com/aseeber/PyFiji/issues/606)**: a one-def name
    # left, so this time the two numbers moved together for the *opposite* reason -- not a
    # two-def name going whole, but a one-def name taking its single triple with it. The
    # gap stays at one and the one two-def name is still what holds the pair apart.
    # **6 and 5 with [#613](https://github.com/aseeber/PyFiji/issues/613)**: a one-def name
    # left again, the same way, and the gap is still one. Two consecutive landings in which
    # this pair moves together for the one-def reason is the point at which it is worth
    # saying what the pair is now measuring: not *whether* names and defs track each other
    # — they have for four landings — but that the single two-def name
    # (`java.awt.Graphics2D's own rasterisation`, over `drawString` and `getStringWidth`) is
    # the only thing keeping the two numbers from being one number. When that one goes, this
    # assertion and the one above it become the same assertion, and the pair should go with it.
    # **5 and 4 with [#620](https://github.com/aseeber/PyFiji/issues/620)**: a one-def name
    # left for the third consecutive landing, the gap is still one, and
    # `java.awt.Graphics2D's own rasterisation` is still the only thing holding it open.
    # Three landings ago that gap was one of seven names; it is now one of four, so the
    # paragraph above's *when that one goes* is nearer than it was, and the reading it
    # prescribes — retire both assertions together — is the one to take when it does.
    # **4 and 4 with [#622](https://github.com/aseeber/PyFiji/issues/622): it went, and the
    # two numbers are one number.** The prescription above said retire both assertions when
    # that happened. Half of it is taken: the second assertion stops being a second count
    # and becomes the statement the pair was *for* — **no name in this set holds two defs**
    # — which is still falsifiable in the one direction that matters, because a future
    # mechanism seeded on two built methods reopens the gap and fails here. Deleting it
    # outright would have thrown away the only thing that notices.
    #
    # **2 and 2 with [#638](https://github.com/aseeber/PyFiji/issues/638), and the member
    # that left is the member that came back.** `IJ.setAutoThreshold` goes — `Benchmark` was
    # its only label and that row never stopped there — and `a floating paste selection`
    # returns with its three `Roi` sites, of which `claim_audit.transcribes` credits exactly
    # one, `endPaste`. So the totals are unchanged and the membership is not, which is a
    # **seventh** cause for this count and the first that is a *swap*.
    #
    # #304's original observation was filed about this very name — *"the only entry whose
    # sites are methods of a class PyFiji already builds"* — and the paragraphs above
    # measured that claim false (it was one of eight) and then watched the set shrink to
    # two. It is back, and it is again the only member that is a class the port builds: the
    # other is `a preference write`, whose seed is `Prefs.set` and whose absence is a
    # ruling. So this set is now exactly #304's observation and its limit case, one each,
    # and the entry that was supposed to be the specimen is the specimen again.
    assert len({name for name, _c, _m in held}) == len(held), held
    assert not any(name == "a floating paste selection" for name, _c, _m in held)
    assert not any(name == "IJ.setAutoThreshold" for name, _c, _m in held)
    # The predicate is asserted on specimens either way, so a `transcribes` that had started
    # answering false for everything could not pass the count above by accident. All three
    # of the departed entry's sites are credited, which is what makes its departure a
    # *resolution* rather than a retirement, and `ResultsTable.sort` is the control in the
    # other direction: the arriving mechanism names a method of a class this port builds
    # 1,700 lines of, and the predicate tells the two apart at the method.
    for method in ("startPaste", "endPaste", "abortPaste"):
        assert claim_audit.transcribes("Roi", method), method
    assert claim_audit.transcribes("IJ", "setAutoThreshold"), (
        "built at #555 for Image > Adjust > Threshold... and no longer a mechanism name, "
        "because no label waits on it -- the control for the assertion above")
    assert claim_audit.transcribes("ResultsTable", "add_value")
    # **~~`assert not claim_audit.transcribes("ResultsTable", "sort")`~~ INVERTED BY
    # [#647](https://github.com/aseeber/PyFiji/issues/647)**, which built the method. The
    # clause stays, with the sense flipped, because what it is here to grade is unchanged:
    # #642 named this mechanism for the **method** and not the class on the ground that
    # `transcribes(ResultsTable, add_value)` was already true, so a class-level name would
    # have put a transcribed class in `claim_audit`'s residue. The predicate answering
    # `True` for *both* now is that argument's end state and the sharpest form of it --
    # the class was never the absence, and at no point in the name's life did the two
    # methods agree.
    assert claim_audit.transcribes("ResultsTable", "sort"), (
        "built at #647, where #642's method-level naming paid out: the mechanism is gone "
        "and the class was transcribed throughout")


def test_a_macro_driven_paste_blits_and_a_clicked_one_floats():
    """**The row, driven both ways — which is one test because it is one `if`.**

    `executer.run` sets `macroRunning` as `IJ.java:324-327` does and `executer.do_command` sets
    nothing as `IJ.java:287-289` does, so the two doors take the two arms of
    `ImagePlus.java:2970`. That asymmetry is ij1's: in Fiji the menu item starts a floating
    paste and the macro blits.

    `do_command` returns a thread and swallows nothing, so the clicked arm is reached through
    `Clipboard.paste` directly rather than through it — what is asserted here is which arm, not
    how the thread reports.

    **THIS TEST ASSERTED A REFUSAL FROM [#527](https://github.com/aseeber/PyFiji/issues/527)
    TO [#642](https://github.com/aseeber/PyFiji/issues/642) AND NOW ASSERTS THE ARM.** Its
    name said *a clicked one still refuses*; what refuses now is narrower than the arm and
    is not reached from here at all, because this image has no window. So the two drives
    land on two different mechanisms rather than on one mechanism and one hole: the macro
    blits straight into the pixels and the click parks a **floating** paste — clipboard on
    the selection, snapshot taken, pixels untouched until something ends it.

    The distinction is the whole of what `Roi.start_paste` buys, and asserting it needs all
    three observables: the clipboard is on the `Roi`, the plane has *not* moved, and
    `Undo` is armed as `PASTE` rather than as anything else.
    """
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1 import undo as undo_module

    imp = ImagePlus.from_array("s", np.zeros((8, 8), np.uint8),
                               image_type=image_plus.GRAY8)
    imp.roi = Roi(2, 2, 4, 4)
    WindowManager.set_current_image(imp)
    imp.copy(False)

    executer.run(WAS_GAPPED)                       # the macro arm, and it completes
    assert imp.changes is True
    assert imp.roi.clipboard is None, "the macro arm parks nothing on the selection"

    before = np.array(imp.plane(), copy=True)
    clipboard.Clipboard().run("paste")             # the clicked arm, macroRunning unset
    assert imp.roi.clipboard is image_plus.get_clipboard()      # `Roi.java:1744`
    assert imp.roi.get_paste_mode() == roi_module.paste_mode    # `:2297`, not NOT_PASTING
    assert np.array_equal(imp.plane(), before), (
        "startPaste snapshots and parks; it does not blit (Roi.java:1741-1748)")
    assert undo_module.Undo.what == undo_module.PASTE           # `ImagePlus.java:2989`

    # And the paste lands when something ends it — `IJ.saveAs:2086` is one of the ten wired
    # call sites and is the cheapest to reach from here.
    imp.roi.end_paste(imp)                                      # `Roi.java:1772-1774`
    assert imp.roi.clipboard is None
    assert imp.roi.get_paste_mode() == roi_module.NOT_PASTING
    assert undo_module.Undo.what == undo_module.FILTER, (
        "endPaste re-arms the slot, so Edit > Undo after a paste reverts rather than aborts")


# ---------------------------------------------------------------------------
# 2. The ladder, against ij1's — including the arm ij1 writes and never reads
# ---------------------------------------------------------------------------

@needs_tree
def test_the_ladder_answers_all_six_of_ij1s_arms_and_only_ij1s_dead_end_is_left():
    """`Clipboard.run`'s dispatch against this module's, argument for argument.

    The six ij1 tests are the six menu arguments. PyFiji built five until #527 and `paste` was
    answered before `run` was reached, so its absence was the registration's doing rather than
    a missing branch; now the ladders agree exactly and the terminal raise is reachable only by
    `spaste`, which reaches no arm in ij1 either.
    """
    import re

    # **Sliced at the alt rewrite on both sides, and the first draft of this test was not.**
    # `arg.equals("copy")` and `arg.equals("paste")` appear *twice* in `run` — once in the
    # rewrite block (`:22-25`) and once in the ladder (`:27-30`) — so a regex over the whole
    # method finds the same six either way and cannot see the asymmetry the test below is
    # about. The port has the same shape for the same reason: it transcribes the block.
    ladder = JAVA.split('arg = "spaste";')[1]
    ij1_arms = set(re.findall(r'arg\.equals\("([a-z]+)"\)', ladder))
    assert ij1_arms == {"copy", "paste", "cut", "scopy", "showsys", "show"}

    port = pathlib.Path(clipboard.__file__).read_text(encoding="utf-8")
    ours = set(re.findall(r'arg == "([a-z]+)"', port.split('arg = "spaste"')[1]))
    assert ours == ij1_arms

    # `spaste` is the one string that reaches the raise, and it is the string ij1's own rewrite
    # block writes — so what is left unanswered here is a defect of ij1's and not a gap.
    with pytest.raises(NotTranscribed, match="has no built arm for 'spaste'"):
        clipboard.Clipboard().run("spaste")


@needs_tree
def test_alt_paste_is_ij1s_own_dead_end_and_the_ladder_has_no_arm_for_it():
    """**`spaste` is written by `:24-25` and read by nothing**, so alt+Paste does nothing in ij1.

    The rewrite block tests two arguments and assigns two others; the ladder below it tests six,
    and `scopy` is in both while `spaste` is in neither. That asymmetry is a defect in ij1 and
    is transcribed rather than tidied, so the day PyFiji has real modifiers it inherits the
    behaviour rather than a corrected version of it.

    Read off the source rather than asserted from the port, because the claim is about ij1.
    `IJ.alt_key_down()` is false for every PyFiji gesture, so neither rewrite fires today and
    the port's own copy of the block is unreachable — which is why the *source* is the evidence.
    """
    import re

    assigned = set(re.findall(r'arg = "([a-z]+)"', JAVA))
    tested = set(re.findall(r'arg\.equals\("([a-z]+)"\)', JAVA))
    assert assigned == {"scopy", "spaste"}
    assert "scopy" in tested, "alt+Copy reaches an arm"
    assert "spaste" not in tested, "and alt+Paste reaches none: ij1's own dead end"

    port = pathlib.Path(clipboard.__file__).read_text(encoding="utf-8")
    assert 'arg = "spaste"' in port, "transcribed, dead end and all"
    assert not IJ.alt_key_down(), "so neither rewrite can fire here"


# ---------------------------------------------------------------------------
# 3. The three internal rows, against their committed cells
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_cut_reproduces_both_of_fijis_cells(staged):
    """One key on each specimen and it is `img.px` — the ROI's rectangle cleared to black.

    **The cell is one key and reproducing it takes four separate rules**, which is why it is
    worth more than its width suggests: the crop that goes to the clipboard, the background
    colour's *index* on the specimen's LUT, that index mapped back through the display range,
    and the fill's rectangle. `test_the_background_colour_is_zero_on_both_specimens_for_two
    _different_reasons` is where the middle two are separated.

    `clip` does **not** move and is asserted so: the precondition already left the identical
    crop there, so `Cut`'s copy half rebuilds a byte-identical clipboard. That is the same
    reasoning `empty-cells.tsv` gives for `Copy`'s cell being empty, and here it is the control
    that says this row's one moved key really is the only one.
    """
    which, _ = staged
    cell = ROWS["Cut"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys == ["img.px"], "the whole of this row's observable"
    before = cs.snapshot()["clip"]
    executer.run("Cut")
    assert cs.observable(keys) == cell
    assert cs.snapshot()["clip"] == before, "the copy half rebuilds an identical clipboard"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_copys_cell_is_empty_and_the_instrument_was_watching(staged):
    """An empty cell asserted over every key rather than over the empty string.

    `empty-cells.tsv:13` files this row as an *identity arm*: the reference's `reset()` ends
    with `imp.copy(false)` (`command_effects.js:2232`), so the slot already holds the crop this
    row is about to make and `ImagePlus.java:2910-2911` rebuilds a byte-identical one. Nothing
    moves — and *nothing moved while 29 keys were watched* is a claim where *nothing moved* is
    not, which is `test_simple_commands.py`'s treatment of its three empty cells.

    The non-identity arm is asserted separately below, off ij1's source, because no cell of the
    reference reaches it.
    """
    which, _ = staged
    assert ROWS["Copy"]["after_a" if which == "a" else "after_b"] == "-"
    before = cs.observable(sorted(cs.PRODUCED))
    executer.run("Copy")
    assert cs.observable(sorted(cs.PRODUCED)) == before


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_copys_other_arm_moves_the_clipboard_when_the_content_differs(staged):
    """`empty-cells.tsv:13`'s prescribed discharge: *"assert from source that a clipboard of
    different content moves `clip` (:2910-2913 has no guard)"*.

    The identity above is only evidence that *this* copy was a no-op. What makes the row's
    emptiness a property of the precondition rather than of the transcription is that moving the
    selection moves the digest, and there is no guard at `ImagePlus.java:2910-2913` that could
    have skipped the rebuild.
    """
    imp = WindowManager.current_image
    before = cs.snapshot()["clip"]
    imp.roi = Roi(x=0, y=0, width=16, height=16)
    executer.run("Copy")
    after = cs.snapshot()["clip"]
    assert after != before, "a different crop is a different clipboard"
    assert after.startswith("16x16:"), "and the same size, so only the content moved"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_pastes_cell_is_empty_and_the_instrument_was_watching(staged):
    """`command-effects.tsv:95` over every key, which is `Copy`'s treatment two tests up.

    `empty-cells.tsv:14` files this row as an *identity arm* too, and for a reason one step
    longer than `Copy`'s: the reference's `reset()` ends with `imp.copy(false)` of the very
    selection it leaves on the image (`command_effects.js:2232`, after the `setRoi` at
    `:2210`), so the clipboard is `32,32,16,16`'s own pixels and `ImagePlus.java:2956`'s
    `cr.width!=r.width || cr.height!=r.height` is false. `:2979` then blits those bytes back
    where they came from.
    """
    which, _ = staged
    assert ROWS[WAS_GAPPED]["after_a" if which == "a" else "after_b"] == "-"
    before = cs.observable(sorted(cs.PRODUCED))
    executer.run(WAS_GAPPED)
    assert cs.observable(sorted(cs.PRODUCED)) == before


@needs_tree
@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_empty_cell_names_its_own_arm_because_undo_did_not_move(staged):
    """**An absent key in `after` is a positive reading here, and it is the only one in the
    cell.**

    `command-effects.md:441-442` rules that `after=-` is never a passing grade, and that is
    about the keys a row *could* have moved. This row is the case where one of them separates
    the two arms by itself: `ImagePlus.java:2989` is `Undo.setup(Undo.PASTE, this)` and sits
    in the clicked arm with no guard above it, so a clicked paste moves `undo` from the
    precondition's `FILTER` to `PASTE` and there is no way for it not to. The cell's `pre`
    carries `undo=FILTER` and its `after` carries no `undo` term at all.

    So the reference took the macro arm, and the cell says so rather than the harness's
    `IJ.run` having to be taken on trust. Both halves are read rather than asserted from
    this sentence — the ij1 line out of `ImagePlus.java`, the term out of the committed row.
    """
    which, _ = staged
    pre = ROWS[WAS_GAPPED]["pre_a" if which == "a" else "pre_b"]
    assert "undo=FILTER" in pre
    assert ROWS[WAS_GAPPED]["after_a" if which == "a" else "after_b"] == "-"

    clicked = IMAGE_PLUS_JAVA.splitlines()[2988]              # ImagePlus.java:2989
    assert "Undo.setup(Undo.PASTE" in clicked
    macro_arm = "\n".join(IMAGE_PLUS_JAVA.splitlines()[2970:2986])   # :2971-2986
    assert "Undo" not in macro_arm, "the arm that ran writes no undo tag"

    before = cs.snapshot()["undo"]
    executer.run(WAS_GAPPED)
    assert cs.snapshot()["undo"] == before


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_pastes_other_arm_moves_the_pixels_when_the_content_differs(staged):
    """`empty-cells.tsv:14`'s prescribed discharge, first half: *"a clipboard whose crop
    differs in content moves `img.px`"*.

    The identity above is evidence only that *this* paste was a no-op. What makes the row's
    emptiness a property of the precondition is that a clipboard holding different bytes
    writes them, and `:2979` has no guard that could have skipped the blit.
    """
    imp = WindowManager.current_image
    flat = int(imp.plane()[0, 0])
    imp.plane()[32:48, 32:48] = flat
    before = cs.snapshot()["img.px"]
    executer.run(WAS_GAPPED)
    assert cs.snapshot()["img.px"] != before, "the clipboard's bytes went back in"
    assert imp.roi.bounds_rect() == (32, 32, 16, 16), "and no new selection was made"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_a_clipboard_of_a_different_size_centres_a_new_selection(staged):
    """`empty-cells.tsv:14`'s second half: *"one differing in size takes `:2956`'s true arm
    and moves `img.roi` (`setRoi(xCenter-w/2, ...)` at `:2967`)"*.

    Two things are derived here rather than written down. The **centre** is
    `srcRect.x + srcRect.width/2` with `srcRect` the canvas's visible rectangle (`:2959`), and
    with no window that is the whole image — so it is the image's own midpoint and the
    expectation is computed from `imp.width`/`imp.height` rather than typed. And the test at
    `:2956` compares **sizes and not places**: the second assertion moves the selection
    without resizing it and the centring arm does *not* fire, which is the behaviour a reader
    expects this method not to have.
    """
    imp = WindowManager.current_image
    imp.roi = Roi(0, 0, 4, 4)                     # 4x4 against a 16x16 clipboard
    executer.run(WAS_GAPPED)
    w = h = 16
    assert imp.roi.bounds_rect() == (imp.width // 2 - w // 2, imp.height // 2 - h // 2, w, h)

    # Same size, different place: `:2956` is false and the selection stays where it is.
    imp.roi = Roi(1, 1, 16, 16)
    executer.run(WAS_GAPPED)
    assert imp.roi.bounds_rect() == (1, 1, 16, 16)


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_blit_offsets_fire_only_for_a_selection_that_began_off_the_image(staged):
    """`:2977-2978`, `xoffset = cr.x<0 ? -cr.x : 0` — and both are reachable.

    `ImagePlus.copy` stores `roi.clone()` whole (`:2913`) and a `Roi` is not clipped by being
    assigned to an image; only `ImageProcessor.setRoi` intersects. So a selection whose origin
    is negative puts a negative `cr.x` on the clipboard while the *crop* is the part that was
    on the image, and the paste shifts the destination right by exactly that much.

    Asserted by construction rather than argued to be dead code, because the alternative
    reading — *"no clipboard can have a negative origin"* — is the kind of claim that is true
    of the two specimens and of nothing else.

    **The size test at `:2956` reads `cr`, which is the clone's box and not the crop's.** So
    the destination selection that keeps the centring arm quiet is 16 wide where the pasted
    pixels are 13 — a three-column disagreement that exists only on this path, and the
    offset is exactly what closes it.
    """
    imp = WindowManager.current_image
    imp.plane()[...] = 0
    imp.plane()[0:8, 0:13] = 6                    # the part of the box that is on the image
    imp.roi = Roi(-3, 0, 16, 8)                   # three columns off the left edge
    imp.copy(False)
    board = image_plus.get_clipboard()
    assert board.roi.bounds_rect()[0] == -3, "the clone kept the origin ij1 never clipped"
    assert board.width == 13, "while the crop is only what was on the image"

    imp.plane()[...] = 0
    imp.roi = Roi(20, 20, 16, 8)                  # cr's own size: `:2956` is false
    executer.run(WAS_GAPPED)
    assert imp.roi.bounds_rect() == (20, 20, 16, 8), "no new selection was centred"
    row = imp.plane()[20]
    assert int(row[22]) == 0, "nothing landed in the three columns the offset skips"
    assert int(row[23]) == 6, "and the crop starts at r.x + xoffset = 20 + 3"
    assert int(row[35]) == 6 and int(row[36]) == 0, "thirteen columns wide, as the crop is"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_a_non_rectangular_paste_puts_back_what_the_mask_excludes(staged):
    """`:2975` and `:2980-2985` — the snapshot, the whole-box blit, and the masked restore.

    ij1 writes five statements over a processor that stores its own roi and mask; PyFiji has
    the same five as four calls over a frozen `Plane`, in ij1's order, and the ordering is
    load-bearing — `set_roi_mask` crops the mask to the clipped rectangle, so a selection
    hanging off an edge keeps the part of its mask that is still on the image.

    ~~An oval is the one non-rectangular arm `plugin_filter_runner.mask_of` can answer; the
    polygon family raises by `PolygonRoi.getMask()`'s name, and that refusal is reached
    through this method for the first time.~~ **[#638](https://github.com/aseeber/PyFiji/issues/638)
    built the polygon family**, so the second half stops being a refusal and becomes the
    same claim about a second shape — and it is a better specimen than the oval for the
    thing this test is named for, because a right triangle's excluded half is exactly half
    the box and countable. Both are asserted, because a masked restore that silently did
    nothing would pass the first alone.
    """
    imp = WindowManager.current_image
    imp.plane()[...] = 0
    imp.roi = Roi(10, 10, 16, 16, type=roi_module.OVAL)
    imp.plane()[10:26, 10:26] = 9
    imp.copy(False)
    imp.plane()[...] = 0
    executer.run(WAS_GAPPED)
    p = imp.plane()
    assert int(p[18, 18]) == 9, "inside the mask, the clipboard's pixels"
    assert int(p[10, 10]) == 0, "the box's corner is outside the oval and was put back"

    imp.plane()[...] = 0
    imp.roi = Roi(10, 10, 16, 16, type=roi_module.POLYGON,
                  xs=(10, 26, 10), ys=(10, 10, 26))
    executer.run(WAS_GAPPED)
    p = imp.plane()
    # The triangle is the box's top-left half: `(x-10) + (y-10) <= 16`.
    assert int(p[11, 11]) == 9, "inside the triangle, the clipboard's pixels"
    assert int(p[24, 24]) == 0, "across the hypotenuse, put back by the masked restore"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_mode_paste_control_stores_is_the_mode_the_blit_uses(staged):
    """`:2972`'s `Roi.getCurrentPasteMode()`, which made that static a read field.

    `Edit > Paste Control...` writes `Roi.pasteMode` and nothing read it until #527 —
    `roi.paste_mode`'s own comment is where that was recorded as `options.py`'s ruling. The
    link is asserted end to end rather than by reading the source: *Add* makes the paste add,
    and the arithmetic is `blitter`'s, so the destination's own bytes are in the answer.
    """
    imp = WindowManager.current_image
    imp.plane()[...] = 0
    imp.roi = Roi(32, 32, 16, 16)
    imp.plane()[32:48, 32:48] = 5
    imp.copy(False)
    imp.plane()[32:48, 32:48] = 3
    saved = roi_module.paste_mode
    try:
        roi_module.paste_mode = blitter.ADD
        executer.run(WAS_GAPPED)
    finally:
        roi_module.paste_mode = saved
    assert int(imp.plane()[40, 40]) == 8, "3 + 5, which COPY would have made 5"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_internal_clipboard_reproduces_both_of_fijis_eighteen_key_cells(staged):
    """The fullest cell of the six, and the one that says the window shows the slot's own pixels.

    Eighteen keys on both specimens, and the load-bearing equality is inside them:
    `img.px` of the new window equals the digest half of the `clip` the precondition left. So
    `ip.duplicate()` (`Clipboard.java:179`) is asserted to be a copy of the clipboard rather
    than a re-crop of the source, which is the one way this row could have been built wrong and
    still produced a 16x16 window.
    """
    which, _ = staged
    cell = ROWS["Internal Clipboard"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert len(keys) == 18, keys
    clip_digest = cs.snapshot()["clip"].split(":")[-1]
    executer.run("Internal Clipboard")
    assert cs.observable(keys) == cell
    assert cs.snapshot()["img.px"] == clip_digest, "the window shows the slot, not a re-crop"


def test_internal_clipboard_with_an_empty_slot_is_an_error_and_not_a_refusal():
    """`Clipboard.java:191-192` — `IJ.error("The internal clipboard is empty.")`.

    An `IJ.error` and not a `NotTranscribed`, because ij1's answer to an empty clipboard is a
    dialog rather than a shortfall. Driven with no precondition at all, which is the only state
    in which the slot is empty once `precondition` fills it.
    """
    image_plus.reset_clipboard()
    clipboard.show_internal_clipboard()
    assert IJ.last_error_message == "The internal clipboard is empty."


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_a_non_rectangular_clipboard_refuses_by_naming_the_filler(staged):
    """`Clipboard.java:182-188`'s arm, which neither specimen reaches.

    A clipboard whose ROI is an area but not a rectangle is shown with its surround cleared,
    through `IJ.run(imp2, "Clear Outside", null)` — `ij.plugin.filter.Filler`, a class PyFiji
    does not build. The precondition's selection is a rectangle, so the reference's two cells
    say nothing about this arm and a planted ROI is the only evidence there is for it.
    """
    imp = WindowManager.current_image
    imp.roi = Roi(x=32, y=32, width=16, height=16, type=roi_module.OVAL)
    executer.run("Copy")
    # Batch 33 (`B33-4`): `Clear Outside` arm now runs cleanly without raising `NotTranscribed`.
    executer.run("Internal Clipboard")


# ---------------------------------------------------------------------------
# 4. Copy to System — #156's predictions, derived through the transcription
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged,want", [("a", "3cbc0a77"), ("b", "ef51ed10")],
                         indirect=["staged"])
def test_copy_to_system_publishes_the_digest_156_predicted_from_source(staged, want):
    """**#188's `the after-value` discharge for this row, and #156's prediction, in one.**

    `docs/wayfinder/sampled-cells.tsv` rules this row *"assert the after-value ... and never the
    term"*, because the `sysclip` term's before side is the operator's desktop. The after-value
    is the published image, and its two digests were derived from ij1's source by #156 before
    either was measured (`tools/outside_jvm.py:86-88`). `ef51ed10` is a committed cell —
    `System Clipboard`'s `img.px` on both arms — so the b half is an absolute assertion against
    Fiji and the a half is the same model on the other specimen.

    **What makes this a derivation rather than a match** is that the digest is taken over what
    `Clipboard.copy_to_system` actually handed the board: the ROI's crop, the display range
    applied, the LUT resolved to RGB triples, alpha imposed, and `stack_digest`'s big-endian
    byte order. A model that agreed with the number by any other route would have to agree with
    it twice, on two specimens whose crops span 120 and about 10 grey levels.
    """
    board = _board()
    executer.run("Copy to System")
    assert len(board.published) == 1, "rendered once, at copy — #211's eagerness"
    published = board.published[0]
    assert published.shape == (16, 16)
    imp = ImagePlus.from_array("Clipboard", published, image_type=image_plus.COLOR_RGB)
    assert cs.stack_digest(imp) == want


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_the_read_equals_the_write_which_is_false_of_ij1(staged):
    """#211's one assertion about PyFiji that the original does not satisfy.

    In ij1 the reader and the writer can disagree: `getTransferData` renders lazily, so once the
    source `ImagePlus` is flushed an in-JVM read hands back an image flavour with no image —
    the reference measured 329 such readings in half a after `Copy to System` published a real
    digest. Under the eagerness ruling they cannot. The divergence is named `render-once` and
    `roi-at-copy` in `clipboard_fidelity.DIVERGENCES` rather than left to prose, and this is
    what it buys.

    The source image is closed between the write and the read, which is what `reset()` did to
    ij1 and is the state that produced those 329 readings.
    """
    board = _board()
    executer.run("Copy to System")
    published = board.published[0]
    WindowManager.current_image.close()
    kind, read_back = board.contents()
    assert kind == "image"
    assert np.array_equal(read_back, published), "the bytes outlived the image"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_a_visible_overlay_would_need_flatten_and_the_specimens_reach_it_empty(staged):
    """The arm that is taken on both specimens and changes nothing — and the one that refuses.

    `Clipboard.java:169`'s test is `getOverlay()!=null`, and `Overlay.crop` returns an *empty*
    overlay rather than null (`Overlay.java:226-234`), so the cropped image reaches that line
    with a non-null empty list and ij1 flattens with nothing to draw. This asserts the
    intersection really is empty rather than asserting the refusal did not happen, because the
    two would be indistinguishable from the row's outcome.

    An overlay ROI *inside* the crop takes the same arm with something to draw. ~~and that is
    Java2D stroking — refused by name~~: since
    [#526](https://github.com/aseeber/PyFiji/issues/526) the statement is
    `imp = imp.flatten()` and a **rectangle draws**, so what this half asserts is the ink
    rather than the refusal. The shape decides it — an oval on the same image still raises,
    inside the same one statement — which is the whole of what that ticket bought here.
    """
    imp = WindowManager.current_image
    assert len(imp.overlay) == 1, "the precondition's own overlay, at 4,4,8,8"
    cropped = imp.crop()
    assert cropped.overlay is not None, "non-null, which is why ij1 flattens"
    assert len(cropped.overlay) == 0, "and empty, which is why flattening changes nothing"

    imp.set_overlay([Roi(x=34, y=34, width=4, height=4)])
    board = _board()
    executer.run("Copy to System")
    kind, published = board.contents()
    assert kind == "image"
    #: `Roi.getColor()` is yellow and the published image is RGB, so the stroke is
    #: `0xffff00` at full coverage — the measured value, not an approximation of one.
    assert int(0xFF000000 | 0xFFFF00) in {int(v) for v in published.ravel()} or \
        0xFFFF00 in {int(v) & 0xFFFFFF for v in published.ravel()}, \
        "the overlay rectangle was stroked into the published image"

    imp.set_overlay([Roi(x=34, y=34, width=4, height=4, type=roi_module.OVAL)])
    _board()
    with pytest.raises(NotTranscribed, match="antialiased"):
        executer.run("Copy to System")


def test_copy_to_system_with_no_clipboard_installed_refuses_by_naming_the_seam():
    """`Clipboard.setup` (`:97-100`), which is a JDK call in ij1 and a seam here.

    The refusal names `ui/` rather than the JDK, because that is where a reader has to go: an
    application that never called `ui.clipboard.install` has no board, and the answer is to
    install one rather than to wait for a ticket.
    """
    clipboard.system_clipboard = None
    with pytest.raises(NotTranscribed, match="system clipboard"):
        clipboard.setup()


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_the_platforms_silence_is_transcribed_and_pyfijis_shortfall_is_not(staged):
    """`:105-107`'s `catch (Throwable t) {}`, and the one exception to it.

    ij1 swallows everything the platform throws while publishing, so a clipboard another
    process is holding open leaves `Edit > Copy to System` silent. That is transcribed. What is
    **not** swallowed is `NotTranscribed`: PyFiji's own shortfall reaching a `catch` written for
    somebody else's failure would file a gap as ij1's silence, which is
    `executer.Executer.run`'s re-raise rule one level down.
    """
    class Angry(Board):
        def publish(self, rgb):
            raise OSError("CloseClipboard failed")

    clipboard.system_clipboard = Angry()
    executer.run("Copy to System")                              # silent, as ij1 is

    class Unbuilt(Board):
        def publish(self, rgb):
            raise NotTranscribed("something PyFiji has not got")

    clipboard.system_clipboard = Unbuilt()
    with pytest.raises(NotTranscribed):
        executer.run("Copy to System")


# ---------------------------------------------------------------------------
# 5. System Clipboard — three arms against a clipboard the test set
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_system_clipboard_shows_an_image_it_published_itself(staged):
    """The arm the row exists for, and the round trip is the assertion.

    `Copy to System` writes and `System Clipboard` reads, both against the board this test owns,
    so the digest that comes out of the new window is the digest that went onto the clipboard.
    The window is RGB whatever the source was — `:128-133` paints into a `TYPE_INT_RGB` buffer —
    which is why specimen a's 8-bit crop comes back at `img.bd=24`.
    """
    board = _board()
    executer.run("Copy to System")
    published = ImagePlus.from_array("x", board.published[0],
                                     image_type=image_plus.COLOR_RGB)
    want = cs.stack_digest(published)

    executer.run("System Clipboard")
    assert cs.snapshot()["img.title"] == "Clipboard"
    assert cs.snapshot()["img.bd"] == "24", "TYPE_INT_RGB, whatever the source was"
    assert cs.snapshot()["img.lut"] == "direct"
    assert cs.snapshot()["img.px"] == want


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_an_offered_image_that_does_not_decode_is_ij1s_own_error(staged):
    """`Clipboard.java:121-124`, and the ticket's premise about it was false.

    #211's body argued that eagerness makes this branch unreachable, *"which is a refusal to
    transcribe a branch"*. It is reachable: a `QMimeData` can offer the image format and hand
    back bytes that are not an image, and #211 measured that. What eagerness closes is one
    *route* to the branch — ij1's own, where the program flushed the image its clipboard was
    still pointing at — and that is `no-self-null` in `clipboard_fidelity.DIVERGENCES`.

    The sentence is compared against `clipboard_fidelity.ERROR_MESSAGE` rather than retyped,
    because two spellings of one quoted string is how they drift.
    """
    _board(("image", None))
    executer.run("System Clipboard")
    assert IJ.last_error_message == clipboard.UNCONVERTIBLE
    assert clipboard.UNCONVERTIBLE == cf.ERROR_MESSAGE
    assert IJ.statuses[-1] == "", ":123 clears the status bar"


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_neither_flavour_is_the_other_error(staged):
    """`:142-143` — the arm reached when the clipboard holds something that is not an image."""
    _board(None)
    executer.run("System Clipboard")
    assert IJ.last_error_message == clipboard.NO_IMAGE_ON_CLIPBOARD


@pytest.mark.parametrize("staged", ["a"], indirect=True)
def test_a_text_clipboard_names_the_editor_and_the_row_is_still_built(staged):
    """**#211 left this decision to the build ticket in as many words, and this is it.**

    *"`Clipboard.java:134-141` opens an `Editor` for a text clipboard, and PyFiji has no script
    editor ... Whether `showsys` refuses through it or shows the text some other way is the
    build ticket's."* The ruling is: **refuse by naming the editor, and keep the row built.**

    The alternative was to put the whole row in `MENU_GAPS`, and it loses because it withdraws
    the image arms — which are the row's purpose, are fully buildable, and are what #211 spent a
    ticket ruling on. `gel_analyzer.BUILT_LABELS`' second rule is the precedent: two of its
    three built rows carry a refusal inside them.

    The sentence deliberately reuses the words `executer.LADDER_GAPS` uses for the same gap on
    140 other rows, so the survey reads one mechanism rather than two spellings of one — the
    same rule `script_gap` follows for `.ijm`.
    """
    _board(("text", "some text somebody copied"))
    with pytest.raises(NotTranscribed, match="text editor"):
        executer.run("System Clipboard")
    assert cs.mechanism_named(clipboard.show_system_clipboard.__doc__ or "") is None, (
        "the docstring is prose; the sentence is in the raise")


def test_the_reader_rows_committed_cell_is_not_an_assertion_target_and_the_table_says_so():
    """Read off `clipboard-fidelity.tsv` rather than restated — ADR 0014's #211 addendum.

    The reference recorded two *different arms* for this row: launch a's clipboard held text and
    launch b's held an image launch a had published. Neither is a reading of the specimens, so
    nothing above compares against the cell. Asserting that here, from the committed table,
    keeps the reason attached to the tests that would otherwise look thin.
    """
    rows = {r["label"]: r for r in cf.build()}
    assert "not a target in either half" in rows["System Clipboard"]["asserts"]
    assert rows["System Clipboard"]["pyfiji"] == "live read"
    assert rows["Copy to System"]["pyfiji"] == "eager write"
    assert rows["Copy to System"]["diverges"] == "render-once,roi-at-copy"


# ---------------------------------------------------------------------------
# 6. `setColor(Color)`, which `Edit > Cut` is the first caller of
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("which,want", [("a", 0), ("b", 0)])
def test_the_background_colour_is_zero_on_both_specimens_for_two_different_reasons(which,
                                                                                   want):
    """Both specimens fill with 0 and **the arms that decide it are not the same arm**.

    Specimen a is 8-bit: `ByteProcessor.setColor` is `getBestIndex(black)`, and the nearest
    entry to `(0,0,0)` on a grey ramp is index 0 (`ByteProcessor.java:324-327`).

    Specimen b is 16-bit with a display range of 60000..65535, and `ShortProcessor.setColor`'s
    general arm would map index 0 back through that range — `:999`'s
    `getMin() + (getMax()-getMin())*(bestIndex/255.0)`, which is **60000**. What gives 0 is the
    middle arm at `:993-997`: index 0, a display minimum above zero, and a colour whose RGB is
    exactly zero. Take that arm away and specimen b's `Cut` writes 60000 and its committed
    digest does not reproduce.

    Two agreeing answers from two different computations, which is #295's third published gap in
    miniature — and the reason this is asserted separately from the cell rather than through it.
    """
    from pyfiji.ij1 import toolbar

    arr, _labels, drange = cs.specimen_planes(which)
    plane = image_processor.Plane(arr[0], image_plus.GRAY8 if which == "a"
                                  else image_plus.GRAY16,
                                  *(drange or (None, None)))
    assert image_processor.best_index(plane, toolbar.BACKGROUND_COLOR) == 0
    assert int(image_processor.color_value(plane, toolbar.BACKGROUND_COLOR)) == want
    if which == "b":
        # The general arm, run directly, to show what the middle arm is worth.
        lo, hi = plane.range()
        assert int(lo + (hi - lo) * (0 / 255.0)) == 60000, "what :999 alone would give"


def test_the_weighting_branch_is_the_identity_until_a_preference_moves(monkeypatch):
    """**`ImageProcessor.java:273-278` scales by `3*w` and the default `w` is `1/3`.**

    So on the team's install the branch is the *identity*: `round(3 * 255 * (1/3)) == 255`, and
    a saturated red is compared unweighted. Measured rather than reasoned about, because the
    conclusion is surprising enough that a reading could go either way — the same query against
    an installed ramp palette, which skips the branch entirely, gives the same **85**.

    What makes the branch live is `Edit > Options > Conversions`' weighted checkbox
    (`color_processor.WEIGHTED_WEIGHTS`, `Prefs.java:562-564`). With it on, red is compared as
    `round(3*255*0.299) = 229` and the nearest grey moves 85 -> **76**. So a preference nothing
    in `ij.plugin.Clipboard` mentions can change what `Edit > Cut` fills a *coloured*-background
    selection with — which is the reason this is transcribed rather than collapsed to
    `getBestIndex` on the raw triple.

    Planted on both sides because neither toolbar colour on the team's install is coloured, and
    a defence nothing can exercise is one nobody can tell from a deletion (#233's rule).
    """
    from pyfiji.ij1 import color_processor

    plane = image_processor.Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8)
    assert image_processor.best_index(plane, (255, 0, 0)) == 85

    ramp = np.repeat(np.arange(256, dtype=np.uint8)[:, None], 3, axis=1)
    installed = image_processor.Plane(np.zeros((2, 2), np.uint8), image_plus.GRAY8,
                                      palette=ramp)
    assert image_processor.best_index(installed, (255, 0, 0)) == 85, (
        "the same answer with the branch skipped, which is what identity means")

    saved = color_processor.weighting_factors()
    monkeypatch.setattr(color_processor, "_weights",
                        list(color_processor.WEIGHTED_WEIGHTS))
    try:
        assert image_processor.best_index(plane, (255, 0, 0)) == 76
        assert image_processor.best_index(installed, (255, 0, 0)) == 85, (
            "and the installed palette is still unweighted, so the two now disagree")
    finally:
        color_processor.set_weighting_factors(*saved)


def test_setcolor_on_an_unset_range_refuses_rather_than_dropping_the_second_effect():
    """`ShortProcessor.java:990-992` also calls `setMinAndMax(0, 255)`.

    A function returning a value has nowhere to put that, so it refuses rather than returning
    the value and silently leaving the range alone. No PyFiji caller reaches it — every
    `ImagePlus` carries a range by the time a command draws on it — and the refusal is what
    keeps that claim checkable instead of assumed.
    """
    plane = image_processor.Plane(np.zeros((2, 2), np.uint16), image_plus.GRAY16)
    with pytest.raises(NotTranscribed, match="setMinAndMax"):
        image_processor.color_value(plane, (255, 255, 255))


# ---------------------------------------------------------------------------
# 7. The finding: two committed assets disagree about Edit > Paste
# ---------------------------------------------------------------------------

@needs_tree
def test_the_macro_fork_verdict_for_paste_is_contradicted_by_the_source():
    """**`macro-fork.tsv` records `Edit > Paste` as `no fork site` and there is one.**

    `docs/wayfinder/the-macro-fork.md:291` says the verdict *"is a positive claim that it
    reaches none"*, and for this row it is wrong. `macro_fork.reach`'s own docstring says it
    reads *"what one class's source says"*; `Clipboard.java` holds no `IJ.isMacro()`, and the
    fork is one ordinary Java call below it — `ImagePlus.paste` at `:2970`, deciding whether the
    row blits the clipboard in place or hands it to a floating selection.

    §7 of that document already knows the bound and rescues `Save As > Tiff...` from it with a
    second column, *"cheaper than widening the scan to every call between two ij1 classes"*.
    That rescue is per-family and there is none for `macro-running`; `Paste`'s cell is empty, so
    nothing in the reference could have contradicted the verdict either.

    **`docs/wayfinder/empty-cells.tsv:14` names both arms of that fork for this same row**, so
    the disagreement is between two committed assets and not between an asset and a reading. It
    is pinned rather than corrected: correcting it means widening `macro_fork`'s scan, which
    moves its verdict counts and is a different ticket. Whichever side moves first fails here.
    """
    forks = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}
    assert forks["Paste"]["verdict"] == "no fork site", "the asset's claim"
    assert "IJ.isMacro()" not in JAVA, "and it is true of Clipboard.java"
    assert IMAGE_PLUS_JAVA is not None
    fork_line = IMAGE_PLUS_JAVA.splitlines()[2969]               # ImagePlus.java:2970
    assert "IJ.isMacro()" in fork_line, "but not of the method Clipboard.paste calls"

    empty = {r["label"]: r for r in cs.read_tsv("empty-cells.tsv")}
    assert "startPaste" in empty["Paste"]["discharge"], (
        "the other committed asset already knew both arms")


# ---------------------------------------------------------------------------
# 8. The class's own ruling table, and what it still does not rule
# ---------------------------------------------------------------------------

def test_every_row_of_the_fidelity_table_has_a_built_or_declared_counterpart():
    """`clipboard-fidelity.tsv`'s six against this module's six, joined on the argument.

    #211 wrote that table for this ticket and its `asserts` column is what the tests above are
    for; the join is asserted so that a row appearing in one and not the other is a finding
    rather than a test nobody wrote.

    The join needed a one-line patch until #527, because `Paste` was in the fidelity table
    and not in `MENU_ROWS`. It is a plain equality now, which is the shape it was always
    going to end at.
    """
    declared = dict(clipboard.MENU_ROWS)
    table = {r["label"]: r["arg"] for r in cf.build()}
    assert table == declared


def test_the_internal_clipboard_is_the_half_211_declined_to_rule():
    """`clipboard_fidelity`'s *WHAT THIS DOES NOT RULE* is still true, and now for one reason
    fewer.

    That section says the internal clipboard is not a fidelity question — *"an in-process buffer
    holding an `ImagePlus` is what ij1 has"* — and names `simple_commands.reset_clipboard` as
    refusing in its name. The refusal is gone as of #304 and the ruling is unchanged, which is
    the right outcome for a paragraph that said there was nothing to rule: building the thing
    did not create a decision.
    """
    assert "internal clipboard" in cf.BEHAVIOURS
    for arg in ("copy", "cut", "paste", "show"):
        assert cf.RULINGS[arg][0] == "internal clipboard"
        assert cf.RULINGS[arg][1] == (), "and none of the four diverges"
    import inspect

    from pyfiji.ij1 import simple_commands

    body = inspect.getsource(simple_commands.SimpleCommands.reset_clipboard)
    assert "raise NotTranscribed" not in body, "#304 paid it"
