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

THE ONE DECISION THIS FILE WAS ABOUT, AND HOW IT ENDED
======================================================
~~*"`Histogram` is a **`NeedsMechanism`** row on `ij.gui.HistogramWindow`, and the statement
it stops at is `run:70`'s `new HistogramPlot()`."*~~

**The row runs** as of [#569](https://github.com/aseeber/PyFiji/issues/569), which built
`ij.gui.HistogramPlot`, `ij.gui.HistogramWindow` and the Qt window under it over #563's
measured glyph atlas. The struck sentence is kept because it is the reason this file was
shaped the way it was: two whole groups of the reference, 342 cells, sat in
`histogram_survey.GATED` with their answers already measured, and **nothing had to be
re-measured to pay them**.

What is still true of the struck paragraph is the coupling: the row touches that class
**twice** and the first time is not a window — `showDialog:85` reads its
`public static int nBins` and `:143` writes it back, and those two lines are the only reader
and the only writer of that field in the 1.54p tree. The field moved to
`ij1/histogram_window.py` with the class.

§1 is the committed cell: `command-effects.tsv:356`'s `img.px` on both specimens, out of
this port's arithmetic.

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
import surface_plotter_survey as sp  # noqa: E402

from pyfiji.ij1 import (distribution, executer, histogram,  # noqa: E402
                        histogram_plot, histogram_window, image_plus, macro,
                        shortfall)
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

#: `tools/command_effects.js:482-497` — the one options string every row of
#: `command-effects.tsv` was driven with. It names no key this dialog reads, so
#: `getNextNumber` answers each widget's own text and `getNextBoolean` answers **false**
#: for every checkbox (`GenericDialog.java:1340-1354`). That is what makes a driven click
#: arrive at `run:69` with `useImageMinAndMax` off and the display range in `xMin`/`xMax`.
HARNESS_OPTIONS = "path=F:/PyFiji/build/cef/w/o.tif"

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
    """Every static this row writes, put back — the module's six, and the ambient ones.

    `histogram.reset` is the module's own door and is what the survey uses. `macro` options
    and `IJ.macroRunning` are borrowed by a drive and belong to whoever set them.

    **The image list is in here because #569's tests add to it**, and
    [#571](https://github.com/aseeber/PyFiji/issues/571) is the ticket that paid for
    learning why: a suite that leaks a current image turns four cases of
    `tests/test_plugin_filter_runner.py` red in a combined run and green alone, because a
    runner that should stop at `setup` reaches `run`. `HistogramPlot.show` registers
    through `WindowManager.set_temp_current_image`, and the specimens `_drive_table` shows
    go into `images`, so both are restored.
    """
    from pyfiji.ij1 import window_manager

    running = IJ.macro_running()
    listener = image_plus.show_listener
    window_listener = histogram_window.show_listener
    # **Set to None for the duration, and that is an assertion rather than a tidy-up.**
    # `histogram_window.open_window` reads an unset listener as ij1's
    # `IJ.getInstance()==null` and takes `ImageWindow.java:146`'s exemption, which is the
    # arm every test in this file drives. Another suite that builds a `MainWindow` --
    # `tests/test_command_registry.py` does, through `command_survey.pyfiji_tree` --
    # installs a real one process-wide, and without this line these tests would pass alone
    # and take the Qt path in a combined run.
    histogram_window.show_listener = None
    kept = list(window_manager.WindowManager.images)
    yield
    histogram.reset()
    macro.set_options(None)
    IJ.set_macro_running(running)
    image_plus.show_listener = listener
    histogram_window.show_listener = window_listener
    window_manager.WindowManager.set_temp_current_image(None)
    for imp in list(window_manager.WindowManager.images):
        if imp not in kept:
            window_manager.WindowManager.remove_image(imp)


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


def specimen(name):
    """ADR 0014's specimen, with the three preconditions `command-effects.tsv` was taken
    under that this row can read: the selection, the threshold and **the edit**.

    `command_effects.js:2224-2227` sets `thr=51-199` with `NO_LUT_UPDATE` and then changes
    **one pixel** — `ip.set(0, 1, was+1)` — so that `Undo` has something to restore. That
    single pixel is the whole of the difference between `f485194b` and the committed
    `bef32944`: specimen a's histogram is taken over the whole 64x64 plane (see
    `Histogram.run:74`), so an edit anywhere in it moves two bins, the mean and the
    standard deviation, and six captions with them. **Specimen b is the control** — its
    edit is at the same coordinate, its histogram is taken over the 16x16 *selection*, and
    `d8a6fb31` comes back with or without it.

    Built from `surface_plotter_survey.specimen_pixels`, which is
    `command_effects.js:1922-1955` written out a second time in numpy — the arithmetic
    recipe that makes a cell taken on a running Fiji reproducible here from nothing.
    """
    from pyfiji.ij1 import roi as roi_module

    planes = sp.specimen_pixels(name).copy()
    n, h, w = planes.shape
    image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
    was = int(planes[0, 1, 0])                                # :2224
    planes[0, 1, 0] = (was + 1) % (256 if name == "a" else 65536)         # :2225
    imp = image_plus.ImagePlus("s.tif", planes.reshape(1, n, 1, h, w), image_type)
    imp.roi = roi_module.Roi(32, 32, 16, 16)                  # :2218
    if name == "b":
        imp.set_display_range(60000, 65535)                   # buildSpecimenB:1952
    return imp


# ===========================================================================
# 1. The committed cell, out of this port's arithmetic
# ===========================================================================

@pytest.mark.parametrize("name,column,digest,properties", [
    ("a", "after_a", "bef32944", 2),
    ("b", "after_b", "d8a6fb31", 0),
])
def test_the_running_fijis_own_digest_comes_back_out_of_this_port(
        name, column, digest, properties):
    """**The headline.** `command-effects.tsv:356` recorded `img.px` for this row on a
    running Fiji months before any of these classes existed; this port computes it.

    Nothing about that reading can be fitted to: it was taken on a machine driving a real
    menu, and both specimens are arithmetic recipes this file rebuilds. The digest is
    `stackDigest` (`command_effects.js:1212-1218`) for a one-slice image — SHA-256 over
    the pixel bytes, first four as hex, and **big-endian**, because the oracle's `bytesOf`
    goes through a `ByteBuffer` and Java's is.

    **`img.prop` is the second observable and it is the bin width's**, asserted here as a
    count because that is what the cell carries: two properties on the 8-bit specimen and
    none on the 16-bit one, which is `HistogramWindow.getResultsTable:508` naming the
    column `bin start` and `HistogramPlot.show:380` swallowing the throw.

    The options string is the one every row of that table was driven with. It names no key
    this dialog reads, so every numeric field answers its own widget's text and every
    checkbox answers false — which is what sends the 8-bit specimen down `run:75`'s
    `StackStatistics` arm and the 16-bit one down `run:79`'s.
    """
    import hashlib

    import numpy as np
    from pyfiji.ij1 import window_manager

    imp = specimen(name)
    window_manager.WindowManager.add_image(imp)
    window_manager.WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, HARNESS_OPTIONS)
    plot = window_manager.WindowManager.temp_current_image
    driven = {k.strip(): v.strip() for k, v in
              (p.split("=", 1) for p in effects_row()[column].split(";") if "=" in p)}
    mine = hashlib.sha256(
        np.asarray(plot.processor().pixels, dtype=">u4").tobytes()).hexdigest()[:8]
    assert driven["img.px"] == mine == digest
    assert (plot.width, plot.height) == (int(driven["img.w"]), int(driven["img.h"]))
    assert plot.bit_depth() == 24 and driven["img.bd"] == "24"
    assert plot.title == driven["img.title"] == "Histogram of s"
    held = [k for k in ("XValues", "YValues") if plot.get_property(k) is not None]
    assert len(held) == properties == int(driven["img.prop"].split(":")[0])


def test_the_one_pixel_edit_is_what_separates_the_two_specimens():
    """The control for `specimen`'s third precondition, in both directions.

    Dropping the edit changes specimen a's digest and leaves specimen b's alone, because
    `Histogram.run:74` drops the selection on the 8-bit arm and `ImagePlus.getStatistics`
    honours it on the 16-bit one. A port that reproduced one cell and not the other would
    look like an arithmetic defect; it would be a missing precondition.
    """
    import hashlib

    import numpy as np
    from pyfiji.ij1 import roi as roi_module
    from pyfiji.ij1 import window_manager

    digests = {}
    for name in ("a", "b"):
        # **The temp current image is cleared between the two**, and the reason is this
        # row's own tail: `histogram_window.open_window` takes `ImageWindow.java:146`'s
        # exemption and leaves the plot as `WindowManager.setTempCurrentImage`, so a
        # second drive in the same process would read `IJ.getImage()` as the *previous
        # histogram*. That is ij1's batch-mode behaviour and not a leak — but a loop that
        # drives two specimens has to undo it, and a loop that did not would measure a
        # histogram of a histogram.
        window_manager.WindowManager.set_temp_current_image(None)
        planes = sp.specimen_pixels(name)
        n, h, w = planes.shape
        image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
        imp = image_plus.ImagePlus("s.tif", planes.reshape(1, n, 1, h, w), image_type)
        imp.roi = roi_module.Roi(32, 32, 16, 16)
        if name == "b":
            imp.set_display_range(60000, 65535)
        window_manager.WindowManager.add_image(imp)
        window_manager.WindowManager.set_current_image(imp)
        executer.run_with_options(LABEL, HARNESS_OPTIONS)
        plot = window_manager.WindowManager.temp_current_image
        digests[name] = hashlib.sha256(
            np.asarray(plot.processor().pixels, dtype=">u4").tobytes()).hexdigest()[:8]
    assert digests["a"] == "f485194b" != "bef32944"
    assert digests["b"] == "d8a6fb31"


# ===========================================================================
# 1a. The table itself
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
    """`--compare` is 0, and **the escrow paid out**.

    671 of 4,093 cells are gated, where #369 left 1,013. `GATED` is an **empty dict** —
    kept rather than deleted, because `compare` prints both censuses and a gate that is not
    printed is a gate nobody re-examines. What took its place is one `group.specimen` case,
    a fourth gate level, holding the nine-specimen grid's one calibrated member against an
    absence that is not this row's.

    The 342 cells the two groups held came back **304 compared and 38 gated**, and the 304
    agreed on the first comparison — which is the argument for a gated case over a dropped
    one, at nineteen times the size `tests/test_surface_plotter.py` made it at.
    """
    assert sv.compare() == 0
    assert sv.GATED == {}
    assert set(sv.GATED_CASES) == {"plot.cal8", "table.cal8"}
    assert set(sv.GATED_FIELDS) == {"setuparm.histogramHasTheBranch"}
    assert set(sv.GATED_STATES) == {"door", "range", "setuparm"}
    paid = sum(1 for r in reference if r["group"] in ("plot", "table"))
    assert paid == 342
    still_gated = sum(1 for r in reference
                      if r["group"] in ("plot", "table") and sv.gate_for(r) is not None)
    assert still_gated == 38
    paid_cases = len({sv.case_key(r) for r in reference
                      if r["group"] in ("plot", "table")})
    assert paid_cases == 18


def test_a_gate_that_stopped_gating_would_be_caught_rather_than_compared(reference):
    """The positive control for `gate_for`, in both directions.

    A gate is a *withholding*, and the failure that matters is one that silently stops
    withholding — so this plants the two cases the three state gates are made of and asserts
    each is refused, then plants a case none of them names and asserts it is not. Without the
    second half, a `gate_for` that returned a reason unconditionally would pass.
    """
    plot = next(r for r in reference if r["group"] == "plot"
                and r["specimen"] == "cal8")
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
    # And the group that *stopped* being gated: a `plot` cell on any specimen but `cal8`
    # is compared now, which is the half of this control #569 added. Without it,
    # re-introducing `GATED["plot"]` would pass every assertion above.
    plot_ok = next(r for r in reference if r["group"] == "plot"
                   and r["specimen"] == "g8")
    for row in (door_ok, range_ok, setup_ok, seed_ok, plot_ok):
        assert sv.gate_for(row) is None


# ===========================================================================
# 2. The row is a mechanism gap, and the mechanism is waited on twice
# ===========================================================================

def test_the_row_is_a_mechanism_gap_and_menus_adds_it(reference):
    import command_survey as cs

    # **The row runs**, asserted in both directions: a module that kept `MENU_GAPS` while
    # also registering `MENU_COMMAND` would have the registry answer one thing and the
    # survey another, which is the failure `executer.register_menu_rows` cannot see.
    assert not hasattr(histogram, "MENU_GAPS")
    assert histogram.MENU_ROWS == {LABEL: ""}
    assert histogram.MENU_COMMAND is histogram.Histogram
    assert LABEL not in executer.MECHANISM_GAPS
    assert executer.COMMANDS[LABEL][0] is histogram.Histogram
    # **The mechanism this row used to wait on is not a name any more.**
    # `Analyze > Distribution...` was the second and last label on
    # `ij.gui.HistogramWindow`, and [#598](https://github.com/aseeber/PyFiji/issues/598)
    # built the constructor it took — so the entry left `MECHANISM_NAMES` with it, and
    # this assertion flipped from `in` to `not in` rather than being deleted. A row that
    # has no mechanism and a mechanism that has no rows are two different facts and this
    # file is where both are checked.
    assert MECHANISM not in dict(cs.MECHANISM_NAMES)
    assert "Distribution..." not in executer.MECHANISM_GAPS
    assert executer.COMMANDS["Distribution..."][0] is distribution.Distribution
    # **One registry entry for a row ij1 adds two ways.** `Menus.java:220-224` is the one
    # platform fork in `addPlugInItems`: macOS gets keycode 0 plus a hand-written `shortcuts`
    # entry, everywhere else gets `KeyEvent.VK_H` on the item. The label and the class are
    # the same both ways, which is why one entry is right and not a shortcut.
    source = java(MENUS_JAVA, 220, 224)
    assert 'addPlugInItem(analyzeMenu, "Histogram", "ij.plugin.Histogram", 0, false)' in source
    assert 'shortcuts.put(Integer.valueOf(KeyEvent.VK_H),"Histogram")' in source
    assert ('addPlugInItem(analyzeMenu, "Histogram", "ij.plugin.Histogram", KeyEvent.VK_H, '
            'false)') in source


def test_a_driven_click_draws_the_plot_and_shows_it():
    """The row's own door, through `executer.COMMANDS`, on a single-slice image.

    `register_menu_rows` answers off `MENU_ROWS` now, so the class is constructed and
    `run` reaches `:80`. The window arrives through `ImageWindow.java:146`'s own
    exemption — see `histogram_window.open_window` — so this shows nothing.
    """
    from pyfiji.ij1 import window_manager

    imp = sv._image("g8one")
    IJ.set_macro_running(False)
    macro.set_options(None)
    window_manager.WindowManager.add_image(imp)
    window_manager.WindowManager.set_temp_current_image(imp)
    command, _arg = executer.COMMANDS[LABEL]
    plot = command().run("")
    assert plot.title == "Histogram of g8one"
    assert (plot.width, plot.height, plot.bit_depth()) == (300, 246, 24)
    assert window_manager.WindowManager.temp_current_image is plot


def test_the_sentences_name_one_mechanism_each_or_none():
    """`tests/test_command_registry.py` holds the patterns disjoint over every live refusal;
    this is the same question asked of this row's five sentences one at a time.

    **None of the four is a row**, because the row runs — a sentence inside a running row
    may not name a queue position. `modal` names the same mechanism `ij1/ij.py:547` names
    for the identical widget one method over, which is a *site* rather than a label:
    a hand click on a stack stops at that box whichever of the two `setupDialog`s reached
    it, and a `MENU_GAPS` entry for it would be one door counted twice.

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
    assert "plot" not in histogram.NOT_TRANSCRIBED
    # ~~`resolved["modal"] == ["a modal message box"]`~~ -- the entry and the name both left
    # on [#620](https://github.com/aseeber/PyFiji/issues/620), which built the box and
    # transcribed `:170-181` whole. Asserted as an absence so the pair cannot come back
    # half-way: a `modal` entry with no live mechanism would pass the loop below in silence.
    assert "modal" not in histogram.NOT_TRANSCRIBED
    assert resolved["record"] == []
    assert resolved["alt"] == []
    assert resolved["range16"] == []
    # The site sentences still name their classes, so a reader finds the door; what they do
    # not do is claim a queue position the label already has through `plot`.
    assert "ij.plugin.frame.Recorder" in histogram.NOT_TRANSCRIBED["record"]


def test_the_field_the_row_waits_on_has_exactly_two_touchers_in_the_tree():
    """**The reading that kept `nBins` beside the plugin until the class existed.**

    `HistogramWindow.java:44` declares `public static int nBins = 256`; every other `nBins`
    in that file's 727 lines is `stats.nBins`, a field of the statistics object the window is
    handed. The only two statements in the tree that touch the static are in `Histogram.java`.
    So the coupling is one plugin class to one static. #569 moved the field to
    `ij1/histogram_window.py`, its declaration site, and the coupling did not move:
    `histogram.window_n_bins()` and `showDialog:143` are still its only reader and its only
    writer here.
    """
    assert histogram_window.n_bins == 256
    assert histogram.window_n_bins() == histogram_window.n_bins
    assert not hasattr(histogram, "_window_n_bins")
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


def test_a_stack_with_no_options_asks_include_all_n_images():
    """`:170` is a `YesNoCancelDialog` and it is **above** `run:70`, so a stack meets it
    first on one click -- and since [#620](https://github.com/aseeber/PyFiji/issues/620) it
    is a question with three answers rather than a refusal.

    **The title and the question are this class's own and not `IJ.setupDialog`'s**, which
    is the cheapest evidence that `setupDialog` here is a copy rather than a call: ij1 asks
    *Include all N images?* under the title *Histogram* where the shared helper asks
    *Process all N images?* under *Process Stack?*.
    """
    from pyfiji.ij1 import ij as ij_module
    from pyfiji.ij1 import plugin_filter, yes_no_cancel_dialog

    imp = sv._image("g8")
    macro.set_options(None)
    seen = []

    def press(button):
        def listener(d):
            seen.append(d)
            d.action_performed(button)
        yes_no_cancel_dialog.show_listener = listener

    press("cancel")
    assert histogram.Histogram().setup_dialog(imp, 0) == plugin_filter.DONE      # :172-173
    assert seen[0].title == histogram.STACK_QUESTION_TITLE
    assert seen[0].title != ij_module.PROCESS_STACK_TITLE
    assert seen[0].msg == f"Include all {imp.stack_size()} images?"
    press("yes")
    assert histogram.Histogram().setup_dialog(imp, 0) == plugin_filter.DOES_STACKS
    press("no")
    assert histogram.Histogram().setup_dialog(imp, 0) == 0                       # :182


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


def test_the_run_reaches_the_plot_with_everything_above_it_computed():
    """`pending` is what the row had decided by the time it reached `run:70`.

    It was the boundary the refusal sat on and it is kept, because the eight values it
    carries are the whole of the arithmetic between the dialog and the picture — and the
    `custom` flag is what decides whether the *Y_max:* field is obeyed at all
    (`ij1/histogram_plot.py`'s docstring).
    """
    from pyfiji.ij1 import window_manager

    imp = sv._image("g8one")
    IJ.set_macro_running(False)
    macro.set_options(None)
    window_manager.WindowManager.add_image(imp)
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = histogram.Histogram()
    plugin.run("")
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
    from pyfiji.ij1 import plugin_filter, window_manager, yes_no_cancel_dialog

    imp = sv._image("g8")
    IJ.set_macro_running(False)
    macro.set_options(None)
    window_manager.WindowManager.set_temp_current_image(imp)
    plugin = histogram.Histogram()
    seen = []

    def cancel(d):
        seen.append(d)
        d.action_performed("cancel")

    yes_no_cancel_dialog.show_listener = cancel
    # Cancel is `PlugInFilter.DONE`, which `:48` turns into a bare `return` -- so the row
    # stops at exactly the statement the refusal used to mark, now reached by answering.
    assert plugin.run("") is None
    assert plugin_filter.DONE == 4096, "the value :48 tests for"
    assert len(seen) == 1 and seen[0].title == histogram.STACK_QUESTION_TITLE
    assert plugin.pending is None


# ===========================================================================
# 10. The Qt half — the button row, and what decides it
# ===========================================================================
# Widgets are constructed and never shown, so this displays nothing. The `app` fixture is
# `tests/conftest.py`'s and is what `tests/test_stack_window.py` uses for the same reason:
# `ui/histogram_window.HistogramWindow` is the second `ImageWindow` subclass in the port
# and the first one a *command* builds through a seam of its own.

@pytest.mark.parametrize("specimen,labels,gap", [
    ("g8one", ["List", "Copy", "Log", "Live"], 5),
    ("rgb", ["List", "Copy", "Log", "Live", "RGB"], 1),
])
def test_the_button_row_is_decided_by_the_source_image(app, specimen, labels, gap):
    """`setup:194-217` — `imp.isRGB()` on the image the histogram was taken **of**.

    Two things come off that one read: the `RGB` button exists (`:213`) and the
    `FlowLayout` hgap is 1 instead of 5 (`:196`). So a histogram of an RGB image has a
    five-button row packed tighter than a grey one's four, and the derivation is in
    `ij1/histogram_window.py` where a test can reach it without Qt.

    Asserted through the **widget** as well as through the derivation, because the two
    being the same list is the only thing that says `_add_buttons` reads the one it was
    given.
    """
    from pyfiji.ui.histogram_window import HistogramWindow as QtHistogramWindow

    imp = sv._image(specimen)
    plot = histogram_plot.HistogramPlot()
    plot.draw(imp, 256, 0.0, 0.0, 0)
    assert histogram_window.button_labels(histogram.is_rgb(imp), False) == labels
    assert histogram_window.button_gap(histogram.is_rgb(imp)) == gap
    window = QtHistogramWindow(None, histogram_window.HistogramWindow.of_plot(plot, imp))
    try:
        assert [b.text() for b in window.buttons] == labels
        assert window.window.gap == gap
        # The canvas is the plot, so the window is the picture plus `ImageLayout`'s gaps
        # and the one panel. 300x246 is the committed cell's `img.w`/`img.h`.
        assert (plot.width, plot.height) == (300, 246)
        assert window.width() > plot.width and window.height() > plot.height
        # `getResultsTable` through the Qt object, which is what `HistogramPlot.show:373`
        # asks — the forward is one line and it is the only reason that method is here.
        assert window.get_results_table().size() == 256
    finally:
        window.deleteLater()


def test_a_stack_histogram_loses_two_buttons_and_the_derivation_says_which(app):
    """`:208` and `:213` are both `!stackHistogram`, so a stack histogram has three.

    Driven through the derivation rather than through a widget, because reaching this
    state needs `Stack histogram` ticked and a driven click leaves every checkbox false
    (`GenericDialog.java:1340-1354`). The *reason* is worth asserting anyway: there is
    nothing to follow live when the picture is of every slice, and no channel to switch
    to when the statistics are already pooled.
    """
    assert histogram_window.button_labels(False, True) == ["List", "Copy", "Log"]
    assert histogram_window.button_labels(True, True) == ["List", "Copy", "Log"]
    # And the gap does **not** read the stack flag, which is the asymmetry: an RGB stack
    # histogram is three buttons at a 1-pixel gap.
    assert histogram_window.button_gap(True) == 1


def test_the_list_button_runs_and_the_other_four_raise_by_their_own_names(app):
    """`actionPerformed:566-582`, and the one that runs is the one `claim_audit` found.

    The first draft refused `List` by naming `ij.text.TextWindow`; that class is
    transcribed and `ResultsTable.show` is [#493](https://github.com/aseeber/PyFiji/issues/493)'s,
    so `claim_audit --check` reported the sentence as contradicted by the tree. `showList`
    is two statements and they both existed.

    The other four raise, each with its own sentence — asserted one at a time rather than
    as a set, because four labels answering one message is exactly what a panel-level
    refusal would look like and is what this is not.
    """
    from pyfiji.ij1 import text_window
    from pyfiji.ui.text_window import TextWindow

    imp = sv._image("rgb")
    plot = histogram_plot.HistogramPlot()
    plot.draw(imp, 256, 0.0, 0.0, 0)
    window = histogram_window.HistogramWindow.of_plot(plot, imp)

    shown = []
    built = []
    saved = text_window.show_listener

    def listener(title, headings, lines, width, height):
        shown.append((title, headings, lines))
        win = TextWindow(title, headings, lines, width, height)
        built.append(win)
        return win

    text_window.show_listener = listener
    try:
        window.action_performed("List")
    finally:
        text_window.show_listener = saved
        for win in built:
            win.close()
    assert len(shown) == 1
    title, headings, lines = shown[0]
    # `showList:528` is `rt.show(getTitle())`, and `ImageWindow.getTitle()` is the
    # **image's** title — so the table's window is named after the histogram and not
    # after the source image.
    assert title == "Histogram of rgb"
    # `ResultsTable.show:1117` opens the window with **empty** headings and no lines and
    # fills the panel at `:1120`, which is ij1's order and is why this reads the table
    # rather than the constructor's arguments.
    assert (headings, lines) == ("", [])
    assert window.get_results_table().get_column_headings() == "value	count"
    assert window.get_results_table().size() == 256

    seen = set()
    for label in ("Copy", "Log", "Live", "RGB"):
        with pytest.raises(shortfall.NotTranscribed) as exc:
            window.action_performed(label)
        seen.add(str(exc.value))
    assert len(seen) == 4, "four buttons, four sentences"
    assert "list" not in histogram_window.NOT_TRANSCRIBED
    # **Four, not five**: `show_histogram` left at
    # [#598](https://github.com/aseeber/PyFiji/issues/598) when the constructor it named
    # was built. Two sentences have now gone from this dict for two different reasons —
    # `list` because it had never been true and this one because what it named now runs —
    # and only the second kind leaves a row behind it.
    assert set(histogram_window.NOT_TRANSCRIBED) == {"copy", "log", "live", "rgb"}
