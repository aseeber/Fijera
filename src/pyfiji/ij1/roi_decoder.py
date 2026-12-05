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

All stored types (`RECT`, `OVAL`, `LINE`, `POLYGON`, `FREEHAND`, `TRACED`,
`POLYLINE`, `FREELINE`, `ANGLE`, `POINT`), all five subtypes (`TEXT`, `ARROW`,
`ELLIPSE`, `IMAGE`, `ROTATED_RECT`), `ShapeRoi` arrays (`SHAPE_ROI_SIZE > 0`),
`SUB_PIXEL_RESOLUTION` on both rect/oval and polygon-family ROIs, `SPLINE_FIT`,
and `PointRoi` type/size/labels/counters are decoded.
"""

from __future__ import annotations

import io
import math
import struct

from pyfiji.ij1 import arrow as arrow_module
from pyfiji.ij1 import prefs
from pyfiji.ij1 import roi as roi_module, shortfall
from pyfiji.ij1 import shape_roi as shape_roi_module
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
FLOAT_PARAM = 52
POINT_TYPE = 52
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
IMAGE_OPACITY = 31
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
_REFUSED_SUBTYPE: dict[int, tuple[str, str]] = {}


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
    """`RoiDecoder.getRoi`, `RoiDecoder.java:149-395`."""
    if len(data) < HEADER_SIZE:
        raise ValueError(f"an ImageJ ROI is at least {HEADER_SIZE} bytes, got {len(data)}")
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
    image_opacity = 255
    image_size = 0
    if hdr2 > 0 and hdr2 + IMAGE_SIZE + 4 <= len(data):                      # :201-211
        channel = _get_int(data, hdr2 + C_POSITION)
        slice_ = _get_int(data, hdr2 + Z_POSITION)
        frame = _get_int(data, hdr2 + T_POSITION)
        image_opacity = _get_byte(data, hdr2 + IMAGE_OPACITY)
        image_size = _get_int(data, hdr2 + IMAGE_SIZE)

    if name is not None and name.endswith(".roi"):                          # :213-214
        name = name[: -len(".roi")]

    shape_roi_size = _get_int(data, SHAPE_ROI_SIZE)                          # :215-234
    if shape_roi_size > 0:
        if stored_type != STORED_RECT:
            raise ValueError("Invalid composite ROI type")
        shape_array = [_get_float(data, COORDINATES + i * 4) for i in range(shape_roi_size)]
        out = shape_roi_module.from_array(shape_array)
        out.name = _roi_name(data, hdr2, name)
        if version >= 218:
            out.stroke_color = _rgb(_get_int(data, STROKE_COLOR))
            out.fill_color = _rgb(_get_int(data, FILL_COLOR))
        _finish(data, out, version, options, hdr2, position, channel, slice_, frame)
        return out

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
            out = roi_module.Roi(
                *box,
                type=LINE,
                bounds=(x1, y1, x2, y2),
                sub_pixel=True,
                subtype=SUBTYPE_ARROW,
                arrow_style=style,
                head_size=head_size,
                double_headed=bool(options & DOUBLE_HEADED),
                outline=bool(options & OUTLINE),
            )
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
        if stored_type == STORED_FREEHAND and subtype in (SUBTYPE_ELLIPSE, SUBTYPE_ROTATED_RECT):
            ex1 = _get_float(data, X1)                                      # :323-332
            ey1 = _get_float(data, Y1)
            ex2 = _get_float(data, X2)
            ey2 = _get_float(data, Y2)
            param = _get_float(data, FLOAT_PARAM)
            if subtype == SUBTYPE_ROTATED_RECT:
                out = roi_module.make_rotated_rect_roi(ex1, ey1, ex2, ey2, param)
            else:
                out = roi_module.make_ellipse_roi(ex1, ey1, ex2, ey2, param)
        else:
            if n <= 0:
                raise ValueError(f"a stored-type-{stored_type} ROI declares {n} coordinates")
            needed = COORDINATES + 4 * n
            if len(data) < needed:
                raise ValueError(
                    f"{n} coordinates need {needed} bytes, the ROI has {len(data)}"
                )
            base1 = COORDINATES
            base2 = base1 + 2 * n
            xs, ys = [], []
            for i in range(n):                                              # :284-291
                xtmp = _get_short(data, base1 + i * 2)
                if xtmp < 0:
                    xtmp = 0
                ytmp = _get_short(data, base2 + i * 2)
                if ytmp < 0:
                    ytmp = 0
                xs.append(left + xtmp)
                ys.append(top + ytmp)
            xf = yf = None
            if sub_pixel:                                                   # :292-301
                fbase1 = COORDINATES + 4 * n
                fbase2 = fbase1 + 4 * n
                xf = [_get_float(data, fbase1 + i * 4) for i in range(n)]
                yf = [_get_float(data, fbase2 + i * 4) for i in range(n)]
            runtime = _RUNTIME_TYPE[stored_type]
            if stored_type == STORED_POINT:                                 # :302-316
                out = roi_module.make_point_roi(xf if sub_pixel else xs, yf if sub_pixel else ys)
                if version >= 226:
                    out.set_point_type(_get_byte(data, POINT_TYPE))
                    out.set_size(_get_short(data, STROKE_WIDTH))
                if (options & SHOW_LABELS) != 0 and not prefs.bit(prefs.NO_POINT_LABELS_BIT):
                    out.set_show_labels(True)
                if (options & PROMPT_BEFORE_DELETING) != 0:
                    out.prompt_before_deleting_flag = True
                    out.prompt_before_deleting_called = True
            elif sub_pixel:                                                 # :344-346
                out = roi_module.polygon_roi_from_points(xf, yf, runtime, sub_pixel=True)
            else:                                                           # :348
                x0, y0 = min(xs), min(ys)
                w, h = max(xs) - x0, max(ys) - y0
                if runtime in (POLYLINE, FREELINE, ANGLE, POINT):
                    w, h = w + 1, h + 1
                out = roi_module.Roi(x0, y0, w, h, type=runtime,
                                     xs=tuple(xs), ys=tuple(ys))

    else:
        raise ValueError(f"Unrecognized ROI type: {stored_type}")           # :350-351

    out.name = _roi_name(data, hdr2, name)                                  # :355
    if version >= 218:                                                      # :356-365
        out.stroke_color = _rgb(_get_int(data, STROKE_COLOR))
        out.fill_color = _rgb(_get_int(data, FILL_COLOR))
    _finish(data, out, version, options, hdr2, position, channel, slice_, frame,
            stored_type=stored_type, n=n)
    if version >= 218 and (options & SPLINE_FIT) and stored_type in _POLYGON_FAMILY:
        out.fit_spline()                                                    # :362-364
    if version >= 221 and subtype == SUBTYPE_IMAGE:                         # :370-371
        out = _image_roi(data, out, image_opacity, image_size, options)
    return out


def _image_roi(data: bytes, roi: roi_module.Roi, opacity: int, image_size: int, options: int):
    """`RoiDecoder.getImageRoi`, `RoiDecoder.java:494-507`."""
    if image_size <= 0:                                                     # :495-496
        return roi
    from pyfiji.ij1 import image_roi, opener                                # noqa: PLC0415

    blob = data[COORDINATES:COORDINATES + image_size]                       # :498-500
    imp = opener.open_tiff_stream(io.BytesIO(blob), "ImageRoi", silent_mode=True)  # :501
    if imp is None:
        return roi
    out = image_roi.new(roi.x, roi.y, imp.processor())                      # :502
    image_roi.set_opacity(out, opacity / 255.0)                             # :503
    if options & ZERO_TRANSPARENT:                                          # :504-505
        out.zero_transparent = True
    out.name = roi.name
    out.stroke_color = roi.stroke_color
    out.fill_color = roi.fill_color
    out.properties = roi.properties
    out.group = roi.group
    out.position = roi.position
    out.channel, out.slice, out.frame = roi.channel, roi.slice, roi.frame
    out.hyperstack_position = roi.hyperstack_position
    return out


def _get_point_counters(data: bytes, hdr2: int, n: int):
    """`RoiDecoder.getPointCounters(int)`, `RoiDecoder.java:542-555`."""
    if hdr2 == 0:                                                           # :544-545
        return None
    offset = _get_int(data, hdr2 + COUNTERS_OFFSET)                         # :546
    if offset == 0:                                                         # :547-548
        return None
    if offset + n * 4 > len(data):                                          # :549-550
        return None
    return [_get_int(data, offset + i * 4) for i in range(n)]               # :551-554


def _finish(data, out, version, options, hdr2, position, channel, slice_, frame,
            *, stored_type=None, n=0):
    """`RoiDecoder.getRoi`'s tail — `RoiDecoder.java:356-395`."""
    if version >= 218:                                                      # :356-361
        default_w = 2.0 if out.is_arrow else 0.0
        out.stroke_width = _stroke_width(data, hdr2, default=default_w)
        if stored_type == STORED_POINT:                                     # :360-361
            out.stroke_width = 0.0
        out.scale_stroke_width = (bool(options & SCALE_STROKE_WIDTH)      # :189-191
                                  if version >= 228 else True)
    if version >= 224 and hdr2 > 0:                                          # :373-377
        props = _hdr2_string(data, hdr2, ROI_PROPS_OFFSET, ROI_PROPS_LENGTH)
        if props is not None:
            out.properties = props
    out.set_position(position)                                               # :379
    if channel > 0 or slice_ > 0 or frame > 0:                               # :380-381
        out.set_position(channel, slice_, frame)
    if version >= 227 and stored_type == STORED_POINT and out.type == POINT:  # :383-387
        counters = _get_point_counters(data, hdr2, n)
        if counters is not None:
            out.set_counters(counters)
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
