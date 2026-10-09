"""TRANSCRIPTION — ij/plugin/RoiScaler.java, the row and the static under it.

171 lines, one row — `Edit ▸ Selection ▸ Scale... ` (`IJ_Props.txt:84 selection15`) — and
the static every other caller uses. The static arrived first, for
`Overlay.scale(double,double)`: `ij.plugin.Resizer`'s non-crop arm scales the overlay by
the resize factors (`Resizer.java:177`), which is
[#377](https://github.com/aseeber/PyFiji/issues/377)'s row. The **row** arrived with
[#314](https://github.com/aseeber/PyFiji/issues/314), and this paragraph used to say it
was somebody else's — *"not built here … `run`/`showDialog` are absent"*.

THE ROW IS FOUR STATEMENTS ROUND THE STATIC, AND TWO OF THEM ARM SEPARATE UNDOS
===============================================================================
`docs/wayfinder/command-effects.tsv:115`, identical on both specimens:

    undo=1>8; img.roi=0:32,32,16,16>2:48,48,24,24:a240facb

Two facts in one line. The **8** is `Undo.ROI` (`undo.py`), armed at `:35`; the type going
from 0 to 2 is the rectangle coming back as a polygon, which `scale`'s `:108-109` does
unconditionally and which the docstring below has recorded since #377. Default factors are
1.5 and 1.5 (`:11-12`), so the four corners `(32,32) (48,32) (48,48) (32,48)` become
`(48,48) (72,48) (72,72) (48,72)` — a 24×24 box at 48,48, every vertex integral, which is
the one case this module's sub-pixel guard admits.

**`Undo.ROI` and `Roi.previousRoi` are both armed and they are not the same thing** —
`:35` and `:38`, four lines apart. `undo.py` warns that the two are *"easy to conflate;
#33's own text did"*, and this row is where a reader meets both at once: `Edit ▸ Undo`
reads the first, `Edit ▸ Selection ▸ Restore Selection` reads the second, and the measured
cell can only see the first because `previousRoi` is a static no observable term reads.

**The clone at `:36` is not the one that makes `setPreviousRoi` safe.** `run` clones the
selection and hands the *clone* over; `Roi.setPreviousRoi` then clones again
(`Roi.java:2704`). One of the two copies is redundant and ij1 makes both, because
`RoiEnlarger.run:38` one row away hands over the live selection and relies on the second.
Transcribed as written.

A ROI OF ONE TYPE COMES BACK AS ANOTHER, AND THE REFERENCE MEASURED IT
======================================================================
`:108-109` is two lines with no condition worth speaking of:

    if (type==Roi.RECTANGLE)
        type = Roi.POLYGON;

so **scaling a rectangle returns a polygon**, at the same bounds when the factors are 1.
`docs/wayfinder/command-effects.tsv:160` is where that is visible from outside: the
precondition's overlay is one rectangle at `4,4,8,8` and `Image ▸ Adjust ▸ Size...` records
`img.ovl=1;0:4,4,8,8 > 1;2:4,4,8,8` on **both** specimens — same box, type 0 becoming type
2. `Image ▸ Crop` at `:213` goes through `Overlay.crop` instead and records `> 0`, the
overlay emptied. One measurement, two rows, and the only term that separates them.

THE LINE BELOW IT COMPUTES NOTHING
==================================
    if (type==Roi.RECTANGLE && poly.npoints>4) // rounded rectangle
        type = Roi.FREEROI;

`type` was assigned `POLYGON` one line earlier, so the first half of this `&&` is false for
every input and the rounded-rectangle arm is unreachable. It is not merely redundant — a
rounded rectangle *does* produce more than four points (`Roi.getFloatPolygon` sends it
through `ShapeRoi`), so the author's intent is legible and the ordering defeats it.
Transcribed as written, with `tests/test_resizer.py` pinning that a five-point rectangle
still comes back `POLYGON`, so a reader who "fixes" the order breaks a test rather than a
row.

WHAT IS REFUSED, AND WHY EACH ONE IS A DIFFERENT CLASS
======================================================
`scale`'s first three lines dispatch to three private methods, one per `Roi` subclass, and
**the three refuse for three different reasons now that two of the subclasses exist**:
`scaleShape` for a `ShapeRoi` (the class is built — `ij1/shape_roi.py`, #548 — and the
`java.awt.geom.AffineTransform` it scales the path with is not), `scaleText` for a `TextRoi`
(`Font.deriveFont`), `scaleImage` for an `ImageRoi` (a processor inside a selection). Below
them, the `LINE` and `POINT` arms build a `Line`/`Arrow`/`PointRoi`, which
are constructors and not geometry — a PyFiji `Roi` carries a `type` where ij1 carries a
class, so the geometry is transcribable and the construction is not.

And one refusal that is not about a class: **`centered`**. It needs
`ImageStatistics.getStatistics(ip, CENTROID, null)` over the selection's mask, and
`image_statistics` names the centroid as one of its own absences. `Overlay.scale` passes
`false` (`Overlay.java:348`), so no row PyFiji shows reaches it.

FLOAT VERTICES ARE THE ONE PLACE THIS STOPS SHORT OF ij1
=========================================================
`new PolygonRoi(float[], float[], n, type)` calls `enableSubPixelResolution()` (`:64`), so
**every** ROI ij1 scales holds float vertices. PyFiji's `Roi.xs`/`ys` are integers by
contract and `roi_decoder` already refuses a sub-pixel polygon for that reason (its
`SUB_PIXEL_RESOLUTION` arm). So a scale whose factors leave every vertex integral is built
and one that does not raises rather than rounding the outline silently.

**The rule is about the product and not about the factor, and this paragraph used to name
the factor.** It said the built cases were *"every factor of 1 and every integer factor on
an integer box, the measured case included"*, and the measured case is neither of those:
`Edit ▸ Selection ▸ Scale... ` defaults to **1.5**, and on the precondition's rectangle
that is `32*1.5 = 48` and `48*1.5 = 72`, integral because the outline's coordinates are
even. So the sentence named a sufficient condition and called it the population. The
predicate in the code always asked the vertices; only the prose was narrower than it.
"""
from __future__ import annotations

from pyfiji.ij1 import float_processor, roi as roi_module
from pyfiji.ij1.roi import (COMPOSITE, FREEROI, LINE, OVAL, POINT, POLYGON, RECTANGLE,
                            TRACED_ROI)
from pyfiji.ij1.roi_decoder import SUBTYPE_TEXT
from pyfiji.ij1.shortfall import NotTranscribed

#: `Float.MIN_VALUE`, the smallest **positive** float — and `FloatPolygon.calculateBounds`
#: uses it as the initialiser for its *maxima* (`ij/process/FloatPolygon.java:92-93`). See
#: `_float_bounds`.
FLOAT_MIN_VALUE = 1.4e-45


def _float_bounds(xs, ys):
    """`FloatPolygon.getFloatBounds()`, ij/process/FloatPolygon.java:81-101.

        minX = Float.MAX_VALUE; minY = Float.MAX_VALUE;
        maxX = Float.MIN_VALUE; maxY = Float.MIN_VALUE;
        for (...) { minX = Math.min(minX, x); maxX = Math.max(maxX, x); ... }
        return new Rectangle2D.Double(minX, minY, maxX-minX, maxY-minY);

    **The maxima start at `Float.MIN_VALUE`, which is 1.4e-45 and not the most negative
    float.** `Float.MIN_VALUE` is the smallest positive value; the constant for the other
    end is `-Float.MAX_VALUE`. So a polygon lying entirely at negative coordinates reports a
    box whose far edge is 1.4e-45 — its width becomes the distance from its leftmost point to
    approximately zero, and the shape hangs off the right of its own bounds. Reproduced
    rather than corrected: it is reachable here (a negative `xscale` puts every vertex
    negative) and it is what ij1 would draw.

    A private here rather than a `float_polygon` module because `FloatPolygon` has exactly
    one method PyFiji needs and no other caller; the class it belongs to is named in this
    docstring so a second caller knows where to look.
    """
    min_x = min(xs)                                             # :96, against Float.MAX_VALUE
    min_y = min(ys)
    max_x = max([FLOAT_MIN_VALUE] + list(xs))                   # :92, :97
    max_y = max([FLOAT_MIN_VALUE] + list(ys))
    return min_x, min_y, max_x - min_x, max_y - min_y


def scale(roi, xscale: float, yscale: float, centered: bool):
    """`RoiScaler.scale(Roi,double,double,boolean)`, RoiScaler.java:55-121 — public static.

    Returns a **new** `Roi`; the argument is not touched, which is what lets
    `Overlay.scale` keep the source overlay intact.

    The arithmetic is two multiplications per vertex (`:95-96`), each cast back to `float`:

        poly.xpoints[i] = (float)(poly.xpoints[i]*xscale);

    so the product is computed in `double` and stored in single precision, and the outline is
    scaled **about the origin** rather than about the selection's own box — a rectangle at
    `(4,4,8,8)` scaled by 2 lands at `(8,8,16,16)`, not at `(4,4,16,16)`. That is why
    `Resizer`'s non-crop arm can hand it the raw `newWidth/origWidth` and get an overlay in
    the resized image's coordinates.
    """
    if roi.type == COMPOSITE:                                   # :56-57
        raise NotTranscribed(
            "RoiScaler.scaleShape:123-142 scales a ij.gui.ShapeRoi with a "
            "java.awt.geom.AffineTransform over its java.awt.Shape, and PyFiji has no "
            "general affine transform -- shape_roi.Path.translated is the translate the "
            "constructor needs and nothing else, so a scale would have to invent the "
            "narrowing. The class itself has been built since #548; only a COMPOSITE "
            "selection reaches this")
    if roi.subtype == SUBTYPE_TEXT:                             # :58-59
        raise NotTranscribed(
            "RoiScaler.scaleText:144-153 scales a ij.gui.TextRoi by deriving a new "
            "java.awt.Font at font.getSize()*yscale, and PyFiji has no TextRoi and no "
            "deriveFont -- text_roi carries the box and the string. Only a text selection "
            "reaches it")
    if centered:                                                # :75-89
        raise NotTranscribed(
            "RoiScaler.scale:75-89 scales about the selection's centroid, from "
            "ij.process.ImageStatistics.getStatistics(ip, CENTROID, null) over its mask "
            "-- and image_statistics:477 refuses CENTROID as one of the options nothing "
            "computes. Overlay.scale:348 passes centered=false, so no row PyFiji shows "
            "reaches it")
    if roi.type in (LINE, POINT):                               # :64-73, :100-106
        raise NotTranscribed(
            "RoiScaler.scale:100-106 rebuilds a scaled line as a ij.gui.Line or "
            "ij.gui.Arrow and a scaled point as a ij.gui.PointRoi -- three constructors "
            "where PyFiji's Roi carries a type. Only a line or point selection reaches it")
    xs, ys = roi.float_polygon()                                # :62, and its overrides
    kind = roi.type                                             # :63
    xs = [float(float_processor.java_float(v * xscale)) for v in xs]            # :95
    ys = [float(float_processor.java_float(v * yscale)) for v in ys]            # :96
    if kind == RECTANGLE:                                       # :108-109
        kind = POLYGON
    if kind == RECTANGLE and len(xs) > 4:                       # :110-111, and unreachable
        kind = FREEROI
    if kind in (OVAL, TRACED_ROI):                              # :112-113
        kind = FREEROI
    integral = all(float(v).is_integer() for v in xs + ys)
    if not integral:
        raise NotTranscribed(
            f"PolygonRoi(float[],float[],{len(xs)},{kind}) enables sub-pixel resolution "
            f"(PolygonRoi.java:64), and these factors ({xscale}, {yscale}) leave "
            f"non-integral vertices -- PyFiji's Roi.xs/ys are integer image pixels and "
            f"roi_decoder refuses a sub-pixel polygon for the same reason. An integral "
            f"scale of an integer outline is built")
    # `new PolygonRoi(...)`'s `init2`/`makePolygonRelative` (`PolygonRoi.java:55-69`,
    # `:555-568`): the float bounds are the outline's envelope and `setIntBounds` encloses
    # them. `roi.int_bounds`' line-convention arm is for open lines and points, both of
    # which refused above, so `False` is the whole of the choice here.
    fx, fy, fw, fh = _float_bounds(xs, ys)
    x, y, width, height = roi_module.int_bounds(fx, fy, fw, fh, False)
    out = roi_module.Roi(int(x), int(y), int(width), int(height), type=kind,
                         xs=tuple(int(v) for v in xs), ys=tuple(int(v) for v in ys),
                         # `enableSubPixelResolution()` (`:64`), which sets both fields.
                         sub_pixel=True, bounds=(fx, fy, fw, fh))
    out.copy_attributes(roi)                                    # :116
    width_of_stroke = roi.stroke_width                          # :117
    if width_of_stroke != 0:                                    # :118-119
        out.set_stroke_width(width_of_stroke * xscale)          # `*xscale`, never yscale
    return out                                                  # :120


#: `RoiScaler.defaultXScale` and `defaultYScale` (`:11-12`) — **`private static double`, and
#: that is the whole of this dialog's memory.** Two module globals where ij1 has two statics,
#: the same arrangement `roi.py` uses for the six `Roi Defaults...` writes, and the opposite
#: of `ij.plugin.RoiEnlarger` one row away: that class reads `IJ_Prefs.txt` in an *instance*
#: initialiser, so its number survives a restart and these two do not.
#:
#: They are also the reason `run:28-31` exists: a macro must not move them, or a script that
#: scaled a selection by 3 would leave the next click's dialog offering 3. `IJ.macroRunning`
#: is the gate, and `command-effects.tsv:115` was measured through it — so the reference
#: could not have moved these even if the harness had wanted to.
default_x_scale = 1.5
default_y_scale = 1.5


class RoiScaler:
    """RoiScaler, RoiScaler.java:10-171 — a `PlugIn` over the static above.

    Three fields in ij1 (`:13-15`, `xscale`/`yscale`/`centered`) written by `showDialog` and
    read by `run`, which is the ordinary two-method shape and not a `DialogListener`: this
    dialog has no live behaviour at all, so both readings of the fields happen after OK.
    """

    def __init__(self):
        self.xscale = 0.0                                       # :13
        self.yscale = 0.0                                       # :14
        self.centered = False                                   # :15

    def run(self, arg):
        """RoiScaler.run, RoiScaler.java:17-39 — the row.

        **`if (!IJ.isMacro() && !imp.okToDeleteRoi())` at `:24` is a short-circuit and the
        order is what makes it one.** Under the reference's door `IJ.isMacro()` is true, so
        `okToDeleteRoi` is never asked and the multi-point prompt `image_plus.ok_to_delete_roi`
        raises for cannot be reached from a macro — which is the same conclusion that method's
        own docstring reaches from the other side (*"a command run on an image with no window
        never prompts"*), by a second route. `ij.plugin.RoiEnlarger.run:28` has no such guard
        and asks unconditionally, so the two rows of this submenu disagree about whether a
        scripted scale may discard a point selection.

        `Undo.setup(Undo.ROI, imp)` at `:35` runs **after** the scale and before the
        assignment, so a `scale` that raises leaves the undo slot holding whatever the last
        command put there. That ordering is ij1's and is worth keeping: arming an undo for a
        selection change that then fails would make `Edit ▸ Undo` promise to reverse
        something that never happened.
        """
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.undo import ROI, Undo

        imp = IJ.get_image()                                    # :18
        roi = imp.roi                                           # :19
        if roi is None:                                         # :20
            IJ.error("Scale", "This command requires a selection")   # :21
            return                                              # :22
        if not IJ.is_macro() and not imp.ok_to_delete_roi():     # :24-25
            return
        if not self.show_dialog():                              # :26-27
            return
        if not IJ.macro_running():                              # :28
            global default_x_scale, default_y_scale
            default_x_scale = self.xscale                       # :29
            default_y_scale = self.yscale                       # :30
        roi2 = scale(roi, self.xscale, self.yscale, self.centered)   # :32
        if roi2 is None:                                        # :33-34
            return
        Undo.setup(ROI, imp)                                    # :35
        roi = roi.clone()                                       # :36
        imp.roi = roi2                                          # :37, setRoi
        roi_module.set_previous_roi(roi)                        # :38

    def show_dialog(self):
        """showDialog, RoiScaler.java:41-53 — three widgets and three readers.

            GenericDialog gd = new GenericDialog("Scale Selection");
            gd.addNumericField("X scale factor:", defaultXScale, 2, 4, "");
            gd.addNumericField("Y scale factor:", defaultYScale, 2, 4, "");
            gd.addCheckbox("Centered", false);

        The five-argument `addNumericField` is the one with a units string, and the string is
        `""` — which `ij1/generic_dialog.py`'s own comment calls out as the *bare field*
        branch rather than the units-panel one, so this dialog has two 2-column fields and no
        panel. `2` is the decimal count, so `IJ.d2s(1.5, 2)` puts `"1.50"` in each field and
        `getNextNumber`'s unchanged-text shortcut hands back the stored `1.5` exactly.

        **The checkbox's default is the literal `false`**, which is one of the sixteen
        `addCheckbox` sites in the whole tree that pass a literal rather than an expression
        (`docs/wayfinder/the-macro-fork.md` §3) — so this is a row where the macro arm and
        the click arm *agree*, and `centered` is false under both. That is what lets the
        measured cell grade `scale`'s uncentred arithmetic rather than one arm of a fork: the
        `centered` refusal below is unreachable from this row on any door, not just on the
        reference's.
        """
        from pyfiji.ij1 import generic_dialog

        gd = generic_dialog.GenericDialog("Scale Selection")     # :42
        gd.add_numeric_field("X scale factor:", default_x_scale, 2, 4, "")   # :43
        gd.add_numeric_field("Y scale factor:", default_y_scale, 2, 4, "")   # :44
        gd.add_checkbox("Centered", False)                       # :45
        gd.show_dialog()                                         # :46
        if gd.was_canceled:                                      # :47-48
            return False
        self.xscale = gd.get_next_number()                       # :49
        self.yscale = gd.get_next_number()                       # :50
        self.centered = gd.get_next_boolean()                    # :51
        return True                                              # :52


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers, **with its trailing space**: `IJ_Props.txt:84` is
#: `selection15="Scale... ",ij.plugin.RoiScaler` and the label ij1 draws carries it, which is
#: why `command-effects.tsv:115`'s `label` column does too. A `"Scale..."` here would claim a
#: row Fiji does not have and `command_survey --check`'s first asymmetric assertion is what
#: would say so.
#:
#: **No `BUILT_LABELS`**, which `executer.is_built`'s `label not in rows` fallthrough makes
#: right for a one-label module: the click `command-effects.tsv:115` recorded completes here.
MENU_ROWS = {"Scale... ": ""}                     # IJ_Props.txt:84 selection15
MENU_COMMAND = RoiScaler
