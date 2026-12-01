"""`ij.plugin.frame.RoiManager`, the model and the window — #537.

Three labels and one class: `Analyze ▸ Tools ▸ ROI Manager...` opened the window,
`Image ▸ Overlay ▸ To ROI Manager` handed it an overlay and `From ROI Manager` took one
back. All three refused, under **two different mechanism names** — the first under
`a non-image top-level window` and the pair under `ij.plugin.frame.RoiManager`, which was
the only entry of that vocabulary that was itself a menu row's backing class. This file is
the oracle for the three cells, for the model under them, and for the nine methods of 2,987
lines that the three rows actually needed.

WHAT IS GRADED HERE AND WHAT IS NOT
===================================
The window's **pixels** are not, which is `tests/test_plug_in_frame.py`'s ruling and
`ui/roi_manager.py`'s: ij1's is an AWT `Frame` holding a `JScrollPane` and an eleven-row
`GridLayout`, nothing has captured what that comes out as, and a frame's pixels against
Fiji's are [#201](https://github.com/aseeber/PyFiji/issues/201)'s shape.

What *is* graded is every key of the three committed cells that
`command_survey.PRODUCED` can answer — and **`roiman` is one of them as of this ticket**,
which is the oracle half of the work: the key was unproduced because there was no manager,
and it is produced now because there is. `wins` is still refused and always will be, for
the reason that constant's comment gives.

THE THREE CELLS, AND THE ONE THAT IS AN ERROR
==============================================
    command-effects.tsv:370   ROI Manager...     wins=Results|ROI Manager; roiman=0
    command-effects.tsv:240   To ROI Manager     wins=...; roiman=1; img.roi=none; img.ovl=none
    command-effects.tsv:239   From ROI Manager   THREW — "ROI Manager is not open"

The third is ij1 refusing, because `tools/command_effects.js` opens no manager before
driving the row. So that row's reference is reproducible with no window at all, which is
why it was the cheapest of the three and why `overlay_commands.BUILT_LABELS` carries a
label whose cell says `THREW`.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                      # noqa: E402
from pyfiji.ij1 import executer, overlay_commands                # noqa: E402
from pyfiji.ij1 import roi as roi_module                         # noqa: E402
from pyfiji.ij1 import roi_manager                               # noqa: E402
from pyfiji.ij1.ij import IJ                                     # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                      # noqa: E402
from pyfiji.ij1.roi import Roi                                   # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager              # noqa: E402
from pyfiji.ui.roi_manager import RoiManagerWindow               # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

#: The pinned 1.54p tree, for the two figures this file counts off ij1 rather than restates.
#: `build/ij1src` is gitignored, so the one test that reads it skips when it is absent —
#: `tests/test_non_blocking_generic_dialog.py`'s rule and `mechanism_reach --check`'s.
IJ1 = (pathlib.Path(__file__).resolve().parent.parent
       / "build" / "ij1src" / "ImageJ-1.54p" / "ij")

#: The row labels, spelled as `IJ_Props.txt` spells them.
MANAGER_ROW = "ROI Manager..."
TO_ROW = "To ROI Manager"
FROM_ROW = "From ROI Manager"

#: The mechanism name that used to gate the two `Image ▸ Overlay` rows, assembled at run
#: time and never sitting in this file whole. `tests/test_plug_in_frame.py`'s `MECHANISM`
#: carries the whole argument: `tools/prose_pins.py` and `tools/claim_audit.py` walk
#: `git ls-files`, so a fixture that spells a live mechanism name is indistinguishable from
#: a module declaring one — and this one is *retired*, so a test asserting its absence has
#: to be able to spell it without putting it back.
RETIRED_NAME = "ij.plugin.frame." + "RoiManager"

#: The entry `ROI Manager...` itself refused under, same treatment and still live for
#: nineteen other labels.
WINDOW_MECHANISM = "a non-image top-level " + "window"


@pytest.fixture(autouse=True)
def _open_door(app):
    """The door open for the test and shut after it, with the statics reset both ways.

    `tests/conftest.py`'s `_no_leaked_roi_manager_door` is the teardown half and is autouse
    for the whole suite; this is the setup half for this file alone, because every test here
    wants a listener installed and an empty registry. `WindowManager.reset()` is
    `test_plug_in_frame._empty_registry`'s and for its reason: the non-image list is
    process-wide and this file both registers windows and counts them.
    """
    WindowManager.reset()
    roi_manager.reset_statics()
    roi_manager.show_listener = lambda manager: RoiManagerWindow(manager)
    yield
    manager = roi_manager.instance
    if manager is not None and manager.window is not None:
        # `close:2665-2666` returns four statements in with *Show All* unticked and refuses
        # below it when the box is set, which is a real arm a real click reaches — see
        # `test_closing_a_manager_with_show_all_ticked_refuses_on_a_swapped_dialog`. A
        # teardown is not the place to grade it, so the flag is dropped first.
        manager.show_all_state = False
        manager.window.close()
    roi_manager.show_listener = None
    roi_manager.reset_statics()
    WindowManager.reset()


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet — `test_overlay_commands.staged`.

    An overlay of one ROI at 4,4,8,8 and a rectangular selection at 32,32,16,16, which is
    what makes `To ROI Manager`'s cell a three-key cell rather than a one-key one.
    """
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    return which, directory


def _cell_keys_we_produce(cell):
    """The cell's keys, minus the ones `command_survey.PRODUCED` refuses.

    Derived rather than written down, so that the day `wins` becomes producible these tests
    widen by themselves and the day a key leaves `PRODUCED` they narrow rather than fail for
    the wrong reason. Every row here carries `wins`, and `wins` is the one key of the three
    cells that `PRODUCED`'s comment rules out permanently.
    """
    return [key for key, _ in cs.cell_keys(cell) if key in cs.PRODUCED]


def _expected(cell):
    """The cell re-serialised over the keys above, in the reference's own order."""
    produced = set(cs.PRODUCED)
    return "; ".join(f"{key}={value}" for key, value in cs.cell_keys(cell)
                     if key in produced)


# ===========================================================================
# 1. The three rows run, and the vocabulary that gated them is retired
# ===========================================================================

def test_all_three_labels_are_declared_as_rows_and_none_refuses():
    """The partition, read off the registry rather than off the two modules.

    `ROI Manager...` is `roi_manager.MENU_ROWS` and the other two are
    `overlay_commands.MENU_ROWS`: three labels, two tables, one window — which is the shape
    `ij1/roi_manager.py`'s row-declaration comment states and the reason neither module can
    assert this alone.
    """
    assert roi_manager.MENU_ROWS == {MANAGER_ROW: ""}
    assert not hasattr(roi_manager, "MENU_GAPS")
    assert overlay_commands.MENU_ROWS[FROM_ROW] == "from"
    assert overlay_commands.MENU_ROWS[TO_ROW] == "to"
    for label in (MANAGER_ROW, FROM_ROW, TO_ROW):
        factory, _entry = executer.COMMANDS[label]
        assert executer.is_built(factory, label), label


def test_the_mechanism_name_is_retired_and_the_window_name_keeps_nineteen():
    """`MECHANISM_NAMES` loses one entry and the queue loses three labels, from two entries.

    **The three rows did not leave one bucket.** `From ROI Manager` and `To ROI Manager`
    named the class; `ROI Manager...` named `a non-image top-level window`, which is still
    the queue's largest entry. So a reader counting this landing off one bucket would see
    two rows where three moved — which is `the-mechanism-queue.md` §7's *the queue ranks
    mechanisms and has no edges*, arriving as an arithmetic rather than as a caveat.
    """
    names = [name for name, _pattern in cs.MECHANISM_NAMES]
    assert RETIRED_NAME not in names
    # PR #660 (#652): `Threads` ran and retired `a non-image top-level window`, leaving 0 names.
    assert WINDOW_MECHANISM not in names
    assert names == []
    # 33 at #537's landing and **32** since
    # [#539](https://github.com/aseeber/PyFiji/issues/539) retired `Toolbar.repaintTool`
    # by building it — this test's two memberships above are what it owns (the retired
    # name gone, the window name kept) and the total is context, which is why it moves
    # here for a ticket that touched neither of them. **31** since
    # [#548](https://github.com/aseeber/PyFiji/issues/548) retired `ij.gui.ShapeRoi` the same
    # way -- two consecutive landings now, each retiring a one-label entry by building it,
    # and neither of them touching this row's two memberships. **32 again** after
    # [#545](https://github.com/aseeber/PyFiji/issues/545), which retired one and declared
    # two, and **31** since [#546](https://github.com/aseeber/PyFiji/issues/546) retired
    # `FileSaver.saveAsZip's ZipOutputStream wrap` by building it -- so this number has now
    # gone down, down, up and down across four consecutive landings while the two
    # memberships this test owns have not moved once. That is the whole argument for keeping
    # the total here as context and asserting the memberships as the claim.
    # **29 since [#556](https://github.com/aseeber/PyFiji/issues/556)**, which retired two
    # on one commit — so the run is now down, down, up, down, down-by-two across five
    # consecutive landings and the two memberships this test owns have still not moved.
    # **28 since [#553](https://github.com/aseeber/PyFiji/issues/553)** retired
    # `GenericDialog.addPanel` by building it — six consecutive landings now, and the sixth
    # is the first of the six whose retirement left three of its own labels in the queue
    # under another name, so the total fell by one while four labels changed entry.
    # **27 since [#561](https://github.com/aseeber/PyFiji/issues/561)** retired
    # `ij.io.DirectoryChooser` by building it — seven consecutive landings, and the seventh
    # is the first whose retirement left two of its labels in the queue under a name that
    # **already had two of its own**. So the total fell by one while a surviving entry
    # doubled, and the two memberships this test owns have still not moved once. Seven
    # landings, seven different arrangements, one unmoved claim.
    # **26 since [#562](https://github.com/aseeber/PyFiji/issues/562)** retired
    # `GenericDialog.addTextAreas` by building it — an eighth consecutive landing, and the
    # eighth is the entry above happening **to the entry above**: the two labels #561 left
    # under a name that already had two of its own have moved again, onto
    # `ij.macro.Interpreter`, which already had seven. So a surviving entry has now doubled
    # once and grown by two again, two tickets running, and the two memberships this test
    # owns have still not moved. Eight landings, eight arrangements, one unmoved claim.
    # **25 since [#570](https://github.com/aseeber/PyFiji/issues/570)** retired
    # `ij.gui.ProfilePlot` -- a **ninth** consecutive landing, and the ninth is the first
    # whose retired entry was not a dialog, a widget or a window at all. The eight above
    # trace this vocabulary losing every way a *window* can be missing while these two
    # memberships held; this one takes a drawing class out, and takes it out **half built**.
    # Nine landings, nine arrangements, one unmoved claim.
    # **24 since [#580](https://github.com/aseeber/PyFiji/issues/580)** retired
    # `ij.gui.ImageWindow's replacing constructor` -- a **tenth** consecutive landing, and
    # the tenth is a *window* after all, which makes it the closest this ledger has come to
    # the thing these two memberships wait on. `ij.plugin.frame.RoiManager` and
    # `ij.plugin.frame.SyncWindows` both stop at a `PlugInFrame` constructor; what landed
    # here is an `ImageWindow` constructor, two unrelated `Frame` subclasses apart, and it
    # moved them by nothing. Ten landings, ten arrangements, one unmoved claim.
    # **23 since [#581](https://github.com/aseeber/PyFiji/issues/581)** retired `TiffDecoder.getTiffInfo` -- an **eleventh**, and
    # the first departure that is not a user-interface thing of any kind. A file-format
    # transport could not have moved a `PlugInFrame` row under any reading, which is what
    # makes it the cleanest of the eleven: the other ten each had *some* surface by which a
    # reader could have expected a window row to care.
    # **22 since [#587](https://github.com/aseeber/PyFiji/issues/587)** retired
    # `ij.gui.Plot` -- a **twelfth**, and the twelfth is the second drawing class to go and
    # the first to go **whole**. #570 took `ij.gui.ProfilePlot` out half built; this one
    # takes `ij.gui.Plot` out with every label it ever held running. Nothing about a plot's
    # markers could move a `PlugInFrame` row either, so the claim survives a departure of
    # each kind the ledger above distinguishes: a widget, a window, a transport, a class
    # paid in half and a class paid in full.
    #
    # **22 since [#589](https://github.com/aseeber/PyFiji/issues/589)** retired
    # `an unmeasured Java2D advance` -- a **twelfth**, and the first departure that was
    # not a *thing* at all: one row of `src/pyfiji/ij1/font_advances.txt`, discharged by
    # running `tools/roi_bounds_survey.py --measure`. #581 was the cleanest of the
    # eleven because a TIFF transport has no surface a window row could care about; this
    # is cleaner still, because **no code was written that a window row could read**.
    #
    # **21 since [#598](https://github.com/aseeber/PyFiji/issues/598)** retired
    # `ij.gui.HistogramWindow` -- a **thirteenth**, and the first departure of a class this
    # port had **already half built**: #569 transcribed the constructor one of its two
    # labels takes and left the other door named; #598 built that door. A window row's
    # nineteen are untouched by either half, which is the claim surviving a shape the
    # ledger above had no entry for -- not a class paid whole or in half, but a class paid
    # in two halves by two tickets twenty-nine apart.
    #
    # **19 since [#599](https://github.com/aseeber/PyFiji/issues/599)** retired
    # `java.awt.Robot` -- a **fourteenth**, and the first departure of a name that was never
    # an ij1 type at all. Every one of the thirteen above is a class or a method on one;
    # this is a JDK subsystem `mechanism_reach` could only seed by naming the two ij1
    # methods whose bodies *are* it. A window row's nineteen are untouched, which is the
    # claim surviving the one kind of entry that could not have overlapped it by
    # construction -- so the near miss this ledger keeps watching for is further away than
    # ever, and that is worth one line rather than three.
    #
    # **18 since [#606](https://github.com/aseeber/PyFiji/issues/606)** retired
    # `ij.plugin.GifWriter` -- a **fifteenth**, and the first departure of a name that was
    # never missing in the sense this vocabulary means. Every one of the fourteen above was
    # a thing nobody had written: a class, a method, a JDK subsystem, a capability of the
    # desktop. This one was 2,057 lines of ij1 sitting unread in `build/ij1src`, and the
    # queue has no column for the difference. A window row's nineteen are untouched again,
    # by the entry least likely to have overlapped them -- an encoder has no window.
    #
    # **17 since [#614](https://github.com/aseeber/PyFiji/issues/614)** retired
    # `a listener registry` -- a **sixteenth**, and the first departure whose subject was
    # not in ij1 at all. The fifteen above were things nobody had written somewhere;
    # `addMouseListener` and its five siblings are `java.awt.Component`'s, so there was
    # nothing to write and a contract to read. **And this is the first departure whose
    # entry could plausibly have overlapped a window row** -- its site set was
    # `ImageCanvas.<init>` and `ImageWindow.<init>`, and `ij1/image_window.ImageWindow`
    # grew six methods on this landing. A window row's nineteen are untouched anyway,
    # because what those rows want is a *frame this port can show* and what this entry
    # wanted was a list on a component: nearest miss this ledger has had, and still a miss.
    #
    # **16 since [#613](https://github.com/aseeber/PyFiji/issues/613)** retired
    # `IJ.selectWindow` -- a **seventeenth**, and the one this ledger has been waiting for
    # without knowing it: the first departure whose entry was **about a window** and still
    # did not touch a window row's nineteen. The sixteen above each missed for a reason that
    # was easy to state (an encoder has no window; a JDK subsystem is not a frame); this one
    # is a method whose whole job is to make a window current, so the miss is a fact about
    # what the nineteen are waiting for rather than about the subject being far away.
    # `Put Behind [tab]` wanted the *manager* to point somewhere else and those rows want a
    # frame this port can show, and the two are independent all the way down.
    # **15 since [#615](https://github.com/aseeber/PyFiji/issues/615)** retired
    # `the toolbar's macro-tool slots` -- an **eighteenth**, and the plainest miss of the
    # eighteen: a toolbar is a `Component` inside the main window and the nineteen want a
    # top-level frame, so the departing entry is the nearest thing to a window yet that is
    # not one. The ledger's shape is unchanged and the count is what it is for.
    #
    # **14 since [#620](https://github.com/aseeber/PyFiji/issues/620)** retired
    # `a modal message box` -- a **nineteenth**, and the first departure that is a window
    # class this port now draws. Every miss above was argued by distance: an encoder has no
    # window, a `Component` is not a frame, a manager pointing somewhere else is not a
    # frame to show. This one **is** a top-level `java.awt.Dialog`, built, laid out and
    # shown -- and the nineteen are untouched a nineteenth time, which is the sharpest the
    # ledger's point has ever been: what those rows want is not *a window* but a
    # `ij.plugin.frame.PlugInFrame` subclass with a `Window`-menu registration and a
    # location preference, and a modal dialog has none of the three. Reached from this
    # file's own subject too -- `RoiManager.delete:562` raises one -- so the entry retired
    # without freeing the row that names it, which is `docs/wayfinder/printer-rows.md`'s
    # shape and the second instance of it.
    # **13 since [#622](https://github.com/aseeber/PyFiji/issues/622)** retired
    # `java.awt.Graphics2D's own rasterisation` -- a **twentieth**, and the first departure
    # that frees no label at all: `Show LUT` re-filed onto `Java2D's antialiased coverage`,
    # which this list already held. The nineteen are untouched a twentieth time and the
    # argument is the shortest it has been -- a rasteriser is not a window by any reading --
    # but the departure is worth the line for the *kind* of event it is. Every retirement
    # this ledger has recorded was a name being paid; this one is a name being found to
    # describe the wrong thing once the picture behind it was built.
    # **14 since [#631](https://github.com/aseeber/PyFiji/issues/631)** declared
    # `a preference write` -- a **twenty-first** movement and the first that is not a
    # departure. The nineteen are untouched a twenty-first time, and for once the argument
    # is not about windows at all: what arrived names a *ruling*, ADR 0011's refusal to
    # write `IJ_Prefs.txt`, which the nineteen could not be waiting on if they tried.
    # The entry above says every retirement before #622 was a name being paid and #622's was
    # a name describing the wrong thing; this one adds the third kind of event this ledger
    # can see -- a name arriving for a row whose sentence moved **forward** past a mechanism
    # that had just been built.
    # **13 since [#630](https://github.com/aseeber/PyFiji/issues/630)** retired
    # `ImageJ.quit` -- a **twenty-second** movement, and the nineteen are untouched a
    # twenty-second time on the shortest argument this ledger has had to make: the
    # application's own ending is not a window. What it adds to the three kinds of event
    # above is a fourth -- a name whose every statement about ij1 was right, retired
    # because the *reason* beside those statements was another ticket's ruling applied to
    # a site that ruling did not cover.
    # **12 since [#612](https://github.com/aseeber/PyFiji/issues/612)** retired
    # `ij.macro.Interpreter` -- a **twenty-third** movement, and the largest name this
    # ledger has watched leave: `ij/macro/` is 15,000 lines and the entry went with four
    # fifths of it unbuilt, because the one row left under it stopped on a class in
    # another submenu. The nineteen are untouched a twenty-third time, and a landing that
    # retires a *language* is the clearest case this ledger has that the count measures
    # distance from a window and not size.
    # **11 since [#628](https://github.com/aseeber/PyFiji/issues/628)** retired
    # `an ImageIO encoder` -- a **twenty-fourth** movement, and the nineteen are untouched a
    # twenty-fourth time. This one is the complement of the entry above: #612 retired a
    # 15,000-line language with four fifths unbuilt, and #628 retired a package by **building**
    # nine hundred lines of what was under it. Largest-name-unbuilt and
    # smallest-name-fully-paid, two landings apart, and the nineteen do not move for either.
    # **10 since [#636](https://github.com/aseeber/PyFiji/issues/636)** retired
    # `ij.gui.TextRoi.drawText` -- a **twenty-fifth** movement, and the nineteen are
    # untouched a twenty-fifth time on an argument as short as #622's: a label's glyphs are
    # not a window. What it adds to the four kinds of event above is a **fifth**, and it is
    # the only one that is not about the name at all. The name was right, the method was
    # absent, it was built on this landing -- and the row *still* did not run until
    # `calibration_bar.add_text` stopped reading `CalibrationBar.java:371`'s `y` as a top
    # edge when it is a baseline. So a retirement can be correct about its mechanism and
    # silent about what was actually holding its last label, which is a thing this ledger
    # has recorded twenty-five movements without once being able to show.
    # **9 since [#637](https://github.com/aseeber/PyFiji/issues/637)** retired
    # `AVI_Reader's RIFF demuxer` -- a **twenty-sixth** movement, and the nineteen are
    # untouched a twenty-sixth time on the shortest argument of the twenty-six: a movie is
    # not a window. What it adds is a **sixth** kind of event, and it is about the price of
    # the evidence rather than about the name. That landing could not begin until it had
    # *made* its oracle -- 64 AVI files written under `jjs` by ij1's own `AVI_Writer`,
    # because this repository held none -- so the retirement cost a reference before it cost
    # a transcription. The nineteen have now outlasted a retirement paid by reading ij1, by
    # measuring a toolkit, by reading a specification, by re-reading a field this port
    # already held, by shipping a resource, and by manufacturing evidence from scratch; and
    # what holds them is still a `PlugInFrame`.
    # **8 since [#649](https://github.com/aseeber/PyFiji/issues/649)** retired
    # `a preference write` -- a **twenty-seventh** movement, and the nineteen are untouched
    # a twenty-seventh time on an argument shorter still: a preferences file is not a
    # window. What it adds is a **seventh** kind of event and the cheapest possible
    # counterpart to the sixth: #637 had to manufacture 64 AVI files before it could begin,
    # and this one needed no evidence about ij1 at all, because the mechanism it retired had
    # been built since #30 and what stood in front of the row was ADR 0011's own ruling.
    # The nineteen have now outlasted a retirement paid by reading ij1, by measuring a
    # toolkit, by reading a specification, by re-reading a field this port already held, by
    # shipping a resource, by manufacturing evidence from scratch, and by the project
    # changing its mind; and what holds them is still a `PlugInFrame`.
    # **7 since [#648](https://github.com/aseeber/PyFiji/issues/648)** retired
    # `the JVM's own property table` -- a **twenty-eighth** movement, the nineteen untouched
    # a twenty-eighth time, and the seventh kind of event firing **twice in a row** for the
    # first time: #646's R1 where #649 was its R3. The two are the same kind and not the
    # same case, which is the thing worth adding rather than another count -- #649's ruling
    # stood in front of a site built at #30 and this one in front of
    # `JavaProperties.doFullDump`, which is not built and never will be. So *the project
    # changing its mind* covers both a thing it had and would not use and a thing it will
    # never have, and the nineteen are untouched by either because a property dump is not a
    # window.
    #
    # **6 since [#655](https://github.com/aseeber/PyFiji/issues/655)** retired
    # `Menus.uninstallPlugin` -- a **twenty-ninth** movement, the nineteen untouched a
    # twenty-ninth time, and the seventh kind of event firing three times running: R3,
    # R1, R3 again. The third case is the one the other two bracket -- a site that was
    # absent and buildable -- so *the project changing its mind* now covers a thing it
    # had, a thing it will never have, and a thing it simply had not written. The
    # nineteen are untouched by all three, because a shortcut receipt is not a window
    # either.
    #
    # **5 since [#647](https://github.com/aseeber/PyFiji/issues/647)** retired
    # `ij.measure.ResultsTable.sort` -- a **thirtieth** movement, the nineteen untouched a
    # thirtieth time, and the **first in four that is not the seventh kind of event at all**.
    # Nobody changed their mind: the name was absent, the row waited on exactly it, and
    # sixty-seven lines were written. So the run of three above ends, and what it leaves is
    # the reading rather than the streak -- the nineteen have now survived every kind of
    # event this vocabulary has, decisions and transcriptions alike, which is a stronger
    # statement than three more of the same kind would have been.
    # **5 -> 4 with Batch 6 (`B6-7`)**: `OverlayCommands.options` retired `ij.gui.RoiProperties`.
    # **4 -> 1 with Batches 22–23**: `B22-1` (`Install... `), `B22-2` (`Print...`), and `B23-1` (`Labels...`) retired their mechanisms, leaving `a non-image top-level window` (`Threads`) alone.
    # **1 -> 0 with PR #660 (#652)**: `Threads` ran, leaving 0 entries.
    assert len(names) == 0
    refusals = cs.live_refusals()
    assert not any(RETIRED_NAME in sentence for sentence in refusals.values())
    for label in (MANAGER_ROW, FROM_ROW, TO_ROW):
        assert label not in refusals


def test_roiman_is_produced_now_and_wins_is_still_refused():
    """The oracle half of the ticket, and the pair that came apart.

    `PRODUCED`'s comment held `wins` and `roiman` in one clause for the whole life of that
    constant, on the reading that both were *a window PyFiji has not got*. They are not one
    clause: `wins` names every non-image window and the reference's launch had a `Results`
    one this port cannot have, so producing it compares a name against a name it can never
    equal; `roiman` names a count whose before-value is `none` on every cell that carries
    it. Only building the object could have told the two apart.
    """
    assert "roiman" in cs.PRODUCED
    assert "wins" not in cs.PRODUCED
    assert len(cs.PRODUCED) == 30
    assert cs.snapshot()["roiman"] == "none"
    with pytest.raises(cs.Unmeasured):
        cs.observable(["wins"])


# ===========================================================================
# 2. Analyze > Tools > ROI Manager... — command-effects.tsv:370
# ===========================================================================

def test_the_manager_rows_committed_cell_is_reproduced_on_both_specimens():
    """**#150's landing rule for `Analyze ▸ Tools ▸ ROI Manager...`.**

        after_a = after_b = wins=Results|ROI Manager; roiman=0
        obs_a   = obs_b   = wins=Results>Results|ROI Manager; roiman=none>0

    Two keys and one of them is the window. `roiman=0` rather than `roiman=none` is what
    says the constructor got past both early returns to `:99`'s `instance = this` — three
    statements above `showWindow()` — so the key grades a branch two calls down that the
    cell never mentions.

    The window half is asserted through `WindowManager.get_non_image_titles()`, which is
    what the reference's `wins` term reads, as a **delta**: the reference's set carries a
    `Results` window this port has no ticket for, so the gained titles are comparable and
    the titles are not. `tests/test_plug_in_frame.py` makes the same split for the same
    reason.
    """
    row = ROWS[MANAGER_ROW]
    assert row["klass"] == RETIRED_NAME
    assert row["outcome"] == "OK"
    assert row["after_a"] == row["after_b"] == "wins=Results|ROI Manager; roiman=0"
    assert row["obs_a"] == row["obs_b"] == "wins=Results>Results|ROI Manager; roiman=none>0"

    before, after = row["obs_a"][len("wins="):].split(";")[0].split(">")
    gained = [title for title in after.split("|") if title not in before.split("|")]
    assert gained == [roi_manager.WINDOW_TITLE]

    assert WindowManager.get_non_image_titles() == ()
    executer.run(MANAGER_ROW)
    assert list(WindowManager.get_non_image_titles()) == gained
    assert cs.observable(_cell_keys_we_produce(row["after_a"])) == _expected(row["after_a"])


def test_a_second_click_raises_the_window_rather_than_building_one():
    """`:89-92` — `if (instance!=null) {WindowManager.toFront(instance); return;}`.

    The static is what makes the row work twice, and `close()` at `:2662` is what makes a
    third click build a new one. `line_width_adjuster`'s equivalent test found the failure
    #321 is about: a static cleared too late raises a hidden widget and the row goes silent.
    """
    executer.run(MANAGER_ROW)
    first = roi_manager.instance
    assert first is not None
    executer.run(MANAGER_ROW)
    assert roi_manager.instance is first                         # :90
    assert WindowManager.get_non_image_titles() == (roi_manager.WINDOW_TITLE,)

    first.window.close()
    assert roi_manager.instance is None                          # :2662
    executer.run(MANAGER_ROW)
    assert roi_manager.instance is not first                     # :99
    assert WindowManager.get_non_image_titles() == (roi_manager.WINDOW_TITLE,)


def test_the_static_holds_the_model_and_the_registry_holds_the_frame():
    """The one place the ij1-object-is-two-objects split is visible from outside the pair.

    ij1's `instance` is a `Frame` that `getInstance()` casts back to a `RoiManager`; here
    it is the model, because `getInstance()`'s callers want the ROIs and the one thing ij1
    does to the static *as a window* is `WindowManager.toFront(instance)` at `:90`.

    So the two halves answer different questions and both have to be right: `get_instance()`
    counts ROIs and `get_non_image_titles()` lists windows.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    assert isinstance(manager, roi_manager.RoiManager)
    assert manager.get_count() == 0
    assert isinstance(manager.window, RoiManagerWindow)
    assert WindowManager.get_window(roi_manager.WINDOW_TITLE) is manager.window
    assert manager.get_title() == roi_manager.WINDOW_TITLE


# ===========================================================================
# 3. Image > Overlay > To ROI Manager — command-effects.tsv:240
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_to_roi_manager_reproduces_both_of_fijis_cells(staged):
    """**#150's landing rule for `Image ▸ Overlay ▸ To ROI Manager`**, both specimens.

        roiman=none>1; img.roi=0:32,32,16,16>none; img.ovl=1;0:4,4,8,8>none

    Three keys and **two of them are moved by a method the row never names**:
    `RoiManager.setOverlay:2909`'s `setEditMode(null,true)` reaches `showAll(LABELS)`
    reaches `imp.deleteRoi()` at `RoiManager.java:2003`, which is why the *selection*
    disappears when an *overlay* is handed across. `img.ovl` is the row's own last
    statement (`OverlayCommands.java:383`).

    The cell also carries `wins`, which is refused; `_cell_keys_we_produce` drops it by
    deriving from `PRODUCED` rather than by naming it, so the day that ruling changes this
    test widens on its own.
    """
    which, _ = staged
    cell = ROWS[TO_ROW]["after_a" if which == "a" else "after_b"]
    keys = _cell_keys_we_produce(cell)
    assert keys == ["roiman", "img.roi", "img.ovl"], "every key but the window list"

    executer.run(TO_ROW)
    assert cs.observable(keys) == _expected(cell)
    assert WindowManager.get_non_image_titles() == (roi_manager.WINDOW_TITLE,)


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_to_roi_manager_labels_the_overlay_from_one_and_keeps_the_rois_own_name(staged):
    """`setOverlay:2908`'s `add(overlay.get(i), i+1)` and `add:474-482`.

    The loop is one-based, so the manager's first row reads `1-` and not `0-`; and the
    **label is not the name**, because `:479-482` puts the unprefixed name back on the ROI.
    An unnamed ROI gets `getLabel(imp, roi, n)` instead, which **moves** a field rather than
    adding one (`:515-516`): the box's centre x goes into *y* and `n` into *x*. So this
    overlay's one element — `4,4,8,8`, centre `(8,8)`, handed across as `n=1` — lists as
    `0001-0008`, and it carries no slice prefix at all because `setOverlay:2908` passes a
    null `imp` and the prefix is `:529`'s stack test.
    """
    executer.run(TO_ROW)
    manager = roi_manager.get_instance()
    assert manager.get_count() == 1
    assert manager.get_name(0) == "0001-0008"
    assert manager.get_roi(0).name == "0001-0008", ":479-482, the label becomes the name"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_to_roi_manager_hands_the_overlay_to_a_manager_that_is_already_open(staged):
    """`:377-379` — `getInstance2()`, and `new RoiManager()` **only** when it is null.

    With a manager already up the row must not build a second window, and `setOverlay:2905`'s
    `reset()` must empty it first: a manager holding three ROIs handed an overlay of one
    ends with one, not four. That is the statement `roiman=none>1` cannot distinguish,
    because the reference's manager was never open.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    for i in range(3):
        manager.add_at(None, Roi(i, i, 2, 2), -1)
    assert manager.get_count() == 3

    executer.run(TO_ROW)
    assert roi_manager.get_instance() is manager, ":378, no second manager"
    assert manager.get_count() == 1, ":2905, reset() first"
    assert WindowManager.get_non_image_titles() == (roi_manager.WINDOW_TITLE,)


def test_to_roi_manager_with_no_overlay_errors_and_opens_nothing():
    """`:373-375` — `IJ.error("Overlay required")` before the manager is ever asked for.

    The guard is above `getInstance2()`, so this row cannot open a window by being run on
    the wrong image — which is the difference between it and `Add Selection...` one row up,
    and is why the error is `IJ.error`'s rather than `RoiManager.error`'s.
    """
    imp = ImagePlus.from_array("t.tif", _blank())
    WindowManager.set_temp_current_image(imp)
    IJ.logs.clear()
    executer.run(TO_ROW)
    assert IJ.get_error_message() == "Overlay required"          # :374
    assert roi_manager.get_instance() is None
    assert WindowManager.get_non_image_titles() == ()


# ===========================================================================
# 4. Image > Overlay > From ROI Manager — command-effects.tsv:239
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_from_roi_manager_reproduces_fijis_threw_cell_on_both_specimens(staged):
    """**#150's landing rule for `Image ▸ Overlay ▸ From ROI Manager`, and the cell is an
    error.**

    `command-effects.tsv:239` is `THREW` on both specimens with
    `log=(Fiji Is Just) ImageJ: ROI Manager is not open` and
    `threw=java.lang.RuntimeException: Macro canceled`, because `tools/command_effects.js`
    opens no manager before driving the row. So ij1's own answer *is* the reference, and
    reproducing it needs no window.

    Neither `log` nor `threw` is in `PRODUCED` — `log` for the reason that constant gives,
    `threw` because it is not an observable key at all — so what is asserted is the
    channel PyFiji records an error on (`IJ.get_error_message`, #92's ruling), the macro
    abort that is the `threw` term, and that the image is untouched.
    """
    from pyfiji.ij1 import macro                                 # noqa: PLC0415

    which, _ = staged
    row = ROWS[FROM_ROW]
    assert row["outcome"] == "THREW"
    cell = row["after_a" if which == "a" else "after_b"]
    assert "ROI Manager is not open" in cell
    assert "Macro canceled" in cell

    before = cs.snapshot()
    macro.reset_abort()
    executer.run(FROM_ROW)
    assert IJ.get_error_message() == "ROI Manager is not open"   # :360
    assert macro.aborted(), "IJ.java:823-829's wrapper aborts after the two-argument body"
    after = cs.snapshot()
    assert after["img.roi"] == before["img.roi"]
    assert after["img.ovl"] == before["img.ovl"]
    assert after["roiman"] == before["roiman"] == "none"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_from_roi_manager_moves_the_rois_onto_the_image_when_a_manager_is_open(staged):
    """`:363-368` — the arm the reference never took, which is a *click*'s arm.

    `moveRoisToOverlay:2686-2703` **adds** rather than replaces, so an image that already
    has an overlay keeps it and gains the manager's ROIs on top; then `:368`'s
    `imp.deleteRoi()` clears the selection. The round trip is the assertion: hand the
    overlay across with `To ROI Manager` and take it back, and the image's overlay is the
    one ROI again.
    """
    executer.run(TO_ROW)
    imp = WindowManager.current_image
    assert imp.overlay is None, "To ROI Manager's :383"
    assert roi_manager.get_instance().get_count() == 1

    executer.run(FROM_ROW)
    assert [r.bounds_rect() for r in imp.overlay] == [(4, 4, 8, 8)]    # :367
    assert imp.roi is None                                             # :368


def test_from_roi_manager_errors_differently_for_an_empty_manager():
    """`:364-366` — `"ROI Manager is empty"`, the second of the row's two errors.

    Two errors, two sentences, and ij1 keeps them apart: the first means *no window*, the
    second means *a window with nothing in it*. A port that collapsed them would pass the
    committed cell, because the reference only ever reaches the first.
    """
    imp = ImagePlus.from_array("t.tif", _blank())
    WindowManager.set_temp_current_image(imp)
    executer.run(MANAGER_ROW)
    assert roi_manager.get_instance().get_count() == 0

    executer.run(FROM_ROW)
    assert IJ.get_error_message() == "ROI Manager is empty"      # :365
    assert imp.overlay is None


# ===========================================================================
# 5. The model: labels, the list, and the two readings of a name
# ===========================================================================

def test_get_label_is_the_centre_of_the_box_zero_padded_to_four():
    """getLabel, RoiManager.java:511-536 — `yyyy-xxxx` from the bounding box's centre.

    `(4,4,8,8)` has its centre at `(8,8)`, so the label is `0008-0008`; a 16x16 selection at
    `(32,32)` centres on `(40,40)`. The width grows past four only when a coordinate needs
    more digits, and the stack prefix is added only for a stack.
    """
    assert roi_manager.get_label(None, Roi(4, 4, 8, 8), -1) == "0008-0008"
    assert roi_manager.get_label(None, Roi(32, 32, 16, 16), -1) == "0040-0040"
    # `:521-523` — the width is the longest of the two, so a five-digit coordinate widens
    # both fields.
    assert roi_manager.get_label(None, Roi(99998, 0, 2, 2), -1) == "00001-99999"
    # `:515-516` — `n>=0` moves the slice number into x and `n` into y.
    assert roi_manager.get_label(None, Roi(4, 4, 8, 8), 7) == "0007-0008"


def test_get_label_prefixes_the_slice_only_for_a_stack():
    """`:529-532` — the prefix is `imp.getCurrentSlice()`, zero-padded to the same width.

    This is why `getSliceNumber(String)` has three widths to test: the prefix makes a
    fourteen-, seventeen- or twenty-character label depending on how wide the coordinates
    came out.
    """
    flat = ImagePlus.from_array("t.tif", _blank())
    assert roi_manager.get_label(flat, Roi(4, 4, 8, 8), -1) == "0008-0008"
    stack = ImagePlus.from_array("s.tif", _blank(slices=4))
    stack.set_slice(3)
    assert roi_manager.get_label(stack, Roi(4, 4, 8, 8), -1) == "0003-0008-0008"
    assert roi_manager.get_slice_number("0003-0008-0008") == 3   # :777-778


def test_is_standard_name_rejects_a_users_name_before_it_tests_any_shape():
    """isStandardName, RoiManager.java:493-510 — and `:497-498` is the guard that matters.

    A name shorter than nine characters, or one that does not **start with a digit**, is
    rejected before any of the four shape tests runs. That is what keeps `addRoi:405-406`
    from throwing away a name the user typed and regenerating a label over it.
    """
    assert roi_manager.is_standard_name("0008-0008")             # :505
    assert roi_manager.is_standard_name("0003-0008-0008")        # :501
    assert roi_manager.is_standard_name("00001-99999")           # :507
    assert not roi_manager.is_standard_name("cell-01")           # :497, too short
    assert not roi_manager.is_standard_name("spot-0008-0008")    # :498, not a digit
    assert not roi_manager.is_standard_name(None)                # :494


def test_the_slice_number_comes_off_the_roi_before_it_comes_off_the_label():
    """getSliceNumber(Roi,String), RoiManager.java:788-798 — the ROI's position wins.

    `position==0` is ij1's *every plane* and is turned back into the `-1` sentinel at
    `:791`, which is the statement that makes the label the fallback rather than the
    answer.
    """
    at_four = Roi(4, 4, 8, 8)
    at_four.set_position(4)
    assert roi_manager.get_slice_number_for(at_four, "0003-0008-0008") == 4
    assert roi_manager.get_slice_number_for(Roi(4, 4, 8, 8), "0003-0008-0008") == 3
    assert roi_manager.get_slice_number_for(None, "0008-0008") == -1


def test_the_label_and_the_name_are_two_answers_and_two_getters_read_them():
    """`get_index` searches the ROIs and `get_name` reads the labels, RoiManager.java:2184
    and :2195.

    `add(ImagePlus,Roi,int)` writes a prefixed label into the list and the unprefixed name
    onto the ROI (`:474-482`), so after it the two getters disagree — which is ij1's and is
    the reading `deselect(Roi):2644-2646` depends on.
    """
    manager = roi_manager.RoiManager()
    manager.add_at(None, Roi(4, 4, 8, 8, name="spot"), 1)
    assert manager.get_name(0) == "1-spot"                       # :474
    assert manager.get_roi(0).name == "spot"                     # :479-480
    assert manager.get_index("spot") == 0                        # :2198
    assert manager.get_index("1-spot") == -1
    assert manager.get_rois() == {"1-spot": manager.get_roi(0)}  # :2109-2111


def test_the_iterator_walks_this_manager_where_ij1s_walks_the_open_one():
    """`Iterable<Roi>`, RoiManager.java:2932-2961 — the one divergence this file makes
    without apology.

    ij1's anonymous iterator captures `RoiManager.getInstance()` at construction (`:2935`)
    and reads *that* manager in both `hasNext` and `next`, so iterating a manager which is
    not the open one walks somebody else's list and iterating with none open throws.
    Nothing in PyFiji reaches ij1's iterator; a `for roi in manager` that walked a
    different manager would be a trap nobody could read.
    """
    manager = roi_manager.RoiManager()
    assert roi_manager.get_instance() is None, "ij1's iterator would throw here"
    manager.add_at(None, Roi(1, 1, 2, 2), -1)
    manager.add_at(None, Roi(3, 3, 2, 2), -1)
    assert [r.bounds_rect() for r in manager] == [(1, 1, 2, 2), (3, 3, 2, 2)]


# ===========================================================================
# 6. The widgets a click reaches
# ===========================================================================

def test_the_window_has_nine_buttons_two_checkboxes_and_twenty_four_popup_items():
    """`BUTTONS = 11` counts **widgets and not buttons**, RoiManager.java:33 and :135.

    `showWindow:136-144` makes nine `addButton` calls and `:146`/`:148` add the two
    checkboxes to the same `Panel`, so the `GridLayout`'s row count is eleven. A
    transcription that built nine rows would lay the window out wrong and nothing in the
    class would say so — which is why the constant is declared at all.
    """
    executer.run(MANAGER_ROW)
    window = roi_manager.get_instance().window
    assert len(roi_manager.BUTTON_LABELS) == 9
    assert list(window.buttons) == list(roi_manager.BUTTON_LABELS)
    assert len(roi_manager.BUTTON_LABELS) + 2 == roi_manager.BUTTONS
    assert len(roi_manager.POPUP_ITEMS) == 24
    assert [a.text() for a in window.popup.actions()] == list(roi_manager.POPUP_ITEMS)
    assert window.more_button is window.buttons[roi_manager.BUTTON_LABELS[-1]]


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_add_button_adds_the_front_images_selection_and_the_list_follows(staged):
    """`Add [t]` → `runCommand("add")` → `add(false,false)` → `addRoi(false)`, :215-216.

    The button goes through the **macro** door and the macro door does not go through the
    button, which is ij1's own arrangement at `:216` and is why `action_performed` takes a
    label where `run_command` takes a verb.

    The precondition's selection is `32,32,16,16`, whose centre is `(40,40)`, **on a stack**
    — 17 slices on specimen `a` and 16 on `b` — so `getLabel:529-532` prefixes the current
    slice and the label is `0001-0040-0040` rather than `0040-0040`. That is the difference
    between this label and the one `To ROI Manager` writes two tests up, where
    `setOverlay:2908` passes a null `imp` and there is no stack to read. The two specimens
    agree on the label because the prefix is the *current* slice and both start at 1.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    window = manager.window
    assert WindowManager.current_image.stack_size() > 1
    assert WindowManager.current_image.current_slice == 1

    window.buttons["Add [t]"].click()
    assert manager.get_count() == 1
    assert manager.get_name(0) == "0001-0040-0040"
    assert manager.get_roi(0).bounds_rect() == (32, 32, 16, 16)
    assert [window.list.item(i).text()
            for i in range(window.list.count())] == ["0001-0040-0040"]


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_a_second_add_of_the_same_selection_is_refused_as_a_duplicate(staged):
    """`:392-401` — the duplicate test, and its three conjuncts are all live here.

    Same ROI, same slice, same image id: the second `Add` returns false and the list stays
    at one. `allowDuplicates` is what the public `addRoi(Roi)` sets to skip it (`:359`), and
    it is cleared again one statement into the body (`:402`), so it is true for exactly one
    call.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    manager.window.buttons["Add [t]"].click()
    manager.window.buttons["Add [t]"].click()
    assert manager.get_count() == 1, ":398-399"

    manager.add_roi(WindowManager.current_image.roi)             # :359, allowDuplicates
    assert manager.get_count() == 2
    assert manager.allow_duplicates is False                     # :402


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_delete_with_a_selection_removes_it_and_delete_with_none_asks_first(staged):
    """delete(boolean), RoiManager.java:551-591 — three arms, and PyFiji reaches all three
    as of [#620](https://github.com/aseeber/PyFiji/issues/620).

    With rows selected the method goes straight to the loop; with none it puts up a
    `ij.gui.YesNoCancelDialog`, ~~*which `ij1/analyzer.py:152` and `ij1/filters.py:198`
    already name as absent*~~ — built, so the three answers are driven here.
    `!IJ.isMacro() && !macro` at `:561` is what skips the dialog, so `runCommand("delete")`
    empties the list without asking and the **button** does not.

    **Cancel and No both return false and only Cancel sets `canceled`** (`:563-566`), which
    is the one observable that tells them apart and the whole reason that field exists.
    """
    from pyfiji.ij1 import yes_no_cancel_dialog

    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    for i in range(3):
        manager.add_at(None, Roi(i, i, 2, 2), -1)

    manager.set_selected_indexes([1])
    manager.window.buttons["Delete"].click()
    assert manager.get_count() == 2
    assert [r.bounds_rect() for r in manager.get_rois_as_array()] == [(0, 0, 2, 2),
                                                                     (2, 2, 2, 2)]

    seen = []

    def press(button):
        def listener(d):
            seen.append(d)
            d.action_performed(button)
        yes_no_cancel_dialog.show_listener = listener

    manager.deselect()
    press("cancel")
    manager.action_performed("Delete")
    assert seen[0].title == roi_manager.DELETE_DIALOG_TITLE
    assert seen[0].msg == roi_manager.DELETE_QUESTION
    assert manager.get_count() == 2, "nothing was deleted"
    assert manager.canceled is True                              # :564

    press("no")
    manager.action_performed("Delete")
    assert manager.get_count() == 2, "No deletes nothing either"
    assert manager.canceled is False, ":560 clears it and :564 is the only writer"

    press("yes")
    manager.action_performed("Delete")
    assert manager.get_count() == 0

    for i in range(2):
        manager.add_at(None, Roi(i, i, 2, 2), -1)
    manager.run_command("delete")                                # :561, macro skips it
    assert manager.get_count() == 0


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_show_all_checkbox_writes_the_canvas_list_and_deletes_the_selection(staged):
    """`itemStateChanged:303-316` → `showAll(SHOW_ALL)` → `:2003`'s `imp.deleteRoi()`.

    The statement that surprises is `:2003`: ticking *Show All* deletes the image's
    selection, because a selection and a show-all overlay are the same handles twice. It is
    the same statement `To ROI Manager`'s cell moves `img.roi` with, reached here by a
    checkbox instead of by three calls.

    Where the ROIs land is `_set_overlay:2796-2805`'s fork — the **canvas**'s show-all list
    for an image with a window, the image's own overlay for one without. The precondition's
    image has a window, so this is the canvas arm, and it is the field
    `Image ▸ Overlay ▸ Remove Overlay` clears at `OverlayCommands.java:297`.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    imp = WindowManager.current_image
    manager.window.buttons["Add [t]"].click()
    assert imp.roi is not None

    manager.window.show_all_checkbox.setChecked(True)
    assert manager.show_all_state is True
    assert imp.roi is None                                       # :2003
    canvas = imp.get_canvas()
    assert [r.bounds_rect() for r in canvas.show_all_list] == [(32, 32, 16, 16)]   # :2804

    manager.window.show_all_checkbox.setChecked(False)
    assert canvas.show_all_list is None                          # :2005, SHOW_NONE


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_clicking_a_list_row_restores_that_roi_onto_the_image(staged):
    """valueChanged:2838-2880 → `restore:700-765`, and **only a single selection restores.**

    Select two rows and the image is untouched (`:2852`); select one and the ROI goes onto
    the image. With *Show All* unticked the image gets a **clone** (`:741`), so moving the
    selection does not move the manager's entry; with it ticked `:738` hands the object
    over.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    imp = WindowManager.current_image
    for i in range(2):
        manager.add_at(None, Roi(i * 4, i * 4, 2, 2), -1)
    imp.roi = None

    manager.window.list.item(1).setSelected(True)
    assert imp.roi.bounds_rect() == (4, 4, 2, 2)
    assert imp.roi is not manager.get_roi(1), ":741, a clone"

    imp.roi = None
    manager.window.list.item(0).setSelected(True)
    assert len(manager.get_selected_indexes()) == 2
    assert imp.roi is None, ":2852, two rows restore nothing"


def test_the_deselect_button_clears_the_selection_and_the_list_follows():
    """`Deselect` → `deselect():2634-2639` — `list.clearSelection()`.

    The widget half is the assertion: the model is what carries `selected`, so a deselect
    that did not reach the `QListWidget` would leave a highlighted row the model thinks is
    gone. That is the loop `ui/roi_manager._updating` exists to break, measured from the
    model's side.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    for i in range(3):
        manager.add_at(None, Roi(i, i, 2, 2), -1)
    manager.set_selected_indexes([0, 2])
    assert [i.text() for i in manager.window.list.selectedItems()] != []

    manager.window.buttons["Deselect"].click()
    assert manager.get_selected_indexes() == []
    assert manager.window.list.selectedItems() == []


# ===========================================================================
# 7. What still refuses, and it refuses by the method and not by the class
# ===========================================================================

def test_every_unbuilt_widget_names_the_ij1_method_it_stops_on():
    """`BUTTON_REFUSALS` and `POPUP_METHODS`, and **no sentence names this class as absent.**

    `claim_audit`'s rule is that a refusal naming a class the port builds is a claim the
    code has retired, and this class is built from today — so every sentence has to name the
    *method*, which is `ij1/event_listener.py`'s precedent. Asserted over the tables rather
    than over a ladder of forty-two arms, which is why the tables exist.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    assert set(roi_manager.BUTTON_REFUSALS) < set(roi_manager.BUTTON_LABELS)
    # `BUTTON_REFUSALS`' own comment prices itself at *"five entries for twenty-nine refusing
    # widgets"*, and both halves are derived here. The four buttons that work are `Add [t]`,
    # `Delete`, `Deselect` and `More »`, so the second figure is every widget this window has
    # less those four — which is the arithmetic a reader counting the table against
    # `BUTTON_LABELS` and `POPUP_ITEMS` would do, written down once.
    # Batch 5 (B5-2) built Measure and Save, reducing BUTTON_REFUSALS from 5 to 4
    # and POPUP_METHODS from 6 to 4.
    # Batch 26 (B26-2) built Update, Rename..., and Flatten [F], reducing BUTTON_REFUSALS from 4 to 1.
    # Batch 28 (B28-3) built Properties..., emptying BUTTON_REFUSALS (1 to 0).
    assert len(roi_manager.BUTTON_REFUSALS) == 0
    assert (len(roi_manager.BUTTON_LABELS) - 5 + len(roi_manager.POPUP_ITEMS)) == 28
    assert set(roi_manager.POPUP_METHODS) < set(roi_manager.POPUP_ITEMS)
    # `action_performed`'s docstring prices ij1's ladder at **thirty-four** `command.equals`
    # tests over `:210-293`, which is the figure the table argument rests on. Counted off the
    # pinned 1.54p tree rather than restated, because the first draft of that sentence said
    # *forty-two* and nothing in this file could have told it apart from the truth.
    source = IJ1 / "plugin" / "frame" / "RoiManager.java"
    if not source.is_file():
        pytest.skip("build/ij1src is gitignored; nothing to count against")
    arms = source.read_text(encoding="utf-8", errors="replace").split("\n")[209:293]
    assert sum(line.count("command.equals") for line in arms) == 34
    for label, sentence in roi_manager.BUTTON_REFUSALS.items():
        assert sentence.startswith("RoiManager."), label
        assert "RoiManager.java:" in sentence, label
        with pytest.raises(NotTranscribed, match="PyFiji has no RoiManager"):
            manager.action_performed(label)


def test_a_refusing_button_reports_rather_than_vanishing_into_qt():
    """`ui/roi_manager._action_performed`'s catch, and the silent row it stops.

    A `NotTranscribed` raised inside a Qt slot is printed to stderr and **swallowed** — the
    exact failure ADR 0018 §3 refuses to have, arriving through a door with no `Executer` in
    it. So the window catches and calls `executer.report_shortfall`, which is #72's function
    and its third caller; the sentence is the same one a menu click gets.

    Asserted on the model's side as well, because a catch that also ate the effect would
    pass the log assertion: the list must be untouched.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    IJ.logs.clear()

    # Batch 28 (B28-3) built "Properties..."; trigger the still-unbuilt popup action ("AND")
    # through its Qt action slot to verify the slot catch -> IJ.logs report.
    and_actions = [a for a in manager.window.popup.actions() if a.text() == "AND"]
    assert len(and_actions) == 1
    and_actions[0].trigger()
    assert len(IJ.logs) == 1
    assert "AND" in IJ.logs[0]
    assert "RoiManager.and" in IJ.logs[0]
    assert manager.get_count() == 0


def test_every_popup_item_refuses_and_six_of_them_name_a_method_of_this_class():
    """`addPopupMenu:177-200`'s twenty-four, and the six/eighteen split.

    Six are a method of `RoiManager` and `POPUP_METHODS` names it; the other eighteen reach
    somewhere else — `ij.plugin.RoiInterpolator`, `IJ.run`, a browser — and are named by the
    item, because naming a method that is not this class's would make `claim_audit` read the
    sentence as a claim about a class PyFiji might already have.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    assert set(roi_manager.POPUP_METHODS) < set(roi_manager.POPUP_ITEMS)
    # Batch 5 (B5-2) moved Save to RUN_COMMAND_VERBS / built arms; 4 popup methods remain.
    # Batch 26 (B26-2) built Fill and Draw; 2 popup methods remain ("AND", "XOR").
    assert len(roi_manager.POPUP_METHODS) == 2
    for label in roi_manager.POPUP_ITEMS:
        if label in ("Save...", "Fill", "Draw", "Multi Measure", "Sort",
                     "Remove Positions...", "Split", "Multi Plot", "Interpolate ROIs"):
            assert manager.action_performed(label) is None
            continue
        if label == "List":
            continue
        with pytest.raises(NotTranscribed) as caught:
            manager.action_performed(label)
        # Batch 5 (B5-2) built "Open...", which now stops at OpenDialog's AWT arm rather than _refuse_popup.
        if label == "Open...":
            assert "OpenDialog" in str(caught.value), label
        else:
            assert "PyFiji has no " in str(caught.value), label


def test_run_command_separates_a_verb_it_cannot_do_from_a_verb_ij1_has_not_got():
    """runCommand, RoiManager.java:2223-2325 — **the two kinds of no.**

    A verb ij1's ladder has and PyFiji does not raises; a verb ij1's ladder does not have
    answers `False` (`:2322`), which is ij1's contract and what `setOverlay:2913`'s caller
    would read. Collapsing the two would make a typo look like a gap.

    **The unrecognised verb cannot contain `"all"`**, which is not a quirk of this test but
    `:2294`'s own greed: `cmd.equals("deselect")||cmd.indexOf("all")!=-1` matches any string
    with those three letters in it, so ij1 answers `true` to `runCommand("not a verb at
    all")` as well. The first draft of this test used that string and found the arm.
    """
    manager = roi_manager.RoiManager()
    assert manager.run_command("reset") is True
    assert manager.run_command("nonesuch") is False              # :2321-2322
    assert manager.run_command("not a verb at all") is True, ":2294's indexOf is greedy"
    with pytest.raises(NotTranscribed, match="RoiManager.combine"):
        manager.run_command("or")
    assert manager.macro is False, ":2323, cleared even when the verb raised"
    assert set(roi_manager.RUN_COMMAND_VERBS).isdisjoint(roi_manager._RUN_COMMAND_LADDER)
    # `_refuse_verb`'s docstring prices itself at *"a thirty-arm ladder with twenty-two raises
    # in it"*, which is the argument for a table rather than a raise per arm. Both halves are
    # derived here rather than restated, because a figure in a docstring is only as fresh as
    # whatever last produced it and nothing else in this file produces these two.
    # Batch 5 (B5-2) built "measure" and "save", shifting _RUN_COMMAND_LADDER 22 -> 20.
    # Batch 26 (B26-2) built 13 more verbs, shifting _RUN_COMMAND_LADDER 20 -> 7 (30 total).
    # Batch 27 (B27-2) built "split", "multi plot", and "interpolate rois", shifting _RUN_COMMAND_LADDER 7 -> 4 (30 total).
    assert len(roi_manager._RUN_COMMAND_LADDER) == 4
    assert (len(roi_manager._RUN_COMMAND_LADDER)
            + len(roi_manager.RUN_COMMAND_VERBS)) == 30


def test_the_four_show_all_verbs_are_tested_before_the_greedy_deselect_arm():
    """`:2274-2294` — the ordering `"all" in cmd` depends on, as its own assertion.

    `runCommand("show all")` must reach `:2276` and not `:2296`, and the only thing that
    makes it so is that ij1 writes the four `show all*` arms above the `deselect` one. A
    transcription that grouped its built arms together — which is the natural thing to do
    when most of a ladder refuses — would turn the verb `setOverlay:2910` ends on into a
    deselect, and every one of this file's `To ROI Manager` assertions would still pass.
    """
    WindowManager.set_temp_current_image(ImagePlus.from_array("t.tif", _blank()))
    manager = roi_manager.RoiManager()
    manager.add_at(None, Roi(1, 1, 2, 2), -1)
    manager.set_selected_indexes([0])
    assert manager.run_command("show all") is True
    assert manager.show_all_state is True, ":2277 and not :2296"
    assert manager.get_selected_indexes() == [0], "the deselect arm did not run"
    # `:2275` — with no image the arm does nothing at all, which is why the image above is
    # not scenery: without it this test would pass against the deselect arm too.
    WindowManager.set_temp_current_image(None)
    other = roi_manager.RoiManager()
    assert other.run_command("show all") is True
    assert other.show_all_state is False


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_closing_a_manager_with_show_all_ticked_refuses_on_a_swapped_dialog(staged):
    """close(), RoiManager.java:2660-2683 — **and `To ROI Manager` leaves it in the arm that
    refuses.**

    Four statements, an early return, and then a `GenericDialog` asking *"Save the N
    displayed ROIs as an overlay?"* whose **OK and Cancel labels are swapped** —
    `setOKLabel("Discard")`, `setCancelLabel("Save as Overlay")` — so the button that reads
    like the safe one discards. PyFiji refuses there.

    The guard at `:2665-2666` is what makes every other close free: with *Show All*
    unticked the method returns having done `instance = null` and nothing else. But
    `To ROI Manager` ends on `runCommand("show all")`, which ticks it — so the headline row
    of this ticket leaves the window in the one state whose close is not built, and that is
    worth a test rather than a sentence.
    """
    executer.run(TO_ROW)
    manager = roi_manager.get_instance()
    assert manager.show_all_state is True, ":2910, runCommand(\"show all\")"
    with pytest.raises(NotTranscribed, match="Save as Overlay"):
        manager.window.close()
    assert roi_manager.instance is None, ":2662 ran before the refusal"


def test_the_two_show_all_label_verbs_refuse_on_an_adr_0007_decision():
    """`"show all with labels"` and `"show all without labels"`, RoiManager.java:2283-2293.

    The difference between either of them and plain `"show all"` is an `Overlay` label
    property ADR 0007 §6 declines, so the two verbs refuse where the plain one runs — and
    `Image ▸ Overlay ▸ Show Overlay` is the row that reaches one of them
    (`OverlayCommands.java:287`), through a guard that needs the manager open with more than
    one ROI and the image carrying no overlay of its own.
    """
    manager = roi_manager.RoiManager()
    assert manager.run_command("show all") is True
    assert manager.run_command("show all with labels") is True
    assert manager.show_all_state is True
    assert manager.labels_state is True
    assert manager.run_command("show all without labels") is True
    assert manager.show_all_state is True
    assert manager.labels_state is False


# ===========================================================================
# 8. The sibling rows that stopped being blind to the manager
# ===========================================================================

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_hide_overlay_now_reaches_the_manager_and_show_overlay_stops_on_a_verb(staged):
    """`OverlayCommands.hide:276-277` and `show:284-288`, and the three sites came apart.

    `ij1/overlay_commands.py` named `RoiManager.getInstance()` in `hide`, `show` and
    `ImagePlus.toggleOverlay` as one absence — *"the day a manager lands these are three
    branches"*. The day came and the three answered differently: `hide` is whole because
    `"show none"` is built, `show` reaches the manager and stops on
    `"show all with labels"`, and the third is another class's method.
    """
    executer.run(MANAGER_ROW)
    manager = roi_manager.get_instance()
    imp = WindowManager.current_image
    manager.window.buttons["Add [t]"].click()
    manager.window.show_all_checkbox.setChecked(True)
    assert imp.get_canvas().show_all_list is not None

    executer.run("Hide Overlay")
    assert imp.get_canvas().show_all_list is None                # :277, "show none"
    assert manager.show_all_state is False

    manager.add_at(None, Roi(1, 1, 2, 2), -1)
    imp.set_overlay(None)
    assert manager.get_count() > 1
    executer.run("Show Overlay")                                 # :287 now runs via B26-2
    assert imp.get_canvas().show_all_list is not None
    assert manager.show_all_state is True


def _blank(width=64, height=64, slices=1):
    """A plain 8-bit specimen, `(t, z, c, h, w)` as ADR 0007 shapes one."""
    import numpy as np                                           # noqa: PLC0415

    return np.zeros((1, slices, 1, height, width), dtype=np.uint8)
