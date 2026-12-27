"""Behavioral and structural tests for Brief B34-1 drawing & processor completions."""
from __future__ import annotations

import ast
import hashlib
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import montage_survey as ms

from pyfiji.ij1 import (
    analyzer,
    auto_thresholder,
    byte_processor,
    color_processor,
    composite_image,
    filler,
    float_processor,
    image_plus,
    image_processor,
    image_stack,
    image_statistics,
    lut,
    macro,
    montage_maker,
    prefs,
    results_table,
    roi as roi_module,
    roi_decoder,
    toolbar,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _reset_b34_statics():
    saved_show = image_plus.show_listener
    saved_colours = (
        toolbar.FOREGROUND_COLOR,
        toolbar.BACKGROUND_COLOR,
        toolbar.FOREGROUND_VALUE,
        toolbar.BACKGROUND_VALUE,
    )
    saved_rt = analyzer.get_results_table()

    def _clear_state():
        image_plus.show_listener = saved_show
        (
            toolbar.FOREGROUND_COLOR,
            toolbar.BACKGROUND_COLOR,
            toolbar.FOREGROUND_VALUE,
            toolbar.BACKGROUND_VALUE,
        ) = saved_colours
        analyzer.first_particle = 0
        analyzer.last_particle = 0
        analyzer.reset_counter()
        analyzer.set_results_table(results_table.ResultsTable())
        IJ.set_macro_running(False)
        IJ.get_error_message()
        WindowManager.reset()
        prefs.reset()
        macro.reset()
        montage_maker.reset()

    _clear_state()
    yield
    _clear_state()
    analyzer.set_results_table(saved_rt)


def _raise_not_transcribed_nodes(rel_path: str) -> list[int]:
    source = (ROOT / rel_path).read_text(encoding="utf-8")
    tree = ast.parse(source)
    lines: list[int] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Raise) and node.exc is not None:
            exc = node.exc
            func = exc.func if isinstance(exc, ast.Call) else exc
            name = (
                func.attr if isinstance(func, ast.Attribute)
                else func.id if isinstance(func, ast.Name)
                else ""
            )
            if name == "NotTranscribed":
                lines.append(node.lineno)
    return lines


def test_zero_not_transcribed_raises_and_empty_arms_in_b34_modules():
    for rel in (
        "src/pyfiji/ij1/filler.py",
        "src/pyfiji/ij1/montage_maker.py",
        "src/pyfiji/ij1/byte_processor.py",
        "src/pyfiji/ij1/float_processor.py",
        "src/pyfiji/ij1/color_processor.py",
    ):
        assert _raise_not_transcribed_nodes(rel) == [], rel
    assert byte_processor._UNREAD_ARMS == {}
    assert color_processor._UNREAD_RGB_ARMS == {}


def test_color_processor_filter_routes_fallthrough_types_to_blur_more():
    ys, xs = np.mgrid[0:6, 0:6]
    r = ((xs * 37 + ys * 19 + 11) & 0xFF).astype(np.uint32)
    g = ((xs * 13 + ys * 43 + 71) & 0xFF).astype(np.uint32)
    b = ((xs * 59 + ys * 7 + 181) & 0xFF).astype(np.uint32)
    arr = (np.uint32(0xFF) << 24) | (r << 16) | (g << 8) | b
    arr[0, 0] = (arr[0, 0] & np.uint32(0x00FFFFFF)) | np.uint32(0x20000000)

    for roi in (None, (1, 1, 3, 3)):
        expected_blur = color_processor.blur_more(arr, roi=roi)
        assert not np.array_equal(expected_blur, arr)
        for ftype in (
            image_processor.FIND_EDGES,
            image_processor.BLUR_MORE,
            image_processor.MEDIAN_FILTER,
            image_processor.MIN,
            image_processor.MAX,
        ):
            out = color_processor.filter_(arr, ftype, roi=roi)
            assert out.shape == (6, 6)
            assert out.dtype == np.uint32
        for fallback_type in (
            image_processor.BLUR_MORE,
            image_processor.CONVOLVE,
            999,
            -1,
            -17,
        ):
            got = color_processor.filter_(arr, fallback_type, roi=roi)
            assert np.array_equal(got, expected_blur), (roi, fallback_type)
        if roi is not None:
            # Pixels outside the ROI (including alpha at (0, 0)) remain untouched.
            assert got[0, 0] == arr[0, 0]
        else:
            # blurMore() sets opaque 0xff alpha on every processed pixel (:1249).
            assert (int(got[0, 0]) >> 24) == 0xFF


def test_filler_clear_text_roi_widens_using_last_line_stray_semicolon():
    plane = image_processor.Plane(np.full((40, 200), 100, dtype=np.uint8),
                                  image_processor.GRAY8, None, None, None)
    toolbar.set_background_color((0, 0, 0))

    # Empty font -> simple bounds fill
    r_nofont = roi_module.Roi(
        x=5, y=5, width=10, height=12, type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT, text="HELLO WORLD", text_font=None,
    )
    f = filler.Filler()
    f.roi = r_nofont
    f.is_text_roi = True
    out_nf = f._clear(plane, None)
    assert np.all(out_nf.pixels[5:17, 5:15] == 0)
    assert out_nf.pixels[5, 16] == 100

    # Stray semicolon at TextRoi.java:672 means w ends as last line's width, not widest.
    r_multi = roi_module.Roi(
        x=5, y=5, width=30, height=15, type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text="MMMMMMMMMMMMMM\n.",
        text_font=("SansSerif", "PLAIN", 12),
        anti_alias=False,
    )
    w_wide = image_processor.get_string_width(plane, "MMMMMMMMMMMMMM", 12, "PLAIN", False)
    w_dot = image_processor.get_string_width(plane, ".", 12, "PLAIN", False)
    assert w_wide > 30 > w_dot
    f.roi = r_multi
    out_multi = f._clear(plane, None)
    # Not widened because last line "." is narrower than rect width 30
    assert out_multi.pixels[5, 34] == 0
    assert out_multi.pixels[5, 36] == 100

    # Single wide line widens width from 10 to w_wide
    r_single = roi_module.Roi(
        x=5, y=5, width=10, height=12, type=roi_module.RECTANGLE,
        subtype=roi_decoder.SUBTYPE_TEXT,
        text="MMMM",
        text_font=("SansSerif", "PLAIN", 12),
        anti_alias=False,
    )
    w_single = image_processor.get_string_width(plane, "MMMM", 12, "PLAIN", False)
    assert w_single > 10
    f.roi = r_single
    out_single = f._clear(plane, None)
    assert np.all(out_single.pixels[5:17, 5:5 + w_single] == 0)
    assert out_single.pixels[5, 5 + w_single + 1] == 100


def test_filler_fill_fallback_and_macro_label_and_particle_labels(monkeypatch):
    plane = image_processor.Plane(np.zeros((100, 120), dtype=np.uint8),
                                  image_processor.GRAY8, None, None, None)
    f = filler.Filler()
    f.roi = roi_module.Roi(x=10, y=10, width=60, height=60, type=roi_module.RECTANGLE)
    monkeypatch.setattr(IJ, "is_macro", staticmethod(lambda: True))
    monkeypatch.setattr(image_processor, "fill_value_set", lambda p: True)
    # Falls back to foreground_value(plane) = 0 on GRAY8 without raising NotTranscribed
    out_fb = f._fill(plane, (10, 10, 5, 5))
    assert out_fb.pixels.shape == (100, 120)

    # Restore fill_value_set; test _label on ROI (>50x50 upgrades 9 -> 12 px) and equal fg/bg swap
    monkeypatch.undo()
    monkeypatch.setattr(IJ, "is_macro", staticmethod(lambda: True))
    toolbar.set_foreground_color((255, 255, 255))
    toolbar.set_background_color((255, 255, 255))
    analyzer.get_results_table().increment_counter()
    f.imp = None
    out_lbl = f._label(plane)
    assert np.any(out_lbl.pixels != 0)
    # Background box near center should have been filled white (255) due to equal fg/bg swap
    assert out_lbl.pixels[38, 40] in (0, 255)
    assert np.any(out_lbl.pixels[30:50, 30:50] == 255)

    # Particle labels: missing X_CENTROID triggers IJ.error
    rt = results_table.ResultsTable()
    rt.increment_counter()
    rt.increment_counter()
    analyzer.set_results_table(rt)
    analyzer.first_particle = 0
    analyzer.last_particle = 1
    out_err = f._label(plane)
    assert out_err is plane
    assert "Centroids" in (IJ.get_error_message() or "")

    # Particle labels with centroids draws numbered boxes at both centroids
    rt2 = results_table.ResultsTable()
    rt2.increment_counter()
    rt2.set_value(results_table.ResultsTable.X_CENTROID, 0, 25.0)
    rt2.set_value(results_table.ResultsTable.Y_CENTROID, 0, 25.0)
    rt2.increment_counter()
    rt2.set_value(results_table.ResultsTable.X_CENTROID, 1, 80.0)
    rt2.set_value(results_table.ResultsTable.Y_CENTROID, 1, 70.0)
    analyzer.set_results_table(rt2)
    analyzer.first_particle = 0
    analyzer.last_particle = 1
    toolbar.set_foreground_color((0, 0, 0))
    toolbar.set_background_color((255, 255, 255))
    out_parts = f._label(plane)
    assert np.any(out_parts.pixels[15:35, 15:35] == 255)
    assert np.any(out_parts.pixels[60:80, 70:90] == 255)

    # Low-mag canvas scales 9 -> 18 px (inside glyph_pixels.txt)
    class _Canvas:
        def get_magnification(self):
            return 0.5

    imp_mag = ImagePlus("m", np.zeros((80, 80), dtype=np.uint8))
    monkeypatch.setattr(imp_mag, "get_canvas", lambda: _Canvas())
    out_mag = f.draw_label(imp_mag, image_processor.Plane(
        np.zeros((80, 80), dtype=np.uint8), image_processor.GRAY8, None, None, None
    ), 7, (20, 20, 40, 40))
    assert np.any(out_mag.pixels[25:55, 25:55] != 0)


def test_montage_maker_draw_label_matches_s17_reference_and_truncates():
    imp = ms.image("s17")
    mm = montage_maker.MontageMaker()
    out_imp = mm.make_montage2(imp, 5, 4, 1.0, 1, 17, 1, 0, True)
    digest = hashlib.md5(out_imp.plane().tobytes()).hexdigest()
    assert out_imp.width == 60
    assert out_imp.height == 36
    assert digest == "873ed62ef6f0d0117da4729dd050f519"

    # Truncation + empty label fallback to slice number
    plane = image_processor.Plane(np.zeros((30, 40), dtype=np.uint8),
                                  image_processor.GRAY8, None, None, None)
    out_trunc = mm.draw_label(plane, 3, "ABCDEFGHIJKLMN", 0, 0, 20, 25, 0,
                              label_color=(255, 255, 255))
    assert np.any(out_trunc.pixels != 0)
    out_empty = mm.draw_label(plane, 5, "", 0, 0, 20, 25, 0,
                              label_color=(255, 255, 255))
    assert np.any(out_empty.pixels != 0)


def test_montage_maker_run_composite_and_restores_mode_and_position_on_error(monkeypatch):
    c1 = np.full((6, 8), 200, dtype=np.uint8)
    c2 = np.full((6, 8), 150, dtype=np.uint8)
    stack = image_stack.Stack(8, 6, image_plus.GRAY8)
    stack.add_slice(c1)
    stack.add_slice(c2)
    imp = image_stack.image_of("comp", stack)
    imp.set_dimensions(2, 1, 1)
    imp.composite = True
    red_pal = np.zeros((256, 3), dtype=np.uint8)
    red_pal[:, 0] = np.arange(256, dtype=np.uint8)
    green_pal = np.zeros((256, 3), dtype=np.uint8)
    green_pal[:, 1] = np.arange(256, dtype=np.uint8)
    imp.luts = [lut.Lut(red_pal), lut.Lut(green_pal)]
    composite_image.set_mode(imp, composite_image.COMPOSITE)
    imp.set_position(2, 1, 1)
    WindowManager.set_current_image(imp)

    captured = []
    image_plus.show_listener = lambda i: (captured.append(i), "win")[1]
    macro.set_options("columns=2 rows=1 scale=1.0 border=0")
    mm = montage_maker.MontageMaker()
    mm.run("")

    assert imp.display_mode == composite_image.COMPOSITE
    assert imp.position == (2, 1, 1)
    assert len(captured) == 1
    out = captured[0]
    assert out.image_type == image_plus.COLOR_RGB
    assert out.width == 16 and out.height == 6
    # Channel 1 rendered red (R~200, G=0, B=0); Channel 2 rendered green (R=0, G~150, B=0)
    p = out.plane()
    assert ((int(p[0, 0]) >> 16) & 0xFF) == 200
    assert ((int(p[0, 0]) >> 8) & 0xFF) == 0
    assert ((int(p[0, 8]) >> 16) & 0xFF) == 0
    assert ((int(p[0, 8]) >> 8) & 0xFF) == 150

    # Failure inside composite render still restores mode & position
    monkeypatch.setattr(
        composite_image, "get_image_rgb",
        lambda _i: (_ for _ in ()).throw(RuntimeError("boom")),
    )
    WindowManager.set_current_image(imp)
    with pytest.raises(RuntimeError, match="boom"):
        montage_maker.MontageMaker().run("")
    assert imp.display_mode == composite_image.COMPOSITE
    assert imp.position == (2, 1, 1)


def test_byte_processor_median_min_max_erode_dilate_and_auto_threshold():
    rng = np.random.default_rng(7)
    arr = rng.integers(0, 256, size=(7, 7), dtype=np.uint8)

    med = byte_processor.median_filter(arr)
    # Interior matches 5th element of sorted 3x3 window
    for y in range(1, 6):
        for x in range(1, 6):
            assert med[y, x] == np.sort(arr[y - 1:y + 2, x - 1:x + 2].ravel())[4]
    # Border ring writes 0 because ByteProcessor.filterEdge has no MEDIAN_FILTER switch arm
    assert np.all(med[0, :] == 0)
    assert np.all(med[-1, :] == 0)
    assert np.all(med[:, 0] == 0)
    assert np.all(med[:, -1] == 0)

    mn = byte_processor.filter_(arr, byte_processor.MIN)
    mx = byte_processor.filter_(arr, byte_processor.MAX)
    assert mn[3, 3] == arr[2:5, 2:5].min()
    assert mx[3, 3] == arr[2:5, 2:5].max()
    # Border ring clamped by filter_edge
    assert mn[0, 0] == arr[0:2, 0:2].min()
    assert mx[0, 0] == arr[0:2, 0:2].max()

    # Unknown filter type writes 0 rather than raising
    unk = byte_processor.filter_(arr, 999)
    assert np.all(unk == 0)

    # No-arg greyscale erode/dilate normal vs inverted LUT, plus binary 2-arg form
    assert np.array_equal(byte_processor.erode(arr), mx)
    assert np.array_equal(byte_processor.dilate(arr), mn)
    assert np.array_equal(byte_processor.erode(arr, inverted_lut=True), mn)
    assert np.array_equal(byte_processor.dilate(arr, inverted_lut=True), mx)

    bin_img = np.zeros((5, 5), dtype=np.uint8)
    bin_img[2, 2] = 255
    assert byte_processor.erode(bin_img, 1, 0)[2, 2] == 0
    assert byte_processor.dilate(bin_img, 1, 0)[2, 1] == 255

    # auto_threshold uses ij_iso_data over ROI and thresholds whole plane
    bimodal = np.full((6, 6), 20, dtype=np.uint8)
    bimodal[:, 3:] = 220
    plane = image_processor.Plane(bimodal, image_processor.GRAY8, None, None, None)
    expected_lvl = auto_thresholder.ij_iso_data(image_statistics.get_histogram(plane).tolist())
    thresh = byte_processor.auto_threshold(bimodal)
    assert np.array_equal(thresh, byte_processor.threshold(bimodal, expected_lvl))
    assert np.all(thresh[:, :3] == 0) and np.all(thresh[:, 3:] == 255)


def test_color_processor_all_filter_rgb_arms():
    h, w = 6, 6
    r = np.tile(np.arange(w, dtype=np.uint8) * 30, (h, 1))
    g = np.tile(np.arange(h, dtype=np.uint8)[:, None] * 35, (1, w))
    b = np.full((h, w), 100, dtype=np.uint8)
    b[2, 2] = 250
    packed = color_processor.set_rgb(r, g, b)

    for rgb_op, byte_fn in (
        (color_processor.RGB_MEDIAN, lambda c: byte_processor.median_filter(c)),
        (color_processor.RGB_ERODE, lambda c: byte_processor.erode(c)),
        (color_processor.RGB_DILATE, lambda c: byte_processor.dilate(c)),
        (color_processor.RGB_THRESHOLD, lambda c: byte_processor.auto_threshold(c)),
        (color_processor.RGB_MIN, lambda c: byte_processor.filter_(c, image_processor.MIN)),
        (color_processor.RGB_MAX, lambda c: byte_processor.filter_(c, image_processor.MAX)),
    ):
        out = color_processor.filter_rgb(packed, rgb_op)
        expected = color_processor.set_rgb(byte_fn(r), byte_fn(g), byte_fn(b))
        assert np.array_equal(out, expected), rgb_op

    # RGB_ROTATE and RGB_TRANSLATE match per-channel image_processor transforms
    out_rot = color_processor.filter_rgb(
        packed, color_processor.RGB_ROTATE, 90.0, method=image_processor.NONE, background=0
    )
    rot_ch = [
        image_processor.rotate(
            image_processor.Plane(c, image_plus.GRAY8), 90.0,
            method=image_processor.NONE, background=0.0,
        ).pixels
        for c in (r, g, b)
    ]
    assert np.array_equal(out_rot, color_processor.set_rgb(*rot_ch))

    out_tr = color_processor.filter_rgb(
        packed, color_processor.RGB_TRANSLATE, 1.0, arg2=2.0, method=image_processor.NONE
    )
    tr_ch = [
        image_processor.translate(
            image_processor.Plane(c, image_plus.GRAY8), 1.0, 2.0,
            method=image_processor.NONE,
        ).pixels
        for c in (r, g, b)
    ]
    assert np.array_equal(out_tr, color_processor.set_rgb(*tr_ch))


def test_float_processor_convolve_fill_and_noops():
    arr = np.arange(16, dtype=np.float32).reshape(4, 4)
    kernel = [0, -1, 0, -1, 4, -1, 0, -1, 0]
    conv = float_processor.filter_(arr, image_processor.CONVOLVE, kernel=kernel)
    assert np.array_equal(conv, float_processor.convolve3x3(arr, kernel))

    # Unknown filter3x3 type is a no-op
    noop_f = float_processor.filter_(arr, image_processor.MEDIAN_FILTER)
    assert np.array_equal(noop_f, arr)

    # process FILL and default no-op
    filled = float_processor.process(arr, image_processor.FILL, 3.25)
    assert np.all(filled == np.float32(3.25))
    noop_p = float_processor.process(arr, 999, 12.0)
    assert np.array_equal(noop_p, arr)
