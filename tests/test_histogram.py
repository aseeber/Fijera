"""`ij.plugin.Histogram` and `Analyze ▸ Histogram`.

THE EVIDENCE
============
Two tables, taken by different instruments.

`docs/wayfinder/histogram-reference.tsv` — ij1 1.54p answering for itself under `jjs` with no
Fiji running, built by `tools/histogram_reference.js` and diffed by
`tools/histogram_survey.py --compare`. 4,093 cells over 363 cases.

`docs/wayfinder/command-effects.tsv:356` — the same row driven by a **running** Fiji on ADR
0014's two specimens, recorded long before this ticket. It is the only place in this
repository that says what the row *does*, and §2 below is the one finding the two tables
agree on from opposite sides.

THE ONE DECISION THIS FILE IS ABOUT
===================================
`Histogram` is a **`NeedsMechanism`** row on `ij.gui.HistogramWindow`, and the statement it
stops at is `run:70`'s `new HistogramPlot()`. Everything above it runs. The row waits on that
class **twice** and the first time is not a window: `showDialog:85` reads its
`public static int nBins` and `:143` writes it back, and those two lines are the only reader
and the only writer of that field in the 1.54p tree.

WHAT IS NOT TESTED HERE
=======================
The composite arm of `IJ.setupDialog:1258-1261`, which this class's copy does not have. It is
live — a `CompositeImage` in COMPOSITE mode answers `DOES_STACKS` from the shared helper and
does not here — and no specimen in the reference is one, so it is named in
`docs/wayfinder/histogram-rows.md` §3 and asserted nowhere. Saying so is the point: a gate
count cannot distinguish a difference that was measured from one that was not.
"""
from __future__ import annotations

import csv
import pathlib
import re
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import histogram_survey as sv  # noqa: E402

from pyfiji.ij1 import executer, histogram, macro, shortfall  # noqa: E402
from pyfiji.ij1 import ij as ij_module  # noqa: E402
from pyfiji.ij1.ij import IJ  # noqa: E402

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
H_JAVA = IJ1 / "plugin" / "Histogram.java"
HW_JAVA = IJ1 / "gui" / "HistogramWindow.java"
HP_JAVA = IJ1 / "gui" / "HistogramPlot.java"
IJ_JAVA = IJ1 / "IJ.java"
IMAGEJ_JAVA = IJ1 / "ImageJ.java"
IMAGEPLUS_JAVA = IJ1 / "ImagePlus.java"
RT_JAVA = IJ1 / "measure" / "ResultsTable.java"
MENUS_JAVA = IJ1 / "Menus.java"
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"

#: `Menus.java:221` / `:224` — and **no trailing space**. Not an `IJ_Props.txt` row: the
#: `Analyze` menu's own items are added by `Menus.addPlugInItem`, which `ij1/scale_dialog.py`
#: explains and `ij1/menus.py:3155` transcribes.
LABEL = "Histogram"

#: `command_survey.MECHANISM_NAMES`' entry this row's sentence resolves to.
#: [#301](https://github.com/aseeber/PyFiji/issues/301) named it for
#: `Analyze ▸ Distribution...` and predicted this row beside it.
MECHANISM = "ij.gui.HistogramWindow"


def java(path, first, last):
    """A 1-based inclusive line slice of an ij1 source file."""
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return "\n".join(lines[first - 1:last])


@pytest.fixture(scope="module")
def reference():
    return sv.read_reference()


@pytest.fixture(scope="module")
def env():
    return sv.read_env()


@pytest.fixture(autouse=True)
def _clean():
    """Every static this row writes, put back — the module's six, and the two ambient ones.

    `histogram.reset` is the module's own door and is what the survey uses. `macro` options
    and `IJ.macroRunning` are borrowed by a drive and belong to whoever set them.
    """
    from pyfiji.ij1 import window_manager

    running = IJ.macro_running()
    yield
    histogram.reset()
    macro.set_options(None)
    IJ.set_macro_running(running)
    window_manager.WindowManager.set_temp_current_image(None)


def seed(specimen, options, running=False):
    """One `show_dialog` under macro options, and the plugin it left behind.

    `GenericDialog.show_dialog` disposes instead of going modal when options are set
    (`GenericDialog.java:1509-1512`), which is how the whole of `showDialog` — the seed, the
    field widths and the static write-back — is driven without a window.
    """
    imp = sv._image(specimen)
    macro.set_options(options)
    IJ.set_macro_running(running)
    plugin = histogram.Histogram()
    returned = plugin.show_dialog(imp)
    return plugin, returned


def cells(reference, group, specimen=None, state=None, door=None):
    """`{field: value}` for one case of the reference.

    A case is `(group, specimen, door, state)` — `histogram_survey.case_key`'s tuple — and
    `statics` is the group that needs all four: it has one specimen (`-`), one state
    (`fresh`) and **two doors**, `fields` for the six statics and `instance` for the six
    per-click fields, which are different objects carrying four of the same names.
    """
    out = {}
    for row in reference:
        if row["group"] != group:
            continue
        if specimen is not None and row["specimen"] != specimen:
            continue
        if state is not None and row["state"] != state:
            continue
        if door is not None and row["door"] != door:
            continue
        out[row["field"]] = row["value"]
    return out


def effects_row():
    """`docs/wayfinder/command-effects.tsv`'s row for this label, as a dict."""
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["label"] == LABEL:
                return row
    raise AssertionError(f"{LABEL} is not in command-effects.tsv")


# ===========================================================================
# 1. The table itself
# ===========================================================================

def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(env):
    """The provenance cells, and **three of them are restorations rather than checks**.

    `macroRunning`, `altDown` and `HistogramWindow.nBins` are each read before the drive and
    again at exit. The first two are ambient statics the `door` group sets on purpose, and
    the third is the one no other oracle in this tree has had to think about: `showDialog:143`
    writes a public static of the very class this row waits on, so a run that left `nBins` at
    64 would have moved the mechanism's own state in a JVM the next instrument may share.
    """
    assert env["jar"] == "ij-1.54p.jar"
    assert env["prefs.loaded"] == "false"
    assert env["prefs.keysBefore"] == "0"
    assert env["prefs.foreign"] == "-"
    assert env["ij.instance"] == "false"
    assert env["windows.open"] == "0"
    assert env["thread"] == "Run$_histogram"
    assert env["rows.threw"] == "0"
    assert env["macroRunning.initial"] == env["macroRunning.final"] == "false"
    assert env["alt.initial"] == env["alt.final"] == "false"
    assert env["windowNBins.initial"] == env["windowNBins.final"] == "256"


def test_the_tables_own_size_is_what_this_file_says(reference, env):
    """4,093 cells over 363 cases, and the per-group census.

    Both halves are read off the table and the env row is the third opinion, because a hand
    count here goes stale the first time a case is added.
    """
    assert len(reference) == 4093
    assert env["rows"] == "4093"
    assert int(env["rows.ok"]) + int(env["rows.raised"]) == 363
    census: dict[str, int] = {}
    cases = set()
    for row in reference:
        census[row["group"]] = census.get(row["group"], 0) + 1
        cases.add(sv.case_key(row))
    assert census == {"statics": 13, "door": 270, "nodialog": 27, "setuparm": 273,
                      "seed": 2448, "range": 720, "plot": 297, "table": 45}
    assert len(cases) == 363
    assert len(sv.SPECIMENS) == int(env["specimens"]) == 9


def test_every_cell_the_port_can_answer_agrees(reference):
    """`--compare` is 0, and **the gate is six reasons of three different widths**.

    975 of 4,093 cells are gated. Two reasons are the refusal — the whole of `plot` and the
    whole of `table`, 342 cells and 18 of the 363 cases. Three are narrower than a group and
    are keyed on the state string the oracle stamped, so `door` is compared on four of its
    five states rather than not at all. The sixth is a single field.
    """
    assert sv.compare() == 0
    assert set(sv.GATED) == {"plot", "table"}
    assert set(sv.GATED_FIELDS) == {"setuparm.histogramHasTheBranch"}
    assert set(sv.GATED_STATES) == {"door", "range", "setuparm"}
    refusal = sum(1 for r in reference if r["group"] in ("plot", "table"))
    assert refusal == 342
    refusal_cases = len({sv.case_key(r) for r in reference
                         if r["group"] in ("plot", "table")})
    assert refusal_cases == 18


def test_a_gate_that_stopped_gating_would_be_caught_rather_than_compared(reference):
    """The positive control for `gate_for`, in both directions.

    A gate is a *withholding*, and the failure that matters is one that silently stops
    withholding — so this plants the two cases the three state gates are made of and asserts
    each is refused, then plants a case none of them names and asserts it is not. Without the
    second half, a `gate_for` that returned a reason unconditionally would pass.
    """
    plot = next(r for r in reference if r["group"] == "plot")
    alt = next(r for r in reference if r["group"] == "door" and "alt=1" in r["state"])
    dr = next(r for r in reference if r["group"] == "range" and "dr=0" not in r["state"])
    hide = next(r for r in reference if r["group"] == "setuparm" and "hide=1" in r["state"])
    field = next(r for r in reference if r["field"] == "histogramHasTheBranch")
    for row in (plot, alt, dr, hide, field):
        assert sv.gate_for(row) is not None
    # And the four kinds of case that are NOT gated, one of each.
    door_ok = next(r for r in reference if r["group"] == "door" and "alt=0" in r["state"])
    range_ok = next(r for r in reference if r["group"] == "range" and "dr=0" in r["state"])
    setup_ok = next(r for r in reference if r["group"] == "setuparm"
                    and r["state"].startswith("opt="))
    seed_ok = next(r for r in reference if r["group"] == "seed")
    for row in (door_ok, range_ok, setup_ok, seed_ok):
        assert sv.gate_for(row) is None


# ===========================================================================
# 2. The row is a mechanism gap, and the mechanism is waited on twice
# ===========================================================================

def test_the_row_is_a_mechanism_gap_and_menus_adds_it(reference):
    import command_survey as cs

    assert histogram.MENU_GAPS == {LABEL: histogram.NOT_TRANSCRIBED["plot"]}
    assert not hasattr(histogram, "MENU_ROWS")
    assert not hasattr(histogram, "MENU_COMMAND")
    assert executer.MECHANISM_GAPS[LABEL] == histogram.NOT_TRANSCRIBED["plot"]
    assert executer.COMMANDS[LABEL][0] is executer.NeedsMechanism
    assert cs.mechanism_named(histogram.NOT_TRANSCRIBED["plot"]) == MECHANISM
    # **One registry entry for a row ij1 adds two ways.** `Menus.java:220-224` is the one
    # platform fork in `addPlugInItems`: macOS gets keycode 0 plus a hand-written `shortcuts`
    # entry, everywhere else gets `KeyEvent.VK_H` on the item. The label and the class are
    # the same both ways, which is why one entry is right and not a shortcut.
    source = java(MENUS_JAVA, 220, 224)
    assert 'addPlugInItem(analyzeMenu, "Histogram", "ij.plugin.Histogram", 0, false)' in source
    assert 'shortcuts.put(Integer.valueOf(KeyEvent.VK_H),"Histogram")' in source
    assert ('addPlugInItem(analyzeMenu, "Histogram", "ij.plugin.Histogram", KeyEvent.VK_H, '
            'false)') in source


def test_a_click_refuses_before_the_class_is_built():
    """`register_menu_rows` answers off `MECHANISM_GAPS`, so nothing constructs the class."""
    command, _arg = executer.COMMANDS[LABEL]
    with pytest.raises(shortfall.NotTranscribed) as exc:
        command().run(executer.MECHANISM_GAPS[LABEL])
    assert MECHANISM in str(exc.value)
    assert "HistogramPlot.show:371" in str(exc.value)


def test_the_sentences_name_one_mechanism_each_or_none():
    """`tests/test_command_registry.py` holds the patterns disjoint over every live refusal;
    this is the same question asked of this row's five sentences one at a time.

    Only `plot` is a row. `modal` is a **site**, and it names the same mechanism
    `ij1/ij.py:547` names for the identical widget one method over — deliberately, because a
    row that got past `run:70` would stop at that box whichever of the two `setupDialog`s
    reached it, and a second `MENU_GAPS` entry for it would be one door counted twice.

    The other three name **nothing this table declares**, and that is the right answer
    rather than an omission. `record`'s two `recordOption` calls reach a class
    `ij1/recorder.py` transcribes, and that module's own refusal is at `a non-image
    top-level window` — a name about the *frame*, which a `recordOption` call never builds.
    `alt` is a method and `range16` is a static; neither is a class, and neither is a row,
    so neither needs a mechanism.
    """
    import command_survey as cs

    resolved = {}
    for key, sentence in histogram.NOT_TRANSCRIBED.items():
        resolved[key] = [name for name, pattern in cs.MECHANISM_NAMES
                         if re.search(pattern, sentence)]
    assert resolved["plot"] == [MECHANISM]
    assert resolved["modal"] == ["a modal message box"]
    assert resolved["record"] == []
    assert resolved["alt"] == []
    assert resolved["range16"] == []
    # The site sentences still name their classes, so a reader finds the door; what they do
    # not do is claim a queue position the label already has through `plot`.
    assert "ij.gui.YesNoCancelDialog" in histogram.NOT_TRANSCRIBED["modal"]
    assert "ij.plugin.frame.Recorder" in histogram.NOT_TRANSCRIBED["record"]


def test_the_field_the_row_waits_on_has_exactly_two_touchers_in_the_tree():
    """**The reading that puts `_window_n_bins` in this module and not in one of its own.**

    `HistogramWindow.java:44` declares `public static int nBins = 256`; every other `nBins`
    in that file's 727 lines is `stats.nBins`, a field of the statistics object the window is
    handed. The only two statements in the tree that touch the static are in `Histogram.java`.
    So hosting the field beside the plugin reproduces ij1's reader set and writer set exactly,
    which is a transcription of the coupling rather than a shortcut around the absent class.
    """
    assert "public static int nBins = 256;" in java(HW_JAVA, 44, 44)
    own = [line for line in HW_JAVA.read_text(encoding="utf-8").splitlines()[44:]
           if "nBins" in line]
    assert own and all("stats.nBins" in line for line in own)
    touchers = []
    for path in IJ1.rglob("*.java"):
        if path == HW_JAVA:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8",
                                                     errors="replace").splitlines(), 1):
            if "HistogramWindow" in line and "nBins" in line:
                touchers.append((path.name, number))
    assert sorted(touchers) == [("Histogram.java", 85), ("Histogram.java", 143)]
    assert histogram.window_n_bins() == 256


def test_the_memory_is_written_by_a_click_and_not_by_the_same_options_through_ij_run(reference):
    """`:84` guards the read and `:141` the write, and `IJ.run` sets `macroRunning`.

    So the same eight option strings move six statics on one arm and none on the other. The
    reference walks `mr=0` and `mr=1` over all of them on all nine specimens — 144 cases —
    and this drives the pair that differs most.
    """
    plugin, returned = seed("g8", "bins=64 ", running=False)
    assert returned is True
    assert plugin.n_bins == 64
    assert histogram.window_n_bins() == 64
    assert histogram._static_x_max == 255.0
    assert cells(reference, "seed", "g8", "mr=0|opt=1")["windowNBins"] == "64"

    histogram.reset()
    plugin, returned = seed("g8", "bins=64 ", running=True)
    assert returned is True
    # The dialog was read either way — only the memory forks.
    assert plugin.n_bins == 64
    assert histogram.window_n_bins() == 256
    assert histogram._static_x_max == 0.0
    assert cells(reference, "seed", "g8", "mr=1|opt=1")["windowNBins"] == "256"


# ===========================================================================
# 3. A bin width that is not 1 costs the plot both its macro properties
# ===========================================================================

def test_the_column_heading_turns_on_an_exact_equality_and_the_throw_is_swallowed():
    """`HistogramPlot.show:374` asks for `"value"`; `HistogramWindow:508` may not have named
    it that. The three statements that make the loss silent are each read off the tree.
    """
    assert 'rt.getColumnIndex("value")' in java(HP_JAVA, 374, 374)
    assert "catch (Exception e) {}" in java(HP_JAVA, 380, 380)
    assert 'String vheading = stats.binSize==1.0?"value":"bin start";' in java(HW_JAVA, 508, 508)
    # `getColumnIndex` answers the constant, and `getColumn` throws on it rather than
    # returning null — which is what makes the `catch` the whole of the error handling.
    assert "public static final int COLUMN_NOT_FOUND = -1;" in java(RT_JAVA, 28, 28)
    assert "throw new IllegalArgumentException" in java(RT_JAVA, 337, 337)


def test_two_instruments_agree_that_a_16_bit_histogram_loses_both_properties(reference):
    """**The reference derives it; a running Fiji measured it; they agree.**

    `command-effects.tsv:356` is the only reading in this repository taken with the window on
    the screen, and `e3b0c442` is the first eight hex digits of the sha-256 of the empty
    string — so the 16-bit specimen set *no* properties where the 8-bit one set two.
    """
    assert cells(reference, "table", "g8") == {
        "binSize": "1.0", "vheading": "[value]", "valueColumnExists": "true",
        "xValuesSet": "true", "yValuesSet": "true"}
    assert cells(reference, "table", "g16")["binSize"] == "19.53125"
    assert cells(reference, "table", "g16")["vheading"] == "[bin start]"
    assert cells(reference, "table", "f32")["binSize"] == "0.9990234375"
    assert cells(reference, "table", "f32")["xValuesSet"] == "false"
    row = effects_row()
    assert "img.prop=none>2:03bf2225" in row["obs_a"]
    assert "img.prop=none>0:e3b0c442" in row["obs_b"]
    # The same row is the third reading of the canvas the `plot` group digests.
    assert "img.w=64>300" in row["obs_a"] and "img.h=64>246" in row["obs_a"]
    assert cells(reference, "plot", "g8")["width"] == "300"
    assert cells(reference, "plot", "g8")["height"] == "246"


# ===========================================================================
# 4. The private copy of IJ.setupDialog
# ===========================================================================

def test_the_copy_lacks_the_five_branches_the_shared_helper_has():
    """Five absences, read off both methods rather than off a comment.

    The sixth and seventh differences are not absences — they are the same statement spelled
    differently — and the two tests below take those.
    """
    copy = java(H_JAVA, 160, 183)
    shared = java(IJ_JAVA, 1250, 1293)
    for fragment in ("ij.hotkey", "isComposite()", "hideProcessStackDialog",
                     "no Undo if you select", "Process>Batch>Virtual Stack"):
        assert fragment in shared
        assert fragment not in copy


def test_the_reason_the_copy_exists_is_a_refusal_written_for_rows_that_write():
    """`IJ.setupDialog:1276-1285` errors on a virtual stack and returns `DONE`, guarded on
    `(flags&NO_CHANGES)==0` — and both of this class's call sites pass `flags=0`, so the
    guard would fire. Counting pixels changes no pixel.
    """
    assert "if (imp.getStack().isVirtual() && ((flags&PlugInFilter.NO_CHANGES)==0)) {" in \
        java(IJ_JAVA, 1276, 1276)
    assert "return PlugInFilter.DONE;" in java(IJ_JAVA, 1284, 1284)
    # Both call sites, and both pass zero.
    assert "setupDialog(imp, 0)" in java(H_JAVA, 47, 47)


def test_the_two_inert_differences_are_inert_for_stated_reasons():
    """`+` against `|`, and a hotkey flag this row cannot set.

    `hotkey` is written `true` at exactly two sites in the tree, and neither is reachable
    from this label however it is invoked — including through its own `H` accelerator, which
    goes to `doCommand` without touching the field. A count, not a reading.
    """
    from pyfiji.ij1 import plugin_filter

    assert 0 + plugin_filter.DOES_STACKS == 0 | plugin_filter.DOES_STACKS
    sites = [number for number, line
             in enumerate(IMAGEJ_JAVA.read_text(encoding="utf-8").splitlines(), 1)
             if re.search(r"\bhotkey\s*=\s*true", line)]
    assert sites == [521, 570]
    assert 'cmd.equals("Fill")||cmd.equals("Draw")' in java(IMAGEJ_JAVA, 569, 569)
    assert 'cmd="Clear";' in java(IMAGEJ_JAVA, 520, 520)
    assert "doCommand(cmd);" in java(IMAGEJ_JAVA, 574, 574)


def test_the_hide_process_stack_case_is_a_source_reading_and_says_so(reference):
    """The one cell in the table that is not a drive, and the one gate that is a field.

    `IJ.hideProcessStackDialog` is the preference `Edit ▸ Options ▸ Misc...` writes, and the
    reference drives `IJ.setupDialog` with it set. The `histogramHasTheBranch` cell beside it
    is the claim this test exists to hold: the copy has no such line.
    """
    hide = cells(reference, "setuparm", "g8", "hide=1")
    assert hide["histogramHasTheBranch"] == "false"
    assert hide["ijSetupDialog"] == "0"
    assert "hideProcessStackDialog" not in java(H_JAVA, 160, 183)
    assert "IJ.hideProcessStackDialog = gd.getNextBoolean();" in \
        java(IJ1 / "plugin" / "Options.java", 74, 74)


@pytest.mark.parametrize("written, seen, does_stacks", [
    ("stack ", "[stack  ]", True),
    ("stack", "[stack ]", True),
    ("stack=1", "[stack=1 ]", False),
    ("slice", "[slice ]", False),
    ("use stack ", "[use stack  ]", True),
    ("restack ", "[restack  ]", True),
])
def test_a_trailing_space_and_a_substring_decide_the_stack_question(
        reference, written, seen, does_stacks):
    """**`restack` processes the stack, and `stack=1` does not.**

    `:165` is `indexOf("stack ")>=0` with a trailing space in the needle, and
    `Macro.getOptions:91` appends one to whatever `setOptions` stored. So the mapping from
    what a caller writes to what `:163` reads is not the identity, and four of the six
    strings match for three different reasons. `IJ.setupDialog:1263` makes the identical
    test, which is the one place the copy did not drift.
    """
    from pyfiji.ij1 import plugin_filter

    index = sv.SETUP_OPTIONS.index(written)
    row = cells(reference, "setuparm", "g8", f"opt={index}")
    assert row["options"] == seen
    assert row["isDoesStacks"] == ("true" if does_stacks else "false")
    assert row["agrees"] == "true"
    imp = sv._image("g8")
    macro.set_options(written)
    plugin = histogram.Histogram()
    flags = plugin.setup_dialog(imp, 0)
    assert flags == (plugin_filter.DOES_STACKS if does_stacks else 0)
    assert flags == ij_module.setup_dialog(imp, 0)


def test_a_single_slice_image_never_reads_the_options_at_all():
    """`:162`'s `stackSize>1` is above everything else, so `:182` is the whole method for a
    single plane — which is why the modal at `:170` is two refusals deep on ADR 0014's
    specimens and none deep here.
    """
    imp = sv._image("g8one")
    macro.set_options("stack ")
    assert histogram.Histogram().setup_dialog(imp, 0) == 0


def test_a_stack_with_no_options_refuses_at_the_modal_above_the_plot():
    """`:170` is a `YesNoCancelDialog` and it is **above** `run:70`, so a stack refuses twice
    on one click and the first refusal is not the one `MENU_GAPS` names.
    """
    imp = sv._image("g8")
    macro.set_options(None)
    with pytest.raises(shortfall.NotTranscribed) as exc:
        histogram.Histogram().setup_dialog(imp, 0)
    assert histogram.NOT_TRANSCRIBED["modal"] in str(exc.value)
    assert "YesNoCancelDialog" in str(exc.value)


# ===========================================================================
# 5. The bins guard, the calibration, and the Hue literal
# ===========================================================================

@pytest.mark.parametrize("options, instance, remembered", [
    ("bins=1 ", 1, 256),
    ("bins=1001 ", 1001, 256),
    ("bins=64 ", 64, 64),
])
def test_the_bins_guard_protects_the_memory_and_not_the_run(
        reference, options, instance, remembered):
    """`:142` guards `:143` and nothing else. `:135` is unguarded, and `run:71-79` hands
    whatever came out of it to `StackStatistics` or to `HistogramPlot.draw`.

    So a one-bin histogram is drawn and a 1001-bin histogram is drawn; what the guard refuses
    is to *remember* either, silently, with 256 coming back on the next click.
    """
    index = sv.SEED_OPTIONS.index(options)
    row = cells(reference, "seed", "g8", f"mr=0|opt={index}")
    assert row["nBins"] == str(instance)
    assert row["windowNBins"] == str(remembered)
    plugin, _returned = seed("g8", options)
    assert plugin.n_bins == instance
    assert histogram.window_n_bins() == remembered


def test_the_calibration_is_applied_to_the_seed_and_read_back_as_raw(reference):
    """`:100-101` pushes the range through `cal.getCValue` before it is shown and `:137-138`
    reads the fields straight back as the histogram's raw range.

    The calibrated specimen is a `STRAIGHT_LINE` function at `(0.0, 2.0)` over pixels that
    never exceed 199, and the dialog offers 510. ij1's asymmetry, transcribed rather than
    corrected.
    """
    row = cells(reference, "seed", "cal8", "mr=0|opt=0")
    assert row["defaultMax"] == "[510.00]"
    assert row["xMax"] == "510.0"
    assert row["staticXMax"] == "510.0"
    plugin, _returned = seed("cal8", sv.SEED_OPTIONS[0])
    assert plugin.default_max == "510.00"
    assert plugin.x_max == 510.0


@pytest.mark.parametrize("specimen, label1, no_dialog", [
    ("hsb", "[Hue]", True),
    ("nothue", "[Red]", False),
    ("g8", "null", False),
    ("g8one", "null", True),
])
def test_a_string_decides_whether_the_stack_question_is_asked(
        reference, specimen, label1, no_dialog):
    """`:44-45` is `"Hue".equals(label1)` — null-safe and case-sensitive, in that order.

    `hsb` and `nothue` are the same 64x64x3 bytes and differ only in their slice labels, so
    the pair is the whole of the test: nothing else about the image is consulted.
    """
    row = cells(reference, "nodialog", specimen)
    assert row["label1"] == label1
    assert row["noDialog"] == ("true" if no_dialog else "false")
    imp = sv._image(specimen)
    size = imp.stack_size()
    assert histogram.no_dialog(size, imp.slice_label(1) if size == 3 else None) is no_dialog


def test_a_lower_case_hue_is_asked_the_question_an_upper_case_one_is_not():
    """The positive control the reference cannot carry, because neither specimen is this.

    `"Hue".equals(...)` is an exact match, so the case of one letter decides whether a
    three-slice stack is offered the stack dialog. Asserted here rather than measured because
    adding a tenth specimen to price one character would move every count in the table.
    """
    assert histogram.no_dialog(3, "Hue") is True
    assert histogram.no_dialog(3, "hue") is False
    assert histogram.no_dialog(3, None) is False
    # And the arm is three slices exactly — a four-slice stack never reads a label.
    assert histogram.no_dialog(4, "Hue") is False


# ===========================================================================
# 6. Three readings that are each one statement
# ===========================================================================

def test_is_rgb_is_the_processor_and_not_the_image_type():
    """`ImagePlus.isRGB` is `ip!=null && ip.getNChannels()==3` (`ImagePlus.java:3535-3537`).

    The first draft of this module wrote `imp.image_type == COLOR_RGB` and cited a range 2,439
    lines away from the method; `range_citations --check` refused it. The two readings agree
    on every image that has a processor, which is why the test is the *route* and not only the
    answer: `get_n_channels` is the function that carries both of the citations the body
    depends on.
    """
    assert "return ip!=null && ip.getNChannels()==3;" in java(IMAGEPLUS_JAVA, 3536, 3536)
    assert histogram.is_rgb(sv._image("rgb")) is True
    for name in ("g8", "g16", "f32", "hsb"):
        assert histogram.is_rgb(sv._image(name)) is False


def test_an_unparseable_y_max_is_a_silent_no_op():
    """`run:68` is `Tools.parseDouble(yMax, 0.0)` — the *two-argument* overload, so the
    default is zero rather than NaN and `:69`'s `iyMax>0` is false. A user who types a word
    into *Y_max* gets the automatic scale and no complaint.
    """
    assert histogram.parse_double("Auto", 0.0) == 0.0
    assert histogram.parse_double("", 0.0) == 0.0
    assert histogram.parse_double("50", 0.0) == 50.0
    assert int(histogram.parse_double("Auto", 0.0)) == 0


def test_the_listener_only_ever_clears_the_checkbox():
    """`textValueChanged:153-158` has no arm that *sets* `Use pixel value range`.

    So typing a value into *X_min* and then typing the original back leaves the box off. A
    function rather than a method because no PyFiji dialog can call it —
    `generic_dialog.notify_listeners` is transcribed and nothing in `ui/` calls it, the gap
    `ij1/specify_roi.py:46` already carries — and graded here so the rule is somewhere a test
    can reach.
    """
    assert histogram.text_value_changed("0.00", "255.00", "0.00", "255.00") is True
    assert histogram.text_value_changed("10.00", "255.00", "0.00", "255.00") is False
    assert histogram.text_value_changed("0.00", "200.00", "0.00", "255.00") is False
    # No arm sets it: the body is one `if` and one assignment.
    assert "checkbox.setState(false)" in java(H_JAVA, 157, 157)
    assert "setState(true)" not in java(H_JAVA, 153, 158)


def test_the_custom_histogram_disjuncts_are_each_dead_on_one_arm():
    """`run:69`'s three disjuncts, and two of them cannot fire where they are reached from.

    `:64-67` sets both ends to exactly `0.0` whenever `useImageMinAndMax` is true, and `:69`
    then asks whether they are both zero — so the range disjunct is live only on the two arms
    of `:51-58` that write one. And `nBins` is the instance default until `showDialog:135`
    changes it, so an image that took the no-dialog path reaches the predicate with 256.
    """
    assert histogram.custom_histogram(8, False, 256, 0.0, 0.0, 0) is False
    assert histogram.custom_histogram(8, False, 256, 0.0, 256.0, 0) is True
    assert histogram.custom_histogram(8, False, 64, 0.0, 0.0, 0) is True
    assert histogram.custom_histogram(8, False, 256, 0.0, 0.0, 50) is True
    # The conjunct in front of all three: a 16-bit image is never a custom histogram.
    assert histogram.custom_histogram(16, False, 64, 0.0, 256.0, 50) is False
    assert histogram.custom_histogram(24, True, 256, 0.0, 256.0, 0) is True


def test_the_two_constant_reads_answer_the_way_the_gates_say_they_do():
    """`default_16bit_range` and `alt_key_down` are the two state gates in `GATED_STATES`,
    and each is a constant here for a reason another module already recorded.

    Stated as a test rather than left to the gate, because a gate says *this was not
    compared* and these two say *and this is the value it would have been compared at*.
    """
    assert histogram.default_16bit_range() == 0
    assert IJ.alt_key_down() is False


# ===========================================================================
# 7. The door, and the reset
# ===========================================================================

@pytest.mark.parametrize("specimen, running, options, arm", [
    ("g8", False, None, "else"),
    ("g8", True, None, "else"),
    ("g8", True, "bins=64 ", "showDialog"),
    ("g8", False, "bins=64 ", "else"),
    ("f32", False, None, "showDialog"),
])
def test_the_three_way_door_and_the_disjunct_that_needs_two_things(
        reference, specimen, running, options, arm):
    """`run:34` is `bitDepth==32 || IJ.altKeyDown() || (IJ.isMacro() && getOptions()!=null)`.

    The third disjunct is a conjunction, and both halves are needed: options set without
    `macroRunning` takes the `else` arm. `IJ.isMacro()` is `macroRunning ||
    Interpreter.getInstance()!=null` (`IJ.java:440-442`), which is **not** the bare
    `IJ.macroRunning()` field at `:434-436` that `ij1/composite_converter.py` found
    `CompositeConverter` asking one class over.
    """
    IJ.set_macro_running(running)
    macro.set_options(options)
    imp = sv._image(specimen)
    taken = (imp.bit_depth() == 32 or IJ.alt_key_down()
             or (IJ.is_macro() and macro.get_options() is not None))
    assert taken is (arm == "showDialog")
    state = f"alt=0|mr={int(running)}|opt={int(options is not None)}"
    assert cells(reference, "door", specimen, state)["arm"] == arm


def test_reset_puts_all_seven_statics_back(reference):
    """The six `Histogram` statics and `HistogramWindow.nBins`, against the reference's
    `statics` group — which is the class-load state read by reflection before anything ran.
    """
    seed("g8", "bins=64 x_min=10 x_max=200 ")
    assert histogram.window_n_bins() == 64
    histogram.reset()
    fields = cells(reference, "statics", "-", "fresh", door="fields")
    assert fields["staticUseImageMinAndMax"] == "true"
    assert fields["staticXMin"] == fields["staticXMax"] == "0.0"
    assert fields["staticYMax"] == "[Auto]"
    assert fields["staticStackHistogram"] == "false"
    assert fields["imageID"] == "0"
    assert fields["HistogramWindow.nBins"] == "256"
    assert histogram._static_use_image_min_and_max is True
    assert histogram._static_x_min == histogram._static_x_max == 0.0
    assert histogram._static_y_max == "Auto"
    assert histogram._static_stack_histogram is False
    assert histogram._image_id == 0
    assert histogram.window_n_bins() == 256
    # The other door of the same group: six per-click fields, four of them sharing a name
    # with a static above. `:22-26`'s initialisers, which `run`'s `else` arm never changes.
    fresh = cells(reference, "statics", "-", "fresh", door="instance")
    plugin = histogram.Histogram()
    assert (fresh["nBins"], fresh["useImageMinAndMax"], fresh["yMax"]) == \
        ("256", "true", "[Auto]")
    assert (plugin.n_bins, plugin.use_image_min_and_max, plugin.y_max) == (256, True, "Auto")
    assert (plugin.x_min, plugin.x_max, plugin.stack_histogram) == (0.0, 0.0, False)


def test_the_run_stops_at_the_plot_with_everything_above_it_computed():
    """`run:70` is the statement, and `pending` is what the row had decided by the time it
    got there — so the refusal is a boundary rather than an early return.
    """
    from pyfiji.ij1 import window_manager

    imp = sv._image("g8one")
    IJ.set_macro_running(False)
    macro.set_options(None)
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = histogram.Histogram()
    with pytest.raises(shortfall.NotTranscribed) as exc:
        plugin.run("")
    assert MECHANISM in str(exc.value)
    n_bins, use_mm, x_min, x_max, y_max, stack, iy_max, custom = plugin.pending
    assert (n_bins, use_mm, x_min, x_max, y_max, stack) == (256, True, 0.0, 0.0, "Auto", False)
    assert (iy_max, custom) == (0, False)


def test_a_multi_slice_click_stops_above_the_plot_and_never_reaches_pending():
    """**The same click on a stack is two refusals deep, and the first is not `plot`.**

    `setupDialog:170` is reached from `run:47`, which is 23 statements above `run:70`. So on
    both of ADR 0014's specimens the row stops at the modal and `pending` is still `None` —
    which is why `MENU_GAPS` naming `plot` is a claim about the *label* and not about every
    click on it. A single-plane image is the case above, and it is one refusal deep.
    """
    from pyfiji.ij1 import window_manager

    imp = sv._image("g8")
    IJ.set_macro_running(False)
    macro.set_options(None)
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = histogram.Histogram()
    with pytest.raises(shortfall.NotTranscribed) as exc:
        plugin.run("")
    assert "YesNoCancelDialog" in str(exc.value)
    assert MECHANISM not in str(exc.value)
    assert plugin.pending is None
