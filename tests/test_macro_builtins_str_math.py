"""Tests for Batch 6 (`B6-1`) macro built-ins: strings, math, list, wait, time & IJ."""
from __future__ import annotations

import hashlib
import math

import pytest

from pyfiji.ij1 import analyzer, ij as ij_module
from pyfiji.ij1 import macro_constants as mc
from pyfiji.ij1.functions import BUILT_IDS, Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.shortfall import NotTranscribed


def _run_macro_logs(code: str) -> list[str]:
    """Run macro code and return lines logged to `IJ.logs` during execution."""
    start = len(IJ.logs)
    Interpreter().run_with_argument(code, None)
    return list(IJ.logs[start:])


def _run_macro_last(code: str) -> str:
    logs = _run_macro_logs(code)
    assert logs, f"macro produced no log output: {code!r}"
    return logs[-1]


# -- 1. `BUILT_IDS` & dispatcher coverage ------------------------------------------------


def test_b6_1_fifteen_ids_are_in_built_ids_and_named():
    expected = {
        mc.WAIT, mc.MATH, mc.GET_TIME, mc.LENGTH_OF, mc.CHAR_CODE_AT,
        mc.PARSE_FLOAT, mc.MATCHES, mc.TO_HEX, mc.TO_BINARY, mc.FROM_CHAR_CODE,
        mc.TO_STRING, mc.REPLACE, mc.STRING, mc.LIST, mc.IJ_CALL,
    }
    assert len(expected) == 15
    assert expected <= BUILT_IDS
    # 83 in B6-1 -> 91 in B6-2 -> 115 in B6-3 -> 118 in Batch 15 (B15-3: bitDepth, getThreshold, lastIndexOf) -> 119 in Batch 17 (B17-1: getProfile).
    assert len(BUILT_IDS) == 119
    names = {mc.FUNCTION_NAMES[i] for i in expected}
    assert names == {
        "wait", "Math", "getTime", "lengthOf", "charCodeAt",
        "parseFloat", "matches", "toHex", "toBinary", "fromCharCode",
        "toString", "replace", "String", "List", "IJ",
    }


def test_namespace_inventories_cover_ij1_and_refuse_absent_members():
    # Every declared member set must be disjoint from its absent set
    for built, absent in (
        (Functions.MATH_MEMBERS, Functions.MATH_MEMBERS_ABSENT),
        (Functions.STRING_MEMBERS, Functions.STRING_MEMBERS_ABSENT),
        (Functions.LIST_MEMBERS, Functions.LIST_MEMBERS_ABSENT),
        (Functions.IJ_MEMBERS, Functions.IJ_MEMBERS_ABSENT),
    ):
        assert not set(built) & set(absent)

    # Absent members raise NotTranscribed naming the member
    for src, expected_substr in (
        ('String.copy("x");', "String.copy"),
        ('s = String.paste();', "String.paste"),
        ('String.copyResults();', "String.copyResults"),
        ('String.show("x");', "String.show"),
        ('String.setFontSize(12);', "String.setFontSize"),
        ('IJ.redirectErrorMessages();', "IJ.redirectErrorMessages"),
        ('IJ.renameResults("B");', "IJ.renameResults"),
    ):
        with pytest.raises(NotTranscribed, match=expected_substr):
            Interpreter().run_with_argument(src, None)

    # Unrecognized members reach IJ1's MacroError ("Unrecognized ..."), not NotTranscribed
    for src in (
        "x = Math.noSuchFunc(1);",
        "String.noSuchFunc();",
        "List.noSuchFunc();",
        "IJ.noSuchFunc();",
    ):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(src, None)
        assert "Unrecognized" in caught.value.message


# -- 2. `7L` probes & core built-ins (oracle-verified via headless `jjs`) ----------------


def test_7l_probes_match_ij1_oracle():
    assert _run_macro_last('print(parseFloat("2.5")*2);') == "5"
    assert _run_macro_last('print(IJ.pad(7,3));') == "007"
    assert _run_macro_last('s="abcdef"; print(substring(s,1,3)+lengthOf(s)+indexOf(s,"d"));') == "bc9"
    assert _run_macro_last('print(replace("a-b-c","-","+"));') == "a+b+c"
    assert _run_macro_last('print(matches("abc","a.c"));') == "1"
    assert _run_macro_last('print(fromCharCode(65)+charCodeAt("B",0));') == "A66"
    assert _run_macro_last('print(toString(5)+"x");') == "5x"
    assert _run_macro_last('print(String.join(newArray("a","b"), "-"));') == "a-b"
    assert _run_macro_last('print(Math.sqrt(16));') == "4"
    assert _run_macro_last('print(Math.max(2,5));') == "5"
    assert _run_macro_last('List.set("k","v"); print(List.get("k"));') == "v"
    assert _run_macro_last('wait(1); print("ok");') == "ok"
    assert _run_macro_last('print((getTime()>0));') == "1"


def test_wait_records_duration_and_get_time_is_epoch_ms():
    before_waits = len(IJ.waits)
    _run_macro_logs("wait(0); wait(-5);")
    assert IJ.waits[before_waits:] == [0, -5]
    t = float(_run_macro_last("print(toString(getTime(), 0));"))
    assert t > 1_700_000_000_000.0


def test_parse_float_matches_ij1():
    assert _run_macro_last('print(parseFloat("3.14 px"));') == "3.14"
    assert _run_macro_last('print("" + parseFloat("abc"));') == "NaN"
    assert _run_macro_last('print(parseFloat("  -1.5e2  "));') == "-150"


def test_length_of_handles_strings_arrays_and_array_elements():
    assert _run_macro_last('s="hello"; print(lengthOf(s));') == "5"
    assert _run_macro_last('print(lengthOf("abc" + "de"));') == "5"
    assert _run_macro_last('a=newArray(1,2,3); a[4]=5; print(lengthOf(a));') == "5"
    assert _run_macro_last('a=newArray("hello", "world"); print(lengthOf(a[0]));') == "5"
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument("x=5; print(lengthOf(x));", None)
    assert "String or array expected" in caught.value.message
    with pytest.raises(MacroError) as caught2:
        Interpreter().run_with_argument("print(lengthOf(newArray(1,2,3)));", None)
    assert "String or array expected" in caught2.value.message


def test_char_code_at_and_from_char_code():
    assert _run_macro_last('print(charCodeAt("ABC", 1));') == "66"
    assert _run_macro_last('print(fromCharCode(65, 66, 67));') == "ABC"
    assert _run_macro_last('print("[" + fromCharCode() + "]");') == "[]"
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('print(charCodeAt("ABC", 3));', None)
    assert "outside of the 0-2 range" in caught.value.message
    with pytest.raises(MacroError) as caught2:
        Interpreter().run_with_argument("print(fromCharCode(70000));", None)
    assert "out of 0-65535 range" in caught2.value.message


def test_to_hex_to_binary_and_to_string():
    assert _run_macro_last("print(toHex(255));") == "ff"
    assert _run_macro_last("print(toHex(-1));") == "ffffffff"
    assert _run_macro_last("print(toBinary(10));") == "1010"
    assert _run_macro_last("print(toBinary(-1));") == "1" * 32
    assert _run_macro_last("print(toString(1/3));") == "0.3333"
    assert _run_macro_last("print(toString(1/3, 2));") == "0.33"
    # `1.53t` single-variable precision preservation vs expression string coercion:
    assert _run_macro_last("x=1/3; print(toString(x, 6));") == "0.333333"
    assert _run_macro_last("print(toString(1/3, 6));") == "0.333300"
    assert _run_macro_last('print(toString("abc", 2));') == "NaN"
    assert _run_macro_last('print(toString("hi"));') == "hi"


def test_replace_and_matches():
    # Single-char literal replacement vs multi-char regex replacement (`Functions.java:3912`)
    assert _run_macro_last('print(replace("a.b.c", ".", "-"));') == "a-b-c"
    assert _run_macro_last('print(replace("a12b34c", "\\\\d+", "X"));') == "aXbXc"
    assert _run_macro_last('print(matches("abc123", "[a-z]+\\\\d+"));') == "1"
    assert _run_macro_last('print(matches("abc123", "[a-z]+"));') == "0"
    with pytest.raises(MacroError):
        Interpreter().run_with_argument('print(matches("a", "[unclosed"));', None)


# -- 3. `Math.*` (`Functions.java:339-405`) ----------------------------------------------


def test_math_namespace_two_to_five_args_and_one_arg():
    assert _run_macro_last("print(Math.min(3, 7));") == "3"
    assert _run_macro_last('print("" + Math.min(3, NaN));') == "NaN"
    assert _run_macro_last('print("" + Math.max(NaN, 3));') == "NaN"
    assert _run_macro_last("print(Math.pow(2, 10));") == "1024"
    assert _run_macro_last("print(Math.constrain(15, 0, 10));") == "10"
    assert _run_macro_last("print(Math.constrain(-5, 0, 10));") == "0"
    assert _run_macro_last('print("" + Math.constrain(NaN, 0, 10));') == "NaN"
    assert _run_macro_last("print(Math.map(5, 0, 10, 100, 200));") == "150"
    assert _run_macro_last("print(Math.map(5, 1, 1, 0, 10));") == "Infinity"
    assert _run_macro_last("print(Math.ceil(2.1));") == "3"
    assert _run_macro_last("print(Math.floor(2.9));") == "2"
    assert _run_macro_last("print(Math.abs(-4));") == "4"
    assert _run_macro_last("print(Math.sqr(5));") == "25"
    assert _run_macro_last('print("" + Math.sqr(NaN));') == "NaN"
    assert _run_macro_last("print(Math.log10(1000));") == "3"
    assert _run_macro_last("print(Math.log10(0));") == "-Infinity"
    assert _run_macro_last('print("" + Math.log10(-1));') == "NaN"
    assert _run_macro_last("print(Math.round(NaN));") == "0"
    assert _run_macro_last("print(toString(Math.erf(1.0), 4));") == "0.8427"
    assert _run_macro_last('print("" + Math.erf(NaN));') == "NaN"
    assert _run_macro_last("print(Math.erf(10));") == "1"
    assert _run_macro_last("print(Math.erf(-10));") == "-1"
    assert _run_macro_last("print(toString(Math.toRadians(180), 4));") == "3.1416"
    assert _run_macro_last("print(Math.toDegrees(PI));") == "180"
    # Existing NUMERIC_FUNCTION tokens inside Math.* (`sin`, `cos`, `atan2`, etc.)
    assert float(_run_macro_last("print(toString(Math.atan2(1, 1), 6));")) == pytest.approx(math.pi / 4, abs=1e-5)
    assert float(_run_macro_last("print(toString(Math.sin(PI/2), 6));")) == pytest.approx(1.0, abs=1e-6)
    assert float(_run_macro_last("print(toString(Math.cos(0), 6));")) == pytest.approx(1.0, abs=1e-6)
    assert float(_run_macro_last("print(toString(Math.exp(1), 4));")) == pytest.approx(math.e, abs=1e-4)
    assert float(_run_macro_last("print(toString(Math.log(exp(1)), 6));")) == pytest.approx(1.0, abs=1e-6)
    assert float(_run_macro_last("print(toString(Math.tan(0), 6));")) == pytest.approx(0.0, abs=1e-6)
    assert float(_run_macro_last("print(toString(Math.atan(1), 6));")) == pytest.approx(math.pi / 4, abs=1e-5)
    assert float(_run_macro_last("print(toString(Math.asin(1), 6));")) == pytest.approx(math.pi / 2, abs=1e-5)
    assert float(_run_macro_last("print(toString(Math.acos(1), 6));")) == pytest.approx(0.0, abs=1e-6)


# -- 4. `String.*` (`Functions.java:4957-5098`) ------------------------------------------


def test_string_buffer_join_trim_pad_and_headings():
    out = _run_macro_last(
        'String.resetBuffer(); String.append("ab"); String.append("cd"); '
        'print(String.buffer());'
    )
    assert out == "abcd"
    assert _run_macro_last('a = newArray(1, 2.5, "hi"); print(String.join(a, "|"));') == "1|2.5000|hi"
    assert _run_macro_last('a = newArray(1, 2.5, "hi"); print(String.join(a));') == "1, 2.5000, hi"
    assert _run_macro_last('print("[" + String.trim(fromCharCode(1, 32) + "hi" + fromCharCode(10)) + "]");') == "[hi]"
    # U+00A0 is > U+0020 so Java String.trim() keeps it:
    assert _run_macro_last('print(charCodeAt(String.trim(fromCharCode(160) + "hi"), 0));') == "160"
    assert _run_macro_last('print(String.pad(42, 5));') == "00042"
    assert _run_macro_last('print(String.pad("ab", 4));') == "00ab"

    rt = analyzer.get_results_table()
    try:
        rt.reset()
        rt.increment_counter()
        rt.add_value("Area", 10.0)
        assert _run_macro_last("print(String.getResultsHeadings());") == rt.get_column_headings()
    finally:
        rt.reset()
        analyzer.set_results_table(None)


def test_string_format_matches_java_formatter_with_doubles():
    assert _run_macro_last('print(String.format("%.2f", 3.14159));') == "3.14"
    assert _run_macro_last('print(String.format("%s|%s", 1, 2.5));') == "1.0|2.5"
    assert _run_macro_last('print(String.format("%,.1f", 1234.5));') == "1,234.5"
    assert _run_macro_last('print(String.format("%08.2f", -12.5));') == "-0012.50"
    assert _run_macro_last('print(String.format("%(.2f", -12.5));') == "(12.50)"
    assert _run_macro_last('print(String.format("%.4g", 0.0001));') == "0.0001000"
    assert _run_macro_last('print(String.format("%.4G", 1234.5));') == "1235"
    assert _run_macro_last('print(String.format("%2$.1f-%1$.1f", 1, 2));') == "2.0-1.0"
    assert _run_macro_last('print(String.format("100%% %.1f", 9.95));') == "100% 10.0"
    assert _run_macro_last('print(String.format("%f|%f", 0/0, 1/0));') == "NaN|Infinity"
    assert _run_macro_last('print(String.format("%b", 0));') == "true"
    assert _run_macro_last('print(String.format("%a", 1.5));') == "0x1.8p0"
    # In IJ1, params are ArrayList<Double>, so %d throws IllegalFormatConversionException
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('print(String.format("%d", 42));', None)
    assert "IllegalFormatConversionException" in caught.value.message


# -- 5. `List.*` (`Functions.java:5710-5847`) --------------------------------------------


def test_list_operations_and_arrays_roundtrip():
    out = _run_macro_last(
        'List.set("b", "2"); List.set("a", 1); '
        'print(List.size() + "|" + List.get("a") + "|" + List.get("missing") '
        '+ "|" + List.indexOf("b") + "|" + List.getList());'
    )
    assert out == "2|1||1|a=1\nb=2\n"

    assert _run_macro_last(
        'List.set("b", "2"); List.set("a", "1"); List.toArrays(k, v); '
        'print(k[0] + ":" + v[0] + "," + k[1] + ":" + v[1]);'
    ) == "a:1,b:2"

    assert _run_macro_last(
        'k = newArray("x", "y"); v = newArray("10", "20"); '
        'List.fromArrays(k, v); print(List.get("y"));'
    ) == "20"

    assert _run_macro_last(
        'List.setList("b=2\\na = 1\\n#comment\\nc: 3\\n"); '
        'print(List.get("a") + "|" + List.get("b") + "|" + List.get("c"));'
    ) == "1|2|3"

    assert _run_macro_last(
        'List.set("x", "99"); List.clear(); print(List.size());'
    ) == "0"

    assert _run_macro_last('List.setCommands(); print(List.get("Invert"));') != ""

    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('v = List.getValue("absent");', None)
    assert "Value not found" in caught.value.message


# -- 6. `IJ.*` (`Functions.java:6667-6750`) ----------------------------------------------


def test_ij_namespace_built_members():
    assert _run_macro_last("print(IJ.pad(-5, 4));") == "00-5"
    assert _run_macro_last('IJ.log("hello_from_ij_log");') == "hello_from_ij_log"
    assert _run_macro_last("print(IJ.getFullVersion());") == ij_module.get_full_version()
    assert _run_macro_last("print(IJ.getToolName());") == "rectangle"
    assert _run_macro_last("print(IJ.freeMemory());") != ""
    assert int(_run_macro_last("print(IJ.currentMemory());")) >= 0
    assert int(_run_macro_last("print(IJ.maxMemory());")) >= 0
    assert _run_macro_last('print(IJ.checksum("string MD5", "hello"));') == hashlib.md5(b"hello").hexdigest()
    assert _run_macro_last('print(IJ.checksum("string SHA-256", "hello"));') == hashlib.sha256(b"hello").hexdigest()

    rt = analyzer.get_results_table()
    try:
        rt.reset()
        for val in (10.0, 20.0, 30.0):
            rt.increment_counter()
            rt.add_value("Area", val)
        _run_macro_logs("IJ.deleteRows(0, 1);")
        assert rt.size() == 1
        assert rt.get_value("Area", 0) == 30.0
    finally:
        rt.reset()
        analyzer.set_results_table(None)
