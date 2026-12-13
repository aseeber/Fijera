"""One class, 24 rows, and three of the four working cells are empty — #147.

`ij.plugin.SimpleCommands` is the largest ticket in #142's queue and was the worst tangle in
the backlog: 24 unbuilt rows across twelve submenu paths and both tiers, generating **91 of the
147 shared-class group pairs** in the whole graph. Four of the 24 ran from #147 and twenty
refused by naming a mechanism; [#158](https://github.com/aseeber/PyFiji/issues/158) built one of
those mechanisms and the split is **eight and sixteen**.

WHY THE EMPTY CELLS ARE ASSERTED TWICE AND WHY THAT IS NOT BELT AND BRACES
=========================================================================
`Rename...`, `Set Label...` and `Reset...` recorded **no observable at all** on either
specimen. An assertion that PyFiji also produces nothing would pass with the module deleted,
which is `CONTEXT.md`'s twenty-ninth caution — an expectation moving with its subject. So each
of the three is asserted from **two sides**:

* **The cell**, over all 29 keys `command_survey.PRODUCED` can answer rather than over the
  empty string. Nothing moved *and the instrument was watching 29 things* is a claim; nothing
  moved is not. (28 until [#304](https://github.com/aseeber/PyFiji/issues/304) built the
  internal clipboard and `clip` joined. The figure is a hand count of a frozenset and will go
  stale again; `whole_state` below reads it off `PRODUCED` and is what the tests compare.)
* **The other arm**, off ij1's source. Every one of the three is empty because the dialog's
  default is the value already there ([#144](https://github.com/aseeber/PyFiji/issues/144)'s
  fork: an invariant cell is one arm of two, and here the measured arm is the *identity*). So
  the non-identity arm — a title actually typed, a label actually changed, a choice actually
  moved — is asserted against the Java, which is the only evidence there is for it.

That pairing is this file's answer to [#148](https://github.com/aseeber/PyFiji/issues/148),
offered as a worked example rather than as a ruling: **#148 is still open and the rule is its
to make.** What is recorded here is that the three rows have three *different* reasons for
an empty cell, which is the fact a per-ticket rule would flatten — and a fourth and fifth
reason are in the twenty that refuse (`show_fonts`, a sampling race against a `Thread`;
`search`, two seconds of work inside a subsystem the instrument does not watch).

`Remove Slice Labels` is the fourth built row and the only one with a digest to hit. It is
specimen-dependent, so it gets the ordinary whole-cell treatment on both specimens.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs

from pyfiji.ij1 import (
    browser_launcher,
    control_panel,
    executer,
    image_plus,
    macro,
    macro_installer,
    macro_tool_runner,
    menus,
    outside,
    prefs,
    simple_commands,
    toolbar,
    undo,
)
from pyfiji.ij1.ij import IJ, NAMED_DIRECTORY_TITLES, get_directory
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.ui.control_panel import TreePanel

ROWS = {r["label"]: r for r in cs.effects()}

#: The five rows a click runs, with the tier the reference measured **for that row** — which
#: is ADR 0014:144-145's unit and the reason this ticket holds two tiers without holding two bars.
BUILT = (("Rename...", "rename", "invariant"),
         ("Set Label...", "set", "invariant"),
         ("Remove Slice Labels", "remove", "specimen-dependent"),
         ("Reset...", "reset", "invariant"),
         ("About This Submenu...", "about", "invariant"))

#: The four whose cell is empty on both specimens. Not a subset typed by hand — asserted
#: against the reference in `test_the_empty_cells_really_are_empty`, so a re-measured
#: reference that filled one of them fails here rather than silently weakening a test.
#:
#: **`About This Submenu...` is the fourth, added by
#: [#509](https://github.com/aseeber/PyFiji/issues/509), and it is here for a different reason
#: from the other three.** Theirs are empty because the dialog's defaults were accepted and
#: nothing changed — the identity arm the name is about. This one is empty because the row's
#: whole effect is a *notice*: ij1 put a `MessageDialog` on screen and moved no watched key,
#: and a headless PyFiji writes one line to stdout and moves no watched key. Two different
#: ways to produce the same twenty-eight unchanged readings, which is why the cell can grade
#: this row at all. The `dlg=` term the reference would have carried is **not** in this cell —
#: `tools/command_effects.js:855-866` records that its dismisser was already dead by row 421
#: and that *"two 19-row smoke runs record its box four times out of four"* — so the one term
#: that could have told the two apart is missing for a reason that has nothing to do with
#: either. `docs/wayfinder/the-headless-message-box.md` §4 is the reading.
IDENTITY_ARM = ("Rename...", "Set Label...", "Reset...", "About This Submenu...")

IJ1SRC = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
          / "ImageJ-1.54p" / "ij")

JAVA = (IJ1SRC / "plugin" / "SimpleCommands.java").read_text(encoding="utf-8")

#: `ij/IJ.java`, for the one claim in this module that is about **another** class's constant.
#: Read rather than quoted because the copy #289 deleted agreed with a quotation and not with
#: the source — see `test_the_documentation_stem_has_one_spelling_and_it_is_ijs`.
JAVA_IJ = (IJ1SRC / "IJ.java").read_text(encoding="utf-8")

#: `run`'s body alone, `SimpleCommands.java:20-62`. Sliced rather than searched whole — see
#: `test_the_dispatch_answers_every_argument_ij1s_own_chain_does` for what the whole file
#: gets wrong.
RUN_BODY = JAVA.split("public void run(String arg)")[1].split("private synchronized")[0]

#: The team's own preferences file, which `Open as Panel`'s cell is a delta against: its
#: `~` on `.Control_Panel.@Main` means the measuring machine already had that key.
PREFS_FIXTURE = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
                 / "ij-prefs-fixture.txt")


def _load_fixture():
    """`tests/test_control_panel._load_fixture` — the reset is the fresh JVM the load
    belongs to, because this module's `command_survey` import has already served a dozen
    keys from their defaults and `prefs.load` refuses to arrive after that."""
    prefs.reset()
    prefs.load(PREFS_FIXTURE)

#: This module's own source, for the same reason: the arms it handles are read back rather
#: than listed, so the two chains are compared and neither is transcribed into a test.
PORT = pathlib.Path(simple_commands.__file__).read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, made automatic for this file — see it for what it puts
    back. Macro options and `choice_index` as well, because both are process-wide statics that
    `Reset...` writes and a leaked value changes what the *next* dialog in the suite reads."""
    yield
    macro.set_options(None)
    simple_commands.choice_index = 0
    # **And the toolbar's custom slots**, as of
    # [#615](https://github.com/aseeber/PyFiji/issues/615): `Magic Montage Tools` writes
    # `ij1/toolbar.py`'s module-level `names`/`icons`/`tools`/`menus`, which are ij1's
    # statics and therefore outlive the test. Every reader rebuilds them — `ui/toolbar`'s
    # constructor re-seeds and `addMacroTool`'s `id==0` calls `resetTools` — so nothing in
    # the suite depends on this today. It is here for #614's reason rather than for a
    # failure: process-wide state a test writes and does not put back is a test deciding
    # another test's outcome, and the one that finds out is in a different file.
    toolbar.reset_slots()


@pytest.fixture
def staged(request, tmp_path):
    """One specimen's precondition, with no row run yet. Returns `(letter, directory)`.

    Separate from a `clicked` fixture because three of the four rows here need the
    *before* snapshot as well as the after — an empty cell can only be asserted as a
    difference of two readings.
    """
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    return which, directory


def whole_state():
    """Every key `command_survey.PRODUCED` can answer, serialised — a 29-key snapshot today.

    `sorted` so two readings are comparable as strings, which `observable` does not promise
    for an arbitrary key order.
    """
    return cs.observable(sorted(cs.PRODUCED))


# ---------------------------------------------------------------------------
# 1. The 24 rows are one module's, and none of them answers with a class name
# ---------------------------------------------------------------------------

def test_this_class_owns_all_twenty_four_rows_and_none_answers_notbuilt():
    """**The ticket, at the level the survey can see it.**

    Before this ticket all 24 rows answered `NotBuilt` — *"ij1 answers this row with
    ij.plugin.SimpleCommands"* — which was true and is now a lie, because the class is
    transcribed and what each row lacks is underneath it. That is `MECHANISM_GAPS`' #95
    narrowing applied twenty times at once.

    Counted off the inventory rather than off `MENU_ROWS`, so the class's own declaration
    cannot be the thing that decides how many rows it has.
    """
    ours = {r["label"] for r in cs.leaves()
            if r["klass"] == "ij.plugin.SimpleCommands"}
    declared = set(simple_commands.MENU_ROWS) | set(simple_commands.MENU_GAPS)
    assert len(ours) == 24, "the inventory's own count of this class's rows"
    assert declared == ours, "every row this class backs is declared by this module"
    for label in sorted(ours):
        factory, _ = executer.COMMANDS[label]
        assert factory.__name__ != "NotBuilt", f"{label} still names the class"


def test_paying_the_biggest_mechanism_freed_four_rows_where_seven_were_behind_it():
    """The figures the module docstring quotes, computed here so they cannot go stale — and
    #147's prediction, now that the mechanism has been paid and it can be graded.

    ADR 0014's prediction holds: **paying the largest gap does not empty the queue**, and the
    thirteen rows on six other mechanisms are exactly where they were. #147's own sentence was
    that *"paying #158 — the largest single mechanism here, seven rows — would leave thirteen of
    these twenty exactly where they are"*, and **that sentence is true and it is not the
    number a reader takes from it**: thirteen did stay, and the other seven did not all go. Four
    rows left the table. Three changed queue, from the launcher to an `IJ.getDirectory` arm,
    because they were behind two mechanisms and a table keyed by label counts a row once.

    So a mechanism's rows-gated figure is an **upper** bound on what paying it frees. That
    matters past this class, because it is the metric #150 ranked all 38 mechanisms by.
    """
    gaps = simple_commands.MENU_GAPS
    # **(18, 6) until [#604](https://github.com/aseeber/PyFiji/issues/604) moved
    # `Search...` across**, and this pair is why that ticket found two prose counts in
    # `simple_commands.py` reading *seven* over a table of six: #598 moved
    # `Distribution...` out, corrected the pin here because this test went red, and left
    # the two sentences beside the table saying what they had said before. A pin a test
    # holds moves on the landing that breaks it; a number in a docstring moves when
    # somebody reads it. The two sentences now cite this line.
    #
    # **(19, 5) -> (20, 4) with [#607](https://github.com/aseeber/PyFiji/issues/607)**, and
    # the two sentences that cite this line were *still* wrong when it got here: the heading
    # said *SIXTEEN ROWS RUN AND EIGHT REFUSE* over nineteen and five, and the paragraph
    # below it said *eight entries* over the same five. #604's repair — *make the sentences
    # cite the pin* — was made and did not work, and #607 found why: both numbers are
    # spelled in **words**, and `tools/prose_pins.py` matches digits, because the measured
    # progression in its own docstring was taken over digits. A citation is not an oracle.
    # The number still has to be readable by the thing that checks it.
    #
    # **(20, 4) -> (21, 3) with [#615](https://github.com/aseeber/PyFiji/issues/615)**, and
    # that landing found the repair prescribed above is **not available**, which is the
    # reading the three tickets before it leave no room for. #604 said *make the sentences
    # cite the pin*; #607 said the citation is not an oracle, the number has to be in
    # digits for `prose_pins` to read it. It does not: `tools/prose_pins.py:158-172`
    # resolves a symbol only when it is a module-level `UPPER_CASE = <int literal>`, and
    # `MENU_ROWS` and `MENU_GAPS` are **dicts**. Spelling them in digits would make them
    # *look* checkable and change nothing. So the honest state of these two sentences is
    # that they are hand counts beside a pin, the pin is this line, and #615 moved them by
    # hand for the fourth consecutive time.
    #
    # **(21, 3) -> (22, 2) with [#623](https://github.com/aseeber/PyFiji/issues/623)**, which
    # found the fifth consecutive lapse and a **second** sentence lapsing beside the first:
    # the `BUILT_LABELS` heading read *All twenty of `MENU_ROWS`* over twenty-one entries and
    # the paragraph under it read *The four labels this class does not run* over a `MENU_GAPS`
    # of three. Both were running totals in words, both stale since #615, and both are now
    # phrases with no number in them at all — *every key of `MENU_ROWS`*, *the labels this
    # class does not run*. That is the repair the three tickets above could not find: not
    # *cite the pin* and not *spell it in digits*, but **stop stating the quantity**, which is
    # the only form `prose_pins` cannot be wrong about because there is nothing left to read.
    #
    # **(22, 2) -> (23, 1) with [#612](https://github.com/aseeber/PyFiji/issues/612)**, and
    # the repair above is what made it a one-line change: #623 took the two running totals out
    # of the prose and nothing in this module stated a quantity for this landing to lapse on.
    # Six consecutive lapses, then the first landing with nothing to lapse — which is the
    # repair being tested rather than merely described, and the only way that claim could have
    # been tested was for the next ticket to move the pair again.
    #
    # The row that left is `Display LUTs`, the **last of the four macro rows**, so
    # `MENU_GAPS`' macro-language line is empty and this class's one remaining refusal is a
    # preference write (`Open as Panel`, ADR 0011). The hub that named #147 is one row from
    # having no mechanism sentence at all, and the one left cannot be paid.
    #
    # **(23, 1) -> (24, 0) with [#649](https://github.com/aseeber/PyFiji/issues/649), and
    # the sentence above is wrong in the one way it could not have been checked.** *The one
    # left cannot be paid* was true of code and false of the tree: `a preference write` was
    # not an absence, it was ADR 0011 declining to write a file, and
    # [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed that in a sentence.
    # So `ij.plugin.SimpleCommands` — the hub #147 raised twenty refusals on, the largest
    # single arrival this table has ever had — now has **no refusing row at all**, and the
    # last one left without a line of ij1 being transcribed for it.
    #
    # `len(set(gaps.values())) == len(gaps)` is `0 == 0` from here on and says nothing. It
    # is kept rather than deleted because the claim it makes — *no two of these rows share a
    # sentence* — is about a table that can grow again, and a clause removed on the landing
    # that emptied a table is a clause nobody puts back on the landing that refills it.
    assert (len(simple_commands.MENU_ROWS), len(gaps)) == (24, 0)
    assert len(set(gaps.values())) == len(gaps), "no two of these rows share a sentence now"
    #: **The three that were on the directory arm are gone from this table**, which is the
    #: other end of the sentence above: #147 predicted seven rows would leave when the
    #: launcher landed and four did, because three were behind two mechanisms.
    #: [#500](https://github.com/aseeber/PyFiji/issues/500) paid the second one and the
    #: three left — so the upper bound was off by exactly the rows that needed two tickets,
    #: and this is the first place in the tree where both halves of such a bound have been
    #: paid and the arithmetic can be checked rather than reasoned about.
    #: **Spelled `IJ.getDirectory` and not `getDirectory` since
    #: [#586](https://github.com/aseeber/PyFiji/issues/586)**, which is a correction and not
    #: a loosening: the macro language has a built-in of that bare name, `Search.txt` calls
    #: it, and the re-read sentence lists it — so the substring test started matching a
    #: *different* `getDirectory` in a sentence about a different mechanism entirely. An
    #: assertion by substring over prose that other tickets rewrite is only as narrow as the
    #: rarest spelling of its subject, and `ij/` has two things called this.
    assert not any("IJ.getDirectory" in m for m in gaps.values())
    #: **Twelve, and the thirteenth did not move the way the other seven did.**
    #: [#509](https://github.com/aseeber/PyFiji/issues/509) took `About This Submenu...` out
    #: by building `IJ.showMessage`, and that is a third shape this count has now seen: #147's
    #: seven were predicted and four arrived, #500's three needed a *second* mechanism, and
    #: this one left because the sentence had named a class where the code called a method.
    #: Nothing in the prediction arithmetic above covers that case — a row can leave this
    #: table because the ticket that filed it read one line wrong, and no upper bound on
    #: *paying* a mechanism can price that.
    # **Six -> five with [#604](https://github.com/aseeber/PyFiji/issues/604)**, which
    # built `Search.txt`'s twelve built-ins. Its shape is the fifth one below repeated on
    # the same mechanism three tickets later — a macro-file row freed by its own bill
    # being paid — so this count has now moved for six distinct reasons and the second
    # and sixth are the same reason twice. The derived-count paragraph below is what
    # makes that legible: with every sentence carrying its own bill, an ordering of these
    # rows by cost exists, and the cheapest has left three times running.
    # **Five -> four with [#607](https://github.com/aseeber/PyFiji/issues/607)**, and it is
    # a **seventh** shape, which is the one no ordering by cost can hold. The derived-bill
    # paragraph above says these rows are rankable because each sentence carries its own
    # bill; `interactive`'s bill was *"a text area that reports the keystroke"* and the
    # thing it cost was one statement, `ta.installEventFilter(self)`. It sat at the top of
    # that ordering for 112 tickets after its class was built, through three tickets that
    # each re-read where it stood (#495, #578, #586) and none that opened
    # `Editor.java:1086` to see that the method all three of them named has an empty body.
    # A bill can be derived; a bill that is *wrong about which method it is a bill for*
    # cannot be, and that is the gap between this count's sixth shape and its seventh.
    # **Four -> three with [#615](https://github.com/aseeber/PyFiji/issues/615)**, and it is
    # the **first** of the eight shapes where the sentence was right in every clause and the
    # bill it implied was right too — `openFromIJJar` really was one method over a resource
    # tree the package already had, and `the toolbar's macro-tool slots` really was the
    # expensive half. What the derived-bill ordering still could not say is *which of the
    # two conjuncts* the cost was in, and a sentence naming two mechanisms has no column
    # for that in any instrument here.
    # **Three -> two with [#623](https://github.com/aseeber/PyFiji/issues/623)**, a **ninth**
    # shape and the one that breaks the derived-bill ordering from the other end. The seventh
    # shape was a bill *wrong about which method it was for*; this one is a bill whose lead
    # names a mechanism of the wrong **kind** — *a non-image top-level window* for a row whose
    # window is an `ij.gui.GenericDialog` subclass, built at #536. Its second conjunct, *started
    # on its own thread*, was exact. So an ordering by cost ranked this row behind eight other
    # labels waiting on a window class, when what it was actually short of was one module and
    # seven `TextRoi` statics. Two of the nine shapes are now *the sentence was wrong about
    # what it named*, and they are the two the ordering cannot be rescued from — the other
    # seven are all about size or about who pays.
    # **Two -> one with [#612](https://github.com/aseeber/PyFiji/issues/612)**, a **tenth**
    # shape and the one that breaks the derived-bill ordering outright. `display`'s bill was
    # derived on every run, it was right every time, it went to **zero** — and the row still
    # did not run. What stopped it was `macros/ShowAllLuts.txt:16`'s `run("Select All")`, a
    # menu command the macro *drives*, in another submenu, on a class the sentence never
    # named. So a derived bill can be right about the bill, right about the method and right
    # about the cost, and still be ranking the wrong thing: a macro row's bill is what it
    # **calls**, and what it **runs** is a second list nothing in this tree derives. Three of
    # the ten shapes are now *the sentence was wrong about what it named*, and this is the
    # only one of the three where the sentence was not wrong about anything it said.
    # **One -> zero with [#649](https://github.com/aseeber/PyFiji/issues/649)**, an
    # **eleventh** shape and the only one that is not about a bill at all. `opencp`'s
    # sentence was accurate in every clause from the day it was written to the day it was
    # deleted: `:189-190` really do put two keys into `ijPrefs`, `Prefs.savePreferences`
    # really does copy them to `IJ_Prefs.txt` at quit, and those two keys really are the
    # whole of the committed cell. Nothing in it could be derived, costed or ordered,
    # because **what it named was not missing** — `prefs.set` had been in the port since
    # #30. It was a ruling, ADR 0011's, and
    # [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed it.
    #
    # So the ten shapes above are ten ways a *bill* can mislead an ordering, and this is
    # the one where there was no bill. A mechanism queue ranked by cost cannot rank a
    # decision, and `tools/command_survey.py`'s own comment on this entry had said as much
    # — *a decision rather than a thing* — for eighteen tickets without anything acting on
    # it. **This table is now empty**, which is the other reason the shape is worth the
    # lines: the hub #147 raised twenty refusals on has none, and the last to go was the
    # only one that had never been wrong.
    assert len(gaps) == 0
    assert not any("showMessage" in m for m in gaps.values())
    #: **Seven, and the one that left is a fifth shape: a row freed by a mechanism paid in
    #: a module this class does not touch.** [#586](https://github.com/aseeber/PyFiji/issues/586)
    #: built `Macro_Runner.runMacroFromIJJar` and eight `ij.macro.Functions` built-ins for
    #: `Image ▸ Color ▸ Invert LUTs`, and the thing that made that row the one freed was not
    #: its mechanism — all four macro-file rows share it — but the **size of its bill**,
    #: which no table in this tree held. Its macro calls twelve built-ins and this port
    #: already had four of them, so the bill was eight; the other three call sixteen,
    #: thirteen and sixteen and were short of fifteen, ten and fourteen. So a mechanism's
    #: rows-gated figure
    #: over-counts for a *fourth* reason, and it is the one most invisible from here: the
    #: rows behind one name can want different amounts of it. The sentences left now
    #: each carry their own count, derived from the macro file against
    #: `functions.BUILT_IDS` by `tests/test_macro_language.py`.
    #:
    #: **And the bills shrink on their own**, which this paragraph did not predict and
    #: [#596](https://github.com/aseeber/PyFiji/issues/596) measured: that ticket built
    #: `MeasureStack`'s ten and the *other two* bills fell to twelve each, because `run`,
    #: `exit`, `saveSettings` and `restoreSettings` are on more than one list. So the
    #: ordering of these rows by cost is not fixed — paying the cheapest makes the next
    #: cheapest cheaper still, by an amount no table here records.
    assert not any("InvertAllLuts" in m or "MeasureStack" in m for m in gaps.values())
    #: **Eight, and the four that left are a fourth shape: a *group* dissolving.** The seven
    #: #147 predicted, the three that needed a second mechanism and the one whose sentence
    #: had named the wrong unit were all rows leaving one at a time. These four --
    #: `Results... `, `Table... `, `Image to Results`, `Results to Image` -- left together on
    #: [#516](https://github.com/aseeber/PyFiji/issues/516) because the thing they shared was
    #: an English phrase (*a live ResultsTable and its window*) and not a stopping point:
    #: four statics of two classes, each one a few dozen lines, under one name. So the upper
    #: bound this test is about has a mirror image, and #516 is it -- a mechanism's rows-gated
    #: figure over-counts what paying it frees, and a *group* of rows under one phrase
    #: under-counts how many tickets it takes to free them, right up until somebody looks and
    #: finds it takes one.
    assert not any("ResultsTable" in m or "Opener." in m for m in gaps.values())
    assert set(simple_commands.MENU_ROWS) - set(simple_commands.MENU_GAPS) == set(
        simple_commands.MENU_ROWS), "a label cannot both run and refuse"


def test_every_gap_names_a_mechanism_a_line_and_never_this_class():
    """`NeedsMechanism`'s contract, per row.

    Three things each sentence owes, and the third is the one a class ticket gets wrong:
    a citation so the claim is checkable, a mechanism rather than a class the reader is
    already looking at, and **not this class** — `PyFiji has no ij.plugin.SimpleCommands`
    would be the exact falsehood the twenty rows were lifted out of `NotBuilt` to stop
    telling.

    **The citation was `SimpleCommands.java` for all twenty and is any `.java` file now**, which
    #158 is the reason for: three of these rows stop at an `IJ.getDirectory` arm, so the line
    that decides is `IJ.java`'s. Requiring this class's own file would have made the honest
    sentence fail the test and the misleading one pass it.
    """
    for label, mechanism in sorted(simple_commands.MENU_GAPS.items()):
        assert re.search(r"\w+\.java:\d", mechanism), label
        assert not mechanism.startswith("ij.plugin.SimpleCommands"), label
        factory, arg = executer.COMMANDS[label]
        assert factory.__name__ == "NeedsMechanism"
        assert arg == mechanism
        # The sentence a user reads, assembled the way `NeedsMechanism.run` does.
        with pytest.raises(NotTranscribed, match=re.escape(mechanism)):
            factory().run(arg)


def test_the_dispatch_answers_every_argument_ij1s_own_chain_does():
    """A ratchet against the failure a twenty-arm `else if` invites: a dropped arm.

    ij1's arguments are read out of the Java rather than listed here, so an ij1 upgrade that
    adds one fails this test instead of leaving a silent hole. `showdir` is the one arm that
    is a prefix and not an equality (`:55-56`), and it is asserted through all seven of its
    live labels below.
    """
    equals = set(re.findall(r'arg\.equals\("([^"]+)"\)', RUN_BODY))
    assert len(equals) == 19, "ij1's own count of equality arms"
    # **Scoped to `run` on purpose, and the first draft of this test was not.** Over the whole
    # file the same regex finds twenty, because `showDirectory` tests `arg.equals("image")`
    # twice (`:224`, `:238`) — and there `arg` is the *stripped* `showdir` suffix, not the
    # dispatch argument. One parameter name, two meanings inside one class, which is
    # [#157](https://github.com/aseeber/PyFiji/issues/157)'s defect from the other side.
    assert "image" not in equals
    handled = set(re.findall(r'arg == "([^"]+)"', PORT))
    assert equals <= handled, f"unhandled ij1 arguments: {sorted(equals - handled)}"
    assert 'arg.startsWith("showdir")' in JAVA
    # And two of the nineteen reach no menu row, which is why they are transcribed as
    # refusals rather than dropped — see the module docstring's last section.
    #
    # **Scoped to this class's own registrations as of
    # [#515](https://github.com/aseeber/PyFiji/issues/515), and the widening was a false
    # positive waiting to happen.** It read every argument string in the registry, which was
    # the same set while `install` and `missing` were words only `SimpleCommands` used;
    # #515 landed `Plugins ▸ Shortcuts ▸ Add Shortcut... `, whose entry is
    # `ij.plugin.Hotkeys("install")`, and the unscoped version went red for a row in another
    # submenu backed by another class. An argument is a string **per class** — `split_entry`
    # reads it off that class's own table entry — so the question has to be asked of the
    # factory as well as of the word.
    rows = {arg for factory, arg in executer.COMMANDS.values()
            if isinstance(arg, str) and factory is simple_commands.MENU_COMMAND}
    assert {"install", "missing"} & rows == set(), (
        "neither is an argument this class is registered at")


# ---------------------------------------------------------------------------
# 2. Remove Slice Labels — the one built row with a digest to hit
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_remove_slice_labels_reproduces_both_of_fijis_cells(staged):
    """**Every key the reference recorded, in its own order, as one string** — the same
    comparison #145 made for its three rows.

    One key on each specimen and it is `img.labels`, so this row's whole observable is the
    label store. The two digests differ (`fd546989` / `a1a43b6f`) because the specimens have
    17 and 16 slices, which is the *reason* the reference calls the row
    specimen-dependent — and it is also `labels_digest`' null rule confirmed from the write
    side: the after-values are `dstr` over `"|null"` repeated 17 and 16 times.
    """
    which, _ = staged
    cell = ROWS["Remove Slice Labels"]["after_a" if which == "a" else "after_b"]
    keys = [key for key, _ in cs.cell_keys(cell)]
    assert keys == ["img.labels"], "the whole of this row's observable"
    assert set(keys) <= set(cs.PRODUCED)
    executer.run("Remove Slice Labels")
    assert cs.observable(keys) == cell


def test_the_null_rule_is_what_the_digest_confirms():
    """The digest, derived rather than only matched — so a coincidence cannot pass.

    `labels_digest` joins the labels with `|` and a Java `null` contributes the four
    characters `null`. #57 confirmed that reading `Bat Cochlea Volume`'s committed value;
    this is the same rule from the other end, on a stack whose labels were cleared by a row.
    """
    for which, n in (("a", 17), ("b", 16)):
        cell = ROWS["Remove Slice Labels"][f"after_{which}"]
        assert cell == f"img.labels={cs.dstr('|null' * n)}"


def test_a_one_slice_image_clears_the_prop_and_a_stack_does_not(staged):
    """`:166-167`'s `size==1` guard, which is the whole subtlety of a nine-line method.

    A one-slice image's label is **derived** from the `Slice_Label` prop or from `Info`
    (`ImagePlus.slice_label`), so clearing the array alone would let the derivation put it
    straight back. Both directions are asserted, because a transcription that cleared the
    prop unconditionally would pass a test that only looked at the single-plane case — and
    on a stack the prop is not where the labels come from at all.
    """
    stack = IJ.get_image()
    assert stack.stack_size() > 1, "the specimen, and it must be read before the substitution"
    stack.set_prop("Slice_Label", "untouched")
    simple_commands.SimpleCommands().remove_stack_labels()
    assert stack.get_prop("Slice_Label") == "untouched", ":166 guards on size==1"
    assert all(stack.slice_label(i) is None for i in range(1, stack.stack_size() + 1))

    single = image_plus.ImagePlus.from_array("one.tif", np.array([[1, 2], [3, 4]], np.uint8))
    single.set_prop("Slice_Label", "kept")
    single.materialise_stack()
    WindowManager.set_temp_current_image(single)
    simple_commands.SimpleCommands().remove_stack_labels()
    assert single.slice_label(1) is None, "and not re-derived from the prop"
    assert single.get_prop("Slice_Label") is None                  # :167


def test_a_written_none_is_not_the_same_as_no_label_store():
    """`ImagePlus.set_slice_label`'s finding, and it is the reason the setter exists at all.

    `slice_labels is None` means *this image has no store*, which sends `slice_label` to
    `derived_slice_label`. So clearing the attribute instead of writing `None` into it would
    let an `Info` string re-derive the label the caller just removed — asserted directly,
    because the row-level test above would also pass on an image with no `Info`.
    """
    imp = image_plus.ImagePlus.from_array("info.tif", np.array([[1, 2], [3, 4]], np.uint8))
    imp.info = "a DICOM tag dump"
    imp.materialise_stack()
    assert imp.slice_label(1) is not None, "derived from Info, ImagePlus.java:1778-1779"
    imp.set_slice_label(None, 1)
    assert imp.slice_labels == [None], "an explicit null, not an absent store"
    assert imp.slice_label(1) is None
    # And the silent bounds guard, `ImageStack.java:254` — a write past the end is ignored.
    imp.set_slice_label("x", 2)
    imp.set_slice_label("x", 0)
    assert imp.slice_labels == [None]


# ---------------------------------------------------------------------------
# 3. The four empty cells, from both sides
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("label", IDENTITY_ARM)
def test_the_empty_cells_really_are_empty(label):
    """Read off the reference, so `IDENTITY_ARM` above is checked rather than trusted.

    A re-measured reference that filled one of these — which is exactly what #148's option
    (c) would do — fails here, and the failure points at the row whose evidence changed
    rather than at a test that quietly stopped asserting anything.
    """
    row = ROWS[label]
    assert (row["obs_a"], row["obs_b"]) == ("-", "-")
    assert (row["after_a"], row["after_b"]) == ("-", "-")
    assert row["outcome_a"] == row["outcome_b"] == "OK", "recorded as having run"
    assert row["tier"] == "invariant"


def test_about_this_submenu_writes_ij1s_four_lines_and_captions_nothing(staged, capsys):
    """**The row this ticket landed, graded on what it writes rather than on what it leaves.**

    The cell above says nothing moved and the test below says nothing moved, and between them
    a row that did *nothing at all* would pass both. This is the assertion that separates
    them, and there is only one observable to make it from: `IJ.java:817` is
    `System.out.println(msg)`, so the message goes to stdout and the caption does not go
    anywhere. Both halves are asserted — the four lines exactly, and `ABOUT_PLUGINS_TITLE`
    *absent* — because dropping the caption is the one thing a headless run does that a
    windowed one does not, and a port that helpfully prefixed it would be writing a line ij1
    never writes.

    The URL is joined from `ij.URL2` live, so a scheme change in ij1 moves this message
    without this test being edited — #289's finding, which cost this row a wrong message for
    sixteen tickets.
    """
    macro.set_options("")
    executer.run("About This Submenu...")
    printed = capsys.readouterr().out
    assert printed == simple_commands.ABOUT_PLUGINS_MESSAGE + "\n"
    assert printed.count("\n") == 4, "three embedded newlines and the println's own"
    assert "\n \n" in printed, "ij1's paragraph spacing, AWT's lone space"
    assert simple_commands.ABOUT_PLUGINS_TITLE not in printed
    assert simple_commands.ABOUT_PLUGINS_TITLE == '"About Plugins" Submenu'
    assert printed.rstrip("\n").endswith("http://imagej.net/ij/plugins/jar-demo.html")
    assert not IJ.logs, "a notice is not a log line"
    assert not macro.aborted(), "and it does not cancel the caller's macro"


@pytest.mark.parametrize("label", IDENTITY_ARM)
def test_accepting_every_default_moves_none_of_the_twenty_eight_keys(label, staged):
    """The cell, asserted as a **difference of two 28-key readings** and not as `"-" == "-"`.

    Under macro options `showDialog` disposes without showing and each `getNext*` reads its
    default back (`generic_dialog.show_dialog`, `:1509-1512`) — which is the arm
    `tools/command_effects.js` drove every row on, so this is the reference's own arm and not
    a test convenience.

    The pre-reading is asserted non-empty first. Without that, a precondition that failed to
    build anything would make the comparison `"" == ""` and the test would pass having
    watched nothing.
    """
    macro.set_options("")
    before = whole_state()
    assert len(before) > 200, "the precondition put real state in front of the row"
    executer.run(label)
    assert whole_state() == before


def test_rename_writes_the_title_when_one_is_actually_typed(staged):
    """`Rename...`'s other arm, and `img.title` is one of the produced keys — so the identity above
    is a real negative and not an unwatched one.

    Two facts in one assertion, both from `:109` and `:112`: the field's default **is** the
    current title, which is why the cell is empty, and `setNextString`'s value is what lands.
    """
    imp = IJ.get_image()
    assert "img.title=" in cs.observable(["img.title"])
    macro.set_options("title=[a new name]")
    executer.run("Rename...")
    assert imp.title == "a new name"
    assert cs.observable(["img.title"]) == "img.title=a new name"


def test_set_label_writes_clears_and_declines_on_three_different_inputs(staged):
    """`:150-152`, all three arms, because the middle one is why the cell is empty.

        if (label2!=null && !label2.equals(label)) {   // unchanged -> nothing happens
            if (label2.length()==0) label2 = null;     // cleared  -> an explicit null
            ...

    The unchanged case is *not* the dialog being cancelled: the dialog was accepted and the
    value was the same, which is a different arm reaching the same empty cell. And the empty
    string is the one place `Set Label...` does `Remove Slice Labels`' job — through a
    different path, which is the only overlap between two rows of this class.
    """
    imp = IJ.get_image()
    n = imp.current_slice
    imp.set_slice_label("original", n)

    macro.set_options("label=changed")
    executer.run("Set Label...")
    assert (imp.slice_label(n), imp.get_prop("Slice_Label")) == ("changed", "changed")

    macro.set_options("label=changed")                             # the same value again
    imp.set_prop("Slice_Label", "sentinel")
    executer.run("Set Label...")
    assert imp.get_prop("Slice_Label") == "sentinel", ":150 declined the write"

    # **`label=[]` and not `""`.** An empty options string does not clear the field: with no
    # `label=` key at all `Macro.getValue` returns the *default*, which is the current label,
    # and the write is declined again. `[...]` quoting is counted rather than matched
    # (`macro.get_value` rule 3), so an empty bracket pair is the only spelling of an empty
    # value — and getting this wrong is how the third arm silently became a second copy of
    # the second.
    macro.set_options("label=[]")                                  # the field cleared
    executer.run("Set Label...")
    assert (imp.slice_label(n), imp.get_prop("Slice_Label")) == (None, None)   # :151-152


def test_resets_default_choice_is_the_one_the_reference_measured(staged):
    """`Reset...`'s three-way switch, and the static that decides which one opens.

    `choices[choiceIndex]` (`:73`) with `choiceIndex` starting at 0 is `Locked Image`, so the
    arm the reference recorded is `unlock()` on an unlocked image — the quiet path, whose
    only effect is a status line the instrument does not watch. And `:76` writes the static,
    so the dialog reopens on the last choice: asserted, because a per-instance copy would
    make every click default to `Locked Image` and nothing about the cell would say so.
    """
    assert simple_commands.CHOICES[0] == "Locked Image"
    assert simple_commands.choice_index == 0
    macro.set_options("reset=[Undo Buffer]")
    executer.run("Reset...")
    assert simple_commands.choice_index == 2, ":76 is a write to a static"
    assert undo.Undo.what == undo.NOTHING, ":102 emptied the slot"
    assert IJ.statuses[-1] == "Undo reset"


def test_unlock_beeps_only_when_a_lock_was_really_broken(staged):
    """`:86-92`, and the naming is inverted from what it looks like.

    `lockSilently` **takes** the lock and returns whether it got it, so `wasUnlocked == true`
    means *the image was free and there was nothing to unlock* — the quiet arm, and the one
    the reference measured. The beep fires on the **failure** to poll, i.e. when a lock
    really was broken, and that arm needs a lock held by another thread to reach.

    `imp.unlock()` at `:93` runs either way, which is what makes the row work: on the loud arm
    it releases somebody else's lock, and `ImagePlus.unlock`'s wrong-thread rule allows that
    on purpose.
    """
    imp = IJ.get_image()
    before = IJ.beeps
    macro.set_options("reset=[Locked Image]")
    executer.run("Reset...")
    assert IJ.beeps == before, "the quiet arm: nothing was locked"
    assert IJ.statuses[-1].endswith('is not locked')               # :88

    held = threading.Thread(target=imp.lock_silently)
    held.start()
    held.join()
    assert imp.locked, "locked by a thread that has gone away"
    macro.set_options("reset=[Locked Image]")
    executer.run("Reset...")
    assert IJ.beeps == before + 1                                  # :91
    assert IJ.statuses[-1].endswith('is now unlocked')             # :90
    assert not imp.locked, ":93 released it"


def test_the_clipboard_choice_empties_the_slot_the_precondition_filled(staged):
    """The arm that used to refuse, and it is now asserted against the state it clears.

    **This test was `..._refuses_by_name_inside_a_working_row` until
    [#304](https://github.com/aseeber/PyFiji/issues/304)** and its whole premise has expired:
    `ImagePlus.resetClipboard` had nothing to reset because `ImagePlus.clipboard` did not exist,
    and it closed with `assert "clip" not in cs.PRODUCED, "so the arm could not be asserted even
    if built"`. Both halves are now false, and the second one is why this is rewritten rather
    than deleted — the arm *can* be asserted, and the key that could not answer it is the key
    that asserts it.

    So the assertion is the one the old test said was unavailable: the precondition leaves a
    16x16 crop in the slot (`command_survey.precondition`'s `imp.copy(False)`), the arm empties
    it, and `clip` reads it on both sides. `Edit ▸ Paste` is still unbuilt and is deliberately
    not mentioned as a reason — see `SimpleCommands.reset_clipboard`, which explains why a
    reader of the slot is not what this arm needs.

    What has not changed is the row's own standing: `Reset...` is in `BUILT_LABELS` because a
    click runs and the *default* choice is `Locked Image`, and ADR 0018's rule is that a refusal
    is named rather than that a row is all or nothing.
    """
    assert "clip" in cs.PRODUCED, "the arm's observable, which #304 made answerable"
    assert cs.snapshot()["clip"].startswith("16x16:"), "the precondition's own copy"
    macro.set_options("reset=Clipboard")
    simple_commands.SimpleCommands().run("reset")
    assert cs.snapshot()["clip"] == "none"                         # :97
    assert IJ.statuses[-1] == "Clipboard reset"                    # :98


# ---------------------------------------------------------------------------
# 4. The twenty that refuse, and the two that are not identity arms
# ---------------------------------------------------------------------------

def test_every_show_folder_arm_is_a_title_ij_getdirectory_answers_by_name():
    """The seven labels and the seven arms, and **none of them is in `MENU_GAPS`.**

    #142 measured `SimpleCommands`' other 251 cross-group row pairs and **none** shares a
    method: every other arm is its own `else if` calling its own helper. So the class that
    looked like the worst tangle in the backlog is, at the level of the code, seven rows and
    one 44-line method — and *sharing* an arm is why they shared a mechanism ticket.

    #147 predicted that paying the launcher would free all seven and four were freed,
    because three were behind **two** mechanisms and a table keyed by label counts a row
    once. [#500](https://github.com/aseeber/PyFiji/issues/500) paid the second, so the
    prediction is right in the end and was wrong about the ticket — which is the useful
    form of *a mechanism's rows-gated figure is an upper bound*: it is an upper bound on
    one ticket and an exact count over all of them.

    Derived from `MENU_ROWS` rather than listed, so an eighth row in this submenu is a
    finding here and not a silent pass.
    """
    arms = sorted(arg[len("showdir"):].lower()
                  for arg in simple_commands.MENU_ROWS.values()
                  if arg.startswith("showdir"))
    assert arms == sorted(simple_commands.SHOW_FOLDER_ARMS)
    assert len(arms) == 7
    for arm in arms:
        assert arm in NAMED_DIRECTORY_TITLES, "an arm the else branch would send to a dialog"
    assert not any(label in simple_commands.MENU_GAPS
                   for label, arg in simple_commands.MENU_ROWS.items()
                   if arg.startswith("showdir"))


@pytest.mark.parametrize("arm,outcome", [("imagej", "launches"), ("home", "launches"),
                                         ("temp", "launches"), ("luts", "no folder"),
                                         ("macros", "no name"), ("plugins", "no name"),
                                         ("image", "no image")])
def test_the_seven_built_directory_arms_have_four_different_outcomes(arm, outcome):
    """The other half of the split, and measuring it found something a reading would not.

    **A built `IJ.getDirectory` arm is not the same as a folder that exists**, and these
    seven give *four* answers in PyFiji's own tree:

    * `imagej` names `F:/PyFiji/`, which exists, so the row reaches the door. `home` and
      `temp` name folders that exist on any machine and reach it too —
      [#500](https://github.com/aseeber/PyFiji/issues/500)'s three arms turned the
      *one of seven* this test used to assert into three of seven, and the two new ones
      are the only rows in the submenu whose success does not depend on the launch.
    * `luts` names `<imagej>/luts/`, which does not exist, so it stops at `:233-236`.
    * `macros` and `plugins` return **`None`** — `Menus.getPlugInsPath()` found no tree — so
      they stop at `:229-231`, a *different* `IJ.error("Folder not found: ")` line four lines
      up. Two spellings of one message that a reader merges and a caller cannot.
    * `image` returns `None` too, with no image in front, and lands on a **third** message:
      `:224-228`'s `IJ.noImage()`. That arm could not be transcribed until the `image` arm
      existed, because `get_directory('image')` used to raise rather than answer null.

    All seven **run** either way, which is what `BUILT_LABELS` says and what changed with
    #158: an error ij1 would also produce in the same state is a faithful outcome, and the
    rows that reach the door hand it the folder rather than raising.
    """
    commands = simple_commands.SimpleCommands()
    if outcome == "launches":
        before = len(outside.HANDOFFS)
        commands.run("showdir" + arm)                   # :256-257 — no raise, a handoff
        assert IJ.logs[-1:] != [f"<<error>> Folder not found: {arm}"]
        handoff, = outside.HANDOFFS[before:]
        assert handoff.door == "desktop"
        assert handoff.waits is False
        assert handoff.cite == "SimpleCommands.java:256-257"
        assert pathlib.Path(handoff.argv[0]) == pathlib.Path(get_directory(arm))
        return
    before = len(IJ.logs)
    commands.run("showdir" + arm)                       # :231, :236 or :226 — no raise
    if outcome == "no image":
        #: `IJ.noImage()`'s own text, `IJ.java:1819-1821`, and **not** a folder message:
        #: with no image at all ij1 says the image thing, not the directory thing.
        assert "Folder not found" not in IJ.logs[before:][-1]
    else:
        assert IJ.logs[before:] == [f"<<error>> Folder not found: {arm}"]
    assert outside.HANDOFFS == [], "a row that stopped early asked the machine for nothing"


def test_the_image_arm_tells_an_unsaved_image_from_no_image_at_all():
    """`:224-228`'s two messages, which are the pair `DIRECTORY_ARM_GAPS['image']` named as
    unreachable for 342 tickets: *"File > Show Folder > Image cannot tell an unsaved image
    from a missing folder"*. It can now, and the two arms are three lines apart in ij1.

    The second arm needs an image whose `FileInfo` has no directory — which is every image
    PyFiji constructs from an array, so the specimen is the default rather than a fixture.
    """
    commands = simple_commands.SimpleCommands()
    before = len(IJ.logs)
    commands.run("showdirImage")                        # :225-226, no current image
    with_no_image = IJ.logs[before:]

    imp = image_plus.ImagePlus.from_array("s.tif", np.zeros((4, 4), np.uint8))
    WindowManager.set_current_image(imp)
    before = len(IJ.logs)
    commands.run("showdirImage")                        # :227-228 or :233-236
    with_an_image = IJ.logs[before:]
    WindowManager.set_current_image(None)

    assert with_no_image != with_an_image, (
        "the two arms ij1 writes three lines apart, answering the same")
    assert outside.HANDOFFS == [], "neither arm reaches the door"


def test_measure_stack_takes_the_locked_arm_and_never_reaches_the_macro(staged):
    """`:268-272`, and **the locked arm is the half no committed cell can reach.**

    [#596](https://github.com/aseeber/PyFiji/issues/596) built the else-arm, so
    `Measure Stack...` runs and `tests/test_macro_language.py` grades it against
    `command-effects.tsv:190` on both specimens. What is left for this file is the fork
    itself: a locked image must *not* run the macro, and the only way to say so is to lock
    one and watch the table stay empty.

    `IJ.beep` and the status line are the whole of ij1's locked arm — a row whose only
    working path was that notice is why this label sat in `MENU_GAPS` for ten tickets, and
    now it is the branch rather than the row.

    The lock is taken on **another thread** because `ImagePlus.lock` is re-entrant per
    thread: a lock taken here would not be a lock as far as `:268` is concerned.
    """
    from pyfiji.ij1 import analyzer

    imp = IJ.get_image()
    held = threading.Thread(target=imp.lock_silently)
    held.start()
    held.join()
    before = IJ.beeps
    analyzer.set_results_table(None)
    try:
        simple_commands.SimpleCommands().run("measure")             # :269-270, no raise
        assert IJ.beeps == before + 1
        assert IJ.statuses[-1].startswith("Image is locked")
        assert analyzer.get_results_table().size() == 0, (
            "the macro never ran, which is the half of the fork this test owns")
    finally:
        imp.unlock()
        analyzer.set_results_table(None)


# ---------------------------------------------------------------------------
# Magic Montage Tools — #615
# ---------------------------------------------------------------------------

#: The seven tools `macros/MagicMontageTools.txt` declares, in **source order**, which is
#: the order `install`'s walk collects them and therefore the order
#: `addMacroTool(name, this, i)` puts them in the slots. Written out rather than derived
#: from the file, because the file is the subject: a derivation here would agree with a
#: file that had been edited, and the point of the list is that it has not been.
#:
#: The names are the **stripped** ones, which is `addTool:1773-1776` taking the icon off
#: after the `" - "` — so these are what `Toolbar.names[]` holds and what
#: `Toolbar.showMessage` would put in the status bar, not what the macro declares.
MONTAGE_TOOLS = ("Auto Montage Action Tool", "Select Panels Tool",
                 "Montage Shuffler Tool", "Annotation Tool", "Montage Sync Tool",
                 "Magic Montage Menu Tool", "Magic Montage Help Action Tool")


def _census_row():
    """`Magic Montage Tools`' row of `docs/wayfinder/menu-census.mr.a.tsv`.

    [#175](https://github.com/aseeber/PyFiji/issues/175) drove this row through a real Fiji
    from a pristine control and recorded **five** surfaces moving where
    `command-effects.tsv:200` records none — which is the whole reason that cell is `-`:
    none of the five is among the 41 keys `command_effects.js` watches.

    **There are two rows and the second is the shift arm.** #175 drove this label twice:
    `pos=first` is the ordinary click, and `pos=arm` is
    *"shift DOWN: Toolbar.showCode, SimpleCommands.java:206-207"*, whose `tools` cell reads
    `n7` on **both** sides. So the measurement says what `install_magic_montage_tools`'
    docstring claims from the source — the shift arm opens the file in an editor and
    installs nothing — and this port's inability to enter that arm costs the slots nothing.
    """
    import menu_census as mc

    rows = {r["pos"]: r for r in mc.read("menu-census.mr.a.tsv")
            if r["label"] == "Magic Montage Tools"}
    assert sorted(rows) == ["arm", "first"]
    before, after = rows["arm"]["tools"].split(">", 1)
    assert before == after, "the shift arm installs no tool, measured"
    assert "Toolbar.showCode" in rows["arm"]["how"]
    return rows["first"]


def test_the_seven_slots_reproduce_the_driven_census_name_for_name(app):
    """**The oracle this row actually has, and it is not its `command-effects` cell.**

    `docs/wayfinder/menu-census.mr.a.tsv`'s `tools` column is ij1's own `names[]` array
    read out of a running Fiji either side of this click, by #175. The `after` half is

        n8/x0/of23/15:Auto Montage Action Tool|16:Select Panels Tool|…|22:"More Tools" …

    and every term of it is derived here rather than pinned: the eight filled slots, the
    `nExtraTools` of 0, the `getNumTools()` of 23, and the seven stripped names in the order
    `install`'s walk collects them.

    **Three of those terms are findings rather than bookkeeping.** `x0` says the strip never
    grew, which is why `addTool`'s `:1755-1764` arm is refused rather than half-written.
    `n8` counts the More-Tools slot at **22**, which survives because `resetTools`' loop
    bound is `getNumTools()-1` *exclusive* — so a macro set clears seven slots and leaves
    the eighth, and `Toolbar.java:143-144` is why there is anything in it to leave. And the
    `before` half is Fiji's six seeded tools, which `toolbar.seed_slots` stands in for.
    """
    from pyfiji.ui.toolbar import Toolbar as QtToolbar

    class _Sink:
        def set_status(self, _):
            pass

    before_cell, after_cell = _census_row()["tools"].split(">", 1)
    QtToolbar(_Sink())                       # seeds the slots as installStartupTools would
    assert _slot_census() == before_cell, "the seeded strip is Fiji's measured one"

    simple_commands.SimpleCommands().run("magic")

    assert _slot_census() == after_cell
    toolbar.reset_slots()


def _slot_census():
    """`menu_census.js`'s `tools` cell, derived from this port's own slot arrays.

    `n<filled>/x<nExtraTools>/of<getNumTools()>/` then `id:name` for every occupied slot
    from `CUSTOM1` up, `|`-joined — the instrument's own format, so the comparison is
    against the measured string rather than against a parse of it.
    """
    filled = [(t, toolbar.names[t]) for t in range(toolbar.CUSTOM1, toolbar.MAX_TOOLS)
              if toolbar.names[t] is not None]
    body = "|".join(f"{t}:{name}" for t, name in filled)
    return (f"n{len(filled)}/x{toolbar.n_extra_tools}/"
            f"of{toolbar.get_num_tools()}/{body}")


def test_the_nine_rows_and_their_five_shortcuts_are_the_driven_census_label_for_label():
    """The same reference's `macros` and `shortcuts` columns.

    `macros` is an **absolute** agreement and not a delta, which is what makes it worth
    asserting over a count: `resetMenu` truncates the submenu to `MACROS_MENU_COMMANDS = 7`
    before the first row goes in, so the sixteen labels after the click do not depend on
    what was there before — Fiji's `before` half has twelve including a `Save As JPEG... [j]`
    that this port's fixture never had, and both ends arrive at the same sixteen.

    `shortcuts` moves `57/1` -> `62/0` there and `54` -> `59` here; the absolute counts are
    the two installs' and the **five** are this file's, F1 to F5, keyed by `KeyEvent` code
    with `MacroInstaller.commandPrefix` on the label.
    """
    row = _census_row()
    _before, after = row["macros"].split(">", 1)
    count, _, labels = after.partition(":")
    toolbar.reset_slots()
    menus.menu_bar()
    before_shortcuts = dict(menus.shortcuts())

    simple_commands.SimpleCommands().run("magic")

    got = [i.label for i in menus.macros_menu().items]
    assert len(got) == int(count) == 16
    assert got == labels.split("|")
    new = {k: v for k, v in menus.shortcuts().items() if k not in before_shortcuts}
    assert sorted(new.values()) == [
        "^Add Panel to Manager [F1]", "^Crop Montage [F3]",
        "^Fill Panel with Clipboard content [F5]",
        "^Fit Clipboard content into panel [F4]",
        "^Selected panels to stack [F2]"]
    assert not set(before_shortcuts) - set(menus.shortcuts()), "none is displaced"
    toolbar.reset_slots()


def test_the_menu_tools_popup_is_the_driven_census_and_the_other_three_are_the_debt():
    """`menutool`, the fifth surface, and the one this port reproduces by half.

    The reference reads `15:20|16:19|17:52` -> `15:0|16:0|17:0|20:25`: Fiji's three startup
    Menu tools have popups of 20, 19 and 52 rows, this click **empties all three in place**
    (`resetTools:1856-1857`'s `menus[i].removeAll()`), and a 25-row one appears at tool 20.

    **The 25 at tool 20 is derived here and the three zeroes cannot be.** `seed_slots` has
    no `newMenu` declaration for a seeded tool — the three files that carry them are in
    `ij.jar` and not in this package — so there is no popup to empty and the `has_menu` the
    painter uses is `fiji_toolset`'s measurement rather than a derivation. That is the one
    gap in this row's reproduction and it is named on `toolbar.seed_slots` with its price.
    """
    _before, after = _census_row()["menutool"].split(">", 1)
    assert after.endswith("20:25")
    toolbar.reset_slots()
    menus.menu_bar()

    simple_commands.SimpleCommands().run("magic")

    populated = {t: toolbar.tool_menus[t].item_count
                 for t in range(toolbar.CUSTOM1, toolbar.MAX_TOOLS)
                 if toolbar.tool_menus[t] is not None}
    assert populated == {20: 25}
    assert toolbar.names[20] == "Magic Montage Menu Tool"
    toolbar.reset_slots()


def test_the_strip_never_grows_and_the_selected_tool_never_moves():
    """The reference's `tool` and `frame` columns: `0:rectangle` -> `0:rectangle` and
    `625x116` -> `625x116`.

    Both follow from `x0` in the `tools` cell — `nExtraTools` stays 0, so `addTool`'s
    `:1755-1764` arm (which is the only thing that calls `IJ.getInstance().pack()`) is never
    entered and the main window does not re-lay out. Asserted separately from the slot
    census because they are the two terms a reader would otherwise have to infer.
    """
    assert _census_row()["tool"] == "0:rectangle>0:rectangle"
    assert _census_row()["frame"].split(">")[0] == _census_row()["frame"].split(">")[1]
    toolbar.reset_slots()

    simple_commands.SimpleCommands().run("magic")

    assert toolbar.get_tool_id() == toolbar.RECTANGLE == 0
    assert toolbar.n_extra_tools == 0
    assert toolbar.get_num_tools() == 23
    toolbar.reset_slots()


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_magic_montage_fills_all_seven_slots_and_moves_nothing_the_cell_watches(staged):
    """**The row, both specimens — `command-effects.tsv:200`, `-` and `-`.**

    [#615](https://github.com/aseeber/PyFiji/issues/615). The committed cell is empty, so
    it is asserted the way `test_copys_cell_is_empty_and_the_instrument_was_watching` in
    `tests/test_clipboard.py` asserts an empty one: over **every** key
    `command_survey.PRODUCED` can answer, before and after, so the claim is *nothing moved
    while 29 keys were watched* rather than *nothing moved*.

    And that is the whole of what the cell can say, which is this row's own weakness and
    not a gap in the instrument: `SimpleCommands.java:211`'s `catch (Exception e) {}` is
    empty, so a cell of `-` is what a *failed* install leaves too. The slots are the only
    witness that anything happened, which is why they are asserted here and not in a
    separate test.

    Seven tools and exactly seven custom slots, `CUSTOM1`..`CUSTOM7`, which is why
    `addTool`'s strip-growth arm (`:1754-1762`) is unreachable from this row: the loop
    fills `names[15]`..`names[21]` and never asks for an eighth.
    """
    which, _ = staged
    assert ROWS["Magic Montage Tools"][f"after_{which}"] == "-"
    assert ROWS["Magic Montage Tools"][f"obs_{which}"] == "-"
    before = whole_state()

    executer.run("Magic Montage Tools")

    assert whole_state() == before, "the cell is empty and the instrument was watching"
    installed = [toolbar.names[t]
                 for t in range(toolbar.CUSTOM1, toolbar.get_num_tools() - 1)]
    assert installed == list(MONTAGE_TOOLS)
    assert all(toolbar.icons[t] is not None
               for t in range(toolbar.CUSTOM1, toolbar.get_num_tools() - 1))
    # Every slot gets a `MacroToolRunner` holding the installer the set came from
    # (`Toolbar.java:1848`), which is what a click on the slot would run the macro through.
    assert all(isinstance(toolbar.tool_runners[t], macro_tool_runner.MacroToolRunner)
               for t in range(toolbar.CUSTOM1, toolbar.get_num_tools() - 1))
    # `:180` — the strip was on `RECTANGLE` before the install, so `getToolId()>=CUSTOM1`
    # is false and the selection is not reset. The seven tools arrive unselected.
    assert toolbar.get_tool_id() == toolbar.RECTANGLE


#: The keys of `command-effects.tsv:174` that are **not** a function of how many LUTs the
#: `Image ▸ Lookup Tables` menu holds, and so come back out of this port exactly. Written
#: out rather than derived because the split is the finding and a derived one would have
#: had to be derived from the answer. Nineteen of twenty-four.
LUTS_CELL_INDEPENDENT = (
    "clip", "front", "img.bd", "img.chg", "img.dims", "img.dmax", "img.dmin", "img.fi",
    "img.lut", "img.mag", "img.n", "img.ovl", "img.roi", "img.thr", "img.title", "img.w",
    "nimg", "nwin", "titles", "undo",
)

#: The five that are, and what each one is downstream of. `img.h` is the arithmetic;
#: `img.win` is `img.h` through the window's own layout; the three digests are of content
#: whose amount is the LUT count.
LUTS_CELL_DEPENDENT = ("img.h", "img.win", "img.px", "img.labels", "img.prop")


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_display_luts_reproduces_every_term_of_its_cell_that_is_not_the_lut_count(staged):
    """**The row, both specimens — `command-effects.tsv:174`, nineteen keys of
    twenty-four.** [#612](https://github.com/aseeber/PyFiji/issues/612).

    `macros/ShowAllLuts.txt` draws one panel per name `getList("LUTs")` returns, and that
    built-in is `IJ.getLuts` walking the **live** `Image ▸ Lookup Tables` menu
    (`IJ.java:2459-2475`). ij1's own `IJ_Props.txt` puts twelve `ij.plugin.LutLoader` rows
    there; `Menus.addLuts` (`Menus.java:492-515`) adds one per `.lut` file in the install's
    `luts/` directory, and ADR 0001's install has **36**. So the reference drew 48 panels
    and this port's own menu bar draws 12, and the cell splits in two.

    **The split is clean and that is worth more than a whole-cell match would have been.**
    `:33-34` is `columns=4 rows=`ceil(n/4)` ... border=0`, so the montage's **width** is
    `4*258` whatever `n` is and its **height** is `ceil(n/4)*50`. Everything that does not
    follow from the height is identical: the title, the bit depth, the display range, the
    direct colour model, the window and image counts, the undo slot, the selection, the
    overlay, the threshold — and **the clipboard**, which is the one that could have gone
    either way. `:17`'s `run("Copy")` copies the *ramp* window after `run(list[i])` has
    applied a LUT to it, and a LUT is a colour model rather than pixels, so
    `clip=256x32:8:dc404a61` is the same 256x32 ramp for every LUT and for every count of
    them.

    **The five that differ are asserted as differing**, and `img.h` is asserted as the
    arithmetic rather than as a number: `ceil(48/4)*50` is the cell's 600 and `ceil(12/4)*50`
    is this port's 150, from one expression. So the test says *why* they differ and would
    fail if the menu grew and the montage did not.

    What is **not** here: `prefs`, which the cell records as
    `(~.resizer.zero=true>false)` — `Canvas Size...`' own preference write, and
    `command_survey.PRODUCED` has no preference key for a row to be graded on.
    """
    import math

    which, _ = staged
    row = ROWS["Display LUTs"]
    assert (row["klass"], row["arg"]) == ("ij.plugin.SimpleCommands", "display")
    driven = {k.strip(): v for k, v in
              (p.split("=", 1) for p in row[f"after_{which}"].split("; ") if "=" in p)}
    luts = IJ.get_luts()

    executer.run("Display LUTs")

    seen = cs.observable(sorted(cs.PRODUCED))
    got = {k.strip(): v for k, v in
           (p.split("=", 1) for p in seen.split("; ") if "=" in p)}
    for key in LUTS_CELL_INDEPENDENT:
        assert got[key] == driven[key], (which, key)
    # And the five that are the LUT count, named as differing so the split cannot rot into
    # a quiet subset: a key that stopped differing would be a key this test had been
    # excusing for nothing.
    for key in LUTS_CELL_DEPENDENT:
        assert got[key] != driven[key], (which, key, "no longer the LUT count")
    # Every key of the cell is in exactly one of the two lists, bar `prefs` — see the
    # docstring. So neither list can quietly shed a key.
    assert (set(LUTS_CELL_INDEPENDENT) | set(LUTS_CELL_DEPENDENT) | {"prefs"}
            == set(driven))
    assert "prefs" not in got, "no key of command_survey.PRODUCED is a preference"
    # `:30-34`'s own arithmetic, over both counts.
    assert got["img.h"] == str(math.ceil(len(luts) / 4) * 50)
    assert driven["img.h"] == str(math.ceil(48 / 4) * 50)
    assert len(luts) == 12, "ij1's IJ_Props.txt alone, with no install's luts/ directory"
    # The width is `4*258` and does not move, which is what makes the height the whole of
    # the difference.
    assert got["img.w"] == driven["img.w"] == "1032"


def test_the_seven_tools_take_the_whole_custom_range_and_the_menu_tool_alone_gets_a_popup():
    """`Toolbar.installMenu` (`:1792-1822`) against `MacroInstaller.installPopupMenu`
    (`:306-323`) — one `getMenus()` table, two readers, two different keys.

    `MagicMontageTools.txt` declares its command list once and names it twice
    (`:24-25`), so the **same** twenty-five rows become the image popup *and* the
    `Magic Montage Menu Tool`'s drop-down. The two are keyed differently —
    `installPopupMenu` by the macro's own name `Popup Menu`, `installMenu` by
    `names[tool]`, the stripped tool name — and that is why one file can serve both and why
    a file naming only one of them leaves the other alone.

    **The triangle follows from the popup and is not a property of the name.**
    `Toolbar.java:576-578` draws it when `menus[tool]` has items, so exactly one of the
    seven slots carries it — asserted through `macro_tool_icons`, which is what the painter
    reads.
    """
    toolbar.reset_slots()
    menus.install_popup_menu()
    text = macro_installer.MacroInstaller().open_from_ij_jar(
        "/macros/MagicMontageTools.txt")
    assert text is not None, "the resource is in this package, not in a jar"
    declared = macro_installer.menu_declarations(text)
    assert sorted(declared) == ["Magic Montage Menu Tool", "Popup Menu"]
    assert declared["Magic Montage Menu Tool"] == declared["Popup Menu"]
    assert len(declared["Popup Menu"]) == 25

    simple_commands.SimpleCommands().run("magic")                   # :51-52

    menu_tool = toolbar.CUSTOM1 + MONTAGE_TOOLS.index("Magic Montage Menu Tool")
    assert toolbar.tool_menus[menu_tool].item_count == 25
    assert [t for t in range(toolbar.CUSTOM1, toolbar.get_num_tools() - 1)
            if toolbar.tool_menus[t] is not None] == [menu_tool]
    triangles = {slot for slot, (_icon, has_menu)
                 in toolbar.macro_tool_icons().items() if has_menu}
    assert triangles == {toolbar.tool_index(menu_tool)}
    # The image popup is the other reader of the same table, and it replaced ij1's eleven
    # props-built rows — `installPopupMenu:313`'s `removeAll()`, which is #65's finding
    # about `IJ_Props.txt`'s `popup` family being dead data on any install with a
    # `Popup Menu` declaration. This is the first file in this tree that declares one
    # through a *variable*, which is what #615 widened `menu_declarations` for.
    assert menus.popup_menu().item_count == 25
    toolbar.reset_slots()


def test_the_tool_options_macro_gets_a_slot_free_row_free_and_count_free_passage():
    """`install`'s three different exclusions for one macro, `MacroInstaller.java:103`,
    `:102` and `:155`.

    `macro "Annotation Tool Options"` is in `MagicMontageTools.txt` and is **none** of the
    three things a macro can be: not a tool (`isTool` wants a hyphen *and* `Tool`, and this
    name has no hyphen), not counted in `nMacros` (`:103`'s
    `!name.contains("Tool Options")`), and not a `Plugins ▸ Macros` row (`:155`'s
    `!(name.contains("Tool Options") && isPluginsMacrosMenu)`).

    **The third of those was missing from this port until
    [#615](https://github.com/aseeber/PyFiji/issues/615)** and no file installed here had
    ever declared such a macro, so the arm had never run. It is the reason the submenu
    gains nine rows from eighteen declarations rather than ten.
    """
    toolbar.reset_slots()
    menus.menu_bar()            # `Menus.getMacrosMenu()` is null until the tree is built
    rows_before = menus.macros_menu().item_count
    names_before = len(menus.macro_names())

    simple_commands.SimpleCommands().run("magic")

    added = [i.label for i in menus.macros_menu().items][rows_before:]
    assert len(menus.macro_names()) - names_before == 18, "every declaration is named"
    assert len(added) == 9
    assert "Annotation Tool Options" not in added
    assert "Popup Menu" not in added, "counted in nMacros and never a row (:125-126)"
    assert not any(macro_installer.is_tool(label) for label in added)
    assert added[0] == "Extract Selected Panels"
    assert added[-1] == "Change Montage Layout"
    toolbar.reset_slots()


def test_a_second_click_replaces_the_seven_rather_than_appending_to_them():
    """`addMacroTool`'s `if (id==0) resetTools()` (`Toolbar.java:1827-1828`) and
    `resetMenu` (`:212-222`), which are the two halves of installing *over* a set.

    Clicking this row twice is the only way to drive either, and it is a thing a user does:
    ij1 leaves seven slots and nine rows both times rather than fourteen and eighteen.
    `macro_names` is the one list that grows, because it is `Menus`' static and ij1 never
    trims it — which is why `getMacroCount()` and `nMacros` are different numbers.
    """
    toolbar.reset_slots()
    menus.menu_bar()
    simple_commands.SimpleCommands().run("magic")
    rows_once = menus.macros_menu().item_count
    names_once = len(menus.macro_names())

    simple_commands.SimpleCommands().run("magic")

    assert [toolbar.names[t]
            for t in range(toolbar.CUSTOM1, toolbar.get_num_tools() - 1)] \
        == list(MONTAGE_TOOLS)
    assert menus.macros_menu().item_count == rows_once
    assert len(menus.macro_names()) == names_once + 18, (
        "Menus' own list grows where the menu and the slots do not")
    toolbar.reset_slots()


def test_a_tool_a_click_installs_still_cannot_run_and_says_so_by_name():
    """The arm this row leaves behind, which is a click on a **slot** and not on a row.

    `MacroToolRunner` delegates both of its live methods to the installer and the installer
    needs `ij.macro.MacroRunner` — a `Thread` over a tokenised `Program` started at the
    macro's own address, and PyFiji has neither the thread nor the address: `macro_names`
    scans text where ij1 walks a token array, so there is no `macroStarts`.

    Not a `MENU_GAPS` entry, because no click of this row reaches it — which is #599's
    shape and the fourth row of this class to have a refusal inside a row that runs.
    """
    from pyfiji.ij1.interpreter import MacroError

    toolbar.reset_slots()
    simple_commands.SimpleCommands().run("magic")
    runner = toolbar.tool_runners[toolbar.CUSTOM1]
    # `MacroRunner` is now transcribed: running a macro tool with no image open executes
    # the macro until it aborts (`MacroError`) or reports `IJ.error`, rather than raising `NotTranscribed`.
    with pytest.raises(MacroError):
        runner.run_macro_tool("Auto Montage Action Tool")
    IJ.get_error_message()
    IJ.logs.clear()
    # Wave 3 (`w3-2b`) wired `Functions.do_run` to unwind `macro.aborted()` (`IJ.java:329`),
    # so `run("Copy")` with no image open now aborts with `MacroError` after logging the error.
    with pytest.raises(MacroError):
        runner.run_menu_tool("Magic Montage Menu Tool", "Copy")
    assert any("There are no images open" in msg for msg in IJ.logs)
    # The two accessors that are not refusals answer for the installer they were handed.
    assert runner.get_macro_count() == len(menus.macro_names())
    assert sorted(runner.get_macro_program()) == ["Magic Montage Menu Tool", "Popup Menu"]
    toolbar.reset_slots()


def test_two_arms_are_reachable_from_a_macro_and_from_no_menu_row(capsys):
    """`install` and `missing` — transcribed because dropping them would make `run`'s chain
    disagree with ij1's for an argument a script can still pass.

    `install` is `Help ▸ Installation...` in stock ImageJ and Fiji's `IJ_Props.txt` does not
    carry it; `missing` is a macOS notice `ImageJ.java` raises by hand. Neither is one of the
    24 rows, and both answer.

    **`install` used to refuse and the refusal was false**, which is
    [#289](https://github.com/aseeber/PyFiji/issues/289)'s finding: the sentence named
    `ij.plugin.BrowserLauncher` and `browser_launcher.py:153` transcribes that class in full.
    So this test asserted the falsehood — `match="BrowserLauncher"` — and passed, because a
    refusal test asks what a sentence *says* and never whether it is true.

    **`missing` then did the same thing on the other arm**, and
    [#509](https://github.com/aseeber/PyFiji/issues/509) is where it was caught. This test
    read `match="modal message box"` and passed for the same reason: the sentence did say
    that. It was false for a subtler cause than `install`'s — the class it named is absent
    and still is — but `IJ.showMessage` is not that class, and its `ij==null` arm is a
    console print. So the second of these two arms is now graded on **what it writes**
    rather than on what it says it cannot, which is the only form of this assertion a false
    refusal cannot pass.
    """
    simple_commands.SimpleCommands().run("missing")                 # :195-199
    assert capsys.readouterr().out == (
        simple_commands.PATH_RANDOMIZATION_MESSAGE + "\n")
    assert simple_commands.PATH_RANDOMIZATION_MESSAGE.endswith("#randomization")
    assert "\n \n" in simple_commands.PATH_RANDOMIZATION_MESSAGE
    # The arm that runs leaves ij1's own URL at the door, so it is asserted on the handoff
    # rather than on an absence. `BrowserLauncher`'s Windows arm is `rundll32` (`:91-95`).
    before = len(outside.HANDOFFS)
    simple_commands.SimpleCommands().run("install")                 # :120-127
    assert len(outside.HANDOFFS) == before + 1
    handoff = outside.HANDOFFS[-1]
    assert handoff.argv[-1] == "http://imagej.net/ij/docs/install/windows.html"
    assert handoff.cite.startswith("BrowserLauncher.java")
    assert simple_commands.ABOUT_PLUGINS_MESSAGE.endswith("/plugins/jar-demo.html")
    # `"\n \n"` is ij1's paragraph spacing in an AWT message box (`:133`), kept verbatim.
    assert "\n \n" in simple_commands.ABOUT_PLUGINS_MESSAGE


def test_the_installation_chain_is_ij1s_three_arms_and_not_this_machines_one():
    """`:121-126`, and the comment that used to sit on it was false in both directions.

    It said *"`isMacintosh` and `isLinux` are not transcribed — `ij.py` has `is_windows`
    alone"*. `ij.py` has all three (`:737`, `:755`, `:776`), and `is_linux`'s own docstring
    names `SimpleCommands.showDirectory` as its reader — an arm two hundred lines below the
    comment denying the predicate existed, **in this same file**, which is
    `docs/wayfinder/the-claim-and-the-row.md` §5's *disagreed with the same file* shape.

    Driven through the predicates rather than read off the source, so the three arms are
    asserted as *behaviour*: each platform gets ij1's own page and a fourth gets the
    directory listing `:119-127`'s missing `else` leaves.
    """
    #: What `:120-126` hands to `:127`. Recorded at the seam rather than read off
    #: `outside.HANDOFFS`, because the macOS arm never reaches a handoff — `open_url` refuses
    #: at `BrowserLauncher.java:89-90` — and the URL that arm builds is the one the deleted
    #: comment claimed could not be built.
    handed = []

    pages = {"is_macintosh": "osx.html", "is_windows": "windows.html",
             "is_linux": "linux.html", None: ""}
    for live, page in pages.items():
        with pytest.MonkeyPatch.context() as mp:
            # **On the singleton and not on its class**, which is `test_browser_launcher.py:52`'s
            # idiom and is load-bearing rather than stylistic. `monkeypatch.setattr(IJ, ...)`
            # reads the old value with `getattr`, finds the *bound method* on the class, and
            # restores **that** onto the instance -- so a file which patches `IJ` this way
            # leaves `IJ.__dict__` holding the predicate for the rest of the session, and an
            # instance attribute shadows any later `setattr(type(IJ), ...)`. The first draft
            # here patched the class, passed alone, and failed in the suite behind
            # `test_browser_launcher.py`. Patching the instance works either way.
            for name in pages:
                if name is not None:
                    mp.setattr(IJ, name, lambda n=name, live=live: n == live)
            mp.setattr(browser_launcher.BrowserLauncher, "run",
                       lambda self, the_url: handed.append(the_url))
            simple_commands.SimpleCommands().run("install")
        assert handed[-1] == "http://imagej.net/ij/docs/install/" + page
    # The fourth key is `None`: `:119-127` has no `else`, so a platform that is none of the
    # three gets the directory itself and the browser renders a listing. Transcribed rather
    # than defended against, and it is the last row of the loop above.
    assert handed[-1].endswith("/docs/install/")
    assert len(handed) == 4


def test_the_macintosh_arm_refuses_with_the_sentence_the_owning_class_wrote():
    """The one platform on which `install` still refuses, and the sentence is not this
    module's.

    `BrowserLauncher.openURL`'s macOS arm is `IJ.runMacro("exec('open', getArgument())")`
    (`BrowserLauncher.java:89-90`) — the interpreter — and `BrowserLauncher.run` catches
    `OSError` only, so `NotTranscribed` propagates through it.

    That is `MECHANISM_GAPS`' #95 narrowing arriving **by deletion**: the refusal a Mac user
    reads now belongs to the class whose arm cannot run instead of to the class that called
    it, and `simple_commands` names no mechanism for `install` at all.
    """
    assert "install" not in simple_commands.NOT_TRANSCRIBED
    with pytest.MonkeyPatch.context() as mp:
        # On the singleton, for the reason the test above gives at length.
        mp.setattr(IJ, "is_macintosh", lambda: True)
        mp.setattr(IJ, "is_mac_osx", lambda: True)
        with pytest.raises(NotTranscribed, match=re.escape(browser_launcher.MAC_ARM_GAP)):
            simple_commands.SimpleCommands().run("install")


def test_the_documentation_stem_has_one_spelling_and_it_is_ijs():
    """`IJ.URL2`, and this module used to keep a second copy of it that was wrong three ways.

        IJ_URL2 = "https://imagej.net/ij"    # `IJ.URL2`, `IJ.java:29`

    `IJ.java:48` is the constant and holds `http://imagej.net/ij`; `IJ.java:29` is a blank
    line; and the copy's stated reason — *"`ij.py` has no other use for it yet"* — was false
    when written. `gel_analyzer.py` had found two of the three and deferred the pair to
    *"whichever ticket sweeps it"*, which was
    [#289](https://github.com/aseeber/PyFiji/issues/289).

    **Not cosmetic**: `ABOUT_PLUGINS_MESSAGE` is declared as the whole of
    `About This Submenu...`, one of #289's sixteen rows, so the row's text was wrong by a
    scheme. Asserted against ij1's own line rather than against a literal here, so a copy
    cannot come back and agree with the test.
    """
    line = JAVA_IJ.splitlines()[47]                                  # IJ.java:48, 0-based
    assert "URL2" in line and "http://imagej.net/ij" in line
    assert JAVA_IJ.splitlines()[28].strip() == "", "IJ.java:29 is the citation that was wrong"
    assert simple_commands.URL2 == "http://imagej.net/ij"
    assert not hasattr(simple_commands, "IJ_URL2"), "one spelling of the stem, and it is ij.py's"
    assert simple_commands.ABOUT_PLUGINS_MESSAGE.startswith("Plugins packaged")
    assert "https://" not in simple_commands.ABOUT_PLUGINS_MESSAGE


def test_no_sentence_this_module_raises_names_something_pyfiji_transcribes():
    """**The oracle #289 was missing, over every sentence this module can raise.**

    `claim_audit.owed_by_a_prose_ruling()` asks exactly this question and asks it of the two
    **row-keyed** tables (`claim_audit.py:691`), which is where `install`'s false refusal hid:
    an arm no menu row can reach is in neither, so nothing in the tree read its sentence.
    Every other oracle is keyed the same way — `command_survey.live_refusals()` reads
    `MECHANISM_GAPS`, and `claim_audit.audit` exempts any claim about a row a live gap table
    carries (`:965-966`).

    So the corpus here is this module's tables *whole*, `install` and `missing` included, and
    the reading is `claim_audit.names_pyfiji_transcribes` — the same three parts
    (`PROSE_IDENT`, `_split_target`, `transcribes`) whose agreement is the measurement, lifted
    out by #289 so a per-module test can take it without reimplementing them.

    This is the derived form of the hand-written `assert not ca.transcribes(...)`
    [#306](https://github.com/aseeber/PyFiji/issues/306) added for `Menus.uninstallPlugin` and
    [#327](https://github.com/aseeber/PyFiji/issues/327)'s for `add_checkbox_group` — the only
    two of that shape in the tree. Derived rather than hand-written because the population is
    the table, and a hand-written pair cannot notice a *fifteenth* sentence being added.

    **Two names became three with [#321](https://github.com/aseeber/PyFiji/issues/321)**, and
    the arrival is what this oracle is for: that ticket transcribed `ij.plugin.ControlPanel`,
    so `opencp`'s sentence — which had read *"ij.plugin.ControlPanel's tree window"* — became
    ADR 0018's lie on a commit that touched no line of this module. The **dotted** name is
    gone; the bare `ControlPanel` that replaced it is the row's subject and is exempt below
    for `ImageMath`'s reason.

    Every name credited here is exempt with a reason, which is the shape the census in
    `tests/test_claim_audit.py` uses: an exemption without a line is how a defect gets waved
    through.
    """
    # The names this set has held, each with the reason it left. **It is now empty**, and
    # [#612](https://github.com/aseeber/PyFiji/issues/612) is what emptied it: the last
    # entry was `IJ.runMacroFile`, exempted on `display`'s sentence alone, and that row
    # ran. So the `==` below now asserts that **no** sentence this module raises names
    # anything PyFiji transcribes -- the strongest form of the claim, and the one the
    # exemptions were always a concession against.
        # **`IJ.getDirectory` was the first entry here and is gone**, which is the
        # cleanest thing [#500](https://github.com/aseeber/PyFiji/issues/500) does to this
        # file. The exemption read: *"the class/arm gap #153 ruled on: PyFiji has
        # `ij.get_directory` and three of its ten arms are what these rows are short of ...
        # excluding it would need a rule that reads granularity out of English."* With all
        # ten arms built there is no sentence left to exempt — no refusal in this module
        # names the method at all — and the clause below about exemptions being pinned in
        # both directions is what would have caught it had it been left behind.
        #
        # Worth one line because it is the **only** way an entry has ever left this set:
        # not by the sentence being reworded, but by the gap it described being paid.
        # Named as the thing PyFiji **has** in order to say what is still missing over it.
        # #327 built `analyzer.get_results_table`, so all four sentences said *a displayed*
        # ResultsTable, and `command_survey.MECHANISM_NAMES` tightened its pattern to
        # `displayed ResultsTable|system ResultsTable` for the same reason.
        #
        # **`ResultsTable` was in this set and is not any more**, dropped by
        # [#516](https://github.com/aseeber/PyFiji/issues/516) with the four sentences that
        # named it. So it is the **second** way an entry has left this set and it is the same
        # way as the first: the gap the sentence described was paid, not reworded. Two for
        # two, which is weak evidence and is the direction the paragraph above hoped for.
        # #321's, and the **bare** name on purpose. `ij1/control_panel.py` transcribes the
        # class's `load()` down to `newPanel(root)`, so what `Open as Panel` waits on is the
        # window and not the class — which is what the reworded sentence says. The dotted
        # `ij.plugin.ControlPanel` would send a reader after a transcription that exists (ADR
        # 0018, and `ImageMath`'s precedent); the bare one names the row's subject, which is
        # the same call `Profiler.doOptions` and `Printer.pageSetup` make in
        # `tests/test_claim_audit.py`'s census. Not droppable: it is the only word in the
        # sentence that says which window.
        #
        # **~~`"ControlPanel"`~~ LEFT WITH ITS SENTENCE AT
        # [#631](https://github.com/aseeber/PyFiji/issues/631)**, and it is the **third** way
        # an entry has left this set — different from the two above, which is what makes it
        # worth the line. There the gap the sentence described was *paid*; here the gap was
        # paid and the row **still refuses**, on two statements standing in front of the call
        # that reaches the paid window (`SimpleCommands.java:189-190`, one `Prefs.set` each).
        # So the name went because the sentence stopped needing to say which window, not
        # because the row ran. Two ways to leave by payment and one by the refusal moving
        # *forward* past the thing it named.
        # **[#578](https://github.com/aseeber/PyFiji/issues/578)'s three**, and they are
        # `ControlPanel`'s case at a different granularity. That one is a class PyFiji
        # transcribes whose *window* a row still waits on; these are a package PyFiji
        # transcribes whose **built-in library** four rows still wait on.
        #
        # `ij.macro.Interpreter` is built — the tokenizer, the program, the expression
        # grammar and sixteen of `ij.macro.Functions`' four hundred built-ins. The four
        # macro-file rows each need `Macro_Runner.runMacroFromIJJar` plus between eight
        # and seventeen *more* built-ins, named one by one in each sentence off the macro
        # file's own contents; the fifth (`interactive`) needs a text area that reports a
        # keystroke. Not droppable: the name is what files these five on the mechanism
        # entry, and `command_survey.mechanism_named` matches on exactly this string.
        #
        # `claim_audit.owed_by_a_prose_ruling` carries the same names and says the same
        # thing in its own words — *a claim naming one of them and no row is judged on the
        # class alone* — so this exemption and that residue entry are one fact written
        # down in two instruments, which `tests/test_claim_audit.py` pins.
        # **A bare `Interpreter` was here until
        # [#607](https://github.com/aseeber/PyFiji/issues/607)**, carried by `interactive`'s
        # sentence alone — the clause *"Editor.runMacro ... builds an interpreter this port
        # now has"*. That row runs and the sentence is deleted, so the `==` below drops the
        # name the same way #596 dropped a bare `Functions`. It is the second firing of that
        # discipline and the first where the *whole key* went rather than one clause of it.
        # **And both of these left with
        # [#612](https://github.com/aseeber/PyFiji/issues/612)**, out of `display`'s
        # sentence, which is the only one that still carried them. That sentence used to
        # say *the transport is built and the library is not*; it now names
        # `ij.plugin.Selection("all")`, a class this port has no line of, so it credits
        # nothing and needs no exemption. **Third firing of the `==` discipline and the
        # first where the sentence survived**: #596 and #607 both dropped names because the
        # *key* was deleted, and here the key is still in the dict with a different lead.
        #
        #     "ij.macro.Interpreter", "ij.macro.Functions",
        # **[#586](https://github.com/aseeber/PyFiji/issues/586)'s three**, and all three
        # arrive for the *same* reason as the five above and with the sign reversed: a
        # sentence that re-reads a paid mechanism has to name the thing PyFiji now has in
        # order to say what is still missing over it. Each is a sentence getting **more**
        # precise, not less.
        #
        # `IJ.runMacroFile` is in both remaining macro-file sentences, each of which now
        # says the transport *"is built"* — the clause that carries the re-read.
        # `ij.plugin.frame.Editor` is `interactive`'s, which stopped naming the language at
        # all — that row is on `a non-image top-level window` now, and the class it names
        # is the window.
        #
        # Not droppable, and the reason is the inverse of `ControlPanel`'s: there the name
        # says *which window*, here it says *which half is already paid*. A sentence that
        # dropped it would read as waiting on the whole transport again.
        #
        # **A bare `Functions` was here until
        # [#596](https://github.com/aseeber/PyFiji/issues/596)**, carried by `measure`'s
        # sentence alone — the clause saying the seven `Stack` members that macro uses were
        # among the nine `Functions.STACK_MEMBERS` had. That sentence is paid and deleted,
        # and **the `==` below is what noticed**: an exemption list checked for equality
        # cannot outlive the claim it exempts, where an `in` loop would have left this name
        # sitting here indefinitely. Same discipline as the pin in the other direction ten
        # lines down, and this is the first time either has fired.
        # **`ij.plugin.frame.Editor` left with
        # [#607](https://github.com/aseeber/PyFiji/issues/607)**, beside the bare
        # `Interpreter` above and out of the same deleted sentence — so this landing drops
        # **two** exemptions at once, which no earlier one has. The paragraph above said the
        # name was not droppable because *"it says which half is already paid"*; what retired
        # it is the other half being paid too, which is the only way a sentence of that shape
        # can go. ~~`IJ.runMacroFile` stays, on `display`'s sentence alone.~~ — **and it
        # went too, with [#612](https://github.com/aseeber/PyFiji/issues/612)**: that
        # sentence names the path as `SimpleCommands.java:44 -> Macro_Runner.
        # runMacroFromIJJar` now, because what it has to say about the transport is where
        # the macro comes from and no longer that the transport works.
        #
        #     "IJ.runMacroFile",
    exempt: set[str] = set()
    import claim_audit as ca

    sentences = dict(simple_commands.NOT_TRANSCRIBED)
    credited = {}
    for key, sentence in sentences.items():
        for name in ca.names_pyfiji_transcribes(sentence):
            credited.setdefault(name, set()).add(key)
    assert set(credited) == exempt, (
        "a sentence names something PyFiji transcribes: "
        + "; ".join(f"{n} in {sorted(credited[n])}"
                    for n in sorted(set(credited) - exempt)))
    # Pinned in the other direction too, so an exemption cannot outlive the sentence that
    # earned it — ADR 0014's fifteenth caution, one table down.
    assert exempt <= set(credited), "an exemption no sentence needs is dead vocabulary"
    # And the corpus really is wider than the row-keyed one the tool reads, which is the whole
    # premise — **and the unlabelled arm it was guarding has now shown why, by going wrong and
    # being fixed with nothing watching.** `install` left this table by *running* (#289) and
    # `missing` left it the same way in
    # [#509](https://github.com/aseeber/PyFiji/issues/509), which built `IJ.showMessage`. Both
    # had carried a false sentence; the first was caught by a ticket reading the file and the
    # second by a ticket paying the mechanism it named. **Neither was caught by an
    # instrument**, because an arm with no label is in no queue, has no `MENU_GAPS` entry, and
    # is invisible to `silent_arms.ROW_EXPOSURE`, which counts labels. So the population this
    # test guards is now **zero** of the pair it was written for, and the assertion keeps its
    # shape rather than its subject: whatever arm is next to carry an unlabelled sentence,
    # the sentence must not name something transcribed.
    assert "missing" not in sentences, "#509 built it; the sentence left with the raise"
    assert "missing" not in simple_commands.MENU_GAPS
    assert "install" not in sentences and "install" not in simple_commands.MENU_GAPS
    row_keyed = set(simple_commands.MENU_GAPS.values())
    assert set(sentences.values()) >= row_keyed, (
        "every row-keyed sentence still comes out of this table")


def test_an_unknown_argument_does_nothing_and_does_not_raise(staged):
    """`:61` — ij1's chain has no `else`, so an argument outside the table falls off the end.

    Transcribed as that rather than as an error, which is `image_math.run`'s precedent:
    `Executer` reaching this class with an argument outside the table would mean the command
    table was wrong, and a silent no-op is what ij1 would do with it.
    """
    before = whole_state()
    simple_commands.SimpleCommands().run("not-an-argument")
    assert whole_state() == before


def test_open_as_panel_reproduces_both_preference_keys_the_reference_recorded(app):
    """#150's landing rule on the row whose committed cell is preference keys and nothing
    else, and the trap this test was written for is still the whole of why.

    `:189` writes `Control_Panel.@Main` as `"51 22 92 426"` and the reference recorded the
    pref ending at `51 22 136 426` — width **136**. The Control Panel window opened, took
    Win32's minimum tracking width and wrote the value back, so reproducing the cell means
    reproducing the window, and the two visible cheap lines produce a value Fiji never
    leaves behind. [#631](https://github.com/aseeber/PyFiji/issues/631) built the window and
    [#649](https://github.com/aseeber/PyFiji/issues/649) gave the write a file
    ([ADR 0022](../docs/adr/0022-what-pyfiji-writes.md)).

    **The 92 is asserted absent from the cell as well as present in ij1's source**, which is
    what makes this a test of the window rather than of two assignments: a port that wrote
    the two literals and opened nothing would satisfy the `Help.Examples` half and fail here.

    **Both panels are counted**, because `:190`'s key is what decides which arm of
    `ControlPanel.load` a click takes: with it in the table `loadProperties` finds two
    visible panels and `restoreVisiblePanels` builds a child for `Help > Examples` as well
    as restoring the main one. The cell's `+` on that key and `~` on the other is the same
    fact — one was absent on the measuring machine and one was not.
    """
    _load_fixture()
    built = []

    def listener(node, pcp, is_main_panel, location):
        window = TreePanel(node, pcp, is_main_panel, location)
        built.append(window)
        return window

    control_panel.show_listener = listener
    try:
        executer.register_menu_rows()
        cell = ROWS["Open as Panel"]["after_a"]
        assert ROWS["Open as Panel"]["after_a"] == ROWS["Open as Panel"]["after_b"]
        assert ROWS["Open as Panel"]["tier"] == "invariant"
        assert "51 22 92 426" in JAVA                              # what the method writes
        assert "51 22 136 426" in cell                             # what Fiji leaves behind
        assert "51 22 92 426" not in cell
        assert cell.startswith("prefs=("), "the cell is preference keys and nothing else"
        assert prefs.file_value(".Control_Panel.Help.Examples") is None
        before = prefs.file_value(".Control_Panel.@Main")

        simple_commands.SimpleCommands().run("opencp")

        after = prefs.file_value(".Control_Panel.@Main")
        examples = prefs.file_value(".Control_Panel.Help.Examples")
        assert len(built) == 2, [w.get_title() for w in built]
        assert f"+.Control_Panel.Help.Examples={examples}" in cell
        assert f"~.Control_Panel.@Main={before}>{after}" in cell
        # And the whole cell, rebuilt from what the port has rather than matched piecewise:
        # the harness writes the added key first and the changed one second
        # (`tools/command_effects.js`'s `prefsDelta`), and the order is part of the string.
        assert cell == (f"prefs=(+.Control_Panel.Help.Examples={examples},"
                        f"~.Control_Panel.@Main={before}>{after})")
    finally:
        for window in built:
            window.hide()
            window.deleteLater()
        control_panel.show_listener = None


def test_the_empty_cells_of_the_refusing_rows_have_two_more_reasons(staged):
    """#148's question needs five reasons, not one, and this class has all five.

    Three are the identity arms above. The other two are in rows that refuse, and both are
    **instrument gaps** rather than inertness:

    * `Fonts...` starts a `Thread` (`:65-68`) and returns, so the reference sampled before
      the new thread registered a window. The instrument *can* see non-image windows — `wins`
      is one of its keys and `Table...` and `Interactive Interpreter...` both record one
      appearing — so the empty cell is the race and not the blindness.
    * `Search...` ran a macro for 1755 ms and 1885 ms, by far the slowest of the 24, and left
      nothing any watched key can see.

    Held as an assertion rather than a paragraph because the *contrast* is the evidence: two
    rows of this class do put a window in `wins` and two do not.
    """
    assert ROWS["Fonts..."]["obs_a"] == "-"
    assert "Thread" in JAVA.split("private synchronized void showFonts")[1][:200]
    assert "wins=" in ROWS["Table... "]["obs_a"]
    assert "wins=" in ROWS["Interactive Interpreter..."]["obs_a"]
    assert int(ROWS["Search..."]["ms_a"]) > 1000
    assert ROWS["Search..."]["obs_a"] == "-"


def test_the_linux_arm_hands_xdg_open_the_path_and_then_returns(monkeypatch):
    """`:247-253`, the arm this desktop never takes — and two mutants lived in it.

    **Named by the mutation pass**, which planted `str(dir_)` for `path` and dropped the
    `return` at `:250`, and both survived every other assertion here because nothing drove the
    Linux branch through `show_directory`. `ij1/outside.py`'s own test plants a vector directly
    and so cannot see which vector *this* arm builds.

    Two things ij1 does one line apart, and the difference is the whole assertion:

    * `xdg-open` is handed **`path`**, the string, which still carries the trailing separator
      `IJ.getDirectory` put on it; `Desktop.open` is handed **`dir`**, the `File`, whose
      `toString` drops it. Two spellings of one folder, and for these rows the argument is the
      entire observable.
    * a successful `exec` **returns** (`:250`), so the desktop door is not also tried. Without
      the return, one click asks the machine twice.
    """
    monkeypatch.setattr(IJ, "is_linux", lambda: True)
    simple_commands.SimpleCommands().run("showdirImageJ")
    handoff, = outside.HANDOFFS
    assert handoff.argv == ("xdg-open", get_directory("imagej"))
    assert handoff.argv[1].endswith(("/", "\\")), "ij1 passes the string, separator and all"
    assert handoff.cite == "SimpleCommands.java:249"
    assert handoff.door == "process", "the one row-arm in this class that is not the desktop"


def test_the_image_arms_two_error_messages_are_both_in_the_method_now():
    """`:224-228` is two arms and neither is about the folder.

    **This test is the one `DIRECTORY_ARM_GAPS['image']`'s clause was written for, inverted
    by [#500](https://github.com/aseeber/PyFiji/issues/500).** The clause said *"so
    `File > Show Folder > Image` cannot tell an unsaved image from a missing folder
    (SimpleCommands.java:224-228)"*, and it was itself added by a mutation pass that dropped
    it and survived. With the `image` arm built the two messages are code rather than a
    sentence, so the thing to grade is that both are present and that `home` and `temp` —
    the two arms that reach this method with no image arm of their own — carry neither.

    `IJ.noImage` is read off `ij1/ij.py` rather than spelled, because the one place that
    message lives is `IJ.java:1819-1821`'s transcription.
    """
    source = (pathlib.Path(simple_commands.__file__)
              .read_text(encoding="utf-8"))
    body = source[source.index("def show_directory"):source.index("def measure_stack")]
    assert "IJ.no_image()" in body, "the no-image arm, :226"
    assert "No file is associated with front image" in body, "the unsaved arm, :228"
    assert "Folder not found" in body, "the other-arm message, :230 and :235"
    assert "Image not found" in body, "the unreachable second guard's, :241"
    #: **Five `IJ.error` calls in one method and one `IJ.noImage`**, derived from ij1's
    #: own source so a sixth there is a finding here. Four of the five are above, and the
    #: fifth is `:262`'s `IJ.error("Show Folder", msg2)` — the only one of the six that is
    #: about the *launch* rather than about the path, which is why it is the only one with
    #: a title. A reader merging any two of the six is the defect this asserts against.
    show_dir = JAVA[JAVA.index("private void showDirectory"):
                    JAVA.index("private void measureStack")]
    assert show_dir.count("IJ.error(") == 5 and show_dir.count("IJ.noImage()") == 1
    #: **No matching count on the Python side, deliberately.** The first draft of this test
    #: asserted `body.count("IJ.error(") == 5` and read **6**, because the method's own
    #: docstring quotes `IJ.error("Folder not found: …")` while explaining the pair. A count
    #: over a function's source text counts its prose, which is the self-hit shape
    #: `prose_pins` and `range_citations` each landed in from the other direction. The four
    #: message assertions above are what the Python side can be graded on without it.


# ---------------------------------------------------------------------------
# #516's four rows, against the cells a running Fiji recorded
# ---------------------------------------------------------------------------
# `Results... `, `Table... `, `Image to Results` and `Results to Image` were one
# `MENU_GAPS` line -- *a live ResultsTable and its window* -- and are four statics of two
# classes. What each of their cells can grade differs, and the four together are the clearest
# statement this file has of what a `command-effects` cell *is*:
#
#     Results to Image   every key it moves is in `command_survey.PRODUCED`   whole cell
#     Image to Results   `rtn`/`rthead`/`rt`, produced locally below           three keys
#     Results...         the same three, over a file this tree cannot stage    none
#     Table...           `wins` alone, and `wins` is refused by ruling         none
#
# So one row of the four is assertable through the serialiser, one through a local reader,
# and two are not assertable at all -- for two *different* reasons, and neither reason is
# that the row does not run. They are written down beside the tests rather than in a
# findings doc because a reader arriving at a green file deserves to know which green.


def observe_table():
    """`command_effects.js:1603-1617`'s three table keys, computed off PyFiji.

    The same six lines as `tests/test_analyzer.py:111-118` and deliberately not shared with
    it: `command_survey.PRODUCED` does not answer these three, so every file that needs them
    re-reads the JavaScript, and two copies that drift are two tests failing rather than one
    helper quietly answering the wrong question for both.

    **Why they are not in `PRODUCED`** -- the reason changed with
    [#508](https://github.com/aseeber/PyFiji/issues/508) and the entry there still says the
    old one. It is no longer *no `ResultsTable`*; it is that `command_survey.precondition`
    does not seed the system table, so the reference's `rt=2` pre-state has nothing to
    compare against and every row carrying one of these keys would fail at once. Seeding it
    is a change to all 424 rows' pre-state and belongs to whichever ticket measures that.
    """
    from pyfiji.ij1 import analyzer

    rt = analyzer.get_results_table()
    if rt is None:
        return {"rtn": "none", "rthead": "none", "rt": "none"}
    body = "".join(rt.get_row_as_string(i) + "|" for i in range(rt.size()))
    return {"rtn": str(rt.size()),
            "rthead": rt.get_column_headings().replace("\t", ","),
            "rt": cs.dstr(body)}


def seed_system_table():
    """The two-row table `command-effects.tsv`'s `rt=2` pre-state names, built ij1's way.

    `tests/test_analyzer.py:95-108`'s fixture, repeated here for `observe_table`'s reason.
    The `show` is what turns the row numbers on, which is where every cell's leading `" ,"`
    comes from -- so a seed without it would make `rthead` disagree by two characters on
    every row in this section.
    """
    from pyfiji.ij1 import analyzer
    from pyfiji.ij1.results_table import ResultsTable

    rt = ResultsTable()
    rt.increment_counter()
    rt.add_value("X", 1)
    rt.add_value("Y", 2)
    rt.increment_counter()
    rt.add_value("X", 3)
    rt.add_value("Y", 4)
    analyzer.set_results_table(rt)
    rt.show("Results")
    return rt


@pytest.fixture
def _clean_system_table():
    """The accumulator is process-wide, exactly as ij1's is."""
    from pyfiji.ij1 import analyzer

    analyzer.set_results_table(None)
    yield
    analyzer.set_results_table(None)


@pytest.mark.parametrize("which", ["a", "b"])
def test_results_to_image_reproduces_its_whole_cell_key_for_key(which, tmp_path,
                                                               _clean_system_table):
    """**The landing row, and the only one of #516's five whose every moved key is inside
    `command_survey.PRODUCED`.**

    `resultsToImage` (`SimpleCommands.java:177-186`) turns the two-row system table into a
    2x2 32-bit image called `Results Table` and shows it, so the cell it moves is about
    *images and windows* -- which is the half of the serialiser PyFiji has had since #51.
    The row that writes the table is the one that cannot be graded, and the row that reads
    it is the one that can; that inversion is `command-effects`' shape and not this row's.

    `img.px=dfe352f9` is the assertion with pixels behind it: a `FloatProcessor` whose four
    cells are 1, 2, 3, 4 in ij1's own column-then-row order, digested big-endian by
    `command_survey.bytes_of`. Getting `getTableAsImage`'s two loops the other way round
    gives the same width, height, depth and range and a different digest.

    **The cell is invariant across specimens and that is the control.** The image comes out
    of the precondition's *table*, which is identical on both passes, so a port deriving it
    from the specimen instead would differ on `b` -- and the `img.*` keys asserted here are
    the same ones that read `64x64x8` on `a` and `96x64x16` on `b` for every other row in
    this file.
    """
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    seed_system_table()
    IJ.logs.clear()
    macro.reset_abort()
    executer.register_menu_rows()
    threading.current_thread().name = "Run$_test_simple_commands"
    macro.set_options("path=" + directory.as_posix() + "/o.tif",
                      threading.current_thread())
    try:
        executer.run("Results to Image")
    finally:
        macro.set_options(None, threading.current_thread())
    assert IJ.logs == [] and macro.aborted() is False

    cell = ROWS["Results to Image"]["after_" + which]
    keys = [part.partition("=")[0] for part in cell.split("; ")]
    assert set(keys) <= cs.PRODUCED, (
        "this row is here because every key it moves can be answered: " +
        repr(sorted(set(keys) - cs.PRODUCED)))
    assert cs.observable(keys) == cell


@pytest.mark.parametrize("which", ["a", "b"])
def test_image_to_results_reproduces_its_three_table_keys(which, tmp_path,
                                                          _clean_system_table, app):
    """`createTableFromImage` over the precondition's own 16x16 selection, graded on the
    digest `command-effects.tsv:224` records.

    **Specimen-dependent in exactly one of the three keys**, which is what makes this a
    strong assertion rather than a shape check: `rtn` is 16 and `rthead` is
    `" , ,X32..X47"` on both passes and only `rt` moves (`ae781335` against `a78f49c0`). So
    the table's *shape* is the selection's rectangle on both specimens and the digest is the
    only thing carrying the pixels -- and the pixels are Fiji's, because `img.px` reproduces
    `d3ad2131` and `95e1f19c` before the row runs.

    **The two leading `" ,"` columns are two different things.** The first is
    `show("Results")` turning row numbers on (`ResultsTable.java:1074-1075`); the second is
    `addLabel(" ", "Y"+y)`'s heading at `:398`, which is `" "` because the two-argument
    `addLabel` takes the heading it is given rather than naming the column `"Label"`. A port
    that used the one-argument form would render `" ,Label,X32"` and fail on `rthead`
    without touching a pixel.

    **It needs a window, and that is the point.** `show("Results")`'s
    `Analyzer.setResultsTable(this)` sits below `:1084`'s `if (tp==null) return`, so with no
    `text_window.show_listener` installed the arm runs and the accumulator never moves --
    PyFiji in exactly the state a headless ij1 is in. `app` plus the listener below is what
    `tests/test_analyzer.py:374-400` established for the same statement.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    text_window.show_listener = lambda *a: TextWindow(*a)
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    assert cs.observable(["img.px"]) == (
        "img.px=d3ad2131" if which == "a" else "img.px=95e1f19c")
    seed_system_table()
    IJ.logs.clear()
    macro.reset_abort()
    executer.register_menu_rows()
    threading.current_thread().name = "Run$_test_simple_commands"
    macro.set_options("path=" + directory.as_posix() + "/o.tif",
                      threading.current_thread())
    try:
        executer.run("Image to Results")
    finally:
        macro.set_options(None, threading.current_thread())
    assert IJ.logs == [] and macro.aborted() is False

    seen = observe_table()
    cell = ROWS["Image to Results"]["after_" + which]
    assert seen["rtn"] == "16"
    assert seen["rthead"] == " , ," + ",".join(f"X{x}" for x in range(32, 48))
    assert seen["rt"] == ("ae781335" if which == "a" else "a78f49c0")
    for key, value in seen.items():
        assert f"{key}={value}" in cell, key


def test_the_nan_arm_is_unreachable_here_because_roi_contains_is_the_bounding_box():
    """`createTableFromImage`'s fork at `ResultsTable.java:389`, and **the one place #516
    found this port answering differently from ij1.**

    ij1's non-rectangle arm walks the bounding rectangle and writes `Double.NaN` into every
    cell `roi.contains(x,y)` rejects (`:400-401`), so an oval and its bounding rectangle give
    tables of identical dimensions and headings that differ only in which cells are NaN.
    `ij1/roi.py` transcribes `Roi.contains` -- the bounding box, `Roi.java:1525-1532` -- and
    ADR 0007 section 6 has none of the subclasses that override it, so **a `Roi(type=OVAL)`
    contains every point of its own box** and the `else` cannot fire.

    Asserted as the divergence rather than papered over, and in the direction that will
    catch it: an oval table here is bit for bit the rectangle's, and the day
    `roi.contains` learns a shape this test fails rather than quietly starting to agree.
    No committed cell reaches the arm -- both ADR 0014 specimens carry `roi=32,32,16,16` --
    which is why this is a named divergence and not a refusal; the wrong answer is
    `roi.contains`', and `maximum_finder` and the ROI popup have been taking it since #104.
    """
    from pyfiji.ij1.image_plus import ArrayPlanes, ImagePlus
    from pyfiji.ij1.results_table import ResultsTable
    from pyfiji.ij1.roi import OVAL, Roi

    arr = np.arange(64, dtype=np.uint8).reshape(8, 8)
    imp = ImagePlus("t", ArrayPlanes(arr))
    imp.roi = Roi(1, 1, 5, 5)
    square = ResultsTable.create_table_from_image(imp)
    imp.roi = Roi(1, 1, 5, 5, type=OVAL)
    oval = ResultsTable.create_table_from_image(imp)
    assert square.size() == oval.size() == 5
    assert square.get_column_headings() == oval.get_column_headings()
    rows = lambda rt: [rt.get_row_as_string(i) for i in range(rt.size())]   # noqa: E731
    assert rows(oval) == rows(square), (
        "the NaN arm is unreachable while Roi.contains is the bounding box")
    for size in (5, 6, 8):
        rejected = [(x, y) for y in range(1, 1 + size) for x in range(1, 1 + size)
                    if not Roi(1, 1, size, size, type=OVAL).contains(x, y)]
        assert rejected == [], size

    # The two arms are different in ij1, which is what makes the paragraph above a
    # divergence rather than a reading of the source.
    rt_java = (IJ1SRC / "measure" / "ResultsTable.java").read_text(encoding="utf-8")
    fork = rt_java[rt_java.index("createTableFromImage(ImagePlus"):
                   rt_java.index("createTableFromImage(ImageProcessor")]
    assert "Double.NaN" in fork and "roi.contains(x,y)" in fork


def test_get_table_as_image_compacts_live_columns_rather_than_reshaping():
    """`getTableAsImage`'s `col` array (`ResultsTable.java:367-373`) against the slot model
    [#508](https://github.com/aseeber/PyFiji/issues/508) built.

    `columnExists(int)` is a **null** test and not a heading test, so a table whose
    `setDefaultHeadings` named slot 2 and never filled it yields an image with no column for
    it -- the live columns are packed left, and the image is narrower than `lastColumn+1`.
    That is the one behaviour of this method a reshape would get wrong, and it is invisible
    on every table the four rows of #516 produce, because all of theirs are dense.

    The two `null` arms (`:374`, `:377`) are asserted too, and they are not the same
    emptiness: no live column, and no row.
    """
    from pyfiji.ij1.results_table import ResultsTable

    dense = ResultsTable()
    dense.increment_counter()
    dense.add_value("A", 1)
    dense.add_value("B", 2)
    dense.increment_counter()
    dense.add_value("A", 3)
    dense.add_value("B", 4)
    ip = dense.get_table_as_image()
    assert ip.shape == (2, 2) and ip.dtype == np.float32
    assert ip.tolist() == [[1.0, 2.0], [3.0, 4.0]]

    # `setDefaultHeadings` writes thirty-eight heading strings and makes no column
    # (`ResultsTable.java:858-863`), so filling `Mean` (slot 1) and `Max` (slot 5) leaves
    # slots 0, 2, 3 and 4 named and null with `lastColumn` at 5.
    holed = ResultsTable()
    holed.set_default_headings()
    holed.increment_counter()
    holed.add_value("Mean", 7)
    holed.add_value("Max", 9)
    assert holed.get_last_column() == 5, "the named-and-empty slots are really there"
    assert holed.get_column_headings() == " \tMean\tMax"
    holed_ip = holed.get_table_as_image()
    assert holed_ip.shape == (1, 2) and holed_ip.tolist() == [[7.0, 9.0]], (
        "two live columns packed left, not six -- a reshape over lastColumn+1 gives 1x6")

    assert ResultsTable().get_table_as_image() is None, "no live column, :374"
    empty = ResultsTable()
    empty.get_free_column("A")
    assert empty.get_table_as_image() is None, "no row, :377"


@pytest.mark.parametrize("which", ["a", "b"])
def test_the_two_import_rows_run_and_land_on_the_two_different_arms_of_show(
        which, tmp_path, _clean_system_table, app):
    """`Results... ` and `Table... `, and **neither cell can be asserted** -- for two
    different reasons, both of them about the harness rather than about the rows.

    `Results... `' cell is `rtn=3; rthead= ,MM * ...; rt=1cb095a1`: `openResultsTable("")`
    is handed the sweep's `path=<W>/o.tif` like every other row, so it reads a **TIFF** as a
    table and ij1's header bytes arrive in a heading. Reproducing that needs the same 224
    bytes, and `command_survey._write_other` stages a `tifffile` TIFF of the same 8x8 image
    at 400 bytes and little-endian -- the same *content*, which is all any other row has
    ever needed from it, and not the same file. So the cell is a reading of Fiji's encoder
    and this tree has no TIFF writer (ADR 0012).

    `Table... `'s cell is `wins=Results|o.tif` and nothing else, and `wins` is one of the
    thirteen keys `command_survey.PRODUCED` refuses **by ruling** rather than by absence:
    PyFiji has a non-image window list as of #326, it holds nothing the reference's launch
    had, and answering the key would compare a name against one it can never equal.

    What *is* asserted is the behaviour the two cells disagree about, which is the whole
    reason `openResultsTable` and `openTable` are two statics: one forces `"Results"` and
    lands on `show`'s singleton-panel arm, the other takes the file's name and builds a
    window. The reference says the same thing by which keys each row moves -- `:51` moves the
    table keys and not `wins`, `:52` moves `wins` and not the table keys -- so the assertion
    below is read off the cells even though the cells cannot be reproduced.
    """
    from pyfiji.ij1 import opener, text_window
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(*a):
        win = TextWindow(*a)
        built.append(win)
        return win

    text_window.show_listener = listener
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    seed_system_table()
    table = directory / "Results.csv"
    table.write_text("A,B\n1,2\n3,4\n", encoding="ascii")

    # What the two cells disagree about, read off the cells themselves.
    assert "wins=" not in ROWS["Results... "]["after_" + which]
    assert ROWS["Table... "]["after_" + which] == "wins=Results|o.tif"

    # `openResultsTable` forces the title and the row numbers, so it lands on the Results arm.
    IJ.logs.clear()
    opener.open_results_table(str(table))
    from pyfiji.ij1 import analyzer
    assert IJ.logs == []
    assert analyzer.get_results_table().size() == 2
    assert analyzer.get_results_table().get_column_headings() == " \tA\tB"

    # `openTable` takes the file's own name -- except for a leading `Results.`, which is
    # exactly what this file is called, so it folds back onto the same window.
    assert opener.get_name(str(table)) == "Results.csv"
    other = directory / "t.csv"
    other.write_text("A,B\n5,6\n", encoding="ascii")
    before = len(built)
    opener.open_table(str(other))
    assert len(built) == before + 1 and built[-1].title == "t.csv"
    assert analyzer.get_results_table().size() == 2, (
        "a table shown under its own name is not the accumulator")

    # And the rows themselves run, through `IJ.run`, with the sweep's own options string.
    macro.reset_abort()
    executer.register_menu_rows()
    threading.current_thread().name = "Run$_test_simple_commands"
    macro.set_options("path=" + table.as_posix(), threading.current_thread())
    try:
        IJ.logs.clear()
        executer.run("Results... ")
        executer.run("Table... ")
    finally:
        macro.set_options(None, threading.current_thread())
    assert IJ.logs == [] and macro.aborted() is False
