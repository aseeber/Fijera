"""The fourth refusal class, and the scope floor beneath it — [#151](
https://github.com/aseeber/PyFiji/issues/151).

`NoFaithfulForm` is [ADR 0018](../docs/adr/0018-refusal-classes.md)'s fourth class and the
first whose membership is **authored** rather than derived. The other three are decided by a
property something can be asked at run time — is the class transcribed, is the entry's
namespace `ij.`, is a mechanism the honest name — so nothing has to be typed per row.
No run-time-checkable property separates `Help ▸ Update ImageJ...` from the other 435
ij1-backed leaves; *"PyFiji is not a JVM"* is true of every one of them. So the population is
a table somebody wrote, and a table somebody wrote is a table that grows by accident.

WHAT THIS FILE IS FOR, THEN
===========================
Two assertions carry the weight and the rest support them:

* **the ruled population and the table are the same set** — a row cannot become permanently
  out of scope by any route except an author adding it to `NO_FAITHFUL_FORM`, and an entry
  that stops matching a row fails rather than sitting there;
* **the scope floor is derived** — the two rows Fiji retargets to `sc.fiji.compat` leave the
  backlog because `kind_of` says they are not ij1's, not because anybody listed them.

The second is the half #151's title calls the scope floor, and it needed a defect fixed to be
true: PyFiji's registry answered both rows in **ij1's** name, because the refusal was
registered at import from ij1's props table and `MenuRefresher.overrideCommands` retargeted
the table afterwards. `tests/test_fiji_hooks.py` holds that half; this file holds the
arithmetic it makes honest.
"""
from __future__ import annotations

import pathlib
import sys

import pytest

from pyfiji.ij1 import executer, menus, prefs
from pyfiji.ij1.shortfall import NotTranscribed

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

#: The one row, spelled once. Every test below that needs the label reads it from
#: `NO_FAITHFUL_FORM` instead — a second spelling of the population is the drift the whole
#: file is about — but the *identity* of the row is this ticket's finding and is asserted.
THE_RULED_ROW = "Update ImageJ..."


# ---------------------------------------------------------------------------
# 1. the class, and the promise its sentence makes
# ---------------------------------------------------------------------------
def test_the_ruling_is_raised_as_the_one_exception_every_refusal_raises():
    """`NotTranscribed`, like the other three — `Executer.run` re-raises by identity.

    A class outside that hierarchy would be logged as an ij1 exception report rather than
    reported as PyFiji's own shortfall, which is what #102 measured for six raise sites.
    """
    with pytest.raises(NotTranscribed):
        executer.NoFaithfulForm().run("some ruling")


def test_the_sentence_names_the_ruling_and_promises_no_ticket():
    """The **promise** is what separates the four classes, and this one's is *"never"*.

    `NotBuilt` says *"wait for a ticket"*, `NeedsMechanism` says *"wait for a mechanism"* —
    its sentence ends in `yet` — and `NotIj1` says *"stop waiting, the class is not ours"*.
    This says *"stop waiting, and the row is ours"*, so the sentence must carry no word that
    reads as a schedule. Asserted rather than reviewed, because `yet` is one keystroke.
    """
    with pytest.raises(NotTranscribed) as caught:
        executer.NoFaithfulForm().run("a ruling about a jar")
    said = str(caught.value)
    assert "a ruling about a jar" in said
    assert "yet" not in said.split(), said


def test_the_two_sentences_a_user_reads_make_this_classs_promise_and_not_the_others():
    """`report_shortfall` says *"Not built yet"* for every other refusal, and it would contradict
    this class in four words.

    **The sentences are the class**, so this is not a wording test. The whole reason
    `NoFaithfulForm` exists rather than `NotBuilt` is the promise, and the status bar is where a
    user meets it — a row that will never be built told to wait is the #76 defect delivered
    through the UI instead of through a table. A mutation pass caught this untested: deleting the
    branch left every other assertion in this file green.

    The log line drops *"is not transcribed"* for the same reason — the row is not waiting to be.
    """
    from pyfiji.ij1.ij import IJ

    IJ.logs.clear()
    IJ.statuses.clear()
    ruling = executer.NO_FAITHFUL_FORM[THE_RULED_ROW]
    executer.report_shortfall(THE_RULED_ROW, NotTranscribed(f"no faithful form: {ruling}"))
    assert IJ.statuses[-1] == f"No faithful form: {THE_RULED_ROW}"
    assert "Not built yet" not in IJ.statuses[-1]
    assert "is not transcribed" not in IJ.logs[-1]
    assert ruling in IJ.logs[-1]


def test_a_row_that_waits_for_a_ticket_still_gets_the_other_sentence():
    """The control, and without it the test above passes on a `report_shortfall` that says
    *"No faithful form"* about **everything**.

    `Help ▸ Refresh Menus` is the sibling arm of the same ij1 class and is ordinary `NotBuilt`, so
    it is the cheapest row that must still be told to wait.
    """
    from pyfiji.ij1.ij import IJ

    IJ.logs.clear()
    IJ.statuses.clear()
    executer.report_shortfall("Refresh Menus", NotTranscribed("ij1 answers this row with x"))
    assert IJ.statuses[-1] == "Not built yet: Refresh Menus"
    assert "is not transcribed" in IJ.logs[-1]


def test_the_four_classes_are_the_refusal_set_in_both_spellings():
    """`executer.REFUSALS` holds the classes and `command_survey.REFUSALS` their names.

    The pair is already asserted in `tests/test_plugins.py`; what is asserted here is that
    the fourth class is *in* both, because a refusal missing from the tool's tuple reads as a
    **built** row — `is_built` tests that tuple first, so the failure would be a row claiming
    to work rather than an error.
    """
    assert executer.NoFaithfulForm in executer.REFUSALS
    assert "NoFaithfulForm" in cs.REFUSALS
    assert not cs.is_built(executer.NoFaithfulForm, THE_RULED_ROW)


# ---------------------------------------------------------------------------
# 2. the population — one row, and the two assertions that keep it one
# ---------------------------------------------------------------------------
def test_the_ruled_population_is_one_row_and_it_is_the_updater():
    """#151 named `Edit ▸ Options ▸ Compiler...` and `Plugins ▸ Macros ▸ Edit...` and
    neither is here, which is the ticket's own premise measured and inverted.

    `ij.plugin.Compiler.run` has three arms (`Compiler.java:31-41`) and only the third
    reaches `javax.tools`: `options` opens a `GenericDialog`, `edit` opens the Script Editor,
    and the arm that compiles belongs to `Plugins ▸ Compile and Run...` — which this install
    retargets away from ij1 entirely, so it is not one of the 436 and is the *scope floor*
    rather than a refusal. What is left is one row.
    """
    assert list(executer.NO_FAITHFUL_FORM) == [THE_RULED_ROW]


def test_every_ruled_label_is_a_row_the_tree_actually_draws():
    """A ruling about a row that does not exist is unfalsifiable — ADR 0014's fifteenth
    caution, and the direction an authored table fails in.

    The live half of this — that no row reaches `NoFaithfulForm` by any route *except* this
    table — is `report_ruled_rows` in `tools/command_survey.py`, asserted over the walked
    tree by `--check` and exercised under a planted defect below. What is asserted here is the
    cheap converse: the label is in the command table PyFiji ships, so the entry is about
    something.
    """
    table = menus.get_commands()
    for label in executer.NO_FAITHFUL_FORM:
        assert label in table, label


def test_the_updater_answers_the_ruling_at_the_vendored_floor():
    """No install needed: the row is ij1's own, out of the vendored props table.

    ADR 0017's cheapest tier is the right one here *because* the row is ij1's — which is
    also the argument for the class existing at all. A row that needed an install to appear
    would be the scope floor's business instead.
    """
    factory, arg = executer.COMMANDS[THE_RULED_ROW]
    assert factory is executer.NoFaithfulForm
    assert arg == executer.NO_FAITHFUL_FORM[THE_RULED_ROW]


def test_the_sibling_arm_of_the_same_class_is_not_ruled():
    """`Help ▸ Refresh Menus` is `ij.plugin.ImageJ_Updater("menus")` — the same file, and
    **buildable**: the arm calls `Menus.updateImageJMenus()` and touches no jar.

    The pair is the reason the ruling is per **row** and not per class. A class-shaped ruling
    would take this row with it and promise *never* to something PyFiji can transcribe today,
    which is the #76 defect in the opposite direction.
    """
    factory, arg = executer.COMMANDS["Refresh Menus"]
    assert factory is executer.NotBuilt
    assert arg == 'ij.plugin.ImageJ_Updater("menus")'
    assert "Refresh Menus" not in executer.NO_FAITHFUL_FORM


# ---------------------------------------------------------------------------
# 3. the arithmetic — the bucket is in the partition and out of the backlog
# ---------------------------------------------------------------------------
def test_the_bucket_is_in_the_partition_and_outside_the_backlog():
    """The #151 decision, as two tuple memberships.

    `is_built` calls every refusal unbuilt, so #147's precedent is that a refused row changes
    bucket *inside* the backlog. This is the first refusal that leaves it, and the reason is
    what the backlog **means**: rows still to build. A row nothing will ever build is not a
    queue item, and leaving it in would put a line in `--pane tickets` that no ticket can
    take. So the partition — which is *"what a click reaches"* — keeps it, and the backlog
    does not.
    """
    assert "NoFaithfulForm" in cs.PARTITION
    assert "NoFaithfulForm" not in cs.BACKLOG


def test_the_backlog_is_a_slice_of_the_partition_and_this_bucket_is_the_one_left_out():
    """`BACKLOG` must stay a *subset* of `PARTITION`, or the backlog stops being a slice of
    it and becomes a second opinion about the same rows.

    `backlog_rows` filters on `BACKLOG` and `report_backlog` asserts the two agree, so the
    property that makes #151's arithmetic safe is this containment plus the one exclusion —
    spelled as a set difference rather than as `363` or `360`, which is `CONTEXT.md`'s
    thirty-second caution: a count belongs in the tool that derives it.
    """
    assert set(cs.BACKLOG) < set(cs.PARTITION)
    assert set(cs.PARTITION) - set(cs.BACKLOG) >= {"NoFaithfulForm"}


# ---------------------------------------------------------------------------
# 4. the scope floor — derived from `kind_of`, not from a list
# ---------------------------------------------------------------------------
#: The two rows `MenuRefresher.overrideCommands` retargets, measured in
#: `command-inventory.tsv`: `IJ_Props.txt` gives both an `ij.plugin.*` class and the running
#: instance's command table holds Fiji's `sc.fiji.compat.*` instead. Named here only so the
#: assertions can *read* them back off the derived predicate — see the test below.
THE_RETARGETED_ROWS = ("Compile and Run...", "Memory & Threads...")


def test_the_floor_is_a_predicate_and_these_two_rows_fall_through_it():
    """`kind_of` already answers *"is there ij1 source behind this row"*, and the floor is
    that question asked of the backlog.

    The two rows are named in this file only to assert that the *derived* predicate finds
    them: `pane_origin` has counted them as `Fiji plugin class` since #72 while the backlog
    counted them as work, which is one number contradicting another in the same tool.
    """
    inventory = {r["label"]: r for r in cs.leaves()}
    for label in THE_RETARGETED_ROWS:
        assert cs.kind_of(inventory[label]) not in cs.IJ1_KINDS, label
        assert inventory[label]["klass"].startswith("sc.fiji.compat."), label


def _row(path, label, command=None):
    """One walked row, the four keys `classify_row` and `backlog_rows` read.

    Synthetic rather than walked: `pyfiji_rows` memoises a whole `MainWindow` behind a
    `prefs.load()` that may run once per process, and the claims below are about the two
    queries rather than about the tree. `tests/test_menus.py` owns the walked tier.
    """
    return {"path": path, "label": label, "kind": "leaf", "registered": True,
            "command": label if command is None else command}


def _refused(*labels):
    """A `commands` mapping that puts each label in a **backlog** bucket, and nothing else.

    Handed to `backlog_rows` in place of `executer.COMMANDS` so the tests below are about the
    query's own predicates. Reaching for the live registry instead would make each assertion
    depend on which rows happen to be registered without a window — the three `<roipopup>`
    labels are not, so a floor test written against it would pass for the wrong reason.
    """
    return {label: (executer.NotBuilt, "ij.plugin.Whatever") for label in labels}


def test_a_row_the_inventory_calls_fijis_is_outside_the_backlog():
    """The floor, as the arithmetic #151 decided: these are Fiji's rows, so they are the
    plugin arm's and not this map's.

    Map #140's Destination delegates *"Fiji's other ~620 rows"* to
    [ADR 0020](../docs/adr/0020-python-plugin-contract.md)'s plugin arm. Both were inside the
    backlog because `backlog_rows` asked PyFiji's registry what a click reaches and never
    asked the inventory whose row it is — and PyFiji's registry answered in ij1's name, which
    is the defect `tests/test_fiji_hooks.py` pins.
    """
    ours = [_row(f"Plugins > {label}", label) for label in THE_RETARGETED_ROWS]
    rows = cs.backlog_rows(ours, _refused(*THE_RETARGETED_ROWS))
    assert rows == [], [r["label"] for r in rows]


def test_a_row_with_no_inventory_entry_at_all_stays_in_the_backlog():
    """The floor excludes rows the inventory calls Fiji's — **not** rows the inventory has
    never heard of, and the difference is three live rows.

    The three `<roipopup>` rows join on label and a popup item's label is not its command's,
    so the inventory returns nothing for them; that is
    [#165](https://github.com/aseeber/PyFiji/issues/165)'s defect and not a scope ruling.
    A floor written as *"keep only what the inventory calls ij1's"* would swallow all three
    silently and shrink the backlog by the wrong rows — which is the failure this asserts
    against, because both spellings pass the test above.
    """
    ours = [_row("<roipopup> > Add to Overlay", "Add to Overlay")]
    rows = cs.backlog_rows(ours, _refused("Add to Overlay"))
    assert [r["klass"] for r in rows] == [cs.NO_INVENTORY]


def test_a_ruled_row_reaches_the_partition_and_no_backlog_group():
    """The bucket over a row rather than over the tuples — `classify_row` names it and
    `backlog_rows` drops it.

    The pair is what makes #151's *"leaves the backlog"* true of a row and not just of a
    tuple: a `classify_row` that returned `NotBuilt` here would put the row back in the queue
    with the arithmetic still reading 360.
    """
    ours = [_row("Help > Update ImageJ...", THE_RULED_ROW)]
    assert cs.classify_row(ours[0], executer.COMMANDS) == "NoFaithfulForm"
    assert cs.backlog_rows(ours, executer.COMMANDS) == []


def _ruled_findings(monkeypatch, ours, table=None):
    """Run `report_ruled_rows` over `ours` under a planted `NO_FAITHFUL_FORM`.

    Same shape as `test_command_registry._queue_findings` and for its reason: a test that
    asserts only `failures == 1` passes while the sentence it means to exercise is deleted,
    so each caller names the words it expects. `table=None` plants nothing, which is the
    green case.
    """
    if table is not None:
        monkeypatch.setattr(executer, "NO_FAITHFUL_FORM", table)
    printed: list[str] = []
    monkeypatch.setattr("builtins.print", lambda *a, **k: printed.append(" ".join(map(str, a))))
    report = cs.Report()
    cs.report_ruled_rows(report, ours, executer.COMMANDS)
    return report.failures, "\n".join(printed)


def test_the_ratchet_catches_a_row_ruled_by_code_rather_than_by_an_author(monkeypatch):
    """A row reaching `NoFaithfulForm` without a table entry is the failure the class's
    authored membership makes possible, and the only one that matters.

    Every other refusal is decided by a property; this one is decided by a dictionary, so the
    guard is that the dictionary and the classification are the same set. Planted from the
    table's side because that is the reachable direction: emptying it leaves the row still
    registered against the class from import.
    """
    ours = [_row("Help > Update ImageJ...", THE_RULED_ROW)]
    failures, said = _ruled_findings(monkeypatch, ours, table={})
    assert failures == 1
    assert THE_RULED_ROW in said
    assert "no ruling" in said


def test_the_ratchet_catches_a_ruling_that_no_longer_matches_a_row(monkeypatch):
    """The other direction, and it is the one that goes stale on its own: a row renamed
    upstream leaves the entry behind, promising *never* about nothing.

    ADR 0014's fifteenth caution as a guard rather than as a habit — an entry nothing
    classifies could be spelled any way at all and never be contradicted.
    """
    ours = [_row("Help > Update ImageJ...", THE_RULED_ROW)]
    failures, said = _ruled_findings(
        monkeypatch, ours,
        table=dict(executer.NO_FAITHFUL_FORM, **{"Update ImageJ": "a stale entry"}))
    assert failures == 1
    assert "Update ImageJ" in said
    assert "no row" in said


def test_the_ratchet_passes_when_the_table_and_the_classification_agree(monkeypatch):
    """The green case, asserted because a guard that cannot pass is a guard nobody keeps.

    Both planted defects above fail one assertion each; this says the same code path reports
    `ok` over the live table, so the two tests above are measuring the guard and not a
    permanent red.
    """
    ours = [_row("Help > Update ImageJ...", THE_RULED_ROW)]
    failures, said = _ruled_findings(monkeypatch, ours)
    assert failures == 0
    assert THE_RULED_ROW in said


# ---------------------------------------------------------------------------
# 5. the registry follows the table, which is what makes the floor true
# ---------------------------------------------------------------------------
def test_a_refusal_re_registers_when_the_table_entry_it_was_read_from_changes():
    """`register_menu_rows` is called again after every mechanism that grows the table, and
    until #151 its guard was `label in COMMANDS` alone — so a mechanism that **changed** an
    entry could never be followed.

    The vendored props table is not empty at import: it holds ij1's own 416 entries, so every
    one of those rows is already registered by the time `ui/main_window._build_menus` runs a
    mechanism. `MenuRefresher.overrideCommands` retargets two of them, and both went on
    refusing in ij1's name.

    Asserted here on a **synthetic** relabel rather than on those two rows, because the claim
    is about the guard and not about Fiji: any entry that changes must be followed.
    `tests/test_fiji_hooks.py` asserts it for the two rows that actually change.
    """
    prefs.reset()
    prefs.load()
    label = "Refresh Menus"
    before = executer.COMMANDS[label]
    table = menus.get_commands()
    original = table[label]
    try:
        table[label] = "org.example.NotIj1sAtAll"
        executer.register_menu_rows()
        factory, arg = executer.COMMANDS[label]
        assert factory is executer.NotIj1
        assert arg[0] == "org.example.NotIj1sAtAll"
    finally:
        table[label] = original
        executer.register_menu_rows()
    assert executer.COMMANDS[label] == before


def test_a_built_row_is_never_followed_because_it_was_never_read_from_the_table():
    """The guard's original job, kept: a second call may not clobber a row that **runs**.

    `File ▸ Open Samples`' rows are registered by `register_open_samples` against
    `OPEN_SAMPLES_BUILT`, and a version that re-registered on any entry change would replace
    `URLOpener` with a refusal naming the class — which is exactly what
    `test_registering_the_menu_rows_twice_changes_nothing` was written to catch. `REFUSED_FROM`
    holds only the labels *this* loop refused, so a built row is not in it and cannot be
    followed.
    """
    prefs.reset()
    prefs.load()
    assert "Blobs" not in executer.REFUSED_FROM
    before = executer.COMMANDS["Blobs"]
    table = menus.get_commands()
    original = table["Blobs"]
    try:
        table["Blobs"] = "org.example.Whatever"
        executer.register_menu_rows()
        assert executer.COMMANDS["Blobs"] == before
    finally:
        table["Blobs"] = original


def test_every_label_the_loop_refused_records_the_entry_it_read():
    """`REFUSED_FROM` is the loop's own record and must cover exactly its own rows.

    Not a tautology: the four refusal branches are four `register` calls, and one that
    recorded nothing would leave its rows unfollowable — silently, because the guard would
    then read as *"already registered"* forever. So the record's keys are asserted against
    the registry's refusals rather than against a count.
    """
    prefs.reset()
    prefs.load()
    executer.register_menu_rows()
    refused = {label for label, (factory, _arg) in executer.COMMANDS.items()
               if factory in executer.REFUSALS}
    # Every recorded label is a live refusal. The converse does not hold and must not be
    # asserted: `register_open_samples` refuses 20 rows of its own through
    # `OPEN_SAMPLES_GAPS`, and those are not this loop's to follow.
    assert set(executer.REFUSED_FROM) <= refused
    assert executer.REFUSED_FROM[THE_RULED_ROW] == menus.get_commands()[THE_RULED_ROW]
