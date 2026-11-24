"""TRANSCRIPTION — ij/plugin/filter/ParticleAnalyzer.java, `Analyze ▸ Analyze Particles...`.

1244 lines, one row, and **the only thing its measured click left behind is a selection the
class saved in order to put back**. Raised at
[#301](https://github.com/aseeber/PyFiji/issues/301) and landed at
[#564](https://github.com/aseeber/PyFiji/issues/564); findings in
`docs/wayfinder/analyze-rows.md` and `docs/wayfinder/particle-rows.md`.

    Analyze ▸ Analyze Particles...    ij.plugin.filter.ParticleAnalyzer    Menus.java:211

Not an `IJ_Props.txt` row — see `ij1/scale_dialog.py`'s docstring for why the `Analyze`
menu's own items cite `Menus.addPlugInItem` instead.

THE CELL IS ONE TERM AND IT IS A GUARD THAT DID NOT FIRE
========================================================
`docs/wayfinder/command-effects.tsv:348` is `OK` on both specimens, 11 ms and 12 ms, and
the whole observable is

    img.roi=0:32,32,16,16>none

on each. No `rt` term, no new window, no pixel: the shipped defaults are *Show: Nothing*
with `Display results` and `Summarize` clear, so the analysis runs into a `ResultsTable`
nobody displays. One term, and it takes two statements in two methods to explain:

* `analyze:650` is `imp.deleteRoi()`, unconditional, after the scan loop. The class clears
  the selection because the next thing it may do is install a particle's outline.
* `run(ImageProcessor):282` is `if (slice==imp.getStackSize())`, and **inside that guard is
  `if (saveRoi!=null) imp.setRoi(saveRoi);`** — the restore.

`setup:258` saved that selection. `processStack` is false, because ADR 0014's arm answers
**No** to *Process Stack?*, so `PlugInFilterRunner` calls `run` once and `slice` is 1 while
`getStackSize()` is 17 on specimen a and 16 on specimen b. The guard is false on both, the
restore never runs, and the row's entire measured effect is the half of a save-and-restore
pair that executed.

**That is a stack-only defect and the cell proves it on two stacks and neither of them a
single image.** On a one-slice image `slice==1==getStackSize()` and the selection comes
back; `restores_selection` below is the predicate, one line, and it is the oracle for a
sentence that would otherwise be a reading of somebody's source.

**AND THE CELL IS NEARLY SILENT BECAUSE OF A WINDOW, NOT BECAUSE OF AN OPTION.** `rt` does
not move, and the statement that decides it is `analyze:566-577`: with `Display results`
clear **and a "Results" window open**, ij1 measures into a `new ResultsTable()` nobody can
see and the displayed accumulator is untouched; with no such window it measures into
`Analyzer.getResultsTable()` and every particle appends a row. The reference's precondition
opens one (`tools/command_effects.js:2238`, `rt.show("Results")`, which is the `rt=2` term),
so the cell records the private-table arm — and a PyFiji run that skipped the staging would
reproduce `img.roi` and silently disagree on a term the column does not even carry.
`tests/test_particle_analyzer.py` drives both arms for that reason.

WHAT A CLICK REACHES, WHICH IS STILL THE LAYOUT
===============================================
`showDialog:360` is `gd.addCheckboxGroup(5, 2, labels, states)` — the nine options in a
five-by-two grid, in **ten** slots (`:349-359`), the tenth `null`. That panel spans both
columns and needs more width than the label/field pairs above it give them, so a **click**
reaches `generic_dialog.arrange_grid`'s column-growth raise: 240 px against 196 on ij1's own
advances, 268 against 238 at seven pixels a character, 44 against 42 with a zero-width
measurer. This is the eleventh dialog in that queue and #502 is the ruling that makes it
compatible with *the row runs*: `GenericDialog.showDialog` returns at `:1509-1512` before
`pack()`, so the arm `command-effects.tsv:348` measures lays nothing out.

THE NINE BOXES DO NOT OPEN THE WAY ij1 DECLARES THEM
=====================================================
`staticOptions` is `Prefs.getInt("ap.options", CLEAR_WORKSHEET)` (`:98`), so the dialog's
nine ticks come out of `IJ_Prefs.txt` and the class default is one bit.
`docs/wayfinder/ij-prefs-fixture.txt:151` is `ap.options=264257`, and

    264257 = 262144 + 2048 + 64 + 1 = OVERLAY | ADD_TO_MANAGER | CLEAR_WORKSHEET | SHOW_RESULTS

so on the team's desktop four boxes open ticked — *Display results*, *Clear results*,
*Overlay*, *Add to Manager* — where a fresh install opens one. That is
[#370](https://github.com/aseeber/PyFiji/issues/370)'s inverted-default finding again and
`prefs.AP_OPTIONS` carries the arithmetic; `checkbox_states` below is where the two words
are turned into nine booleans, and both are graded in `tests/test_analyze_rows.py`.

**It changes nothing about this row's cell**, and saying so is the point of measuring it:
the reference drives through `IJ.run`, where `getNextBoolean` answers *is this label in the
options string* and none of them is, so every box reads clear whatever the file says. The
preference decides what a **user** of this desktop would have seen, and the instrument's arm
decides what the cell recorded. #370 is the ticket that separated those two readings.

**AND THE ROW WRITES THAT PREFERENCE BACK.** `:425` is `staticOptions = options` after the
nine reads, so the measured arm leaves the static at **0** where it found 264257 — a write
that outlives the row, and the one `savePreferences:1241` would put in the file at quit.
`static_options` below is the store and `tests/test_particle_analyzer.py` is where it is
asserted; no committed cell carries it, because `command_effects.js` records no preference.

THE WORKING COPY IS `ip.snapshot()` AND `ip.reset()`, AND ADR 0007 IS WHY
=========================================================================
`analyze:502` takes a snapshot, fills the image outside the selection, fills every particle
it measures with a colour outside the threshold so the scan cannot re-enter it, and then
`:652` puts every pixel back. A frozen `Plane` cannot be written through (ADR 0007), so the
whole of that is one `numpy` copy taken at `:502` and dropped at `:652`: `run` returns
`None`, `NO_CHANGES` is in the flag word, and `PlugInFilterRunner._write_back` is therefore
never called. The two are the same observable because `reset()` restores *everything* the
method wrote — which is a claim with an oracle, and it is the cell's missing `img.px` term
on both specimens.

**The scan reads the working copy, not the image**, exactly as ij1's does: `:585-587` grabs
the live `byte[]` and `:627` reads it, so each particle's fill is visible to the pixels the
loop has not got to yet. That is the algorithm and not an optimisation — without it the
scan would re-trace every particle once per pixel of it.

WHAT RUNS AND WHAT IS NAMED
===========================
Everything the shipped defaults and the measured arm reach is transcribed: the dialog whole,
`setThresholdLevels`, `eraseOutsideRoi`, the scan, `ij.gui.Wand` through
`analyzeParticle`, `ij.process.PolygonFiller` and `ij.process.FloodFiller`'s
`particleAnalyzerFill`, the size filter, and `ij.plugin.filter.Analyzer.saveResults` into a
`ResultsTable`. `NOT_TRANSCRIBED` below is the rest, one named arm per checkbox or choice
that nothing here can serve, and every one of them is **inside a row that runs** —
`contrast_adjuster`'s shape. None is a `command_survey.MECHANISM_NAMES` name, because a
mechanism entry means a label waiting on it and no label is.

THE *Overlay* ARM, AND THE ADR QUESTION IT WAS PRICED ON
=========================================================
**`Show: Overlay` and the `Overlay` checkbox run as of
[#638](https://github.com/aseeber/PyFiji/issues/638)**, which is `drawParticle:1012-1021`,
`drawOutline:1028-1055`'s overlay arm and `showResults:1113-1125`'s install. Nothing in
them draws: the particle's own traced `Roi` is cloned, stroked cyan and appended to a list,
and the list is handed to the image at the end of the scan.

The ticket that raised it asked whether that needs ADR 0007 §6 moved, because
`drawOutline:1032-1034` is `overlay.drawLabels(true)`, `overlay.setLabelFont(...)` and
`overlay.setDraggable(false)` — three properties an overlay-as-`list[Roi]` has nowhere to
put. **It does not, and the tree had already ruled it**: `ij1/gel_analyzer.py`'s
`updateRoiList:253-255` decorates its lane list with the same kind of trio and names them in
a comment, `ij1/calibration_bar.py:120` does the same for `setIsCalibrationBar(false)`, and
`overlay.py`'s *"WHAT IS NOT HERE"* already declines two of these three by name. The third,
`setDraggable`, is added to that reading here: its only reader in ij1 is
`ImageCanvas.java:660`, where it sits in a four-way `||` beside `getDrawLabels()` and the
label-rectangle cache that only `drawLabels` fills.

What *is* still refused is one colour. `Show: Overlay Masks` fills each outline from
`Glasbey.lut` (`getMaskColor:1080-1096`), and `NOT_TRANSCRIBED["glasbey"]` declines it for
`roi.get_group_color`'s recorded reason — not a missing method, but ADR 0017's line between
the install and this repository.
"""
from __future__ import annotations

import math

import numpy as np

from pyfiji.ij1 import analyzer as analyzer_module
from pyfiji.ij1 import image_statistics, macro, measurements as measurements_module, prefs
from pyfiji.ij1 import plugin_filter
from pyfiji.ij1.flood_filler import FloodFiller
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, URL2, d2s
from pyfiji.ij1 import shape_roi, threshold_to_selection
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, GRAY16, GRAY32, NO_THRESHOLD
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.polygon_filler import traced_polygon_mask
from pyfiji.ij1.results_table import ResultsTable, d2s as rt_d2s
from pyfiji.ij1.roi import TRACED_ROI, Roi
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.wand import Wand
from pyfiji.ij1.window_manager import WindowManager

# ParticleAnalyzer.java:32-88 — the option bits, in ij1's own order. Every one of them is
# public and five have no checkbox: `SHOW_SUMMARY` is marked obsolete at `:34`,
# `SHOW_OUTLINES`, `SHOW_ROI_MASKS`, `SHOW_MASKS` and `SHOW_OVERLAY_*` are the *Show:*
# choice's arms reached through the constructor rather than through the dialog, and
# `SHOW_PROGRESS`, `FOUR_CONNECTED` and `IN_SITU_SHOW` are macro-only.
SHOW_RESULTS = 1                                                  # :32
SHOW_SUMMARY = 2                                                  # :35
SHOW_OUTLINES = 4                                                 # :38
EXCLUDE_EDGE_PARTICLES = 8                                        # :41
SHOW_ROI_MASKS = 16                                               # :44
SHOW_PROGRESS = 32                                                # :47
CLEAR_WORKSHEET = 64                                              # :50
RECORD_STARTS = 128                                               # :53
DISPLAY_SUMMARY = 256                                             # :56
SHOW_NONE = 512                                                   # :60
INCLUDE_HOLES = 1024                                              # :63
ADD_TO_MANAGER = 2048                                             # :66
SHOW_MASKS = 4096                                                 # :69
FOUR_CONNECTED = 8192                                             # :72
IN_SITU_SHOW = 16384                                              # :75
SHOW_OVERLAY_OUTLINES = 32768                                     # :78
SHOW_OVERLAY_MASKS = 65536                                        # :81
COMPOSITE_ROIS = 131072                                           # :84
OVERLAY = 262144                                                  # :87

#: `:91` — the four pixel types, and they are **not** `ImagePlus`'s constants: a
#: `ColorProcessor` is `BYTE` here (`setThresholdLevels:817-818`'s else), which is what
#: sends an RGB image's scan down the `getPixelValue` arm at `:631`.
BYTE, SHORT, FLOAT, RGB = 0, 1, 2, 3                              # :91

#: `:104-105` — the *Show:* choice's constants, in `showStrings`' order and **not** in the
#: order the dialog draws them. `SHOW_STRING_ORDER` below is the permutation.
NOTHING = 0                                                       # :104
OUTLINES = 1
BARE_OUTLINES = 2
ELLIPSES = 3
MASKS = 4
ROI_MASKS = 5
OVERLAY_OUTLINES = 6                                              # :105
OVERLAY_MASKS = 7

#: `:92-93` — the two size bounds. `DEFAULT_MAX_SIZE` is `Double.POSITIVE_INFINITY`, and
#: `showDialog:315-316` rewrites a stored `999999` into it, which is ij1 migrating the
#: literal an older version wrote into the preference file.
DEFAULT_MIN_SIZE = 0.0                                            # :92
DEFAULT_MAX_SIZE = math.inf                                       # :93

#: `:99-101` — the *Show:* choice. Two lists and a permutation, not one list: `showStrings`
#: is the **constant order** the `showChoice` field uses and `showStrings2` is the **display
#: order** the dialog draws, with `showStringOrder` mapping the second onto the first
#: (`:404`). So `staticShowChoice` and the choice's index are different numbers, and reading
#: either as the other silently selects Overlay where Outlines was asked for.
SHOW_STRINGS = ("Nothing", "Outlines", "Bare Outlines", "Ellipses",
                "Masks", "Count Masks", "Overlay", "Overlay Masks")      # :99
SHOW_STRINGS2 = ("Nothing", "Overlay", "Overlay Masks", "Outlines",
                 "Bare Outlines", "Ellipses", "Masks", "Count Masks")    # :100
SHOW_STRING_ORDER = (0, 6, 7, 1, 2, 3, 4, 5)                             # :101

#: `:351-359` — the nine checkbox labels, in the order `addCheckboxGroup(5, 2, ...)` lays
#: them out. Ten slots are allocated (`:349-350`) and nine are filled; the tenth is `null`,
#: which `GenericDialog.addCheckboxGroup` turns into a spacer `Label("")` that consumes a
#: default value and adds no checkbox — so the grid's last cell is empty and
#: `getNextBoolean` never sees it. Held beside the bits rather than inside `checkbox_states`
#: so that a reader can see the pairing is positional and not by name.
CHECKBOX_LABELS = ("Display results", "Exclude on edges", "Clear results",
                   "Include holes", "Summarize", "Overlay", "Add to Manager",
                   "Composite ROIs", "Record starts")
CHECKBOX_BITS = (SHOW_RESULTS, EXCLUDE_EDGE_PARTICLES, CLEAR_WORKSHEET,
                 INCLUDE_HOLES, DISPLAY_SUMMARY, OVERLAY, ADD_TO_MANAGER,
                 COMPOSITE_ROIS, RECORD_STARTS)

#: `:161-165` — the outline labeller's font and the line width, all three `static` and all
#: three reset to their defaults by `setup:263-265` and by the public constructor. They are
#: constants here rather than the settable statics `setFontSize`/`setFontColor`/`setLineWidth`
#: write: a writer with no reader is state PyFiji and ij1 would not share.
#:
#: **The *Overlay* arm built under [#638](https://github.com/aseeber/PyFiji/issues/638) reads
#: both of them and neither read survives the reading**, which is why they are still
#: constants. `drawOutline:1033` passes `fontSize` to `Overlay.setLabelFont`, a property
#: ADR 0007 §6 declines (`overlay.py`'s *"WHAT IS NOT HERE"* names it); and `:1038-1039` is
#: `if (lineWidth!=1) roi2.setStrokeWidth(lineWidth)`, whose guard is false for the only
#: value this port can hold. So the sentence this comment used to carry —
#: *"Only the Show: arms read them, which is `NOT_TRANSCRIBED["show"]`"* — is now false of
#: the first half and true of the second: the five raster *Show:* choices still refuse.
DEFAULT_FONT_SIZE = 9                                             # :161
DEFAULT_LINE_WIDTH = 1                                            # :165

#: `java.awt.Color.cyan`, which `drawOutline:1037` strokes every overlay outline with.
#: Spelled per module as `grid.CYAN` and `overlay_commands.CYAN` are, because `ij1/colors.py`
#: holds the *name table* `Colors.decode` reads and not the AWT constants.
CYAN = (0, 255, 255)                                              # :1037

#: `:96-98` — `staticMinSize`, `staticMaxSize` and `staticOptions`, and only the third has a
#: preference behind it. `None` until first asked, which is `plot_window._load`'s shape and
#: for its reason: ij1 reads `ap.options` in a static field initialiser and a Python module
#: body runs at import, so a read here would serve a preference before `prefs.load` could be
#: called and `prefs.PrefsLoadedTooLate` is what says so.
_static_options: int | None = None
_static_min_size = DEFAULT_MIN_SIZE                               # :96
_static_max_size = DEFAULT_MAX_SIZE                               # :97
_static_min_circularity = 0.0                                     # :102
_static_max_circularity = 1.0                                     # :102
_static_show_choice = 0                                           # :105, NOTHING
_pixel_units = False                                              # :95

#: `:153-154` — the three objects a *plugin* can park for the next instance, through
#: `setRoiManager`, `setResultsTable` and `setSummaryTable`. All three are consumed and
#: cleared by `analyze` (`:483-498`), so they are one-shot and not configuration. No row
#: writes any of them; they are here because `analyze` reads all three and a reader of that
#: method would otherwise see three names with no store.
_static_roi_manager = None                                        # :153
_static_results_table: ResultsTable | None = None                 # :154
_static_summary_table: ResultsTable | None = None                 # :154


def set_roi_manager(rm) -> None:
    """`setRoiManager(RoiManager)`, `:1202-1204` — one-shot manager for the next `analyze`."""
    global _static_roi_manager
    _static_roi_manager = rm


def set_results_table(rt: ResultsTable | None) -> None:
    """`setResultsTable(ResultsTable)`, `:1208-1210` — the one-shot the next `analyze` eats.

    A **module** function where ij1 has a static method, for `analyzer.set_results_table`'s
    reason: the store is process-wide in both and a `@staticmethod` would hide that behind
    an instance. Setting it also clears `showResultsTable` inside `analyze` (`:492`), so the
    caller's table is filled and never displayed — which is the whole of what a script that
    calls this is asking for.
    """
    global _static_results_table
    _static_results_table = rt


def set_summary_table(rt: ResultsTable | None) -> None:
    """`setSummaryTable(ResultsTable)`, `:1214-1216`. `set_results_table`'s twin, for the
    summary; `showSummaryTable` is the flag it clears."""
    global _static_summary_table
    _static_summary_table = rt


#: Every arm of this class that a checkbox or a choice can reach and nothing here can
#: serve. One entry per arm, read by `_refuse`, and **none of them is a `MECHANISM_NAMES`
#: name**: a queue entry means a label waiting on it and all of these sit inside a row that
#: runs (`threshold_adjuster.NOT_TRANSCRIBED`'s contract, and `contrast_adjuster`'s shape).
#: `tests/test_particle_analyzer.py` drives each one.
NOT_TRANSCRIBED = {
    # **RE-POINTED BY [#638](https://github.com/aseeber/PyFiji/issues/638), which built the
    # *Overlay* arm and took two of the five output images out of the sentence.** It used to
    # end *"and the two Overlay ones reach ij.gui.Overlay.setLabelFont and
    # ij.plugin.LutLoader's Glasbey.lut instead"*, which read as one absence covering all
    # eight *Show:* values. It was two: `Overlay` needs neither of the two names it listed —
    # `setLabelFont` is a declined **property** and not a missing method, and the Glasbey LUT
    # belongs to `Overlay Masks` alone. Five of the eight still stop here and the sixth is
    # `"glasbey"` below; `Nothing` and `Overlay` run.
    "show": (
        "ParticleAnalyzer's five raster output images — the ij.ImageStack of outlines built "
        "at :529, the ij.process.ShortProcessor count-mask at :531, makeCustomLut's "
        "IndexColorModel (:1225-1237), drawFilledParticle (:1023-1026), drawOutline's "
        "non-overlay arm (:1056-1077) with ImageProcessor.drawString for the particle "
        "number at :1075, drawEllipse's ImageStatistics.drawEllipse (:1098-1100) and "
        "drawRoiFilledParticle (:1102-1107). Outlines, Bare Outlines, Ellipses, Masks and "
        "Count Masks reach it at analyze:526; Nothing and Overlay do not"),
    # **A SECOND SITE OF `roi.get_group_color`'s RULING, AND THE RULING IS THE REASON.**
    # `getMaskColor:1080-1096` and `Roi.getGroupColor:1904-1915` are the same four
    # statements in two classes — cache a static, `openLut("noerror:"+IJ.getDir("luts")+
    # "Glasbey.lut")`, retry the lower-case spelling, log *LUT not found*, take one entry.
    # `lut_loader.open_lut` and `ij.get_directory("luts")` are both built (#372, #70), so
    # the absence is **not** a missing method, and a sentence that said so would name
    # something this tree has. What is left is where the palette comes from: ADR 0017's
    # line between *the install* and *this repository*, which `roi.get_group_color` is
    # already refused on. One colour per particle out of somebody's `Fiji.app/luts/` would
    # be the only number in the tree read from there.
    "glasbey": (
        "the colour ParticleAnalyzer.getMaskColor:1080-1096 fills each Show: Overlay Masks "
        "outline with, which is entry index+5 of Glasbey.lut -- ij1's own skip past the "
        "white and black entries -- read out of IJ.getDir(\"luts\") through "
        "LutLoader.openLut. Both of those are built here; what is not is the static that "
        "caches the palette, the \"LUT not found\" log and LUT.getRGB, and they are unbuilt "
        "for Roi.getGroupColor's recorded reason rather than for want of a method: the "
        "palette would come out of the install rather than out of this repository. The "
        "Show: Overlay arm beside it strokes Color.cyan (:1037) and runs"),
    # **PAID BY B5-2** — Add to Manager now runs via `add_to_roi_manager`, `RoiManager.add_at`,
    # and `RoiManager.set_edit_mode`.
    # **PAID BY B4-6**, and struck rather than reworded for the reason `composite` and
    # `display` are: every clause was true when written and the Summarize arm now runs via
    # `ResultsTable.get_default_heading`, `update_slice_summary`, `add_means`, and `add_mean`.
    # ~~"summary": ResultsTable.getColumn(int) and ResultsTable.getDefaultHeading(int)...~~
    # **CORRECTED BY [#615](https://github.com/aseeber/PyFiji/issues/615), which found it
    # stale in two independent clauses and is the sentence `ij1/shape_roi.py`'s own rule
    # missed.** It used to end *"and it needs the ShapeRoi ADR 0007 section 6 leaves out"*.
    # `ij1/shape_roi.py` has existed since #548, so the class is not left out; and ADR 0007
    # §6 does not contain the string `ShapeRoi` at all — the eleven-subclass exclusion is
    # at `:117` and `:177`, and what §6 declines by name is `java.awt.geom.Area`. That
    # module corrected five sentences naming *the class* when it landed and stated the rule
    # — *a refusal that names a class rather than a statement goes stale the day the class
    # lands* — and this one was not among the five, so it went stale on the same commit
    # that wrote the rule and stayed stale for 67 tickets.
    #
    # The successor names statements. `ThresholdToSelection.getRoi:411-415` ends
    # `new ShapeRoi(path).trySimplify()`, and `trySimplify` is one of the seven parser
    # methods `shape_roi.py:88-91` declines — so building `ShapeRoi` did **not** unblock
    # this arm and could not have. Above it, `getRoi:233-416` is 180 lines of raster
    # outline tracing (two `boolean[w+2]` row buffers, an `Outline[w+1]` deque array, and
    # the `xAfterLowerRightCorner` pair that keeps an 8-connected NW–SE diagonal one
    # polygon) with no counterpart here at all. That is the arm's real bill and neither
    # half of it is a class.
    #
    # **PAID AT [#621](https://github.com/aseeber/PyFiji/issues/621), and the sentence above
    # priced it right to the statement.** `ij1/threshold_to_selection.py` is the 180 lines
    # and `shape_roi.try_simplify` is the parser under it; the entry is struck rather than
    # reworded, because every clause of it was true when it was written and the arm it
    # described now runs. What it did not say, and what the landing found, is that the two
    # halves are **not** the same size: the tracer reproduced on its first drive and the
    # parser took three more methods under it (`parse_path`, `guess_type`, `create_roi`).
    # ~~"composite": the outline tracer and the ShapeRoi.trySimplify its last statement
    # calls, which analyzeParticle:917 runs on the flood-filled mask…~~
    "circularity": (
        "ij.gui.PolygonRoi.getLength, the sum of a traced outline's segments, which "
        "analyzeParticle:924 divides into 4*pi*pixelCount to get circularity. "
        "ij1/roi.py has the base Roi.getLength and it answers the bounding box's "
        "perimeter, so serving the filter off it would reject particles by a wrong "
        "number where there is now a refusal. Only a Circularity field other than 0.0-1.0 "
        "reaches it"),
    # **`redirect` left with Batch 15 (`B15-4`)**: `analyzer.get_redirect_image`
    # (`Analyzer.java:346-364`) and `ParticleAnalyzer.analyze`'s `:504-512` / `:561` /
    # `:864-873` / `:878` now resolve the redirected image or matching stack slice.
    "rgb": (
        "ParticleAnalyzer's RGB arm — run:275-279 reads a thresholded ByteProcessor out "
        "of the image's \"Mask\" property and analyze:513-518 reads the unthresholded "
        "original out of \"OriginalImage\", both of which only "
        "ij.plugin.frame.ColorThresholder writes. ij1/color_thresholder.py has no path "
        "that sets either"),
    # **PAID BY THE DISPLAY-RESULTS TICKET**, and struck rather than reworded for the reason
    # `composite` above was: every clause was true when written and the arm now runs.
    # `ResultsTable.add_results` and `update_results` are the two methods; the repaint,
    # `TextPanel.updateDisplay`, is `ui/text_window.update_display` reached through
    # `IJ.get_results_window`, which is how `ResultsTable.show:1130` already reached it.
    # ~~"display": ResultsTable.addResults and ResultsTable.updateResults, the two that
    # append a measured row to the Results window's TextPanel (:649, :977)…~~
    "insitu": (
        "IN_SITU_SHOW, the macro-only in_situ keyword, which replaces the analysed image "
        "with the Show: output in place (:1138-1145) through ij.Undo.setup and "
        "ImagePlus.setStack. It forces Show: Outlines when Nothing was asked for (:524) "
        "so it cannot be reached without the output images either"),
    "four": (
        "Wand.FOUR_CONNECTED, the macro-only four keyword, which is the wand mode "
        "ij1/wand.py names as unreachable: autoOutline's legacy arm computes "
        "fourConnected = !thresholdMode && !isLine(x,y) and thresholdMode is always true "
        "here, so the four-connected walk at Wand.java:239-245 and the isLine occupancy "
        "test at :321-341 both need the mode argument this port's Wand has no parameter "
        "for"),
}


def _refuse(key):
    """One raiser, so a reader finds every arm in `NOT_TRANSCRIBED` and a test can drive it
    by name. `threshold_adjuster._refuse`'s contract; see `gel_analyzer.NOT_TRANSCRIBED`."""
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet")


def static_options() -> int:
    """`ParticleAnalyzer.staticOptions`, `:98`, deferred to first ask.

        private static int staticOptions = Prefs.getInt(OPTIONS, CLEAR_WORKSHEET);

    `plot_window.plot_width`'s arrangement exactly: one read, memoised, so that every caller
    in a process sees the launch the file was read at and none of them reads it at import.

    **The key is `ap.options` with no leading dot and that is load-bearing.**
    `Prefs.set(String,…)` refuses a key without a dot and stores under `"."+key`
    (`Prefs.java:226-233`), so this preference is reachable by neither `Prefs.set` nor
    `savePluginPrefs`: `ParticleAnalyzer.savePreferences:1241` puts it into the properties
    object directly, from `Prefs.savePreferences:516`. `prefs.AP_OPTIONS`' note carries the
    consequence, which is that it sits in the file's undotted block beside `measurements`.
    """
    global _static_options
    if _static_options is None:
        _static_options = prefs.get(prefs.AP_OPTIONS)             # :98
    return _static_options


def set_static_options(options: int) -> None:
    """`staticOptions = options`, `:425` — the write the dialog makes and the row outlives.

    A setter rather than a bare assignment because the field is memoised above: a caller
    that wrote the global directly would be indistinguishable from one that had never asked,
    and the next `static_options()` would read the preference back over the answer. The
    memo and the write are the same slot in ij1 too; what is different here is only that
    `None` means *not yet read*.
    """
    global _static_options
    _static_options = int(options)


def save_preferences(props: dict) -> None:
    """`savePreferences(Properties)`, `:1240-1242` — one key, written at quit.

        prefs.put(OPTIONS, Integer.toString(staticOptions));

    `Integer.toString` and not `Prefs.set`, which is the whole reason the key has no dot;
    `static_options`' docstring is the account. `analyzer.save_preferences` is the sibling
    two classes over and `prefs.AP_OPTIONS` is the key object both go through.
    """
    props[prefs.AP_OPTIONS.name] = str(static_options())          # :1241


def checkbox_states(options: int) -> list[bool]:
    """`showDialog:351-359` — the nine ticks, from the one options word.

        labels[0]="Display results"; states[0] = (options&SHOW_RESULTS)!=0;
        labels[1]="Exclude on edges"; states[1]=(options&EXCLUDE_EDGE_PARTICLES)!=0;
        ... nine of these ...

    Nine masks and nothing else, which is why this is worth having as a function: it is the
    whole of what `ap.options` means, and the two words that matter — ij1's `CLEAR_WORKSHEET`
    default and the team's measured `264257` — select different arms of it. See the module
    docstring and `prefs.AP_OPTIONS`.

    **The order is the grid's, not the bits'.** `addCheckboxGroup(5, 2, ...)` fills five rows
    of two column-major-looking but in fact row-major order, so *Display results* and
    *Exclude on edges* share the first row while their bit values are 1 and 8. Listing them
    by bit would draw a different dialog.
    """
    return [(options & bit) != 0 for bit in CHECKBOX_BITS]


def size_strings(unit_squared: float, min_size: float, max_size: float) -> tuple[str, str]:
    """`showDialog:321-339` — the *Size* field's `min-max` text.

        int places = 0;
        double cmin = minSize*unitSquared;
        if ((int)cmin!=cmin) places = 2;
        double cmax = maxSize*unitSquared;
        if ((int)cmax!=cmax && cmax!=DEFAULT_MAX_SIZE) places = 2;
        String minStr = ResultsTable.d2s(cmin,places);
        if (minStr.indexOf("-")!=-1) { for (int i=places; i<=6; i++) { ... } }

    **The loop is a hunt for a spelling with no minus sign in it**, and it is not about
    negative numbers: `ResultsTable.d2s` switches to scientific notation for a small
    magnitude, and `1.0E-4` contains a hyphen that the `min-max` field would then split on.
    So ij1 adds decimal places until the string stops containing one, up to six, and gives
    up silently after that. Transcribed with the give-up arm, because the field it writes
    into is parsed by `Tools.split(size, " -")` at `:374`.

    `cmax!=DEFAULT_MAX_SIZE` is the infinity guard: `d2s(Infinity, 0)` is `"Infinity"` and
    `(int)Infinity!=Infinity` is true, so without it the default upper bound would print
    with two decimals. `ij1/results_table.py:308` is the function that already owns the
    three non-finite spellings.

    On an uncalibrated image `unitSquared` is 1.0 and the defaults are 0 and infinity, so
    the measured dialog's field reads `0-Infinity`.
    """
    places = 0                                                    # :321
    cmin = min_size * unit_squared                                # :322
    if int(cmin) != cmin:                                         # :323
        places = 2
    cmax = max_size * unit_squared                                # :324
    if not math.isinf(cmax) and int(cmax) != cmax and cmax != DEFAULT_MAX_SIZE:   # :325
        places = 2
    min_str = rt_d2s(cmin, places)                                # :326
    if "-" in min_str:                                            # :327
        for i in range(places, 7):                                # :328
            min_str = rt_d2s(cmin, i)                             # :329
            if "-" not in min_str:                                # :330
                break
    max_str = rt_d2s(cmax, places)                                # :333
    if "-" in max_str:                                            # :334
        for i in range(places, 7):                                # :335
            max_str = rt_d2s(cmax, i)                             # :336
            if "-" not in max_str:                                # :337
                break
    return min_str, max_str


def restores_selection(slice_index: int, stack_size: int) -> bool:
    """`run(ImageProcessor):282` — whether this call puts the saved selection back.

        if (slice==imp.getStackSize()) {
            imp.updateAndDraw();
            if (saveRoi!=null) imp.setRoi(saveRoi);
            if (processStack) imp.setSlice(saveSlice);
        }

    One comparison, and it is the whole of this row's measured cell. `analyze:650` deletes
    the selection on every call; this guard is the only thing that puts it back, and it is
    written for the *stack* case — the last of N calls tidies up after all of them. Answer
    **No** to *Process Stack?* on a stack and `PlugInFilterRunner` makes one call with
    `slice` at 1, so on any stack of more than one slice the tidy-up is skipped and the
    selection stays deleted.

    A function rather than an inline test because it is the claim
    `docs/wayfinder/analyze-rows.md` makes and because a predicate can be graded on the two
    specimens the reference used and on the single-slice case it did not:
    `restores_selection(1, 1)` is `True` and `restores_selection(1, 17)` is `False`.

    **Not a bug this port may fix.** ADR 0001 is fidelity to a running Fiji, and the cell is
    the evidence that 1.54p behaves this way.
    """
    return slice_index == stack_size


def update_macro_options() -> bool:
    """updateMacroOptions, ParticleAnalyzer.java — the old-macro rewrite, `:296-297`.

        String options = Macro.getOptions();
        options = options.replace("show=[Overlay Outlines]", "show=Overlay");
        Macro.setOptions(options);
        int index = options.indexOf("maximum=");
        if (index==-1) return false;
        ... options = "size="+min+"-"+max+options.substring(index, len); ...

    Two migrations of a recorded macro, and the return value says which one ran. The first
    is unconditional and renames a *Show:* value the choice list no longer spells that way.
    The second turns a pre-1.42 `minimum=`/`maximum=` pair into the modern `size=min-max`
    field, and `showDialog:298` reads its `true` as *this is an old macro, so treat sizes as
    pixels* — which is the only caller of that bit.

    **The index walk looks for the end of the `maximum=` value and gives up at the last
    character** (`index==len-1`), so a macro whose options string *ends* with `maximum=` is
    left alone rather than rewritten into a truncated one. Transcribed as written; the two
    `return false`s mean different things and only the first means *there was nothing to
    migrate*.

    Reachable only under macro options, which is the arm the reference drives
    (`docs/wayfinder/the-macro-fork.md`), and its `size=` result is what
    `showDialog:367`'s `getNextString` would then read.
    """
    options = macro.get_options()                                 # :getOptions
    options = options.replace("show=[Overlay Outlines]", "show=Overlay")
    macro.set_options(options)
    index = options.find("maximum=")
    if index == -1:
        return False
    index += 8
    length = len(options)
    while index < length - 1 and options[index] != " ":
        index += 1
    if index == length - 1:
        return False
    minimum = int(_parse_double(macro.get_value(options, "minimum", "1")))
    maximum = int(_parse_double(macro.get_value(options, "maximum", "999999")))
    options = f"size={minimum}-{maximum}" + options[index:length]
    macro.set_options(options)
    return True


def _parse_double(s):
    """`Tools.parseDouble(String)` — NaN rather than an exception (`Tools.java:78-85`).

    `folder_opener._parse_double` is the same three lines one module over, and they are
    kept apart rather than shared because both are private in their own class in ij1 too:
    `ij.util.Tools` has no module here, and a `tools.py` created to hold one method would
    be a file this package's walk has to import for every row.
    """
    try:
        return float(s)
    except (TypeError, ValueError):
        return float("nan")


def _split_size(text):
    """`Tools.split(String, " -")`, `Tools.java:98-110` — **a delimiter *set*, not a string.**

    `java.util.StringTokenizer` treats every character of its second argument as a
    separator and collapses runs of them, so `"0-Infinity"`, `"0 - Infinity"` and
    `"0  -  Infinity"` all give two tokens. `str.split("-")` would give two, three and five.
    Written here rather than in a `tools.py` for `_parse_double`'s reason, and used by both
    the size field and the circularity field — which is why it is a function and not two
    inline expressions.
    """
    out = []
    token = ""
    for ch in text:
        if ch in " -":
            if token:
                out.append(token)
            token = ""
        else:
            token += ch
    if token:
        out.append(token)
    return out


class ParticleAnalyzer:
    """ParticleAnalyzer, ParticleAnalyzer.java:29-1244 — a `PlugInFilter` and a
    `Measurements`, with three public constructors and a public `analyze` beside the row.

    **The dialog is in `setup`, not in `run`**, which makes this class the odd one of the
    three `PlugInFilter`s #301 answered: `ScaleDialog` and `Calibrator` both show theirs
    from `run(ImageProcessor)`. The consequence is real rather than stylistic — `setup`
    returns a flag word that `IJ.setupDialog` has already turned into a *Process Stack?*
    answer (`:255`), so the number of times `run` is called is decided **after** the options
    dialog and by a second dialog. `restores_selection` above is what that decision reaches.
    """

    def __init__(self, options=None, measurements=0, rt=None,
                 min_size=DEFAULT_MIN_SIZE, max_size=DEFAULT_MAX_SIZE,
                 min_circularity=0.0, max_circularity=1.0):
        """The default constructor (`:234-236`) and the three public ones (`:195-231`), in
        one signature — `image_statistics.ImageStatistics.__init__`'s arrangement.

        ij1's four differ only in how many of the seven arguments they default, and the
        seven-argument one is the body (`:195-226`); Python's defaults are those same
        values, so the three delegations at `:229-231` collapse into the signature. What
        does **not** collapse is the difference between *no arguments* and *`options=0`*:
        the default constructor sets `slice = 1` and touches nothing else, where every
        other one also decodes `options` into a `showChoice` and sets `calledByPlugin`.
        `options is None` is that distinction, and `calledByPlugin` is what reads it —
        `showResults:1159` suppresses the *No particles detected* message for a script.
        """
        self.arg = None
        self.imp = None
        self.slice = 1                                            # :205, :235
        self.process_stack = False
        self.save_roi = None
        self.save_slice = 1
        self.canceled = False
        self.rt = rt                                              # :198
        self.summary_table = None                                 # :136
        self.analyzer = None                                      # :109
        self.measurements = measurements                          # :197
        self.options = 0 if options is None else options          # :196
        self.min_size = min_size                                  # :201
        self.max_size = max_size                                  # :202
        self.min_circularity = min_circularity                    # :203
        self.max_circularity = max_circularity                    # :204
        self.show_choice = NOTHING                                # :121
        self.wand_mode = 0                                        # :158, Wand.LEGACY_MODE
        self.called_by_plugin = options is not None               # :225
        self.show_results_table = True                            # :116
        self.show_summary_table = True                            # :117
        #: `:112`'s `showResults`, the only one of `analyze`'s twelve locals-shaped fields
        #: that a *second* method reads: `saveResults:976` is called from inside the scan
        #: and has no parameter list of its own, because ij1 documents it as a method
        #: subclasses override. Every other option is a parameter here; this one cannot be,
        #: and `analyze:474` is where it is set.
        self.show_results_flag = False                            # :112
        self.hide_output_image = False                            # :156
        self.output_image = None                                  # :155
        self.exclusion_roi = None                                 # :151
        self.roi_manager = None                                   # :152
        self.add_to_manager = False                               # :482
        self.reset_counter = False                                # :476
        self.line_width = DEFAULT_LINE_WIDTH                      # :165
        self.record_starts = False                                # :113
        self.in_situ_show = False                                 # :114
        self.no_threshold = False                                 # :169
        self.hyperstack = False                                   # :171
        #: `:159`, `private Overlay overlay` — **a plain list of `Roi` per ADR 0007 §6**,
        #: `gel_analyzer.overlay`'s shape and for its reason. `None` until `draw_outline`
        #: builds one, which is ij1's own `overlay==null` test at `:1030`.
        self.overlay = None                                       # :159
        self.max_particle_count = 0                               # :134
        self.total_count = 0                                      # :135
        self.particle_count = 0                                   # :133
        self.beginning_count = 0                                  # :146
        self.level1 = 0.0                                         # :118
        self.level2 = 0.0
        self.fill_color = 0.0                                     # :126
        self.image_type = BYTE                                    # :138
        self.image_type2 = BYTE
        self.calibration = None                                   # :124
        self.roi_needs_image = False                              # :139
        self.redirect_imp = None                                  # :141
        self.redirect_ip = None                                   # :142
        self.total_area = 0.0                                     # :149
        #: `:147-148`, and they are **fields rather than locals**: `analyze:588` only
        #: computes them `if (r==null)`, so a second `analyze` on one instance reuses the
        #: first call's rectangle and mask. One `ParticleAnalyzer` per click, so the reuse
        #: is only reachable from a script; kept because the guard is what makes it so.
        self.r = None                                             # :147
        self.mask = None                                          # :148
        if options is not None:                                   # :206-221
            if options & SHOW_ROI_MASKS:
                self.show_choice = ROI_MASKS
            if options & SHOW_OVERLAY_OUTLINES:
                self.show_choice = OVERLAY_OUTLINES
            if options & SHOW_OVERLAY_MASKS:
                self.show_choice = OVERLAY_MASKS
            if options & SHOW_OUTLINES:
                self.show_choice = OUTLINES
            if options & SHOW_MASKS:
                self.show_choice = MASKS
            if options & SHOW_NONE:
                self.show_choice = NOTHING
            if options & FOUR_CONNECTED:                          # :218-221
                _refuse("four")
            if rt is None:                                        # :199-200
                self.rt = ResultsTable()
        #: What `show_dialog` had read when it returned. Not ij1's; see
        #: `scale_dialog.ScaleDialog.pending` for the arrangement and its reason. Kept
        #: after the landing because it is the only inspectable record of a dialog that
        #: disposes itself, and `tests/test_analyze_rows.py` grades it.
        self.pending = None

    # ------------------------------------------------------------------ the row's own
    def setup(self, arg, imp):
        """ParticleAnalyzer.setup, ParticleAnalyzer.java:238-267 — **the row, and the
        dialog is the fourth statement.**

            this.arg = arg; this.imp = imp;
            IJ.register(ParticleAnalyzer.class);
            if (imp==null) { IJ.noImage(); return DONE; }
            if (imp.getBitDepth()==24 && !isThresholdedRGB(imp)) { IJ.error(...); return DONE; }
            if (!showDialog()) return DONE;

        Two guards before the dialog and both are reachable. The RGB one is the interesting
        half: an RGB image is refused unless it carries a `"Mask"` property put there by
        `Image ▸ Adjust ▸ Color Threshold...` — which is `ij1/color_thresholder.py`, the row
        #316 landed, and whose own cell is the error it shows a *non*-RGB image. So the two
        rows guard on opposite sides of the same type and each one's measured observable is
        the other's precondition.

        **Neither guard fires on either specimen**: both are single-channel stacks with a
        threshold set, so the click reaches `showDialog`.

        `exclusionRoi` is the saved selection again under a second name (`:260-261`), and it
        is read only by `eraseOutsideRoi` and `analyzeParticle`'s edge test — both under
        `excludeEdgeParticles`. So a rectangle selection is *two* things to this class: the
        region to scan, and, if the box is ticked, the boundary a particle may not touch.
        """
        self.arg = arg                                            # :239
        self.imp = imp                                            # :240
        # `:241` — `IJ.register`, a class-loader pin; see `scale_dialog.ScaleDialog.setup`.
        if imp is None:                                           # :242
            IJ.no_image()                                         # :243
            return plugin_filter.DONE                             # :244
        if imp.bit_depth() == 24 and not _is_thresholded_rgb(imp):            # :246
            IJ.error("Particle Analyzer",                         # :247
                     "RGB images must be thresholded using\nImage>Adjust>Color Threshold.")
            return plugin_filter.DONE                             # :250
        if not self.show_dialog():                                # :252
            return plugin_filter.DONE                             # :253
        base_flags = (plugin_filter.DOES_ALL + plugin_filter.NO_CHANGES
                      + plugin_filter.NO_UNDO)                    # :254
        from pyfiji.ij1.ij import setup_dialog

        flags = setup_dialog(imp, base_flags)                     # :255
        self.process_stack = bool(flags & plugin_filter.DOES_STACKS)          # :256
        self.slice = 0                                            # :257
        self.save_roi = imp.roi                                   # :258
        self.save_slice = imp.current_slice                       # :259
        if self.save_roi is not None and self.save_roi.is_area():             # :260
            self.exclusion_roi = self.save_roi                    # :261
        # `:262`'s `imp.startTiming()` is `ImagePlus.startTime`, read only by
        # `IJ.showTime`'s elapsed string — and `PlugInFilterRunner` takes its own clock
        # (`:96`, `time.monotonic()`), so ij1's field has no reader here. A named absence
        # rather than a second clock, which is `benchmark.run`'s ruling on `:40`.
        # `:263-265` resets the three `next*` statics the *Show:* arms read; they are
        # constants here (`DEFAULT_FONT_SIZE`) and `NOT_TRANSCRIBED["show"]` is why.
        return flags                                              # :266

    def show_dialog(self):
        """ParticleAnalyzer.showDialog, ParticleAnalyzer.java:290-432 — **the whole of it.**

        Six widgets, eleven `getNext*` reads and twenty lines of bounds repair. The repair
        is the part worth reading twice, because it is five consecutive `if`s on the
        circularity pair (`:390-394`) and they are not a clamp:

            if (minCircularity<0.0) minCircularity = 0.0;
            if (minCircularity>maxCircularity && maxCircularity==1.0) minCircularity = 0.0;
            if (minCircularity>maxCircularity) minCircularity = maxCircularity;
            if (maxCircularity<minCircularity) maxCircularity = minCircularity;
            if (minCircularity==1.0 && maxCircularity==1.0) minCircularity = 0.0;

        The second and the fifth both **widen** the filter rather than narrowing it: a user
        who typed `0.9-1` and then `1-1` gets `0-1` back, i.e. no filter at all, on the
        reading that a range matching only perfect circles was a mistake. A transcription
        that collapsed the five into a sort-and-clamp would reject every particle where ij1
        accepts all of them.

        **`cal.scaled()` decides whether there are nine widgets or ten** (`:343-346`): the
        *Pixel units* checkbox exists only on a calibrated image, which is
        `prefs.ENLARGER_PIXELS`' shape one menu over and the reason `getNextBoolean`'s
        reading order at `:368-369` is conditional too. Both ADR 0014 specimens are
        uncalibrated, so the measured dialog has nine.

        `setSmartRecording` is called three times (`:366`, `:384`, `:403`) and PyFiji has no
        `Recorder`, so all three are named here rather than stubbed: what each one does is
        suppress the recording of a field the user left at its default, which is a fact
        about the macro a click writes and not about the dialog.
        """
        global _static_min_size, _static_max_size
        global _static_min_circularity, _static_max_circularity, _static_show_choice
        global _pixel_units

        cal = self.imp.calibration if self.imp is not None else None          # :291
        unit_squared = (cal.pixel_width * cal.pixel_height) if cal else 1.0   # :292
        if _pixel_units:                                          # :293
            unit_squared = 1.0                                    # :294
        m_options = macro.get_options()                           # :295
        if m_options is not None:                                 # :296
            old_macro = update_macro_options()                    # :297
            if old_macro:                                         # :298
                unit_squared = 1.0
            if "in_situ" in m_options:                            # :299-300
                self.in_situ_show = True
            if "record" in m_options:                             # :301-302
                self.record_starts = True
            if "four" in m_options:                               # :303-304
                _refuse("four")
            _static_min_size, _static_max_size = 0.0, DEFAULT_MAX_SIZE        # :305
            _static_min_circularity, _static_max_circularity = 0.0, 1.0       # :306
            _static_show_choice = NOTHING                         # :307
        gd = GenericDialog("Analyze Particles")                   # :309
        self.min_size = _static_min_size                          # :310
        self.max_size = _static_max_size                          # :311
        self.min_circularity = _static_min_circularity            # :312
        self.max_circularity = _static_max_circularity            # :313
        self.show_choice = _static_show_choice                    # :314
        if self.max_size == 999999:                               # :315
            self.max_size = DEFAULT_MAX_SIZE                      # :316
        self.options = static_options()                           # :317
        unit = cal.get_unit() if cal else "pixel"                 # :318
        scaled = cal.scaled() if cal else False                   # :319
        units = unit + "^2"                                       # :320
        min_str, max_str = size_strings(unit_squared, self.min_size, self.max_size)   # :321-339
        if scaled:                                                # :340
            gd.set_insets(5, 0, 0)                                # :341
        gd.add_string_field(f"Size ({units}):", f"{min_str}-{max_str}", 12)   # :342
        if scaled:                                                # :343
            gd.set_insets(0, 40, 5)                               # :344
            gd.add_checkbox("Pixel units", _pixel_units)          # :345
        circularity = f"{d2s(self.min_circularity)}-{d2s(self.max_circularity)}"   # :347
        gd.add_string_field("Circularity:", circularity, 12)      # :347
        gd.add_choice("Show:", list(SHOW_STRINGS2),               # :348
                      SHOW_STRINGS[self.show_choice])
        # `:349-359`. **Ten slots and nine labels**, which is ij1's own array length and not
        # a convenience: `addCheckboxGroup`'s `:656` breaks on the *column-major* index, so
        # a 5x2 grid handed nine entries would stop on a different cell than this one does.
        states = checkbox_states(self.options)                    # :351-359
        labels = list(CHECKBOX_LABELS) + [None]                   # :349
        gd.add_checkbox_group(5, 2, labels, states + [False])     # :360
        gd.add_help(URL2 + "/docs/menus/analyze.html#ap")         # :361
        self.pending = (f"{min_str}-{max_str}", circularity,
                        SHOW_STRINGS[self.show_choice], list(CHECKBOX_LABELS), states)
        gd.show_dialog()                                          # :362
        if gd.was_canceled:                                       # :363
            return False                                          # :364
        # `:366`, `:384` and `:403` are `gd.setSmartRecording(...)`; see the docstring.
        size = gd.get_next_string()                               # :367
        if scaled:                                                # :368
            _pixel_units = gd.get_next_boolean()                  # :369
        if _pixel_units:                                          # :370
            unit_squared = 1.0                                    # :371
        else:                                                     # :372-373
            unit_squared = (cal.pixel_width * cal.pixel_height) if cal else 1.0
        min_and_max = _split_size(size)                           # :374
        mins = _parse_double(min_and_max[0]) if len(min_and_max) >= 1 else 0.0   # :375
        maxs = _parse_double(min_and_max[1]) if len(min_and_max) == 2 else math.nan   # :376
        self.min_size = DEFAULT_MIN_SIZE if math.isnan(mins) else mins / unit_squared  # :377
        self.max_size = DEFAULT_MAX_SIZE if math.isnan(maxs) else maxs / unit_squared  # :378
        if self.min_size < DEFAULT_MIN_SIZE:                      # :379
            self.min_size = DEFAULT_MIN_SIZE
        if self.max_size < self.min_size:                         # :380
            self.max_size = DEFAULT_MAX_SIZE
        _static_min_size = self.min_size                          # :381
        _static_max_size = self.max_size                          # :382

        min_and_max = _split_size(gd.get_next_string())           # :385
        minc = _parse_double(min_and_max[0]) if len(min_and_max) >= 1 else 0.0   # :386
        maxc = _parse_double(min_and_max[1]) if len(min_and_max) == 2 else math.nan  # :387
        self.min_circularity = 0.0 if math.isnan(minc) else minc  # :388
        self.max_circularity = 1.0 if math.isnan(maxc) else maxc  # :389
        if self.min_circularity < 0.0:                            # :390
            self.min_circularity = 0.0
        if self.min_circularity > self.max_circularity and self.max_circularity == 1.0:  # :391
            self.min_circularity = 0.0
        if self.min_circularity > self.max_circularity:           # :392
            self.min_circularity = self.max_circularity
        if self.max_circularity < self.min_circularity:           # :393
            self.max_circularity = self.min_circularity
        if self.min_circularity == 1.0 and self.max_circularity == 1.0:       # :394
            self.min_circularity = 0.0
        _static_min_circularity = self.min_circularity            # :395
        _static_max_circularity = self.max_circularity            # :396

        # `:398-402`. `invalidNumber` is set by `getNextNumber` alone and this dialog calls
        # none, so the arm is dead in ij1 too — and the message it would show says *"Bins
        # invalid."*, which is a `Histogram` string left behind in a copied method. Kept
        # because the field exists and a later widget could set it.
        if gd.invalid_number:                                     # :398
            IJ.error("Bins invalid.")                             # :399
            self.canceled = True                                  # :400
            return False                                          # :401
        self.show_choice = SHOW_STRING_ORDER[gd.get_next_choice_index()]      # :404
        _static_show_choice = self.show_choice                    # :406
        options = self.options
        for bit in CHECKBOX_BITS:                                 # :407-424
            if gd.get_next_boolean():
                options |= bit
            else:
                options &= ~bit
        self.options = options
        set_static_options(options)                               # :425
        self.options |= SHOW_PROGRESS                             # :426
        if self.options & DISPLAY_SUMMARY:                        # :427
            analyzer_module.set_measurements(                     # :428
                analyzer_module.get_measurements() | measurements_module.AREA)
        # `:429-430`'s `wandMode==FOUR_CONNECTED` arm is unreachable: the only writer is
        # `:304`, which refuses by name above.
        return True                                               # :431

    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """ParticleAnalyzer.run, ParticleAnalyzer.java:269-287 — the per-slice call.

            if (canceled) return;
            slice++;
            if (imp.getStackSize()>1 && processStack) imp.setSlice(slice);
            if (imp.getType()==ImagePlus.COLOR_RGB) { ... }
            if (!analyze(imp, ip)) canceled = true;
            if (slice==imp.getStackSize()) { ... }

        `roi` and `mask` are what `PlugInFilterRunner._prepare_processor` would have set on
        ij1's processor, and they are carried into `analyze` rather than read back off the
        plane — ADR 0007, and `plugin_filter_runner`'s own contract docstring. `snapshot` is
        unread: `NO_CHANGES` is in the flag word so the runner takes none, and this class
        takes its own inside `analyze`.

        Returns `None` on every path, which is the `NO_CHANGES` half of the runner's
        contract: ij1's `run(ip)` is `void` and the net effect on the pixels is nil because
        `analyze:652` resets them.
        """
        if self.canceled:                                         # :270
            return None                                           # :271
        self.slice += 1                                           # :272
        if self.imp.stack_size() > 1 and self.process_stack:      # :273
            # `imp.setSlice(slice)` is the **display** following the scan, not the pixels
            # being chosen: the runner has already handed this call the plane for its slice
            # (`plugin_filter_runner._process_stack`), exactly as ij1's hands `ip`. Re-reading
            # `imp.processor()` here would be a statement ij1 does not make and would couple
            # the analysis to the window's position in the stack.
            self.imp.set_slice(self.slice)                        # :274
        if self.imp.image_type == COLOR_RGB:                      # :275
            _refuse("rgb")                                        # :276-278
        if not self.analyze(self.imp, plane, rect=roi, mask=mask):            # :280
            self.canceled = True                                  # :281
        if restores_selection(self.slice, self.imp.stack_size()):             # :282
            self.imp.update_and_draw()                            # :283
            if self.save_roi is not None:                         # :284
                self.imp.roi = self.save_roi
            if self.process_stack:                                # :285
                self.imp.set_slice(self.save_slice)
        return None

    # ------------------------------------------------------------------ the analysis
    def analyze(self, imp, plane=None, *, rect=None, mask=None):
        """ParticleAnalyzer.analyze, ParticleAnalyzer.java:466-662 — **the scan.**

        ij1's one-argument overload is `analyze(imp, imp.getProcessor())` (`:466-468`) and
        is folded into this signature's default, which is the only `analyze` a script calls.

        The method is one long setup and twelve lines of loop. What the setup decides, in
        the order it decides it:

        * **which table the measurements land in** (`:566-577`) — the module docstring has
          this one, and it is what makes the committed cell nearly silent;
        * **what counts as inside** (`setThresholdLevels`), and the fill colour that counts
          as outside;
        * **what is erased** (`eraseOutsideRoi`), which is everything beyond the selection,
          so that the scan's own bounds test can stay a rectangle;
        * **whether holes are part of a particle** (`floodFill`, `:478`), which is the one
          option whose sense is inverted in the source.

        **`measurements &= ~LIMIT` at `:565` is load-bearing here and not tidiness.** ij1's
        comment is *"ignore 'Limit to Threshold'"* and the reason is that every particle is
        inside the threshold by construction, so the bit would be a no-op — but
        `image_statistics.get_statistics` refuses `LIMIT` by name, so without this statement
        a desktop with that box ticked would turn a running row into a refusal.
        `docs/wayfinder/ij-prefs-fixture.txt:160` is `measurements=19`, which does not carry
        it; the statement is what makes that irrelevant.

        **`:634`'s `done` is the whole-image shortcut and it pairs with
        `FloodFiller.particleAnalyzerFill:140`.** An 8-bit image with a 0-255 threshold is
        one particle covering everything, so ij1 measures the first pixel's trace and then
        suppresses every later one for the rest of the scan rather than re-entering it.

        Returns `False` only on the three error exits (`:506`, `:521`, `:581`), which is
        what `run:280` turns into `canceled`.
        """
        global _static_roi_manager, _static_results_table, _static_summary_table

        if plane is None:                                         # :466-467
            plane = imp.processor()
        if self.imp is None:                                      # :473
            self.imp = imp
        show_results = bool(self.options & SHOW_RESULTS)          # :474
        self.show_results_flag = show_results
        exclude_edge_particles = bool(self.options & EXCLUDE_EDGE_PARTICLES)  # :475
        reset_counter = bool(self.options & CLEAR_WORKSHEET)      # :476
        show_progress = bool(self.options & SHOW_PROGRESS)        # :477
        flood_fill = (self.options & INCLUDE_HOLES) == 0          # :478
        if self.options & RECORD_STARTS:                          # :479-480
            self.record_starts = True
        show_overlay = bool(self.options & OVERLAY)               # :481
        add_to_manager = bool(self.options & ADD_TO_MANAGER)      # :482
        if _static_roi_manager is not None:                       # :483-487
            add_to_manager = True
            self.roi_manager = _static_roi_manager
            _static_roi_manager = None
        self.add_to_manager = add_to_manager
        self.reset_counter = reset_counter
        self.hyperstack = imp.is_hyperstack()                     # :488
        if _static_results_table is not None:                     # :489-493
            self.rt = _static_results_table
            _static_results_table = None
            self.show_results_table = False
        if _static_summary_table is not None:                     # :494-498
            self.summary_table = _static_summary_table
            _static_summary_table = None
            self.show_summary_table = False
        display_summary = bool(self.options & DISPLAY_SUMMARY     # :499
                               or self.options & SHOW_SUMMARY)
        composite_rois = bool(self.options & COMPOSITE_ROIS)      # :500
        self.output_image = None                                  # :501
        # `:502`'s `ip.snapshot()`, and `:652`'s `ip.reset()` is this array going out of
        # scope. The module docstring is the argument that the two are one observable.
        work = np.array(plane.pixels, copy=True)                  # :502
        wip = plane.like(work)
        # `:503`'s `ip.setProgressBar(null)` silences the per-filter bar; PyFiji's progress
        # goes through `IJ.show_progress` alone (`progress_bar.show`), which has no
        # processor-side sink to null out.
        self.redirect_imp = None                                  # :141
        self.redirect_ip = None                                   # :142
        if analyzer_module.is_redirect_image():                   # :504-512
            self.redirect_imp = analyzer_module.get_redirect_image(imp)  # :505
            if self.redirect_imp is None:                         # :506
                return False
            depth = self.redirect_imp.stack_size()                # :507
            if depth > 1 and depth == imp.stack_size():           # :508-510
                from pyfiji.ij1 import image_stack
                self.redirect_ip = image_stack.stack_of(
                    self.redirect_imp).get_processor(imp.current_slice)
            else:                                                 # :511-512
                self.redirect_ip = self.redirect_imp.processor()
        elif imp.image_type == COLOR_RGB:                         # :513
            _refuse("rgb")                                        # :514-518
        if not self.set_threshold_levels(imp, wip):               # :520
            return False                                          # :521
        width = wip.width                                         # :522
        height = wip.height                                       # :523
        if self.in_situ_show and self.show_choice == NOTHING:     # :524
            _refuse("insitu")                                     # :525
        if self.show_choice not in (NOTHING, OVERLAY_OUTLINES, OVERLAY_MASKS):   # :526
            _refuse("show")                                       # :527-559
        self.calibration = (                                      # :561
            self.redirect_imp.calibration
            if self.redirect_imp is not None else imp.calibration
        )
        if self.measurements == 0:                                # :563
            self.measurements = analyzer_module.get_measurements()            # :564
        self.measurements &= ~measurements_module.LIMIT           # :565
        if self.rt is None:                                       # :566
            table = WindowManager.get_frame("Results")            # :567
            if not show_results and table is not None:            # :568
                self.rt = ResultsTable()                          # :569
                if reset_counter:                                 # :570
                    # `:571-573` — `IJ.run("Clear Results")`, `((TextWindow)table).close()`
                    # and then `rt = Analyzer.getResultsTable()`.
                    #
                    # **`text_window.is_text_window` and not `isinstance`**, which is that
                    # function's own ruling: `ij1/` does not import `ui/` (ADR 0009), and
                    # the window this registry holds is built by `text_window.show_listener`
                    # — so an `isinstance` against `ij1.text_window.TextWindow` is **False
                    # for the window the application actually opens**. Written as an
                    # `isinstance` in the first draft and measured false by the test below,
                    # which is the second time this arm has paid for a reading of a name.
                    from pyfiji.ij1 import executer, text_window

                    if text_window.is_text_window(table):          # :570
                        # `IJ.run(String)` is `executer.run` here, which is that static
                        # reduced to its `Executer` call (`IJ.java:325-326`) — imported
                        # inside the method because `executer` imports every command module
                        # at registration and this one is one of them.
                        executer.run("Clear Results")             # :571
                        table.close()                             # :572
                        self.rt = analyzer_module.get_results_table()         # :573
            else:                                                 # :575-576
                self.rt = analyzer_module.get_results_table()
        self.analyzer = analyzer_module.Analyzer(imp, self.measurements, self.rt)   # :578
        if reset_counter and self.slice == 1 and self.rt.size() > 0:          # :579
            if not analyzer_module.reset_counter():               # :580
                return False                                      # :581
        self.beginning_count = analyzer_module.get_counter()      # :583

        if self.r is None:                                        # :588
            self.r = rect if rect is not None else (0, 0, width, height)      # :589
            self.mask = mask                                      # :590
            if display_summary:                                   # :591
                if self.mask is not None:                         # :592
                    self.total_area = image_statistics.get_statistics(
                        wip, measurements_module.AREA, self.calibration,
                        self.r, self.mask).area                   # :593
                else:                                             # :594
                    pw = self.calibration.pixel_width if self.calibration else 1.0
                    ph = self.calibration.pixel_height if self.calibration else 1.0
                    self.total_area = self.r[2] * pw * self.r[3] * ph        # :595
        r = self.r
        min_x, max_x = r[0], r[0] + r[2]                          # :598
        min_y, max_y = r[1], r[1] + r[3]
        if r[2] < width or r[3] < height or self.mask is not None:            # :599
            if not self.erase_outside_roi(work, wip, r, self.mask,            # :600
                                          exclude_edge_particles):
                return False
        inc = max(r[3] // 25, 1)                                  # :604
        # `:606-608`'s `win.running = true` is the Escape key's channel into the loop and
        # `:639-640` reads it back. PyFiji's `ImageWindow` has no `running` flag and
        # `IJ.escape_pressed` is the port's own door, so both ends are named here rather
        # than half-built: with no writer, `canceled` can only be set by `run`.
        # `:609-610`'s `showChoice==ELLIPSES` arm is unreachable — `:526` refused it.
        self.roi_needs_image = bool(                              # :611
            self.measurements & measurements_module.PERIMETER
            or self.measurements & measurements_module.SHAPE_DESCRIPTORS
            or self.measurements & measurements_module.FERET)
        self.particle_count = 0                                   # :612
        wand = Wand(work)                                         # :613
        # `:614`'s `new PolygonFiller()` is inside `polygon_filler.traced_polygon_mask`,
        # which is the three lines of `PolygonRoi` beside it — see that function's docstring
        # on why the pair lives there and not in `roi.py`.
        ff = None
        if flood_fill:                                            # :615
            ipf = np.array(work, copy=True)                       # :616
            # `:617`'s `ipf.setValue(fillColor)` is the colour `particle_analyzer_fill`
            # takes as an argument here; ADR 0007 again.
            ff = FloodFiller(ipf)                                 # :618
        # `:620`'s `roiType` is `Roi.TRACED_ROI` because `Wand.allPoints()` is false —
        # `wand.ALL_POINTS` is the constant and its docstring is the reading.

        done = False                                              # :622
        for y in range(r[1], r[1] + r[3]):                        # :623
            for x in range(r[0], r[0] + r[2]):                    # :625
                value = _scan_value(work, self.image_type, x, y)  # :626-631
                if self.level1 <= value <= self.level2 and not done:          # :632
                    self.analyze_particle(x, y, imp, work, wip, wand, ff,
                                          flood_fill, composite_rois,
                                          exclude_edge_particles, min_x, max_x,
                                          min_y, max_y, add_to_manager, show_overlay,
                                          show_results)           # :633
                    done = (self.level1 == 0.0 and self.level2 == 255.0       # :634
                            and imp.bit_depth() == 8)
            if show_progress and (y % inc) == 0:                  # :637
                IJ.show_progress((y - r[1]) / r[3])               # :638
            if self.canceled:                                     # :641
                macro.abort()                                     # :642
                break                                             # :643
        if show_progress:                                         # :646
            IJ.show_progress(1.0)                                 # :647
        if show_results and self.show_results_table and self.rt.size() > 0:   # :648
            self.rt.update_results()                              # :649
        imp.delete_roi()                                          # :650
        # `:651`'s `ip.resetRoi()` and `:652`'s `ip.reset()` are `work` going out of scope.
        if display_summary:                                       # :653
            self.update_slice_summary()                           # :654
        if self.add_to_manager and self.roi_manager is not None:  # :655
            self.roi_manager.set_edit_mode(imp, True)             # :656
        self.max_particle_count = max(self.particle_count, self.max_particle_count)  # :657
        self.total_count += self.particle_count                   # :658
        if not self.canceled:                                     # :659
            self.show_results(show_results, show_overlay)         # :660
        return True                                               # :661

    def set_threshold_levels(self, imp, plane) -> bool:
        """setThresholdLevels, ParticleAnalyzer.java:808-875 — **what counts as inside, and
        what colour counts as outside.**

        Two arms and the second is the short one. With a threshold set (`:845-862`) the
        levels *are* the threshold and `fillColor` is whichever end of the type's range the
        threshold leaves free — 0 if the lower bound is above it, the maximum if the upper
        bound is below it, and **neither if the threshold spans the whole range**, which
        leaves `fillColor` at 0 and is why a 0-255 threshold on an 8-bit image needs
        `:634`'s shortcut rather than a fill.

        With no threshold (`:819-844`) ij1 guesses, and only for a **binary** image: the
        guard is `histogram[0]+histogram[255]!=pixelCount`, i.e. *every pixel is 0 or 255*.
        Anything else is the error dialog. Which of the two values is the object then
        depends on `Prefs.blackBackground` and the inverted LUT, and `:838-843` logs the
        guess unless the two agree — a line on the Log that is this row's only output for a
        binary image somebody forgot to threshold.

        **The threshold is read off the `ImagePlus` and not off the plane** (ADR 0007 §7,
        and `ij1/image_plus.py` holds the pair), so `ip.getMinThreshold()` is
        `imp.min_threshold` here. The two can only disagree for a stack whose slices carried
        different thresholds, which ij1 cannot represent either: `ImagePlus.setSlice` copies
        the processor's threshold forward.
        """
        t1 = imp.min_threshold                                    # :809
        t2 = imp.max_threshold                                    # :810
        inverted_lut = imp.is_inverted_lut()                      # :811
        if plane.image_type == GRAY16:                            # :813-814
            self.image_type = SHORT
        elif plane.image_type == GRAY32:                          # :815-816
            self.image_type = FLOAT
        else:                                                     # :817-818
            self.image_type = BYTE
        if t1 == NO_THRESHOLD:                                    # :819
            self.no_threshold = True                              # :820
            stats = imp.get_raw_statistics()                      # :821
            if (self.image_type != BYTE                           # :822
                    or stats.histogram[0] + stats.histogram[255] != stats.pixel_count):
                IJ.error("Particle Analyzer",                     # :823-826
                         "A threshold has not been set using the\n"
                         "Image->Adjust->Threshold tool or the \n"
                         "setThreshold(min,max) macro function.")
                self.canceled = True                              # :827
                return False                                      # :828
            self.level1 = 255                                     # :830
            self.level2 = 255                                     # :831
            self.fill_color = 64                                  # :832
            if not prefs.black_background() and not inverted_lut:             # :833
                self.level1 = 0                                   # :834
                self.level2 = 0                                   # :835
                self.fill_color = 192                             # :836
            if not IJ.is_macro():                                 # :838
                black_background = (self.image_type == BYTE and prefs.black_background()
                                    and self.level1 == 255 and self.level1 == self.level2)
                if not black_background:                          # :840
                    suffix = ("" if prefs.black_background()      # :841
                              else ' ("Black background" not set)')
                    IJ.log("ParticleAnalyzer: threshold not set; assumed to be "
                           f"{int(self.level1)}-{int(self.level2)}{suffix}")   # :842
        else:                                                     # :845
            self.level1 = t1                                      # :846
            self.level2 = t2                                      # :847
            if self.image_type == BYTE:                           # :848
                if self.level1 > 0:                               # :849-850
                    self.fill_color = 0
                elif self.level2 < 255:                           # :851-852
                    self.fill_color = 255
            elif self.image_type == SHORT:                        # :853
                if self.level1 > 0:                               # :854-855
                    self.fill_color = 0
                elif self.level2 < 65535:                         # :856-857
                    self.fill_color = 65535
            elif self.image_type == FLOAT:                        # :858-859
                self.fill_color = -3.4028234663852886e38          # -Float.MAX_VALUE
            else:                                                 # :860-861
                return False
        self.image_type2 = self.image_type                        # :863
        if self.redirect_ip is not None:                          # :864-873
            rt_type = self.redirect_ip.image_type
            if rt_type == GRAY16:                                 # :865-866
                self.image_type2 = SHORT
            elif rt_type == GRAY32:                               # :867-868
                self.image_type2 = FLOAT
            elif rt_type == COLOR_RGB:                            # :869-870
                self.image_type2 = RGB
            else:                                                 # :871-872
                self.image_type2 = BYTE
        return True                                               # :874

    def erase_outside_roi(self, work, wip, r, mask, exclude_edge_particles) -> bool:
        """eraseOutsideRoi, ParticleAnalyzer.java:766-806 — **four rectangles and a repair.**

        The four fills (`:796-803`) paint everything outside the selection's bounding box
        with `fillColor`, so the scan loop can stay a plain rectangle walk and the wand can
        never trace out of the region. A non-rectangular selection adds a fifth fill through
        the inverted mask (`:791-795`).

        **The repair above them is the interesting half and it only runs for
        `Exclude on edges`** (`:770-788`): if the image already contains the fill colour
        *inside* the selection, a particle touching it would be indistinguishable from one
        touching the erased border, so ij1 recolours every such pixel to one just outside
        the threshold — `level1-1`, or `level2+1` if that is negative or is the fill colour
        itself, and an error if both are taken. That last case is a real exit, not a
        formality: an 8-bit image thresholded 0-255 has no free value at all.

        Returns `False` on that one error, which `analyze:600` turns into a cancelled run.
        """
        width, height = wip.width, wip.height                     # :767-768
        if exclude_edge_particles and self.exclusion_roi is not None:         # :770
            stats = image_statistics.get_statistics(              # :771
                wip, measurements_module.MIN_MAX, None, r)
            if stats.min <= self.fill_color <= stats.max:         # :772
                replace_color = self.level1 - 1.0                 # :773
                if replace_color < 0.0 or replace_color == self.fill_color:   # :774
                    replace_color = self.level2 + 1.0             # :775
                    max_color = 255 if self.image_type == BYTE else 65535     # :776
                    if replace_color > max_color or replace_color == self.fill_color:  # :777
                        IJ.error("Particle Analyzer",             # :778
                                 "Unable to remove edge particles")
                        return False                              # :779
                box = work[r[1]:r[1] + r[3], r[0]:r[0] + r[2]]    # :782-787
                box[box == self.fill_color] = replace_color
        if mask is not None:                                      # :791-795
            # `mask.duplicate().invert()` then `ip.fill(mask)` — paint the part of the
            # bounding box the shape excludes. The mask is 0/255 and `invert` is
            # `255 - v`, so the test is on what the shape leaves out.
            box = work[r[1]:r[1] + r[3], r[0]:r[0] + r[2]]
            box[np.asarray(mask) == 0] = self.fill_color
        work[:, 0:r[0]] = self.fill_color                         # :796-797
        work[0:r[1], r[0]:r[0] + r[2]] = self.fill_color          # :798-799
        work[r[1] + r[3]:height, r[0]:r[0] + r[2]] = self.fill_color          # :800-801
        work[:, r[0] + r[2]:width] = self.fill_color              # :802-803
        return True                                               # :805

    def analyze_particle(self, x, y, imp, work, wip, wand, ff, flood_fill,
                         composite_rois, exclude_edge_particles, min_x, max_x,
                         min_y, max_y, add_to_manager, show_overlay, show_results):
        """analyzeParticle, ParticleAnalyzer.java:877-946 — **one particle, start to filled.**

        Six steps: trace it, mask it, flood it, measure it, decide whether it counts, and
        paint it out so the scan cannot find it again. The last one is unconditional
        (`:944-945`) and is the only reason the loop terminates in reasonable time.

        **The mask is set only for a particle more than one pixel wide and tall** (`:884`),
        and the `else` is not missing: `ip2.setRoi(r)` at `:890` drops any mask whose size
        differs from the new rectangle (`ImageProcessor.java:877-878`), and a mask is only
        ever set for a box with both sides above 1 — so a 1xN or Nx1 particle always arrives
        at `getStatistics` with no mask and is measured over its whole box, which is the
        particle. The stale-mask reuse that rule exists to prevent is unreachable here, and
        is transcribed as the `None` it always computes to rather than left implicit.

        **The size filter is on `stats.pixelCount` and not on `stats.area`** (`:929`), so it
        counts pixels where the dialog's field is in calibrated units — which is exactly
        what `showDialog:377-378`'s division by `unitSquared` is for, and why `Pixel units`
        changes no comparison here.
        """
        ip2 = self.redirect_ip if self.redirect_ip is not None else wip  # :878
        wand.auto_outline(x, y, self.level1, self.level2)         # :879
        if wand.npoints == 0:                                     # :880
            IJ.log(f"wand error: {x} {y}")                        # :881
            return
        x0, y0, pmask = traced_polygon_mask(wand.xpoints, wand.ypoints, wand.npoints)  # :882
        r = (x0, y0, pmask.shape[1], pmask.shape[0])              # :883
        # `:882` is one statement in ij1 — `Roi roi = new PolygonRoi(…, Roi.TRACED_ROI)` —
        # and two here, because `traced_polygon_mask` above is the mask half of the same
        # constructor. **Built at `:882` rather than at `:933` as of
        # [#621](https://github.com/aseeber/PyFiji/issues/621)**: the Composite ROIs arm
        # fifty lines below *replaces* this object, so a port that built it late had nothing
        # for that arm to replace. Nothing between here and `save_results` reads it.
        roi = Roi(x=r[0], y=r[1], width=r[2], height=r[3], type=TRACED_ROI,
                  xs=tuple(wand.xpoints[:wand.npoints]),
                  ys=tuple(wand.ypoints[:wand.npoints]))          # :882
        mask = None
        if r[2] > 1 and r[3] > 1:                                 # :884
            mask = pmask                                          # :886-887
            if flood_fill:                                        # :888
                ff.particle_analyzer_fill(x, y, self.level1, self.level2,
                                          mask, r, self.fill_color)
        # `:890`'s `ip2.setRoi(r)` and `:891`'s `ip.setValue(fillColor)` are the rectangle
        # and the colour, both parameters here. See the docstring on the mask it clears.
        stats = image_statistics.get_statistics(                  # :892
            ip2, self.measurements, self.calibration, r, mask)
        include = True                                            # :893
        if exclude_edge_particles:                                # :894
            if r[0] == min_x or r[1] == min_y or r[0] + r[2] == max_x or r[1] + r[3] == max_y:
                include = False                                   # :895-896
            if self.exclusion_roi is not None and include:        # :897
                include = self._inside_exclusion_roi(work, wand, r)           # :898-912
        if composite_rois and flood_fill and mask is not None:    # :915
            # `:916`'s `mask.setThreshold(255, 255, NO_LUT_UPDATE)` and `:917`'s
            # `new ThresholdToSelection().convert(mask)` are a write to a processor-level
            # threshold and a read of it back. ADR 0007 keeps the threshold on the
            # `ImagePlus`, so the pair is one call here with the two numbers as arguments —
            # `ij1/threshold_to_selection.py`'s docstring is the account, and `255, 255` is
            # what ij1 types at `:916`.
            roi2 = threshold_to_selection.convert(                # :917
                Plane(mask, GRAY8), 255, 255)
            if roi2 is not None:                                  # :918
                # `roi.getXBase()`/`getYBase()` — the traced roi's own origin, which is the
                # particle's box; the composite was traced over a mask that starts at zero.
                roi2.set_location(shape_roi.x_base(roi), shape_roi.y_base(roi))   # :919
                roi = roi2                                        # :920
        if self.min_circularity > 0.0 or self.max_circularity != 1.0:         # :923
            _refuse("circularity")                                # :924-927
        if self.min_size <= stats.pixel_count <= self.max_size and include:   # :929
            self.particle_count += 1                              # :930
            # `:931-932`'s `roi.setImage(imp)` feeds the three measurements that need the
            # pixels behind the outline; all three are in `analyzer.save_results`' declined
            # word, so the back-reference has no reader. `roi_needs_image` is computed at
            # `:611` and named here.
            stats.xstart = x                                      # :933
            stats.ystart = y
            self.save_results(stats, roi)                         # :934
            if add_to_manager and self.add_to_manager:            # :935
                self.add_to_roi_manager(roi, mask, self.particle_count)  # :936
            # `:937-942` — **ij1 promotes the choice, draws, and puts it back**, and the
            # save/restore is not decoration: `showChoice` is a field read by `drawParticle`
            # and by `showResults`, and leaving it promoted would send `:1113`'s install
            # down the `showChoice==OVERLAY_OUTLINES` arm for a run whose *Show:* was
            # `Nothing`. The two arms differ — the checkbox's reaches `:1113` through
            # `showOverlay` and the choice's through `showChoice` — and they reach the same
            # statement, so the bug would be silent.
            save_show_choice = self.show_choice                   # :937
            if show_overlay and self.show_choice == NOTHING:      # :938
                self.show_choice = OVERLAY_OUTLINES               # :939
            if self.show_choice != NOTHING:                       # :940
                self.draw_particle(roi, self.rt.size(), show_results)         # :941
            self.show_choice = save_show_choice                   # :942
        # `:944-945` — the particle is painted out whether or not it was counted, which is
        # what makes a filtered-out particle cost one trace rather than one per pixel.
        _fill_rect(work, r, mask, self.fill_color)

    def add_to_roi_manager(self, roi, mask, particle_number):
        """`addToRoiManager(Roi, ImageProcessor, int)`, `ParticleAnalyzer.java:981-1008`."""
        from pyfiji.ij1 import roi_manager as rm_module
        from pyfiji.ij1.interpreter import Interpreter

        if self.roi_manager is None:                                # :982
            if macro.get_options() is not None and Interpreter.is_batch_mode():  # :983
                interp = Interpreter.get_instance()
                if interp is not None and getattr(interp, "func", None) is not None:
                    self.roi_manager = getattr(interp.func, "roiManager", None)  # :984
            if self.roi_manager is None:                            # :985
                rm = rm_module.get_instance()
                if rm is None:                                      # :986-988
                    if rm_module.show_listener is not None and not Interpreter.is_batch_mode():
                        from pyfiji.ij1 import executer

                        executer.run("ROI Manager...")              # :988
                        rm = rm_module.get_instance()
                    else:
                        rm = rm_module.get_roi_manager()
                if rm is None:                                      # :990
                    self.add_to_manager = False                     # :991
                    return
                self.roi_manager = rm                               # :992
            if self.reset_counter:                                  # :994
                self.roi_manager.run_command("reset")               # :995
        if self.imp.stack_size() > 1:                               # :997
            n = self.imp.current_slice                              # :998
            if self.hyperstack:                                     # :999
                pos = self.imp.position_from_index(n)               # :1000
                roi.set_position(pos[0], pos[1], pos[2])            # :1001
            else:
                roi.set_position(n)                                 # :1003
        if self.line_width != 1:                                    # :1005
            roi.set_stroke_width(self.line_width)                   # :1006
        self.roi_manager.add_at(self.imp, roi, particle_number)     # :1007

    def _inside_exclusion_roi(self, work, wand, r):
        """`analyzeParticle:897-912` — *"Exclude particle if any point along boundary is not
        contained in roi"*, and the second test in the loop is the one to read.

            if (!exclusionRoi.contains(x2, y2)) {include = false; break;}
            if ((x1==x2 && ip.getPixel(x1,y1-1)==fillColor)
                || (y1==y2 && ip.getPixel(x1-1,y1)==fillColor)) {include = false; break;}

        The first asks whether a vertex is outside the selection. The second asks whether
        the *pixel beside an axis-aligned edge* is already the fill colour — i.e. whether
        this particle is touching something `eraseOutsideRoi` painted, which is a particle
        clipped by the selection's boundary rather than one merely near it. Two different
        questions, and only the second can catch a particle every one of whose vertices is
        inside.

        **ij1 reads the vertices back through `bounds.x + wand.xpoints[i]`** because
        `PolygonRoi`'s traced arm made them relative in place; PyFiji's wand points are
        never shifted (`polygon_filler.traced_polygon_mask` copies), so they are absolute
        already and the addition is dropped rather than reproduced with a subtraction in
        front of it.
        """
        n = wand.npoints
        x1 = wand.xpoints[n - 1]                                  # :900
        y1 = wand.ypoints[n - 1]                                  # :901
        height, width = work.shape
        for i in range(n):                                        # :903
            x2 = wand.xpoints[i]                                  # :904
            y2 = wand.ypoints[i]                                  # :905
            if not self.exclusion_roi.contains(x2, y2):           # :906
                return False                                      # :907
            if ((x1 == x2 and _pixel(work, x1, y1 - 1) == self.fill_color)    # :908
                    or (y1 == y2 and _pixel(work, x1 - 1, y1) == self.fill_color)):
                return False                                      # :909
            x1, y1 = x2, y2                                       # :910
        return True

    def save_results(self, stats, roi) -> None:
        """saveResults, ParticleAnalyzer.java:965-978 — ij1's own *"a method subclasses can
        override"*, and three statements on top of `Analyzer`'s.

            analyzer.saveResults(stats, roi);
            if (maxCircularity>1.0 && rt.columnExists("Circ.") && ...) rt.addValue("Circ.", ...)
            if (recordStarts) { rt.addValue("XStart", ...); rt.addValue("YStart", ...); }
            if (showResultsTable && showResults) rt.addResults();

        The first is `ij1/analyzer.py`'s, built by
        [#508](https://github.com/aseeber/PyFiji/issues/508), and it is where every
        measurement actually lands. The second is the `maxCircularity>1.0` repair — a user
        who asked for circularity above 1 gets the *uncomputed* value written back over the
        clamped one — and it needs `PolygonRoi.getLength`, so it refuses by the same name
        the filter does. The last, `rt.addResults()`, is `ResultsTable.add_results`: one
        unrepainted append per particle, and `analyze:649`'s `update_results` is the
        repaint after the loop.

        **`XStart`/`YStart` are written by heading and every other column by slot**, which
        is the one place this method differs in kind from `Analyzer.saveResults`: they are
        not `ResultsTable`'s thirty-eight defaults, so there is no index to use. They are
        the wand's seed, which is what `doWand(x,y)` in a macro would need to recreate the
        outline — the whole purpose of the checkbox.
        """
        self.analyzer.save_results(stats, roi)                    # :966
        if self.max_circularity > 1.0 and self.rt.column_exists("Circ."):     # :967
            _refuse("circularity")                                # :968-970
        if self.record_starts:                                    # :972
            self.rt.add_value("XStart", stats.xstart)             # :973
            self.rt.add_value("YStart", stats.ystart)             # :974
        if self.show_results_table and self.show_results_flag:    # :976
            self.rt.add_results()                                 # :977

    def update_slice_summary(self) -> None:
        """updateSliceSummary, ParticleAnalyzer.java:664-715."""
        from pyfiji.ij1 import text_window

        slices = self.imp.stack_size()                            # :665
        title = "Summary" if slices == 1 else f"Summary of {self.imp.title}"
        if self.summary_table is None:
            frame = WindowManager.get_frame(title)                # :667, :675
            if frame is not None and text_window.is_text_window(frame):   # :668, :676
                table = frame.get_text_panel().get_results_table()        # :670, :678
                if table is not None:                             # :671, :679
                    self.summary_table = table                    # :672, :680
        if self.summary_table is None:                            # :683
            self.summary_table = ResultsTable()                   # :684
        areas = self.rt.get_column(ResultsTable.AREA)             # :685
        if areas is None:                                         # :686-687
            areas = []
        label = self.imp.title                                    # :688
        if slices > 1:                                            # :689
            if self.process_stack:                                # :690
                label = self.imp.short_slice_label(self.slice)    # :691
            else:                                                 # :692
                label = self.imp.short_slice_label(self.imp.current_slice)    # :693
            label = label if label is not None and label != "" else str(self.slice)   # :694
        self.summary_table.increment_counter()                    # :696
        self.summary_table.add_value("Slice", label)              # :697

        total = 0.0                                               # :699
        start = len(areas) - self.particle_count                  # :700
        if start < 0:                                             # :701
            return                                                # :702
        for i in range(start, len(areas)):                        # :703
            total += areas[i]                                     # :704
        self.summary_table.add_value("Count", self.particle_count)            # :707
        self.summary_table.add_value("Total Area", total)         # :708
        self.summary_table.add_value(
            "Average Size", image_statistics._div(total, float(self.particle_count)))  # :709
        self.summary_table.add_value(
            "%Area", image_statistics._div(total * 100.0, self.total_area))   # :710
        self.add_means(start if len(areas) > 0 else -1)           # :711
        if self.show_summary_table:                               # :713
            self.summary_table.show(title)                        # :714

    def add_means(self, start: int) -> None:
        """addMeans, ParticleAnalyzer.java:717-746."""
        if self.measurements & measurements_module.MEAN:          # :718
            self.add_mean(ResultsTable.MEAN, start)
        if self.measurements & measurements_module.MODE:          # :719
            self.add_mean(ResultsTable.MODE, start)
        if self.measurements & measurements_module.PERIMETER:     # :720-721
            self.add_mean(ResultsTable.PERIMETER, start)
        if self.measurements & measurements_module.ELLIPSE:       # :722-726
            self.add_mean(ResultsTable.MAJOR, start)
            self.add_mean(ResultsTable.MINOR, start)
            self.add_mean(ResultsTable.ANGLE, start)
        if self.measurements & measurements_module.SHAPE_DESCRIPTORS:   # :727-730
            self.add_mean(ResultsTable.CIRCULARITY, start)
            self.add_mean(ResultsTable.SOLIDITY, start)
        if self.measurements & measurements_module.FERET:         # :731-737
            self.add_mean(ResultsTable.FERET, start)
            self.add_mean(ResultsTable.FERET_X, start)
            self.add_mean(ResultsTable.FERET_Y, start)
            self.add_mean(ResultsTable.FERET_ANGLE, start)
            self.add_mean(ResultsTable.MIN_FERET, start)
        if self.measurements & measurements_module.INTEGRATED_DENSITY:  # :738-739
            self.add_mean(ResultsTable.INTEGRATED_DENSITY, start)
        if self.measurements & measurements_module.MEDIAN:        # :740-741
            self.add_mean(ResultsTable.MEDIAN, start)
        if self.measurements & measurements_module.SKEWNESS:      # :742-743
            self.add_mean(ResultsTable.SKEWNESS, start)
        if self.measurements & measurements_module.KURTOSIS:      # :744-745
            self.add_mean(ResultsTable.KURTOSIS, start)

    def add_mean(self, column: int, start: int) -> None:
        """addMean, ParticleAnalyzer.java:748-764."""
        value = math.nan                                          # :749
        if start != -1 and column >= 0:                           # :750-751
            c = self.rt.get_column(column)                        # :751
            if c is not None and start < len(c):                  # :752-757
                limit = image_statistics.FLOAT_MAX
                total = 0.0
                count = 0
                for v in c[start:]:
                    if -limit <= v <= limit:
                        total += v
                        count += 1
                value = image_statistics._div(total, float(count))            # :760
        self.summary_table.add_value(
            ResultsTable.get_default_heading(column), value)      # :763

    def draw_particle(self, roi, count, show_results) -> None:
        """drawParticle, ParticleAnalyzer.java:1012-1021 — the five-way switch on *Show:*.

            case MASKS: drawFilledParticle(drawIP, roi, mask); break;
            case OUTLINES: case BARE_OUTLINES: case OVERLAY_OUTLINES: case OVERLAY_MASKS:
                drawOutline(drawIP, roi, mask, rt.size()); break;
            case ELLIPSES: drawEllipse(drawIP, stats, rt.size()); break;
            case ROI_MASKS: drawRoiFilledParticle(drawIP, roi, mask, rt.size()); break;

        **Two of the seven arms arrive here and five cannot**, so the switch is written as
        the pair it reduces to rather than as a `match` with five unreachable cases.
        `analyze:526` refuses `OUTLINES`, `BARE_OUTLINES`, `ELLIPSES`, `MASKS` and
        `ROI_MASKS` by name before a pixel is scanned — `NOT_TRANSCRIBED["show"]` — so the
        only values `showChoice` can hold by the time a particle is counted are `NOTHING`
        (which `analyzeParticle:940` tests before calling) and the two `OVERLAY_*`.

        **`drawIP`, `stats` and `mask` are all dropped from the signature**, and each for a
        different reason that is checkable rather than assumed. `drawIP` is `null` on every
        path that reaches here: `analyze:526-528` only builds one inside the `!(NOTHING ||
        OVERLAY_OUTLINES || OVERLAY_MASKS)` arm, which is the arm that refuses. `stats` is
        read by `drawEllipse` alone (`:1017`), and `mask` by `drawFilledParticle` and
        `drawRoiFilledParticle` (`:1014`, `:1018`) — three refused arms. A parameter kept
        for a caller that cannot pass it anything but `None` reads as *this port lost it*;
        the docstring is where the three belong.

        `count` is ij1's `rt.size()` at `:1016` — the table is one row longer than it was
        when `saveResults` ran, so `count` is this particle's **one-based** row.

        `show_results` is a **parameter** where ij1 reads the `showResults` field, which is
        this module's standing arrangement (*"every other option is a parameter here"*) and
        not a divergence: `self.show_results_flag` exists only because `save_results` has no
        parameter list to put it in, and this method has one.
        """
        if self.show_choice in (OVERLAY_OUTLINES, OVERLAY_MASKS):             # :1015-1016
            self.draw_outline(roi, count, show_results)

    def draw_outline(self, roi, count, show_results) -> None:
        """drawOutline's overlay arm, ParticleAnalyzer.java:1028-1055.

        Nine statements, and what they build is **not a drawing**: no pixel moves, the
        particle's own traced selection is cloned, coloured and parked on a list, and
        `showResults:1113-1125` hands the list to the image at the end of the scan. The
        method's name is ij1's and is about the other arm.

        **ADR 0007 §6 IS FOLLOWED AND NOT AMENDED, AND THE TREE ALREADY RULED IT**
        =========================================================================
        `:1030-1034` is four statements and only the first has anywhere to go here:

            overlay = new Overlay();
            overlay.drawLabels(true);
            overlay.setLabelFont(new Font("SansSerif", Font.PLAIN, fontSize));
            overlay.setDraggable(false);

        An overlay is a plain `list[Roi]` in this port (ADR 0007 §6), so the other three are
        properties with no field to land in. That is the precedent `gel_analyzer` set at
        [#390](https://github.com/aseeber/PyFiji/issues/390) for the identical trio one
        class over — `updateRoiList:253-255` decorates its lane list with `drawLabels(true)`,
        `setLabelColor(white)` and `drawBackgrounds(true)`, and `gel_analyzer.overlay`'s own
        comment names all three and goes on — and `calibration_bar:120`'s
        `setIsCalibrationBar(false)` is a second worked example of the same shape.
        `overlay.py`'s *"WHAT IS NOT HERE"* already names `drawLabels` and `setLabelFont`.

        **`setDraggable` was not on that list and belongs on it**, which is this landing's
        one addition to the reading rather than a repetition of it: its sole reader in ij1's
        tree is `ImageCanvas.java:660`, and the test there is
        `!o.isSelectable() || !o.isDraggable() || !o.getDrawLabels() || labelRects==null` —
        two of whose other three conjuncts are already-declined properties and the fourth is
        the label-rectangle cache that only `drawLabels` fills. So the flag is unreadable
        here for the same reason the font is, and not for a new one.

        The evidence that the trio is unobservable is the reference's, not the port's:
        `command_survey`'s `img.ovl` records the overlay's **count, index and bounds** and
        nothing about a label, a font or a drag — `gel_analyzer.overlay` says so from the
        other side, and `command-effects.tsv:400`'s cell for `Benchmark` reads the overlay's
        `size()` and each element's statistics for the same reason.

        WHAT THE LIST HOLDS
        ===================
        A **clone** (`:1036`), because the original is still the object `analyzeParticle`
        goes on to fill out of the work image and `Roi.clone` is a field copy. Stroked
        `Color.cyan` and nothing else: `:1038-1039`'s `setStrokeWidth` is behind
        `lineWidth!=1` and `DEFAULT_LINE_WIDTH` is the only width this port can hold, and
        `:1040-1041`'s `setFillColor(getMaskColor(count-1))` is the *Overlay Masks* arm and
        refuses by `NOT_TRANSCRIBED["glasbey"]`.

        `:1049`'s `setName(""+count)` is behind `showResults`, which is the *Display
        results* checkbox — so **an overlay built by a click with that box ticked would have
        named elements and one built without it would not**, and the row that ticks it
        refuses one method earlier at `saveResults:976`. Transcribed anyway, because the
        argument is `count` and getting the off-by-one wrong would be invisible until some
        row reads a name.
        """
        if self.overlay is None:                                  # :1030
            self.overlay = []                                     # :1031, `new Overlay()`
            # `:1032-1034` — drawLabels(true), setLabelFont(SansSerif PLAIN fontSize) and
            # setDraggable(false). Three declined properties; see the docstring.
        roi2 = roi.clone()                                        # :1036
        roi2.stroke_color = CYAN                                  # :1037
        if DEFAULT_LINE_WIDTH != 1:                               # :1038
            roi2.set_stroke_width(DEFAULT_LINE_WIDTH)             # :1039
        if self.show_choice == OVERLAY_MASKS:                     # :1040
            _refuse("glasbey")                                    # :1041
        if self.process_stack or self.imp.stack_size() > 1:       # :1042
            current_slice = self.slice                            # :1043
            if not self.process_stack:                            # :1044
                current_slice = self.imp.current_slice            # :1045
            if self.hyperstack:                                   # :1046
                # `imp.convertIndexToPosition(n)` is spelled `position_from_index` here,
                # which `image_plus.py:2022` carries and `analyzer._save_stack_position`
                # already calls under the same ij1 name. **`stack_labeler` has a second,
                # private transcription of the same five lines** (`_convert_index_to_position`,
                # whose own docstring says it *"moves the day a second class wants it"*);
                # this is that second class, and the two spellings disagree on the one case
                # that method's docstring names — a stack whose dimensions do not multiply
                # out to `getStackSize()`, where ij1's `%dim[4]` wraps and `np.unravel_index`
                # raises. Named here and left to its own ticket rather than merged under a
                # row that cannot reach either: #638's write-up carries it.
                pos = self.imp.position_from_index(current_slice)  # :1047
                roi2.set_position(pos[0], pos[1], pos[2])         # :1048
            else:                                                 # :1049-1050
                roi2.set_position(current_slice)
        if show_results:                                          # :1052
            roi2.name = str(count)                                # :1053
        self.overlay.append(roi2)                                 # :1054

    def show_results(self, show_results, show_overlay) -> None:
        """showResults, ParticleAnalyzer.java:1109-1170 — what is left on screen.

        Three blocks. The first installs the overlay, the second shows the *Show:* image,
        the third either appends to the Results window or, when nothing was found, puts up
        *No particles detected* with the threshold it used.

        **This port used to reach the end of none of them and now reaches the end of the
        first**, which is [#638](https://github.com/aseeber/PyFiji/issues/638) and is the
        whole of what that ticket changed here. With the shipped defaults it still reaches
        none — *Show:* is `Nothing` and the *Overlay* checkbox is clear — so the sentence is
        about what a **ticked box** can now do, not about a click on the row as installed.

        **`Analyzer.firstParticle`/`lastParticle` are set on both arms of `:1149-1158`** and
        are the channel `Analyze ▸ Summarize` and `ij1/roi_manager.py`'s multi-measure read
        to know which rows of the table this run produced. The `else` zeroes them, so a
        stack run leaves no range — which is why summarising after a stack analysis
        summarises the whole table.

        The *No particles detected* arm (`:1159-1169`) is live and is the only message this
        row shows on a successful run: `digits` is 0 unless a level is fractional, and
        `assummed` inserts the word *assumed* when the threshold was guessed. It is
        suppressed for a script (`calledByPlugin`) and for a macro it becomes a Log line
        instead of a dialog — so the arm a reference could record is the Log one.

        **`:1150-1153` is transcribed and not refused, and the distinction is worth the
        paragraph.** It is `IJ.getTextPanel()` and `rt.show("Results")`, both of which this
        port has had since [#493](https://github.com/aseeber/PyFiji/issues/493) — so a
        refusal here would name something built, which is the one thing a named absence may
        not do. ~~It is unreachable anyway, because `showResults` true means
        `saveResults:976` refused one method earlier~~ — reachable now that
        `ResultsTable.add_results` serves `:977`; with *Clear results* ticked
        `beginningCount` is 0 and `:1152` still declines the redraw, so the rows
        `add_results` appended are the window's whole content.
        """
        count = self.rt.size()                                    # :1110
        last_slice = not self.process_stack or self.slice == self.imp.stack_size()   # :1112
        # `:1113-1125` installs the overlay. **Live as of
        # [#638](https://github.com/aseeber/PyFiji/issues/638)**; this block used to be a
        # local `overlay = None` under a comment saying the field could never be written,
        # because `analyzeParticle:937-941` refused before `drawOutline` could build one.
        # `self.overlay` is now that field and the dead branch is the transcription.
        #
        # `last_slice` is computed at `:1112` and **this condition re-spells it** rather
        # than using it — `(!processStack||slice==imp.getStackSize())` is the same
        # expression, typed twice in ij1 one line apart. Reproduced as the repetition it is,
        # because `:1126`'s `else if` reads the variable and a reader checking that the two
        # agree should see both.
        if ((show_overlay or self.show_choice in (OVERLAY_OUTLINES, OVERLAY_MASKS))
                and self.overlay is not None and count > 0
                and (not self.process_stack
                     or self.slice == self.imp.stack_size())):    # :1113
            if self.process_stack:                                # :1114
                self.imp.set_overlay(self.overlay)                # :1115
            else:                                                 # :1116
                overlay0 = self.imp.overlay                       # :1117
                if overlay0 is None or self.imp.stack_size() == 1:            # :1118
                    self.imp.set_overlay(self.overlay)            # :1119
                else:                                             # :1120
                    # `:1121-1122` appends rather than replacing, so a second analysis of
                    # one slice of a stack leaves both runs' outlines on the image. The
                    # `stackSize()==1` arm above is what keeps a re-run on a single plane
                    # from doubling, and the asymmetry is ij1's.
                    for roi2 in self.overlay:                     # :1121
                        overlay0.append(roi2)                     # :1122
                    self.imp.set_overlay(overlay0)                # :1123
        # `:1126-1148`'s `outlines!=null` arm is the *Show:* image and is refused at `:526`.
        if show_results and not self.process_stack:               # :1149
            if self.show_results_table and self.rt.size() > 0:    # :1150
                tp = IJ.get_text_panel()                          # :1151
                if (self.beginning_count > 0 and tp is not None   # :1152
                        and tp.get_line_count() != count):
                    self.rt.show("Results")                       # :1153
            analyzer_module.first_particle = self.beginning_count             # :1155
            analyzer_module.last_particle = analyzer_module.get_counter() - 1  # :1156
        else:                                                     # :1157-1158
            analyzer_module.first_particle = 0
            analyzer_module.last_particle = 0
        if (show_results and self.rt.size() == 0 and not self.called_by_plugin
                and (not self.process_stack
                     or self.slice == self.imp.stack_size())):    # :1159
            digits = 0 if (int(self.level1) == self.level1        # :1160
                           and int(self.level2) == self.level2) else 2
            rng = f"{d2s(self.level1, digits)}-{d2s(self.level2, digits)}"    # :1161
            assumed = "assumed" if self.no_threshold else ""      # :1162
            assumed += "\n" if assumed and not IJ.is_macro() else ""          # :1163
            msg = (f"No particles detected. The {assumed}threshold ({rng}) "  # :1164
                   "may not be correct.")
            if IJ.is_macro():                                     # :1165
                if assumed:                                       # :1166
                    IJ.log(msg)
            else:                                                 # :1167-1168
                IJ.show_message("Particle Analyzer", msg)

    def get_output_image(self):
        """`getOutputImage()`, `:1174-1176` — the *Show:* image, or `None`.

        Always `None` here, because every path that would assign it refuses by name at
        `analyze:526`. Kept rather than dropped because it is the public answer a script
        asks for after `analyze`, and a missing method reads as *this class cannot* where
        the truth is *this option cannot*.
        """
        return self.output_image

    def set_hide_output_image(self, hide) -> None:
        """`setHideOutputImage(boolean)`, `:1179-1181`. The flag's one reader is `:1146`,
        inside the arm `NOT_TRANSCRIBED["show"]` names."""
        self.hide_output_image = hide


def _scan_value(work, image_type, x, y):
    """`analyze:626-631` — the scan's pixel read, and it is **three reads, not one.**

        if (pixels!=null) value = pixels[offset+x]&255;
        else if (imageType==SHORT) value = ip.getPixel(x, y);
        else value = ip.getPixelValue(x, y);

    `pixels` is the live `byte[]` and is null for every type but 8-bit, so the three arms
    are byte, short and *everything else* — which for a `ColorProcessor` is the weighted
    grey `getPixelValue` returns, the RGB arm `analyze:513` refuses by name. The short arm
    is `getPixel`, the **raw** unsigned sample, so a 16-bit image's levels are raw and a
    32-bit image's are the float value. All three are the plain array read here; the
    three-way shape is kept because it is what says the thresholds are uncalibrated.
    """
    if image_type == BYTE:                                        # :626-627
        return int(work[y, x])
    if image_type == SHORT:                                       # :628-629
        return int(work[y, x])
    return float(work[y, x])                                      # :630-631


def _pixel(work, x, y):
    """`ImageProcessor.getPixel(int,int)` — **0 outside the image**, as everywhere else here
    (`flood_filler.FloodFiller.get_pixel`'s docstring is the account). Read by the exclusion
    test alone, which probes one pixel beyond a particle's own boundary and therefore reaches
    off the edge for a particle on it."""
    height, width = work.shape
    if 0 <= x < width and 0 <= y < height:
        return float(work[y, x])
    return 0.0


def _fill_rect(work, r, mask, value):
    """`ip.setRoi(r); ip.fill(mask)` — `analyze`'s and `analyzeParticle`'s paint-out.

    `ImageProcessor.fill(ImageProcessor mask)` is *"fills pixels that are within the roi and
    part of the mask"* and falls back to the whole rectangle for a null mask
    (`ImageProcessor.java:1507-1520`), which is the 1xN particle case `analyze_particle`'s
    docstring settles. A free function because the roi is a parameter on this port and the
    two call sites would otherwise each spell the slice arithmetic.
    """
    box = work[r[1]:r[1] + r[3], r[0]:r[0] + r[2]]
    if mask is None:
        box[:, :] = value
    else:
        box[np.asarray(mask) != 0] = value


def _is_thresholded_rgb(imp):
    """isThresholdedRGB, ParticleAnalyzer.java:434-440 — the RGB guard's second conjunct.

        ImageProcessor mask = (ImageProcessor)imp.getProperty("Mask");
        ... return mask is a ByteProcessor of the image's size ...

    An RGB image is analysable only if something put a binary mask on it as an image
    property, and the only thing that does is `ij.plugin.frame.ColorThresholder`. PyFiji's
    `ij1/color_thresholder.py` refuses every non-RGB image at `:96-98` and has no path that
    sets this property, so the answer here is **False** for every RGB image this
    application can produce — the constant with a citation, which is
    `straightener.py:30-37`'s reading of a test whose subject has no door.
    """
    return False


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: ~~**No `MENU_ROWS` and no `MENU_COMMAND`**~~, ~~and then one of each with an **empty**
#: `BUILT_LABELS`~~ ([#502](https://github.com/aseeber/PyFiji/issues/502)'s *unbuilt arm*).
#: Since [#564](https://github.com/aseeber/PyFiji/issues/564) the label is in `BUILT_LABELS`
#: and the row **runs**: `command_survey.classify_row` reads `executer.is_built`, and what
#: makes that honest rather than a declaration is `tests/test_particle_analyzer.py`, which
#: drives the row on both of ADR 0014's specimens and asserts `command-effects.tsv:348`.
MENU_ROWS = {
    "Analyze Particles...": "",                            # Menus.java:211
}
MENU_COMMAND = ParticleAnalyzer

#: One label and it is built. The tuple stays rather than being dropped because
#: `executer.is_built` falls through to `True` for a label a module does not name, and a
#: silent fallthrough is how #141's eleven rows read as running — see that function.
BUILT_LABELS = ("Analyze Particles...",)
