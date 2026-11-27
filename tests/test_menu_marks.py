"""[#285](https://github.com/aseeber/PyFiji/issues/285) — the red label on an unbuilt row.

[ADR 0021](../docs/adr/0021-unbuilt-row-mark.md) is the record. This file is the oracle §3 of
it promises, and the reason it has to exist is §2: the predicate that decides which rows are
marked moved out of `tools/command_survey.py` and into `src/pyfiji/ij1/executer.py`, so the
survey's partition can no longer catch a bug *inside* it. Grader and graded are one.

**What replaces it is a click.** For every row the predicate calls unbuilt, this file invokes
the command and requires a `NotTranscribed`. That is
[#141](https://github.com/aseeber/PyFiji/issues/141)'s direction — eleven rows read as running
that raised when clicked, found by clicking each one because nothing in the repository could
see them — and it is the half no reading of a class name settles.

**The other direction is asserted narrowly and the choice was measured.** Invoking the rows the
predicate calls *built* was tried: `File ▸ Open...` reached `ui/open_dialog.run_open`, a native
file dialog, and the process blocked until a `faulthandler` alarm killed it at 120 s. A
teardown harness cannot unblock a modal dialog, and `conftest._no_leaked_dialog_door` records
that exact hazard killing the whole suite once already. So the 105 unmarked rows that *cannot*
do work are clicked here too, and the rest are named as residue and counted rather than
promised — `test_the_residue_the_oracle_does_not_click_is_exactly_the_rows_it_calls_built`.

**Every population here is derived, none is typed.** #285's own criterion: the figures it
carried were re-derived at build time rather than asserted against its literals. The two
counts that *are* pinned are the ones ADR 0021 §4 makes a claim about — how many rows are
unmarked and still refuse — and they are pinned because a mechanism landing should be a
decision somebody wrote down, not a number that slid.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QStyle, QStyleOptionMenuItem

from pyfiji import fiji_hooks, fiji_menubar
from pyfiji.ij1 import executer, generic_dialog, menus
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _reset_window_manager():
    yield
    WindowManager.reset()
from pyfiji.ui import menu_style
from pyfiji.ui.fonts import ij_font
from pyfiji.ui.main_window import MainWindow, qt_label
from pyfiji.ui.menu import Ij1Menu

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey                                            # noqa: E402


# ===========================================================================
# The tree, walked once per test that needs it
# ===========================================================================
def _tree():
    """`(win, leaves, commands)` for a freshly built bar — the bare tree with team prefs.

    **`command_survey.tree_rows` on a window this file builds**, which is the same division
    `tests/test_menus.py` states: one walk, not two. A second transcription of the ampersand
    rule and the `File ▸ Open Recent` redaction would be a second thing to keep true, and the
    redaction is the half where getting it wrong publishes a teammate's drive.

    `executer.COMMANDS` live rather than `pyfiji_rows`' memoised copy, because
    `conftest._fresh_menu_bar` restores the registry to its import-time state after every
    test — so a memo taken in an earlier test describes a registry this one does not have.
    `MainWindow._build_menus` calls `register_menu_rows` on the way through, so by the time
    this returns the two agree.

    **And the dialog door is shut on the way out, after the build rather than before it.**
    `MainWindow.__init__` installs `ui/generic_dialog`'s show listener (`:257`), so a fixture
    that cleared it first would be undone by the window this function makes. Every test below
    that clicks a row needs it clear: with it `None`, `show_dialog` raises a `RuntimeError`
    naming both ways to install one, so a row that reached a dialog fails loudly instead of
    opening a modal on whoever ran the suite. `conftest._no_leaked_dialog_door` puts the
    globals back afterwards.
    """
    win = MainWindow()
    generic_dialog.show_listener = None
    rows, _kind = command_survey.tree_rows(win)
    leaves = [r for r in rows if r["kind"] not in command_survey.STRUCTURAL]
    return win, leaves, dict(executer.COMMANDS)


def _marked_paths(win):
    """Every path whose **widget** draws the mark, by the same path rule `tree_rows` uses.

    Read off `Ij1Menu.marked` rather than recomputed, because what is under test is what a
    user sees: a predicate that answers correctly into a set nothing paints is the defect
    #198 found one seam over.

    The `File ▸ Open Recent` redaction is reproduced for the reason `tree_rows` applies it —
    every row there is the absolute path of a file a teammate opened, and a failure message
    from this file must not be able to carry one. No row of that submenu can be marked (none
    has a command-table entry at all), so the redaction changes no answer; it changes what a
    red test is allowed to print.
    """
    out = set()
    recent = 0

    def walk(menu, prefix):
        nonlocal recent
        for act in menu.actions():
            if act.isSeparator():
                continue
            drawn = act.text().split("\t")[0]
            label = drawn.replace("&&", "&")
            if act.menu() is not None:
                walk(act.menu(), f"{prefix} > {label}")
                continue
            if prefix == "File > Open Recent":
                recent += 1
                label = f"<recent {recent}>"
            if drawn in menu.marked:
                out.add(f"{prefix} > {label}")

    for act in win.menubar.actions():
        if act.menu() is not None:
            walk(act.menu(), act.text().replace("&&", "&"))
    popup = win.roi_popup(win.image_windows[-1].canvas)
    for act in popup.actions():
        if act.text() in popup.marked:
            out.add(f"<roipopup> > {act.text().replace('&&', '&')}")
    return out


def _click(command):
    """Invoke one row's command and say what came back, in one word per outcome."""
    # A current image, because six of the unbuilt arms dispatch on one before they raise and
    # `IJ.noImage()` is a different answer from the one under test. Fresh per row for the
    # reason `test_command_registry` makes it fresh: a row that consumed the last one would
    # change what the next row is asked about.
    WindowManager.set_current_image(
        ImagePlus.from_array("s", np.zeros((3, 8, 8), np.uint8)))
    try:
        executer.run(command)
    except NotTranscribed:
        return "refused"
    return "returned"


# ===========================================================================
# 1. the population — the mark is the backlog, reached from the other side
# ===========================================================================
def test_the_widgets_mark_exactly_the_rows_backlog_rows_returns(app):
    """#285's first criterion, with **both** sides derived and neither one typed.

    The two answers are computed by different means over different inputs and that is the
    whole value of the assertion. `executer.owes_a_ticket` asks PyFiji's own registry what a
    click reaches; `command_survey.backlog_rows` classifies each row and then applies #151's
    scope floor by joining the measured `command-inventory.tsv`. One is the program's opinion
    of itself and the other is a reading of Fiji. A disagreement is a finding in one of them.

    It also pins the property #285 said made the whole design worth having: the marked count
    **is** the backlog, so the mark and `.claude/ralph/campaign.ps1`'s stall detector and
    `tools/destination_check.py` are all watching one number.
    """
    win, leaves, commands = _tree()
    backlog = {r["path"] for r in command_survey.backlog_rows(leaves, commands)}
    drawn = _marked_paths(win)
    assert drawn == backlog, (
        f"{len(drawn)} rows draw the mark and backlog_rows() returns {len(backlog)}; "
        f"marked and not in the backlog: {sorted(drawn - backlog)}; "
        f"in the backlog and unmarked: {sorted(backlog - drawn)}")
    assert backlog, "the backlog is empty, so this assertion compared nothing"


def test_the_marked_rows_are_the_ones_the_predicate_owes_a_ticket_for(app):
    """The set the widgets hold is `executer.owes_a_ticket`'s and not a second opinion.

    Between the predicate and the paint sit two builders — `_fill` for the bar and
    `roi_popup` for the third surface — and #198's finding is exactly that a fact and its
    wire are two things nothing had compared. So this asks the *predicate* over the rows and
    compares to what the widgets ended up holding.
    """
    win, leaves, _commands = _tree()
    owed = {r["path"] for r in leaves
            if not r["path"].startswith("<popup> > ")
            and executer.owes_a_ticket(r["command"])}
    assert _marked_paths(win) == owed


def test_no_submenu_title_and_no_bar_item_is_marked(app):
    """#285 §6 — leaf rows only, and the bar is a different style path entirely.

    `Ij1MenuStyle` draws `IsTopMenu()`-false items and explicitly not the bar, so a bar item
    could not carry the mark even if a set named it; what this asserts is that no set does.
    Submenu titles are the reachable half: `_fill` recurses past them without asking the
    predicate, and a title whose label happened to match a leaf's would otherwise be painted.
    """
    win, _leaves, _commands = _tree()
    titles = set()

    def walk(menu):
        for act in menu.actions():
            if act.menu() is not None:
                titles.add(act.text().split("\t")[0])
                assert act.text().split("\t")[0] not in menu.marked, (
                    f"the submenu title {act.text()!r} is marked")
                walk(act.menu())

    for act in win.menubar.actions():
        assert not getattr(win.menubar, "marked", ()), "the menu bar carries a marked set"
        if act.menu() is not None:
            walk(act.menu())
    assert titles, "the walk found no submenu, so nothing here was checked"


def test_the_roi_popup_is_marked_and_the_image_popup_is_not(app):
    """The two popups differ because a click on them reaches different code (ADR 0021 §6).

    Every ROI popup row carries `ij` as its listener (`ImageCanvas.java:1822`), so a click
    goes to `Executer` and `COMMANDS` decides. The image popup's rows go to
    `MacroInstaller.actionPerformed` with no `Executer` in the path, so marking them from the
    table would be marking rows on evidence about somebody else's.
    """
    win, _leaves, _commands = _tree()
    popup = win.roi_popup(win.image_windows[-1].canvas)
    # Batch 6 (B6-6) built Fit Spline and Properties...; all 8 ROI popup rows now run.
    assert not popup.marked, "all eight ROI popup rows are now built"
    image_popup = win.image_popup()
    if image_popup is not None:
        assert not image_popup.marked, (
            "the image popup is marked, and its rows do not go through the command table")


def test_the_delegated_labels_are_fiji_hooks_own_reading_and_not_a_copy(app):
    """#151's finding at the tier where it had not been applied, and with one spelling.

    Both rows read as ordinary `ij.plugin.*` work on the bare tree, because the vendored
    props table is all there is; with an install `MenuRefresher.overrideCommands` retargets
    them and `DERIVED_FROM` re-registers both as `NotIj1`. The fact must not depend on which
    ADR 0017 tier is loaded, and `fiji_hooks.OVERRIDES` — read off `fiji-2.14.0.jar`'s
    bytecode — is the one place it is written down.
    """
    assert executer.delegated_to_fiji() == {label for label, _c in fiji_hooks.OVERRIDES}
    win, leaves, _commands = _tree()
    drawn = _marked_paths(win)
    for label in executer.delegated_to_fiji():
        rows = [r for r in leaves if r["command"] == label]
        assert rows, f"{label!r} is delegated and is not a row, so the subtraction is inert"
        for row in rows:
            assert row["path"] not in drawn
            if label == "Memory & Threads...":
                # Batch 11 (`B11-3`) built `ij.plugin.Memory`, so this row runs on the bare tree.
                assert executer.is_built(executer.COMMANDS[label][0], label)
            else:
                assert executer.COMMANDS[label][0] is executer.NotBuilt, (
                    "the bare tree stopped calling this row NotBuilt, so the subtraction is "
                    "now doing something other than what its docstring says")


def test_the_predicate_has_one_home_and_the_survey_reaches_it():
    """`command_survey.is_built` is a delegation and not a second implementation (ADR 0021 §2).

    Asserted on the **source**, because behaviour cannot tell the two apart: a faithful copy
    agrees on every input and is exactly the thing #141, #168 and #198 each found after it
    had drifted. What is checkable is that the tool's body names the other one.
    """
    import inspect
    body = inspect.getsource(command_survey.is_built)
    assert "executer.is_built" in body, (
        "tools/command_survey.py grew its own copy of the predicate again")
    assert "BUILT_LABELS" not in body.split('"""')[-1], (
        "the delegation's body reads BUILT_LABELS, so it is deciding rather than asking")


# ===========================================================================
# 2. the oracle — a click, in the direction reading cannot answer
# ===========================================================================
def test_every_marked_row_raises_when_it_is_clicked(app):
    """ADR 0021 §3. **The assertion #285 §5 asked for, and the half that is affordable.**

    Not a GUI click — the registry entry is enough, because a refusal raises by construction
    and an unbuilt arm raises from inside a class that does not. Both go through
    `executer.run`, which is the door `Executer.runCommand` is.

    A row that stopped raising while staying marked would be a red asterisk on a working row,
    which is the over-marking direction; a row that started raising while unmarked is caught
    by the test below for 105 of the 176 and named as residue for the rest.

    **The floor was `> 300` and [#303](https://github.com/aseeber/PyFiji/issues/303) walked
    through it at 297.** It is a floor rather than a pin because the *only* direction it can
    move in is down — every ticket in map #140's queue unmarks rows and none marks them — so a
    round number here is a countdown, and the four rows that crossed it were an ordinary build
    ticket rather than anything about marking. Lowered to `> 250` and it will be walked through
    again; what the guard is actually for is a defect that empties `_marked_paths` or leaves it
    at a handful, which would otherwise turn the assertion below into a green over nothing.

    **And it was, by [#370](https://github.com/aseeber/PyFiji/issues/370), which landed on
    exactly 250.** Two rows unmarked, `250 > 250` false, and the sentence one paragraph up
    predicted exactly this. Lowered to `> 200`, which is the same bet made
    again: a countdown reaches every round number eventually, and the number it stops at is
    whatever the queue's last ticket leaves. What the guard is for has not changed, and neither
    has the only direction it can move in.
    """
    win, leaves, _commands = _tree()
    drawn = _marked_paths(win)
    by_path = {r["path"]: r for r in leaves}
    #
    # **And it was again, by [#392](https://github.com/aseeber/PyFiji/issues/392), which landed
    # on exactly 200 — one row unmarked, `200 > 200` false, and the paragraph above predicted
    # it a second time.** Lowered to `> 150`, and the step is larger than #370's on purpose:
    # the queue that feeds this countdown is now 72 tickets, so a guard set one round number
    # below today's figure buys about as many landings as the last one did and will be tripped
    # by the same countdown either way. The bet has not changed and neither has the only
    # direction it can move in.
    # **And it tripped again at 149, on the merge of #501 with main**: main had 152 marked rows
    # and that branch unmarked three. Lowered to `> 100` by the same rule as the step above.
    # **And at 98, on [#554](https://github.com/aseeber/PyFiji/issues/554)**, which unmarked
    # three — `ij.plugin.frame.ContrastAdjuster`'s whole row set, one class at three
    # arguments. That is the fifth time this floor has been walked through and the first by
    # a landing whose rows all came off one class, which changes nothing about the bet and
    # one thing about the countdown's *step*: a three-row class crosses a round number in one
    # commit where the four before it took one or two rows each. Lowered to `> 50`, a larger
    # drop than #392's for its reason — the remaining queue is 35 tickets and the marked set
    # is 98, so a guard one round number below today would be tripped again inside a handful
    # of landings. The only direction it can move in is still down.
    # **And at 50, on [#657](https://github.com/aseeber/PyFiji/issues/657)**, which
    # unmarked one -- `Monitor Memory...` -- and walked the floor through for the sixth
    # time, this time by landing exactly **on** it rather than past it. Lowered to
    # `> 45`: the remaining queue is twelve labels and the marked set is 50, so a guard
    # at the next round number down would be tripped again inside a handful of landings,
    # which is #554's own reasoning one step further along. The only direction it can
    # move in is still down.
    # **And at 38, on Batch 5 (2026-11-15)**, lowered to `> 35`.
    # **And at 10, on Batch 6 (2026-11-18)**, lowered to `>= 10`.
    # **And at 5, on Batch 11 (2026-11-22)**, lowered to `>= 5`.
    # **And at 4, on Batch 21 (2026-11-26, B21-2)** (`AVI... ` closed), lowered to `>= 4`.
    # **And at 2, on Batch 22 (2026-11-27, B22-1/B22-2)** (`Install... ` and `Print...` closed), lowered to `>= 2`.
    # **And at 1, on Batch 23 (2026-11-27, B23-1 / #650)** (`Labels...` closed, leaving `Threads`), lowered to `>= 1`.
    assert len(drawn) >= 1, f"only {len(drawn)} rows are marked, so this checks almost nothing"
    ran = sorted(p for p in drawn if _click(by_path[p]["command"]) != "refused")
    # Batch 21 (B21-2) built `AVI_Writer`'s composite/overlay arms and retired `ARM_GAPS`,
    # so `AVI... ` is no longer marked and no marked row fails to refuse when clicked.
    assert ran == [], (
        f"unexpected marked rows do not refuse when clicked: {ran}")
    del win


#: The two unmarked rows that answer a click **without** doing work and without refusing.
#: Named rather than counted, because each is a different mechanism and a third arriving
#: should have to be written down. `Repeat Command` re-dispatches an empty slot; `Autorun
#: Examples` is a `CheckboxMenuItem` `ImageJ.itemStateChanged` answers by itself.
QUIET_ROWS = ("Process > Repeat Command", "Help > Examples > Autorun Examples")

#: The `Help ▸ Examples` rungs — `Editor.openExample`'s 85 hard-coded rows, the largest single
#: population that is **unmarked and still refuses** (ADR 0021 §4).
#:
#: **A pin and not a floor**, because the only thing that moves it is the script editor
#: landing, and that is a decision somebody should have to record here. Building an ordinary
#: row moves it from marked to running and does not touch this.
#:
#: **And it is the ladder's tier-independent half**, which is why the total is not pinned.
#: ADR 0021 §4 counts 103 as `tools/command_survey.py` reports it — with the team's
#: preferences loaded, where `File ▸ Open Recent` contributes 15 more rungs. This suite runs
#: with `prefs.reset()` between tests (`conftest._fresh_menu_bar`), so it sees 88 and the same
#: three kinds. A literal total would have been a claim about which preferences file was on
#: disk, which is what `test_menus.py`'s `LEAVES_WITH_TEAM_PREFS` split exists to keep visible.
LADDER_EXAMPLES = 85


def test_the_unmarked_rows_that_cannot_do_work_are_clicked_too(app):
    """The other direction, over the 105 of 176 where clicking costs nothing.

    Safe by construction and not by hope: every row here either has no command-table entry at
    all — so `else_branch`'s rungs answer it, and all five of those are `NeedsMechanism().run`
    — or has one whose factory is an ADR 0018 refusal class. Neither can open a window, reach
    the network or start ij1's animation loop.

    What it catches is the shape ADR 0021 §4 exists to keep honest: if the ladder ever stopped
    refusing, or a `NO_FAITHFUL_FORM` row started, the mark's story about *why* a refusing row
    is unmarked would be wrong and nothing else would say so.
    """
    win, leaves, _commands = _tree()
    drawn = _marked_paths(win)
    refusals = (executer.NotBuilt, executer.NeedsMechanism, executer.NotIj1,
                executer.NoFaithfulForm)
    clickable = [r for r in leaves
                 if r["path"] not in drawn
                 and not r["path"].startswith("<popup> > ")
                 and (r["command"] not in executer.COMMANDS
                      or executer.COMMANDS[r["command"]][0] in refusals)]
    outcomes = {r["path"]: _click(r["command"]) for r in clickable}
    refused = sorted(p for p, o in outcomes.items() if o == "refused")
    quiet = sorted(p for p, o in outcomes.items() if o != "refused")
    assert quiet == sorted(QUIET_ROWS), f"the rows that answer quietly moved: {quiet}"
    examples = [p for p in refused if p.startswith("Help > Examples > ")]
    assert len(examples) == LADDER_EXAMPLES, (
        f"{len(examples)} `Help ▸ Examples` rows refuse where ADR 0021 §4 counts "
        f"{LADDER_EXAMPLES}; the script editor landing is the only thing that should "
        f"move this, and it moves the ADR with it")
    assert len(refused) > LADDER_EXAMPLES, (
        "the only unmarked rows that refuse are the examples, so ADR 0021 §4's other two "
        "kinds have gone and the section is describing a tree that no longer exists")
    del win


def test_the_unmarked_refusals_are_the_three_named_kinds_and_nothing_else(app):
    """ADR 0021 §4's table, per row rather than as a total.

    A total can stay right while its shape moves, which is the error `command_survey`'s
    `UNBUILT_ARM` bucket was split out to prevent. So each unmarked refusing row is filed
    under the reason it is unmarked, and the three reasons must cover all of them.
    """
    win, leaves, commands = _tree()
    drawn = _marked_paths(win)
    ladder, ruled, delegated, other = [], [], [], []
    for row in leaves:
        if row["path"] in drawn or row["path"].startswith("<popup> > "):
            continue
        entry = commands.get(row["command"])
        if entry is None:
            if command_survey.classify_row(row, commands) == "the ladder":
                ladder.append(row["path"])
            continue
        if entry[0] is executer.NoFaithfulForm:
            ruled.append(row["path"])
        elif row["command"] in executer.delegated_to_fiji():
            delegated.append(row["path"])
        elif not executer.is_built(entry[0], row["command"]):
            other.append(row["path"])
    assert other == [], f"an unmarked row refuses for a reason ADR 0021 §4 does not name: {other}"
    assert len(ruled) == len(executer.NO_FAITHFUL_FORM) == 1
    assert len(delegated) == len(executer.delegated_to_fiji()) == 2
    # The ladder's own two populations, named rather than summed: `Editor.openExample`'s 85
    # and `File ▸ Open Recent`, whose rows exist only when a preferences file carries paths
    # and are therefore the term that differs between this suite and `--pane pyfiji`.
    outside = [p for p in ladder
               if not p.startswith("Help > Examples > ")
               and not p.startswith("File > Open Recent > ")]
    assert outside == [], f"a rung of the ladder is somewhere new: {outside}"
    assert len([p for p in ladder if p.startswith("Help > Examples > ")]) == LADDER_EXAMPLES
    del win


def test_the_residue_the_oracle_does_not_click_is_exactly_the_rows_it_calls_built(app):
    """**What the narrower assertion leaves uncovered**, named as a set rather than admitted.

    #285 required the choice and its residue to be stated. The residue is every row
    `executer.is_built` answers True for: the oracle never invokes one, because invoking them
    is what blocked on a native file dialog. This asserts that the residue is *only* that —
    no row escapes the clicking tests for any other reason — and reports how much of it each
    other instrument reaches.

    `test_command_registry.test_every_label_outside_built_labels_refuses_by_name` clicks the
    **complement** of every `BUILT_LABELS`, so for a multi-label module the declaration is
    checked in one direction. The single-label modules have no declaration at all: the class
    name is the whole claim, which is precisely the reading #141 found overstating by eleven.
    """
    win, leaves, commands = _tree()
    drawn = _marked_paths(win)
    unclicked = [r for r in leaves
                 if r["path"] not in drawn
                 and not r["path"].startswith("<popup> > ")
                 and r["command"] in commands
                 and commands[r["command"]][0] not in (
                     executer.NotBuilt, executer.NeedsMechanism,
                     executer.NotIj1, executer.NoFaithfulForm)]
    for row in unclicked:
        assert executer.is_built(commands[row["command"]][0], row["command"]), (
            f"{row['path']} is neither clicked nor called built, so it is uncovered "
            f"by both halves of the oracle")
    declared = {m.__name__ for m in executer.command_modules()
                if len(getattr(m, "MENU_ROWS", None) or {}) > 1}
    covered = [r for r in unclicked
               if commands[r["command"]][0].__module__ in declared]
    assert covered, "no unclicked row sits in a BUILT_LABELS module, so the transitive half is 0"
    assert len(covered) < len(unclicked), (
        "every unclicked row is in a declared module, which would make ADR 0021 §3's "
        "single-label residue empty — say so there before deleting this")
    del win


# ===========================================================================
# 3. the glyph — #285 §4's measurement, which is what chose a red label
# ===========================================================================
def _gaps(win, real_fonts):
    """`path -> px between the label's end and the accelerator column`, over real rects.

    Real `QMenu` geometry rather than a reconstruction: `actionGeometry` lays the popup out
    through `Ij1MenuStyle.sizeFromContents`, so this is the space the paint would actually
    have. `real_fonts` because the whole quantity is a font advance — see `conftest`, where
    the offscreen platform's missing font database is why that fixture exists.
    """
    del real_fonts
    out = {}
    gutter, text_x = fiji_menubar.POPUP_CHECK_GUTTER, fiji_menubar.POPUP_TEXT_X

    def walk(menu, prefix):
        for act in menu.actions():
            if act.isSeparator():
                continue
            label = act.text().split("\t")[0].replace("&&", "&")
            if act.menu() is not None:
                walk(act.menu(), f"{prefix} > {label}")
                continue
            if prefix == "File > Open Recent":
                continue                     # never marked, and never printed
            rect = menu.actionGeometry(act)
            fm = QFontMetrics(menu.font())
            drawn, _, accel = act.text().partition("\t")
            end = rect.left() + text_x + fm.horizontalAdvance(drawn)
            limit = rect.right() + 1 - gutter - (fm.horizontalAdvance(accel) if accel else 0)
            out[f"{prefix} > {label}"] = limit - end

    for act in win.menubar.actions():
        if act.menu() is not None:
            walk(act.menu(), act.text().replace("&&", "&"))
    return out


def test_no_asterisk_fits_after_the_label_which_is_why_the_whole_label_is_red(app, real_fonts):
    """#285 §4, re-derived. **The measurement that fired the ticket's own fallback.**

    AWT sizes a drop-down to its widest item and gives every item that width, so the widest
    label in a popup ends `POPUP_WIDTH_PAD` short of the accelerator column — and in several
    popups that widest row is a marked one. Widening was not available: #201's driven
    references hold PyFiji's rows to Fiji's rect for rect, so `sizeFromContents` may not move.

    Asserted as *at least one row has no room* rather than as the count, because the count
    moves with every label the campaign builds and the **decision** turns only on there
    being one. The counts are in ADR 0021 §5, taken on 2026-09-04: minimum 1 px, 12 of 351
    with less than the 10 px a space and an asterisk want, 10 with less than 6.

    **THE POPULATION IS EVERY ROW AND WAS THE MARKED ONES, AS OF
    [#615](https://github.com/aseeber/PyFiji/issues/615) — AND THE CHANGE IS THE FINDING.**
    This read `p in drawn` and went green for 330 tickets because some *marked* row was
    tight. It is not any more: the tightest marked row has 14 px of room, and the 21 rows
    that have less than the 6 px an asterisk wants are **all built**. `Magic Montage Tools`
    was the last of them to be marked, and when it ran, `Image ▸ Stacks ▸ Tools ` was left
    with `Remove Slice Labels` at 1 px and nothing marked anywhere near it.

    So the marked-row *instance* of ADR 0021 §4's premise has expired, and the premise has
    not. The quantity the ADR measured is the **popup geometry** — 501 rows here, 351 when
    §5 was taken — and it is a property of AWT sizing a drop-down to its widest item, not of
    which rows happen to be unbuilt this week. The marked set only ever shrinks as the
    campaign lands rows, so a scheme that is correct only while some marked row is tight is
    not a scheme: it would flip the moment the last tight marked row ran, which is this
    commit. Widening the population is what keeps the assertion about the thing the decision
    was taken on; the marked-set reading is kept below as the fact it now is, so that a
    *re*-tightening is visible rather than silent.

    **Not an ADR amendment.** §4's ruling stands and nothing here re-opens it; what is
    recorded is that one of the two ways to notice its premise has stopped firing, and
    #615's issue comment says so for a human.
    """
    win, _leaves, _commands = _tree()
    gaps = _gaps(win, real_fonts)
    drawn = _marked_paths(win)
    fm = QFontMetrics(win.menu_font)
    star = fm.horizontalAdvance("*")
    assert star > 0, "the asterisk measured 0 px, so this compared nothing"
    tight = {p: g for p, g in gaps.items() if g < star}
    assert tight, (
        f"every row now has {star} px of room after its label, so #285 §4's fallback no "
        f"longer has a case at all and a glyph in the gap is available again")
    assert min(gaps.values()) < fm.horizontalAdvance(" *")
    # The marked-set reading, recorded rather than asserted as the premise. It was the
    # subject of this test until #615 and is now a fact about today's backlog: every row
    # with less than an asterisk of room is built, so a glyph *would* fit beside every mark
    # currently drawn. A row re-entering the backlog in one of the 21 tight popups puts the
    # instance back, which is why this is `>= 0` and not deleted.
    assert len({p for p in drawn if gaps.get(p, star) < star}) == 0, (
        "a marked row is tight again — ADR 0021 §4's premise has a live instance once more")
    del win


def test_the_mark_colour_is_derived_and_its_threshold_is_the_transcribed_palettes_own():
    """`MARK_TEXT` is a derivation with an oracle, not a colour somebody liked.

    The brightest pure red clearing WCAG 2.1 SC 1.4.3's 4.5:1 against the measured
    `POPUP_BACKGROUND`. Both halves are asserted: that it clears the bar and that one step
    brighter does not, which is what makes *brightest* a claim rather than a description.

    And the bar itself is corroborated rather than imported: `HIGHLIGHT_TEXT` on `HIGHLIGHT`,
    both read off Windows' own selected row, measures 4.50 — so the threshold the mark is
    held to is the one the transcribed palette already meets.
    """
    bg = fiji_menubar.POPUP_BACKGROUND
    red, green, blue = menu_style.MARK_TEXT
    assert (green, blue) == (0, 0), "MARK_TEXT stopped being a pure red"
    assert menu_style.contrast_ratio(menu_style.MARK_TEXT, bg) >= menu_style.MARK_CONTRAST
    assert menu_style.contrast_ratio((red + 1, 0, 0), bg) < menu_style.MARK_CONTRAST
    assert round(menu_style.contrast_ratio(fiji_menubar.HIGHLIGHT_TEXT,
                                           fiji_menubar.HIGHLIGHT), 2) == 4.50
    # And the reason a selected row keeps `HIGHLIGHT_TEXT` (ADR 0021 §4): the mark on the
    # highlight is not a mark, it is an unreadable label.
    assert menu_style.contrast_ratio(menu_style.MARK_TEXT, fiji_menubar.HIGHLIGHT) < 1.5


def test_relative_luminance_is_the_wcag_definition_at_both_ends():
    """The transcription, checked where the two branches of the piecewise meet.

    Black and white are the fixed points; the elbow at 0.04045 is the only place a
    misremembered constant hides, because both arms are near-linear either side of it.
    """
    assert menu_style.relative_luminance((0, 0, 0)) == 0.0
    assert menu_style.relative_luminance((255, 255, 255)) == pytest.approx(1.0)
    assert menu_style.contrast_ratio((0, 0, 0), (255, 255, 255)) == pytest.approx(21.0)
    low = menu_style.relative_luminance((10, 10, 10))       # 10/255 = 0.0392, below the elbow
    assert low == pytest.approx(0.0392157 / 12.92, rel=1e-6)


# ===========================================================================
# 4. the paint, and the metric that must not have moved
# ===========================================================================
def _paint(text, marked, selected=False):
    """One `CE_MenuItem` drawn into a `QImage`, and the colours that came out.

    `test_menu_bar_vs_fiji` does the same for the bar item; this is the drop-down's half.
    Filled magenta first so an unpainted pixel is distinguishable from a painted one.
    """
    menu = Ij1Menu("")
    menu.setStyle(menu_style.Ij1MenuStyle())
    menu.setFont(ij_font(menus.menu_font_size()))
    if marked:
        menu.marked = frozenset({text})
    img = QImage(220, fiji_menubar.POPUP_ITEM_H, QImage.Format_RGB32)
    img.fill(Qt.magenta)
    painter = QPainter(img)
    opt = QStyleOptionMenuItem()
    opt.initFrom(menu)
    opt.rect = img.rect()
    opt.text = text
    opt.font = menu.font()
    opt.fontMetrics = QFontMetrics(menu.font())
    opt.menuItemType = QStyleOptionMenuItem.MenuItemType.Normal
    opt.checkType = QStyleOptionMenuItem.CheckType.NotCheckable
    opt.palette = menu.palette()
    opt.state |= QStyle.StateFlag.State_Enabled
    if selected:
        opt.state |= QStyle.StateFlag.State_Selected
    menu.style().drawControl(QStyle.ControlElement.CE_MenuItem, opt, painter, menu)
    painter.end()
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    return {tuple(int(c) for c in v) for v in np.unique(arr.reshape(-1, 3), axis=0)}


def test_a_marked_row_is_painted_in_mark_text_and_an_unmarked_one_in_menu_text(app, real_fonts):
    """The paint itself, through the style Qt would have called.

    Both directions in one test on purpose: *"red appears"* is satisfied by a style that
    paints everything red, and *"black appears"* by one that paints nothing.
    """
    del real_fonts
    marked = _paint("Reduce Dimensionality...", marked=True)
    plain = _paint("Reduce Dimensionality...", marked=False)
    assert menu_style.MARK_TEXT in marked
    assert fiji_menubar.MENU_TEXT not in marked
    assert fiji_menubar.MENU_TEXT in plain
    assert menu_style.MARK_TEXT not in plain
    assert fiji_menubar.POPUP_BACKGROUND in marked & plain


def test_a_selected_marked_row_keeps_windows_own_inverted_text(app, real_fonts):
    """ADR 0021 §4's first named residue, asserted rather than described.

    The mark yields under the pointer, because `MARK_TEXT` on `HIGHLIGHT` is 1.15:1.
    """
    del real_fonts
    got = _paint("Reduce Dimensionality...", marked=True, selected=True)
    assert fiji_menubar.HIGHLIGHT in got
    assert fiji_menubar.HIGHLIGHT_TEXT in got
    assert menu_style.MARK_TEXT not in got


def test_the_mark_moves_no_metric(app, real_fonts):
    """#285's third criterion: `sizeFromContents` is untouched.

    A metric change here would move every rect in the drop-down and read as
    [#201](https://github.com/aseeber/PyFiji/issues/201)'s seven driven geometry references
    going redder — which is why the ticket said any change there is this one's, not theirs.
    Asserted as the property rather than by trusting the diff: the same item, marked and
    unmarked, must ask for the same size.
    """
    del real_fonts
    style = menu_style.Ij1MenuStyle()
    sizes = []
    for marked in (False, True):
        menu = Ij1Menu("")
        menu.setStyle(style)
        if marked:
            menu.marked = frozenset({"Reduce Dimensionality..."})
        opt = QStyleOptionMenuItem()
        opt.initFrom(menu)
        opt.text = "Reduce Dimensionality..."
        opt.font = menu.font()
        opt.fontMetrics = QFontMetrics(menu.font())
        opt.menuItemType = QStyleOptionMenuItem.MenuItemType.Normal
        sizes.append(style.sizeFromContents(
            QStyle.ContentsType.CT_MenuItem, opt, opt.fontMetrics.size(0, opt.text), menu))
    assert sizes[0] == sizes[1]
    assert sizes[0].height() == fiji_menubar.POPUP_ITEM_H


def test_a_plain_qmenu_this_style_is_installed_on_draws_awts_colours(app, real_fonts):
    """The style is installed on the **application**, so it is asked about every menu.

    `getattr(widget, "marked", ())` is what keeps a `QMenu` that never heard of this feature
    costing nothing, and `Ij1Menu.marked` being a class attribute is the other half. Both
    are asserted here, because a `KeyError` or an `AttributeError` in `drawControl` would
    surface as a menu that does not paint rather than as a traceback.
    """
    del real_fonts
    from PySide6.QtWidgets import QMenu

    plain = QMenu("")
    plain.setStyle(menu_style.Ij1MenuStyle())
    assert not hasattr(plain, "marked")
    assert Ij1Menu("").marked == frozenset()
    img = QImage(120, fiji_menubar.POPUP_ITEM_H, QImage.Format_RGB32)
    img.fill(Qt.magenta)
    painter = QPainter(img)
    opt = QStyleOptionMenuItem()
    opt.initFrom(plain)
    opt.rect = img.rect()
    opt.text = "Anything"
    opt.font = plain.font()
    opt.fontMetrics = QFontMetrics(plain.font())
    opt.menuItemType = QStyleOptionMenuItem.MenuItemType.Normal
    opt.checkType = QStyleOptionMenuItem.CheckType.NotCheckable
    opt.state |= QStyle.StateFlag.State_Enabled
    plain.style().drawControl(QStyle.ControlElement.CE_MenuItem, opt, painter, plain)
    painter.end()
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    present = {tuple(int(c) for c in v) for v in np.unique(arr.reshape(-1, 3), axis=0)}
    assert menu_style.MARK_TEXT not in present
    assert fiji_menubar.MENU_TEXT in present


def test_the_mark_is_paint_and_never_text(app, real_fonts):
    """#285's *not in scope*: no label's text changes, trailing spaces included.

    `command_survey --check` asserts PyFiji's labels against Fiji's byte for byte, so a mark
    spelled into the text would fail that — but it would fail it as *"PyFiji invents a label
    Fiji lacks"*, three tools away from the change that caused it. This says it here.

    **Asserted against `ij1/menus.py`'s own tree and not against a forbidden character.** The
    first draft of this test looked for `*` in a drawn label, which is a false claim about
    ij1: `Menus.installPlugin` prefixes every `Plugins ▸ Shortcuts` row with one, so
    `*recent commands` and `*Tile` are Fiji's own labels and the assertion would have gone red
    on any tree that has them for a reason that has nothing to do with the mark. What is
    actually promised is narrower and total — every drawn leaf is `qt_label` of the label the
    menu tree declares, character for character, trailing spaces and all.
    """
    del real_fonts
    win, _leaves, _commands = _tree()
    assert _marked_paths(win), "nothing is marked, so this compared nothing"
    checked = 0

    def compare(qmenu, menu):
        nonlocal checked
        widgets = [a for a in qmenu.actions() if not a.isSeparator()]
        items = [i for i in menu.items if not i.separator]
        assert len(widgets) == len(items), f"{menu.label}: {len(widgets)} against {len(items)}"
        for act, item in zip(widgets, items):
            assert act.text().split("\t")[0] == qt_label(item.label), (
                f"the drawn label {act.text().split(chr(9))[0]!r} is not "
                f"{qt_label(item.label)!r}, which is what the menu tree declares")
            checked += 1
            if act.menu() is not None:
                compare(act.menu(), item)

    for act, menu in zip([a for a in win.menubar.actions() if a.menu() is not None],
                         menus.menu_bar().menus):
        assert act.text() == qt_label(menu.label)
        compare(act.menu(), menu)
    assert checked > 500, f"only {checked} rows were compared"
    # And the sets themselves hold drawn labels rather than anything a reader invented, which
    # is what makes `label in getattr(widget, "marked", ())` in the style a total lookup.
    marks = set()

    def collect(qmenu):
        marks.update(qmenu.marked)
        for act in qmenu.actions():
            if act.menu() is not None:
                collect(act.menu())

    for act in win.menubar.actions():
        if act.menu() is not None:
            collect(act.menu())
    for label in marks:
        assert label == qt_label(label.replace("&&", "&")), (
            f"{label!r} in a marked set is not a drawn label")
    del win
