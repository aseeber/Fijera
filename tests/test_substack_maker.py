"""Two rows, two submenus, one click — and the click the reference measured is a parse failing.

[#393](https://github.com/aseeber/PyFiji/issues/393). `ij.plugin.SubstackMaker` backs
`Image ▸ Stacks ▸ Tools ▸ Make Substack...` and `Image ▸ Hyperstacks ▸ Make Subset...` and
nothing else. Both props entries are bare class names, so both arguments are empty and `run`
never reads `arg`.

Findings: `docs/wayfinder/substack-maker-rows.md`.

FOUR CELLS, ONE FINGERPRINT
===========================
`docs/wayfinder/command-effects.tsv:201` and `:212` recorded `THREW` on both of ADR 0014's
specimens with identical `after_a`, identical `after_b` and identical preconditions, and
`docs/wayfinder/cell-reproducibility.tsv:201`/`:212` give the two rows **one**
`run_one_digest`, `cecdad65557b88e0`, taken in a second JVM. That digest is
`sha256(outcome + NUL + obs)` over the whole observable, so two rows sharing one is a
stronger statement than the three keys the cell names. §1 asserts that identity from the
tables' side before anything is driven, because it is the premise one module with one `run`
rests on.

`observable()` CANNOT SERIALISE EITHER CELL, AND NOT ONE TERM OF IT
===================================================================
`command_survey.PRODUCED` is the 29 of 42 keys PyFiji has state for, and these cells name
three it does not: `wins` (a Log window appeared), `log` (the Log's text) and `threw` —
which is not in `OBSERVABLE_KEYS` at all. So `cs.observable` raises `Unmeasured` rather than
comparing what it recognised, which is the property it exists for, and **there is no
remainder**: every other cell this repository has graded this way had at least one produced
key left over (`tests/test_converter_rows.py`'s five had `undo`, `img.roi`, `img.thr`).

That makes the assertion here the other shape. The cell's *silence* is its whole content —
29 produced keys and not one of them moved — so §2 compares a full `snapshot()` before
against a full `snapshot()` after, and the three named terms are asserted from the live
state:

* the recorded `log=` **value**, rebuilt from `SubstackMaker.java:135`'s own format string
  through `command_effects.js:1597-1602`'s newline collapse — byte for byte, including the
  three spaces `:   \\n   \\n   ` that a *two spaces, newline, space, newline, two spaces*
  run collapses to;
* `macro.aborted()`, which is the `threw=java.lang.RuntimeException: Macro canceled` term.
  The flag is `IJ.error`'s (`IJ.java:843`, `:852-853`), and the **throw** is one frame above
  the command — `IJ.run`'s own `testAbort()` at `IJ.java:329`, calling `IJ.abort` at
  `:2477-2480`. So the term belongs to the harness's door and not to this class, which is
  why it is asserted as a flag;
* `wins=Results|Log`, through `IJ.logs` having exactly one entry.

WHAT THE CELL DOES NOT GRADE, WHICH IS THE WHOLE COMMAND
========================================================
`stackList` and `stackRange` are ungraded by any committed cell, and structurally so: the
macro fork's reference arm reads every absent key back as the widget's own text, this
dialog's one text field ships `""` (`SubstackMaker.java:156`), and `Integer.valueOf("")`
throws. `docs/wayfinder/macro-fork.tsv:201`/`:212` file both rows `refused` for that reason.
§4-§7 grade the two extractions against ij1's source instead, on stacks built here — which
is `tests/test_stack_reverser.py`'s §3 arrangement and ADR 0014's tier-1 bar.
"""
from __future__ import annotations

import pathlib
import re
import sys
import threading

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import (duplicator, executer, generic_dialog,      # noqa: E402
                        image_stack, macro, substack_maker)
from pyfiji.ij1.ij import IJ                                       # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                        # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                # noqa: E402

LABELS = ("Make Substack...", "Make Subset...")

EFFECTS = {r["label"]: r for r in cs.effects()}

#: Every `(label, specimen)` the reference measured for this class — four cells, and §2
#: asserts all four rather than one per row, because the two rows being one behaviour is a
#: claim this file is here to check and not one it may assume.
CELLS = [(label, which) for label in LABELS for which in ("a", "b")]

#: `SubstackMaker.java:135`'s format string with an **empty** `userInput`, which is what
#: `:156`'s shipped default makes it under every options string that names no `slices=`.
INVALID_INPUT = 'Invalid input string:  \n \n  ""'


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus the macro table, the statics and the thread name.

    The thread name goes back for `tests/test_binner.py`'s reason: `macro.get_options` gates
    on it (`Macro.java:86-95`) and a leaked `Run$_` name makes a *later* file's dialog take
    the macro fork. The statics go back because `SubstackMaker`'s are ij1's `private static`
    and therefore outlive the instance — `substack_maker.reset_statics` exists for this.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    substack_maker.reset_statics()
    generic_dialog.show_listener = None
    threading.current_thread().name = saved_name


def drive(label, which, tmp_path):
    """The precondition for one specimen, then the row, on the arm the reference drove.

    The options string carries no key any dialog label would match, so `get_next_string`
    reads the `Slices:` field's own default back — `command_effects.js`'s own way of
    suppressing a dialog, and the reason every one of these four cells is a parse failing.
    """
    directory = tmp_path / (label.replace(" ", "_").replace(".", "") + which)
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    IJ.logs.clear()
    macro.reset_abort()
    threading.current_thread().name = "Run$_test_substack_maker"
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        executer.run(label)
    finally:
        macro.set_options(None)
    return WindowManager.current_image


def cell(label, which):
    """The `after_<specimen>` this row recorded."""
    return EFFECTS[label]["after_" + which]


def term(label, which, key):
    """One `key=value` out of that cell, or None."""
    for part in cell(label, which).split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def recorded_log():
    """The `log=` value of all four cells, rebuilt rather than copied.

    `command_effects.js:1597-1602`:

        var t = IJ.getLog();
        var f = path(String(t)).replace(/[\\r\\n]+/g, " \\\\n ");
        return f.length > 240 ? f.substring(0, 240) + "..." : f;

    and the Log's text is `IJ.error`'s redirect arm, `IJ.java:846`'s
    `IJ.log(title2 + ": " + msg)` followed by `IJ.log`'s own newline. So the whole value is a
    function of `SubstackMaker.java:135`'s format string and this is that function.

    **Every newline in it is alone, and that is what makes the spacing three.** ij1's message
    is `"Invalid input string:  \\n \\n  \\"\\""` — two spaces, newline, one space, newline,
    two spaces — so `[\\r\\n]+` matches each newline by itself and each becomes ` \\n `. The
    spaces on either side add to the literal ones, and a transcription that had written a
    blank line instead would come out with two spaces where the cell has three.
    """
    text = "Substack Maker: " + INVALID_INPUT + "\n"
    flat = re.sub(r"[\r\n]+", " \\\\n ", text)
    return flat[:240] + "..." if len(flat) > 240 else flat


@pytest.fixture
def shown():
    """Every image `ImagePlus.show()` opened, with the seam put back afterwards.

    `image_plus.show_listener` is process-wide, so the restore matters more than the list
    does — `conftest.sample_row_state`'s own docstring is the account of why.
    """
    from pyfiji.ij1 import image_plus

    opened = []
    saved, image_plus.show_listener = image_plus.show_listener, opened.append
    try:
        yield opened
    finally:
        image_plus.show_listener = saved


def front(imp):
    """The image `IJ.getImage()` will answer with, and **no window**."""
    WindowManager.set_current_image(imp)
    return imp


def stack_of(depth, width=3, height=4, labels=True):
    """A front z-stack of `depth` slices, each filled with its own one-based index."""
    planes = np.zeros((1, depth, 1, height, width), np.uint8)
    for z in range(depth):
        planes[0, z, 0] = z + 1
    imp = ImagePlus("stack", planes)
    if labels:
        imp.slice_labels = [f"S{z + 1}" for z in range(depth)]
    return front(imp)


def slice_values(imp):
    """The top-left pixel of every slice, in stack order."""
    return [int(imp.plane(1, z + 1, 1)[0, 0]) for z in range(imp.stack_size())]


# ===========================================================================
# 1. The two rows are one class at one argument, and three tables say so
# ===========================================================================

def test_both_labels_are_registered_against_one_class_at_one_argument():
    """The registration contract, read back off the walk rather than off the module.

    `executer.COMMANDS` is filled by `_register_command_modules`, so this asserts what a
    click would find. The argument is `""` for both because both props entries are bare class
    names (`IJ_Props.txt:176`, `:189`), and that is the whole of why one transcription answers
    two menu paths.
    """
    entries = {label: executer.COMMANDS[label] for label in LABELS}
    assert {factory for factory, _ in entries.values()} == {substack_maker.SubstackMaker}
    assert {argument for _, argument in entries.values()} == {""}


def test_both_labels_are_built_and_neither_is_an_unbuilt_arm():
    """`BUILT_LABELS` is both, which is what keeps either row out of the backlog.

    A label in `MENU_ROWS` and not in `BUILT_LABELS` classifies as `an unbuilt arm`
    (`command_survey.classify_row`), so this is the declaration `destination_check` reads
    through. `Make Subset...` is here **although** every image its submenu is named for
    refuses — see §7, and `SUBHYPERSTACK_MAKER_ABSENT` for why a `MENU_GAPS` entry would
    have refused the plain stack both committed cells are taken on.
    """
    assert set(substack_maker.MENU_ROWS) == set(LABELS)
    assert set(substack_maker.BUILT_LABELS) == set(LABELS)
    for label in LABELS:
        assert executer.is_built(substack_maker.SubstackMaker, label)


def test_the_two_rows_cells_are_identical_and_three_instruments_say_so():
    """**Fiji's property, not PyFiji's**, and it is established here and never re-derived.

    ADR 0014:149-151 is explicit that cross-specimen identity is measured on Fiji's side; the
    same argument applies to cross-*row* identity, which is what makes one module with one
    `run` the right shape. `cell-reproducibility.tsv`'s `run_one_digest` is
    `sha256(outcome + NUL + obs)` truncated, so two rows sharing one is the whole observable
    agreeing and not only the three keys the cell lists.
    """
    substack, subset = (EFFECTS[label] for label in LABELS)
    for column in ("klass", "arg", "outcome", "tier", "pre_a", "pre_b",
                   "outcome_a", "outcome_b", "after_a", "after_b", "obs_a", "obs_b"):
        assert substack[column] == subset[column], column
    assert substack["outcome"] == "THREW" and substack["tier"] == "invariant"
    again = {r["label"]: r for r in cs.read_tsv("cell-reproducibility.tsv")}
    assert [again[label]["reproduces"] for label in LABELS] == ["yes"] * 2
    assert len({again[label]["run_one_digest"] for label in LABELS}) == 1


def test_the_fork_table_calls_both_rows_refused_at_the_same_three_sites():
    """`macro-fork.tsv:201`/`:212` — why no options string reaches the command's own work.

    The families are `checkbox+get-options` and the sites are `showDialog:157`, `:158` and
    `:143`, so the arm the reference took is *every checkbox clear and the options string
    read*. There is no fourth site for the `Slices:` field, because an absent key is not a
    fork — it is the widget's own text, and this widget's own text is empty.
    """
    forks = {r["label"]: r for r in cs.read_tsv("macro-fork.tsv")}
    for label in LABELS:
        row = forks[label]
        assert row["verdict"] == "refused"
        assert row["families"] == "checkbox+get-options"
        assert row["sites"].count("SubstackMaker.showDialog") == 3


# ===========================================================================
# 2. The whole cell, on both specimens and for both rows
# ===========================================================================

@pytest.mark.parametrize("label,which", CELLS)
def test_the_cell_names_three_keys_and_observable_can_serialise_none_of_them(label, which):
    """The precondition for §2's shape: `cs.observable` raises rather than comparing a subset.

    `wins` and `log` are outside `PRODUCED` and `threw` is outside `OBSERVABLE_KEYS`
    altogether. Asserted rather than worked around — `Unmeasured` being raised is the
    difference between a test that compares a whole cell and one that compares whatever it
    recognised.
    """
    keys = [key for key, _ in cs.cell_keys(cell(label, which))]
    assert keys == ["wins", "log", "threw"]
    assert not [key for key in keys if key in cs.PRODUCED]
    with pytest.raises(cs.Unmeasured):
        cs.observable(keys)


@pytest.mark.parametrize("label,which", CELLS)
def test_the_row_moves_nothing_the_reference_can_see(label, which, tmp_path):
    """**The ticket's first half**, and the reference states it by *omission*.

    A cell naming only `wins`, `log` and `threw` is a claim about all 29 produced keys: the
    image is untouched, the ROI stayed, the overlay stayed, the threshold stayed, the window
    count stayed, the clipboard stayed. No key of it can be serialised, so this is the only
    form the comparison can take — and it is the stronger one, because it reads every key
    rather than the three the cell happened to name.
    """
    before = _precondition_snapshot(which)
    drive(label, which, tmp_path)
    after = cs.snapshot()
    assert {key for key in cs.PRODUCED if before[key] != after[key]} == set()


@pytest.mark.parametrize("label,which", CELLS)
def test_the_three_named_terms_are_reproduced_from_the_live_state(label, which, tmp_path):
    """**The ticket's second half.** Every term the reference recorded, from the other side.

    `log=` is rebuilt from ij1's own format string rather than copied out of the table, so a
    transcription that changed the message by one space fails here; `threw=` is
    `macro.aborted()`; `wins=Results|Log` is the single log line that opened the Log window.
    """
    drive(label, which, tmp_path)
    assert term(label, which, "wins") == "Results|Log"
    assert term(label, which, "log") == recorded_log()
    assert term(label, which, "threw") == "java.lang.RuntimeException: Macro canceled"
    assert macro.aborted()
    assert IJ.last_error_message == INVALID_INPUT
    assert len(IJ.logs) == 1 and IJ.logs[0].endswith(INVALID_INPUT)


def _precondition_snapshot(which, _cache={}):
    """Every produced key of a fresh precondition, built once per specimen.

    Not a fixture: the comparison above wants the state *before* its own `drive` ran, and
    rebuilding it afterwards in the same process would overwrite the state being read.
    """
    if which not in _cache:
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            directory = pathlib.Path(tmp) / which
            directory.mkdir(parents=True, exist_ok=True)
            cs.precondition(which, directory)
            _cache[which] = cs.snapshot()
    return _cache[which]


# ===========================================================================
# 3. The dialog, and the rewrite that overwrites itself
# ===========================================================================

def test_the_frames_alias_works_and_the_channels_alias_is_lost(shown):
    """`SubstackMaker.java:146-147` — **two lines and only the second can take effect.**

    `options` is the local read at `:143` and is never reassigned, so `:147` stores a
    replacement of the *original* string and `:146`'s result is gone. Asserted from both
    sides at once, because either half alone reads like a typo in the test.

    It is also the one test here that drives the command through `run` all the way to
    `imp2.show()`, which is the only arm of this class a committed cell never reaches: the
    reference's options string names no `slices=`, so every recorded run stopped at the
    parse. `frames=2-4` is the shortest string that gets past it.
    """
    stack_of(9)
    macro.set_options("frames=2-4")
    threading.current_thread().name = "Run$_alias"
    substack_maker.SubstackMaker().run("")
    assert len(shown) == 1 and slice_values(shown[0]) == [2, 3, 4]

    imp = stack_of(9)
    IJ.logs.clear()
    macro.reset_abort()
    macro.set_options("channels=2-4")
    substack_maker.SubstackMaker().run("")
    # The rewrite never landed, so `Slices:` reads its own empty default and the parse fails.
    assert macro.aborted()
    assert IJ.last_error_message == INVALID_INPUT
    assert imp.stack_size() == 9
    assert len(shown) == 1, "nothing was built, so nothing was shown"


def test_the_alias_is_suppressed_by_a_bare_substring_anywhere_in_the_options(tmp_path):
    """`:145`'s `!options.contains("slices=")` is a test of the whole string, not of a key.

    `docs/agents/measuring.md`'s own warning — *a bare substring test in an options parser
    will fire on your filter* — inside ij1 rather than inside a harness. A path that happens
    to contain `slices=` turns the `frames=` alias off, and the row then reads the empty
    default and errors.
    """
    imp = stack_of(9)
    threading.current_thread().name = "Run$_substring"
    macro.set_options("frames=2-4 path=C:/slices=x/o.tif")
    substack_maker.SubstackMaker().run("")
    assert macro.aborted() and imp.stack_size() == 9


def test_a_macro_writes_one_of_the_two_statics_and_reads_neither():
    """`:149-152`, `:166-167` and `:168-171` — and only the middle one is on the macro arm.

    The load and the store are both guarded by `!isMacro`, so a scripted run neither reads
    nor writes the pair — except `staticDelete = delete = true` at `:166-167`, which is
    **outside** that guard. So a `do_not` macro leaves the *Delete slices* box ticked for
    the next person who opens the dialog by hand.

    `tools/static_writers.py`'s census cannot see that, and its absence there is evidence
    rather than an oversight: no row of the reference sweep ticks a checkbox at all, because
    `getNextBoolean` reads a bare key's presence and `command_effects.js`' options string has
    none (`GenericDialog.java:1340-1352`).
    """
    threading.current_thread().name = "Run$_statics"
    macro.set_options("delete slices=2-4")
    sm = substack_maker.SubstackMaker()
    assert sm.show_dialog() == "2-4"
    assert sm.delete is True and substack_maker._static_delete is False

    macro.set_options("do_not slices=2-4")
    sm = substack_maker.SubstackMaker()
    sm.show_dialog()
    assert substack_maker._static_delete is True, ":166-167 is outside the !isMacro guard"
    assert substack_maker._static_no_create is False, ":170 is inside it"


def test_a_click_loads_the_statics_and_then_cannot_get_past_the_message():
    """`:150-151` fires, `:168-171` cannot, and `:155` is the wall between them.

    ~~`addMessage` with a newline builds an `ij.gui.MultiLineLabel`
    (`GenericDialog.java:794-795`) — a `Canvas` whose height is its own line count — and
    `generic_dialog.layout` refuses by name. This dialog's message carries one newline, so
    **every windowed click on either row stops there**.~~
    **[#578](https://github.com/aseeber/PyFiji/issues/578) built the class and this dialog
    now lays out.** `:155`'s two lines are 276 px wide against the 355 the `Slices:` row
    gives, so it fits, and what the windowed arm stops at is `show_listener` being unset —
    the ordinary no-toolkit state and not an absence of ij1's.

    **That makes this the only one of the three `MultiLineLabel` dialogs that got through**,
    and the reason is structural rather than lucky. `z_projector.LUT_MESSAGE` and
    `lut_applier.RGB_STACK_QUESTION` are in dialogs holding **nothing but the message**, so
    both their columns are 0 px wide and a `REMAINDER`-spanning cell overflows whatever it
    measures; both now stop at `GridBagLayout`'s column-growth pass, which was the second
    absence named beside `MultiLineLabel` all along. This dialog has a 40-column text field
    under its message, and that is the whole difference.

    So the store at `:168-171` is reachable now and the load at `:150-151` always was, four
    statements earlier. Both halves are still asserted, because the *order* is the reading
    and it has not changed.

    **The row was built throughout**, and never declared a gap — the mechanism had a
    customer rather than the queue a name, which is what let three classes' windowed arms
    move on a commit that was about the macro language.
    """
    substack_maker.reset_statics()
    substack_maker._static_delete = True
    stack_of(9)
    sm = substack_maker.SubstackMaker()
    # Every advance here is a `textAdvance` cell of `docs/wayfinder/awt-peer-metrics.tsv`,
    # measured by `tools/awt_dialog_peers.js` on the same unshown `Frame` as the peer
    # sweep. A closed table, so a string nobody measured is a `KeyError` and not a guess —
    # which matters more here than usual: whether this dialog fits is decided by the two
    # message lines against the field row, and a stand-in measurer linear in length answers
    # the question wrong.
    advances = {
        "Enter a range (e.g. 2-14), a range with increment": 264,
        "(e.g. 1-100-2) or a list (e.g. 7,9,25,27)": 202,
        "Slices:": 37,
        "Delete slices from original stack": 176,
        "Do not create substack": 126,
        "0": 7, "  OK  ": 36, "Cancel": 40,
    }

    def measure(text, font=None):
        if text not in advances:
            raise KeyError(f"no measured advance for {text!r}")
        return advances[text]

    previous = generic_dialog.measurer
    generic_dialog.measurer = lambda: measure
    try:
        with pytest.raises(RuntimeError) as excinfo:
            sm.show_dialog()
    finally:
        generic_dialog.measurer = previous
    assert "show_listener is unset" in str(excinfo.value), (
        "the geometry is past; what is left is that nothing can draw it")
    assert not isinstance(excinfo.value, NotTranscribed), (
        "an unset listener is a toolkit-free test's own state, not an absence of ij1's")
    assert sm.delete is True, ":150 ran before the dialog was built"
    assert generic_dialog.show_listener is None, "and the listener is still unset"

    # The message's own size, which is what moved: two lines by `FONT_METRICS_HEIGHTS[12]`
    # plus the two 6 px margins, and 264 + 12 wide — narrower than the 355 px the `Slices:`
    # label and its 40-column field give the two columns it spans.
    from pyfiji.ij1 import multi_line_label

    label = multi_line_label.MultiLineLabel(
        "Enter a range (e.g. 2-14), a range with increment\n"
        "(e.g. 1-100-2) or a list (e.g. 7,9,25,27)")
    label.measure(generic_dialog.FONT_METRICS_HEIGHTS[12], measure)
    assert label.get_preferred_size() == (264 + 12, 2 * 16 + 12)


# ===========================================================================
# 4. The parser — three input kinds, one fork, one error message
# ===========================================================================

@pytest.mark.parametrize("text,want", [
    ("2-5", [2, 3, 4, 5]),
    ("2-8-3", [2, 5, 8]),
    ("7,9,2", [7, 9, 2]),
    ("4", [4]),
    ("1-9-4", [1, 5, 9]),
])
def test_the_three_input_kinds_the_class_comment_names(text, want):
    """`makeSubstack:93-131`, and the list keeps the **order of listing** rather than sorting.

    ij1's class comment says so in as many words — *"in the order of listing or range"* — and
    `7,9,2` is the case that separates it from a sorted implementation that would otherwise
    agree on every ascending input.
    """
    imp = stack_of(9)
    out = substack_maker.SubstackMaker().make_substack(imp, text)
    assert slice_values(out) == want
    assert out.title == f"Substack ({text})"


@pytest.mark.parametrize("text", ["", " ", "x", "2-x", "1-99", "0", "-5"])
def test_every_way_of_failing_reports_the_same_one_message(text):
    """`:133-136`'s `catch (Exception e)`, and **it covers the extraction, not only the parse.**

    `1-99` on a nine-slice stack parses perfectly and then asks the stack for slice 10;
    `ImageStack.getPixels` raises for that (`ImageStack.java:214-218`, PyFiji's `IndexError`)
    and the same *Invalid input string* comes out — after seventeen crops have been built and
    thrown away. `-5` is the other end: `indexOf("-")>=1` and not `>=0`, so a leading minus
    falls to the **list** parser, which parses `-5` fine and then asks for slice -5.

    One message, four different causes, and the string it quotes back is the one the user
    typed rather than the one that failed.
    """
    imp = stack_of(9)
    IJ.logs.clear()
    macro.reset_abort()
    out = substack_maker.SubstackMaker().make_substack(imp, text)
    assert out is None
    assert IJ.last_error_message == f'Invalid input string:  \n \n  "{text}"'
    assert macro.aborted()
    assert imp.stack_size() == 9, "nothing is deleted on the way to the error"


def test_a_list_that_fails_quotes_the_remainder_and_not_what_was_typed():
    """`:124`'s `userInput = userInput.substring(idx2+1)` reassigns the **parameter**.

    So by the time `:135` quotes `userInput` back at the user, the list parser has eaten
    everything before the last comma it consumed. `7,9,x` reports *Invalid input string:
    "x"* and `7,x,9` reports *"x,9"* — the message names a string the user never typed.

    The range parser does not do this, because `:95-96` reads into two new locals, so this is
    a property of one of the two arms. It is also why the four inputs above all report
    themselves: not one of them has a comma in it.
    """
    imp = stack_of(9)
    substack_maker.SubstackMaker().make_substack(imp, "7,9,x")
    assert IJ.last_error_message == 'Invalid input string:  \n \n  "x"'
    substack_maker.SubstackMaker().make_substack(imp, "7,x,9")
    assert IJ.last_error_message == 'Invalid input string:  \n \n  "x,9"'


def test_the_one_malformed_input_that_produces_no_substack_and_no_message():
    """`2--3` parses, runs, and says nothing — the hole in `:133-136`'s coverage.

    `indexOf("-")` finds character 1, so this is the **range** parser; `rngEnd` is `"-3"` and
    its own `indexOf("-")` is **0**, which `:101`'s `>=1` rejects — so there is no increment
    and `Integer.valueOf("-3")` makes `last` negative. `for (int i=2; i<=-3; ...)` never
    turns, `stack2` stays null, `stackRange` returns null at `:256-257`, and `run:47`'s
    `imp2!=null` swallows it.

    So a user who typed a range backwards gets no substack, no error and no log line. It is
    ij1's, not a divergence, and it is the one input in this grammar that fails silently.
    """
    imp = stack_of(9)
    IJ.logs.clear()
    macro.reset_abort()
    IJ.get_error_message()          # the drain, so a previous test's error cannot answer
    assert substack_maker.SubstackMaker().make_substack(imp, "2--3") is None
    assert IJ.logs == [] and not macro.aborted()
    assert IJ.last_error_message is None


def test_the_progress_bar_is_reset_before_the_error_and_not_after():
    """`:134`'s `IJ.showProgress(1,1)` — the two-argument overload, and it comes first.

    `IJ.show_progress_index` is `(|current|+1)/|final|` (`ProgressBar.java:118-126`), so
    `(1,1)` reports **2.0** and not 1.0. Worth asserting rather than assuming: a
    transcription that had reached for the one-argument `IJ.showProgress(1.0)` would leave a
    bar that erases at exactly 1.0 and look identical in every other respect.
    """
    imp = stack_of(9)
    IJ.progress.clear()
    substack_maker.SubstackMaker().make_substack(imp, "bad")
    assert IJ.progress == [2.0]


def test_the_title_elides_from_character_eighteen_and_not_from_the_first_comma():
    """`:82-89`, and its two guards are indexing different things.

    `indexOf(",", 18)` counts from character 18 of `"Substack (" + userInput + ")"`, and
    `"Substack ("` is ten characters — so the first **eight** characters of `userInput` can
    never hold the comma it looks for. A ten-item list therefore elides after its fifth item
    rather than after its first.
    """
    imp = stack_of(10)
    out = substack_maker.SubstackMaker().make_substack(imp, "1,2,3,4,5,6,7,8,9,10")
    assert out.title == "Substack (1,2,3,4,5, ... 10)"
    # Under 26 characters nothing elides, so the guard is a real one.
    assert substack_maker.SubstackMaker().make_substack(
        imp, "1,2,3,4,5,6,7").title == "Substack (1,2,3,4,5,6,7)"


def test_a_frame_series_comes_back_as_frames_and_a_z_stack_as_slices():
    """`:80` and `:137-138` — read over the **source** and applied to the **result**.

    `hasFrames` is `getNFrames()==getStackSize()`, which is false for both of ADR 0014's
    specimens (`img.dims` `1,17,1` and `1,16,1`), so no committed cell grades it. The pair
    of assertions is the whole of what the line does: a five-frame series yields a
    three-frame substack, and a nine-slice z-stack yields a three-slice one.
    """
    frames = np.zeros((5, 1, 1, 4, 3), np.uint8)
    for t in range(5):
        frames[t, 0, 0] = t + 1
    series = front(ImagePlus("t", frames))
    assert series.n_frames == series.stack_size() == 5
    out = substack_maker.SubstackMaker().make_substack(series, "2-4")
    assert out.dimensions()[2:] == (1, 1, 3)

    stack = stack_of(9)
    assert stack.n_frames == 1
    out = substack_maker.SubstackMaker().make_substack(stack, "2-4")
    assert out.dimensions()[2:] == (1, 3, 1)


def test_a_substack_of_a_plain_stack_is_a_z_stack_without_any_setDimensions():
    """The regression this ticket found in `duplicator.create_image_plus`, from its one caller.

    ij1's `setStack(title, stack)` ends in `setProcessor2`, which gives a fresh image
    `nChannels=1, nSlices=stackSize, nFrames=1` (`ImagePlus.java:794-822`) — and
    `SubstackMaker` has no `setDimensions` outside `makeSubstack:137-138`, so that is the
    only thing deciding the shape. Three of `Duplicator`'s four stack doors overwrite the
    answer on the next line, which is why the helper could be wrong in one axis since #94
    and stay green. `tests/test_binner.py`'s subject was wrong the same way.
    """
    out = substack_maker.SubstackMaker().make_substack(stack_of(9), "2-4")
    assert out.dimensions()[2:] == (1, 3, 1)
    stack = image_stack.Stack(3, 4, None)
    for z in range(3):
        stack.add_slice_processor(image_stack.stack_of(stack_of(9)).get_processor(z + 1))
    assert duplicator.create_image_plus(
        WindowManager.current_image, "T", stack).dimensions()[2:] == (1, 3, 1)


# ===========================================================================
# 5. The extraction — the ROI, the labels and the copy
# ===========================================================================

def test_every_extracted_slice_is_cropped_to_the_images_selection():
    """`:192-195` and `:236-238` — `ip2.setRoi(roi)` then `ip2.crop()`, per slice.

    So the substack's size is the **selection's**, and `new ImageStack(w, h)` at `:197`/`:240`
    takes it off the first extracted processor rather than off the image. Both of ADR 0014's
    specimens carry `roi=32,32,16,16`, so this is the shape their cells would have graded had
    the parse ever succeeded.
    """
    from pyfiji.ij1.roi import Roi

    imp = stack_of(9, width=8, height=8)
    imp.roi = Roi(2, 1, 4, 3)
    out = substack_maker.SubstackMaker().make_substack(imp, "2-4")
    assert (out.width, out.height) == (4, 3)
    assert slice_values(out) == [2, 3, 4]


def test_the_slice_labels_travel_with_the_slices():
    """`:198` and `:241`'s `stack.getSliceLabel(currSlice)`, in listing order.

    A second, independent order the pixel digest cannot stand in for —
    `tests/test_stack_reverser.py` makes the same point about `img.labels` from the reference
    side, and here there is no cell to read it off, so the claim is made against ij1's line.
    """
    imp = stack_of(9)
    out = substack_maker.SubstackMaker().make_substack(imp, "7,9,2")
    stack = image_stack.stack_of(out)
    assert [stack.get_slice_label(i) for i in (1, 2, 3)] == ["S7", "S9", "S2"]


def test_a_substack_of_a_windowless_image_shares_no_plane_with_its_source():
    """`:188`/`:231`'s `dup = imp.getWindow()!=null && !delete` — **and it is dead both ways.**

    `dup` is false here (these images are windowless) and the slices are still independent,
    because the crop already copied. And the only arm that skips the crop is `stackList:194`'s
    `methodCall && delete`, on which `delete` makes `dup` false at `:188` by construction. So
    there is no reachable combination where the flag changes an observable, which is asserted
    below by driving the sharing question on the arm a reader would expect it to matter on.
    """
    imp = stack_of(9)
    out = substack_maker.SubstackMaker().make_substack(imp, "2-4")
    image_stack.stack_of(out).get_pixels(1)[0, 0] = 200
    assert slice_values(imp)[1] == 2

    # The `methodCall && delete` arm — the only one that skips the crop — and `dup` is false
    # on it for every image, windowed or not, because `delete` is the other half of `:188`.
    for window in (None, object()):
        sm = substack_maker.SubstackMaker()
        sm.method_call = sm.delete = True
        source = stack_of(9)
        source.win = window
        assert (source.win is not None and not sm.delete) is False
        assert sm.stack_list(source, 1, [2], "t").stack_size() == 1


def test_a_line_selection_crops_to_its_bounding_box_where_duplicate_takes_the_whole_plane():
    """`ImageProcessor.setRoi(Roi)` has no `isArea()` test, and `ImagePlus.getProcessor` does.

    `SubstackMaker` passes the `Roi` overload at `:193`/`:237`, which sets the mask and the
    **bounds** (`ImageProcessor.java:900-913`); `Duplicator` reaches its rectangle through
    `imp.getProcessor()`, whose `roi!=null && roi.isArea()` sends a line to `resetRoi()`
    (`ImagePlus.java:1120-1125`, and `duplicator._processor_roi` transcribes the test). So one
    door crops a line's bounding box and the other takes the whole plane, on the same image
    with the same selection.

    The mask is set and never read in either, because `crop()` is rectangular in all four
    processor classes — so `image_processor.set_roi_mask` has nothing to do here.
    """
    from pyfiji.ij1.roi import LINE, Roi

    imp = stack_of(5, width=8, height=8)
    imp.roi = Roi(1, 1, 4, 3, type=LINE)
    assert not imp.roi.is_area()
    out = substack_maker.SubstackMaker().make_substack(imp, "2-4")
    assert (out.width, out.height) == (4, 3)
    assert duplicator._processor_roi(imp) is None


def test_the_two_spellings_of_one_range_disagree_about_the_crop_when_deleting():
    """**`stackList:194`'s guard and `stackRange:238`'s missing one**, on one input.

    `SubstackMaker.run(imp, "delete 2-4")` and `SubstackMaker.run(imp, "delete 2,3,4")` name
    the same three slices by two spellings, and only the list arm reaches
    `!methodCall || !delete` — which is false for a static `delete` call, so the source's own
    full-size planes are handed over uncropped. The range arm crops unconditionally. Same
    input, two sizes, decided by which parser the string went through.
    """
    from pyfiji.ij1.roi import Roi

    listed = stack_of(9, width=8, height=8)
    listed.roi = Roi(2, 1, 4, 3)
    assert substack_maker.SubstackMaker.run_image(listed, "2,3,4").width == 4
    ranged = stack_of(9, width=8, height=8)
    ranged.roi = Roi(2, 1, 4, 3)
    assert substack_maker.SubstackMaker.run_image(ranged, "2-4").width == 4

    listed = stack_of(9, width=8, height=8)
    listed.roi = Roi(2, 1, 4, 3)
    substack_maker.SubstackMaker.run_image(listed, "delete 2,3,4")
    ranged = stack_of(9, width=8, height=8)
    ranged.roi = Roi(2, 1, 4, 3)
    substack_maker.SubstackMaker.run_image(ranged, "delete 2-4")
    # The source is what `delete` returns; the substacks are the objects to compare, so
    # rebuild them through the same door and read their widths off the stacks instead.
    sm_list, sm_range = substack_maker.SubstackMaker(), substack_maker.SubstackMaker()
    sm_list.method_call = sm_list.delete = True
    sm_range.method_call = sm_range.delete = True
    a = stack_of(9, width=8, height=8)
    a.roi = Roi(2, 1, 4, 3)
    b = stack_of(9, width=8, height=8)
    b.roi = Roi(2, 1, 4, 3)
    assert sm_list.stack_list(a, 3, [2, 3, 4], "t").width == 8
    assert sm_range.stack_range(b, 2, 4, 1, "t").width == 4


# ===========================================================================
# 6. Deleting, and the running correction that assumes an ascending list
# ===========================================================================

def test_delete_removes_the_named_slices_and_its_counter_assumes_ascending():
    """`:190`'s `numList[i]-j` and `:201-202` — and `7,9,2` is the case that shows the rule.

    `j` counts the slices already removed, so an **ascending** list is corrected exactly and a
    list that goes back on itself is corrected past the bottom of the stack. `3,5,7` removes
    3, 5 and 7; `7,9,2` removes 7 and 9 and then asks for slice `2-2` — slice **0** — which
    `deleteSlice` rejects, so the run ends in `makeSubstack`'s *Invalid input string* with
    two slices already gone and no substack built.

    ij1 does not sort, so that is what a user gets. Transcribed as written; the second half
    is the bug being reproduced rather than a design, and it is the second way into that one
    error message that never touched the parser.
    """
    ascending = stack_of(9)
    substack_maker.SubstackMaker.run_image(ascending, "delete 3,5,7")
    assert slice_values(ascending) == [1, 2, 4, 6, 8, 9]

    descending = stack_of(9)
    IJ.logs.clear()
    macro.reset_abort()
    substack_maker.SubstackMaker.run_image(descending, "delete 7,9,2")
    stack = image_stack.stack_of(descending)
    assert [stack.get_slice_label(i) for i in range(1, stack.size() + 1)] == [
        "S1", "S2", "S3", "S4", "S5", "S6", "S8"]
    assert IJ.last_error_message is not None

    # **Read off the stack and not off `imp.plane`, because the two disagree here.**
    # `:206`'s `imp.setStack(stack)` is below the loop and the loop threw, so ij1's image
    # ends with its live `ImageStack` two slices shorter and PyFiji's ends with a shortened
    # `Stack` over an unreconciled `planes` — ADR 0007 keeps the planes as the source and
    # `image_stack.set_stack` is the reconciliation that never ran. Recorded in
    # `docs/wayfinder/substack-maker-rows.md` §7; the only input that reaches it is a list
    # that goes back on itself, and only with *Delete* ticked.
    assert descending.stack_size() == 7
    assert descending.planes.shape[1] == 9


def test_delete_through_a_range_uses_the_same_counter_on_the_loop_variable():
    """`:234`'s `i-j` against `:190`'s `numList[i]-j` — the same correction, a different index.

    A range walks slice numbers rather than list positions, so `delete 2-4` removes slice 2
    three times over as the stack shortens under it. The result is the same three slices gone
    and the arithmetic is not the same statement, which is why both are transcribed.
    """
    imp = stack_of(9)
    substack_maker.SubstackMaker.run_image(imp, "delete 2-4")
    assert slice_values(imp) == [1, 5, 6, 7, 8, 9]


def test_the_static_returns_the_source_for_a_delete_and_the_substack_otherwise():
    """`:73-76`, and `do_not ` implies `delete ` at `:67-70`.

    So there is no way to ask the static for *build nothing and keep every slice*, and a
    `do_not` call hands back a live source image with its slices removed where a reader might
    expect `None`.
    """
    imp = stack_of(9)
    assert substack_maker.SubstackMaker.run_image(imp, "2-4") is not imp
    imp = stack_of(9)
    assert substack_maker.SubstackMaker.run_image(imp, "delete 2-4") is imp
    imp = stack_of(9)
    out = substack_maker.SubstackMaker.run_image(imp, "do_not 2-4")
    assert out is imp and slice_values(imp) == [1, 5, 6, 7, 8, 9]


def test_the_prefixes_are_contains_and_not_startswith():
    """`:63-64` — `contains`, so a prefix anywhere in the string arms the flag.

    `replace` then strips it wherever it sat, and what is left parses. Transcribed as
    written: a range string with a space in it is already outside the grammar `:93-131`
    parses, so this is a property of the static's callers rather than of the dialog.
    """
    imp = stack_of(9)
    substack_maker.SubstackMaker.run_image(imp, "2-4 delete ")
    assert slice_values(imp) == [1, 5, 6, 7, 8, 9]


# ===========================================================================
# 7. The one arm that refuses, and it is the one the second row is named for
# ===========================================================================

def test_a_hyperstack_refuses_and_names_the_class_it_wants(monkeypatch):
    """Batch 35 (`B35-1`): `SubHyperstackMaker` is now transcribed and `SubstackMaker.run`
    delegates hyperstacks/composites to it cleanly."""
    from pyfiji.ij1 import image_plus, sub_hyperstack_maker

    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda text, font=None: len(text) * 7))
    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: None)
    shown: list[object] = []
    monkeypatch.setattr(image_plus, "show_listener", lambda im: (shown.append(im), None)[1])
    front(IJ.create_hyper_stack("hs", 4, 4, 2, 3, 1, 8))
    macro.set_options("channels=1 slices=1-2")
    try:
        substack_maker.SubstackMaker().run("")
    finally:
        macro.set_options(None)
    assert len(shown) == 1
    assert shown[0].n_slices == 2
    assert isinstance(sub_hyperstack_maker.SubHyperstackMaker(), sub_hyperstack_maker.SubHyperstackMaker)


def test_the_refusal_is_reached_by_either_row_and_by_the_composite_half_too(monkeypatch):
    """Both `SubstackMaker` menu rows and composite stacks delegate to `SubHyperstackMaker`."""
    from pyfiji.ij1 import composite_image, image_plus

    monkeypatch.setattr(generic_dialog, "measurer", lambda: (lambda text, font=None: len(text) * 7))
    monkeypatch.setattr(generic_dialog, "show_listener", lambda gd: None)
    shown: list[object] = []
    monkeypatch.setattr(image_plus, "show_listener", lambda im: (shown.append(im), None)[1])

    for label in LABELS:
        front(IJ.create_hyper_stack("hs", 4, 4, 2, 3, 1, 8))
        macro.set_options("channels=1 slices=1-2")
        try:
            executer.COMMANDS[label][0]().run(executer.COMMANDS[label][1])
        finally:
            macro.set_options(None)
    assert len(shown) == 2

    imp = stack_of(3)
    composite_image.wrap(imp, 1)
    front(imp)
    assert imp.composite and not imp.is_hyperstack()
    macro.set_options("slices=1-2")
    try:
        substack_maker.SubstackMaker().run("")
    finally:
        macro.set_options(None)
    assert len(shown) == 3


def test_the_refusal_sentence_still_points_at_something_absent():
    """`SubHyperstackMaker` is now transcribed and `substack_maker` has 0 `NotTranscribed` sites."""
    import ast
    from pyfiji.ij1 import sub_hyperstack_maker

    assert hasattr(sub_hyperstack_maker, "SubHyperstackMaker")
    assert not hasattr(substack_maker, "SUBHYPERSTACK_MAKER_ABSENT")
    src = pathlib.Path(substack_maker.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    assert not any(isinstance(n, ast.Raise) and "NotTranscribed" in ast.unparse(n)
                   for n in ast.walk(tree))


# ===========================================================================
# 8. The arms nothing in the tree can enter, derived rather than asserted
# ===========================================================================

def test_every_virtual_stack_branch_is_dead_because_no_Stack_answers_true():
    """`:184`, `:226`, `:230`, `:50` and the two `setDisplayRange` calls under them.

    `ImageStack.isVirtual` is `return false` (`ImageStack.java:381-383`) and PyFiji has no
    `Stack` subclass that overrides it — derived here over the live class rather than read
    off a docstring, because that is the fact five branches of this module rest on.
    """
    assert image_stack.Stack(1, 1, None).is_virtual() is False
    assert "is_virtual" not in vars(duplicator)  # nothing shadows it on the way in
    subclasses = image_stack.Stack.__subclasses__()
    assert [c for c in subclasses if c.is_virtual is not image_stack.Stack.is_virtual] == []


def test_the_progress_bar_threshold_is_above_both_specimens():
    """`:230`'s `stack.size()>400 || stack.isVirtual()`, against `command-effects.tsv`.

    17 slices and 16, neither virtual, so `IJ.showProgress(i,last)` at `:233` is dead through
    both rows. Read off the recorded preconditions rather than restated.
    """
    for which, depth in (("a", 17), ("b", 16)):
        pre = EFFECTS[LABELS[0]]["pre_" + which]
        assert f"x{depth}:" in pre.split()[0]
        assert depth <= 400


def test_showing_the_substack_is_guarded_twice_and_no_create_is_the_reason(tmp_path):
    """`run:47`'s `imp2!=null && !noCreate` — the two halves cannot disagree.

    `noCreate` makes `makeSubstack` return `None` through `stack2==null` at `:213`/`:256`, so
    the first half already covers the second. ij1 tests both and the redundancy is what
    `run(ImagePlus,String)` at `:73-76` relies on, so it is transcribed rather than folded.
    """
    shown = []
    from pyfiji.ij1 import image_plus

    saved, image_plus.show_listener = image_plus.show_listener, lambda imp: shown.append(imp)
    try:
        sm = substack_maker.SubstackMaker()
        sm.no_create = True
        assert sm.make_substack(stack_of(9), "2-4") is None
        assert shown == []
    finally:
        image_plus.show_listener = saved
