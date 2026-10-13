"""`Process > Batch`'s four rows — [#340](https://github.com/aseeber/PyFiji/issues/340).

WHAT EACH SECTION GRADES

    §1  all four rows are discharged, one module owns each   executer's registry
    §2  the labels are IJ_Props.txt's, trailing space and all IJ_Props.txt
    §3  three of the four cells are reproduced to the byte    command-effects.tsv:342-344
    §4  the fourth cell is a window, and the clock says so    command-effects.tsv:341
    §5  the transcribed arithmetic behind the dialogs         BatchProcessor.java:255-271
    §6  three mechanisms, each matching exactly one name      command_survey.MECHANISM_NAMES
    §7  the class door and the row door say the same thing    executer.MECHANISM_GAPS

**No sentence of a refusal is spelled in this file.** Every one is read back out of
`executer.MECHANISM_GAPS` or off the module that declared it, which is the rule
[#241](https://github.com/aseeber/PyFiji/issues/241) and
[#235](https://github.com/aseeber/PyFiji/issues/235) both learned the hard way: a tool whose
corpus is `git ls-files` cannot tell a fixture from a document, so a test that spells the
thing it tests becomes a site of it the moment it is committed.
"""
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import batch_converter, batch_measure, batch_processor   # noqa: E402
from pyfiji.ij1 import executer                                    # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

#: The four rows this ticket owns, in `IJ_Props.txt`'s order, against the module that answers
#: each. All four refuse; **no entry here says `runs`**, which is why `BACKLOG_ROWS` does not
#: move at all. `docs/wayfinder/batch-rows.md` §6.
OWNED = {
    "Measure...": batch_measure,                                  # batch01
    "Convert...": batch_converter,                                # batch02
    "Macro... ": batch_processor,                                 # batch03
    "Virtual Stack...": batch_processor,                          # batch04
}

#: `IJ_Props.txt:343-346` — the argument each row's entry carries, which is the value
#: `executer.COMMANDS` stores beside the factory. Only `batch04` has one, and it is the whole
#: of what makes one class two rows.
ARGUMENTS = {
    "Measure...": "",
    "Convert...": "",
    "Macro... ": "",
    "Virtual Stack...": "stack",
}

SUBMENU = "Process > Batch"


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state` — the Log, the abort flag and the rest, between tests."""
    yield


def logged():
    """The Log's lines with `ij.py`'s own error marker stripped.

    `tests/test_import_rows.py`'s helper, which is where the marker is explained: `IJ.log(
    title2 + ": " + msg)` (`IJ.java:846`) is what an error redirected under a macro writes,
    and the prefix is PyFiji's.
    """
    marker = "<<" + "error" + ">> "
    return [line.replace(marker, "", 1) for line in IJ.logs]


def recorded(label, which="after_a"):
    """One committed cell of `docs/wayfinder/command-effects.tsv`, parsed into its keys."""
    return dict(cs.cell_keys(ROWS[label][which]))


def escaped(line):
    """A Log line as the reference's own escaping writes it, `command_effects.js:1599`.

    `IJ.getLog()` returns the window's whole text, so every line is terminated — which is why
    a recorded `log=` value ends in a space after its escaped newline.
    """
    return (line + "\n").replace("\n", " \\n ")


# ===========================================================================
# 1. Four rows discharged, and the registry is what says so
# ===========================================================================

def test_all_four_rows_are_discharged_and_each_is_owned_by_one_module():
    """#340's acceptance criterion, asked of the registry rather than of a document.

    A row is discharged when it runs or when it refuses by a mechanism. `NotBuilt` is neither,
    and `NotBuilt` is what all four said before this ticket.
    """
    claimed = executer._register_command_modules()
    for label, module in OWNED.items():
        assert claimed.get(label) == module.__name__, label
        assert executer.COMMANDS[label][0] is executer.NeedsMechanism, label
        assert label in executer.MECHANISM_GAPS, label
    assert not [label for label in OWNED
                if executer.COMMANDS[label][0] is executer.NotBuilt]


def test_the_backlog_does_not_move_and_the_undischarged_queue_does():
    """**The one number that does not move, and the one that does.**

    A `NeedsMechanism` row stays in `command_survey.backlog_rows` by
    [#147](https://github.com/aseeber/PyFiji/issues/147)'s precedent, so all four of these are
    still there; `.claude/ralph/destination_check.py`'s reading subtracts the bucket a ticket
    may honestly leave a row in, so none of the four is in that one. Two readings of one tree,
    and here they disagree by the whole row count.
    """
    ours, commands = cs.pyfiji_rows()
    backlog = {r["path"] for r in cs.backlog_rows(ours, commands)}
    paths = {f"{SUBMENU} > {label}" for label in OWNED}
    assert paths <= backlog

    undischarged = {r["path"] for r in cs.backlog_rows(ours, commands)
                    if r["bucket"] in set(cs.BACKLOG) - {"NeedsMechanism"}}
    assert not (paths & undischarged)


# ===========================================================================
# 2. The labels are IJ_Props.txt's, trailing space and all
# ===========================================================================

def test_the_four_labels_and_their_arguments_are_the_props_files_own():
    """`IJ_Props.txt:343-346`, read rather than quoted.

    **One of the four labels carries a trailing space and three do not.** The key
    `executer.COMMANDS` holds is the key `Menus.getCommands()` holds, so a module that tidied
    the spelling would register a row Fiji does not have.
    """
    props = (ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt").read_text(encoding="utf-8")
    for key, label in (("batch01", "Measure..."), ("batch02", "Convert..."),
                       ("batch03", "Macro... "), ("batch04", "Virtual Stack...")):
        assert f'{key}="{label}"' in props, key
    assert [label for label in OWNED if label != label.strip()] == ["Macro... "]
    # **The argument is in the props entry and not in `executer.COMMANDS`**, which is a fact
    # about how a refused row is registered rather than about these rows: `MENU_GAPS` puts the
    # *sentence* in the slot `MENU_ROWS` would have put the argument in, because that is what
    # `NeedsMechanism.run` is handed. So the props file is where a refusing row's argument can
    # still be read, and `ARGUMENTS` is graded against the reference's own column below.
    assert 'ij.plugin.BatchProcessor("stack")' in props
    assert [label for label, arg in ARGUMENTS.items() if arg] == ["Virtual Stack..."]
    for label in OWNED:
        assert executer.COMMANDS[label][1] == executer.MECHANISM_GAPS[label], label


def test_one_class_answers_two_rows_and_the_reference_agrees():
    """`ij.plugin.BatchProcessor` is `batch03` and `batch04`; the other two are one row each.

    Taken off `command-effects.tsv`'s own `klass` and `arg` columns rather than off the props
    file, so the two sources are compared rather than one of them restated.
    """
    by_class = {}
    for label in OWNED:
        by_class.setdefault(ROWS[label]["klass"], []).append(label)
    assert sorted(by_class) == ["ij.plugin.BatchConverter", "ij.plugin.BatchMeasure",
                                "ij.plugin.BatchProcessor"]
    assert sorted(by_class["ij.plugin.BatchProcessor"]) == ["Macro... ", "Virtual Stack..."]
    assert {label: ROWS[label]["arg"] for label in OWNED} == ARGUMENTS
    assert {ROWS[label]["tier"] for label in OWNED} == {"invariant"}
    assert {ROWS[label]["outcome"] for label in OWNED} == {"THREW"}


# ===========================================================================
# 3. Three of the four cells, reproduced to the byte
# ===========================================================================

@pytest.mark.parametrize("which", ["after_a", "after_b"])
def test_the_batch_converters_committed_cell_is_this_sides_first_error_arm(which):
    """`command-effects.tsv:342`. **The reference accepted this dialog**, so what it measured
    is `run`'s third statement — an empty input field, reported at `BatchConverter.java:30`.

    The row refuses on the dialog and cannot reach this; `convert` is ij1's own seam between
    the dialog and the work, and driving it with the two strings the fields would have held is
    what lets a refused row grade its own cell.
    """
    cell = recorded("Convert...", which)
    batch_converter.BatchConverter().convert("", "")
    assert logged() == [f"{batch_converter.ERROR_TITLE}: {batch_converter.NO_INPUT_FOLDER}"]
    assert escaped(logged()[0]) == cell["log"]
    assert cell["wins"] == "Results|Log"


@pytest.mark.parametrize("which", ["after_a", "after_b"])
def test_the_macro_rows_committed_cell_asks_for_a_folder(which):
    """`command-effects.tsv:343`, `BatchProcessor.java:84`.

    `virtual_stack` is `None` for this row, so `:81-93` runs and the input field is empty.
    """
    cell = recorded("Macro... ", which)
    batch_processor.BatchProcessor().process("", "")
    assert logged() == [f"{batch_processor.ERROR_TITLE}: {batch_processor.NO_INPUT_FOLDER}"]
    assert escaped(logged()[0]) == cell["log"]


@pytest.mark.parametrize("which", ["after_a", "after_b"])
def test_the_virtual_stack_rows_committed_cell_asks_for_a_macro(which):
    """`command-effects.tsv:344`, `BatchProcessor.java:102` — **and the conjunct that gets it
    there is dead in the sibling class.**

    Same class, same dialog, same empty fields, and a different sentence. This row skips
    `:81-93` entirely, reaches `:97` with an empty output path and **passes**, because
    `!outputPath.equals("")` is false. `BatchConverter.java:44` writes the identical guard and
    can never take that arm: it has already returned for an empty output path at `:34-37`.
    `docs/wayfinder/batch-rows.md` §5.
    """
    cell = recorded("Virtual Stack...", which)
    processor = batch_processor.BatchProcessor()
    processor.virtual_stack = ImagePlus("s", np.zeros((3, 4, 4), np.uint8))
    processor.process("", "")
    assert logged() == [f"{batch_processor.ERROR_TITLE}: {batch_processor.NO_MACRO_CODE}"]
    assert escaped(logged()[0]) == cell["log"]


def test_the_two_classes_write_the_same_guard_and_only_one_of_them_can_reach_it():
    """The control for the test above, on the arm neither cell records.

    Give `BatchConverter.convert` an input folder that exists and an empty output folder and
    it stops on `:35` — the message `BatchProcessor` has no equivalent of. Give
    `BatchProcessor.process` the same and it does not stop at all until the macro test. One
    guard, two classes, and the difference is four lines of ordering.
    """
    here = str(ROOT)
    batch_converter.BatchConverter().convert(here, "")
    assert logged() == [f"{batch_converter.ERROR_TITLE}: {batch_converter.NO_OUTPUT_FOLDER}"]

    IJ.logs.clear()
    batch_processor.BatchProcessor().process(here, "")
    assert logged() == [f"{batch_processor.ERROR_TITLE}: {batch_processor.NO_MACRO_CODE}"]


def test_a_folder_that_is_not_one_reaches_the_third_arm_in_both_classes():
    """`BatchConverter.java:40` and `BatchProcessor.java:90`, the two-line messages.

    ij1 builds them by concatenation — `"...\\n \\n"+inputPath` — so the path lands on a third
    line under a blank one, and the constant carries the separator rather than the call site.
    """
    missing = str(ROOT / "no-such-folder-340")
    batch_converter.BatchConverter().convert(missing, missing)
    assert logged() == [f"{batch_converter.ERROR_TITLE}: "
                        f"{batch_converter.BAD_INPUT_FOLDER}{missing}"]


def test_a_name_the_filesystem_cannot_hold_is_false_rather_than_a_traceback():
    """`is_directory`'s reason, which is `list_virtual_stack.file_exists`' one method over.

    `File.isDirectory()` answers **false** for a name with a NUL in it; `os.path.isdir` raises
    `ValueError`. Both of ij1's tests here read a string the user typed, so the string is not
    under this code's control.
    """
    assert batch_converter.is_directory(str(ROOT)) is True
    assert batch_converter.is_directory("x\x00y") is False


# ===========================================================================
# 4. The fourth cell is a window, and the clock is what says so
# ===========================================================================

def test_only_the_measure_rows_cell_holds_a_dialog_and_none_of_the_others_do():
    """`command-effects.tsv:341` against `:342-344`.

    `BatchMeasure.run`'s first statement is a `DirectoryChooser` and the other three rows
    build a `GenericDialog` the harness can accept. So one cell carries a `dlg=` term and no
    `log=` term, and the other three carry a `log=` term and no `dlg=`.
    """
    for which in ("after_a", "after_b"):
        cell = recorded("Measure...", which)
        assert cell["dlg"] == "JDialog[Choose a Folder]"
        assert cell["dlg"] == f"JDialog[{batch_measure.CHOOSER_TITLE}]"
        assert "log" not in cell and "wins" not in cell
        for label in ("Convert...", "Macro... ", "Virtual Stack..."):
            other = recorded(label, which)
            assert "dlg" not in other and "log" in other
    assert {recorded(label)["threw"] for label in OWNED} == {
        "java.lang.RuntimeException: Macro canceled"}


def test_the_chooser_cost_a_second_and_the_three_dialogs_cost_a_frame():
    """**The milliseconds are evidence and not noise.**

    One arm, four rows, and the row whose first statement is a native modal chooser took
    twenty times the wall clock of the three whose dialogs the harness could accept. Asserted
    as an order-of-magnitude separation rather than as the recorded values, because the
    figures are one run's and the separation is the finding.
    """
    chooser = [int(ROWS["Measure..."][k]) for k in ("ms_a", "ms_b")]
    dialogs = [int(ROWS[label][k]) for label in ("Convert...", "Macro... ", "Virtual Stack...")
               for k in ("ms_a", "ms_b")]
    assert min(chooser) > 15 * max(dialogs)


# ===========================================================================
# 5. The arithmetic behind the dialogs, which is transcribed and runs
# ===========================================================================

def test_add_separator_leaves_the_empty_string_alone():
    """`BatchProcessor.java:255-260`, and the first line is the load-bearing one.

    `Virtual Stack...` reaches `:95` with an empty output path. If this method added a
    separator, `:97`'s first conjunct would be true and that row's log line would be about a
    folder instead of about a macro — which is the cell §3 grades.
    """
    assert batch_processor.add_separator("") == ""
    assert batch_processor.add_separator("C:/x/") == "C:/x/"
    assert batch_processor.add_separator("C:\\x\\") == "C:\\x\\"
    assert batch_processor.add_separator("C:\\x") == "C:\\x" + batch_processor.FILE_SEPARATOR


def test_validate_format_falls_back_rather_than_failing():
    """`BatchProcessor.java:262-271` — a preferences file naming a format this build dropped
    selects the first of the eleven instead of carrying a name nothing can save."""
    assert batch_processor.validate_format("PNG") == "PNG"
    assert batch_processor.validate_format("JPEG2000") == batch_processor.FORMATS[0]
    assert batch_processor.FORMATS == batch_converter.FORMATS
    assert len(batch_processor.CODE) == 15 and batch_processor.CODE[0].startswith("[")


def test_the_macro_path_is_javas_null_concatenation_and_not_a_traceback():
    """`BatchProcessor.java:73`, the statement a click of both rows really executes.

    `IJ.getDirectory("macros")` answers `None` in this tree. Java's `+` on a null reference
    appends the four characters `null`, so ij1 asks `openAsString` for a file that cannot
    exist, is told so, and carries on with an empty macro — which is the state
    `Virtual Stack...`'s committed cell reports. Python's `+` would raise instead.
    """
    from pyfiji.ij1.ij import get_directory
    from pyfiji.ij1.results_table import open_as_string

    path = batch_processor.macro_path()
    assert path.endswith(batch_processor.MACRO_FILE_NAME)
    if get_directory("macros") is None:
        assert path == "null" + batch_processor.MACRO_FILE_NAME
    assert open_as_string(path).startswith(batch_processor.ERROR_PREFIX)


def test_the_stack_row_with_no_image_ends_where_ij1s_getimage_ends_it():
    """`BatchProcessor.java:67`, and it is the declared divergence in `IJ.getImage` reaching a
    caller.

    ij1 aborts inside `getImage` and never returns; PyFiji returns `None` and leaves the test
    to the caller. Either way the observable is `noImage()`'s one line and the abort flag, and
    **the row does not reach its dialog** — so this is the one arm of `Virtual Stack...` that
    ends without a refusal, which is why it is asserted rather than assumed.
    """
    from pyfiji.ij1 import macro

    assert IJ.get_image() is None, "no image is open in this fixture"
    IJ.logs.clear()
    macro.reset()
    assert batch_processor.BatchProcessor().run(batch_processor.STACK_ARG) is None
    assert logged() == ["No Image: There are no images open"]
    assert macro.aborted() is True


def test_the_stack_guard_is_the_only_arm_of_either_row_that_needs_an_image():
    """`BatchProcessor.java:66-71` — `Virtual Stack...` on a single plane.

    The reference's specimens are a 17-slice and a 16-slice stack, so neither cell records
    this message; it is the arm a click on a single-plane image takes and it is transcribed
    because `run`'s first branch is the whole of what makes this class two rows.
    """
    processor = batch_processor.BatchProcessor()
    processor.virtual_stack = ImagePlus("one", np.zeros((4, 4), np.uint8))
    assert processor.virtual_stack.stack_size() == 1
    processor.error(batch_processor.NOT_A_STACK)
    assert logged() == [f"{batch_processor.ERROR_TITLE}: {batch_processor.NOT_A_STACK}"]


# ===========================================================================
# 6. Three mechanisms over four rows, and each refusal matches exactly one
# ===========================================================================

def test_the_four_refusals_name_three_mechanisms_and_two_of_them_are_new():
    """~~**No two of the four rows stop at the same statement**~~ — this ticket's finding, and
    [#536](https://github.com/aseeber/PyFiji/issues/536) retired half of it.

    Three of the four now stop at `GenericDialog.addPanel`, because the statement that used to
    stop `Macro... ` and `Virtual Stack...` — `GUI.newNonBlockingDialog` at
    `BatchProcessor.java:124` — **is built**, and `:125` is `addPanels(gd)`. The finding was
    true of the port on the day it was written and was never true of ij1: what separated these
    two rows from `Convert...` was one absent constructor, and the module docstring here said
    so in as many words (*"One statement later, at `:125`, they would reach `addPanels` and
    `gd.addPanel` exactly as `ij1/batch_converter.py` does"*).

    The names are derived from the refusal sentences rather than typed beside them, so a
    reworded sentence moves this assertion rather than passing under it — which is what caught
    this one.
    """
    named = {label: cs.mechanism_named(executer.MECHANISM_GAPS[label]) for label in OWNED}
    #: **`IJ.getDirectory's unbuilt arms` until
    #: [#500](https://github.com/aseeber/PyFiji/issues/500)**, and this row was the one of
    #: that name's seven labels that had **never** been waiting on an arm: `"Choose a
    #: Folder"` is not one of the fourteen titles, so it has always been the `else` at
    #: `IJ.java:1904-1910`. The re-filing moves no work and corrects a classification that
    #: was wrong from the day it was made, which is why this ticket's own finding — *no two
    #: of the four rows stop at the same statement* — is unaffected by it.
    assert named["Measure..."] == "ij.io.DirectoryChooser"
    assert named["Convert..."] == "ij.io.DirectoryChooser"
    assert named["Macro... "] == named["Virtual Stack..."] == "ij.io.DirectoryChooser"
    # ~~*"Three of four on one name, one on another: **two** mechanisms over four rows where
    # the ticket's title says three."*~~ —
    # [#553](https://github.com/aseeber/PyFiji/issues/553) built `addPanel` and **all four**
    # are on one name. So this submenu has gone three mechanisms (#340) to two (#536) to one
    # in three tickets, and not one of its rows has moved a statement in the process: the
    # count that keeps falling is the vocabulary's and not the port's.
    #
    # The four still stop at four *statements* and now at four Buttons rather than four
    # panels — `:127` for `Convert...`'s Input, `:277` for `Macro... `'s, `:286` for
    # `Virtual Stack...`'s Output (which `addPanels:276` sends past the first panel), and
    # `BatchMeasure.java:12` for `Measure...`, which calls the chooser itself. A mechanism is
    # coarser than a statement, and this is now the sharpest instance of that in the tree.
    assert len(set(named.values())) == 1

    elsewhere = {cs.mechanism_named(sentence)
                 for label, sentence in executer.MECHANISM_GAPS.items() if label not in OWNED}
    # The older name is one other rows already pay. The two this ticket declared were its
    # rows' alone when it landed, which is what `test_no_declared_mechanism_is_dead_
    # vocabulary` needs of a new name — and one of the two has since stopped being so:
    # [#301](https://github.com/aseeber/PyFiji/issues/301) put `Analyze ▸ Set Scale...`
    # on `GenericDialog.addPanel`, which is a name getting a second row rather than
    # anything moving here. Asserted in the direction that stays true: the
    # `NonBlockingGenericDialog` these two rows named is still theirs alone, and the
    # panel is now shared. A vocabulary entry earns its place once; keeping it is what
    # later rows do.
    #: **`Measure...`'s name stopped being shared at
    #: [#500](https://github.com/aseeber/PyFiji/issues/500)** and the assertion inverts
    #: with it. It used to be `IJ.getDirectory's unbuilt arms`, which six other labels
    #: carried; it is now `ij.io.DirectoryChooser`, which this row is alone on — because
    #: this row is the only one in the tree that passes `IJ.getDirectory` a title outside
    #: its table of fourteen. So the paragraph above reads one row further: the panel is
    #: shared, the non-blocking dialog is still this ticket's rows' alone, and the chooser
    #: has gone from shared to sole in the other direction from everything else here.
    #: **And the third assertion inverted at
    #: [#536](https://github.com/aseeber/PyFiji/issues/536)**, which is the sentence above
    #: arriving at its end: *"the `NonBlockingGenericDialog` these two rows named is still
    #: theirs alone"* was true until the name retired, and what these two rows hold now is a
    #: name four labels share. A vocabulary entry earns its place once, keeps it while rows
    #: name it, and leaves when the last of them walks past it — and this is the first time
    #: this file has watched an entry do the third thing.
    #: **And all three inverted together at
    #: [#553](https://github.com/aseeber/PyFiji/issues/553)**, which is the end of the
    #: sequence rather than another step in it: with `addPanel` paid, all four of these rows
    #: name `ij.io.DirectoryChooser` and **no label outside this submenu does**. So the name
    #: `Measure...` had to itself is now shared by exactly its three neighbours, and the
    #: property this block has been tracking for three tickets — which of these names a row
    #: elsewhere also pays — has become *none of them*. A submenu that arrived in #340 split
    #: across three mechanisms has converged on one that belongs to it alone, without any of
    #: its four rows moving a statement.
    assert elsewhere.isdisjoint(set(named.values()))


@pytest.mark.parametrize("label", list(OWNED))
def test_each_refusal_matches_exactly_one_declared_mechanism(label):
    """`tests/test_command_registry.py`'s disjointness rule, asked of these four directly.

    A sentence naming two mechanisms is a row whose queue position is decided by the order of
    a tuple, which is why `raw.py`'s header keeps its second reading out of the refusal.
    """
    import re

    sentence = executer.MECHANISM_GAPS[label]
    hits = [name for name, pattern in cs.MECHANISM_NAMES if re.search(pattern, sentence)]
    assert len(hits) == 1, (label, hits)


def test_the_surviving_mechanism_has_a_site_in_ij1s_class_graph_and_the_retired_one_has_none():
    """[#290](https://github.com/aseeber/PyFiji/issues/290)'s ruling, enforced by
    `tools/mechanism_reach.py`: a name here with no node there is a mechanism the ranking
    would be blind to. Asserted against the site table's keys, which that tool checks against
    `MECHANISM_NAMES` in both directions.

    **Both directions is the clause that matters now.** `ij.gui.NonBlockingGenericDialog`
    retired at [#536](https://github.com/aseeber/PyFiji/issues/536), and a site left behind
    for it would make `mechanism_reach --check` red rather than merely stale — which is the
    ratchet the two-way check exists to be. Its site was a single node,
    `("ij.gui.NonBlockingGenericDialog", "<init>")`, and a mechanism priced at one constructor
    is exactly the kind that frees nothing when it is paid.
    """
    import mechanism_reach

    # **A second name retired out from under this test with
    # [#553](https://github.com/aseeber/PyFiji/issues/553)**, and the surviving one is the
    # one that was here before this ticket's two were declared: `ij.io.DirectoryChooser`,
    # which all four rows now name. So the assertion reads the *same property* against the
    # name the submenu converged on rather than the one it was split across, and the two
    # retirements sit side by side — one priced at a constructor, one at a container, and
    # both paid without freeing a row of this submenu.
    assert "ij.io.DirectoryChooser" in mechanism_reach.SITES
    assert mechanism_reach.SITES["ij.io.DirectoryChooser"]
    assert "GenericDialog.addPanel" not in mechanism_reach.SITES
    assert "ij.gui.NonBlockingGenericDialog" not in mechanism_reach.SITES
    assert set(mechanism_reach.SITES) == {name for name, _pattern in cs.MECHANISM_NAMES}


# ===========================================================================
# 7. The class door and the row door say the same thing
# ===========================================================================

@pytest.mark.parametrize("label", list(OWNED))
def test_each_row_says_the_same_sentence_through_both_doors(label):
    """`raw.py`'s `_refuse` contract: `MENU_GAPS` hands its value to `NeedsMechanism`, which
    wraps it, and a second spelling inside the method body is how the two drift."""
    module = OWNED[label]
    factory, argument = executer.COMMANDS[label]
    with pytest.raises(NotTranscribed) as row:
        factory().run(argument)
    assert module.MENU_GAPS[label] in str(row.value)
    assert executer.MECHANISM_GAPS[label] == module.MENU_GAPS[label]


def test_the_class_door_refuses_where_the_source_says_it_does():
    """Each module's own `run`, called directly — the door a test drives rather than a click.

    `Measure...` stops at its first statement; the other three stop inside the method that
    builds their dialog, having run everything above it.
    """
    with pytest.raises(NotTranscribed) as measure:
        batch_measure.BatchMeasure().run("")
    assert batch_measure.NOT_TRANSCRIBED_SENTENCE in str(measure.value)

    with pytest.raises(NotTranscribed) as convert:
        batch_converter.BatchConverter().run("")
    assert batch_converter.NOT_TRANSCRIBED_SENTENCE in str(convert.value)

    processor = batch_processor.BatchProcessor()
    with pytest.raises(NotTranscribed) as macro:
        processor.run("")
    assert batch_processor.NOT_TRANSCRIBED_SENTENCES["Macro... "] in str(macro.value)
    # Everything above the dialog ran: the macro file was asked for and was not there.
    assert processor.macro == ""
