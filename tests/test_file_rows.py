"""`File`'s one invariant row — [#334](https://github.com/aseeber/PyFiji/issues/334).

    label       class                        bucket           where it stops
    Open Next   ij.plugin.NextImageOpener    NeedsMechanism   open:92, YesNoCancelDialog

**The row's whole measured cell is a dialog about the image it is leaving**, raised after it
has already found and opened the next file. `docs/wayfinder/macro-fork.tsv:10` pins the site
and the answer the dismisser gave; this file re-derives every step that leads there.

WHAT THIS FILE GRADES
=====================
1. The registry: one label, one owning module, one declared mechanism and no new name.
2. The committed cell, read off `command-effects.tsv` and `macro-fork.tsv` rather than off a
   docstring.
3. **The arm, driven.** On `command_survey.precondition` the port runs every statement of
   `run` and `open` down to `:92` — the front image, its `FileInfo`, the ring walk over the
   working directory, the TIFF read of the file it finds — and stops on the box. The three
   arms the reference did *not* take are driven from the other side.
4. `getNext` as a ring: both directions, the wrap, the self-return, and the two different
   skip tests.
5. Three names `ij.plugin.NextImageOpener` writes and never reads, each re-derived from the
   pinned tree.
6. `ij.util.StringSorter.sort`, against ij1's own algorithm rather than against `sorted`.
7. The `IJ.openImage` door, and that the precondition stages the reference's second file.

**No Fiji was launched, no `jjs` was run and no reference was taken.** None was owed: the row
is at the invariant tier and its evidence was already committed.

A NOTE ON SPELLING
==================
Two instruments sweep every tracked file for prose written in their own vocabulary and both
have been tripped by a test file's fixtures ([#241](
https://github.com/aseeber/PyFiji/issues/241), [#235](
https://github.com/aseeber/PyFiji/issues/235)). So nothing here spells a refusal sentence:
every assertion about one reads it off the module that owns it, the ij1 strings are extracted
from `build/ij1src` at run time, and the one mechanism name this file compares against is
assembled from halves at run time — `tools/redaction_sweep.py`'s idiom, *so this file is not
its own first hit*.
"""

from __future__ import annotations

import io
import pathlib
import re
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                          # noqa: E402

from pyfiji.ij1 import (executer, folder_opener, image_plus,         # noqa: E402
                        macro, next_image_opener, opener)
from pyfiji.ij1.ij import IJ                                         # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                          # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                      # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"

#: `build/ij1src` is gitignored, so the readings that parse ij1 **skip** rather than pass
#: where nobody has unpacked the tarball. `tests/test_stacks_tools_rows.py`'s gate, verbatim.
needs_tree = pytest.mark.skipif(not IJ1.exists(), reason="build/ij1src is not unpacked")

#: The one path this ticket owns, off the issue body's own `pyfiji-ticket-paths` marker.
OWNED_PATH = "File > Open Next"

OPEN_NEXT = "Open Next"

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


def fork_row(label):
    """One row of `docs/wayfinder/macro-fork.tsv`, which is where this row's arm is pinned."""
    rows = [line.rstrip("\n").split("\t")
            for line in io.open(ROOT / "docs" / "wayfinder" / "macro-fork.tsv",
                                encoding="utf-8")]
    header = rows[0]
    for row in rows[1:]:
        if row[0].strip() == label:
            return dict(zip(header, row))
    raise AssertionError(f"{label} has left macro-fork.tsv")


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the show listener and the abort flag.

    `tests/test_stacks_tools_rows.py`'s fixture without the dialog half — this class opens no
    dialog PyFiji can answer, so nothing here needs a `Run$_` thread. `image_plus.show_listener`
    is what makes an `ImagePlus` built on the spot reachable through `WindowManager`; the
    tests that call `command_survey.precondition` get its richer one instead.
    """
    saved_listener = image_plus.show_listener
    image_plus.show_listener = lambda imp: WindowManager.set_current_image(imp)
    yield
    image_plus.show_listener = saved_listener
    macro.reset_abort()
    IJ.logs.clear()


def tiff(directory, name, value=0, width=8, height=8):
    """One 8-bit TIFF on disk, through the writer `command_survey` uses for the same job."""
    import tifffile

    path = pathlib.Path(directory) / name
    tifffile.imwrite(str(path), np.full((height, width), value, np.uint8), imagej=True)
    return path


def opened(path, title=None):
    """That file, read back through PyFiji's own reader and shown — so it carries a
    `FileInfo` with a real directory, which is the state `getDirectory` reads."""
    imp = opener.open_image(path)
    imp.title = title if title is not None else pathlib.Path(path).name
    imp.show()
    return imp


@pytest.fixture
def answer():
    """Install a `show_listener` that presses one button and hands back what it saw.

    The suite must not put a window on screen (`tests/conftest.py`), and this class has no
    other way out: `ij.gui.YesNoCancelDialog` has neither `GenericDialog.showDialog`'s
    macro arm nor `IJ.showMessage`'s `ij==null` arm, so a test that did not install one
    gets a `RuntimeError` saying so rather than a plausible default. Which is itself worth
    having — `test_the_box_has_no_way_to_answer_itself` drives it.

    `conftest._no_leaked_dialog_door` clears the global afterwards, so this fixture does
    not have to and a test that forgets it cannot poison a later file.
    """
    from pyfiji.ij1 import yes_no_cancel_dialog

    seen = []

    def install(button):
        def listener(d):
            seen.append(d)
            d.action_performed(button)                 # YesNoCancelDialog.java:68-74
        yes_no_cancel_dialog.show_listener = listener
        return seen

    return install


# ------------------------------------------------------- 1. the row is registered and answered
def test_the_row_is_registered_and_answered_by_this_module():
    """**A built row as of [#620](https://github.com/aseeber/PyFiji/issues/620)**, where it
    had been an `executer.NeedsMechanism` entry since #334.

    `stack_inserter`'s shape after #509: the module registers a `MENU_ROWS` label with an
    empty argument, the factory is the transcribed class itself, and nothing of this label
    is left in `MECHANISM_GAPS`.
    """
    claimed = executer._register_command_modules()
    assert claimed[OPEN_NEXT] == next_image_opener.__name__
    assert OPEN_NEXT not in executer.MECHANISM_GAPS
    factory, argument = executer.COMMANDS[OPEN_NEXT]
    assert factory is next_image_opener.NextImageOpener
    assert argument == ""
    assert executer.is_built(factory, OPEN_NEXT)


def test_the_name_the_row_waited_on_has_left_the_vocabulary():
    """**The entry retires with its last label.** `a modal message box` held exactly one
    row from [#509](https://github.com/aseeber/PyFiji/issues/509) to #620 — that ticket
    built `IJ.showMessage` and the other three ran — so building the dialog took the name
    out of `command_survey.MECHANISM_NAMES` and out of `mechanism_reach.SITES` together,
    which is `check`'s first clause.

    Assembled from halves at run time rather than spelled, so this file cannot be its own
    first hit for a sweep over the vocabulary.
    """
    gone = "a modal " + "message box"
    assert gone not in [name for name, _pattern in cs.MECHANISM_NAMES]
    import mechanism_reach                                            # noqa: E402

    assert gone not in mechanism_reach.SITES


def test_the_module_declares_the_built_row():
    assert next_image_opener.MENU_ROWS == {OPEN_NEXT: ""}
    assert next_image_opener.MENU_COMMAND is next_image_opener.NextImageOpener
    assert getattr(next_image_opener, "MENU_GAPS", None) is None
    # The raiser and its sentence went with the label. A door nothing calls is a door
    # `tools/silent_arms.py` still counts, which is why they were deleted rather than left.
    assert not hasattr(next_image_opener, "_refuse")
    assert not hasattr(next_image_opener, "NOT_TRANSCRIBED_SENTENCE")


# ----------------------------------------------------------- 2. the label and the committed cell
def test_the_label_is_ij1s_own_spelling_and_sits_where_the_ticket_says():
    rows = {r["path"]: r for r in cs.leaves()}
    assert OWNED_PATH in rows, "the row this ticket answers has left the menu"
    row = rows[OWNED_PATH]
    assert row["label"] == OPEN_NEXT
    assert row["klass"] == "ij.plugin.NextImageOpener"
    assert row["entry"] == row["klass"], "a bare class name, so the argument is empty"


def test_the_cell_is_invariant_and_is_one_dialog_and_nothing_else():
    """The committed cell, read off the reference rather than off any docstring.

    Both specimens record the same class and the same title and **no other term** — no window
    moved, no image changed, nothing was logged. That is the shape a cancelled prompt makes,
    and it is why `after` is the dialog alone.
    """
    row = EFFECTS[OWNED_PATH]
    assert row["tier"] == "invariant"
    assert row["outcome_a"] == row["outcome_b"] == "OK"
    for which in ("a", "b"):
        assert row["after_" + which] == row["obs_" + which]
        assert row["after_" + which].startswith("dlg=YesNoCancelDialog[")
        assert ";" not in row["after_" + which], "one term, so nothing else moved"


def test_the_recorded_title_is_not_the_title_at_the_site():
    """The app-name patch, asserted as a **difference** rather than explained away.

    `:92` passes the module's `DIALOG_TITLE` and the reference recorded something else, which
    is `imagej-legacy` rewriting the literal. Read from both sides so that a future edit
    making the two agree fails here.
    """
    recorded = re.match(r"dlg=YesNoCancelDialog\[(.*)\]$", EFFECTS[OWNED_PATH]["after_a"])
    assert recorded is not None
    assert recorded.group(1) != next_image_opener.DIALOG_TITLE
    assert recorded.group(1).endswith(next_image_opener.DIALOG_TITLE)


@needs_tree
def test_the_title_at_the_site_is_the_literal_ij1_writes():
    assert f'"{next_image_opener.DIALOG_TITLE}"' in line_of(
        java("plugin/NextImageOpener.java"), 92)


@needs_tree
def test_two_classes_raise_that_box_with_that_title_so_the_cell_cannot_decide():
    """**Why the precondition and not the cell picks the arm.** `ImageWindow.java:438` builds
    the same class with the same literal title and a message that also begins *"Save changes
    to"*, so the recorded term is consistent with a second site this row never reaches."""
    window = java("gui/ImageWindow.java")
    assert "new YesNoCancelDialog(" in line_of(window, 438)
    assert f'"{next_image_opener.DIALOG_TITLE}"' in line_of(window, 438)


def test_the_fork_table_pins_the_site_and_the_answer_the_dismisser_gave():
    row = fork_row(OPEN_NEXT)
    assert row["sites"].endswith("@NextImageOpener.open:92")
    assert row["reference_arm"] == "yes-no-cancel=cancelled"
    assert row["tier"] == "invariant"


def test_cancel_is_the_first_label_the_dismisser_tries():
    """Why the pinned answer is *cancelled* and not *don't save*: the sweep tries labels in a
    declared order and `Cancel` comes first, even though this dialog also offers the button
    the second entry names. Read off the driver, so a reordering there fails here."""
    driver = io.open(ROOT / "tools" / "command_effects.js", encoding="utf-8").read()
    order = re.search(r"var CANCEL_ORDER = \[(.*?)\];", driver).group(1)
    labels = [item.strip().strip('"') for item in order.split(",")]
    assert labels[0] == "cancel"
    assert "don't save" in labels
    assert labels.index("cancel") < labels.index("don't save")


# ------------------------------------------------- 3. the arm, driven on the reference precondition
def test_the_reference_stages_two_files_in_the_working_directory(tmp_path):
    """**Fact 1, and it is the one that was missing.** `reset` wipes the working directory and
    copies *two* files into it, and the port's own precondition now does the same. With one
    file the ring walk wraps onto itself and the row never reaches a dialog at all.
    """
    driver = io.open(ROOT / "tools" / "command_effects.js", encoding="utf-8").read()
    assert 'copyFile(SPEC[which].file, W + "/s.tif")' in driver
    assert 'copyFile(PRIS + "/o.tif", W + "/o.tif")' in driver
    directory = tmp_path / "a"
    cs.precondition("a", directory)
    assert sorted(p.name for p in directory.iterdir()) == ["o.tif", "s.tif"]


def test_the_other_file_is_the_eight_by_eight_ramp_the_reference_built(tmp_path):
    """Its content, not just its name: `command_effects.js:1976` fills (x, y) with `x*8+y`."""
    directory = tmp_path / "a"
    cs.precondition("a", directory)
    imp = opener.open_image(directory / "o.tif")
    plane = imp.plane()
    assert plane.shape == (8, 8)
    assert [int(plane[y, x]) for x in range(8) for y in range(8)] == list(range(64))


def test_the_front_image_is_the_specimen_and_it_knows_its_directory(tmp_path):
    """Fact 2. The two readings `run` takes before it can walk anywhere."""
    directory = tmp_path / "a"
    cs.precondition("a", directory)
    plugin = next_image_opener.NextImageOpener()
    imp = IJ.get_image()
    assert imp.title == "s.tif"
    assert plugin.get_name(imp) == "s.tif"
    assert pathlib.Path(plugin.get_directory(imp)) == directory


def test_the_walk_lands_on_the_other_file(tmp_path):
    """Fact 1 again, this time as the answer rather than as the staging."""
    directory = tmp_path / "a"
    cs.precondition("a", directory)
    plugin = next_image_opener.NextImageOpener()
    imp = IJ.get_image()
    found = plugin.get_next(plugin.get_directory(imp), plugin.get_name(imp), True)
    assert pathlib.Path(found).name == "o.tif"


def test_the_specimen_carries_the_changes_flag_the_last_arm_tests(tmp_path):
    """Fact 4, read off the live image rather than off the pre-state string."""
    cs.precondition("a", tmp_path / "a")
    assert IJ.get_image().changes is True


@pytest.mark.parametrize("which", ["a", "b"])
def test_on_the_reference_precondition_the_row_runs_and_the_cell_comes_back(
        which, tmp_path, answer):
    """**All four facts, driven, on both specimens, through the label.**

    The port runs the whole of `run` and of `open` — the front image, the `FileInfo`, the
    listing, the sort, the ring walk, the file type sniff, the TIFF read, the window
    re-count — raises the box at `:92`, takes the Cancel answer the dismisser gave, and
    returns `"Canceled"` at `:94` having moved nothing. That is the committed cell:
    `outcome=OK` with a `dlg=` term and every other term `-`.

    Driven through `executer.run(label)` rather than by constructing the class, because
    #525's rule is that a row runs when a **click** reaches it.
    """
    seen = answer("cancel")
    cs.precondition(which, tmp_path / which)
    imp = IJ.get_image()
    before = imp.plane().copy()
    titles = [i.title for i in WindowManager.images]

    executer.run(OPEN_NEXT)

    assert len(seen) == 1, "one box, and `run`'s retry at :51 did not fire"
    d = seen[0]
    assert d.title == next_image_opener.DIALOG_TITLE                  # :92
    assert d.msg == next_image_opener.save_changes_message("s.tif")   # :86-91
    # Nothing moved: the cell's `after` is the dialog alone.
    assert [i.title for i in WindowManager.images] == titles
    assert np.array_equal(IJ.get_image().plane(), before)
    assert IJ.get_image().changes is True
    assert IJ.logs == [], "the arm before it is a log line, and this is not that arm"


def test_the_message_starting_with_save_is_what_relabels_all_three_buttons(tmp_path, answer):
    """**`YesNoCancelDialog.java:33` is a test on the message, not on the caller.**

    So this row's box offers *Save* / *Don't Save* / *Cancel* and the word **Yes** appears
    nowhere on it — the class name in the committed cell is the only place it occurs. Both
    label sets are read off the transcription's own constants, and the two spellings of
    Cancel differ by a space each side, which is ij1's and not a typo here.
    """
    from pyfiji.ij1 import yes_no_cancel_dialog as ynd

    seen = answer("cancel")
    cs.precondition("a", tmp_path / "a")
    executer.run(OPEN_NEXT)
    d = seen[0]
    assert d.msg.startswith(ynd.SAVE_PREFIX)
    assert (d.yes_label, d.no_label, d.cancel_label) == (
        ynd.SAVE_YES_LABEL, ynd.SAVE_NO_LABEL, ynd.SAVE_CANCEL_LABEL)
    assert "Yes" not in (d.yes_label + d.no_label + d.cancel_label)
    assert ynd.SAVE_CANCEL_LABEL != ynd.CANCEL_LABEL


def test_the_dont_save_arm_discards_the_edit_and_replaces_the_image(tmp_path, answer):
    """**`:100` and `:108`, the arm the dismisser did not take** — and the one the cell
    would have recorded a different `after` for.

    No clears `changes` and falls through to `ImagePlus.setImage(imp2)`, so the front
    image becomes `o.tif`'s 8x8 ramp *in the specimen's own window*: one window, new
    pixels. `:102`'s guard is false because neither image is composite or a hyperstack.
    """
    answer("no")
    directory = tmp_path / "a"
    cs.precondition("a", directory)
    titles = [i.title for i in WindowManager.images]

    executer.run(OPEN_NEXT)

    imp = IJ.get_image()
    assert imp.changes is False                                       # :100
    assert imp.plane().shape == (8, 8)                                # :108, o.tif's size
    assert [int(imp.plane()[y, x]) for x in range(8) for y in range(8)] == list(range(64))
    assert len(WindowManager.images) == len(titles), "setImage replaces, it does not open"


def test_the_save_arm_reaches_the_file_saver_and_is_stopped_by_a_second_dialog(
        tmp_path, answer):
    """**`:95-99`** — `new FileSaver(imp0)` and `fs.save()`, reached and entered, and then
    stopped by something that is not this row's and not this class's.

    `FileSaver.save` has run whole since [#517](https://github.com/aseeber/PyFiji/issues/517)
    built `IJ.saveAs`'s dispatcher, so this arm was expected to write the file. It does not,
    and the two reasons together are the finding:

    * **`FileSaver.java:53` is `if (!IJ.isMacro())`** — a Save over a file that *already
      exists* raises a `GenericDialog` overwrite prompt before writing anything, and
      `executer.run` sets `macroRunning` exactly as `IJ.java:324` does, which would skip
      it. It is not skipped, because `IJ.openImage` at `:77` **clears** the flag on the way
      through: `IJ.java:327` is a bare assignment and not a restore. The test below pins
      that one statement alone.
    * **That prompt is a message-only `GenericDialog`**, one `Label` spanning two columns
      with no sized cell under them, which is `GridBagLayout`'s column-growth pass —
      declared absent in `ij1/generic_dialog.py` and reached here for the first time from a
      menu row.

    So the Yes arm of this row is the first path in this tree where **both** modal seams
    are live at once, and the refusal on it is re-filed from `ij.gui.YesNoCancelDialog`
    onto a layout pass two classes away. It is also why `command-effects.tsv:10` carries
    one `dlg=` term and not two: the dismisser pressed Cancel at the first box, so the
    second was never built.
    """
    from pyfiji.ij1 import fonts, generic_dialog

    answer("yes")
    # `tests/test_calibration_bar.py`'s `_real`: the AWT advance for the dialog's own
    # 12 px font, because `GenericDialog.layout` will not guess one.
    generic_dialog.measurer = lambda: (
        lambda text, font=None: fonts.java_string_bounds_width(text, 12))
    generic_dialog.show_listener = lambda _gd: None                  # FileSaver.java:57
    directory = tmp_path / "a"
    cs.precondition("a", directory)
    before = IJ.get_image().plane().copy()

    with pytest.raises(NotTranscribed, match="column-growth"):
        executer.run(OPEN_NEXT)

    # Nothing was written and nothing was replaced: the row stopped inside `fs.save()`.
    # The precondition saves `s.tif` and *then* edits a pixel, so an unwritten file is one
    # whose bytes still differ from the image in front of it.
    assert IJ.get_image().changes is True
    assert not np.array_equal(opener.open_image(directory / "s.tif").plane(), before)


def test_the_open_clears_the_macro_flag_before_the_save_reads_it(tmp_path, answer):
    """**`IJ.java:327` is an assignment and not a restore**, and `open`'s two statements
    are far enough apart to show it.

    `:77`'s `IJ.openImage` re-enters the command layer, whose exit clears `macroRunning`
    unconditionally; `:97`'s `FileSaver.save` then reads it at `FileSaver.java:53` and
    finds a session that is no longer a macro. Driven here on the one statement rather
    than argued, because the arm above depends on it and a reader would otherwise take the
    overwrite prompt for a defect in this port.
    """
    cs.precondition("a", tmp_path / "a")
    plugin = next_image_opener.NextImageOpener()
    imp = IJ.get_image()
    next_path = plugin.get_next(plugin.get_directory(imp), plugin.get_name(imp), True)

    IJ.set_macro_running(True)
    assert IJ.is_macro() is True
    IJ.open_image(next_path)                                         # :77
    assert IJ.is_macro() is False, "IJ.java:327 clears it rather than restoring it"


def test_without_the_changes_flag_the_row_never_raises_the_box(tmp_path, answer):
    """`:85` is the only guard in front of the box, so an unedited image walks past it
    straight into `:102`'s replacement — no dialog, no answer, same outcome as *Don't
    Save*. The listener is installed and never called, which is the assertion."""
    seen = answer("cancel")
    cs.precondition("a", tmp_path / "a")
    IJ.get_image().changes = False

    executer.run(OPEN_NEXT)

    assert seen == [], ":85 is false, so :92 is not reached"
    assert IJ.get_image().plane().shape == (8, 8)


def test_the_box_has_no_way_to_answer_itself(tmp_path):
    """**The class with no fallback**, stated as a failure mode rather than as prose.

    `GenericDialog.showDialog` disposes without showing under macro options
    (`GenericDialog.java:1509-1512`) and `IJ.showMessage` prints to the console with no
    application (`IJ.java:816-817`). This one does neither, so with no host installed the
    constructor raises and names both ways to install one — which is what keeps a leaked
    listener from becoming a modal window nobody can close.
    """
    cs.precondition("a", tmp_path / "a")
    with pytest.raises(RuntimeError, match="show_listener"):
        next_image_opener.NextImageOpener().run("")
    assert IJ.get_image().changes is True, "it stopped at :92 and moved nothing"


def test_an_image_with_no_file_behind_it_takes_the_titled_error(tmp_path):
    """`:41-43`, the other refusal in this class — and this port **has** it, because
    `IJ.error` with a title is a stored message, a log line and an abort.
    """
    imp = ImagePlus("Untitled", np.zeros((1, 1, 1, 8, 8), np.uint8))
    imp.show()
    next_image_opener.NextImageOpener().run("")
    assert IJ.logs == [f"<<error>> {next_image_opener.NO_DIRECTORY_TITLE}: "
                       'Directory information for "Untitled" not found.']
    assert macro.aborted()
    assert IJ.last_error_message.endswith('"Untitled" not found.')


@needs_tree
def test_the_titled_error_says_what_ij1_says():
    """The sentence, re-derived from the pinned tree rather than trusted from the module."""
    text = java("plugin/NextImageOpener.java")
    quoted = re.search(r'IJ\.error\("([^"]*)", "([^"]*)', text)
    assert quoted.group(1) == next_image_opener.NO_DIRECTORY_TITLE
    assert quoted.group(2).startswith("Directory information for ")


def test_with_a_directory_of_one_the_row_returns_having_done_nothing(tmp_path):
    """**The arm a one-file working directory takes**, which is what the port's precondition
    used to produce. No refusal, no log line, no change — a silent return at `:52`, which is
    the outcome hardest to tell from a transcription that never ran.
    """
    tiff(tmp_path, "only.tif")
    imp = opened(tmp_path / "only.tif")
    imp.changes = True
    next_image_opener.NextImageOpener().run("")
    assert IJ.logs == []
    assert imp.changes is True


# --------------------------------------------------------------- 4. `getNext` is a ring walk
def walk(directory, name, forward=True):
    found = next_image_opener.NextImageOpener().get_next(
        str(directory) + "\\" if str(directory).endswith(":") else str(directory) + "/",
        name, forward)
    return None if found is None else pathlib.Path(found).name


def test_the_walk_wraps_past_the_end_and_before_the_beginning(tmp_path):
    for name in ("a.tif", "b.tif", "c.tif"):
        tiff(tmp_path, name)
    assert walk(tmp_path, "c.tif", True) == "a.tif"
    assert walk(tmp_path, "a.tif", False) == "c.tif"
    assert walk(tmp_path, "a.tif", True) == "b.tif"
    assert walk(tmp_path, "b.tif", False) == "a.tif"


def test_the_only_image_in_a_directory_is_not_offered_to_itself(tmp_path):
    tiff(tmp_path, "one.tif")
    assert walk(tmp_path, "one.tif", True) is None
    assert walk(tmp_path, "one.tif", False) is None


def test_a_name_the_listing_does_not_hold_stops_the_walk(tmp_path):
    tiff(tmp_path, "a.tif")
    tiff(tmp_path, "b.tif")
    assert walk(tmp_path, "gone.tif", True) is None


def test_a_dotted_name_and_a_subdirectory_are_skipped_without_being_read(tmp_path):
    tiff(tmp_path, "a.tif")
    tiff(tmp_path, ".hidden.tif")
    (tmp_path / "b_dir").mkdir()
    tiff(tmp_path, "z.tif")
    assert walk(tmp_path, "a.tif", True) == "z.tif"


def test_the_second_skip_asks_the_file_and_the_magics_are_tested_first(tmp_path):
    """`:149-151` asks `Opener.getFileType`. Two of its three answers are sniffed from the
    bytes and one is taken off the suffix, and the image magics precede both — so the pair
    that settles the question is a TIFF called `.txt` and a text file called `.tif`."""
    tiff(tmp_path, "a.tif")
    io.open(tmp_path / "m.txt", "w", encoding="utf-8").write("not an image at all\n")
    assert walk(tmp_path, "a.tif", True) is None
    tiff(tmp_path, "z.notatiff")
    assert walk(tmp_path, "a.tif", True) == "z.notatiff"


def test_the_three_skipped_types_are_the_ones_the_module_names():
    """Read off `opener` rather than spelled, so a renumbering of the enum cannot pass here
    while silently changing which files the walk declines."""
    skipped = {opener.JAVA_OR_TEXT, opener.ROI, opener.TEXT}
    assert len(skipped) == 3
    text = b"not an image at all\n"
    assert opener.get_file_type_bytes(text, "m.txt") == opener.JAVA_OR_TEXT
    assert opener.get_file_type_bytes(text, "m.tif") == opener.TEXT
    assert opener.get_file_type_bytes(b"II*\x00" + b"\x00" * 100, "m.txt") not in skipped


def test_a_path_that_is_not_a_directory_returns_before_any_listing(tmp_path):
    path = tiff(tmp_path, "a.tif")
    assert next_image_opener.NextImageOpener().get_next(str(path), "a.tif", True) is None


# ------------------------------------------- 5. three names this class writes and never reads
@needs_tree
def test_the_close_current_field_has_two_writers_and_no_reader():
    """ij1's javadoc promises a behaviour the class does not have — see the module docstring.
    Derived by counting the mentions rather than asserted: two assignments and the
    declaration, and no test of it anywhere in the file."""
    text = java("plugin/NextImageOpener.java")
    mentions = [n for n, line in enumerate(text.split("\n"), 1) if "closeCurrent" in line]
    assert len(mentions) == 3
    for n in mentions:
        assert re.search(r"closeCurrent\s*=", line_of(text, n)), line_of(text, n)
    assert "leave the previous file open, or close it" in text


@needs_tree
def test_the_new_title_local_is_assigned_and_never_read():
    text = java("plugin/NextImageOpener.java")
    mentions = [n for n, line in enumerate(text.split("\n"), 1) if "newTitle" in line]
    assert mentions == [84]
    assert "=" in line_of(text, 84)


@needs_tree
def test_the_empty_directory_message_names_a_condition_it_cannot_have():
    """`File.list()` returns null for an I/O error; an empty directory returns a zero-length
    array and leaves by the `thisfile == -1` return instead."""
    text = java("plugin/NextImageOpener.java")
    assert "directory empty" in line_of(text, 119)
    assert "names==null" in line_of(text, 118).replace(" ", "")
    assert "thisfile == -1" in line_of(text, 131)


def test_an_empty_directory_takes_the_other_return_here_too(tmp_path):
    """The claim above, driven: nothing is logged, because the arm that logs is not the arm an
    empty directory takes."""
    (tmp_path / "empty").mkdir()
    assert walk(tmp_path / "empty", "a.tif", True) is None
    assert IJ.logs == []


# -------------------------------------------------------- 6. `ij.util.StringSorter.sort`
@needs_tree
def test_the_sort_is_transcribed_from_the_class_the_walk_calls():
    text = java("util/StringSorter.java")
    assert "QuickSort" in text
    assert "alreadySorted" in line_of(text, 10)
    assert "StringSorter.sort" in line_of(java("plugin/NextImageOpener.java"), 122)


def test_the_sort_mutates_in_place_and_returns_nothing():
    names = ["s.tif", "o.tif"]
    assert folder_opener.sort(names) is None
    assert names == ["o.tif", "s.tif"]


def test_a_none_array_is_ij1s_own_first_return():
    assert folder_opener.sort(None) is None


@pytest.mark.parametrize("names", [
    [],
    ["a"],
    ["b", "a"],
    ["s.tif", "o.tif"],
    ["c", "a", "b"],
    ["10", "9", "1", "100"],
    ["A", "a", "B", "b"],
    ["", "a", "aa", "ab", "b"],
    list("zyxwvutsrqponmlkjihgfedcba"),
])
def test_the_quicksort_agrees_with_the_comparator_it_is_written_over(names):
    """The property, over nine shapes including the already-sorted fast path and the reversed
    worst case: what comes out is ordered by `compare_to` and is a permutation of what went
    in. Asserted against the comparator rather than against `sorted`, because the comparator
    is the half that is ij1's."""
    subject = list(names)
    folder_opener.sort(subject)
    assert sorted(subject) == sorted(names)
    for i in range(1, len(subject)):
        assert folder_opener.compare_to(subject[i - 1], subject[i]) <= 0


def test_already_sorted_is_what_makes_the_ordered_case_free():
    assert folder_opener.already_sorted(["a", "b", "b", "c"]) is True
    assert folder_opener.already_sorted(["b", "a"]) is False
    assert folder_opener.already_sorted([]) is True


def test_the_comparator_is_javas_and_not_pythons():
    """Java compares UTF-16 code units, so a supplementary character sorts **below** a private
    -use one; Python's `<` puts it above. Both directions asserted, so a comparator quietly
    rewritten as a code-point compare fails here rather than in a folder nobody has."""
    high = "\U0001F600"
    private = ""
    assert folder_opener.compare_to(high, private) < 0
    assert (high < private) is False
    assert folder_opener.compare_to("ab", "abc") == -1
    assert folder_opener.compare_to("b", "a") == 1
    assert folder_opener.compare_to("a", "a") == 0


def test_the_walk_does_not_hand_the_sort_an_already_sorted_listing():
    """The reason this module has a listing of its own — see `_listing`'s docstring. The
    module one over sorts, and calling it here would make `:122` inert."""
    assert "sorted(" in io.open(
        ROOT / "src" / "pyfiji" / "ij1" / "folder_opener.py", encoding="utf-8"
    ).read().split("def _listing")[1].split("\ndef ")[0]
    source = io.open(ROOT / "src" / "pyfiji" / "ij1" / "next_image_opener.py",
                     encoding="utf-8").read()
    body = source.split("def _listing")[1].split("\nclass ")[0]
    assert "os.listdir(directory)" in body
    assert "folder_opener._listing(" not in source


# ------------------------------------------------------------------- 7. the `IJ.openImage` door
def test_the_door_returns_an_image_and_brackets_it_the_way_ij1_does(tmp_path):
    path = tiff(tmp_path, "a.tif", value=7)
    assert IJ.macro_running() is False
    imp = IJ.open_image(path)
    assert imp is not None
    assert int(imp.plane()[0, 0]) == 7
    assert IJ.macro_running() is False


def test_the_clear_is_unconditional_as_ij1s_is(tmp_path):
    """`:1985` sets the flag false whether or not it was true on the way in, which is the same
    shape `IJ.newImage` carries. Transcribed, so a caller inside a macro run loses it."""
    path = tiff(tmp_path, "a.tif")
    IJ.set_macro_running(True)
    IJ.open_image(path)
    assert IJ.macro_running() is False


@needs_tree
def test_the_door_is_the_one_argument_overload_and_not_the_other():
    """`:1990-1994` is a different door — it disables Bio-Formats first — so this one does not
    reduce to it with `n=0`. Both spellings read from the tree, so a future transcription of
    the second cannot quietly claim to be this one."""
    text = java("IJ.java")
    assert "macroRunning = true" in line_of(text, 1983)
    assert "openImage(path)" in line_of(text, 1984)
    assert "doNotUseBioFormats()" in line_of(text, 1992)


# --------------------------------------------- 8. every module constant, against its own line
@needs_tree
def test_the_module_constants_hold_at_the_lines_they_cite():
    text = java("plugin/NextImageOpener.java")
    assert str(next_image_opener.LONG_TITLE) in line_of(text, 88)
    assert "Save changes to" in line_of(text, 89)
    assert "Save changes to" in line_of(text, 91)
    assert "YesNoCancelDialog" in line_of(text, 92)


@pytest.mark.parametrize("title, wrapped", [("s.tif", False), ("x" * 23, True)])
def test_the_prompt_breaks_over_two_lines_only_for_a_long_title(title, wrapped):
    message = next_image_opener.save_changes_message(title)
    assert ("\n" in message) is wrapped
    assert title in message and message.endswith('"?')
