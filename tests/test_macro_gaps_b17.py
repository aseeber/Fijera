"""Oracle-verified tests for Batch 17 (`B17-1`): top 3 macro/IJ1 gaps from the 40-macro corpus.

Covers:
  1. `getProfile()` array built-in (`Functions.java:296, 1505-1517`;
     `ProfilePlot.java:46-83, 184-295`): `LINE`, `POLYLINE`, `FREELINE`, and `RECTANGLE`.
  2. One-argument `setColor(double)` (`Functions.java:762-817, 924-937`):
     8-bit, unsigned/signed 16-bit, 32-bit float, 24-bit RGB, range errors, per-image
     `fillColorSet` isolation vs `run("Draw")` / `setForegroundColor`, and 8-bit `drawString`.
  3. `Binary.outline` + `setSnapshotCopyMode(true)` under `Prefs.blackBackground=true`
     (`Binary.java:122, 163-167`; `ByteProcessor.java:401-410`; `BinaryProcessor.java:21-61`):
     exact pixel-for-pixel parity with headless ImageJ 1.54p (`ij-1.54p.jar`).
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import binary, calibration, image_plus, image_processor, prefs, roi, toolbar
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.window_manager import WindowManager


@pytest.fixture(autouse=True)
def _clean_state():
    saved_show = image_plus.show_listener
    saved_fg = toolbar.get_foreground_color()
    saved_bg = toolbar.get_background_color()
    saved_fg_val = toolbar.FOREGROUND_VALUE
    saved_bb = prefs.black_background()
    image_plus.show_listener = None
    IJ.logs.clear()
    WindowManager.reset()
    Interpreter.set_batch_mode(False)
    yield
    Interpreter.set_batch_mode(False)
    WindowManager.reset()
    WindowManager.set_temp_current_image(None)
    IJ.logs.clear()
    toolbar.set_foreground_color(saved_fg)
    toolbar.set_background_color(saved_bg)
    toolbar.FOREGROUND_VALUE = saved_fg_val
    prefs.set_black_background(saved_bb)
    binary.reset_statics()
    image_plus.show_listener = saved_show


def _run(code: str, imp=None) -> list[str]:
    IJ.logs.clear()
    if imp is not None:
        WindowManager.set_temp_current_image(imp)
    try:
        Interpreter().run_with_argument(code, None)
        return list(IJ.logs)
    finally:
        if imp is not None:
            WindowManager.set_temp_current_image(None)


def _grid_from_macro(code: str, fg_val: int) -> list[str]:
    return _run(code)


# ===========================================================================
# 1. `getProfile()` (`Functions.java:296, 1505-1517`)
# ===========================================================================

def test_get_profile_line_polyline_and_rectangle_match_headless_ij1_oracle():
    """Exact oracle values measured on headless `ij-1.54p.jar` (`8-bit ramp` 20x10)."""
    logs = _run(
        'setBatchMode(true);'
        'newImage("g8", "8-bit ramp", 20, 10, 1);'
        'makeLine(2, 3, 10, 3);'
        'p1 = getProfile();'
        'print("LINE_H len=" + p1.length + " [0]=" + p1[0] + " [1]=" + p1[1] + " [last]=" + p1[p1.length-1]);'
        'makeLine(2, 2, 10, 8);'
        'p2 = getProfile();'
        'print("LINE_DIAG len=" + p2.length + " [0]=" + p2[0] + " [1]=" + p2[1] + " [5]=" + p2[5] + " [last]=" + p2[p2.length-1]);'
        'makeLine(2, 2, 10, 2, 10, 7);'
        'p3 = getProfile();'
        'print("POLYLINE len=" + p3.length + " [0]=" + p3[0] + " [1]=" + p3[1] + " [8]=" + p3[8] + " [last]=" + p3[p3.length-1]);'
        'makeRectangle(2, 2, 6, 4);'
        'p4 = getProfile();'
        'print("RECT len=" + p4.length + " [0]=" + p4[0] + " [1]=" + p4[1] + " [last]=" + p4[p4.length-1]);'
        'close();'
    )
    assert logs == [
        "LINE_H len=9 [0]=25 [1]=38 [last]=128",
        "LINE_DIAG len=11 [0]=25 [1]=35.4 [5]=76 [last]=128",
        "POLYLINE len=13 [0]=25 [1]=38 [8]=128 [last]=128",
        "RECT len=6 [0]=25 [1]=38 [last]=89",
    ]


def test_get_profile_polyline_and_rect_exact_per_sample_oracle():
    """Every sample of orthogonal polyline, diagonal polyline, and rect vs headless IJ1 1.54p."""
    logs = _run(
        'setBatchMode(true);'
        'newImage("p8", "8-bit black", 20, 20, 1);'
        'for (y=0; y<20; y++) for (x=0; x<20; x++) setPixel(x, y, x + y*10);'
        'makeLine(2, 3, 7, 3, 7, 6);'
        'p = getProfile();'
        's = ""; for (i=0; i<p.length; i++) { if (i>0) s = s + ","; s = s + d2s(p[i], 4); }'
        'print("POLY_EXACT len=" + p.length + " vals=" + s);'
        'makeLine(1, 1, 5, 4, 8, 2);'
        'p2 = getProfile();'
        's2 = ""; for (i=0; i<p2.length; i++) { if (i>0) s2 = s2 + ","; s2 = s2 + d2s(p2[i], 4); }'
        'print("POLY_DIAG len=" + p2.length + " vals=" + s2);'
        'makeRectangle(2, 3, 4, 3);'
        'p3 = getProfile();'
        's3 = ""; for (i=0; i<p3.length; i++) { if (i>0) s3 = s3 + ","; s3 = s3 + d2s(p3[i], 4); }'
        'print("RECT_EXACT len=" + p3.length + " vals=" + s3);'
        'close();'
    )
    assert logs == [
        "POLY_EXACT len=8 vals=32.0000,33.0000,34.0000,35.0000,36.0000,37.0000,47.0000,57.0000",
        "POLY_DIAG len=9 vals=11.0000,17.8000,24.6000,31.4000,38.2000,45.0000,40.2850,35.5701,30.8551",
        "RECT_EXACT len=4 vals=42.0000,43.0000,44.0000,45.0000",
    ]


def test_get_profile_freeline_and_32bit_float():
    """`FREELINE` ROI follows `ProfilePlot.getIrregularProfile` identically to `POLYLINE`."""
    arr = np.fromfunction(lambda y, x: x + y * 10.0, (16, 16), dtype=np.float32)
    imp = image_plus.ImagePlus.from_array("f32", arr, image_type=image_plus.GRAY32)
    imp.set_roi(roi.polygon_roi_from_points([2, 7, 7], [3, 3, 6], roi.FREELINE, sub_pixel=False))
    logs = _run(
        'p = getProfile();'
        's = ""; for (i=0; i<p.length; i++) { if (i>0) s = s + ","; s = s + d2s(p[i], 1); }'
        'print(p.length + ":" + s);',
        imp=imp,
    )
    assert logs == ["8:32.0,33.0,34.0,35.0,36.0,37.0,47.0,57.0"]


def test_get_profile_errors_without_selection_and_stops_on_oval():
    """`Functions.java:1508-1514`: missing selection errors; invalid ROI type stops macro."""
    with pytest.raises(MacroError) as exc:
        _run(
            'setBatchMode(true);'
            'newImage("e", "8-bit black", 10, 10, 1);'
            'p = getProfile();'
            'close();'
        )
    assert exc.value.message == "Selection required"
    logs = _run(
        'setBatchMode(true);'
        'newImage("ov", "8-bit black", 10, 10, 1);'
        'makeOval(2, 2, 5, 5);'
        'p = getProfile();'
        'print("SHOULD_NOT_RUN");'
        'close();'
    )
    assert "SHOULD_NOT_RUN" not in logs
    assert any("Line or rectangular selection required." in line for line in logs)


# ===========================================================================
# 2. One-argument `setColor(double)` (`Functions.java:762-817, 924-937`)
# ===========================================================================

def test_set_color_numeric_fill_all_bit_depths_matches_ij1_oracle():
    """8-bit, 16-bit, 32-bit (positive & negative), and 24-bit RGB `setColor(v); run("Fill")`."""
    logs = _run(
        'setBatchMode(true);'
        'newImage("b8", "8-bit black", 16, 16, 1);'
        'setColor(123); makeRectangle(2, 2, 4, 4); run("Fill");'
        'print("8BIT_FILL=" + getPixel(3, 3) + " out=" + getPixel(0, 0));'
        'setColor(100.9); makeRectangle(8, 8, 2, 2); run("Fill");'
        'print("8BIT_100.9=" + getPixel(8, 8));'
        'close();'
        'newImage("b16", "16-bit black", 16, 16, 1);'
        'setColor(1000); makeRectangle(2, 2, 4, 4); run("Fill");'
        'print("16BIT_FILL=" + getPixel(3, 3) + " out=" + getPixel(0, 0));'
        'close();'
        'newImage("b32", "32-bit black", 16, 16, 1);'
        'setColor(12.75); makeRectangle(2, 2, 4, 4); run("Fill");'
        'print("32BIT_FILL=" + getPixel(3, 3) + " out=" + getPixel(0, 0));'
        'setColor(-5.5); makeRectangle(8, 8, 4, 4); run("Fill");'
        'print("32BIT_NEG=" + getPixel(9, 9));'
        'close();'
        'newImage("rgb", "RGB black", 16, 16, 1);'
        'setColor(0x112233); makeRectangle(2, 2, 4, 4); run("Fill");'
        'print("RGB_FILL=" + toHex(getPixel(3, 3)));'
        'setColor("red"); makeRectangle(6, 6, 2, 2); run("Fill");'
        'print("RGB_STR_RED=" + toHex(getPixel(6, 6)));'
        'setColor(10, 20, 30); makeRectangle(10, 10, 2, 2); run("Fill");'
        'print("RGB_3ARG=" + toHex(getPixel(10, 10)));'
        'close();'
    )
    assert logs == [
        "8BIT_FILL=123 out=0",
        "8BIT_100.9=100",
        "16BIT_FILL=1000 out=0",
        "32BIT_FILL=12.75 out=0",
        "32BIT_NEG=-5.5",
        "RGB_FILL=112233",
        "RGB_STR_RED=ffff0000",
        "RGB_3ARG=ff0a141e",
    ]


def test_set_color_signed_16bit_adds_32768_offset():
    """`Functions.java:804-805`: signed 16-bit shifts `value` by `+32768` before range check."""
    arr = np.full((16, 16), 32768, dtype=np.uint16)
    cal = calibration.Calibration()
    cal.set_signed_16bit()
    imp = image_plus.ImagePlus.from_array("s16", arr, image_type=image_plus.GRAY16, calibration=cal)
    logs = _run(
        'setColor(-100);'
        'makeRectangle(2, 2, 4, 4);'
        'run("Fill");'
        'print("SIGNED16_RAW=" + getPixel(3, 3) + " VAL=" + getValue(3, 3));',
        imp=imp,
    )
    assert logs == ["SIGNED16_RAW=32668 VAL=-100"]

    with pytest.raises(MacroError) as exc_lo:
        _run("setColor(-32769);", imp=imp)
    assert exc_lo.value.message == "Argument out of 16-bit range (0-65535)"
    with pytest.raises(MacroError) as exc_hi:
        _run("setColor(32768);", imp=imp)
    assert exc_hi.value.message == "Argument out of 16-bit range (0-65535)"


@pytest.mark.parametrize(
    ("img_type", "bad_val", "expected_msg"),
    [
        ("8-bit black", -1, "Argument out of 8-bit range (0-255)"),
        ("8-bit black", 256, "Argument out of 8-bit range (0-255)"),
        ("16-bit black", -1, "Argument out of 16-bit range (0-65535)"),
        ("16-bit black", 65536, "Argument out of 16-bit range (0-65535)"),
    ],
)
def test_set_color_numeric_range_errors(img_type, bad_val, expected_msg):
    """`Functions.java:799-800, 806-807`: out-of-range 8-bit/16-bit values call `interp.error`."""
    with pytest.raises(MacroError) as exc:
        _run(
            f'setBatchMode(true);'
            f'newImage("e", "{img_type}", 8, 8, 1);'
            f'setColor({bad_val});'
            f'close();'
        )
    assert exc.value.message == expected_msg


def test_set_color_fill_color_set_per_image_and_draw_uses_toolbar():
    """Exact IJ1 1.54p parity: per-image `fillColorSet`, `run("Draw")` ignores it, `setForegroundColor` clears it."""
    logs = _run(
        'setBatchMode(true);'
        'setForegroundColor(200, 200, 200);'
        'newImage("c1", "8-bit black", 16, 16, 1);'
        'setColor(42);'
        'makeRectangle(2, 2, 4, 4);'
        'run("Draw");'
        'print("DRAW_AFTER_SETCOLOR=" + getPixel(2, 2));'
        'newImage("c2", "8-bit black", 16, 16, 1);'
        'makeRectangle(2, 2, 4, 4);'
        'run("Fill");'
        'print("FILL_OTHER_IMG=" + getPixel(3, 3));'
        'selectWindow("c1");'
        'makeRectangle(8, 8, 4, 4);'
        'run("Fill");'
        'print("FILL_C1_STILL=" + getPixel(9, 9));'
        'setForegroundColor(77, 77, 77);'
        'makeRectangle(0, 12, 3, 3);'
        'run("Fill");'
        'print("FILL_AFTER_SETFG=" + getPixel(1, 13));'
        'close("*");'
    )
    assert logs == [
        "DRAW_AFTER_SETCOLOR=200",
        "FILL_OTHER_IMG=200",
        "FILL_C1_STILL=42",
        "FILL_AFTER_SETFG=77",
    ]


def test_set_color_numeric_with_draw_string_8bit():
    """Exact IJ1 1.54p oracle for `setColor(177); drawString("I", 4, 16);` on 8-bit grayscale."""
    logs = _run(
        'setBatchMode(true);'
        'newImage("ds8", "8-bit black", 40, 24, 1);'
        'setFont("SansSerif", 12, "plain");'
        'setColor(177);'
        'drawString("I", 4, 16);'
        'mx = 0; cnt = 0;'
        'for (y=0; y<24; y++) for (x=0; x<40; x++) { v = getPixel(x,y); if (v>0) { cnt++; if (v>mx) mx=v; } }'
        'print("DS8_VAL max=" + mx + " cnt=" + cnt);'
        'close();'
    )
    assert logs == ["DS8_VAL max=177 cnt=9"]


# ===========================================================================
# 3. `Binary.outline` + `snapshotCopyMode` (`Binary.java:122, 163-167`)
# ===========================================================================

def test_binary_outline_black_background_true_matches_ij1_outer_halo():
    """Exact 12x12 pixel grid from headless IJ1 1.54p `run("Outline")` with `blackBackground=true`."""
    prefs.set_black_background(True)
    grid = _grid_from_macro(
        'setBatchMode(true);'
        'newImage("bin1", "8-bit black", 12, 12, 1);'
        'setColor(255); makeRectangle(3, 3, 6, 6); run("Fill"); run("Select None");'
        'run("Outline");'
        'for (y=0; y<12; y++) { r=""; for (x=0; x<12; x++) { if (getPixel(x,y)==255) r=r+"#"; else r=r+"."; } print(r); }'
        'close();',
        255,
    )
    assert grid == [
        "............",
        "............",
        "..########..",
        "..#......#..",
        "..#......#..",
        "..#......#..",
        "..#......#..",
        "..#......#..",
        "..#......#..",
        "..########..",
        "............",
        "............",
    ]


def test_binary_outline_black_background_false_matches_ij1_inner_boundary():
    """Exact 12x12 pixel grid from headless IJ1 1.54p `run("Outline")` with `blackBackground=false`."""
    prefs.set_black_background(False)
    grid = _grid_from_macro(
        'setBatchMode(true);'
        'newImage("bin2", "8-bit white", 12, 12, 1);'
        'setColor(0); makeRectangle(3, 3, 6, 6); run("Fill"); run("Select None");'
        'run("Outline");'
        'for (y=0; y<12; y++) { r=""; for (x=0; x<12; x++) { if (getPixel(x,y)==0) r=r+"#"; else r=r+"."; } print(r); }'
        'close();',
        0,
    )
    assert grid == [
        "............",
        "............",
        "............",
        "...######...",
        "...#....#...",
        "...#....#...",
        "...#....#...",
        "...#....#...",
        "...######...",
        "............",
        "............",
        "............",
    ]


def test_binary_outline_black_background_true_with_roi_and_border_matches_ij1():
    """Exact pixel grids from headless IJ1 1.54p for ROI-clipped and border-touching `Outline`."""
    prefs.set_black_background(True)
    roi_grid = _grid_from_macro(
        'setBatchMode(true);'
        'newImage("bin3", "8-bit black", 12, 12, 1);'
        'setColor(255); makeRectangle(3, 3, 6, 6); run("Fill");'
        'makeRectangle(2, 2, 5, 5);'
        'run("Outline");'
        'for (y=0; y<12; y++) { r=""; for (x=0; x<12; x++) { if (getPixel(x,y)==255) r=r+"#"; else r=r+"."; } print(r); }'
        'close();',
        255,
    )
    assert roi_grid == [
        "............",
        "............",
        "..#####.....",
        "..#....##...",
        "..#....##...",
        "..#....##...",
        "..#....##...",
        "...######...",
        "...######...",
        "............",
        "............",
        "............",
    ]

    border_grid = _grid_from_macro(
        'setBatchMode(true);'
        'newImage("bin4", "8-bit black", 10, 10, 1);'
        'setColor(255); makeRectangle(0, 0, 5, 5); run("Fill"); run("Select None");'
        'run("Outline");'
        'for (y=0; y<10; y++) { r=""; for (x=0; x<10; x++) { if (getPixel(x,y)==255) r=r+"#"; else r=r+"."; } print(r); }'
        'close();',
        255,
    )
    assert border_grid == [
        "#####.....",
        "#....#....",
        "#....#....",
        "#....#....",
        "#....#....",
        ".#####....",
        "..........",
        "..........",
        "..........",
        "..........",
    ]


def test_binary_outline_direct_call_without_snapshot_uses_inverted_pixels():
    """When `snapshot=None` (Java `snapshotPixels == null`), `outline` reads inverted pixels (inner boundary)."""
    prefs.set_black_background(True)
    pixels = np.zeros((12, 12), dtype=np.uint8)
    pixels[3:9, 3:9] = 255
    flt = binary.Binary()
    flt.arg = "outline"
    out = flt.run(image_processor.Plane(pixels, image_processor.GRAY8), snapshot=None).pixels
    assert int((out == 255).sum()) == 20
    assert (out[4:8, 4:8] == 0).all()
    assert (out[3, 3:9] == 255).all()
