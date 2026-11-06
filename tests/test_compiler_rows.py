"""`ij.plugin.Compiler`'s two rows — #356.

Both refuse, on two different mechanisms, and the arm the class is named for is not a row of
this install at all. Findings: `docs/wayfinder/compiler-rows.md`.

    Compiler...   Edit > Options       options   NeedsMechanism  ij.gui.MultiLineLabel
    Edit...       Plugins > Macros     edit      NeedsMechanism  a non-image top-level window

WHAT THIS FILE GRADES, AND WHAT IT CANNOT
=========================================
Neither committed cell is reproducible as a whole. `Edit...`'s is a `THREW` the harness's own
dismisser produced by cancelling a real file dialog, and `Compiler...`'s moves `prefs`, which
ADR 0011 rules PyFiji never writes. So both cell tests grade the cell's **shape** — the
outcome, the key that moved, the exception text — and §4 then grades the one half of
`Compiler...`'s cell PyFiji can produce: the session value, driven end to end through the
macro fork.

Six readings are **derived** here rather than restated, so the wayfinder document cannot rot
in place:

  * `JAVA_VERSION`, off `command-effects-env.tsv`'s `java.version` through the transcription
    of `IJ.java:95-111` — the one hand-typed number in the module, given an oracle;
  * the absence of a `javac` line in the team's `IJ_Prefs.txt`, which is why the reference's
    `after` column reads `+`;
  * the two layout absences on `Compiler...`' interactive arm, **in order**, with the second
    one's 262-against-101 measured rather than asserted from memory;
  * that this row is the second of the two three-argument `new OpenDialog(` sites #320 found,
    read back off `tests/test_macros_rows.py`'s own derivation rather than re-derived;
  * that `Plugins ▸ Compile and Run...` resolves to a class that is not ij1's, off
    `command-inventory.tsv`;
  * every extension gate, clamp and truncation in the class, against the pinned source.

`build/ij1src` is gitignored, so the tree-reading tests **skip** rather than pass when it is
not unpacked — `tests/test_macros_rows.py`'s `needs_tree` idiom, and for its reason.
"""
from __future__ import annotations

import io
import pathlib
import re
import sys
import threading

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs                                    # noqa: E402

from pyfiji.ij1 import compiler, executer, generic_dialog, macro, prefs   # noqa: E402
from pyfiji.ij1.ij import FONT10, IJ                           # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
DOCS = ROOT / "docs" / "wayfinder"

needs_tree = pytest.mark.skipif(not IJ1.exists(),
                                reason="build/ij1src is not unpacked")

#: The two labels this ticket owns, exactly as `IJ_Props.txt` spells them.
OPTIONS = "Compiler..."
EDIT = "Edit..."
OURS = (OPTIONS, EDIT)

#: The third row the props file names this class for, and the one Fiji answers itself.
COMPILE_AND_RUN = "Compile and Run..."

#: The two mechanisms the two refusals name. The first is new with this ticket; the second is
#: the queue's largest entry.
MULTI_LINE = "ij.gui.MultiLineLabel"
WINDOW = "a non-image top-level window"

EFFECTS = {r["label"]: r for r in cs.effects()}
INVENTORY = list(cs.read_tsv("command-inventory.tsv"))
ENV = {r["what"]: r["value"] for r in cs.read_tsv("command-effects-env.tsv")}


def crude(text, font=None):
    """7 px per character. `tests/test_fft.py`'s stand-in, for its reason: `layout()` needs a
    measurer before `show_dialog` reaches the listener. Takes the optional font argument
    `generic_dialog.advance` passes for a `Label` that has one, which this dialog's message
    does."""
    return 7 * len(text)


@pytest.fixture(autouse=True)
def _clean(sample_row_state):
    """`conftest.sample_row_state`, plus this class's four statics and the macro table.

    `compiler.reset()` is the one that matters and it is not ij1's: `target` is a static a
    dialog writes, so a test that answered the dialog would hand the next test a class whose
    preference had already been read. The thread name goes back too — `macro.get_options`
    gates on it, and a leaked `Run$_` name makes a later file's dialog test take the macro
    fork.
    """
    saved_name = threading.current_thread().name
    yield
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    compiler.reset()
    prefs.reset()
    generic_dialog.measurer = None
    generic_dialog.show_listener = None


# ===========================================================================
# 1. The two rows, and the third one that is not this class's
# ===========================================================================

def test_both_rows_run_and_the_two_mechanisms_they_waited_on_were_different():
    """`MENU_ROWS` answers both labels now, and the split is still the ticket's.

    The pair is what made this class worth a ticket of its own rather than a submenu's: one row
    stopped inside a dialog PyFiji builds and the other stopped at a window it had not got, and
    no reading of the class would have predicted which was which from the arm's size —
    `showDialog` is fifteen statements and `edit` is three.

    **[#495](https://github.com/aseeber/PyFiji/issues/495) built the window and the three
    statements run.** That was the sharper form of the same finding: the *shorter* arm was the
    one behind the bigger mechanism, and it landed first — three statements over 1,817 lines of
    editor, against fifteen statements over a label widget nobody has built.

    **[#507](https://github.com/aseeber/PyFiji/issues/507) emptied the table without building
    the widget**, and the two landings are now worth reading as a pair for a second reason: one
    row left this queue because somebody wrote 1,817 lines and the other left because somebody
    drove it. The widget is still unbuilt and `ij1/generic_dialog.py` still names it; what the
    `MENU_GAPS` entry turned out to be was a reading of a **click** attached to a row whose cell
    was taken from a macro.
    """
    assert compiler.MENU_GAPS == {}
    assert set(compiler.MENU_ROWS) == {OPTIONS, EDIT}
    assert compiler.MENU_COMMAND is compiler.Compiler
    assert compiler.BUILT_LABELS == (OPTIONS, EDIT)
    # Neither mechanism this class ever named has a sentence in it any more.
    assert not [s for s in compiler.NOT_TRANSCRIBED.values()
                if cs.mechanism_named(s) in (WINDOW, MULTI_LINE)]
    # And the name itself is gone from the vocabulary, so nothing *could* name it.
    assert MULTI_LINE not in [name for name, _pattern in cs.MECHANISM_NAMES]


def test_each_sentence_names_exactly_one_declared_mechanism():
    """`tests/test_command_registry.py` asserts this over every live refusal; here it is
    asserted over what is left of a table that used to hold two rows' sentences.

    `NOT_TRANSCRIBED["options"]` said in as many words that landing its mechanism did not turn
    the row green, because the column-growth pass stood behind it — and it had to say that
    without spelling the phrase `MECHANISM_NAMES` keys on, or the row's queue position would
    have depended on the tuple's order. **#507 read that clause as the entry's refutation
    rather than as a caveat on it**, so the sentence is gone and what it was protecting is
    asserted here from the other side: the table is down to one entry and that entry is below
    no row at all.
    """
    for sentence in compiler.NOT_TRANSCRIBED.values():
        matched = [name for name, pattern in cs.MECHANISM_NAMES
                   if re.search(pattern, sentence)]
        assert len(matched) <= 1, (sentence, matched)
    assert set(compiler.NOT_TRANSCRIBED) == {"javac"}, (
        "`options` left with #507 and `edit`/`errors` with #495, each for its own reason")
    # The 262 px measurement is not lost with the sentence: it is a real property of a click
    # on this dialog and the module docstring is where a reading that outlived its filing goes.
    assert "262 px" in compiler.__doc__


def test_both_rows_are_registered_as_the_class_and_neither_as_needs_mechanism():
    """Both labels reach `Compiler` itself, and `executer.COMMANDS` is where that is visible.

    The first half was `NeedsMechanism` from #356 to #507 — a click on the refusing row never
    reached the class and the refusal's words were `MENU_GAPS`' own. The second is
    [#495](https://github.com/aseeber/PyFiji/issues/495)'s. Asserted in one test so that the
    two registrations are read against each other rather than in two files, which is also what
    makes the day they converged visible in one line.
    """
    for label, argument in ((OPTIONS, "options"), (EDIT, "edit")):
        factory, arg = executer.COMMANDS[label]
        assert factory is compiler.Compiler, label
        assert arg == argument, label
        assert cs.is_built(factory, label), label
    assert OPTIONS not in executer.MECHANISM_GAPS


def test_the_third_row_of_this_class_is_answered_by_a_class_that_is_not_ij1s():
    """`IJ_Props.txt`'s `plug-in05` names `ij.plugin.Compiler` and the install does not.

    This is why the ticket owns two rows and not three, and why the only arm of the class
    with `compile` in its name is unreachable from every row PyFiji shows. Read off the
    inventory rather than stated: the props column still says this class and the resolved
    class column says Fiji's.
    """
    rows = [r for r in INVENTORY if r["label"] == COMPILE_AND_RUN]
    assert len(rows) == 1
    row = rows[0]
    assert row["props_value"] == '"Compile and Run...",ij.plugin.Compiler'
    assert row["entry"] == row["klass"] == "sc.fiji.compat.Compile_and_Run"
    assert row["origin"] == "fiji-2.14.0.jar"
    # **PyFiji registers it `NotBuilt` on this class**, because PyFiji's menu is built from
    # `IJ_Props.txt` and the retarget is the install's. So the row a user sees in PyFiji
    # really is `ij.plugin.Compiler`'s — and it is still not work, because
    # `command_survey.backlog_rows`' scope floor (#151) reads the *inventory* and drops it:
    # a row the install answers from `sc.fiji.compat` is ADR 0020's plugin arm, not #140's.
    # So no ticket owns it, and this ticket's two rows are the whole of what the class owes.
    factory, arg = executer.COMMANDS[COMPILE_AND_RUN]
    assert (factory, arg) == (executer.NotBuilt, "ij.plugin.Compiler")
    ours, commands = cs.pyfiji_rows()
    shown = [r for r in ours if r["path"] == "Plugins > " + COMPILE_AND_RUN]
    assert len(shown) == 1
    assert cs.classify_row(shown[0], commands) == "NotBuilt"
    assert not [r for r in cs.backlog_rows(ours, commands)
                if r["path"] == "Plugins > " + COMPILE_AND_RUN]


# ===========================================================================
# 2. The two committed cells, and the 5 ms against the 1,639
# ===========================================================================

def test_the_two_cells_are_five_milliseconds_and_sixteen_hundred():
    """`command-effects.tsv:130` and `:377`, both specimens, and the ratio is the finding.

    One row writes a preference and stops; the other never reaches its own second statement,
    because a `java.awt.FileDialog` was on screen until the sweep's dismisser closed it. The
    assertion is on the order of magnitude rather than on the exact milliseconds — the
    timings are a property of a dismisser that polls every 120 ms — but the two cells are
    three orders apart and nothing about that is a sampling artefact.
    """
    options, edit = EFFECTS[OPTIONS], EFFECTS[EDIT]
    assert options["klass"] == edit["klass"] == "ij.plugin.Compiler"
    assert (options["arg"], edit["arg"]) == ("options", "edit")
    assert options["outcome"] == options["outcome_a"] == options["outcome_b"] == "OK"
    assert edit["outcome"] == edit["outcome_a"] == edit["outcome_b"] == "THREW"
    assert int(options["ms_a"]) < 50 and int(options["ms_b"]) < 50
    assert int(edit["ms_a"]) > 1000 and int(edit["ms_b"]) > 1000
    assert edit["after_a"] == edit["after_b"] == (
        "threw=java.lang.RuntimeException: Macro canceled")


def test_the_whole_of_the_options_cell_is_one_arriving_preference_key():
    """`after = prefs=(+.javac.target=8)`, on both specimens and with nothing beside it.

    The `+` is the key **arriving**: the file went 96 entries to 97. That is what makes the
    default the value in force, and §3 derives it rather than reading the 8 off this line.
    """
    options = EFFECTS[OPTIONS]
    assert options["after_a"] == options["after_b"] == "prefs=(+.javac.target=8)"
    assert "8c932e80>97:c864c892" in options["obs_a"]


def test_this_row_is_the_second_of_the_two_three_argument_open_dialog_sites():
    """#320 found `MacroInstaller.java:387` and this ticket owns the other one.

    Read back off `tests/test_macros_rows.py`'s derivation rather than re-derived, so there
    is one derivation of the arity split and two readers of it.

    **Both three-argument sites threw and the two-argument one did not, and duration says
    nothing about which is which.** `Run...` took 2,360 ms and came back `OK` — longer than
    this row's 1,639 — because `path=` skipped its dialog and it read a TIFF and handed it to
    the interpreter. So the arity decides the *outcome* and not the clock, which is the half
    of #320's reading a single pair could not show.
    """
    source = io.open(ROOT / "tests" / "test_macros_rows.py", encoding="utf-8").read()
    assert '[("Compiler", 219), ("MacroInstaller", 387)]' in source
    assert "assert len(sites) == 15" in source
    three_arg = (EFFECTS[EDIT], EFFECTS["Install..."])
    assert all(r["outcome"] == "THREW" for r in three_arg)
    assert EFFECTS["Run..."]["outcome"] == "OK"
    assert int(EFFECTS["Run..."]["ms_a"]) > int(EFFECTS[EDIT]["ms_a"])


def test_the_chooser_is_what_separates_this_classs_own_two_cells():
    """5 ms against 1,639, and the two rows differ by one file dialog.

    This is the ratio the module docstring opens with, and it is the one comparison in the
    reference that holds *class, specimen and harness* fixed and varies only whether the arm
    opens a chooser. A factor of three hundred is what a `java.awt.FileDialog` and the
    dismisser's 120 ms poll cost.
    """
    fast, slow = EFFECTS[OPTIONS], EFFECTS[EDIT]
    assert fast["klass"] == slow["klass"]
    for a, b in (("ms_a", "ms_a"), ("ms_b", "ms_b")):
        assert int(slow[b]) > 100 * int(fast[a])


@needs_tree
def test_the_open_dialog_at_line_219_is_the_one_edit_reaches():
    """The site the split names is inside `open`, which `edit` is the only row-reachable
    caller of. Asserted against the pinned source so a renumbering is a failure here."""
    java = io.open(IJ1 / "plugin" / "Compiler.java", encoding="utf-8").read().splitlines()
    assert "new OpenDialog(msg, dir, name)" in java[218]
    assert "boolean open(String path, String msg)" in java[213]


# ===========================================================================
# 3. The one hand-typed number in the module, and its oracle
# ===========================================================================

def test_the_java_version_constant_is_derived_from_the_measured_installs_own_jvm():
    """`JAVA_VERSION` is `IJ.java:95-111` applied to `command-effects-env.tsv`'s reading.

    This is the assertion the module's last section promises. `validateTarget` clamps against
    `IJ.javaVersion()` and PyFiji has no JVM, so the number had to come from somewhere; it
    comes from the JVM the reference actually ran on, and this test is what stops it from
    becoming a literal nobody can trace.
    """
    assert compiler.MEASURED_JAVA_VERSION == ENV["java.version"]
    assert compiler.JAVA_VERSION == compiler.java_version_of(ENV["java.version"]) == 8


@pytest.mark.parametrize("version,expected", [
    ("1.8.0_322", 8),       # the measured install, and the first test in the chain
    ("1.8", 8),
    ("11.0.2", 11),         # :100-101, two characters and an add
    ("17.0.2", 17),
    ("21.0.1", 21),         # :102-103, the other decade
    ("29", 29),
    ("1.6.0_45", 6),        # :104-105, reached only past the 1.x test above
    ("9.0.1", 9),           # :106-107 — charAt(0) is '9', so :100 does not catch it
    ("1.9.0", 9),
    ("1.7.0_80", 7),        # :108-109
    ("", 8),                # :96-97 — too short, so it is rewritten to "1.8"
    (None, 8),
    ("30.0.1", 8),          # :111's else, and the limit of the arithmetic
])
def test_the_version_chain_is_transcribed_in_ij1s_own_order(version, expected):
    """Every rung of `IJ.java:95-111`, including the two the order decides.

    `"1.9.0"` is caught by `:106` and not by `:100`, because `:100` tests `charAt(1)` for a
    digit and `1.9`'s second character is a dot. `"30.0.1"` is the documented limit: neither
    decade test matches a `3`, so ij1 reports 8 for a JVM three major versions ahead of
    anything this repo has seen.
    """
    assert compiler.java_version_of(version) == expected


def test_the_teams_preference_file_has_no_javac_line():
    """Which is why the reference's `after` column reads `+` and why the default is in force.

    The key is read with `Prefs.get(TARGET_KEY, 8)`, so the 8 in `+.javac.target=8` is ij1's
    own default written straight back out — `BINARY_COUNT`'s 1 exactly. Derived so that a
    fixture gaining the line is a failure rather than a silent change of meaning.
    """
    fixture = io.open(DOCS / "ij-prefs-fixture.txt", encoding="utf-8").read()
    assert "javac" not in fixture
    prefs.load(DOCS / "ij-prefs-fixture.txt")
    assert prefs.get(prefs.JAVAC_TARGET) == 8.0
    assert compiler.target() == 8


def test_the_preference_is_read_once_and_on_first_use():
    """`Compiler.target` is a static initialiser and `IJ.runPlugIn` loads the class on a click,
    so the read happens after boot, and once.

    Both halves are asserted: nothing has read the key before something asks for it — which
    is also what keeps `prefs.load`'s ordering guard satisfied while `executer` imports this
    module at boot — and a second ask does not read it again.
    """
    prefs.reset()
    compiler.reset()
    assert prefs.JAVAC_TARGET.name not in prefs.read_log()
    assert compiler.target() == 8
    assert prefs.read_log().count(prefs.JAVAC_TARGET.name) == 1
    assert compiler.target() == 8
    assert prefs.read_log().count(prefs.JAVAC_TARGET.name) == 1


def test_the_key_is_dotted_and_class_load_timed():
    assert prefs.JAVAC_TARGET.name == ".javac.target"
    assert prefs.JAVAC_TARGET.dotted
    assert prefs.JAVAC_TARGET.timing == prefs.CLASS_LOAD
    assert prefs.JAVAC_TARGET.parse is prefs.parse_double
    # `REGISTRY` is the startup-read set, and a dotted per-plugin preference joins it only
    # when a ticket audits it there — `BINARY_COUNT`'s and `ENLARGER_DISTANCE`'s rule.
    assert prefs.JAVAC_TARGET not in prefs.REGISTRY


# ===========================================================================
# 4. `showDialog` — the arm that runs, and the two that do not
# ===========================================================================

def test_the_macro_arm_runs_the_whole_dialog_and_reproduces_the_sessions_half_of_the_cell():
    """The arm the reference drove: `show_dialog` returns before it lays anything out.

    This is the one part of `Compiler...`'s committed cell PyFiji can produce. The file half
    — 96 keys becoming 97 — is ADR 0011's refusal and is not reproduced by design; the value
    is, and it is read back out of the preference rather than off the object.
    """
    prefs.reset()
    compiler.reset()
    macro.set_options("pyfiji-suppresses-the-dialog")
    compiler.Compiler().run("options")
    assert prefs.get(prefs.JAVAC_TARGET) == 8
    assert compiler.target() == 8
    assert compiler.generate_debugging_info() is False
    # The `after` column, rebuilt from what the session holds.
    assert "+.javac.target=" + str(prefs.get(prefs.JAVAC_TARGET)) in \
        EFFECTS[OPTIONS]["after_a"]


@pytest.mark.parametrize("which", ["a", "b"])
def test_the_row_runs_through_the_registry_on_the_door_the_reference_went_through(which):
    """#150's landing rule for `Compiler...`, and
    [#507](https://github.com/aseeber/PyFiji/issues/507)'s whole claim about it in one test.

    The test above drives `Compiler().run("options")` directly, which was all it could do
    while the registry answered this label with `NeedsMechanism`. This one goes through
    `executer.run` on a `Run$_`-named thread with the options string
    `tools/command_effects.js:517` uses — the door the reference went through — which is
    #502's method and the thing that was never done for this row.

    **What it asserts beyond the direct call is that nothing refuses.** The row's committed
    cell is `prefs=(+.javac.target=8)` on *both* specimens (`tier` is `invariant`, so `which`
    changes nothing here and is parametrised to say so rather than to vary anything), and the
    two terms a refusal would move — `IJ.logs` and the abort flag — are read because a
    `NotTranscribed` swallowed into the log is how a row can look like it ran. That is
    `tests/test_hyperstack_rows.py`'s strengthening, applied here for the same reason.

    `cs.observable` cannot grade this cell: `prefs` is not one of the 29 keys `snapshot`
    answers, which is why the value is read back out of the preference and matched against
    the committed string rather than compared to it whole.
    """
    prefs.reset()
    compiler.reset()
    IJ.logs.clear()
    macro.reset_abort()
    executer.register_menu_rows()
    threading.current_thread().name = "Run$_test_compiler_rows"
    macro.set_options("path=x.tif", threading.current_thread())
    try:
        executer.run(OPTIONS)
    finally:
        macro.set_options(None, threading.current_thread())
    assert IJ.logs == [] and macro.aborted() is False, which
    assert prefs.get(prefs.JAVAC_TARGET) == 8
    row = EFFECTS[OPTIONS]
    assert row["after_" + which] == "prefs=(+.javac.target=8)"
    assert row["tier"] == "invariant" and row["outcome"] == "OK"
    assert "+.javac.target=" + str(prefs.get(prefs.JAVAC_TARGET)) in row["after_" + which]


def test_the_checkbox_answers_presence_and_not_value_under_macro_options():
    """#144's reading at this row's one checkbox: a bare key ticks it, `=true` does not.

    So the invariant arm's *every checkbox unticked* is not a choice the harness made — it is
    what an options string with no `generate` key means.
    """
    for options, expected in (("generate", True),
                              ("generate=true", False),
                              ("pyfiji-suppresses-the-dialog", False)):
        prefs.reset()
        compiler.reset()
        macro.set_options(options)
        compiler.Compiler().run("options")
        assert compiler.generate_debugging_info() is expected, options


def test_the_interactive_arm_refuses_on_the_multi_line_label():
    """A click. ~~`generic_dialog.layout` tests for a newline in a `Label` before it
    measures anything, and `Compiler.info` is four lines.~~

    **[#578](https://github.com/aseeber/PyFiji/issues/578) built
    `ij.gui.MultiLineLabel`**, so the first absence is gone and the click stops at the
    **second** — `GridBagLayout`'s column-growth pass, which the test two below has been
    measuring from the other side since this file was written.

    That makes this file's own pair the clearest statement of what happened: *take the
    newlines out and the dialog still refuses, at 262 px against 101* was written as a
    probe, and it is now the live reading. The module's `MENU_GAPS` sentence names the
    label and wants re-pointing at the growth pass, which is a ticket of its own —
    `command_survey.MECHANISM_NAMES` keys off that phrase and re-pointing it moves the
    queue's vocabulary.
    """
    prefs.reset()
    compiler.reset()
    generic_dialog.measurer = lambda: crude
    generic_dialog.show_listener = lambda gd: None
    with pytest.raises(NotTranscribed, match="column-growth"):
        compiler.Compiler().run("options")


def test_the_refusal_does_not_depend_on_the_measurer():
    """A measurer that returns 0 for everything still refuses — **and it is a different
    claim now than it was before #578.**

    It used to say *the test is on the text, above the measurer*, which was a property of
    where the refusal sat. The growth pass is **below** the measurer and reads real
    widths, so the claim has to be earned rather than asserted: at a zero measurer the
    two columns are 0 px and `MultiLineLabel`'s own `max(min_width, max_width + 12)` is
    **12**, because the two 6 px margins are constants. Twelve against zero still
    overflows.

    So the refusal survives a measurer that measures nothing, for a reason that is about
    the component's margins rather than about the order of two tests — which is the
    stronger version of the same sentence.
    """
    prefs.reset()
    compiler.reset()
    generic_dialog.measurer = lambda: (lambda text, font=None: 0)
    generic_dialog.show_listener = lambda gd: None
    with pytest.raises(NotTranscribed, match="column-growth"):
        compiler.Compiler().run("options")


def _same_dialog(message):
    """`showDialog`'s five widgets with the message substituted — the second absence's probe.

    Built here rather than by calling `show_dialog`, because the point is to take the first
    absence away and see what the *next* rule says. Everything else is `Compiler.java:270-276`
    statement for statement.
    """
    gd = generic_dialog.GenericDialog("Compile and Run")           # :270
    gd.add_numeric_field("Target: ", 8, 0, 3, "")                  # :271
    gd.set_insets(15, 5, 0)                                        # :272
    gd.add_checkbox("Generate debugging info (javac -g)", False)   # :273
    gd.add_help(compiler.HELP_URL)                                 # :274
    if message is not None:
        gd.add_message(message, FONT10)                            # :275-276
    return gd


def test_a_second_absence_stands_behind_the_first_and_the_columns_are_not_zero():
    """Take the newlines out and the dialog still refuses, at 262 px against 101.

    **This is the measurement that separates the growth pass from
    `Process ▸ FFT ▸ FFT Options...`' reading of it.** That dialog has no `addNumericField`,
    so both its columns are 0 px wide and its module reads the refusal as *only a label/field
    pair gives a column a width*. This one **has** the pair — `Target: ` and its field are the
    101 — and overflows anyway, because a checkbox's label is longer than a numeric field's.
    So the rule is not about dialogs with no fields.

    The 101 is measurer-dependent and the refusal is not: the third case takes the message
    away entirely and still refuses, so the checkbox alone is enough.
    """
    flat = compiler.INFO.replace("\n", " ")
    with pytest.raises(NotTranscribed, match="column-growth") as caught:
        _same_dialog(flat).layout(measure=crude)
    assert "needs 262px where they give 101px" in str(caught.value)
    assert "a Checkbox spanning 2 columns" in str(caught.value)
    with pytest.raises(NotTranscribed, match="column-growth"):
        _same_dialog(None).layout(measure=crude)


def test_the_dialog_is_titled_after_the_row_fiji_takes_away():
    """`:270` — a row labelled `Compiler...` opens a window named `Compile and Run`, which is
    the label of the third row, which on this install is not this class."""
    assert _same_dialog(None).title == "Compile and Run"
    assert any(r["label"] == COMPILE_AND_RUN for r in INVENTORY)


# ===========================================================================
# 5. The arithmetic below the dialog
# ===========================================================================

@pytest.mark.parametrize("given,expected", [
    (4, 8),      # :285-286, and unreachable from :288 below — only a file can produce it
    (5, 8),
    (3, 6),      # :287-288
    (6, 6),
    (7, 7),
    (8, 8),
    (11, 8),     # :289-290, clamped to the measured install's JVM
    (21, 8),
])
def test_validate_target_clamps_in_ij1s_order(given, expected):
    """All three clamps, and the first two are only distinguishable in this order: `4` floors
    to `6` at `:288` if `:285` has not already raised it to `8`."""
    prefs.reset()
    assert compiler.validate_target(given) == expected


def test_validate_target_writes_the_preference_on_every_call():
    """`:291` is inside `validateTarget`, which `showDialog` calls **before** the dialog as
    well as after it — so a cancelled dialog has still written the key, and the measured arm
    cannot tell the two writes apart."""
    prefs.reset()
    compiler.validate_target(21)
    assert prefs.get(prefs.JAVAC_TARGET) == 8
    compiler.validate_target(7)
    assert prefs.get(prefs.JAVAC_TARGET) == 7


def test_the_clamp_is_invisible_on_this_desktop_and_reachable_in_principle():
    """The declared divergence, both halves.

    With the JVM at 8 — the measured install — a stored 17 comes back 8 from ij1 and from
    here. With the JVM at 17, ij1 keeps 17 and PyFiji still says 8, because `JAVA_VERSION` is
    a constant. The second half is what the module's last section writes down, and this is
    the assertion that keeps it honest.
    """
    prefs.reset()
    assert compiler.validate_target(17) == 8
    assert compiler.validate_target(17, java_version=17) == 17


@pytest.mark.parametrize("given,expected", [
    (6, "1.6"), (7, "1.6"), (8, "1.8"), (11, "11"), (17, "17"),
])
def test_target_as_string_collides_at_six_and_seven(given, expected):
    """`:294-301`. Both 6 and 7 come back `"1.6"`, so a target `validate_target` can produce
    turns into a 1.6 compile. Named rather than corrected — ij1 ships it that way."""
    assert compiler.target_as_string(given) == expected


@pytest.mark.parametrize("name,expected", [
    ("Foo.java", True), ("Foo.macro", True), ("Foo.txt", True),
    ("Foo.class", False), ("Foo.ijm", False), ("Foo", False),
])
def test_accept_is_the_dead_filename_filter(name, expected):
    """`:258-260`. The class implements `java.io.FilenameFilter` and nothing ever hands it to
    a `list()` call — ij1's own comment says the filter *"doesn't work with Windows"*, which
    is `FileDialog.setFilenameFilter` being a no-op on Win32."""
    assert compiler.accept("any-directory", name) is expected


def test_add_jars_skips_underscored_jars_outside_a_jars_or_lib_folder(tmp_path):
    """`:186-196`, and the underscore rule is the whole of the method.

    A jar with an underscore is a *plugin* to `Menus`, so the compiler keeps it off the
    classpath — unless it sits in a folder ij1 calls a library folder. `isJarsFolder` is
    computed per directory and is not inherited by a recursed subdirectory, which is what the
    `plugins/jars/sub` case below is for.
    """
    plugins = tmp_path / "plugins"
    (plugins / "jars").mkdir(parents=True)
    (plugins / "jars" / "sub").mkdir()
    (plugins / "lib").mkdir()
    for path, names in (
            (plugins, ("plain.jar", "My_Plugin.jar", "notes.txt")),
            (plugins / "jars", ("lib_with_underscore.jar", "clean.jar")),
            (plugins / "jars" / "sub", ("under_score.jar",)),
            (plugins / "lib", ("other_lib.jar",))):
        for name in names:
            (path / name).write_bytes(b"")
    found = {pathlib.Path(p).name for p in compiler.add_jars(str(plugins), [])}
    assert found == {"plain.jar", "lib_with_underscore.jar", "clean.jar", "other_lib.jar"}
    # `plugins/jars/sub` does not inherit its parent's reading, so its underscored jar is out.
    assert "under_score.jar" not in found
    # And `My_Plugin.jar`, directly under `plugins`, is the case the rule exists for.
    assert "My_Plugin.jar" not in found


def test_add_jars_returns_the_empty_list_for_a_directory_that_is_not_there(tmp_path):
    """`:180-185` — `f.list()` is null for a missing path and ij1 returns without appending."""
    assert compiler.add_jars(str(tmp_path / "nothing"), []) == []


# ===========================================================================
# 6. `open`, and the three arms below `compileAndRun`
# ===========================================================================

@pytest.mark.parametrize("path,directory,name", [
    ("C:/x/Foo.java", "C:/x/", "Foo.java"),
    ("C:\\x\\Foo.java", "C:\\x\\", "Foo.java"),      # :237-238, the backslash fallback
    ("Foo.java", "", "Foo.java"),                    # :242-244, no separator at all
    ("/Foo.java", "", "/Foo.java"),                  # :239's `i > 0`, not `i >= 0`
])
def test_open_parses_a_given_path_by_hand_and_not_through_open_dialog(path, directory, name):
    """`:236-246`. ij1 looks for `/` **first** and only then `\\`, and requires the index to
    be greater than zero — so a path beginning with a separator is filed as an empty directory
    and a name that still carries it. Transcribed as written rather than routed through
    `OpenDialog.decodePath`, which parses differently."""
    compiler.reset()
    assert compiler.Compiler().open(path, "Compile and Run Plugin...") is True
    assert (compiler._dir, compiler._name) == (directory, name)


@pytest.mark.parametrize("msg,name,ok", [
    ("Compile and Run Plugin...", "Foo.java", True),     # :225-226
    ("Compile and Run Plugin...", "Foo.class", True),
    ("Compile and Run Plugin...", "Foo.ijm", False),
    ("Open macro or plugin", "Foo.ijm", True),           # :230
    ("Open macro or plugin", "Foo.bsh", True),
    ("Open macro or plugin", "Foo.class", False),        # the gate that swaps
])
def test_the_message_decides_which_extension_gate_applies(msg, name, ok, monkeypatch):
    """`:225`'s `msg.startsWith("Compile")` is the only thing separating `.class` from `.ijm`,
    so the string that *titles* the chooser is also the rule — which means `edit`'s gate is
    chosen by the absence of the word rather than by the argument `run` dispatched on.

    `.class` is the pair that shows it: allowed for a compile and refused for an edit, and
    `.ijm` the other way round.
    """
    compiler.reset()
    monkeypatch.setattr(compiler.OpenDialog, "with_default_dir",
                        classmethod(lambda cls, title, d, n: _picked("C:\\x\\", name)))
    assert compiler.Compiler().open("", msg) is ok
    if not ok:
        assert IJ.logs and "must end with" in IJ.logs[-1]


class _picked:
    """An `OpenDialog` that answers with a chosen file, so `open`'s gate can be tested with
    no chooser. `get_directory` and `get_file_name` are the two `open` reads, in that order.
    """

    def __init__(self, directory, name):
        self._dir, self._name = directory, name

    def get_directory(self):
        return self._dir

    def get_file_name(self):
        return self._name


def test_a_cancelled_chooser_leaves_the_statics_alone(monkeypatch):
    """`:222`'s `okay` is false, so `:248-250` does not run — and `edit` returns without ever
    needing an editor, which is the arm every committed cell of that row took."""
    compiler.reset()
    monkeypatch.setattr(compiler.OpenDialog, "with_default_dir",
                        classmethod(lambda cls, title, d, n: _picked(None, None)))
    assert compiler.Compiler().open("", "Open macro or plugin") is False
    assert compiler._name is None
    # The refusal is not reached: `edit`'s `if` is what guards it.
    compiler.Compiler().edit()


def test_edit_opens_the_editor_once_a_file_has_been_picked(tmp_path, monkeypatch, app):
    """`:46-47`. The chooser above it was built; the window under it is
    [#495](https://github.com/aseeber/PyFiji/issues/495)'s.

    This test used to assert the refusal `:46` raised, and the two statements it asserts now
    are the ones that replaced it. `Editor.setDefaultDirectory` (`:251`) is the third — it was
    the one line of `open` that nothing transcribed, and it fires on every successful pick.

    The path is a real file in `tmp_path`, because `Editor.open` reads it: the chooser can be
    substituted and the file cannot, which is the honest half of driving an arm the row's own
    committed cell never entered (`docs/wayfinder/command-effects.tsv:377` is a cancel).
    """
    from pyfiji.ij1 import editor
    from pyfiji.ui.editor import Editor

    (tmp_path / "Foo.ijm").write_text("run(\"Invert\");\n", encoding="utf-8")
    directory = str(tmp_path) + "\\"
    compiler.reset()
    editor.reset()
    monkeypatch.setattr(compiler.OpenDialog, "with_default_dir",
                        classmethod(lambda cls, title, d, n: _picked(directory, "Foo.ijm")))
    editor.show_listener = lambda r, c, f, o: Editor(r, c, f, o)
    window = None
    try:
        window = compiler.Compiler().edit()
        assert (compiler._dir, compiler._name) == (directory, "Foo.ijm")
        assert window.get_title() == "Foo.ijm"                        # Editor.java:47, :287
        assert window.get_text() == "run(\"Invert\");\n"
        assert editor.default_directory() == directory                # Compiler.java:251
    finally:
        if window is not None:
            window.close()
        editor.show_listener = None


def test_compile_and_run_refuses_at_the_compiler(monkeypatch):
    """`:58`. PyFiji's answer is *no compiler at all* rather than ij1's *no compiler found*,
    which is ADR 0018 §1's distinction — reproducing the second would file a shortfall as an
    ij1 outcome and send a reader to `Macro_Runner.downloadJar`."""
    compiler.reset()
    with pytest.raises(NotTranscribed, match="Java compiler"):
        compiler.Compiler().run("Foo.java")


def test_a_class_file_takes_the_other_arm_and_loses_one_character_and_then_five():
    """`:54-55` drops one character and `runPlugin:264` drops five, so `Foo.class` becomes
    `Foo.clas` and then `Foo`. Two methods sharing one off-by-design, asserted as the pair.

    **And `run` cannot reach this arm**, which is the reading the pair makes visible: `:37`
    refuses any argument that does not end `.java` before `compileAndRun` is called, so the
    `.class` branch inside it is reachable only from `IJ.runPlugIn` — or from here. ij1 ships
    a guard above a branch that the guard excludes.
    """
    compiler.reset()
    with pytest.raises(NotTranscribed) as caught:
        compiler.Compiler().compile_and_run("C:\\x\\Foo.class")
    assert "'Foo'" in str(caught.value)
    # `run` takes the error arm instead, and never gets here.
    compiler.reset()
    IJ.logs.clear()
    compiler.Compiler().run("C:\\x\\Foo.class")
    assert IJ.logs and "File name must end" in IJ.logs[-1]


def test_run_reports_a_bad_file_name_rather_than_refusing():
    """`:37-38`. The `else` is not a fall-through for an unrecognised argument — anything that
    is not `edit` or `options` is treated as a path, and a name that does not end `.java` gets
    `IJ.error` rather than `compileAndRun`."""
    compiler.reset()
    compiler.Compiler().run("Foo.txt")
    assert IJ.logs and "File name must end" in IJ.logs[-1]


def test_get_class_path_refuses_on_the_property_table():
    """`:168` is `System.getProperty("java.class.path")`, and it is the first thing appended
    — so there is no prefix for the rest to hang off. `add_jars` is the half that needs no
    JVM and is tested above.

    **The refusal survives [#648](https://github.com/aseeber/PyFiji/issues/648) and its
    reason changed.** It used to be *the property table `ij1/java_properties.py` ruled
    absent*; R1 **renames** that key to `python.path` rather than dropping it, so
    `system_properties.get_property("java.class.path")` is still `None` — never a Python
    value under a Java name — and the rename is the right one for a property *dump* and the
    wrong one for a **compiler classpath**: `sys.path` is where this process looks for
    modules, not a list of directories any javac would read. Asserted here because it is
    the one place in the tree where R1's renamed answer would have been a plausible
    substitute and is not.
    """
    from pyfiji.ij1 import system_properties

    assert system_properties.get_property("java.class.path") is None
    assert system_properties.get_property("python.path") is not None
    with pytest.raises(NotTranscribed, match="java.class.path"):
        compiler.Compiler().get_class_path("C:\\x\\Foo.java")


# ===========================================================================
# 7. The transcription against the pinned source
# ===========================================================================

@needs_tree
def test_the_info_message_is_ij1s_string_character_for_character():
    """Including the `" \\n"` blank line, which is why the message is one `addMessage` and not
    four — and therefore why the row stops where it does."""
    java = io.open(IJ1 / "plugin" / "Compiler.java", encoding="utf-8").read()
    body = java.split('private static final String info = ', 1)[1].split(";", 1)[0]
    literal = "".join(part.split('"')[1] for part in body.split("+") if '"' in part)
    assert literal.replace("\\n", "\n") == compiler.INFO
    assert "\n \n" in compiler.INFO


@needs_tree
def test_the_extension_gates_are_the_two_lists_ij1_tests():
    """`:226` and `:230`, read off the source rather than trusted from the module."""
    java = io.open(IJ1 / "plugin" / "Compiler.java", encoding="utf-8").read()
    for ext in compiler.COMPILE_EXTENSIONS:
        assert 'lcName.endsWith("' + ext + '")' in java
    for ext in compiler.EDIT_EXTENSIONS:
        assert 'lcName.endsWith("' + ext + '")' in java
    # `.bsh` is in the gate and not in the message ij1 prints, which is ij1's own slip: the
    # error lists five extensions where `:230` tests six.
    message = java.split('IJ.error("File name must end with \\".java\\", ', 1)[1]
    message = message.split('");', 1)[0]
    assert message == '\\".txt\\", \\".ijm\\", \\".js\\" or \\".py\\"'
    assert ".bsh" in compiler.EDIT_EXTENSIONS and "bsh" not in message
    assert len(compiler.EDIT_EXTENSIONS) == 6


@needs_tree
def test_the_target_key_is_the_string_ij1_spells():
    java = io.open(IJ1 / "plugin" / "Compiler.java", encoding="utf-8").read()
    assert 'TARGET_KEY = "javac.target"' in java
    assert prefs.JAVAC_TARGET.name == "." + "javac.target"
    assert 'Prefs.get(TARGET_KEY, 8)' in java


@needs_tree
def test_java_version_has_five_other_call_sites_so_a_general_one_is_not_this_tickets():
    """The module's last section prices the alternative: an `ij.java_version()` would answer
    `ImageJ.java`'s two, `ImageInfo`'s and `JavaProperties`' as well, from a two-row ticket.

    Derived rather than listed, so the price is re-read every run.
    """
    callers = {}
    for path in IJ1.rglob("*.java"):
        text = io.open(path, encoding="utf-8", errors="replace").read()
        hits = text.count("IJ.javaVersion()")
        if hits:
            callers[path.name] = hits
    assert callers == {"ImageJ.java": 2, "Compiler.java": 2,
                       "ImageInfo.java": 1, "JavaProperties.java": 1}
    assert sum(callers.values()) - callers["Compiler.java"] == 4
