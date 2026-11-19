"""Un-antialiased `RasterPainter.draw_string` (`VALUE_TEXT_ANTIALIAS_OFF`), graded against Java2D.

Reproduces `VALUE_TEXT_ANTIALIAS_OFF` on `TYPE_INT_ARGB` across `PLAIN` and `BOLD` at sizes
9, 12, 14, 15 and 18 (`src/pyfiji/ij1/glyph_pixels.txt` `aa=false` + `font_advances.txt`),
including end-to-end `Calibration Bar...` + un-antialiased `TextRoi` + `ImagePlus.flatten()`.
All reference digests in `docs/wayfinder/drawstring-unantialiased-env.tsv` were measured under
headless `jjs` with `ij-1.54p.jar`.
"""
from __future__ import annotations

import hashlib
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from pyfiji.ij1 import executer, fonts, roi as roi_module, roi_decoder, text_roi  # noqa: E402
from pyfiji.ij1.image_plus import ImagePlus                                      # noqa: E402
from pyfiji.ij1.shortfall import NotTranscribed                                  # noqa: E402
from pyfiji.ij1.window_manager import WindowManager                              # noqa: E402
from pyfiji.raster_painter import OPAQUE, RasterPainter                          # noqa: E402

ENV_PATH = (pathlib.Path(__file__).resolve().parent.parent
            / "docs" / "wayfinder" / "drawstring-unantialiased-env.tsv")


def _read_env() -> dict[str, str]:
    out: dict[str, str] = {}
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("key\t"):
            continue
        k, v = line.split("\t", 1)
        out[k] = v
    return out


def _raster_digest(buffer: np.ndarray) -> str:
    md = hashlib.sha256()
    md.update(np.ascontiguousarray(buffer, dtype=">u4").tobytes())
    return md.hexdigest()[:8]


ENV = _read_env()


# ===========================================================================
# 1. What headless jjs measured
# ===========================================================================

def test_jjs_confirms_advances_stencils_and_decomposition_under_text_aa_off():
    """`VALUE_TEXT_ANTIALIAS_OFF` uses the exact same advances and binary stencils as the
    committed tables, regardless of whether `KEY_ANTIALIASING` is ON or OFF.
    """
    assert int(ENV["advances.checked"]) == 2240
    assert int(ENV["advances.diffs"]) == 0
    assert int(ENV["stencils.checked"]) == 2240
    assert int(ENV["stencils.diffs"]) == 0
    assert int(ENV["stencils.shapeHintDiffs"]) == 0
    assert int(ENV["decompose.tested"]) == 1500
    assert int(ENV["decompose.failed"]) == 0


def test_glyph_pixels_aa_off_table_covers_binary_stencils_on_all_ten_faces():
    sizes = tuple(int(s) for s in ENV["sizes"].split(","))
    assert sizes == (9, 12, 14, 15, 18)
    for style in ("PLAIN", "BOLD"):
        for size in sizes:
            res = fonts.glyph_pixels(size, style, antialiased=False)
            adv = fonts.advances(size, style)
            assert res is not None and adv is not None
            first, glyphs = res
            assert first == 32
            assert len(glyphs) == 224
            for glyph in glyphs:
                if glyph is not None:
                    _gx, _gy, gw, gh, greyscale, levels = glyph
                    assert greyscale is True
                    assert len(levels) == gw * gh
                    assert set(levels) <= {0, 1}


# ===========================================================================
# 2. Direct Java2D drawString grading set
# ===========================================================================

def test_raster_painter_unantialiased_reproduces_all_ten_java2d_digests():
    """Ten Java2D rasters spanning sizes 9..18, PLAIN/BOLD, shape AA on/off, eight inks,
    opaque and translucent backgrounds, Latin-1 U+00B5, and negative-x clipping.
    """
    cases = [v for k, v in sorted(ENV.items()) if k.startswith("grade.")]
    assert len(cases) == 10
    for spec in cases:
        style, size_s, shape_aa_s, bg_s, fg_s, text, x_s, y_s, w_s, h_s, want = spec.split("|")
        w, h = int(w_s), int(h_s)
        r_bg, g_bg, b_bg, a_bg = (int(c) for c in bg_s.split(","))
        bg_argb = (a_bg << 24) | (r_bg << 16) | (g_bg << 8) | b_bg
        buf = np.full((h, w), bg_argb, dtype=np.uint32)

        painter = RasterPainter(w, h, buffer=buf)
        painter.set_antialias(shape_aa_s == "true")
        painter.set_text_antialias(False)
        painter.set_font(int(size_s), style == "BOLD")
        painter.set_color(tuple(int(c) for c in fg_s.split(",")))
        painter.draw_string(text, int(x_s), int(y_s))

        assert _raster_digest(painter.buffer) == want, spec


# ===========================================================================
# 3. End-to-end ImagePlus.flatten() against jjs
# ===========================================================================

def test_flatten_with_unantialiased_text_rois_matches_jjs_pixel_for_pixel():
    w, h = 150, 150
    y, x = np.mgrid[0:h, 0:w]
    arr = ((x * 2 + y) % 256).astype(np.uint8)
    imp = ImagePlus("cal.tif", arr)

    tr1 = roi_module.Roi(
        10, 10, 23, 34,
        type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text="0\n255",
        text_font=("SansSerif", "PLAIN", 12),
        anti_alias=False,
    )
    tr1.stroke_color = (0, 0, 0)
    tr1.fill_color = (255, 255, 255)

    tr2 = roi_module.Roi(
        20, 60, 77, 21,
        type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text="Scale 5 um",
        text_font=("SansSerif", "BOLD", 14),
        anti_alias=False,
    )
    tr2.stroke_color = (255, 255, 0)

    imp.set_overlay([tr1, tr2])
    flat = imp.flatten()
    px = flat.processor().pixels.astype(np.uint32) | OPAQUE
    assert _raster_digest(px) == ENV["flatten.textroi.digest"]


def test_workflow5_calibration_bar_plus_unantialiased_text_roi_flatten_matches_jjs(
    sample_row_state,
):
    w, h = 150, 150
    y, x = np.mgrid[0:h, 0:w]
    arr = ((x * 3 + y * 5) % 256).astype(np.uint8)
    imp = ImagePlus("cal.tif", arr)
    WindowManager.set_temp_current_image(imp)
    executer.run_with_options(
        "Calibration Bar...",
        "location=[Upper Right] fill=White label=Black number=5 decimal=0 font=12 zoom=1 overlay",
        imp,
    )
    tr = roi_module.Roi(
        10, 10, 60, 20,
        type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text="Hello",
        text_font=(text_roi.DEFAULT_FAMILY, "PLAIN", 14),
        anti_alias=False,
    )
    imp.overlay.append(tr)
    flat = imp.flatten()
    px = flat.processor().pixels.astype(np.uint32) | OPAQUE
    assert _raster_digest(px) == ENV["flatten.calbar_textroi.digest"]


# ===========================================================================
# 4. Refusals, pen walk, clipping, and translucent preservation
# ===========================================================================

def _painter(size=12, bold=False):
    p = RasterPainter(40, 24)
    p.set_color((255, 255, 255))
    p.fill_rect(0, 0, 40, 24)
    p.set_text_antialias(False)
    if size is not None:
        p.set_font(size, bold)
    p.set_color((0, 0, 0))
    return p


def test_unantialiased_refuses_missing_font_unmeasured_size_and_outside_code_point():
    with pytest.raises(NotTranscribed, match="setFont was never called"):
        _painter(size=None).draw_string("0", 4, 18)
    with pytest.raises(NotTranscribed, match="SansSerif PLAIN 13"):
        _painter(size=13).draw_string("0", 4, 18)
    with pytest.raises(NotTranscribed, match="glyph_pixels.txt"):
        _painter().draw_string("中", 4, 18)


def test_unantialiased_pen_walks_spaces_and_clips_silently():
    gapped, tight = _painter(), _painter()
    gapped.draw_string("0 0", 4, 18)
    tight.draw_string("00", 4, 18)
    assert not np.array_equal(gapped.buffer, tight.buffer)

    clipped = _painter()
    clipped.draw_string("255", -6, 18)
    assert int(np.count_nonzero(clipped.buffer != 0xFFFFFFFF)) > 0

    offscreen = _painter()
    offscreen.draw_string("255", -200, 18)
    assert int(np.count_nonzero(offscreen.buffer != 0xFFFFFFFF)) == 0


def test_unantialiased_leaves_uninked_translucent_pixels_untouched():
    p = RasterPainter(24, 24)
    p.buffer[:] = 0x80112233
    p.set_text_antialias(False)
    p.set_font(12, False)
    p.set_color((10, 200, 50))
    p.draw_string("A", 4, 18)
    inked = p.buffer == (OPAQUE | (10 << 16) | (200 << 8) | 50)
    untouched = p.buffer == 0x80112233
    assert int(np.count_nonzero(inked)) > 0
    assert np.all(inked | untouched)
