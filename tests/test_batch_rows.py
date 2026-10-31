"""`Process > Batch`'s four rows — [#340](https://github.com/aseeber/PyFiji/issues/340).

WHAT EACH SECTION GRADES

    §1  all four rows are discharged, one module owns each   executer's registry
    §2  the labels are IJ_Props.txt's, trailing space and all IJ_Props.txt
    §3  three of the four cells are reproduced to the byte    command-effects.tsv:342-344
    §4  the fourth cell is a window, and the clock says so    command-effects.tsv:341
    §5  the transcribed arithmetic behind the dialogs         BatchProcessor.java:255-271
    §6  one mechanism, two labels, each matching one name     command_survey.MECHANISM_NAMES
    §7  the class door and the row door say the same thing    executer.MECHANISM_GAPS
    §8  the two rows that run, through a click                #561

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
from pyfiji.ij1 import analyzer, directory_chooser, executer, generic_dialog, macro  # noqa: E402,E501
from pyfiji.ij1 import ij as ij_module                             # noqa: E402
from pyfiji.ij1.file_saver import FileSaver                        # noqa: E402
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

ROWS = {r["label"]: r for r in cs.effects()}

#: The four rows this ticket owns, in `IJ_Props.txt`'s order, against the module that answers
#: each. ~~*"All four refuse; no entry here says `runs`, which is why `BACKLOG_ROWS` does not
#: move at all."*~~ — **two run as of
#: [#561](https://github.com/aseeber/PyFiji/issues/561)** and `BACKLOG_ROWS` fell by two.
#: `docs/wayfinder/batch-rows.md` §6.
OWNED = {
    "Measure...": batch_measure,                                  # batch01
    "Convert...": batch_converter,                                # batch02
    "Macro... ": batch_processor,                                 # batch03
    "Virtual Stack...": batch_processor,                          # batch04
}

#: The rows that run, and the rows that still refuse. Derived nowhere: this is the ticket's
#: own claim, and every assertion below reads it off `executer` rather than restating it.
#:
#: ~~`RUNS = ("Measure...", "Convert...")`, `REFUSES = ("Macro... ", "Virtual Stack...")`~~ —
#: **all four, as of [#605](https://github.com/aseeber/PyFiji/issues/605)**, 265 tickets
#: after #340 measured all four refusing. `REFUSES` is kept as an empty tuple rather than
#: deleted: four of this file's assertions iterate it, and a loop over nothing is a
#: statement that there is nothing, where a deleted loop is a statement about nobody.
RUNS = ("Measure...", "Convert...", "Macro... ", "Virtual Stack...")
REFUSES = ()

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
    """`conftest.sample_row_state` — the Log, the abort flag and the rest, between tests.

    **Plus `Analyzer`'s two statics, which this file is the first in the tree to move.**
    `BatchMeasure.run:16` is `Analyzer.setMeasurement(Measurements.LABELS, true)`, a `static`
    in ij1 and a module global here, and §8 drives it for real — so without this restore the
    bit survives into `tests/test_z_axis_profiler.py` and
    `tests/test_stack_statistics.py`, which read `analyzer.get_measurements()` and grade a
    committed reference against it. Seven tests failed that way in the full suite and every
    one of them passed alone, which is the signature `CONTEXT.md`'s fifty-eighth caution
    describes and the reason the restore is here rather than in the victims.

    `set_measurement`'s own docstring is why **two** globals are saved and not one: setting
    `ADD_TO_OVERLAY` also turns `_draw_labels` back on and clearing it does not turn it off,
    so the pair is not recoverable from the first alone.
    """
    saved = (analyzer.system_measurements, analyzer._draw_labels)
    yield
    analyzer.system_measurements, analyzer._draw_labels = saved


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
    and `NotBuilt` is what all four said before #340.

    **The partition inside *discharged* is what moved at #561** and it is read off the
    registry in both directions: a running row's factory is its own class and it has no
    `MECHANISM_GAPS` entry; a refusing one's is `NeedsMechanism` and it has one. A module that
    left a stale gap behind while declaring `MENU_ROWS` would satisfy neither.
    """
    claimed = executer._register_command_modules()
    for label, module in OWNED.items():
        assert claimed.get(label) == module.__name__, label
    for label in RUNS:
        assert executer.COMMANDS[label][0] is OWNED[label].MENU_COMMAND, label
        assert label not in executer.MECHANISM_GAPS, label
    for label in REFUSES:
        assert executer.COMMANDS[label][0] is executer.NeedsMechanism, label
        assert label in executer.MECHANISM_GAPS, label
    assert not [label for label in OWNED
                if executer.COMMANDS[label][0] is executer.NotBuilt]


def test_the_backlog_loses_the_two_rows_that_run_and_keeps_the_two_that_refuse():
    """~~**The one number that does not move**~~ — it moved by two at #561.

    A `NeedsMechanism` row stays in `command_survey.backlog_rows` by
    [#147](https://github.com/aseeber/PyFiji/issues/147)'s precedent, which is why all four sat
    there from #340 to #561 and why exactly the two that *run* have left. The two that stayed
    did not stay still: they re-filed onto `GenericDialog.addTextAreas`, and a re-file is
    invisible to this query — which is the measurement `BACKLOG_GROUPS` holding at 34 depends
    on, because those two are what keep `Process > Batch`'s keys occupied.
    """
    ours, commands = cs.pyfiji_rows()
    backlog = {r["path"] for r in cs.backlog_rows(ours, commands)}
    assert {f"{SUBMENU} > {label}" for label in REFUSES} <= backlog
    assert not ({f"{SUBMENU} > {label}" for label in RUNS} & backlog)

    undischarged = {r["path"] for r in cs.backlog_rows(ours, commands)
                    if r["bucket"] in set(cs.BACKLOG) - {"NeedsMechanism"}}
    assert not ({f"{SUBMENU} > {label}" for label in OWNED} & undischarged)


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
    #: **The two spellings of that slot, side by side as of
    #: [#561](https://github.com/aseeber/PyFiji/issues/561)**: a refusing row's second field
    #: is its sentence and a running row's is its argument. Both of the rows that run carry
    #: `""`, which is `run("")` being the live path rather than a placeholder — the thing the
    #: comment above says could only be read out of the props file while all four refused.
    #:
    #: **The left half of that pair is empty as of
    #: [#605](https://github.com/aseeber/PyFiji/issues/605)**, and the right half is what
    #: the comment above said could only be read out of the props file while a row
    #: refused: `Virtual Stack...`'s `"stack"` is now in `executer.COMMANDS` as an
    #: argument rather than displaced by a sentence. So the two sources agree directly
    #: for the first time, and `ARGUMENTS` is graded against the registry instead of
    #: against the file alone.
    for label in REFUSES:
        assert executer.COMMANDS[label][1] == executer.MECHANISM_GAPS[label], label
    for label in RUNS:
        assert executer.COMMANDS[label][1] == ARGUMENTS[label], label
    assert {label: executer.COMMANDS[label][1] for label in OWNED} == ARGUMENTS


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

def test_the_two_surviving_refusals_name_one_mechanism_and_it_is_not_this_submenus_own():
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
    named = {label: cs.mechanism_named(executer.MECHANISM_GAPS[label]) for label in REFUSES}
    #: **`ij.io.DirectoryChooser` from #500 to
    #: [#561](https://github.com/aseeber/PyFiji/issues/561)**, which built it. `Measure...`
    #: and `Convert...` run and have no entry to name anything with; these two moved to
    #: `GenericDialog.addTextAreas`, which they reach nine statements past the Button the
    #: chooser is behind (`BatchProcessor.java:134`).
    #:
    #: **And then to `ij.macro.Interpreter` with
    #: [#562](https://github.com/aseeber/PyFiji/issues/562)**, which built that widget too —
    #: *the fourth name these two rows have carried in four tickets, and not one of the four
    #: landings moved a statement of `BatchProcessor`.* The fourth is the one this submenu
    #: has owned all along: `PROCESSING_ABSENT` has sat in `ij1/batch_processor.py` since
    #: #340 naming the macro engine, and the only thing that changed is that a click can now
    #: get to it — through `addButtons` (`:135`), whose *Test* button starts a thread that
    #: runs the batch.
    #:
    #: So the sentence this test's name makes — *it is not this submenu's own* — is **false
    #: for the first time since #340**, and it was false by a route nobody had a column for:
    #: the mechanism did not move to the rows, the rows moved to a mechanism their own
    #: module had been carrying out of reach. A refusal is only in the queue if something
    #: can execute it.
    #: **And the submenu is empty of them, as of
    #: [#605](https://github.com/aseeber/PyFiji/issues/605).** `named` is `{}`, because
    #: `REFUSES` is, and the four assertions that used to read it are replaced by the one
    #: below that says why: `PROCESSING_ABSENT` is still declared, still names the same
    #: method, and is no longer any row's wall — it sits behind two guards inside a row
    #: that runs. The fifth and last name these two rows carried turned out to be the one
    #: name that was right about the *mechanism* and wrong about the *reach*.
    assert named == {}
    assert not (set(RUNS) & set(executer.MECHANISM_GAPS))
    assert batch_processor.MENU_GAPS == {}
    # The sentence survives its own retirement and is reachable by two buttons — the
    # property `silent_arms.ROW_EXPOSURE` counts and the reason this is not a deletion.
    assert "runBatchMacro" in batch_processor.PROCESSING_ABSENT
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
    #
    # **Three, two, one, zero** — #605 took the last one, and the sequence read forwards
    # says what the paragraph above was circling: the vocabulary over this submenu fell
    # every time somebody read it more carefully, and the rows moved exactly twice. A
    # mechanism is coarser than a statement, and a mechanism *name* is coarser than a
    # mechanism: four of the five this submenu carried were real absences that were not
    # in the way.
    assert len(set(named.values())) == 0

    elsewhere = {cs.mechanism_named(sentence)
                 for label, sentence in executer.MECHANISM_GAPS.items() if label not in OWNED}
    #: **And the last inversion, which is the one the block below could not predict**:
    #: `elsewhere` is no longer disjoint from these rows' name and cannot be, because
    #: `GenericDialog.addTextAreas` already belonged to `Convolve...` and `Calibrate...`
    #: before these two arrived on it. A submenu that converged on a name of its own has
    #: **left** it — two of its rows out of the queue entirely and two onto somebody else's
    #: entry. The property the paragraphs below spent four tickets tracking (*which of these
    #: names a row elsewhere also pays*) has gone none → **both**, which is the opposite of
    #: every step before it, and the assertion is therefore inverted rather than deleted.
    #:
    #: **And it inverts a second time at #605 by going vacuous**, which is the one
    #: outcome none of the four readings allowed for. `named` is empty, so
    #: `elsewhere >= set()` holds for any `elsewhere` at all, and the question *which of
    #: these names a row elsewhere also pays* has stopped having a subject. It is kept
    #: rather than deleted because the thing it watches is `elsewhere` — the rest of the
    #: queue, which this landing must not have touched — and that is asserted next.
    assert elsewhere >= set(named.values())
    #: The whole of the rest of the queue is `ij.macro.Interpreter`'s **one** remaining
    #: label and eighteen other names, and this landing moved none of them. Read off
    #: `cs.MECHANISM_NAMES` rather than counted here, so a name arriving or leaving
    #: anywhere in the tree fails this rather than passing under it.
    assert len(elsewhere) == len({name for name, _ in cs.MECHANISM_NAMES} & elsewhere)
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
    #: ~~`assert elsewhere.isdisjoint(set(named.values()))`~~ — replaced above by its own
    #: negation at #561, which is the only honest way to keep the sequence readable: every
    #: paragraph of it is a true statement about the tree on the day it was written, and the
    #: last one stopped being true because the submenu stopped owning a mechanism at all.


@pytest.mark.parametrize("label", list(REFUSES))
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

    # **A third name retired out from under this test with
    # [#561](https://github.com/aseeber/PyFiji/issues/561)**, and it is the first of the
    # three that was paid by being *built* rather than by a row walking past it:
    # `ij.gui.NonBlockingGenericDialog` was priced at a constructor and `GenericDialog
    # .addPanel` at a container, and both left without freeing a row of this submenu;
    # `ij.io.DirectoryChooser` left and took two rows with it. Three retirements, three
    # prices, and only the third is what #150's landing rule is about.
    #
    # **A fourth name retired out from under this test with
    # [#562](https://github.com/aseeber/PyFiji/issues/562)** — `GenericDialog.addTextAreas`,
    # which these two rows had inherited from `Convolve...` and `Calibrate...` eight tickets
    # earlier and never declared. Four retirements, four prices, and the surviving name is
    # at last one of this submenu's own: `ij.macro.Interpreter`, declared at
    # [#70](https://github.com/aseeber/PyFiji/issues/70) and reached from here for the first
    # time.
    #
    # Its site is `("ij.macro.Interpreter", "run")`, which is a node in a class this port
    # has **no line of** — the opposite end of the range from
    # `ij.gui.NonBlockingGenericDialog`'s single constructor, and the reason #290's ruling
    # is about a node existing rather than about how much work is behind it.
    # **AND IT IS GONE AS OF
    # [#612](https://github.com/aseeber/PyFiji/issues/612)**, which retired the name by
    # building the last row under it — a row in another submenu entirely. These two rows'
    # sentence still names `Interpreter.runBatchMacro` and is still true; what changed is
    # that `MECHANISM_NAMES` is a vocabulary of what **live refusals** lead with, and
    # `batch_processor.MENU_GAPS` has been `{}` since #605.
    #
    # So the paragraph above holds with its subject removed: #290's ruling is about a node
    # existing, and the node still exists — `ij/macro/Interpreter.java:145` is where it
    # always was. What no longer exists is a row waiting at it, which is a fact about this
    # queue rather than about ij1.
    assert "ij.macro.Interpreter" not in mechanism_reach.SITES
    assert "ij.macro.Interpreter" in batch_processor.PROCESSING_ABSENT, (
        "the sentence still names it; what it stopped being is a live refusal's lead")
    assert "GenericDialog.addTextAreas" not in mechanism_reach.SITES
    assert "ij.io.DirectoryChooser" not in mechanism_reach.SITES
    assert "GenericDialog.addPanel" not in mechanism_reach.SITES
    assert "ij.gui.NonBlockingGenericDialog" not in mechanism_reach.SITES
    assert set(mechanism_reach.SITES) == {name for name, _pattern in cs.MECHANISM_NAMES}


# ===========================================================================
# 7. The class door and the row door say the same thing
# ===========================================================================

@pytest.mark.parametrize("label", list(REFUSES))
def test_each_row_says_the_same_sentence_through_both_doors(label):
    """`raw.py`'s `_refuse` contract: `MENU_GAPS` hands its value to `NeedsMechanism`, which
    wraps it, and a second spelling inside the method body is how the two drift.

    **Both doors are now the same *object* and not two equal strings**
    ([#561](https://github.com/aseeber/PyFiji/issues/561)): the value is
    `GenericDialog.TEXT_AREAS_ABSENT` itself, raised by the widget, so there is no module
    constant left here to drift from. `ij1/calibrator.py` reached the same arrangement from
    the other side and `tests/test_analyze_rows.py` asserts it for that row.
    """
    module = OWNED[label]
    factory, argument = executer.COMMANDS[label]
    with pytest.raises(NotTranscribed) as row:
        factory().run(argument)
    assert module.MENU_GAPS[label] in str(row.value)
    assert executer.MECHANISM_GAPS[label] is module.MENU_GAPS[label]


def test_the_class_door_builds_the_whole_dialog_where_it_used_to_refuse():
    """~~*"The two refusing modules' own `run` … Both stop inside `showDialog`"*~~ —
    **neither stops**, as of [#605](https://github.com/aseeber/PyFiji/issues/605).

    `show_dialog` runs all twenty-six of `BatchProcessor.java:122-148`'s statements and
    answers a `bool`. Driven under macro options so nothing is shown: `GenericDialog`'s
    macro arm disposes at `:1509-1512` and the `get_next_*` readers take their values out
    of the options string, which is the arm every committed cell in this file was measured
    on.

    What is asserted is the **shape** rather than the geometry — the widgets `addPanels`,
    the two `addChoice`s, `addStringField`, `addTextAreas` and `addButtons` left behind,
    and the conditional that makes the stack row's dialog different from the macro row's.
    §8 drives the click.
    """
    macro.set_options(" ")
    try:
        processor = batch_processor.BatchProcessor()
        assert processor.show_dialog() is True
        # Everything above where the wall stood: the macro file was asked for and was not
        # there, both panels were built, and the three buttons are bound.
        assert processor.input_field is not None and processor.output_field is not None
        for button in (processor.test, processor.open_button, processor.save_button):
            assert button is not None and button.action is not None
        # `:137-138` — the second `Choice` is the one the class listens to, and the
        # listener is this object's own method rather than a stand-in.
        assert processor.gd.get_choices()[1].item_listener == processor.item_state_changed
        assert processor.gd.get_choices()[0].items == list(batch_processor.FORMATS)
        assert processor.gd.get_choices()[1].items == list(batch_processor.CODE)

        stack = batch_processor.BatchProcessor()
        stack.virtual_stack = ImagePlus("s", np.zeros((3, 4, 4), np.uint8))
        assert stack.show_dialog() is True
        # `:276`'s `virtualStack==null` skips the input panel entirely, and `:130-131`
        # skips the *File name contains:* field. Two statements, both conditional on the
        # argument, and they are the whole of what makes one class two dialogs.
        assert stack.input_field is None and stack.output_field is not None
        assert stack.filter is None and processor.filter is not None
    finally:
        macro.set_options(None)


def test_the_three_buttons_each_reach_their_own_absence_and_not_the_panels():
    """#605's finding, asserted as four different sentences behind one panel.

    The *Test* button's listener runs `run_test` — `BatchProcessor.java:412-447`, the
    `Runnable` — and **not** `process`, which is `run(String)`'s tail. On an empty text
    area it logs `NO_MACRO_CODE` and returns, reaching nothing; with a macro in it, it
    reaches `runBatchMacro`. *Open...* refuses at its first statement and *Save...* at its
    last, and the three sentences are three different objects.

    The sentences are read off the module rather than spelled here — this file's own rule,
    and the reason it can assert that they differ without saying what any of them is.
    """
    macro.set_options(" ")
    try:
        processor = batch_processor.BatchProcessor()
        processor.show_dialog()

        # *Test*, with the text area as the reference left it: ij1's own guard, logged.
        processor.action_performed(processor.TEST_WORD)
        assert logged() == [f"{batch_processor.ERROR_TITLE}: {batch_processor.NO_MACRO_CODE}"]

        # *Test*, with a macro in it: two guards down, the interpreter.
        processor.gd.get_text_area1().text = "print(1);"
        with pytest.raises(NotTranscribed) as test:
            processor.action_performed(processor.TEST_WORD)
        assert batch_processor.PROCESSING_ABSENT in str(test.value)

        # *Open...*, at `:390`, before anything it could write — and the sentence is
        # `IJ.openAsString`'s, which this module calls rather than restating. The arm had
        # no caller in this tree until #605 and `ij1/ij.py`'s clause says so.
        with pytest.raises(NotTranscribed) as opened:
            processor.action_performed(processor.OPEN_WORD)
        assert "OpenDialog" in str(opened.value)
        assert "openAsString" in str(opened.value)
        assert not any(sentence in str(opened.value) for sentence in
                       (batch_processor.PROCESSING_ABSENT,
                        batch_processor.SAVE_STRING_ABSENT))

        # *Save...*, at `:405` — and `:403` ran first, which is the side effect ij1 has.
        with pytest.raises(NotTranscribed) as saved:
            processor.action_performed(processor.SAVE_WORD)
        assert batch_processor.SAVE_STRING_ABSENT in str(saved.value)
        assert processor.macro == "print(1);"

        # Three sentences in this module and a fourth in `ij1/ij.py`, four objects. A
        # panel that refused as one used to say one thing, and the one it said named
        # the mechanism that turned out to be furthest from the click of the four.
        assert len({id(batch_processor.PROCESSING_ABSENT),
                    id(batch_processor.SAVE_STRING_ABSENT),
                    id(batch_processor.SNIPPET_ABSENT)}) == 3
    finally:
        macro.set_options(None)


def test_the_snippet_listener_refuses_by_name_and_lets_the_prompt_through():
    """`itemStateChanged` (`:309-346`), registered at `:141` and refusing at `:343`.

    **`[Select from list]` is answered rather than refused**, because ij1 answers it:
    `:312`'s `code` stays `null` for an item no arm matches and `:341` skips the insert.
    So the prompt entry does nothing in both, and the fourteen that name a snippet say
    which one they could not insert.
    """
    macro.set_options(" ")
    try:
        processor = batch_processor.BatchProcessor()
        processor.show_dialog()
        choice = processor.gd.get_choices()[1]

        assert choice.items[choice.selected] == batch_processor.CODE[0]
        assert processor.item_state_changed() is None

        choice.selected = choice.items.index("Invert")
        with pytest.raises(NotTranscribed) as picked:
            processor.item_state_changed()
        assert batch_processor.SNIPPET_ABSENT in str(picked.value)
        assert "Invert" in str(picked.value)
    finally:
        macro.set_options(None)


# ===========================================================================
# 8. The two rows that run, through a click — #561
# ===========================================================================

def test_the_measure_rows_click_opens_the_chooser_the_cell_recorded():
    """`command-effects.tsv:341`'s `dlg=JDialog[Choose a Folder]`, driven.

    **The whole row is one statement and a chooser.** `BatchMeasure.run:12` asks
    `IJ.getDirectory("Choose a Folder")`, which misses all fourteen named titles and so takes
    `IJ.java:1904-1910` — `ij1/directory_chooser.get_directory`. The listener here is what
    `ui/directory_chooser.install` would have pointed at a real `QFileDialog`, so the click
    path is driven whole with nothing on screen.

    **The cancel is where this port and the cell part company, on purpose.** `:1909`'s
    `Macro.abort()` throws `RuntimeException(MACRO_CANCELED)` **only** on a thread whose name
    ends `Macro$`; the reference harness drove the row from one and recorded `threw=`, and a
    user gets the flag and a quiet return (`ij1/macro.py`'s `abort`). Both halves are asserted
    — the title the cell records, and the flag this port sets instead of the throw.
    """
    asked = []
    directory_chooser.show_listener = lambda title, start: asked.append((title, start))
    batch_measure.BatchMeasure().run("")
    assert asked == [(batch_measure.CHOOSER_TITLE, None)]
    assert recorded("Measure...")["dlg"] == f"JDialog[{batch_measure.CHOOSER_TITLE}]"
    assert macro.aborted() is True
    # `:16`'s `Analyzer.setMeasurement(LABELS, true)` is **below** the cancel's return, so a
    # cancelled chooser writes no application state. It is a static in ij1 and the next row
    # to measure anything would have seen it.
    assert not (analyzer.get_measurements() & batch_measure.LABELS_OPTION)


def test_a_folder_of_dot_files_is_walked_whole_and_writes_the_one_static_it_can(tmp_path):
    """`:14-29` with every entry skipped by `:18`, which is the one input this row completes
    on.

    `.hidden` is the whole folder, so the loop runs twice round `:17` and touches nothing —
    and `:16` has already run, which is the point: `Analyzer.setMeasurement(LABELS, true)` is
    a **static**, so a row that goes no further than this still changes what the next
    `Analyze ▸ Measure` reports. That is the one piece of application state this row writes
    before any of its absences, and it is above all three of them.
    """
    (tmp_path / ".hidden").write_bytes(b"x")
    (tmp_path / ".also-hidden").write_bytes(b"y")
    directory_chooser.show_listener = lambda title, start: str(tmp_path)
    batch_measure.BatchMeasure().run("")
    assert logged() == []
    assert analyzer.get_measurements() & batch_measure.LABELS_OPTION


def test_an_unreadable_entry_raises_where_ij1_logs_and_a_readable_one_reaches_the_absence(
        tmp_path):
    """**The row's two exposed arms, measured rather than described.**

    `:22` asks `IJ.openImage` for every entry that is not a dot-file, and ij1's answers it two
    ways: `null` for anything unreadable, which `:28` logs, and an `ImagePlus` for an image,
    which `:25` measures. This port answers neither — `ij1/opener.py` transcribes five of
    `Opener.openImage`'s twenty types and raises for the rest, and `:25` is `MEASURE_ABSENT`.

    So **`NULL_IMAGE_LOG_PREFIX` cannot be produced by this port at all**: its guard is
    `imp is None` and nothing reaches it. The constant is kept as the declaration of what ij1
    writes there, and this test is what says it is a declaration rather than a claim.
    """
    (tmp_path / "not-an-image.txt").write_bytes(b"not an image")
    directory_chooser.show_listener = lambda title, start: str(tmp_path)
    with pytest.raises(NotTranscribed) as unreadable:
        batch_measure.BatchMeasure().run("")
    assert "Opener.openImage" in str(unreadable.value)
    assert batch_measure.NULL_IMAGE_LOG_PREFIX not in "".join(IJ.logs)

    (tmp_path / "not-an-image.txt").unlink()
    FileSaver(ImagePlus("m", np.zeros((4, 4), np.uint8))).save_as_tiff(
        str(tmp_path / "m.tif"))
    with pytest.raises(NotTranscribed) as measured:
        batch_measure.BatchMeasure().run("")
    assert batch_measure.MEASURE_ABSENT in str(measured.value)


def test_the_batch_converters_whole_cell_is_one_run_now():
    """`command-effects.tsv:342` through `run` rather than through `convert` alone.

    **This is the arm the reference itself was measured on**, which is why it is the arm that
    grades the cell: under macro options `GenericDialog.show_dialog` returns at `:1509-1512`,
    before `_add_buttons` and before `layout`, so the dialog is built and never drawn. Both
    folder fields hold what `Prefs.get(…, "")` left them — `""` — so `run` reads
    `inputDir.getText()` off the `Cell` and `:30` fires. `ms_a=53`, no `dlg=` term, one log
    line.

    The options string names the dialog's own three readable fields and **not** the folders,
    because ij1's two `TextField`s are inside a `Panel` and are therefore in none of
    `GenericDialog`'s five vectors — so no macro can set them, which is
    `generic_dialog.new_text_field`'s second paragraph seen from the recorder's end.
    """
    macro.set_options("output=TIFF interpolation=Bilinear scale=1 ")
    try:
        batch_converter.BatchConverter().run("")
    finally:
        macro.set_options(None)
    cell = recorded("Convert...")
    assert logged() == [f"{batch_converter.ERROR_TITLE}: {batch_converter.NO_INPUT_FOLDER}"]
    assert escaped(logged()[0]) == cell["log"]
    assert cell["wins"] == "Results|Log"


def test_the_dialog_is_built_whole_and_its_picture_reaches_the_column_growth_pass(app):
    """**The row runs and its picture does not** — #558's shape, on a wider cell.

    The dialog ij1 builds is here statement for statement: two panels of a `Button` and a
    45-column `TextField`, two `Choice`s, a numeric field, a checkbox and *Convert* on the OK
    button. What is not here is `arrange_grid`'s column-growth pass, and this dialog reaches
    it by a wider margin than any of the eight before it — a 45-column field beside a
    `Button`, in a panel spanning two columns the four label-and-field rows make much
    narrower.

    #502 is the ruling that makes this and *the row runs* compatible: the arm every committed
    cell was measured on returns before layout. Pinned in the direction that fails when
    somebody fixes the growth pass, and on the **shape** of the overflow rather than on
    numbers no measured reference supplies: `need > have` on a `Panel`, under this tree's
    live measurer.
    """
    from pyfiji.ui import generic_dialog as gdui

    gd = generic_dialog.GenericDialog(batch_converter.DIALOG_TITLE, gdui.measurer())
    converter = batch_converter.BatchConverter()
    converter.add_panels(gd)
    gd.add_choice("Output_format:", list(batch_converter.FORMATS),
                  batch_converter.FORMATS[0])
    gd.set_ok_label("Convert")
    assert gd.ok_label == "Convert"
    assert converter.input_field.columns == batch_converter.FOLDER_FIELD_COLUMNS
    assert converter.input.text == batch_converter.INPUT_LABEL
    assert converter.output.text == batch_converter.OUTPUT_LABEL
    with pytest.raises(NotTranscribed) as caught:
        gd._add_buttons()
        gd.layout()
    assert "a Panel spanning 2 columns needs" in str(caught.value)


def test_either_folder_button_opens_the_chooser_and_writes_only_its_own_field():
    """`BatchConverter.actionPerformed:143-151`, both arms and the cancel.

    The title is `s + " Folder"` built at click time, and **both spellings miss
    `IJ.getDirectory`'s fourteen** — which is what sends them to the chooser rather than to a
    path expression. `BatchProcessor.java:372` and `:376` write the same two strings as
    literals, and the two spellings are asserted against each other here rather than against a
    literal of this file's own.
    """
    titles = []

    def listener(title, _start):
        titles.append(title)
        return None if title.startswith("Output") else str(ROOT)

    directory_chooser.show_listener = listener
    converter = batch_converter.BatchConverter()
    converter.add_panels(generic_dialog.GenericDialog(batch_converter.DIALOG_TITLE))
    converter.action_performed(batch_converter.INPUT_WORD)
    converter.action_performed(batch_converter.OUTPUT_WORD)
    assert titles == [batch_processor.INPUT_FOLDER_TITLE,
                      batch_processor.OUTPUT_FOLDER_TITLE]
    assert converter.input_field.text == ij_module.add_separator(str(ROOT))
    # `:147`'s `if (path==null) return` — the cancelled arm leaves its field alone.
    assert converter.output_field.text == ""
    assert not any(title.lower() in ij_module.NAMED_DIRECTORY_TITLES for title in titles)
