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

## Two subtypes whose bounds are not the file's, built in #60

`TEXT` and `ARROW` are the two that **replace** the box the header carries, and both are
now decoded rather than refused. Neither computation lives here — they are ij1 classes in
their own right, and each gets its own module:

* `TEXT` (`:367-368`) — `getTextRoi` hands the header's box to `TextRoi`, whose `init`
  calls `updateBounds`, and that re-measures width and height through
  `g.getFontMetrics(font)`. See `ij1/text_roi.py`.
* `ARROW` (`:257-266`) — `Arrow extends Line` but overrides `getBounds` to return the
  arrowhead polygon's stroked envelope. See `ij1/arrow.py`.

Both report an **inherited** runtime type — `0` for text, `5` for an arrow — so
`command_survey.overlay_string` cannot tell either from plain geometry. That is why #54
read both sample rows off the cell and got both wrong, and the reason
`docs/wayfinder/roi-bounds-overlay.tsv` carries the runtime *class* as its own column.

## What this refuses, and why each one is a wrong answer rather than a missing one

Three subtypes **replace or move** the ROI the type switch just built. Returning the
underlying ROI would be a confident wrong answer — an ellipse where Fiji draws a
rectangle — so each raises instead:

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

## `SUB_PIXEL_RESOLUTION` is set by four of the five text ROIs in evidence

This module used to refuse the bit outright, saying *"no specimen in evidence sets it"*.
That was true of `single.tif` and false of `ImageWithOverlay.tif`, whose four `TextRoi`
all set it — a claim that went stale the moment the specimen that contradicts it was
already committed, and #57's thirty-third caution in a different file.

ij1 splits the bit two ways and the split is what makes the arms tractable:

* `subPixelRect` (`:192`) — `version>=223 && subPixelResolution && (type==rect||oval)`.
  Four **floats** at 18..33 supersede the header's shorts, and `Roi`'s double constructor
  (`Roi.java:183-187`) truncates the origin, ceilings the size and keeps the exact
  rectangle in `bounds`. Built here, because that is the arm the four ROIs take.
* the **polygon** family's float coordinates (`:293-301`) — a second, float copy of every
  vertex. Still refused, still by name: nothing in evidence sets the bit on a polygon, so
  building it would be an unexercised branch.
"""

from __future__ import annotations

import math
import struct

from pyfiji.ij1 import arrow as arrow_module
from pyfiji.ij1 import roi as roi_module, shortfall
from pyfiji.ij1 import text_roi as text_roi_module
from pyfiji.ij1.roi import (ANGLE, FREELINE, FREEROI, LINE, OVAL, POINT, POLYGON,
                            POLYLINE, RECTANGLE, TRACED_ROI)


class NotTranscribed(shortfall.NotTranscribed):
    """A ROI ij1 decodes and PyFiji has not been taught to.

    A subclass rather than a namesake for the reason `opener.NotTranscribed` records:
    `Executer.run` catches `shortfall.NotTranscribed` by name to report a PyFiji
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
#: `:58-61` — the sub-pixel rectangle's four floats. ij1 gives the **same four offsets**
#: two names, because a rect and a line read the bytes differently; spelled twice here for
#: the same reason, so neither arm reads under the other's name.
XD, YD, WIDTHD, HEIGHTD = 18, 22, 26, 30
SIZE = 18
#: `:69` and `:72` — one byte each, and `FLOAT_PARAM`/`POINT_TYPE` (`:70-71`) share the
#: first with a different meaning per subtype.
ARROW_STYLE = 52
ARROW_HEAD_SIZE = 53
#: `:73` — a short at 54, and the field #96 §3 read as zero on all 199 of
#: `_spotf_qc_image.tif`'s ROIs. It is 8; see `roi_encoder` and `docs/wayfinder/roi-encoder.md`.
ROUNDED_RECT_ARC_SIZE = 54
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
OVERLAY_LABEL_COLOR = 24
OVERLAY_FONT_SIZE = 28
#: `:85` — one **byte**, not a short, and the only field ij1 gates on `version>=228`.
GROUP = 30
IMAGE_SIZE = 32
FLOAT_STROKE_WIDTH = 36
ROI_PROPS_OFFSET = 40
ROI_PROPS_LENGTH = 44
COUNTERS_OFFSET = 48

# --- RoiDecoder.java:93-98 — subtypes. ----------------------------------------------
SUBTYPE_TEXT = 1
SUBTYPE_ARROW = 2
SUBTYPE_ELLIPSE = 3
SUBTYPE_IMAGE = 4
SUBTYPE_ROTATED_RECT = 5

# --- RoiDecoder.java:100-114 — the options bit field. -------------------------------
SPLINE_FIT = 1
DOUBLE_HEADED = 2
OUTLINE = 4
OVERLAY_LABELS = 8
OVERLAY_NAMES = 16
OVERLAY_BACKGROUNDS = 32
OVERLAY_BOLD = 64
SUB_PIXEL_RESOLUTION = 128
DRAW_OFFSET = 256
ZERO_TRANSPARENT = 512
SHOW_LABELS = 1024
SCALE_LABELS = 2048
PROMPT_BEFORE_DELETING = 4096
#: `:114` — and its **default when absent is `true`**, not false: `RoiDecoder.java:189-191`
#: seeds `scaleStrokeWidth = true` and only a `version>=228` blob may clear it. So a ROI
#: read out of an older file scales its stroke where the bit would have said not to.
SCALE_STROKE_WIDTH = 8192

#: What each refused subtype is refused *as*, and **what it is waiting on**, which were the
#: same thing for all three until [#519](https://github.com/aseeber/PyFiji/issues/519). Two
#: still name ij1's own class because PyFiji has neither; the third names a *call*, because
#: the class arrived and the call did not. So the first element is a subject and no longer
#: always a class name, and the sentence below reads `"this ROI is {subject}"` with the
#: article inside it rather than `"is a {klass}"` — one word of template moved so that an
#: entry can say something a bare class name cannot.
_REFUSED_SUBTYPE = {
    SUBTYPE_ELLIPSE: (
        "an EllipseRoi, which PyFiji has not built",
        "RoiDecoder.java:321-332 leaves the polygon arm early and builds it from "
        "four floats and an aspect ratio",
    ),
    SUBTYPE_ROTATED_RECT: (
        "a RotatedRectRoi, which PyFiji has not built",
        "RoiDecoder.java:321-332 leaves the polygon arm early and builds it from "
        "four floats and a width",
    ),
    # ~~`ImageRoi`, "reads an embedded image, not a shape"~~ — **re-filed by
    # [#519](https://github.com/aseeber/PyFiji/issues/519), which built the class.** A
    # refusal naming a class the port has is a claim the code has retired
    # (`tools/claim_audit.py`'s rule), and `ij1/image_roi.py` is that class now.
    #
    # What stops the decode is one call further in, and it is **not** Java object
    # serialisation as the method name suggests: `getImageRoi` (`:494-507`) hands the
    # blob's `imageSize` bytes to `new Opener().deserialize(bytes)`, and
    # `Opener.java:1081-1096` wraps them in a `ByteArrayInputStream`, builds a
    # `TiffDecoder` over it and calls `getTiffInfo`, then opens `info[0]` through
    # `FileOpener` — which #510 built. So the embedded image is a **TIFF in a byte array**
    # and the gap is `TiffDecoder.getTiffInfo`, `command_survey.MECHANISM_NAMES`' own entry
    # and [#518](https://github.com/aseeber/PyFiji/issues/518)(d)'s row.
    #
    # Named for `Opener.deserialize` and not for `TiffDecoder.getTiffInfo` because that is
    # the call *this* method makes; the row one notch up is where the decoder lives, which
    # is `ij1/file_opener.py`'s own re-filing shape from #510.
    SUBTYPE_IMAGE: (
        "an ImageRoi, which PyFiji has built and cannot fill from a blob",
        "RoiDecoder.getImageRoi (RoiDecoder.java:494-507) hands the embedded bytes to "
        "Opener.deserialize (Opener.java:1081-1096), which is a TiffDecoder over a "
        "ByteArrayInputStream and not Java serialisation -- so the pixels want "
        "TiffDecoder.getTiffInfo, which ij1/opener.py has no writer for",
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

    The character loop is `_utf16`, which `getTextRoi` needs for the same reason — ij1
    spells `(char)getShort(...)` twice and so did a first draft of this module.
    """
    if hdr2 == 0:
        return fallback
    offset = _get_int(data, hdr2 + NAME_OFFSET)
    length = _get_int(data, hdr2 + NAME_LENGTH)
    if offset == 0 or length == 0:
        return fallback
    if offset + length * 2 > len(data):
        return fallback
    return _utf16(data, offset, length)


def is_sub_pixel_rect(version: int, sub_pixel: bool, stored_type: int) -> bool:
    """`RoiDecoder.java:192`, its own line:

        boolean subPixelRect = version>=223 && subPixelResolution && (type==rect||type==oval);

    A **named function** rather than an inline conjunction, because two of the three terms
    are inert at PyFiji's call site and a mutation removing either one survives the whole
    suite. Every specimen in evidence is version 226, so the `>=223` never bites; and the
    only consumer of the answer is the rect/oval arm, so the type test is redundant *there*
    while being what stops `subPixelResolution` meaning something else on the polygon arm.
    Named, it can be driven directly — which is #57's sixteenth-caution fix applied again,
    and the same shape as `image_window.cascade_base` taking a width.
    """
    return version >= 223 and sub_pixel and stored_type in (STORED_RECT, STORED_OVAL)


def _stroke_width(data: bytes, hdr2: int, default: float) -> float:
    """`getStrokeWidthAndColor`'s width half, `:412-424`.

        double strokeWidth = getShort(STROKE_WIDTH);
        if (hdr2Offset>0) {
            double strokeWidthD = getFloat(hdr2Offset+FLOAT_STROKE_WIDTH);
            if (strokeWidthD>0.0) strokeWidth = strokeWidthD;
        }
        if (strokeWidth>0.0) { ... roi.setStrokeWidth(strokeWidth); ... }

    Three-way, and the last arm is the one a transcription is likely to drop: a width of
    **zero leaves the ROI's own** — `setStrokeWidth` is never called, so an `Arrow` keeps
    the `2` its constructor set (`Arrow.java:38`) rather than becoming zero-width. Hence
    the required `default`: there is no sensible fallback for a caller that has not said
    what the object would have kept.

    `setStrokeWidth(double)` casts to `float` (`Roi.java:2092-2094`), and **no cast is
    applied here** because neither source can lose anything to it: a `short` is exact in
    float32 for its whole range, and `_get_float` has already read a float32. Written down
    rather than left implicit, so a later `strokeWidth * something` on this line is a
    change somebody has to notice.
    """
    width = float(_get_short(data, STROKE_WIDTH))
    if hdr2 > 0 and hdr2 + FLOAT_STROKE_WIDTH + 4 <= len(data):
        wide = _get_float(data, hdr2 + FLOAT_STROKE_WIDTH)
        if wide > 0.0:
            width = wide
    return width if width > 0.0 else default


def _text_roi(data, base, version, name, hdr2, options, position,
              channel, slice_, frame):
    """`RoiDecoder.getTextRoi`, `:461-492` — the payload, then `TextRoi`'s own remeasure.

    The payload starts at `RoiEncoder.HEADER_SIZE`, **not** at `COORDINATES`, and the two
    are the same 64 by coincidence of the format rather than by definition; ij1 spells it
    `hdrSize` here and `COORDINATES` on the polygon arm, so both names are kept.

        int size = getInt(hdrSize);
        int styleAndJustification = getInt(hdrSize+4);
        int style = styleAndJustification&255;
        int justification = (styleAndJustification>>8) & 3;
        int nameLength = getInt(hdrSize+8);
        int textLength = getInt(hdrSize+12);

    The font *name* is a UTF-16BE run of `nameLength` chars, then the text is a second run
    of `textLength` — so the text's offset depends on the name's length and nothing else.
    `drawStringMode` (bit 1024) and `angle` (`version>=225`) change no bound; `angle` is
    `0.0` on all five ROIs in evidence and a non-zero one rotates the *drawing* through
    `TextRoi.draw`'s transform, leaving `updateBounds` alone. It is read below anyway since
    [#636](https://github.com/aseeber/PyFiji/issues/636) — `text_roi.draw_text` refuses a
    rotation by name, and it can only do that if the number survived the decode.
    `drawStringMode` is still read by ij1 alone: its one reader is `TextRoi.drawPixels`
    (`:213-230`), which `roi.draw_pixels` refuses whole.

    ij1 builds the `Font` from the payload's own name/style/size with no fallback
    (`:479`), so an unmeasured face reaches `text_roi.update_bounds` and refuses by name
    there rather than being silently substituted.
    """
    hdr = HEADER_SIZE
    size = _get_int(data, hdr)
    style_and_justification = _get_int(data, hdr + 4)
    style = style_and_justification & 255
    justification = (style_and_justification >> 8) & 3
    name_length = _get_int(data, hdr + 8)
    text_length = _get_int(data, hdr + 12)
    font_name = _utf16(data, hdr + 16, name_length)
    text = _utf16(data, hdr + 16 + name_length * 2, text_length)

    # `:480-484` — **two constructors, and they are value-equal through `updateBounds`.**
    #
    #     if (roi.subPixelResolution()) {
    #         Rectangle2D fb = roi.getFloatBounds();
    #         roi2 = new TextRoi(fb.getX(), fb.getY(), fb.getWidth(), fb.getHeight(), …);
    #     } else
    #         roi2 = new TextRoi(r.x, r.y, r.width, r.height, …);
    #
    # Four of `ImageWithOverlay.tif`'s five text ROIs take the first. The **integer** box is
    # passed here anyway, and that is a claim rather than a shortcut: `Roi(double,…)`
    # (`Roi.java:183-187`) derives its ints as exactly `(int)x` and `(int)ceil(width)`, which
    # is what `roi_decoder` already stored in `base`, and `updateBounds` reads nothing else —
    # it truncates the origin and re-measures the size. So the float rectangle survives only
    # into `bounds`, which `getFloatBounds` reports and no reference in the tree reads.
    #
    # A branch was written first, and both of its arms gave the same answer for every input:
    # a mutation collapsing it survived the suite, because it *is* equivalent. Named as the
    # equivalence rather than kept as a choice.
    #
    # The **whole box** goes in, not just the origin: `updateBounds` reads the width back as
    # `oldWidth` for its justification arms.
    fx, fy, fw, fh = base.x, base.y, base.width, base.height
    # `:485` — `roi2.setBounds` is not called; the constructor's `init` already ran
    # `updateBounds`, and `setJustification` (`:487`) runs it a second time. Idempotent,
    # so one call here is the same answer; see `text_roi.update_bounds`.
    box = text_roi_module.update_bounds(
        fx, fy, fw, fh, text, size,
        style=_FONT_STYLE.get(style, _FONT_STYLE[0]),
        family=font_name,
        justification=justification,
    )
    # `subtype` is kept because the runtime type is **inherited**: a `TextRoi` reports
    # `RECTANGLE` and nothing else here distinguishes it from a plain box. Without the
    # mark, `roi_encoder` would re-encode this as a rectangle and silently drop the
    # font, the text and the justification — a confident wrong answer of exactly the
    # kind this module refuses to give. With it, the encoder refuses by name.
    #
    # **The four values above are now stored and not only consumed**
    # ([#636](https://github.com/aseeber/PyFiji/issues/636)). `TextRoi.drawText:309-321`
    # reads the text, the font and the justification a *second* time, at draw time, to put
    # each line inside the box this read decided — so a decoded `CENTER` label drawn from a
    # Roi that kept the box and dropped the justification would have come out flush left
    # inside a correctly centred box. They had nowhere to live until #378 added
    # `Roi.text`/`text_font` for `ScaleBar` and this call was not revisited; `roi_encoder`
    # still refuses the subtype by name, so nothing round-trips on the strength of them.
    #
    # **`angle` is read here for the first time** (`:477`), and it is read because storing
    # the other three without it is the one combination that draws a *wrong* picture rather
    # than refusing: `drawText:295-300` rotates by it, `text_roi.draw_text` refuses a
    # non-zero one by name, and a Roi that kept the text and dropped the angle would have
    # come out of `flatten` axis-aligned and digest-clean. `setAngle` (`TextRoi.java:704-708`)
    # also forces `antiAlias` on, which is why the flag below is an `or` and not the static.
    angle = 0.0
    if version >= 225:                                          # :477
        angle = _get_float(data, hdr + 16 + name_length * 2 + text_length * 2)
    out = roi_module.Roi(*box, type=RECTANGLE, subtype=SUBTYPE_TEXT,
                         text=text,                             # :478, theText
                         text_font=(font_name, _FONT_STYLE.get(style, _FONT_STYLE[0]), size),
                         justification=justification,           # :488, setJustification
                         angle=angle,                           # :490, setAngle
                         # `:108` copies the static; `setAngle:706-707` then forces it on.
                         anti_alias=(text_roi_module.is_antialiased() or angle != 0.0))
    out.name = _roi_name(data, hdr2, name)
    if version >= 218:
        out.stroke_color = _rgb(_get_int(data, STROKE_COLOR))
        out.fill_color = _rgb(_get_int(data, FILL_COLOR))
    _finish(data, out, version, options, hdr2, position, channel, slice_, frame)
    return out


#: `java.awt.Font`'s style bits, which is what the payload's low byte carries. Only PLAIN
#: and BOLD are measured; ITALIC and BOLD|ITALIC reach `text_roi`'s refusal by name
#: through `fonts.advances` having no row for them.
_FONT_STYLE = {0: "PLAIN", 1: "BOLD", 2: "ITALIC", 3: "BOLDITALIC"}


def _utf16(data: bytes, base: int, length: int) -> str:
    """`(char)getShort(...)` per character, `:472-475`.

    `_get_unsigned_short` rather than `_get_short` for the same reason `_roi_name` uses
    it: Java's `(char)` truncates to 16 unsigned bits, so a code point above 0x7FFF
    survives there and would raise here from a negative `chr`.
    """
    return "".join(chr(_get_unsigned_short(data, base + i * 2)) for i in range(length))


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
    position = _get_int(data, POSITION)                                      # :379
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
        subject, why = _REFUSED_SUBTYPE[subtype]
        raise NotTranscribed(f"this ROI is {subject}: {why}")

    sub_pixel_rect = is_sub_pixel_rect(version, sub_pixel, stored_type)

    out: roi_module.Roi
    if stored_type in (STORED_RECT, STORED_OVAL):                           # :237-251
        if sub_pixel_rect:                                                  # :193-199
            xd = _get_float(data, XD)
            yd = _get_float(data, YD)
            wd = _get_float(data, WIDTHD)
            hd = _get_float(data, HEIGHTD)
            # `Roi(double, double, double, double)`, `Roi.java:183-187`: the ints
            # truncate/ceiling and `bounds` keeps the exact rectangle. `Roi.getBounds`
            # returns the ints, so those are what `ovlStr` reports.
            out = roi_module.Roi(
                int(xd), int(yd), math.ceil(wd), math.ceil(hd),
                type=RECTANGLE if stored_type == STORED_RECT else OVAL,
                bounds=(xd, yd, wd, hd), sub_pixel=True,
            )
        else:
            out = roi_module.Roi(
                left, top, right - left, bottom - top,
                type=RECTANGLE if stored_type == STORED_RECT else OVAL,
            )
        if stored_type == STORED_RECT:                                      # :242-244
            # **Only the rect arm reads it, and only when positive** — an oval carrying
            # a stale arc size keeps zero, exactly as ij1 leaves it.
            arc_size = _get_short(data, ROUNDED_RECT_ARC_SIZE)
            if arc_size > 0:
                out.corner_diameter = arc_size
        if subtype == SUBTYPE_TEXT:                                         # :367-368
            return _text_roi(data, out, version, name, hdr2, options, position,
                             channel, slice_, frame)

    elif stored_type == STORED_LINE:                                        # :252-270
        x1 = _get_float(data, X1)
        y1 = _get_float(data, Y1)
        x2 = _get_float(data, X2)
        y2 = _get_float(data, Y2)
        # `Line`'s bounds are the endpoints' envelope, **not** the header's box, which
        # is why `left`/`top` are not consulted on this arm. `single.tif` has no line,
        # so the test builds one whose header box deliberately disagrees.
        if subtype == SUBTYPE_ARROW:                                        # :257-266
            # **ij1's two guards are independent statements, and fusing them diverges.**
            # `:261-266`:
            #
            #     int style = getByte(ARROW_STYLE);
            #     if (style>=Arrow.FILLED && style<=Arrow.BAR) ((Arrow)roi).setStyle(style);
            #     int headSize = getByte(ARROW_HEAD_SIZE);
            #     if (headSize>=0 && style<=30) ((Arrow)roi).setHeadSize(headSize);
            #
            # So a style of 7 keeps the field's declared 0 (`Arrow.java:22`) **and still
            # takes the file's head size** — the second guard tests `style<=30`, not the
            # style's validity. A first draft fused them into one if/else and dropped the
            # head on that path; code review caught it.
            #
            # Two ij1 quirks kept rather than tidied. `headSize>=0` is **inert**: `getByte`
            # is `data[base]&255` (`:558-560`), so it is never negative — named because the
            # sixteenth caution is about exactly this. And `style<=30` plainly means
            # `headSize<=30`; transcribing the correction would clamp a head Fiji does not.
            style = _get_byte(data, ARROW_STYLE)
            head = _get_byte(data, ARROW_HEAD_SIZE)
            if not arrow_module.FILLED <= style <= arrow_module.BAR:      # :262-263
                style = arrow_module.FILLED
            head_size = (float(head) if head >= 0 and _get_byte(data, ARROW_STYLE) <= 30
                         else arrow_module.DEFAULT_HEAD_SIZE)             # :265-266
            box = arrow_module.bounds(
                x1, y1, x2, y2, style, head_size,
                _stroke_width(data, hdr2, default=2.0),
                bool(options & DOUBLE_HEADED),                              # :259
            )
            # Runtime type **`LINE`**, because `Arrow extends Line` and neither overrides
            # `getType`. `bounds` keeps the endpoints, which is what `getFloatBounds`
            # still reports — measured, and it disagrees with `getBounds` on all four
            # arrows in evidence.
            # `subtype` for the same reason `_text_roi` carries it: the runtime type is
            # `LINE` either way, so an unmarked arrow re-encodes as a plain line and
            # drops the style, the head size and both option bits.
            out = roi_module.Roi(*box, type=LINE, bounds=(x1, y1, x2, y2),
                                 sub_pixel=True, subtype=SUBTYPE_ARROW)
        else:
            # `Line`'s bounds are the endpoints' envelope, **not** the header's box, which
            # is why `left`/`top` are not consulted on this arm. `single.tif` has no line,
            # so the test builds one whose header box deliberately disagrees.
            lx, ly = int(min(x1, x2)), int(min(y1, y2))
            # `Line.updateCoordinates` (`Line.java:350-364`) puts the endpoints'
            # envelope in `bounds` and then calls `setIntBounds`, which for a line
            # **rounds the origin and reaches one pixel further** — because an
            # integer line coordinate is a pixel's *centre*, so `draw` touches half
            # a pixel past each end. (2,3)→(20,30) is 19×28, not the 18×27 the bare
            # min/max gives. #123's round trip is what found the missing pixel.
            #
            # `Line`'s constructor also sets `subPixel` unconditionally, and no byte
            # depends on it: the writer's sub-pixel arm is gated on
            # `type==rect||type==oval`. Set anyway, because `subPixelResolution()`
            # is a question a caller can ask.
            box = roi_module.int_bounds(min(x1, x2), min(y1, y2),
                                        abs(x2 - x1), abs(y2 - y1),
                                        line_convention=True)
            out = roi_module.Roi(*box, type=LINE, bounds=(x1, y1, x2, y2),
                                 sub_pixel=True)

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
        w, h = max(xs) - x0, max(ys) - y0
        # `PolygonRoi.java:580-582` — **one extra pixel each way for the open types.**
        #
        #     if (useLineSubpixelConvention()) {
        #         width++; height++;   //for open polylines & PointRois, include the
        #                              //pixels affected by 'draw'
        #     }
        #
        # `useLineSubpixelConvention()` is `isLineOrPoint()`, so `POLYLINE`, `FREELINE`,
        # `ANGLE` and `POINT` get it and `POLYGON`, `FREEROI` and `TRACED_ROI` do not —
        # the same half-pixel that makes a `Line` 19 wide where min/max says 18, applied
        # here as ij1 applies it rather than through `int_bounds`, because the
        # coordinates are already integers and the two agree on every such input.
        #
        # Measured: the reference's `polyline`, `freeline` and `angle` rows are 21×21
        # over points spanning 20, and `polygon`, `traced` and `freehand` are 20×20 over
        # the same points. A single `point1` is **1×1** rather than 0×0, which is what
        # makes a one-click PointRoi have an area at all.
        runtime = _RUNTIME_TYPE[stored_type]
        if runtime in (POLYLINE, FREELINE, ANGLE, POINT):
            w, h = w + 1, h + 1
        out = roi_module.Roi(x0, y0, w, h, type=runtime,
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
    if sub_pixel and stored_type in _POLYGON_FAMILY:
        # `:293-301` reads a second, float copy of every vertex and `:296-297` prefers
        # it. Still refused, and now for a narrower reason than before #60: the *rect*
        # arm of the bit is built above, because four of `ImageWithOverlay.tif`'s five
        # text ROIs set it. Nothing in evidence sets it on a polygon.
        raise NotTranscribed(
            "this ROI sets SUB_PIXEL_RESOLUTION on a polygon-family type: "
            "RoiDecoder.java:293-301 reads float coordinates that supersede the integer "
            "ones, and no specimen in evidence sets the bit on a polygon; PyFiji has "
            "not built it"
        )

    out.name = _roi_name(data, hdr2, name)                                  # :355
    if version >= 218:                                                      # :356-361
        out.stroke_color = _rgb(_get_int(data, STROKE_COLOR))
        out.fill_color = _rgb(_get_int(data, FILL_COLOR))
    _finish(data, out, version, options, hdr2, position, channel, slice_, frame)
    return out


def _finish(data, out, version, options, hdr2, position, channel, slice_, frame):
    """`RoiDecoder.getRoi`'s tail — `:356-392`, minus the two arms built above.

    Five fields that #60 read *past*, and every one of them is a byte `roi_encoder` has
    to put back. A writer cannot round-trip what the reader discarded, which is the
    whole reason they arrived together (#123).

    `scaleStrokeWidth` is the one with a surprise in it. `:189-191`:

        boolean scaleStrokeWidth = true;
        if (version>=228)
            scaleStrokeWidth = (options&SCALE_STROKE_WIDTH)!=0;

    so the **absence** of the bit means `true` on an older blob and `false` on a current
    one. It is not decoration: `getStrokeWidthAndColor` routes through
    `setUnscalableStrokeWidth` when it is false (`:420-423`), and the flag is options bit
    8192 on the way back out.

    `position` is read here rather than beside the header because ij1 applies it *after*
    the switch (`:379-381`) and applies the (c,z,t) triple over the top of it — the two
    setters erase each other (`roi.set_position`), so the order is the meaning.

    NOT TRANSCRIBED: `decodeOverlayOptions` (`:394-411`), which builds a prototype
    `Overlay` out of options bits 8/16/32/64/2048 and the two header2 label fields.
    PyFiji draws no overlay labels, so there is nothing to put them on; `roi_encoder`
    therefore writes those five bits as zero and says so.
    """
    if version >= 218:                                                      # :356-359
        # `getStrokeWidthAndColor`, `:412-424`. Zero is ij1's "leave the ROI's own",
        # and a PyFiji Roi's own is zero, so the default *is* the absence.
        out.stroke_width = _stroke_width(data, hdr2, default=0.0)
        out.scale_stroke_width = (bool(options & SCALE_STROKE_WIDTH)      # :189-191
                                  if version >= 228 else True)
    if version >= 224 and hdr2 > 0:                                          # :373-377
        props = _hdr2_string(data, hdr2, ROI_PROPS_OFFSET, ROI_PROPS_LENGTH)
        if props is not None:
            out.properties = props
    out.set_position(position)                                               # :379
    if channel > 0 or slice_ > 0 or frame > 0:                               # :380-381
        out.set_position(channel, slice_, frame)
    if version >= 228 and hdr2 > 0:                                          # :388-389
        group = _get_byte(data, hdr2 + GROUP)
        if group > 0:
            out.group = group


def _hdr2_string(data: bytes, hdr2: int, offset_field: int, length_field: int):
    """`getRoiProps`, `:529-537` — the same three declines `_roi_name` makes.

    A second function rather than a parameter on `_roi_name`, because that one's
    `fallback` is the file *name* and has no meaning here: ij1's `getRoiProps` returns
    null where `getRoiName` returns the name it was constructed with.
    """
    offset = _get_int(data, hdr2 + offset_field)
    length = _get_int(data, hdr2 + length_field)
    if offset == 0 or length == 0:
        return None
    if offset + length * 2 > len(data):
        return None
    return _utf16(data, offset, length)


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
