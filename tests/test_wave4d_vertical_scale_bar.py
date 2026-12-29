"""Wave 4D tests: cardinal 90°/270° rotated TextRoi & vertical ScaleBar rendering."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    calibration,
    fonts,
    image_plus,
    image_processor,
    roi as roi_mod,
    roi_decoder,
    scale_bar,
    text_roi,
)
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.raster_painter import RasterPainter


def _make_text_roi(
    x: int,
    y: int,
    text: str,
    *,
    family: str = "SansSerif",
    style: str = "BOLD",
    size: int = 14,
    angle: float = 90.0,
    justification: int = text_roi.LEFT,
    stroke: tuple[int, int, int] = (255, 255, 255),
    fill: tuple[int, int, int] | None = None,
    anti_alias: bool = True,
) -> roi_mod.Roi:
    bx, by, bw, bh = text_roi.update_bounds(x, y, 1, 1, text, size, style, family)
    return roi_mod.Roi(
        x=int(bx),
        y=int(by),
        width=int(bw),
        height=int(bh),
        subtype=roi_decoder.SUBTYPE_TEXT,
        text=text,
        text_font=(family, style, size),
        angle=angle,
        justification=justification,
        anti_alias=anti_alias,
        stroke_color=stroke,
        fill_color=fill,
    )


def test_cardinal_vertical_angle_normalization():
    assert fonts.cardinal_vertical_angle(0.0) == 0
    assert fonts.cardinal_vertical_angle(360.0) == 0
    assert fonts.cardinal_vertical_angle(-360.0) == 0
    assert fonts.cardinal_vertical_angle(90.0) == 90
    assert fonts.cardinal_vertical_angle(-270.0) == 90
    assert fonts.cardinal_vertical_angle(450.0) == 90
    assert fonts.cardinal_vertical_angle(270.0) == 270
    assert fonts.cardinal_vertical_angle(-90.0) == 270
    for non_cardinal in (15.0, 45.0, 180.0, -180.0, 90.5, 269.5):
        assert fonts.cardinal_vertical_angle(non_cardinal) is None


def test_rotated_greyscale_atlas_coverage():
    for family in ("SansSerif", "Serif"):
        for style in ("PLAIN", "BOLD"):
            for size in (9, 10, 12, 14, 15, 16, 18, 20, 24):
                for angle in (90, 270):
                    table = fonts.glyph_pixels_grey(size, style, family, angle=angle)
                    assert table is not None, f"missing {family} {style} {size} @{angle}"
                    first, glyphs = table
                    assert first == 32 and len(glyphs) == 224
                    # ASCII digit '5' and Latin-1 micro sign 'µ' must have ink
                    assert glyphs[ord("5") - first] is not None
                    assert glyphs[ord("\u00b5") - first] is not None
    assert fonts.glyph_pixels_grey(14, "BOLD", "SansSerif", angle=45) is None
    assert fonts.glyph_pixels_grey(13, "BOLD", "SansSerif", angle=90) is None


@pytest.mark.parametrize(
    ("image_type", "dtype", "bg", "dmin", "dmax", "location"),
    [
        (image_plus.GRAY8, np.uint8, 40, None, None, "Lower Right"),
        (image_plus.GRAY8, np.uint8, 40, None, None, "Upper Left"),
        (image_plus.GRAY16, np.uint16, 500, 0.0, 4095.0, "Lower Left"),
        (image_plus.GRAY32, np.float32, 100.0, 0.0, 1000.0, "Upper Right"),
    ],
)
def test_vertical_scale_bar_burns_bar_and_rotated_label_8_16_32bit(
    image_type, dtype, bg, dmin, dmax, location
):
    def _run(hide_text: bool) -> np.ndarray:
        imp = image_plus.ImagePlus(
            "sb_vert",
            np.full((1, 1, 1, 160, 160), bg, dtype=dtype),
            image_type=image_type,
        )
        imp.calibration = calibration.Calibration(1.0, 1.0, unit="\u00b5m")
        if dmin is not None:
            imp.set_display_range(dmin, dmax)
        sb = scale_bar.ScaleBar(imp)
        sb.config.use_overlay = False
        sb.config.h_bar_width = 20.0
        sb.config.v_bar_height = 50.0
        sb.config.bar_thickness_in_pixels = 4
        sb.config.font_size = 14
        sb.config.color = "White"
        sb.config.bcolor = "None"
        sb.config.location = location
        sb.config.show_horizontal = False
        sb.config.show_vertical = True
        sb.config.bold_text = True
        sb.config.hide_text = hide_text
        sb.update_scalebar(True)
        return imp.plane()

    with_label = _run(hide_text=False)
    bar_only = _run(hide_text=True)
    changed_with = int(np.sum(with_label != bg))
    changed_bar = int(np.sum(bar_only != bg))
    assert changed_bar > 0
    assert changed_with > changed_bar + 50


def test_vertical_scale_bar_inverted_greyscale_lut_and_combined_hv():
    inv_pal = np.stack([np.arange(255, -1, -1, dtype=np.uint8)] * 3, axis=1)
    plane = image_processor.Plane(
        np.full((160, 160), 200, dtype=np.uint8), image_plus.GRAY8, palette=inv_pal
    )
    tr = _make_text_roi(
        50, 130, "25 \u00b5m", family="SansSerif", style="PLAIN", size=12, angle=90.0,
        stroke=(255, 128, 0),
    )
    out = scale_bar.ScaleBar.draw_overlay_on_processor(None, [tr], plane).pixels
    assert int(np.sum(out != 200)) > 50

    imp = image_plus.ImagePlus(
        "hv", np.full((1, 1, 1, 180, 180), 60, dtype=np.uint8), image_type=image_plus.GRAY8
    )
    imp.calibration = calibration.Calibration(1.0, 1.0, unit="\u00b5m")
    sb = scale_bar.ScaleBar(imp)
    sb.config.use_overlay = False
    sb.config.h_bar_width = 40.0
    sb.config.v_bar_height = 40.0
    sb.config.font_size = 12
    sb.config.show_horizontal = True
    sb.config.show_vertical = True
    sb.config.bcolor = "None"
    sb.config.location = "Upper Left"
    sb.update_scalebar(True)
    assert int(np.sum(imp.plane() != 60)) > 400


def test_flatten_rgb_and_8bit_with_90_and_270_text_rois_and_fill():
    bg_px = np.uint32(0xFF000000 | (20 << 16) | (40 << 8) | 60)
    imp = image_plus.ImagePlus(
        "rgb", np.full((1, 1, 1, 160, 160), bg_px, dtype=np.uint32), image_type=image_plus.COLOR_RGB
    )
    r90 = _make_text_roi(
        40, 130, "50 \u00b5m", family="SansSerif", style="BOLD", size=14,
        angle=90.0, stroke=(255, 255, 0), fill=(0, 0, 0),
    )
    r270 = _make_text_roi(
        110, 30, "20 \u00b5m\nZ", family="Serif", style="BOLD", size=14,
        angle=270.0, justification=text_roi.CENTER, stroke=(0, 255, 255), fill=(10, 10, 10),
    )
    imp.overlay = [r90, r270]
    flat = imp.flatten().plane()
    # Both rotated fill boxes must land on their rotated device rectangles:
    # 90°: x in [sx, sx+sh), y in [sy-sw, sy)
    assert int(flat[130 - 1, 40] & np.uint32(0xFFFFFF)) == 0
    # 270°: x in [sx-sh, sx), y in [sy, sy+sw)
    assert int(flat[30, 110 - 1] & np.uint32(0xFFFFFF)) == ((10 << 16) | (10 << 8) | 10)
    # Yellow (90°) and Cyan (270°) text ink must appear inside their respective rotated boxes
    r_ch = (flat >> 16) & np.uint32(0xFF)
    g_ch = (flat >> 8) & np.uint32(0xFF)
    b_ch = flat & np.uint32(0xFF)
    assert np.any((r_ch[80:130, 40:65] > 200) & (g_ch[80:130, 40:65] > 200) & (b_ch[80:130, 40:65] < 40))
    assert np.any((r_ch[30:90, 65:110] < 40) & (g_ch[30:90, 65:110] > 200) & (b_ch[30:90, 65:110] > 200))

    # -90° must match +270° bit-for-bit
    p_a = RasterPainter(160, 160)
    p_b = RasterPainter(160, 160)
    r_pos = _make_text_roi(110, 30, "20 \u00b5m", angle=270.0, stroke=(255, 255, 255))
    r_neg = _make_text_roi(110, 30, "20 \u00b5m", angle=-90.0, stroke=(255, 255, 255))
    roi_mod.draw_roi(p_a, r_pos.x, r_pos.y, r_pos.width, r_pos.height, 1.0, False, roi=r_pos)
    roi_mod.draw_roi(p_b, r_neg.x, r_neg.y, r_neg.width, r_neg.height, 1.0, False, roi=r_neg)
    assert np.array_equal(p_a.buffer, p_b.buffer)


def test_non_cardinal_and_opaque_rgb_rotated_text_still_refuse():
    for bad_angle in (45.0, 180.0):
        tr = _make_text_roi(60, 80, "10 \u00b5m", angle=bad_angle)
        plane8 = image_processor.Plane(np.zeros((120, 120), dtype=np.uint8), image_plus.GRAY8)
        with pytest.raises(NotTranscribed):
            scale_bar.ScaleBar.draw_overlay_on_processor(None, [tr], plane8)

        painter = RasterPainter(120, 120)
        with pytest.raises(NotTranscribed):
            roi_mod.draw_roi(painter, tr.x, tr.y, tr.width, tr.height, 1.0, False, roi=tr)

    # Direct RasterPainter.draw_string with non-cardinal angle also refuses
    rp = RasterPainter(80, 80)
    rp.set_font(14, True, "SansSerif")
    with pytest.raises(NotTranscribed):
        rp.draw_string("50", 20, 40, angle=45)

    # Opaque RGB ColorProcessor.drawOverlay with 90° TextRoi stays honestly refused (#612)
    tr90 = _make_text_roi(40, 100, "50 \u00b5m", angle=90.0)
    plane_rgb = image_processor.Plane(
        np.full((120, 120), np.uint32(0xFF000000), dtype=np.uint32), image_plus.COLOR_RGB
    )
    with pytest.raises(NotTranscribed, match="#612"):
        scale_bar.ScaleBar.draw_overlay_on_processor(None, [tr90], plane_rgb)

    # ADR 0001: un-antialiased rotated text has no measured stencil and must refuse honestly
    rp_no_aa = RasterPainter(80, 80)
    rp_no_aa.set_font(12, False, "SansSerif")
    rp_no_aa.set_text_antialias(False)
    with pytest.raises(NotTranscribed, match="un-antialiased rotated"):
        rp_no_aa.draw_string("50", 20, 60, angle=90)

    tr90_no_aa = _make_text_roi(40, 100, "50", angle=90.0)
    tr90_no_aa.anti_alias = False
    plane8 = image_processor.Plane(np.zeros((120, 120), dtype=np.uint8), image_plus.GRAY8)
    with pytest.raises(NotTranscribed, match="un-antialiased rotated"):
        scale_bar.ScaleBar.draw_overlay_on_processor(None, [tr90_no_aa], plane8)
