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

WHAT IS REFUSED
===============
Only one arm of `scaleText` (`:144-153`) raises `NotTranscribed` (#18 / ADR 0003), and it
is the font table's arm rather than the method's: `font.deriveFont((float)(size*yscale))`
at `:149` asks for a pixel size, and `src/pyfiji/ij1/font_advances.txt` carries 9..20, 24,
30, 40, 45, 48, 59, 60 and 61. A derived size that is **whole and in that table** scales —
`12 * 1.5 -> 18`, `9 * 2.0 -> 18`, `30 * 0.5 -> 15` — and one that is fractional or absent
refuses naming the size, `16 * 0.5 -> 8` above all, because there is no measured 8.
`scale_shape`, `centered` centroid scaling (`image_statistics.get_statistics`), `LINE` /
`Arrow` / `POINT` scaling, `scale_image`, and non-integral sub-pixel polygon outputs are
transcribed below.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import (float_processor, fonts, image_processor, image_roi, image_statistics,
                        roi as roi_module, shape_roi, text_roi)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.measurements import CENTROID
from pyfiji.ij1.roi import (COMPOSITE, FREEROI, LINE, OVAL, POINT, POLYGON, RECTANGLE,
                            TRACED_ROI)
from pyfiji.ij1.roi_decoder import SUBTYPE_IMAGE, SUBTYPE_TEXT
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


def _scale_shape(roi, xscale: float, yscale: float, centered: bool):
    """`RoiScaler.scaleShape`, `RoiScaler.java:123-142`."""
    rx, ry, rw, rh = roi.bounds_rect()                          # :124
    shape = roi.shape
    if shape is None:
        shape = shape_roi.Path()
        shape.move_to(0.0, 0.0)
        shape.line_to(float(rw), 0.0)
        shape.line_to(float(rw), float(rh))
        shape.line_to(0.0, float(rh))
        shape.close_path()
    new_path = shape_roi.Path(winding=shape.winding)            # :125-131
    tx = 0.0 if centered else float(rx)
    ty = 0.0 if centered else float(ry)
    for seg in shape.segments:
        op = seg[0]
        if op == "Z":
            new_path.close_path()
            continue
        coords = []
        for i in range(1, len(seg), 2):
            coords.append((seg[i] + tx) * xscale)
            coords.append((seg[i + 1] + ty) * yscale)
        if op == "M":
            new_path.move_to(coords[0], coords[1])
        elif op == "L":
            new_path.line_to(coords[0], coords[1])
        elif op == "Q":
            new_path.quad_to(coords[0], coords[1], coords[2], coords[3])
        elif op == "C":
            new_path.curve_to(coords[0], coords[1], coords[2], coords[3], coords[4], coords[5])
    roi2 = shape_roi.new(new_path)                              # :131
    if centered:                                                # :132-136
        xbase = int(rx - (rw * xscale - rw) / 2.0)
        ybase = int(ry - (rh * yscale - rh) / 2.0)
        roi2.set_location(xbase, ybase)
    roi2.copy_attributes(roi)                                   # :137
    if roi.stroke_width != 0:                                   # :138-140
        roi2.set_stroke_width(roi.stroke_width * xscale)
    return roi2


def _scale_text(roi, xscale: float, yscale: float, centered: bool):
    """`RoiScaler.scaleText`, `RoiScaler.java:144-153` — **and `centered` is ignored.**

        Rectangle bounds = roi.getBounds();
        int x = (int)Math.round(bounds.x*xscale);
        int y = (int)Math.round(bounds.y*yscale);
        Font font = roi.getCurrentFont();
        font = font.deriveFont((float)(font.getSize()*yscale));
        Roi roi2 = new TextRoi(x, y, roi.getText(), font);
        roi2.copyAttributes(roi);
        return roi2;

    Seven statements and the third argument is read by none of them, so ticking *Centered*
    on a text selection moves nothing — unlike `scale_shape` one function up, which
    re-centres. Transcribed as written; the parameter stays in the signature because the
    caller at `:58-59` passes it and a reader comparing the three private arms should see
    which one drops it.

    **The box is re-measured and not scaled.** `new TextRoi(x,y,text,font)` is the int
    constructor at `TextRoi.java:71-74`, whose `init` ends in `updateBounds` (`:112`), so
    only the *origin* here is arithmetic over `bounds`: the width and height come back out
    of the derived font's own metrics. The reference says so — a size-12 `"Ab"` at `10,20`
    measures `10,20,16,18` and scaling it by 1.5 gives `15,30,`**`23,26`**, which is the
    size-18 box (`23 = 21 + 2`, `26 = 24 + 2`) and not `16*1.5, 18*1.5`.

    **`yscale` alone derives the font**, so an anisotropic scale stretches the origin and
    not the glyphs: `(10,20)` by `(2.0, 1.5)` lands at `20,30` with the same size-18 box.

    **Justification and angle do not survive, and that is `copyAttributes`' doing.**
    `Roi.java:2021-2027` copies five things — stroke colour, fill colour, stroke width,
    name and group — and `TextRoi`'s `justification` field is initialised to `LEFT`
    at its declaration (`TextRoi.java:31`; `:143`'s `globalJustification` read belongs to
    the *text tool's* constructor, which is not this one). So a `RIGHT`-justified label
    comes back `LEFT`, which the reference confirms (`just=0` on all seven probes) and
    `text_roi.create` already does by construction. `antiAlias` likewise comes from the
    `antialiasedText` static through `init:108`, not from the source ROI.

    Raises `NotTranscribed` when the derived size is fractional or has no row in
    `src/pyfiji/ij1/font_advances.txt`; see the module docstring.
    """
    bx, by, _, _ = roi.bounds_rect()                            # :145
    x = int(math.floor(bx * xscale + 0.5))                      # :146, Math.round == floor(v+0.5)
    y = int(math.floor(by * yscale + 0.5))                      # :147
    family, style, size = roi.text_font if roi.text_font is not None else (
        text_roi.DEFAULT_FAMILY, text_roi.DEFAULT_STYLE, text_roi.DEFAULT_SIZE)   # :148
    derived = float(size) * float(yscale)                       # :149, deriveFont((float)…)
    derived_size = int(math.floor(derived + 0.5))
    if abs(derived - derived_size) > 1e-6 or fonts.advances(derived_size, style, family) is None:
        raise NotTranscribed(
            f"RoiScaler.scaleText:144-153 builds its ij.gui.TextRoi from a java.awt.Font "
            f"derived at "
            f"font.getSize()*yscale = {size}*{yscale} = {derived}, and PyFiji measures "
            f"advances per whole pixel size: src/pyfiji/ij1/font_advances.txt has no row "
            f"for {family} {style} {derived_size}. Java2D grid-fits advances through the "
            f"face's own hinting, so the size cannot be interpolated -- extend the table "
            f"with tools/roi_bounds_reference.js")
    roi2 = text_roi.create(x, y, text_roi.get_text(roi.text or ""),
                           (family, style, derived_size))       # :150
    roi2.copy_attributes(roi)                                   # :151
    return roi2                                                 # :152


def _scale_image(roi, xscale: float, yscale: float, centered: bool):
    """`RoiScaler.scaleImage`, `RoiScaler.java:155-169`."""
    roi2 = image_roi.clone(roi)                                 # :156
    ip2 = image_roi.get_processor(roi2)                         # :157
    new_w = max(int(math.floor(ip2.width * xscale + 0.5)), 1)   # :159
    new_h = max(int(math.floor(ip2.height * yscale + 0.5)), 1)  # :160
    ip2 = image_processor.resize(ip2, new_w, new_h)             # :161
    image_roi.set_processor(roi2, ip2)                          # :162
    bx, by, _, _ = roi2.bounds_rect()                           # :163
    roi2.set_location(int(math.floor(bx * xscale + 0.5)),
                      int(math.floor(by * yscale + 0.5)))       # :164-166
    roi2.copy_attributes(roi)                                   # :167
    return roi2


def scale(roi, xscale: float, yscale: float, centered: bool):
    """`RoiScaler.scale(Roi,double,double,boolean)`, `RoiScaler.java:55-121`."""
    if roi.type == COMPOSITE:                                   # :56-57
        return _scale_shape(roi, xscale, yscale, centered)
    if roi.subtype == SUBTYPE_TEXT:                             # :58-59
        return _scale_text(roi, xscale, yscale, centered)
    if roi.subtype == SUBTYPE_IMAGE:                            # :60-61
        return _scale_image(roi, xscale, yscale, centered)
    kind = roi.type                                             # :63
    if kind == LINE:                                            # :64-73
        x1, y1, x2, y2 = roi_module.line_ends(roi)
        xs = [float(x1), float(x2)]
        ys = [float(y1), float(y2)]
    else:
        xs, ys = roi.float_polygon()                            # :62
    x_centroid = y_centroid = 0.0
    if centered:                                                # :75-89
        bx, by, bw, bh = roi.bounds_rect()
        imp_tmp = IJ.create_image(
            "Untitled", "8-bit black", max(int(bx + bw), 1), max(int(by + bh), 1), 1
        )
        mask = roi_module.get_mask(roi)
        stats = image_statistics.get_statistics(
            imp_tmp.processor(), CENTROID, None, rect=(bx, by, bw, bh), mask=mask
        )
        x_centroid = stats.x_centroid
        y_centroid = stats.y_centroid
        if roi.is_line():                                       # :84-88
            x_centroid = bx + int(math.floor(bw / 2.0 + 0.5))
            y_centroid = by + int(math.floor(bh / 2.0 + 0.5))
    if centered:                                                # :90-98
        xs = [float(float_processor.java_float(math.floor((v - x_centroid) * xscale + x_centroid + 0.5))) for v in xs]
        ys = [float(float_processor.java_float(math.floor((v - y_centroid) * yscale + y_centroid + 0.5))) for v in ys]
    else:
        xs = [float(float_processor.java_float(v * xscale)) for v in xs]
        ys = [float(float_processor.java_float(v * yscale)) for v in ys]
    if kind == LINE:                                            # :100-104
        if roi.is_arrow:
            out = roi_module.make_arrow_roi(
                xs[0], ys[0], xs[1], ys[1],
                style=roi.arrow_style, head_size=roi.head_size,
                stroke_width=roi.stroke_width if roi.stroke_width > 0 else 2.0,
                double_headed=roi.double_headed, outline=roi.outline,
            )
        else:
            out = roi_module.line_roi(xs[0], ys[0], xs[1], ys[1])
    elif kind == POINT:                                         # :105-106
        out = roi_module.make_point_roi(
            xs, ys, point_type=roi.point_type,
            point_size=roi.point_size, show_labels=roi.show_labels,
        )
    else:
        if kind == RECTANGLE:                                   # :108-109
            kind = POLYGON
        if kind == RECTANGLE and len(xs) > 4:                   # :110-111, and unreachable
            kind = FREEROI
        if kind in (OVAL, TRACED_ROI):                          # :112-113
            kind = FREEROI
        integral = all(float(v).is_integer() for v in xs + ys)
        fx, fy, fw, fh = _float_bounds(xs, ys)
        x, y, width, height = roi_module.int_bounds(fx, fy, fw, fh, False)
        pts_x = tuple(int(v) for v in xs) if integral else tuple(xs)
        pts_y = tuple(int(v) for v in ys) if integral else tuple(ys)
        out = roi_module.Roi(int(x), int(y), int(width), int(height), type=kind,
                             xs=pts_x, ys=pts_y,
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
