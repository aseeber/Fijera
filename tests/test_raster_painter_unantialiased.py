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
import time

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from pyfiji.ij1 import executer, fonts, roi as roi_module, roi_decoder, text_roi
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager
from pyfiji.raster_painter import OPAQUE, RasterPainter, _bresenham, _bresenham_clipped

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
    with pytest.raises(NotTranscribed, match=r"glyph_pixels\.txt"):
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


# ===========================================================================
# `_bresenham_clipped` -- the viewport clip of `_bresenham`
# ===========================================================================

_CLIP_SEGMENTS = [
    (2, 2, 14, 5), (2, 2, 14, -3), (14, 2, 2, 5), (14, 12, 2, 3),    # x-major octants
    (2, 2, 5, 14), (2, 14, 5, 2), (14, 2, 5, 14), (14, 14, 5, 2),    # y-major octants
    (2, 2, 14, 14), (14, 2, 2, 14),                                  # diagonals
    (2, 3, 3, 7), (2, 11, 3, 7), (3, 2, 7, 3), (2, 2, 6, 5),         # measured ties
    (3, 3, 2, 7), (2, 2, 6, -1), (6, 6, 2, 5), (5, 9, 4, 5),
    (0, 4, 15, 4), (15, 4, 0, 4), (4, 0, 4, 15), (4, 15, 4, 0),      # axis-aligned
    (-9, 4, 30, 4), (-9, 40, 30, 40), (4, -9, 4, 30), (40, -9, 40, 30),
    (-7, -3, 20, 11), (20, 18, -6, -5), (-4, 20, 9, -8),             # partly off-canvas
]
_CLIP_BOXES = [(0, 15, 0, 15), (3, 9, 2, 7), (-2, 5, -2, 5), (10, 4, 0, 15),
               (0, 15, 12, 3), (100, 120, 100, 120), (7, 7, 0, 15)]


@pytest.mark.parametrize("seg", _CLIP_SEGMENTS)
@pytest.mark.parametrize("box", _CLIP_BOXES)
def test_bresenham_clipped_is_the_unclipped_walk_filtered_to_the_box(seg, box):
    min_x, max_x, min_y, max_y = box
    expected = [p for p in _bresenham(*seg)
                if min_x <= p[0] <= max_x and min_y <= p[1] <= max_y]
    assert _bresenham_clipped(*seg, min_x, max_x, min_y, max_y) == expected


@pytest.mark.parametrize("pt, inside", [((3, 4), True), ((30, 4), False), ((3, -1), False)])
def test_bresenham_clipped_degenerate_segment_is_one_pixel_or_none(pt, inside):
    got = _bresenham_clipped(*pt, *pt, 0, 15, 0, 15)
    assert got == ([pt] if inside else [])


@pytest.mark.parametrize("k", [1, 3])
@pytest.mark.parametrize("seg", _CLIP_SEGMENTS)
def test_polyline_stamps_match_the_unclipped_walk(k, seg):
    w, h = 16, 12
    half = (k - 1) // 2
    if k > 1 and seg[0] != seg[2] and seg[1] != seg[3]:
        # `draw_polyline` refuses a slanted k>1 stroke; grade the stamp window directly.
        lo, hx, hy = half - k + 1, w - 1 + half, h - 1 + half
        got = RasterPainter(w, h)
        got.set_stroke_width(k)
        for px, py in _bresenham_clipped(*seg, lo, hx, lo, hy):
            got._fill(px - half, py - half, k, k)
        ref = RasterPainter(w, h)
        ref.set_stroke_width(k)
        for px, py in _bresenham(*seg):
            ref._fill(px - half, py - half, k, k)
        assert np.array_equal(got.buffer, ref.buffer)
        return
    painter = RasterPainter(w, h)
    painter.set_stroke_width(k)
    painter.draw_polyline([seg[:2], seg[2:]])
    ref = RasterPainter(w, h)
    ref.set_stroke_width(k)
    for px, py in _bresenham(*seg):
        ref._fill(px - half, py - half, k, k)
    assert np.array_equal(painter.buffer, ref.buffer)


def test_extreme_off_canvas_segments_are_instant_and_exact():
    big = 10**8
    t0 = time.perf_counter()
    p = RasterPainter(250, 90)
    p.draw_line(-big, -5, big, -4)               # wholly outside
    p.draw_polyline([(-big, -3), (big, -3)])     # axis-aligned, out of range
    assert not p.buffer.any()
    p.draw_line(-big, 45, big, 46)               # crosses the canvas, row 46 throughout
    p.draw_polyline([(-big, -big), (big, big)])  # diagonal: (x, x) for x < 90
    p.draw_polyline([(-big, 5), (big, 5)])       # axis-aligned crossing
    elapsed = time.perf_counter() - t0
    assert elapsed < 0.05
    expected = np.zeros((90, 250), dtype=bool)
    expected[46, :] = True
    expected[5, :] = True
    for i in range(90):
        expected[i, i] = True
    assert np.array_equal(p.buffer != 0, expected)


def test_zero_size_canvas_still_refuses_an_antialiased_slanted_line():
    painter = RasterPainter(0, 0)
    painter.set_antialias(True)
    with pytest.raises(NotTranscribed):
        painter.draw_line(0, 0, 5, 3)
