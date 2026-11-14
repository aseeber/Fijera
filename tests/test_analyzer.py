"""One class, five rows, four floors — #327.

`ij.plugin.filter.Analyzer` is the process-wide `ResultsTable` and the four `setup` arms
that reach it. Two of the four run on the day the class arrives, because what they need is
`ij.measure.ResultsTable` and PyFiji has had that since #96;
`docs/wayfinder/analyzer-arms.md` is the reading.

WHY THIS FILE **CAN** END IN WHOLE-CELL COMPARISONS WHERE #305's COULD NOT
=========================================================================
`tests/test_commands.py` opens by saying that seven refusals cannot be checked against
`command-effects.tsv`, because a refused row produces no cell and *"asserting that PyFiji
does nothing would pass with the module deleted"*. Two of this class's rows are not
refusals, and the reference's three table observables — `rtn`, `rthead` and the `rt`
digest — are all things PyFiji can compute from the same seeded table.

So `test_summarize_reproduces_the_measured_cell` and its `clear` partner recompute the
harness's own digest, `sha256(join("|", getRowAsString(i)))[:8]`, and compare it to the
eight hex characters in the committed row. That is the strongest shape available without a
launch: an expectation that cannot move with its subject, because it was recorded off a
running Fiji before this module existed.

The other three rows are checked the three ways #305 established — against ij1's own
source sliced out of the tree, against the reference's metadata, and against the registry
in both directions.
"""
from __future__ import annotations

import hashlib
import pathlib
import re
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                        # noqa: E402

from pyfiji.ij1 import analyzer, executer, measurements, menus, prefs   # noqa: E402
from pyfiji.ij1 import plugin_filter, results_table                # noqa: E402
from pyfiji.ij1.results_table import ResultsTable                  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                    # noqa: E402

#: `pyfiji_rows()` answers `(leaves, commands)`, and it must run before
#: `menus.get_commands()` in any test — `prefs.load()` raises `PrefsLoadedTooLate`
#: once a key has been served from its default, and the boot inside it is what puts
#: the file in front of the first read.

IJ1 = (pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src"
       / "ImageJ-1.54p" / "ij")
JAVA = (IJ1 / "plugin" / "filter" / "Analyzer.java").read_text(encoding="utf-8")
RT_JAVA = (IJ1 / "measure" / "ResultsTable.java").read_text(encoding="utf-8")

#: `setup`'s body alone, `Analyzer.java:91-108`, sliced rather than transcribed for
#: `test_commands.RUN_BODY`'s reason: an upgrade that moves an arm fails here instead of
#: leaving a stale sentence behind.
SETUP_BODY = JAVA.split("public int setup(String arg, ImagePlus imp)")[1].split(
    "public void run(ImageProcessor ip)")[0]

#: `summarize`'s body, `:888-927`.
SUMMARIZE_BODY = JAVA.split("public void summarize() {")[1].split("\n\t}")[0]

#: `resetCounter`'s body, `:938-960`.
RESET_COUNTER_BODY = JAVA.split(
    "public synchronized static boolean resetCounter() {")[1].split("\n\t}")[0]

#: `doSetDialog`'s body, `:149-231`.
DO_SET_DIALOG_BODY = JAVA.split("void doSetDialog() {")[1].split(
    "\tvoid setOptions(GenericDialog gd)")[0]

ROWS = {r["label"]: r for r in cs.effects()}

#: The five backlog paths #327 owns, off the issue body's own marker. Written out rather
#: than re-derived so that a row silently leaving the menu is a failure here too.
OWNED_PATHS = (
    "<roipopup> > Measure",
    "Analyze > Clear Results",
    "Analyze > Measure",
    "Analyze > Set Measurements...",
    "Analyze > Summarize",
)


def dstr(text):
    """`tools/command_effects.js:678-682` — `dstr`, SHA-256 of the UTF-8 bytes, first
    eight hex characters. Written here rather than imported because the harness is
    JavaScript; if the two ever disagree the committed cells are the arbiter."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:8]


def seed_system_table():
    """`tools/command_effects.js:2234-2239`, the pre-state every cell of the effect
    reference was measured from:

        var rt = new ResultsTable();
        rt.incrementCounter(); rt.addValue("X", 1); rt.addValue("Y", 2);
        rt.incrementCounter(); rt.addValue("X", 3); rt.addValue("Y", 4);
        Analyzer.setResultsTable(rt);
        rt.show("Results");

    The `show` is not decoration: it is what turns row numbers on and arms
    `unsavedMeasurements`, and both are visible in the cells below.
    """
    rt = ResultsTable()
    rt.increment_counter(); rt.add_value("X", 1); rt.add_value("Y", 2)
    rt.increment_counter(); rt.add_value("X", 3); rt.add_value("Y", 4)
    analyzer.set_results_table(rt)
    rt.show("Results")
    return rt


def observe():
    """`command_effects.js:1603-1617`'s three table keys, computed off PyFiji."""
    rt = analyzer.get_results_table()
    body = "".join(rt.get_row_as_string(i) + "|" for i in range(rt.size()))
    return {"rtn": str(rt.size()),
            "rthead": rt.get_column_headings().replace("\t", ","),
            "rt": dstr(body)}


def cell(label, key, specimen="a"):
    """The `key=value` this row's `after_<specimen>` recorded, or None."""
    after = ROWS[label][f"after_{specimen}"]
    for part in after.split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


@pytest.fixture(autouse=True)
def _restore_statics():
    """The accumulator and the two preferences are process-wide, exactly as ij1's are, so
    a test that moves one moves it for the file. Restored rather than reset, because
    `_load_statics` is the only thing that can put the preference-derived pair back where
    a fresh session found them."""
    yield
    analyzer.set_results_table(None)
    analyzer._load_statics()
    # The redirect trio, `:45-47`, which `Set Measurements...` writes.
    analyzer._redirect_target, analyzer._redirect_title = 0, ""
    analyzer._redirect_image = None


# ---------------------------------------------------------------------------
# The two rows that run, against the cells a running Fiji recorded
# ---------------------------------------------------------------------------

def test_the_seeded_table_is_the_reference_pre_state():
    """Before asserting either row, assert the *starting point* — otherwise a matching
    `after` digest could be two errors cancelling. The pre-state's digest is in the cell
    too, as `rt=768f60f7` in the `pre_a` column's own `rt=2` neighbourhood: `obs_a` writes
    it as the left half of `rt=768f60f7>...`."""
    seed_system_table()
    seen = observe()
    assert seen["rtn"] == "2"
    assert seen["rthead"] == " ,X,Y"
    assert seen["rt"] == "768f60f7"
    for label in ("Summarize", "Clear Results", "Measure"):
        assert ROWS[label]["obs_a"].split("rt=")[-1].split(">")[0] == "768f60f7"


def test_show_results_is_what_turns_the_row_number_column_on():
    """The leading `" ,"` of every `rthead` in the reference is not a `ResultsTable`
    default — `new ResultsTable()` has `showRowNumbers` false. `show("Results")` sets it
    (`ResultsTable.java:1074-1075`), and only if nothing has set it already."""
    rt = ResultsTable()
    assert rt.show_row_numbers() is False
    assert rt.get_column_headings() == ""
    rt.show("Results")
    assert rt.show_row_numbers() is True
    assert rt.title == "Results"
    assert rt.is_results_table is True


def test_summarize_reproduces_the_measured_cell():
    """`Analyze > Summarize`, `command-effects.tsv` — `rtn=6`, `rthead=" ,Label,X,Y"`,
    `rt=88a55eb0`, and the same on both specimens, which is what its `invariant` tier
    says."""
    seed_system_table()
    a = analyzer.Analyzer()
    a.setup("sum", None)
    seen = observe()
    for key in ("rtn", "rthead", "rt"):
        assert seen[key] == cell("Summarize", key, "a"), key
        assert seen[key] == cell("Summarize", key, "b"), key
    assert seen["rt"] == "88a55eb0"


def test_clear_results_reproduces_the_measured_cell():
    """`Analyze > Clear Results` — `rtn=0`, `rthead=" ,"`, `rt=e3b0c442`, which is the
    digest of the empty string and so is the one value in the table a reader can check by
    hand."""
    seed_system_table()
    a = analyzer.Analyzer()
    a.setup("clear", None)
    seen = observe()
    for key in ("rtn", "rthead", "rt"):
        assert seen[key] == cell("Clear Results", key, "a"), key
        assert seen[key] == cell("Clear Results", key, "b"), key
    assert seen["rt"] == dstr("")


@pytest.mark.parametrize("which", ["a", "b"])
def test_measure_reproduces_the_measured_cell_on_both_specimens(which, tmp_path):
    """`Analyze > Measure`, `command-effects.tsv:347` — the row
    [#508](https://github.com/aseeber/PyFiji/issues/508) landed, graded whole.

    **Driven from the reference's own precondition and not from a hand-built image**,
    because three of the cell's four facts are facts about the *selection*: `Area` is
    `16x16`, `Mean`/`Min`/`Max` are that rectangle's pixels, and the table they land in is
    the two-row `X`/`Y` one the harness seeds. `cs.precondition` is the same builder every
    other row test uses and `seed_system_table` is the lines of `command_effects.js:2234`
    this file already had.

    The digest is the whole row rendered through `getRowAsString`, so it grades the
    *format* as well as the numbers — `256` prints bare where `180.500` prints at three
    places, in the same row, which is `results-table.tsv`'s `pin` group reaching a menu row
    for the first time.

    `rthead` is where the sparse table is visible from outside: four headings off a
    `lastColumn` of five, because `AREA+MEAN+MIN_MAX` fills slots 0, 1, 4 and 5 and leaves
    `StdDev` and `Mode` named and empty.
    """
    from pyfiji.ij1.window_manager import WindowManager

    cs.precondition(which, tmp_path / which)
    seed_system_table()
    imp = WindowManager.current_image
    a = analyzer.Analyzer(imp)
    assert a.setup("", imp) == plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES
    a.run(imp.processor())
    seen = observe()
    for key in ("rtn", "rthead", "rt"):
        assert seen[key] == cell("Measure", key, which), key
    assert seen["rthead"] == " ,Area,Mean,Min,Max"
    assert seen["rt"] == ("02d4ac43" if which == "a" else "8a3b4e8a")
    # The hole, from the inside. `get_last_column` is 5 and four columns exist.
    rt = analyzer.get_results_table()
    assert rt.get_last_column() == results_table.MAX
    assert rt.get_column_heading(results_table.STD_DEV) == "StdDev"
    assert rt.column_exists(results_table.STD_DEV) is False
    assert rt.column_exists(results_table.MEAN) is True
    # And the row the reference's `rt=` digest is over, spelled out once so a reader can
    # see what the eight hex characters stand for.
    assert rt.get_row_as_string(0).split("\t")[:2] == ["1", "256"]


def test_measure_writes_the_row_to_stdout_when_there_is_no_results_window(capsys,
                                                                         tmp_path):
    """`displayResults` ends in `IJ.write`, and `IJ.write`'s `else` is
    `System.out.println` (`IJ.java:545`).

    **That arm had no caller until [#508](https://github.com/aseeber/PyFiji/issues/508)**
    and `ij.py`'s own docstring said so — `ResultsTable.show`'s `"Results"` arm returns
    above it when the panel is null. `Analyzer.displayResults` is not guarded on the panel,
    so on a headless PyFiji the heading line and the row both go to stdout, which is what a
    headless ij1 does and is the only way `Measure` can be a row that *shows* anything here.

    Asserted through `capsys` rather than through a mock: the claim is about the process's
    standard output and nothing else in this port writes to it.
    """
    cs.precondition("a", tmp_path / "a")
    seed_system_table()
    from pyfiji.ij1.window_manager import WindowManager
    from pyfiji.ij1.ij import IJ

    assert IJ.is_results_window() is False
    imp = WindowManager.current_image
    a = analyzer.Analyzer(imp)
    a.setup("", imp)
    a.run(imp.processor())
    out = capsys.readouterr().out.splitlines()
    assert out == [" \tArea\tMean\tMin\tMax", "1\t256\t180.500\t0\t254"]


def test_clear_keeps_the_row_number_column_that_it_empties():
    """`reset()` clears columns, headings and labels and leaves `showRowNumbers`,
    `precision` and `delimiter` alone (`ResultsTable.java:1019-1032` names no such field).
    That is why the measured `rthead` is `" ,"` and not `""` — the one-character
    difference between *cleared* and *new*."""
    seed_system_table()
    analyzer.Analyzer().setup("clear", None)
    rt = analyzer.get_results_table()
    assert rt.size() == 0
    assert rt.get_headings() == []
    assert rt.show_row_numbers() is True
    assert rt.get_column_headings() == " \t"
    assert ResultsTable().get_column_headings() == ""


def test_summarize_sd_is_the_sample_divisor_and_the_naive_form():
    """Two decisions in one line (`:922`), and neither is guessable from the word *SD*.

        Math.sqrt((sum2[col]-sum[col]*sum[col]/n)/(n-1))

    `n-1`, so two rows divide by one; and the accumulated square rather than the mean, so
    it is the one-pass form. Checked against a hand computation over the seeded table:
    `X` is 1 and 3, so the sample SD is sqrt(2)."""
    assert "(n-1)" in SUMMARIZE_BODY
    assert "sum2[col]-sum[col]*sum[col]/n" in SUMMARIZE_BODY
    seed_system_table()
    analyzer.Analyzer().setup("sum", None)
    rt = analyzer.get_results_table()
    assert rt.get_label(3) == "SD"
    assert rt.get_value("X", 3) == pytest.approx(2 ** 0.5)
    assert rt.get_value("Y", 3) == pytest.approx(2 ** 0.5)
    assert rt.get_value("X", 2) == pytest.approx(2.0)      # Mean
    assert rt.get_value("X", 4) == pytest.approx(1.0)      # Min
    assert rt.get_value("X", 5) == pytest.approx(3.0)      # Max


def test_summarize_is_what_creates_the_label_column():
    """`rthead` goes ` ,X,Y` to ` ,Label,X,Y` across this one row, and nothing in
    `summarize` adds a column: the four `setLabel` calls do it, because `setLabel` on a
    table with no row labels makes them (`ResultsTable.java:294-297`). Which is also why
    `first` (`:898`) is 0 on the way in and would be 1 on a second run."""
    rt = seed_system_table()
    assert rt.get_headings() == ["X", "Y"]
    analyzer.Analyzer().setup("sum", None)
    assert rt.get_headings() == ["Label", "X", "Y"]


def test_summarize_on_a_summarised_table_is_a_no_op():
    """`:889` returns when the last row is labelled `Max`, which is the only marker ij1
    has for the block it appends. So the row is idempotent by accident of the label rather
    than by a flag, and a measurement whose own label were `Max` would suppress it."""
    seed_system_table()
    analyzer.Analyzer().setup("sum", None)
    first = observe()
    analyzer.Analyzer().setup("sum", None)
    assert observe() == first


def test_summarize_under_two_rows_returns_and_over_zero_rows_raises():
    """`:892-893` returns for `n<2`. But the guard *above* it reads
    `rt.getLabel(rt.size()-1)`, and ij1's `getLabel` throws for `row<0`
    (`ResultsTable.java:543-544`) — so `Summarize` on an **empty** table is an exception
    ij1's `Executer` swallows, not a no-op. Transcribed rather than guarded, because a
    guard would be PyFiji answering where ij1 throws."""
    rt = ResultsTable()
    rt.increment_counter(); rt.add_value("X", 1)
    analyzer.set_results_table(rt)
    analyzer.Analyzer().setup("sum", None)
    assert rt.size() == 1                                  # :892-893, returned

    analyzer.set_results_table(None)
    assert "row<0||row>=size()" in RT_JAVA.replace(" ", "")
    with pytest.raises(ValueError):
        analyzer.Analyzer().setup("sum", None)


# ---------------------------------------------------------------------------
# The prompt the reference could not reach
# ---------------------------------------------------------------------------

def test_the_save_prompt_has_six_conjuncts_and_the_harness_falsified_one():
    """`:945`. The cell for `Clear Results` is `OK` with `ms=1`, which it could only be if
    the `YesNoCancelDialog` never showed — `docs/agents/measuring.md:281` says that dialog
    has no macro escape, so a harness that reached it would have hung rather than recorded.

    What falsified it is the driver: `command_effects.js` runs each command on a thread
    named `Run$_cef`, so `IJ.macroRunning()` is true, which fires **two** of the six
    conjuncts — `setup`'s own write at `:102-103` and `resetCounter`'s `macro` term."""
    conjuncts = RESET_COUNTER_BODY.split("if (")[1].split(") {")[0]
    assert conjuncts.count("&&") == 5
    for term in ("counter>0", "lineCount>0", "unsavedMeasurements", "!macro",
                 "ij!=null", "!ij.quitting()"):
        assert term in conjuncts
    assert "if (IJ.macroRunning())" in SETUP_BODY
    assert "unsavedMeasurements = false" in SETUP_BODY
    assert 'new Thread(body, "Run$_cef")' in (
        pathlib.Path(__file__).resolve().parent.parent
        / "tools" / "command_effects.js").read_text(encoding="utf-8")
    assert ROWS["Clear Results"]["outcome_a"] == "OK"


def test_showing_a_non_empty_table_is_what_arms_the_prompt(app):
    """`ResultsTable.show("Results")` calls `Analyzer.setUnsavedMeasurements(true)` for any
    non-empty table (`ResultsTable.java:1095-1096`), so the prompt is armed by *displaying*
    measurements and not only by taking them. The harness's own setup does it, which is why
    the `!macro` term was the one that had to be false.

    **It needs a window as of [#493](https://github.com/aseeber/PyFiji/issues/493)**, and that
    is the point rather than a cost. `:1095-1096` sits *after* `:1084`'s
    `if (tp==null) return`, so the arming is downstream of `IJ.getTextPanel()` answering — and
    with no `text_window.show_listener` installed, PyFiji is in exactly the state ij1 is in
    with no `ImageJ` instance and takes exactly that early return. Every other test in this
    file still runs doorless, because `title`, `showRowNumbers` and `isResultsTable` are
    written at `:1070-1076`, above the return.

    So this is the one statement of `show`'s model half that *is* window-gated, and it was
    invisible while nothing could open a window: the port made it unconditionally and agreed
    with a running ij1 by not reproducing the arm that disagrees.
    """
    assert "Analyzer.setUnsavedMeasurements(true)" in RT_JAVA
    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    built = []

    def listener(title, headings, lines, width, height):
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = listener
    try:
        analyzer.set_unsaved_measurements(False)
        seed_system_table()
        assert analyzer._unsaved_measurements is True
    finally:
        for win in built:
            win.close()


def test_the_arming_is_the_one_model_write_of_show_that_a_window_gates():
    """The other half of the test above, and it is the half a reader would doubt.

    With no door, `show("Results")` still makes `:1070`'s title, `:1074-1075`'s row numbers and
    `:1076`'s `isResultsTable` — they are above `:1084`'s return — and does **not** arm the
    prompt. Asserted rather than described, because the boundary between the two groups is a
    single Java line and nothing else in this repository states where it falls.
    """
    analyzer.set_unsaved_measurements(False)
    rt = seed_system_table()
    assert rt.get_title() == "Results"
    assert rt.is_results_table is True
    assert rt.get_column_headings().startswith(" \t")
    assert analyzer._unsaved_measurements is False


def test_clear_results_takes_the_no_prompt_arm_for_a_reason_of_pyfijis_own():
    """PyFiji reaches the recorded outcome by a third route, and the row is built rather
    than refused because of it: `lineCount` reads a `TextPanel` that does not exist, so the
    second conjunct is false however the first and third read. Driven with the flag *set*
    and no macro running, which is the state a click would arrive in."""
    seed_system_table()
    analyzer.set_unsaved_measurements(True)
    assert analyzer.reset_counter() is True
    assert analyzer.get_counter() == 0
    assert analyzer._unsaved_measurements is False


# ---------------------------------------------------------------------------
# The three rows that refuse
# ---------------------------------------------------------------------------

def test_the_gap_table_is_empty_and_measure_is_the_command_tables_own():
    """Both directions: the label is one the menu really draws, and the registry answers
    it with ~~`NeedsMechanism` rather than with~~ **the class**.

    ~~`"Set Measurements..."`~~ left this parametrise with
    [#502](https://github.com/aseeber/PyFiji/issues/502), which is not a promotion: it is a
    `MENU_ROWS` label outside `BUILT_LABELS` now, so the registry answers it with this
    class and a click still raises. `test_set_measurements_is_an_unbuilt_arm_of_this_class`
    is the assertion that took this one's place for it, and it is a stronger one, because
    `NeedsMechanism` would have claimed something about a mechanism and `an unbuilt arm`
    claims something about `doSetDialog`.

    **`Measure` left it with [#508](https://github.com/aseeber/PyFiji/issues/508), the
    other way**, and the parametrise goes with it: the table is empty, so there is no
    second label to generalise over and the test is a statement about the module rather
    than a loop over a list of one.
    """
    cs.pyfiji_rows()
    assert analyzer.MENU_GAPS == {}
    assert "Measure" not in executer.MECHANISM_GAPS
    assert "Measure" in menus.get_commands()
    assert executer.COMMANDS["Measure"][0] is analyzer.Analyzer
    assert executer.is_built(analyzer.Analyzer, "Measure")


@pytest.mark.parametrize("which", ["a", "b"])
def test_measure_runs_through_the_registry_and_not_only_by_hand(which, tmp_path):
    """**The row raised on every click from #508 to
    [#518](https://github.com/aseeber/PyFiji/issues/518)**, and nothing in this file could
    see it.

    `PlugInFilterRunner._call` invokes `run(plane, roi=…, mask=…, snapshot=…)`
    (`plugin_filter_runner.py:733-734`); `Analyzer.run` took one positional; the `TypeError`
    landed in `Executer.run`'s `catch (Throwable)` and became a log entry. So `--pane tier`
    partitioned the row as `runs`, the cell test above reproduced
    `command-effects.tsv:347` exactly, and a click did nothing at all — because the cell
    test calls `a.run(imp.processor())`, which is the one door that worked.

    **The registry is the assertion here and the processor is not**, which is why this test
    exists beside that one rather than inside it: the two differ in nothing but the door,
    and the door is what was broken. `IJ.logs` is read as well, because the failure mode
    this guards against is a *swallowed* exception rather than a raised one — a build that
    regressed the signature would leave this assertion's table empty **and** leave an
    `Exception` report in the log, and only the second says why.

    Found from `ij.plugin.OverlayCommands`: `measure:86` is `IJ.run(imp, "Measure", "")`,
    the first caller in this tree to reach this row through the command table.
    """
    from pyfiji.ij1.ij import IJ as _IJ

    cs.precondition(which, tmp_path / which)
    before = len(_IJ.logs)
    executer.run("Measure")
    assert [entry for entry in _IJ.logs[before:]
            if entry.startswith("Exception")] == [], "Executer.run swallowed something"
    rt = analyzer.get_results_table()
    assert rt.size() == 1, "one row, through the runner"
    assert rt.get_column_headings() == " \tArea\tMean\tMin\tMax"


def test_set_measurements_is_a_built_arm_of_this_class():
    """~~What `Set Measurements...` is since
    [#502](https://github.com/aseeber/PyFiji/issues/502)~~ -- an unbuilt arm until
    `doSetDialog` and `setOptions` were transcribed. #502's reading survives the build: the
    arm `command-effects.tsv:353` records returns from `GenericDialog.showDialog` before any
    layout, so what stood in front of the row was the transcription and nothing below it.
    """
    cs.pyfiji_rows()
    assert "Set Measurements..." in analyzer.MENU_ROWS
    assert "Set Measurements..." in analyzer.BUILT_LABELS
    assert "Set Measurements..." not in executer.MECHANISM_GAPS
    assert executer.COMMANDS["Set Measurements..."][0] is analyzer.Analyzer
    assert executer.is_built(analyzer.Analyzer, "Set Measurements...")
    assert "set" not in analyzer.NOT_TRANSCRIBED
    executer.run_with_options("Set Measurements...", "area mean min centroid "
                              "redirect=None decimal=3")
    assert analyzer.get_measurements() == (measurements.AREA | measurements.MEAN
                                           | measurements.MIN_MAX | measurements.CENTROID)


# ---------------------------------------------------------------------------
# Set Measurements... -- `doSetDialog` and `setOptions`, `Analyzer.java:149-259`
# ---------------------------------------------------------------------------

#: `list[]`, `:29-32`, the bit names in the order `setOptions` reads them, sliced off the
#: source so a reordering upstream fails here.
JAVA_LIST = [name.strip() for name in JAVA.split("private static final int[] list = {")[1]
             .split("};")[0].replace("\n", "").split(",")]

#: The twenty-four checkbox labels in dialog order, off `labels[i]="..."` in
#: `doSetDialog`'s body (`:175-192` and `:197-202`).
JAVA_LABELS = re.findall(r'labels\[\d+\]="([^"]+)"', DO_SET_DIALOG_BODY)

#: The tail every driven call carries, so the choice and the number are answered and no
#: field falls back to an unanswered default.
TAIL = "redirect=None decimal=3"


def set_measurements(options):
    """The row through the registry, as a macro reaches it: `IJ.run(label, options)`."""
    executer.run_with_options("Set Measurements...", options)


def test_the_bit_list_is_ij1s_list_in_ij1s_order():
    """`LIST` against `:29-32`, name for name -- the order is the contract between the
    twenty-four checkboxes and the twenty-four bits, and ij1's own comment says so."""
    assert len(JAVA_LIST) == len(analyzer.LIST) == 24
    assert len(JAVA_LABELS) == 24
    for name, bit in zip(JAVA_LIST, analyzer.LIST):
        assert getattr(measurements, name) == bit, name


@pytest.mark.parametrize("i", range(24))
def test_each_checkbox_key_sets_exactly_its_own_bit(i):
    """The macro key is the first word of ij1's label (`Macro.trimKey`), so
    `min` is *Min & max gray value* and `feret's` is *Feret's diameter*. Each key alone
    leaves exactly `list[i]` set and every other bit clear (`:237-245`)."""
    key = JAVA_LABELS[i].split(" ")[0].split(":")[0].lower()
    set_measurements(f"{key} {TAIL}")
    assert analyzer.get_measurements() == getattr(measurements, JAVA_LIST[i]), key


def test_no_key_clears_every_bit():
    """A box a macro does not name is read false, so the bare arm writes 0 -- the
    `m=19>0` the options census recorded on the pristine walk."""
    assert analyzer.get_measurements() == 19
    set_measurements(TAIL)
    assert analyzer.get_measurements() == 0


def test_circularity_and_slice_are_rewritten_to_shape_and_stack():
    """`:167-170`, the two retired spellings."""
    set_measurements(f"circularity {TAIL}")
    assert analyzer.get_measurements() == measurements.SHAPE_DESCRIPTORS
    set_measurements(f"slice {TAIL}")
    assert analyzer.get_measurements() == measurements.STACK_POSITION


def test_both_rewrites_start_from_the_original_string_so_the_first_is_lost():
    """`:169-170` rewrites `macroOptions`, the string read at `:166`, and not what `:168`
    stored -- so with both spellings present, `circularity` reaches the dialog unrewritten
    and names no box."""
    assert 'Macro.setOptions(macroOptions.replaceAll("slice ", "stack "))' in (
        DO_SET_DIALOG_BODY)
    set_measurements(f"circularity slice {TAIL}")
    assert analyzer.get_measurements() == measurements.STACK_POSITION


@pytest.mark.parametrize("given, want", [("5", 5), ("0", 0), ("12", 9), ("-2", 0),
                                         ("4.9", 4)])
def test_decimal_places_are_cast_and_clamped(given, want):
    """`:221-223`: `(int)` of the number, then clamped to 0..9; and the system table takes
    the new precision (`:225-227`)."""
    set_measurements(f"area redirect=None decimal={given}")
    assert analyzer.get_precision() == want
    assert analyzer.get_results_table().precision == want


def test_scientific_notation_sends_the_table_negative():
    """`:224-227`: a flipped `SCIENTIFIC_NOTATION` bit re-sets the table's precision even
    when the decimal count is unchanged, and the sign carries the notation."""
    set_measurements("area scientific redirect=None decimal=3")
    assert analyzer.get_precision() == 3
    assert analyzer.get_results_table().precision == -3


def test_redirect_none_is_target_zero_and_title_none():
    """`:216-217`: index 0 is `NONE`, so the target is 0 and the title is the string
    `"None"` -- the census's `rt=` moving from empty to `None` on the bare arm."""
    set_measurements(f"area {TAIL}")
    assert analyzer._redirect_target == 0
    assert analyzer._redirect_title == "None"
    assert analyzer.is_redirect_image() is False


def _census_cell(name):
    """`options-census.armed.a.tsv`'s `Set Measurements...` row: the options it drove and
    the `meas` term before and after."""
    path = (pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder" / name)
    for line in path.read_text(encoding="utf-8").splitlines():
        cols = line.split("\t")
        if len(cols) > 6 and cols[3] == "Set Measurements...":
            meas = next(c for c in cols if c.startswith("m="))
            after = dict(kv.split("=", 1) for kv in meas.split(">")[1].split("/"))
            return cols[6].removeprefix("options: "), after
    raise AssertionError(name)


@pytest.mark.parametrize("which", ["a", "b"])
def test_the_armed_census_cell_is_reproduced(which, tmp_path):
    """The armed options census drove `area mean min perimeter redirect=second decimal=5`
    and recorded `m=147/p=5/ri=1/rt=second`: four bits, precision five, and a redirect onto
    the specimen's second image. The target id is the image's own, so it is compared with
    that image rather than with the reference's number."""
    from pyfiji.ij1.window_manager import WindowManager

    options, after = _census_cell(f"options-census.armed.{which}.tsv")
    cs.precondition(which, tmp_path / which)
    set_measurements(options)
    assert analyzer.get_measurements() == int(after["m"]) == 147
    assert analyzer.get_precision() == int(after["p"]) == 5
    assert int(analyzer.is_redirect_image()) == int(after["ri"]) == 1
    assert analyzer._redirect_title == after["rt"] == "second"
    second = WindowManager.get_image(analyzer._redirect_target)
    assert second is not None and second.title == "second"


def test_unticking_display_label_drops_a_label_column_called_label():
    """`:253-254` and `ResultsTable.java:302-305`: the system table forgets its row labels
    when *Display label* is off, and only when the column is called `Label`."""
    rt = seed_system_table()
    rt.set_label("one", 0)
    assert rt.get_headings()[0] == "Label"
    set_measurements(f"area display {TAIL}")
    assert rt.get_headings()[0] == "Label"
    set_measurements(f"area {TAIL}")
    assert rt.get_headings() == ["X", "Y"]


def test_a_label_column_with_another_name_survives():
    rt = seed_system_table()
    rt.add_label("Name", "one")
    set_measurements(f"area {TAIL}")
    assert rt.get_headings()[0] == "Name"


def test_measure_after_set_measurements_takes_exactly_those_columns(tmp_path):
    """Acceptance 2: the dialog's bits are what `Measure` reads. Started from a word that
    differs from `area mean min`, so the columns can only come from the dialog."""
    cs.precondition("a", tmp_path / "a")
    analyzer.set_measurements(measurements.AREA | measurements.STD_DEV)
    set_measurements(f"area mean min {TAIL}")
    executer.run("Measure")
    rt = analyzer.get_results_table()
    assert rt.size() == 1
    assert rt.get_column_headings() == " \tArea\tMean\tMin\tMax"


@pytest.mark.parametrize("which", ["a", "b"])
def test_set_measurements_reproduces_the_measured_cell(which, tmp_path):
    """`command-effects.tsv:353`, both specimens: `OK` and `after = -`, so nothing the
    harness watched moved. Driven from the reference's precondition, seeded table and
    recorded option string (`empty-cells.tsv` quotes it), and graded on the three table
    keys this file can compute -- they are what the row could have moved."""
    row = ROWS["Set Measurements..."]
    assert row["tier"] == "invariant"
    assert row["outcome_a"] == row["outcome_b"] == "OK"
    assert row["after_a"] == row["after_b"] == "-"
    assert "rt=2" in row[f"pre_{which}"]
    cs.precondition(which, tmp_path / which)
    seed_system_table()
    before = observe()
    set_measurements(f"area mean min {TAIL}")
    assert observe() == before
    assert before["rtn"] == "2" and before["rthead"] == " ,X,Y"


def test_measure_is_one_label_at_two_paths_and_both_of_them_run():
    """`Analyze > Measure` and the ROI popup's were two backlog rows and one `MENU_GAPS`
    entry, because `image_canvas.ROI_POPUP_ROWS` gives the popup item no command of its own
    and the dispatch falls back to the label.

    **[#508](https://github.com/aseeber/PyFiji/issues/508) took both out on one
    declaration**, which is the same arithmetic read forwards: one label leaving
    `MENU_GAPS` is two rows leaving the backlog. That is why the queue fell by one and
    `BACKLOG_ROWS` by two, and `tests/test_roi_defaults.py` is where the pair is pinned.
    """
    rows, commands = cs.pyfiji_rows()
    paths = sorted(r["path"] for r in rows if r["label"] == "Measure")
    assert paths == ["<roipopup> > Measure", "Analyze > Measure"]
    assert "Measure" not in analyzer.MENU_GAPS
    assert analyzer.MENU_GAPS == {}
    for row in rows:
        if row["label"] == "Measure":
            assert cs.classify_row(row, commands) == "runs", row["path"]


@pytest.mark.parametrize("key", sorted(analyzer.MENU_GAPS.values()))
def test_every_gap_sentence_names_exactly_one_declared_mechanism(key):
    """The mechanism queue's own rule, asserted per sentence rather than only in aggregate
    -- `command_survey.MECHANISM_NAMES`' patterns have to stay disjoint, and #327 is the
    ticket that found them not to be.

    **Parametrised over `MENU_GAPS` and no longer over `NOT_TRANSCRIBED`**, since
    [#502](https://github.com/aseeber/PyFiji/issues/502): `NOT_TRANSCRIBED["set"]` is still
    a refusal this class raises but it is no longer a *gap sentence*, and the disjointness
    rule applies only to what `live_refusals` reads. Asking it of a sentence the vocabulary
    never sees would make a module-internal raise answerable to a table it is not in.
    """
    matched = [name for name, pattern in cs.MECHANISM_NAMES if re.search(pattern, key)]
    assert len(matched) == 1, matched
    assert not key.endswith(".")


def test_the_name_the_measure_sentence_used_to_carry_is_no_longer_declared():
    """~~The finding, asserted as a property of the sentence: it names
    `ResultsTable.setDefaultHeadings` and **not** `ij.process.ImageStatistics`, because the
    row stops two methods above the engine.~~ — `docs/wayfinder/analyzer-arms.md` §2.

    **There is no `measure` sentence as of
    [#508](https://github.com/aseeber/PyFiji/issues/508)**, which built the floor #327
    named. What is asserted instead is the thing that would otherwise rot quietly: the name
    is gone from `MECHANISM_NAMES` too, so no other module can file a row behind a
    mechanism this tree now has. `command_survey`'s dead-vocabulary ratchet catches a name
    with no refusal; nothing catches a *refusal* pointing at a built method except the
    module that removed it, and this is that assertion.

    #327's reading survives the build and is worth keeping in one line: the row stopped two
    methods **above** `ij.process.ImageStatistics`, so paying the nearer absence is what
    made the engine reachable — and the engine then turned out to serve the whole default
    measurement word without a line of new statistics.
    """
    assert "measure" not in analyzer.NOT_TRANSCRIBED
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "ResultsTable.setDefaultHeadings" not in declared
    assert "ImageStatistics" in analyzer.__doc__
    # And the engine the row reaches is the one that was priced as the second gate: the
    # default word asks it for nothing it does not compute unconditionally.
    from pyfiji.ij1 import image_statistics
    assert analyzer.get_measurements() & ~image_statistics.IMPLEMENTED
    assert not analyzer.get_measurements() & analyzer.UNSERVED


def test_measure_reaches_set_default_headings_before_it_reaches_a_statistic():
    """Against ij1's source, in statement order: `measure` reads `LAST_HEADING`, `reset`
    writes the default headings, and only then does anything ask the image for a number."""
    body = JAVA.split("public void measure() {")[1].split("\n\t}")[0]
    reset_body = JAVA.split("\tboolean reset() {")[1].split("\n\t}")[0]
    assert body.index("getColumnHeading(ResultsTable.LAST_HEADING)") < body.index(
        "imp.getStatistics(measurements)")
    assert "reset()" in body
    assert "rt.setDefaultHeadings()" in reset_body
    assert "LAST_HEADING=37" in RT_JAVA.replace(" ", "")


def test_set_measurements_stops_at_the_layout_and_every_widget_it_asks_for_is_built():
    """**This test asserted the opposite until
    [#378](https://github.com/aseeber/PyFiji/issues/378)**, and the line that changed is the
    last one: it required `add_checkbox_group` to be *absent*, because that widget was the
    one thing `doSetDialog` asked for and PyFiji did not have.

    `ij.plugin.ScaleBar`'s own dialog is a 3x2 checkbox grid, so building that row built this
    widget — and the refusal underneath this row stopped being true the moment it did. What
    stops it now was measured rather than assumed: the 10x2 grid at `Analyzer.java:194` is a
    `Panel` spanning both columns and needs 272px where they give 190 on ij1's own advances,
    so the row waits on `GridBagLayout`'s column-growth pass along with six others.

    So every call in the method is now one PyFiji has, which is what the loop below says, and
    the floor moved one level down rather than away."""
    before = DO_SET_DIALOG_BODY.split("addCheckboxGroup")[0]
    assert "WindowManager.getIDList()" in before
    assert "WindowManager.getImage(" in before
    assert "new GenericDialog(" in before
    assert DO_SET_DIALOG_BODY.count("addCheckboxGroup") == 2
    from pyfiji.ij1.window_manager import WindowManagerState
    wm = WindowManagerState()
    assert wm.get_id_list() is None
    assert wm.get_image(0) is None
    assert wm.get_nth_image_id(1) == 0
    from pyfiji.ij1 import generic_dialog
    for method in ("set_insets", "add_choice", "add_numeric_field", "add_help",
                   "get_next_boolean", "get_next_choice_index", "get_next_number",
                   "add_checkbox_group"):
        assert hasattr(generic_dialog.GenericDialog, method), method
    # ~~`assert "column-growth pass" in analyzer.NOT_TRANSCRIBED["set"]`~~ --
    # [#502](https://github.com/aseeber/PyFiji/issues/502) measured that the layout is never
    # asked on the arm this row is graded by, so the sentence names `doSetDialog` itself.
    # The loop above is what makes that reading true and is unchanged: every call in the
    # method is one PyFiji has, so what is missing is the *transcription* and not a widget
    # and not a pass.
    # ~~`assert "doSetDialog" in analyzer.NOT_TRANSCRIBED["set"]`~~ -- the transcription
    # landed, and the sentence went with it.
    assert "set" not in analyzer.NOT_TRANSCRIBED
    # `addCheckboxGroup` is *named* in the sentence and that is no longer a claim about a
    # mechanism: it is one of the eighteen-odd statements the sentence enumerates as
    # untranscribed. The assertion that matters is that neither word is a declared
    # mechanism any more -- #378 retired the first, #502 the second -- so a reader cannot
    # follow either into the queue.
    declared = {name for name, _pattern in cs.MECHANISM_NAMES}
    assert "GenericDialog.addCheckboxGroup" not in declared
    assert "GridBagLayout's column-growth pass" not in declared


@pytest.mark.parametrize("key", sorted(analyzer.NOT_TRANSCRIBED))
def test_the_class_door_and_the_row_door_say_the_same_words(key):
    """`gel_analyzer.NOT_TRANSCRIBED`'s contract: a macro reaching the class and a click
    reaching the row get one sentence, not two."""
    with pytest.raises(NotTranscribed) as raised:
        analyzer._refuse(key)
    assert str(raised.value) == f"PyFiji has no {analyzer.NOT_TRANSCRIBED[key]} yet"


def test_the_public_static_that_used_to_only_decline():
    """`Analyzer.setDefaultHeadings()` (`:1032-1034`) is one line and it is the sparse
    heading write. ~~It is public API, so it declines by name rather than being absent.~~
    **It writes now** ([#508](https://github.com/aseeber/PyFiji/issues/508)), onto the
    process-wide table and nowhere else.

    `port_barrier.py:254` named this function as *"a public static whose entire body is
    `_refuse("measure")` — a function that exists only to decline — and it is invisible to
    both pins because it declines by *calling* the helper"*. It is still invisible to both
    pins, now for the opposite reason, which is why this test asserts the **effect** rather
    than the absence of a raise: nothing in `port_barrier`'s three numbers moved when this
    body changed, in either direction.

    The thirty-eight slots and no columns is the whole of the behaviour, and it is what
    makes `getColumnHeading(LAST_HEADING)` non-null on a table `getLastColumn()` still
    answers -1 for.
    """
    rt = analyzer.get_results_table()
    assert rt.get_column_heading(results_table.LAST_HEADING) is None
    analyzer.set_default_headings()
    assert rt.get_column_heading(results_table.LAST_HEADING) == "MaxThr"
    assert rt.get_column_heading(results_table.AREA) == "Area"
    assert rt.get_last_column() == -1
    assert rt.get_headings() == []
    assert rt.show_row_numbers() is True


# ---------------------------------------------------------------------------
# The statics, the preferences, and the two claims this ticket retired
# ---------------------------------------------------------------------------

def test_the_measurement_default_is_three_bits_and_four_columns():
    """`Analyzer.java:40` is `Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)`, which is 19 —
    and the reference's `Measure` cell reads `rthead= ,Area,Mean,Min,Max`, four headings
    from three bits, because `MIN_MAX` is one bit and two columns."""
    assert prefs.MEASUREMENTS.default == 19
    assert (measurements.AREA + measurements.MEAN + measurements.MIN_MAX) == 19
    assert "Prefs.getInt(MEASUREMENTS,AREA+MEAN+MIN_MAX)" in JAVA.replace(" ", "")
    assert analyzer.get_measurements() == 19
    assert cell("Measure", "rthead", "a") == " ,Area,Mean,Min,Max"


def test_the_two_aliased_measurement_pairs():
    """`Measurements.java:6-9`. Each pair is one bit ij1 renamed and kept the old name for,
    so a dialog checkbox labelled *Shape descriptors* clears a bit a plugin set as
    `CIRCULARITY`."""
    assert measurements.CIRCULARITY == measurements.SHAPE_DESCRIPTORS == 8192
    assert measurements.SLICE == measurements.STACK_POSITION == 0x100000
    assert measurements.ALL_STATS == 1043199
    for absent in ("LIMIT", "LABELS", "INVERT_Y", "STACK_POSITION",
                   "SCIENTIFIC_NOTATION", "ADD_TO_OVERLAY", "NaN_EMPTY_CELLS"):
        assert not (measurements.ALL_STATS & getattr(measurements, absent)), absent


def test_precision_is_a_field_now_and_not_only_a_preference():
    """The claim `prefs.PRECISION` retired. `ResultsTable.init` raises a new table's
    precision to `Analyzer.getPrecision()` (`ResultsTable.java:88-94`), and that is a field
    `setPrecision` moves at run time — so a preference could decide only the first table of
    a session where the field decides every one after it."""
    assert ResultsTable().precision == 3
    analyzer.set_precision(7)
    assert ResultsTable().precision == 7
    analyzer.set_precision(-4)
    assert analyzer.get_precision() == 0                   # :1010, clamped at both ends
    analyzer.set_precision(40)
    assert analyzer.get_precision() == 9                   # :1011


def test_the_system_table_refuses_to_stop_numbering_its_rows():
    """The claim `results_table.py` retired. `showRowNumbers(false)` beeps and returns for
    the process-wide table (`ResultsTable.java:888-892`) — and only for `false`, which is
    how `Analyzer`'s static block turns numbering on at `:55`."""
    system = seed_system_table()
    assert system is analyzer.get_results_table()
    assert system.show_row_numbers() is True
    system.show_row_numbers(False)
    assert system.show_row_numbers() is True               # refused
    private = ResultsTable()
    private.show_row_numbers(True)
    private.show_row_numbers(False)
    assert private.show_row_numbers() is False             # allowed


def test_get_column_heading_answers_none_above_the_last_column():
    """The dense model's one visible edge, and `Analyzer.measure` is what made it visible.
    ij1 indexes a 150-slot array and answers null; PyFiji's list is parallel to the columns,
    so index 37 of a two-column table used to raise."""
    rt = ResultsTable()
    rt.increment_counter(); rt.add_value("X", 1)
    assert rt.get_column_heading(0) == "X"
    assert rt.get_column_heading(37) is None
    with pytest.raises(ValueError):
        rt.get_column_heading(150)


def test_set_results_table_never_leaves_the_accumulator_none():
    """`:1051-1052` — `null` means *a fresh empty one*, not *none*, so
    `get_results_table()` is never None and a plugin holding the old object keeps holding a
    live table."""
    before = analyzer.get_results_table()
    analyzer.set_results_table(None)
    after = analyzer.get_results_table()
    assert after is not None and after is not before
    assert after.size() == 0


def test_the_four_arms_return_what_ij1_returns():
    """Three of the four are `DONE`, so only `Measure` ever reaches `run(ip)` — and its
    `NO_CHANGES` is why a measurement leaves no undo behind."""
    from pyfiji.ij1 import plugin_filter
    seed_system_table()
    a = analyzer.Analyzer()
    assert a.setup("sum", None) == plugin_filter.DONE
    assert a.setup("clear", None) == plugin_filter.DONE
    assert a.setup("", None) == plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES
    from pyfiji.ij1 import macro
    macro.set_options("area redirect=None decimal=3")
    try:
        assert a.setup("set", None) == plugin_filter.DONE
    finally:
        macro.set_options(None)
    assert "DOES_ALL+NO_CHANGES" in SETUP_BODY.replace(" ", "")


def test_the_five_owned_rows_are_all_still_shown_and_none_is_unbuilt():
    """#327's destination criterion, as a test rather than only as a tool run: every path
    the issue owns is still a row, and none of them is in a bucket somebody still has to
    build."""
    ours, commands = cs.pyfiji_rows()
    # Membership and then a subscript, never `.get` with a default: `tools/join_keys.py`
    # sweeps the tree for lossy joins and its ruling is that a *test* must not join the
    # population it is asserting over. A `rows.get(path, {})` here reads as a default-kind
    # lookup to that scan and puts this file in its census.
    backlog = {r["path"]: r["bucket"] for r in cs.backlog_rows(ours, commands)}
    shown = {r["path"] for r in ours}
    for path in OWNED_PATHS:
        assert path in shown, path
        if path in backlog:
            # ``command_survey.BACKLOG`` buckets, so the criterion -- *none of them is in a
            # bucket somebody still has to build* -- is unchanged and the shape under it
            # is not.
            assert backlog[path] in ("NeedsMechanism", "an unbuilt arm"), path


# ---------------------------------------------------------------------------
# Line selection Measure (`Analyzer.measureLength` / `Roi.getLength` / `getAngle`)
# ---------------------------------------------------------------------------

def test_line_selection_measure_matches_ij1_oracle_bit_for_bit():
    """`Analyzer.measureLength` (`Analyzer.java:443-530`) on a 1px straight LINE."""
    import numpy as np
    from pyfiji.ij1 import calibration, image_plus, results_table, roi as roi_module

    ys, xs = np.mgrid[0:256, 0:256]
    arr8 = ((xs + ys) & 0xFF).astype(np.uint8)
    imp = image_plus.ImagePlus("ramp8", arr8, image_plus.GRAY8)
    imp.roi = roi_module.Roi(
        10, 10, 190, 140, type=roi_module.LINE, bounds=(10.0, 10.0, 200.0, 150.0)
    )
    rt = results_table.ResultsTable()
    saved_rt = analyzer.get_results_table()
    saved_meas = analyzer.get_measurements()
    try:
        analyzer.set_results_table(rt)
        analyzer.set_measurements(19)
        analyzer.Analyzer(imp).measure()
        assert rt.size() == 1
        assert rt.get_headings() == ["Area", "Mean", "Min", "Max", "Angle", "Length"]
        assert rt.get_value("Area", 0) == 237.0
        assert rt.get_value("Mean", 0) == 111.36699516624842
        assert rt.get_value("Min", 0) == 0.31355932354927063
        assert rt.get_value("Max", 0) == 253.51695251464844
        assert rt.get_value("Angle", 0) == -36.384351815835885
        assert rt.get_value("Length", 0) == 236.00847442411893

        # Anisotropic pixel calibration affects Area (px * pw * ph), Angle, Length
        cal = calibration.Calibration()
        cal.pixel_width = 2.0
        cal.pixel_height = 3.0
        imp.set_calibration(cal)
        imp.roi = roi_module.Roi(
            10, 20, 40, 30, type=roi_module.LINE, bounds=(10.0, 20.0, 50.0, 50.0)
        )
        rt_cal = results_table.ResultsTable()
        analyzer.set_results_table(rt_cal)
        analyzer.Analyzer(imp).measure()
        assert rt_cal.get_value("Area", 0) == 306.0
        assert rt_cal.get_value("Mean", 0) == 64.99999996260101
        assert rt_cal.get_value("Angle", 0) == -48.366460663429805
        assert rt_cal.get_value("Length", 0) == 120.41594578792295
    finally:
        analyzer.set_results_table(saved_rt)
        analyzer.set_measurements(saved_meas)


def test_line_selection_zero_measurements_fast_path_and_float32():
    """`measureLength` writes Length/Angle directly when no intensity bit is selected."""
    import numpy as np
    from pyfiji.ij1 import image_plus, results_table, roi as roi_module

    ys, xs = np.mgrid[0:64, 0:64]
    arr32 = (xs * 0.5 + ys * 0.25).astype(np.float32)
    imp32 = image_plus.ImagePlus("f32", arr32, image_plus.GRAY32)
    imp32.roi = roi_module.Roi(
        2, 5, 18, 10, type=roi_module.LINE, bounds=(2.0, 5.0, 20.0, 15.0)
    )
    rt0 = results_table.ResultsTable()
    rt32 = results_table.ResultsTable()
    saved_rt = analyzer.get_results_table()
    saved_meas = analyzer.get_measurements()
    try:
        analyzer.set_results_table(rt0)
        analyzer.set_measurements(0)
        analyzer.Analyzer(imp32).measure()
        assert rt0.get_headings() == ["Angle", "Length"]
        assert rt0.get_value("Angle", 0) == -29.054604099077146
        assert rt0.get_value("Length", 0) == 20.591260281974

        analyzer.set_results_table(rt32)
        analyzer.set_measurements(19)
        analyzer.Analyzer(imp32).measure()
        assert rt32.get_value("Area", 0) == 22.0
        assert rt32.get_value("Mean", 0) == 7.9999999891627915
        assert rt32.get_value("Min", 0) == 2.25
        assert rt32.get_value("Max", 0) == 13.75
    finally:
        analyzer.set_results_table(saved_rt)
        analyzer.set_measurements(saved_meas)


def test_line_selection_refuses_irregular_and_wide_lines():
    """`POLYLINE`, `FREELINE`, and stroke width > 1 still refuse via `NOT_TRANSCRIBED`."""
    import numpy as np
    from pyfiji.ij1 import image_plus, results_table, roi as roi_module

    imp = image_plus.ImagePlus("b", np.zeros((16, 16), dtype=np.uint8), image_plus.GRAY8)
    saved_rt = analyzer.get_results_table()
    try:
        analyzer.set_results_table(results_table.ResultsTable())
        for kind in (roi_module.POLYLINE, roi_module.FREELINE):
            imp.roi = roi_module.Roi(1, 1, 8, 8, type=kind)
            with pytest.raises(NotTranscribed):
                analyzer.Analyzer(imp).measure()
        imp.roi = roi_module.Roi(
            1, 1, 8, 8, type=roi_module.LINE, stroke_width=3.0, bounds=(1.0, 1.0, 9.0, 9.0)
        )
        with pytest.raises(NotTranscribed):
            analyzer.Analyzer(imp).measure()
    finally:
        analyzer.set_results_table(saved_rt)


def test_unserved_drops_nine_measured_bits_and_keeps_feret_and_limit():
    """Only `FERET` and `LIMIT` remain in `UNSERVED` and refuse in `save_results`."""
    import numpy as np
    from pyfiji.ij1 import image_plus, image_statistics, results_table

    assert analyzer.UNSERVED == (measurements.FERET | measurements.LIMIT)
    imp = image_plus.ImagePlus("b", np.zeros((8, 8), dtype=np.uint8), image_plus.GRAY8)
    saved_rt = analyzer.get_results_table()
    saved_meas = analyzer.get_measurements()
    try:
        analyzer.set_results_table(results_table.ResultsTable())
        analyzer.set_measurements(measurements.FERET)
        with pytest.raises(NotTranscribed) as raised:
            analyzer.Analyzer(imp).measure()
        assert str(raised.value) == f"PyFiji has no {analyzer.NOT_TRANSCRIBED['options']} yet"

        analyzer.set_results_table(results_table.ResultsTable())
        analyzer.set_measurements(measurements.LIMIT)
        with pytest.raises(NotTranscribed) as raised_stat:
            analyzer.Analyzer(imp).measure()
        assert str(raised_stat.value) == f"PyFiji has no {image_statistics.NOT_TRANSCRIBED['limit']} yet"

        a = analyzer.Analyzer(imp, measurements.LIMIT, results_table.ResultsTable())
        with pytest.raises(NotTranscribed) as raised_save:
            a.save_results(image_statistics.ImageStatistics(imp.processor()), None)
        assert str(raised_save.value) == f"PyFiji has no {analyzer.NOT_TRANSCRIBED['options']} yet"
    finally:
        analyzer.set_results_table(saved_rt)
        analyzer.set_measurements(saved_meas)


def test_save_results_all_nine_new_statistics_bits_match_ij1_oracle():
    """All 5 IJ1 1.54p ground-truth oracle cases for CENTROID..SHAPE_DESCRIPTORS."""
    import math
    import numpy as np
    from pyfiji.ij1 import calibration, image_plus, results_table, roi as roi_module, wand

    ys, xs = np.mgrid[0:32, 0:32]
    arr = ((xs * 7 + ys * 5) & 0xFF).astype(np.uint8)
    mask_bits = (
        measurements.AREA
        | measurements.MEAN
        | measurements.MIN_MAX
        | measurements.CENTROID
        | measurements.CENTER_OF_MASS
        | measurements.PERIMETER
        | measurements.ELLIPSE
        | measurements.SHAPE_DESCRIPTORS
        | measurements.MEDIAN
        | measurements.SKEWNESS
        | measurements.KURTOSIS
        | measurements.AREA_FRACTION
    )

    saved_rt = analyzer.get_results_table()
    saved_meas = analyzer.get_measurements()
    saved_prec = analyzer.get_precision()
    try:
        analyzer.set_precision(6)
        analyzer.set_measurements(mask_bits)

        def run_case(imp):
            rt = results_table.ResultsTable()
            analyzer.set_results_table(rt)
            analyzer.Analyzer(imp).measure()
            return rt

        # 1. no_roi (note: Plane carries no threshold in PyFiji, so measure() gives
        # unthresholded non-zero %Area = 1020/1024*100 = 99.609375)
        imp1 = image_plus.ImagePlus("test", arr.copy(), image_plus.GRAY8)
        rt1 = run_case(imp1)
        assert rt1.get_value("Area", 0) == pytest.approx(1024.0, abs=1e-6)
        assert rt1.get_value("Mean", 0) == pytest.approx(132.5, abs=1e-6)
        assert rt1.get_value("Min", 0) == pytest.approx(0.0, abs=1e-6)
        assert rt1.get_value("Max", 0) == pytest.approx(255.0, abs=1e-6)
        assert rt1.get_value("X", 0) == pytest.approx(16.0, abs=1e-6)
        assert rt1.get_value("Y", 0) == pytest.approx(16.0, abs=1e-6)
        assert rt1.get_value("XM", 0) == pytest.approx(16.394340, abs=1e-6)
        assert rt1.get_value("YM", 0) == pytest.approx(16.058491, abs=1e-6)
        assert rt1.get_value("Perim.", 0) == pytest.approx(128.0, abs=1e-6)
        assert rt1.get_value("Major", 0) == pytest.approx(36.108133, abs=1e-6)
        assert rt1.get_value("Minor", 0) == pytest.approx(36.108133, abs=1e-6)
        assert rt1.get_value("Angle", 0) == pytest.approx(0.0, abs=1e-6)
        assert rt1.get_value("Circ.", 0) == pytest.approx(0.785398, abs=1e-6)
        assert rt1.get_value("Median", 0) == pytest.approx(139.0, abs=1e-6)
        assert rt1.get_value("Skew", 0) == pytest.approx(-0.129543, abs=1e-6)
        assert rt1.get_value("Kurt", 0) == pytest.approx(-1.175503, abs=1e-6)
        assert rt1.get_value("%Area", 0) == pytest.approx(99.609375, abs=1e-6)
        assert rt1.get_value("AR", 0) == pytest.approx(1.0, abs=1e-6)
        assert rt1.get_value("Round", 0) == pytest.approx(1.0, abs=1e-6)
        assert rt1.get_value("Solidity", 0) == pytest.approx(1.0, abs=1e-6)
        # First row sets decimal places on shape descriptor columns
        for col in (
            results_table.CIRCULARITY,
            results_table.ASPECT_RATIO,
            results_table.ROUNDNESS,
            results_table.SOLIDITY,
        ):
            assert rt1._decimal_places[col] == 6

        # 2. OvalRoi(4, 5, 11, 7)
        imp2 = image_plus.ImagePlus("test", arr.copy(), image_plus.GRAY8)
        imp2.roi = roi_module.Roi(4, 5, 11, 7, type=roi_module.OVAL)
        rt2 = run_case(imp2)
        assert rt2.get_value("Area", 0) == pytest.approx(61.0, abs=1e-6)
        assert rt2.get_value("Mean", 0) == pytest.approx(103.0, abs=1e-6)
        assert rt2.get_value("Min", 0) == pytest.approx(63.0, abs=1e-6)
        assert rt2.get_value("Max", 0) == pytest.approx(143.0, abs=1e-6)
        assert rt2.get_value("X", 0) == pytest.approx(9.5, abs=1e-6)
        assert rt2.get_value("Y", 0) == pytest.approx(8.5, abs=1e-6)
        assert rt2.get_value("XM", 0) == pytest.approx(10.023635, abs=1e-6)
        assert rt2.get_value("YM", 0) == pytest.approx(8.646427, abs=1e-6)
        assert rt2.get_value("Perim.", 0) == pytest.approx(28.624484, abs=1e-6)
        assert rt2.get_value("Major", 0) == pytest.approx(11.095557, abs=1e-6)
        assert rt2.get_value("Minor", 0) == pytest.approx(6.999884, abs=1e-6)
        assert rt2.get_value("Angle", 0) == pytest.approx(0.0, abs=1e-6)
        assert rt2.get_value("Circ.", 0) == pytest.approx(0.935544, abs=1e-6)
        assert rt2.get_value("Median", 0) == pytest.approx(103.0, abs=1e-6)
        assert rt2.get_value("Skew", 0) == pytest.approx(0.0, abs=1e-6)
        assert rt2.get_value("Kurt", 0) == pytest.approx(-1.015622, abs=1e-6)
        assert rt2.get_value("%Area", 0) == pytest.approx(100.0, abs=1e-6)
        assert rt2.get_value("AR", 0) == pytest.approx(1.585106, abs=1e-6)
        assert rt2.get_value("Round", 0) == pytest.approx(0.630873, abs=1e-6)
        assert rt2.get_value("Solidity", 0) == pytest.approx(1.0, abs=1e-6)

        # 3. PolygonRoi([2,10,12,5], [2,2,7,9], 4, POLYGON) uncalibrated
        imp3 = image_plus.ImagePlus("test", arr.copy(), image_plus.GRAY8)
        imp3.roi = roi_module.Roi(
            2, 2, 10, 7, type=roi_module.POLYGON, xs=[2, 10, 12, 5], ys=[2, 2, 7, 9]
        )
        rt3 = run_case(imp3)
        assert rt3.get_value("Area", 0) == pytest.approx(47.0, abs=1e-6)
        assert rt3.get_value("Mean", 0) == pytest.approx(68.382979, abs=1e-6)
        assert rt3.get_value("X", 0) == pytest.approx(7.031915, abs=1e-6)
        assert rt3.get_value("Y", 0) == pytest.approx(5.031915, abs=1e-6)
        assert rt3.get_value("XM", 0) == pytest.approx(7.582452, abs=1e-6)
        assert rt3.get_value("YM", 0) == pytest.approx(5.326073, abs=1e-6)
        assert rt3.get_value("Perim.", 0) == pytest.approx(28.281048, abs=1e-6)
        assert rt3.get_value("Major", 0) == pytest.approx(8.784152, abs=1e-6)
        assert rt3.get_value("Minor", 0) == pytest.approx(6.812525, abs=1e-6)
        assert rt3.get_value("Angle", 0) == pytest.approx(163.462476, abs=1e-6)
        assert rt3.get_value("Circ.", 0) == pytest.approx(0.738443, abs=1e-6)
        assert rt3.get_value("Median", 0) == pytest.approx(70.0, abs=1e-6)
        assert rt3.get_value("Skew", 0) == pytest.approx(-0.237438, abs=1e-6)
        assert rt3.get_value("Kurt", 0) == pytest.approx(-0.526329, abs=1e-6)
        assert rt3.get_value("%Area", 0) == pytest.approx(100.0, abs=1e-6)
        assert rt3.get_value("AR", 0) == pytest.approx(1.289412, abs=1e-6)
        assert rt3.get_value("Round", 0) == pytest.approx(0.775547, abs=1e-6)
        assert rt3.get_value("Solidity", 0) == pytest.approx(0.989474, abs=1e-6)

        # 4. PolygonRoi calibrated (pixelWidth=0.5, pixelHeight=0.25) -> AR=NaN, Round=inf
        imp4 = image_plus.ImagePlus("test", arr.copy(), image_plus.GRAY8)
        cal = calibration.Calibration()
        cal.pixel_width = 0.5
        cal.pixel_height = 0.25
        imp4.set_calibration(cal)
        imp4.roi = roi_module.Roi(
            2, 2, 10, 7, type=roi_module.POLYGON, xs=[2, 10, 12, 5], ys=[2, 2, 7, 9]
        )
        rt4 = run_case(imp4)
        assert rt4.get_value("Area", 0) == pytest.approx(5.875, abs=1e-6)
        assert rt4.get_value("Perim.", 0) == pytest.approx(11.441201, abs=1e-6)
        assert rt4.get_value("Major", 0) == 0.0
        assert rt4.get_value("Minor", 0) == 0.0
        assert rt4.get_value("Circ.", 0) == pytest.approx(0.563994, abs=1e-6)
        assert math.isnan(rt4.get_value("AR", 0))
        assert rt4.get_value("Round", 0) == float("inf")
        assert rt4.get_value("Solidity", 0) == pytest.approx(0.989474, abs=1e-6)

        # 5. traced_L on 24x24 byte image
        arr_l = np.zeros((24, 24), dtype=np.uint8)
        arr_l[4:10, 4:7] = 255
        arr_l[7:10, 7:11] = 255
        w = wand.Wand(arr_l)
        w.auto_outline(4, 4, 255, 255)
        lxs = w.xpoints[:w.npoints]
        lys = w.ypoints[:w.npoints]
        imp5 = image_plus.ImagePlus("traced_L", arr_l, image_plus.GRAY8)
        imp5.roi = roi_module.Roi(
            min(lxs), min(lys), max(lxs) - min(lxs), max(lys) - min(lys),
            type=roi_module.TRACED_ROI, xs=lxs, ys=lys,
        )
        rt5 = run_case(imp5)
        assert rt5.get_value("Area", 0) == pytest.approx(30.0, abs=1e-6)
        assert rt5.get_value("Perim.", 0) == pytest.approx(22.485281, abs=1e-6)
        assert rt5.get_value("Circ.", 0) == pytest.approx(0.745649, abs=1e-6)
        assert rt5.get_value("AR", 0) == pytest.approx(1.585607, abs=1e-6)
        assert rt5.get_value("Round", 0) == pytest.approx(0.630673, abs=1e-6)
        assert rt5.get_value("Solidity", 0) == pytest.approx(0.833333, abs=1e-6)
    finally:
        analyzer.set_results_table(saved_rt)
        analyzer.set_measurements(saved_meas)
        analyzer.set_precision(saved_prec)
