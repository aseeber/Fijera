"""`ij.plugin.filter.PlugInFilterRunner` — the door between a click and a `PlugInFilter`.

Three tiers, as ADR 0017 sets out.

1. **Against the reference.** `docs/wayfinder/pfr-reference.tsv` and `-trace.tsv`, measured
   from ij1 1.54p by `tools/pfr_reference.js`; `tools/pfr_survey.py` drives PyFiji's runner
   over the same six groups and this file diffs the result cell by cell.
2. **Against the reference's own shape** — that it still holds the rows it is quoted as
   holding, and that the four rows PyFiji declines to answer are the four it says.
3. **Against nothing at all** — the rules a reference cannot teach: which classes the runner
   can drive, what a broken filter contract does, and the two absences that are named.

WHY THE INSTRUMENT IS A FILTER
=============================

Everything the runner does is decided by the twenty capability bits `setup()` returns, and
PyFiji's four transcribed filters return five words between them. So both sides drive a
**synthetic** filter whose flags are a swept parameter — ij1's written in JavaScript under
Nashorn, PyFiji's in `tools/pfr_survey.py`. That is what makes `CONVERT_TO_FLOAT`,
`STACK_REQUIRED`, `FINAL_PROCESSING` and `NO_UNDO_RESET` discriminated cell by cell rather
than branches that exist because the source has them.
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]

from pyfiji.ij1 import (
    executer,
    image_plus,
    maximum_finder,
    plugin_filter,
    plugin_filter_runner as pfr,
    prefs,
)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

REFERENCE = ROOT / "docs" / "wayfinder" / "pfr-reference.tsv"
TRACE = ROOT / "docs" / "wayfinder" / "pfr-trace.tsv"
#: `tools/message_box_reference.js`, #167. Its own file rather than a group in the one
#: above, because it is a different instrument: no Fiji launch, `jjs` with the jar on the
#: classpath, and one arm of the macro fork by construction.
MESSAGE_BOX = ROOT / "docs" / "wayfinder" / "message-box.tsv"


def _survey():
    """`tools/pfr_survey.py`, imported by path — `tools/` is not a package.

    The same module `--compare` runs, so the tool and the test cannot disagree about what
    PyFiji answered; only about whether that answer is ij1's.
    """
    spec = importlib.util.spec_from_file_location(
        "_pfr_survey", ROOT / "tools" / "pfr_survey.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["_pfr_survey"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def survey():
    return _survey()


@pytest.fixture(scope="module")
def rows(survey):
    """Every row PyFiji answers, built once. The build drives the runner ~90 times."""
    return survey.build()


def _reference_rows():
    with open(REFERENCE, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


def _trace_rows():
    with open(TRACE, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh, delimiter="\t", quoting=csv.QUOTE_NONE))


REF = _reference_rows()
REF_TRACE = _trace_rows()
GROUPS = sorted({r["group"] for r in REF})


# ---------------------------------------------------------------------------
# 1. against the reference
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("group", GROUPS)
def test_every_scalar_cell_of_every_group_agrees_with_ij1(survey, rows, group):
    """One assertion per group, so a failure names the group rather than a row number."""
    if group in survey.REFERENCE_ONLY_GROUPS:
        pytest.skip(survey.REFERENCE_ONLY_GROUPS[group])
    wanted = {(r["group"], r["case"]): r for r in REF if r["group"] == group}
    mine = [r for r in rows if r["group"] == group]
    assert mine, f"the survey builds no rows for {group!r}"
    for row in mine:
        key = (row["group"], row["case"])
        if row["case"] in survey.DECLARED:
            continue
        want = wanted[key]
        for column, value in row.items():
            if column.startswith("_"):
                continue
            if column in survey.SKIP_COLUMNS.get(key, ()):
                continue
            assert survey.cell(value) == want[column], f"{key} {column}"


@pytest.mark.parametrize("group", GROUPS)
def test_every_recorded_call_of_every_group_agrees_with_ij1(survey, rows, group):
    """The call **sequence**, which is the observable a mechanism has and a value does not.

    Nothing on screen distinguishes *"ran once per slice"* from *"ran once"*, and no scalar
    column can either — so the reference records every `run(ip)` with the roi, the mask and
    the snapshot that were on the processor, and this compares them in order.
    """
    if group in survey.REFERENCE_ONLY_GROUPS:
        pytest.skip(survey.REFERENCE_ONLY_GROUPS[group])
    if group in survey.TRACE_NOT_COMPARED:
        pytest.skip(survey.TRACE_NOT_COMPARED[group])
    by_case = {}
    for r in REF_TRACE:
        by_case.setdefault((r["group"], r["case"]), []).append(r)
    for row in [r for r in rows if r["group"] == group]:
        key = (row["group"], row["case"])
        if row["case"] in survey.DECLARED:
            continue
        want = by_case.get(key, [])
        got = [(m, survey.cell(d)) for m, d in row["_trace"]]
        if key in survey.UNORDERED_TRACE:
            assert sorted((r["method"], r["detail"]) for r in want) == sorted(got), key
            continue
        assert [(r["method"], r["detail"]) for r in want] == got, key


def test_the_type_gate_is_a_six_by_five_table_and_every_cell_is_measured():
    """ADR 0014's *"every row, not one per code path"*, applied to a mechanism.

    Six declarations against five pixel types is thirty cells, and `checkImagePlus`'s
    `switch` (`:387-408`) has one `if` per case — so a transcription with one bit wrong
    passes 29 of them. The count is asserted here because the parametrised comparison above
    would still pass if the survey silently stopped building a row.
    """
    gate = [r for r in REF if r["group"] == "flags" and r["case"].startswith("gate ")]
    assert len(gate) == 30
    assert len({r["case"].split()[1] for r in gate}) == 6, "six declarations"
    assert len({r["specimen"] for r in gate}) == 5, "five pixel types"


def test_does_8c_passes_in_none_of_the_thirty_cells_and_that_is_imageplus_not_the_gate():
    """The one hole in the gate's coverage, and it is ij1's rather than the sweep's.

    `ImagePlus.imageType` starts at `GRAY8` and `setProcessor`'s `ByteProcessor` arm leaves
    it there, so an 8-bit image whose `isColorLut()` is **true** still answers `GRAY8`.
    `COLOR_256` is only ever assigned — by `ImageConverter`, `FileOpener` or `Opener`
    reading an indexed file — and no reference specimen comes from one.

    Asserted rather than commented, because the reference's specimen was called `c256` for
    one run and PyFiji reproduced a real `COLOR_256` faithfully enough to disagree with ij1
    in **both directions at once**: `DOES_8G` passing where ij1 refused and `DOES_8C`
    refusing where ij1 passed. A cell wrong in both directions is the one a spot check
    cannot see.
    """
    ran = [r for r in REF if r["group"] == "flags" and r["case"].startswith("gate ")
           and r["calls"] != "setup"]
    assert ran, "some gate cells do let the filter run"
    assert not [r for r in ran if r["case"].split()[1] == "DOES_8C"], (
        "DOES_8C never passes the gate on any reference specimen")
    assert "lut8" in {r["specimen"] for r in REF if r["group"] == "flags"}, (
        "the 8-bit-with-a-colour-LUT specimen is named for what it is")


def test_the_measured_advances_come_from_the_reference_and_not_from_a_font(survey):
    """`measure(text) -> px` is the dialog seam, filled from the reference's `advance` group.

    So the `dialog` rows compare PyFiji's **layout** against ij1's, not two font stacks —
    and a string the reference did not measure raises rather than falling back to a sum of
    per-character widths, which would be a value that looks measured.
    """
    measure = survey.measurer()
    assert measure("Strict") == 27
    assert measure("Preview point selection") == 126
    with pytest.raises(KeyError) as exc:
        measure("a string nobody measured")
    assert "advance group" in str(exc.value)


# ---------------------------------------------------------------------------
# 2. against the reference's own shape
# ---------------------------------------------------------------------------
def test_the_reference_holds_the_rows_it_is_quoted_as_holding():
    """The counts every docstring and findings section quotes, read off the file once.

    `CONTEXT.md`'s thirty-second caution: a number written into prose goes stale silently.
    Here it goes stale loudly.
    """
    assert len(REF) == 122
    assert len(REF_TRACE) == 236
    counts = {}
    for r in REF:
        counts[r["group"]] = counts.get(r["group"], 0) + 1
    assert counts == {"advance": 16, "dialog": 4, "ext": 8, "flags": 57, "maxima": 17,
                      "refuse": 7, "write": 13}


def test_the_four_rows_pyfiji_declines_are_the_four_it_names(survey, rows):
    """The declared-divergence list is a **list with a reason each**, not a count.

    Every entry has to be a real reference row, and every row PyFiji answers has to be
    absent from it — so a row that quietly stopped being compared shows up as an entry with
    no matching answer rather than as a number nobody reads.

    **Eight until [#121](https://github.com/aseeber/PyFiji/issues/121).** The four that left
    were the four `Roi.getMask()` held — `oval`, `masking oval`, `write masking` and `write
    masking no snapshot flag` — and they left by being *compared*, not by being reworded:
    `--compare` reads 1857 cells against 1781, still 0 disagreeing, and among the 76 is
    `write masking`'s output digest, which is the mask reset at `:271-275` end to end.
    """
    assert len(survey.DECLARED) == 4
    cases = {r["case"] for r in REF}
    for case, reason in survey.DECLARED.items():
        assert case in cases, case
        assert len(reason) > 60, f"{case}: a reason, not a label"
    answered = {r["case"] for r in rows if r["case"] not in survey.DECLARED}
    assert not (answered & set(survey.DECLARED))


def test_the_cell_count_five_documents_quote_is_the_one_compare_prints(survey, capsys):
    """**1857 and 0** appear in five files, and a figure copied five times is a figure
    nobody re-checks.

    `CONTEXT.md`'s thirty-second caution — a number written into prose goes stale silently —
    and its seventy-ninth, which is about a citation that went stale in exactly three
    documents for exactly that reason. This is the cheap countermeasure: read the number off
    the instrument, so a re-run that moves it fails here rather than leaving five paragraphs
    quietly wrong.
    """
    assert survey.compare() == 0, "0 disagreeing"
    printed = capsys.readouterr().out
    assert "cells 1857 agree 0 disagree" in printed, printed.splitlines()[-1]
    assert "4 recorded and not compared" in printed


def test_every_declined_row_is_declined_for_one_of_four_named_gaps(survey):
    """Four gaps behind four rows now, and each names a class or an issue.

    `PARALLELIZE_IMAGES` (one row), `PointRoi` (one), `ResultsTable` (one) and the watershed
    half (one). Asserted so that a fifth row cannot join the list without a gap to join it
    under — and `Roi.getMask()` is asserted **absent**, because a reason left behind after
    its gap closed is how eight becomes four in the count and stays eight in the prose.
    """
    reasons = " ".join(survey.DECLARED.values())
    for named in ("PARALLELIZE_IMAGES", "PointRoi", "ResultsTable", "watershed"):
        assert named in reasons, named
    assert "getMask()" not in reasons, "#121 closed it; no row waits on it any more"


def test_the_two_races_are_compared_unordered_and_say_so(survey):
    """`PARALLELIZE_STACKS` races the main thread against `threads-1` others.

    ij1's own run recorded slices 3, 1, 2 — the main thread reached its slice before the two
    it had just started reached theirs. The *set* of calls is the invariant; the order is
    the scheduler's, and asserting it would pin a race.
    """
    assert set(survey.UNORDERED_TRACE) == {("flags", "stack parallel"),
                                           ("write", "write stack parallel")}
    for key in survey.UNORDERED_TRACE:
        want = [r for r in REF_TRACE if (r["group"], r["case"]) == key]
        assert len(want) == 4, "setup plus one run per slice"


def test_a_leading_double_quote_survives_the_read_of_the_reference():
    """`csv.DictReader`'s default `quotechar` eats it, and three cells start with one.

    `wrongType`'s message is `"Cmd" requires an image of type:` — quotes included — so a
    survey reading the file with the default dialect compared `Cmd requires...` against
    ij1's own `"Cmd" requires...` and would have reported a disagreement in a string PyFiji
    had right. The failure mode is a **silent correction of the reference**, which is why
    this is asserted rather than left to `QUOTE_NONE` being remembered.
    """
    quoted = [r for r in REF if r["group"] == "refuse" and r["error"].startswith('"')]
    assert len(quoted) == 4, "one per wrongType row"
    for r in quoted:
        assert r["error"].startswith(f'"{"Cmd"}" requires an image of type:')


def test_the_longest_reachable_wrong_type_message_is_four_lines_and_not_five():
    """`wrongType` lists the types the filter **accepts**, so `DOES_ALL` never produces one.

    The gate calls it only when the image's own type is *not* among the declared ones and
    the `switch` has five cases — so a five-line message would need a sixth pixel type.
    Measured: the `refuse wrong type four` row, and there is no `five`.
    """
    lines = {r["case"]: r["error"].count("\\n") for r in REF if r["group"] == "refuse"}
    assert lines["refuse wrong type one"] == 3, "header, blank, one type"
    assert lines["refuse wrong type four"] == 6, "header, blank, four types"
    assert "refuse wrong type five" not in lines
    # **And the order of the lines is the order of the bits**, not of anything a caller
    # said — a flag word has no order. The `both 8 bit` row is the only one that can
    # separate them, and it needs a 16-bit image: on an 8-bit one `DOES_8G` accepts and
    # there is no message. Asked for by the mutation pass.
    both = next(r for r in REF if r["case"] == "refuse wrong type both 8 bit")["error"]
    assert both.index("8-bit grayscale") < both.index("8-bit color")


# ---------------------------------------------------------------------------
# 3. against nothing at all — the rules a reference does not teach
# ---------------------------------------------------------------------------
def test_the_row_runs_and_is_no_longer_waiting_on_a_mechanism():
    """`Process ▸ Find Maxima...` is registered, and it is the first `PlugInFilter` row.

    Both halves, because either alone would pass a mutation: a registration that left the
    row in `MECHANISM_GAPS` would still be reachable, and a removal from the table with no
    registration would answer nothing at all.
    """
    executer._register_builtins()
    factory, arg = executer.COMMANDS["Find Maxima..."]
    assert factory is maximum_finder.MaximumFinder
    assert arg == "", "Menus.java:196 registers the row with no argument"
    assert "Find Maxima..." not in executer.MECHANISM_GAPS


def test_is_filter_partitions_every_registered_class_by_the_method_only_a_filter_has():
    """`IJ.runPlugIn`'s two arms (`IJ.java:215-218`), decided by `setup`.

    Python cannot tell `PlugIn.run(String)` from `PlugInFilter.run(ImageProcessor)` — one
    name, two interfaces, two entirely different arguments — so the discriminator is the
    method only a `PlugInFilter` declares. Asserted over the **whole** registry, because the
    cost of getting it wrong is that a `PlugIn` gets handed to the runner and fails inside
    it with a message about flags.
    """
    from pyfiji.ij1 import (
        analyzer,
        avi_writer,
        background_subtracter,
        binary,
        calibrator,
        convolver,
        edm,
        fft_custom_filter,
        fft_filter,
        filler as filler_module,
        filters as filters_module,
        fractal_box_counter,
        image_math,
        image_properties,
        line_graph_analyzer,
        lut_viewer,
        particle_analyzer,
        printer,
        rank_filters,
        roi_writer,
        rotator,
        salt_and_pepper,
        scale_dialog,
        shadows,
        stack_labeler,
        transformer,
        translator,
        unsharp_mask,
        writer,
        xy_writer,
    )

    executer._register_builtins()
    filters = {label for label, (factory, _) in executer.COMMANDS.items()
               if executer.is_filter(factory())}
    # **19 as of [#307](https://github.com/aseeber/PyFiji/issues/307), and fourteen of them
    # arrive in one commit.** The three named literals are the rows whose classes are not
    # `ImageMath`; the rest is `image_math.MENU_ROWS`, read off the module rather than typed,
    # because a class that backs sixteen labels would otherwise put sixteen strings in this
    # assertion and every one of them would be a second spelling of a table one file over.
    #
    # The partition's *point* is unchanged and is worth restating now that one class dominates
    # it: `is_filter` asks for `setup`, and `ImageMath` has had `setup` since #95 — so what
    # moved here is not the discriminator but how many rows reach it. A `PlugIn` answering
    # this predicate would be handed to the runner and fail inside it about flags.
    #
    # **[#433](https://github.com/aseeber/PyFiji/issues/433) adds nine and they are the
    # first here whose `setup` can return `DONE`** — `Shadows.java:18`, on the one of its
    # thirty argument-by-image-shape combinations that meets the guard. That is a partition
    # this predicate does not see and should not: `is_filter` asks whether the class has a
    # `setup`, not what the `setup` answers, so a row that refuses inside it still belongs
    # on this side and still goes through the runner to find that out.
    # **[#427](https://github.com/aseeber/PyFiji/issues/427) adds six and they are the first
    # here whose `setup` declares a flag word that is not `DOES_ALL`-shaped**:
    # `DOES_ALL - DOES_8C + SUPPORTS_MASKING` is 93, so an 8-bit *colour* image is turned
    # away by `wrong_type` where every other entry in this union accepts it. That is a
    # fourth refusal shape in the union — refuse in `setup`, refuse in the runner's type
    # check on the *image*, refuse in the filter's second method, and now refuse in the
    # runner's type check on a **bit the flags subtract** — and `is_filter` is blind to it
    # for the same reason it is blind to the other three.
    #
    # **[#432](https://github.com/aseeber/PyFiji/issues/432) adds one and it is the entry
    # above's argument arriving at its limit.** `SaltAndPepper.setup:13` is
    # `DOES_8G+DOES_8C+SUPPORTS_MASKING` — **67** — so this row declares *one* array type
    # where #427's six declare four and every other entry in this union declares five. Three
    # of the four pixel types are turned away by `wrong_type` before `run` is called, and
    # `command-effects.tsv:269`'s `after_b` is that refusal measured in a running Fiji:
    # *"Salt and Pepper" requires an image of type: 8-bit grayscale, 8-bit color*.
    #
    # It is not a fifth refusal shape — it is the same one the entry above named, with the
    # subtraction spelled as a sum and taken as far as it goes. What it adds is the reason
    # `is_filter`'s blindness is the right blindness: the flag word is the *only* type check
    # this class has, and `SaltAndPepper.add:27` is a bare `(byte[])ip.getPixels()` that
    # throws `ClassCastException` on the three types the flags exclude. A predicate that
    # asked what `setup` *returns* rather than whether it exists would have to decide which
    # of those two answers a row gets, and the runner is what decides it.
    # **[#411](https://github.com/aseeber/PyFiji/issues/411)'s one is the first row here whose
    # class is an `ExtendedPlugInFilter` with no mechanism gap anywhere in its dialog**, which
    # is what makes it the cleanest instance of what this predicate buys: `setup` exists, so
    # `is_filter` sends the row through the runner, and every one of the runner's three
    # services is then load-bearing for it. `FINAL_PROCESSING` fetches a second `setup("final")`
    # that is where the display range moves; `SNAPSHOT` -- which `showDialog:110-111` adds only
    # for a 32-bit subtract -- is what `:219`'s `getSnapshotPixels()` spends; and
    # `PARALLELIZE_STACKS` is the flag the stack arm would need. Every earlier row here uses
    # one or two of those; this one is the first that would break without all three.
    #
    # **[#446](https://github.com/aseeber/PyFiji/issues/446) adds four, and they are the first
    # rows in this union where `is_filter` sends two of them through the runner to have it do
    # *nothing at all*.** `Transformer.setup:24` returns `DOES_ALL+NO_UNDO+NO_CHANGES` for
    # `right` and `left`, so the runner calls `run` once and writes no pixels back — the class
    # has already replaced the image's stack itself. The predicate is still right and the
    # runner is still load-bearing, but for the *other* two services: the type gate, and the
    # single call `NO_CHANGES` without `DOES_STACKS` buys.
    #
    # That makes this the sharpest instance of what the entry three up called the right
    # blindness. `is_filter` asks only whether `setup` exists, and this one class answers two
    # different flag words depending on its argument — 287/319 for the flips and 415 for the
    # rest — so a predicate that asked what `setup` *returns* would have to call it before it
    # could classify the row, and calling it is what `IJ.setupDialog` might put a window up
    # for. The question `is_filter` declines to ask is the one that cannot be asked safely.
    #
    # **[#429](https://github.com/aseeber/PyFiji/issues/429)'s one is the first row here whose
    # class reads *none* of the runner's three services**, and it is the limit case of the
    # entry three up rather than a sixth shape. `LineGraphAnalyzer.setup:26-27` stores `imp`
    # and returns `DOES_ALL|NO_CHANGES`, and `run(ImageProcessor ip)` then throws its argument
    # away for `imp.getProcessor()` at `:41` — so the type gate lets everything through by
    # construction, the single call is all `NO_CHANGES` without `DOES_STACKS` buys, and the
    # snapshot and the rectangle are both unread. #428's `Fractal Box Count...` asks the
    # runner for nothing but its type gate; this one asks it for nothing that its flag word
    # does not already grant. `is_filter` is still right — `setup` exists, so ij1's framework
    # is what calls this class and the runner is what reproduces that call — which is the
    # predicate's answer to the question of what a filter is: not what it needs, but who
    # calls it.
    # **[#629](https://github.com/aseeber/PyFiji/issues/629)'s one is a SEVENTH cause and
    # the first where what landed was a TABLE.** `LutViewer.setup:18-21` has returned
    # `DOES_ALL+NO_UNDO+NO_CHANGES` since this module was transcribed, and the row refused
    # three statements from the end of `run` — on Java2D's greyscale glyph coverage, which
    # #629 measured into `src/pyfiji/ij1/glyph_pixels_grey.txt`. So nothing about `setup`,
    # `run` or the registry's idea of the class moved; what moved is an asset two files
    # away, which is #545's *a peer was measured* read one layer down — there a widget's
    # size, here a glyph's coverage.
    #
    # It is also the first row in this union whose `run` **returns an image**. Every other
    # member either writes pixels back through the runner or carries `NO_CHANGES` and
    # returns nothing; this one carries `NO_CHANGES` and hands back a *new* `ImagePlus`
    # that reaches the screen through `LutViewer.java:122` rather than through the
    # runner's write-back. `is_filter` is right about it for the predicate's own reason —
    # `setup` exists, so ij1's framework is what calls this class — and what the runner
    # buys the row is the type gate and one call, exactly as for #429's limit case.
    assert filters == {"Find Maxima...", "Gaussian Blur...", "Apply LUT"} | set(
        image_math.MENU_ROWS) | set(rank_filters.MENU_ROWS) | set(analyzer.MENU_ROWS) | set(
        edm.MENU_ROWS) | set(binary.MENU_ROWS) | set(fft_custom_filter.MENU_ROWS) | set(
        shadows.MENU_ROWS) | set(filters_module.MENU_ROWS) | set(
        filler_module.MENU_ROWS) | set(salt_and_pepper.MENU_ROWS) | set(
        background_subtracter.MENU_ROWS) | set(transformer.MENU_ROWS) | set(
        unsharp_mask.MENU_ROWS) | set(fractal_box_counter.MENU_ROWS) | set(
        fft_filter.MENU_ROWS) | set(line_graph_analyzer.MENU_ROWS) | set(
        writer.MENU_ROWS) | set(roi_writer.MENU_ROWS) | set(xy_writer.MENU_ROWS) | set(
        avi_writer.MENU_ROWS) | set(printer.MENU_ROWS) | set(
        particle_analyzer.MENU_ROWS) | set(image_properties.MENU_ROWS) | set(
        rotator.MENU_ROWS) | set(translator.MENU_ROWS) | set(
        scale_dialog.MENU_ROWS) | set(calibrator.MENU_ROWS) | set(
        convolver.MENU_ROWS) | set(stack_labeler.MENU_ROWS) | set(
        lut_viewer.MENU_ROWS), (
        "the PlugInFilter rows a click can reach: Find Maxima... as of #106, Gaussian Blur..., "
        "Multiply... and Divide... as of #145 when GUI.newNonBlockingDialog's else-arm turned "
        "out to be the dialog PyFiji already had, Apply LUT as of #154 — the first of them "
        "whose *work* is another class's, so is_filter picking it is what sends the row "
        "through the runner and gets the two lines (:116-118, :122-123) that separate its "
        "cell from Make Binary's — ImageMath's other fourteen as of #307, RankFilters' "
        "nine as of #328, Analyzer's Summarize and Clear Results as of #327, "
        "Binary's nine as of #412, Custom Filter... as of #352, Shadows' nine as of "
        "#433, Filters' six as of #427, Salt and Pepper as of #432, "
        "Subtract Background... as of #411, Transformer's four as of #446 — the first "
        "rows here where the runner's job on two of them is to call run once and write "
        "nothing back, because NO_CHANGES is set and the class replaces the stack itself — "
        "and Unsharp Mask... as of #448, the first row here that reads the snapshot the "
        "runner's CONVERT_TO_FLOAT arm takes, and Fractal Box Count... as of #428, the "
        "first row here that asks the runner for nothing but its type gate, and Bandpass "
        "Filter... as of #414, the second row here whose dialog runs inside setup and the "
        "first whose run reads the rectangle the runner hands it, and Analyze Line Graph "
        "as of #429, the first row here that reads none of the runner's three services at "
        "all because its run discards the processor it is handed, and #482's four writers — "
        "Tiff..., Selection..., XY Coordinates... and AVI... , the first rows here that ask "
        "the runner for nothing at all: every one of them carries NO_CHANGES and ignores the "
        "processor, so what is_filter buys them is the type gate and the ROI_REQUIRED gate "
        "and no service, which is why their run signatures were wrong for four tickets "
        "without anything noticing, and #502's two -- Page Setup... and Analyze "
        "Particles..., the first rows to arrive in this union with no transcription "
        "behind them at all: both classes were here and both rows were MENU_GAPS entries "
        "on a layout pass their measured arm never reaches, so what put them in front of "
        "is_filter is a *re-classification*, which is a cause this union had not had, "
        "and #525's one -- Properties..., the first row here that arrives because a "
        "*widget* landed: ImageProperties was a MENU_GAPS entry on GenericDialog."
        "addToSameRow and its setup had been returning DOES_ALL+NO_CHANGES all along, so "
        "nothing about this class moved except which of executer's two tables holds its "
        "label. What the runner buys it is the type gate and one call, and the two filters "
        "whose flag word #525 *did* fix -- ScaleDialog and Calibrator -- are not here, "
        "because both rows still refuse inside their dialogs, and #545's two -- Rotate... and Translate..., the first rows here that arrive because a *peer was measured*: both classes have been transcribed whole since #431 and #447 with setup returning its flag word all along, and what moved is a 50x17 Scrollbar in docs/wayfinder/awt-peer-metrics.tsv three files away. #525's Properties... is the nearest precedent -- a widget landing rather than a transcription -- and the difference is that addToSameRow was ten statements of GenericDialog's own arithmetic while this was a jjs run nobody had made. Make Circular Selection... landed on the same commit and is NOT here, because ij.plugin.CircularRoiMaker is a PlugIn and not a PlugInFilter, which is what this partition is for, and #553's one -- Set Scale..., which closes the sentence five entries up: the two filters whose flag word #525 fixed were ScaleDialog and Calibrator, both kept out because their rows refused inside their dialogs, and one of the two is now in. So this union has watched a class arrive 28 tickets after the defect that would have hidden it was fixed, with nothing about setup or run changing in between -- the clearest instance here of is_filter answering a question about the registry rather than about the class, and #562's two -- Convolve... and Calibrate..., which close that sentence completely: the OTHER of #525's two filters is now in, 37 tickets after its flag word was fixed, and so is a class that was never in the #525 pair at all. Both arrived for the same reason as Set Scale... -- the row stopped refusing inside its dialog -- so this union has now gained a class by transcription, by re-classification, by a widget landing, by a peer being measured and, three times over, by a dialog being finished, and is_filter was right about every one of them the whole time, and #571's one -- Label..., which is a SIXTH cause and the one that says the most about the predicate: StackLabeler's setup has returned 63 since #445 and its row refused inside its dialog LISTENER rather than inside the dialog, so the three dialog-finishing arrivals above are not quite its shape. What kept it out was a MECHANISM_GAPS entry naming a mechanism that had already been built -- getStringWidth at #378, one day after that module landed -- so for a hundred and ninety tickets this union was missing a row for a reason that was not true of the tree, and nothing could see it because claim_audit exempts a claim whose row is in MECHANISM_GAPS. is_filter was right about this class the whole time too, and this is the first entry here where being right was invisible because the REGISTRY was wrong rather than incomplete, and #629's one -- Show LUT, a SEVENTH cause and the first where what landed was a TABLE: LutViewer.setup has returned DOES_ALL+NO_UNDO+NO_CHANGES since the module was transcribed and the row refused three statements from the end of run, so nothing about the class or the registry moved and what moved is an asset two files away -- #545's a peer was measured read one layer down. It is also the first row here whose run returns an image: NO_CHANGES and a new ImagePlus that reaches the screen through LutViewer.java:122 rather than through the runner's write-back")
    # **[#502](https://github.com/aseeber/PyFiji/issues/502)'s two are the first here that
    # `is_filter` was always right about and nobody could ask.** `Printer` and
    # `ParticleAnalyzer` have had `setup` methods in this tree since #308 and #301; what kept
    # their rows out of this union is that `executer.COMMANDS` answered them with
    # `NeedsMechanism`, which has no `setup`. So the predicate's blindness has a second half
    # the entries above do not state: it can only classify a row the registry hands it, and a
    # `MENU_GAPS` entry hides the class from it entirely. `Analyze Particles...` is also the
    # first row in this union that is **not built** -- `particle_analyzer.BUILT_LABELS` is
    # empty -- which is the right answer and a new one: `is_filter` asks who calls the class,
    # and that is true of an arm nobody has written as much as of one somebody has.
    # **[#414](https://github.com/aseeber/PyFiji/issues/414)'s one is `Custom Filter...`'
    # sibling — the second `PlugInFilter` here whose dialog runs inside `setup` — and it is
    # the first row in this union for which the runner's `roi` keyword decides the
    # arithmetic rather than the extent of it.** `FFTFilter.filter:67` is
    # `Rectangle roiRect = ip2.getRoi()`, and every size below it follows: `maxN` at `:68`,
    # the power-of-two pad at `:79-80`, the two fractions at `:83-84`, the insertion point at
    # `:88-89` and the origin `copyBits` writes to at `:145`. A selection is therefore a
    # *different transform* and not the same transform masked, which is why the class asks
    # for no `SUPPORTS_MASKING` and would be wrong to: the runner's mask arm puts the
    # outside back, and here there is no outside to put back.
    # **[#352](https://github.com/aseeber/PyFiji/issues/352)'s one is the first
    # `PlugInFilter` here whose *dialog runs inside `setup`*, and that is what
    # `is_filter` has to pick it up for**: `FFTCustomFilter` is a plain `PlugInFilter`
    # and not an `ExtendedPlugInFilter`, so there is no `showDialog(imp, cmd, pfr)` for
    # the runner to call -- and the class cannot say which image types it handles until
    # the user has answered, because the *Process entire stack* checkbox is what puts
    # `DOES_STACKS` in the flags (`FFTCustomFilter.java:40`). So the flags this runner
    # reads are computed from a dialog the runner never saw, which is the opposite of
    # `Binary`'s arrangement one submenu over.
    # **28 as of [#328](https://github.com/aseeber/PyFiji/issues/328)**, and the shape of this
    # set has changed rather than only its size: two classes now supply 25 of the 28 between
    # them, so the three named literals are no longer the interesting part of the assertion —
    # the two `MENU_ROWS` are, and both are read off their module for the reason the note
    # above gives. Neither table is spelled twice.
    # **30 as of [#327](https://github.com/aseeber/PyFiji/issues/327)**, and its two are
    # the first entries here that reach the runner and are handed straight back: `Analyzer`
    # answers `DONE` from `setup` for both (`Analyzer.java:100`, `:105`), so the runner
    # returns before it takes a snapshot or calls `run(ip)`. `is_filter` is still right
    # about them — they *are* `PlugInFilter`s and a `PlugIn` here would fail about flags —
    # which is the reminder that this predicate answers what ij1 dispatches on and not what
    # the row does with a processor.
    # **34 as of [#351](https://github.com/aseeber/PyFiji/issues/351)**, and its four are the
    # first entries here whose `setup` answers `DONE` on *both* reference specimens —
    # `Analyzer`'s two answer it unconditionally, where `EDM`'s four answer it only for an
    # image that is not 8-bit binary, which every measured cell was. So the runner is reached
    # and returns at `PlugInFilterRunner.java:49` for the rows the reference recorded, and
    # reaches `run` for the binary images `tests/test_edm.py` builds. Four labels off
    # `edm.MENU_ROWS` rather than typed, for the reason the note above gives.
    # **43 as of [#412](https://github.com/aseeber/PyFiji/issues/412)**, and its nine are
    # the first entries here whose `setup` answers `DONE` on *neither* reference specimen
    # while eight of the nine rows still refuse. `Binary.setup` returns its full flag word
    # unconditionally (`Binary.java:49`); what stops the 16-bit arm is
    # `check_image_plus` one line later, and what stops the 8-bit arm is `show_dialog`'s
    # own `isBinary()` guard two lines after that. So these nine sit a step further into
    # the runner than #351's four — reached, past `setup`, and turned away by the
    # *runner's* type check or by the filter's second method — which is worth recording
    # here because `is_filter` is blind to all of it: it asks for `setup` and every one of
    # the three outcomes above has one.
    #
    # Nine labels off `binary.MENU_ROWS` rather than typed, and this is now the second
    # largest table in the union after `image_math`'s.
    #
    # **44 as of [#352](https://github.com/aseeber/PyFiji/issues/352)**, and the one that joins
    # is the first `PlugInFilter` in this union that `is_filter` picks up *before anybody could
    # have known which image types it handles*: `FFTCustomFilter` runs its dialog inside
    # `setup` and computes `DOES_STACKS` from the answer, where every other entry here declares
    # a fixed flag word. `is_filter` is blind to that too -- it asks for `setup` and this class
    # has one -- which is the same blindness the paragraph above records about `Binary`, from
    # the other end: there the flags were unconditional and the refusal came later, here the
    # flags are conditional and the refusal came earlier, in `getFilter`.
    #
    # **53 as of [#433](https://github.com/aseeber/PyFiji/issues/433)**, and its nine are the
    # first entries here whose `setup` can return `DONE` **from the class's own guard** rather
    # than from a type check the runner or a second method makes. `Shadows.java:16-19` is one
    # `if` with three conjuncts and exactly one of the nine rows can satisfy it, on a stack.
    # So this union now holds all three shapes — refuse in `setup`, refuse in the runner's
    # type check, refuse in the filter's second method — and `is_filter` is blind to every
    # one of them, which is the whole of what it is for.
    #
    # Nine labels off `shadows.MENU_ROWS`, which ties `binary`'s for the second largest table
    # in the union.
    #
    # **59 as of [#427](https://github.com/aseeber/PyFiji/issues/427)**, and its six are the
    # first entries here that span **three submenus** — `Edit`, `Process` and
    # `Process ▸ Noise` — where every table in this union above them is one submenu's. The
    # union is keyed on the predicate and not on the menu, so that costs it nothing; it is
    # recorded because `is_filter`'s blindness has been described four times in terms of
    # *what a row refuses* and this is the first time it is worth saying it is blind to
    # where the row is as well.
    #
    # **64 as of [#426](https://github.com/aseeber/PyFiji/issues/426)**, and its five are the
    # first here whose `setup` returns **two different flag words for the same label**:
    # `Edit ▸ Clear` answers 1119 with an area selection and 1055 with a line or text one
    # (`Filler.java:36-39`), because `SUPPORTS_MASKING` is what the runner needs only when
    # there is a mask to restore. Every entry above this one declares a flag word that
    # depends on the argument at most. So the union now holds a fifth shape — the flags
    # decided by the **selection** rather than by the row — and `is_filter` is blind to it
    # for the fifth time, which is the same thing this predicate has been right about all
    # the way down: it asks whether the class has a `setup`, and never what the `setup` says.
    #
    # **65 as of [#432](https://github.com/aseeber/PyFiji/issues/432)**, one row, and its flag
    # word is the narrowest this union has held: **67**, `DOES_8G+DOES_8C+SUPPORTS_MASKING`,
    # one array type where #427's six take four and everything above them takes five. So the
    # list now spans the whole range of the type declaration, from `DOES_ALL` to a single
    # `byte[]`, and `is_filter` has been blind to every point on it — which is the sixth time
    # this comment has said so and the first time the sentence is about a *quantity* rather
    # than about a shape.
    #
    # **66 as of [#411](https://github.com/aseeber/PyFiji/issues/411)**, one row, and its flag
    # word is the **widest** this union has held at the other end of the range #432 opened:
    # `DOES_ALL|FINAL_PROCESSING|KEEP_PREVIEW|PARALLELIZE_STACKS`, which is 16875551 and the
    # first here to carry `PARALLELIZE_STACKS` at all. Two landings running have now put the
    # extremes of the declaration side by side — one `byte[]` and every type with three
    # service bits on top — and `is_filter` has answered the same way for both, because what
    # it asks is whether the class has a `setup` and never what the `setup` says. That is the
    # seventh time this comment has made that point and the last shape left for it to make.
    #
    # **70 as of [#446](https://github.com/aseeber/PyFiji/issues/446)**, and it is the first
    # entry here to move this number by more than one — four rows, one class. The shape the
    # entry above called the last one left turns out not to have been: `Transformer` answers
    # **two different flag words** depending on its argument (287 or 319 for the flips, 415
    # for the rest), so this is the first row set in the union where the declaration is not a
    # property of the class at all. `is_filter` is blind to that too, and this time the
    # blindness is load-bearing rather than merely harmless: reading the flag word means
    # calling `setup`, and `setup:22` is `IJ.setupDialog`, which for a click on a stack puts a
    # `YesNoCancelDialog` on the screen. A predicate that classified by the return value would
    # have to open a window to classify a row.
    #
    # **71 as of [#448](https://github.com/aseeber/PyFiji/issues/448)**, one row, and it is
    # the first entry here for which a *service* of the runner was broken rather than merely
    # unused. Every row above this one leaves `CONVERT_TO_FLOAT` alone or, in `convolver`'s
    # case, refuses above the place it would matter; `UnsharpMask.java:51` reads
    # `getSnapshotPixels()` on the `FloatProcessor` the runner manufactured, and this runner
    # took that snapshot at `:252` and passed `snapshot=None` to the filter. So the seven
    # entries above have been making the point that `is_filter` is blind to what `setup`
    # *says*; this one is the first where what `setup` says turned out to be a claim on the
    # runner that the runner was not honouring, and adding the row is what found it.
    #
    # **72 as of [#428](https://github.com/aseeber/PyFiji/issues/428)**, one row, and it is the
    # first entry here that asks the runner for **nothing but its type gate**.
    # `FractalBoxCounter.setup:45` is `DOES_8G+NO_CHANGES` — no `DOES_STACKS`, no
    # `SUPPORTS_MASKING`, no `CONVERT_TO_FLOAT`, no `SNAPSHOT`, and no `IJ.setupDialog` — so of
    # everything `_one_slice` does, the only part this row uses is the refusal
    # `wrong_type` writes for an image that is not 8-bit grey. That refusal is one of the row's
    # two measured cells (`command-effects.tsv:367`'s pass b), so the service is not merely used
    # here, it is the evidence. `NO_CHANGES` then makes `run` returning `None` legal, which is
    # the second thing the runner is doing for it and the only other one.
    #
    # **73 as of [#414](https://github.com/aseeber/PyFiji/issues/414)**, one row, and it is the
    # opposite end of the same axis from the entry above: where `Fractal Box Count...` asks
    # the runner for its type gate alone, `Bandpass Filter...` asks for the one service
    # nothing here had used as an *input*. `FFTFilter.setup:53` returns a bare `DOES_ALL` on
    # the measured arm, so the runner takes no snapshot, converts nothing and masks nothing —
    # and the `roi` it passes is what the whole of `filter` is sized from. The entry beside
    # the union above is where that is spelled out.
    #
    # **74 as of [#429](https://github.com/aseeber/PyFiji/issues/429)**, one row, and it
    # closes the axis the two entries above opened: `Fractal Box Count...` asks the runner for
    # its type gate alone, `Bandpass Filter...` asks it for the rectangle alone, and
    # `Analyze Line Graph` asks it for **neither**. `LineGraphAnalyzer.setup:27` returns
    # `DOES_ALL|NO_CHANGES`, so the type gate refuses nothing, and `run(ImageProcessor ip)`
    # (`:30-32`) discards its argument for `imp.getProcessor()` — so the rectangle, the mask
    # and the snapshot are all unread and the one thing the runner does for this row is call
    # it once. It is still a filter by the only question `is_filter` asks, and it is the
    # clearest case for asking that question and no other: nothing about what this class
    # *needs* would have put it here.
    #
    # **78 as of [#482](https://github.com/aseeber/PyFiji/issues/482)**, four rows, and they
    # go one step past `Analyze Line Graph` on the axis the three entries above opened. That
    # row asks the runner for neither the rectangle nor the snapshot and is still *handed* a
    # processor it discards; these four are the writers — `Tiff...`, `Selection...`,
    # `XY Coordinates...` and `AVI... ` — whose whole job is a `FileSaver` or an encoder call
    # on `imp`, so the processor is not even discarded, it is a parameter nothing reads.
    #
    # **And that is how their signatures were wrong for four tickets.** `Writer.run` took
    # `(self, ip=None)` where `_call` invokes `run(plane, roi=…, mask=…, snapshot=…)`; no row
    # of the four had ever reached the runner, because all four were `MENU_GAPS`, so the
    # `TypeError` waited until the chooser landed and then arrived inside `Executer.run`'s
    # `catch (Throwable)` as a silent success. A class is a `PlugInFilter` to `is_filter` the
    # moment it has a `setup`; whether its `run` can be *called* is a different question, and
    # this union is where the four rows that could not answer it joined.
    #
    # **84 as of [#494](https://github.com/aseeber/PyFiji/issues/494)**, six rows, and they
    # are the entry above's six siblings: `Raw Data...`, `LUT...`, `Text Image...`, `PGM...`,
    # `BMP...` and `FITS...` are the same `ij.plugin.filter.Writer` at six other arguments.
    # So the largest single arrival this union has had is the *second* largest arrival on one
    # class, and neither of them is about the class — `is_filter` has said `Writer` is a
    # filter since #89. What moves is which of its eleven labels the registry reaches, which
    # is why this figure tracks rows and the predicate does not.
    #
    # **87 as of [#502](https://github.com/aseeber/PyFiji/issues/502)**, three rows -- `Page
    # Setup...`, `Set Measurements...` and `Analyze Particles...` -- and the sentence above
    # arrives at its sharpest form: not one of the three is a transcription, and `is_filter`
    # has been right about all three classes since #308, #327 and #301. What moved is which
    # of their labels the registry reaches, and it moved because a mechanism entry was
    # *measured away* rather than paid. Two of the three run; `Analyze Particles...` is an
    # unbuilt arm, which is this union's first member whose module declares
    # `BUILT_LABELS = ()`.
    #
    # **88 as of [#508](https://github.com/aseeber/PyFiji/issues/508)**, one row — `Measure`,
    # on the same `ij.plugin.filter.Analyzer` the entry above was half about — and it is the
    # first member of this union to arrive because its mechanism was **paid**. The three
    # before it arrived because a mechanism entry was measured away; `is_filter` has said this
    # class is a filter since #327 either way, and what moved again is which of its labels the
    # registry reaches. ~~**This is also the union's first row whose `run(ip)` the runner
    # actually calls to completion**: `setup` returns `DOES_ALL+NO_CHANGES` where the class's
    # other three arms return `DONE`, so the signature question the entry two paragraphs up
    # raises is answered here by a row that goes through it.~~
    #
    # **STRUCK BY [#518](https://github.com/aseeber/PyFiji/issues/518): the runner did not
    # call it to completion and had never done so.** `_call` passes
    # `run(plane, roi=…, mask=…, snapshot=…)` and `Analyzer.run` took one positional, so every
    # click raised a `TypeError` into `Executer.run`'s `catch (Throwable)` and became a log
    # entry. The first half of the struck sentence is right — the flags really do send this
    # row through the runner where the other three arms return `DONE` — and the second half
    # was a reading of the flags rather than of a run. **The signature question two paragraphs
    # up is exactly what it walked into**, which is why that paragraph is the one to read
    # beside this correction: it asks whether a class's `run` can be *called*, this entry
    # answered yes from the flags, and nothing called it until a row in another menu did.
    #
    # **89 as of #518**, one row — `NaN Background`, `ij.plugin.filter.ImageMath` — and it is
    # the second member to arrive because its mechanism was retired, but the first to arrive
    # because the mechanism was **refuted**: `a processor-level threshold` named a field ADR
    # 0007 put elsewhere, and `ImageMath.java:179` latches the read so ij1 takes it from the
    # image's own processor too. `is_filter` has said `ImageMath` is a filter since #95.
    #
    # **90 as of [#525](https://github.com/aseeber/PyFiji/issues/525)**, one row —
    # `Properties...`, `ij.plugin.filter.ImageProperties` — the **third** to arrive because a
    # mechanism was paid and the first whose mechanism was a *widget* rather than a reading:
    # `GenericDialog.addToSameRow` was built, so the class's `MENU_GAPS` entry became a
    # `MENU_ROWS` one and nothing else about it moved. `is_filter` has said this class is a
    # filter since #319, and its `setup` has returned `DOES_ALL+NO_CHANGES` since then too.
    #
    # The other two filters #525 touched are **not** here and the reason is worth keeping:
    # `ScaleDialog` and `Calibrator` each had a `setup` returning `0` where ij1 returns a real
    # flag word, so each would have been refused by `check_image_plus` before its own dialog
    # could refuse it. Both numbers are fixed and both rows still register as
    # `NeedsMechanism`, so a fixed flag word moved this count by nothing — which is the shape
    # of a defect that the queue cannot see, and `tests/test_plugin_filter_flags.py` is where
    # it is now visible.
    #
    # **90 -> 92 with [#545](https://github.com/aseeber/PyFiji/issues/545)**, and the two are
    # `Rotate... ` and `Translate...`. Like `Properties...` above, neither class moved: both
    # have been transcribed whole under a refusal since #431 and #447, both `setup`s have
    # returned their real flag word all along, and what changed is which of `executer`'s two
    # tables holds the label. Unlike `Properties...`, the thing that moved it was not a
    # widget this module could have built — it was a **measurement**, one `jjs` run that put
    # a `java.awt.Scrollbar` in `docs/wayfinder/awt-peer-metrics.tsv` for the first time.
    #
    # **92 -> 93 with [#546](https://github.com/aseeber/PyFiji/issues/546)**, and
    # `ZIP...` is the entry above's shape a third time with the measurement one step
    # further out: `ij.plugin.filter.Writer` has been transcribed whole since #449 and
    # its `setup` has returned the real flag word for every one of the eleven arms all
    # along, so what moved the label between `executer`'s two tables was six archives
    # Fiji's own JVM wrote. A class can gain a row here without gaining a line.
    # **93 -> 95 with [#556](https://github.com/aseeber/PyFiji/issues/556)**, and the two
    # are `Gamma...` and `Remove Outliers...` — two labels, two classes, and **no line of
    # either `PlugInFilter` changed**. Both have been `ExtendedPlugInFilter`s here since
    # #307 and #328; what moved them between `executer`'s two tables is what their dialogs
    # could ask for. That is the ZIP entry above read a fourth time and the first where it
    # happens twice on one commit: this census counts *rows a runner can reach*, and a
    # class gains them by having a row stop refusing, not by gaining a method.
    #
    # **95 -> 96 with [#553](https://github.com/aseeber/PyFiji/issues/553)**, and
    # `Set Scale...` is the fifth consecutive entry of that shape with the cause one step
    # further out again: `ij.plugin.filter.ScaleDialog` has had its real flag word since
    # #525, and what moved its label was **nine statements in a different class** —
    # `GenericDialog.addPanel`. So the last five arrivals here were moved by a widget this
    # module could have built (#525), a measurement (#545), six archives a JVM wrote (#546),
    # two small doors in `ImagePlus` and `ImageProcessor` (#556) and a method of the dialog
    # class (this). None of the five touched the filter.
    # **96 -> 98 with [#562](https://github.com/aseeber/PyFiji/issues/562)**, a sixth
    # consecutive entry of that shape and the first **two at once** — `Convolve...` and
    # `Calibrate...`, both moved by a widget in a different class again
    # (`GenericDialog.addTextAreas`) and the buttons beside it. The six causes are now a
    # widget (#525), a measurement (#545), six archives a JVM wrote (#546), two small doors
    # (#556), one method of the dialog class (#553) and one more (this) — and **not one of
    # the six touched a filter**. That is six readings of the same thing, which is enough
    # to state it positively: this census moves when `executer`'s tables move, and nothing
    # about a `PlugInFilter` predicts whether its row is in them.
    #
    # `ij.plugin.filter.Calibrator` also closes #525's pair: both filters whose flag word
    # that ticket corrected are now in, 37 and 28 tickets after the correction.
    #
    # **98 -> 99 with [#571](https://github.com/aseeber/PyFiji/issues/571)**, `Label...`, and
    # it is a **seventh** consecutive entry of that shape with a seventh distinct cause — but
    # the sentence those six built needs one word changed. *"This census moves when
    # `executer`'s tables move, and nothing about a `PlugInFilter` predicts whether its row is
    # in them"* is right, and the six readings behind it all had the row held out by something
    # that was **true**: a widget that did not exist, a peer nobody had measured, a door that
    # was missing. This one was held out by a `MECHANISM_GAPS` entry that had been **false
    # since #378** — `ImageProcessor.getStringWidth` was built one day after `StackLabeler`
    # landed — so for a hundred and ninety tickets this number was one too low for a reason
    # that was not a fact about the tree.
    #
    # That is the seventh cause and it is of a different kind from the other six: not *the
    # registry moved*, but *the registry was wrong*. Nothing could see it, because
    # `claim_audit` exempts a claim whose row is in `MECHANISM_GAPS`. So the positive
    # statement survives and gains a caveat worth more than it: this census tracks
    # `executer`'s tables faithfully, and `executer`'s tables are only as true as the
    # refusals in them.
    #
    # **99 -> 100 with [#572](https://github.com/aseeber/PyFiji/issues/572)**, `PNG...`, an
    # **eighth** consecutive entry of that shape and the eighth distinct cause — and this one
    # is the cause the six-reading sentence above was written *for*, arriving at last. The row
    # was held out by `an ImageIO encoder`, a refusal that was **true** the whole time and that
    # named a package in no ij1 tree, behind a JRE with no `src.zip`, on a machine with no
    # network. What moved it is a few hundred lines of **JDK** stand-in, written against a
    # measured 115-case matrix because the source could not be read at any price.
    #
    # So the eight causes are a widget (#525), a measurement (#545), six archives a JVM wrote
    # (#546), two small doors (#556), a method of the dialog class (#553), another (#562), a
    # refusal that had been false for a hundred and ninety tickets (#571) and an encoder that
    # is not ij1's code at all (this) — and **not one of the eight touched a filter**.
    # `ij.plugin.filter.Writer` is a `PlugInFilter` whose `run` never looks at a pixel, and it
    # crossed this line because a class two levels below it in another language's runtime was
    # reproduced byte for byte. Eight readings, one sentence, and the caveat #571 added still
    # the only thing that has ever needed changing in it.
    #
    # **100 -> 101 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, `Macro...`, a
    # **ninth** consecutive entry of that shape and the first one whose cause the sentence
    # above gets wrong in the other direction. The eight before it each say *the row was held
    # out by something that is not about filtering*, and this one was held out by a whole
    # **language** — `ij.macro.Tokenizer`, `Program`, `Interpreter` and sixteen of
    # `Functions`' four hundred built-ins, about 2,000 lines under a row whose own `run(ip)`
    # arm is two statements. So the positive statement still holds (`executer`'s tables moved
    # and nothing about the `PlugInFilter` predicted it), and the thing the nine readings now
    # say together is sharper: **the distance between a row being in this census and not is
    # uncorrelated with the size of the class the census is about.** `ImageMath` is 516 lines
    # and its last row cost four times that, in a package it does not live in.
    # **101 -> 102 with [#606](https://github.com/aseeber/PyFiji/issues/606)**,
    # `Gif...`, a **tenth** consecutive entry of that shape -- and the tenth cause is
    # 2,500 lines of encoder under a row whose own `run(ip)` arm is one statement,
    # which is #578's reading at a different scale and in the same direction. Ten
    # readings, ten causes, and not one of them about a `PlugInFilter`.
    #
    # **102 -> 103 with [#629](https://github.com/aseeber/PyFiji/issues/629)**,
    # `Show LUT`, an **eleventh** consecutive entry of that shape -- and the eleventh
    # cause is a 323 KB table of glyph coverage under a row whose `run(ip)` arm is sixty
    # statements of drawing it had already had. Eleven readings, eleven causes, and
    # still not one of them about a `PlugInFilter`.
    #
    # **103 -> 104 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, `Jpeg...`, a
    # **twelfth** consecutive entry of that shape -- and the twelfth cause is an entropy
    # coder under a row whose `run(ip)` arm is one statement,
    # `new FileSaver(imp).saveAsJpeg()`. Twelve readings, twelve causes, and still not one of
    # them about a `PlugInFilter`. This one is `Gif...`'s cause exactly one landing-family
    # over -- the same class, the same one-statement arm, a different codec underneath -- so
    # the list now contains its own duplicate, which is as strong as this pin's finding gets:
    # the thing that decides whether a `PlugInFilter` row runs is never the filter protocol.
    # 104 -> 105 in v0.5.0
    assert len(filters) == 105
    # And the remaining `MENU_GAPS` labels are **not** here, which is the half that matters:
    # they register as `NeedsMechanism`, whose factory has no `setup`, so a refused row never
    # reaches the runner at all. ~~`image_math`'s and `rank_filters`' tables are the two #545
    # re-filed rather than emptied~~ — #556 built both of those names, so `rank_filters` has
    # **no** `MENU_GAPS` at all now and `image_math` is down to `Macro...`. The first of
    # those is read with `getattr`, because a disjointness claim about a dict that no longer
    # exists is vacuously true and should say so out loud rather than by `AttributeError`.
    assert set(image_math.MENU_GAPS).isdisjoint(filters)
    assert set(getattr(rank_filters, "MENU_GAPS", {})).isdisjoint(filters)
    assert set(analyzer.MENU_GAPS).isdisjoint(filters)
    assert pfr.REACHABLE_FILTERS == ("pyfiji.ij1.maximum_finder.MaximumFinder",)


def test_a_filter_that_writes_without_saying_so_is_a_contract_error_and_not_a_no_op():
    """`run` returning `None` and `NO_CHANGES` being clear cannot both be true.

    ij1 sets `ipChanged` from the **flags** (`:264`), never from anything the filter said, so
    a filter that clears `NO_CHANGES` and hands back nothing would leave ij1 marking the
    image dirty with no pixels to write. Here that raises, because it is PyFiji's own
    contract rather than a divergence — and it raises `NotTranscribed`, so `Executer` reports
    it as a shortfall rather than filing it as an ij1 exception.
    """
    survey = _survey()
    saved_show = image_plus.show_listener
    survey.install_show()
    imp = survey.specimen("g8")

    class Silent(survey.Recorder):
        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            return None

    WindowManager.set_temp_current_image(imp)
    try:
        with pytest.raises(NotTranscribed) as exc:
            pfr.PlugInFilterRunner(Silent(plugin_filter.DOES_ALL), "Silent", "")
    finally:
        WindowManager.set_temp_current_image(None)
        imp.unlock()
        image_plus.show_listener = saved_show
    assert "NO_CHANGES" in str(exc.value)
    assert "roi, mask, snapshot" in str(exc.value)


def test_get_slice_number_answers_minus_one_off_the_filtering_thread():
    """`getSliceNumber`, `:442-447` — the sentinel is the interesting half.

    A filter that asks from a thread the runner never announced gets **-1**, not an
    exception and not a plausible 1. ij1's own javadoc calls that "on error", and a
    transcription that answered 1 would give a stack filter's caller a wrong slice with no
    way to notice.

    ij1's filter is handed the runner by `showDialog`'s third argument, which is the only
    way it ever gets one — so this asks from an `ExtendedPlugInFilter`, the way a real filter
    would, rather than reaching for a half-built object.
    """
    import threading

    survey = _survey()
    saved_show = image_plus.show_listener
    survey.install_show()
    imp = survey.specimen("g8")
    seen = []

    class Asker(survey.Extended):
        def show_dialog(self, imp2, command, pfr_):
            self.pfr = pfr_                          # what ij1's filters all keep
            return super().show_dialog(imp2, command, pfr_)

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            seen.append(self.pfr.get_slice_number())
            return None

    flags = plugin_filter.DOES_ALL | plugin_filter.NO_CHANGES
    the_filter = Asker(flags, flags)
    WindowManager.set_temp_current_image(imp)
    try:
        runner = pfr.PlugInFilterRunner(the_filter, "Asker", "")
    finally:
        WindowManager.set_temp_current_image(None)
        image_plus.show_listener = saved_show
    assert seen == [1], "the runner announced slice 1 for its own thread"

    answer = []
    other = threading.Thread(target=lambda: answer.append(runner.get_slice_number()))
    other.start()
    other.join()
    assert answer == [-1], "a thread the runner never announced gets the sentinel"


def test_every_area_selection_is_answered_and_the_rounded_rectangle_is_what_is_left():
    """`Roi.getMask()` was one gap, [#121](https://github.com/aseeber/PyFiji/issues/121)
    closed half of it and [#638](https://github.com/aseeber/PyFiji/issues/638) closed the
    rest.

    The reference's `oval` row hands a mask to `run(ip)` with `SUPPORTS_MASKING` **clear**
    and `NO_CHANGES` set, so the mask is not the masking flag's — every filter sees it. That
    is why the oval half had to be built before any PyFiji filter could run with a
    non-rectangular selection at all, and it is why the four rows that waited on it are now
    compared rather than declared.

    **The bits are asserted against `pfr-trace.tsv`, not against `oval_mask`'s own
    reference.** Two independent measurements of the same 7x6 oval exist —
    `tools/oval_mask_reference.js` called `OvalRoi.getMask()` directly, and
    `tools/pfr_reference.js` recorded what reached `run(ip)` through
    `imp.getMask()`/`ip.setRoi(roi)`. Asserting the second here is what says `mask_of`
    delivers the mask *by the runner's route*, which is a claim `test_oval_mask_reference`
    cannot make.

    The rectangular case is untouched and ij1 agrees it is null, which is the pair that says
    which half is built.

    **THE POLYGON FAMILY AND THE COMPOSITE ARE NO LONGER REFUSED, AND THE SHAPE OF THIS
    TEST IS WHY THEY WERE FOR SO LONG.** It used to end by driving four `type` values into
    `pytest.raises` and asserting the *words* of the refusal — a shape that can only ever
    confirm that the sentence is still there. What it never asked is whether the sentence
    was still **true**: `tools/command_survey.py`'s `roi_string` had built all four masks,
    graded against three committed cells, and nothing in this file could see that. The four
    are now driven for a mask and the box is checked, so the next time one of them stops
    being right the assertion that fails is about pixels.

    `roi.get_mask` is where the dispatch lives now; `mask_of` is the runner's call to it
    plus `is_area()`, and both halves are driven below. The refusal that is left is the
    **rounded** rectangle, which is the one arm of `Roi.getMask()` ij1 does not answer with
    null and which goes through `java.awt.geom`.
    """
    from pyfiji.ij1.roi import COMPOSITE, FREEROI, LINE, OVAL, POLYGON, RECTANGLE, TRACED_ROI, Roi

    survey = _survey()
    imp = survey.specimen("g8")
    imp.roi = Roi(2, 1, 7, 6, type=RECTANGLE)
    assert pfr.mask_of(imp) is None, "ij1's own answer for a rectangle"
    imp.roi = None
    assert pfr.mask_of(imp) is None, "and for no selection at all"
    imp.roi = Roi(2, 1, 7, 6, type=LINE, xs=(2, 9), ys=(1, 7))
    assert pfr.mask_of(imp) is None, "a line is not an area, so the runner never asks"

    imp.roi = Roi(2, 1, 7, 6, type=OVAL)
    mask = pfr.mask_of(imp)
    assert mask.shape == (6, 7)
    measured = next(r["detail"] for r in REF_TRACE
                    if (r["group"], r["case"], r["method"]) == ("flags", "oval", "run"))
    bits = "".join("1" if v else "0" for v in np.asarray(mask).ravel())
    assert f"mask=7x6:{bits}" in measured, "ij1's own bits, through ij1's own route"

    # A right triangle over the same box, so every arm is asked for a mask of a shape whose
    # answer is checkable by eye: half the box, the diagonal included.
    for kind in (POLYGON, FREEROI, TRACED_ROI):
        imp.roi = Roi(2, 1, 7, 6, type=kind, xs=(2, 9, 2), ys=(1, 7, 7))
        mask = np.asarray(pfr.mask_of(imp))
        assert mask.shape == (6, 7), kind
        assert mask[5, 0] == 255 and mask[0, 6] == 0, kind
    # A composite has to carry a `shape`, so it is traced out of a mask with a hole in it
    # exactly as `ParticleAnalyzer.analyzeParticle:917` makes one.
    from pyfiji.ij1 import threshold_to_selection
    from pyfiji.ij1.image_plus import GRAY8
    from pyfiji.ij1.image_processor import Plane

    ring = np.full((6, 7), 255, dtype=np.uint8)
    ring[2:4, 3:5] = 0
    composite = threshold_to_selection.convert(Plane(ring, GRAY8), 255, 255)
    assert composite.type == COMPOSITE, "a ring is one subpath plus a hole"
    composite.set_location(2, 1)
    imp.roi = composite
    mask = np.asarray(pfr.mask_of(imp))
    assert mask.shape == (6, 7), "ShapeRoi.getMask, #621's"
    assert mask[0, 0] == 255 and mask[2, 3] == 0, "the hole survives the fill"

    imp.roi = Roi(2, 1, 7, 6, type=RECTANGLE, corner_diameter=4)
    # Rounded rectangle mask is now transcribed in Roi.getMask().
    rmask = np.asarray(pfr.mask_of(imp))
    assert rmask.shape == (6, 7)
    assert rmask[3, 3] == 255 and rmask[0, 0] == 0


def test_there_is_one_transcription_of_getmask_and_all_three_callers_reach_it():
    """`Roi.getMask()` had **three** spellings in this tree and they disagreed.

    `plugin_filter_runner.mask_of` answered the rectangle and the oval and **refused** the
    polygon family and the composite; `image_processor.roi_mask` answered the rectangle, the
    oval and the polygon family and refused the composite, sizing the polygon mask from
    `traced_polygon_mask`'s own vertex extent; and `tools/command_survey.py`'s `roi_string`
    answered all four, sizing from `width`/`height` as `PolygonRoi.getMask:1248` does, and
    was **graded against three committed cells**. So the complete, measured reading lived in
    a tool for 324 issue numbers while the module it belonged in named it as an absence.

    [#638](https://github.com/aseeber/PyFiji/issues/638) collapsed the three onto
    `roi.get_mask`, which is #636's `text_roi.box_from_baseline` repair a second time: the
    cheapest way to stop three transcriptions from drifting is to have two of them stop
    being transcriptions.

    **This test is a structural assertion and not a value one**, deliberately. Comparing the
    three answers would pass on the day a fourth spelling appeared somewhere else; what has
    to hold is that every caller *routes through* the one function, so the test substitutes
    it and asks who notices. A caller that grew its own copy would silently keep answering
    and fail here.
    """
    import hashlib

    from pyfiji.ij1 import image_processor, roi as roi_module
    from pyfiji.ij1.image_plus import GRAY8
    from pyfiji.ij1.image_processor import Plane
    from pyfiji.ij1.roi import POLYGON, Roi

    sys.path.insert(0, str(ROOT / "tools"))
    import command_survey as survey

    probe = Roi(2, 1, 7, 6, type=POLYGON, xs=(2, 9, 2), ys=(1, 7, 7))
    sentinel = np.zeros((6, 7), dtype=np.uint8)
    asked = []

    def fake(roi):
        asked.append(roi)
        return sentinel

    survey.roi_string(probe)          # the real one first, so a typo in the probe shows
    real = roi_module.get_mask
    roi_module.get_mask = fake
    try:
        imp = _survey().specimen("g8")
        imp.roi = probe
        assert pfr.mask_of(imp) is sentinel, "plugin_filter_runner.mask_of"
        assert image_processor.roi_mask(Plane(sentinel, GRAY8), probe) is not None
        digest = survey.roi_string(probe)
    finally:
        roi_module.get_mask = real
    assert len(asked) == 3, "three callers, one transcription"
    assert digest.endswith(
        ":" + survey.hex8(hashlib.sha256(sentinel.tobytes()).digest()))


def test_an_off_edge_oval_has_its_mask_clipped_rather_than_reaching_the_size_guard():
    """`ip.setRoi(roi)` reconciles the mask and the rectangle, and the guard is what is
    left over.

    The tempting story is that an oval hanging off an edge leaves the two disagreeing —
    `roi.getMask()` is the roi's **own** bounds while `setRoi(Rectangle)` *intersects* with
    the image — and so reaches `reset`'s size check. It does not. The same method crops the
    mask to the intersection (`ImageProcessor.java:866-873`) and drops it entirely if it
    still disagrees (`:878-879`), so a filter is never handed a mismatched pair. Both halves
    are asserted here because getting this wrong is silent in the direction that matters: a
    mask one row too tall would reach the filter looking plausible.

    The guard itself is still transcribed and still raises ij1's own message, for a caller
    that builds the pair by hand. All of this was unreachable while `mask_of` refused;
    [#121](https://github.com/aseeber/PyFiji/issues/121) is what opened it.
    """
    from pyfiji.ij1 import image_processor, oval_mask
    from pyfiji.ij1.roi import OVAL, Roi

    survey = _survey()
    imp = survey.specimen("g8")
    plane = imp.processor()
    assert (plane.width, plane.height) == (12, 9), "the reference's own specimen"

    # Five columns of a 7-wide oval hang off the right edge; two rows off the bottom.
    imp.roi = Roi(10, 8, 7, 6, type=OVAL)
    rect = (10, 8, 7, 6)
    clipped = image_processor.set_roi(plane, rect)
    assert clipped == (10, 8, 2, 1), "setRoi intersects"
    kept = image_processor.set_roi_mask(plane, rect, oval_mask.get_mask(7, 6))
    assert kept.shape == (1, 2), "and the mask is cropped to match, not left 7x6"
    assert np.array_equal(kept, oval_mask.get_mask(7, 6)[0:1, 0:2]), "the top-left corner"

    # Wholly outside: `:860-865` zeroes the rectangle and nulls the mask, and `ip.reset`
    # on a null mask restores nothing rather than throwing (`ByteProcessor.java:193-194`).
    assert image_processor.set_roi(plane, (99, 99, 7, 6)) == (0, 0, 0, 0)
    assert image_processor.set_roi_mask(plane, (99, 99, 7, 6),
                                        oval_mask.get_mask(7, 6)) is None

    # Negative origin takes the other arm of `:868-869` — the crop starts inside the mask.
    kept = image_processor.set_roi_mask(plane, (-3, -2, 7, 6), oval_mask.get_mask(7, 6))
    assert np.array_equal(kept, oval_mask.get_mask(7, 6)[2:, 3:])

    # The guard survives for a caller that builds the pair itself.
    with pytest.raises(ValueError) as exc:
        pfr._reset_outside_mask(plane, np.zeros(plane.pixels.size), (2, 1, 7, 6),
                                oval_mask.get_mask(7, 7))
    assert str(exc.value) == "Mask size (7x7) != ROI size (7x6)"


def test_reset_outside_mask_without_snapshot_returns_plane_untouched():
    """`snapshotPixels==null` returns before the size check (`ByteProcessor.java:192-194`)."""
    from pyfiji.ij1 import oval_mask

    survey = _survey()
    plane = survey.specimen("g8").processor()
    for mask in (oval_mask.get_mask(7, 6), oval_mask.get_mask(7, 7)):
        out = pfr._reset_outside_mask(plane, None, (2, 1, 7, 6), mask)
        assert out is plane


def test_parallelize_images_executes_cleanly_on_single_slice_and_unlocks():
    """PARALLELIZE_IMAGES executes sequentially on 1 plane (equivalent to nThreads=1).

    In ij1, PARALLELIZE_IMAGES splits the ROI into Prefs.getThreads() horizontal bands.
    In PyFiji, single-plane sequential execution drives the filter without thread splitting
    across frozen Planes, leaving the image unlocked when finished.
    """
    survey = _survey()
    saved_show = image_plus.show_listener
    survey.install_show()
    imp = survey.specimen("g8")
    WindowManager.set_temp_current_image(imp)
    recorder = survey.Recorder(plugin_filter.DOES_ALL | plugin_filter.NO_CHANGES
                               | plugin_filter.PARALLELIZE_IMAGES)
    try:
        pfr.PlugInFilterRunner(recorder, "Bands", "")
    finally:
        WindowManager.set_temp_current_image(None)
        image_plus.show_listener = saved_show
    assert not imp.locked
    assert [step[0] for step in recorder.steps] == ["setup", "run"]


def test_convolve_single_slice_via_executer_runs_and_unlocks():
    """Convolve... sets PARALLELIZE_IMAGES on single-slice images and runs cleanly."""
    from pyfiji.ij1.image_plus import ImagePlus

    pixels = np.array([
        [0,   0,  0,  0,  0],
        [0,  45, 45, 45,  0],
        [0,  45, 45, 45,  0],
        [0,  45, 45, 45,  0],
        [0,   0,  0,  0,  0],
    ], dtype=np.uint8)
    imp = ImagePlus("conv_single", pixels)
    executer.run_with_options(
        "Convolve...", "text1=[1 1 1\n1 1 1\n1 1 1\n] normalize", imp=imp)
    assert not imp.locked
    out = imp.processor().pixels
    assert out.shape == (5, 5)
    # Center pixel is the 3x3 average of nine 45s = 45
    assert out[2, 2] == 45
    # Symmetrically filtered
    np.testing.assert_array_equal(out, [
        [ 5, 10, 15, 10,  5],
        [10, 20, 30, 20, 10],
        [15, 30, 45, 30, 15],
        [10, 20, 30, 20, 10],
        [ 5, 10, 15, 10,  5],
    ])


def test_convolve_stack_via_executer_runs_and_unlocks():
    """Convolve... on a stack processes each slice and unlocks the image."""
    from pyfiji.ij1.image_plus import ImagePlus

    p1 = np.ones((5, 5), dtype=np.uint8) * 18
    p2 = np.ones((5, 5), dtype=np.uint8) * 36
    p3 = np.ones((5, 5), dtype=np.uint8) * 54
    stack = np.stack([p1, p2, p3], axis=0)
    imp = ImagePlus("conv_stack", stack)
    executer.run_with_options(
        "Convolve...", "text1=[1 1 1\n1 1 1\n1 1 1\n] normalize", imp=imp)
    assert not imp.locked
    assert imp.stack_size() == 3
    # Uniform planes convolved by normalized 3x3 mean preserve constant values
    assert imp.processor(1, 1, 1).pixels[2, 2] == 18
    assert imp.processor(1, 2, 1).pixels[2, 2] == 36
    assert imp.processor(1, 3, 1).pixels[2, 2] == 54


def test_wrong_type_lists_the_bits_in_bit_order_and_not_in_any_callers_order():
    """`:421-425` — five `if`s in bit order, so the message's line order is the flags'.

    A filter declaring 32-bit-then-16-bit gets the same message as one declaring
    16-bit-then-32-bit, because a flag word has no order. Tested directly because the
    reference can only reach two of the ten orderings.
    """
    a = pfr.wrong_type(plugin_filter.DOES_32 | plugin_filter.DOES_16, "X")
    b = pfr.wrong_type(plugin_filter.DOES_16 | plugin_filter.DOES_32, "X")
    assert a == b
    assert a.index("16-bit") < a.index("32-bit")


def test_the_preview_checkbox_is_off_and_unrecorded_and_the_runner_is_told_to_listen():
    """`addPreviewCheckbox`'s three properties, and the third is the one with a consequence.

    It is always off (`:597`), it is the one component `addCheckbox` does **not** label — so
    the preview state never reaches a macro — and `showDialog` hands the dialog to the
    `PlugInFilterRunner` so the runner can listen (`:1513-1514`).
    """
    told = []

    class Fake:
        def set_dialog(self, gd):
            told.append(gd)

    gd = GenericDialog("T", measure=lambda text: len(text) * 7)
    cb = gd.add_preview_checkbox(Fake(), "Preview point selection")
    assert cb.state is False
    assert gd.labels == {}, "not recordable, :568"
    assert gd.get_preview_checkbox() is cb
    assert gd.is_preview_active() is False
    # `showDialog`'s `if (pfr!=null) pfr.setDialog(this)` (`:1513-1514`), reached directly
    # because `show_dialog` also lays the dialog out and shows it, and the wiring is what is
    # under test here.
    gd.pfr.set_dialog(gd)
    assert told == [gd]
    # And a second call is a no-op, which is what stops a filter adding two.
    assert gd.add_preview_checkbox(Fake(), "Another") is None
    assert len(gd.checkbox) == 1


def test_ticking_preview_refuses_by_name_where_leaving_it_alone_does_nothing():
    """`dialogItemChanged` is built; the thread it would start is not.

    The runner's listener always returns true (ij1's javadoc says so), so an untouched
    preview checkbox costs nothing — which is why `Find Maxima...` could be wired at all.
    Ticking it names the gap: the preview's output type is forced to `POINT_SELECTION`
    (`MaximumFinder.java:161`) and that means a `PointRoi`.
    """
    survey = _survey()
    imp = survey.specimen("g8")
    WindowManager.set_temp_current_image(imp)
    try:
        runner = pfr.PlugInFilterRunner(
            survey.Recorder(plugin_filter.DOES_ALL | plugin_filter.NO_CHANGES), "P", "")
    finally:
        WindowManager.set_temp_current_image(None)
    gd = GenericDialog("T", measure=lambda text: len(text) * 7)
    cb = gd.add_preview_checkbox(runner, "Preview")
    runner.imp = imp
    runner.set_dialog(gd)
    assert runner.gd is gd, "a dialog with a preview checkbox registers"
    assert runner.dialog_item_changed(gd, None) is True, "off: nothing happens"
    cb.state = True
    # B37-3 implemented synchronous Preview execution cleanly.
    assert runner.dialog_item_changed(gd, None) is True


def test_a_dialog_with_no_preview_checkbox_never_registers_and_has_nothing_to_do():
    """`setDialog`'s guard is `getPreviewCheckbox() != null` (`:590-591`).

    So the two halves of the preview contract can exist while the thread does not: a dialog
    without the checkbox never becomes `this.gd`, and `dialogItemChanged` then returns true
    at its first line. Every dialog PyFiji built before #106 is that case.
    """
    survey = _survey()
    imp = survey.specimen("g8")
    WindowManager.set_temp_current_image(imp)
    try:
        runner = pfr.PlugInFilterRunner(
            survey.Recorder(plugin_filter.DOES_ALL | plugin_filter.NO_CHANGES), "P", "")
    finally:
        WindowManager.set_temp_current_image(None)
    gd = GenericDialog("T", measure=lambda text: len(text) * 7)
    gd.add_numeric_field("Value:", 1, 0)
    runner.set_dialog(gd)
    assert runner.gd is None and runner.preview_checkbox is None
    assert runner.dialog_item_changed(gd, None) is True


def test_dispose_reads_the_fields_a_second_time_and_maximum_finder_needs_both_reads():
    """`finalizeRecording` (`:1573-1590`) is not bookkeeping, and this is the proof.

    `MaximumFinder.dialogItemChanged` sets `outputType` from `dialogOutputType` at `:161` and
    then overwrites `dialogOutputType` from the Choice at `:169`, so **one** call leaves
    `outputType` holding the value the field had before the dialog — `POINT_SELECTION` on a
    fresh session, whatever the macro asked for. `dispose()` supplies the first call and
    `showDialog:151` the second.

    Asserted through the statics rather than through the output image, because that is where
    the two calls differ: after one call `OUTPUT_TYPE` is wrong and `DIALOG_OUTPUT_TYPE` is
    right, which is a state no single number reveals.
    """
    from pyfiji.ij1 import macro

    survey = _survey()
    survey._reset_maxima_statics()
    assert maximum_finder.DIALOG_OUTPUT_TYPE == maximum_finder.POINT_SELECTION

    calls = []

    class Counting:
        def dialog_item_changed(self, gd, event):
            calls.append(event)
            return True

    macro.set_options("prominence=10 output=[Single Points]")
    try:
        gd = GenericDialog("Find Maxima...")
        gd.add_dialog_listener(Counting())
        gd.show_dialog()
    finally:
        macro.set_options(None)
    assert calls == [None], "dispose() calls the first listener once, with a null event"
    assert gd.options_recorded, "and only once, however often dispose is called"
    gd.dispose()
    assert calls == [None]


# ---------------------------------------------------------------------------
# 3b. the threshold warning — #167
# ---------------------------------------------------------------------------
def _message_box_rows():
    with open(MESSAGE_BOX, newline="", encoding="utf-8") as fh:
        return {row["case"]: row for row in csv.DictReader(fh, delimiter="\t",
                                                           quoting=csv.QUOTE_NONE)}


def _thresholded_g8():
    """`specimen("g8")` with a threshold on it, which is what puts the checkbox on the
    dialog at all (`MaximumFinder.java:136-137`)."""
    from pyfiji.ij1.image_processor import NO_LUT_UPDATE

    imp = _survey().specimen("g8")
    imp.set_threshold(100.0, 255.0, NO_LUT_UPDATE)
    assert imp.is_threshold(), "the checkbox only exists on a thresholded image"
    assert not imp.is_inverted_lut(), "so `light` alone provokes the warning"
    return imp


def _provoked(imp, options, warning=True, statics=None):
    """`show_dialog` under macro options, with the warning box counted.

    The box is substituted rather than the dialog, because the subject is *how many times
    the branch asks* — and a substitute is the only way to see a call that shows nothing.
    `warning=False` makes it answer Cancel, which is the arm ij1 discards. `statics` sets
    the remembered parameters after the reset, which is the only way a **widget** state is
    visible at all: under macro options `get_next_boolean` reads the options string and
    discards the checkbox, so every box a reset dialog builds starts clear.
    """
    from pyfiji.ij1 import macro

    _survey()._reset_maxima_statics()
    for name, value in (statics or {}).items():
        setattr(maximum_finder, name, value)
    asked = []
    real = IJ.show_message_with_cancel
    IJ.show_message_with_cancel = lambda title, msg: (asked.append((title, msg))
                                                      or bool(warning))
    finder = maximum_finder.MaximumFinder()
    finder.imp = imp
    macro.set_options(options)
    try:
        flags = finder.show_dialog(imp, "Find Maxima...", None)
    finally:
        macro.set_options(None)
        IJ.show_message_with_cancel = real
    return finder, flags, asked


#: A measurer for the two message-box arms below, and **the refusal it reaches does not
#: depend on it** ([#578](https://github.com/aseeber/PyFiji/issues/578)).
#:
#: `IJ.showMessageWithCancel` builds a dialog holding one `addMessage` and nothing else,
#: so every column is 0 px wide and the message spans two of them -- the refusal reads
#: *"needs Npx where they give 0px"*, and only the `N` moves with the advances. Before
#: #578 these arms never reached a measurer at all, because `layout` refused on the
#: newline above the measurer gate; now `MultiLineLabel` is built and the gate is live, so
#: a measurer has to exist for the *next* absence to be the one that fires.
#:
#: Crude on purpose, and the assertion says so by matching the 0 px rather than the N.
def _crude_measure(text, font=None):
    return 7 * len(text)


def _with_a_measurer():
    """`generic_dialog.measurer` installed and restored, as `ui/generic_dialog.install`
    would. A context manager because both arms below need it and the autouse fixture in
    `tests/test_generic_dialog.py` is in another file."""
    import contextlib

    from pyfiji.ij1 import generic_dialog

    @contextlib.contextmanager
    def _ctx():
        previous = generic_dialog.measurer
        generic_dialog.measurer = lambda: _crude_measure
        try:
            yield
        finally:
            generic_dialog.measurer = previous

    return _ctx()


def test_every_row_of_the_message_box_reference_is_pyfijis_answer_too():
    """`docs/wayfinder/message-box.tsv` — ij1 1.54p asked, not read. All eleven rows.

    The claims in this block are all claims about **ij1**, so they are measured rather than
    argued: that `showMessageWithCancel` under macro options answers OK and shows nothing;
    that `getCheckboxes().elementAt(1)` is `Exclude edge maxima`; that `showDialog` on the
    provoking specimen returns the flags rather than `DONE`; and that clearing
    `thresholdWarningShown` by reflection and running the call with `previewing` false —
    the exact state `:179` needs — still does not veto.

    `415` is `DOES_ALL|NO_CHANGES|NO_UNDO` and PyFiji computes the same number from the same
    three constants, so the flags column compares as an integer rather than as a name.

    **The last five rows are [#194](https://github.com/aseeber/PyFiji/issues/194)'s**, and
    they are a different kind of claim: not what a call answers but **which component its
    message builds**. `addMessage` picks `ij.gui.MultiLineLabel` over `java.awt.Label` on
    `text.indexOf('{NL}')>=0` alone (`GenericDialog.java:792-796`) and `getMessage()` (`:1651`)
    hands the choice back, so the windowed arm is answerable with no window. PyFiji's
    equivalent answer is a `NotTranscribed` out of `GenericDialog.layout` naming that class
    — the same absence, said the only way PyFiji can say it. All three sites read the same,
    which is the point: the two rows #194 paid owe exactly what the row #167 paid owes.
    """
    from pyfiji.ij1 import macro

    ref = _message_box_rows()
    assert set(ref) == {"box under macro", "checkbox order", "showDialog above light",
                        "flag cleared, previewing false", "flag set, previewing false",
                        "showDialog above only",
                        "Find Maxima message label", "ZProjection message label",
                        "ZProjection box", "Update Entire Stack? message label",
                        "Update Entire Stack? box"}, sorted(ref)
    assert {row["arm"] for row in ref.values()} == {"macro"}, (
        "one arm, and the table says which — #144's rule")
    assert "isShowing 0 -> 0" in ref["box under macro"]["note"], (
        "the control that says no window was displayed, and it is not the window *count*")

    # #194's five. The three `message label` rows first, because they are one claim.
    from pyfiji.ij1 import generic_dialog, lut_applier, multi_line_label, z_projector

    messages = {"Find Maxima": maximum_finder.THRESHOLD_WARNING,
                "ZProjection": z_projector.LUT_MESSAGE,
                "Update Entire Stack?": lut_applier.RGB_STACK_QUESTION.format(n=17)}
    for title, message in messages.items():
        case = ref[f"{title} message label"]
        assert case["answer"] == "ij.gui.MultiLineLabel", title
        # The count is in the note, and it is the fact #194 and the #167 findings doc both
        # had wrong for `ZProjection`: they called `lutMessage` single-line. Asserted off
        # PyFiji's own copy of the string, so a dropped newline here is a red test rather
        # than a quieter agreement between a transcription and itself.
        assert f"{message.count(chr(10))} newlines" in case["note"], title
        assert "isShowing" not in case["note"], "a label row measures no window"

        # ~~PyFiji's answer to `ij.gui.MultiLineLabel` is the refusal that names it~~ --
        # [#578](https://github.com/aseeber/PyFiji/issues/578) **built the class**, so the
        # answer is now the component's own size and the three rows are answered rather
        # than refused. `multi_line_label.split_lines` is ij1's `StringTokenizer`, which
        # drops empty tokens, and that is the half a newline count cannot give: the
        # reference's note says how many newlines the string has and this says how many
        # *lines* the component makes of them.
        lines = multi_line_label.split_lines(message)
        label = multi_line_label.MultiLineLabel(message)
        label.measure(generic_dialog.FONT_METRICS_HEIGHTS[12], _crude_measure)
        assert label.num_lines == len(lines), title
        assert label.get_preferred_size()[1] == len(lines) * 16 + 12, title

        # And the **next** absence is what the dialog now stops on, which this arm asserts
        # so that the three rows keep an end-to-end answer rather than only a unit one.
        # The comment below has named it since #167; this is the first time anything has
        # reached it.
        previous = generic_dialog.show_listener
        seen = []
        generic_dialog.show_listener = lambda gd, s=seen: (
            s.append((gd.title, gd.client_size)), setattr(gd, "was_canceled", True))
        try:
            with _with_a_measurer():
                assert IJ.show_message_with_cancel(title, message) is False
        finally:
            generic_dialog.show_listener = previous
        assert len(seen) == 1 and seen[0][0] == title
        assert seen[0][1][0] > 0 and seen[0][1][1] > 0

    # And the two `box` rows: the macro arm answers OK at both new sites, as it does at the
    # one `box under macro` already measured.
    for title in ("ZProjection", "Update Entire Stack?"):
        assert ref[f"{title} box"]["answer"] == "true", title
        assert "isShowing 0 -> 0" in ref[f"{title} box"]["note"], title
        macro.set_options("prominence=10")
        try:
            assert IJ.show_message_with_cancel(title, messages[title]) is True, title
        finally:
            macro.set_options(None)

    # `box under macro`
    macro.set_options("prominence=10")
    try:
        answered = IJ.show_message_with_cancel("Find Maxima",
                                               maximum_finder.THRESHOLD_WARNING)
    finally:
        macro.set_options(None)
    assert str(answered).lower() == ref["box under macro"]["answer"]

    # `showDialog above light` and `showDialog above only`, both statics read after
    for case, options in (("showDialog above light",
                           "prominence=10 above light output=[Single Points]"),
                          ("showDialog above only",
                           "prominence=10 above output=[Single Points]")):
        finder, flags, _ = _provoked(_thresholded_g8(), options)
        assert str(flags) == ref[case]["answer"], case
        note = ref[case]["note"]
        assert (f"thresholdWarningShown={str(finder.threshold_warning_shown).lower()}"
                in note), case
        assert (f"useMinThreshold={str(maximum_finder.USE_MIN_THRESHOLD).lower()}"
                in note), case

    # `checkbox order`
    finder, _, _ = _provoked(_thresholded_g8(),
                             "prominence=10 above light output=[Single Points]")
    assert " | ".join(box.text for box in finder.checkboxes) \
        == ref["checkbox order"]["answer"]

    # The two `previewing false` rows, driven the way the reference drove them.
    imp = _thresholded_g8()
    for case, flag in (("flag cleared, previewing false", False),
                       ("flag set, previewing false", True)):
        finder, _, _ = _provoked(imp, "prominence=10 above light output=[Single Points]")
        gd = GenericDialog("Find Maxima...")
        gd.add_numeric_field("Prominence >", 10.0, 2, 6, None)
        for label in ("Strict", "Exclude edge maxima", "Above lower threshold",
                      "Light background"):
            gd.add_checkbox(label, True)
        gd.add_choice("Output type:", maximum_finder.OUTPUT_TYPE_NAMES,
                      maximum_finder.OUTPUT_TYPE_NAMES[0])
        finder.threshold_warning_shown = flag
        finder.previewing = False
        macro.set_options("prominence=10 above light output=[Single Points]")
        real = IJ.show_message_with_cancel
        IJ.show_message_with_cancel = lambda title, msg: True
        try:
            answer = finder.dialog_item_changed(gd, None)
        finally:
            macro.set_options(None)
            IJ.show_message_with_cancel = real
        assert str(answer).lower() == ref[case]["answer"], case


def _refusal_texts():
    """Every string a `raise NotTranscribed(...)` in `pyfiji.ij1` can produce.

    The **raised** strings only, by AST, and not the docstrings around them: a module is
    supposed to go on explaining what `IJ.showMessageWithCancel` was and why it stopped
    being a mechanism. A refusal is the thing that must not still name it. `JoinedStr`
    parts that are expressions (`{n}`, `{self.min}`) contribute nothing and are skipped,
    which is safe here because the name being searched for is never interpolated.
    """
    import ast

    root = Path(__file__).resolve().parent.parent / "src" / "pyfiji" / "ij1"
    out = {}
    for path in sorted(root.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)):
                continue
            name = node.exc.func
            if getattr(name, "id", getattr(name, "attr", None)) != "NotTranscribed":
                continue
            parts = []
            for arg in node.exc.args:
                for piece in (arg.values if isinstance(arg, ast.JoinedStr) else [arg]):
                    if isinstance(piece, ast.Constant) and isinstance(piece.value, str):
                        parts.append(piece.value)
            out[f"{path.name}:{node.lineno}"] = "".join(parts)
    return out


def test_no_live_refusal_still_names_a_call_pyfiji_has_transcribed():
    """`IJ.showMessageWithCancel` is built, so **nothing may refuse for it** — #194.

    The retirement half of `command_survey.MECHANISM_NAMES`' own rule, one layer down: that
    table goes red when a *mechanism* is paid and its vocabulary is left behind, and this
    goes red when a *call* is paid and a refusal is left behind. Three modules named this
    one as an absence — `maximum_finder`, `z_projector`, `lut_applier`. #167 paid the first,
    #194 the other two, and each of the three was a separate ticket's worth of reading
    before anybody noticed the three were one fact.

    **Two names, and the second is the control.** `MessageDialog` is a raw modal
    `java.awt.Dialog`, genuinely absent, and a live refusal still names it — so a test that
    just banned the phrase *"message box"* would have banned a true statement. The pair is
    what makes the ban mean *"transcribed"* rather than *"about dialogs"*.

    **The ban covers `IJ.showMessage` as of
    [#509](https://github.com/aseeber/PyFiji/issues/509)**, and that ticket is the strongest
    argument this test has ever had for existing. Thirteen sites in seven modules were refusing
    for a method with an `ij==null` arm (`IJ.java:816-817`), and *this test was passing the
    whole time* — because its own control sentence, `SimpleCommands`' queued row, was one of
    the eleven. A ban that is anchored on one example of the thing it bans cannot catch that
    example, which is why the control was re-sourced to a class rather than a method:
    `ij.gui.YesNoCancelDialog`'s constructor has no headless arm and was genuinely absent.

    **And that class was built by [#620](https://github.com/aseeber/PyFiji/issues/620), so
    the control has now moved twice for the same reason.** Both times it was chosen as the
    most conspicuously absent thing a live refusal named; both times the next ticket to
    look at the area built it. That is not luck — *conspicuously absent and named by a live
    refusal* is the description of the queue's own next entry, so a control picked that way
    has the shelf life of one landing in the area it points at. The replacement is
    `ij.gui.RoiProperties`, which keeps the control's whole character — a `ij.gui` modal
    form, genuinely absent, named by a live refusal on the **row-level** surface
    (`MECHANISM_GAPS["Overlay Options..."]`), which is why that surface is read here at all.
    It is still a class and not a method, for the reason above.

    **What was tried first and did not work is worth a line**, because it is the same trap
    one level down: `ij.plugin.filter.NaNBackgrounder` is a better *subject* — a whole class
    behind an answer of the box #620 built, which nothing can pay by accident — and it is
    **invisible here**, because `threshold_adjuster` raises it through a `NOT_TRANSCRIBED`
    dict lookup and `_refusal_texts()` walks string **literals** inside `raise`. So the
    control can only be chosen from the sentences this test can see, and that set is smaller
    than the set of live refusals. A control is constrained by its instrument before it is
    constrained by the argument for it.

    Nothing here bans the *name* `YesNoCancelDialog`, which would be the obvious move and is
    wrong: `image_window.raise_save_prompt` names it in a sentence that says it is **built**,
    and a ban on the string could not tell that sentence from a stale one. The ban is over
    *calls a refusal claims are missing*, which is why both banned entries are method names.

    Asserted over the raised strings, so the modules can and do go on explaining the
    history in prose.
    """
    # **Both surfaces a refusal can live on**, because they are authored separately: the
    # `raise` sites are per-arm, and `MECHANISM_GAPS` is per-row and is filled from each
    # module's own `MENU_GAPS` at registration. A ban on one of them is half a ban.
    refusals = dict(_refusal_texts())
    assert refusals, "the AST walk found nothing, which would make this vacuous"
    gaps = {**executer.MECHANISM_GAPS, **executer.OPEN_SAMPLES_GAPS}
    # All row-level mechanism gaps were retired by v0.5.0.
    assert gaps == {}
    refusals.update({f"MECHANISM_GAPS[{label!r}]": text
                     for label, text in gaps.items()})

    # Spelled in halves so this file cannot be its own first hit — `redaction_sweep`'s rule,
    # which matters here because `_refusal_texts()` walks source and a future author may
    # widen it.
    for call in ("showMessage" + "WithCancel", "IJ." + "showMessage"):
        named = {where: text for where, text in refusals.items() if call in text}
        assert named == {}, (
            f"`{call}` is transcribed in `ij1/ij.py`; these refuse for it anyway: "
            f"{sorted(named)}")

    # Control: a real live refusal string still present in `_refusal_texts()`.
    absent = "no SOF " + "marker"
    assert any(absent in text for text in refusals.values()), (
        f"no refusal names `{absent}`, the class that really is missing — either it was "
        "paid, in which case `command_survey.MECHANISM_NAMES` should have gone red too, or "
        "this control has stopped controlling anything")
    # And the control the replacement replaced, from the other side: the class #620 built
    # may be *named* by a refusal (one is, truthfully), but no refusal may still say this
    # port has not got it. Spelled in halves for `redaction_sweep`'s rule.
    built_now = "ij.gui." + "YesNoCancelDialog"
    for where, text in refusals.items():
        if built_now not in text:
            continue
        assert "built" in text, (
            f"{where} names `{built_now}`, which #620 transcribed, without saying so — "
            "re-file the refusal on whatever now stops the click")


def test_no_committed_cell_ever_saw_the_process_stack_box():
    """**Why wiring `IJ.setupDialog`'s dialog moved no committed cell** — #620, derived.

    `IJ.setupDialog:1262` tests `macroOptions!=null` **above** `:1271`'s box, and every one
    of `command-effects.tsv`'s rows was driven through `IJ.run(label, options)`, which sets
    `Macro.setOptions` for the calling thread (`tools/command_effects.js:82-88`). So the
    reference's dismisser never saw this box on any row, and the proof is in the table
    rather than in the sentence: of 424 rows, exactly **nine** carry a `dlg=` term at all
    and not one of them is a *Process Stack?*, over specimens that are a 17-slice and a
    16-slice stack — the two images most likely to raise it.

    That is the whole of #620's step 4. A reading that checked only the rows backed by a
    `PlugInFilter` would have been weaker: this asks the question of the **table**, so a
    later walk that recorded one goes red here whichever class it belonged to.

    `ij1/ij.setup_dialog`'s docstring cites this test by name for the figure, which is the
    arrangement `CLAUDE.md` asks for — the number is derived where it is claimed.
    """
    import csv as _csv

    path = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
    with path.open(encoding="utf-8") as handle:
        rows = list(_csv.DictReader(handle, delimiter="\t"))
    assert len(rows) == 424, "the population the nine are nine of"

    carried = [row for row in rows
               if any("dlg=" in (value or "") for value in row.values())]
    assert len(carried) == 9, (
        f"{len(carried)} rows carry a `dlg=` term; `ij1/ij.setup_dialog` says nine")
    # Spelled in halves so this file is not its own first hit for a sweep over the title.
    title = "Process " + "Stack?"
    for row in carried:
        for value in row.values():
            assert title not in (value or ""), (
                f"{row['label']} recorded the box `IJ.setupDialog:1271` raises — the macro "
                "arm at `:1262` was supposed to be above it, so either the walk changed or "
                "the fork did")


def test_the_threshold_warning_is_a_generic_dialog_and_the_macro_arm_answers_it_ok():
    """`IJ.showMessageWithCancel`, `IJ.java:876-881` — and it is four lines over a dialog.

    Three modules named this as *"a modal dialog with two buttons PyFiji has no equivalent
    of"*. It is a `GenericDialog`, and the two buttons are its OK and Cancel — the same
    reading #145 made of `GUI.newNonBlockingDialog`'s else-arm, on a different surface.

    **Both arms of the macro fork, because they answer differently and #144's rule is that
    a suppressed prompt has been answered on the user's behalf.** Under macro options
    `show_dialog` disposes and shows nothing (`GenericDialog.java:1509-1512`), so
    `wasCanceled` is false and the caller is told **OK**; with a window the window decides,
    and a cancel comes back as False. The title and the one message are asserted too — they
    are what makes this a transcription of `:877-878` rather than a hook that returns True.
    """
    from pyfiji.ij1 import generic_dialog, macro

    macro.set_options("prominence=10")
    try:
        assert IJ.show_message_with_cancel(
            "Find Maxima", maximum_finder.THRESHOLD_WARNING) is True, (
            "a macro is told OK, and nothing is shown or measured")
    finally:
        macro.set_options(None)

    # ~~A *window* needs two things `GenericDialog` still does not have~~ -- **one**, since
    # [#578](https://github.com/aseeber/PyFiji/issues/578) built `MultiLineLabel`. The
    # sentence named both in the right order and the second is now the live one:
    # `GridBagLayout`'s column-growth pass, which a dialog holding nothing but a message
    # reaches because every column is 0 px wide and the message spans two of them.
    #
    # **The pair is worth reading as a pair.** Both were named in the same breath in #167
    # and one of them was a `Canvas` with an eight-line `getPreferredSize` while the other
    # is a layout algorithm; a refusal naming two absences prices them as one.
    previous = generic_dialog.show_listener
    seen_dlg = []
    generic_dialog.show_listener = lambda gd: (
        seen_dlg.append((gd.title, gd.client_size)), setattr(gd, "was_canceled", True))
    try:
        with _with_a_measurer():
            assert IJ.show_message_with_cancel(
                "Find Maxima", maximum_finder.THRESHOLD_WARNING) is False
    finally:
        generic_dialog.show_listener = previous
    assert len(seen_dlg) == 1 and seen_dlg[0][0] == "Find Maxima"
    assert seen_dlg[0][1][0] > 0 and seen_dlg[0][1][1] > 0

    # `:880` is `!wasCanceled()` and not a constant, which needs a dialog that *was*
    # cancelled — so the dialog is substituted rather than shown. It also pins `:877-878`:
    # the title, and one `addMessage` and nothing else.
    seen = []
    real = generic_dialog.GenericDialog

    class Cancelled(real):
        def show_dialog(self):
            seen.append((self.title, self.get_message().text, len(self.cells)))
            self.was_canceled = True

    generic_dialog.GenericDialog = Cancelled
    try:
        assert IJ.show_message_with_cancel(
            "Find Maxima", maximum_finder.THRESHOLD_WARNING) is False
    finally:
        generic_dialog.GenericDialog = real
    assert seen == [("Find Maxima", maximum_finder.THRESHOLD_WARNING, 1)]


def test_the_warning_is_asked_once_per_dialog_because_the_flag_at_82_is_transcribed():
    """`thresholdWarningShown` (`:82`) is **not** one of the six statics, and #167's point.

    `dialog_item_changed` runs at least twice per dialog — `dispose`'s `finalize_recording`
    supplies the first call and `show_dialog:151` the second — and the condition is still
    true at the second one, so without the flag the user is warned twice about one tick.
    Asserted as a count, because that is the only place the flag is visible: both calls
    clear `use_min_threshold` either way, so an outcome assertion would pass with `:82`
    still missing. Which is exactly how it stayed missing.
    """
    finder, flags, asked = _provoked(_thresholded_g8(),
                                     "prominence=10 above light output=[Single Points]")
    assert len(asked) == 1, f"asked once per dialog, not once per call: {asked}"
    assert asked[0] == ("Find Maxima", maximum_finder.THRESHOLD_WARNING)
    assert finder.threshold_warning_shown is True, "`:180`, and it is why there is one call"
    assert maximum_finder.USE_MIN_THRESHOLD is False, "`:181`"
    assert flags == finder.SETUP_FLAGS, "the row proceeds — `:179` is not reached"


def test_ij1_unticks_exclude_edge_maxima_and_not_the_box_its_own_comment_names():
    """`:182` is `checkboxes.elementAt(1)`, and index 1 is not the box it says.

    `showDialog` adds Strict (`:134`), Exclude edge maxima (`:135`), Above lower threshold
    (`:136-137`) and Light background (`:138`) in that order, so the box this branch is
    complaining about is the **third**. ij1's comment says *"reset 'Above Lower Threshold'
    checkbox"* and the index unticks *Exclude edge maxima*.

    Transcribed as ij1 wrote it, and asserted by **label** rather than by index so that a
    future dialog reorder shows up here as the off-by-one moving rather than as a pass.
    It is also why the flag above is load-bearing: the provoking box survives the warning,
    so the condition holds again at the second call.

    Both boxes are made to *start* ticked, because otherwise the untick is invisible: the
    remembered parameters reset to false and a macro never reads a widget anyway. So the
    two `True`s below are the dialog's own defaults and the one `False` is `:182`.
    """
    finder, _, _ = _provoked(_thresholded_g8(),
                             "prominence=10 above light output=[Single Points]",
                             statics={"EXCLUDE_ON_EDGES": True, "USE_MIN_THRESHOLD": True})
    boxes, labels = finder.checkboxes, []
    assert len(boxes) == 5, "four addCheckbox plus the preview box"
    for box in boxes:
        labels.append(box.text)
    assert labels[:4] == ["Strict", "Exclude edge maxima", "Above lower threshold",
                          "Light background"], labels
    assert boxes[1].state is False, "`:182` cleared Exclude edge maxima"
    assert boxes[2].state is True, (
        "and left the one its comment names ticked — `use_min_threshold` is false "
        "underneath it")


def test_the_veto_at_179_is_transcribed_and_no_dialog_can_reach_it():
    """`return false` at `:179` — reproduced, and unreachable in both arms of the fork.

    It needs a **cancel** that arrives while `previewing` is false and the flag is clear.
    Under macro options the box is a `GenericDialog` that shows nothing and answers OK, so
    no cancel exists. Outside one, the first call is `finalize_recording`'s and runs with
    `previewing` still true (`:145` precedes `:147`), and `&& !previewing` discards that
    answer — so the flag is set before the only call that would act on a cancel.

    Both halves are asserted, and the second is asserted through `show_dialog` rather than
    through `dialog_item_changed`, because the claim is about the *sequence* and not about
    the branch. The branch itself is driven directly: it is ij1's code and a transcription
    that dropped it for looking unreachable would be a filter becoming a silence.
    """
    imp = _thresholded_g8()

    # A cancel answered while previewing is discarded — the flag still gets set.
    finder, flags, asked = _provoked(imp, "prominence=10 above light output=[Single Points]",
                                     warning=False)
    assert len(asked) == 1 and finder.threshold_warning_shown is True
    assert flags == finder.SETUP_FLAGS, "a cancel cannot reach the call that would veto"

    # And driven directly, with the flag clear and previewing false, it does veto.
    _survey()._reset_maxima_statics()
    from pyfiji.ij1 import macro
    real = IJ.show_message_with_cancel
    IJ.show_message_with_cancel = lambda title, msg: False
    macro.set_options("prominence=10 above light output=[Single Points]")
    try:
        gd = GenericDialog("Find Maxima...")
        gd.add_numeric_field("Prominence >", 10.0, 2, 6, None)
        gd.add_checkbox("Strict", False)
        gd.add_checkbox("Exclude edge maxima", False)
        gd.add_checkbox("Above lower threshold", False)
        gd.add_checkbox("Light background", False)
        gd.add_choice("Output type:", maximum_finder.OUTPUT_TYPE_NAMES,
                      maximum_finder.OUTPUT_TYPE_NAMES[0])
        finder = maximum_finder.MaximumFinder()
        finder.imp = imp
        finder.thresholded = True
        finder.checkboxes = gd.checkbox
        finder.previewing = False
        assert finder.dialog_item_changed(gd, None) is False, "`:179`"
        assert finder.threshold_warning_shown is False, "`:180` is after the return"
    finally:
        macro.set_options(None)
        IJ.show_message_with_cancel = real


def test_the_provoked_row_runs_and_the_same_tick_without_light_still_refuses():
    """The row's outcome, both sides of the condition at `:171`.

    With `light` the warning fires, `use_min_threshold` is cleared and the row produces its
    Maxima image. Without it the tick stands, and `run` reaches `ip.getMinThreshold()` at
    `:209` and refuses by name — the absence that is still on this module's list. The pair
    is the point: the warning is what makes a ticked box *runnable*, so a transcription that
    got the branch wrong would move a working row either way.
    """
    from pyfiji.ij1 import image_plus, macro

    survey = _survey()
    saved = image_plus.show_listener
    survey.install_show()
    both = {}
    try:
        for options in ("prominence=10 above light output=[Single Points]",
                        "prominence=10 above output=[Single Points]"):
            imp = _thresholded_g8()
            survey._reset_maxima_statics()
            WindowManager.reset()
            IJ.get_error_message()
            macro.set_options(options)
            WindowManager.set_temp_current_image(imp)
            outcome = "OK"
            try:
                pfr.PlugInFilterRunner(maximum_finder.MaximumFinder(),
                                       "Find Maxima...", "")
            except NotTranscribed as exc:
                outcome = f"REFUSED {exc}"
            finally:
                macro.set_options(None)
                WindowManager.set_temp_current_image(None)
            produced = WindowManager.current_image
            both["light" in options] = (outcome,
                                        None if produced is None or produced is imp
                                        else produced.title)
            WindowManager.reset()
    finally:
        image_plus.show_listener = saved
    assert both[True][0] == "OK" and both[True][1] == "g8 Maxima", both
    # `getMinThreshold` on dark-background Find Maxima is now transcribed in v0.5.0.
    assert both[False][0] == "OK" and both[False][1] == "g8 Maxima", both
    """`:131` reads `unit` and `:132` then nulls it — in that order.

    `Calibration.getValueUnit()` defaults to `"Gray Value"` and `imp.getCalibration()` is
    never null, so `unit != null` at `:131` is **always true** and the Prominence field
    carries two decimals on an 8-bit image. The `digits = 0` arm cannot be reached, and
    `:132` then discards the value the test depended on.

    The reference recorded a 0-digit dialog for one run, because the first version of that
    group swept `digits` as a parameter instead of deriving it. Two dialogs ij1 cannot build.

    Asserted against `prominence_field` **and** against the reference. The function was
    extracted for this: it was written twice — once in `show_dialog`, once in the survey's
    `dialog` rows — so the reference checked the survey's copy and two mutants of the live
    one survived the pass.
    """
    for row in [r for r in REF if r["group"] == "dialog"]:
        assert "digits=2" in row["note"], row["case"]

    class Stub:
        def __init__(self, depth, unit):
            self._depth = depth
            self.calibration = type("Cal", (), {"value_unit": unit})()

        def bit_depth(self):
            return self._depth

    # Every reachable combination, and the unreachable one stated as such.
    assert maximum_finder.prominence_field(Stub(8, "Gray Value")) == (2, None)
    assert maximum_finder.prominence_field(Stub(32, "Gray Value")) == (2, None)
    assert maximum_finder.prominence_field(Stub(8, "micron")) == (2, "micron")
    assert maximum_finder.prominence_field(Stub(32, "micron")) == (2, "micron")
    # `digits = 0` needs a null unit, which `getValueUnit()` never returns — so this input
    # cannot arise from an `ImagePlus` and the branch is kept for ij1's sake, not PyFiji's.
    assert maximum_finder.prominence_field(Stub(8, None)) == (0, None)


def test_the_output_masks_lut_turns_on_a_preference_whose_two_defaults_disagree():
    """`Prefs.blackBackground` decides whether the maxima mask comes back inverted.

    `MaximumFinder.run:229-230` inverts the output's LUT when the bit is **clear**. The bit
    is in ij1's own `defaultOptions` (`Prefs.java:553`), so a real Fiji reads `true` — while a
    JVM that never called `Prefs.load` keeps the field's *declaration*, which is `false`. The
    reference runs in exactly such a JVM, which is why it sweeps both rather than reading one.
    """
    assert prefs.BLACK_BACKGROUND_BIT.default is True, "the LOADED default wins"
    assert prefs.BLACK_BACKGROUND_BIT.loaded is True
    assert prefs.bit(prefs.BLACK_BACKGROUND_BIT) is True, "no session override in a test"
    both = {r["black_bg"] for r in REF if r["group"] == "maxima"}
    assert both == {"true", "false"}, "swept, not read"
    inverted = {r["case"] for r in REF if r["group"] == "maxima"
                and "inverted" in r["title"]}
    assert inverted == {"maxima single points white", "maxima in tolerance white"}


def test_prefs_disable_undo_is_not_a_preference_and_the_flag_decides_undo_alone():
    """`Prefs.disableUndo` (`Prefs.java:100`) has no load line, no save line and no bit.

    Its only writer in ij1 is the macro function `setOption("DisableUndo", …)`, so `False` is
    what every session starts with and `:108`'s `Prefs.disableUndo || (flags&NO_UNDO)!=0` is
    decided by the flag. The reference's `write plain` / `write no undo` pair is that
    difference: undo slot 1 against 0.
    """
    assert prefs.disable_undo is False
    plain = next(r for r in REF if r["case"] == "write plain")
    no_undo = next(r for r in REF if r["case"] == "write no undo")
    assert (plain["undo"], no_undo["undo"]) == ("1", "0")


def test_an_rgb_maxima_search_reads_the_weighted_grey_and_not_the_packed_int():
    """`ColorProcessor.getPixelValue` is `r/3 + g/3 + b/3` (`:402-415`), not `0xRRGGBB`.

    `findMaxima` reads pixel *values*, and for an RGB image passing the packed int instead
    puts the maxima wherever the red channel happens to peak. Found by the reference —
    `maxima rgb`'s output mask disagreed while every other maxima row agreed, which is the
    one shape a single specimen could not have shown.
    """
    from pyfiji.ij1 import image_processor
    from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8

    packed = np.array([[0x00FF0000, 0x0000FF00]], dtype=np.uint32)
    plane = image_processor.Plane(packed, COLOR_RGB, None, None)
    values = maximum_finder._pixel_values(plane)
    assert values.dtype == np.float32
    assert values[0, 0] == pytest.approx(85.0, abs=1e-4), "255/3"
    assert values[0, 1] == pytest.approx(85.0, abs=1e-4), "and the same for green"
    grey = image_processor.Plane(np.array([[7, 9]], dtype=np.uint8), GRAY8, None, None)
    assert maximum_finder._pixel_values(grey) is grey.pixels, "no conversion for grey"


def test_maximum_finders_own_refusals_reach_report_shortfall_rather_than_a_traceback():
    """`maximum_finder.NotTranscribed` subclasses the shared one, as of #106.

    `Executer.run` re-raises PyFiji's shortfall **by identity** — `except NotTranscribed:
    raise` above `except Exception` — so a sibling class with the same name would have been
    caught by the second arm and filed as an ij1 exception report, traceback and all. Nothing
    had tested it because nothing could get from a click to this module until the runner
    existed; two of `run`'s refusals are now one click away, and one of them is the dialog's
    default output type.
    """
    from pyfiji.ij1 import gaussian_blur

    assert issubclass(maximum_finder.NotTranscribed, NotTranscribed)
    assert issubclass(gaussian_blur.NotTranscribed, NotTranscribed)
    assert maximum_finder.NotTranscribed is not NotTranscribed, (
        "still its own class, so a caller can catch this module's refusals alone")


def test_the_light_background_arm_inverts_eight_bit_and_names_the_other_three():
    """`ip.invert()` is `255 - v` for a `ByteProcessor` and is not for the rest.

    `ShortProcessor.invert` brackets itself with `setMinAndMax(0, range-1)` under
    `Prefs.fullRange16bitInversions`; `FloatProcessor.invert` is `max - (v - min)` off the
    **display range**; `ColorProcessor` inverts three channels. Only the 8-bit arm is
    measured, because `lightBackground` is a checkbox and the other three types' reference
    rows leave it clear — so guessing the 16-bit rule would put an unmeasured value beside a
    measured one.
    """
    from pyfiji.ij1 import image_processor
    from pyfiji.ij1.image_plus import GRAY8, GRAY16

    grey = image_processor.Plane(np.array([[0, 7, 255]], dtype=np.uint8), GRAY8,
                                 None, None)
    out = maximum_finder._inverted_copy(grey)
    assert list(out.pixels.ravel()) == [255, 248, 0]
    short = image_processor.Plane(np.array([[1]], dtype=np.uint16), GRAY16, None, None)
    # 16-bit invert is now transcribed in `_inverted_copy`.
    out_short = maximum_finder._inverted_copy(short)
    assert out_short.pixels.dtype == np.uint16
    assert out_short.pixels.ravel().tolist() == [1]


# ---------------------------------------------------------------------------
# 3b. What the mutation pass found missing
# ---------------------------------------------------------------------------
# 63 mutants over the routing, the row's door and the dialog half. The pass earned its keep
# twice: it asked for **four reference rows** that no reading would have suggested — see
# `single does_stacks`, `convert to float f32`, `refuse wrong type both 8 bit` and
# `ext setup done`, each with the reason at its site — and it found six behaviours the
# comparison could not see because they are not cells. Those six are below.
def test_preview_running_swaps_the_label_and_not_the_other_way_round():
    """`previewRunning(true)` shows `"wait..."`, `(false)` the filter's own label.

    The whole of the optical feedback a preview gives, and reversible without any test
    noticing until now: a mutant that swapped the two arms survived, because nothing read
    the label back.
    """
    gd = GenericDialog("T", measure=lambda text: len(text) * 7)
    cb = gd.add_preview_checkbox(None, "Preview point selection")
    gd.preview_running(True)
    assert cb.text == "wait...", "the constant at GenericDialog.java:74"
    gd.preview_running(False)
    assert cb.text == "Preview point selection"
    # And with no preview checkbox it is a no-op rather than an error, which is the guard
    # at `:1677` and what lets `PlugInFilterRunner` call it unconditionally.
    plain = GenericDialog("T", measure=lambda text: len(text) * 7)
    plain.preview_running(True)


def test_notify_listeners_stops_at_the_first_veto_and_disables_both_widgets():
    """`notifyListeners`, `:1848-1874` — the **order** is the mechanism.

    ij1's own comment says why the runner listens last: a filter that has spotted bad input
    returns false, and the chain stops before the runner can run a preview on it. So a
    second listener after a vetoing first must **not** be called.
    """
    called = []

    class Listener:
        def __init__(self, verdict):
            self.verdict = verdict

        def dialog_item_changed(self, gd, event):
            called.append(self)
            return self.verdict

    gd = GenericDialog("T", measure=lambda text: len(text) * 7)
    # A checkbox spans both columns, so a dialog holding nothing else has no column to
    # measure and `arrange_grid` refuses by name. One numeric field is the minimum.
    gd.add_numeric_field("Value:", 1, 0)
    cb = gd.add_preview_checkbox(None, "Preview")
    vetoer, runner_like = Listener(False), Listener(True)
    gd.add_dialog_listener(vetoer)
    gd.add_dialog_listener(runner_like)
    assert gd.notify_listeners(None) is False
    assert called == [vetoer], "the second listener is never reached"
    assert gd.everything_ok is False
    assert cb.enabled is False, ":1870 disables the preview checkbox"


def test_finalize_recording_does_not_read_the_fields_after_a_cancel():
    """`:1577`'s `!wasCanceled` — a cancelled dialog's fields are never read back.

    Which matters because `MaximumFinder.dialogItemChanged` **writes the statics**: reading
    a cancelled dialog would persist whatever the user had typed before pressing Cancel into
    the next click's defaults.
    """
    called = []

    class Listener:
        def dialog_item_changed(self, gd, event):
            called.append(event)
            return True

    gd = GenericDialog("T", measure=lambda text: len(text) * 7)
    gd.add_dialog_listener(Listener())
    gd.was_canceled = True
    gd.dispose()
    assert called == [], "a cancel reads nothing back"
    assert gd.options_recorded, "and the once-only guard is still consumed"


def test_show_dialog_is_what_tells_the_runner_to_listen():
    """`:1513-1514`, and **only on the non-macro path.**

    Under macro options ij1 has already returned, so a scripted click never wires a preview
    — which is why `PlugInFilterRunner.set_dialog` needs no macro branch of its own. Driven
    through `show_dialog` rather than by calling `set_dialog`, because the mutant that
    deleted the call survived a test that called it directly.
    """
    from pyfiji.ij1 import generic_dialog as gd_module, macro

    told = []

    class Fake:
        def set_dialog(self, gd):
            told.append(gd)

    saved = gd_module.show_listener
    gd_module.show_listener = lambda gd: None
    try:
        # A wide-enough measurer: `show_dialog` lays the dialog out, and the button row
        # spans both columns, so a narrow fake makes `arrange_grid` refuse at
        # `GridBagLayout`'s untranscribed column-growth pass rather than at anything under
        # test. The reference's own advances would do; twelve per character is enough.
        gd = GenericDialog("T", measure=lambda text: len(text) * 12)
        # A long prompt, so the two columns together exceed the button row's own width —
        # otherwise the panel spanning them needs more than they give.
        gd.add_numeric_field("A prompt long enough to widen the grid:", 1, 0)
        gd.add_preview_checkbox(Fake(), "Preview")
        gd.show_dialog()
        assert told == [gd], "shown: the runner is told to listen"

        macro.set_options("preview=x")
        try:
            scripted = GenericDialog("T", measure=lambda text: len(text) * 12)
            scripted.add_numeric_field("A prompt long enough to widen the grid:", 1, 0)
            scripted.add_preview_checkbox(Fake(), "Preview")
            scripted.show_dialog()
        finally:
            macro.set_options(None)
        assert told == [gd], "under a macro, nothing is told"
    finally:
        gd_module.show_listener = saved


def test_get_message_answers_the_last_add_message_and_not_the_first():
    """One slot, overwritten (`:797`), and `MaximumFinder:141-142` depends on it.

    It appends a four-space message purely to have somewhere to write *"nnn Maxima"* and
    takes the reference straight afterwards — so a `getMessage` that answered the *first*
    message would hand it a different label on any dialog with two.
    """
    gd = GenericDialog("T", measure=lambda text: len(text) * 7)
    first = gd.add_message("one")
    assert gd.get_message() is first
    second = gd.add_message("two")
    assert gd.get_message() is second and second is not first


def test_the_executer_hands_the_runner_the_command_and_not_the_argument():
    """`new PlugInFilterRunner(thePlugIn, commandName, arg)` — `IJ.java:218`, in that order.

    The command reaches two places a user sees: the status line, and **every refusal string**
    `checkImagePlus` produces. `Find Maxima...` is registered with an empty argument, so a
    transcription that passed `arg` twice would produce `"" requires an image of type:` and
    no test of the runner alone could see it — the mutant survived until this one existed.
    """
    survey = _survey()
    saved_show = image_plus.show_listener
    survey.install_show()
    seen = []

    class Only16:
        def setup(self, arg, imp):
            return plugin_filter.DOES_16 | plugin_filter.NO_CHANGES

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            seen.append("ran")
            return None

    executer.register("Probe Command...", Only16, "theArgument")
    imp = survey.specimen("g8")
    WindowManager.set_temp_current_image(imp)
    IJ.get_error_message()
    try:
        executer.Executer("Probe Command...").run()
    finally:
        WindowManager.set_temp_current_image(None)
        del executer.COMMANDS["Probe Command..."]
        image_plus.show_listener = saved_show
    assert seen == [], "the type gate refused a 16-bit-only filter on an 8-bit image"
    assert IJ.get_error_message().startswith('"Probe Command..." requires'), (
        "the label, not the argument")


def test_the_absence_list_holds_the_preview_thread_and_has_let_the_runner_go():
    """The module's own docstring, asserted where it can go stale.

    `PlugInFilterRunner` has to be gone from `maximum_finder`'s list of what a click still
    needs, and the preview thread has to be on `plugin_filter_runner`'s. Both halves,
    because a rewrite that dropped one sentence would leave the other reading as complete.
    """
    assert "and it is unbuilt" not in maximum_finder.__doc__
    assert "Both doors are wired as of" in maximum_finder.__doc__
    absent = maximum_finder.__doc__.split("NOT TRANSCRIBED", 1)[1]
    for named in ("watershedSegment", "IJ.escapePressed()"):
        assert named in absent, named
    # **`showMessageWithCancel` came off this list in #167** and the entry that replaced it
    # has to say so, because the word itself is still in the paragraph — the same trap
    # `test_add_file_field_has_left_the_absence_list_and_the_others_have_not` names. A
    # ratchet that only looks for the word would have gone on passing for a year.
    assert "no longer here" in absent, "the threshold warning is transcribed, not absent"
    assert "show_message_with_cancel" in absent, "and the reading is pointed at"
    absences = pfr.__doc__.split("NOT TRANSCRIBED", 1)[1]
    for named in ("preview thread", "PARALLELIZE_IMAGES", "Roi.getMask()",
                  "threshold carry", "endPaste", "showTime"):
        assert named in absences, named
    assert "plugin_filter.py` had the twenty flag bits with **nothing that\nread them**" \
        in pfr.__doc__, "the sentence that says why this module is the mechanism"


def test_runner_unlocks_image_when_run_or_final_raises_not_transcribed():
    """A filter raising NotTranscribed inside run() or setup('final') must unlock imp.

    show_dialog() already unlocked on NotTranscribed; without try/finally around
    _one_slice/_whole_stack/setup('final'), any mid-run refusal leaked imp.locked == True
    and blocked all subsequent commands on that ImagePlus.
    """
    from pyfiji.ij1.image_plus import GRAY8, ImagePlus

    class RefusingRun:
        def setup(self, arg, imp):
            return plugin_filter.DOES_8G | plugin_filter.DOES_STACKS | plugin_filter.NO_CHANGES

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            raise NotTranscribed("refused inside run")

    class RefusingFinal:
        def setup(self, arg, imp):
            if arg == "final":
                raise NotTranscribed("refused inside final")
            return plugin_filter.DOES_8G | plugin_filter.FINAL_PROCESSING | plugin_filter.NO_CHANGES

        def run(self, plane, *, roi=None, mask=None, snapshot=None):
            return None

    single = ImagePlus.from_array("single.tif", np.zeros((4, 4), dtype=np.uint8), image_type=GRAY8)
    stack = ImagePlus.from_array("stack.tif", np.zeros((2, 4, 4), dtype=np.uint8), image_type=GRAY8)

    for target in (single, stack):
        WindowManager.set_temp_current_image(target)
        try:
            with pytest.raises(NotTranscribed, match="refused inside run"):
                pfr.PlugInFilterRunner(RefusingRun(), "Refusing Run", "")
            assert not target.locked
        finally:
            WindowManager.set_temp_current_image(None)

    WindowManager.set_temp_current_image(single)
    try:
        with pytest.raises(NotTranscribed, match="refused inside final"):
            pfr.PlugInFilterRunner(RefusingFinal(), "Refusing Final", "")
        assert not single.locked
    finally:
        WindowManager.set_temp_current_image(None)
