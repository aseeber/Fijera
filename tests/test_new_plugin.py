"""`ij.plugin.NewPlugin`'s nine rows, against the recorded cells and against the source.

The headline is `test_the_reference_cells`: each of the nine rows is run on both of the effect
reference's specimens, and the window the row would have opened is compared to the one Fiji
recorded in `docs/wayfinder/command-effects.tsv`. Eighteen comparisons, no display, no Fiji, and
no `ij.plugin.frame.Editor` — because the whole of the comparison is the **name**, which is what
the measured install's patched `createMacro` branches on and what ij1's `Editor` puts in its
title bar.

That is the strongest assertion available to a class where no row runs. PyFiji cannot open the
window, so it cannot reproduce the cell; what it can do is compute the one value the cell's
content is a function of, and be checked against six recorded titles and three recorded
silences. The three silences are the assertion that matters, because a transcription of ij1
alone would predict a window for all nine — see `new_plugin`'s module docstring for
`ij1-patcher`'s rewrite and [#172](https://github.com/aseeber/PyFiji/issues/172) for the
measurement.
"""
from __future__ import annotations

import csv
import io
import pathlib
import sys

import pytest

from pyfiji.ij1 import executer, macro, new_plugin
from pyfiji.ij1.shortfall import NotTranscribed

EFFECTS = pathlib.Path(__file__).resolve().parents[1] / "docs" / "wayfinder" / \
    "command-effects.tsv"

#: The nine arguments in `NewPlugin.run`'s own chain order (`NewPlugin.java:27-64`), each with
#: the label `IJ_Props.txt` gives it. `text` is `new03` under `File ▸ New`; the rest are
#: `new_01`-`new_10` under `Plugins ▸ New `.
ROWS = (
    ("text", "Text Window"),
    ("macro", "Macro"),
    ("macro-tool", "Macro Tool"),
    ("javascript", "JavaScript"),
    ("plugin", "Plugin"),
    ("frame", "Plugin Frame"),
    ("plugin-tool", "Plugin Tool"),
    ("filter", "Plugin Filter"),
    ("text+dialog", "Text Window..."),
)

#: The three the patcher diverts into Fiji's Script Editor, and the predicate that picks them:
#: a name ending `.ijm`, with `.txt` rewritten to `.ijm` first. Spelled as the two suffixes
#: rather than as a list of arguments, so that the test derives the membership instead of
#: restating it — `test_the_reference_cells` is what ties the predicate to the measurement.
DIVERTED_SUFFIXES = (".txt", ".ijm")


@pytest.fixture(autouse=True)
def statics():
    """`showDialog` writes four module statics, so every test starts from ij1's initial four."""
    new_plugin.reset()
    yield
    macro.set_options(None)
    new_plugin.reset()


def reference_rows():
    """`command-effects.tsv`'s nine `ij.plugin.NewPlugin` rows, keyed by argument."""
    with io.open(EFFECTS, encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle, delimiter="\t"))
    return {r["arg"]: r for r in rows if r["klass"] == "ij.plugin.NewPlugin"}


def windows_added(row, which):
    """The non-image windows one recorded cell gained, as a set of titles.

    The harness writes the `wins` observable as `before>after` inside `obs_<which>`, each side
    a `|`-joined list of `WindowManager.getNonImageTitles()`. A row that moved nothing has no
    `obs` cell at all, which is the empty set here — and telling that apart from *"the row was
    not measured"* is the `outcome` column's job, asserted separately below.
    """
    obs = row["obs_" + which]
    if not obs or obs == "-":
        return set()
    assert obs.startswith("wins="), f"the only observable these rows move is wins: {obs!r}"
    before, _, after = obs[len("wins="):].partition(">")
    return set(after.split("|")) - set(before.split("|"))


def name_for(arg):
    """The name `createMacro` finally hands `:99-100`, for one argument.

    The refusal is what carries it out: `create_macro` computes the name, writes it to
    `self.name` and then raises, so a caller that catches the raise reads the same value ij1's
    `ed.create` would have been passed.
    """
    plugin = new_plugin.NewPlugin()
    macro.set_options("pyfiji-suppresses-the-dialog")
    try:
        with pytest.raises(NotTranscribed):
            plugin.run(arg)
    finally:
        macro.set_options(None)
    return plugin.name


# ---------------------------------------------------------------------------
# 1. against the committed reference
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("arg,label", ROWS)
@pytest.mark.parametrize("which", ("a", "b"))
def test_the_reference_cells(arg, label, which):
    """The window each row opened, on both specimens, against the name PyFiji computes.

    Six rows opened exactly one non-image window and its title **is** the computed name. Three
    opened none, and those three are exactly the ones whose computed name ends `.txt` or
    `.ijm`. Both halves are asserted here, so a change to `run`'s naming that moved a row across
    the patcher's predicate would fail against the measurement rather than against a list.
    """
    row = reference_rows()[arg]
    assert row["label"] == label, "the argument and the label are one row's, in the reference"
    assert row["outcome_" + which] == "OK", "every one of the nine completed on both specimens"
    name = name_for(arg)
    added = windows_added(row, which)
    if name.endswith(DIVERTED_SUFFIXES):
        assert added == set(), (
            f"{label}: the patcher's .ijm arm returns above Editor.java:133-135, so nothing "
            f"reaches WindowManager — but the cell recorded {added}")
    else:
        assert added == {name}, (
            f"{label}: ij1's own Editor registers under the name createMacro passed it")


def test_the_split_is_three_and_six_and_the_reference_says_which():
    """The population behind the parametrised test, counted once rather than nine times.

    A per-row assertion cannot fail when a row leaves the population, and this class's whole
    finding is a *split* — so the two sides are counted here and the count is derived from the
    cells, not from `DIVERTED_SUFFIXES`.
    """
    rows = reference_rows()
    assert len(rows) == 9, "ADR 0018's #169 addendum credits this class with exactly nine rows"
    silent = {arg for arg in rows
              if not windows_added(rows[arg], "a") and not windows_added(rows[arg], "b")}
    assert silent == {"text", "macro", "macro-tool"}
    assert {arg for arg in rows if name_for(arg).endswith(DIVERTED_SUFFIXES)} == silent
    opened = {arg: windows_added(rows[arg], "a") for arg in rows if arg not in silent}
    assert all(len(w) == 1 for w in opened.values()), "one window each, never two"
    assert set().union(*opened.values()) == {
        "Script.js", "My_Plugin.java", "Filter_Plugin.java", "Plugin_Frame.java",
        "Prototype_Tool.java", "Untitled"}


def test_both_specimens_agree_which_is_why_the_tier_reads_invariant():
    """`tier` is `invariant` on all nine, and the cells are what makes that a reading.

    Asserted rather than assumed because the whole of this module's evidence is the invariant
    cell: if the two specimens had disagreed on any row, that row would owe a measurement this
    ticket did not take.
    """
    for arg, row in reference_rows().items():
        assert row["tier"] == "invariant", arg
        assert windows_added(row, "a") == windows_added(row, "b"), arg


# ---------------------------------------------------------------------------
# 2. the dispatch, NewPlugin.java:25-79
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("arg,type,name", [
    ("text", new_plugin.TEXT_FILE, "Untitled.txt"),
    ("", new_plugin.TEXT_FILE, "Untitled.txt"),
    ("macro", new_plugin.MACRO, "Macro.ijm"),
    ("macro-tool", new_plugin.TEMPLATE, "Circle_Tool.txt"),
    ("javascript", new_plugin.JAVASCRIPT, "Script.js"),
    ("plugin", new_plugin.TEMPLATE, "My_Plugin.src"),
    ("frame", new_plugin.TEMPLATE, "Plugin_Frame.src"),
    ("plugin-tool", new_plugin.TEMPLATE, "Prototype_Tool.src"),
    ("filter", new_plugin.TEMPLATE, "Filter_Plugin.src"),
])
def test_each_argument_picks_its_type_and_its_name(arg, type, name, monkeypatch):
    """`:27-64`, one arm at a time, read before `createMacro` renames anything.

    `create_macro` is stubbed out so the assertion is about the chain and not about what
    happens under it — the rename is `macro_file_name`'s and is asserted there.
    """
    seen = []
    monkeypatch.setattr(new_plugin.NewPlugin, "create_macro", lambda self, n: seen.append(n))
    plugin = new_plugin.NewPlugin()
    plugin.run(arg)
    assert (plugin.type, plugin.name) == (type, name)
    assert seen == [name], "`:74` hands createMacro the name the chain chose"


def test_the_text_arm_catches_text_plus_dialog_because_it_is_a_startswith():
    """`:27` is `arg.startsWith("text")`, so two arguments take one arm.

    The consequence is `:66`: `text+dialog` is `TEXT_FILE` like `text`, and the only thing that
    separates them is the second test on the raw argument. An `equals` at `:27` would send
    `text+dialog` past every branch and into `createPlugin` at `:69-70`, which is a different
    row entirely — so this is the one place in the chain where order is observable.
    """
    plugin = new_plugin.NewPlugin()
    macro.set_options("pyfiji-suppresses-the-dialog")
    with pytest.raises(NotTranscribed):
        plugin.run("text+dialog")
    assert plugin.type == new_plugin.TEXT_FILE
    assert plugin.name == "Untitled", "the dialog's own default, not `Untitled.txt`"


def test_the_alt_key_arm_is_transcribed_and_unreachable():
    """`:29-32` picks `Untitled.ijm` over `Untitled.txt` when alt is down.

    `IJ.alt_key_down` is permanently false — `executer` builds no modifier state — so the arm
    cannot be reached by a PyFiji gesture and is driven here by moving the predicate. Both names
    are in `_ARGUMENT_BY_NAME` and both are diverted, so the alt key changes the Script Editor's
    tab title and nothing else about the row's answer.
    """
    from pyfiji.ij1.ij import IJ
    assert IJ.alt_key_down() is False
    plugin = new_plugin.NewPlugin()
    with pytest.raises(NotTranscribed) as raised:
        plugin.run("text")
    plain = str(raised.value)

    original = type(IJ).alt_key_down
    try:
        type(IJ).alt_key_down = lambda self: True
        pressed = new_plugin.NewPlugin()
        with pytest.raises(NotTranscribed) as raised_alt:
            pressed.run("text")
    finally:
        type(IJ).alt_key_down = original
    assert pressed.name == "Untitled.ijm"
    assert pressed.name.endswith(DIVERTED_SUFFIXES) and plugin.name.endswith(
        DIVERTED_SUFFIXES)
    assert str(raised_alt.value) == plain, "one sentence answers both names"


def test_the_table_arm_is_not_this_class_s_row_and_needs_a_text_window():
    """`:54-63` — `arg=="table"`, which `IJ_Props.txt` sends to `SimpleCommands` and not here.

    Reached only by calling this class directly. `IJ.is_macro()` is false with no interpreter,
    so the `TABLE` else-arm is what a PyFiji gesture would get, and it shows the `New Table`
    dialog before refusing at the window `ResultsTable.show` would build.

    **The class landed with [#483](https://github.com/aseeber/PyFiji/issues/483) and this
    arm still refuses**, which is why the assertion below reads the sentence rather than
    restating it: what the row needs is `ResultsTable.show`'s non-Results arm
    (`ResultsTable.java:1097-1139`), and the window is one statement inside that arm.
    `tests/test_text_window.py` §7 accounts for this label and its six siblings.
    """
    plugin = new_plugin.NewPlugin()
    macro.set_options("pyfiji-suppresses-the-dialog")
    with pytest.raises(NotTranscribed) as raised:
        plugin.run("table")
    assert plugin.type == new_plugin.TABLE
    assert "ij.text.TextWindow" in str(raised.value)
    assert "Table" in plugin.name


def test_an_unrecognised_argument_reaches_createPlugin_and_is_not_a_silent_no_op():
    """`:64` has no `else`, so `type` is still `-1` at `:69` and `:70` fires.

    Worth its own test because two sibling classes do the opposite: `simple_commands.run` and
    `image_math.run` return having done nothing. Here ij1 builds a plugin skeleton named
    `Converted_Macro.java` whose body is the unrecognised argument, so a wrong argument is
    **visible** rather than swallowed.
    """
    plugin = new_plugin.NewPlugin()
    with pytest.raises(NotTranscribed) as raised:
        plugin.run("no-such-argument")
    assert plugin.name == "Converted_Macro.java"
    assert "IJ.runPlugIn" in str(raised.value)
    assert "public class Converted_Macro implements PlugIn {" in plugin.source
    assert "no-such-argument" in plugin.source


def test_createPlugin_is_unreachable_from_every_one_of_the_nine_rows():
    """`:77`'s `else` needs `PLUGIN`, `PLUGIN_FILTER` or `PLUGIN_FRAME`, which `:27-64` never sets.

    Derived by running all nine and asserting the arm was not entered, rather than by reading
    the chain — the module docstring makes the claim and this is what would catch it going
    stale if a tenth argument were ever added above.
    """
    entered = []
    plugin_types = set()
    for arg, _label in ROWS:
        plugin = new_plugin.NewPlugin()
        original = new_plugin.NewPlugin.create_plugin
        try:
            new_plugin.NewPlugin.create_plugin = (
                lambda self, n, t, m: entered.append((n, t, m)))
            macro.set_options("pyfiji-suppresses-the-dialog")
            with pytest.raises(NotTranscribed):
                plugin.run(arg)
        finally:
            new_plugin.NewPlugin.create_plugin = original
            macro.set_options(None)
        plugin_types.add(plugin.type)
    assert entered == []
    assert plugin_types == {new_plugin.TEXT_FILE, new_plugin.MACRO, new_plugin.TEMPLATE,
                            new_plugin.JAVASCRIPT}
    assert not plugin_types & {new_plugin.PLUGIN, new_plugin.PLUGIN_FILTER,
                               new_plugin.PLUGIN_FRAME}


# ---------------------------------------------------------------------------
# 3. the arithmetic createMacro does for a window that is not here
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("name,options", [
    ("Untitled.txt", new_plugin.MENU_BAR),
    ("Macro.ijm", new_plugin.MENU_BAR | new_plugin.RUN_BAR | new_plugin.INSTALL_BUTTON),
    ("Script.js", new_plugin.MENU_BAR | new_plugin.RUN_BAR),
    ("Circle_Tool.txt", new_plugin.MENU_BAR),
    ("My_Plugin.src", new_plugin.MENU_BAR),
    ("Untitled", new_plugin.MENU_BAR),
])
def test_the_editor_options_bitmask(name, options):
    """`:82-86`. `.ijm` is the only name that earns all three bits."""
    assert new_plugin.editor_options(name) == options


def test_the_bitmask_is_computed_before_the_rename_and_the_four_templates_prove_it():
    """`:82-86` runs at `:82` and the `.src` rename at `:91-92`, so the four templates are
    costed as `.src` and get `MENU_BAR` alone.

    Reversing the two would give `My_Plugin.java` the same bitmask, so the order is invisible
    on these four — which is why the assertion is on the *value* `create_macro` recorded and
    not on the name.
    """
    for arg in ("plugin", "frame", "plugin-tool", "filter"):
        plugin = new_plugin.NewPlugin()
        with pytest.raises(NotTranscribed):
            plugin.run(arg)
        assert plugin.name.endswith(".java"), "renamed by :91-92"
        assert plugin.editor_options == new_plugin.MENU_BAR
        assert new_plugin.editor_options(plugin.name) == new_plugin.MENU_BAR


def test_monospaced_and_the_menu_bar_are_the_two_bits_the_dialog_can_move():
    """`:82` — the only two bits `createMacro` takes from state rather than from the name."""
    assert new_plugin.editor_options("x", monospaced=True, menu_bar=True) == (
        new_plugin.MONOSPACED | new_plugin.MENU_BAR)
    assert new_plugin.editor_options("x", monospaced=False, menu_bar=False) == 0
    assert new_plugin.editor_options("x.ijm", monospaced=True, menu_bar=False) == (
        new_plugin.MONOSPACED | new_plugin.RUN_BAR | new_plugin.INSTALL_BUTTON)


@pytest.mark.parametrize("name,extension,want", [
    # `:90-91` — no dot at all, so the extension is appended.
    ("Untitled", ".ijm", "Untitled.ijm"),
    # `:88-89` — a dot with a short tail, so the tail is replaced.
    ("Macro.txt", ".ijm", "Macro.ijm"),
    # `:86-87` — a dot followed by a **digit**, so ij1 appends instead of replacing. This is
    # the branch a partial copy drops, and `image.001` is the shape it protects.
    ("image.001", ".java", "image.001.java"),
    # `:85` — a tail longer than four characters is not an extension.
    ("Some.longtail", ".js", "Some.longtail.js"),
    # `:90` — already ending in it, so nothing is appended twice.
    ("Script.js", ".js", "Script.js"),
    # `:82-83` — the guards.
    ("Script.js", "", "Script.js"),
    (None, ".js", None),
])
def test_set_extension(name, extension, want):
    """SaveDialog.setExtension, SaveDialog.java:81-93 — every branch."""
    assert new_plugin.set_extension(name, extension) == want


@pytest.mark.parametrize("type,name,want", [
    (new_plugin.TEMPLATE, "My_Plugin.src", "My_Plugin.java"),
    (new_plugin.TEMPLATE, "Circle_Tool.txt", "Circle_Tool.txt"),
    (new_plugin.MACRO, "Macro.ijm", "Macro.ijm"),
    (new_plugin.MACRO, "Untitled", "Untitled.ijm"),
    (new_plugin.JAVASCRIPT, "Script.js", "Script.js"),
    (new_plugin.JAVASCRIPT, "Untitled", "Untitled.js"),
    (new_plugin.TEXT_FILE, "Untitled.txt", "Untitled.txt"),
    (new_plugin.TEXT_FILE, "Untitled", "Untitled"),
])
def test_macro_file_name(type, name, want):
    """`:91-98` — the three rewrites, in ij1's order."""
    assert new_plugin.macro_file_name(type, name) == want


def test_the_javascript_arm_renames_a_file_literally_called_Macro():
    """`:96` — `if (name.equals("Macro")) name = "script"`, and then `.js` is appended.

    Reachable only through `New Text Window`'s Name field, and only for a `JAVASCRIPT` type,
    which no argument of this class produces together. Transcribed live because a comment
    claiming a branch exists is not a branch.
    """
    assert new_plugin.macro_file_name(new_plugin.JAVASCRIPT, "Macro") == "script.js"
    assert new_plugin.macro_file_name(new_plugin.MACRO, "Macro") == "Macro.ijm"


def test_the_src_rename_happens_before_the_type_tests():
    """`:91-92` is above `:93-98`, so a `.src` name never reaches either extension test.

    Asserted through a `MACRO` type, where the order is observable: with the rename first,
    `x.src` becomes `x.java` and `:93`'s `!name.endsWith(".ijm")` then rewrites it to `x.ijm`.
    A copy that ran the type tests first would produce `x.src.ijm` or `x.ijm`, neither of which
    is this.
    """
    assert new_plugin.macro_file_name(new_plugin.MACRO, "x.src") == "x.ijm"
    assert new_plugin.macro_file_name(new_plugin.TEMPLATE, "x.src") == "x.java"


def test_the_generated_plugin_source_is_ij1_s_string_exactly():
    """`:114-128`, the fourteen appends and the tab substitution."""
    assert new_plugin.plugin_source("My_Plugin", "") == (
        "import ij.*;\n"
        "import ij.process.*;\n"
        "import ij.gui.*;\n"
        "import java.awt.*;\n"
        "import ij.plugin.*;\n"
        "\n"
        "public class My_Plugin implements PlugIn {\n"
        "\n"
        "    public void run(String arg) {\n"
        "    }\n"
        "\n"
        "}\n")


def test_the_tab_substitution_runs_over_the_methods_argument_too():
    """`:128` replaces on the **joined** string, so a caller's tabs are re-indented as well.

    This is the reason `plugin_source` is a function rather than a constant with the body
    interpolated after: a template applied first and substituted second would leave the
    caller's tab alone, and the two differ on exactly this input.
    """
    generated = new_plugin.plugin_source("X", "\tIJ.log(\"hi\");\n")
    assert "\t" not in generated
    assert "    IJ.log(\"hi\");\n" in generated


def test_the_template_resource_is_absent_and_says_so_as_a_value():
    """`:90` reads out of `ij.jar` and PyFiji has none, so `:99`'s null test stays live.

    Returning ij1's own not-found value rather than raising is what keeps the five rows that
    need it able to name **both** the resource and the window; a raise here would have stopped
    at the first and hidden the second.
    """
    assert new_plugin._template("Circle_Tool.txt") is None
    for arg in ("macro-tool", "plugin", "frame", "plugin-tool", "filter"):
        plugin = new_plugin.NewPlugin()
        with pytest.raises(NotTranscribed) as raised:
            plugin.run(arg)
        assert "openFromIJJarAsString" in str(raised.value)


def test_the_four_rows_that_need_no_resource_do_not_claim_one():
    """The other side of the same split: a sentence naming a gap a row has not got is a lie
    about the row, and these four are `TEXT_FILE`, `MACRO` or `JAVASCRIPT` rather than TEMPLATE.
    """
    for arg in ("text", "macro", "javascript", "text+dialog"):
        plugin = new_plugin.NewPlugin()
        macro.set_options("pyfiji-suppresses-the-dialog")
        try:
            with pytest.raises(NotTranscribed) as raised:
                plugin.run(arg)
        finally:
            macro.set_options(None)
        assert "openFromIJJarAsString" not in str(raised.value)


# ---------------------------------------------------------------------------
# 4. showDialog, which runs
# ---------------------------------------------------------------------------
def test_the_new_text_window_dialog_is_built_from_the_statics():
    """`:144-160` — title, four fields, two checkboxes, and the two statics as defaults."""
    plugin = new_plugin.NewPlugin()
    plugin.type = new_plugin.TEXT_FILE
    macro.set_options("pyfiji-suppresses-the-dialog")
    assert plugin.show_dialog() is True
    assert plugin.name == "Untitled"
    assert (new_plugin._columns, new_plugin._rows) == (80, 24)


def test_under_macro_options_the_menu_bar_box_reads_clear_whatever_its_default():
    """`:158` adds `Menu Bar` with a hard-coded `true`, and `getNextBoolean` ignores that.

    `generic_dialog.get_next_boolean` reads a bare key's **presence** in the options string
    (`GenericDialog.java:1348-1350`) and never the checkbox's own state, so a scripted run of
    this dialog clears `menuBar` where a click would leave it ticked. That flips `MENU_BAR` out
    of `:82`'s bitmask — the one bit of `createMacro`'s arithmetic that a macro and a click
    disagree on, and it is invisible in the recorded cells because the cell records a window
    **title**. Asserted in both directions so the asymmetry is written down rather than
    discovered again.
    """
    plugin = new_plugin.NewPlugin()
    plugin.type = new_plugin.TEXT_FILE
    macro.set_options("pyfiji-suppresses-the-dialog")
    assert plugin.show_dialog() is True
    assert plugin.menu_bar is False and plugin.monospaced is False
    assert new_plugin.editor_options("Untitled", plugin.monospaced, plugin.menu_bar) == 0

    named = new_plugin.NewPlugin()
    named.type = new_plugin.TEXT_FILE
    macro.set_options("name=x width=80 height=24 menu monospaced")
    assert named.show_dialog() is True
    assert named.menu_bar is True and named.monospaced is True
    assert new_plugin.editor_options("Untitled", named.monospaced, named.menu_bar) == (
        new_plugin.MONOSPACED | new_plugin.MENU_BAR)


def test_the_new_table_dialog_omits_the_two_checkboxes_and_keeps_its_own_statics():
    """`:136-142` and `:156` — a different title, different units, and no checkbox pair."""
    plugin = new_plugin.NewPlugin()
    plugin.type = new_plugin.TABLE
    macro.set_options("pyfiji-suppresses-the-dialog")
    assert plugin.show_dialog() is True
    assert plugin.name == "Table"
    assert (new_plugin._table_width, new_plugin._table_height) == (350, 250)


def test_the_dialog_writes_its_answers_back_into_the_statics():
    """`:173-174` — and unconditionally, with no `IJ.isMacro()` guard.

    `new_image.py`'s dialog has that guard and this one does not, which is why a scripted run
    moves the remembered size here where it would not there.
    """
    macro.set_options("name=Notes width=120 height=40")
    plugin = new_plugin.NewPlugin()
    plugin.type = new_plugin.TEXT_FILE
    assert plugin.show_dialog() is True
    assert plugin.name == "Notes"
    assert (new_plugin._columns, new_plugin._rows) == (120, 40)


@pytest.mark.parametrize("width,height,want", [
    # `:175-176` — the text window **ceils**.
    (500, 500, (200, 100)),
    # `:168-169` — and both dialogs floor at 1.
    (0, 0, (1, 1)),
    (-9, -9, (1, 1)),
    (200, 100, (200, 100)),
])
def test_the_text_window_clamps(width, height, want):
    """`:168-169` then `:175-176`, in that order: floored at 1, then ceiled at 200 and 100."""
    macro.set_options(f"name=x width={width} height={height}")
    plugin = new_plugin.NewPlugin()
    plugin.type = new_plugin.TEXT_FILE
    assert plugin.show_dialog() is True
    assert (new_plugin._columns, new_plugin._rows) == want


@pytest.mark.parametrize("width,height,want", [
    # `:180-181` — the table **floors**, and at different numbers.
    (10, 10, (128, 75)),
    (0, 0, (128, 75)),
    (400, 300, (400, 300)),
])
def test_the_table_clamps_in_the_opposite_direction(width, height, want):
    """`:180-181`. Two arms of one method clamping opposite ways is the asymmetry worth a test:
    a 500-column text window comes back 200 and a 10-pixel table comes back 128.
    """
    macro.set_options(f"name=x width={width} height={height}")
    plugin = new_plugin.NewPlugin()
    plugin.type = new_plugin.TABLE
    assert plugin.show_dialog() is True
    assert (new_plugin._table_width, new_plugin._table_height) == want


def test_a_cancelled_dialog_stops_the_row_before_it_refuses():
    """`:163-164` returns false and `:67` returns out of `run`, so nothing raises at all.

    The one path through this class that neither works nor refuses, and it is ij1's: a user who
    cancels `New Text Window` has not asked for a window.
    """
    from pyfiji.ij1 import generic_dialog
    plugin = new_plugin.NewPlugin()
    original = generic_dialog.GenericDialog.show_dialog

    def cancel(self):
        original(self)
        self.was_canceled = True

    try:
        generic_dialog.GenericDialog.show_dialog = cancel
        macro.set_options("pyfiji-suppresses-the-dialog")
        plugin.run("text+dialog")               # no raise
    finally:
        generic_dialog.GenericDialog.show_dialog = original
        macro.set_options(None)


def test_reset_puts_the_four_statics_back():
    """Not ij1's — see `new_plugin.reset`. Asserted because every other test relies on it."""
    macro.set_options("name=x width=7 height=7")
    plugin = new_plugin.NewPlugin()
    plugin.type = new_plugin.TEXT_FILE
    plugin.show_dialog()
    assert (new_plugin._columns, new_plugin._rows) != (80, 24)
    new_plugin.reset()
    assert (new_plugin._columns, new_plugin._rows) == (80, 24)
    assert (new_plugin._table_width, new_plugin._table_height) == (350, 250)


def test_get_editor_is_none_and_that_is_a_shape_ij1_produces():
    """`:187-189`. `createPlugin`'s `:109` returns on a null editor, so ij1 has this state too."""
    assert new_plugin.NewPlugin().get_editor() is None


# ---------------------------------------------------------------------------
# 5. the registration, and the promise each row makes
# ---------------------------------------------------------------------------
def test_all_nine_labels_are_registered_as_mechanism_gaps():
    """`executer.MECHANISM_GAPS` is filled by the walk out of this module's `MENU_GAPS`."""
    executer.register_menu_rows()
    for _arg, label in ROWS:
        assert label in new_plugin.MENU_GAPS
        assert executer.MECHANISM_GAPS[label] == new_plugin.MENU_GAPS[label]
    assert len(new_plugin.MENU_GAPS) == 9


def test_this_module_declares_no_rows_that_run():
    """The first module in the package with `MENU_GAPS` and no `MENU_ROWS`.

    Asserted rather than left implicit because `executer._register_module` returns early when
    both `MENU_ROWS` and `MENU_ANY_ARGUMENT` are absent, and a `MENU_ROWS` added here without a
    `MENU_COMMAND` would be silently registered as nothing at all.
    """
    assert not hasattr(new_plugin, "MENU_ROWS")
    assert not hasattr(new_plugin, "MENU_COMMAND")
    assert not hasattr(new_plugin, "MENU_ANY_ARGUMENT")


def test_every_sentence_names_a_mechanism_the_survey_has_vocabulary_for():
    """`command_survey.MECHANISM_NAMES` is the closed vocabulary and `--check` enforces it.

    Checked here as well as there so that a sentence reworded in this file fails in this file's
    own test run, rather than two minutes later in a tool that reads every module.
    """
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
    import command_survey

    for label, sentence in new_plugin.MENU_GAPS.items():
        assert command_survey.mechanism_named(sentence) is not None, label
    for arg, sentence in new_plugin.NOT_TRANSCRIBED.items():
        assert command_survey.mechanism_named(sentence) is not None, arg


def test_the_nine_sentences_split_three_and_six_by_the_window_they_name():
    """Three name Fiji's Script Editor and six name ij1's `Editor`, and no row names both.

    The split is the module's finding, so it is asserted on the sentences as well as on the
    cells: a row moved to the wrong side would still pass `test_the_reference_cells` if its
    *name* were right and its sentence wrong.
    """
    script_editor = {label for label, s in new_plugin.MENU_GAPS.items()
                     if "Script Editor" in s}
    ij1_editor = {label for label, s in new_plugin.MENU_GAPS.items()
                  if "ij.plugin.frame.Editor" in s}
    assert script_editor == {"Text Window", "Macro", "Macro Tool"}
    assert len(ij1_editor) == 6
    assert not script_editor & ij1_editor
    assert script_editor | ij1_editor == set(new_plugin.MENU_GAPS)


def test_the_name_table_covers_every_name_the_chain_can_produce_and_nothing_else():
    """`_ARGUMENT_BY_NAME`, in both directions.

    A name `run` can produce and this table has not got is a `KeyError` at the refusal — the
    row would crash instead of refusing. An entry no name reaches is a sentence nothing says,
    which is `NO_FAITHFUL_FORM`'s rule applied to a smaller table.
    """
    produced = {name_for(arg) for arg, _label in ROWS} | {"Untitled.ijm"}
    assert produced == set(new_plugin._ARGUMENT_BY_NAME)
    assert set(new_plugin._ARGUMENT_BY_NAME.values()) <= set(new_plugin.NOT_TRANSCRIBED)


def test_the_nine_labels_are_labels_fiji_has():
    """PyFiji invents no label, which is `command_survey --check`'s first asymmetric assertion.

    Read off the effect reference here rather than off the inventory, because that is the same
    asset `test_the_reference_cells` joins to and a label that agreed with one and not the other
    would be a join this ticket got wrong.
    """
    assert {row["label"] for row in reference_rows().values()} == {
        label for _arg, label in ROWS}


def test_the_two_text_window_labels_are_two_rows_and_not_one():
    """`Text Window` and `Text Window...` differ by three characters and by everything else.

    Different argument, different submenu, different computed name, and on the measured install
    different windows — the first is diverted and the second is not. A transcription that folded
    them into one label would have to pick one of the two cells and be wrong about the other.
    """
    rows = reference_rows()
    assert rows["text"]["label"] == "Text Window"
    assert rows["text+dialog"]["label"] == "Text Window..."
    assert rows["text"]["paths"].strip() == "File > New > Text Window"
    assert rows["text+dialog"]["paths"].strip().startswith("Plugins > New")
    assert name_for("text") != name_for("text+dialog")
    assert windows_added(rows["text"], "a") == set()
    assert windows_added(rows["text+dialog"], "a") == {"Untitled"}
