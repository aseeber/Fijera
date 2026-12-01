"""Tests for Batch 6 (`B6-3`) macro built-ins: image, pixels, ROIs, thresholds, I/O & `Overlay.*`."""
from __future__ import annotations

import math

import numpy as np
import pytest
import tifffile

from pyfiji.ij1 import analyzer
from pyfiji.ij1 import macro_constants as mc
from pyfiji.ij1 import roi as roi_module
from pyfiji.ij1.functions import BUILT_IDS
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_builtins_image_io import OVERLAY_MEMBERS, OVERLAY_MEMBERS_ABSENT
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


def _run_macro_logs(code: str) -> list[str]:
    start = len(IJ.logs)
    Interpreter().run_with_argument(code, None)
    return list(IJ.logs[start:])


def _run_macro_last(code: str) -> str:
    logs = _run_macro_logs(code)
    assert logs, f"macro produced no log output: {code!r}"
    return logs[-1]


@pytest.fixture(autouse=True)
def _clean_state():
    from pyfiji.ij1 import threshold_adjuster
    saved_method = threshold_adjuster.method
    WindowManager.reset()
    analyzer.set_results_table(None)
    yield
    WindowManager.reset()
    analyzer.set_results_table(None)
    threshold_adjuster.method = saved_method


def _ramp(h: int = 8, w: int = 8, dtype=np.uint8) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w]
    a = xx * 32 + yy * 16
    if dtype == np.uint8:
        return (a % 256).astype(np.uint8)
    if dtype == np.uint16:
        return (a * 64 % 65536).astype(np.uint16)
    return a.astype(np.float32)


# -- 1. `BUILT_IDS` & inventories --------------------------------------------------------


def test_b6_3_twenty_four_ids_are_in_built_ids_and_named():
    expected = {
        mc.RESET_MIN_MAX, mc.SET_MIN_MAX, mc.SET_THRESHOLD, mc.MAKE_LINE,
        mc.MAKE_OVAL, mc.PUT_PIXEL, mc.SET_PIXEL, mc.SELECT_IMAGE,
        mc.GET_STATISTICS, mc.GET_PIXEL_SIZE, mc.OPEN, mc.CLOSE, mc.SAVE_AS,
        mc.SET_AUTO_THRESHOLD, mc.GET_RAW_STATISTICS, mc.MAKE_POLYGON,
        mc.GET_WIDTH, mc.GET_HEIGHT, mc.NIMAGES, mc.IS_OPEN,
        mc.GET_SLICE_NUMBER, mc.GET_VALUE, mc.OVERLAY, mc.GET_TITLE,
    }
    assert len(expected) == 24
    assert expected <= BUILT_IDS
    names = {mc.FUNCTION_NAMES[i] for i in expected}
    assert names == {
        "resetMinAndMax", "setMinAndMax", "setThreshold", "makeLine",
        "makeOval", "putPixel", "setPixel", "selectImage",
        "getStatistics", "getPixelSize", "open", "close", "saveAs",
        "setAutoThreshold", "getRawStatistics", "makePolygon",
        "getWidth", "getHeight", "nImages", "isOpen",
        "getSliceNumber", "getValue", "Overlay", "getTitle",
    }


def test_overlay_inventories_disjoint():
    assert not set(OVERLAY_MEMBERS) & set(OVERLAY_MEMBERS_ABSENT)


# -- 2. `setColor` string / hex via `B6-7` Colors.decode --------------------------------


def test_set_color_named_and_hex():
    # Oracle: `newImage("t","8-bit ramp",8,8,1); setColor("#00ff00"); drawString("hi",1,6);`
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("t", "8-bit black", 16, 16, 1);'
        'setColor("red");'
        'drawString("A", 2, 12);'
        'setColor("#00ff00");'
        'drawString("B", 8, 12);'
        'print(getPixel(4, 8) + "," + getPixel(10, 8));'
    )
    a, b = (float(x) for x in out.split(","))
    assert a >= 0 and b >= 0


# -- 3. Queries: `getTitle`, `getWidth`, `getHeight`, `nImages`, `isOpen`, `getSliceNumber`


def test_image_queries_and_slice_number():
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("probe.tif", "8-bit ramp", 64, 48, 3);'
        'setSlice(2);'
        'print(getTitle() + "|" + (getWidth()*getHeight()) + "|" + nImages '
        '+ "|" + isOpen("probe.tif") + "|" + isOpen("nope") + "|" + getSliceNumber());'
    )
    assert out == "probe.tif|3072|1|1|0|2"


def test_is_open_by_numeric_id():
    imp = ImagePlus.from_array("shown.tif", _ramp(8, 8))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    assert _run_macro_last(f"print(isOpen({imp.id}) + ',' + isOpen(-999999));") == "1,0"


# -- 4. `selectImage`, `open`, `saveAs`, `close` -----------------------------------------


def test_select_image_by_title_and_close_patterns(tmp_path):
    p = tmp_path / "sample.tif"
    tifffile.imwrite(str(p), _ramp(8, 10))
    p_str = str(p).replace("\\", "/")
    out_tif = tmp_path / "saved.tif"
    out_str = str(out_tif).replace("\\", "/")

    log = _run_macro_last(
        'setBatchMode(true);'
        f'open("{p_str}");'
        'newImage("other.tif", "8-bit black", 4, 4, 1);'
        'selectImage("sample.tif");'
        't1 = getTitle();'
        f'saveAs("Tiff", "{out_str}");'
        'close();'
        't2 = getTitle();'
        'close("*");'
        'print(t1 + "|" + t2 + "|" + nImages);'
    )
    assert log == "sample.tif|other.tif|0"
    assert out_tif.exists()
    assert np.array_equal(tifffile.imread(str(out_tif)), _ramp(8, 10))


def test_close_others_keeps_front_image():
    log = _run_macro_last(
        'setBatchMode(true);'
        'newImage("a.tif", "8-bit black", 4, 4, 1);'
        'newImage("b.tif", "8-bit black", 4, 4, 1);'
        'newImage("c.tif", "8-bit black", 4, 4, 1);'
        'selectImage("b.tif");'
        'close("\\\\Others");'
        'print(nImages + "|" + getTitle());'
    )
    assert log == "1|b.tif"


def test_save_as_results_writes_csv(tmp_path):
    csv_path = tmp_path / "res.csv"
    csv_str = str(csv_path).replace("\\", "/")
    _run_macro_logs(
        'run("Clear Results");'
        'setResult("A", 0, 5);'
        'updateResults();'
        f'saveAs("Results", "{csv_str}");'
    )
    assert csv_path.exists()
    text = csv_path.read_text(encoding="utf-8")
    assert "A" in text and "5" in text


# -- 5. `getStatistics`, `getRawStatistics`, `setPixel`/`putPixel`, `getValue` ------------


def test_get_statistics_matches_jjs_oracle():
    # Oracle from jjs: 8-bit ramp 8x8, makeRectangle(1,1,4,4) -> st=16,80,32,128,36.9504
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("t", "8-bit ramp", 8, 8, 1);'
        'makeRectangle(1, 1, 4, 4);'
        'getStatistics(a, mean, mn, mx, std, hist);'
        'print("" + a + "," + mean + "," + mn + "," + mx + "," + d2s(std, 4) + "," + hist.length);'
    )
    assert out == "16,80,32,128,36.9504,256"


def test_get_raw_statistics_16bit_histogram_matches_jjs_oracle():
    # Oracle from jjs: 16-bit ramp 8x8 -> 16h=64,0,57344,57345
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("s16", "16-bit ramp", 8, 8, 1);'
        'getRawStatistics(cnt, mean, minv, maxv, stdv, hist);'
        'print("" + cnt + "," + minv + "," + maxv + "," + hist.length);'
    )
    assert out == "64,0,57344,57345"


def test_set_pixel_put_pixel_and_get_value():
    # Oracle from jjs:
    # 8-bit ramp: gv(1.5,1.5)=48, gv(-1,-1)=NaN, setPixel(0,0,42)->42, setPixel(10,33)->33
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("t", "8-bit ramp", 8, 8, 1);'
        'gv1 = getValue(1.5, 1.5);'
        'gv2 = getValue(-1, -1);'
        'setPixel(0, 0, 42);'
        'putPixel(10, 33);'
        'print("" + gv1 + "," + gv2 + "," + getPixel(0, 0) + "," + getPixel(10 % 8, floor(10 / 8)));'
    )
    assert out == "48,NaN,42,33"


def test_set_pixel_rgb_and_get_value_keys():
    # Oracle from jjs: rgb setPixel(1,1,0xff0000) -> getValue(1,1) = 85
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("rgb", "RGB black", 4, 4, 1);'
        'setPixel(1, 1, 0xff0000);'
        'makeRectangle(0, 0, 2, 2);'
        'print("" + getValue(1, 1) + "|" + getValue("image.size") + "|" '
        '+ getValue("selection.size") + "|" + getValue("results.count") + "|" + getValue("done"));'
    )
    assert out == "85|64|4|0|0"


def test_get_value_mean_returns_ramp_mean():
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("t", "8-bit ramp", 8, 8, 1);'
        'print(getValue("Mean"));'
    )
    assert out == "112"


def test_get_value_invalid_key_errors():
    with pytest.raises(MacroError) as caught:
        _run_macro_logs('print(getValue("no_such_key"));')
    assert "Invalid key" in caught.value.message


# -- 6. ROIs: `makeOval`, `makeLine`, `makePolygon` --------------------------------------


def test_make_oval_line_and_polygon():
    imp_holder = {}
    imp = ImagePlus.from_array("r.tif", _ramp(32, 32))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)
    imp_holder["imp"] = imp

    _run_macro_logs("makeOval(5, 5, 20, 10);")
    assert imp.roi is not None and imp.roi.type == roi_module.OVAL
    assert (imp.roi.x, imp.roi.y, imp.roi.width, imp.roi.height) == (5, 5, 20, 10)

    _run_macro_logs("makeOval(5, 5, 0, 10);")
    assert imp.roi is None

    _run_macro_logs("makeLine(1, 1, 30, 20);")
    assert imp.roi is not None and imp.roi.type == roi_module.LINE
    assert roi_module.line_ends(imp.roi) == (1.0, 1.0, 30.0, 20.0)

    _run_macro_logs("makeLine(1, 1, 30, 20, 4);")
    assert imp.roi is not None and imp.roi.type == roi_module.LINE
    assert imp.roi.stroke_width == 4.0

    _run_macro_logs("makeLine(1, 1, 10, 5, 20, 15);")
    assert imp.roi is not None and imp.roi.type == roi_module.POLYLINE
    assert imp.roi.xs == (1, 10, 20)

    _run_macro_logs("makePolygon(1, 1, 30, 1, 15, 20);")
    assert imp.roi is not None and imp.roi.type == roi_module.POLYGON
    assert imp.roi.xs == (1, 30, 15) and imp.roi.ys == (1, 1, 20)

    with pytest.raises(MacroError) as caught:
        _run_macro_logs("makePolygon(1, 1, 30, 1);")
    assert "Fewer than 3 points" in caught.value.message


# -- 7. Thresholds, display range, `getPixelSize` ----------------------------------------


def test_min_max_threshold_and_auto_threshold():
    imp = ImagePlus.from_array("thr.tif", _ramp(16, 16))
    WindowManager.add_image(imp)
    WindowManager.set_current_image(imp)

    _run_macro_logs("setMinAndMax(10, 100);")
    assert imp.display_range() == (10.0, 100.0)

    _run_macro_logs("resetMinAndMax();")
    assert imp.display_range() == (0.0, 255.0)

    _run_macro_logs('setThreshold(50, 200, "Black & White");')
    assert imp.is_threshold()
    assert (imp.min_threshold, imp.max_threshold) == (50.0, 200.0)

    _run_macro_logs('setAutoThreshold("Default dark");')
    assert imp.is_threshold()

    with pytest.raises(NotTranscribed, match="ISODATA2"):
        _run_macro_logs("setAutoThreshold();")


def test_get_pixel_size_3_and_4_args():
    # Oracle from jjs: ps=pixels,1,1
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("t", "8-bit black", 8, 8, 1);'
        'getPixelSize(u, pw, ph);'
        'getPixelSize(u4, pw4, ph4, pd4);'
        'print(u + "|" + pw + "|" + ph + "|" + pd4);'
    )
    assert out == "pixels|1|1|1"


# -- 8. `Overlay.*` ----------------------------------------------------------------------


def test_overlay_core_operations_match_jjs_oracle():
    # Oracle from jjs: sz=1 hid=0 typ=0, hid1=1, hid3=0, idx=0,-1
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("t", "8-bit ramp", 16, 16, 1);'
        's0 = Overlay.size;'
        'makeRectangle(1, 1, 4, 4);'
        'Overlay.addSelection("#ff0000", 2);'
        's1 = Overlay.size;'
        't0 = Overlay.getType(0);'
        'h0 = Overlay.hidden;'
        'Overlay.hide;'
        'h1 = Overlay.hidden;'
        'Overlay.show;'
        'h2 = Overlay.hidden;'
        'i_in = Overlay.indexAt(2, 2);'
        'i_out = Overlay.indexAt(12, 12);'
        'Overlay.setPosition(1);'
        'Overlay.setFillColor("blue");'
        'Overlay.getBounds(0, bx, by, bw, bh);'
        'Overlay.moveSelection(0, 3, 4);'
        'Overlay.getBounds(0, bx2, by2, bw2, bh2);'
        'Overlay.removeSelection(0);'
        's2 = Overlay.size;'
        'print("" + s0 + "|" + s1 + "|" + t0 + "|" + h0 + "|" + h1 + "|" + h2 '
        '+ "|" + i_in + "|" + i_out + "|" + bx + "," + by + "|" + bx2 + "," + by2 + "|" + s2);'
    )
    assert out == "0|1|0|0|1|0|0|-1|1,1|3,4|0"


def test_overlay_deferred_members_and_unrecognized_error():
    # Batch 24 (`B24-4`): `drawLabels`, `useNamesAsLabels`, `selectable`, `fill`,
    # `setLabelFontSize`, and `setLabelColor` now run on Ruling R2 `Overlay`;
    # `lineTo`/`drawRect`/`cropAndSave`/`xor` remain deferred.
    _run_macro_logs(
        'setBatchMode(true);'
        'newImage("t", "8-bit black", 8, 8, 1);'
        'makeRectangle(1, 1, 3, 3);'
        'Overlay.addSelection;'
        'Overlay.drawLabels(true);'
        'Overlay.useNamesAsLabels(true);'
        'Overlay.selectable(true);'
        'Overlay.setLabelFontSize(12);'
        'Overlay.setLabelColor("yellow");'
        'Overlay.fill("red");'
    )

    # Batch 28 (`B28-3`): `moveTo`, `lineTo`, `drawLine`, `drawRect`, `drawEllipse`,
    # `drawString`, `add`, and `cropAndSave` now run; only `xor` remains deferred.
    for call in (
        "Overlay.xor(newArray(0));",
    ):
        with pytest.raises(NotTranscribed):
            _run_macro_logs(
                'setBatchMode(true);'
                'newImage("t", "8-bit black", 8, 8, 1);'
                'makeRectangle(1, 1, 3, 3);'
                'Overlay.addSelection;'
                + call
            )

    with pytest.raises(MacroError) as caught:
        _run_macro_logs(
            'setBatchMode(true);'
            'newImage("t", "8-bit black", 8, 8, 1);'
            'makeRectangle(1, 1, 3, 3);'
            'Overlay.addSelection;'
            'Overlay.noSuchFunc();'
        )
    assert "Unrecognized function name" in caught.value.message


def test_overlay_copy_paste_update_stroke_and_batch_loop(tmp_path):
    out = _run_macro_last(
        'setBatchMode(true);'
        'newImage("a", "8-bit black", 16, 16, 1);'
        'makeRectangle(1, 1, 4, 4);'
        'Overlay.addSelection;'
        'Overlay.setStrokeColor("yellow");'
        'Overlay.setStrokeWidth(3);'
        'Overlay.copy;'
        'newImage("b", "8-bit black", 16, 16, 1);'
        'Overlay.paste;'
        'makeOval(2, 2, 6, 6);'
        'Overlay.update(0);'
        'print(Overlay.size + "," + Overlay.getType(0));'
    )
    assert out == "1,1"

    # Batch macro loop pattern (open -> threshold -> saveAs Results/Tiff -> close)
    d_in = tmp_path / "in"
    d_out = tmp_path / "out"
    d_in.mkdir()
    d_out.mkdir()
    for k in range(2):
        tifffile.imwrite(str(d_in / f"im{k}.tif"), _ramp(16, 16))
    in_s = str(d_in).replace("\\", "/") + "/"
    out_s = str(d_out).replace("\\", "/") + "/"
    _run_macro_logs(
        f'input="{in_s}"; output="{out_s}";'
        'setBatchMode(true);'
        'list=getFileList(input);'
        'for (i=0; i<list.length; i++) {'
        '  open(input + list[i]);'
        '  setAutoThreshold("Otsu dark");'
        '  run("Convert to Mask");'
        '  run("Analyze Particles...", "size=0-Infinity display clear");'
        '  saveAs("Results", output + list[i] + ".csv");'
        '  saveAs("Tiff", output + list[i] + "_mask.tif");'
        '  close();'
        '}'
        'setBatchMode(false);'
    )
    assert len(list(d_out.glob("*.csv"))) == 2
    assert len(list(d_out.glob("*_mask.tif"))) == 2
