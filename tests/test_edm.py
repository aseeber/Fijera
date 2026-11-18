"""`ij.plugin.filter.EDM`'s four `Process ▸ Binary` rows, and the oracle in its own javadoc.

[#351](https://github.com/aseeber/PyFiji/issues/351). The reading is
`docs/wayfinder/edm-rows.md`.

**Two subjects, and the second one is not in `command-effects.tsv` at all.** The four rows'
measured cells all stopped in `setup`'s third statement, so the reference asserts the guard
and nothing else (§2 below). What asserts the EDM itself is `EDM.java:38-43` — the class's
own statement of its error against a full calculation — read as a two-sided test against a
brute-force exact distance map (§3). Neither half needs a Fiji launch.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import command_survey as cs                                             # noqa: E402

from pyfiji.ij1 import edm, executer, float_processor, image_plus       # noqa: E402
from pyfiji.ij1 import image_processor, macro, maximum_finder, prefs    # noqa: E402
from pyfiji.ij1 import plugin_filter                                    # noqa: E402
from pyfiji.ij1 import plugin_filter_runner as pfr                      # noqa: E402
from pyfiji.ij1.ij import IJ                                           # noqa: E402
from pyfiji.ij1.image_processor import Plane                           # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                    # noqa: E402

IJ1 = pathlib.Path(__file__).resolve().parent.parent / "build" / "ij1src" / "ImageJ-1.54p"
JAVA = (IJ1 / "ij" / "plugin" / "filter" / "EDM.java").read_text(encoding="utf-8")

ROWS = {r["label"]: r for r in cs.effects()}

#: The four backlog paths #351 owns, off the issue body's own marker. Written out rather than
#: re-derived so that a row silently leaving the menu is a failure here too.
OWNED_PATHS = (
    "Process > Binary > Distance Map",
    "Process > Binary > Ultimate Points",
    "Process > Binary > Voronoi",
    "Process > Binary > Watershed",
)

#: What `IJ.error(msg)` writes into `IJ.logs`, and the reference's `log=` term for all four
#: rows: `log=(Fiji Is Just) ImageJ: 8-bit binary image (0 and 255) required. \n `. The
#: prefix differs and the message does not — see `test_the_guards_message_is_the_recorded_one`.
NOT_BINARY = "<<error>> 8-bit binary image (0 and 255) required."

#: `EDM.java:38-43`, the bound this file reads as an oracle:
#:
#:     the deviation from a full calculation being between -0.09 and 0
#:
#: **The subtraction order is `exact - approximation`**, and reading it the other way makes
#: the sentence false: the algorithm proposes three candidate nearest points per pixel and
#: keeps the best, so it can only ever *miss* the true nearest one — every deviation is an
#: overestimate. `test_the_deviation_is_one_signed_and_bounded` is that claim.
DEVIATION_BOUND = 0.09

#: `EDM.java:40` — *"The algorithm is exact for distances<13."*
EXACT_BELOW = 13


# ---------------------------------------------------------------- the specimens
def disc(shape, centres, radius):
    """An 8-bit 0/255 plane with one disc of `radius` per centre. The only shape family
    here, because `ip.isBinary()` is the whole of what the class asks of an image and a
    disc is what makes the three `MaximumFinder` arms do something."""
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    out = np.zeros(shape, np.uint8)
    for cy, cx in centres:
        out[((yy - cy) ** 2 + (xx - cx) ** 2) < radius * radius] = 255
    return out


#: One disc, radius 10: 11 distances, an interior far enough from the edge to be untouched
#: by it, and a single ultimate point.
ONE_DISC = disc((32, 48), [(16, 14)], 10)

#: Two discs of radius 9 whose centres are 14 apart, so they overlap and are **one**
#: particle — the neck a watershed has to cut.
DUMBBELL = disc((32, 48), [(16, 17), (16, 31)], 9)

#: A disc of radius 35 in an 80x80 frame: the specimen that carries distances past 13 and
#: therefore the only one here on which the approximation deviates at all.
BIG_DISC = disc((80, 80), [(40, 40)], 35)

#: A 68x68 square inside an 80x80 frame. Distances reach 34 and **not one pixel deviates**,
#: which is what says the deviation is about a curved boundary rather than about distance.
SQUARE = np.pad(np.full((68, 68), 255, np.uint8), 6)


def two_points():
    """Two single-pixel particles 23 apart, for the Voronoi arm: its output is the dividing
    line, so a specimen whose particles overlap (`DUMBBELL`) produces nothing at all."""
    out = np.zeros((24, 40), np.uint8)
    out[12, 8] = 255
    out[12, 31] = 255
    return out


def exact_edm(binary, background=0):
    """The true Euclidean distance map, by brute force: for every foreground pixel, the
    distance to the nearest background pixel.

    O(foreground x background) and deliberately so — it shares no line with
    `edm.make_float_edm`, which is the whole point of it as an oracle. The specimens above
    are sized so that this costs milliseconds.
    """
    ys, xs = np.nonzero(np.asarray(binary) == background)
    out = np.zeros(binary.shape, np.float64)
    for y in range(binary.shape[0]):
        for x in range(binary.shape[1]):
            if binary[y, x] == background:
                continue
            out[y, x] = np.sqrt(((xs - x) ** 2 + (ys - y) ** 2).min())
    return out


@pytest.fixture(autouse=True)
def _clean():
    """The one static this class has (`edm._output_type`, ij1's `:101`), the background
    preference `background255` reads, and the window and macro state a driven row leaves.

    `prefs.set_black_background(True)` is the *default* here rather than the file's value,
    because every polarity assertion below names its own and a test that inherited the
    developer's `IJ_Prefs.txt` would pass or fail on it.
    """
    saved = prefs.black_background()
    prefs.set_black_background(True)
    yield
    edm.set_output_type(edm.BYTE_OVERWRITE)
    prefs.set_black_background(saved)
    prefs.set_black_background(None)
    WindowManager.set_temp_current_image(None)
    WindowManager.reset()
    macro.reset_abort()
    IJ.logs.clear()


def drive(label, pixels, title="bin", image_type=None):
    """One row, through `PlugInFilterRunner`, on a fresh `ImagePlus` over `pixels`.

    `PlugInFilterRunner(the_filter, command, arg)` does all the work in its constructor
    (`tests/test_plugin_filter_runner.py`'s idiom), and `WindowManager.set_temp_current_image`
    is how it finds the image — `PlugInFilterRunner.java:47`'s
    `WindowManager.getCurrentImage()`.
    """
    kw = {} if image_type is None else {"image_type": image_type}
    imp = image_plus.ImagePlus.from_array(title, np.asarray(pixels).copy(), **kw)
    WindowManager.reset()
    WindowManager.set_temp_current_image(imp)
    IJ.logs.clear()
    macro.reset_abort()
    try:
        runner = pfr.PlugInFilterRunner(edm.EDM(), label, edm.MENU_ROWS[label])
    finally:
        WindowManager.set_temp_current_image(None)
    return imp, runner


# ===========================================================================
# 1. The four rows
# ===========================================================================

def test_this_class_owns_all_four_rows_and_none_answers_notbuilt():
    """The ticket at the level the survey can see it, counted off the live registry.

    `destination_check.py` asks this of the issue and this asks it of the tree: every one of
    #351's four paths is answered by this class, none of them is `NotBuilt`, and none is in
    a gap table — so none of them is `an unbuilt arm` either.
    """
    assert len(OWNED_PATHS) == 4
    assert set(edm.MENU_ROWS) == {path.rsplit(" > ", 1)[-1] for path in OWNED_PATHS}
    for label in edm.MENU_ROWS:
        factory, argument = executer.COMMANDS[label]
        assert factory is edm.EDM, label
        assert argument == edm.MENU_ROWS[label]
        assert executer.is_built(factory, label), label
    assert edm.BUILT_LABELS == tuple(edm.MENU_ROWS)
    assert not hasattr(edm, "MENU_GAPS")
    assert not any(label in executer.MECHANISM_GAPS for label in edm.MENU_ROWS)


def test_every_row_takes_its_argument_from_the_props_file():
    """`MENU_ROWS` against `IJ_Props.txt:282-285` — the file the registry reads.

    Four `binary` keys, and the labels are the props file's own strings. A fifth key,
    `binary13`, is `Options...` and belongs to `ij.plugin.filter.Binary`; it is the reason
    this submenu's backlog group survives this ticket.
    """
    props = (pathlib.Path(image_plus.__file__).parent / "IJ_Props.txt").read_text(
        encoding="utf-8").splitlines()
    entries = dict(line.split("=", 1) for line in props
                   if line.startswith("binary") and "EDM" in line)
    assert len(entries) == 4, entries
    got = {}
    for value in entries.values():
        label, _, rest = value.partition('",')
        got[label.strip('"')] = rest.split('("')[1].rstrip('")')
    assert got == edm.MENU_ROWS == {"Distance Map": "edm", "Ultimate Points": "points",
                                    "Watershed": "watershed", "Voronoi": "voronoi"}


def test_the_flag_word_is_the_documented_one_and_watershed_alone_adds_to_it():
    """`:85` and `:113-125`. 98305, and 229377 for the one argument that keeps a threshold.

    `KEEP_THRESHOLD` is not decoration: `run`'s watershed arm sets a binary threshold at
    `:192` and `PlugInFilterRunner.java:122-123` clears one for every filter that does not
    set this flag. `test_the_watershed_row_leaves_the_threshold_behind` is the observable.
    """
    assert edm.EDM.SETUP_FLAGS == (plugin_filter.DOES_8G | plugin_filter.PARALLELIZE_STACKS
                                   | plugin_filter.FINAL_PROCESSING) == 98305
    assert edm.EDM().setup("edm", None) == 98305
    assert edm.EDM().setup("points", None) == 98305
    assert edm.EDM().setup("voronoi", None) == 98305
    assert edm.EDM().setup("watershed", None) == 98305 + plugin_filter.KEEP_THRESHOLD
    assert edm.EDM().setup("watershed", None) == 229377
    assert edm.EDM().setup("final", None) == plugin_filter.DONE


def test_the_edm_argument_matches_no_branch_at_all():
    """`:112-119` has no arm for `edm` and no else arm, so `processType` keeps Java's `0`.

    Three consequences in one line of the class: `Distance Map`'s own argument is inert, the
    empty string the class comment at `:31` documents behaves identically, and a macro that
    misspells the argument gets an EDM rather than the `IJ.error` every other
    `PlugInFilter` in the tree answers with (`rank_filters.setup:103-105`).
    """
    for argument in ("edm", "", "not-an-argument"):
        instance = edm.EDM()
        instance.setup(argument, None)
        assert instance.process_type == edm.PROCESS_EDM, argument
    assert '} else if (arg.equals("points"))' in JAVA
    assert "else\n            IJ.error" not in JAVA


def test_the_output_type_static_is_now_reachable_from_one_of_its_two_rows():
    """`:101`, and **this test's own claim was overturned by
    [#412](https://github.com/aseeber/PyFiji/issues/412)**.

    It used to read *"the two rows that could move it are both unbuilt"*, and concluded that
    *"the `FLOAT`/`SHORT`/`BYTE` half of `run` and all of `showOutput` are reachable in this
    file and not from the menu"*. `grep` over the pinned tree for `setOutputType(` still finds
    exactly the same two call sites outside the class — `Binary.java:99`
    (`Process ▸ Binary ▸ Options...`) and `Selection.java:925`
    (`Edit ▸ Selection ▸ Make Band...`) — and **one of those two labels is now built**, so a
    user who opens `Binary Options` and picks *32-bit* from the *EDM output:* choice moves a
    static that #351 recorded as unmovable, and three arms of `EDM.run` plus the whole of
    `showOutput` become reachable from the menu.

    That is worth a test rather than a sentence, because it is the shape a stale claim takes:
    nothing about `edm.py` changed and nothing about ij1 changed — a *different* class's row
    got built, three files away, and a reading that had been measured correctly stopped being
    true. `docs/wayfinder/edm-rows.md` §4 and `docs/wayfinder/binary-rows.md` §2.

    **What has not changed is what every *measured* click sees.** Both of #412's reference
    arms drove `Options...` under macro options, where `getNextChoiceIndex` answers the
    choice's own default — which is `outputTypes[EDM.getOutputType()]`, i.e. the value already
    in force — so the cell records `BYTE_OVERWRITE` going in and coming back out. The static
    is reachable and no reference has reached it.
    """
    callers = sorted(path.relative_to(IJ1).as_posix()
                     for path in IJ1.rglob("*.java")
                     if "EDM.setOutputType(" in path.read_text(encoding="utf-8"))
    assert callers == ["ij/plugin/Selection.java", "ij/plugin/filter/Binary.java"]
    built = {label: executer.is_built(executer.COMMANDS[label][0], label)
             for label in ("Options...", "Make Band...")}
    assert built == {"Options...": True, "Make Band...": True}
    assert executer.COMMANDS["Make Band..."][0].__module__ == "pyfiji.ij1.selection"
    assert executer.COMMANDS["Options..."][0].__module__ == "pyfiji.ij1.binary"
    assert edm.get_output_type() == edm.BYTE_OVERWRITE
    with pytest.raises(ValueError, match="Invalid type: 4"):
        edm.set_output_type(4)
    with pytest.raises(ValueError, match="Invalid type: -1"):
        edm.set_output_type(-1)


# ===========================================================================
# 2. The guard, against the four measured cells
# ===========================================================================

@pytest.mark.parametrize("label", sorted(edm.MENU_ROWS))
def test_the_reference_recorded_the_same_refusal_for_all_four_rows(label):
    """`command-effects.tsv:292-295` — `THREW`, `invariant`, and one log line each.

    Read before anything is asserted about PyFiji, because it is what makes the four rows
    one finding rather than four: both specimens, all four arguments, the same message from
    the same line, and `img.px` unmoved in every cell.
    """
    row = ROWS[label]
    assert row["klass"] == "ij.plugin.filter.EDM"
    assert row["arg"] == edm.MENU_ROWS[label]
    assert row["outcome"] == row["outcome_a"] == row["outcome_b"] == "THREW"
    assert row["tier"] == "invariant"
    for specimen in ("a", "b"):
        assert "8-bit binary image (0 and 255) required." in row[f"obs_{specimen}"]
        assert "java.lang.RuntimeException: Macro canceled" in row[f"obs_{specimen}"]


def test_the_guards_message_is_shared_with_one_other_class_and_they_differ_in_the_cell():
    """The literal, the two classes of the pinned tree that raise it, and what separates them.

    **The log line does not identify the class.** `ij/plugin/filter/FractalBoxCounter.java:74`
    raises the same string from the same `ip.isBinary()` test, and its row —
    `Analyze ▸ Tools ▸ Fractal Box Count...` — records the same message in
    `command-effects.tsv`. What tells the two apart in the reference is a term EDM's cell
    does not have: `FractalBoxCounter` calls `imp.deleteRoi()` **before** the guard
    (`:72`), so it refuses *and changes the image*, its cell carries `img.roi=none`, and its
    tier is `specimen-dependent` where all four of these are `invariant`.

    So a row that refuses is not automatically side-effect free, and whoever takes
    `Analyze ▸ Tools` inherits that one — `docs/wayfinder/edm-rows.md` §2.

    `ij/plugin/filter/Binary.java:83` is the third near-neighbour: `"8-bit binary (0 and 255
    only) image required."`, a *different* string for the Erode/Dilate rows, raised in
    `showDialog` rather than in `setup`.
    """
    message = "8-bit binary image (0 and 255) required."
    assert JAVA.count(message) == 1
    hits = {path.relative_to(IJ1).as_posix() for path in IJ1.rglob("*.java")
            if message in path.read_text(encoding="utf-8")}
    assert hits == {"ij/plugin/filter/EDM.java",
                    "ij/plugin/filter/FractalBoxCounter.java"}
    assert NOT_BINARY.endswith(message)

    fractal = ROWS["Fractal Box Count..."]
    assert fractal["tier"] == "specimen-dependent" and fractal["outcome"] == "THREW"
    for specimen in ("a", "b"):
        assert message in ROWS["Distance Map"][f"obs_{specimen}"]
        assert "img.roi" not in ROWS["Distance Map"][f"after_{specimen}"]
    assert "img.roi=none" in fractal["after_a"]
    assert "imp.deleteRoi();" in (
        IJ1 / "ij" / "plugin" / "filter" / "FractalBoxCounter.java").read_text(
            encoding="utf-8")
    assert '"8-bit binary (0 and 255 only) image required."' in (
        IJ1 / "ij" / "plugin" / "filter" / "Binary.java").read_text(encoding="utf-8")


@pytest.mark.parametrize("which", ["a", "b"])
@pytest.mark.parametrize("label", sorted(edm.MENU_ROWS))
def test_every_row_reproduces_the_measured_cell_on_both_specimens(label, which, tmp_path):
    """The strongest assertion in this file: the reference's own precondition, driven.

    `cs.precondition` builds the specimen the harness measured — `img=64x64x17:8bit` with a
    51-199 threshold for a, `96x64x16:16bit` for b — and `cs.stack_digest` is the harness's
    own `stackDigest`. So `img.px` is eight hex characters recorded off a running Fiji and
    recomputed here, with nothing between them that could have moved to fit.

    Two declared divergences, both `fft.py`'s: Fiji's log line carries the app name
    `(Fiji Is Just) ImageJ` that `imagej-legacy` patches into `ij.IJ` and the pinned tree
    does not contain, and `Macro canceled` is a thrown `RuntimeException` there where it is
    `macro.aborted()` here.
    """
    directory = tmp_path / which
    directory.mkdir(parents=True, exist_ok=True)
    cs.precondition(which, directory)
    front = WindowManager.current_image
    before = cs.stack_digest(front)
    assert before == _census(label, "img.px", which)
    IJ.logs.clear()
    macro.reset_abort()

    pfr.PlugInFilterRunner(edm.EDM(), label, edm.MENU_ROWS[label])

    assert IJ.logs == [NOT_BINARY]
    assert macro.aborted()
    assert cs.stack_digest(front) == before, "the row does not touch a pixel"
    assert front.min_threshold == _threshold_of(which), "nor the threshold"
    # And the reference agrees that nothing moved: the merged table's `after_` column is the
    # *diff*, so `img.px` being absent from it is the recorded form of "no pixel changed".
    assert _diff_keys(label, which) == {"wins", "log", "threw"}


def _census(label, key, specimen="a"):
    """The `key=value` in this row's **full** after-state, off
    `command-effects.<specimen>.tsv`'s `after_all` column.

    The merged `command-effects.tsv` keeps only the terms that *changed*, which for these
    four rows is three — so the digest a run has to reproduce is in the per-specimen table
    beside it and not in the merged one. `tests/test_fft.py`'s `cell` reads the merged
    column because its rows moved pixels; these did not, which is the whole finding.
    """
    row = next(r for r in cs.read_tsv(f"command-effects.{specimen}.tsv")
               if r["label"] == label)
    for part in row["after_all"].split("; "):
        name, _, value = part.partition("=")
        if name.strip() == key:
            return value
    return None


def _diff_keys(label, specimen="a"):
    """The keys the merged table recorded as changed for this row and specimen."""
    return {part.partition("=")[0].strip()
            for part in ROWS[label][f"after_{specimen}"].split("; ") if part.strip()}


def _threshold_of(which):
    """The precondition's own threshold, off the reference's `pre_<specimen>` string —
    `thr=51-199` for a and `thr=61259-62009` for b."""
    pre = ROWS["Distance Map"][f"pre_{which}"]
    return float(pre.split("thr=")[1].split(" ")[0].split("-")[0])


def test_the_sixteen_bit_specimen_is_refused_without_a_pixel_being_read():
    """`ImageProcessor.isBinary` is a flat `return false` and `ByteProcessor` is the only
    override — so specimen b's verdict does not depend on its pixels at all.

    The count is asserted rather than asserted-about: one declaration in `ByteProcessor`,
    one in `ImageProcessor`, none anywhere else in `ij/process/`. That is what makes
    *"8-bit binary"* one predicate, and it is why `image_processor.is_binary` can answer
    `False` for `GRAY16`/`GRAY32`/`COLOR_RGB` on the image type alone.
    """
    declarations = {path.relative_to(IJ1).as_posix()
                    for path in (IJ1 / "ij" / "process").glob("*.java")
                    if "public boolean isBinary()" in path.read_text(encoding="utf-8")}
    assert declarations == {"ij/process/ImageProcessor.java", "ij/process/ByteProcessor.java"}

    only_two_values = np.where(np.arange(16 * 16).reshape(16, 16) % 2, 255, 0)
    assert not image_processor.is_binary(Plane(only_two_values.astype(np.uint16),
                                              image_plus.GRAY16))
    assert not image_processor.is_binary(Plane(only_two_values.astype(np.float32),
                                              image_plus.GRAY32))
    assert image_processor.is_binary(Plane(only_two_values.astype(np.uint8),
                                          image_plus.GRAY8))
    assert image_processor.is_binary(Plane(only_two_values.astype(np.uint8),
                                          image_plus.COLOR_256))


def test_the_guard_reads_the_whole_plane_and_not_the_selection():
    """`ByteProcessor.isBinary`'s loop bound is `width*height` (`:1283`), so a selection
    that contains only 0 and 255 does not make a grey image binary.

    Specimen a is the case: 8-bit, and 0/255 nowhere near everywhere. This is also why
    `EDM.setup`'s guard fires before `ip.resetRoi()` at `:134` rather than after — the roi
    was never going to matter.
    """
    grey = ONE_DISC.copy()
    grey[0, 0] = 7
    assert not image_processor.is_binary(Plane(grey, image_plus.GRAY8))
    assert image_processor.is_binary(Plane(ONE_DISC, image_plus.GRAY8))
    assert "for (int i=0; i<width*height; i++)" in (
        IJ1 / "ij" / "process" / "ByteProcessor.java").read_text(encoding="utf-8")


def test_the_guard_stops_the_runner_before_the_dialog_the_fork_table_names():
    """`macro-fork.tsv:292-295` files all four rows under
    `structural:setup-dialog@EDM.showDialog:152`, and no measured run reached it.

    `PlugInFilterRunner.java:48-49` returns on `DONE` from `setup`, and `showDialog` is only
    called at `:61-63`; `ExtendedPlugInFilter.java:36-37` says the same thing in prose. So
    the fork the table attributes is a **static** attribution — which is exactly what its
    `refused` verdict column means — and the assertion here is that PyFiji's runner agrees:
    a 17-slice stack, whose `ij.setup_dialog` would raise by name, refuses on the guard
    instead and never reaches the question.
    """
    rows = {r[0]: r for r in _fork_rows()}
    for label in edm.MENU_ROWS:
        assert rows[label][7] == "structural:setup-dialog@EDM.showDialog:152"
        assert rows[label][-1] == "refused"

    stack = np.stack([ONE_DISC] * 3)
    stack[0, 0, 0] = 7                          # not binary, so the guard fires
    imp, _ = drive("Distance Map", stack)
    assert imp.stack_size() == 3
    assert IJ.logs == [NOT_BINARY]


def _fork_rows():
    path = pathlib.Path(__file__).resolve().parent.parent / "docs" / "wayfinder"
    lines = (path / "macro-fork.tsv").read_text(encoding="utf-8").splitlines()
    return [line.split("\t") for line in lines[1:] if line.split("\t")[0] in edm.MENU_ROWS]


# ===========================================================================
# 3. The EDM against an exact distance map — the class's own javadoc as oracle
# ===========================================================================

def test_the_javadoc_states_the_bound_this_file_reads():
    """The oracle is a quotation, so it is pinned as one.

    If a future ij1 bump reworded or dropped these two sentences, every assertion in this
    section would be measuring something the class no longer claims.
    """
    # The javadoc wraps, so the quotation is read off the comment with its `\n * ` gutter
    # collapsed — which is also why the two sentences are pinned separately.
    prose = " ".join(line.strip(" *") for line in JAVA.splitlines())
    assert "deviation from a full calculation being between -0.09 and 0" in prose
    assert "The algorithm is exact for distances<13." in prose
    assert ("the fraction of pixels deviating from the exact result is in the 10^-5 range"
            in prose)
    assert "most deviations between -0.03 and -0.04" in prose
    assert "8SSEDT" in prose


@pytest.mark.parametrize("name,pixels", [("one_disc", ONE_DISC), ("dumbbell", DUMBBELL),
                                         ("square", SQUARE), ("two_points", two_points())])
def test_the_edm_is_exactly_the_true_distance_map_on_four_specimens(name, pixels):
    """`make_float_edm` against `exact_edm`, to the float32 that stores it.

    Three of the four specimens carry distances well past 13 — the square reaches 34 and
    the two-point specimen 53.85 — and **not one pixel of any of them deviates**. So the
    javadoc's *"exact for distances<13"* is a sufficient condition and not a necessary one:
    what the algorithm needs to miss a nearest point is a *curved* boundary, which is
    `BIG_DISC`'s subject below.
    """
    got = edm.EDM().make_float_edm(pixels, 0, False)
    exact = exact_edm(pixels)
    assert got.dtype == np.float32
    assert np.array_equal(got, float_processor.java_float(exact))
    assert (got == 0).sum() == (pixels == 0).sum(), "every background pixel is 0"


def test_the_deviation_is_one_signed_and_bounded():
    """`BIG_DISC`, the specimen that deviates: 28 of 6400 pixels, none of them by more
    than 0.047, and every one of them an **over**estimate.

    This is the half of the oracle that cannot be satisfied by an exact distance transform
    written in place of ij1's algorithm, and it is why the numbers are pinned rather than
    bounded: an exact transform gives 0 deviating pixels, and a broken 8SSEDT gives either
    the wrong count or a deviation outside the javadoc's 0.09.
    """
    got = edm.EDM().make_float_edm(BIG_DISC, 0, False).astype(np.float64)
    exact = exact_edm(BIG_DISC)
    deviation = exact - got                     # the javadoc's own subtraction order
    off = np.abs(deviation) > 1e-5

    assert exact.max() == 35.0
    assert int(off.sum()) == 28
    # `1e-5` and not `0`, because `exact` is a float64 brute force and `got` is the float32
    # the class stores: at a distance of 30 the representable step is 2e-6, so an *equal*
    # pixel can come back 2e-7 either side. The bound below is four orders above that.
    assert (deviation <= 1e-5).all(), "the approximation never underestimates"
    assert (deviation[off] < 0).all(), "and every real deviation is an overestimate"
    assert deviation.min() >= -DEVIATION_BOUND
    assert round(float(deviation.min()), 4) == -0.0469
    assert sorted(np.unique(np.round(deviation[off], 4))) == [-0.0469, -0.0385,
                                                              -0.0328, -0.0272]


def test_no_pixel_below_thirteen_deviates_on_any_specimen():
    """*"The algorithm is exact for distances<13"* (`:40`), asserted as the guarantee it is.

    The nearest deviating pixel of `BIG_DISC` sits at a true distance of 15.23, and the
    three specimens above deviate nowhere at all — so across 19,872 pixels the statement
    has no counterexample here. It is the assertion a wrong transcription fails first:
    almost every way to get `edmLine` or `minDist2` wrong moves a *short* distance.
    """
    worst = None
    for pixels in (ONE_DISC, DUMBBELL, SQUARE, two_points(), BIG_DISC):
        got = edm.EDM().make_float_edm(pixels, 0, False).astype(np.float64)
        exact = exact_edm(pixels)
        off = np.abs(exact - got) > 1e-5
        if off.any():
            nearest = float(exact[off].min())
            worst = nearest if worst is None else min(worst, nearest)
            assert nearest >= EXACT_BELOW, pixels.shape
    assert round(worst, 2) == 15.23, "BIG_DISC's nearest deviating pixel"


def test_the_rate_the_javadoc_calls_typical_is_not_a_bound():
    """*"typically the fraction of pixels deviating ... is in the 10^-5 range"* (`:41-42`).

    On `BIG_DISC` it is 4.4e-3, two orders of magnitude above that — and the sentence is
    still honest, because a solid disc filling half its frame is the adversarial case for
    this algorithm: every deviating pixel is far from the background *and* on a curved
    ridge. Recorded rather than asserted against ij1's figure, because *"typically"* is a
    claim about the images people have, which this specimen is not.
    """
    got = edm.EDM().make_float_edm(BIG_DISC, 0, False).astype(np.float64)
    off = np.abs(exact_edm(BIG_DISC) - got) > 1e-5
    assert round(float(off.sum() / off.size), 5) == 0.00438
    assert off.size == 6400


def test_an_image_with_no_background_pixel_gets_the_documented_size_limit():
    """A plane that is entirely foreground: no candidate is ever proposed, so `minDist2`
    returns the `Integer.MAX_VALUE` it was handed and every pixel becomes `sqrt(2^31)`.

    Which is *"Maximum image diagonal for EDM: 46340 pixels (sqrt(2^31))"* (`:46`) — the
    javadoc's limit and this fill are the same number, because both are the point at which
    the squared distance stops fitting in a Java `int`.
    """
    got = edm.EDM().make_float_edm(np.full((8, 8), 255, np.uint8), 0, False)
    assert np.unique(got).tolist() == [pytest.approx(46340.95, abs=0.01)]
    assert float(got[0, 0]) == float(float_processor.java_float(
        np.sqrt(np.float64(float_processor.java_float(edm.INT_MAX)))))
    assert "Maximum image diagonal for EDM: 46340 pixels (sqrt(2^31))" in JAVA


def test_edges_are_background_measures_from_one_pixel_outside_the_image():
    """`edgesAreBackground`, the argument every call site in the pinned tree passes `false`.

    `yDist` is `y+1` going down and `height-y` coming up (`:293`, `:305`), and `edmLine`'s
    x term is `x+1` and `width-x` (`:334`, `:351`) — so the first row of an all-foreground
    image is at distance 1 from outside and not 0, and the corner is 1 rather than sqrt(2).
    Driven directly because no row reaches it; `RoiEnlarger` is the class that would.
    """
    got = edm.EDM().make_float_edm(np.full((8, 8), 255, np.uint8), 0, True)
    assert got[0].tolist() == [1.0] * 8
    assert got[:, 0].tolist() == [1.0] * 8
    assert got[3, 3] == 4.0 and got[4, 4] == 4.0
    assert got.max() == 4.0, "the centre of an 8x8 frame"
    sites = {path.relative_to(IJ1).as_posix() for path in IJ1.rglob("*.java")
             if "makeFloatEDM (" in path.read_text(encoding="utf-8")
             or "makeFloatEDM(" in path.read_text(encoding="utf-8")}
    assert sites == {"ij/plugin/filter/EDM.java", "ij/plugin/RoiEnlarger.java"}
    assert "makeFloatEDM (ip, 0, false)" in (
        IJ1 / "ij" / "plugin" / "RoiEnlarger.java").read_text(encoding="utf-8")


# ===========================================================================
# 4. The four rows on an image the guard admits
# ===========================================================================

def test_distance_map_writes_the_rounded_edm_into_the_eight_bit_plane():
    """`run:205-208` — `ip.setPixels(0, floatEdm)`, whose rounding is `+0.5f` and clamp
    0..255 (`byte_processor.set_pixels_from_float`).

    So the row's visible answer is the float EDM rounded half-up, and the two places that
    can be read off `DUMBBELL`'s middle row are 8.49 -> 8 and 7.81 -> 8.

    **The range `setPixels` installs is the float EDM's and it does not reach the image**
    (0..9 here, where the `ImagePlus` keeps 0..255). That is not this class's divergence: a
    PyFiji filter returns a `Plane` and `plugin_filter_runner._write_back` copies `pixels`
    alone, so every processor-level range a filter sets is dropped —
    `image_math._reset_unless_byte` is the same shape and shipped first. Asserted on the
    returned plane, where it is observable, and named here rather than worked around.
    """
    imp, _ = drive("Distance Map", DUMBBELL)
    float_edm = edm.EDM().make_float_edm(DUMBBELL, 0, False)
    expected = np.floor(float_edm.astype(np.float64) + 0.5).astype(np.uint8)
    assert np.array_equal(imp.plane(), expected)
    assert imp.plane()[16, 18] == 8 and round(float(float_edm[16, 18]), 2) == 8.49
    assert imp.plane()[16, 19] == 8 and round(float(float_edm[16, 19]), 2) == 7.81
    assert IJ.logs == [] and not macro.aborted()

    instance = edm.EDM()
    instance.setup("edm", imp)
    returned = instance.run(Plane(DUMBBELL.copy(), image_plus.GRAY8))
    assert returned.range() == (0.0, float(float_edm.max())) == (0.0, 9.0)
    assert imp.display_range() == (0.0, 255.0), "the runner writes pixels only"


def test_distance_map_over_255_resets_the_display_range_instead():
    """`run:207` — `if (floatEdm.getMax() > 255.) ip.resetMinAndMax()`.

    The guard exists because `setPixels` has just installed the float EDM's range, and a
    plane whose values saturate at 255 while its range says 0..46340 is drawn black. The
    all-foreground specimen is the case that reaches it, at `sqrt(2^31)`.
    """
    imp, _ = drive("Distance Map", np.full((8, 8), 255, np.uint8))
    assert (imp.plane() == 255).all(), "every distance clamps"
    assert imp.display_range() == (0.0, 255.0)


def test_ultimate_points_keeps_the_edm_value_at_the_maxima_and_zeroes_the_rest():
    """`run:173-186` with `SINGLE_POINTS` — *"the points are assigned the EDM value, which
    is equal to the radius of the largest circle that fits into the particle"* (`:11-13`).

    `ONE_DISC` is radius 10, so the one ultimate point carries 10; the mask
    `MaximumFinder` returns is what `resetMasked` zeroes around it, with `resetOnThis == 0`
    — the polarity Voronoi inverts.
    """
    imp, _ = drive("Ultimate Points", ONE_DISC)
    out = imp.plane()
    assert sorted(np.unique(out).tolist()) == [0, 10]
    ys, xs = np.nonzero(out)
    assert len(ys) >= 1
    float_edm = edm.EDM().make_float_edm(ONE_DISC, 0, False)
    assert float(float_edm[ys[0], xs[0]]) == 10.0, "the point sits on the EDM's maximum"
    assert float_edm.max() == 10.0


def test_the_watershed_row_cuts_the_neck_and_leaves_a_threshold_behind():
    """`run:189-192` — the segmented mask copied in, and `ip.setBinaryThreshold()`.

    `DUMBBELL` is one particle, so a correct watershed has to invent the line that makes it
    two: 11 pixels of the 0/255 input become 0, all of them in the neck. The threshold is
    the invisible one `Thresholder`'s two built rows also leave (`min == max`,
    `NO_LUT_UPDATE`), and it survives the run because `watershed` is the argument that adds
    `KEEP_THRESHOLD` — `PlugInFilterRunner.java:122-123` would otherwise have cleared it.
    """
    imp, runner = drive("Watershed", DUMBBELL)
    out = imp.plane()
    assert sorted(np.unique(out).tolist()) == [0, 255]
    cut = (DUMBBELL == 255) & (out == 0)
    assert int(cut.sum()) == 11
    assert set(np.nonzero(cut)[1].tolist()) == {24}, "one column, in the neck"
    assert runner.flags & plugin_filter.KEEP_THRESHOLD
    assert imp.min_threshold == imp.max_threshold == 255.0
    assert imp.is_threshold()


def test_voronoi_keeps_the_dividing_lines_and_zeroes_the_cells():
    """`run:166-186` with the polarity swapped — *"the value inside the Voronoi cells is
    zero; the pixel values of the dividing lines ... are equal to the distance to the two
    nearest particles"* (`:22-25`).

    Two single-pixel particles 23 apart, so the line is the column midway between them and
    its value is the background EDM there. `resetMasked`'s third argument is `-1` for this
    arm — `(byte)255`, i.e. the pixels `MaximumFinder` marked — which is the one line that
    separates it from `Ultimate Points`.
    """
    imp, _ = drive("Voronoi", two_points())
    out = imp.plane()
    lines = np.nonzero(out)
    assert set(lines[1].tolist()) == {19}, "one full-height column, midway"
    background_edm = edm.EDM().make_float_edm(two_points(), 255, False)
    expected = np.floor(background_edm[12, 19].astype(np.float64) + 0.5)
    assert out[12, 19] == expected == 11
    assert (out[:, :19] == 0).all() and (out[:, 20:] == 0).all()


@pytest.mark.parametrize("inverted_lut,black_background,background255", [
    (False, False, True), (False, True, False), (True, False, False), (True, True, True)])
def test_the_polarity_is_the_two_term_disjunction_and_the_threshold_agrees(
        inverted_lut, black_background, background255):
    """`setup:136-137`, and the same expression at `ImageProcessor.java:823`.

    An inverted LUT and a black background *cancel*: with both or neither the background is
    the 255 end. Asserted through `set_binary_threshold` as well as through `setup`, because
    two spellings of one rule is how they drift — and here they would drift inside one
    click, since `run`'s watershed arm calls both.
    """
    prefs.set_black_background(black_background)
    imp = image_plus.ImagePlus.from_array("bin", ONE_DISC.copy())
    if inverted_lut:
        from pyfiji.ij1 import lut
        imp.luts[0] = lut.inverting()
        imp.color_model = imp.luts[0]
    assert imp.is_inverted_lut() == inverted_lut

    instance = edm.EDM()
    instance.setup("edm", imp)
    assert instance.background255 is background255

    imp.set_binary_threshold()
    assert imp.min_threshold == (0.0 if background255 else 255.0)
    assert imp.max_threshold == imp.min_threshold


def test_the_polarity_decides_which_pixels_the_distance_is_measured_to():
    """The observable behind `background255`: with the background at the 255 end, the row
    measures the distance to the pixels the other specimen called objects.

    `run:166-168`, and the assertion is the one that makes the flag worth a field — the two
    outputs are each other's EDM, not a rescaling of one answer.
    """
    prefs.set_black_background(False)               # no inverted LUT, so background255
    imp, _ = drive("Distance Map", ONE_DISC)
    inverted_sense = imp.plane()
    prefs.set_black_background(True)
    imp, _ = drive("Distance Map", ONE_DISC)
    normal_sense = imp.plane()
    assert (inverted_sense[ONE_DISC == 255] == 0).all()
    assert (normal_sense[ONE_DISC == 0] == 0).all()
    assert normal_sense.max() == 10 and inverted_sense.max() > 10


def test_the_row_ignores_the_selection_the_runner_hands_it():
    """*"Note: These functions do not take ROIs into account"* (`:30`), which `setup`'s
    `ip.resetRoi()` at `:134` is how ij1 arranges.

    ADR 0007 keeps the roi on the `ImagePlus`, so what a `Plane` has to ignore is the
    runner's `roi`/`mask` keywords — and `run` does, which is this assertion: the same
    pixels with a selection as without, over the whole plane and not just inside it.
    """
    from pyfiji.ij1.roi import Roi

    imp, _ = drive("Distance Map", ONE_DISC)
    without = imp.plane().copy()

    imp = image_plus.ImagePlus.from_array("bin", ONE_DISC.copy())
    imp.roi = Roi(4, 4, 8, 8)
    WindowManager.reset()
    WindowManager.set_temp_current_image(imp)
    try:
        pfr.PlugInFilterRunner(edm.EDM(), "Distance Map", "edm")
    finally:
        WindowManager.set_temp_current_image(None)
    assert np.array_equal(imp.plane(), without)


# ===========================================================================
# 5. The three output types no click reaches
# ===========================================================================

@pytest.mark.parametrize("output_type,dtype,prefix", [
    (edm.FLOAT, np.float32, "EDM of "), (edm.SHORT, np.uint16, "EDM of "),
    (edm.BYTE, np.uint8, "EDM of ")])
def test_a_new_window_is_built_and_the_input_is_left_alone(output_type, dtype, prefix):
    """`run:194-216` and `showOutput:416-432` — the half `Binary`'s `Options...` row turns on.

    Three things at once, and `NO_CHANGES` is the one that matters: `setup:124-125` sets it
    for any output type but `BYTE_OVERWRITE`, so the runner asks nothing of the return and
    the input keeps its pixels. The title is `TITLE_PREFIX` plus `getShortTitle`, and the
    window arrives on the second `setup` call rather than from `run`.
    """
    edm.set_output_type(output_type)
    shown = []
    saved = image_plus.show_listener
    image_plus.show_listener = shown.append
    try:
        imp, runner = drive("Distance Map", ONE_DISC, title="blobs 2.tif")
    finally:
        image_plus.show_listener = saved
    assert np.array_equal(imp.plane(), ONE_DISC), "the input is untouched"
    assert runner.flags & plugin_filter.NO_CHANGES
    assert len(shown) == 1
    out = shown[0]
    assert out.title == prefix + "blobs2"
    assert out.plane().dtype == dtype
    assert out.plane().max() > 0


def test_the_short_output_scales_by_the_edms_own_unit():
    """`make16bitEDM:255-260`, and `ONE`/`SQRT2`/`SQRT5` are the check on the arithmetic.

    The window is `0 .. 65535/41`, so a distance of one pixel lands on 41 and the two
    diagonal units ij1 kept as public constants fall out of it: `41*sqrt(2)` is 57.98 and
    `41*sqrt(5)` is 91.68, which the scaling rounds to 58 and 92.
    """
    plane = Plane(np.array([[255, 255, 0], [255, 255, 255], [255, 255, 255]], np.uint8),
                  image_plus.GRAY8)
    got = edm.EDM().make_16bit_edm(plane)
    assert got.image_type == image_plus.GRAY16
    float_edm = edm.EDM().make_float_edm(plane.pixels, 0, False)
    assert float(float_edm[0, 1]) == 1.0                    # one pixel from the background
    assert int(got.pixels[0, 1]) == edm.ONE == 41
    assert float(float_edm[1, 1]) == pytest.approx(np.sqrt(2))
    assert int(got.pixels[1, 1]) == edm.SQRT2 == 58
    assert int(round(41 * np.sqrt(2))) == 58
    assert float(float_edm[1, 0]) == pytest.approx(np.sqrt(5))
    assert int(got.pixels[1, 0]) == edm.SQRT5 == 92
    assert int(round(41 * np.sqrt(5))) == 92


# ===========================================================================
# 6. The two public methods no row reaches
# ===========================================================================

def test_to_edm_ignores_the_polarity_and_always_resets_the_range():
    """`toEDM:234-237`, the entry `ij.plugin.RoiEnlarger` uses (`:239`, `:263`).

    Two differences from the `Distance Map` row, both in what it does *not* do: the
    background is the hard-coded 0 of `makeFloatEDM(ip, 0, false)`, so `blackBackground` and
    an inverted LUT are both ignored; and `resetMinAndMax` is unconditional where the row
    resets only past 255.
    """
    plane = Plane(ONE_DISC.copy(), image_plus.GRAY8)
    prefs.set_black_background(False)              # would flip the row's polarity
    got = edm.EDM().to_edm(plane)
    float_edm = edm.EDM().make_float_edm(ONE_DISC, 0, False)
    assert np.array_equal(got.pixels,
                          np.floor(float_edm.astype(np.float64) + 0.5).astype(np.uint8))
    assert got.range() == (0.0, 255.0), "resetMinAndMax, not the float EDM's range"
    assert np.array_equal(plane.pixels, ONE_DISC), "the argument is not mutated"


def test_to_watershed_ands_the_mask_in_where_the_row_copies_it():
    """`toWatershed:244-248` — `Blitter.AND`, and the row's arm uses `Blitter.COPY`.

    On a specimen whose background the segmentation would have painted, the two differ: AND
    cannot turn a background pixel into an object. No caller in the pinned tree, and it is
    public API in the shipped jar.
    """
    plane = Plane(DUMBBELL.copy(), image_plus.GRAY8)
    anded = edm.EDM().to_watershed(plane)
    imp, _ = drive("Watershed", DUMBBELL)
    assert np.array_equal(anded.pixels, imp.plane() & DUMBBELL)
    assert (anded.pixels[DUMBBELL == 0] == 0).all()
    assert "Blitter.AND" in JAVA and "Blitter.COPY" in JAVA


# ===========================================================================
# 7. The interruption arm, and the field it sets
# ===========================================================================

def test_an_interrupted_pass_abandons_the_row_and_the_output(monkeypatch):
    """`makeFloatEDM:295-297` returning null, and the two things `run` then does.

    PyFiji's threads are not interruptible, so `_thread_interrupted` is a false test the module
    docstring's closing section names rather than a deleted branch — and this is what keeps the
    arm behind it reachable: with the test true, the EDM is None, `run` sets `interrupted`, the
    plane comes back untouched, and `showOutput` declines to build a window.

    Spelled that way round on purpose: `silent_arms.BLOCK_MARKER` sweeps for the section's
    heading, and a test file quoting it joins a pinned list of files outside that tool's corpus
    (`tests/test_silent_arms.py`'s `MARKER_OUTSIDE_THE_DOMAIN`). Two files are on it for good
    reasons; a third for a passing reference would be the trap that list exists to make visible.
    """
    monkeypatch.setattr(edm, "_thread_interrupted", lambda: True)
    assert edm.EDM().make_float_edm(ONE_DISC, 0, False) is None

    instance = edm.EDM()
    instance.out_image_type = edm.FLOAT
    plane = Plane(ONE_DISC.copy(), image_plus.GRAY8)
    assert instance.run(plane) is plane
    assert instance.interrupted
    assert instance.run(plane) is plane, "and every later slice of the stack"
    instance._show_output()
    assert instance.out_imp is None


def test_the_progress_bar_is_off_for_the_two_watershed_rows():
    """`run:169` — *"watershed has its own progress bar"* — and `addProgress:436`'s
    `nPasses == 0` early return is what makes that true.

    `setNPasses` forwards to the `MaximumFinder` for the three arms that use one (`:226`),
    so the two watershed rows report one bar between the two classes and the EDM half of
    them reports none.
    """
    IJ.progress.clear()
    instance = edm.EDM()
    instance.setup("watershed", None)
    instance.set_n_passes(4)
    assert instance.n_passes == 4 and instance.max_finder.n_passes == 4
    instance.run(Plane(DUMBBELL.copy(), image_plus.GRAY8))
    assert instance.n_passes == 0, "run:169 turned it off"

    instance = edm.EDM()
    instance.setup("edm", None)
    instance.set_n_passes(2)
    assert instance.max_finder.n_passes == 0, "USES_MAX_FINDER[EDM] is false"
    IJ.progress.clear()
    instance.run(Plane(BIG_DISC.copy(), image_plus.GRAY8))
    # `BIG_DISC` is 80 rows and `PROGRESS_INTERVAL` is 100, so `nProgressUpdates` is 0 and
    # the addendum is 0: the two calls happen — one per direction, at `y == 0` — and each
    # reports the same fraction. An image *taller* than 100 rows is what moves it.
    assert instance.progress_done == 0.0 and IJ.progress == [0.0, 0.0]

    instance = edm.EDM()
    instance.setup("edm", None)
    instance.set_n_passes(1)
    IJ.progress.clear()
    instance.run(Plane(np.pad(np.full((240, 8), 255, np.uint8), 4), image_plus.GRAY8))
    assert len(IJ.progress) == 6, "three per direction, at y = 0, 100 and 200"
    assert IJ.progress == [pytest.approx(0.25 * n) for n in (1, 2, 3, 4, 5, 6)]
    assert instance.progress_done == 1.5, "half a pass per direction, 0.25 at a time"
