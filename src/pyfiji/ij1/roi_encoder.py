"""TRANSCRIPTION — ij/io/RoiEncoder.java, the writing half of the ROI blob.

`ij1/roi_decoder.py` is the other half and arrived at #60; this is #123, and until it
existed `file_saver` **refused** every image carrying a selection or an overlay rather
than write a TIFF that had silently lost it.

The reference is `docs/wayfinder/roi-encoder-reference.tsv`, 35 blobs ij1 1.54p's own
`RoiEncoder.saveAsByteArray` produced under `jjs`, each recorded whole as hex.
`tools/roi_encoder_survey.py --compare` replays every row and
`tests/test_roi_encoder.py` runs that comparison. Findings:
`docs/wayfinder/roi-encoder.md`.

## The class no census of the port's calls could find

[#78] enumerated every ij1 class map #77's port names — 159 call sites, 44 APIs — and
`RoiEncoder` is in none of them, because the plugin never names it. `FileSaver` calls
it on the plugin's behalf (`FileSaver.java:117-118`). It nonetheless decides **199 ROI
blobs** of `_spotf_qc_image.tif`, which is why #96's test had to be about the output
byte rather than the call site.

## Two type numberings, and this module needs the other direction

`roi_decoder` maps the **stored** byte at offset 6 to `Roi.java`'s runtime constants;
this maps runtime back to stored, and the two tables are not inverses by construction —
`RoiEncoder.java:101-113`'s switch sends `COMPOSITE` to `rect` and has a `default` that
also lands on `rect`, so two runtime types share one stored number and the round trip is
**lossy in this direction only**. `_STORED_TYPE` is therefore written out rather than
derived from `_RUNTIME_TYPE`, and `tests/test_roi_encoder.py` asserts both directions.

## What decides the bytes on the spot boxes, which is where this ticket came from

`smFRETSpotFinder.getSpotOverlay` calls `ij/gui/Roi.<init>(DDDDI)` — read straight off
the class file's constant pool — with `(x+0.5-size, y+0.5-size, 2*size, 2*size,
(int)(2*size))`. Two consequences, and both are bytes:

* the **double** constructor sets `subPixel` (`Roi.java:183-187`), so `write` takes the
  `:162-183` arm, writes four floats at 18..33 and sets options bit 128;
* the fifth argument is the **corner diameter**, `8` here, so `:202-206` writes 8 at
  offset 54.

`docs/wayfinder/plugin-mechanisms.md` §3 recorded `roundedRectArcSize: 0` for all 199.
It is **8** — measured, as the `spotbox` row of the reference, and the `rect8` row is
the plain `Roi(int,int,int,int)` control that differs from it in **nine of its 128
bytes** — the four sub-pixel float32s, the options word and the arc size — while
agreeing on every field a human would list. That is the failure this module is shaped to
make impossible: a blob that decodes to the right rectangle and is not the right blob.

**PyFiji's `Roi` is one flat value object where ij1 has eleven subclasses**, and
all runtime ROI types (`RECTANGLE`, `OVAL`, `LINE`, `POLYGON`, `FREEROI`,
`TRACED_ROI`, `POLYLINE`, `FREELINE`, `ANGLE`, `COMPOSITE`, `POINT`), all five
subtypes (`TEXT`, `ARROW`, `ELLIPSE`, `IMAGE`, `ROTATED_RECT`), sub-pixel
polygon coordinates, `SPLINE_FIT`, `PointRoi` type/size/counters, and
`>65535` polygon conversion/truncation are encoded.

Two arms are transcribed as ij1 writes them and are unreachable from a decoded `Roi`,
which is a narrower claim than *"dead"* and is `CONTEXT.md`'s twelfth caution: the
`>60000` sub-pixel promotion at `:82-83`, and `SCALE_STROKE_WIDTH`'s clear bit, which a
`version<228` blob cannot produce.

## The one thing that is lossy and is not refused

`saveStrokeWidthAndColor` writes `Color.getRGB()` **whole**, alpha included, and
`RoiDecoder` reads only the low three bytes back (`roi_decoder._rgb`). So a translucent
fill survives ij1's writer and not its reader, and PyFiji's `Roi` — which holds `(r, g,
b)` — cannot express one. This module writes `0xFF` for alpha and says so; the
reference's `fillalpha` row is the measured case, held by name in
`tools/roi_encoder_survey.py`. A refusal would be wrong here: the colour is not missing,
one byte of it is, and refusing to save an overlay because somebody set a 50% fill is a
worse answer than saving it opaque.
"""

from __future__ import annotations

import struct

from pyfiji.ij1 import roi_decoder, shortfall
from pyfiji.ij1.roi import (ANGLE, COMPOSITE, FREELINE, FREEROI, LINE, OVAL, POINT,
                            POLYGON, POLYLINE, RECTANGLE, TRACED_ROI)

#: `RoiEncoder.java:16-18`.
HEADER_SIZE = 64
HEADER2_SIZE = 64
#: `:18` — `VERSION = 228; // v1.52t (roi groups, scale stroke width)`. A constant, not a
#: negotiation: ij1 writes 228 into every blob it makes and its reader gates six fields on
#: it, so a port that wrote anything else would be read back with those fields skipped.
VERSION = 228


class NotTranscribed(shortfall.NotTranscribed):
    """A ROI ij1 encodes and PyFiji has not been taught to.

    Its own class rather than `roi_decoder.NotTranscribed` so a refusal names which half
    of the format it came from — reading a file PyFiji cannot represent and writing a
    `Roi` PyFiji cannot serialise are different problems with different fixes. Both are
    `shortfall.NotTranscribed`, which is what `Executer.run` catches by name to report a
    shortfall in words rather than as a traceback.
    """


# --- RoiEncoder.java:101-113 — runtime type in, stored type out. --------------------
#
# **Not the inverse of `roi_decoder._RUNTIME_TYPE`, and deliberately spelled out.** ij1's
# switch has an arm the decoder's table cannot have: `COMPOSITE -> rect` (`:110`), with
# the shape array's non-zero size at 36..39 carrying the real type instead. Its `default`
# (`:112`) is `rect` too. So this map is many-to-one where that one is one-to-one, and
# deriving either from the other would quietly invent an arm.
_STORED_TYPE = {
    POLYGON: roi_decoder.STORED_POLYGON,          # :102
    FREEROI: roi_decoder.STORED_FREEHAND,         # :103
    TRACED_ROI: roi_decoder.STORED_TRACED,        # :104
    OVAL: roi_decoder.STORED_OVAL,                # :105
    LINE: roi_decoder.STORED_LINE,                # :106
    POLYLINE: roi_decoder.STORED_POLYLINE,        # :107
    FREELINE: roi_decoder.STORED_FREELINE,        # :108
    ANGLE: roi_decoder.STORED_ANGLE,              # :109
    COMPOSITE: roi_decoder.STORED_RECT,           # :110 — and the shape array says so
    POINT: roi_decoder.STORED_POINT,              # :111
    RECTANGLE: roi_decoder.STORED_RECT,           # :112 — the default arm
}

#: The stored types whose payload is a coordinate list — `:124-145`'s `instanceof
#: PolygonRoi`, expressed as types because PyFiji has no subclasses. `POINT` is in it
#: (`PointRoi extends PolygonRoi`) and is refused for its *other* fields, not for this.
_POLYGON_FAMILY = frozenset({POLYGON, FREEROI, TRACED_ROI, POLYLINE, FREELINE,
                             ANGLE, POINT})

#: What each refused arm is refused *as*, so the message names ij1's own method and the
#: `roi_decoder` field that would have had to survive for it to be writable.
#:
#: **The subject carries its own verdict since
#: [#519](https://github.com/aseeber/PyFiji/issues/519)**, which is `roi_decoder`'s
#: `_REFUSED_SUBTYPE` moving the same word for the same reason: four of these five name a
#: class PyFiji has not built and the fifth names one it now has, so a trailing *"PyFiji
#: has not built it"* in the shared template would be false for exactly one entry. Moving
#: it into the entries is the one change that lets that entry say what is true.
_REFUSED_SUBTYPE: dict[int, tuple[str, str]] = {}


# --- RoiEncoder.java:455-477 — the four writers, big-endian throughout. -------------
def _put_byte(data: bytearray, base: int, v: int) -> None:
    """`:455-457` — `data[base] = (byte)v`, so it truncates rather than raising."""
    data[base] = v & 255


def _put_short(data: bytearray, base: int, v: int) -> None:
    """`:459-462`, and the truncation is load-bearing.

        data[base] = (byte)(v>>>8);
        data[base+1] = (byte)v;

    A coordinate of 40000 does not fit a signed short and ij1 writes its low 16 bits
    anyway; `roi_decoder._get_short`'s `-5000` re-read is what gets it back. So this
    masks to 16 bits and does not check the range — a check here would refuse a wide
    image that Fiji saves and reopens correctly.
    """
    struct.pack_into(">H", data, base, v & 0xFFFF)


def _put_int(data: bytearray, base: int, v: int) -> None:
    """`:472-477` — four bytes of a Java `int`, so two's complement and masked."""
    struct.pack_into(">I", data, base, v & 0xFFFFFFFF)


def _put_float(data: bytearray, base: int, v: float) -> None:
    """`:464-470` — `Float.floatToIntBits(v)`, big-endian.

    **float32, not the double it was computed in.** ij1's callers hold doubles and cast
    at the call (`(float)line.x1d`), so the blob carries a rounded value and reopening
    the file gives a ROI that is not bit-identical to the one saved. Transcribed as
    written, because the rounding is what lands in the file.
    """
    struct.pack_into(">f", data, base, v)


def _put_utf16(data: bytearray, base: int, units) -> None:
    """`putName`/`putProps`'s character loops, `:434-435` and `:443-444`.

    `putShort(offset+i*2, s.charAt(i))` per character — so it is UTF-16 **code units**,
    which is what makes `roiNameSize = roiName.length()*2` exact.

    Takes the **units** rather than the string, so the length written into header2 and the
    payload written after it come from one encoding of one string. A name outside the BMP
    is two units in Java and one code point in Python; re-encoding here would be a second
    source of truth for a number the format requires to agree.
    """
    for i, unit in enumerate(units):
        _put_short(data, base + i * 2, unit)


def _utf16_units(text: str) -> list[int]:
    """The UTF-16 code units of `text`, which is what Java's `String.length()` counts."""
    encoded = text.encode("utf-16-be")
    return [int.from_bytes(encoded[i:i + 2], "big") for i in range(0, len(encoded), 2)]


def _argb(colour) -> int:
    """`Color.getRGB()` — `0xFF` in the alpha byte and the three components below it.

    ij1 writes the whole int and `roi_decoder._rgb` reads only the low three bytes, so
    alpha is a one-way trip through the format and PyFiji's `Roi` has nowhere to hold it.
    Opaque is the honest reconstruction: it is what `new Color(r, g, b)` produces, which
    is the constructor every ij1 caller in evidence uses.
    """
    r, g, b = colour
    return (0xFF << 24) | (r << 16) | (g << 8) | b


def save_as_byte_array(roi) -> bytes | None:
    """`RoiEncoder.saveAsByteArray`, `:65-78` — the only door `FileSaver` uses.

    `None` in gives `None` out, which is `:66`'s `if (roi==null) return null` and is how
    `FileSaver` writes no `fi.roi` tag for an image with no selection.

    ij1 catches its own `IOException` and returns null (`:74-76`), turning a failed write
    into a silently absent ROI. Nothing here does: a refusal propagates, for the reason
    `roi_decoder` gives — a silently missing selection is the gap these two modules exist
    to close.
    """
    if roi is None:                                                          # :66
        return None
    return _write(roi)


def write(roi, path) -> bytes:
    """`RoiEncoder.write(Roi)`, `:54-62` — the door that takes a **path**.

        f = new FileOutputStream(path);
        write(roi, f);
        f.close();

    `save_as_byte_array` above is `:65-78`, the same `write(roi, f)` into a
    `ByteArrayOutputStream`, and until [#430](https://github.com/aseeber/PyFiji/issues/430)
    it was the only door here — because its only caller was `file_saver`, which puts the
    blob inside a TIFF tag. `ij.plugin.filter.RoiWriter:47-48` is the other caller ij1 has
    (`new RoiEncoder(dir+name); re.write(roi)`) and it wants a file, so this is that door and
    not a convenience: a row that reached for `save_as_byte_array` would be transcribing a
    different two statements from the two it is on.

    The bytes are returned as well as written, which ij1's `void` does not do. That is the
    same latitude `xy_writer.write_xy_coordinates` takes and for the same reason: a test can
    then assert what was written without re-reading the file it just wrote.
    """
    data = _write(roi)                                                        # :59
    with open(path, "wb") as fh:                                              # :58
        fh.write(data)                                                        # :60
    return data


def _save_shape_roi(roi, options: int, name_units, prop_units) -> bytes | None:
    """`RoiEncoder.saveShapeRoi`, `RoiEncoder.java:304-336`."""
    from pyfiji.ij1 import shape_roi                                         # noqa: PLC0415

    shape_array = shape_roi.get_shape_as_array(roi)                          # :305
    if shape_array is None:                                                  # :306
        return None
    x, y, width, height = roi.bounds_rect()                                  # :308
    name_size = len(name_units) * 2
    prop_size = len(prop_units) * 2
    data = bytearray(HEADER_SIZE + HEADER2_SIZE + len(shape_array) * 4       # :309
                     + name_size + prop_size)
    data[0:4] = b"Iout"                                                      # :310
    _put_short(data, roi_decoder.VERSION_OFFSET, VERSION)                    # :312
    data[roi_decoder.TYPE] = roi_decoder.STORED_RECT                         # :313
    _put_short(data, roi_decoder.TOP, y)                                     # :314
    _put_short(data, roi_decoder.LEFT, x)                                    # :315
    _put_short(data, roi_decoder.BOTTOM, y + height)                         # :316
    _put_short(data, roi_decoder.RIGHT, x + width)                           # :317
    _put_int(data, roi_decoder.POSITION, roi.get_position())                 # :318
    _put_int(data, roi_decoder.SHAPE_ROI_SIZE, len(shape_array))             # :320
    _save_stroke_width_and_colour(data, roi)                                 # :321
    _save_overlay_options(data, options)                                     # :322
    base = HEADER_SIZE                                                       # :326
    for i, val in enumerate(shape_array):                                    # :327-330
        _put_float(data, base + i * 4, val)
    hdr2 = HEADER_SIZE + len(shape_array) * 4                                # :331
    _put_header2(data, roi, hdr2, name_units, prop_units)                    # :333
    return bytes(data)


def _save_text_roi(header_bytes: bytearray, roi, options: int, name_units, prop_units) -> bytes:
    """`RoiEncoder.saveTextRoi`, `RoiEncoder.java:354-382`."""
    from pyfiji.ij1 import text_roi                                          # noqa: PLC0415

    font_name, font_style_str, font_size = (
        roi.text_font if roi.text_font is not None
        else (text_roi.DEFAULT_FAMILY, text_roi.DEFAULT_STYLE, text_roi.DEFAULT_SIZE)
    )
    style_map = {"PLAIN": 0, "BOLD": 1, "ITALIC": 2, "BOLDITALIC": 3}
    style_code = style_map.get(str(font_style_str).upper(), 0)
    draw_string_mode = 1024 if getattr(roi, "draw_string_mode", False) else 0
    style = style_code + int(roi.justification) * 256 + draw_string_mode     # :359
    text_str = roi.text if roi.text is not None else ""
    angle = float(roi.angle)                                                 # :361
    font_units = _utf16_units(font_name)
    text_units = _utf16_units(text_str)
    text_data_len = 16 + len(font_units) * 2 + len(text_units) * 2 + 4       # :365
    name_size = len(name_units) * 2
    prop_size = len(prop_units) * 2
    data = bytearray(HEADER_SIZE + HEADER2_SIZE + text_data_len + name_size + prop_size)
    data[0:HEADER_SIZE] = header_bytes[:HEADER_SIZE]
    _put_short(data, roi_decoder.SUBTYPE, roi_decoder.SUBTYPE_TEXT)          # :369
    _put_int(data, HEADER_SIZE, int(font_size))                              # :370
    _put_int(data, HEADER_SIZE + 4, style)                                   # :371
    _put_int(data, HEADER_SIZE + 8, len(font_units))                         # :372
    _put_int(data, HEADER_SIZE + 12, len(text_units))                        # :373
    _put_utf16(data, HEADER_SIZE + 16, font_units)                           # :374-375
    _put_utf16(data, HEADER_SIZE + 16 + len(font_units) * 2, text_units)     # :376-377
    hdr2 = HEADER_SIZE + text_data_len                                       # :378
    _put_float(data, hdr2 - 4, angle)                                        # :380
    _put_header2(data, roi, hdr2, name_units, prop_units)                    # :381
    _save_overlay_options(data, options)
    return bytes(data)


def _save_image_roi(header_bytes: bytearray, roi, options: int, name_units, prop_units) -> bytes:
    """`RoiEncoder.saveImageRoi`, `RoiEncoder.java:384-401`."""
    from pyfiji.ij1 import image_roi                                         # noqa: PLC0415

    raw_bytes = image_roi.get_serialized_image(roi) or b""                   # :385
    image_size = len(raw_bytes)                                              # :386
    name_size = len(name_units) * 2
    prop_size = len(prop_units) * 2
    data = bytearray(HEADER_SIZE + HEADER2_SIZE + image_size + name_size + prop_size)
    data[0:HEADER_SIZE] = header_bytes[:HEADER_SIZE]
    _put_short(data, roi_decoder.SUBTYPE, roi_decoder.SUBTYPE_IMAGE)         # :390
    data[HEADER_SIZE:HEADER_SIZE + image_size] = raw_bytes                   # :391-392
    hdr2 = HEADER_SIZE + image_size                                          # :393
    opacity = image_roi.get_opacity(roi)                                     # :394
    _put_byte(data, hdr2 + roi_decoder.IMAGE_OPACITY, int(opacity * 255.0))  # :395
    _put_int(data, hdr2 + roi_decoder.IMAGE_SIZE, image_size)                # :396
    if image_roi.get_zero_transparent(roi):                                  # :397-398
        options |= roi_decoder.ZERO_TRANSPARENT
    _put_header2(data, roi, hdr2, name_units, prop_units)                    # :399
    _save_overlay_options(data, options)
    return bytes(data)


def _write(roi) -> bytes:
    """`RoiEncoder.write(Roi, OutputStream)`, `RoiEncoder.java:80-290`, in its own order."""
    from pyfiji.ij1 import roi as roi_module, shape_roi                      # noqa: PLC0415
    from pyfiji.ij1.ij import IJ                                             # noqa: PLC0415

    x, y, width, height = roi.bounds_rect()

    if width > 60000 or height > 60000 or x > 60000 or y > 60000:
        roi.enable_sub_pixel_resolution()
    sub_pixel = roi.sub_pixel
    float_box = roi.bounds

    if roi.type not in _STORED_TYPE:
        raise ValueError(f"Unrecognized ROI type: {roi.type}")

    stored_type = _STORED_TYPE[roi.type]
    options = 0
    if roi.scale_stroke_width:                                               # :87-88
        options |= roi_decoder.SCALE_STROKE_WIDTH

    name_units = _utf16_units(roi.name) if roi.name else []                  # :89-93
    name_size = len(name_units) * 2
    prop_units = _utf16_units(roi.properties) if roi.properties else []      # :95-99
    prop_size = len(prop_units) * 2

    if roi.type == COMPOSITE:                                                # :115-118
        out_bytes = _save_shape_roi(roi, options, name_units, prop_units)
        return out_bytes if out_bytes is not None else b""

    n = 0
    xs: tuple[int, ...] = ()
    ys: tuple[int, ...] = ()
    xf: tuple[float, ...] | None = None
    yf: tuple[float, ...] | None = None
    float_size = 0
    if roi.type in _POLYGON_FAMILY:
        rxs = roi.xs or ()
        rys = roi.ys or ()
        n = len(rxs)
        xb = float_box[0] if (sub_pixel and float_box is not None) else x
        yb = float_box[1] if (sub_pixel and float_box is not None) else y
        xs = tuple(roi_module.to_int_r([float(v) - xb])[0] for v in rxs)
        ys = tuple(roi_module.to_int_r([float(v) - yb])[0] for v in rys)
        if sub_pixel:                                                        # :130-144
            xf = tuple(float(v) for v in rxs)
            yf = tuple(float(v) for v in rys)
            options |= roi_decoder.SUB_PIXEL_RESOLUTION
            float_size = n * 8

    counters = None
    counters_size = 0
    if roi.type == POINT:                                                    # :147-152
        counters = roi.get_counters()
        if counters is not None and len(counters) >= n:
            counters_size = n * 4

    if n > 65535 and roi.type != POINT:                                      # :184-195
        if roi.type in (POLYGON, FREEROI, TRACED_ROI):
            p = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
            px, py = (roi.xs, roi.ys) if sub_pixel else (list(roi.xs), list(roi.ys))
            p.append_polygon(px, py, len(px))
            sr = shape_roi.new(p)
            sr.name = roi.name
            sr.stroke_color = roi.stroke_color
            sr.fill_color = roi.fill_color
            sr.stroke_width = roi.stroke_width
            sr.scale_stroke_width = roi.scale_stroke_width
            sr.properties = roi.properties
            sr.group = roi.group
            sr.position = roi.position
            sr.channel, sr.slice, sr.frame = roi.channel, roi.slice, roi.frame
            sr.hyperstack_position = roi.hyperstack_position
            out_bytes = _save_shape_roi(sr, options, name_units, prop_units)
            return out_bytes if out_bytes is not None else b""
        IJ.beep()
        IJ.log("Non-polygonal selections with more than 65k points cannot be saved.")
        n = 65535

    data = bytearray(HEADER_SIZE + HEADER2_SIZE + n * 4 + float_size         # :154
                     + name_size + prop_size + counters_size)
    data[0:4] = b"Iout"                                                      # :155
    _put_short(data, roi_decoder.VERSION_OFFSET, VERSION)                    # :156
    data[roi_decoder.TYPE] = stored_type                                     # :157
    _put_short(data, roi_decoder.TOP, y)                                     # :158
    _put_short(data, roi_decoder.LEFT, x)                                    # :159
    _put_short(data, roi_decoder.BOTTOM, y + height)                         # :160
    _put_short(data, roi_decoder.RIGHT, x + width)                           # :161

    if sub_pixel and stored_type in (roi_decoder.STORED_RECT,
                                     roi_decoder.STORED_OVAL):
        fx, fy, fw, fh = (float_box if float_box is not None
                          else (float(x), float(y), float(width), float(height)))
        _put_float(data, roi_decoder.XD, fx)                                 # :176
        _put_float(data, roi_decoder.YD, fy)                                 # :177
        _put_float(data, roi_decoder.WIDTHD, fw)                             # :178
        _put_float(data, roi_decoder.HEIGHTD, fh)                            # :179
        options |= roi_decoder.SUB_PIXEL_RESOLUTION                          # :180
        _put_short(data, roi_decoder.OPTIONS, options)                       # :181

    if roi.type == POINT and n > 65535:                                      # :196-197
        _put_int(data, roi_decoder.SIZE, n)
    else:
        _put_short(data, roi_decoder.N_COORDINATES, n)                       # :199
    _put_int(data, roi_decoder.POSITION, roi.get_position())                 # :200

    if stored_type == roi_decoder.STORED_RECT:                               # :202-206
        if roi.corner_diameter > 0:
            _put_short(data, roi_decoder.ROUNDED_RECT_ARC_SIZE, roi.corner_diameter)

    if roi.type == LINE:                                                     # :208-227
        x1, y1, x2, y2 = roi.bounds if roi.bounds is not None else (x, y, x + width,
                                                                   y + height)
        _put_float(data, roi_decoder.X1, x1)                                 # :210
        _put_float(data, roi_decoder.Y1, y1)                                 # :211
        _put_float(data, roi_decoder.X2, x2)                                 # :212
        _put_float(data, roi_decoder.Y2, y2)                                 # :213
        if roi.subtype == roi_decoder.SUBTYPE_ARROW:                         # :214-223
            _put_short(data, roi_decoder.SUBTYPE, roi_decoder.SUBTYPE_ARROW)
            if roi.double_headed:
                options |= roi_decoder.DOUBLE_HEADED
            if roi.outline:
                options |= roi_decoder.OUTLINE
            _put_short(data, roi_decoder.OPTIONS, options)
            _put_byte(data, roi_decoder.ARROW_STYLE, roi.arrow_style)
            _put_byte(data, roi_decoder.ARROW_HEAD_SIZE, int(roi.head_size))

    if roi.type == POINT:                                                    # :229-237
        _put_byte(data, roi_decoder.POINT_TYPE, roi.get_point_type())
        _put_short(data, roi_decoder.STROKE_WIDTH, roi.get_size())
        if roi.get_show_labels():
            options |= roi_decoder.SHOW_LABELS
        if roi.prompt_before_deleting_flag:
            options |= roi_decoder.PROMPT_BEFORE_DELETING

    if roi.subtype in (roi_decoder.SUBTYPE_ROTATED_RECT, roi_decoder.SUBTYPE_ELLIPSE):  # :239-253
        if roi.subtype == roi_decoder.SUBTYPE_ROTATED_RECT:
            _put_short(data, roi_decoder.SUBTYPE, roi_decoder.SUBTYPE_ROTATED_RECT)
            params = roi_module.get_rotated_rect_params(roi)
        else:
            _put_short(data, roi_decoder.SUBTYPE, roi_decoder.SUBTYPE_ELLIPSE)
            params = roi_module.get_ellipse_params(roi)
        _put_float(data, roi_decoder.X1, params[0])
        _put_float(data, roi_decoder.Y1, params[1])
        _put_float(data, roi_decoder.X2, params[2])
        _put_float(data, roi_decoder.Y2, params[3])
        _put_float(data, roi_decoder.FLOAT_PARAM, params[4])

    _save_stroke_width_and_colour(data, roi)                                 # :256-257
    if roi.type in _POLYGON_FAMILY and roi.x_spline is not None:             # :258-261
        options |= roi_decoder.SPLINE_FIT
        _put_short(data, roi_decoder.OPTIONS, options)

    if n == 0 and roi.subtype == roi_decoder.SUBTYPE_TEXT:                   # :264-265
        return _save_text_roi(data, roi, options, name_units, prop_units)
    if n == 0 and roi.subtype == roi_decoder.SUBTYPE_IMAGE:                  # :266-267
        return _save_image_roi(data, roi, options, name_units, prop_units)

    _put_header2(data, roi, HEADER_SIZE + n * 4 + float_size,                # :269
                 name_units, prop_units, counters=counters if counters_size > 0 else None)

    if n > 0:                                                                # :271-286
        base1 = HEADER_SIZE
        base2 = base1 + 2 * n
        for i in range(n):
            _put_short(data, base1 + i * 2, xs[i])                           # :275
            _put_short(data, base2 + i * 2, ys[i])                           # :276
        if xf is not None and yf is not None:                                # :278-285
            fbase1 = HEADER_SIZE + 4 * n
            fbase2 = fbase1 + 4 * n
            for i in range(n):
                _put_float(data, fbase1 + i * 4, xf[i])
                _put_float(data, fbase2 + i * 4, yf[i])

    _save_overlay_options(data, options)                                     # :288
    return bytes(data)


def _save_stroke_width_and_colour(data: bytearray, roi) -> None:
    """`RoiEncoder.saveStrokeWidthAndColor`, `:292-302`.

        BasicStroke stroke = roi.getStroke();
        if (stroke!=null) putShort(STROKE_WIDTH, (int)stroke.getLineWidth());

    The **`(int)` cast is not the float in header2**: a width of 3.5 writes `3` here and
    `3.5` at `hdr2+FLOAT_STROKE_WIDTH`, and `roi_decoder._stroke_width` prefers the float
    when it is positive. Both are written, and writing only one of them would pass a
    round trip and fail the bytes.

    Zero means no stroke at all rather than a zero-width one (`Roi.getStroke` is null,
    `:2124-2129`), so the guard is on the width and not on a separate flag.
    """
    if roi.stroke_width > 0 and roi.type != POINT:                             # :293-295
        _put_short(data, roi_decoder.STROKE_WIDTH, int(roi.stroke_width))
    if roi.stroke_color is not None:                                         # :296-298
        _put_int(data, roi_decoder.STROKE_COLOR, _argb(roi.stroke_color))
    if roi.fill_color is not None:                                           # :299-301
        _put_int(data, roi_decoder.FILL_COLOR, _argb(roi.fill_color))


def _put_header2(data: bytearray, roi, hdr2: int, name_units, prop_units, counters=None) -> None:
    """`RoiEncoder.putHeader2`, `RoiEncoder.java:403-453`."""
    _put_int(data, roi_decoder.HEADER2_OFFSET, hdr2)                         # :405
    _put_int(data, hdr2 + roi_decoder.C_POSITION, roi.c_position())          # :406
    _put_int(data, hdr2 + roi_decoder.Z_POSITION,                            # :407
             roi.z_position() if roi.hyperstack_position else 0)
    _put_int(data, hdr2 + roi_decoder.T_POSITION, roi.t_position())          # :408

    if name_units:                                                           # :416-417
        offset = hdr2 + HEADER2_SIZE                                         # :430
        _put_int(data, hdr2 + roi_decoder.NAME_OFFSET, offset)               # :432
        _put_int(data, hdr2 + roi_decoder.NAME_LENGTH, len(name_units))      # :433
        _put_utf16(data, offset, name_units)                                 # :434-435

    _put_float(data, hdr2 + roi_decoder.FLOAT_STROKE_WIDTH,                  # :418-421
               roi.stroke_width if roi.stroke_width > 0 else 0.0)

    if prop_units:                                                           # :422-423
        offset = hdr2 + HEADER2_SIZE + len(name_units) * 2                   # :439
        _put_int(data, hdr2 + roi_decoder.ROI_PROPS_OFFSET, offset)          # :441
        _put_int(data, hdr2 + roi_decoder.ROI_PROPS_LENGTH, len(prop_units))  # :442
        _put_utf16(data, offset, prop_units)                                 # :443-444

    if counters is not None:                                                 # :424-425, :447-453
        offset = hdr2 + HEADER2_SIZE + len(name_units) * 2 + len(prop_units) * 2
        _put_int(data, hdr2 + roi_decoder.COUNTERS_OFFSET, offset)
        for i, cval in enumerate(counters):
            _put_int(data, offset + i * 4, int(cval))

    _put_byte(data, hdr2 + roi_decoder.GROUP, roi.group)                     # :426


def _save_overlay_options(data: bytearray, options: int) -> None:
    """`RoiEncoder.saveOverlayOptions`, `:338-352` — and its job here is the **write**.

    ij1 ORs five bits off the ROI's prototype overlay (labels, names, backgrounds, a bold
    label font, scalable labels) and then puts the options word down. PyFiji models no
    prototype overlay, so all five stay clear — which is what ij1 writes for the default
    `new Overlay()` that every specimen in the reference carries, and what
    `roi_decoder._finish` says it reads past on the way back in.

    The function survives the five missing bits because the **`putShort` is the point**:
    it is the last write to the options word and the only one on the three arms that
    never touched it. Folding it into the caller is how the sub-pixel arm's early
    `putShort` (`:181`) becomes the final value and a line's options word never gets
    written at all.
    """
    _put_short(data, roi_decoder.OPTIONS, options)                           # :351
