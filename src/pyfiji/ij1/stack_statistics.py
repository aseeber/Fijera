"""TRANSCRIPTION — ij/plugin/Stack_Statistics.java, the whole class.

One method of forty lines, backing one row: `Image ▸ Stacks ▸ Statistics`. Findings in
`docs/wayfinder/stack-statistics-rows.md`
([#392](https://github.com/aseeber/PyFiji/issues/392)).

THE ROW COST NO ALGORITHM AND ONE `if`
======================================

`ij.process.StackStatistics` — 360 lines, three whole methods, two histogram summers and a
two-pass float scan — has been in this port since
[#358](https://github.com/aseeber/PyFiji/issues/358) built it for
`ij.plugin.ContrastEnhancer`'s *Use stack histogram* box. So the class this row is made of
was already here, already graded against twelve specimens, and this ticket added none of it.

What this row cost instead is **one conjunction**, and the row could not run without it.
`:15` is

    Analyzer.setMeasurements(measurements | Measurements.LIMIT);

and a grep over `ij/` finds no other statement in 1.54p that turns that bit on unasked — the
only two others are `ij.macro.Functions`' `setOption("limit", …)` (`:4739`) and
`:5835`'s `getStatistics` word. The three methods behind the constructor then read the bit
back and spend it on `limitToThreshold && ip.isThreshold()` (`StackStatistics.java:36`,
`:168`, `:250`), so the bit alone decides nothing. `image_statistics._limit_to_threshold`
refused on the bit; the reference's `limit` group measures all four corners of that
conjunction on seven specimens, three of them come back cell for cell identical, and
narrowing the guard to ij1's is what turned this row from a refusal into an answer.

**And the threshold is not an edge case on this path.** `docs/wayfinder/command-effects.tsv:192`
is the cell this row is graded against, and both of its specimens carry one — `thr=51-199` on
the 8-bit stack and `thr=61259-62009` on the 16-bit one. A row that had implemented only the
unthresholded arm would have run, reported a number, and been wrong in the one place anybody
had looked.

THREE DENOMINATORS, AND ONE OF THEM COSTS A SECOND PASS OVER THE STACK
======================================================================

`%Volume` is `longPixelCount*100.0/stackVoxels`, and `stackVoxels` is three different
expressions chosen by the selection (`:27-37`):

    no selection            width * height * stackSize                       :28
    a rectangle             r.width * r.height * stackSize                   :30-31
    any other area          a SECOND StackStatistics, with the LIMIT bit      :33-36
                            explicitly taken back out, for its longPixelCount

So an oval selection measures the whole stack twice, and the second pass exists only to
count the pixels inside the shape without the threshold narrowing them. The numerator keeps
the threshold and the denominator does not, which is what makes the percentage mean *how
much of the selection is in the band*.

**A non-area selection is deleted, and only after it has already been measured.** `:16`
constructs the statistics and `:20-24` is the roi check, in that order — so a line selection
restricts the numerator to its bounding box (`ImageProcessor.java:909-910` gives the
processor `roi.getBounds()` and a null mask) and is then discarded, leaving the denominator
the whole image. The reference records both halves; `docs/wayfinder/stack-statistics-rows.md`
§3 has the arithmetic.

THIS MODULE CARRIES NO LIST OF ABSENCES, AND THAT IS THE CLAIM
==============================================================

Every statement of `run` is below, so there is nothing to name. `salt_and_pepper.py` is the
precedent for a module with no such section, and the shape matters more than the omission:
the heading exists to carry absences, and one that names none is how a sweep over this tree
ends up reading *"nothing is missing"* as a missing thing — `tools/silent_arms.py` counted
this row as exposed on the first draft of this file, which is the tool doing its job.

The last statement is the one a reader will ask about. `rt.show("Results")` reaches
`results_table.show`, which is transcribed to the text panel's edge and no further by its own
ruling — the same boundary `ij.plugin.filter.Analyzer`'s *Summarize* row already ran to
(`analyzer.py:753`). That is `ij/measure/ResultsTable.java`'s absence, carried there and
declared there, and ij1 itself stops at the same place in a JVM with no ImageJ instance.
"""
from __future__ import annotations

from pyfiji.ij1 import analyzer, image_statistics
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.measurements import LIMIT
from pyfiji.ij1.roi import RECTANGLE


class Stack_Statistics:
    """`public class Stack_Statistics implements PlugIn` (`:10`).

    The underscore is ij1's own: a class name with one in it is how ImageJ's plugin loader
    recognises a file-based plugin, and this class keeps the convention even though it ships
    inside `ij.jar`. Spelled as ij1 spells it, because `IJ_Props.txt:163`'s
    `stacks17="Statistics",ij.plugin.Stack_Statistics` is the string a reader will search for.

    **A `PlugIn` and not a `PlugInFilter`**, so `executer` calls `run(arg)` directly: this row
    meets no *Process Stack?* dialog and no `setup` flag word, and it reads the stack itself.
    """

    def run(self, arg):
        """Stack_Statistics.run, Stack_Statistics.java:12-52 — the row, entire.

        The measurement word is saved, widened by one bit, and put back around the one
        statement that reads it (`:14-17`) — twice, when the selection sends the denominator
        through `:33-36`. Transcribed as ij1's four assignments rather than as a context
        manager, because the second pass *clears* the bit rather than restoring the first
        value, and a single save/restore helper would have hidden that.
        """
        imp = IJ.get_image()                                 # :13
        if imp is None:
            # `IJ.getImage()`'s null arm ends ij1's process; `ij.IJ.get_image`'s docstring
            # has the whole account of why PyFiji returns instead. `noImage()` has already
            # shown the dialog, so there is nothing left for this row to say.
            return
        measurements = analyzer.get_measurements()           # :14
        analyzer.set_measurements(measurements | LIMIT)      # :15
        stats = image_statistics.stack_statistics(imp)       # :16
        analyzer.set_measurements(measurements)              # :17
        rt = analyzer.get_results_table()                    # :18
        rt.increment_counter()                               # :19

        roi = imp.roi                                        # :20
        if roi is not None and not roi.is_area():            # :21-24
            imp.delete_roi()
            roi = None
        stack_voxels = 0.0                                   # :25
        images = float(imp.stack_size())                     # :26
        if roi is None:                                      # :27-28
            stack_voxels = imp.width * imp.height * images
        elif roi.type == RECTANGLE:                          # :29-32
            _x, _y, w, h = roi.bounds_rect()
            stack_voxels = w * h * images
        else:                                                # :33-37
            # The second whole pass over the stack, and the bit is **cleared** here rather
            # than restored — so the denominator counts every pixel inside the shape and the
            # numerator counts only the ones inside the threshold band.
            analyzer.set_measurements(measurements & ~LIMIT)
            stats2 = image_statistics.stack_statistics(imp)
            analyzer.set_measurements(measurements)
            stack_voxels = stats2.long_pixel_count

        cal = imp.calibration                                # :38
        units = cal.get_units()                              # :39
        scale = cal.pixel_width * cal.pixel_height * cal.pixel_depth        # :40
        rt.add_value("Voxels", stats.long_pixel_count)       # :41
        # `:42-43` has no braces and the guarded statement is not indented under it, which is
        # ij1's own formatting and not a transcription liberty. One column appears or does
        # not, and its **heading carries the unit** — `getUnits()` is the plural form
        # (`Calibration.java:173-175`), so a `micron` calibration reads `Volume(microns^3)`.
        if scale != 1.0:                                     # :42
            rt.add_value(f"Volume({units}^3)", stats.long_pixel_count * scale)      # :43
        rt.add_value("%Volume", stats.long_pixel_count * 100.0 / stack_voxels)      # :44
        rt.add_value("Mean", stats.mean)                     # :45
        rt.add_value("StdDev", stats.std_dev)                # :46
        rt.add_value("Min", stats.min)                       # :47
        rt.add_value("Max", stats.max)                       # :48
        # **`dmode` and not `mode`**, so the column is a pixel value and not a bin index. The
        # two disagree by a whole bin's width on a 16-bit stack: `image_statistics`' header
        # measures 249 against 60039.87890625 on one image.
        rt.add_value("Mode", stats.dmode)                    # :49
        rt.add_value("Median", stats.median)                 # :50
        rt.show("Results")                                   # :51


# ---------------------------------------------------------------------------
# Row declarations — `executer.ROW_DECLARATIONS`
# ---------------------------------------------------------------------------

#: The one row, from `IJ_Props.txt:163` — `stacks17="Statistics",ij.plugin.Stack_Statistics`.
#: The argument is `""` because the props entry carries none, and `run` ignores its parameter
#: entirely (`:12`, where `arg` is named and never read).
#:
#: No `BUILT_LABELS`: a module with one label has nothing to disambiguate —
#: `salt_and_pepper.py` is the precedent and `tests/test_command_registry.py`'s
#: `_multi_label_modules` is the rule.
MENU_ROWS = {
    "Statistics": "",                                        # IJ_Props.txt:163 stacks17
}

MENU_COMMAND = Stack_Statistics
