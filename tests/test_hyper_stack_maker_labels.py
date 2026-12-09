"""`HyperStackMaker.labelHyperstack` against ij1's own answer, plane by plane.

Every number below came off `ij-1.54p.jar` under the bundled Zulu 8 `jjs`, driven from a
Python `subprocess` on offscreen `BufferedImage`s only -- no `new ij.ImageJ()`, no `show()`,
`System.exit(0)` at the end. The run is *not* `-Djava.awt.headless=true`, for the reason
`tools/glyph_pixels_survey.py:3-13` gives: `:131`'s `drawString` is LCD HRGB text and a
headless JVM rasterises it differently, so a headless oracle would grade the wrong pixels.

The digest is `glyph_pixels_survey._digest`'s: every pixel as a 4-byte big-endian **signed**
int, because the reference writes `px[i] | 0` over a Java `byte[]`/`short[]`/`int[]` and a
white byte is -1 there. 32-bit goes through `Float.floatToIntBits`, which is `view(int32)`.

[#370](https://github.com/aseeber/PyFiji/issues/370).
"""
from __future__ import annotations

import hashlib

import numpy as np
import pytest

from pyfiji.ij1 import hyper_stack_maker, image_stack
from pyfiji.ij1.ij import IJ


def _digest(pixels) -> str:
    md = hashlib.sha256()
    a = np.asarray(pixels)
    if a.dtype == np.uint8:
        vals = a.astype(np.int8).ravel()
    elif a.dtype == np.uint16:
        vals = a.view(np.int16).astype(np.int32).ravel()
    elif a.dtype == np.float32:
        vals = a.view(np.int32).ravel()
    else:
        vals = a.astype(np.uint32).view(np.int32).ravel()
    for v in vals.tolist():
        md.update(int(v).to_bytes(4, "big", signed=True))
    return md.hexdigest()[:8]


def _make(type_word, w, h, c, z, t):
    return IJ.create_image_hyperstack("HS", type_word + " ramp label color", w, h, c, z, t)


#: `jjs` over `ij-1.54p.jar`, 180x120 c=2 z=2 t=2, one digest per plane. The whole plane,
#: so each one carries the two black bands, the 25-pixel ramp strip, the 24 px text and --
#: on everything but RGB -- the four embedded squares.
ORACLE_PLANES = {
    "8-bit": ("b6d532c9", "0e31d7b5", "8c034997", "862805db",
              "3a2d49e7", "d2b66b9b", "f5784df1", "e7b6078d"),
    "16-bit": ("2a561caa", "fb8cd9a1", "4b32b4fd", "5f867225",
               "a50eddc7", "7e9e1151", "ddb996b1", "8f36e156"),
    "32-bit": ("c39feaa4", "fd4bb709", "452df091", "04171028",
               "6f2bf11c", "ef7a3d78", "50133f4b", "9d7cd1a7"),
    # **The RGB stack repeats after four planes, and the clipping is why.** The label is 305
    # px wide (`getStringWidth` of the 24 px text) on a 180-wide plane, so `drawString2`'s
    # `setRoi(cxx, cy-h, w, h)` at `ImageProcessor.java:1457` clips the box to 175 and the
    # `i=` field never reaches a pixel. Planes 5-8 differ from 1-4 only in that field, so
    # their pixels are identical -- ij1's own answer, and the reason the 400x300 case below
    # is the one that grades the index.
    "RGB": ("9c9670cd", "3829acee", "4b7401e0", "f540ef8b",
            "9c9670cd", "3829acee", "4b7401e0", "f540ef8b"),
}


@pytest.mark.parametrize("type_word", ["8-bit", "16-bit", "32-bit", "RGB"])
def test_every_plane_matches_ij1(type_word):
    """`:102-169` over a 2/2/2 hyperstack, in all four depths."""
    imp = _make(type_word, 180, 120, 2, 2, 2)
    stack = image_stack.stack_of(imp)
    got = tuple(_digest(stack.get_pixels(i)) for i in range(1, stack.size() + 1))
    assert got == ORACLE_PLANES[type_word]


@pytest.mark.parametrize("type_word", ["8-bit", "16-bit", "32-bit", "RGB"])
def test_slice_labels_carry_their_own_quotes(type_word):
    """`:103-104` — `"\\""+channel+","+slice+","+frame+"\\""`, quotes inside the string."""
    imp = _make(type_word, 180, 120, 2, 2, 2)
    stack = image_stack.stack_of(imp)
    assert [stack.get_slice_label(i) for i in range(1, 9)] == [
        '"1,1,1"', '"2,1,1"', '"1,2,1"', '"2,2,1"',
        '"1,1,2"', '"2,1,2"', '"1,2,2"', '"2,2,2"']


def test_the_sixty_plane_default_geometry():
    """The dialog's own shipped default — 400x300, 3/4/5 — which is 60 planes (`:98`)."""
    imp = _make("8-bit", 400, 300, 3, 4, 5)
    stack = image_stack.stack_of(imp)
    assert stack.size() == 60
    assert _digest(stack.get_pixels(1)) == "1f95257e"
    assert _digest(stack.get_pixels(2)) == "57812438"
    assert _digest(stack.get_pixels(3)) == "fc72e2f6"
    assert _digest(stack.get_pixels(4)) == "ad3f3d05"
    assert _digest(stack.get_pixels(60)) == "648ecf12"
    assert stack.get_slice_label(60) == '"3,4,5"'
    assert len(imp.get_overlay()) == 61                       # 60 labels + the help box


@pytest.mark.parametrize("type_word,outline", [
    ("8-bit", 255), ("16-bit", 65535), ("32-bit", 1.0)])
def test_embedded_squares_and_their_outlines(type_word, outline):
    """`:133-145` — `setValue` writes the raw number, `setColor(white)` the outline.

    The four squares sit at `yloc=60` (`:135`'s `yloc += 30`) and `x = 20*k` for
    `k = 1, 3, 5, 7`, so their centres are 30, 70, 110 and 150. Plane 1 is `c=1, z=1, t=1,
    i=1`, which is why every one of the four reads 1 -- the test that tells them apart is
    the whole-plane digest above.

    **The outline is the finding.** `setColor(Color.white)` is `getBestIndex` and then the
    display range on 16- and 32-bit (`ShortProcessor.java:999`), so a 16-bit ramp's white is
    65535 and a 32-bit ramp's is 1.0, not 255 and not 4294967295. ij1 agrees to the value.
    """
    imp = _make(type_word, 180, 120, 2, 2, 2)
    px = image_stack.stack_of(imp).get_processor(1).pixels
    assert [px[70][x] for x in (30, 70, 110, 150)] == [1, 1, 1, 1]
    assert px[60][20] == outline


def test_rgb_embeds_nothing_and_gets_no_help_box():
    """`:133`'s `if (!rgb)` and `:148`'s `i==1 && hyperstack && !rgb`, both negative."""
    imp = _make("RGB", 180, 120, 2, 2, 2)
    px = image_stack.stack_of(imp).get_processor(1).pixels
    # Row 60 is below the `yloc+25` seam, so the second black fill owns it.
    assert int(px[60][30]) == 0xFF000000
    assert len(imp.get_overlay()) == 8                        # eight labels, no help box


def test_the_help_box_is_added_once_and_second():
    """`:148-158` — on plane 1 only, and `overlay.add` puts it at index **1**.

    `:130` adds that plane's own label first, so the help box lands between the labels for
    planes 1 and 2 rather than at either end. Its font is 14 px above 399 wide and 12 below
    (`:153`), and its position is `(0, 1, 1)` (`:156`) — channel 0, which is every channel.
    """
    imp = _make("8-bit", 180, 120, 2, 2, 2)
    overlay = imp.get_overlay()
    assert len(overlay) == 9
    help_roi = overlay[1]
    assert help_roi.text == hyper_stack_maker.HELP_MESSAGE
    assert (help_roi.x, help_roi.y) == (25, 90)
    assert (help_roi.width, help_roi.height) == (241, 66)
    assert help_roi.text_font == ("SansSerif", "PLAIN", 12)   # 180 <= 399
    assert (help_roi.c_position(), help_roi.z_position(),
            help_roi.t_position()) == (0, 1, 1)
    wide = _make("8-bit", 400, 300, 3, 4, 5)
    assert wide.get_overlay()[1].text_font == ("SansSerif", "PLAIN", 14)   # 400 > 399


def test_label_rois_are_one_box_at_one_place():
    """`:124-127` — `new TextRoi(5, yloc-28, text, font)`, so every label is at `5, 2`."""
    imp = _make("8-bit", 180, 120, 2, 2, 2)
    overlay = imp.get_overlay()
    labels = [overlay[0], *list(overlay[2:])]
    assert [r.text for r in labels] == [
        "c={:03d}, z={:03d}, t={:03d}, i={:04d}".format(*czti) for czti in (
            (1, 1, 1, 1), (2, 1, 1, 2), (1, 2, 1, 3), (2, 2, 1, 4),
            (1, 1, 2, 5), (2, 1, 2, 6), (1, 2, 2, 7), (2, 2, 2, 8))]
    for roi in labels:
        assert (roi.x, roi.y, roi.width, roi.height) == (5, 2, 305, 34)
        assert roi.stroke_color == (255, 255, 255)            # :125
        assert roi.text_font == ("SansSerif", "PLAIN", 24)    # :119-120
    assert [(r.c_position(), r.z_position(), r.t_position()) for r in labels] == [
        (1, 1, 1), (2, 1, 1), (1, 2, 1), (2, 2, 1),
        (1, 1, 2), (2, 1, 2), (1, 2, 2), (2, 2, 2)]           # :127


def test_a_non_hyperstack_gets_the_bare_index_and_a_flat_position():
    """`:122-123` and `:128-129` — `c=1, z=3, t=1` is three dimensions, not four.

    `isHyperStack` is `nDimensions()>3` (`ImagePlus.java:1296-1298`), so this stack is not
    one: the text is `IJ.pad(i,4)` alone and the ROI takes `setPosition(i)`, the flat index.
    The help box is skipped for the same reason (`:148`), leaving three ROIs for three
    planes.
    """
    imp = _make("8-bit", 180, 120, 1, 3, 1)
    assert imp.is_hyperstack() is False
    stack = image_stack.stack_of(imp)
    assert tuple(_digest(stack.get_pixels(i)) for i in (1, 2, 3)) == (
        "a1d01d87", "bcda0558", "3fa8804a")
    overlay = imp.get_overlay()
    assert len(overlay) == 3
    assert [r.text for r in overlay] == ["0001", "0002", "0003"]
    assert [r.get_position() for r in overlay] == [1, 2, 3]   # :129
    assert [(r.x, r.y, r.width, r.height) for r in overlay] == [(5, 2, 54, 34)] * 3
    # The slice labels still carry the full triple: `:103` does not read `hyperstack`.
    assert [stack.get_slice_label(i) for i in (1, 2, 3)] == ['"1,1,1"', '"1,2,1"', '"1,3,1"']


def test_the_middle_strip_is_not_filled():
    """`:110-113` leave rows `yloc .. yloc+24` alone, and the ramp shows through.

    A 400-wide 8-bit ramp runs 0..255 left to right, so row 40 — inside the 25-pixel strip —
    is still the ramp where row 10 and row 100 are black. That strip is the only part of the
    original image any labelled hyperstack keeps.
    """
    imp = _make("8-bit", 400, 300, 1, 1, 1)
    px = image_stack.stack_of(imp).get_processor(1).pixels
    assert int(px[10][399]) == 0                              # :110-111, the top band
    assert int(px[54][399]) == 255                            # the last kept row
    assert int(px[55][399]) == 0                              # :112-113, the bottom band
    assert int(px[40][0]) == 0 and int(px[40][399]) == 255    # the ramp, untouched


def test_the_composite_colors_are_the_eight_ij1_slots():
    """`CompositeImage.java:15` — eight slots and seven colours, white twice."""
    assert len(hyper_stack_maker.COMPOSITE_COLORS) == 8
    assert hyper_stack_maker.COMPOSITE_COLORS[0] == (255, 0, 0)
    assert hyper_stack_maker.COMPOSITE_COLORS[3] == (255, 255, 255)
    assert hyper_stack_maker.COMPOSITE_COLORS[7] == (255, 255, 255)


def test_pad_never_truncates():
    """`IJ.pad(int, int)`, IJ.java:1053-1059 — a `while`, so a long number comes back whole."""
    assert hyper_stack_maker._pad(1, 3) == "001"
    assert hyper_stack_maker._pad(1000, 3) == "1000"
    assert hyper_stack_maker._pad(1, 4) == "0001"
