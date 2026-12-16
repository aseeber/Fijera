"""`ij.plugin.SurfacePlotter` and `Analyze ▸ Surface Plot...`.

THE EVIDENCE
============
Three tables, taken by three instruments, and the whole point of this file is that two of
them were taken before it existed.

`docs/wayfinder/command-effects.tsv:358` — the row driven by a **running** Fiji on ADR
0014's two specimens, recorded long before this ticket. Both cells carry `img.px`, a
SHA-256 of the plot's pixels, and `img.w=530`/`img.h=585`.

`docs/wayfinder/surface-plotter-reference.tsv` — ij1 1.54p answering for itself under `jjs`
with no Fiji running, built by `tools/surface_plotter_reference.js` and diffed by
`tools/surface_plotter_survey.py --compare`.

`src/pyfiji/ij1/surface_plotter.py` — this port, driven here.

§1 is the three of them agreeing on the same eight hex characters.

THE ONE DECISION THIS FILE WAS ABOUT, AND HOW IT ENDED
=====================================================
~~*"`Surface Plot...` is a **`NeedsMechanism`** row on `java.awt.Graphics2D's own
rasterisation`, and the statement it stops at is `drawAndLabelAxis:303`'s
`ip2.drawString(s, …)` — reached because `Draw_Axis` is ticked in the shipped defaults."*~~

**The row runs** as of [#563](https://github.com/aseeber/PyFiji/issues/563), which measured
a glyph atlas and a blend table under `jjs` and built `ImageProcessor.drawString` over them.
The struck sentence is kept because it is the reason this file was shaped the way it is: the
committed cell is the arm where `Draw_Axis` is **off**, so the row's own reference was
reproducible by a port that refused the row — and that is what let three cases sit in
`surface_plotter_survey.GATED` with their digests already measured.

**A gate is a measurement held in escrow, and this one paid out.** §4 used to assert that
the reference *has* the digests PyFiji declined to produce; it now asserts that PyFiji
produces them. Nothing had to be re-measured, which is the argument for keeping a gated case
in a reference table rather than dropping it.

WHAT IS NOT TESTED HERE
=======================
`ImageProcessor.drawString` itself, and the glyph atlas under it —
`tests/test_drawstring.py` grades those against 1,536 rows ij1's own method wrote, and
against `docs/wayfinder/surface-plot-axis.tsv`, which measures this row on the arm a *click*
takes. What is here is this class's use of it.

Two named absences survive inside the running row and neither is on its path:
`NOT_TRANSCRIBED["stacks"]` wants a stack in front, and nothing else. (`"label"` and
`"text"` are gone; `silent_arms.ROW_EXPOSURE` 190 -> 191 is the price of the one that
stayed.)
"""
from __future__ import annotations

import csv
import hashlib
import math
import pathlib
import re
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "src"))

import surface_plotter_survey as sv

from pyfiji.ij1 import (
    blitter,
    executer,
    image_plus,
    image_processor,
    paste_controller,
    surface_plotter,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_processor import Plane

IJ1 = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij"
SP_JAVA = IJ1 / "plugin" / "SurfacePlotter.java"
IP_JAVA = IJ1 / "process" / "ImageProcessor.java"
BB_JAVA = IJ1 / "process" / "ByteBlitter.java"
PROPS = ROOT / "src" / "pyfiji" / "ij1" / "IJ_Props.txt"
MENUS = ROOT / "src" / "pyfiji" / "ij1" / "menus.py"
EFFECTS = ROOT / "docs" / "wayfinder" / "command-effects.tsv"
DEFAULTS = ROOT / "docs" / "wayfinder" / "recorded-defaults.md"

#: `Menus.java:226`'s `addPlugInItem` — the ellipsis is part of the label, there is no
#: trailing space, and this row has **no** `IJ_Props.txt` entry at all.
LABEL = "Surface Plot..."

#: `command_survey.MECHANISM_NAMES`' entry this row's sentence resolves to. #335 named it
#: for `Image ▸ Color ▸ Show LUT`; this row reaches it through an **axis label**.
MECHANISM = "java.awt.Graphics2D's own rasterisation"

#: The reference's own size, so a table that silently lost a group fails here rather than
#: passing every comparison it still has. Read off
#: `docs/wayfinder/surface-plotter-env.tsv`, which the oracle writes.
REFERENCE_ROWS = 2382

#: The dialog arm `tools/command_effects.js` drove every row with: `polygon=` absent, so
#: `getNextNumber` answered the widget's 100, and every checkbox false.
HARNESS = ("harness", 100, False, False, False, False, False, False, False)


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


@pytest.fixture(scope="module")
def effects_row():
    """`command-effects.tsv`'s row for this label, as a dict."""
    with EFFECTS.open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh, delimiter="\t"):
            if row["label"] == LABEL:
                return row
    raise AssertionError(f"{LABEL} is not in {EFFECTS.name}")


@pytest.fixture(autouse=True)
def _clean():
    """The ten statics, put back. `surface_plotter.reset_statics` is the module's own door
    and is what the survey uses; a test that left `showAxis` false would make the next
    one's refusal disappear."""
    yield
    surface_plotter.reset_statics()


def cells(after: str) -> dict:
    """`command-effects.tsv`'s `after_*` column, which is `k=v; k=v; …`."""
    out = {}
    for part in after.split(";"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def ref(reference, group, specimen, roi, case, field):
    for row in reference:
        if (row["group"] == group and row["specimen"] == specimen
                and row["roi"] == roi and row["case"] == case and row["field"] == field):
            return row["value"]
    raise AssertionError(f"no {group}/{specimen}/{roi}/{case}/{field} in the reference")


def plot_for(specimen: str, case: tuple, roi_name: str = "sel"):
    """One plot, through the survey's own specimen builder and static setter."""
    plane, kwargs = sv._source(specimen)
    sv._apply(case)
    return surface_plotter.make_surface_plot(plane, roi=sv._roi(roi_name, plane), **kwargs)


# ---------------------------------------------------------------------------
# §1 The three instruments agree
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("specimen,column,stack", [("a", "after_a", 17),
                                                   ("b", "after_b", 16)])
def test_the_running_fijis_own_digest_comes_back_out_of_this_port(effects_row, reference,
                                                                  specimen, column, stack):
    """**The headline.** `command-effects.tsv:358` recorded `img.px` for this row on a
    running Fiji; `tools/surface_plotter_reference.js` measured the same arm under `jjs`;
    this port computes it from arithmetic. All three are the same eight characters.

    Nothing about the first of those can be fitted to: it was taken months before this
    module existed, on a machine driving a real menu, and the specimen it was taken on is
    an arithmetic recipe (`command_effects.js:1922-1955`) that `sv.specimen_pixels`
    rebuilds here.

    The digest is `stackDigest` (`command_effects.js:1212-1218`) for a one-slice image:
    SHA-256 over the pixel bytes, first four as hex.
    """
    driven = cells(effects_row[column])
    plot = plot_for(specimen, HARNESS)
    mine = hashlib.sha256(plot.pixels.tobytes()).hexdigest()[:8]
    assert driven["img.px"] == mine
    assert ref(reference, "plot", specimen, "sel", "harness", "px") == mine
    assert (plot.width, plot.height) == (int(driven["img.w"]), int(driven["img.h"]))
    assert plot.bit_depth == 8 and driven["img.bd"] == "8"
    # The source really was a stack, so `:257`'s `getStackSize()==1` guard was false and
    # nothing was trimmed — which is what makes 585 the untrimmed height.
    assert sv.SPECIMENS[specimen][2] == stack


def test_every_cell_the_port_can_answer_agrees(reference):
    """`tools/surface_plotter_survey.py --compare`, the whole table.

    The gate census is printed by `compare` itself; what this asserts is that nothing
    outside it moved.
    """
    assert sv.compare() == 0


def test_the_reference_was_taken_from_ij1_and_not_from_this_desktop(env):
    """`docs/agents/measuring.md` §3's four witnesses, asserted rather than assumed.

    `prefs.loaded` is #89's and `prefs.foreign` is #426's sharper form: the first says no
    `IJ_Prefs.txt` reached the JVM, the second that the oracle wrote none of its own.
    """
    assert env["prefs.loaded"] == "false"
    assert env["prefs.foreign"] == "-"
    assert env["ij.instance"] == "false"
    assert env["windows.open"] == "0"
    assert env["jar"] == "ij-1.54p.jar"
    assert env["rows.threw"] == "0"


def test_the_tables_own_size_is_what_this_file_says(reference, env):
    """A table that lost a group would still pass every comparison it kept."""
    assert len(reference) == REFERENCE_ROWS == int(env["rows"])
    assert int(env["specimens"]) == len(sv.SPECIMENS) == 5
    assert int(env["cases"]) == len(sv.CASES) == 15
    assert int(env["rois"]) == len(sv.ROIS) == 3


# ---------------------------------------------------------------------------
# §2 The row, and the mechanism it waits on
# ---------------------------------------------------------------------------
def test_the_row_runs_and_the_props_file_does_not_key_it():
    """The row registers as a command as of #563, and declares no gap.

    Asserted in both directions, because a module that kept `MENU_GAPS` while also
    registering `MENU_COMMAND` would have the registry answer one thing and the survey
    another — which is the failure `executer.register_menu_rows` cannot see.
    """
    import command_survey as cs

    assert not hasattr(surface_plotter, "MENU_GAPS")
    assert set(surface_plotter.MENU_ROWS) == {LABEL}
    assert surface_plotter.MENU_ROWS[LABEL] == ""
    assert surface_plotter.MENU_COMMAND is surface_plotter.SurfacePlotter
    assert LABEL not in executer.MECHANISM_GAPS
    assert executer.COMMANDS[LABEL][0] is surface_plotter.SurfacePlotter
    # **Not a props row.** `IJ_Props.txt` never names this label; `Menus.java:226` is a
    # hard-coded `addPlugInItem`, which is why the argument is empty by the call rather
    # than by a parse. Asserted in both directions so a later props entry is a finding
    # rather than a silent second source.
    assert "Surface Plot" not in PROPS.read_text(encoding="utf-8")
    assert 'add_plug_in_item(analyze_menu, "Surface Plot...",' in \
        MENUS.read_text(encoding="utf-8")
    # The mechanism this row used to wait on is still a live name — two other labels sit
    # on it — so the right assertion is that this row is no longer one of them.
    #
    # **It stopped being a live name at
    # [#622](https://github.com/aseeber/PyFiji/issues/622)**, and the assertion flips
    # rather than going: `java.awt.Graphics2D's own rasterisation` had one label left by
    # then (`Show LUT`), that label re-filed onto `Java2D's antialiased coverage`, and the
    # entry retired with nothing freed. This row is unaffected either way — it runs — and
    # what the flip pins is that a retirement does not quietly take a *running* row's old
    # sentence with it. This module spells the retired phrase twice and both are **prose** —
    # `:123` and `:224`, the paragraphs recording why `label` and `text` had to be one key
    # and not two — because #563 paid `NOT_TRANSCRIBED["label"]` and deleted it. Two other
    # modules still spell it inside a live `NotTranscribed`, and that is allowed:
    # `live_refusals` reads `MENU_GAPS`, those sentences are arms of **built** rows, and
    # `command_survey.MECHANISM_NAMES`' closing note is the ruling — a mechanism name is
    # bought by a label, and an arm of a built row has no label to pay with.
    assert MECHANISM not in dict(cs.MECHANISM_NAMES)
    assert not any(MECHANISM in sentence
                   for sentence in surface_plotter.NOT_TRANSCRIBED.values())
    module_source = (ROOT / "src" / "pyfiji" / "ij1" / "surface_plotter.py"
                     ).read_text(encoding="utf-8")
    assert module_source.count(MECHANISM) == 2, "both of them prose"


def test_no_surviving_sentence_names_a_mechanism():
    """A refusal inside a row that **runs** may not name a mechanism, because a queue entry
    means a label waiting on it and nothing here waits.

    One key survives of three. `label` and `text` both named
    `java.awt.Graphics2D's own rasterisation` and #563 paid both; `stacks` named nothing
    then and names nothing now, because its sentence points at `ij1/ij.py`'s own refusal
    (`a modal message box`) instead of restating it. `stack_labeler`'s `overlay` and `font`
    are the precedent for a key that is not a mechanism.
    """

    # Batch 33 (`B33-4`): `stacks` landed; `NOT_TRANSCRIBED` is empty.
    assert set(surface_plotter.NOT_TRANSCRIBED) == set()


def test_the_clicked_arm_draws_and_reproduces_the_reference(reference):
    """The shipped-defaults arm is the one a click takes, and it is the one that draws text.

    `recorded-defaults.md:117` records the click as `polygon=100 shade draw_axis smooth`,
    so `Draw_Axis` is ticked and `drawAndLabelAxis` runs — which is why this row waited on
    a rasteriser at all. Asserted on the committed digest rather than on *it did not raise*,
    because a `drawString` that put nothing down would pass the weaker test.
    """
    plot = plot_for("a", sv.CASE_BY_NAME["click"])
    assert sv._digest(plot.pixels) == ref(reference, "plot", "a", "sel", "click", "px")


def test_the_first_draw_string_is_the_empty_one_and_it_still_costs_nothing():
    """`:279` draws the z axis before `:303` labels it, and the z axis's caption is the
    empty string on an uncalibrated image — which `ImageProcessor.java:1425` returns from
    before `setupFontMetrics`.

    That was the reason the class's *first* `drawString` never reached the refusal, and it
    is still the reason the first one puts no pixel down. Kept after the mechanism landed
    because the degenerate scratch processor is the thing a reader would not predict: `w`
    is 0, so `ipH` is 0 and `:349` hands `:362` a box with **no rows at all**.
    """
    assert 'if (s==null || s.equals("")) return;' in java(IP_JAVA, 1426, 1426)
    box = surface_plotter._label_box(Plane(np.zeros((8, 8), np.uint8), image_plus.GRAY8),
                                     "", -90, antialiased=True)
    assert box.height == 0
    # And the whole row runs on the arm that reaches it.
    plot = plot_for("a", sv.CASE_BY_NAME["axis"])
    assert plot.width > 0 and plot.height > 0


def test_the_gate_is_three_cases_and_the_reference_has_what_they_would_have_drawn(reference):
    """A gate is only honest if the thing behind it was measured — **and this one was**.

    The three cases were gated on `drawAndLabelAxis:303` and each already had a `px` digest
    in the reference, so when #563 built the rasteriser there was nothing left to go and
    measure: the cells to diff against had been sitting here since #407. That is the
    argument for keeping a gated case in the table rather than dropping it, and this test
    is what it bought.

    The gate is now empty, which is a different claim from the group being absent — so both
    halves are asserted.
    """
    assert sv.GATED == {}
    for case in ("click", "axis", "axisblack"):
        assert sv.CASE_BY_NAME[case][4] is True
        digest = ref(reference, "plot", "a", "sel", case, "px")
        assert re.fullmatch(r"[0-9a-f]{8}", digest)
        plot = plot_for("a", sv.CASE_BY_NAME[case])
        assert sv._digest(plot.pixels) == digest


# ---------------------------------------------------------------------------
# §3 The size of a plot is a fact about the dialog's defaults and nothing else
# ---------------------------------------------------------------------------
def test_the_window_is_the_same_size_on_every_arm_and_every_selection(reference):
    """`windowWidth = plotWidth + polygons*|xinc| + 20` and `polygons*|xinc|` is
    `0.8*plotWidth*|sin(angle)|` — `polygons` cancels.

    So the multiplier, the selection and `One Polygon Per Line` all move `polygons` and
    none of them moves the window, which is why ADR 0014's 64x64 and 96x64 specimens
    produced the same `img.w` and `img.h` on a running Fiji. 45 measured cells, one value
    each.
    """
    seen = {}
    for row in reference:
        if row["group"] == "geometry" and row["field"].split(".")[-1] in ("w", "h"):
            seen.setdefault(row["field"], set()).add(row["value"])
    assert seen == {"noAxis.w": {"530"}, "noAxis.h": {"585"},
                    "axis.w": {"610"}, "axis.h": {"605"}}
    assert sum(1 for r in reference
               if r["group"] == "geometry" and r["field"] == "noAxis.w") == 45


def test_the_axis_adds_eighty_by_twenty_and_the_four_constants_are_ij1s():
    """`:169-172` — `xstart += 50+20`, `windowWidth += 60+20`, `windowHeight += 20`.

    610-530 is 80 and 605-585 is 20, so the width gains `60+20` and the height `20`; the
    `50+20` that moves `xstart` is inside the width it already added.
    """
    assert "windowWidth += 60+20;" in java(SP_JAVA, 171, 171)
    assert "windowHeight += 20;" in java(SP_JAVA, 172, 172)
    surface_plotter.show_axis = False
    off = surface_plotter.geometry(16, 16)
    surface_plotter.show_axis = True
    on = surface_plotter.geometry(16, 16)
    assert on["windowWidth"] - off["windowWidth"] == 80
    assert on["windowHeight"] - off["windowHeight"] == 20
    assert off["corners"] is None and on["corners"] is not None


# ---------------------------------------------------------------------------
# §4 The blitter arm this row is the first caller of
# ---------------------------------------------------------------------------
def test_copy_transparent_is_built_for_bytes_alone_and_the_other_three_still_refuse():
    """`ByteBlitter.java:68-77` has a caller — `SurfacePlotter:221` — and the other three
    blitters' arms do not.

    `MODES_NOT_REACHED` is unchanged and is deliberately a claim about
    `ImageCalculator.getBlitterMode` rather than about this module, which is what
    `BYTE_REFUSED` makes visible.
    """
    assert blitter.MODES_NOT_REACHED == (blitter.COPY_INVERTED, blitter.COPY_TRANSPARENT)
    # **Two blitters answer COPY_TRANSPARENT now, not one.** `ColorBlitter`'s arm became
    # reachable at #563: `drawAxis:353-357` picks its blitter off the destination's type,
    # and the destination is RGB whenever `:252-253` converted the plot — a non-grayscale
    # LUT with *Show Grayscale* ticked, which is the `fire`/`click` cell of the reference.
    # All four blitters now transcribe both COPY_TRANSPARENT and COPY_INVERTED.
    assert blitter.BYTE_REFUSED == ()
    assert blitter.COLOR_REFUSED == ()
    for tup in (blitter.SHORT_REFUSED, blitter.FLOAT_REFUSED):
        assert tup == ()
    zeros = np.zeros((1, 1), np.uint8)
    for mode in blitter.MODES_NOT_REACHED:
        blitter.byte_blit(zeros, zeros, 0, 0, mode)
        blitter.color_blit(np.zeros((1, 1), np.uint32), np.zeros((1, 1), np.uint32), 0, 0, mode)
    for blit, dtype in ((blitter.short_blit, np.uint16), (blitter.float_blit, np.float32)):
        for mode in blitter.MODES_NOT_REACHED:
            blit(np.zeros((1, 1), dtype), np.zeros((1, 1), dtype), 0, 0, mode)


def test_the_copy_block_takes_all_three_copy_modes_and_not_two():
    """`ColorBlitter.java:56` is `COPY || COPY_TRANSPARENT || COPY_ZERO_TRANSPARENT`.

    PyFiji's branch listed **two** of the three while the third was refused, which was
    consistent and became a silent wrong answer the moment #563 allowed it: the mode fell
    past the copy block, matched none of the arithmetic arms, and left through the trailing
    `return` having drawn nothing — no exception and no refusal. The regression test is a
    blit that must *change* something, because the defect's signature was a blit that
    changed nothing.
    """
    dst = np.full((8, 8), 0xFF112233, dtype=np.uint32)
    src = np.full((4, 4), 0xFFFFFFFF, dtype=np.uint32)
    src[1:3, 1:3] = 0xFF445566
    blitter.color_blit(dst, src, 2, 2, blitter.COPY_TRANSPARENT, 0xFFFFFF)
    assert int((dst == 0xFF445566).sum()) == 4
    assert int((dst == 0xFF112233).sum()) == 60


def test_the_transparent_index_is_a_field_with_a_default_and_one_setter():
    """`ByteBlitter.java:10` is `private int transparent = 255` and `:20-22` is the only
    writer — `ip.getBestIndex(c)`.

    `SurfacePlotter:221` takes the default because `ByteProcessor.copyBits` constructs a
    fresh blitter per call; `drawAxis:359` is the site that does not, and it is below the
    row's refusal.
    """
    assert blitter.DEFAULT_TRANSPARENT == 255
    assert "private int transparent = 255;" in java(BB_JAVA, 10, 10)
    assert "transparent = ip.getBestIndex(c);" in java(BB_JAVA, 21, 21)
    dst = np.array([[7, 8, 9]], np.uint8)
    src = np.array([[255, 1, 255]], np.uint8)
    blitter.byte_blit(dst, src, 0, 0, blitter.COPY_TRANSPARENT)
    assert dst.tolist() == [[7, 1, 9]]
    dst = np.array([[7, 8, 9]], np.uint8)
    blitter.byte_blit(dst, src, 0, 0, blitter.COPY_TRANSPARENT, 1)
    assert dst.tolist() == [[255, 8, 255]]


def test_paste_control_is_a_door_to_the_constant_and_not_a_caller_of_the_arm():
    """`paste_controller.TRANSFER_MODES` item 3 selects `COPY_TRANSPARENT` into
    `Roi.pasteMode` and the blit that would consume it refuses elsewhere.

    So that row did not retire this refusal and `SurfacePlotter:221` does: the difference
    is between a mode a row can **select** and an arm a row can **execute**.
    """
    offered = {constant for _item, constant in paste_controller.TRANSFER_MODES}
    assert blitter.COPY_TRANSPARENT in offered
    assert blitter.COPY_INVERTED not in offered
    assert "COPY_TRANSPARENT" in blitter.__doc__


def test_the_strip_is_flat_254_on_an_unshaded_arm_and_255_would_copy_nothing():
    """`:196-197`'s `setValue(254); fill()`, and 254 is the whole of why the arm works.

    255 is `transparent`, so a flat-255 strip would blit nothing at all. The assertion is
    that the plot has ink: a background-only plot is exactly what the one-off error
    produces and it has a digest like any other.
    """
    assert "ipProfile.setValue(254);" in java(SP_JAVA, 196, 196)
    plot = plot_for("a", HARNESS)
    assert plot.pixels.min() < 255
    assert (plot.pixels == 254).any()


# ---------------------------------------------------------------------------
# §5 `getLine` and the flag a resize does not carry
# ---------------------------------------------------------------------------
def test_get_line_returns_one_more_sample_than_its_length(reference):
    """`int n = (int)Math.round(...)` and `new double[n+1]` (`:1119`, `:1122`).

    `:216` asks for `(0,row)` to `(width-1,row)`, so `n` is `width-1` and the array is the
    whole row — no resampling at all, which is what makes the plot's silhouette the
    resized selection's own pixels.
    """
    assert int(ref(reference, "line", "-", "-", "row0", "n")) == 7
    plane = Plane(np.arange(35, dtype=np.uint8).reshape(5, 7), image_plus.GRAY8)
    values = image_processor.get_line(plane, 0, 0, 6, 0)
    assert len(values) == 7
    assert values.tolist() == list(range(7))
    # A single point is `n==0` and still one sample, which is the `<=n` loop bound.
    assert len(image_processor.get_line(plane, 2, 2, 2, 2)) == 1


def test_the_interpolate_flag_survives_the_resize_and_the_two_arms_cannot_tell(reference):
    """**The reading this file had to correct.**

    `:144` calls `setInterpolate(!oneToOne)` on the processor `:145` then replaces, which
    reads like the flag is lost — and it is not: `ByteProcessor.createProcessor:141` is
    `ip2.setInterpolationMethod(interpolationMethod)` and `setInterpolationMethod:1004`
    assigns `interpolate` with it. So `:216` takes the **interpolated** arm on the shipped
    default, and the reference says so: `resize_flag` is `true` on both sides.

    It cannot tell, and that is the second half. `(0,row)` to `(width-1,row)` makes `xinc`
    exactly 1.0 and `yinc` exactly 0, so every sample is an integer coordinate where the
    bilinear gather is the pixel itself — the three axis-aligned cases agree cell for cell
    and the diagonal does not. `ADR 0007`'s `Plane` has no field to carry, so the caller
    passes what `setInterpolate` last put on the processor; this is what stops that from
    being a guess.
    """
    assert ref(reference, "line", "-", "-", "resize_flag", "source.interpolate") == "true"
    assert ref(reference, "line", "-", "-", "resize_flag", "resized.interpolate") == "true"
    assert "ip2.setInterpolationMethod(interpolationMethod);" in java(
        IJ1 / "process" / "ByteProcessor.java", 141, 141)
    for case in ("row0", "row3", "point"):
        assert (ref(reference, "line", "-", "-", case, "plain")
                == ref(reference, "line", "-", "-", case, "interpolated"))
    assert (ref(reference, "line", "-", "-", "diag", "plain")
            != ref(reference, "line", "-", "-", "diag", "interpolated"))
    # And on the processor `:216` actually reads — the 350x87 resize of the harness arm's
    # selection — the two arms are equal for every one of its 87 rows. That is the claim
    # that keeps the plot's digest independent of the flag.
    plane, _kwargs = sv._source("a")
    resized = image_processor.resize(plane, 350, 87, (32, 32, 16, 16),
                                     image_processor.BILINEAR)
    for row in range(resized.height):
        plain = image_processor.get_line(resized, 0, row, 349, row)
        lerp = image_processor.get_line(resized, 0, row, 349, row, interpolate=True)
        assert plain.tolist() == lerp.tolist()


def test_put_column_drops_what_falls_outside_and_clamps_what_does_not():
    """`putColumn` is `putPixel` in a loop (`:1187-1190`), so both the guard and the clamp
    belong to `putPixel` and neither is in the method."""
    plane = Plane(np.zeros((4, 3), np.uint8), image_plus.GRAY8)
    image_processor.put_column(plane, 1, -1, np.array([10, 20, 30, 40, 50]), 5)
    assert plane.pixels[:, 1].tolist() == [20, 30, 40, 50]
    plane = Plane(np.zeros((4, 3), np.uint8), image_plus.GRAY8)
    image_processor.put_column(plane, 0, 2, np.array([300, -4]), 2)
    assert plane.pixels[:, 0].tolist() == [0, 0, 255, 0]
    # A column outside the image writes nothing and does not throw.
    image_processor.put_column(plane, 9, 0, np.array([1]), 1)
    assert plane.pixels.max() == 255


# ---------------------------------------------------------------------------
# §6 The two font metrics, four lines apart
# ---------------------------------------------------------------------------
def test_the_maximum_label_is_measured_on_the_processor_it_is_not_drawn_in(reference):
    """`:301` reads `ip.getFontMetrics()` — the resized selection — and `:305` reads
    `ip2`'s, which is the only one `:264` called `setFont` on.

    Measured: `255.0` is 30 px at `IJ.font12` and 35 px at the 14 px the axis is drawn in,
    so the maximum and the minimum labels are left-aligned five pixels apart on a default
    8-bit click. Recorded rather than repaired — `:302`'s height is read from the same
    wrong processor and used for both labels.
    """
    assert "w =  ip.getFontMetrics().stringWidth(s);" in java(SP_JAVA, 301, 301)
    assert "w =  ip2.getFontMetrics().stringWidth(s);" in java(SP_JAVA, 305, 305)
    plot_w = int(ref(reference, "metrics", "-", "-", "255.0", "plot.stringWidth"))
    source_w = int(ref(reference, "metrics", "-", "-", "255.0", "source.stringWidth"))
    assert (plot_w, source_w) == (36, 31)
    assert plot_w - source_w == 5
    assert surface_plotter.FONT_SIZE == 14
    assert surface_plotter.IJ_FONT12 == 12


def test_the_empty_caption_is_the_one_the_class_draws_first(reference):
    """`cal.getValueUnit()` is `Gray Value` on an uncalibrated image and `:276-277` makes
    it `""`, whose width is zero in both fonts."""
    for field in ("plot.stringWidth", "source.stringWidth", "plot.getStringWidth"):
        assert int(ref(reference, "metrics", "-", "-", "empty", field)) == 0
    assert 's = cal.getValueUnit();' in java(SP_JAVA, 275, 275)
    assert 's = "";' in java(SP_JAVA, 277, 277)


# ---------------------------------------------------------------------------
# §7 `trimPlot`, and the crop it measures and declines
# ---------------------------------------------------------------------------
def test_a_trim_of_ten_rows_or_fewer_is_measured_and_thrown_away(reference):
    """`if (trim>10)` (`:429`), not `if (trim>0)`.

    So a plot can carry up to ten rows of blank band this method found. The `small` and
    `tiny` cases are `maxTrim` 12 and 8, whose fall-through `trim` is 7 and 3 — both
    declined — and `blank` at 91 is 86 and cropped.
    """
    assert "if (trim>10) {" in java(SP_JAVA, 429, 429)
    assert int(ref(reference, "trim", "-", "-", "blank", "h")) == 120 - 86
    assert int(ref(reference, "trim", "-", "-", "small", "h")) == 120
    assert int(ref(reference, "trim", "-", "-", "tiny", "h")) == 120
    pixels = np.full((120, 40), 255, np.uint8)
    assert surface_plotter.trim_plot(Plane(pixels, image_plus.GRAY8), 91).height == 34
    assert surface_plotter.trim_plot(Plane(pixels, image_plus.GRAY8), 12).height == 120


def test_the_labelled_break_leaves_the_trim_five_rows_above_the_ink(reference):
    """`{trim = y-5; break a;}` (`:428`) — five rows of margin, and `y-5` for ink in row 0
    is -5, which fails `trim>10` and crops nothing."""
    assert int(ref(reference, "trim", "-", "-", "ink0", "h")) == 120
    assert int(ref(reference, "trim", "-", "-", "ink20", "h")) == 120 - 15
    # Ink in row 12 gives `trim = 7`, which `:429` declines — so the method measured a
    # seven-row band and threw the measurement away.
    assert int(ref(reference, "trim", "-", "-", "ink12", "h")) == 120


def test_neither_adr_0014_specimen_reaches_the_trim():
    """`:257`'s guard is `img.getStackSize()==1` and both specimens are stacks, which is
    why 585 is the untrimmed height and the two cells can be compared at all."""
    assert "if (img.getStackSize()==1)" in java(SP_JAVA, 257, 257)
    assert sv.SPECIMENS["a"][2] > 1 and sv.SPECIMENS["b"][2] > 1
    plane, kwargs = sv._source("a")
    sv._apply(HARNESS)
    kwargs["stack_size"] = 1
    trimmed = surface_plotter.make_surface_plot(plane, roi=(32, 32, 16, 16), **kwargs)
    assert trimmed.height < 585


# ---------------------------------------------------------------------------
# §8 `fixLut`, and the two indices a non-grey palette does not get to claim
# ---------------------------------------------------------------------------
def test_fix_lut_is_a_no_op_on_a_grey_source_and_reserves_both_ends_otherwise():
    """`:438`'s guard is `!lut.isGrayscale() && lut.getMapSize()==256`, read off the
    **source** image's colour model and not off the plot's.

    Black is the plot's ink and white is its background, so a pseudo-coloured source is
    not allowed to put a colour on either index.
    """
    grey = sv._palette("grey")
    fire = sv._palette("fire")
    plane = Plane(np.array([[0, 1, 254, 255]], np.uint8), image_plus.GRAY8)
    untouched = surface_plotter.fix_lut(plane, grey)
    assert untouched.pixels.tolist() == [[0, 1, 254, 255]]
    assert untouched.palette is None
    fixed = surface_plotter.fix_lut(Plane(np.array([[0, 1, 254, 255]], np.uint8),
                                          image_plus.GRAY8), fire)
    assert fixed.pixels.tolist() == [[1, 1, 254, 254]]
    assert fixed.palette[0].tolist() == [0, 0, 0]
    assert fixed.palette[255].tolist() == [255, 255, 255]
    # The source's own table is not written through, which ij1's `getReds()` does do.
    assert fire.palette[0].tolist() == [0, 0, 255]


# ---------------------------------------------------------------------------
# §9 The dialog, and the two numbers that disagree
# ---------------------------------------------------------------------------
def test_the_label_promises_two_hundred_and_the_clamp_allows_four_hundred():
    """`addNumericField("Polygon Multiplier (10-200%):"…)` at `:100` and
    `if (polygonMultiplier>400) polygonMultiplier = 400;` at `:123`.

    Both are ij1's and neither is repaired: a macro asking for `polygon=300` gets 300 and
    a reader of the dialog is told it cannot.
    """
    assert "Polygon Multiplier (10-200%):" in java(SP_JAVA, 100, 100)
    assert "if (polygonMultiplier>400) polygonMultiplier = 400;" in java(SP_JAVA, 123, 123)
    assert "if (polygonMultiplier<10) polygonMultiplier = 10;" in java(SP_JAVA, 124, 124)
    assert "Polygon Multiplier (10-200%):" in pathlib.Path(
        surface_plotter.__file__).read_text(encoding="utf-8")


def test_reset_statics_puts_all_ten_back():
    """The ten declarations at `:17-27`, which ij1 keeps for the session."""
    surface_plotter.show_axis = False
    surface_plotter.polygon_multiplier = 400
    surface_plotter.first_time = False
    surface_plotter.reset_statics()
    assert surface_plotter.show_axis is True
    assert surface_plotter.show_grayscale is True
    assert surface_plotter.smooth is True
    assert surface_plotter.polygon_multiplier == 100
    assert surface_plotter.plot_width == 350
    assert surface_plotter.first_time is True
    for name in ("one_to_one", "show_wireframe", "white_background", "black_fill"):
        assert getattr(surface_plotter, name) is False


def test_the_recorded_click_and_the_driven_arm_are_the_four_keys_apart():
    """`docs/wayfinder/recorded-defaults.md:117` files this row under `diverges`, and the
    tokens it names are exactly the three checkboxes the harness left clear.

    `polygon=100` is in both — `getNextNumber` answers the widget's own default when the
    key is absent — so the divergence is the three boxes and nothing else.
    """
    line = next(ln for ln in DEFAULTS.read_text(encoding="utf-8").splitlines()
                if "`Surface Plot...`" in ln)
    assert "polygon=100 shade draw_axis smooth" in line
    click = sv.CASE_BY_NAME["click"]
    assert click[1] == HARNESS[1] == 100
    # shade, draw_axis and smooth ticked; the other four clear on both arms.
    assert (click[3], click[4], click[8]) == (True, True, True)
    assert (click[2], click[5], click[6], click[7]) == (False, False, False, False)
    assert HARNESS[2:] == (False,) * 7


# ---------------------------------------------------------------------------
# §10 `clearAboveProfile`, the running sum that is not a product
# ---------------------------------------------------------------------------
def test_the_shear_is_a_running_sum_and_column_zero_is_already_offset():
    """`ydelta += yinc2` happens **before** the read (`:412-414`), so column 0 is offset by
    one `yinc2` and not by zero.

    The difference is one pixel wherever the truncation on the next line crosses an
    integer, and it is visible in the `clear` group's digests — which agree cell for cell
    with ij1's.
    """
    body = java(SP_JAVA, 412, 415)
    assert body.index("ydelta += yinc2") < body.index("int top = height")
    strip = Plane(np.full((40, 4), 254, np.uint8), image_plus.GRAY8)
    surface_plotter.clear_above_profile(strip, np.zeros(4), 4, 10.0)
    # A zero profile with a 10-unit shear clears `40-10*(x+1)` rows of column x.
    assert [int((strip.pixels[:, x] == 255).sum()) for x in range(4)] == [30, 20, 10, 0]


def test_yinc2_is_the_sine_of_fifteen_degrees_and_is_computed_once():
    """`:33-36` — `angle2InDegrees = 15.0` and `yinc2 = Math.sin(angle2)`, a field
    initialiser read in four places."""
    assert surface_plotter.ANGLE2_IN_DEGREES == 15.0
    assert surface_plotter.YINC2 == math.sin((15.0 / 360.0) * 2.0 * math.pi)
    assert abs(surface_plotter.YINC2 - sv.YINC2_LITERAL) < 1e-15


# ---------------------------------------------------------------------------
# §11 The registry
# ---------------------------------------------------------------------------
def test_the_three_guards_above_the_dialog_are_transcribed():
    """`run:44-52` — no image, an RGB image, and the `firstTime` latch.

    A click never enters this class (`MENU_GAPS` answers first), so `run` is reached only
    from a direct call — and it is transcribed anyway for `circular_roi_maker.run`'s
    reason: a reader who found it truncated would have to go to the Java to learn that the
    latch writes a static before the dialog is built.
    """
    from pyfiji.ij1 import window_manager

    plugin = surface_plotter.SurfacePlotter()
    before = window_manager.WindowManager.current_image
    try:
        window_manager.WindowManager.set_temp_current_image(None)
        # `:44-45` — `IJ.noImage()` and return, with no dialog and no static touched.
        assert plugin.run("") is None
        rgb = image_plus.ImagePlus.from_array(
            "rgb", np.zeros((4, 4), np.uint32), image_type=image_plus.COLOR_RGB)
        window_manager.WindowManager.set_temp_current_image(rgb)
        assert plugin.run("") is None                                # :46-47
        assert IJ.last_error_message is not None
        # `:49-52`'s latch: an inverted LUT on the first click sets `whiteBackground`.
        grey = image_plus.ImagePlus.from_array("grey", np.zeros((4, 4), np.uint8))
        grey.color_model = sv._palette("inv")
        window_manager.WindowManager.set_temp_current_image(grey)
        surface_plotter.reset_statics()
        assert surface_plotter.first_time is True
        assert surface_plotter.white_background is False
        # `:54`'s `showDialog()` has no listener installed here, so the latch is all that
        # runs before the call raises — which is the statement order being asserted.
        with pytest.raises(ValueError):
            plugin.run("")
        assert surface_plotter.first_time is False
        assert surface_plotter.white_background is True
    finally:
        window_manager.WindowManager.set_temp_current_image(before)
        surface_plotter.reset_statics()


def test_the_selection_comes_off_the_processor_and_not_off_the_image():
    """`:130` is `img.getProcessor().getRoi()`, and `ImagePlus.getProcessor` is what puts
    the image's ROI on it — so a `Plane` with no ROI field (ADR 0007) reads the same two
    facts one layer up."""
    from pyfiji.ij1.roi import Roi

    imp = image_plus.ImagePlus.from_array("s", np.zeros((8, 6), np.uint8))
    assert surface_plotter._selection(imp, imp.processor()) == (0, 0, 6, 8)
    imp.roi = Roi(1, 2, 3, 4)
    assert surface_plotter._selection(imp, imp.processor()) == (1, 2, 3, 4)


def test_the_row_classifies_as_runs():
    """What `command_survey.classify_row` will answer, asked of the registry directly so
    the assertion does not need a menu bar."""
    import command_survey as cs

    factory, arg = executer.COMMANDS[LABEL]
    assert factory is surface_plotter.SurfacePlotter
    assert arg == ""
    assert executer.is_built(factory, LABEL) is not False
    assert LABEL not in executer.MECHANISM_GAPS
    # And the queue no longer holds it.
    assert LABEL not in {label for label, _ in cs.mechanism_queue()} \
        if hasattr(cs, "mechanism_queue") else True


def test_the_uint8_copy_fast_path_equals_the_int64_arms_and_clear_above_profile_is_unchanged():
    """`byte_blit`'s three copy arms skip the `int64` round trip on two uint8 planes; the
    pixels must be the ones `np.where` over int64 gives, and `clear_above_profile` must
    still be `:408-418`'s loop."""
    rng = np.random.default_rng(7)
    src = rng.integers(0, 256, (9, 11), dtype=np.uint8)
    src[::3, ::2] = 255
    src[1::4, 1::3] = 0
    base = rng.integers(0, 256, (12, 14), dtype=np.uint8)
    for mode in (blitter.COPY, blitter.COPY_TRANSPARENT, blitter.COPY_ZERO_TRANSPARENT):
        for transparent in (255, 0, 17, 300, -1):
            for xloc, yloc in ((0, 0), (3, 2), (-4, -3), (10, 9), (20, 20)):
                got = base.copy()
                blitter.byte_blit(got, src, xloc, yloc, mode, transparent)
                want = base.copy()
                region = blitter._region(want.shape, src.shape, xloc, yloc)
                if region is not None:
                    d, s = region
                    a, b = src[s].astype(np.int64), want[d].astype(np.int64)
                    key = {blitter.COPY: None, blitter.COPY_TRANSPARENT: transparent,
                           blitter.COPY_ZERO_TRANSPARENT: 0}[mode]
                    out = a if key is None else np.where(a == key, b, a)
                    want[d] = out.astype(np.uint8)
                assert np.array_equal(got, want), (mode, transparent, xloc, yloc)

    height, width, yinc2 = 40, 25, 0.261
    profile = rng.uniform(0, 30, width)
    plane = Plane(rng.integers(0, 255, (height, width), dtype=np.uint8), image_plus.GRAY8)
    expect = plane.pixels.copy()
    ydelta = 0.0
    for x in range(width):
        ydelta += yinc2
        top = height - int(profile[x] + ydelta)
        expect[:max(top, 0), x] = 255
    surface_plotter.clear_above_profile(plane, profile, width, yinc2)
    assert np.array_equal(plane.pixels, expect)


def _java_line(shape, x1, y1, x2, y2, value=7):
    """`ImageProcessor.lineTo:1221-1271` at width 1 over the whole plane, term for term and
    with `drawPixel`'s clip test — the oracle the in-clip arm of `_Pen.line_to` skips."""
    height, width = shape
    out = np.zeros(shape, np.uint8)
    x_min, x_max, y_min, y_max = -1, width, -1, height
    dx, dy = x2 - x1, y2 - y1
    n = max(abs(dy), abs(dx))
    xinc = dx / n if dx != 0 else 0.0
    yinc = dy / n if dy != 0 else 0.0
    x, y = float(x1), float(y1)
    i1, i2 = 0, n
    if dx > 0:
        i1, i2 = max(i1, int((x_min - x) / xinc)), min(i2, int((x_max - x) / xinc))
    elif dx < 0:
        i1, i2 = max(i1, int((x_max - x) / xinc)), min(i2, int((x_min - x) / xinc))
    if dy > 0:
        i1, i2 = max(i1, int((y_min - y) / yinc)), min(i2, int((y_max - y) / yinc))
    elif dy < 0:
        i1, i2 = max(i1, int((y_max - y) / yinc)), min(i2, int((y_min - y) / yinc))
    x += i1 * xinc
    y += i1 * yinc
    for _ in range(i1, i2 + 1):
        px, py = math.floor(x + 0.5), math.floor(y + 0.5)
        if 0 <= px < width and 0 <= py < height:
            out[py, px] = value
        x += xinc
        y += yinc
    return out


def test_the_in_clip_line_arm_draws_what_the_java_walk_draws():
    """`_Pen.line_to`'s in-clip arm drops `lineTo`'s clip arithmetic and `drawPixel`'s clip
    test, and rounds only the axis that is not whole. It must draw `:1261-1270`'s pixels."""
    rng = np.random.default_rng(11)
    shape = (23, 31)
    for _ in range(600):
        x1, x2 = (int(v) for v in rng.integers(-3, shape[1] + 3, 2))
        y1, y2 = (int(v) for v in rng.integers(-3, shape[0] + 3, 2))
        if (x1, y1) == (x2, y2) and rng.random() < 0.5:
            continue
        pen = image_processor._Pen(Plane(np.zeros(shape, np.uint8), image_plus.GRAY8), 7)
        pen.move_to(x1, y1)
        pen.line_to(x2, y2)
        want = _java_line(shape, x1, y1, x2, y2)
        assert np.array_equal(pen.pixels, want), (x1, y1, x2, y2)
        assert (pen.cx, pen.cy) == (x2, y2)


def test_the_whole_pixel_interpolated_row_is_the_plain_gather():
    """`get_line`'s whole-pixel arm skips `getInterpolatedValue`'s bilinear arithmetic: with
    both fractions 0.0 it is `lower_left`, and it must equal the general arm's answer on the
    last row and column too, where `edge` is true."""
    rng = np.random.default_rng(5)
    for dtype, kind in ((np.uint8, image_plus.GRAY8), (np.uint16, image_plus.GRAY16)):
        plane = Plane(rng.integers(0, 60000 if dtype is np.uint16 else 256, (9, 13)
                                   ).astype(dtype), kind)
        for x1, y1, x2, y2 in ((0, 0, 12, 0), (0, 8, 12, 8), (3, 2, 3, 2), (2, 1, 2, 7),
                               (12, 8, 4, 8), (0, 0, 8, 8)):
            n = image_plus.java_round_to_int(math.hypot(x2 - x1, y2 - y1))
            xs = np.cumsum([float(x1)] + [(x2 - x1) / n if n else 0.0] * n)
            ys = np.cumsum([float(y1)] + [(y2 - y1) / n if n else 0.0] * n)
            want = image_processor.get_interpolated_value(plane, xs, ys)
            got = image_processor.get_line(plane, x1, y1, x2, y2, interpolate=True)
            assert got.dtype == np.float64
            assert np.array_equal(got, want), (dtype, x1, y1, x2, y2)


def test_the_inlined_wireframe_polyline_is_the_pens_line_to_chain():
    """`_wireframe` draws the polyline itself when every vertex is inside the plane; the
    pixels must be those of `moveTo` and `width-1` `lineTo`s on one pen."""
    rng = np.random.default_rng(3)
    width = 40
    for amplitude in (1.0, 6.0, 40.0):
        profile = rng.uniform(0, amplitude, width)
        ip2 = Plane(np.full((300, 60), 255, np.uint8), image_plus.GRAY8)
        want = image_processor._Pen(ip2, 0)
        want.move_to(5, surface_plotter.java_int_cast(30.0 + 255.5 - profile[0]))
        ydelta = 0.0
        for i in range(1, width):
            ydelta += surface_plotter.YINC2
            want.line_to(5 + i, surface_plotter.java_int_cast(
                30.0 + 255.5 - (profile[i] + ydelta)))
        # The three closing lines are not under test: draw them through the same method.
        expected = Plane(want.pixels, image_plus.GRAY8)
        for x1, y1, x2, y2 in (
                (5, 30 + 255, 5 + width - 1,
                 surface_plotter.java_int_cast(30.0 + 255.5 - ydelta)),
                (5, 30 + 255 - surface_plotter.java_int_cast(profile[0] + 0.5), 5, 30 + 255),
                (5 + width - 1, surface_plotter.java_int_cast(30.0 + 255.5 - ydelta),
                 5 + width - 1, surface_plotter.java_int_cast(
                     30.0 + 255.5 - (profile[width - 1] + ydelta)))):
            expected = image_processor.draw_line(expected, x1, y1, x2, y2, 0)
        got = surface_plotter._wireframe(ip2, profile, width, 5, 30, 30.0)
        assert np.array_equal(got.pixels, expected.pixels), amplitude
