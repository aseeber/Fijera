"""TRANSCRIPTION — ij/io/RoiDecoder.java, the selection or overlay saved in a TIFF tag.

The reference is a running Fiji's own read of the team's `single.tif`
(`docs/wayfinder/tiff-reference.tsv`, #28), which carries a rectangular selection in
private tag 50838 and a two-ROI overlay in 50839 — so both halves of this decoder are
asserted against Fiji's numbers rather than against the specification.
`tests/test_roi_decoder.py` is the whole of it.

`RoiDecoder.java` is **603 lines**, not the 700 [ADR 0012] recorded, and this module is
a fraction of that. The size was never the right reason to defer it: most of those lines
build ij1 `Roi` subclasses that decide *appearance*, and what a reopened selection needs
is type and bounds. This transcribes what decides those two and nothing else — a field
that nothing reads and no test pins would be a claim about ij1 that never gets checked.

## Two type numberings, which is the trap

ij1 has two, and they are not the same table:

* the **stored** type, one byte at offset 6, numbered by `RoiDecoder.java:117-118` —
  `polygon=0, rect=1, oval=2, line=3, freeline=4, polyline=5, noRoi=6, freehand=7,
  traced=8, angle=9, point=10`
* the **runtime** type, `Roi.java:51-52`, which lives in `ij1/roi.py` because the canvas
  and `ovlStr` share it — `RECTANGLE=0, OVAL=1, POLYGON=2, FREEROI=3, TRACED_ROI=4,
  LINE=5, POLYLINE=6, FREELINE=7, ANGLE=8, COMPOSITE=9, POINT=10`

Three values collide at the same number with a different meaning (`0`, `2`, `4`), so a
decoder that used one table for both would mislabel a rectangle as a polygon and still
look plausible. The reference's `img.ovl` records the **runtime** number, which is why
`_RUNTIME_TYPE` exists rather than the stored byte being passed through.

`decode` returns `roi.Roi` — the value object ADR 0007 settled on, the one the canvas
draws and `command_survey.overlay_string` serialises. A second Roi type here would be
two spellings of one domain concept, and the reversed field order of the obvious
shorthand (`type` first, since that is what is read first) is exactly how the two would
later be confused.

## What this refuses, and why each one is a wrong answer rather than a missing one

Five subtypes and one option **replace or move** the ROI the type switch just built.
Returning the underlying ROI would be a confident wrong answer — a rectangle where Fiji
draws text — so each raises instead:

* `TEXT` (`:367-368`) — `getTextRoi` hands the header's bounds to `TextRoi`, whose `init`
  calls `updateBounds` (`TextRoi.java:112` and `TextRoi.java:489-504`), and that
  **recomputes width and height from `g.getFontMetrics(font)`**. The bounds in the file
  are discarded. Matching it needs AWT font metrics for the ROI's own font, which is the
  surface `docs/wayfinder/awt-peer-metrics.tsv` measures for dialogs — a different
  ticket, and the reason neither `File ▸ Open Samples` overlay row closes on this one
  (#54).
* `ARROW` (`:257-266`) — `Arrow` extends `Line` but overrides `getBounds`
  (`Arrow.java:290-295`) to return the arrowhead polygon's envelope, so its bounds are
  neither the header's nor the endpoints'.
* `ELLIPSE`, `ROTATED_RECT` (`:321-332`) — both leave the polygon arm early and construct
  from four floats plus an aspect parameter.
* `IMAGE` (`:370-371`) — an embedded image, not a shape.
* a **composite** ROI, `SHAPE_ROI_SIZE > 0` (`:215`, decoded by `:437-459`) — a
  `float[]` of path segments handed to `ShapeRoi`, which reassembles a `java.awt.geom`
  path from them. A second decoder inside this one.
* `SPLINE_FIT` — `fitSpline` moves the coordinates, so the bounds would be the unfitted
  ones. **Gated exactly as ij1 gates it** (`:358` and `:362-363`): `version>=218`, the
  bit set, *and* the ROI a `PolygonRoi`. A stale spline bit on a rect, oval or line is
  ignored by Fiji, so refusing it here would be a false refusal.

`point` decodes: its bounds come from the coordinates like the rest of the polygon
family, and `PointRoi`'s extras (`:307-315`) are display state nothing here reads.
"""

from __future__ import annotations

import struct

from pyfiji.ij1 import image_converter, roi as roi_module
from pyfiji.ij1.roi import (ANGLE, FREELINE, FREEROI, LINE, OVAL, POINT, POLYGON,
                            POLYLINE, RECTANGLE, TRACED_ROI)


class NotTranscribed(image_converter.NotTranscribed):
    """A ROI ij1 decodes and PyFiji has not been taught to.

    A subclass rather than a namesake for the reason `opener.NotTranscribed` records:
    `Executer.run` catches `image_converter.NotTranscribed` by name to report a PyFiji
    shortfall in words rather than as an ij1 exception report
    (`executer.py:142,182`), and a ROI refusal is reachable from a command — every
    `File ▸ Open Samples` row that carries an overlay goes through `decode`.

    Its own class rather than `opener.NotTranscribed` because the dependency runs the
    other way: `opener` calls `decode_and_set_roi`, so importing `opener` here would
    close the cycle. `pgm_reader` made the same choice for the same reason.
    """


# --- RoiDecoder.java:117-118 — the *stored* type, one byte at offset 6. --------------
STORED_POLYGON = 0
STORED_RECT = 1
STORED_OVAL = 2
STORED_LINE = 3
STORED_FREELINE = 4
STORED_POLYLINE = 5
STORED_NO_ROI = 6
STORED_FREEHAND = 7
STORED_TRACED = 8
STORED_ANGLE = 9
STORED_POINT = 10

#: The polygon family: one arm in ij1's switch (`:272`), bounds from the coordinates.
_POLYGON_FAMILY = frozenset({
    STORED_POLYGON, STORED_FREEHAND, STORED_TRACED, STORED_POLYLINE,
    STORED_FREELINE, STORED_ANGLE, STORED_POINT,
})

#: `:317-343` — the stored type's runtime answer inside the polygon arm. `freehand`
#: becoming `FREEROI` is also ij1's `else` fallback at `:342-343`, so it is spelled
#: twice there and once here.
_RUNTIME_TYPE = {
    STORED_POLYGON: POLYGON,
    STORED_FREEHAND: FREEROI,
    STORED_TRACED: TRACED_ROI,
    STORED_POLYLINE: POLYLINE,
    STORED_FREELINE: FREELINE,
    STORED_ANGLE: ANGLE,
    STORED_POINT: POINT,
}

# --- RoiDecoder.java:47-91 — offsets, named as ij1 names them. ----------------------
VERSION_OFFSET = 4
TYPE = 6
TOP = 8
LEFT = 10
BOTTOM = 12
RIGHT = 14
N_COORDINATES = 16
X1, Y1, X2, Y2 = 18, 22, 26, 30
SIZE = 18
STROKE_WIDTH = 34
SHAPE_ROI_SIZE = 36
STROKE_COLOR = 40
FILL_COLOR = 44
SUBTYPE = 48
OPTIONS = 50
POSITION = 56
HEADER2_OFFSET = 60
COORDINATES = 64

#: `RoiEncoder.java:16` — the base the text and shape payloads are read from.
HEADER_SIZE = 64

# header2, relative to HEADER2_OFFSET's value (`:78-91`)
C_POSITION = 4
Z_POSITION = 8
T_POSITION = 12
NAME_OFFSET = 16
NAME_LENGTH = 20
IMAGE_SIZE = 32
FLOAT_STROKE_WIDTH = 36

# --- RoiDecoder.java:93-98 — subtypes. ----------------------------------------------
SUBTYPE_TEXT = 1
SUBTYPE_ARROW = 2
SUBTYPE_ELLIPSE = 3
SUBTYPE_IMAGE = 4
SUBTYPE_ROTATED_RECT = 5

# --- RoiDecoder.java:100-114 — the options bit field. -------------------------------
SPLINE_FIT = 1
SUB_PIXEL_RESOLUTION = 128

#: What each refused subtype is refused *as*, so the message names ij1's own class.
_REFUSED_SUBTYPE = {
    SUBTYPE_TEXT: (
        "TextRoi",
        "its bounds are recomputed from AWT font metrics by TextRoi.updateBounds "
        "(TextRoi.java:489-504), so the ones in the file are discarded",
    ),
    SUBTYPE_ARROW: (
        "Arrow",
        "Arrow.getBounds (Arrow.java:290-295) returns the arrowhead polygon's "
        "envelope, which is neither the header's box nor the endpoints'",
    ),
    SUBTYPE_ELLIPSE: (
        "EllipseRoi",
        "RoiDecoder.java:321-332 leaves the polygon arm early and builds it from "
        "four floats and an aspect ratio",
    ),
    SUBTYPE_ROTATED_RECT: (
        "RotatedRectRoi",
        "RoiDecoder.java:321-332 leaves the polygon arm early and builds it from "
        "four floats and a width",
    ),
    SUBTYPE_IMAGE: (
        "ImageRoi",
        "RoiDecoder.java:370-371 reads an embedded image, not a shape",
    ),
}


# --- RoiDecoder.java:558-587 — the byte readers, big-endian throughout. -------------
def _get_byte(data: bytes, base: int) -> int:
    """`:558-560` — `data[base]&255`, so unsigned."""
    return data[base] & 255


def _get_short(data: bytes, base: int) -> int:
    """`:562-569`, and this one is a genuine ij1 quirk worth keeping intact.

    It reads a **signed** big-endian short, then — if the result is below `-5000` —
    re-reads it as **unsigned**, with ij1's own comment as the only reason:
    `// assume n>32767 and unsigned`. So values in `[-5000, -1]` stay negative and
    anything below that is reinterpreted, which is how a coordinate past 32767
    survives a signed field. The threshold is a guess ij1 made, not a rule from any
    format, and it is transcribed rather than tidied because a tidier version would
    disagree with Fiji on a wide image.
    """
    n = struct.unpack_from(">h", data, base)[0]
    if n < -5000:
        n = struct.unpack_from(">H", data, base)[0]
    return n


def _get_unsigned_short(data: bytes, base: int) -> int:
    """`:571-575`."""
    return struct.unpack_from(">H", data, base)[0]


def _get_int(data: bytes, base: int) -> int:
    """`:577-583` — signed, since ij1 sums shifted bytes into a signed `int`."""
    return struct.unpack_from(">i", data, base)[0]


def _get_float(data: bytes, base: int) -> float:
    """`:585-587` — `Float.intBitsToFloat(getInt(base))`."""
    return struct.unpack_from(">f", data, base)[0]


def _rgb(packed: int) -> tuple[int, int, int] | None:
    """`getStrokeWidthAndColor`, `:425-434` — `new Color(int, hasAlpha)`.

    Zero means unset, which is ij1's own test, and it makes fully-transparent black
    indistinguishable from absent. That is ij1's behaviour: `Roi.getStrokeColor` returns
    null for both, and `roi.Roi.color()` then falls back to the preference.
    """
    if packed == 0:
        return None
    return ((packed >> 16) & 255, (packed >> 8) & 255, packed & 255)


def _roi_name(data: bytes, hdr2: int, fallback: str | None) -> str | None:
    """`:509-523` — UTF-16BE chars out of header2, with three ways to decline.

    `_get_unsigned_short` rather than `_get_short` for the characters: Java's
    `(char)getShort(...)` truncates to 16 unsigned bits, so a code point above 0x7FFF
    survives there and would raise here from a negative `chr`.
    """
    if hdr2 == 0:
        return fallback
    offset = _get_int(data, hdr2 + NAME_OFFSET)
    length = _get_int(data, hdr2 + NAME_LENGTH)
    if offset == 0 or length == 0:
        return fallback
    if offset + length * 2 > len(data):
        return fallback
    return "".join(chr(_get_unsigned_short(data, offset + i * 2)) for i in range(length))


def decode(data: bytes, name: str | None = None) -> roi_module.Roi:
    """`RoiDecoder.getRoi`, `:149-395`.

    Raises `ValueError` where ij1 throws `IOException` — bad magic (`:164-165`) and an
    unrecognised stored type (`:350-351`) — and `NotTranscribed` for the subtypes and
    the option listed in the module docstring. ij1's own `openFromByteArray`
    (`:588-601`) swallows the `IOException` and returns null; nothing here does, because
    a silently absent selection is the gap this module exists to close.
    """
    if len(data) < HEADER_SIZE:
        raise ValueError(f"an ImageJ ROI is at least {HEADER_SIZE} bytes, got {len(data)}")
    # `:164-165` — two bytes, not four. "Iout" is what `RoiEncoder` writes, and ij1
    # checks only `I` and `o`.
    if _get_byte(data, 0) != 73 or _get_byte(data, 1) != 111:
        raise ValueError("This is not an ImageJ ROI")

    version = _get_short(data, VERSION_OFFSET)
    stored_type = _get_byte(data, TYPE)
    subtype = _get_short(data, SUBTYPE)
    top = _get_short(data, TOP)
    left = _get_short(data, LEFT)
    bottom = _get_short(data, BOTTOM)
    right = _get_short(data, RIGHT)
    n = _get_unsigned_short(data, N_COORDINATES)
    if n == 0:                                              # :176-177
        n = _get_int(data, SIZE)
    options = _get_short(data, OPTIONS)
    hdr2 = _get_int(data, HEADER2_OFFSET)
    sub_pixel = bool(options & SUB_PIXEL_RESOLUTION) and version >= 222      # :187

    channel = slice_ = frame = 0
    if hdr2 > 0 and hdr2 + IMAGE_SIZE + 4 <= len(data):                      # :201-211
        channel = _get_int(data, hdr2 + C_POSITION)
        slice_ = _get_int(data, hdr2 + Z_POSITION)
        frame = _get_int(data, hdr2 + T_POSITION)

    if name is not None and name.endswith(".roi"):                          # :213-214
        name = name[: -len(".roi")]

    # `:215-234` — a composite ROI short-circuits the whole switch.
    if _get_int(data, SHAPE_ROI_SIZE) > 0:
        raise NotTranscribed(
            "this ROI is a ShapeRoi: RoiDecoder.getShapeRoi (RoiDecoder.java:437-459) "
            "reads a float array of path segments and hands it to ShapeRoi, which "
            "reassembles a java.awt.geom path from them; PyFiji has not built it"
        )

    if subtype in _REFUSED_SUBTYPE:
        klass, why = _REFUSED_SUBTYPE[subtype]
        raise NotTranscribed(f"this ROI is a {klass}: {why}; PyFiji has not built it")

    out: roi_module.Roi
    if stored_type in (STORED_RECT, STORED_OVAL):                           # :237-251
        # `subPixelRect` (`:193`) would take the four floats at 18..33 instead. No
        # specimen in evidence sets it, so it is a named gap rather than an untested
        # branch: a sub-pixel rect refuses below with the rest of #54's hand-off.
        out = roi_module.Roi(
            left, top, right - left, bottom - top,
            type=RECTANGLE if stored_type == STORED_RECT else OVAL,
        )

    elif stored_type == STORED_LINE:                                        # :252-270
        x1 = _get_float(data, X1)
        y1 = _get_float(data, Y1)
        x2 = _get_float(data, X2)
        y2 = _get_float(data, Y2)
        # `Line`'s bounds are the endpoints' envelope, **not** the header's box, which
        # is why `left`/`top` are not consulted on this arm. `single.tif` has no line,
        # so the test builds one whose header box deliberately disagrees.
        lx, ly = int(min(x1, x2)), int(min(y1, y2))
        out = roi_module.Roi(lx, ly, int(max(x1, x2)) - lx, int(max(y1, y2)) - ly,
                            type=LINE, bounds=(x1, y1, x2, y2))

    elif stored_type in _POLYGON_FAMILY:                                    # :272-348
        if n <= 0:
            # ij1 `break`s with `roi` still null and `:353-354` returns null. Here that
            # is an error rather than a None, so a caller cannot mistake it for
            # "no selection".
            raise ValueError(f"a stored-type-{stored_type} ROI declares {n} coordinates")
        needed = COORDINATES + 4 * n
        if len(data) < needed:
            raise ValueError(
                f"{n} coordinates need {needed} bytes, the ROI has {len(data)}"
            )
        base1 = COORDINATES
        base2 = base1 + 2 * n
        xs, ys = [], []
        for i in range(n):                                                  # :284-291
            xtmp = _get_short(data, base1 + i * 2)
            if xtmp < 0:
                xtmp = 0
            ytmp = _get_short(data, base2 + i * 2)
            if ytmp < 0:
                ytmp = 0
            xs.append(left + xtmp)
            ys.append(top + ytmp)
        # `PolygonRoi.java:570-575` — the bounds are `java.awt.Polygon(xp, yp, n)`'s,
        # the min/max envelope of the points. **Not** the header's box: the header's is
        # what the encoder wrote and the points are what ij1 re-derives, and only the
        # points are what Fiji ends up showing.
        x0, y0 = min(xs), min(ys)
        out = roi_module.Roi(x0, y0, max(xs) - x0, max(ys) - y0,
                            type=_RUNTIME_TYPE[stored_type],
                            xs=tuple(xs), ys=tuple(ys))

    else:
        raise ValueError(f"Unrecognized ROI type: {stored_type}")           # :350-351

    # `:358` and `:362-363` — ij1's gate is version, bit, *and* PolygonRoi. Checked
    # here rather than before the switch so a stale bit on a rect is ignored, as Fiji
    # ignores it.
    if version >= 218 and (options & SPLINE_FIT) and stored_type in _POLYGON_FAMILY:
        raise NotTranscribed(
            "this ROI is spline-fitted: PolygonRoi.fitSpline (RoiDecoder.java:362-363) "
            "moves the coordinates, so the bounds PyFiji would report are the "
            "unfitted ones; PyFiji has not built it"
        )
    if sub_pixel:
        # `:293-301` reads a second, float copy of the coordinates and `:296-297`
        # prefers it. Nothing in evidence sets the bit, so rather than carry an
        # unexercised branch this refuses and says which.
        raise NotTranscribed(
            "this ROI sets SUB_PIXEL_RESOLUTION: RoiDecoder.java:293-301 reads float "
            "coordinates that supersede the integer ones, and no specimen in evidence "
            "sets the bit; PyFiji has not built it"
        )

    out.name = _roi_name(data, hdr2, name)                                  # :355
    if version >= 218:                                                      # :356-361
        out.stroke_color = _rgb(_get_int(data, STROKE_COLOR))
        out.fill_color = _rgb(_get_int(data, FILL_COLOR))
    if channel > 0 or slice_ > 0 or frame > 0:                              # :380-381
        out.channel, out.slice, out.frame = channel, slice_, frame
    return out


def decode_and_set_roi(imp, header) -> None:
    """**Two of ij1's methods, not one**, despite the name borrowed from the first.

    `FileOpener` keeps the two tags apart: `decodeAndSetRoi`
    (`FileOpener.java:308-313`, called from `:169` and `:293`) handles `fi.roi` alone,
    and the overlay goes through a separate `setOverlay` (`:225-241`, called from
    `:170-171`) which also reads each ROI's prototype overlay for label options. They
    are fused here because on this side both are one call to `decode` and a slot to
    put it in, and splitting them would be two functions of one line each.

    What is **not** transcribed from `setOverlay` is that prototype-overlay hand-off
    (`:233-239`): it configures label drawing, and PyFiji draws no overlay labels yet.

    Both tags are optional and either can be present without the other. A ROI whose
    subtype PyFiji refuses propagates — the alternative is a silently missing overlay,
    which is the gap [ADR 0012] recorded and this replaces.
    """
    if header.roi:
        imp.roi = decode(header.roi)                              # :309-310
    if header.overlay:
        imp.overlay = tuple(decode(b) for b in header.overlay)    # :228-240
