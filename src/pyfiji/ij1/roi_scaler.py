"""TRANSCRIPTION — ij/plugin/RoiScaler.java, the static `scale` and nothing else.

171 lines, and the row it backs — `Edit ▸ Selection ▸ Scale...` — is **not built here**:
that row belongs to [#314](https://github.com/aseeber/PyFiji/issues/314)'s ticket, so this
module declares no `MENU_ROWS` and `run`/`showDialog` are absent. What is here is the
public static every other caller uses, and the caller that needed it is
`Overlay.scale(double,double)` — `ij.plugin.Resizer`'s non-crop arm scales the overlay by
the resize factors (`Resizer.java:177`), which is
[#377](https://github.com/aseeber/PyFiji/issues/377)'s row.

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
`scale`'s first three lines dispatch to three private methods, each for a `Roi` subclass
PyFiji does not have: `scaleShape` for a `ShapeRoi` (ADR 0007 declines it), `scaleText` for
a `TextRoi` (`Font.deriveFont`), `scaleImage` for an `ImageRoi` (a processor inside a
selection). Below them, the `LINE` and `POINT` arms build a `Line`/`Arrow`/`PointRoi`, which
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
— which is every factor of 1 and every integer factor on an integer box, the measured case
included — and one that does not raises rather than rounding the outline silently.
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
            "java.awt.geom.AffineTransform over its java.awt.Shape, and ADR 0007 declines "
            "the shape ROI -- PyFiji has no Area arithmetic. Only a COMPOSITE selection "
            "reaches it")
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
