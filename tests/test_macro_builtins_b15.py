"""Tests for Batch 15 (`B15-3`) macro built-ins:
`bitDepth`, `getThreshold`, `File.getName`/`File.getNameWithoutExtension`, and `lastIndexOf`.

All oracle expectations are verified against headless ImageJ 1.54p
(`C:\\Utility\\Fiji.app\\jars\\ij-1.54p.jar`) and Zulu JDK 8 `java.lang.String.lastIndexOf`.
"""
from __future__ import annotations

import numpy as np
import pytest

from pyfiji.ij1 import analyzer
from pyfiji.ij1 import macro_constants as mc
from pyfiji.ij1.calibration import STRAIGHT_LINE, Calibration
from pyfiji.ij1.functions import BUILT_IDS, Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import ImagePlus, NO_THRESHOLD
from pyfiji.ij1.image_processor import NO_LUT_UPDATE
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_builtins_array_table import _java_file_name
from pyfiji.ij1.macro_builtins_str_math import _java_last_index_of
from pyfiji.ij1.window_manager import WindowManager


def _run_macro_logs(code: str) -> list[str]:
    start = len(IJ.logs)
    Interpreter().run_with_argument(code, None)
    return list(IJ.logs[start:])


def _run_macro_last(code: str) -> str:
    logs = _run_macro_logs(code)
    assert logs, f"macro produced no log output: {code!r}"
    return logs[-1]


def _run_macro_return(code: str) -> str | None:
    return Interpreter().run_with_argument(code, None)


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


# ---------------------------------------------------------------------------
# 1. `BUILT_IDS` & `FILE_MEMBERS` registration
# ---------------------------------------------------------------------------

def test_b15_3_ids_and_file_members_registered():
    assert {mc.BIT_DEPTH, mc.GET_THRESHOLD, mc.LAST_INDEX_OF} <= BUILT_IDS
    # 118 -> 119 with Batch 17 (B17-1, `mc.GET_PROFILE` added to `BUILT_IDS`).
    assert len(BUILT_IDS) == 119
    assert mc.FUNCTION_NAMES[mc.BIT_DEPTH] == "bitDepth"
    assert mc.FUNCTION_NAMES[mc.GET_THRESHOLD] == "getThreshold"
    assert mc.FUNCTION_NAMES[mc.LAST_INDEX_OF] == "lastIndexOf"

    assert "getName" in Functions.FILE_MEMBERS
    assert "getNameWithoutExtension" in Functions.FILE_MEMBERS
    assert Functions.FILE_MEMBERS_ABSENT2 == ()
    assert Functions.FILE_ABSENT_COUNT == 2


# ---------------------------------------------------------------------------
# 2. `bitDepth()` (`Functions.java:217`)
# ---------------------------------------------------------------------------

def test_bit_depth_all_four_ij1_types_match_oracle():
    # Headless IJ1 1.54p oracle: "8,16,24,32"
    out = _run_macro_return(
        'setBatchMode(true);'
        'newImage("a", "8-bit black", 8, 8, 1); r = "" + bitDepth();'
        'newImage("b", "16-bit black", 8, 8, 1); r = r + "," + bitDepth();'
        'newImage("c", "RGB black", 8, 8, 1); r = r + "," + bitDepth();'
        'newImage("d", "32-bit black", 8, 8, 1); r = r + "," + bitDepth();'
        'return r;'
    )
    assert out == "8,16,24,32"


def test_bit_depth_tracks_selected_image():
    out = _run_macro_return(
        'setBatchMode(true);'
        'newImage("img8", "8-bit black", 4, 4, 1);'
        'newImage("img32", "32-bit black", 4, 4, 1);'
        'selectImage("img8"); d1 = bitDepth();'
        'selectImage("img32"); d2 = bitDepth();'
        'return "" + d1 + "," + d2;'
    )
    assert out == "8,32"


def test_bit_depth_no_image_raises_macro_error():
    with pytest.raises(MacroError):
        Interpreter().run_with_argument("d = bitDepth();", None)


# ---------------------------------------------------------------------------
# 3. `getThreshold(lower, upper)` (`Functions.java:153, 2043-2060`)
# ---------------------------------------------------------------------------

def test_get_threshold_unthresholded_set_and_auto_match_ij1_oracle():
    # Headless IJ1 1.54p oracle on 16x16 8-bit ramp:
    # unthresholded -> (-1, -1), setThreshold(40, 200) -> (40, 200),
    # setAutoThreshold("Otsu dark") -> (113, 255).
    out = _run_macro_return(
        'setBatchMode(true);'
        'newImage("t8", "8-bit ramp", 16, 16, 1);'
        'getThreshold(a, b); r = "unthresh:" + a + "," + b;'
        'setThreshold(40, 200);'
        'getThreshold(a, b); r = r + "|set8:" + a + "," + b;'
        'setAutoThreshold("Otsu dark");'
        'getThreshold(a, b); r = r + "|otsu:" + a + "," + b;'
        'return r;'
    )
    assert out == "unthresh:-1,-1|set8:40,200|otsu:113,255"


def test_get_threshold_16bit_32bit_and_rgb():
    # Headless IJ1 1.54p oracle: set16:100,5000 | set32:0.25,0.75 | rgb:-1,-1
    out = _run_macro_return(
        'setBatchMode(true);'
        'newImage("t16", "16-bit ramp", 16, 16, 1);'
        'setThreshold(100, 5000);'
        'getThreshold(lo16, hi16);'
        'newImage("t32", "32-bit ramp", 16, 16, 1);'
        'setThreshold(0.25, 0.75);'
        'getThreshold(lo32, hi32);'
        'newImage("trgb", "RGB black", 8, 8, 1);'
        'getThreshold(lorgb, hirgb);'
        'return "" + lo16 + "," + hi16 + "|" + lo32 + "," + hi32 + "|" + lorgb + "," + hirgb;'
    )
    assert out == "100,5000|0.25,0.75|-1,-1"


def test_get_threshold_after_reset_and_set_lut():
    # Matches `macro-reference.tsv:256` (`setlut_clears_threshold`: v = -1.0).
    out = _run_macro_return(
        'setBatchMode(true);'
        'newImage("tlut", "8-bit ramp", 8, 8, 1);'
        'setThreshold(10, 20);'
        'getLut(r, g, b);'
        'setLut(r, g, b);'
        'getThreshold(lo, hi);'
        'return "" + lo + "," + hi;'
    )
    assert out == "-1,-1"

    imp = ImagePlus.from_array("reset_t", np.arange(64, dtype=np.uint8).reshape(8, 8))
    WindowManager.set_temp_current_image(imp)
    try:
        imp.set_threshold(10.0, 50.0, NO_LUT_UPDATE)
        assert _run_macro_return('getThreshold(a, b); return "" + a + "," + b;') == "10,50"
        imp.reset_threshold()
        assert imp.min_threshold == NO_THRESHOLD
        assert _run_macro_return('getThreshold(a, b); return "" + a + "," + b;') == "-1,-1"
    finally:
        WindowManager.set_temp_current_image(None)


def test_get_threshold_calibrated_image_matches_ij1_oracle():
    # Headless IJ1 1.54p oracle: STRAIGHT_LINE y = 10 + 2x, raw (20, 100) -> (50, 210).
    imp = ImagePlus.from_array("tcal", np.arange(256, dtype=np.uint8).reshape(16, 16))
    cal = Calibration(
        bit_depth=8,
        function=STRAIGHT_LINE,
        coefficients=(10.0, 2.0),
        value_unit="AU",
    )
    imp.set_calibration(cal)
    imp.set_threshold(20.0, 100.0, NO_LUT_UPDATE)
    WindowManager.set_temp_current_image(imp)
    try:
        assert _run_macro_return('getThreshold(a, b); return "" + a + "," + b;') == "50,210"
        assert _run_macro_return(
            'setThreshold(50, 210, "no"); getThreshold(a, b); return "" + a + "," + b;'
        ) == "50,210"
    finally:
        WindowManager.set_temp_current_image(None)


def test_get_threshold_out_variable_overwrites_strings_and_array_elements():
    out = _run_macro_return(
        'setBatchMode(true);'
        'newImage("tvar", "8-bit ramp", 8, 8, 1);'
        'setThreshold(12, 98);'
        'lo = "old"; hi = "str";'
        'getThreshold(lo, hi);'
        'arr = newArray(2);'
        'getThreshold(arr[0], arr[1]);'
        'return "" + (lo + 1) + "," + (hi + 1) + "|" + arr[0] + "," + arr[1];'
    )
    assert out == "13,99|12,98"


# ---------------------------------------------------------------------------
# 4. `File.getName(path)` & `File.getNameWithoutExtension(path)` (`Functions.java:4407-4417`)
# ---------------------------------------------------------------------------

_FILE_NAME_CASES = [
    # (path, expected_name, expected_stem) — all verified against headless IJ1 1.54p `jjs`
    (r"C:\a\b\file.ome.tif", "file.ome.tif", "file.ome"),
    ("/a/b/file.tif", "file.tif", "file"),
    ("file.tif", "file.tif", "file"),
    ("noext", "noext", "noext"),
    ("/a/b/", "b", "b"),
    (r"C:\a\b\\", "b", "b"),
    ("/", "", ""),
    (r"C:\\", "", ""),
    ("C:", "", ""),
    ("C:foo.tif", "foo.tif", "foo"),
    ("", "", ""),
    (".hidden", ".hidden", ""),
    ("/dir.with.dots/noext", "noext", "noext"),
    (r"a\b/c.tar.gz", "c.tar.gz", "c.tar"),
    ("///", "", ""),
    ("a/b///", "b", "b"),
    (r"\\server\share\file.tif", "file.tif", "file"),
    (r"\\server\share\\", "share", "share"),
]


@pytest.mark.parametrize("path,expected_name,expected_stem", _FILE_NAME_CASES)
def test_file_get_name_and_without_extension_match_ij1_oracle(path, expected_name, expected_stem):
    assert _java_file_name(path) == expected_name
    escaped = path.replace("\\", "\\\\")
    out = _run_macro_return(
        f'return File.getName("{escaped}") + "||" + File.getNameWithoutExtension("{escaped}");'
    )
    assert out == f"{expected_name}||{expected_stem}"


# ---------------------------------------------------------------------------
# 5. `lastIndexOf(string, substring[, fromIndex])` (`Functions.java:222`)
# ---------------------------------------------------------------------------

_LAST_INDEX_OF_2ARG_CASES = [
    # (s, sub, expected) — verified against headless IJ1 1.54p `jjs`
    ("ababa", "a", 4),
    ("ababa", "ab", 2),
    ("ababa", "xyz", -1),
    ("ababa", "", 5),
    ("", "", 0),
    ("", "a", -1),
    ("file.ome.tif", ".", 8),
]


@pytest.mark.parametrize("s,sub,expected", _LAST_INDEX_OF_2ARG_CASES)
def test_last_index_of_2arg_matches_ij1_oracle(s, sub, expected):
    assert _java_last_index_of(s, sub) == expected
    out = _run_macro_last(
        f's = "{s}"; sub = "{sub}";'
        'print("" + lastIndexOf(s, sub) + "," + s.lastIndexOf(sub));'
    )
    assert out == f"{expected},{expected}"


_LAST_INDEX_OF_3ARG_CASES = [
    # (s, sub, from_index, expected) — verified against Zulu JDK 8 java.lang.String.lastIndexOf(String, int)
    ("ababa", "a", 2, 2),
    ("ababa", "a", 3, 2),
    ("ababa", "a", 0, 0),
    ("ababa", "a", -1, -1),
    ("ababa", "a", 100, 4),
    ("ababa", "", 2, 2),
    ("ababa", "", 100, 5),
    ("ababa", "", -1, -1),
    ("", "", 0, 0),
    ("", "", 5, 0),
    ("", "", -1, -1),
    ("ababa", "ab", 1, 0),
    ("ababa", "ab", 2, 2),
    ("ababa", "ab", 0, 0),
    ("ababa", "ba", 2, 1),
    ("ababa", "ba", 3, 3),
    ("a", "ab", 5, -1),
    ("ababa", "xyz", 4, -1),
]


@pytest.mark.parametrize("s,sub,from_index,expected", _LAST_INDEX_OF_3ARG_CASES)
def test_last_index_of_3arg_matches_java_string_oracle(s, sub, from_index, expected):
    assert _java_last_index_of(s, sub, from_index) == expected
    out = _run_macro_last(
        f's = "{s}"; sub = "{sub}";'
        f'print("" + lastIndexOf(s, sub, {from_index}) + "," + s.lastIndexOf(sub, {from_index}));'
    )
    assert out == f"{expected},{expected}"


def test_last_index_of_member_in_string_concat_context():
    # Exercises `Interpreter.run_string_function` (`Interpreter.java:1985`)
    out = _run_macro_return(
        's = "a/b/c.tif";'
        'return "" + s.lastIndexOf("/") + ":" + s.lastIndexOf("/", 2);'
    )
    assert out == "3:1"


# ---------------------------------------------------------------------------
# 6. Realistic combined macro exercising all 4 built-ins together
# ---------------------------------------------------------------------------

def test_combined_real_world_macro_workflow():
    out = _run_macro_return(
        'setBatchMode(true);'
        'path = "C:\\\\data\\\\exp01\\\\sample_01.ome.tif";'
        'fname = File.getName(path);'
        'stem = File.getNameWithoutExtension(path);'
        'dot = lastIndexOf(fname, ".");'
        'ext = substring(fname, dot + 1);'
        'newImage(fname, "16-bit ramp", 16, 16, 1);'
        'bd = bitDepth();'
        'getThreshold(t0, t1);'
        'setThreshold(256, 4096);'
        'getThreshold(lo, hi);'
        'return fname + "|" + stem + "|" + ext + "|" + bd + "|" + t0 + "," + t1 + "|" + lo + "," + hi;'
    )
    assert out == "sample_01.ome.tif|sample_01.ome|tif|16|-1,-1|256,4096"
