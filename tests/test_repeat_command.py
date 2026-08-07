"""`Process ▸ Repeat Command` — the map's last silent row, against Fiji's own resolutions.

Two references, written by one script in two JVMs: `docs/wayfinder/repeat-command-fiji.tsv`
is the team's install at `C:\\Utility\\Fiji.app` and `repeat-command-ij1.tsv` is stock ij1
under `jjs` with the same jar and none of Fiji's patches. Twelve resolution cases each, and
`tools/repeat_reference.js` is the instrument.

WHAT THE REFERENCE MEASURES, AND WHY IT IS A RESOLUTION RATHER THAN AN EFFECT
============================================================================
An `ij.CommandListener` runs at the top of `Executer.run` (`:57-62`), is handed the command
about to be dispatched, and can **cancel** it by returning null. So the probe reads what a
click resolves to and nothing happens: no image opens, no dialog blocks, and the
`IJ.error("Unrecognized command: …")` that `IJ.run("Repeat Command")` would otherwise raise
on a live instance — a modal dialog with no operator behind it — never opens.

This file reproduces that shape rather than a different one: `_resolved` stubs
`Executer._run_reporting`, so the constructor's branch runs and the thread body does not.
The instrument and the assertion therefore ask the same question, which is the point — a
test that ran the command would be measuring PyFiji's commands and not its dispatch.

THE THING THE TICKET WAS WRONG ABOUT
====================================
[#113](https://github.com/aseeber/PyFiji/issues/113) asked for the `repeatingCommand` rung
of `Executer.runCommand`'s ladder — `tools/command_survey.py`, `ij1/executer.py`'s
`else_branch` and the ticket all said that rung is what answers the row, and therefore that
the row needed a macro interpreter. The row is answered by the **click constructor**
(`Executer.java:37-44`), which swaps the label for `previousCommand` before `runCommand` is
reached at all. `test_the_click_repeats_a_label_through_the_table_and_not_the_ladder` is the
one that separates the two, and `test_the_ladders_rung_is_the_editors_case_and_only_that` is
the one that says what the rung really is for.

Tiered per ADR 0017 §6: §1-§5 are unconditional (the rule, and the reference is committed),
§6 is the fixture tier's claim that none of this reads an install at all, and §7 points at
`C:\\Utility\\Fiji.app` and skips saying why when it is absent.
"""

from __future__ import annotations

import csv
import pathlib

import pytest

from pyfiji.ij1 import executer

REPO = pathlib.Path(__file__).resolve().parent.parent
WAYFINDER = REPO / "docs" / "wayfinder"
FIJI_APP = pathlib.Path(r"C:\Utility\Fiji.app")

#: The control label the reference uses: nothing in either tree can claim it, so when it
#: comes back out of the repeat slot it can only have been put there by the constructor.
PROBE = "PyFiji 113 probe no such command"
#: What the Script Editor's *Assign to Repeat Command* stores — macro **source**, not a
#: label (`Editor.java:792`).
MACRO_TEXT = 'print("PyFiji 113");'

#: How many resolution cases each reference holds, and how many env readings.
CASES, ENV_READINGS = 13, 17

#: The three cells the two flavours are allowed to differ in, and every one of them is a
#: construction difference rather than a behaviour difference. Named here so that a
#: **fourth** difference fails rather than being absorbed as noise.
FLAVOUR_DIFFERENCES = {
    # Fiji's `Fiji_Plugins-3.1.3.jar` supplies the row; stock ij1 has no entry for it.
    ('Menus.getCommands().get("Repeat a Recent Command")',),
    # `fiji.util.Recent_Commands` installs a CommandListener at startup; stock ij1 has none.
    ("listeners before ours",),
    # Only the Fiji pass has an ImageJ instance to dispatch a real ActionEvent through.
    ("M_witness",),
}


def _rows(name):
    with open(WAYFINDER / name, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh, delimiter="\t"))


@pytest.fixture
def reference():
    """The Fiji pass — ADR 0001's fidelity target, so this is the one the rule is asserted
    against and the stock pass is the corroboration."""
    return _rows("repeat-command-fiji.tsv")


@pytest.fixture(autouse=True)
def empty_slot():
    """The state a fresh session has, before and after every test.

    `previousCommand` is a **static** (`Executer.java:19`), so it leaks between tests the
    way `Undo`'s buffer does — and `tools/undo_reference.js` records what that costs: a case
    that reads the previous case's state measures the wrong thing and looks fine. ij1 has no
    `reset`; `setAsRepeatCommand(null)` is the whole idiom, which is why that function is
    public here.
    """
    executer.set_as_repeat_command(None)
    yield
    executer.set_as_repeat_command(None)


def _resolved(asked, door="IJ.doCommand", monkeypatch=None):
    """What PyFiji resolves `asked` to at that door, without running anything.

    Returns `(resolved, slot)` — the command the dispatch would have run (`None` where the
    reference reads `NO LISTENER FIRE`, since a null command returns at `:55-56` before the
    listeners) and the repeat slot afterwards.
    """
    ex = executer.Executer(asked)
    if door == "IJ.run":
        # `IJ.java:325` — the single-argument constructor. No branch, no recording, and so
        # nothing to drive: the resolution is what `__init__` set.
        return ex.command, executer.get_command()
    monkeypatch.setattr(executer.Executer, "_run_reporting", lambda self: None)
    ex.start().join(5)
    return ex.command, executer.get_command()


# ---------------------------------------------------------------------------
# 1. Every case in the reference, reproduced
# ---------------------------------------------------------------------------

def test_every_resolution_the_reference_measured_is_the_one_pyfiji_reaches(
        reference, monkeypatch):
    """The whole table, row by row, and it is the assertion the rest of this file explains.

    Driven off the file rather than off a list here, so a re-measured reference cannot
    quietly stop being what the code reproduces. `M_witness` is `ImageJ.actionPerformed`
    in the reference and `do_command` here **because that is the finding**: ij1's real click
    path reaches the same constructor as `IJ.doCommand` (`ImageJ.java:383` against
    `IJ.java:288`), which is what the witness case was measured to establish.
    """
    assert len(reference) == CASES
    for case in reference:
        if case["case"] == "L_macro_text":
            executer.set_as_repeat_command(MACRO_TEXT)
        elif case["previous_before"] == PROBE:
            executer.set_as_repeat_command(PROBE)
        else:
            executer.set_as_repeat_command(
                None if case["previous_before"] in ("", "null") else case["previous_before"])
        door = "IJ.run" if case["door"] == "IJ.run" else "IJ.doCommand"
        got, slot = _resolved(case["asked"], door, monkeypatch)
        want = case["resolved"]
        expected = None if want in ("NO LISTENER FIRE", "NO IJ INSTANCE") else want
        assert got == expected, f"{case['case']}: {case['asked']!r} resolved to {got!r}"
        assert slot == (None if case["previous_after"] == "null"
                        else case["previous_after"]), case["case"]


def test_the_reference_says_as_read_everywhere_so_the_source_and_the_jvm_agree(reference):
    """Not a tautology: `expected` in the reference is the **source read** taken before the
    launch, and `verdict` is the JVM's answer against it. A `DIVERGES` anywhere would mean
    the transcription this file asserts was written against a misreading, so the file is
    worth asserting as a whole and not only case by case."""
    assert [r["verdict"] for r in reference] == ["AS READ"] * CASES
    env = _rows("repeat-command-env-fiji.tsv")
    assert len(env) == ENV_READINGS
    assert {r["verdict"] for r in env} == {"AS READ", ""}


def test_the_two_flavours_differ_in_exactly_three_named_cells(reference):
    """**Fiji changes nothing about the repeat mechanism**, which is worth a test because
    Fiji owns the class behind the row's twin and could plausibly have patched it.

    Both passes come from one script, so the comparison is of two JVMs and not of two
    scripts. Every resolution agrees to the character; the differences are the row Fiji
    supplies, the listener Fiji installs, and the instance a headless JVM lacks."""
    ij1 = _rows("repeat-command-ij1.tsv")
    differing = {(a["case"],) for a, b in zip(reference, ij1) if a != b}
    env_a, env_b = _rows("repeat-command-env-fiji.tsv"), _rows("repeat-command-env-ij1.tsv")
    differing |= {(a["what"],) for a, b in zip(env_a, env_b) if a != b}
    assert differing == FLAVOUR_DIFFERENCES


# ---------------------------------------------------------------------------
# 2. The constructor, not the ladder
# ---------------------------------------------------------------------------

def test_the_click_repeats_a_label_through_the_table_and_not_the_ladder(monkeypatch):
    """`:38` — `command = previousCommand`, so what runs is the previous **label** and the
    dispatch is the ordinary table lookup. No interpreter is anywhere in this path, which is
    the finding the ticket's own framing denied."""
    executer.set_as_repeat_command("Colors...")
    got, _ = _resolved("Repeat Command", monkeypatch=monkeypatch)
    assert got == "Colors..."


def test_a_repeat_with_nothing_to_repeat_runs_nothing_at_all(monkeypatch):
    """`:55-56` — `if (command==null) return;`, ahead of the listeners, the recorder and
    every lookup. Fiji is silent here too (case `A_fresh`), which is what makes the row
    *wired but empty* rather than unwired.

    **Ahead of every lookup** is the half a `return None` alone would not pin, so the four
    rungs are made to raise: without the guard a null command falls into `else_branch` and
    asks them, and `is_macro_command(None)` answering falsely would look like this test
    passing."""
    from pyfiji.ij1 import macro_installer

    def boom(*_a, **_k):
        raise AssertionError("a null command reached the ladder")

    got, _ = _resolved("Repeat Command", monkeypatch=monkeypatch)
    assert got is None
    monkeypatch.setattr(macro_installer, "is_macro_command", boom)
    monkeypatch.setattr(executer, "lut_exists", boom)
    monkeypatch.setattr(executer, "is_recent_path", boom)
    monkeypatch.setattr(executer, "is_example", boom)
    assert executer.Executer(None).run() is None


def test_the_flag_travels_from_the_constructor_to_the_ladders_rung(monkeypatch):
    """`repeatingCommand` is the only thing the constructor hands `runCommand` besides the
    command itself (`:25`, `:40`, `:176`), and it is what makes the same unanswerable string
    a macro to run rather than an unrecognised command to complain about.

    Driven through `start` and then `run` by hand, because the threaded path reports a
    shortfall rather than raising it (`_run_reporting`) — so the exception a test can see is
    only visible to a caller ij1 also has."""
    from pyfiji.ij1.image_converter import NotTranscribed

    executer.set_as_repeat_command(MACRO_TEXT)
    monkeypatch.setattr(executer.Executer, "_run_reporting", lambda self: None)
    ex = executer.Executer("Repeat Command")
    ex.start().join(5)
    assert (ex.command, ex.repeating_command) == (MACRO_TEXT, True)
    with pytest.raises(NotTranscribed, match="macro interpreter"):
        ex.run()

    plain = executer.Executer(MACRO_TEXT)
    plain.start().join(5)
    assert plain.repeating_command is False
    assert plain.run() is None


def test_repeating_does_not_move_the_slot_so_it_is_idempotent(monkeypatch):
    """The `if`-arm at `:37-40` never writes `previousCommand` — only the `else` does. So a
    second repeat repeats the same command rather than repeating the repeat."""
    executer.set_as_repeat_command("Colors...")
    for _ in range(3):
        got, slot = _resolved("Repeat Command", monkeypatch=monkeypatch)
        assert (got, slot) == ("Colors...", "Colors...")


def test_the_ladders_rung_is_the_editors_case_and_only_that():
    """`:176-177` — `if (repeatingCommand) IJ.runMacro(previousCommand)`.

    Reached when the slot holds something no table entry and no rung above can answer, and
    the only thing that puts such a value there is the Script Editor's *Assign to Repeat
    Command* (`Editor.java:792`, `setAsRepeatCommand`'s one ij1 caller). So the rung's gap
    is the macro interpreter, and it is the gap of **one arm of one row** rather than the
    reason the row was silent for 46 tickets."""
    from pyfiji.ij1.image_converter import NotTranscribed

    assert executer.LADDER_GAPS["repeat"] == "macro interpreter"
    # Without the flag the same text falls off the end of the ladder — ij1's
    # `IJ.error("Unrecognized command: …")`, which PyFiji has nothing to say for yet.
    assert executer.else_branch(MACRO_TEXT, repeating=False) is None
    with pytest.raises(NotTranscribed, match="macro interpreter"):
        executer.else_branch(MACRO_TEXT, repeating=True)


def test_the_rung_is_below_all_four_of_70s_so_a_label_a_rung_claims_goes_there_first(
        monkeypatch):
    """The order is load-bearing, and this is the repeat's end of the claim
    `tests/test_menus.py` makes for the other four: a slot value a rung above can answer is
    answered **there** even when `repeating` is set, because ij1 asks that first.

    Driven through the rung's own predicate rather than through a real macro name, because
    which names exist is a property of the install and the ordering is not.

    **And the message cannot be the assertion here**, which is the one subtle thing in this
    file: rung 1's gap and the repeat rung's gap are the *same sentence* — both want the
    macro interpreter — so a repeat rung that ran first would refuse in identical words. What
    separates them is whether the rungs *between* the two are consulted at all, so
    `lut_exists` is made to record and rung 1 winning means it is never asked. A mutation
    pass is what found that: `is_macro_command(cmd) and not repeating` survived a version of
    this test that only matched on the message."""
    from pyfiji.ij1 import macro_installer
    from pyfiji.ij1.image_converter import NotTranscribed

    asked = []
    monkeypatch.setattr(macro_installer, "is_macro_command", lambda cmd: True)
    monkeypatch.setattr(executer, "lut_exists", lambda name: asked.append(name) or False)
    with pytest.raises(NotTranscribed, match="macro interpreter"):
        executer.else_branch("Save As JPEG... [j]", repeating=True)
    assert asked == [], "rung 1 answered, so no rung below it should have been asked"

    monkeypatch.setattr(macro_installer, "is_macro_command", lambda cmd: False)
    monkeypatch.setattr(executer, "lut_exists", lambda name: True)
    with pytest.raises(NotTranscribed, match="LUT loader"):
        executer.else_branch("Fire", repeating=True)


# ---------------------------------------------------------------------------
# 3. The prefix, and the row it captures
# ---------------------------------------------------------------------------

def test_the_test_is_a_prefix_and_it_captures_fijis_own_recent_commands_row(monkeypatch):
    """`cmd.startsWith("Repeat")`, `:37` — measured as case `E_recent_prefix`.

    `Plugins ▸ Utilities ▸ Repeat a Recent Command` therefore repeats, and **Fiji's own
    Recent Commands dialog is unreachable from its own menu row**. The row keeps its
    `NotIj1` registration because ij1 keeps its table entry and `IJ.run` still reaches it:
    the entry is dead to the click, not deleted."""
    executer.set_as_repeat_command("Colors...")
    got, _ = _resolved("Repeat a Recent Command", monkeypatch=monkeypatch)
    assert got == "Colors..."


def test_a_bare_repeat_takes_the_branch_and_a_lowercase_one_does_not(monkeypatch):
    """Both boundaries of the same test, both measured (`F_prefix_bare`, `G_prefix_case`).
    The second is the one worth having: `repeat command` is an ordinary unknown label, and
    is **recorded** as the thing to repeat even though clicking it would end in
    `IJ.error`."""
    executer.set_as_repeat_command("Colors...")
    assert _resolved("Repeat", monkeypatch=monkeypatch)[0] == "Colors..."
    got, slot = _resolved("repeat command", monkeypatch=monkeypatch)
    assert (got, slot) == ("repeat command", "repeat command")


def test_one_predicate_serves_all_three_call_sites():
    """`is_repeat` exists so that the branch, the answer and the survey's classification
    cannot drift apart — #114's mutation pass spent five rounds on exactly this shape, where
    a duplicated three-way test let the mutant land on the copy the suite never reaches."""
    assert [executer.is_repeat(c) for c in
            ("Repeat Command", "Repeat a Recent Command", "Repeat", "repeat command",
             "Reslice [/]...", None)] == [True, True, True, False, False, False]


# ---------------------------------------------------------------------------
# 4. The slot records clicks, and two labels never enter it
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("excluded", ["Undo", "Close"])
def test_undo_and_close_never_become_the_thing_to_repeat(excluded, monkeypatch):
    """`:43` — `if (!(cmd.equals("Undo")||cmd.equals("Close"))) previousCommand = cmd;`.

    Both are exact matches and not prefixes, so `Close All` **does** enter the slot. That
    asymmetry is ij1's and is asserted rather than tidied."""
    executer.set_as_repeat_command(PROBE)
    got, slot = _resolved(excluded, monkeypatch=monkeypatch)
    assert (got, slot) == (excluded, PROBE)
    _, slot = _resolved("Close All", monkeypatch=monkeypatch)
    assert slot == "Close All"


def test_the_slot_is_a_record_of_clicks_so_a_macro_cannot_change_what_repeats(monkeypatch):
    """Cases `J_run_repeat` and `K_run_plain`, and the sharpest thing the two doors
    disagree about. `IJ.run` reaches the single-argument constructor (`IJ.java:325`), which
    has no branch and no recording — so a macro can neither repeat nor be repeated."""
    executer.set_as_repeat_command(PROBE)
    assert _resolved("Colors...", "IJ.run", monkeypatch)[1] == PROBE
    assert _resolved("Repeat Command", "IJ.run", monkeypatch) == ("Repeat Command", PROBE)


def test_the_thread_is_named_for_the_label_asked_not_the_one_resolved_to(monkeypatch):
    """`new Thread(this, cmd)` at `:47` is handed `cmd`, which at that point is the label the
    click carried — not `command`, which the branch above may already have replaced. A
    transcription that named the thread `self.command` would name every repeat after its
    victim, and would name a repeat with an empty slot `None`."""
    executer.set_as_repeat_command("Colors...")
    monkeypatch.setattr(executer.Executer, "_run_reporting", lambda self: None)
    ex = executer.Executer("Repeat Command")
    thread = ex.start()
    thread.join(5)
    assert thread.name == "Repeat Command"
    assert ex.command == "Colors..."


# ---------------------------------------------------------------------------
# 5. The row under the survey's partition
# ---------------------------------------------------------------------------

def test_both_repeat_rows_answer_a_click_and_the_predicate_asks_the_prefix_first():
    """`executer.answers` is the silent-row ratchet's predicate, and the order in it is the
    finding: asking the table first would agree on `Repeat Command` and disagree on `Repeat
    a Recent Command`, whose entry a click never looks at."""
    assert executer.answers("Repeat Command")
    assert executer.answers("Repeat a Recent Command")
    assert not executer.answers("repeat command")


def test_the_partition_has_a_bucket_for_the_slot_and_the_ratchet_is_zero():
    """`tools/command_survey.py`'s two literals, asserted here so that lowering the ratchet
    is a change a test sees. Nine buckets because the repeat is answered **before** the
    table and so cannot be a kind of table hit."""
    survey = _survey()
    assert survey.SILENT_ROW_RATCHET == 0
    assert "the repeat slot" in survey.PARTITION
    assert survey.PARTITION.index("the repeat slot") < survey.PARTITION.index("the ladder")


def test_the_slot_bucket_is_asked_before_the_table_so_the_fiji_row_lands_in_it():
    """`classify_row`, over two synthetic rows: one with no table entry and one with the
    `NotIj1` entry Fiji's jar supplies. Both are `the repeat slot`, and the second is the
    one that could only be got wrong."""
    survey = _survey()
    commands = {"Repeat a Recent Command": (type("NotIj1", (), {}), None)}
    for label in ("Repeat Command", "Repeat a Recent Command"):
        row = {"path": f"Process > {label}", "command": label, "registered": True}
        assert survey.classify_row(row, commands) == "the repeat slot"


def test_a_popup_row_cannot_take_the_repeat_branch_however_it_is_labelled():
    """`<popup>` rows reach `MacroInstaller.actionPerformed` with no `Executer` in the path,
    so the surface test stays ahead of the repeat test in `classify_row` even though
    `Executer`'s own first act is the prefix."""
    survey = _survey()
    row = {"path": "<popup> > Repeat Command", "command": "Repeat Command",
           "registered": True}
    assert survey.classify_row(row, {}) == "the popup installer's"


def _survey():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "_command_survey_for_repeat", REPO / "tools" / "command_survey.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# 6. The fixture tier — none of this reads an install
# ---------------------------------------------------------------------------

def test_the_repeat_slot_needs_no_install_at_all(monkeypatch):
    """ADR 0017 §6's middle tier has nothing to add here, and saying so is the assertion:
    the slot is one module-level name and the branch is four lines, so unlike every other
    rung of the ladder — macros, LUTs, recent paths, examples, each of which reads a folder
    or a preferences file — this row's answer is the same on a machine with no Fiji.

    Which is also why it could be built at all: the map's floor is install-independent, and
    a row whose mechanism needed the install could not have been the last one closed.

    Asserted by **breaking every rung that does read one**: each of the four is made to
    raise, and a repeat still resolves — so the repeat path demonstrably consults none of
    them. A test that merely called the branch with no install would have passed for a
    machine with one."""
    from pyfiji.ij1 import macro_installer

    def boom(*_a, **_k):
        raise AssertionError("the repeat path read an install-backed rung")

    monkeypatch.setattr(macro_installer, "is_macro_command", boom)
    monkeypatch.setattr(executer, "lut_exists", boom)
    monkeypatch.setattr(executer, "is_recent_path", boom)
    monkeypatch.setattr(executer, "is_example", boom)
    executer.set_as_repeat_command("Colors...")
    got, _ = _resolved("Repeat Command", monkeypatch=monkeypatch)
    assert got == "Colors..."
    assert executer.answers("Repeat Command")


# ---------------------------------------------------------------------------
# 7. This desktop — skips and says why
# ---------------------------------------------------------------------------

def test_the_two_repeat_rows_are_where_fiji_puts_them_and_nowhere_else():
    """Tier 3: the prefix is a claim about **this tree**, and a second row starting with
    `Repeat` is what makes it interesting. If Fiji ever grew a third, the census would move
    and this test is what would say so."""
    ref = WAYFINDER / "command-inventory.tsv"
    if not FIJI_APP.exists():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6")
    with open(ref, encoding="utf-8", newline="") as fh:
        paths = [r["path"] for r in csv.DictReader(fh, delimiter="\t")
                 if executer.is_repeat(r["label"])]
    assert paths == ["Process > Repeat Command",
                     "Plugins > Utilities > Repeat a Recent Command"]


def test_the_fiji_row_is_registered_off_the_install_and_still_lands_in_the_slot():
    """Tier 3, and the ticket's second finding at the size it actually holds.

    `Repeat a Recent Command` is a **jar** row, so it is in no table until an install is
    read — which is why the registration cannot be asserted at tier 1. With the install
    read it is there, its entry is Fiji's own class, and `classify_row` still files it under
    `the repeat slot`, because a click never reaches the entry. Both halves in one test on
    purpose: either alone is consistent with the other being wrong."""
    from pyfiji.ij1 import menus, prefs

    if not FIJI_APP.is_dir():
        pytest.skip(f"no install at {FIJI_APP} — tier 3 of ADR 0017 §6, and a jar row is "
                    f"a fact about the machine")
    prefs.reset()
    prefs.set_home_dir(str(FIJI_APP))
    try:
        entry = menus.get_commands().get("Repeat a Recent Command")
        assert entry == "fiji.util.Recent_Commands"
        row = {"path": "Plugins > Utilities > Repeat a Recent Command",
               "command": "Repeat a Recent Command", "registered": True}
        survey = _survey()
        assert survey.classify_row(row, {"Repeat a Recent Command": (type("NotIj1", (), {}),
                                                                     None)}) \
            == "the repeat slot"
    finally:
        prefs.reset()
