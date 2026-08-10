"""`RoiDecoder` against a running Fiji's own read, and against the two sample rows.

The reference is `docs/wayfinder/tiff-reference.tsv`, written by Fiji itself for the
team's five specimens (#28). One of them — `single.tif` — carries **both** private
tags: a selection in 50838 (`ROI`) and a two-ROI overlay in 50839 (`Overlays`). That
makes it the only specimen in the tree that evidences both halves of this decoder
end to end, and it is why #54 does not need a new Fiji-side reference.

`command-effects.tsv`'s two overlay-carrying rows are the second seam, and §4 is
where the count of what they can and cannot evidence is pinned.
"""

import pathlib
import struct
import sys

import numpy as np

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))

import command_survey as cs

from pyfiji.ij1 import opener, roi, roi_decoder

SPECIMENS = pathlib.Path(__file__).resolve().parent.parent / "docs/wayfinder/tiff-specimens"


def _ref() -> dict[tuple[str, str], str]:
    import csv

    path = pathlib.Path(__file__).resolve().parent.parent / "docs/wayfinder/tiff-reference.tsv"
    with path.open(encoding="utf-8") as fh:
        return {(r["specimen"], r["what"]): r["value"] for r in csv.DictReader(fh, delimiter="\t")}


REF = _ref()

#: The effect reference's rows, the same join `test_open_samples_rows.py:74` makes.
ROWS = {r["label"]: r for r in cs.effects()}


# ---------------------------------------------------------------------------
# 1. The two type numberings are not the same table (#54)
# ---------------------------------------------------------------------------
def test_the_stored_type_and_the_runtime_type_are_different_numberings():
    """`RoiDecoder.java:117-118` against `Roi.java:51-52`.

    The file format numbers types `polygon=0, rect=1, oval=2, line=3, …, traced=8`
    while the runtime constants are `RECTANGLE=0, OVAL=1, POLYGON=2, FREEROI=3,
    TRACED_ROI=4, LINE=5, …`. Three of the eleven collide at the same number with a
    *different* meaning, so a decoder that used one table for both would be wrong
    and would still look plausible: it would report a rect as a polygon.
    """
    assert roi_decoder.STORED_RECT == 1
    assert roi.RECTANGLE == 0
    assert roi_decoder.STORED_TRACED == 8
    assert roi.TRACED_ROI == 4
    assert roi_decoder.STORED_LINE == 3
    assert roi.LINE == 5
    # The three that collide numerically and mean different things.
    assert roi_decoder.STORED_OVAL == 2 and roi.POLYGON == 2
    assert roi_decoder.STORED_POLYGON == 0 and roi.RECTANGLE == 0
    assert roi_decoder.STORED_FREELINE == 4 and roi.TRACED_ROI == 4


# ---------------------------------------------------------------------------
# 2. `single.tif`'s selection, against Fiji's own read of it
# ---------------------------------------------------------------------------
def test_the_selection_matches_the_running_fijis_own_read():
    """`Roi[Rectangle, x=8, y=12, width=20, height=30]` — the reference's `imp roi`.

    Asserted against the *reference string*, not against a number typed in here, so
    the test fails if the specimen is ever re-written.
    """
    imp = opener.open_image(SPECIMENS / "single.tif")
    assert imp.roi is not None, "the selection is still being dropped"
    sel = imp.roi
    assert sel.type == roi.RECTANGLE
    got = f"Roi[Rectangle, x={sel.x}, y={sel.y}, width={sel.width}, height={sel.height}]"
    assert got == REF[("single", "imp roi")]


def test_the_overlay_matches_the_running_fijis_own_read():
    """`2 rois: Roi[Rectangle, x=1, y=2, width=3, height=4]` — the reference's
    `imp overlay`, which names the count and the first ROI.

    The second is an **oval** (stored type 2), which the reference does not name and
    the bytes do — so it is asserted from the bytes and its runtime type is the part
    that the numbering table above is what gets right.
    """
    imp = opener.open_image(SPECIMENS / "single.tif")
    assert imp.overlay is not None, "the overlay is still being dropped"
    assert len(imp.overlay) == 2
    first = imp.overlay[0]
    got = (
        f"{len(imp.overlay)} rois: Roi[Rectangle, x={first.x}, y={first.y}, "
        f"width={first.width}, height={first.height}]"
    )
    assert got == REF[("single", "imp overlay")]
    second = imp.overlay[1]
    assert second.type == roi.OVAL
    assert (second.x, second.y, second.width, second.height) == (20, 20, 10, 10)


def test_the_decoded_overlay_feeds_the_serialiser_the_reference_already_had():
    """`command_survey.overlay_string` — `ovlStr`, and it existed before #54.

    The point of asserting through it is that it is what a *row* assertion calls, so
    this is the join between this decoder and the `img.ovl` key. It also proves the
    decoded ROIs are `roi.Roi`-shaped rather than a second Roi type that only happens
    to duck-type: `overlay_string` reads `.type` and the four box fields off whatever
    is in `imp.overlay`, and it was written against `roi.Roi`.
    """
    imp = opener.open_image(SPECIMENS / "single.tif")
    assert cs.overlay_string(imp) == "2;0:1,2,3,4;1:20,20,10,10"
    assert all(isinstance(r, roi.Roi) for r in imp.overlay)


def test_a_tiff_whose_overlay_holds_a_refused_subtype_refuses_to_open():
    """A deliberate behaviour change, recorded because it is one (#54).

    Before this decoder existed the bytes were dropped and the image opened **without**
    its overlay. Now a refused subtype propagates out of `open_image`, so a TIFF with an
    `EllipseRoi` overlay does not open at all.

    That is the harsher of the two and it is the right one under [ADR 0001]: an image
    silently missing a shape is a *visible* deviation from what Fiji shows, so opening it
    would be a wrong answer rather than a partial one. The refusal names the class.

    **The specimen used to be `ImageWithOverlay.tif` and had to change at #60**, which
    built the `TextRoi` and `Arrow` that row refused on — so the one real file in the tree
    carrying a refused subtype stopped carrying one. The propagation is the claim, not the
    file, so it is made over a TIFF this test writes with an ellipse in its overlay tag:
    that keeps the assertion alive against the three subtypes still refused rather than
    letting it retire with the two that were built.
    """
    import tifffile

    blob = _header(roi_decoder.STORED_FREEHAND, roi_decoder.SUBTYPE_ELLIPSE)
    path = pathlib.Path(__file__).parent / "__pycache__" / "overlay-ellipse.tif"
    path.parent.mkdir(exist_ok=True)
    tifffile.imwrite(path, np.zeros((4, 4), dtype=np.uint8), imagej=True,
                     metadata={"Overlays": [blob]})
    with pytest.raises(roi_decoder.NotTranscribed, match="EllipseRoi"):
        opener.open_image(path)


# ---------------------------------------------------------------------------
# 3. What the decoder refuses, by name
# ---------------------------------------------------------------------------
def _header(stored_type: int = 1, subtype: int = 0, *, version: int = 228,
            bounds=(0, 0, 10, 10), shape_size: int = 0, options: int = 0) -> bytes:
    """A 128-byte v228 header, the shape `RoiEncoder` writes for a bounds-only ROI."""
    b = bytearray(128)
    b[0:4] = b"Iout"
    struct.pack_into(">h", b, 4, version)
    b[6] = stored_type
    x, y, w, h = bounds
    struct.pack_into(">4h", b, 8, y, x, y + h, x + w)   # TOP LEFT BOTTOM RIGHT
    struct.pack_into(">i", b, 36, shape_size)           # SHAPE_ROI_SIZE
    struct.pack_into(">h", b, 48, subtype)              # SUBTYPE
    struct.pack_into(">h", b, 50, options)              # OPTIONS
    return bytes(b)


@pytest.mark.parametrize(
    "subtype, wanted",
    [
        (roi_decoder.SUBTYPE_ELLIPSE, "EllipseRoi"),
        (roi_decoder.SUBTYPE_ROTATED_RECT, "RotatedRectRoi"),
        (roi_decoder.SUBTYPE_IMAGE, "ImageRoi"),
    ],
)
def test_each_unbuilt_subtype_is_refused_by_name(subtype, wanted):
    """Refused **by name**, not decoded to the plain ROI underneath it.

    Each of these three replaces the ROI the switch just built (`:370-371`, `:321-332`), so
    returning that ROI would be a wrong answer that looks right — a rectangle where Fiji
    shows an ellipse.

    **It was five until #60**, which built `TextRoi` and `Arrow`. Their entries are gone
    from the parametrisation rather than inverted in place, and the two are asserted
    positively in `tests/test_roi_bounds.py` instead — a refusal test that has become an
    "it does not refuse" test says nothing about whether the answer is right.
    """
    stored = roi_decoder.STORED_FREEHAND if subtype in (
        roi_decoder.SUBTYPE_ELLIPSE, roi_decoder.SUBTYPE_ROTATED_RECT) else roi_decoder.STORED_RECT
    with pytest.raises(roi_decoder.NotTranscribed, match=wanted):
        roi_decoder.decode(_header(stored, subtype))


@pytest.mark.parametrize("subtype", [roi_decoder.SUBTYPE_TEXT, roi_decoder.SUBTYPE_ARROW])
def test_the_two_subtypes_60_built_are_no_longer_in_the_refusal_table(subtype):
    """The other side of the parametrisation above, so removing an entry cannot pass quietly.

    A mutation that puts `TEXT` or `ARROW` back into `_REFUSED_SUBTYPE` would make the list
    above longer and nothing shorter — every remaining case would still pass. This is the
    assertion that notices, and it is about the **table** rather than about a decode, so it
    fails on the mutation itself rather than on a downstream box.
    """
    assert subtype not in roi_decoder._REFUSED_SUBTYPE
    assert len(roi_decoder._REFUSED_SUBTYPE) == 3


def test_a_composite_roi_is_refused_by_name():
    """`SHAPE_ROI_SIZE > 0` takes `getShapeRoi` (`:215`, decoded by `:437-459`), a
    float array of path segments — a second decoder inside this one."""
    with pytest.raises(roi_decoder.NotTranscribed, match="ShapeRoi"):
        roi_decoder.decode(_header(shape_size=64))


def test_a_spline_fitted_roi_is_refused_by_name():
    """`options & SPLINE_FIT` reaches `fitSpline` (`:362-363`), which *moves the
    coordinates* — so the bounds PyFiji would report are the unfitted ones."""
    with pytest.raises(roi_decoder.NotTranscribed, match="fitSpline"):
        roi_decoder.decode(
            _polygon_bytes([0, 5, 10], [0, 8, 0], roi_decoder.STORED_TRACED,
                           options=roi_decoder.SPLINE_FIT))


def test_a_bad_magic_is_rejected_as_ij1_rejects_it():
    """`:164-165` — `"This is not an ImageJ ROI"`, on the first two bytes only."""
    with pytest.raises(ValueError, match="not an ImageJ ROI"):
        roi_decoder.decode(b"XXXX" + bytes(124))


def test_an_unrecognised_stored_type_is_rejected_as_ij1_rejects_it():
    """`:350-351` — ij1 throws rather than returning null, and so does this."""
    with pytest.raises(ValueError, match="Unrecognized ROI type: 11"):
        roi_decoder.decode(_header(stored_type=11))


# ---------------------------------------------------------------------------
# 4. The polygon family: bounds come from the coordinates, not the header
# ---------------------------------------------------------------------------
def _polygon_bytes(xs, ys, stored_type=roi_decoder.STORED_TRACED, *, options=0,
                   bounds=(100, 200, 999, 999)) -> bytes:
    """`RoiEncoder`'s polygon layout: header, then n big-endian shorts of x
    *relative to left*, then n of y relative to top (`:272-289`)."""
    n = len(xs)
    b = bytearray(64 + 4 * n)
    b[0:4] = b"Iout"
    struct.pack_into(">h", b, 4, 228)
    b[6] = stored_type
    left, top, w, h = bounds
    struct.pack_into(">4h", b, 8, top, left, top + h, left + w)
    struct.pack_into(">H", b, 16, n)
    struct.pack_into(">h", b, 50, options)
    for i, v in enumerate(xs):
        struct.pack_into(">h", b, 64 + i * 2, v)
    for i, v in enumerate(ys):
        struct.pack_into(">h", b, 64 + 2 * n + i * 2, v)
    return bytes(b)


def test_a_traced_rois_bounds_come_from_its_coordinates_not_its_header():
    """`new PolygonRoi(x, y, n, roiType)` (`:348`) recomputes the bounds.

    The header here claims a 999x999 box; the three points span 0..10 by 0..8 off a
    (100, 200) origin, and it is the points that win. This is the assertion that
    would fail if the coordinate arrays were skipped and the header's box trusted —
    which is the shortcut that *would still pass* the two sample rows' cells, since
    for those two the header and the extremes agree.
    """
    traced = roi_decoder.decode(_polygon_bytes([0, 5, 10], [0, 8, 0]))
    assert traced.type == roi.TRACED_ROI
    assert (traced.x, traced.y, traced.width, traced.height) == (100, 200, 10, 8)
    assert traced.xs == (100, 105, 110)
    assert traced.ys == (200, 208, 200)


def test_a_negative_stored_coordinate_is_clamped_to_zero():
    """`:285-292` — ij1 clamps each relative coordinate at 0 *before* adding the
    origin, so a negative never moves a point left of `left`."""
    clamped = roi_decoder.decode(_polygon_bytes([-4, 5, 10], [0, 8, -1]))
    assert clamped.xs == (100, 105, 110)
    assert clamped.ys == (200, 208, 200)
    assert (clamped.x, clamped.y) == (100, 200)


def test_n_coordinates_falls_back_to_the_int_at_size_when_the_short_is_zero():
    """`:176-177` — `if (n==0) n = getInt(SIZE)`. The short at 16 is 16 bits, so a
    polygon of more than 65535 points stores its count as an int at 18 instead."""
    b = bytearray(_polygon_bytes([0, 5], [0, 8]))
    struct.pack_into(">H", b, 16, 0)      # N_COORDINATES = 0
    struct.pack_into(">i", b, 18, 2)      # SIZE carries it instead
    wide = roi_decoder.decode(bytes(b))
    assert len(wide.xs) == 2


# ---------------------------------------------------------------------------
# 5. The two sample rows, and exactly what they can evidence (#54)
# ---------------------------------------------------------------------------
def _overlay_bytes(cached_sample, label):
    import io
    import zipfile

    import tifffile

    with zipfile.ZipFile(cached_sample(label)) as z:
        data = z.read(z.namelist()[0])
    md = tifffile.TiffFile(io.BytesIO(data)).imagej_metadata or {}
    overlays = md["Overlays"]
    return overlays if isinstance(overlays, list) else [overlays]


def test_hela_cells_one_overlay_roi_is_a_textroi_not_the_rectangle_it_reports(
        cached_sample):
    """`img.ovl=1;0:370,490,271,21` — and the `0:` is **not** a rectangle (#54).

    #54 called this *"1 ROI, type 0 = `RECTANGLE`, the simplest case there is"*, read
    straight off the cell. The bytes say subtype `TEXT`: it is a `TextRoi` carrying
    `SansSerif` PLAIN 14 and the string ImageJ puts on that sample. It reports runtime
    type `0` because `TextRoi extends Roi` and a plain `Roi` **is** `RECTANGLE`, so
    `ovlStr` cannot tell the two apart — which makes this the one row where reading the
    reference key at face value gives exactly the wrong answer.

    The proof it is not a rectangle is the width: the file says **300** and Fiji shows
    **271**, because `updateBounds` re-measured it. That was this row's whole remaining gap,
    and #60 closed it — so the last assertion here is now that the decode **agrees** with
    the cell rather than refusing, and the argument above is what makes that agreement
    meaningful instead of a coincidence of two rectangles.
    """
    blobs = _overlay_bytes(cached_sample, "HeLa Cells (48-bit RGB)")
    assert len(blobs) == 1
    assert struct.unpack_from(">h", blobs[0], roi_decoder.SUBTYPE)[0] == \
        roi_decoder.SUBTYPE_TEXT
    top, left, bottom, right = struct.unpack_from(">4h", blobs[0], roi_decoder.TOP)

    # Read the cell out of the reference rather than quoting it, and split it, so the
    # claim is positive on each field: the **origin agrees** and the **size does not**.
    # That pair is the whole argument — same origin rules out a different ROI, and a
    # different size means something re-measured it after the bytes were read.
    cell = dict(cs.cell_keys(ROWS["HeLa Cells (48-bit RGB)"]["after_a"]))["img.ovl"]
    count, box = cell.split(";")
    kind, numbers = box.split(":")
    cx, cy, cw, ch = (int(v) for v in numbers.split(","))
    assert (count, kind) == ("1", str(roi.RECTANGLE))    # reports as a rectangle...
    assert (cx, cy) == (left, top)                       # ...at the file's own origin
    assert (cw, ch) != (right - left, bottom - top)      # ...and not the file's size
    assert (cw, ch) == (271, 21) and (right - left, bottom - top) == (300, 19)

    # And the decode lands on the cell's box, not the file's — which is the one comparison
    # that could not be made while the subtype refused.
    got = roi_decoder.decode(blobs[0])
    assert (got.type, got.x, got.y, got.width, got.height) == (roi.RECTANGLE, cx, cy, cw, ch)


def test_image_with_overlays_thirteen_rois_are_three_stored_types_and_two_subtypes(
        cached_sample):
    """The count #54 got wrong, pinned so it cannot drift.

    #54 said *"13 ROIs, every one type 4 = `TRACED_ROI`"*. The bytes say three stored types
    and two subtypes: **4 traced + 1 plain rect** come straight from the header and
    coordinates, and **4 `TextRoi` + 4 `Arrow`** have their bounds recomputed outside this
    decoder, by AWT font metrics and by arrowhead geometry.

    **All thirteen decode since #60**, so what this keeps is the *composition* rather than
    the five-of-thirteen split: the two subtype counts and the five plain boxes, which is
    the part #54 got wrong and the part a future ticket scoping work off the cell would get
    wrong again. The boxes of the eight are asserted in `tests/test_roi_bounds.py` against
    ij1's own numbers.
    """
    import io
    import zipfile

    import tifffile

    path = cached_sample("Image with Overlay")
    with zipfile.ZipFile(path) as z:
        data = z.read(z.namelist()[0])
    md = tifffile.TiffFile(io.BytesIO(data)).imagej_metadata or {}
    overlays = md["Overlays"]
    assert len(overlays) == 13

    # Counted off the **bytes**, not off what decoding produced: `TextRoi` and `Arrow` both
    # report an inherited runtime type, so a count taken after the decode could not tell
    # either from plain geometry — which is exactly the mistake #54 made off the cell.
    subtypes = [struct.unpack_from(">h", b, roi_decoder.SUBTYPE)[0] for b in overlays]
    stored = [b[roi_decoder.TYPE] & 255 for b in overlays]
    assert subtypes.count(roi_decoder.SUBTYPE_TEXT) == 4
    assert subtypes.count(roi_decoder.SUBTYPE_ARROW) == 4
    assert sorted(set(stored)) == sorted({roi_decoder.STORED_RECT,
                                         roi_decoder.STORED_LINE,
                                         roi_decoder.STORED_TRACED})

    decoded = [roi_decoder.decode(b) for b in overlays]
    assert len(decoded) == 13

    # The five that come from the header and the coordinates alone, unchanged from #54.
    plain = {(r.type, r.x, r.y, r.width, r.height)
             for r, sub in zip(decoded, subtypes) if sub == 0}
    assert plain == {
        (roi.TRACED_ROI, 402, 99, 110, 162),
        (roi.TRACED_ROI, 230, 112, 144, 122),
        (roi.TRACED_ROI, 77, 208, 127, 145),
        (roi.TRACED_ROI, 267, 333, 123, 144),
        (roi.RECTANGLE, 438, 336, 192, 90),
    }


# ---------------------------------------------------------------------------
# 6. The arms no specimen exercises, pinned so a mutation cannot pass (#54)
# ---------------------------------------------------------------------------
def _line_bytes(x1, y1, x2, y2, *, header_box=(700, 800, 9, 9)) -> bytes:
    """A stored `line` ROI: four big-endian floats at 18..33, and a header box that
    deliberately disagrees with them."""
    b = bytearray(_header(roi_decoder.STORED_LINE, bounds=header_box))
    struct.pack_into(">4f", b, roi_decoder.X1, x1, y1, x2, y2)
    return bytes(b)


def test_a_lines_bounds_come_from_its_endpoints_not_its_header_box():
    """`:252-270` builds `new Line(x1, y1, x2, y2)` from the floats and never looks at
    `left`/`top`, so `Line`'s bounds are derived from the endpoints.

    `single.tif` has no line and neither sample row's lines are plain (all four are
    `Arrow`), so without this the whole arm was unexercised — and reading the header box
    instead would have passed every other test in this file.

    **This test used to expect `(528, 110, 132, 4)`, the bare min/max envelope, and that
    was one pixel short each way.** `Line.updateCoordinates` ends in `setIntBounds`
    (`Line.java:359`), which for a line **rounds** the origin and reaches to
    `floor(far + 1.5)` — because an integer line coordinate is a pixel's *centre*, so the
    pixels `draw` touches run half a pixel past each end. The expectation here was
    hand-derived from the endpoints and nothing measured it until #123's round trip
    disagreed; `docs/wayfinder/roi-encoder-reference.tsv`'s `line` and `linefrac` rows are
    ij1's own answer, 19×28 and 19×29.
    """
    line = roi_decoder.decode(_line_bytes(660.0, 110.0, 528.0, 114.0))
    assert line.type == roi.LINE
    assert (line.x, line.y, line.width, line.height) == (528, 110, 133, 5)
    assert line.bounds == (660.0, 110.0, 528.0, 114.0)   # the endpoints, in file order
    # ...and emphatically not the header's box, which said (700, 800, 9, 9).
    assert (line.x, line.y) != (700, 800)


def test_a_short_below_minus_5000_is_re_read_as_unsigned():
    """`:562-569` — ij1's own quirk, and the reason a coordinate past 32767 survives.

    A stored x of `0xF000` is `-4096` signed, which is **above** the threshold, so it
    stays negative and the polygon arm's clamp turns it into 0. `0xC000` is `-16384`,
    **below** the threshold, so it is re-read as `49152`. Deleting the re-read makes the
    second case clamp to 0 as well, which is what this catches.
    """
    b = bytearray(_polygon_bytes([0, 0], [0, 0], bounds=(0, 0, 9, 9)))
    struct.pack_into(">H", b, roi_decoder.COORDINATES, 0xC000)      # -16384 -> 49152
    struct.pack_into(">H", b, roi_decoder.COORDINATES + 2, 0xF000)  # -4096, stays negative
    got = roi_decoder.decode(bytes(b))
    assert got.xs == (49152, 0)          # re-read, then clamped
    assert roi_decoder._get_short(b"\xc0\x00", 0) == 49152
    assert roi_decoder._get_short(b"\xf0\x00", 0) == -4096


def _with_header2(base: bytes, *, name: str = "", c: int = 0, z: int = 0,
                  t: int = 0) -> bytes:
    """Append a header2 block and point HEADER2_OFFSET at it, as `RoiEncoder` does."""
    b = bytearray(base)
    hdr2 = len(b)
    b.extend(bytes(64))
    struct.pack_into(">i", b, roi_decoder.HEADER2_OFFSET, hdr2)
    struct.pack_into(">i", b, hdr2 + roi_decoder.C_POSITION, c)
    struct.pack_into(">i", b, hdr2 + roi_decoder.Z_POSITION, z)
    struct.pack_into(">i", b, hdr2 + roi_decoder.T_POSITION, t)
    if name:
        offset = len(b)
        b.extend(bytes(2 * len(name)))
        struct.pack_into(">i", b, hdr2 + roi_decoder.NAME_OFFSET, offset)
        struct.pack_into(">i", b, hdr2 + roi_decoder.NAME_LENGTH, len(name))
        for i, ch in enumerate(name):
            struct.pack_into(">H", b, offset + i * 2, ord(ch))
    return bytes(b)


def test_the_name_and_the_czt_position_come_off_header2():
    """`:509-523` for the name, `:201-211` and `:380-381` for the position.

    The position matters beyond bookkeeping: `roi.Roi.on_plane` reads it to decide which
    slice an overlay ROI appears on, so a decoder that dropped it would put every ROI on
    every plane.
    """
    got = roi_decoder.decode(_with_header2(_header(), name="cell 3", c=2, z=5, t=1))
    assert got.name == "cell 3"
    assert (got.channel, got.slice, got.frame) == (2, 5, 1)
    assert got.on_plane(2, 5, 1) and not got.on_plane(1, 5, 1)


def test_a_name_in_the_signed_readers_blind_spot_survives():
    """Java's `(char)getShort(...)` truncates to 16 **unsigned** bits, so every code
    point is a legal name character. Reading a name through the signed `_get_short`
    would hand `chr` a negative and raise.

    **The blind spot is narrower than it looks, and finding its edge is the point.**
    `_get_short`'s own `< -5000` re-read (`:562-569`) already rescues most high code
    points: 0xE000 reads as -8192, which is below the threshold, so it comes back as
    57344 and `chr` is happy. The characters that actually break are the ones whose
    signed reading lands in `[-5000, -1]` — **U+EC78 upwards** — because those stay
    negative. U+FFFD reads as -3.
    """
    assert roi_decoder._get_short(bytes([0xE0, 0x00]), 0) == 57344    # rescued
    assert roi_decoder._get_short(bytes([0xFF, 0xFD]), 0) == -3       # not rescued
    name = chr(0xE000) + chr(0xFFFD)
    got = roi_decoder.decode(_with_header2(_header(), name=name))
    assert got.name == name

def test_a_zero_colour_stays_none_so_the_preference_still_wins():
    """`:425-435` — ij1 treats 0 as unset, which makes transparent black and absent the
    same thing. `roi.Roi.color()` then falls back to the ROI colour preference."""
    got = roi_decoder.decode(_header())
    assert got.stroke_color is None and got.fill_color is None
    assert got.color() == roi.ROI_COLOR
    b = bytearray(_header())
    # `>I` to pack: the file stores 32 bits and `_get_int` reads them signed,
    # so this colour arrives negative and the shifts still have to work.
    struct.pack_into(">I", b, roi_decoder.STROKE_COLOR, 0xFF204060)
    assert roi_decoder.decode(bytes(b)).stroke_color == (0x20, 0x40, 0x60)


def test_a_spline_bit_on_a_rectangle_is_ignored_as_fiji_ignores_it():
    """`:358` and `:362-363` — ij1 gates `fitSpline` on `roi instanceof PolygonRoi`.

    So a stale spline bit on a rect, oval or line does nothing in Fiji, and refusing it
    here would be a **false** refusal under [ADR 0001] — PyJiji declining a file Fiji
    opens fine. The polygon case still refuses, which is the pair.
    """
    rect = roi_decoder.decode(_header(roi_decoder.STORED_RECT,
                                      options=roi_decoder.SPLINE_FIT))
    assert rect.type == roi.RECTANGLE
    with pytest.raises(roi_decoder.NotTranscribed, match="fitSpline"):
        roi_decoder.decode(_polygon_bytes([0, 5, 10], [0, 8, 0],
                                          options=roi_decoder.SPLINE_FIT))


def test_a_sub_pixel_roi_is_refused_rather_than_read_at_integer_precision():
    """`:293-301` reads a second, float copy of the coordinates that supersedes the
    integer ones. No specimen in evidence sets the bit, so this refuses by name instead
    of carrying a branch no measurement covers."""
    with pytest.raises(roi_decoder.NotTranscribed, match="SUB_PIXEL_RESOLUTION"):
        roi_decoder.decode(_polygon_bytes([0, 5, 10], [0, 8, 0],
                                          options=roi_decoder.SUB_PIXEL_RESOLUTION))
