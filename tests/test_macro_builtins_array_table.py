"""Tests for Batch 6 (`B6-2`) macro built-ins: `Array.*`, `Table.*`, Results, and `File.*`."""
from __future__ import annotations

import math
import pathlib

import pytest

from pyfiji.ij1 import analyzer
from pyfiji.ij1 import macro_constants as mc
from pyfiji.ij1.functions import BUILT_IDS, Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_builtins_array_table import clear_named_tables
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager


def _run_macro_logs(code: str) -> list[str]:
    """Run macro code and return lines logged to `IJ.logs` during execution."""
    start = len(IJ.logs)
    Interpreter().run_with_argument(code, None)
    return list(IJ.logs[start:])


def _run_macro_last(code: str) -> str:
    logs = _run_macro_logs(code)
    assert logs, f"macro produced no log output: {code!r}"
    return logs[-1]


@pytest.fixture(autouse=True)
def _clean_tables():
    clear_named_tables()
    analyzer.set_results_table(None)
    WindowManager.reset()
    yield
    clear_named_tables()
    analyzer.set_results_table(None)
    WindowManager.reset()


# -- 1. `BUILT_IDS` & inventory checks ----------------------------------------------------


def test_b6_2_ids_are_in_built_ids_and_named():
    expected = {
        mc.ARRAY_FUNC,
        mc.SET_RESULT,
        mc.UPDATE_RESULTS,
        mc.GET_RESULT,
        mc.GET_RESULTS_COUNT,
        mc.NRESULTS,
        mc.GET_RESULT_LABEL,
        mc.GET_RESULT_STRING,
        mc.TABLE,
        mc.FILE,
    }
    assert expected <= BUILT_IDS
    names = {mc.FUNCTION_NAMES[i] for i in expected}
    assert names == {
        "Array",
        "setResult",
        "updateResults",
        "getResult",
        "getResultsCount",
        "nResults",
        "getResultLabel",
        "getResultString",
        "Table",
        "File",
    }


def test_array_table_file_inventories_and_refusals():
    for built, absent in (
        (Functions.ARRAY_MEMBERS, Functions.ARRAY_MEMBERS_ABSENT),
        (Functions.TABLE_MEMBERS, Functions.TABLE_MEMBERS_ABSENT + Functions.TABLE_PREFIXES_ABSENT),
        (Functions.FILE_MEMBERS, Functions.FILE_MEMBERS_ABSENT + Functions.FILE_MEMBERS_ABSENT2),
    ):
        assert not set(built) & set(absent)

    for src, expected_substr in (
        ("Table.setLocAndSize(0, 0, 100, 100);", "Table.setLocAndSize"),
        ("Table.applyMacro(\"x=1;\");", "Table.applyMacro"),
        ("Table.saveColumnHeaders(true);", "Table.saveColumnHeaders"),
        ("Table.showArray();", "Table.showArray"),
        ('s = File.openAsRawString("/tmp/x");', "File.openAsRawString"),
        ('s = File.openDialog("t");', "File.openDialog"),
    ):
        with pytest.raises(NotTranscribed, match=expected_substr):
            Interpreter().run_with_argument(src, None)

    for src in (
        "a = newArray(1); b = Array.noSuchOp(a);",
        "Table.noSuchOp();",
        's = File.noSuchOp("x");',
    ):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(src, None)
        assert "Unrecognized" in caught.value.message


# -- 2. `7L` probes & `Array.*` (oracle-verified via headless `jjs`) ----------------------


def test_7l_array_probes():
    assert _run_macro_last(
        "a=newArray(1,2,3); Array.getStatistics(a,mn,mx,mean); print(mean);"
    ) == "2"
    assert _run_macro_last("a=Array.sort(newArray(3,1,2)); print(a[0]);") == "1"
    assert _run_macro_last("a=Array.concat(newArray(1),newArray(2)); print(a.length);") == "3"
    assert _run_macro_last("a=Array.getSequence(4); print(a[3]);") == "3"


def test_array_get_statistics_all_arities_and_edge_cases():
    assert _run_macro_last(
        'a=newArray(1,2,3); Array.getStatistics(a,mn,mx,mean,sd); print(""+mn+","+mx+","+mean+","+sd);'
    ) == "1,3,2,1"
    assert _run_macro_last(
        'a=newArray(5); Array.getStatistics(a,mn,mx,mean,sd); print(""+mn+","+mx+","+mean+","+sd);'
    ) == "0,0,0,0"
    assert _run_macro_last(
        'a=newArray(1); a[0]=42; Array.getStatistics(a,mn,mx,mean,sd); print(""+mn+","+mx+","+mean+","+sd);'
    ) == "42,42,42,NaN"
    assert _run_macro_last(
        'a=newArray(); Array.getStatistics(a,mn,mx,mean,sd); print(""+mn+","+mx+","+mean+","+sd);'
    ) == "Infinity,-Infinity,NaN,NaN"
    # Optional 2-arg form (array, min)
    assert _run_macro_last("a=newArray(7,3,9); Array.getStatistics(a,mn); print(mn);") == "3"


def test_array_sort_and_rank_positions():
    # Numeric primary + linked string secondary array (in-place mutation on both)
    assert _run_macro_last(
        'a=newArray(3,1,2); b=newArray("c","a","b"); Array.sort(a,b); '
        'print(""+a[0]+","+a[1]+","+a[2]+":"+b[0]+b[1]+b[2]);'
    ) == "1,2,3:abc"
    # Case-insensitive string sort
    assert _run_macro_last(
        'a=newArray("b","A","c"); Array.sort(a); print(a[0]+","+a[1]+","+a[2]);'
    ) == "A,b,c"
    # rankPositions numeric & string
    assert _run_macro_last(
        'a=newArray(3,1,2); r=Array.rankPositions(a); print(""+r[0]+","+r[1]+","+r[2]);'
    ) == "1,2,0"
    assert _run_macro_last(
        'r=Array.rankPositions(newArray("b","A","c")); print(""+r[0]+","+r[1]+","+r[2]);'
    ) == "1,0,2"
    # Mixed strings and numbers error
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('a=newArray(1,"two"); Array.sort(a);', None)
    assert "Mixed strings and numbers" in caught.value.message


def test_array_transform_and_slice_ops():
    # reverse / invert mutates in place
    assert _run_macro_last(
        'a=newArray(1,2,3); Array.reverse(a); print(""+a[0]+","+a[1]+","+a[2]);'
    ) == "3,2,1"
    assert _run_macro_last(
        'a=newArray(1,2,3); b=Array.invert(a); print(""+b[0]+","+b[1]+","+b[2]);'
    ) == "3,2,1"
    # rotate mutates in place and supports negative rotations
    assert _run_macro_last(
        'a=newArray(1,2,3,4); Array.rotate(a,-1); print(""+a[0]+","+a[1]+","+a[2]+","+a[3]);'
    ) == "2,3,4,1"
    # concat arrays, strings, and numbers (newArray(1) is length-1 [0] in IJ1)
    assert _run_macro_last(
        'a=Array.concat(newArray(1),"hi",2.5); print(""+a.length+":"+a[0]+","+a[1]+","+a[2]);'
    ) == "3:0,hi,2.5"
    # sequence / getSequence
    assert _run_macro_last('a=Array.sequence(3); print(""+a.length+":"+a[0]+","+a[2]);') == "3:0,2"
    # copy, trim, slice, fill
    assert _run_macro_last(
        'a=newArray(10,20,30,40); c=Array.copy(a); Array.fill(a, 7); '
        'print(""+c[0]+","+a[0]+","+a[3]);'
    ) == "10,7,7"
    assert _run_macro_last(
        'a=Array.trim(newArray(10,20,30,40), 2); print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:10,20"
    assert _run_macro_last(
        'a=Array.slice(newArray(10,20,30,40), 1, 3); print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:20,30"
    assert _run_macro_last(
        'a=Array.slice(newArray(10,20,30), 1); print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:20,30"


def test_array_delete_filter_resample_maxima_angles_fourier_print():
    assert _run_macro_last(
        'a=Array.deleteValue(newArray(1,2,3,2), 2); print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:1,3"
    assert _run_macro_last(
        'a=Array.delete(newArray("x","y","x"), "x"); print(""+a.length+":"+a[0]);'
    ) == "1:y"
    assert _run_macro_last(
        'a=Array.deleteIndex(newArray(10,20,30), 1); print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:10,30"
    assert _run_macro_last(
        'a=Array.filter(newArray("foo.tif","bar.png","baz.tif"), ".tif"); '
        'print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:foo.tif,baz.tif"
    assert _run_macro_last(
        'a=Array.filter(newArray("foo1.tif","bar2.png","foo20.tif"), "(foo[0-9]+)"); '
        'print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:foo1.tif,foo20.tif"
    assert _run_macro_last(
        'a=Array.resample(newArray(0,10), 3); print(""+a[0]+","+a[1]+","+a[2]);'
    ) == "0,5,10"
    assert _run_macro_last(
        'a=Array.findMaxima(newArray(1,5,2,8,3,4,1), 2); print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:3,1"
    assert _run_macro_last(
        'a=Array.findMinima(newArray(5,1,6,2,7), 2); print(""+a.length+":"+a[0]+","+a[1]);'
    ) == "2:1,3"
    assert _run_macro_last(
        'a=Array.getVertexAngles(newArray(0,1,1,0), newArray(0,0,1,1), 1); print(""+a[0]+","+a[1]);'
    ) == "90,90"
    assert _run_macro_last(
        'a=Array.fourier(newArray(1,2,3,4), "hann"); print(""+a.length+":"+d2s(a[0],4)+","+d2s(a[1],4));'
    ) == "2:2.5000,1.8823"
    assert _run_macro_last('a=newArray(1,2.5,"hi"); Array.print("vals:", a);') == "vals: 1, 2.5000, hi"


# -- 3. Results functions (`setResult`, `updateResults`, `nResults`, `getResult*`) --------


def test_results_functions_and_7l_probes():
    assert _run_macro_last(
        'setResult("A",0,5); setResult("A",1,10); '
        'setResult("Label",0,"r0"); setResult("S",0,"hi"); '
        'updateResults(); '
        'print(""+nResults+","+getResultsCount()+","+getResult("A",0)+","+getResult("A")+","'
        '+getResult("X",0)+","+getResultString("S",0)+","+getResultLabel(0));'
    ) == "2,2,5,10,NaN,hi,r0"

    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('setResult("A", 0, 1); x = getResult("A", 5);', None)
    assert "out of range" in caught.value.message


# -- 4. `Table.*` (custom named tables vs `"Results"`) ------------------------------------


def test_table_create_set_get_isolated_from_system_results():
    # `7L.67`: Table.create("T"); Table.set("c",0,1); print(Table.get("c",0));
    out = _run_macro_last(
        'setResult("sys", 0, 99); '
        'Table.create("T"); Table.set("c", 0, 1); Table.set("s", 0, "abc"); '
        'print("" + Table.get("c", 0) + ":" + Table.getString("s", 0) '
        '+ ":" + getResult("sys", 0) + ":" + nResults + ":" + Table.size("T"));'
    )
    assert out == "1:abc:99:1:1"
    assert analyzer.get_results_table().size() == 1
    assert math.isnan(analyzer.get_results_table().get_value("sys", 0)) is False


def test_table_columns_rows_rename_sort_and_save_open(tmp_path: pathlib.Path):
    csv_path = str(tmp_path / "tbl.csv").replace("\\", "/")
    out = _run_macro_last(
        'Table.create("T"); '
        'Table.setColumn("A", newArray(10, 20, 30)); '
        'b_in = newArray(1); b_in[0] = 99; '
        'Table.setColumn("B", b_in); '
        'Table.setColumn("C", newArray(1, 2, 3, 4)); '
        'ex1 = Table.columnExists("B", "T"); '
        'Table.renameColumn("B", "B2", "T"); '
        'Table.deleteColumn("B2", "T"); '
        'ex2 = Table.columnExists("B2", "T"); '
        'Table.deleteRows(1, 2, "T"); '
        'colA = Table.getColumn("A", "T"); '
        'Array.getStatistics(Table.getColumn("C", "T"), cmin, cmax); '
        'Table.showRowNumbers(false, "T"); '
        'Table.showRowIndexes(false, "T"); '
        'Table.hideRowNumbers("T"); '
        f'Table.save("{csv_path}", "T"); '
        'Table.rename("T", "T2"); '
        f'Table.open("{csv_path}", "Reopened"); '
        'allH = Table.allHeadings; '
        'print(""+ex1+","+ex2+","+Table.size("T2")+","+colA.length+","+cmin+","+cmax'
        '+","+Table.size("Reopened")+","+startsWith(allH, "Area\\t"));'
    )
    assert out == "1,0,2,2,1,4,2,1"
    assert (tmp_path / "tbl.csv").is_file()

    # Table.reset clears rows in place
    assert _run_macro_last(
        'Table.create("R"); Table.set("x", 0, 5); Table.reset("R"); print(Table.size("R"));'
    ) == "0"


def test_table_create_results_does_not_leak_named_table():
    out = _run_macro_last(
        'Table.create("Custom"); Table.set("k", 0, 7); '
        'Table.create("Results"); Table.set("r", 0, 42); '
        'print("" + getResult("r", 0) + ":" + Table.get("k", 0, "Custom"));'
    )
    assert out == "42:7"


# -- 5. `File.*` (`makeDirectory`, `exists`, `isDirectory`, etc.) -------------------------


def test_file_helpers(tmp_path: pathlib.Path):
    d = tmp_path / "sub"
    f = tmp_path / "sample.txt"
    f.write_text("hello", encoding="utf-8")
    d_str = str(d).replace("\\", "/")
    f_str = str(f).replace("\\", "/")
    f2_str = str(tmp_path / "copy.txt").replace("\\", "/")
    f3_str = str(tmp_path / "renamed.txt").replace("\\", "/")

    out = _run_macro_last(
        f'File.makeDirectory("{d_str}"); '
        f'e_dir = File.exists("{d_str}"); '
        f'is_d = File.isDirectory("{d_str}"); '
        f'is_f = File.isFile("{f_str}"); '
        f'ln = File.getLength("{f_str}"); '
        f'stem = File.getNameWithoutExtension("{f_str}"); '
        f'File.copy("{f_str}", "{f2_str}"); '
        f'File.append("world", "{f2_str}"); '
        f'ok_ren = File.rename("{f2_str}", "{f3_str}"); '
        f'txt = File.openAsString("{f3_str}"); '
        f'del_ok = File.delete("{f3_str}"); '
        f'par = File.getDirectory("{f_str}"); '
        'print(""+e_dir+","+is_d+","+is_f+":"+ln+":"+stem+":"+ok_ren+","+del_ok+":"+(indexOf(txt,"world")>=0)+":"+endsWith(par,"/"));'
    )
    assert out == "1,1,1:5:sample:1,1:1:1"
    assert d.is_dir()
    assert not (tmp_path / "renamed.txt").exists()


def test_table_get_column_directly_in_array_op_and_array_show():
    out = _run_macro_last(
        'Table.create("T"); '
        'Table.setColumn("v", newArray(2, 4, 6)); '
        'Array.getStatistics(Table.getColumn("v", "T"), mn, mx, mean); '
        'vals = newArray(10, 20); '
        'Array.show("ArrTbl", vals); '
        'print(""+mn+","+mx+","+mean+":"+Table.size("ArrTbl"));'
    )
    assert out == "2,6,4:2"
