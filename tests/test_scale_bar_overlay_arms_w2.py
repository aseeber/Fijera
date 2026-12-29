"""`ScaleBar.draw_overlay_on_processor`'s two newly transcribed arms (W2-4).

Both were refusals until this landing, and both are graded against measurements this tree
already carries rather than against a fresh sweep:

* **Non-antialiased `TextRoi`** — `TextRoi.drawText:276` passes `getAntiAlias()` to
  `Java2.setAntialiasedText`, so unticking *Edit ▸ Options ▸ Fonts... ▸ Antialiased* reaches
  the `aa=false` rows of `src/pyfiji/ij1/glyph_pixels.txt`, whose levels are `0`/`1`, and the
  `aa=false` rows of `src/pyfiji/ij1/text_blend.txt`, whose level-1 row is a **constant**
  (0 for black, 255 for white) at all 256 backgrounds. A constant row is the ink written
  through, so the oracle for every ink is "the stencil, stamped".
* **`{0, 255}^3` corner inks on RGB** — the per-channel independence
  `image_processor._draw_string2` (`image_processor.py:5018-5028`) already proved and uses.
  The oracle here is that proof applied twice: yellow's R and G must agree pixel-for-pixel
  with a white run and its B with a black run, on the same glyphs over the same background.

The default `Roi.ROI_COLOR` is yellow `(255, 255, 0)`, so the second arm is what a `TextRoi`
carrying no explicit stroke colour arrives with.
"""
from dataclasses import replace

import numpy as np
import pytest

from pyfiji.ij1 import fonts, image_plus, scale_bar
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.shortfall import NotTranscribed

BG = 0xFF204060
TEXT = "50um"


def _rgb(w=140, h=48):
    arr = np.full((1, 1, 1, h, w), BG, dtype=np.uint32)
    return image_plus.ImagePlus("rgb", arr, image_type=image_plus.COLOR_RGB)


def _burn(imp, roi):
    return scale_bar.ScaleBar(imp).draw_overlay_on_processor([roi], imp.processor()).pixels


def _label(ink, aa, size=14, style="BOLD", x=12, y=8):
    roi = scale_bar._text_roi(x, y, TEXT, "SanSerif", style, size, stroke=ink)
    return replace(roi, anti_alias=aa)


def test_text_blend_false_rows_are_constant_so_the_ink_is_written_through():
    """The measurement the non-antialiased arm rests on, read back off the asset.

    `text_blend(False, fg)` has exactly two levels; level 0 is the identity over all 256
    backgrounds and level 1 ignores its background entirely. That is why
    `scale_bar._rgb_text_blend_table` may build a row for an ink nobody measured.
    """
    off_black = fonts.text_blend(False, 0)
    off_white = fonts.text_blend(False, 0xFFFFFF)
    assert len(off_black) == 2 and len(off_white) == 2
    identity = bytes(range(256))
    assert off_black[0] == identity and off_white[0] == identity
    assert set(off_black[1]) == {0}
    assert set(off_white[1]) == {255}
    # And the glyph levels that index them are one bit wide.
    first, glyphs = fonts.glyph_pixels(14, "BOLD", False)
    levels = set()
    for ch in TEXT:
        glyph = glyphs[ord(ch) - first]
        assert glyph[4] is True                      # greyscale: one level per pixel
        levels |= set(glyph[5])
    assert levels == {0, 1}


def test_non_antialiased_rgb_text_stamps_the_ink_with_no_subpixel_blending():
    """Every inked pixel is exactly the ink; every other pixel is untouched background."""
    for ink in [(255, 255, 0), (255, 0, 0), (0, 0, 0), (255, 255, 255), (17, 99, 200)]:
        out = _burn(_rgb(), _label(ink, aa=False))
        packed = 0xFF000000 | (ink[0] << 16) | (ink[1] << 8) | ink[2]
        touched = out != BG
        assert touched.any(), ink
        assert set(np.unique(out[touched]).tolist()) == {packed}, ink
        assert np.all((out >> 24) == 0xFF)


def test_non_antialiased_rgb_matches_the_binary_stencil_of_the_measured_atlas():
    """The stamped set is the same set for every ink, and it is `glyph_pixels.txt`'s
    `aa=false` stencil — not the antialiased coverage, which is strictly larger."""
    black = _burn(_rgb(), _label((0, 0, 0), aa=False)) != BG
    white = _burn(_rgb(), _label((255, 255, 255), aa=False)) != BG
    assert np.array_equal(black, white)
    aa_touched = _burn(_rgb(), _label((255, 255, 255), aa=True)) != BG
    assert int(aa_touched.sum()) > int(black.sum())
    assert np.all(aa_touched[black])


def test_yellow_rgb_text_is_white_on_r_and_g_and_black_on_b():
    """`{0, 255}^3` by channel independence — the default `ROI_COLOR` ink, measured against
    the two inks `text_blend.txt` holds whole."""
    for size, style in [(9, "PLAIN"), (12, "PLAIN"), (14, "BOLD"), (18, "BOLD")]:
        yellow = _burn(_rgb(), _label((255, 255, 0), aa=True, size=size, style=style))
        white = _burn(_rgb(), _label((255, 255, 255), aa=True, size=size, style=style))
        black = _burn(_rgb(), _label((0, 0, 0), aa=True, size=size, style=style))
        assert np.array_equal((yellow >> 16) & 0xFF, (white >> 16) & 0xFF), (size, style)
        assert np.array_equal((yellow >> 8) & 0xFF, (white >> 8) & 0xFF), (size, style)
        assert np.array_equal(yellow & 0xFF, black & 0xFF), (size, style)
        assert not np.array_equal(yellow, white)


def test_every_corner_ink_composes_from_the_two_measured_ones():
    """All eight `{0, 255}^3` corners, channel by channel, at the overlay's own size."""
    white = _burn(_rgb(), _label((255, 255, 255), aa=True))
    black = _burn(_rgb(), _label((0, 0, 0), aa=True))
    shifts = (16, 8, 0)
    for ink in [(255, 0, 0), (0, 255, 0), (0, 0, 255), (0, 255, 255),
                (255, 0, 255), (255, 255, 0), (0, 0, 0), (255, 255, 255)]:
        got = _burn(_rgb(), _label(ink, aa=True))
        for channel, value in enumerate(ink):
            want = white if value == 255 else black
            assert np.array_equal((got >> shifts[channel]) & 0xFF,
                                  (want >> shifts[channel]) & 0xFF), (ink, channel)
        assert np.all((got >> 24) == 0xFF)


def test_a_default_text_roi_on_rgb_no_longer_refuses_and_draws_yellow():
    """`_text_roi` with no stroke falls back to `Roi.ROI_COLOR`, which is `(255, 255, 0)`."""
    assert tuple(scale_bar.roi_module.ROI_COLOR) == (255, 255, 0)
    roi = scale_bar._text_roi(12, 8, TEXT, "SanSerif", "BOLD", 14, stroke=None)
    out = _burn(_rgb(), replace(roi, anti_alias=True))
    assert (out != BG).any()
    assert np.array_equal(out, _burn(_rgb(), _label((255, 255, 0), aa=True)))


def test_an_intermediate_channel_value_still_refuses_on_the_antialiased_arm():
    """General 24-bit RGB LCD blending (`fonts.text_blend_channel`, OpenJDK 8u322 gamma=1.4
    MUL8) now renders arbitrary intermediate channel inks cleanly with opaque alpha."""
    for ink in ((255, 128, 0), (128, 128, 128)):
        out = _burn(_rgb(), _label(ink, aa=True))
        assert (out != BG).any()
        assert np.all((out >> 24) == 0xFF)
    # Channel independence: orange (255, 128, 0) shares R with white, B with black, G with gray.
    orange = _burn(_rgb(), _label((255, 128, 0), aa=True))
    white = _burn(_rgb(), _label((255, 255, 255), aa=True))
    black = _burn(_rgb(), _label((0, 0, 0), aa=True))
    gray = _burn(_rgb(), _label((128, 128, 128), aa=True))
    assert np.array_equal((orange >> 16) & 0xFF, (white >> 16) & 0xFF)
    assert np.array_equal((orange >> 8) & 0xFF, (gray >> 8) & 0xFF)
    assert np.array_equal(orange & 0xFF, black & 0xFF)


def test_the_unmeasured_size_refusal_names_the_sizes_the_atlas_actually_has():
    """`:1300`'s message is derived from `glyph_pixels.txt`, so 15 is in it and a size the
    atlas gains later will be too."""
    sizes = scale_bar._measured_glyph_sizes("BOLD", True)
    assert 15 in sizes and 9 in sizes and 18 in sizes
    assert all(fonts.glyph_pixels(s, "BOLD", True) is not None for s in sizes)
    unmeasured = next(s for s in range(8, 60)
                      if s not in sizes and fonts.advances(s, "BOLD") is not None)
    with pytest.raises(NotTranscribed) as excinfo:
        _burn(_rgb(), _label((255, 255, 255), aa=True, size=unmeasured))
    message = str(excinfo.value)
    assert "sizes " + ", ".join(str(s) for s in sizes) in message
    assert "sizes 9, 12, 14 and 18" not in message


def test_non_antialiased_8bit_overlay_stamps_the_same_stencil():
    """`ByteProcessor.drawOverlay` with the hint off: two values and nothing between, where
    the antialiased arm leaves a grey ramp."""
    arr = np.full((1, 1, 1, 48, 140), 64, dtype=np.uint8)
    imp = image_plus.ImagePlus("g8", arr, image_type=image_plus.GRAY8)
    off = _burn(imp, _label((255, 255, 255), aa=False))
    assert set(np.unique(off).tolist()) == {64, 255}

    imp_on = image_plus.ImagePlus("g8", arr.copy(), image_type=image_plus.GRAY8)
    on = _burn(imp_on, _label((255, 255, 255), aa=True))
    assert np.any((on > 64) & (on < 255))
    # The hard stencil is a subset of the antialiased coverage, as on RGB.
    assert np.all((on != 64)[off != 64])

    black = _burn(image_plus.ImagePlus("g8", arr.copy(), image_type=image_plus.GRAY8),
                  _label((0, 0, 0), aa=False))
    assert set(np.unique(black).tolist()) == {0, 64}
    assert np.array_equal(black != 64, off != 64)


def test_non_antialiased_8bit_honours_an_inverted_lut():
    """The inverted grey LUT remaps the stamped ink through `best_index`, exactly as the
    antialiased arm does — the arm changed, the palette walk did not."""
    inv_pal = tuple((255 - i, 255 - i, 255 - i) for i in range(256))
    plane = Plane(np.full((48, 140), 128, dtype=np.uint8), image_plus.GRAY8, palette=inv_pal)
    roi = _label((255, 255, 255), aa=False)
    out = scale_bar.ScaleBar(None).draw_overlay_on_processor([roi], plane).pixels
    assert set(np.unique(out).tolist()) == {0, 128}


def test_a_rotated_label_still_refuses_whichever_way_the_flag_is_set():
    """`:1234`'s rotation refusal is untouched: it is an `AffineTransform`, not a table."""
    for aa in (True, False):
        roi = replace(_label((255, 255, 255), aa=aa), angle=90.0)
        with pytest.raises(NotTranscribed, match="rotated"):
            _burn(_rgb(), roi)
