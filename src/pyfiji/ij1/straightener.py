"""TRANSCRIPTION — ij/plugin/Straightener.java, `Edit ▸ Selection ▸ Straighten...`.

260 lines, one row, and **the measured click reaches line 17 of them**. For
[#314](https://github.com/aseeber/PyFiji/issues/314); findings in
`docs/wayfinder/selection-rows.md`.

    Edit ▸ Selection ▸ Straighten...    ij.plugin.Straightener    IJ_Props.txt:90 selection21

THE CELL IS A TYPE GUARD AND AN ABORTED MACRO
==============================================
`docs/wayfinder/command-effects.tsv:121` is `THREW` on both specimens, 54 ms and 46 ms:

    wins=Results>Results|Log
    log=none>Straightener: Line, or rotated rectangle, selection required \n
    threw=java.lang.RuntimeException: Macro canceled

`run:16-19` is the whole of it. ADR 0014's precondition sets a **rectangle**, `isLine()` is
`type>=LINE && type<=ANGLE` (`Roi.java:2311`) and a rectangle is type 0, so the guard fails
and `IJ.error(title, msg)` both logs and aborts — the abort is `Macro.abort()` at
`IJ.java:852`, which is why the observable carries a `threw` as well as a `log`.

**That makes this the third row of this submenu whose cell is an error string**, alongside
`Fit Spline` and `Line to Area`, and all three are `ij.plugin.Selection`'s except this one.
It is #365's and #335's recurring finding once more: a class's line count prices nothing,
because the specimen set decides which of its arms a click can reach. 260 lines of
spline-fitting interpolation, and the row is `roi.is_line()`.

WHY THE ROTATED-RECTANGLE DISJUNCT IS FALSE HERE AND NOT MERELY UNTAKEN
=======================================================================
`:15` is `roi!=null && (roi instanceof RotatedRectRoi)`, and PyFiji has **no
`RotatedRectRoi`** — ADR 0007 §6 draws the rectangle and nothing else. That is not a gap
this row has to name, because the class cannot be constructed here at all: `roi_decoder`
refuses subtype 5 on the way in (`_REFUSED_SUBTYPE`), `roi_encoder` refuses it on the way
out, and no PyFiji gesture makes one. So the disjunct is the constant `False` with a
citation, which is the same reading `ij1/profiler.py:263` and `ij1/duplicator.py:713`
already took of the same `instanceof` in two other classes. Three rows, one absent class,
one answer.

**The arm it guards is one line and it is not straightening.** `:20-23` is
`IJ.run(imp, "Duplicate...", " "); return;` — a rotated rectangle is straightened by
`ij.plugin.Duplicator`, whose `straightenRotatedRect` (`Duplicator.java:152-225`)
`ij1/duplicator.py` has refused by name since #377's ticket. So the two classes' refusals
agree and neither is reached from this row.

WHAT IS BELOW THE GUARD, AND WHERE THE FIRST ABSENCE IS
=======================================================
`imp.lock()` and `WindowManager.getUniqueName` are both built. The first thing that is not
is `ij.gui.PolygonRoi` **as a class**: `straightenLine:136-152` constructs one from a
`FloatPolygon`, then calls `getState`, `exitConstructingMode`, `isSplineFit`,
`removeSplineFit`, `getNCoordinates`, `getLength` and `fitSplineForStraightening` on it —
seven methods of a subclass ADR 0007 replaced with a `type` field on `Roi`, and the last of
them is a cubic spline resample that has no counterpart anywhere in this tree. Below that
the arm still wants `FloatProcessor.putPixelValue` per output pixel.

**It wanted `ImageProcessor.getInterpolatedValue` too until
[#386](https://github.com/aseeber/PyFiji/issues/386)**, which built it for
`ij.plugin.Slicer` — the first row in this tree that needed it. See the clause under
`SPLINE_ABSENT`; nothing about this row moved, because the spline is twelve statements
above the sampling.

Named in `SPLINE_ABSENT` at the arm rather than in `MENU_GAPS` at the row, for
`channel_splitter.SPLIT_GREYS_ABSENT`'s reason: the row is **built** — its measured click
completes, at the guard — so a mechanism name here would put an entry in
`command_survey.MECHANISM_NAMES`' queue with no refused row behind it.

NOT TRANSCRIBED, each named where it is: `straighten`'s composite and RGB arms (`:92-98`)
and `straightenStack` (`:106-120`), all of which reach `straightenLine` underneath;
`rotateLine`/`rotateCompositeLine` (`:204-`), the straight-line special case; and the
display tail at `:77-87` — `CompositeImage`, `getLuts`, `setDisplayMode` — which is
`composite_image`'s and is below all of the above.
"""
from __future__ import annotations

from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `static boolean processStack` (`:10`) — **one static for the whole application**, and the
#: only field this class has. `:28-31` overwrites it from the image rather than from the
#: user: a single-slice image forces it false and a composite forces it true, both *before*
#: the dialog that offers it. So the checkbox at `:39` can only ever be seen on a
#: non-composite stack, and on a composite the user's last answer is discarded silently.
#:
#: Unreachable from the row as it stands — the guard above returns first — and here because
#: it is the class's declaration and because `straightenLine:166` reads it to decide whether
#: to report progress.
process_stack = False

#: What everything below the guard refuses with. See the module docstring for why this is
#: not a `MENU_GAPS` entry.
SPLINE_ABSENT = (
    "ij.gui.PolygonRoi, which Straightener.straightenLine:136-152 constructs from a "
    "FloatPolygon and then drives through getState, exitConstructingMode, isSplineFit, "
    "removeSplineFit, getNCoordinates, getLength and fitSplineForStraightening -- seven "
    "methods of a Roi subclass ADR 0007 replaced with a type field, the last of them a "
    "cubic spline resample no file of this tree holds any part of. Below it the arm wants "
    "FloatProcessor.putPixelValue once per output pixel. Only a line or "
    "rotated-rectangle selection reaches it")
#: **The sentence above used to end on `ImageProcessor.getInterpolatedValue` and
#: [#386](https://github.com/aseeber/PyFiji/issues/386) made that false.**
#: `ij.plugin.Slicer`'s `getLine:629-630` is the first caller in this tree to need the
#: method, so `image_processor.get_interpolated_value` exists now — the whole of
#: `ImageProcessor.java:2005-2027` plus `getInterpolatedEdgeValue`. `tools/claim_audit.py`
#: found this line the day that landed, which is the tool working: a refusal that names a
#: mechanism somebody else has since built is a promise this port no longer owes.
#:
#: **Nothing about this row moved**, and that is why the repair is a clause and not a
#: narrowing. `straightenLine:136-152` is still stopped by `ij.gui.PolygonRoi`'s seven
#: methods twelve statements above the sampling, so the arm is exactly as far from running
#: as it was; what changed is which absence is honest to name at the end of the sentence.
#: `FloatProcessor.putPixelValue` is the next one and has no door here either.


class Straightener:
    """Straightener, Straightener.java:9-260 — a `PlugIn` and seven public methods.

    ij1's class comment is one line — *"This plugin implements the Edit/Selection/Straighten
    command"* — and understates the class: `straighten`, `straightenStack`, the two
    `straightenLine` overloads, `rotateLine` and `straightenRGB` are all public, and
    `ij.plugin.Selection` and the Fiji plugin *Straighten* both call in. The row is the
    smallest of the eight doors.
    """

    def run(self, arg):
        """Straightener.run, Straightener.java:12-88 — **the row, and the guard is all of it.**

            ImagePlus imp = IJ.getImage();
            Roi roi = imp.getRoi();
            boolean rotatedRectangle = roi!=null && (roi instanceof RotatedRectRoi);
            if (roi==null || !(roi.isLine()||rotatedRectangle)) {
                IJ.error("Straightener", "Line, or rotated rectangle, selection required");
                return;
            }

        **`IJ.error` with a title aborts**, which is the second half of the measured cell:
        `ij1/ij.py` transcribes `abortMacro = title!=null` and `Macro.abort()` at `:852`, so
        the `threw=java.lang.RuntimeException: Macro canceled` beside the log line is this
        statement and not a failure of the row. A reader who took the `return` at `:18` for
        the exit would be looking for a `THREW` that never happened.

        **The negation covers both disjuncts and the `roi==null` test in front of it is
        redundant**: `isLine()` on a null would throw, so ij1 needs the first test to
        short-circuit, and `rotatedRectangle` already carries its own null check from `:15`.
        Transcribed as written — the redundancy is what makes the line safe to read in
        either order.
        """
        imp = IJ.get_image()                                     # :13
        roi = imp.roi                                            # :14
        # `:15` — `roi instanceof RotatedRectRoi`, structurally `False` here. See the module
        # docstring: PyFiji has no such class and no door that could produce one.
        rotated_rectangle = False
        if roi is None or not (roi.is_line() or rotated_rectangle):        # :16
            IJ.error("Straightener",                             # :17
                     "Line, or rotated rectangle, selection required")
            return                                               # :18
        if rotated_rectangle:                                    # :20
            # `:21-22` — `IJ.run(imp, "Duplicate...", " ")`, which lands in
            # `ij.plugin.Duplicator`'s own `straightenRotatedRect` refusal. Unreachable,
            # because the flag above is a constant; kept so the two classes' answers about
            # the same absent selection sit in one place each.
            raise NotTranscribed(
                "Straightener.run:21 hands a RotatedRectRoi to ij.plugin.Duplicator, whose "
                "straightenRotatedRect (Duplicator.java:152-225) ij1/duplicator.py already "
                "refuses by name -- and PyFiji has no RotatedRectRoi to hand over")
        raise NotTranscribed(f"PyFiji has no {SPLINE_ABSENT}")   # :24-87


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. **No `BUILT_LABELS`**, which `executer.is_built`'s
#: `label not in rows` fallthrough makes right for a one-label module: the click
#: `command-effects.tsv:121` recorded is the error at `:17` and it completes here — a
#: `THREW` cell is a completed click when the throw is ij1's own `Macro.abort`, which is
#: `channel_splitter`'s reading of the same shape one submenu over.
MENU_ROWS = {"Straighten...": ""}                 # IJ_Props.txt:90 selection21
MENU_COMMAND = Straightener
