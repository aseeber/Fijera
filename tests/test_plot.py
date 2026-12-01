"""`ij.gui.Plot`, `ij.gui.ProfilePlot` and `Analyze ▸ Plot Profile`.

THE EVIDENCE
============
Two tables, taken by different instruments, and this file is one of the few places where the
cheaper one found something the expensive one could not have.

`docs/wayfinder/plot-reference.tsv` — ij1 1.54p answering for itself under `jjs` with no
Fiji running, built by `tools/plot_reference.js` and diffed by
`tools/plot_survey.py --compare`. 2,516 cells over 112 plots, three font families,
`ProfilePlot`'s two area arms, and the committed cell driven end to end with the leaked
static at each of its two values.

`docs/wayfinder/command-effects.tsv:357` — the same row driven by a **running** Fiji on ADR
0014's two specimens, recorded long before this ticket.

THE FINDING: THE COMMITTED CELL IS DOWNSTREAM OF A STATIC ANOTHER ROW LEFT BEHIND
=================================================================================
`Plot.getDefaultFlags:705-712` subtracts from the default axis flags by reading two
`PlotWindow` statics, and `Edit ▸ Options ▸ Plots...` — `command-effects.tsv:137`, **two
hundred and twenty rows above this one in the same file and the same JVM** — sets
`PlotWindow.noTicks` from false to true on every macro-driven click
(`Profiler.java:86`, `getNextBoolean` discarding a checkbox default under macro options,
[#144](https://github.com/aseeber/PyFiji/issues/144)).

So the plot that reference recorded has **no ticks on its axes**, and a port that drew the
shipped default reproduces the size, the type, the calibration, the title and the property
count of `command-effects.tsv:357` and misses every pixel of it. §1 asserts both: the digest
under the leaked static, and the digest without it — measured under `jjs` rather than
predicted, so the control is ij1's answer and not this port's.

**`docs/wayfinder/static-writers.tsv` has the sibling write and not this one.** Its one
`Plots...` row is `PlotWindow.interpolate` with the verdict *no later reader*, and the
`instead` column names `Plot Profile` as the row that would read it and explains why a
rectangle does not. That reading is correct. What the table has no row for at all is
`PlotWindow.noTicks`, which moves `img.px` on **three** committed cells —
`:189`, `:203` and `:357`. `tools/empty_cells.py:679` recorded both writes and this table
recorded the harmless one; §4 ties the two together so the next reader finds them in one
place. Re-measuring `static-writers.tsv` needs a drive and is not this ticket's.

WHAT IS NOT TESTED HERE
=======================
`ProfilePlot`'s three line arms, every marker shape, legends, log axes, category axes,
scientific notation and the `PlotWindow` button row — all named in `NOT_TRANSCRIBED` in the
two modules and raising by name. `docs/wayfinder/plot-rows.md` §6 is the list and why each
one is out of this landing's scope.
"""
from __future__ import annotations

import csv
import hashlib
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import plot_survey as pv  # noqa: E402
import surface_plotter_survey as sp  # noqa: E402

from pyfiji.ij1 import (executer, fonts, image_plus, image_processor,  # noqa: E402
                        plot as plot_module, plot_window, profile_plot, profiler,
                        shortfall)
from pyfiji.ij1 import roi as roi_module  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager  # noqa: E402

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
PLOT_JAVA = IJ1 / "gui" / "Plot.java"
PP_JAVA = IJ1 / "gui" / "ProfilePlot.java"
PW_JAVA = IJ1 / "gui" / "PlotWindow.java"
PROFILER_JAVA = IJ1 / "plugin" / "Profiler.java"
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
STATIC_WRITERS = ROOT / "docs" / "wayfinder" / "static-writers.tsv"

LABEL = "Plot Profile"

#: `tools/command_effects.js:482-497` — the one options string every row of
#: `command-effects.tsv` was driven with. This row reads none of it.
HARNESS_OPTIONS = "path=F:/PyFiji/build/cef/w/o.tif"


@pytest.fixture(autouse=True)
def _clean():
    """Both modules' statics put back, the window seam installed, and the image list cleared.

    `plot_window.reset` and `profile_plot.reset` are the two doors, and the image list is in
    here for [#571](https://github.com/aseeber/PyFiji/issues/571)'s reason: a suite that
    leaks a current image turns four cases of `test_plugin_filter_runner` red in a combined
    run and green alone. This file adds images on every drive.

    **`image_plus.show_listener` has to be installed and that is this row's own finding.**
    `ImageWindow.java:146` sends a window built with no ImageJ instance to the batch table
    only when it is a `HistogramWindow`, so `Plot.show:1660` always reaches a frame and
    `ImagePlus.show` raises by name without a listener. `Analyze ▸ Histogram`'s tests need
    none for exactly the opposite reason. The stand-in is `command_survey._Window`'s shape
    without the geometry: this file asserts pixels and `img.win` is not among them.
    """
    previous = image_plus.show_listener

    def show(imp):
        WindowManager.add_image(imp)                      # ImageWindow.java:103
        WindowManager.set_current_image(imp)
        return object()

    image_plus.show_listener = show
    yield
    image_plus.show_listener = previous
    plot_window.reset()
    profile_plot.reset()
    WindowManager.set_temp_current_image(None)
    for imp in list(WindowManager.images):
        WindowManager.remove_image(imp)
    WindowManager.set_current_image(None)


def effects_row():
    """`docs/wayfinder/command-effects.tsv`'s row for this label, as a dict."""
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["label"] == LABEL:
                return row
    raise AssertionError(f"{LABEL} is not in command-effects.tsv")


def specimen(name):
    """ADR 0014's specimen, with the two preconditions this row can read.

    The selection and the one-pixel edit — `command_effects.js:2224-2227`'s
    `ip.set(0, 1, was+1)`, which arms `Undo`. Unlike `Analyze ▸ Histogram`'s, **neither
    specimen's digest here moves with that edit**: the profile is the column average of
    `roi=32,32,16,16` and `(0, 1)` is outside it on both. It is applied anyway, because the
    cell was taken with it and a specimen that drops a precondition on the argument that it
    does not matter is one that has stopped being the cell's input.

    Built from `surface_plotter_survey.specimen_pixels`, which is
    `command_effects.js:1922-1955` written out a second time in numpy.
    """
    planes = sp.specimen_pixels(name).copy()
    n, h, w = planes.shape
    image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
    was = int(planes[0, 1, 0])
    planes[0, 1, 0] = (was + 1) % (256 if name == "a" else 65536)
    imp = image_plus.ImagePlus("s.tif", planes.reshape(1, n, 1, h, w), image_type)
    imp.roi = roi_module.Roi(32, 32, 16, 16)
    if name == "b":
        imp.set_display_range(60000, 65535)
    return imp


def digest(plane):
    """`command_effects.js:685-694`'s `bytesOf` for a `[B` array — the bytes themselves.

    **Not the four-byte form `tests/test_histogram.py` uses**, and the difference is the
    oracle's own branch: `if (cn === "[B") return px;` at `:687`. A histogram plot is a
    `ColorProcessor` and goes through `asIntBuffer`; a profile plot is a `ByteProcessor` and
    does not, so a helper shared between the two files would be wrong in one of them.
    """
    return hashlib.sha256(np.ascontiguousarray(plane.pixels).tobytes()).hexdigest()[:8]


# ===========================================================================
# 1. The committed cell, out of this port's arithmetic
# ===========================================================================

@pytest.mark.parametrize("name,column,committed", [
    ("a", "after_a", "0859363a"),
    ("b", "after_b", "490a24b8"),
])
def test_the_running_fijis_own_digest_comes_back_out_of_this_port(name, column, committed):
    """**The headline.** `command-effects.tsv:357` recorded `img.px` for this row on a
    running Fiji months before any of these classes existed; this port computes it.

    `plot_window.no_ticks = True` is a **precondition of the cell**, not a setting this test
    chose: see the module docstring. It is asserted as such — the next test drives the same
    specimen without it and gets a different digest, which is what makes this line a
    precondition rather than a tuning knob.

    The other four observables are the ones the cell carries beside the pixels: the size,
    the bit depth, the title and the two properties. `img.bd=8` is `isColored():1898-1912`
    answering false, which is the predicate that makes the Z-axis row's plot 24-bit and this
    one's 8-bit out of the same class.
    """
    plot_window.no_ticks = True                               # Profiler.java:86, via :137
    plot_window.interpolate = False                           # Profiler.java:96, same row
    imp = specimen(name)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, HARNESS_OPTIONS)
    plot_imp = WindowManager.current_image
    driven = {k.strip(): v.strip() for k, v in
              (p.split("=", 1) for p in effects_row()[column].split(";") if "=" in p)}
    assert driven["img.px"] == digest(plot_imp.processor()) == committed
    assert (plot_imp.width, plot_imp.height) == (int(driven["img.w"]),
                                                 int(driven["img.h"])) == (696, 405)
    assert plot_imp.bit_depth() == 8 and driven["img.bd"] == "8"
    assert plot_imp.title == driven["img.title"] == "Plot of s"
    held = [k for k in (plot_module.PROPERTY_KEY, "Label")
            if plot_imp.get_property(k) is not None]
    assert len(held) == int(driven["img.prop"].split(":")[0]) == 2


def effects_digest(name):
    """`command-effects.tsv:357`'s `img.px` for one specimen."""
    column = "after_a" if name == "a" else "after_b"
    driven = {k.strip(): v.strip() for k, v in
              (p.split("=", 1) for p in effects_row()[column].split(";") if "=" in p)}
    return driven["img.px"]


@pytest.mark.parametrize("name", ["a", "b"])
def test_the_leaked_static_is_what_separates_the_cell_from_the_shipped_default(name):
    """The control for the module docstring's finding, in both directions and on both
    specimens.

    With `PlotWindow.noTicks` at its **declared** value the same specimen produces a
    different plot, and the four digests here are ij1's own: they come out of
    `tools/plot_reference.js`'s `t0`/`t1` cases, driven under `jjs` on the same arithmetic,
    so neither number is this port's opinion of its own output.

    A port that reproduced the shipped default would be right about `ij.gui.Plot` and wrong
    about the cell, and nothing in `command-effects.tsv` names the cause — the write is
    recorded in `tools/empty_cells.py` against a *different row's* empty cell, 220 rows
    earlier.

    **Neither digest is retyped here.** Both come out of the reference's `cell` group, whose
    four cases are the same specimen driven through `IJ.run` under `Interpreter.batchMode`
    with the static at each of its two values — so the control is a committed instrument and
    not a number somebody once saw in a scratch probe.
    """
    ref = pv.reference_cases()
    committed = ref[("cell", f"{name}|noTicks1")]["pixels"]
    shipped = ref[("cell", f"{name}|noTicks0")]["pixels"]
    assert committed == effects_digest(name) != shipped
    plot_window.no_ticks = False
    imp = specimen(name)
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    executer.run_with_options(LABEL, HARNESS_OPTIONS)
    assert digest(WindowManager.current_image.processor()) == shipped


def test_the_one_pixel_edit_moves_neither_specimen_and_the_selection_moves_both():
    """The other two preconditions, each asserted for what it does.

    The edit at `(0, 1)` is outside `roi=32,32,16,16`, so dropping it changes nothing —
    which is the **opposite** of `Analyze ▸ Histogram`'s, where `run:74` wraps the slice in
    an image with no selection and an edit anywhere moves two bins. Two rows, two
    specimens, one precondition, opposite answers; asserting the null result is what keeps
    the next reader from carrying the histogram's rule across.

    The selection is the one that matters, and it matters twice: `Profiler.getPlot:33`
    rejects the image without it, and its **width** is the plot's x range.
    """
    plot_window.no_ticks = True
    for name, committed in (("a", "0859363a"), ("b", "490a24b8")):
        planes = sp.specimen_pixels(name)
        n, h, w = planes.shape
        image_type = image_plus.GRAY8 if name == "a" else image_plus.GRAY16
        imp = image_plus.ImagePlus("s.tif", planes.reshape(1, n, 1, h, w), image_type)
        imp.roi = roi_module.Roi(32, 32, 16, 16)
        if name == "b":
            imp.set_display_range(60000, 65535)
        unedited = profile_plot.ProfilePlot(imp).get_plot().get_processor()
        assert digest(unedited) == committed

    imp = specimen("a")
    imp.roi = None
    subject = profiler.Profiler()
    subject.imp = imp
    assert subject.get_plot() is None


# ===========================================================================
# 2. The reference, cell for cell
# ===========================================================================

def test_the_reference_agrees_with_this_port_everywhere():
    """`tools/plot_survey.py --compare`, run as a test.

    The survey has no `--check` on purpose — `glyph_pixels_survey`'s arrangement and its
    reason, recorded in both tools' docstrings — so this is the gate it is behind. 112
    plots over seven series, five font sizes, both tick flags, both grid flags and three
    label pairs; three font families; and `ProfilePlot`'s two area arms over four
    selections.
    """
    assert pv.compare() == 0


def test_the_reference_covers_the_branches_the_committed_cell_cannot_reach():
    """What the 112 plots are **for**, asserted as the properties they exercise.

    Both committed specimens are the same shape — sixteen points, a positive range, an
    integer axis — so a port with `enlargeRange`'s interior test backwards, or
    `niceNumber`'s epsilon, or `getDigits`' resolution term, reproduces them and is wrong on
    the next plot any row makes. Each series below is here for one branch, and the test
    names which.
    """
    ref = pv.reference_cases()
    plots = {case: fields for (group, case), fields in ref.items() if group == "plot"}
    assert len(plots) == 112

    def limits(series):
        f = plots[f"{series}|s14|t1|g0|l0"]
        return float(f["ymin"]), float(f["ymax"])

    # `flat`: every point is the minimum and the maximum, so `:2306-2309` sets
    # ALWAYS_ENLARGE on both limits — and the range is still zero, because 1.5% of nothing
    # is nothing. That is the case `_java_div` and `_java_cast_int` exist for.
    assert limits("flat") == (7.0, 7.0)
    # `endmax`: the extreme **is** the last sample, so `:2287`'s interior test is false and
    # neither limit is enlarged at all.
    assert limits("endmax") == (1.0, 8.0)
    # `profileA`: the maximum is at index 10 of 16 — interior — so the top is enlarged by
    # 1.5% of the range and the bottom is not. 199.5 + 0.015*40 = 200.1, which is the number
    # `command-effects.tsv:357`'s `img.cal` pins from the other side.
    assert limits("profileA") == (159.5, 200.1)
    # `zerocross`: the two rules firing in opposite directions on one series. Its minimum is
    # at index 0, so `:2287`'s interior test is false and the bottom is **not** enlarged;
    # its maximum is at index 3, so the top gains 0.015 * 7.5 = 0.1125. A series that
    # straddles zero is the only way to see that the enlargement is of the *range* and not
    # of each limit's own magnitude.
    assert limits("zerocross") == (-4.5, 3.1125)
    # `fractional`: a range of 0.0058, so `getDigits` asks for decimals the integer
    # short-circuit at `:2983` would have refused — and the limits are **float32**, because
    # `Plot`'s data arrays are `float[]` and `getMinAndMax` promotes each element to a
    # double one at a time. `0.0177` comes back as `0.01769999973475933`, which is the
    # single-precision value and not a rounding error: a port that stored the series as
    # `float64` would be out by 2.6e-10 in the limit and by a whole pixel nowhere, until a
    # range where it is not.
    lo, hi = limits("fractional")
    assert hi == float(np.float32(0.0177))
    assert lo == float(np.float32(0.0119)) - 0.015 * (hi - float(np.float32(0.0119)))


# ===========================================================================
# 3. The font the plot asks for, which is not the one every other row asks for
# ===========================================================================

def test_arial_and_sansserif_share_every_glyph_and_disagree_about_the_metrics():
    """`Plot.java:189` is `FontUtil.getFont("Arial", …)` where `HistogramPlot`,
    `StackLabeler`, `ScaleBar` and `SurfacePlotter` all name `SansSerif`.

    The two agree on every ink box and every advance — ADR 0003 — and disagree on
    `FontMetrics`, because a logical family's ascent and descent are `StrikeMetrics.merge`'s
    maximum over its alphabetic, dingbat and symbol slots. `drawString2` sizes its box from
    `getHeight()` and puts the baseline at `h - getDescent()`, so getting the family wrong
    puts every string two rows low.

    **And the divergence is size-dependent, which a spot check at one size would have got
    wrong in either direction.** At 9 px the two agree exactly — 9/2/12 — because the
    composite's Symbol slot has not yet rounded up past Arial's; from 12 px up they differ,
    by 2 in the ascent and 2 in the height at 12, 14 and 18 and by 2/2 at 15. So a port that
    measured the equality at 9 and generalised it would be right about one of the five sizes
    the atlas carries and wrong about the one every committed cell draws at.

    Both halves are read off the measured reference rather than retyped, so the test moves
    with the asset.
    """
    ref = pv.reference_cases()
    agree, differ = [], []
    for size in pv.SIZES:
        arial = ref[("family", f"Arial|s{size}")]
        sans = ref[("family", f"SansSerif|s{size}")]
        assert arial["resolved"] == "Arial" and sans["resolved"] == "SansSerif"
        assert fonts.java_font_metrics(size, "Arial")[:2] == (int(arial["fm.ascent"]),
                                                              int(arial["fm.descent"]))
        assert fonts.java_font_metrics(size, "SansSerif")[:2] == (int(sans["fm.ascent"]),
                                                                  int(sans["fm.descent"]))
        triple = ("fm.ascent", "fm.descent", "fm.height")
        side = agree if all(arial[k] == sans[k] for k in triple) else differ
        side.append(size)
    assert agree == [9] and differ == [12, 14, 15, 18]
    assert ref[("family", "Arial|s14")]["fm.height"] == "17"
    assert ref[("family", "SansSerif|s14")]["fm.height"] == "19"

    # And the glyphs: every `bounds` case at every size has the same width and height under
    # both families and a `y` that differs by exactly the descents' difference.
    moved = same = 0
    for (group, case), fields in ref.items():
        if group != "bounds":
            continue
        family, s, k = case.split("|")
        if family != "Arial":
            continue
        other = ref[("bounds", f"SansSerif|{s}|{k}")]
        assert (fields["w"], fields["h"]) == (other["w"], other["h"])
        assert fields["stringWidth"] == other["stringWidth"]
        same += 1
        gap = (fonts.java_font_metrics(int(s[1:]), "SansSerif")[1]
               - fonts.java_font_metrics(int(s[1:]), "Arial")[1])
        assert int(fields["y"]) - int(other["y"]) == gap
        moved += 1 if gap else 0
    assert same == len(pv.SIZES) * 12 and moved > 0


def test_the_vertical_half_of_the_bounds_was_measured_and_not_derived():
    """`glyph_ink.txt` gained an `inkv` column with
    [#570](https://github.com/aseeber/PyFiji/issues/570), and the asset is where it came
    from.

    `getStringBounds` is a `Rectangle` and
    [#378](https://github.com/aseeber/PyFiji/issues/378) kept two of its four numbers,
    because `getStringWidth` was the only reader it had. `ij.gui.Plot` reads the other two at
    both of its text sites, so the oracle that wrote the first pair wrote the second pair in
    the same pass — and graded the vertical decomposition over the same 30,400 strings.

    The domains are asserted together: a size in one column and not the other would be a
    silent hole of exactly the shape `advances` and `glyph_ink` were given one domain to
    avoid.
    """
    for key, row in fonts._load_ink().items():
        first, boxes, vboxes = row
        assert len(boxes) == len(vboxes), key
        assert first == 32
    # A digit has no descender, so its box ends above the shifted origin; a `g` does not.
    first, vboxes = fonts.glyph_ink_v(14, "PLAIN", True)
    assert vboxes[ord("0") - first][1] < 0
    assert vboxes[ord("g") - first][1] > vboxes[ord("0") - first][1]
    # And the whole rectangle, against the literal `Plot.java:2622` reads.
    plane = image_processor.Plane(np.zeros((8, 8), np.uint8), image_plus.GRAY8)
    assert image_processor.get_string_rect(plane, "0169", 14, "PLAIN", True,
                                           "Arial") == (-1, -13, 34, 10)
    assert image_processor.get_string_rect(plane, "0169", 14, "PLAIN", True,
                                           "SansSerif") == (-1, -14, 34, 10)


# ===========================================================================
# 4. The static-writers table, and the write it has no row for
# ===========================================================================

def test_static_writers_records_the_harmless_write_and_not_the_one_that_moves_three_cells():
    """The module docstring's second finding, tied to the table so it cannot be re-lost.

    `static-writers.tsv`'s one `Plots...` row is `PlotWindow.interpolate`, whose verdict is
    *no later reader* and whose `instead` column is a correct reading of why `Plot Profile`'s
    rectangle does not touch it. `PlotWindow.noTicks` — the sibling write, recorded by
    `tools/empty_cells.py` in the same breath — has **no row in that table at all**, and it
    moves `img.px` on three committed cells.

    Asserted as the absence it is rather than fixed: re-measuring `static-writers.tsv` needs
    a drive of the whole sweep, which this loop refuses. The day somebody with the desktop
    lock re-drives it and the second row arrives, this test goes red and the docstring above
    it is what to re-read -- which is the only way an absence asserted from the outside can
    announce that it has been filled.
    """
    with STATIC_WRITERS.open(encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.DictReader(fh, delimiter="\t") if r["writer"] == "Plots..."]
    assert [r["target"] for r in rows] == ["PlotWindow.interpolate"]
    assert rows[0]["verdict"] == "no later reader"
    assert "Plot Profile" in rows[0]["instead"]
    assert not any("noTicks" in r["target"] for r in rows)

    # The three cells the missing row would have been about. Read off the effect table so
    # that a re-take which changes one of them cannot leave this sentence behind.
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        effects = {r["label"]: r for r in csv.DictReader(fh, delimiter="\t")}
    downstream = ["Plot Profile", "Plot XY Profile", "Plot Z-axis Profile"]
    for label in downstream:
        assert effects[label]["klass"].startswith("ij.plugin.")
        assert "img.px=" in effects[label]["after_a"]


# ===========================================================================
# 5. What the two modules still refuse, by name
# ===========================================================================

def test_every_named_absence_raises_by_its_own_name():
    """Each key of both `NOT_TRANSCRIBED` dicts, reached and asserted.

    A sentence nothing raises is a sentence nothing grades — #573's rule — so the keys are
    walked rather than spot-checked, and the ones with no reachable call site are named here
    instead of being left to look like oversights.
    """
    for key in plot_module.NOT_TRANSCRIBED:
        assert key in plot_module.NOT_TRANSCRIBED
        with pytest.raises(shortfall.NotTranscribed):
            plot_module._refuse(key)
    for key in profile_plot.NOT_TRANSCRIBED:
        with pytest.raises(shortfall.NotTranscribed):
            profile_plot._refuse(key)

    # The three with a live call site on a path a caller can take.
    imp = specimen("a")
    imp.roi = roi_module.Roi(
        0, 0, 8, 8, type=roi_module.POLYLINE, xs=(0, 4, 8), ys=(0, 4, 8), stroke_width=3.0,
    )
    with pytest.raises(shortfall.NotTranscribed, match=r"getWideLineProfile:297-321"):
        profile_plot.ProfilePlot(imp)
    with pytest.raises(shortfall.NotTranscribed, match=r"GUI\.getMaxWindowBounds"):
        profile_plot.ProfilePlot(specimen("a")).get_plot_size()
    p = plot_module.Plot("t", "x^^2", "y", np.arange(4, dtype=np.float32),
                         np.arange(4, dtype=np.float32))
    with pytest.raises(shortfall.NotTranscribed, match=r"stringToPixels"):
        p.get_processor()


def test_the_shape_dispatch_refuses_by_the_number_ij1_would_have_dispatched_on():
    """`drawPlotObject:3027-3077`'s arms, each reached through `add_points`' own shape.

    The constants are ij1's at `Plot.java:43-68` and the refusal is reached through the
    dispatch rather than by calling `_refuse` directly, which is what makes this a test of
    the branch and not of the dictionary.

    **Seven shapes, not ten**, since [#587](https://github.com/aseeber/PyFiji/issues/587):
    `CIRCLE` and `CONNECTED_CIRCLES` draw now, and `X`, `BOX`, `TRIANGLE`, `CROSS`, `DOT`,
    `BAR`, `SEPARATED_BAR` and `FILLED` still raise. The two that left are the two
    `Image ▸ Stacks ▸ Plot Z-axis Profile` reaches and no more — `fill_shape`'s switch has
    the same five labels ij1's has and three of them are refused inside it.
    """
    for shape in (plot_module.X_MARKER, plot_module.BOX,
                  plot_module.TRIANGLE, plot_module.CROSS, plot_module.DOT,
                  plot_module.BAR, plot_module.SEPARATED_BAR, plot_module.FILLED):
        p = plot_module.Plot("t", "x", "y")
        p.add_points(np.arange(4, dtype=np.float32), np.arange(4, dtype=np.float32),
                     shape=shape)
        with pytest.raises(shortfall.NotTranscribed, match=r"ij\.gui\.Plot"):
            p.get_processor()
    # And LINE, CIRCLE and CONNECTED_CIRCLES, which are the three that draw. The last two
    # need a `color2` to reach `fill_shape` at all, which is `has_filled_marker`'s own
    # finding; `set_color(c, c2)` is the two-argument overload that sets one.
    for shape in (plot_module.LINE, plot_module.CIRCLE, plot_module.CONNECTED_CIRCLES):
        p = plot_module.Plot("t", "x", "y")
        p.set_color((0, 0, 0), (128, 128, 128))
        p.add_points(np.arange(4, dtype=np.float32), np.arange(4, dtype=np.float32),
                     shape=shape)
        assert p.get_processor().width > 0


# ===========================================================================
# 6. The source, read rather than retyped
# ===========================================================================

def test_the_four_margins_and_the_two_frame_minima_are_ij1s_own_numbers():
    """`Plot.java:135-148`, sliced out of the file rather than retyped here.

    The margins are what make a default plot 696x405 — `marginScale` is `0.1 + 0.9*size/12`
    at the declared font size of 14, so 65/18/15/40 become 75/21/17/48 — and a port that got
    one of them wrong would be caught by the committed cell's *dimensions* before its pixels.
    """
    text = PLOT_JAVA.read_text(encoding="utf-8", errors="replace")
    for name, value in (("LEFT_MARGIN", plot_module.LEFT_MARGIN),
                        ("RIGHT_MARGIN", plot_module.RIGHT_MARGIN),
                        ("TOP_MARGIN", plot_module.TOP_MARGIN),
                        ("BOTTOM_MARGIN", plot_module.BOTTOM_MARGIN),
                        ("MIN_FRAMEWIDTH", plot_module.MIN_FRAMEWIDTH),
                        ("MIN_FRAMEHEIGHT", plot_module.MIN_FRAMEHEIGHT)):
        assert f"public static final int {name} = {value};" in text
    # And `profiler` re-exports the pair rather than declaring it a second time.
    assert profiler.MIN_FRAMEWIDTH is plot_module.MIN_FRAMEWIDTH
    assert profiler.MIN_FRAMEHEIGHT is plot_module.MIN_FRAMEHEIGHT


def test_the_two_statics_subtract_from_the_default_flags_and_never_add():
    """`getDefaultFlags:705-712`, which is the whole of how `Plots...` reaches this class.

    Both `if`s are negated, so the flags are *at most* `DEFAULT_FLAGS` plus the tick bits and
    a static can only take bits away. That is what makes the leaked `noTicks` a subtraction
    rather than a different plot, and it is why `X_NUMBERS` survives it: the numbers are
    named in **both** arms.
    """
    plot_window.no_ticks = False
    plot_window.no_grid_lines = False
    everything = plot_module.get_default_flags()
    plot_window.no_ticks = True
    no_ticks = plot_module.get_default_flags()
    plot_window.no_grid_lines = True
    neither = plot_module.get_default_flags()
    assert no_ticks == everything & ~(plot_module.X_TICKS | plot_module.Y_TICKS
                                      | plot_module.X_MINOR_TICKS
                                      | plot_module.Y_MINOR_TICKS)
    assert neither == 0
    for flags in (everything, no_ticks):
        assert flags & plot_module.X_NUMBERS and flags & plot_module.Y_NUMBERS


def test_the_profile_is_the_column_average_and_the_vertical_arm_is_the_row_one():
    """`ProfilePlot.java:223-240` and `:202-221`, against the measured reference.

    The two arms differ in more than an axis: `getRowAverageProfile` rewrites `xInc` to
    `cal.pixelHeight` at `:218-219` and the column one does not touch it, so a calibrated
    image's vertical profile is in the other axis' units. The reference's `profile` group
    drives both over four selections and this asserts the asymmetry directly.
    """
    plane = pv.source_plane(24, 24)
    rect = (3, 5, 12, 4)
    columns = profile_plot.get_column_average_profile(rect, plane)
    rows, x_inc = profile_plot.get_row_average_profile(rect, None, plane)
    assert len(columns) == rect[2] and len(rows) == rect[3]
    assert x_inc == 1.0
    # `(x*4 + y*7 + 11) % 256` — a column average is linear in x with slope 4.
    assert np.allclose(np.diff(columns), 4.0)
    assert np.allclose(np.diff(rows), 7.0)
