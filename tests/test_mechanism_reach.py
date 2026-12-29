"""The reach reading, held to the two things it claims: the citation derives, the verdict cannot.

[#166](https://github.com/aseeber/PyFiji/issues/166) asked for the derived table that would turn
map [#140](https://github.com/aseeber/PyFiji/issues/140)'s 38-mechanism ranking into a query.
`tools/mechanism_reach.py` is the measurement that says there is no such table, plus the one
derived thing that survives — the shortest call path from a row's own arm to the mechanism's
site, which is a *candidate citation* and not a verdict.

THREE TIERS, AND THE THIRD IS THE POINT
=======================================
1. **The asset agrees with itself** — the site vocabulary against `MECHANISM_NAMES`, the
   calibration's digest, and the constant: `class` rules out **nothing** for every mechanism.
   Offline, so it runs anywhere.
2. **The instrument discriminates** — the guard, the brace-scoped guard, the cross-class hop and
   the signature line are each fired at a planted case, in both directions. A walk whose guard
   never fires would pass tier 1 for the wrong reason, and both of `arg_reach`'s open findings
   are exactly that shape.
3. **The two ground truths, and the second is the ruling.** Four of #150's five hand-written
   citations must keep deriving; `ContrastAdjuster`'s authored *zero* must keep failing to
   derive. A tool whose refusal to answer is only in prose has not refused.
"""
from __future__ import annotations

import contextlib
import functools
import io
import pathlib
import sys

import pytest

# `mr.findings(tree)` inspects live PyFiji command refusals via
# `command_survey.live_refusals()` -> `pyfiji_tree()` (`PySide6`), so keep this file in
# the serial Qt shard rather than mixing Qt imports into parallel headless shards.
pytestmark = pytest.mark.qt

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs
import mechanism_reach as mr

#: `calibrate` is a function of the tree it is handed, the rows, `SITES`, `READINGS`,
#: `ENTRY_FALLBACK` and whatever `barrier` and `transcribed` answer -- never of a pin. Every
#: `findings()` here re-derived it, and the planted-pin tests (`SEALED_KEEPS`, `NARROW`, ...) are
#: all asking the same clean question.


def _what_calibrate_consults() -> tuple[tuple[int, ...], tuple, tuple]:
    """What `calibrate` reads, as `(identities, values, refs)`.

    * **Identities** of every callable in `mechanism_reach` except `calibrate` itself, and of the
      two mutable caches `_BARRIER` and `_TRANSCRIBED`. A test that swaps `barrier`,
      `transcribed` or a cache dict misses the cache and reaches the real derivation with its
      swap in place. `calibrate` is excluded because it never calls itself: a test that
      monkeypatches `calibrate` to wrap the real one (`one_narrow`, `widened`) must still share
      the cached derivation.
    * **Values** of the tables `calibrate` reads: `SITES`, `READINGS` and `ENTRY_FALLBACK`. These
      are keyed by value, not identity, because a freshly built dict literal with the same
      contents gives the same answer and should hit the cache.

    `refs` are strong references, held in `seen` so CPython cannot reuse a freed planted dict's
    or lambda's address.
    """
    fns = tuple(v for k, v in vars(mr).items() if callable(v) and k != "calibrate")
    refs = (*fns, mr._BARRIER, mr._TRANSCRIBED)
    values = (
        tuple(sorted((k, frozenset(v)) for k, v in mr.SITES.items())),
        tuple(mr.READINGS),
        tuple(mr.ENTRY_FALLBACK),
    )
    return tuple(id(v) for v in refs), values, refs


def _memoised_calibrate(real):
    """`real(tree, population)`, answered once per distinct tree, rows and fingerprint.

    The tree and consulted objects are held beside the answer so no `id()` can be reused by a
    later swap. Every hit is a deep copy: `findings` is handed rows that tests then edit to plant
    a fault.
    """
    seen: dict = {}

    @functools.wraps(real)
    def wrapper(tree, population=None):
        consulted_ids, consulted_values, refs = _what_calibrate_consults()
        key = (id(tree), None if population is None else
               tuple(tuple(sorted(row.items())) for row in population),
               consulted_ids, consulted_values)
        if key not in seen:
            seen[key] = (tree, refs, real(tree, population))
        return [dict(row) for row in seen[key][2]]
    return wrapper


@pytest.fixture(scope="module", autouse=True)
def _calibrate_each_clean_question_once():
    patch = pytest.MonkeyPatch()
    patch.setattr(mr, "calibrate", _memoised_calibrate(mr.calibrate))
    yield
    patch.undo()


REPO = pathlib.Path(__file__).resolve().parent.parent

#: `name` and `guarded` on `ij.io.SaveDialog` are the pair that reproduces #150's *"84 and 242
#: are the same method with two regexes"* with better instruments. Asserted as an inequality
#: rather than as the measured 18-against-357, so a tree bump moves it without a re-pin — the
#: claim is that the two instruments disagree by an order of magnitude, not that they disagree
#: by 339 rows.
SKETCH_GAP = 10

#: `File ▸ Quit`'s effect row, for the one plant that needs a row reaching a mechanism on no
#: arm. Read off the reference rather than written down, because what the plant needs is the
#: **relation** and not the row: see
#: `test_the_sealed_keeps_clause_fires_when_the_row_reaches_the_mechanism_on_no_arm`, which
#: has been re-pointed three times by three landings and now derives its mechanism too.
_QUIT = {r["label"]: r for r in cs.effects()}["Quit"]

# PR #660 (#652) emptied live SITES and MECHANISM_NAMES. Keep retired mechanism definitions here
# so clause-firing and witness-report unit tests can still exercise the walk via monkeypatch.
_RETIRED_WINDOW_NAME = "a non-image top-level window"
_RETIRED_WINDOW_ENTRY = (_RETIRED_WINDOW_NAME, r"non-image top-level window|Script Editor|ControlPanel")
_RETIRED_WINDOW_SITES = frozenset({
    ("ij.plugin.frame.PlugInFrame", "<init>"),
    ("ij.plugin.frame.PlugInDialog", "<init>"),
    ("ij.plugin.frame.Editor", "<init>"),
    ("ij.text.TextWindow", "<init>"),
})
_RETIRED_OVERLAY_NAME = "an overlay's" + " label properties"
_RETIRED_OVERLAY_ENTRY = (_RETIRED_OVERLAY_NAME, r"overlay's label properties")
_RETIRED_OVERLAY_SITES = frozenset({
    ("ij.gui.Overlay", "getDrawLabels"),
    ("ij.gui.Overlay", "getDrawNames"),
    ("ij.gui.Overlay", "getDrawBackgrounds"),
    ("ij.gui.Overlay", "getLabelColor"),
    ("ij.gui.Overlay", "getLabelFont"),
    ("ij.gui.Overlay", "drawLabels"),
    ("ij.gui.Overlay", "drawNames"),
    ("ij.gui.Overlay", "drawBackgrounds"),
    ("ij.gui.Overlay", "setLabelColor"),
    ("ij.gui.Overlay", "setLabelFont"),
})


#: The mechanism every **planted** tree below is about, and it is a retired name on purpose.
#:
#: `ij.io.SaveDialog` was the subject of the sketch #150 wrote this instrument to replace, so
#: the two-class trees have reached it since this file existed.
#: [#482](https://github.com/aseeber/PyFiji/issues/482) **built** the class and retired the
#: name from `MECHANISM_NAMES` and from `SITES` — and `Tree.witness` looks its target up in
#: `SITES`, so fifteen tests here stopped with a `KeyError`.
#:
#: Re-pointing them at a live mechanism was the other option and it was rejected: what these
#: trees test is the **walk** — a guard, a brace, a hop out of the class, a barrier — and the
#: name is a label on a synthetic class in a `tmp_path`. Borrowing a live name would tie a
#: test about brace-counting to whichever mechanism happened to be undischarged, which is the
#: coupling that just fired. So the entry is planted with the trees it belongs to, by the
#: fixture below, and the retired name is kept because these citations are about #150's own
#: worked example and a reader sent to it should find it.
PLANTED_MECHANISM = "ij.io." + "SaveDialog"


@pytest.fixture(autouse=True)
def _planted_site(request, monkeypatch):
    """Give `PLANTED_MECHANISM` a `SITES` entry, **for the planted trees only**.

    `SITES` is a module global and `witness` indexes it, so a planted tree needs the name in
    it. Monkeypatched rather than added to the shipped table, which would be a mechanism this
    port declares and no row waits on — dead vocabulary, and `mechanism_reach --check`'s own
    `vocabulary` clause would say so in both directions.

    **And the gate is the fixture list rather than `autouse` alone**, because patching it for
    every test here fails eleven of them: the real-tree tests run `findings()`, whose first
    clause is that `SITES` and `MECHANISM_NAMES` agree in both directions, so a planted entry
    is a finding to them by construction. Written down because the first version of this
    fixture did exactly that and turned fifteen red tests into sixteen.
    """
    if "tmp_path" in request.fixturenames and "tree" not in request.fixturenames:
        monkeypatch.setattr(mr, "SITES", dict(mr.SITES) | {
            PLANTED_MECHANISM: frozenset({("ij.io.SaveDialog", "<init>")})})


@pytest.fixture(scope="module")
def tree():
    if not mr.TREE.exists():
        pytest.skip(f"no ij1 source tree at {mr.TREE}")
    return mr.Tree()


def _plant(root: pathlib.Path, klass: str, body: str) -> None:
    path = root / (klass.replace(".", "/") + ".java")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")


def _planted(tmp_path: pathlib.Path, body: str) -> mr.Tree:
    """A two-class tree: the subject, and a `SaveDialog` for it to reach."""
    root = tmp_path / "ij"
    _plant(root, "io.SaveDialog", "package ij.io;\npublic class SaveDialog {\n"
                                  "\tpublic SaveDialog(String t) { }\n}\n")
    _plant(root, "plugin.Subject", body)
    return mr.Tree(root)


# ---------------------------------------------------------------- 1. the asset agrees with itself

def test_every_mechanism_in_the_queue_has_a_site_here_and_no_site_is_orphaned():
    """The vocabulary is closed in both directions, which is `MECHANISM_NAMES`' own rule.

    A mechanism the queue declares and this reading has no site for would be *silently* absent
    from every column — the same failure `MECHANISM_NAMES` exists to stop one tool over, where a
    refusal naming an undeclared mechanism drops out of the ranking rather than erroring.
    """
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert set(mr.SITES) == declared


def test_the_class_level_reading_rules_out_nothing_at_all():
    """The finding, asserted: a transitive class-level answer is a **constant function**.

    Not a footnote. This is why #166 has no transitive half, and it is the one number in the
    calibration that a reader should meet as an assertion rather than as a row in a table: if it
    ever stops being zero, the ruling is worth re-reading and this test is where that shows.
    """
    calibration = mr.load()
    classwise = [row for row in calibration if row["reading"] == "class"]
    assert len(classwise) == len(mr.SITES)
    if classwise:
        assert {row["ruled_out"] for row in classwise} == {"0"}
        assert {row["reaches"] for row in classwise} == {row["of_rows"] for row in classwise}


def test_an_incomplete_walk_looks_more_discriminating_than_a_complete_one():
    """The finding worth taking away, and it is a comparison rather than a count.

    `partial` is this walk with its own three completions removed — no constructor spans, no
    one-line method bodies, no inherited entry methods. It rules out **more** than `guarded`
    does on every **broad** mechanism, which is the whole point: the apparent discrimination of
    a static reachability reading is a measure of the walk's blindness, not of ij1's structure.
    So a future reach table that *does* separate the mechanisms is evidence about the tool, and
    this is the assertion that says so.

    **`NARROW` is the exception and [#305](https://github.com/aseeber/PyFiji/issues/305)
    measured it.** A mechanism the graph pins to a single row has nothing for the completions
    to buy, so the honest assertion there is `partial == guarded` — which is *stronger* than
    the inequality, not an exemption from it, and is asserted below as an equality rather than
    skipped. Both halves are checked over the derived set as well as the pinned one, so a
    mechanism drifting between them fails here.
    """
    loaded = mr.load()
    if not loaded:
        assert mr.SITES == {}
        assert mr.NARROW == ()
        return
    per = {(row["reading"], row["mechanism"]): int(row["ruled_out"]) for row in loaded}
    sizes = {int(row["of_rows"]) for row in loaded}
    assert len(sizes) == 1, "one population, so `narrow` is one comparison"
    of_rows = sizes.pop()
    narrow = {m for m in mr.SITES if per[("guarded", m)] >= of_rows - mr.NARROW_REACH}
    assert narrow == set(mr.NARROW), (narrow, mr.NARROW)
    for mechanism in sorted(set(mr.SITES) - narrow):
        assert per[("partial", mechanism)] > per[("guarded", mechanism)], mechanism
    for mechanism in sorted(narrow):
        assert per[("partial", mechanism)] == per[("guarded", mechanism)], mechanism


def test_the_narrow_pin_fires_in_both_directions(tree, monkeypatch):
    """The two clauses #305 added, each planted rather than argued.

    `NARROW` exempts its members from one inequality and from the `discrimination` spread, so
    it is exactly the kind of table that goes wrong silently: an entry nobody derives is an
    entry that could name anything. Both directions are planted — a name the calibration does
    not derive, and a derived name the pin does not hold — because the two failures have
    different consequences. The first over-exempts and the second under-exempts, and only the
    first would ever be written by hand.

    **Three to four with [#308](https://github.com/aseeber/PyFiji/issues/308)**, and the fourth
    is what `NARROW_REACH`'s own note said raising that constant to `2` might one day admit:
    `java.awt.print.PrinterJob` reaches `ij.plugin.filter.Printer`'s `setup` and `print` arms,
    two different arms rather than one branch carrying two labels. It does **not** owe
    `partial > guarded` — `guarded`, `partial` and `sealed` all read 420 of 422 — so the
    stronger equality the exemption rests on holds, and `test_a_narrow_mechanism_the_
    completions_start_reaching_is_a_finding` below is the clause that would say if it stopped.

    **Four to five with [#335](https://github.com/aseeber/PyFiji/issues/335)**, and the fifth
    is the second member whose narrowness is a grep rather than a reading:
    `java.awt.Graphics2D's own rasterisation` sits on `ij.LookUpTable.drawColorBar`, which
    `LutViewer.java:112` is the **only** call of in the pinned tree. That ties
    `Menus.uninstallPlugin`'s single call site and is one fewer than `ImageJ.quit`'s two, so
    it is not a new low — it is the first arrival here that needed no argument at all beyond
    the grep.

    **Five to six with [#301](https://github.com/aseeber/PyFiji/issues/301)**, and it is the
    first member that arrived *as this clause firing* on the commit that created the
    mechanism. `ij.gui.HistogramWindow` was declared, the calibration derived it into the
    narrow set on the same run, and the pin's second direction — a derived name the tuple
    does not hold — is what said so. Every earlier member was added by a ticket that had
    already read the grep; this one was found.

    It is also the first whose *mechanism* is plainly broad while its **arm** is not: a plot
    window is a whole class and `Analyze ▸ Histogram` wants one too, but that row has no
    module, so the graph pins the name to one row today. `NARROW_REACH`'s note is the
    distinction, and this membership is the kind that should be expected to lapse.

    **Six to seven with [#380](https://github.com/aseeber/PyFiji/issues/380)**, and it is the
    second that arrived as this clause firing — `java.awt.Robot` was declared, the pin's second
    direction said the calibration did not derive it, and the reason turned out to be
    `NARROW_REACH` rather than the mechanism: three rows over **two** arms, where the threshold
    counts rows. So this membership cost a threshold change as well as an entry, and the clause
    that made that visible is this one. The raise from 2 to 3 swept in nothing else, which is
    what the *first* direction below is checking on every run since.

    **Seven back to six with [#315](https://github.com/aseeber/PyFiji/issues/315), and it is
    the first time this tuple has ever lost a member.** Every move before it added one. `a menu
    bar that gains a row after the build` left because that ticket gave the mechanism its
    *second* ij1 door — `Menus.updateImageJMenus`, which `Help ▸ Refresh Menus` takes and
    `Menus.installPlugin` is not on — and two doors reach more than one row. #306's argument
    for the membership was *"the two rows that call them are the only rows in ij1 that can"*,
    which was a true sentence about `installPlugin` and a false one about the mechanism.

    So the loss is the pin's second direction firing on a *widening* rather than on a
    declaration, which is the case the clause had not yet met: #301 and #380 were both names
    the calibration derived and the tuple lacked, and this is a name the tuple held and the
    calibration stopped deriving. `NARROW_REACH` does not move — the reach went past the
    threshold rather than the threshold past the reach — and #315's own new mechanism,
    `an unmeasured Java2D advance`, is not narrow at all: `TextRoi.updateBounds` is reached by
    every row in the tree that builds a text overlay.

    **Six back to five with [#445](https://github.com/aseeber/PyFiji/issues/445), and it is
    the second loss and the same shape as the first.** `java.awt.Graphics2D's own
    rasterisation` left for #315's reason repeated with two doors instead of one:
    `Image ▸ Stacks ▸ Label...` reaches it through `ImageProcessor.getStringWidth` and
    `ImageProcessor.drawString`, and a site on the most-called class in ij1 reaches 422 rows
    by `method` and 340 by `sealed`. The grep two entries up was right about `drawColorBar`
    and wrong about the mechanism, which is exactly what #315 said about `installPlugin`. So
    both of this tuple's losses have been the second direction firing on a **widening**, and
    neither has been a name anybody wrote down carelessly.

    **What is new is that the widening needed a walk that could see the methods.** Until this
    ticket `ij/process/ImageProcessor.java` had 84 method nodes of ~300, because
    `macro_fork._method_spans` counts braces on raw text and one `{` inside a `//` comment at
    `:1373` ran `drawDot`'s span to the end of the file. `Tree._method_spans` is the local fix
    and its note has the measurement. A membership that survives only because the walk cannot
    see the door is not a narrowness, and this is the first time this tuple has recorded one.
    """
    # **~~`ij.gui.HistogramWindow`~~ left this tuple with
    # [#598](https://github.com/aseeber/PyFiji/issues/598)**, and it is the first member to
    # leave by being **paid** rather than by a widening. Both losses above were the second
    # direction firing on a name that turned out to be broader than its grep; this one was
    # narrow, stayed narrow for twenty-nine tickets with one of its two labels already
    # running, and went when the second label's constructor was built. So the tuple's
    # departure ledger now has two causes and they are opposite: *the membership was wrong*
    # and *the membership was right and the debt is gone*.
    #
    # **~~`java.awt.Robot`~~ left with
    # [#599](https://github.com/aseeber/PyFiji/issues/599)**, the second departure by being
    # paid and the one that bears on this clause rather than on the tuple. It is the member
    # whose arrival *raised* `NARROW_REACH` from 2 to 3 — the docstring above records that,
    # and the raise is what this clause caught — so its departure is the first time the
    # threshold has outlived the member it was moved for.
    #
    # `NARROW_REACH` is **left at 3** and #599's issue comment argues it. No survivor reaches
    # three rows, so lowering it would pass this pin in both directions; what it would cost
    # is the reading the constant exists to make, since the argument for admitting a
    # three-row mechanism is already written in `NARROW_REACH`'s own docstring and a bound
    # that tracks the largest surviving member measures the members rather than the property.
    # `tests/test_screen_grabber_rows.py` asserts both halves — the constant, and the fact
    # that nothing left in the tuple reaches three — so a later lowering is a disagreement in
    # writing rather than a quiet tightening.
    # **`ij.plugin.GifWriter` left at
    # [#606](https://github.com/aseeber/PyFiji/issues/606)**, built, which empties the
    # eight-member block below to nothing and leaves this tuple at the three names it
    # opened with. Every one of the five exits this tuple has recorded was at the far
    # end — the mechanism re-read, re-filed or built — and not one was a change in how
    # many callers the member had, which is `tools/mechanism_reach.py`'s own reading of
    # the same departure.
    # **`ImageJ.quit` left at [#630](https://github.com/aseeber/PyFiji/issues/630)**, built —
    # and it is the member this tuple was invented for, the one `commands-lifecycle.md` §5
    # is about. So the tuple is down to two of the three it opened with, and the departure
    # measures nothing: `Menus.uninstallPlugin` reads `guarded` at 1 of 422 as well, so the
    # narrowest reading in the table is unchanged and the exemption is exactly as necessary
    # as it was. A set whose first member's departure moves no number is a set that stopped
    # being about that member.
    # **`Menus.uninstallPlugin` left at [#655](https://github.com/aseeber/PyFiji/issues/655)**,
    # built, and the tuple is down to **one** member for the first time in its history. It
    # is also the member the entry above leaned on: that paragraph said #630's departure
    # *measures nothing* because this name tied the minimum at 1 of 422 — and with the tie
    # gone the minimum is `java.awt.print.PrinterJob`'s 2, so the spread the exemption
    # covers moved on this landing without any surviving member's reading changing. A
    # statistic that only held while two members agreed was a statistic about the
    # agreement, which is #630's own lesson arriving one level up.
    # **`java.awt.print.PrinterJob` left at Batch 22 (`B22-2`)**, built (`ui/printer_qt.py`),
    # leaving `NARROW` empty `()`. Neither remaining `SITES` entry is narrow, so test
    # over-pinning directly against `NARROW` and under-pinning via a synthetic narrow
    # calibration row (`guarded >= of_rows - NARROW_REACH`) while `NARROW == ()`.
    assert mr.NARROW == (
                         # **[#482](https://github.com/aseeber/PyFiji/issues/482)'s eight**,
                         # and they are the largest arrival this tuple has had by a factor of
                         # four. One ticket paid `ij.io.SaveDialog` and the ten
                         # `File > Save As` rows behind it came out on nine names, eight of
                         # which reach exactly one row — so the ticket that removed the
                         # queue's second-largest entry is the ticket that doubled the count
                         # of mechanisms pinned to a single row. A broad mechanism is often a
                         # narrow one wearing the name of the thing in front of it, and that
                         # is what eighteen rows looked like from the outside.
                         #
                         # `ij.io.ImageWriter` is the control and stays broad: two rows,
                         # `Raw Data...` and `LUT...`, for opposite reasons.
                         #
                         # **Eight fell to three at
                         # [#494](https://github.com/aseeber/PyFiji/issues/494)**, which is a
                         # way this tuple had never lost a member: not to a wider reading
                         # (#445, #315) but to the *mechanism being built*. Four of the eight
                         # left `SITES` altogether, so they are not broad now — they are
                         # absent. And the control left with them, which is the neatest
                         # reading the pair gives: the one of the nine that stayed broad is
                         # the one whose class PyFiji already held whole, because its two
                         # rows were narrow about the **statements** in front of it and this
                         # tuple cannot see statements.
                         #
                         # **Three fell to two at
                         # [#517](https://github.com/aseeber/PyFiji/issues/517)**, by a
                         # fourth route: `ij.plugin.JpegWriter` and `ij.plugin.PNG_Writer`
                         # neither widened nor were built -- their labels **re-filed** onto
                         # `ImagePlus.flatten`, so the names left `SITES` and these left with
                         # them while both rows kept refusing. The entry above added *a
                         # landing* to *a wider reading*; this is the third exit, and the
                         # second that removes a member with the row still in the queue.
                         #
                         # **The durability sentence three entries up survives it and is
                         # worth re-reading**: it predicted that a membership resting on a
                         # grep over a string nothing else spells would not be lost to a
                         # second caller, and it was right a second time --
                         # `IJ.runPlugIn("ij.plugin.PNG_Writer"` still has exactly one call
                         # site. **Every way this tuple has lost a member has had nothing to
                         # do with how many callers the member has**, which is the honest
                         # reading of a narrowness pin and the reason it is a pin rather than
                         # a prediction.
                         #
                         # **And a fifth way at
                         # [#546](https://github.com/aseeber/PyFiji/issues/546): a member
                         # *built*.** `FileSaver.saveAsZip's ZipOutputStream wrap` left
                         # because `ij1/file_saver.save_as_zip` was transcribed and `ZIP...`
                         # runs, which is the only exit of the five where the row leaves the
                         # queue with the name. The durability sentence holds a third time
                         # and has now been tested against every exit this tuple has.
                         #
                         # **And the fifth way a second time at
                         # [#606](https://github.com/aseeber/PyFiji/issues/606)**, which
                         # built `ij.plugin.GifWriter` and took the last member this
                         # block ever had: #482's eight are now zero, through four of
                         # the five exits. The durability sentence holds a fourth time
                         # and the block it was written about has nothing left to be
                         # durable about, which is the cleanest end a positive control
                         # can have -- the three members this tuple opened with are the
                         # three it is back to, and every one of #482's eight left at
                         # the *far* end.
                         # **[#493](https://github.com/aseeber/PyFiji/issues/493)'s three**,
                         # and they are the entry above happening a second time with a
                         # different thing in front. There the broad name was a *dialog*;
                         # here it was a *window* — `a displayed ResultsTable`, seven labels —
                         # and paying it produced five names of which three reach exactly one
                         # row. So *"a broad mechanism is often a narrow one wearing the name
                         # of the thing in front of it"* is no longer one ticket's
                         # observation.
                         #
                         # `Opener.openTable` (three callers) and `OverlayCommands.listRois`
                         # (two) are the controls and stay broad, so one commit produced both
                         # kinds out of one name.
                         # **Three of this tuple left with
                         # [#516](https://github.com/aseeber/PyFiji/issues/516)**, and it is
                         # this tuple's first departure in the *first* direction: not a
                         # widening, not a name written down carelessly, but three
                         # mechanisms **built**. `Opener.openResultsTable`,
                         # `ResultsTable.createTableFromImage` and
                         # `ResultsTable.getTableAsImage` were #493's three, admitted on the
                         # commit that declared them, and all three were paid in one ticket.
                         #
                         # So the tuple's claim -- that a narrow site set means one thing to
                         # build -- has now been tested in the direction it was made, and it
                         # held. What it still says nothing about is the converse:
                         # `Opener.openTable`, a **control** this tuple excluded for having
                         # three callers, was built in the same commit and by the same four
                         # lines, while `OverlayCommands.listRois`, the other control, is
                         # still queued. One ticket splits the controls, so broad does not
                         # predict dear and this tuple never claimed it did.
                         # **[#500](https://github.com/aseeber/PyFiji/issues/500)'s one**, and it is the first
                         # member whose narrowness is a property of the *substitute node*
                         # rather than of the mechanism. `the JVM's own property table` is
                         # sited on `JavaProperties.doFullDump`, which has exactly one
                         # caller in all of 1.54p because it exists to be called from
                         # `run:130` and nowhere else — while the thing it stands in for,
                         # `System.getProperties()`, is reached from `java.lang` by every
                         # JVM caller there has ever been. So the graph says *narrow* and
                         # the honest reading is *unknowable*, which is the limit this
                         # tuple's three earlier arrivals could not illustrate.
                         #
                         # Its sibling from the same ticket is the control and is not here:
                         # `ij.io.DirectoryChooser`'s constructor has five callers in ij1.
                         #
                         # **~~`the JVM's own property table`~~ LEFT AT
                         # [#648](https://github.com/aseeber/PyFiji/issues/648)**, and it is
                         # this tuple's **sixth** exit against a `tools/mechanism_reach.py`
                         # comment that enumerates five and says the sixth does not exist.
                         # Nothing was built, nothing was re-read and the name was not
                         # re-filed: #646's R1 gave PyFiji's property dump a different table
                         # under a different heading, so `doFullDump` stopped being what the
                         # row was waiting for.
                         #
                         # The paragraph above is what makes the exit legible rather than
                         # surprising. It says the graph reads *narrow* and the honest
                         # reading is *unknowable*, because the node is a **substitute** for
                         # something outside ij1 — and a substitute's narrowness is a fact
                         # about the stand-in, not about the mechanism. A membership argued
                         # that way was always going to leave for a reason the five exits
                         # above cannot name.
                         # **[#545](https://github.com/aseeber/PyFiji/issues/545)'s one**,
                         # and it is this tuple's first arrival caused by a *different*
                         # mechanism being paid. `GenericDialog.addSlider` was broad — five
                         # labels — and building it revealed that two of the five had been
                         # resting on second obstacles nothing had named. One of those,
                         # `ImageProcessor.gamma`, has a single call site in the whole tree
                         # (`ImageMath.java:105`) and so reaches one row.
                         #
                         # The two entries above found narrow names *inside* a broad one, by
                         # paying the thing in front. This one found a narrow name **behind**
                         # a broad one that had never been in front of it at all: `addSlider`
                         # was simply the obstacle a walk could see, and `Gamma...`'s real
                         # one was three modules away. So the shape is not a decomposition
                         # like #482's and #493's — it is a misattribution corrected, and it
                         # is the first arrival here that says the *queue* was wrong rather
                         # than coarse.
                         #
                         # Its sibling from the same ticket, `ij.process.ImageStatistics`, is
                         # the control and stays broad: `getStatistics` is reached from most
                         # of `ij.plugin.filter`.
                         #
                         # ~~`"ImageProcessor.gamma"`~~ **left at
                         # [#556](https://github.com/aseeber/PyFiji/issues/556)**, eleven
                         # tickets after it arrived — the shortest membership this tuple has
                         # recorded, and the first departure caused by the member being
                         # *built*. Every earlier change here was an arrival. The reading
                         # above is unchanged and the landing adds one thing to it: the
                         # narrow name behind the broad one was also the **cheap** one,
                         # three switch arms against a jjs run and 89 rows of peer metrics,
                         # so a misattribution corrected here cost one ticket to pay and
                         # the thing it had been hiding behind cost a campaign.
                         ), (
        "this test's premise; re-read the pin before editing")

    monkeypatch.setattr(mr, "NARROW", ("a non-image top-level window",))
    over, _ = mr.findings(tree)
    assert any("NARROW pins" in f for f in over), over

    real = mr.calibrate
    # PR #660 (#652) emptied live SITES; plant the retired window mechanism so `real(tree, population)`
    # produces calibration rows and exercises both `NARROW pins` branches.
    planted = _RETIRED_WINDOW_NAME
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (_RETIRED_WINDOW_ENTRY,))
    monkeypatch.setattr(mr, "SITES", {planted: _RETIRED_WINDOW_SITES})

    def one_narrow(tree, population=None):
        rows = real(tree, population)
        for row in rows:
            if row["mechanism"] == planted and row["reading"] in ("guarded", "partial"):
                n = int(row["of_rows"]) - 1
                row["ruled_out"] = str(n)
                row["reaches"] = "1"
        return rows

    monkeypatch.setattr(mr, "NARROW", ())
    monkeypatch.setattr(mr, "calibrate", one_narrow)
    under, _ = mr.findings(tree)
    assert any("NARROW pins" in f for f in under), under
    assert not any("no longer rules out more than" in f for f in under), under


def test_a_narrow_mechanism_the_completions_start_reaching_is_a_finding(tree, monkeypatch):
    """The other new clause, and it is the one that catches a mechanism ceasing to be narrow.

    `partial == guarded` is the whole content of the exemption: if the walk's three completions
    ever buy something at a `NARROW` site, either the mechanism widened or an edge appeared,
    and both are readings. Planted by moving the `partial` figure rather than by editing the
    asset, so the clause is exercised without the digest going red for a second reason.

    **The planted mechanism is read off `mr.NARROW` rather than named**
    ([#630](https://github.com/aseeber/PyFiji/issues/630)). It was `ImageJ.quit` from #305 to
    #630, and that member was *built* — so a test naming it would have gone red for the one
    reason this clause is not about. The tuple's first member is whichever one survives, and
    the clause is about the property and not about the name.
    # Batch 22 (`B22-2`): `NARROW` is now empty `()`, so pick a surviving `SITES` entry as a
    # synthetic narrow member (`guarded = of_rows - 1`) whose `partial` completion moves by 1.
    """
    real = mr.calibrate
    # PR #660 (#652) emptied live SITES; plant the retired window mechanism to exercise `is NARROW`.
    planted = _RETIRED_WINDOW_NAME
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (_RETIRED_WINDOW_ENTRY,))
    monkeypatch.setattr(mr, "SITES", {planted: _RETIRED_WINDOW_SITES})
    monkeypatch.setattr(mr, "NARROW", (planted,))

    def widened(tree, population=None):
        rows = real(tree, population)
        for row in rows:
            if row["mechanism"] == planted and row["reading"] == "guarded":
                row["ruled_out"] = str(int(row["of_rows"]) - 1)
                row["reaches"] = "1"
            elif row["mechanism"] == planted and row["reading"] == "partial":
                row["ruled_out"] = str(int(row["of_rows"]) - 2)
                row["reaches"] = "2"
        return rows

    monkeypatch.setattr(mr, "calibrate", widened)
    found, _ = mr.findings(tree)
    assert any("is NARROW" in f and planted in f for f in found), found


def test_no_row_backing_class_is_left_without_an_arm(tree):
    """A filter in the walk must not become a silence in the output.

    Eight `ij.plugin.frame.*` classes declare no `run` of their own — they inherit
    `PlugInFrame.run` and do their work in a constructor. Seeding nothing for them would have
    made every mechanism read as unreachable *for the wrong reason*, which is the one failure
    `docs/agents/measuring.md` forbids by name and the one this reading would have been least
    likely to notice, because it looks like an answer.
    """
    population = [row for row in mr.rows() if row["klass"] in tree.lines]
    unseeded = sorted({row["klass"] for row in population if not tree.entries(row["klass"])})
    assert unseeded == []
    inherited = sorted({row["klass"] for row in population
                        if not tree.entries(row["klass"])[0][0] == row["klass"]})
    assert all(k.startswith("ij.plugin.frame.") for k in inherited), inherited


def test_the_sketch_and_the_walk_disagree_by_an_order_of_magnitude_on_a_widget():
    """#150's *"84 and 242 are the same method with two regexes"*, with better regexes.

    The subject was `ij.io.SaveDialog` until
    [#482](https://github.com/aseeber/PyFiji/issues/482) built it, and then
    `ij.gui.MultiLineLabel`, which `File > Save` and
    `Analyze > Tools > Save XY Coordinates...` were filed under: **two** files in the whole
    tree named it and the walk reached it from 421 of 422 rows — a factor of two hundred,
    where the retired subject managed twenty.

    **[#507](https://github.com/aseeber/PyFiji/issues/507) retired that one too**, for naming
    nothing rather than for being paid, and the successor was the entry that replaced it on
    the row whose dialog builds the component: `AVI_Reader's RIFF demuxer`, at the same `2`
    by name against the same `421` by the walk.

    **[#637](https://github.com/aseeber/PyFiji/issues/637) built the demuxer, and the
    inequality HAS NO SPECIMEN LEFT IN THE TABLE.** Not *"the specimen moved again"*: there
    is no surviving mechanism whose walk exceeds its scan by a factor of ten, and the first
    half of this test now derives that emptiness instead of naming a member. Measured on the
    nine that remain, the widest ratio is `an overlay's label properties` at `421 / 66`, a
    **6.4x** that would have to grow by half again to qualify.

    **And the reason it emptied is a property of the table's shape rather than an accident.**
    The gap this half is about needs a mechanism the *scan* under-reports — few files spell
    its name — while the *walk* reaches it from nearly every row. Both entries narrow by name
    today are narrow for the opposite reason: ~~`the JVM's own property table` reads `1 / 1`
    and~~ `java.awt.print.PrinterJob` reads `7 / 2`, so their sites really are reachable from
    almost nowhere and the two instruments **agree** about them. (**One of that pair left at
    [#648](https://github.com/aseeber/PyFiji/issues/648)** and the paragraph's reading is
    unchanged: it was the narrower of the two in both instruments, so the *narrow in both*
    bucket loses its extreme member and keeps its shape.) Every entry with a wide walk
    — the six at `guarded 421` — is also spelled in dozens of files. So the asset has sorted
    itself into *narrow in both* and *wide in both*, and the retired subject was the last
    member of the only shape that is narrow in one and wide in the other. The inequality is
    asserted as empty, with the runner-up pinned, so the landing that re-admits such a
    mechanism re-points this test rather than passing it silently.

    **Neither of the two obvious successors worked when one was still needed, and both
    failures are readings.**

      * `ij.macro.Interpreter` is 416 by name against 421 by the walk — **1.01x**, which is
        not an order of magnitude and is barely a difference. A class that is *mentioned*
        everywhere is one the scan is already right about.

        **`ij.io.ImageWriter` stood here until
        [#494](https://github.com/aseeber/PyFiji/issues/494)**, at 48 by name against 421 by
        the walk — 8.8x, the same reading with more room in it. That mechanism was built and
        left `SITES`, so the control had to move; it moved to the tightest pair in the table
        rather than the next-loosest, because what this half asserts is an *upper* bound and
        the tightest pair is the one that would have to break furthest to satisfy it wrongly.
      * `ij.plugin.GifWriter` runs the other way: 30 by name, **1** by the walk, because its
        `SITES` node is a substitute — `FileSaver.saveAsGif` dispatches to it by *string* and
        the walk cannot cross that edge. Where the scan over-reports a class that is merely
        mentioned, the walk under-reports one that is merely named.

    Both are asserted below, because the pair is what makes the headline number mean
    anything: the instruments disagree in **both** directions and neither is measuring reach.
    """
    reaches = {(row["mechanism"], row["reading"]): int(row["reaches"]) for row in mr.load()}
    mechanisms = {m for m, _reading in reaches}
    # The emptiness, derived rather than exempted -- see this docstring. A mechanism that
    # qualifies is a finding and not a failure, and the list in the message is what to
    # re-point the half above onto.
    qualify = sorted(m for m in mechanisms
                     if reaches[(m, "guarded")] > reaches[(m, "name")] * SKETCH_GAP)
    assert qualify == [], qualify
    # PR #660 (#652) retired `"a non-image top-level window"`; 0 mechanisms remain in `SITES`.
    assert mechanisms == set()
    # The retired subjects are gone from the asset, which is the half of #507, #637, #650,
    # and #652 that this file sees.
    assert ("ij.gui." + "MultiLineLabel") not in mechanisms
    assert ("AVI_Reader's" + " RIFF demuxer") not in mechanisms
    assert ("an overlay's" + " label properties") not in mechanisms
    assert _RETIRED_WINDOW_NAME not in mechanisms
    # And the inequality the other way round, which until
    # [#606](https://github.com/aseeber/PyFiji/issues/606) was `ij.plugin.GifWriter` at
    # `name 30` against `guarded 1` — the walk reaching a string-dispatch substitute from
    # one row while thirty rows' sources spelled the name.
    #
    # **That cause has no survivor and the inequality does**, which is worth separating.
    # `an ImageIO encoder` is the only substitute node left and it is the *over*-reporting
    # case (`guarded 421`), because `FileSaver.saveAsJpeg` is reachable from nearly every
    # row. So the specimen below is a narrow mechanism rather than an unfollowable edge:
    # ~~`Menus.uninstallPlugin` is walked from one row and spelled in eighty-three, and
    # what it demonstrates is the **scan** being loose rather than the walk being blind.~~
    #
    # **[#655](https://github.com/aseeber/PyFiji/issues/655) built that mechanism and the
    # inequality has no specimen left at all.** Of the six survivors, five read `guarded`
    # at 421 of 422 and the sixth (`java.awt.print.PrinterJob`) reads 7 against 2 — so
    # nothing in this table is walked from a handful of rows while being spelled in
    # dozens, and the direction this pin covered is **empty**.
    #
    # Asserted as empty rather than deleted, which is `test_menus.py`'s rule for a witness
    # that expires: the day a narrow mechanism with a widely-spelled name arrives, this
    # line goes red and the specimen can be restored with a paragraph. A deleted assertion
    # would make that arrival invisible, and the arrival is the interesting event — it is
    # what *a loose scan over a narrow walk* looks like, and the table has held exactly
    # two of them (`ij.plugin.GifWriter` until #606, this one until #655).
    sketchy = {name for (name, reading) in reaches
               if reading == "name"
               and reaches[(name, "name")] > reaches[(name, "guarded")] * SKETCH_GAP}
    assert sketchy == set(), (
        "a narrow walk under a widely-spelled name is back; restore the specimen above "
        f"and say which ticket brought it: {sorted(sketchy)}")


def test_check_is_green_and_says_what_it_will_not_assert():
    """A refusal that is only in a docstring is not a refusal; it has to be on every run."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = mr.check()
    text = out.getvalue()
    assert code == 0, text
    assert "NOT checked, and not checkable by any query: whether a row is *gated*" in text
    assert "ContrastAdjuster" in text


def test_the_declined_re_derivation_is_announced_on_its_own_line_where_the_tree_is_absent():
    """[#228](https://github.com/aseeber/PyFiji/issues/228): this decline is invisible on this
    box, because `build/ij1src` is unpacked here and it fires only where it is not.

    It used to be a clause appended to the tail of the paragraph `_say` prints, where neither
    a reader nor `tools/check_sweep.py` would find it — and it is the measured reason that
    sweep reads the marker off a **run** rather than off a table: an authored census of
    declining tools would have been wrong about this one on whichever box wrote it.
    """
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mr._say([], rederived=False)
    lines = out.getvalue().splitlines()
    marked = [ln for ln in lines if ln.startswith("DECLINED rederive:")]
    assert len(marked) == 1, "one line, at the head of the line, so a sweep can read it"
    assert "build/ij1src" in marked[0], "and it names what would restore the comparison"

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        mr._say([], rederived=True)
    assert "DECLINED" not in out.getvalue(), "and nothing is declined when the tree is there"


def test_the_calibration_reproduces_and_is_the_shape_it_claims(tree):
    fresh = mr.render(mr.calibrate(tree))
    assert mr.digest(fresh) == mr.DIGEST
    assert fresh == mr.ASSET.read_text(encoding="utf-8")
    assert len(mr.load()) == len(mr.SITES) * len(mr.READINGS)


# ------------------------------------------------------------- 2. the instrument discriminates

def test_a_guarded_branch_is_reached_by_its_own_arm_and_not_by_another(tmp_path):
    """The gate fires, both ways. Without this the whole `guarded` column is decoration."""
    planted = _planted(tmp_path, """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) {
\t\tif (arg.equals("save"))
\t\t\tsaveIt();
\t\telse if (arg.equals("other"))
\t\t\tsomethingElse();
\t}
\tvoid saveIt() {
\t\tSaveDialog sd = new SaveDialog("Save as");
\t}
\tvoid somethingElse() { }
}
""")
    with_arm = planted.witness("ij.plugin.Subject", "save", "ij.io.SaveDialog")
    without = planted.witness("ij.plugin.Subject", "other", "ij.io.SaveDialog")
    assert with_arm is not None and ("ij.plugin.Subject", "saveIt") in [n for n, _ in with_arm]
    assert without is None


def test_a_guard_survives_a_braced_branch(tmp_path):
    """`} else if (...) {` nets zero braces and still opens a block.

    The first draft expired the guard on the line after the test, so `Options ▸ Conversions...`
    read as reaching `Options.reset` — a branch it cannot enter. The planted shape is that one:
    the guard must still be active inside the block it opened, and dead after it closes.
    """
    planted = _planted(tmp_path, """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) {
\t\tif (arg.equals("first")) {
\t\t\tfirstThing();
\t\t} else if (arg.equals("second")) {
\t\t\tsaveIt();
\t\t}
\t\tafterwards();
\t}
\tvoid firstThing() { }
\tvoid saveIt() { new SaveDialog("x"); }
\tvoid afterwards() { }
}
""")
    assert planted.witness("ij.plugin.Subject", "second", "ij.io.SaveDialog") is not None
    assert planted.witness("ij.plugin.Subject", "first", "ij.io.SaveDialog") is None


def test_a_call_out_of_the_class_is_followed_which_arg_reach_cannot_do(tmp_path):
    """Blindness through a helper, the failure this whole reading exists for.

    `macro_fork.arg_reach` walks self-calls only, so a site one class away is invisible to it —
    which is `Writer.java` naming `SaveDialog` nowhere and reaching it at `FileSaver.java:73`.
    Planted at two hops so the closure, not just the first edge, is what is being asserted.
    """
    root = tmp_path / "ij"
    _plant(root, "io.SaveDialog", "package ij.io;\npublic class SaveDialog {\n"
                                  "\tpublic SaveDialog(String t) { }\n}\n")
    _plant(root, "io.Helper", """package ij.io;
public class Helper {
\tpublic void write() { getPath(); }
\tString getPath() { new SaveDialog("Save as"); return null; }
}
""")
    # `run` is deliberately multi-line: a one-line body is invisible to
    # `macro_fork._method_spans` for a different reason, and this case is about the hop leaving
    # the class, not about where the brace sits.
    _plant(root, "plugin.Subject", """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) {
\t\tnew Helper().write();
\t}
}
""")
    planted = mr.Tree(root)
    path = planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog")
    assert path is not None
    assert [node for node, _line in path] == [
        ("ij.plugin.Subject", "run"), ("ij.io.Helper", "write"),
        ("ij.io.Helper", "getPath"), ("ij.io.SaveDialog", "<init>")]
    # and `arg_reach`, the tool #166 asked about, sees nothing at all from the same source
    lines = (root / "plugin/Subject.java").read_text(encoding="utf-8").splitlines()
    import macro_fork as mfk

    _guarded, structural = mfk.arg_reach(lines)
    assert structural == {"run"}


def test_a_method_declaration_is_not_a_call(tmp_path):
    """[#190](https://github.com/aseeber/PyFiji/issues/190)'s defect, avoided by construction.

    `macro_fork._SELF_CALL` matches `void showDialog() {` as an unguarded call to `showDialog`,
    which put a *gated* site back in the structural set — the one direction that loses a fork.
    Here the walk never reads a span's own signature line, so the declaration cannot be an edge
    and the guard on the real call is what decides.
    """
    planted = _planted(tmp_path, """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) {
\t\tif (arg.equals("dialog"))
\t\t\tshowDialog();
\t}
\tpublic void showDialog() {
\t\tnew SaveDialog("Save as");
\t}
}
""")
    assert planted.witness("ij.plugin.Subject", "dialog", "ij.io.SaveDialog") is not None
    assert planted.witness("ij.plugin.Subject", "elsewhere", "ij.io.SaveDialog") is None


_SEALING_SUBJECT = """package ij.plugin;
import ij.io.*;
public class Subject implements PlugIn {
\tpublic void run(String arg) { saveIt(); }
\tvoid saveIt() { new SaveDialog("Save as"); }
}
"""


def test_a_barrier_hop_seals_the_walk(tmp_path, monkeypatch):
    """`sealed` stops where PyFiji has built the method *and everything it needs*.

    Planted rather than measured against the port, because the real answer moves every time a
    module lands. The finding is the *shape*: a hop behind which nothing refuses cannot gate a
    row, so the witness through it is not a candidate.
    """
    planted = _planted(tmp_path, _SEALING_SUBJECT)
    assert planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog") is not None
    monkeypatch.setattr(mr, "_BARRIER", {("ij.plugin.Subject", "saveIt"): True})
    assert planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog", sealed=True) is None


def test_a_transcribed_hop_that_still_refuses_does_not_seal(tmp_path, monkeypatch):
    """#193, as a planted specimen: the two boundaries disagree, and only one is a boundary.

    This is the defect the ticket was written for, reproduced on a two-class tree. `saveIt` is
    *transcribed* — `claim_audit.transcribes` would say yes — and PyFiji's own version of it still
    needs `SaveDialog` one call down, so it is **not** a barrier. Sealing at `transcribed` deletes
    the witness; sealing at `barrier` keeps it.

    Both boundaries are planted in the same test on purpose. Asserting only the new one would pass
    against a walk that had stopped sealing at all, which is the failure mode a fix to a
    too-eager filter invites.
    """
    planted = _planted(tmp_path, _SEALING_SUBJECT)
    hop = ("ij.plugin.Subject", "saveIt")
    monkeypatch.setattr(mr, "_TRANSCRIBED", {hop: True})
    monkeypatch.setattr(mr, "_BARRIER", {hop: False})

    kept = planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog", sealed=True)
    lost = planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog", sealed=True,
                           boundary=mr.transcribed)
    assert kept is not None, "a transcribed hop that still refuses must not seal the walk"
    assert lost is None, "the boundary #193 replaced must still seal there, or this is no longer " \
                         "a comparison"
    assert mr._spell(kept) == mr._spell(
        planted.witness("ij.plugin.Subject", "", "ij.io.SaveDialog"))


# ----------------------------------------------------------------------- 3. the two ground truths

def test_the_four_citations_150_wrote_by_hand_still_derive(tree):
    """The half that *is* derivable, per row and per hop.

    Not the whole path: BFS may route round a tie, and the citation is the hop — #150 cited
    `FileSaver.java:73`, not the four nodes in front of it.
    """
    by_label = {row["label"]: row for row in mr.rows()}
    for label, (mechanism, hop) in sorted(mr.DERIVES.items()):
        row = by_label[label]
        path = tree.witness(row["klass"], row["arg"], mechanism)
        assert path is not None, label
        assert hop in [node for node, _line in path], (label, mr._spell(path))


def test_the_verdict_contrastadjuster_was_authored_still_cannot_be_derived(tree):
    """The ruling. #150 read `ContrastAdjuster`'s three rows as reaching **zero** modal
    questions, because both sites are `case APPLY` — a button inside a window that has to exist
    first. Every reading here reports a path, and no depth cap separates it from a real gate:
    `Options ▸ Reset... `, which genuinely is gated, sits at the same kind of distance.

    Asserted rather than described, so that the day some future walk *does* reproduce the zero,
    this goes red and someone reads whether it is an advance or a lost edge.
    """
    backs, authored = mr.GROUND_TRUTH["ij.plugin.frame.ContrastAdjuster"]
    assert authored == 0
    rows = [r for r in mr.rows() if r["klass"] == "ij.plugin.frame.ContrastAdjuster"]
    assert len(rows) == backs
    reaching = [r["label"] for r in rows
                if any(site in tree.walk(r["klass"], r["arg"], guards=True)
                       for site in mr.QUESTION_SITES)]
    assert len(reaching) == backs, reaching


def test_the_witness_report_calls_itself_a_candidate_and_prints_its_hop_count(tree, monkeypatch):
    """The one place a reader meets a path, so it is the one place the refusal has to be."""
    monkeypatch.setattr(mr, "SITES", {_RETIRED_WINDOW_NAME: _RETIRED_WINDOW_SITES})
    text = mr.report_witness(tree, "Tiff...")
    assert "CANDIDATE CITATIONS, not verdicts" in text
    # **The citation this row leads with moved at
    # [#482](https://github.com/aseeber/PyFiji/issues/482)** and its shape did not: it was
    # `FileSaver.getPath` in three hops to the chooser, the chooser is built, and the
    # three-hop path this row's arm has now runs to the encoder underneath the write —
    # `saveAsTiff` to `TiffEncoder.write` to `ImageWriter.write`. Same row, same arm, same
    # hop count, one mechanism further down, which is what a discharge looks like from this
    # instrument.
    assert "FileSaver.saveAsTiff" in text
    # **The three-hop line was `ij.io.ImageWriter` until
    # [#494](https://github.com/aseeber/PyFiji/issues/494)**, which built the six plain-bytes
    # writers and retired that mechanism from `SITES` — so this row's nearest citation is not
    # in the report at all any more, for the same reason #378's fourteen-hop line is not: a
    # mechanism that is paid leaves the table it was cited from. Asserted as an **absence**
    # beside the far end below, which is the pairing this test has always been: a near hop
    # through the row's own chain and a far one through the macro interpreter.
    assert "ij.io." + "ImageWriter" not in text
    # Four hops is the near end now, and it is still through `saveAsTiff`'s own statements:
    # `Plot.toByteArray` to `IJ.handleException` to a `TextWindow`. The number is what a
    # reader uses, and the tool will not turn it into a threshold.
    assert "   4   a non-image top-level window" in text
    # **The long arm was `14   GenericDialog.addCheckboxGroup` until
    # [#378](https://github.com/aseeber/PyFiji/issues/378)**, which built that widget and
    # retired the name, so the fourteen-hop line is not in this report any more — the far end
    # of `Tiff...`'s reach got shorter because somebody built a checkbox grid for a row in
    # `Analyze ▸ Tools`. That is the whole argument for the hop count being printed and never
    # thresholded, arriving as a fact instead of a caution: a reading this far out is about
    # the *tree*, and what it says about **this** row is nothing at all.
    #
    # Twelve was the far end after #378, and **fifteen is the far end since
    # [#493](https://github.com/aseeber/PyFiji/issues/493)** declared
    # `ResultsTable.setDefaultHeadings`: the path leaves `Writer` through `saveAsTiff`,
    # reaches a calibration function, enters the macro interpreter, calls `setOption`, hands
    # off to the ROI manager, multi-measures and resets the Results table. Nothing a
    # `Tiff...` click does goes near any of it, and the far end got *longer* because a
    # mechanism was declared rather than because the tree grew — which is the same lesson
    # #378's entry above records with the sign flipped.
    #
    # **And fifteen is not the far end any more, for the third distinct reason this one line
    # has had.** [#508](https://github.com/aseeber/PyFiji/issues/508) **built**
    # `ResultsTable.setDefaultHeadings`, so its name left `SITES` and the fifteen-hop path
    # left this report — the same shape as #378's and #494's retirements and the opposite of
    # #493's declaration, which is what put it there. The two names that replaced it do not
    # appear here at all: `Tiff...` reaches neither `ij.gui.Plot` nor
    # `ImageStatistics.getCentroid` by any number of hops, which is the honest answer and the
    # one a report that printed a threshold could not have given.
    #
    # Fourteen is the far end now, through `ResultsTable.saveAs` — a mechanism whose class
    # PyFiji has whole and whose gap is eleven bytes of its output (#494). Asserted as the
    # new leader *and* as the departure, because a line that only checked the absence would
    # pass on a report that had lost every long path.
    #
    # **The two names that replaced it are both in this report, at eight and nine hops, and
    # that is this test's own lesson arriving twice more.** `Tiff...` reaches `ij.gui.Plot`
    # through `setupFFTSave` into `Opener.openTiff` into `FileOpener`, and
    # `ImageStatistics.getCentroid` one hop further — paths no `File ▸ Save As ▸ Tiff...`
    # click goes near, printed because the hop count is the only thing separating a citation
    # from a tautology and no threshold can tell a reader which is which. A ticket that
    # *removed* a fifteen-hop line and added an eight-hop one has not made this row's
    # citations better or worse; it has changed the tree.
    # **And fourteen is gone with [#516](https://github.com/aseeber/PyFiji/issues/516)**,
    # which retired `ResultsTable.saveAs` -- so the far end of this report has moved twice in
    # three tickets and for two different reasons: #508 built the fifteen-hop mechanism, and
    # #516 found the fourteen-hop one was not a mechanism. The paragraph above says a ticket
    # that moves this leader *"has not made this row's citations better or worse; it has
    # changed the tree"*, and the second half of that is now too generous: #516 changed no
    # ij1 code and no PyFiji arm that this row reaches. It changed which names the table is
    # asked about, which means the longest path in this report is a property of the
    # **vocabulary** and not of the walk -- the sharpest statement available of why a hop
    # count is a citation and not a verdict.
    # **And `ImageStatistics.getCentroid`'s nine-hop line is gone with
    # [#518](https://github.com/aseeber/PyFiji/issues/518)**, which built it — so of the two
    # names #508 put into this report, one has left by being paid and one (`ij.gui.Plot`) is
    # still here. The paragraph above calls the two of them *"paths no `File ▸ Save As ▸
    # Tiff...` click goes near"*, and that is exactly why their departures are uninformative
    # about this row: the report lost a line and the row's citations are unchanged.
    #
    # **What moved this time is neither end.** The far end is fourteen hops, through
    # `GenericDialog.addPanel` and `GenericDialog.addTextAreas`, and it was fourteen before
    # this ticket too — neither retired name was the leader, so for the first time in four
    # tickets a `SITES` subtraction leaves the leader where it is. That is the control this
    # line never had: the three entries above each watched the far end move and concluded
    # something about *why*, and a subtraction that moves it not at all is what separates
    # "the vocabulary decides the leader" from "any subtraction moves the leader".
    assert "ResultsTable." + "setDefaultHeadings" not in text
    assert "ResultsTable." + "saveAs" not in text
    assert "ImageStatistics." + "getCentroid" not in text
    # **And `ij.gui.Plot` goes 8 -> 14 with
    # [#579](https://github.com/aseeber/PyFiji/issues/579), which is the first time a line in
    # this report has moved without the vocabulary moving at all.** Every entry above is a
    # name arriving or leaving; this one is the *same* name re-seeded inside the *same*
    # class — `SITES` swaps `("ij.gui.Plot", "<init>")` for `("ij.gui.Plot", "setStyle")`,
    # because #570 built the constructor and the one label left behind the name stops at
    # `ZAxisProfiler.java:108`'s `setStyle`.
    #
    # The path changes shape as well as length, and that is the reading. At eight hops it
    # went through `FileSaver.setupFFTSave` into `Opener.openImage` into a `Plot`
    # **constructor** — a near-ish path through the row's own chain. At fourteen it leaves
    # `Writer` through a calibration function, enters the macro interpreter and arrives at
    # `Functions.doPlot:244 > Plot.setStyle:2251`, which is the tautology this report's own
    # header names. A constructor is reachable from anything that makes one; a method with
    # three call sites in the whole tree is not, so the honest citation for the same class
    # got six hops longer **because the seed got more precise**.
    #
    # Which makes it the far end again, tied with the two the entry below records at
    # thirteen. Those two moved the leader by a *subtraction*; this moves it by a
    # re-seeding, and the three together say the leader is a property of neither the port
    # nor the walk but of how finely each name is sited.
    # **And [#587](https://github.com/aseeber/PyFiji/issues/587) took the line out
    # altogether**, one ticket after the re-seeding put it at fourteen: `Plot.setStyle` is
    # built, `Plot Z-axis Profile` runs, and `ij.gui.Plot` leaves the vocabulary. So the
    # six-hop improvement the paragraph above measures lasted exactly one landing.
    #
    # Which is the sharpest statement this report has about what it is reporting. A seed
    # made more precise buys a longer, more honest citation; a mechanism about to be paid
    # takes the whole line away. The two are not in tension — a stale seed on a **paid**
    # method would have gone on reporting eight hops to an absence that is not there — but
    # the ordering is worth writing down: precision is cheapest to add to an entry nobody
    # is about to pay, and worth least there.
    assert "ij.gui.Plot" not in text, "the whole entry retired at #587"
    assert "Plot." + "setStyle" not in text
    assert "Functions.doPlot" not in text
    # **And [#553](https://github.com/aseeber/PyFiji/issues/553) took one of the two
    # fourteen-hop lines out** by building `addPanel`, leaving the other at fourteen. So the
    # far end has now survived a subtraction that removed a line **at the far end itself**,
    # which the paragraph above could not distinguish from a subtraction elsewhere: the
    # leader is a property of the vocabulary, and the vocabulary can lose a member *at* the
    # leader without moving it, because two entries shared the same path to the interpreter.
    # **And [#562](https://github.com/aseeber/PyFiji/issues/562) took the other one, so the
    # far end MOVES — 14 to 13 — for the first time in five tickets.** The two entries now
    # tied at the leader are `an unmeasured Java2D advance` and `ij.gui.RoiProperties`, and
    # neither is a `GenericDialog` method at all.
    #
    # The entry above drew the right conclusion from the wrong half of the evidence. It
    # said the leader survived *"a subtraction that removed a line at the far end itself"*
    # and read that as *the leader is a property of the vocabulary*; what was actually
    # keeping it there was the **second** fourteen-hop line, and the moment that went the
    # leader went with it. So the control it claimed to be — a subtraction at the leader
    # that moves nothing — was really a subtraction at a *tie*, and the two are
    # indistinguishable from one reading. This pair is the distinction: #553 removed one of
    # two tied leaders and #562 removed the other, and only the second moved the number.
    #
    # Both halves of the new leader are entries nothing in this ticket touched, which is
    # what makes the move a reading about the **vocabulary's shape** rather than about
    # anything the port built: thirteen hops is simply the longest path left once a name is
    # taken out of the table.
    # **[#589](https://github.com/aseeber/PyFiji/issues/589) BREAKS THE TIE AT THIRTEEN
    # BY SUBTRACTION**, which is the one thing neither of the two entries above could
    # separate. #553 and #562 each removed one of a tied *pair* at fourteen, and only
    # the second moved the number; this removes one of a tied pair at **thirteen** and
    # moves nothing at all, because fourteen is above it. So the three readings together
    # say it plainly: this line reports the longest surviving path, a subtraction at a
    # tie is invisible, and a subtraction below the leader is invisible twice over.
    #
    # `an unmeasured Java2D advance` was the other thirteen from #562 to #589, and it
    # left `mechanism_reach.SITES` when `Help > About ImageJ...` ran. Nothing about this
    # row changed: its citations are unchanged and the report simply lost a line.
    assert "an unmeasured Java2D advance" not in text, "retired at #589"
    # Batch 6 (`B6-7`) retired `ij.gui.RoiProperties`; Batch 22 (`B22-1`) retired `a plugins directory PyFiji may write into`.
    assert ("ij.gui." + "RoiProperties") not in text
    assert "a plugins directory PyFiji may write into" not in text
    # ~~`assert "  14   " not in text`~~ — **#579 put a fourteen back**, and the two it put
    # it back for are above: a re-seeding rather than an arrival, and a path through the
    # interpreter rather than through the row's own chain. The two thirteens are untouched,
    # so this is the first time the far end has moved with every line below it standing
    # still.
    #
    # **And [#587](https://github.com/aseeber/PyFiji/issues/587) takes it away again**, so
    # the far end is back at thirteen and the two entries tied there are the same two #562
    # left — untouched through a fourteen arriving and a fourteen leaving. The leader is a
    # property of the vocabulary's shape, which is what the paragraph two up claimed and
    # could not show while the only evidence was a subtraction at a tie.
    #
    # **AND [#642](https://github.com/aseeber/PyFiji/issues/642) PUTS A FOURTEEN BACK, BY AN
    # ARRIVAL THIS TIME RATHER THAN BY A RE-SEEDING.** `ij.measure.ResultsTable.sort` arrives
    # as `Benchmark`'s fifth mechanism name and takes the far end outright at fourteen hops,
    # with both thirteens untouched for a *third* consecutive movement of this line.
    #
    # The path is the finding and it has nothing to do with the row that bought the name:
    # `Benchmark.java:90` calls `rt.sort` directly, and what this witness walks is
    # `… > Interpreter.run:465 > … > Functions.doTable:316 > Functions.sortTable:7275 >
    # ResultsTable.sort` — the macro language's `Table.sort`. So the longest path in this
    # report belongs to a mechanism whose own label reaches it in one hop, which is #579's
    # *a path through the interpreter rather than through the row's own chain* arriving on a
    # new entry rather than on a re-seeded one.
    #
    # That is the third distinct way this line has moved — a re-seeding (#579), a retirement
    # (#587) and now an arrival — and the leader has been the interpreter's path on two of
    # the three. A `(class, method)` site that any macro built-in can reach is reachable at
    # whatever depth the interpreter sits at, which is a property of `ij.macro.Functions`
    # and not of the mechanism.
    #
    # **AND [#647](https://github.com/aseeber/PyFiji/issues/647) TAKES IT AWAY AGAIN**, by
    # building the method. The far end is back at thirteen with `ij.gui.RoiProperties` alone
    # there, untouched now through a fourteen arriving, a fourteen leaving, a second fourteen
    # arriving and a second one leaving. Four movements of this line and four with the
    # thirteen standing still.
    #
    # The arrival/retirement pair is worth reading together, because the second half is where
    # the first half's finding pays: #642's paragraph above says the longest path in this
    # report belonged to a mechanism whose own label reached it in **one** hop, and that
    # `Functions.sortTable` rather than `Benchmark.java:90` is what made it fourteen. #647
    # built *both* — `ResultsTable.sort` and `Table.sort` — so the entry leaves by the short
    # path and the long one at the same time, and nothing can say which of the two retired
    # it. A witness report that leads on the interpreter's depth cannot distinguish a
    # mechanism paid at hop 1 from one paid at hop 14.
    assert "  14   ij.measure.ResultsTable.sort" not in text, (
        "#642 brought the far end back at fourteen through Functions.sortTable and #647 "
        "built the method, so it is thirteen again")
    assert "ResultsTable." + "sort" not in text
    assert "Functions." + "sortTable" not in text
    assert "GenericDialog." + "addTextAreas" not in text, "retired at #562"
    assert "GenericDialog." + "addPanel" not in text, "retired at #553"
    assert "GenericDialog.addCheckboxGroup" not in text


def test_an_unknown_label_is_a_named_miss_and_not_an_empty_answer(tree):
    text = mr.report_witness(tree, "Tiff")
    assert "no row labelled" in text
    assert "Tiff..." in text


# ------------------------------------------------------- 4. #193's boundary, clause by clause
#
# `findings` is the seam so that these can assert WHICH clause fired -- #193 split it out of
# `check` for exactly this. Each test plants a fault only one clause catches, which is
# `docs/agents/testing-instruments.md`'s rule and the whole of #156's and #157's finding: a test
# that asserts a non-zero exit reports success at catching a mutant that tripped some other
# clause. The tree is passed in so the module-scoped fixture is reused; building one per test
# would be a quarter-minute apiece.


#: The three tags #193 added. `findings` returns #166's twenty-eight clauses too, and most of
#: those open with prose rather than a tag — #214's ticket, not this one's — so isolation is
#: claimed over the tagged three and asserted as such.
TAGS_193 = ("sealed-keeps", "second-reading", "discrimination")


def _tags(found):
    """Which of #193's three clauses fired.

    Restricted to those three on purpose. A fault planted at the boundary *also* changes the
    `sealed` column, so the calibration stops reproducing and #166's digest clause fires beside
    it — correctly, and unavoidably: the two are the same fact seen from two places. Asserting an
    empty complement would be asserting that a boundary can move without moving the reading.
    """
    return {line.split(":", 1)[0] for line in found if line.split(":", 1)[0] in TAGS_193}


def _untagged_is_only_the_calibration(found):
    """Everything outside #193's three, which for a boundary fault is the re-derivation clause."""
    return [line for line in found if line.split(":", 1)[0] not in TAGS_193]


def test_every_clause_is_green_on_the_real_tree(tree):
    """The baseline, first, because a red baseline makes every planted fault look caught."""
    found, rederived = mr.findings(tree)
    assert found == []
    assert rederived


def test_the_sealed_keeps_clause_fires_alone_when_its_row_leaves_the_reference(tree,
                                                                              monkeypatch):
    monkeypatch.setattr(mr, "SEALED_KEEPS", ("No Such Row", "ij.io.SaveDialog"))
    found = mr.findings(tree)[0]
    assert _tags(found) == {"sealed-keeps"}, found
    assert "no longer holds" in found[0]


_SEALED_HOPS = frozenset({("ij.plugin.Clipboard", "showSystemClipboard")})
_SEALED_BARRIERS: dict = {}


def _sealed_barrier(real):
    """`real` with `_SEALED_HOPS` sealed, built once per distinct `real` and held with it."""
    if real not in _SEALED_BARRIERS:
        _SEALED_BARRIERS[real] = (
            lambda node: True if node in _SEALED_HOPS else real(node))
    return _SEALED_BARRIERS[real]


def _seal_the_witness_away(monkeypatch):
    """Make `CircularRoiMaker.showDialog` a barrier — the exact defect #193 was written for.

    Planted at the boundary rather than by disabling the walk, so the fault is the ticket's own:
    `claim_audit.transcribes` says that method is built and `port_barrier` says a refusal still
    sits behind it.

    **The hop was `saveAsTiff` until [#482](https://github.com/aseeber/PyFiji/issues/482)**,
    which paid that arm's refusal — the chooser under it is built and the row writes Fiji's
    bytes — so the method stopped being a plausible plant on the same commit `SEALED_KEEPS`
    moved. `saveAsRaw` replaced it and lasted twelve tickets, until
    [#494](https://github.com/aseeber/PyFiji/issues/494) paid *that* arm's refusal too and the
    pin left `File ▸ Save As` for good — the four names that submenu has left are all reached
    by string, so their `SITES` nodes are dispatchers and sealing one deletes nothing, which
    `SEALED_KEEPS`' own note says in full.

    `ij.ImagePlus.close` was the same shape one class over and is where the pin went next —
    until [#501](https://github.com/aseeber/PyFiji/issues/501) built `ImageWindow.close`,
    `File ▸ Close All` ran, and the pair retired the way its own clause had predicted.

    `ij.plugin.CircularRoiMaker.showDialog` was the fourth host and the first chosen with the
    test below in hand: `port_barrier` called it `refuses`,
    `Process ▸ FFT ▸ Make Circular Selection...` ran *through* it to
    `GenericDialog.addSlider`, one hop past — and that row was a **live refusal naming that
    very mechanism**, which is what makes the two readings converge on one plant. `Add
    Selection...` satisfied everything else and not that, and `SEALED_KEEPS`' own note records
    it as the fourth rejection reason.

    `ij.plugin.Hotkeys.removeHotkey` is the **fifth**, and
    [#545](https://github.com/aseeber/PyFiji/issues/545) is the first move of this plant
    caused by the host's row being *built* rather than by the host's refusal being paid.
    `Make Circular Selection...` runs now, so it is no longer a live refusal and the
    convergence it supplied is gone, while `CircularRoiMaker.showDialog` is as unbuilt as it
    ever was. The four hosts before it stopped qualifying because the *method* became built;
    this one stopped qualifying because the *row* did, which is a distinction no earlier move
    in this docstring had to draw.

    **`Remove Outliers...` on `ij.process.ImageStatistics` was the obvious successor and it
    does not work**, which is worth a sentence because it looks like it should. It is a live
    refusal naming its own mechanism — the convergence this plant is built on — but its
    witness is `RankFilters.showDialog > ImagePlus.getRawStatistics:129`, **one hop**, and
    this function seals the node one hop *before* the site. When the row's entry point is
    that node there is nothing in between: the walk starts there whatever `barrier` says, and
    the sealed reading keeps the witness. Four hosts in a row had a middle by accident and
    `SEALED_KEEPS`' note never said the plant needed one; it does now.

    `ij.plugin.ImageInfo.showInfo` is the **sixth**, and
    [#655](https://github.com/aseeber/PyFiji/issues/655) moved it for the same reason #545
    did — the host's *row* was built — with one difference worth the line: #545's row ran
    because somebody else's mechanism landed under it, and this one ran because **the
    pinned mechanism itself** was built. `Show Info...` is the row,
    `a non-image top-level window` the mechanism, and the witness is
    `ImageInfo.run > ImageInfo.showInfo:23 > Editor.<init>:527`, so the plant is on
    `showInfo`, one hop before the site, as every version of this has been.

    **It is the first host whose planted node the port has no line of.**
    `claim_audit.transcribes("ImageInfo", "showInfo")` is false, where the first four hosts
    were methods `port_barrier` called `refuses`. The plant is unaffected — it simulates
    `barrier` answering `True`, and a node with no counterpart is exactly what a boundary
    bug could wrongly seal — but #193's *plausibility* argument does not transfer, and
    `SEALED_KEEPS`' own note is where that is said rather than assumed.
    """
    real = mr.barrier
    # Batch 11 (`B11-1`) built `Commands.openStartupMacros`; Batch 22 (`B22-1`) built `Install... `,
    # retiring `SEALED_KEEPS` (`None` in production because neither surviving refusal has a >=2 hop
    # witness). Pin `SEALED_KEEPS` here to `System Clipboard` (`Clipboard.run > showSystemClipboard:36 > Editor.<init>:138`)
    # so sealing `Clipboard.showSystemClipboard` drops the witness and calibration cleanly.
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (_RETIRED_WINDOW_ENTRY,))
    monkeypatch.setattr(mr, "SITES", {_RETIRED_WINDOW_NAME: _RETIRED_WINDOW_SITES})
    monkeypatch.setattr(mr, "SEALED_KEEPS", ("System Clipboard", _RETIRED_WINDOW_NAME))
    # One wrapper per `real`, so two tests planting the same fault share an `id(mr.barrier)` and
    # `_what_calibrate_consults` lets the second hit `_memoised_calibrate`'s first answer.
    monkeypatch.setattr(mr, "barrier", _sealed_barrier(real))


def test_the_sealed_keeps_clause_fires_alone_when_the_witness_is_sealed_away(tree, monkeypatch):
    """`sealed-keeps` on its own, with the second reading's input emptied so nothing else can fire.

    Emptying `live_refusals` isolates the clause without weakening it — the walk and the pin are
    untouched. The un-isolated case is the test below, and it is the more interesting one.
    """
    _seal_the_witness_away(monkeypatch)
    monkeypatch.setattr(cs, "live_refusals", dict)
    found = mr.findings(tree)[0]
    assert _tags(found) == {"sealed-keeps"}, found
    assert any("gone back to losing" in line for line in found), found
    assert _untagged_is_only_the_calibration(found) == [
        "re-deriving the calibration does not reproduce the committed asset"], found


def test_both_readings_catch_the_regression_independently(tree, monkeypatch):
    """The two readings agree, and that they *both* fire is the argument for keeping both.

    `sealed-keeps` is a pin on one named row. `second-reading` derives the same complaint from
    `executer.MECHANISM_GAPS` — PyFiji's own hand-written ruling about what `Close All` stops at —
    and shares no input with the pin but the port's tree. So one fault tripping both is not
    redundancy: it is the second reading reproducing a named pin it was never told about, which is
    what it would have to do to be trusted on the rows that have no pin.
    """
    _seal_the_witness_away(monkeypatch)
    monkeypatch.setattr(cs, "live_refusals", lambda: {"System Clipboard": "needs a non-image top-level window"})
    found = mr.findings(tree)[0]
    assert _tags(found) == {"sealed-keeps", "second-reading"}, found
    # The second reading names the row it derived the complaint from, and it is **not**
    # `SEALED_KEEPS`' row — which is the whole point of the pair. Asserted as the plant's
    # own row rather than a literal, so this line moves with `_seal_the_witness_away` and
    # not with the queue: #545 moved the plant and the old literal
    # (`Make Circular Selection... -> GenericDialog.addSlider`) named a row that now runs
    # and a mechanism that no longer exists, so it was asserting a fact about history.
    assert any("System Clipboard -> a non-image top-level window" in line
               for line in found), found


def test_the_second_reading_clause_fires_alone_on_a_row_the_walk_rules_out(tree, monkeypatch):
    """PyFiji says a row waits on a mechanism; the walk says it cannot reach it. A contradiction.

    The planted row is *found* rather than named, so this survives the port landing a module: any
    row the `sealed` walk rules out for the chosen mechanism will do, and there are dozens.

    **The mechanism was `ij.io.SaveDialog` until
    [#482](https://github.com/aseeber/PyFiji/issues/482) retired the name**, then
    `ij.io.ImageWriter` until [#494](https://github.com/aseeber/PyFiji/issues/494) built it,
    then `ij.gui.ImageWindow.close` until
    [#501](https://github.com/aseeber/PyFiji/issues/501) built *that*, then
    `ij.gui.ImageWindow's replacing constructor` until
    [#580](https://github.com/aseeber/PyFiji/issues/580) built that in turn, then
    `TiffDecoder.getTiffInfo` until [#581](https://github.com/aseeber/PyFiji/issues/581)
    built *that* one ticket later.
    `ij.gui.RoiProperties` is the sixth and meets the same three conditions: a row stops at
    it (`Edit ▸ Selection ▸ Properties... `), its `SITES` node is inside its own class
    rather than a substitute, and the sealed walk still rules it out for most of the 424 —
    which is all this plant needs. It is deliberately **not** `SEALED_KEEPS`' mechanism, so
    that this clause can fire alone.

    **Five replacements in six tickets is this line's own finding**, and it is the inverse
    of `SEALED_KEEPS`' note two paragraphs down: that pin needs a host with a property
    (*a witness long enough to have a middle*) and lost four hosts to that requirement; this
    one needs only a mechanism that exists, and has lost five hosts to the mechanisms being
    **paid**. A plant keyed on a name the queue still holds is a plant that expires every
    time the queue works.

    **The fifth and sixth hosts came one ticket apart**, which is the shortest this line has
    gone, and the reason is worth a sentence: #580 and #581 are consecutive landings on the
    same queue and each retired a one-label entry. A plant that expires when the queue works
    expires fastest on exactly the entries the queue is best at — the small ones — so the
    hosts this line keeps losing are the hosts it was easiest to choose.
    """
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (_RETIRED_WINDOW_ENTRY,))
    monkeypatch.setattr(mr, "SITES", {_RETIRED_WINDOW_NAME: _RETIRED_WINDOW_SITES})
    mechanism = _RETIRED_WINDOW_NAME
    ruled_out = next(r["label"] for r in mr.rows()
                     if r["klass"] in tree.paths
                     and tree.witness(r["klass"], r["arg"], mechanism,
                                      sealed=True) is None)
    monkeypatch.setattr(cs, "live_refusals", lambda: {ruled_out: f"needs {mechanism}"})
    found = mr.findings(tree)[0]
    assert _tags(found) == {"second-reading"}, found
    assert ruled_out in found[0]


def test_the_second_reading_clause_also_catches_a_refusal_naming_no_known_mechanism(tree,
                                                                                   monkeypatch):
    """A refusal outside `MECHANISM_NAMES` is invisible to this reading, so it is counted.

    The other half of the clause, and it is #148's `SUBS` rule one tool over: a mechanism nobody
    declares would drop out of the comparison silently, and the row would still refuse.
    """
    monkeypatch.setattr(cs, "live_refusals", lambda: {"Tiff...": "needs a thing nobody declares"})
    found = mr.findings(tree)[0]
    assert _tags(found) == {"second-reading"}, found
    assert "does not declare" in found[0]


def test_the_discrimination_clause_fires_alone_when_the_boundary_stops_flattening(tree,
                                                                                 monkeypatch):
    """#193's result, as a ratchet: a correct boundary *flattens* this reading.

    Planted by making the old boundary equal the new one, so the two spreads match and the
    inequality fails. That is the shape of a future change that sharpened `sealed` again — and
    sharpening is evidence about the walk, not about ij1.
    """
    # PR #660 (#652) emptied `SITES` and `MECHANISM_NAMES`; plant both retired broad
    # mechanisms so `len(broad) == 2` exercises the `discrimination:` spread inequality.
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (_RETIRED_WINDOW_ENTRY, _RETIRED_OVERLAY_ENTRY))
    monkeypatch.setattr(mr, "SITES", {
        _RETIRED_WINDOW_NAME: _RETIRED_WINDOW_SITES,
        _RETIRED_OVERLAY_NAME: _RETIRED_OVERLAY_SITES,
    })
    monkeypatch.setattr(mr, "transcribed", mr.barrier)
    found = mr.findings(tree)[0]
    assert _tags(found) == {"discrimination"}, found
    assert "flatten" in found[0]


def test_the_sealed_keeps_clause_fires_when_the_row_reaches_the_mechanism_on_no_arm(tree,
                                                                                   monkeypatch):
    """The other reason the pin's witness could vanish, and it is not the boundary's doing.

    `Quit` reaches `ij.plugin.GifWriter` on no arm at all, sealed or not. Distinguishing that from
    a boundary that over-seals is the whole reason the clause has two branches: one says *read
    the boundary*, the other says *read the walk*, and a single message would send the next
    session to the wrong one.

    **The planted row was `Text File... ` until
    [#331](https://github.com/aseeber/PyFiji/issues/331)**, and what moved it is the thing that
    ticket fixed in the walk: `ij.plugin.TextFileReader` had **no outgoing edge at all**,
    because its one statement is `new ij.text.TextWindow(...)` and `_NEW` was anchored on an
    upper-case name straight after `new`. A class with no edges reaches nothing, which is what
    made it a convenient plant and also what made it a defect. With the edge, it reaches
    the chooser unsealed — `TextWindow`'s own `File > Save As...` — and the clause fires on
    its *other* branch.

    **The mechanism moved at [#482](https://github.com/aseeber/PyFiji/issues/482)** with the
    rest of that name's uses, and `ij.plugin.GifWriter` is a *better* plant than the chooser
    was: its `SITES` node is a substitute for a string dispatch, so the walk reaches it from
    exactly one row and every other row of the 422 — `Quit` included — reaches it on no arm.
    The plant that used to need finding is now the common case, which is a fact about the
    substitute rather than about `Quit`.

    **And it moved again at [#606](https://github.com/aseeber/PyFiji/issues/606)**, which
    built that class — so this plant has now been spent twice, by two different landings,
    for two different reasons. The property it needs is only *reached from one row and from
    no other*, which `mechanism-reach.tsv` answers directly: three entries read `guarded 1`
    and `Menus.uninstallPlugin` is one of them, so `Quit` reaches it on no arm. The lesson
    is the one `tests/test_claim_audit.py` drew twice over in the same week — a control
    naming a live mechanism is a bet on nobody paying it — and the reading below is why
    this one is cheap to re-point: the asset states the property.

    **Spent a third time at [#655](https://github.com/aseeber/PyFiji/issues/655)**, which
    built `Menus.uninstallPlugin`, and the re-point is the cheapest this plant has had —
    because the bet above was lost once more and the lesson taken: the mechanism is now
    **derived** rather than named. `Quit` reaches **none** of the six in `SITES` on any
    arm, measured on this run, so the plant takes the first one the walk rules out and
    cannot be spent again by a landing. Three re-points on three landings is what it takes
    for a fixture to stop naming the thing it needs and start asking for it.
    """
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (_RETIRED_OVERLAY_ENTRY,))
    monkeypatch.setattr(mr, "SITES", {_RETIRED_OVERLAY_NAME: _RETIRED_OVERLAY_SITES})
    unreachable = sorted(
        name for name in mr.SITES
        if tree.witness(_QUIT["klass"], _QUIT["arg"], name) is None)
    assert unreachable, "Quit now reaches every declared mechanism; this plant needs one it does not"
    monkeypatch.setattr(mr, "SEALED_KEEPS", ("Quit", unreachable[0]))
    found = mr.findings(tree)[0]
    assert _tags(found) == {"sealed-keeps"}, found
    assert any("even unsealed" in line for line in found), found


def test_the_sealed_keeps_clause_fires_when_the_boundary_reroutes_the_citation(tree, monkeypatch):
    """A witness that survives by a different route is not the same claim.

    Sealing the hop the pin cites by hand leaves the row still reaching its mechanism by
    another route. A pin that only asked *"is there a path"* would call that a pass, and the
    citation map #140 leads with would have quietly become a different sentence.

    **Both halves of the plant moved at
    [#482](https://github.com/aseeber/PyFiji/issues/482)**, whose whole subject was building
    what `FileSaver.getPath` reaches. The pin's shipped pair — `Raw Data...` and
    `ij.io.ImageWriter` — has exactly **one** route and therefore nothing to reroute to, so
    the mechanism is substituted here as well as the hop.

    **The substitute was `a modal message box` until
    [#620](https://github.com/aseeber/PyFiji/issues/620) retired that name, and
    `AVI_Reader's RIFF demuxer` until
    [#637](https://github.com/aseeber/PyFiji/issues/637) built it**; each replacement is
    chosen off `--witness "Raw Data..."` rather than typed. The substitute is reached from
    the same row through the same `ImageWriter.write8BitVirtualStack:283` arm, and sealing
    that arm sends it round by `write16BitVirtualStack:292` — the same site by a different
    route, which is the shape the clause is about. The reroute is one method sideways rather
    than a different subsystem, which makes it a *stronger* plant than the first one it
    replaced: a pin that only asked "is there a path" would see no change.

    **The fourth subject in four retirements, and the hop has not moved once.** That is the
    useful part of having re-pointed it four times: what this plant is about is the pair of
    `ImageWriter` virtual-stack arms, and the mechanism on the far end is scenery.

    **And the third subject was `a preference write`, chosen at #637 for a reason
    [#649](https://github.com/aseeber/PyFiji/issues/649) falsified.** That paragraph said
    *"the far end is now a mechanism ADR 0011 rules out rather than one a ticket could
    build, so this specimen has a longer horizon than either of the two it replaces"* — and
    it had the shortest horizon of the three, twelve tickets. A mechanism that is a
    **ruling** is not harder to retire than one that is code; it is retired by a different
    kind of ticket, and #646 was that ticket. `an overlay's label properties` is the fourth
    and is an ordinary absence: `ij.gui.Overlay`'s five label fields, which
    [#650](https://github.com/aseeber/PyFiji/issues/650) will transcribe. No claim is made
    here about its horizon.
    """
    # Batch 23 (`B23-1` / #650) retired `"an overlay's label properties"`; plant its retired
    # site set here so `Raw Data...` still exercises the `write8BitVirtualStack` ->
    # `write16BitVirtualStack` reroute branch of `sealed-keeps`.
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (_RETIRED_OVERLAY_ENTRY,))
    monkeypatch.setattr(mr, "SITES", {_RETIRED_OVERLAY_NAME: _RETIRED_OVERLAY_SITES})
    monkeypatch.setattr(mr, "SEALED_KEEPS", ("Raw Data...", _RETIRED_OVERLAY_NAME))
    real = mr.barrier
    hop = ("ij.io.ImageWriter", "write8BitVirtualStack")
    monkeypatch.setattr(mr, "barrier", lambda node: True if node == hop else real(node))
    found = mr.findings(tree)[0]
    assert _tags(found) == {"sealed-keeps"}, found
    assert any("is not the same claim" in line for line in found), found


def test_the_delta_gains_rows_on_every_mechanism_and_loses_none(tree):
    """#193's delta report, asserted rather than merely printed.

    Nothing read `delta` at all, so a mutant that passed the *new* boundary as both of its arms
    survived the whole pass: the report would have said the boundary changed nothing and #157's
    criterion would have been met by a table of zeroes. Two halves, and the second is a property
    of the derivation rather than an observation: `barrier` is a strict subset of `transcribed`, so
    a row cannot stop reaching a mechanism it reached before.

    **`NARROW` is exempt from the first half and not from the second**
    ([#305](https://github.com/aseeber/PyFiji/issues/305)). `Menus.uninstallPlugin` reaches
    one row at either boundary — the row that names it — so it gains nothing, and that is the
    mechanism being pinned to its own row rather than the two walks agreeing. (The example was
    `ImageJ.quit` until [#630](https://github.com/aseeber/PyFiji/issues/630) built it; the
    replacement reads identically, 1 of 422 at both boundaries, which is why the exemption did
    not move when the member it was written for left.) The *"boundaries are the
    same walk"* claim is about mechanisms with room to move, exactly as `partial > guarded`
    next door is. The second half stays universal, because a strict subset cannot lose a row
    however narrow the mechanism.

    **And one narrow mechanism does gain, which is a reading rather than an exception.**
    `ij.io.TextEncoder` is narrow — one row, `Text Image...` — and the *barrier* boundary
    hands it that row back where `transcribed` sealed it away, because
    `file_saver.save_as_text` still refuses one call below a method `claim_audit.transcribes`
    calls built. So the mechanism is pinned to one row at the correct boundary and to **none**
    at the loose one, and the delta between them is the row itself. That is what #193's
    boundary fix was for, seen at the only scale where it is visible: a mechanism with exactly
    one row to lose. Named rather than exempted, so a *second* narrow mechanism gaining is
    still a finding.
    """
    moved = mr.delta(tree, mr.rows())
    assert len(moved) == len(mr.SITES)
    assert all(row["gained"] for row in moved if row["mechanism"] not in mr.NARROW), \
        "no mechanism gained a row, so the two boundaries are the same walk"
    gained_narrow = {row["mechanism"] for row in moved
                     if row["mechanism"] in mr.NARROW and row["gained"]}
    # **Two more joined the named set with
    # [#493](https://github.com/aseeber/PyFiji/issues/493)**, and both are `ij.io.TextEncoder`'s
    # shape rather than a new one: a mechanism that is pinned to one row at the *correct*
    # boundary and to none at the loose one, so the delta between the two walks is the row
    # itself. `ResultsTable.createTableFromImage` and `ResultsTable.getTableAsImage` are both
    # reached only by `ij.plugin.SimpleCommands`, whose `itor` and `rtoi` arms refuse below a
    # method `claim_audit.transcribes` calls built — which is exactly what `file_saver.
    # save_as_text` does for the entry above. Three specimens for one shape where there was
    # one, and the assertion is still an equality so a *fourth* is still a finding.
    #
    # **Back to two with [#494](https://github.com/aseeber/PyFiji/issues/494)**, and the way
    # `ij.io.TextEncoder` left is the point: it was the original specimen of this shape, and
    # what removed it is the shape being *discharged*. `file_saver.save_as_text` no longer
    # refuses one call below, so the mechanism is not narrow, not gaining and not in `SITES`
    # — the three facts go together, and they go together because paying a mechanism is what
    # this whole set was tracking the absence of. The two that remain are #493's, and they
    # are now the specimens the paragraph above describes.
    # **Back to zero with [#516](https://github.com/aseeber/PyFiji/issues/516)**, and it is
    # the first time this set has been empty since the shape was first measured. Both
    # remaining specimens were #493's and both were *discharged* the way `ij.io.TextEncoder`
    # was: `simple_commands.image_to_results` and `results_to_image` no longer refuse below a
    # method `claim_audit.transcribes` calls built, because the methods they were short of
    # are built. So the set has gone three -> two -> zero, every departure by discharge and
    # none by a re-reading, and the equality is kept rather than dropped: a *new* specimen is
    # still a finding, and with the set empty it is a finding the moment anything appears.
    # **One again with [#578](https://github.com/aseeber/PyFiji/issues/578)**, and it is
    # the first member of this set that is **not** `ij.io.TextEncoder`'s shape. The three
    # before it were all *a mechanism pinned to one row at the correct boundary and none at
    # the loose one, because its row refuses below a method `transcribes` calls built*, and
    # every one of them left by being discharged.
    #
    # `ij.gui.HistogramWindow` is here for a different reason and a duller one: nothing
    # about it moved. That landing deleted one `raise NotTranscribed` in
    # `generic_dialog.layout`, and a dialog's geometry sits under a great many rows, so
    # `sealed` unsealed seventeen methods on **every** entry in the asset — this is the one
    # entry narrow enough for that to show as a gained row. `tests/test_text_window.py`'s
    # `sealed` entry has the measurement (`19 19`, no row added or removed) and the same
    # name re-joining the `flat` set.
    #
    # So the set has now gone three -> two -> zero -> one, and the four members are three
    # of one shape and one of another. Named rather than exempted, as the paragraph above
    # asks: a **second** mechanism gaining on this landing's cause would be a finding, and
    # so would this one gaining for its own.
    #
    # **Back to zero with [#598](https://github.com/aseeber/PyFiji/issues/598)**, which
    # retired `ij.gui.HistogramWindow` outright. It is the fifth departure from this set
    # and the **first by payment rather than by discharge**: the three `TextEncoder`-shaped
    # ones left when the method their row refused below got built, which moves the row
    # across the boundary and leaves the mechanism in `SITES`; this one left because the
    # mechanism itself is gone, so there is no row to gain or lose. The distinction matters
    # to what the equality is worth — with the set empty again, anything appearing is a
    # finding, and the four causes on record now cover both ways a member can go.
    assert gained_narrow == set(), (
        "a NARROW mechanism gained a row, so it is not pinned to a single one any more")
    assert all(row["lost"] == [] for row in moved), \
        "a row stopped reaching a mechanism, which a strict subset of the old boundary cannot do"


# ------------------------------------------------ 9. every `findings` clause fires on its own fault
#
# `check_clauses` calls a clause whose append never runs during its own tool's tests a guaranteed
# mutation survivor. Each test below plants the one fault a clause exists to catch and asserts the
# clause's own words. `calibrate` is stubbed wherever `SITES` or a reading is planted, so no test
# here re-derives the calibration (the module memo would miss on a swapped `SITES`).

_NOWHERE = mr.ROOT / "build" / "no-such-place" / "x.tsv"


def _fast_calibrate(monkeypatch, calibration=()):
    monkeypatch.setattr(mr, "calibrate",
                        lambda tree=None, population=None: [dict(r) for r in calibration])


def _said(found, needle):
    assert any(needle in line for line in found), (needle, found)


def _no_tree(monkeypatch):
    monkeypatch.setattr(mr, "TREE", _NOWHERE)


def test_a_declared_mechanism_with_no_site_is_a_finding(monkeypatch):
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (("a mechanism", "x"),))
    _no_tree(monkeypatch)
    _said(mr.findings()[0], "MECHANISM_NAMES declares 'a mechanism'")


def test_a_site_set_for_a_retired_mechanism_is_a_finding(monkeypatch):
    monkeypatch.setattr(mr, "SITES", {"orphan": frozenset()})
    _no_tree(monkeypatch)
    _said(mr.findings()[0], "SITES names 'orphan'")


def test_a_repeated_label_is_a_finding(monkeypatch):
    monkeypatch.setattr(mr, "rows", lambda *a, **k: [{"label": "A"}, {"label": "A"}])
    _no_tree(monkeypatch)
    _said(mr.findings()[0], "the label is not a key in the effect reference")


def test_no_tree_and_no_asset_is_a_finding_that_names_both(monkeypatch):
    _no_tree(monkeypatch)
    monkeypatch.setattr(mr, "ASSET", _NOWHERE)
    found, rederived = mr.findings()
    _said(found, "no tree at build/no-such-place/x.tsv")
    _said(found, "no asset at build/no-such-place/x.tsv")
    assert not rederived


def test_without_a_tree_an_asset_that_is_not_the_pinned_text_is_a_finding(monkeypatch, tmp_path):
    asset = tmp_path / "asset.tsv"
    asset.write_text("not the pinned calibration\n", encoding="utf-8")
    _no_tree(monkeypatch)
    monkeypatch.setattr(mr, "ASSET", asset)
    _said(mr.findings()[0], "asset digest")


def test_without_a_tree_a_calibration_of_the_wrong_length_is_a_finding(monkeypatch):
    monkeypatch.setattr(mr, "SITES", {"m": frozenset()})
    monkeypatch.setattr(cs, "MECHANISM_NAMES", (("m", "x"),))
    _no_tree(monkeypatch)
    _said(mr.findings()[0], "the calibration has")


def test_a_site_in_a_class_the_tree_lacks_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr, "SITES", {"m": frozenset({("no.Such", "<init>")})})
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "'m': no class no.Such in the tree")


def test_a_site_on_a_method_the_class_lacks_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr, "SITES", {"m": frozenset({("ij.IJ", "noSuchMethod")})})
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "ij.IJ declares no method 'noSuchMethod'")


def test_the_ambiguous_names_pin_fires(tree, monkeypatch):
    monkeypatch.setattr(mr, "AMBIGUOUS", ())
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "ij1's ambiguous simple names are")


def test_the_giant_component_size_pin_fires(tree, monkeypatch):
    monkeypatch.setattr(mr, "SCC_SIZE", 1)
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "the giant strongly-connected component is")


def test_a_hub_outside_the_giant_component_fires_both_of_its_clauses(tree, monkeypatch):
    giant = set(tree.scc()[0])
    outsider = next(k for k in sorted(tree.paths) if k not in giant)
    monkeypatch.setattr(mr, "SCC_MEMBER", outsider)
    _fast_calibrate(monkeypatch)
    found = mr.findings(tree)[0]
    _said(found, f"{outsider} is no longer in the giant component")
    _said(found, "the free control disagrees with the component walk")


def test_a_derives_pin_on_a_vanished_row_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr, "DERIVES", {"No Such Row": ("m", ("a.B", "c"))})
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "DERIVES names 'No Such Row'")


def test_a_derives_pin_whose_row_no_longer_reaches_the_mechanism_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr, "SITES", {"m": frozenset({("ij.IJ", "<init>")})})
    monkeypatch.setattr(mr, "DERIVES", {"Quit": ("m", ("a.B", "c"))})
    monkeypatch.setattr(mr.Tree, "witness", lambda self, *a, **k: None)
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "'Quit' no longer reaches 'm' on its own arm")


def test_a_derives_pin_whose_hop_is_off_the_path_is_a_finding(tree, monkeypatch):
    dist = tree.walk(_QUIT["klass"], _QUIT["arg"], guards=True)
    site = next(n for n in sorted(dist) if dist[n][1] is not None)
    monkeypatch.setattr(mr, "SITES", {"m": frozenset({site})})
    monkeypatch.setattr(mr, "DERIVES", {"Quit": ("m", ("no.Such", "hop"))})
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "reaches 'm' without passing no.Such.hop")


def test_a_ground_truth_row_count_pin_fires(tree, monkeypatch):
    monkeypatch.setattr(mr, "GROUND_TRUTH", {"ij.plugin.Options": (999, 1)})
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "ij.plugin.Options backs ")


def test_a_walk_that_reproduces_the_authored_contrastadjuster_verdict_is_a_finding(
        tree, monkeypatch):
    monkeypatch.setattr(mr, "QUESTION_SITES", frozenset())
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "the walk now reproduces #150's authored 0 of 3")


def test_the_constructor_pin_fires(tree, monkeypatch):
    monkeypatch.setattr(mr, "CONSTRUCTORS", 0)
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "classes have a constructor span, CONSTRUCTORS pins 0")


def test_the_one_liner_pin_fires(tree, monkeypatch):
    monkeypatch.setattr(mr, "ONE_LINERS", 0)
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "one-line method bodies call out, ONE_LINERS pins 0")


def test_a_tree_where_no_class_has_an_exact_entry_fires_the_three_entry_clauses(tree,
                                                                                monkeypatch):
    monkeypatch.setattr(mr.mf, "entry_methods", lambda *a, **k: frozenset())
    # Every row-backing class is inexact now, yet only the same 8 declare neither `run` nor
    # `setup`, so the real pin still agrees; move it to fault the second clause on its own terms.
    monkeypatch.setattr(mr, "ENTRY_FROM_BASE", -1)
    _fast_calibrate(monkeypatch)
    found = mr.findings(tree)[0]
    _said(found, "row-backing classes have no signature-matching entry, ENTRY_INEXACT pins")
    _said(found, "declare no `run` or `setup` at all")
    _said(found, "a class outside `ij.plugin.frame` now has no signature-matching entry")


def test_a_row_backing_class_with_no_seed_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr.Tree, "entries", lambda self, klass: ())
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "row-backing class(es) get no seed at all")


def test_a_class_reading_that_rules_something_out_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr, "SITES", {"m": frozenset()})
    _fast_calibrate(monkeypatch, [{"mechanism": "m", "reading": "class", "reaches": "5",
                                   "ruled_out": "5", "of_rows": "10"}])
    _said(mr.findings(tree)[0], "the `class` reading now rules something out")


def test_a_partial_reading_that_rules_out_no_more_than_guarded_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr, "SITES", {"m": frozenset()})
    _fast_calibrate(monkeypatch, [
        {"mechanism": "m", "reading": r, "reaches": "10", "ruled_out": "0", "of_rows": "100"}
        for r in ("partial", "guarded")])
    _said(mr.findings(tree)[0], "the `partial` reading no longer rules out more than `guarded`")


def test_a_digest_pin_that_is_not_the_assets_text_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr, "DIGEST", "0" * 64)
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "asset digest")


def test_a_missing_asset_with_a_tree_is_a_finding(tree, monkeypatch):
    monkeypatch.setattr(mr, "ASSET", _NOWHERE)
    _fast_calibrate(monkeypatch)
    _said(mr.findings(tree)[0], "no asset at build/no-such-place/x.tsv; run --write")
