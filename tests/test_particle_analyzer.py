"""`Analyze ▸ Analyze Particles...` — [#564](https://github.com/aseeber/PyFiji/issues/564).

`docs/wayfinder/particle-rows.md` is the reading. This file is the evidence, and it has
**three** kinds of it, which is worth naming because the ticket asked for a fourth and this
desktop could not supply it:

1. **The committed cell**, `docs/wayfinder/command-effects.tsv:348`, driven on both of
   ADR 0014's specimens through `command_survey.precondition` — the same builder every other
   row test uses, with the reference's own `rt.show("Results")` staged beside it, because the
   window that line opens is what decides which `ResultsTable` the measurements land in.
2. **A closure property**, which is the one an arithmetic defect would break and a cell
   would not: with no size, circularity or edge filter, the particles' pixel counts must sum
   to the number of in-threshold pixels the selection contains. Both specimens satisfy it and
   so does a hand-built board of four particles.
3. **A board whose answers are countable by eye** — a solid square, a ring with one hole, a
   single pixel and a diagonal pair — which is where the options that *change* a count are
   graded: `Include holes`, the size filter and `Exclude on edges`.

**NO ij1 REFERENCE WAS TAKEN AND THE TICKET ASKED FOR ONE.** Its text says to grade the
counts *"against particle counts and measurements taken from ij1 under `jjs` on the same
specimens"*. `jjs` lives in `C:\\Utility\\Fiji.app`'s bundled JRE, outside the directories
this session may read, and no `java` is on its path at all — so the instrument was
unavailable rather than declined, and nothing here is a reference in
`docs/agents/measuring.md`'s sense. What that costs is stated plainly: items 2 and 3 above
can catch an arithmetic defect and cannot catch a *shared* one — if `Wand`, `PolygonFiller`
and `FloodFiller` all disagreed with ij1 in the same direction, the sum would still close.

**The risk is not uniform across those three and the difference is the useful part.**
`Wand` and `polygon_filler.traced_polygon_mask` are graded against ij1 already, by
`tests/test_find_maxima.py` against a reference taken under `jjs`; `FloodFiller.fill` by
`Fill Holes`' own cells; and `Analyzer.saveResults` by `command-effects.tsv:347` in
`tests/test_analyzer.py`. **`FloodFiller.particleAnalyzerFill` is graded by nothing of
ij1's** — it is new, its one call site is this class, and the span-widening finding is a
reading of the Java rather than a measurement of it. A later ticket with the desktop should
take `particle-reference.tsv`, and that is what it would settle first.
"""
from __future__ import annotations

import csv
import pathlib
import sys
import threading

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import command_survey as cs  # noqa: E402

from pyfiji.ij1 import (  # noqa: E402
    analyzer, executer, fonts, generic_dialog, macro, particle_analyzer as pa, prefs,
    text_window,
)
from pyfiji.ij1.ij import IJ  # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus  # noqa: E402
from pyfiji.ij1.image_processor import NO_LUT_UPDATE  # noqa: E402
from pyfiji.ij1.results_table import ResultsTable  # noqa: E402
from pyfiji.ij1.roi import Roi  # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402

LABEL = "Analyze Particles..."
PATH = "Analyze > Analyze Particles..."
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"


def cell_row():
    """The committed row and its line number, read off the file rather than retyped."""
    with EFFECTS.open(encoding="utf-8", newline="") as handle:
        for lineno, row in enumerate(csv.DictReader(handle, delimiter="\t"), start=2):
            if row["paths"] == PATH:
                return row, lineno
    raise AssertionError(PATH)


ROW, LINENO = cell_row()


@pytest.fixture(autouse=True)
def _clean():
    """Everything this row writes that outlives it, put back.

    Four stores and the first is the one a leak would be invisible in: `staticOptions` is
    set to the dialog's answer on every run (`:425`), so a test that left it at 0 would give
    the next one a dialog ij1 would not have opened — `test_circular_roi_maker`'s finding,
    one module over, and the reason that file restores `save_radius`.
    """
    saved_name = threading.current_thread().name
    saved_options = pa._static_options
    prefs.reset()
    yield
    pa._static_options = saved_options
    pa._static_min_size, pa._static_max_size = pa.DEFAULT_MIN_SIZE, pa.DEFAULT_MAX_SIZE
    pa._static_min_circularity, pa._static_max_circularity = 0.0, 1.0
    pa._static_show_choice = pa.NOTHING
    pa._pixel_units = False
    pa.set_results_table(None)
    pa.set_summary_table(None)
    analyzer.set_results_table(None)
    analyzer._load_statics()
    prefs.reset()
    macro.set_options(None)
    macro.reset_abort()
    threading.current_thread().name = saved_name
    generic_dialog.measurer = None
    generic_dialog.show_listener = None
    text_window.show_listener = None
    WindowManager.reset()


# ===========================================================================
# 1. The row: the partition moves, once
# ===========================================================================

def test_the_row_runs_and_declares_no_gap():
    """`NeedsMechanism`'s neighbour rather than `NeedsMechanism`: this label has been
    `an unbuilt arm` since [#502](https://github.com/aseeber/PyFiji/issues/502) — in
    `MENU_ROWS` with an empty `BUILT_LABELS` — so the move is `an unbuilt arm` -> `runs` and
    not the queue's. `executer.is_built` is what `classify_row` asks and
    `tests/test_menu_marks.py` is what keeps the answer honest for the rows it says no to.
    """
    assert LABEL not in executer.MECHANISM_GAPS
    factory, arg = executer.COMMANDS[LABEL]
    assert factory is pa.ParticleAnalyzer
    assert arg == pa.MENU_ROWS[LABEL] == ""
    assert pa.BUILT_LABELS == (LABEL,)
    assert executer.is_built(factory, LABEL) is True
    ours, commands = cs.pyfiji_rows()
    shown = [r for r in ours if r["path"] == PATH]
    assert len(shown) == 1
    assert cs.classify_row(shown[0], commands) == "runs"


def test_no_arm_of_the_running_row_buys_a_queue_entry():
    """**Ten** named arms, none of them a mechanism. `_refuse` raises each by name and
    `command_survey.mechanism_named` must find nothing in any of them: a queue entry means a
    *label* waiting on a mechanism, and every one of these sits inside a row that runs —
    `threshold_adjuster.NOT_TRANSCRIBED`'s contract and `contrast_adjuster`'s shape.

    **Ten → nine with [#621](https://github.com/aseeber/PyFiji/issues/621)**, which built
    `ij.plugin.filter.ThresholdToSelection` and so paid `composite` — the first of these ten
    to leave, after #564 wrote all ten on one commit. What leaving looks like is worth the
    sentence, because this set is the only place it is visible: an arm does not get re-worded
    or re-pointed when it lands, it is **deleted**, and the row it sat inside has run the
    whole time either way.

    **NINE → TEN WITH [#638](https://github.com/aseeber/PyFiji/issues/638), WHICH IS THE
    FIRST TIME THIS SET HAS GROWN SINCE #564 WROTE IT**, and the count went *up* on a
    landing that built an arm. `show` named all eight *Show:* values; that ticket built the
    two `Overlay` ones and the five raster ones stayed, which is a subtraction — but the
    sentence it replaced had bundled `Overlay Masks`' one missing colour in with the seven
    output images, and `getMaskColor:1080-1096` is neither an output image nor a missing
    method. It is a **LUT file in the install**, declined by `roi.get_group_color`'s ruling,
    so it needed a key of its own rather than a clause in somebody else's.

    So this count is *not* the number of unbuilt arms and never was: it is the number of
    **sentences**, and a landing can raise it by splitting one that had been saying two
    things. That is the same hazard `ij1/shape_roi.py` named for classes, arriving for
    option words — and it is why the set is pinned by name here rather than by `len`.

    **`display` left with the Display-results ticket**, built rather than reworded:
    `ResultsTable.add_results`/`update_results` serve `:977` and `:649`, and §6 below grades
    them.

    **`summary` left with B4-6**, built rather than reworded:
    `ResultsTable.get_default_heading`, `update_slice_summary`, `add_means`, and `add_mean`
    serve `:591` and `:653`, and §7 below grades them.
    """
    # **`manager` left with Batch 5 (`B5-2`)**, built rather than reworded:
    # `add_to_roi_manager` now routes particles directly to `RoiManager` (`:1032`).
    # **`redirect` left with Batch 15 (`B15-4`)**: `analyzer.get_redirect_image`
    # and `ParticleAnalyzer.analyze:504-512` now resolve redirected measurements.
    # **`show`, `circularity`, `insitu`, and `four` left with Batch 26 (`B26-1`)**.
    assert set(pa.NOT_TRANSCRIBED) == {"glasbey", "rgb"}
    for arm, sentence in pa.NOT_TRANSCRIBED.items():
        with pytest.raises(NotTranscribed) as raised:
            pa._refuse(arm)
        assert sentence in str(raised.value), arm
        assert cs.mechanism_named(sentence) is None, arm


#: Which of the ten arms a **macro keyword** reaches, and the keyword that reaches it.
#: `Macro.trimKey` cuts a label at its first space and lower-cases it, so *Display results*
#: is `display` and *Add to Manager* is `add` — which is why these are one word each and
#: why `four` and `in_situ` are not labels at all (`showDialog:299-304` reads them off the
#: options string directly).
#:
#: Five of the nine, and the four that are missing are missing for reasons worth naming:
#: `circularity` needs a **field** rather than a box, `redirect` needs *Set Measurements...*,
#: `rgb` needs a thresholded RGB image this application cannot produce, and `show` is here
#: twice over — once through `Show:` and once through *Overlay*, which is the pair
#: `analyzeParticle:937-941` folds into one arm.
#:
#: **`composite` left this table with [#621](https://github.com/aseeber/PyFiji/issues/621)**,
#: and it left by being *built* rather than by becoming unreachable — the keyword still
#: reaches `analyzeParticle:915-921`, the statements there now run, and
#: `tests/test_selection_create.py` is where that arm is graded. A keyword whose arm lands
#: has to be deleted from here rather than left with its `pytest.raises`, which is the one
#: maintenance step a table keyed by *what refuses* cannot be reminded of by anything but a
#: red test.
#:
#: **`display` left the same way**, when `ResultsTable.add_results` built `saveResults:977`;
#: its keyword now reaches the rows §6 counts.
#:
#: **`summarize` left with B4-6**; its keyword now reaches the summary table §7 grades.
#: **`manager` left with Batch 5 (`B5-2`)**; `"add"` now adds to `RoiManager`.
ARMS_BY_KEYWORD = {
    "show=[Overlay Masks]": "glasbey",
}


@pytest.mark.parametrize("keyword,arm", sorted(ARMS_BY_KEYWORD.items()))
def test_each_option_that_cannot_be_served_refuses_when_a_macro_asks_for_it(keyword, arm):
    """The arms driven through the row rather than through `_refuse`, which is what says the
    *door* is where the sentence claims and not merely that the sentence exists.

    A board with four particles, so every arm that needs one to have been found is reached:
    `composite` and `show` fire inside `analyzeParticle`, `display` and `summary` on the way
    in or out of the scan, `manager` at the first particle counted, and `four` in
    `showDialog` before any pixel is read.
    """
    imp = thresholded(board())
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    with pytest.raises(NotTranscribed) as raised:
        executer.run_with_options(LABEL, keyword, imp)
    assert pa.NOT_TRANSCRIBED[arm] in str(raised.value), keyword


def test_clear_results_with_a_results_window_open_empties_it_and_then_measures_into_it(app):
    """`analyze:570-573`, the branch of §1's fork that nobody would predict from the
    checkbox's name.

    *Clear results* with *Display results* **clear** and a Results window open does three
    things in one statement each: it runs `Clear Results` as a command, it **closes the
    window**, and it then throws away the private table it had just made and measures into
    the accumulator after all. So the arm selected by the window is itself abandoned when
    the other box is ticked — which is why the cell's two conditions have to be staged
    together and why this is the one arm of the fork with an observable of its own.

    It is also the arm that caught a live defect on the way in: the first draft spelled
    `:571` as `IJ.run("Clear Results")` and `ij1/ij.py`'s `IJ` has no `run` — the port's
    `IJ.run(String)` is `executer.run`. Unreachable from the measured cell and from every
    other test here, because all of them leave one of the two conditions false; this is
    `scale_dialog.run:60`'s `NameError` one module over (#553), found by writing the test
    rather than by a click.
    """
    seed_results_window()
    assert analyzer.get_results_table().size() == 2
    imp = thresholded(board())
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "clear", imp)
    rt = analyzer.get_results_table()
    assert imp.roi is None
    # Four particles, into the accumulator `:573` went back for, with the seeded two gone.
    assert rt.size() == 4
    assert sorted(rt.get_column("Area")) == [1.0, 2.0, 9.0, 24.0]
    assert WindowManager.get_frame("Results") is None


def test_the_three_options_that_are_served_change_a_count_rather_than_refusing():
    """The control for the test above, and the reason it is not vacuous: `exclude`,
    `include` and `record` go through the same `getNextBoolean` reads and the same scan, and
    every one of them **runs**. So the six above refuse because of what they ask for and not
    because any macro keyword refuses."""
    for keyword in ("exclude", "include", "record", "clear"):
        imp = thresholded(board())
        WindowManager.add_image(imp)
        WindowManager.set_current_image(imp)
        executer.run_with_options(LABEL, keyword, imp)
        assert imp.roi is None, keyword


def test_no_sentence_is_spelled_in_this_file():
    """This file reads the sentences off the module; it must not contain one.

    `tools/prose_pins` and `tools/claim_audit` both sweep `git ls-files`, so a fixture that
    spelled a refusal would be read as a live claim — #241's and #235's defect, twice.

    **The window is 56 characters where `tests/test_threshold_adjuster.py`'s is 48, and the
    widening is derived rather than chosen**: the rule is *wider than any identifier these
    sentences contain*, because a run shorter than one catches a call this file legitimately
    makes rather than a copy of a sentence. The longest is
    `ij.plugin.frame.RoiManager.add(ImagePlus,Roi,int)` at 49, so 48 was below the floor the
    rule sets and the assertion below is what found it. 56 is one token longer and shorter
    than any clause in any of the ten.
    """
    window = 56
    text = pathlib.Path(__file__).read_text(encoding="utf-8")
    for sentence in pa.NOT_TRANSCRIBED.values():
        longest = max(len(word) for word in sentence.split())
        assert longest < window, "the window must be wider than any identifier in it"
        for start in range(0, len(sentence) - window):
            assert sentence[start:start + window] not in text, sentence[start:start + window]


# ===========================================================================
# 2. The committed cell, both specimens, every term it carries
# ===========================================================================

def seed_results_window():
    """`tools/command_effects.js:2234-2239` — the two-row table **and its window**.

    The window is the whole point and is why this helper is not
    `tests/test_analyzer.py::seed_system_table` imported: `analyze:567` asks
    `WindowManager.getFrame("Results")` and takes a *private* `ResultsTable` when the answer
    is non-null, so without the door the row would measure into the displayed accumulator
    and move a term the reference's column does not carry. `IJ.getTextPanel`'s own docstring
    is where that door is explained.
    """
    from pyfiji.ui.text_window import TextWindow

    text_window.show_listener = TextWindow
    rt = ResultsTable()
    rt.increment_counter(); rt.add_value("X", 1); rt.add_value("Y", 2)
    rt.increment_counter(); rt.add_value("X", 3); rt.add_value("Y", 4)
    analyzer.set_results_table(rt)
    rt.show("Results")
    return rt


@pytest.fixture
def staged(request, tmp_path, app):
    """One specimen's precondition plus the Results window, with no row run yet."""
    which = getattr(request, "param", "a")
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    seed_results_window()
    IJ.logs.clear()
    macro.reset_abort()
    return which, WindowManager.current_image, directory


def test_the_cell_is_where_the_prose_says_it_is():
    assert LINENO == 348
    assert ROW["klass"] == "ij.plugin.filter.ParticleAnalyzer"
    assert ROW["tier"] == "invariant"


def test_the_cells_only_observable_is_the_selection_going_away():
    """Read off the file, so §2's drive is compared against the column and not against a
    string typed twice."""
    assert ROW["obs_a"] == "img.roi=0:32,32,16,16>none"
    assert ROW["obs_b"] == "img.roi=0:32,32,16,16>none"
    assert ROW["after_a"] == "img.roi=none" == ROW["after_b"]
    assert ROW["outcome_a"] == ROW["outcome_b"] == "OK"


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_committed_cell_is_reproduced_on_both_specimens(staged):
    """The row driven exactly as `command_effects.js:2334` drove it, and every term of the
    cell checked — including the four the column records by **not** carrying them.

    `img.roi` is the one that moves. `img.px`, `rt`, `nimg` and `undo` are the ones that do
    not, and they are asserted because this row touches all four on its way: it fills the
    image outside the selection and every particle inside it before `:652` puts the pixels
    back, it opens a `ResultsTable`, and it runs under a `PlugInFilterRunner` that would arm
    the undo slot for any filter not carrying `NO_CHANGES`.
    """
    which, imp, directory = staged
    before_pixels = imp.plane().copy()
    before_images = len(WindowManager.images)
    system_rows = analyzer.get_results_table().size()
    assert imp.roi == Roi(32, 32, 16, 16)

    threading.current_thread().name = "Run$_test_particle_analyzer"
    macro.set_options("path=" + str(directory / "o.tif").replace("\\", "/"))
    try:
        executer.run(LABEL)
    finally:
        macro.set_options(None)

    assert imp.roi is None                                   # img.roi=...>none
    assert np.array_equal(before_pixels, imp.plane())        # no img.px term
    assert analyzer.get_results_table().size() == system_rows == 2        # no rt term
    assert len(WindowManager.images) == before_images  # no nimg term
    assert imp.changes is True                               # chg=1, unmoved


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_selection_is_deleted_and_not_restored_because_this_is_slice_one_of_a_stack(staged):
    """`:282`'s guard, driven rather than predicated. `restores_selection` is the one-line
    form `tests/test_analyze_rows.py` grades; this is the same claim with the whole runner
    behind it, and it is what says `save_roi` was taken and then not spent."""
    which, imp, directory = staged
    plugin = pa.ParticleAnalyzer()
    threading.current_thread().name = "Run$_test_particle_analyzer"
    macro.set_options("path=x")
    try:
        from pyfiji.ij1.plugin_filter_runner import PlugInFilterRunner

        runner = PlugInFilterRunner(plugin, LABEL, "")
    finally:
        macro.set_options(None)
    assert plugin.save_roi == Roi(32, 32, 16, 16)
    assert plugin.process_stack is False
    assert plugin.slice == 1 < imp.stack_size()
    assert imp.roi is None
    assert runner.ip_changed is False


# ===========================================================================
# 3. The closure property: what the scan must account for
# ===========================================================================

def analyse(imp, options=0, rect=None, min_size=0.0, max_size=float("inf")):
    """One analysis through the public constructor, into a table of its own.

    `SHOW_NONE` is `OR`ed in by every caller because the constructor decodes it into
    `showChoice = NOTHING` (`:216-217`) — the only *Show:* value this port serves — so a
    test that left it out would be asking for whatever `showChoice` defaulted to rather than
    for the one the shipped dialog opens on.
    """
    out = ResultsTable()
    plugin = pa.ParticleAnalyzer(pa.SHOW_NONE | options, 19, out, min_size, max_size)
    assert plugin.analyze(imp, imp.processor(), rect=rect) is True
    return plugin, out


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_particles_account_for_every_in_threshold_pixel_of_the_selection(staged):
    """**The oracle no cell carries**, on the reference's own specimens.

    With no size filter, no circularity filter and no edge exclusion, every pixel of the
    selection inside the threshold belongs to exactly one particle and no pixel outside it
    belongs to any — so the measured `Area` column must sum to the in-threshold count. On an
    uncalibrated image `Area` is `pixelCount`, which is the quantity `:929` filters on, so
    this closes the loop between the mask the wand and the filler built and the statistics
    taken through it.

    It is a **closure** property and not a reference: it would survive a wand and a filler
    that were wrong together. The file docstring says what that costs.
    """
    which, imp, directory = staged
    plugin, out = analyse(imp, rect=(32, 32, 16, 16))
    box = imp.plane()[32:48, 32:48]
    inside = int(((box >= imp.min_threshold) & (box <= imp.max_threshold)).sum())
    assert inside > 0, "a specimen with nothing in range would make this vacuous"
    assert sum(out.get_column("Area")) == inside
    assert out.size() == plugin.particle_count
    # Both specimens come out as **one** particle, which is a fact about the formula
    # `command_effects.js` generates them with rather than about this port: slice 1 of each
    # is a plane of `(ax+by+c) % m`, so the in-range values form one 8-connected band.
    assert plugin.particle_count == 1


@pytest.mark.parametrize("staged", ["a", "b"], indirect=True)
def test_the_measurements_are_the_same_ones_numpy_takes_of_the_same_pixels(staged):
    """`Analyzer.saveResults` writes `AREA+MEAN+MIN_MAX` (`measurements=19`, the fixture's
    own word), and with one particle covering every in-threshold pixel those four are
    computable here without going through any of the port's statistics code.

    The point is the *mask*: a transcription that handed `get_statistics` the traced polygon
    rather than the flood-filled region would agree on `Area` for a particle with no holes
    and disagree on `Mean` the moment one had any. `test_a_ring_loses_its_hole_unless_the_box_is_ticked`
    is the case where the two answers differ; this is the case where they must not.
    """
    which, imp, directory = staged
    _plugin, out = analyse(imp, rect=(32, 32, 16, 16))
    box = imp.plane()[32:48, 32:48].astype(np.float64)
    keep = box[(box >= imp.min_threshold) & (box <= imp.max_threshold)]
    assert out.get_column("Area")[0] == len(keep)
    assert out.get_column("Mean")[0] == pytest.approx(keep.mean(), abs=5e-4)
    assert out.get_column("Min")[0] == keep.min()
    assert out.get_column("Max")[0] == keep.max()


# ===========================================================================
# 4. A board whose answers are countable by eye
# ===========================================================================

def board(edge=False):
    """Four particles in a 12x12 plane, and each one is there for a different question.

        (1,1)-(3,3)   a solid 3x3                     -> 9 pixels, no hole, no edge
        (2,6)-(6,10)  a 5x5 with (4,8) punched out    -> 24 or 25, depending on the box
        (2,9)         one pixel                       -> the r.width==1 mask case
        (9,9),(10,10) a diagonal pair                 -> 8-connected trace, 4-connected fill

    `edge=True` adds a fifth at `(10,0)`, which touches the top row and **is not diagonally
    adjacent to anything**. That second clause is the whole of why the pixel is at column 10
    rather than at the origin: a particle at `(0,0)` is 8-connected to the 3x3 at `(1,1)`, so
    the wand traces the two as one and `Exclude on edges` then removes both — which is ij1's
    own behaviour, was measured on the way to this fixture, and would have made the count
    below a test of the wand's connectivity rather than of the edge test.
    """
    a = np.zeros((12, 12), np.uint8)
    a[1:4, 1:4] = 200
    a[2:7, 6:11] = 200
    a[4, 8] = 0
    a[9, 2] = 200
    a[9, 9] = 200
    a[10, 10] = 200
    if edge:
        a[0, 10] = 200
    return a


def thresholded(array, lo=100, hi=255):
    imp = ImagePlus("board", array[None, :, :])
    imp.set_threshold(lo, hi, NO_LUT_UPDATE)
    return imp


def test_the_board_comes_out_as_four_particles_of_the_sizes_a_reader_can_count():
    plugin, out = analyse(thresholded(board()))
    assert plugin.particle_count == 4
    assert sorted(out.get_column("Area")) == [1.0, 2.0, 9.0, 24.0]


def test_a_ring_loses_its_hole_unless_the_box_is_ticked():
    """`floodFill = (options&INCLUDE_HOLES)==0` (`:478`) — the one option whose sense is
    inverted in the source, and the only one on this board that changes a number.

    24 against 25 is the hole; `Min` is the sharper half, because a mask that kept the hole
    measures the 0 inside it and one that cut it out never sees a pixel below 200.
    """
    _plugin, flooded = analyse(thresholded(board()))
    _plugin, holes = analyse(thresholded(board()), pa.INCLUDE_HOLES)
    ring_flooded = [r for r in range(flooded.size())
                    if flooded.get_column("Area")[r] == 24.0]
    ring_holes = [r for r in range(holes.size()) if holes.get_column("Area")[r] == 25.0]
    assert len(ring_flooded) == len(ring_holes) == 1
    assert flooded.get_column("Min")[ring_flooded[0]] == 200.0
    assert holes.get_column("Min")[ring_holes[0]] == 0.0
    assert holes.get_column("Mean")[ring_holes[0]] == pytest.approx(24 * 200 / 25)


def test_the_size_filter_counts_pixels_and_not_calibrated_area():
    """`:929` filters on `stats.pixelCount`, which is why `showDialog:377-378` divides the
    typed bound by `unitSquared` rather than multiplying the measurement."""
    plugin, out = analyse(thresholded(board()), min_size=5.0)
    assert plugin.particle_count == 2
    assert sorted(out.get_column("Area")) == [9.0, 24.0]
    plugin, out = analyse(thresholded(board()), max_size=2.0)
    assert plugin.particle_count == 2
    assert sorted(out.get_column("Area")) == [1.0, 2.0]


def test_exclude_on_edges_drops_the_particle_on_the_border_and_nothing_else():
    """`:894-896`'s four comparisons, against a fifth particle placed to touch one of them.

    The board without the extra pixel is the control: `Exclude on edges` removes nothing
    from it, so the four surviving particles are evidence that the test is on the
    *selection's* bounds and not on the image's grid.
    """
    plugin, _out = analyse(thresholded(board()), pa.EXCLUDE_EDGE_PARTICLES)
    assert plugin.particle_count == 4
    plugin, out = analyse(thresholded(board(edge=True)), pa.EXCLUDE_EDGE_PARTICLES)
    assert plugin.particle_count == 4
    assert sorted(out.get_column("Area")) == [1.0, 2.0, 9.0, 24.0]
    plugin, _out = analyse(thresholded(board(edge=True)))
    assert plugin.particle_count == 5


def test_a_one_pixel_particle_is_measured_over_its_box_because_no_mask_was_set():
    """`:884`'s guard and `ImageProcessor.setRoi`'s mask rule, which together make the
    missing `else` correct. The single pixel at `(2,9)` traces a 1x1 box, so `pf.getMask` is
    never called — and the statistics must still be of that one pixel and not of the
    *previous* particle's mask, which is what a processor that kept a stale one would give."""
    plugin, out = analyse(thresholded(board()))
    ones = [r for r in range(out.size()) if out.get_column("Area")[r] == 1.0]
    assert len(ones) == 1
    assert out.get_column("Mean")[ones[0]] == 200.0


def test_the_diagonal_pair_is_one_particle_because_the_fill_widens_its_span():
    """The wand traces 8-connected and `FloodFiller.fill` is 4-connected, so a diagonal pair
    looks like it should come apart — and it does not, because `particleAnalyzerFill:162`
    widens the span by one at each end *before* seeding the rows above and below. That one
    statement is the difference between `particleAnalyzerFill` and `fill`, and this is the
    smallest input that shows it: two pixels, one particle, `Area` 2."""
    plugin, out = analyse(thresholded(board()))
    assert 2.0 in out.get_column("Area")
    assert plugin.particle_count == 4


def test_record_starts_writes_the_wands_seed_by_heading():
    """`saveResults:972-974` — the two columns written by name rather than by slot, because
    `XStart`/`YStart` are not among `ResultsTable`'s thirty-eight defaults. The seed is the
    scan's own coordinate, so for the 3x3 at `(1,1)` it is the first pixel the row-major
    walk meets."""
    _plugin, out = analyse(thresholded(board()), pa.RECORD_STARTS)
    assert out.column_exists("XStart") and out.column_exists("YStart")
    seeds = sorted(zip(out.get_column("XStart"), out.get_column("YStart")))
    assert (1.0, 1.0) in seeds and (2.0, 9.0) in seeds


# ===========================================================================
# 5. The thresholds, the fill colour and the arms that have no threshold at all
# ===========================================================================

def test_the_fill_colour_is_whichever_end_of_the_range_the_threshold_leaves_free():
    """`setThresholdLevels:848-859`, one case per type, and the 0-255 case is the one with
    no free value — which is why `:634`'s shortcut exists rather than a fill."""
    plugin, _out = analyse(thresholded(board()))
    assert (plugin.level1, plugin.level2, plugin.fill_color) == (100.0, 255.0, 0)
    plugin, _out = analyse(thresholded(board(), 0, 150))
    assert plugin.fill_color == 255
    plugin, _out = analyse(thresholded(board(), 0, 255))
    assert plugin.fill_color == 0.0


def test_a_zero_to_255_threshold_is_one_particle_covering_the_whole_image():
    """`:634`'s `done` and `FloodFiller.particleAnalyzerFill:140` are one pair of conditions
    read twice, and this is the input both are about: every pixel is in range, so the first
    trace covers the image and the scan is suppressed for the rest of the plane."""
    plugin, out = analyse(thresholded(board(), 0, 255))
    assert plugin.particle_count == 1
    assert out.get_column("Area")[0] == 144.0
    assert out.get_column("Mean")[0] == pytest.approx(board().mean())


def test_an_unthresholded_binary_image_is_guessed_and_an_unthresholded_grey_one_is_refused():
    """`setThresholdLevels:819-844`. The guard is *every pixel is 0 or 255*, and the guess
    is `255-255` with a fill colour of 64 when `Prefs.blackBackground` is set — which it is
    on this desktop (`ij-prefs-fixture.txt`'s bit 4), so the Log line at `:842` does not
    fire. A grey image gets the error dialog and a cancelled run instead."""
    assert prefs.black_background() is True
    binary = np.where(board() > 0, 255, 0).astype(np.uint8)
    imp = ImagePlus("binary", binary[None, :, :])
    out = ResultsTable()
    plugin = pa.ParticleAnalyzer(pa.SHOW_NONE, 19, out, 0, float("inf"))
    assert plugin.analyze(imp) is True
    assert (plugin.level1, plugin.level2, plugin.fill_color) == (255, 255, 64)
    assert plugin.no_threshold is True
    assert plugin.particle_count == 4

    grey = ImagePlus("grey", np.arange(144, dtype=np.uint8).reshape(1, 12, 12))
    plugin = pa.ParticleAnalyzer(pa.SHOW_NONE, 19, ResultsTable(), 0, float("inf"))
    assert plugin.analyze(grey) is False
    assert plugin.canceled is True


@pytest.mark.parametrize("dtype,lo,hi,value", [
    (np.uint16, 1000, 60000, 5000),
    (np.float32, 1.0, 2.0, 1.5),
])
def test_the_scan_reads_raw_samples_on_every_depth(dtype, lo, hi, value):
    """`:626-631`'s three arms. The 16-bit one is `getPixel`, the **raw** unsigned sample,
    and the 32-bit one is `getPixelValue` — neither goes through a calibration table, so the
    levels a particle is cut at are the ones the threshold was set with."""
    a = np.zeros((8, 8), dtype)
    a[1:4, 1:4] = value
    imp = ImagePlus("d", a[None, :, :])
    imp.set_threshold(lo, hi, NO_LUT_UPDATE)
    plugin, out = analyse(imp)
    assert plugin.particle_count == 1
    assert out.get_column("Area")[0] == 9.0
    assert out.get_column("Max")[0] == pytest.approx(value)


# ===========================================================================
# 6. The dialog: what the nine boxes do, and the picture that still does not draw
# ===========================================================================

def test_the_macro_arm_clears_every_box_and_writes_the_preference_back():
    """`:407-425`, driven. The options string carries no key any of the nine labels would
    match, so every `getNextBoolean` reads false and `staticOptions` is left at **0** — a
    write that outlives the row and that `savePreferences` would put in the file at quit.
    The team's own `264257` is what it overwrites, which is why `_clean` restores it."""
    pa._static_options = 264257
    plugin = pa.ParticleAnalyzer()
    plugin.imp = thresholded(board())
    threading.current_thread().name = "Run$_test_particle_analyzer"
    macro.set_options("path=x")
    try:
        assert plugin.show_dialog() is True
    finally:
        macro.set_options(None)
    assert pa.static_options() == 0
    assert plugin.options == pa.SHOW_PROGRESS
    assert (plugin.min_size, plugin.max_size) == (0.0, float("inf"))
    assert (plugin.min_circularity, plugin.max_circularity) == (0.0, 1.0)
    assert plugin.show_choice == pa.NOTHING
    props = {}
    pa.save_preferences(props)
    assert props[prefs.AP_OPTIONS.name] == "0"


def test_a_macro_can_tick_a_box_by_name_and_the_bits_come_out_in_grid_order():
    """The same reads with a string that *does* match. Three labels, three bits, and the
    pairing is positional — `checkbox_states` is the inverse and `test_analyze_rows.py`
    grades it from the other side."""
    pa._static_options = 0
    plugin = pa.ParticleAnalyzer()
    plugin.imp = thresholded(board())
    threading.current_thread().name = "Run$_test_particle_analyzer"
    macro.set_options("clear overlay composite")
    try:
        assert plugin.show_dialog() is True
    finally:
        macro.set_options(None)
    assert plugin.options == (pa.CLEAR_WORKSHEET | pa.OVERLAY | pa.COMPOSITE_ROIS
                              | pa.SHOW_PROGRESS)


def test_the_five_circularity_repairs_widen_the_filter_rather_than_clamping_it():
    """`:390-394`, and the second and fifth are the ones a sort-and-clamp would lose: a
    range that matches only perfect circles is read as a mistake and reset to no filter at
    all. Driven through the macro key rather than asserted on a helper, because the five
    statements sit between two `getNextString`s and there is no function to call."""
    cases = {"0.3-0.8": (0.3, 0.8),          # nothing fires
             "1.5-1": (0.0, 1.0),            # :391 — widened to no filter at all
             "1-1": (0.0, 1.0),              # :394 — the same reading, spelled twice
             "0.5-0.2": (0.2, 0.2),          # :392 — the one repair that narrows
             "-0.5-0.8": (0.5, 0.8)}         # the minus is a *delimiter*; see below
    for typed, expected in cases.items():
        pa._static_options = 0
        plugin = pa.ParticleAnalyzer()
        plugin.imp = thresholded(board())
        threading.current_thread().name = "Run$_test_particle_analyzer"
        macro.set_options(f"circularity={typed}")
        try:
            assert plugin.show_dialog() is True
        finally:
            macro.set_options(None)
        assert (plugin.min_circularity, plugin.max_circularity) == expected, typed


def test_the_minus_in_the_two_range_fields_is_a_delimiter_and_not_a_sign():
    """`Tools.split(s, " -")` is a `StringTokenizer` over a *set* of separators that
    collapses runs of them, so `"0-Infinity"`, `"0 - Infinity"` and `"0  -  Infinity"` are
    the same two tokens — and a negative bound **cannot be typed into either field at all**.

    That makes `showDialog:390`'s `if (minCircularity<0.0)` unreachable from the dialog, and
    it is the reason `size_strings` hunts for a spelling with no minus in it rather than
    quoting the field: a size that printed as `1.0E-4` would come back as two bounds.
    """
    assert pa._split_size("0-Infinity") == ["0", "Infinity"]
    assert pa._split_size("0 - Infinity") == ["0", "Infinity"]
    assert pa._split_size("0  -  Infinity") == ["0", "Infinity"]
    assert pa._split_size("-3--1") == ["3", "1"]
    assert pa._split_size("1.0E-4-20") == ["1.0E", "4", "20"]


def test_a_click_still_reaches_the_column_growth_raise_under_all_three_measurers():
    """#502's ruling, re-derived rather than copied: the 5x2 grid spans both columns and
    needs more width than the label/field pairs above it give them, so a **click** on this
    dialog cannot be laid out while `arrange_grid` has no growth pass. The macro arm returns
    at `GenericDialog.java:1509-1512` before `pack()`, which is why the row runs anyway.

    The three figures are the ones `ij1/particle_analyzer.py`'s docstring states, and they
    are read out of the raise's own message here so the prose cannot drift from the layout.
    """
    expected = {"ij1": (240.0, 196.0), "seven": (268, 238), "zero": (44, 42)}
    measurers = {"ij1": lambda text: fonts.java_string_bounds_width(text, 12),
                 "seven": lambda text: 7 * len(text),
                 "zero": lambda _text: 0}
    generic_dialog.show_listener = lambda gd: None
    threading.current_thread().name = "not-a-macro-thread"
    for name, measure in measurers.items():
        generic_dialog.measurer = (lambda m=measure: m)
        plugin = pa.ParticleAnalyzer()
        with pytest.raises(NotTranscribed) as raised:
            plugin.setup("", thresholded(board()))
        need, have = expected[name]
        assert f"needs {need}px where they give {have}px" in str(raised.value), name
        assert "column-growth pass" in str(raised.value)


def test_the_grid_is_handed_ten_slots_and_the_tenth_is_a_spacer():
    """`:349-359` allocates `new String[10]` and fills nine. The tenth matters because
    `addCheckboxGroup:656` breaks on the **column-major** index, so a 5x2 grid handed nine
    entries stops on a different cell than one handed ten — and `getNextBoolean` must still
    see exactly nine checkboxes, because a spacer consumes a default value and adds none.
    """
    gd = generic_dialog.GenericDialog("probe")
    gd.add_checkbox_group(5, 2, list(pa.CHECKBOX_LABELS) + [None],
                          [False] * 9 + [False])
    assert len(gd.checkbox) == 9
    assert [c.text for c in gd.checkbox] == list(pa.CHECKBOX_LABELS)


def test_the_two_overlay_show_values_run_and_the_five_raster_ones_still_refuse():
    """`showDialog:348`'s *Show:* choice, every value of it, through the macro string.

    `SHOW_STRINGS2` is the **dialog's** order and `SHOW_STRING_ORDER` permutes it back to
    the constants, so `show=Overlay` is choice index 1 and `OVERLAY_OUTLINES` is 6 — a test
    that spelled the constants would not be driving the widget. Every one of the eight is
    driven here by the word a macro writes.

    **`Overlay Masks` is the sixth to refuse and it refuses for a different reason from the
    other five**, which is the whole of why
    [#638](https://github.com/aseeber/PyFiji/issues/638) gave it a key: the five raster
    values stop at `analyze:526` for want of an output image, and this one gets all the way
    to `drawOutline:1040` and stops for want of **one colour** out of the install's
    `Glasbey.lut`. The two refusals are a hundred lines and one ADR apart.

    `show=[Overlay Outlines]` is driven too, because `updateMacroOptions:444` rewrites it to
    `show=Overlay` — a spelling ij1 keeps working and the dialog no longer offers.
    """
    for keyword in ("show=Overlay", "show=[Overlay Outlines]"):
        imp = thresholded(board())
        WindowManager.add_image(imp)
        WindowManager.set_current_image(imp)
        executer.run_with_options(LABEL, f"clear {keyword}", imp)
        assert imp.overlay is not None and len(imp.overlay) == 4, keyword
        assert {roi.stroke_color for roi in imp.overlay} == {pa.CYAN}, keyword

    imp = thresholded(board())
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    with pytest.raises(NotTranscribed) as raised:
        executer.run_with_options(LABEL, "clear show=[Overlay Masks]", imp)
    assert pa.NOT_TRANSCRIBED["glasbey"] in str(raised.value)
    assert imp.overlay is None, "`showResults:1113` never ran, so nothing was installed"

    from pyfiji.ij1 import image_plus as ip_mod

    saved_show = ip_mod.show_listener
    try:
        for keyword, prefix in (
            ("show=Outlines", "Drawing of "),
            ("show=[Bare Outlines]", "Drawing of "),
            ("show=Ellipses", "Drawing of "),
            ("show=Masks", "Mask of "),
            ("show=[Count Masks]", "Count Masks of "),
        ):
            shown = []
            ip_mod.show_listener = shown.append
            imp = thresholded(board())
            WindowManager.add_image(imp)
            WindowManager.set_current_image(imp)
            executer.run_with_options(LABEL, f"clear {keyword}", imp)
            assert len(shown) == 1 and shown[0].title.startswith(prefix), keyword
    finally:
        ip_mod.show_listener = saved_show


def test_the_checkbox_promotes_the_choice_for_one_particle_and_puts_it_back():
    """`analyzeParticle:937-942`, which is a save, a promotion, a draw and a restore.

    The *Overlay* checkbox and *Show: Overlay* reach `drawOutline` through two different
    fields — `showOverlay` and `showChoice` — and ij1 folds them together by promoting the
    second for the duration of one `drawParticle` call. **Leaving it promoted would be
    silent**: `showResults:1113`'s first conjunct is `showOverlay || showChoice==
    OVERLAY_OUTLINES || showChoice==OVERLAY_MASKS`, so a run that forgot `:942` would still
    install the overlay and still look right. The restore is therefore asserted on the field
    rather than inferred from the result.

    Driven on the analyser directly, because the field belongs to an instance `run` throws
    away. `analyze` is the public door and `show_choice` is what it leaves behind.
    """
    imp = thresholded(board())
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    analysis = pa.ParticleAnalyzer(pa.OVERLAY | pa.CLEAR_WORKSHEET, 0, None,
                                   0.0, float("inf"))
    assert analysis.show_choice == pa.NOTHING, "the Show: choice is Nothing"
    assert analysis.analyze(imp) is True
    assert analysis.show_choice == pa.NOTHING, "`:942` put it back"
    assert len(imp.overlay) == 4, "and `:939`'s promotion still drew all four"


# ===========================================================================
# 7. The row's neighbour: what Benchmark reaches now
# ===========================================================================

def test_benchmarks_own_options_string_now_completes_and_leaves_an_overlay():
    """`Benchmark.analyzeParticles:101` is `IJ.run(imp, "Analyze Particles...",
    "clear overlay composite")`, and this is that statement with nothing around it.

    **IT RUNS, AS OF [#638](https://github.com/aseeber/PyFiji/issues/638).** Four tickets
    took a turn at this one string: #527 said the wall was `IJ.setAutoThreshold`, #564 built
    this class and said the wall was `composite`, #621 built that and said the wall was
    `show`, and #638 built that. What each of them found behind the word it paid was another
    arm of the same running row — and what the fourth found behind the last word is that
    `Benchmark` does not stop on this statement at all. It stops on `:97` of the **next**
    pass, which no reading of this options string could have reached.

    So the test that used to assert *which word stops it* now asserts what the statement
    leaves behind, which is the only thing `Benchmark.analyzeParticles:102-111` reads:
    `imp.getOverlay()`, its `size()`, and one `ImageStatistics` per element. All three are
    driven here, because an overlay of the right length whose elements have no mask would
    satisfy the first two and fail the row.

    `tests/test_selection_create.py` drives the words one at a time, which is the reading
    that says *which* word rather than *that* the string stops.
    """
    imp = thresholded(board(), 100, 255)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "clear overlay composite", imp)
    assert "composite" not in pa.NOT_TRANSCRIBED
    overlay = imp.overlay
    assert len(overlay) == 4, "one element per particle on the four-particle board"
    assert {roi.stroke_color for roi in overlay} == {pa.CYAN}, "drawOutline:1037"
    assert {roi.name for roi in overlay} == {None}, (
        "`:1052`'s setName is behind Display results, which this string does not tick")
    # `:106-110` — the walk `Benchmark` makes over what this statement left, which needs a
    # mask per element and so needs `roi.get_mask` for a traced and a composite selection.
    areas = []
    for roi in overlay:
        imp.set_roi(roi)
        areas.append(imp.get_statistics().area)
    imp.delete_roi()
    assert sorted(areas) == [1.0, 2.0, 9.0, 24.0], "the board's four particles, measured"


# ===========================================================================
# 8. Display results: ResultsTable.addResults per particle, updateResults after the loop
# ===========================================================================

def blob_masks():
    """Four separated blobs on a 16x16 plane, each its own boolean mask so the test can
    count its pixels without the port: a 3x3 square, a plus, an L and a 2x6 bar. No two
    touch, diagonally or otherwise, so the 8-connected wand traces each alone."""
    def mask(*cells):
        m = np.zeros((16, 16), bool)
        for y, x in cells:
            m[y, x] = True
        return m

    square = np.zeros((16, 16), bool)
    square[1:4, 1:4] = True
    plus = mask((2, 10), (3, 9), (3, 10), (3, 11), (4, 10))
    ell = mask((8, 2), (9, 2), (10, 2), (11, 2), (12, 2), (12, 3), (12, 4), (12, 5))
    bar = np.zeros((16, 16), bool)
    bar[9:11, 8:14] = True
    return [square, plus, ell, bar]


def scan_order(masks):
    """The order `analyze:623-633`'s row-major scan meets the blobs: by first pixel."""
    return sorted(masks, key=lambda m: tuple(np.argwhere(m)[0]))


def blob_image(masks):
    a = np.zeros((16, 16), np.uint8)
    for m in masks:
        a[m] = 200
    return thresholded(a)


def test_display_results_fills_the_system_table_one_row_per_blob_with_counted_areas():
    """`display clear` with no Results window: `analyze:575-576` takes the accumulator,
    `saveResults:977` appends each row, and every `Area` is the blob's own pixel count."""
    masks = blob_masks()
    imp = blob_image(masks)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "size=0-Infinity display clear", imp)
    rt = analyzer.get_results_table()
    expected = [float(m.sum()) for m in scan_order(masks)]
    assert expected == [9.0, 5.0, 8.0, 12.0]
    assert rt.size() == len(masks)
    assert list(rt.get_column("Area")) == expected


def test_with_no_window_each_row_is_printed_as_measure_prints_its_row(capsys):
    """`addResults:1041-1048` with `IJ.getTextPanel()` null is `System.out.println`, and its
    first row is preceded by `IJ.setColumnHeadings`' own println — the same two lines
    `Analyzer.displayResults` gives a `Measure` of the first blob on the same image."""
    masks = blob_masks()
    imp = blob_image(masks)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    assert IJ.is_results_window() is False
    imp.set_roi(Roi(1, 1, 3, 3))                                  # the square, exactly
    measure = analyzer.Analyzer(imp)
    measure.setup("", imp)
    measure.run(imp.processor())
    measured = capsys.readouterr().out.splitlines()
    assert len(measured) == 2, "Measure's heading line and its one row"
    imp.delete_roi()

    executer.run_with_options(LABEL, "size=0-Infinity display clear", imp)
    printed = capsys.readouterr().out.splitlines()
    rt = analyzer.get_results_table()
    assert printed[0] == measured[0], "the heading line comes first and is Measure's"
    assert printed[1] == measured[1], "the square's row is the row Measure wrote for it"
    assert printed == ([rt.get_column_headings()]
                       + [rt.get_row_as_string(i) for i in range(rt.size())])
    assert len(printed) == 1 + len(masks)


def test_with_a_results_window_rows_append_unrepainted_and_one_update_follows(app,
                                                                             monkeypatch):
    """`appendWithoutUpdate` per particle (`addResults:1046`) and one `updateDisplay` after
    the loop (`analyze:649` -> `updateResults:1056`). The repaint is recorded with the line
    count it saw, so *after the loop* is asserted rather than assumed; `TextWindow.append`
    is the repainting append and must not be reached."""
    seed_results_window()
    window = IJ.get_results_window()
    assert window is not None
    panel = IJ.get_text_panel()
    repaints, appends = [], []
    real_update = window.update_display
    monkeypatch.setattr(window, "update_display",
                        lambda: (repaints.append(panel.get_line_count()), real_update()))
    monkeypatch.setattr(window, "append", lambda s: appends.append(s))

    masks = blob_masks()
    imp = blob_image(masks)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, "size=0-Infinity display clear", imp)

    rt = analyzer.get_results_table()
    assert rt.size() == len(masks)
    assert list(rt.get_column("Area")) == [float(m.sum()) for m in scan_order(masks)]
    assert IJ.get_text_panel() is panel
    assert [panel.get_line(i) for i in range(panel.get_line_count())] == [
        rt.get_row_as_string(i) for i in range(rt.size())]
    assert panel.get_column_headings() == rt.get_column_headings()
    assert repaints == [len(masks)], "one updateDisplay, after the last append"
    assert appends == []
    assert window.table.rowCount() == len(masks)


# ===========================================================================
# 7. Summarize (`updateSliceSummary`, `addMeans`, `addMean`)
# ===========================================================================

def _oracle_case_1_image() -> ImagePlus:
    """32x32 single slice `parts.tif` with 3 binary-255 particles (16, 6 L-shape, 4 px)."""
    a = np.zeros((32, 32), dtype=np.uint8)
    a[2:6, 2:6] = 255           # 16 px (4x4 square)
    a[10:14, 10] = 255          # 6 px L-shape (4 vertical + 2 horizontal)
    a[13, 11:13] = 255
    a[20:22, 20:22] = 255       # 4 px (2x2 square)
    imp = ImagePlus("parts.tif", a[None, :, :])
    imp.set_threshold(100, 255, NO_LUT_UPDATE)
    return imp


def _oracle_case_2_stack() -> ImagePlus:
    """32x32 2-slice stack `stk.tif`: slice 1 (`first`, 9+4 px) and slice 2 (`empty`, 0 px)."""
    s1 = np.zeros((32, 32), dtype=np.uint8)
    s1[2:5, 2:5] = 255          # 9 px, mean 255
    s1[10:12, 10:12] = 165      # 4 px, mean 165 -> slice mean of means = 210
    s2 = np.zeros((32, 32), dtype=np.uint8)
    imp = ImagePlus("stk.tif", np.stack([s1, s2]))
    imp.set_slice_label("first", 1)
    imp.set_slice_label("empty", 2)
    imp.set_threshold(100, 255, NO_LUT_UPDATE)
    return imp


def test_summarize_single_slice_matches_oracle_case_1(app):
    """Single-slice Summarize matches IJ1 1.54p oracle Case 1 (`Summary` window)."""
    from pyfiji.ij1 import measurements
    from pyfiji.ui.text_window import TextWindow

    text_window.show_listener = TextWindow
    analyzer.set_measurements(measurements.AREA | measurements.MEAN | measurements.MIN_MAX)
    analyzer.set_precision(4)
    imp = _oracle_case_1_image()
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    executer.run_with_options(LABEL, "size=0-Infinity summarize clear", imp)

    frame = WindowManager.get_frame("Summary")
    assert frame is not None
    assert text_window.is_text_window(frame)
    summary_rt = frame.get_text_panel().get_results_table()
    assert summary_rt is not None
    assert summary_rt.size() == 1
    assert summary_rt.get_column_headings() == (
        "Slice\tCount\tTotal Area\tAverage Size\t%Area\tMean")
    assert summary_rt.get_row_as_string(0) == "parts.tif\t3\t26\t8.6667\t2.5391\t255"
    assert summary_rt.get_value("Count", 0) == 3.0
    assert summary_rt.get_value("Total Area", 0) == 26.0
    assert summary_rt.get_value("Average Size", 0) == pytest.approx(26.0 / 3.0)
    assert summary_rt.get_value("%Area", 0) == pytest.approx(26.0 * 100.0 / 1024.0)
    assert summary_rt.get_value("Mean", 0) == 255.0


def test_summarize_stack_with_empty_slice_matches_oracle_case_2(app):
    """2-slice stack Summarize with 0-particle slice matches IJ1 1.54p oracle Case 2."""
    import math
    from pyfiji.ij1 import measurements
    from pyfiji.ui.text_window import TextWindow

    text_window.show_listener = TextWindow
    analyzer.set_measurements(measurements.AREA | measurements.MEAN | measurements.MIN_MAX)
    analyzer.set_precision(4)
    imp = _oracle_case_2_stack()
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    executer.run_with_options(LABEL, "size=0-Infinity summarize clear stack", imp)

    frame = WindowManager.get_frame("Summary of stk.tif")
    assert frame is not None
    assert text_window.is_text_window(frame)
    summary_rt = frame.get_text_panel().get_results_table()
    assert summary_rt is not None
    assert summary_rt.size() == 2
    assert summary_rt.get_column_headings() == (
        "Slice\tCount\tTotal Area\tAverage Size\t%Area\tMean")
    assert summary_rt.get_row_as_string(0) == "first\t2\t13\t6.5000\t1.2695\t210"
    assert summary_rt.get_row_as_string(1) == "empty\t0\t0\tNaN\t0.0000\tNaN"
    assert summary_rt.get_value("Count", 1) == 0.0
    assert summary_rt.get_value("Total Area", 1) == 0.0
    assert math.isnan(summary_rt.get_value("Average Size", 1))
    assert summary_rt.get_value("%Area", 1) == 0.0
    assert math.isnan(summary_rt.get_value("Mean", 1))


def test_summarize_stack_empty_slice_label_falls_back_to_slice_number(app):
    """Unlabeled stack slices fall back to `str(slice)` (`ParticleAnalyzer.java:694`)."""
    from pyfiji.ij1 import measurements
    from pyfiji.ui.text_window import TextWindow

    text_window.show_listener = TextWindow
    analyzer.set_measurements(measurements.AREA)
    s1 = np.zeros((16, 16), dtype=np.uint8)
    s1[2:4, 2:4] = 255
    s2 = np.zeros((16, 16), dtype=np.uint8)
    imp = ImagePlus("unlabeled.tif", np.stack([s1, s2]))
    imp.set_threshold(100, 255, NO_LUT_UPDATE)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    executer.run_with_options(LABEL, "size=0-Infinity summarize clear stack", imp)

    summary_rt = WindowManager.get_frame("Summary of unlabeled.tif").get_text_panel().get_results_table()
    assert summary_rt.get_column_headings() == "Slice\tCount\tTotal Area\tAverage Size\t%Area"
    assert [summary_rt.get_string_value("Slice", i) for i in range(2)] == ["1", "2"]


def test_summarize_reuses_open_summary_window_across_runs(app):
    """A second single-slice Summarize appends to the open `Summary` window."""
    from pyfiji.ij1 import measurements
    from pyfiji.ui.text_window import TextWindow

    text_window.show_listener = TextWindow
    analyzer.set_measurements(measurements.AREA | measurements.MEAN)

    imp1 = _oracle_case_1_image()
    WindowManager.add_image(imp1)
    WindowManager.set_current_image(imp1)
    executer.run_with_options(LABEL, "size=0-Infinity summarize clear", imp1)

    imp2 = ImagePlus("board.tif", board()[None, :, :])
    imp2.set_threshold(100, 255, NO_LUT_UPDATE)
    WindowManager.add_image(imp2)
    WindowManager.set_current_image(imp2)
    executer.run_with_options(LABEL, "size=0-Infinity summarize clear", imp2)

    frame = WindowManager.get_frame("Summary")
    summary_rt = frame.get_text_panel().get_results_table()
    assert summary_rt.size() == 2
    assert summary_rt.get_string_value("Slice", 0) == "parts.tif"
    assert summary_rt.get_string_value("Slice", 1) == "board.tif"
    assert summary_rt.get_value("Count", 0) == 3.0
    assert summary_rt.get_value("Count", 1) == 4.0


def test_set_summary_table_suppresses_window_and_ignores_open_summary(app):
    """`set_summary_table` clears `show_summary_table` and writes into the injected table."""
    from pyfiji.ij1 import measurements
    from pyfiji.ui.text_window import TextWindow

    text_window.show_listener = TextWindow
    existing = ResultsTable()
    existing.increment_counter()
    existing.add_value("Slice", "prior")
    existing.add_value("Count", 99)
    existing.show("Summary")

    custom = ResultsTable()
    pa.set_summary_table(custom)
    imp = _oracle_case_1_image()
    rt = ResultsTable()
    plugin = pa.ParticleAnalyzer(
        pa.CLEAR_WORKSHEET | pa.DISPLAY_SUMMARY,
        measurements.AREA | measurements.MEAN,
        rt,
    )
    assert plugin.analyze(imp) is True
    assert plugin.show_summary_table is False
    assert custom.size() == 1
    assert custom.get_string_value("Slice", 0) == "parts.tif"
    assert custom.get_value("Count", 0) == 3.0
    assert custom.get_value("Total Area", 0) == 26.0
    # Pre-existing open Summary window was not modified.
    prior_rt = WindowManager.get_frame("Summary").get_text_panel().get_results_table()
    assert prior_rt.size() == 1
    assert prior_rt.get_string_value("Slice", 0) == "prior"


def test_summarize_total_area_with_roi_mask_and_calibration():
    """`total_area` uses calibrated rect area or masked `ImageStatistics` area (`:591-595`)."""
    from pyfiji.ij1 import measurements

    a = np.zeros((10, 10), dtype=np.uint8)
    a[2:4, 2:4] = 255  # 4 px inside both rect and mask
    imp = ImagePlus("roi.tif", a[None, :, :])
    imp.calibration.pixel_width = 2.0
    imp.calibration.pixel_height = 0.5  # 1.0 calibrated unit^2 per pixel
    imp.set_threshold(100, 255, NO_LUT_UPDATE)

    # Rectangle ROI 5x4 -> total_area = (5 * 2.0) * (4 * 0.5) = 20.0 -> %Area = 4*100/20 = 20.0
    summary_rect = ResultsTable()
    pa.set_summary_table(summary_rect)
    plugin_rect = pa.ParticleAnalyzer(pa.DISPLAY_SUMMARY, measurements.AREA, ResultsTable())
    assert plugin_rect.analyze(imp, rect=(1, 1, 5, 4)) is True
    assert plugin_rect.total_area == pytest.approx(20.0)
    assert summary_rect.get_value("%Area", 0) == pytest.approx(20.0)

    # Masked ROI: 8 active pixels in rows 1..2 of rect (1, 1, 5, 4); only row y=2 (2 px)
    # of a[2:4, 2:4] falls inside mask[:2, :4] -> total_area = 8.0, particle area = 2.0 -> %Area = 25.0
    mask = np.zeros((4, 5), dtype=np.uint8)
    mask[:2, :4] = 255
    summary_mask = ResultsTable()
    pa.set_summary_table(summary_mask)
    plugin_mask = pa.ParticleAnalyzer(pa.DISPLAY_SUMMARY, measurements.AREA, ResultsTable())
    assert plugin_mask.analyze(imp, rect=(1, 1, 5, 4), mask=mask) is True
    assert plugin_mask.total_area == pytest.approx(8.0)
    assert summary_mask.get_value("Total Area", 0) == pytest.approx(2.0)
    assert summary_mask.get_value("%Area", 0) == pytest.approx(25.0)


def test_add_means_covers_all_columns_slice_window_and_nan_handling():
    """`add_means` / `add_mean` handle every column bit, `start` slice window, and `NaN`s."""
    import math
    from pyfiji.ij1 import measurements

    rt = ResultsTable()
    rt.set_default_headings()

    # Row 0 belongs to an earlier slice and must be ignored when start=1.
    rows = [
        {
            ResultsTable.AREA: 999.0, ResultsTable.MEAN: 1000.0, ResultsTable.MODE: 1000.0,
            ResultsTable.PERIMETER: 1000.0, ResultsTable.MAJOR: 1000.0,
            ResultsTable.MINOR: 1000.0, ResultsTable.ANGLE: 1000.0,
            ResultsTable.CIRCULARITY: 1.0, ResultsTable.SOLIDITY: 1.0,
            ResultsTable.FERET: 1000.0, ResultsTable.FERET_X: 100.0,
            ResultsTable.FERET_Y: 100.0, ResultsTable.FERET_ANGLE: 90.0,
            ResultsTable.MIN_FERET: 1000.0, ResultsTable.INTEGRATED_DENSITY: 1000.0,
            ResultsTable.MEDIAN: 1000.0, ResultsTable.SKEWNESS: 5.0,
            ResultsTable.KURTOSIS: 5.0,
        },
        {
            ResultsTable.AREA: 10.0, ResultsTable.MEAN: 10.0, ResultsTable.MODE: 10.0,
            ResultsTable.PERIMETER: 12.0, ResultsTable.MAJOR: 4.0,
            ResultsTable.MINOR: 2.0, ResultsTable.ANGLE: 0.0,
            ResultsTable.CIRCULARITY: 0.8, ResultsTable.SOLIDITY: 0.9,
            ResultsTable.FERET: 5.0, ResultsTable.FERET_X: 2.0,
            ResultsTable.FERET_Y: 4.0, ResultsTable.FERET_ANGLE: 30.0,
            ResultsTable.MIN_FERET: 3.0, ResultsTable.INTEGRATED_DENSITY: 100.0,
            ResultsTable.MEDIAN: 10.0, ResultsTable.SKEWNESS: math.nan,
            ResultsTable.KURTOSIS: math.nan,
        },
        {
            ResultsTable.AREA: 20.0, ResultsTable.MEAN: 20.0, ResultsTable.MODE: 30.0,
            ResultsTable.PERIMETER: 18.0, ResultsTable.MAJOR: 8.0,
            ResultsTable.MINOR: 6.0, ResultsTable.ANGLE: 90.0,
            ResultsTable.CIRCULARITY: 0.6, ResultsTable.SOLIDITY: 0.7,
            ResultsTable.FERET: 9.0, ResultsTable.FERET_X: 6.0,
            ResultsTable.FERET_Y: 8.0, ResultsTable.FERET_ANGLE: 60.0,
            ResultsTable.MIN_FERET: 5.0, ResultsTable.INTEGRATED_DENSITY: 400.0,
            ResultsTable.MEDIAN: 20.0, ResultsTable.SKEWNESS: 1.5,
            ResultsTable.KURTOSIS: math.nan,
        },
    ]
    for row in rows:
        rt.increment_counter()
        for col, val in row.items():
            rt.add_value(col, val)

    all_summary_meas = (
        measurements.MEAN | measurements.MODE | measurements.PERIMETER
        | measurements.ELLIPSE | measurements.SHAPE_DESCRIPTORS | measurements.FERET
        | measurements.INTEGRATED_DENSITY | measurements.MEDIAN
        | measurements.SKEWNESS | measurements.KURTOSIS
    )
    plugin = pa.ParticleAnalyzer(pa.DISPLAY_SUMMARY, all_summary_meas, rt)
    plugin.imp = _oracle_case_1_image()
    plugin.show_summary_table = False
    plugin.summary_table = ResultsTable()
    plugin.total_area = 100.0
    plugin.particle_count = 2
    plugin.update_slice_summary()

    s = plugin.summary_table
    assert s.get_column_headings() == (
        "Slice\tCount\tTotal Area\tAverage Size\t%Area\t"
        "Mean\tMode\tPerim.\tMajor\tMinor\tAngle\tCirc.\tSolidity\t"
        "Feret\tFeretX\tFeretY\tFeretAngle\tMinFeret\tIntDen\tMedian\tSkew\tKurt"
    )
    assert s.get_value("Count", 0) == 2.0
    assert s.get_value("Total Area", 0) == 30.0
    assert s.get_value("Average Size", 0) == 15.0
    assert s.get_value("%Area", 0) == 30.0
    assert s.get_value("Mean", 0) == 15.0
    assert s.get_value("Mode", 0) == 20.0
    assert s.get_value("Perim.", 0) == 15.0
    assert s.get_value("Major", 0) == 6.0
    assert s.get_value("Minor", 0) == 4.0
    assert s.get_value("Angle", 0) == 45.0
    assert s.get_value("Circ.", 0) == pytest.approx(0.7)
    assert s.get_value("Solidity", 0) == pytest.approx(0.8)
    assert s.get_value("Feret", 0) == 7.0
    assert s.get_value("FeretX", 0) == 4.0
    assert s.get_value("FeretY", 0) == 6.0
    assert s.get_value("FeretAngle", 0) == 45.0
    assert s.get_value("MinFeret", 0) == 4.0
    assert s.get_value("IntDen", 0) == 250.0
    assert s.get_value("Median", 0) == 15.0
    # Skew has [NaN, 1.5] -> FloatStatistics ignores NaN -> mean 1.5; Kurt has [NaN, NaN] -> NaN.
    assert s.get_value("Skew", 0) == pytest.approx(1.5)
    assert math.isnan(s.get_value("Kurt", 0))

    # A 0-particle follow-up slice (start == len(c)) appends NaNs across all mean columns.
    plugin.particle_count = 0
    plugin.update_slice_summary()
    assert s.size() == 2
    assert s.get_value("Count", 1) == 0.0
    assert math.isnan(s.get_value("Average Size", 1))
    assert s.get_value("%Area", 1) == 0.0
    for heading in ("Mean", "Mode", "Perim.", "Major", "Circ.", "Feret", "IntDen", "Skew", "Kurt"):
        assert math.isnan(s.get_value(heading, 1))

