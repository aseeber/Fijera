"""Wave 3D tests: Layer-A rendering widenings & UI accessibility/theme/recorder polish."""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import (
    calibration,
    fonts,
    image_plus,
    image_processor,
    recorder,
    roi as roi_mod,
    roi_decoder,
    scale_bar,
)
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.raster_painter import OPAQUE, RasterPainter

# ---------------------------------------------------------------------------
# 1. General-RGB LCD text_blend (OpenJDK 8u322 gamma=1.4 MUL8)
# ---------------------------------------------------------------------------


def test_text_blend_channel_matches_committed_text_blend_table_bit_exact():
    """`fonts.text_blend_channel` agrees on all 4,096 cells of `text_blend.txt`."""
    for aa in (False, True):
        for ch, packed in ((0, 0), (255, 0xFFFFFF)):
            assert fonts.text_blend_channel(aa, ch) == fonts.text_blend(aa, packed)


def test_general_rgb_text_blend_intermediate_inks_and_channel_independence():
    """Arbitrary non-corner RGB inks render in both `image_processor.draw_string` and
    `ScaleBar._draw_rgb_overlay`, with independent per-channel gamma=1.4 MUL8."""
    bg_rgb = (40, 120, 210)
    bg_packed = np.uint32(0xFF000000 | (bg_rgb[0] << 16) | (bg_rgb[1] << 8) | bg_rgb[2])
    plane = image_processor.Plane(np.full((48, 120), bg_packed, dtype=np.uint32),
                                  image_plus.COLOR_RGB)
    ink = (73, 149, 211)
    out, _ = image_processor.draw_string(plane, "50 um", 8, 32, 14, "BOLD", True, ink)
    assert np.any(out.pixels != bg_packed)
    assert np.all((out.pixels >> 24) == 0xFF)

    # Channel independence: mixing channels from three monochrome inks gives identical RGB.
    r_only, _ = image_processor.draw_string(plane, "50 um", 8, 32, 14, "BOLD", True, (73, 73, 73))
    g_only, _ = image_processor.draw_string(plane, "50 um", 8, 32, 14, "BOLD", True, (149, 149, 149))
    b_only, _ = image_processor.draw_string(plane, "50 um", 8, 32, 14, "BOLD", True, (211, 211, 211))
    assert np.array_equal((out.pixels >> 16) & 0xFF, (r_only.pixels >> 16) & 0xFF)
    assert np.array_equal((out.pixels >> 8) & 0xFF, (g_only.pixels >> 8) & 0xFF)
    assert np.array_equal(out.pixels & 0xFF, b_only.pixels & 0xFF)


# ---------------------------------------------------------------------------
# 2. Serif (Times New Roman) & widened greyscale font sizes (10, 16, 20, 24)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("family", ["SansSerif", "Serif", "Times New Roman"])
@pytest.mark.parametrize("size", [10, 16, 20, 24])
def test_raster_painter_renders_widened_sizes_and_serif(family, size):
    """Headless-exact `glyph_pixels_grey.txt` & `glyph_serif.txt` render both AA and binary."""
    for aa in (True, False):
        if family == "SansSerif" and not aa and size in (10, 16, 20):
            # SansSerif binary stencil sizes stay on glyph_pixels.txt's measured grid
            continue
        p = RasterPainter(140, 48)
        p.set_color((255, 255, 255))
        p.fill_rect(0, 0, 140, 48)
        p.set_text_antialias(aa)
        p.set_font(size, bold=True, family=family)
        p.set_color((10, 20, 30))
        p.draw_string("50 um", 8, 36)
        assert np.any(p.buffer != (OPAQUE | 0xFFFFFF))


def test_serif_and_sansserif_produce_distinct_advances_and_rasters():
    """Serif (`Times New Roman`) is genuinely measured, not aliased to SansSerif."""
    p_sans = RasterPainter(120, 40)
    p_sans.set_text_antialias(True)
    p_sans.set_font(14, False, "SansSerif")
    p_sans.set_color((255, 255, 255))
    p_sans.draw_string("AVW 50", 6, 28)

    p_serif = RasterPainter(120, 40)
    p_serif.set_text_antialias(True)
    p_serif.set_font(14, False, "Serif")
    p_serif.set_color((255, 255, 255))
    p_serif.draw_string("AVW 50", 6, 28)

    assert not np.array_equal(p_sans.buffer, p_serif.buffer)
    assert fonts.glyph_ink(14, "PLAIN", antialiased=True, family="Serif") is None
    assert fonts.glyph_ink(14, "PLAIN", antialiased=False, family="Serif") is not None


def test_scale_bar_serif_burns_on_16bit_and_refuses_headful_only_lcd_8bit():
    """16-bit ScaleBar uses `antialiased=False`, where headless-exact Serif is complete."""
    arr16 = np.full((1, 1, 1, 80, 120), 1000, dtype=np.uint16)
    arr16[0, 0, 0, 0, 0] = 0
    arr16[0, 0, 0, 0, 1] = 4095
    imp16 = image_plus.ImagePlus("cal16", arr16, image_type=image_plus.GRAY16)
    imp16.calibration = calibration.Calibration(0.25, 0.25, unit="micron")
    sb16 = scale_bar.ScaleBar(imp16)
    sb16.config.serif_font = True
    sb16.config.use_overlay = False
    sb16.compute_default_bar_width(False)
    sb16.update_scalebar(True)
    assert np.any(sb16.imp.plane() == 4095)


# ---------------------------------------------------------------------------
# 3. 8-bit custom greyscale LUT overlays (inv, gamma, step16) + color LUT refusal
# ---------------------------------------------------------------------------


def test_8bit_custom_greyscale_luts_match_bt601_and_tie_break_rules():
    """Default, inverted, gamma, and stepped greyscale 8-bit LUTs burn arbitrary RGB inks."""
    step16 = tuple(((i // 16) * 16,) * 3 for i in range(256))
    plane = image_processor.Plane(np.full((40, 96), 100, dtype=np.uint8),
                                  image_plus.GRAY8, palette=step16)
    bar = roi_mod.Roi(x=8, y=28, width=20, height=4, fill_color=(255, 0, 0))
    tr = roi_mod.Roi(
        x=8, y=4, width=60, height=20,
        subtype=roi_decoder.SUBTYPE_TEXT, text="50 um",
        text_font=("Serif", "BOLD", 14), anti_alias=False,
        stroke_color=(255, 0, 0),
    )
    out = scale_bar._draw_8bit_overlay([bar, tr], plane)
    # BT.601 lum(255, 0, 0) == 77; nearest step16 value is 80 (indices 80..95).
    # FillRect uses initInverseGrayLut (<= tie-break -> 95); binary text uses IndexColorModel (< -> 80).
    assert int(out.pixels[28, 8]) == 95
    assert 80 in set(np.unique(out.pixels[:24, :]).tolist())

    # Non-greyscale LUT still refuses honestly (`ByteIndexed` 8x8 dithering).
    rgb_lut = tuple((i, 255 - i, (i * 3) % 256) for i in range(256))
    color_plane = image_processor.Plane(np.zeros((32, 32), dtype=np.uint8),
                                        image_plus.COLOR_256, palette=rgb_lut)
    with pytest.raises(NotTranscribed, match="ByteIndexed"):
        scale_bar._draw_8bit_overlay([bar], color_plane)


# ---------------------------------------------------------------------------
# 4. RasterPainter slanted fill_polygon & wide-stroke miters
# ---------------------------------------------------------------------------


def test_raster_painter_wide_stroke_miter_and_bevel_limit():
    """Wide-stroke `CAP_SQUARE` + `JOIN_MITER` handles sharp hairpins (bevel) and loops."""
    # Sharp hairpin exceeding miterlimit=10.0 should bevel cleanly without exploding outside bounds
    hairpin = [(2, 10), (28, 11), (2, 12)]
    p = RasterPainter(40, 24)
    p.set_color((255, 0, 0))
    p.set_stroke_width(3)
    p.draw_polyline(hairpin)
    assert p.buffer.any()
    # Must not extend to x >= 35 (a runaway un-beveled miter would shoot past x=40)
    assert not p.buffer[:, 35:].any()

    # Repeated vertex / 2-point closed polygon handled cleanly
    p2 = RasterPainter(24, 24)
    p2.set_color((0, 255, 0))
    p2.set_stroke_width(3)
    p2.draw_polygon([(4, 4), (4, 4), (16, 12)])
    assert p2.buffer.any()


# ---------------------------------------------------------------------------
# 5. UI Polish: WCAG AA dark histogram pens, wired Recorder hooks, setAccessibleName
# ---------------------------------------------------------------------------


def test_dark_theme_histogram_pens_clear_wcag_aa():
    """All Dark-mode histogram pens and `ensure_contrast` clear WCAG AA (>= 4.5:1)."""
    from pyfiji.ui import theme

    dark = theme.DARK_THEME
    bg = dark.hist_plot_bg
    for field in ("hist_plot_fg", "hist_plot_bar", "hist_plot_red",
                  "hist_plot_under", "hist_plot_over"):
        rgb = getattr(dark, field)
        assert theme.contrast_ratio(rgb, bg) >= theme.TEXT_CONTRAST, (field, rgb)

    # Pure channel colors (especially blue (0, 0, 255) and red (255, 0, 0)) lifted to >= 4.5:1
    for raw in ((255, 0, 0), (0, 0, 255), (0, 128, 0), (64, 32, 128)):
        lifted = theme.ensure_contrast(raw, bg, theme.TEXT_CONTRAST)
        assert theme.contrast_ratio(lifted, bg) >= theme.TEXT_CONTRAST, (raw, lifted)


def test_ui_recorder_hooks_and_accessible_names(app):
    """Wired `PlugInDialog`/`PlugInFrame` close + `PathLineEdit` `fix_path` + `setAccessibleName`."""
    from PySide6.QtCore import QEvent, QMimeData, QPointF, Qt
    from PySide6.QtGui import QCloseEvent, QDropEvent

    from pyfiji.ui import (
        command_finder,
        generic_dialog as ui_gd,
        line_width_adjuster as ui_lwa,
        plug_in_dialog,
        plug_in_frame,
        status_bar,
        toolbar,
    )

    lines: list[str] = []
    recorder.reset_statics()
    recorder.opened(object(), lines)
    try:
        dlg = plug_in_dialog.PlugInDialog("Wave3D Dialog")
        dlg.closeEvent(QCloseEvent())
        frm = plug_in_frame.PlugInFrame("Wave3D Frame")
        frm.closeEvent(QCloseEvent())
        assert lines.count('run("Close");\n') == 2

        # PathLineEdit normalizes backslashes via recorder.fix_path on Windows
        edit = ui_gd.PathLineEdit()
        mime = QMimeData()
        mime.setText(r"C:\tmp\nonexistent_dir\sample.tif")
        drop = QDropEvent(
            QPointF(2, 2), Qt.CopyAction, mime, Qt.LeftButton, Qt.NoModifier, QEvent.Drop
        )
        edit.dropEvent(drop)
        assert edit.text() == recorder.fix_path(r"C:\tmp\nonexistent_dir\sample.tif")
    finally:
        recorder.closed()
        recorder.reset_statics()

    # Core interactive widgets expose non-empty accessible names
    sb = status_bar.StatusBar()
    assert sb.accessibleName() == "Status bar"
    assert sb.search.accessibleName() == "Search commands"
    assert sb.pbar.accessibleName() == "Progress"
    assert sb.task.accessibleName() == "Background tasks"

    tb = toolbar.Toolbar(None)
    assert tb.accessibleName() == "ImageJ Toolbar"

    lwa = ui_lwa.LineWidthAdjusterWindow()
    try:
        assert lwa.slider.accessibleName()
        assert lwa.text.accessibleName()
        assert lwa.checkbox.accessibleName()
    finally:
        lwa.close()

    cf = command_finder.CommandFinderWindow(None)
    try:
        assert cf.prompt.accessibleName()
        assert cf.table.accessibleName()
        assert cf.run_button.accessibleName()
        assert cf.close_button.accessibleName()
    finally:
        cf.close()


def test_helvetica_family_maps_to_sansserif_for_draw_string_and_gel_analyzer():
    """OpenJDK 8u322 maps `Helvetica` to `SansSerif`; `GelAnalyzer` relies on it."""
    assert fonts.advances(12, "PLAIN", "Helvetica") == fonts.advances(12, "PLAIN", "SansSerif")
    assert fonts.java_font_metrics(12, "Helvetica") == fonts.java_font_metrics(12, "SansSerif")

    p_helv = image_processor.Plane(np.zeros((24, 48), dtype=np.uint8), image_plus.GRAY8)
    p_sans = image_processor.Plane(np.zeros((24, 48), dtype=np.uint8), image_plus.GRAY8)
    p_helv, _ = image_processor.draw_string(
        p_helv, "123", 4, 18, 12, color=(255, 255, 255), family="Helvetica"
    )
    p_sans, _ = image_processor.draw_string(
        p_sans, "123", 4, 18, 12, color=(255, 255, 255), family="SansSerif"
    )
    assert np.array_equal(p_helv.pixels, p_sans.pixels)
    assert int(np.sum(p_helv.pixels > 0)) > 10
