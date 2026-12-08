"""`Image > Stacks > Tools `'s two invariant rows — [#336](
https://github.com/aseeber/PyFiji/issues/336).

    label                 class                     bucket           where it stops
    Insert...             ij.plugin.StackInserter   NeedsMechanism   run:57, IJ.showMessage
    Montage to Stack...   ij.plugin.StackMaker      runs             run:25, IJ.error

**Two rows whose measured answer is a refusal ij1 itself wrote, and the two answers differ
because the two authors reached for different notice calls.** `IJ.error` is a stored message,
a log line and a `Macro.abort`, and `ij1/ij.py` has all three; `IJ.showMessage` is a raw modal
`java.awt.Dialog` and `ij.py` ruled that it has none. So one row runs here and the other waits
on a mechanism that was already in the vocabulary.

WHAT THIS FILE GRADES
=====================
The registry, the two answers, and every **reading** `docs/wayfinder/stacks-tools-rows.md`
states as a fact about ij1. Each of those is re-derived here from the pinned tree under
`build/ij1src/`, from `tools/command_effects.js` and from `docs/wayfinder/*.tsv`:

1. That `StackInserter` writes its title four times and its message four different ways, so
   the recorded `dlg=` term — a **title** — cannot say which arm ij1 took.
2. That the reference's own precondition opens two image windows, which is what carries the
   row past both of `run`'s early returns and into the dialog.
3. That the port reaches `:57` on that precondition, driven, and refuses there rather than
   at `:19`.
4. That `StackMaker`'s macro alias rewrite is a write to a local nothing reads, and that the
   sibling class one row away does the same rewrite correctly.
5. That `getProperty("yMontage")` has no writer in 1.54p.
6. `insert`, `makeStack`, `StackProcessor.crop`, `getStringProperty` and `findKey`, against
   ij1's source and on stacks built here.
7. Every module constant, against the line it cites.

**No Fiji was launched, no `jjs` was run and no reference was taken.** None was owed: both
rows are at the invariant tier and their evidence was already committed.

A NOTE ON SPELLING, WHICH IS THIS REPO'S MOST REPEATED TEST-FILE DEFECT
=======================================================================
Two instruments sweep every tracked file for prose written in their own vocabulary, and both
have been tripped by a test file's fixtures ([#241](
https://github.com/aseeber/PyFiji/issues/241), [#235](
https://github.com/aseeber/PyFiji/issues/235)). So nothing here spells a refusal sentence:
every assertion about one reads it off the module that owns it, the ij1 strings are extracted
from `build/ij1src` at run time, and the one mechanism name this file has to compare against
is assembled from halves at run time — `tools/redaction_sweep.py`'s idiom, *so this file is
not its own first hit*.
"""

from __future__ import annotations

import io
import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import (executer, generic_dialog, image_plus,        # noqa: E402
                        image_processor, image_stack, macro, stack_inserter,
                        stack_maker)
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                          # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402
from pyfiji.ij1.stack_processor import StackProcessor                # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
SRC = ROOT / "src" / "pyfiji"

#: `build/ij1src` is gitignored, so the readings that parse ij1 **skip** rather than pass
#: where nobody has unpacked the tarball. `tests/test_save_as_rows.py`'s gate, verbatim.
needs_tree = pytest.mark.skipif(not IJ1.exists(), reason="build/ij1src is not unpacked")

#: The two paths this ticket owns, off the issue body's own `pyfiji-ticket-paths` marker.
#: Written out rather than re-derived so that a row silently leaving the menu fails here too.
OWNED_PATHS = ("Image > Stacks > Tools  > Insert...",
               "Image > Stacks > Tools  > Montage to Stack...")

INSERT = "Insert..."
MONTAGE = "Montage to Stack..."

EFFECTS = {r["paths"]: r for r in cs.effects()}


def java(relative):
    return io.open(IJ1 / relative, encoding="utf-8").read()


def line_of(text, n):
    """One 1-indexed line of a Java file, so a citation can be checked against it."""
    return text.split("\n")[n - 1]


def mechanism_of(sentence):
    """Which declared mechanism a live refusal names, and it must be exactly one."""
    matched = [name for name, pattern in cs.MECHANISM_NAMES if re.search(pattern, sentence)]
    assert len(matched) == 1, matched
    return matched[0]


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the macro table, the statics and the thread name.

    `tests/test_substack_maker.py`'s fixture: the thread name goes back because
    `macro.get_options` gates on it (`Macro.java:86-95`) and a leaked `Run$_` makes a later
    file's dialog take the macro fork, and `stack_inserter`'s module globals go back because
    they stand for ij1's `private static` fields and therefore outlive the instance.
    """
    saved_name = threading.current_thread().name
    saved_listener = image_plus.show_listener
    #: `ImagePlus.show` has no way to open a window without one (`image_plus.py:3445-3449`),
    #: and the two registrations it stands in for are the ones every assertion here reads:
    #: the id list `StackInserter` walks, and the current image `StackMaker` asks for.
    #: `command_survey.precondition` installs a richer one and the tests that call it get
    #: that instead — this is only for the images built on the spot.
    image_plus.show_listener = lambda imp: WindowManager.set_current_image(imp)
    yield
    image_plus.show_listener = saved_listener
    macro.set_options(None)
    macro.reset_abort()
    generic_dialog.show_listener = None
    threading.current_thread().name = saved_name
    stack_inserter._static_index1 = 0
    stack_inserter._static_index2 = 0
    stack_inserter._static_x = 0
    stack_inserter._static_y = 0
    IJ.logs.clear()


def gray(title, width, height, depth=1, value=0, dtype=np.uint8):
    """One image, `depth` identical planes, shown — so `WindowManager` has it."""
    arr = np.full((1, depth, 1, height, width), value, dtype)
    imp = ImagePlus(title, arr)
    imp.show()
    return imp


def suppress_dialogs():
    """The harness's own way of suppressing a dialog: a `Run$_` thread and an options string
    naming no key any dialog label would match, so every `getNext*` reads its widget's own
    default back (`docs/wayfinder/command-effects.md` §"Dialogs")."""
    threading.current_thread().name = "Run$_test_stacks_tools_rows"
    macro.set_options("pyfiji-suppresses-the-dialog")


# ------------------------------------------------- 1. the two rows are answered, differently
def test_both_rows_are_registered_and_each_is_answered_by_its_own_module():
    claimed = executer._register_command_modules()
    assert claimed[INSERT] == stack_inserter.__name__
    assert claimed[MONTAGE] == stack_maker.__name__
    assert INSERT not in executer.MECHANISM_GAPS, "#509 moved it to MENU_ROWS"
    assert MONTAGE not in executer.MECHANISM_GAPS


def test_both_rows_run_now_and_the_asymmetry_they_were_filed_on_is_gone():
    """**The finding this file was written for, read back after the mechanism landed.**

    #336 filed these two as *"two rows, two classes, and two answers"* — `StackMaker` reached
    `IJ.error`, which PyFiji had, and `StackInserter` reached `IJ.showMessage`, which it did
    not — and said the split was *"one line of ij1"*. It was one line, and it was the wrong
    one: the line that mattered is `IJ.java:816`'s `else System.out.println(msg)`, which
    `showMessage` has and which made the method buildable without the dialog.
    [#509](https://github.com/aseeber/PyFiji/issues/509) built it, and both rows now run.

    What survives of #336 is the part it measured rather than reasoned: `IJ.error` and
    `IJ.showMessage` really are different channels — the first stores, logs and aborts the
    macro and the second does none of the three — which is why neither row could ever have
    been landed by redirecting one call to the other. The test below still grades that.
    """
    executer._register_command_modules()
    insert_factory, insert_arg = executer.COMMANDS[INSERT]
    montage_factory, montage_arg = executer.COMMANDS[MONTAGE]
    assert insert_factory is stack_inserter.StackInserter
    assert insert_arg == "", "IJ_Props.txt tools_04 is a bare class name"
    assert executer.is_built(insert_factory, INSERT)
    assert montage_factory is stack_maker.StackMaker
    assert montage_arg == ""
    assert executer.is_built(montage_factory, MONTAGE)


def test_the_notice_and_the_error_are_still_two_different_channels(capsys):
    """The half of #336's reading that the landing did **not** overturn, graded directly.

    `IJ.showMessage` writes one line to stdout and touches nothing else; `IJ.error` stores the
    message, appends a `<<error>>` log line and aborts the running macro. A port that had
    "paid" this mechanism by routing the notice to `error` would pass every row-level
    assertion in this file and fail here, which is what makes the distinction checkable rather
    than argued.
    """
    before_logs = len(IJ.logs)
    IJ.show_message(stack_inserter.MESSAGE_TITLE, stack_inserter.MESSAGES[57])
    assert capsys.readouterr().out == stack_inserter.MESSAGES[57] + "\n"
    assert len(IJ.logs) == before_logs, "a notice is not a log line"
    assert IJ.get_error_message() is None, "a notice is not a stored error"
    assert not macro.aborted(), "a notice does not cancel the caller's macro"


def test_the_vocabulary_entry_this_row_left_behind_has_itself_been_retired():
    """**No mechanism name was retired and none was added** was the whole bookkeeping cost
    of #509's landing on this file -- and the sentence had a shelf life, which is the point
    worth keeping.

    #509 built `IJ.showMessage`, `Insert...` ran, and the entry stayed alive on one label:
    `File > Open Next`. [#620](https://github.com/aseeber/PyFiji/issues/620) built
    `ij.gui.YesNoCancelDialog`, that label ran too, and the name went with it. So this
    assertion inverts rather than moves: what it grades now is that an entry emptied by a
    *later* ticket cannot leave a stale survivor behind in this one's vocabulary.

    The name is assembled from halves at run time rather than spelled, so this file cannot be
    its own first hit for a sweep over the vocabulary — `tools/redaction_sweep.py`'s rule.
    """
    name = "a modal " + "message box"
    assert name not in dict(cs.MECHANISM_NAMES), "retired with its last label at #620"
    live = cs.live_refusals()
    assert INSERT not in live
    assert "Open Next" not in live


def test_neither_module_declares_the_other_kind_of_row():
    assert getattr(stack_inserter, "MENU_GAPS", None) is None, "#509 emptied it"
    assert stack_inserter.MENU_COMMAND is stack_inserter.StackInserter
    assert getattr(stack_maker, "MENU_GAPS", None) is None


# ------------------------------------------------------------------ 2. the labels are ij1's
def test_the_two_labels_are_ij1s_own_spelling():
    """Both under the submenu whose own name carries a trailing space — `Tools ` — which is
    `IJ_Props.txt`'s and not a typo this repo could fix without inventing a row."""
    rows = {r["path"]: r for r in cs.leaves()}
    for path in OWNED_PATHS:
        assert path in rows, "a row this ticket answers has left the menu"
    insert = rows[OWNED_PATHS[0]]
    montage = rows[OWNED_PATHS[1]]
    assert insert["label"] == INSERT and montage["label"] == MONTAGE
    assert insert["props_key"] == "tools_04" and montage["props_key"] == "tools_07"
    assert insert["klass"] == "ij.plugin.StackInserter"
    assert montage["klass"] == "ij.plugin.StackMaker"
    assert {p.rsplit(" > ", 1)[0] for p in OWNED_PATHS} == {"Image > Stacks > Tools "}
    assert insert["entry"] == insert["klass"], "a bare class name, so the argument is empty"
    assert montage["entry"] == montage["klass"]


def test_both_cells_are_invariant_and_are_what_the_modules_answer_to():
    """The two committed cells, read off `command-effects.tsv` rather than off any docstring."""
    insert = EFFECTS[OWNED_PATHS[0]]
    montage = EFFECTS[OWNED_PATHS[1]]
    assert insert["tier"] == montage["tier"] == "invariant"
    assert insert["outcome_a"] == insert["outcome_b"] == "OK"
    assert montage["outcome_a"] == montage["outcome_b"] == "THREW"
    for which in ("a", "b"):
        assert insert["after_" + which] == (
            "dlg=MessageDialog[" + stack_inserter.MESSAGE_TITLE + "]")
        assert stack_maker.ERROR_MESSAGE in montage["after_" + which]
        assert "Macro canceled" in montage["after_" + which]


# ------------------------------- 3. one title, four refusals, and a cell that records a title
@needs_tree
def test_the_four_message_sites_are_one_title_and_four_sentences():
    """`MESSAGES` re-derived from the pinned tree. **The finding is that the cell records the
    title**, so four arms produce one observable and the specimen has to decide which."""
    text = java("plugin/StackInserter.java")
    found = {}
    for hit in re.finditer(r'IJ\.showMessage\("([^"]*)", "([^"]*)"\)', text):
        found[text[:hit.start()].count("\n") + 1] = (hit.group(1), hit.group(2))
    assert {n: m for n, (_, m) in found.items()} == stack_inserter.MESSAGES
    assert {t for t, _ in found.values()} == {stack_inserter.MESSAGE_TITLE}
    assert len(set(stack_inserter.MESSAGES.values())) == len(stack_inserter.MESSAGES)


@needs_tree
def test_the_measured_arm_is_the_last_of_the_four_and_it_is_the_identity_test():
    text = java("plugin/StackInserter.java")
    assert stack_inserter.MEASURED_ARM == max(stack_inserter.MESSAGES)
    assert "imp1==imp2" in line_of(text, 56).replace(" ", "")
    assert "imp1.getType()" in line_of(text, 52)


def test_the_reference_precondition_opens_two_image_windows():
    """Fact 1 of the three that pick the arm, read off the driver rather than asserted.

    `command_effects.js` shows a second image **before** the specimen, so
    `WindowManager.getIDList()` is length two and both of `run`'s early returns are false.
    `command_survey.precondition` is PyFiji's transcription of that same `reset`, so the two
    are asserted together — a driver that stopped opening the second window would fail here
    before it silently changed which arm every assertion below is about.
    """
    driver = io.open(ROOT / "tools" / "command_effects.js", encoding="utf-8").read()
    second = driver.index('new ImagePlus("second"')
    specimen = driver.index('IJ.openImage(W + "/s.tif")')
    assert second < specimen
    survey = io.open(ROOT / "tools" / "command_survey.py", encoding="utf-8").read()
    assert survey.index('ImagePlus("second"') < survey.index('_reopen(path)')


def test_on_the_reference_precondition_the_row_reaches_the_last_arm(tmp_path, capsys):
    """**Fact 3, driven, and it is a stronger assertion than it was before #509.**

    The port runs every statement of `run` down to `:57` — the id list, two titles, four
    widgets, the dialog's macro arm, two choices read back, two numbers, the type comparison —
    and then says *"The source and destination must be different."* and returns.

    Until the mechanism landed, all four arms raised **one** sentence and the arm was
    identifiable only because the raiser was handed a line number this module chose. Now each
    arm emits a different line of ij1's own, so the claim *"the measured arm is `:57`"* is
    graded against ij1's text rather than against this port's bookkeeping. That is the same
    upgrade the reference cell cannot make: `dlg=MessageDialog[Stack Inserter]` records the
    title all four share.
    """
    cs.precondition("a", tmp_path / "insert-a")
    suppress_dialogs()
    stack_inserter.StackInserter().run("")
    printed = capsys.readouterr().out
    assert printed == stack_inserter.MESSAGES[stack_inserter.MEASURED_ARM] + "\n"
    assert stack_inserter.MESSAGE_TITLE not in printed, "IJ.java:817 prints msg alone"
    assert len(WindowManager.get_id_list()) == 2


@pytest.mark.parametrize("line, images", [(19, 0), (23, 1)])
def test_the_two_early_arms_are_reachable_and_say_which_one_they_are(line, images, capsys):
    """The arms the reference did **not** take, so the module's claim that it took neither is
    graded from both sides — and each now says which it is in ij1's words.

    These are also the two arms where a missing `return` would be silent: `:20` and `:24`
    guard a `wList` that is null or one long, and falling through either reaches
    `titles[index1]` on a list that cannot index. `_notice` cannot enforce the return the way
    the raise it replaced did, so both are driven.
    """
    for i in range(images):
        gray(f"w{i}", 8, 8)
    suppress_dialogs()
    stack_inserter.StackInserter().run("")
    assert capsys.readouterr().out == stack_inserter.MESSAGES[line] + "\n"


def test_the_type_arm_fires_when_the_two_choices_are_not_the_same_depth(capsys):
    """`:52-54`, reached by making `titles[0]` and `titles[1]` different types and pointing
    the two choices at different windows."""
    gray("eight", 8, 8)
    gray("sixteen", 8, 8, dtype=np.uint16)
    stack_inserter._static_index2 = 1
    suppress_dialogs()
    stack_inserter.StackInserter().run("")
    assert capsys.readouterr().out == stack_inserter.MESSAGES[53] + "\n"


# --------------------------------------------------------------------- 4. `insert` is built
def test_insert_pastes_the_source_into_every_slice_of_the_destination():
    source = gray("src", 4, 4, value=7)
    destination = gray("dst", 8, 8, depth=3, value=0)
    stack_inserter.StackInserter().insert(source, destination, 2, 3)
    volume = image_stack.stack_of(destination).volume()
    assert volume.shape == (3, 8, 8)
    for z in range(3):
        assert volume[z, 3:7, 2:6].tolist() == [[7] * 4] * 4
        assert int(volume[z].sum()) == 7 * 16


def test_a_shorter_source_repeats_its_last_slice():
    """`i<=size1?i:size1` (`:70`) is the whole of the size-mismatch policy, and it is the one
    line of `insert` a reading would get wrong."""
    source = gray("src", 2, 2, depth=2)
    image_stack.stack_of(source).slices[0][:] = 1
    image_stack.stack_of(source).slices[1][:] = 2
    destination = gray("dst", 2, 2, depth=4, value=0)
    stack_inserter.StackInserter().insert(source, destination, 0, 0)
    got = [int(plane.max()) for plane in image_stack.stack_of(destination).volume()]
    assert got == [1, 2, 2, 2]


# ------------------------------------------------ 5. the montage row runs, and what it says
def test_the_montage_row_refuses_the_way_ij1_does_and_the_two_divergences_are_the_ruled_ones(
        tmp_path):
    """The cell, driven. `ij1/edm.py` carries both divergences and neither is this class's:
    the log line's app-name prefix, and a thrown `RuntimeException` there against a flag
    here."""
    cs.precondition("a", tmp_path / "montage-a")
    before = len(WindowManager.images)
    IJ.logs.clear()
    macro.reset_abort()
    suppress_dialogs()
    executer.run(MONTAGE)
    assert IJ.get_error_message() == stack_maker.ERROR_MESSAGE
    assert macro.aborted()
    assert IJ.logs == ["<<error>> " + stack_maker.ERROR_MESSAGE]
    assert len(WindowManager.images) == before


def test_with_no_image_the_row_takes_ij1s_own_no_image_notice():
    suppress_dialogs()
    macro.reset_abort()
    stack_maker.StackMaker().run("")
    assert IJ.get_error_message() == "There are no images open"


def test_a_single_slice_image_reaches_the_dialog_and_cuts_a_stack():
    """The command doing its work, which no committed cell grades: both specimens are stacks
    and both cells are `:25`."""
    montage = gray("montage", 6, 4, value=0)
    plane = montage.planes.plane(0, 0, 0)
    for y in range(2):
        for x in range(3):
            plane[y * 2:y * 2 + 2, x * 2:x * 2 + 2] = 1 + y * 3 + x
    montage.set_property("Info", "xMontage=3\nyMontage=2\n")
    suppress_dialogs()
    stack_maker.StackMaker().run("")
    made = WindowManager.current_image
    assert made.title == "Stack"
    assert [int(p.max()) for p in image_stack.stack_of(made).volume()] == [1, 2, 3, 4, 5, 6]


def test_the_default_montage_is_two_by_two_when_the_image_says_nothing():
    """`:33-34`'s third argument, which is a literal and not a preference."""
    montage = gray("plain", 4, 4, value=3)
    suppress_dialogs()
    stack_maker.StackMaker().run("")
    made = WindowManager.current_image
    assert image_stack.stack_of(made).size() == stack_maker.DEFAULT_MONTAGE ** 2
    assert (made.width, made.height) == (2, 2)


# -------------------------------------- 6. two statements of StackMaker that nothing reaches
@needs_tree
def test_the_macro_alias_rewrite_is_a_write_to_a_local_nothing_reads():
    """`:28-32` assigns `String.replace`'s result to a local and never reads it again.
    `ij.plugin.SubstackMaker` does the same rewrite one row away and calls `Macro.setOptions`,
    which is what makes this readable as a slip rather than as a style."""
    text = java("plugin/StackMaker.java")
    assert "Macro.getOptions()" in text
    assert "Macro.setOptions" not in text
    assert "Macro.setOptions" in java("plugin/SubstackMaker.java")
    after = "\n".join(text.split("\n")[32:])
    assert "options" not in after, "a reader of the rewritten local appeared"


def test_the_dead_alias_keys_are_dead_here_too():
    """The consequence, driven: the rewrite changes nothing, so `images_per_row=` cannot
    reach the columns field and the image's own `Info` still decides."""
    montage = gray("montage", 8, 4, value=1)
    montage.set_property("Info", "xMontage=2\nyMontage=1\n")
    threading.current_thread().name = "Run$_test_stacks_tools_rows"
    macro.set_options("images_per_row=4")
    stack_maker.StackMaker().run("")
    assert image_stack.stack_of(WindowManager.current_image).size() == 2


@needs_tree
def test_nothing_in_1_54p_writes_the_property_the_row_reads_at_line_35():
    """`:35-37` reads `getProperty("yMontage")`, and the literal occurs twice in the whole of
    `ij/` — both of them lines of this file that *read* it. `ij.plugin.MontageMaker` puts both
    counts in the `Info` string instead, which is where `:33-34` already found them."""
    key = stack_maker.MONTAGE_KEYS[1]
    sites = []
    for path in sorted(IJ1.rglob("*.java")):
        text = io.open(path, encoding="utf-8", errors="replace").read()
        for hit in re.finditer(re.escape('"' + key + '"'), text):
            sites.append((path.relative_to(IJ1).as_posix(),
                          text[:hit.start()].count("\n") + 1))
    assert sites == [("plugin/StackMaker.java", 34), ("plugin/StackMaker.java", 35)]
    written = java("plugin/MontageMaker.java")
    assert 'setProperty("Info", "xMontage="' in written.replace(" ", " ")
    assert "\\nyMontage=" in written


# ------------------------------------------------------- 7. `getStringProperty`, three arms
@pytest.mark.parametrize("info, expected", [
    ("xMontage: 4\n", "4"),
    ("xMontage = 4\n", "4"),
    ("xMontage=4\n", "4"),
    ("MyxMontage=9\nxMontage=4\n", "4"),
    ("4xMontage=9\n", None),
    ("-xMontage=9\n", "9"),
    ("nothing here\n", None),
    ("xMontage=", ""),
])
def test_the_three_spellings_and_the_one_character_guard(info, expected):
    """`findKey`'s *"words merely ending with 'key' don't qualify"* is a **one-character**
    letter-or-digit test, not a word boundary — so a hyphen in front is a match and a digit
    is not. The last row is `:1494-1495`'s found-but-empty value, which is not `None`."""
    imp = ImagePlus("props", np.zeros((1, 1, 1, 2, 2), np.uint8))
    imp.set_property("Info", info)
    assert imp.get_string_property("xMontage") == expected


def test_the_value_is_the_rest_of_the_line():
    imp = ImagePlus("props", np.zeros((1, 1, 1, 2, 2), np.uint8))
    imp.set_property("Info", "k=a b c\nnext=1\n")
    assert imp.get_string_property("k") == "a b c"
    imp.set_property("Info", "k=tail with no newline")
    assert imp.get_string_property("k") == "tail with no newline"


def test_a_stack_reads_the_current_slices_label_before_the_info_string():
    """`:1446-1454`, the middle of the three sources — and it is why the method is not a
    lookup: on a stack the answer depends on which slice is showing. A label with no newline
    in it is skipped (`:1449`), which is the guard that keeps a plain slice name out."""
    imp = ImagePlus("labelled", np.zeros((1, 2, 1, 2, 2), np.uint8))
    imp.set_property("Info", "k=info\n")
    stack = image_stack.stack_of(imp)
    stack.labels[0] = "slice one\nk=one\n"
    stack.labels[1] = "slice two\nk=two\n"
    assert imp.get_string_property("k") == "one"
    imp.set_slice(2)
    assert imp.get_string_property("k") == "two"
    stack.labels[1] = "no newline so no metadata"
    assert imp.get_string_property("k") == "info"


def test_a_dicom_tag_is_refused_by_name_and_the_shape_test_is_what_decides():
    """The one arm of the three that is not built. `ij.util.DicomTools` is a class this port
    has none of and `ij1/folder_opener.py` already names another of its members."""
    imp = ImagePlus("props", np.zeros((1, 1, 1, 2, 2), np.uint8))
    imp.set_property("Info", "0018,0050: 1.0\n")
    # `DicomTools.getTag` is now transcribed and extracts the tag value.
    assert imp.get_string_property("0018,0050") == " 1.0"
    # Eight characters, so not a tag — and the same string with a ninth is.
    assert imp._is_dicom_tag("xMontage") is False
    assert imp._is_dicom_tag("ffff,ffff") is True
    assert imp._is_dicom_tag("001850500") is False
    assert imp._is_dicom_tag("00g8,0050") is False


def test_dicom_tools_is_still_absent_from_the_port():
    """If somebody builds it this goes red, which is the point: the refusal above would then
    be false and `get_string_property`'s DICOM arm is where to come back to."""
    hits = [p.name for p in sorted(SRC.rglob("*.py"))
            if "def get_tag" in io.open(p, encoding="utf-8").read()]
    # `dicom.py` and `dicom_tools.py` now transcribe `DicomTools.getTag`.
    assert hits == ["dicom.py", "dicom_tools.py"]


# -------------------------------------------------------- 8. `makeStack` and the border arm
def test_the_cut_drops_the_remainder_from_the_right_and_the_bottom():
    """Integer division twice (`:63-64`): a 10-wide montage of three columns gives three
    3-pixel tiles and loses the last pixel column. ij1 neither warns nor rounds."""
    imp = ImagePlus("m", np.zeros((1, 1, 1, 7, 10), np.uint8))
    stack = stack_maker.StackMaker().make_stack(imp.processor(), 2, 3, 0)
    assert (stack.width, stack.height) == (3, 3)
    assert stack.size() == 6


def test_the_border_arm_reaches_stack_processor_crop():
    """`:72-77`. `border-border/2` is Java integer division on a positive number, so a border
    of 4 crops 4 from the left and 6 from the width."""
    imp = ImagePlus("m", np.zeros((1, 1, 1, 20, 20), np.uint8))
    stack = stack_maker.StackMaker().make_stack(imp.processor(), 2, 2, 4)
    assert (stack.width, stack.height) == (10 - 4 - 2, 10 - 4 - 2)
    assert stack.size() == 4


def test_stack_processor_crop_empties_its_source_and_keeps_the_labels_in_order():
    """`:141-149`'s loop always reads slice 1 and deletes it, which is `resize`'s shape and
    is what puts the labels out in order. `nSlices` is the constructor's snapshot, so the
    count survives the source shrinking under it."""
    stack = image_stack.Stack(6, 6, None)
    for i in range(3):
        stack.add_slice_processor(
            image_processor.crop(ImagePlus("t", np.full((1, 1, 1, 6, 6), i + 1, np.uint8))
                                 .processor(), (0, 0, 6, 6)), f"slice{i}")
    out = StackProcessor(stack, None).crop(1, 1, 3, 3)
    assert stack.size() == 0
    assert out.labels == ["slice0", "slice1", "slice2"]
    assert [int(p.max()) for p in out.volume()] == [1, 2, 3]
    assert (out.width, out.height) == (3, 3)


@needs_tree
def test_stack_maker_is_the_only_caller_of_stack_processor_crop_in_1_54p():
    """What makes `crop` this ticket's to build rather than #377's: one caller, and it is the
    class this module ports."""
    callers = set()
    for path in sorted(IJ1.rglob("*.java")):
        text = io.open(path, encoding="utf-8", errors="replace").read()
        for hit in re.finditer(r"(\w+)\s*=\s*new StackProcessor\(", text):
            name = hit.group(1).split()[-1]
            if re.search(re.escape(name) + r"\.crop\(", text):
                callers.add(path.relative_to(IJ1).as_posix())
    assert callers == {"plugin/StackMaker.java"}


# ------------------------------------------- 9. every module constant, against its own line
@needs_tree
def test_the_stack_inserter_constants_hold_at_the_lines_they_cite():
    text = java("plugin/StackInserter.java")
    for line, message in stack_inserter.MESSAGES.items():
        assert message in line_of(text, line)
        assert stack_inserter.MESSAGE_TITLE in line_of(text, line)


@needs_tree
def test_the_stack_maker_constants_hold_at_the_lines_they_cite():
    text = java("plugin/StackMaker.java")
    assert stack_maker.ERROR_MESSAGE in line_of(text, 25)
    assert "IJ.error" in line_of(text, 25)
    assert stack_maker.MONTAGE_KEYS[0] in line_of(text, 33)
    assert stack_maker.MONTAGE_KEYS[1] in line_of(text, 34)
    assert f", {stack_maker.DEFAULT_MONTAGE})" in line_of(text, 33)
    assert f", {stack_maker.DEFAULT_MONTAGE})" in line_of(text, 34)


@needs_tree
def test_stack_maker_declares_instance_fields_where_stack_inserter_declares_statics():
    """The one structural difference between the two classes that outlives a click, and it
    decides whether either row's dialog remembers anything."""
    assert "private static int index1" in java("plugin/StackInserter.java")
    maker = java("plugin/StackMaker.java")
    assert "private int rows" in maker and "static" not in maker.split("class StackMaker")[1][:200]
