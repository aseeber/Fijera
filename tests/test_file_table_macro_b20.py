"""Tests for Batch 20 (`B20-1`) `File.*` & `Table.*` macro built-ins via `Macro_Runner`."""
from __future__ import annotations

import pathlib

import numpy as np
import pytest

from pyfiji.ij1 import analyzer, macro, open_dialog, save_dialog
from pyfiji.ij1.file_saver import FileSaver
from pyfiji.ij1.functions import Functions
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import GRAY8, ImagePlus
from pyfiji.ij1.interpreter import Interpreter, MacroError
from pyfiji.ij1.macro_builtins_array_table import clear_named_tables
from pyfiji.ij1.macro_runner import Macro_Runner
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.window_manager import WindowManager

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _run_macro(code: str, options: str = "") -> list[str]:
    """Run macro end-to-end via `Macro_Runner().run_macro` and return new `IJ.logs` lines."""
    start = len(IJ.logs)
    if options:
        macro.set_options(options)
    result = Macro_Runner().run_macro(code, "")
    assert result != "[aborted]", f"macro aborted unexpectedly: {code!r}"
    return list(IJ.logs[start:])


def _run_macro_last(code: str, options: str = "") -> str:
    logs = _run_macro(code, options=options)
    assert logs, f"macro produced no log output: {code!r}"
    return logs[-1]


@pytest.fixture(autouse=True)
def _clean_b20_state():
    """Isolate `OpenDialog`, `SaveDialog`, `Macro`, tables, and `WindowManager`."""
    saved_od_listener = open_dialog.show_listener
    saved_sd_listener = save_dialog.show_listener
    open_dialog.reset()
    macro.reset()
    clear_named_tables()
    analyzer.set_results_table(None)
    WindowManager.reset()
    yield
    open_dialog.show_listener = saved_od_listener
    save_dialog.show_listener = saved_sd_listener
    open_dialog.reset()
    macro.reset()
    clear_named_tables()
    analyzer.set_results_table(None)
    WindowManager.reset()


# -- 1. Namespace partitions & remaining refusals ----------------------------------------


def test_file_and_table_partitions_and_remaining_absences():
    assert not (set(Functions.FILE_MEMBERS) & set(Functions.FILE_MEMBERS_ABSENT))
    assert Functions.FILE_MEMBERS_ABSENT == ("openUrlAsString", "openDialog")
    assert Functions.FILE_PREFIXES == ("setDefaultDir", "getDefaultDir")
    assert Functions.FILE_PREFIXES_ABSENT == ()
    assert Functions.FILE_MEMBERS_ABSENT2 == ()
    assert Functions.FILE_PREFIXES_ABSENT2 == ()
    assert Functions.FILE_ABSENT_COUNT == 2

    assert not (set(Functions.TABLE_MEMBERS) & set(Functions.TABLE_MEMBERS_ABSENT))
    assert Functions.TABLE_PREFIXES_ABSENT == ()
    assert {
        "applyMacro", "saveColumnHeader", "showArray",
    } <= set(Functions.TABLE_MEMBERS)

    java_path = ROOT / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "macro" / "Functions.java"
    if java_path.exists():
        import re

        java = java_path.read_text(encoding="utf-8")
        file_body = java[java.index("String doFile()"):java.index("private void openSequence()")]
        assert set(re.findall(r'name\.equals\("(\w+)"\)', file_body)) == (
            set(Functions.FILE_MEMBERS) | set(Functions.FILE_MEMBERS_ABSENT)
        )
        assert set(re.findall(r'name\.startsWith\("(\w+)"\)', file_body)) == (
            set(Functions.FILE_PREFIXES) | set(Functions.FILE_PREFIXES_ABSENT)
        )
        table_chain = (
            java.split("private Variable doTable() {", 1)[1]
            .split("Unrecognized function name", 1)[0]
        )
        for m in Functions.TABLE_MEMBERS + Functions.TABLE_MEMBERS_ABSENT:
            assert f'"{m}"' in table_chain, m

    for src, expected in (
        ('s = File.openUrlAsString("http://example.com");', "File.openUrlAsString"),
        ('s = File.openDialog("Pick");', "File.openDialog"),
        ("Table.setLocAndSize(0, 0, 100, 100);", "Table.setLocAndSize"),
        ("Table.setLocationAndSize(0, 0, 100, 100);", "Table.setLocationAndSize"),
    ):
        with pytest.raises(NotTranscribed, match=expected):
            Interpreter().run_with_argument(src, None)

    for bad_src in ('s = File.noSuchMember("x");', "Table.noSuchMember();"):
        with pytest.raises(MacroError) as caught:
            Interpreter().run_with_argument(bad_src, None)
        assert "Unrecognized" in caught.value.message


# -- 2. File.open / print(f, ...) / File.close -------------------------------------------


def test_file_open_print_and_close_round_trip(tmp_path: pathlib.Path):
    out_file = tmp_path / "notes.txt"
    p = str(out_file).replace("\\", "/")
    out = _run_macro_last(
        f'f = File.open("{p}");'
        'print(f, "line1");'
        'print(f, "line2\\n");'
        'print(f, "line3");'
        'File.close(f);'
        f'print(f + "|" + File.exists("{p}"));'
    )
    assert out == "~0~|1"
    lines = out_file.read_text(encoding="utf-8").splitlines()
    assert lines == ["line1", "line2", "line3"]

    # Re-opening another file succeeds once the first handle is closed.
    out_file2 = tmp_path / "second.csv"
    p2 = str(out_file2).replace("\\", "/")
    _run_macro(
        f'f = File.open("{p2}");'
        'print(f, "a,b");'
        'File.close(f);'
    )
    assert out_file2.read_text(encoding="utf-8").splitlines() == ["a,b"]


def test_file_open_and_close_error_guards(tmp_path: pathlib.Path):
    p1 = str(tmp_path / "a.txt").replace("\\", "/")
    p2 = str(tmp_path / "b.txt").replace("\\", "/")
    bin_path = tmp_path / "data.bin"
    bin_path.write_bytes(b"\x01\x02")
    p_bin = str(bin_path).replace("\\", "/")

    # print("~0~", ...) without an open file raises MacroError("File not open").
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('print("~0~", "hi");', None)
    assert "File not open" in caught.value.message

    # File.close with non-"~0~" handle raises MacroError("Invalid file variable").
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument('File.close("not_a_handle");', None)
    assert "Invalid file variable" in caught.value.message

    # Existing non-whitelisted suffix is refused.
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument(f'f = File.open("{p_bin}");', None)
    assert "suffix" in caught.value.message

    # Second concurrent File.open refuses while first is open; close in finally to release handle.
    interp = Interpreter()
    try:
        with pytest.raises(MacroError) as caught:
            interp.run_with_argument(f'f1 = File.open("{p1}"); f2 = File.open("{p2}");', None)
        assert "only one file" in caught.value.message
    finally:
        if interp.func is not None and interp.func.writer is not None:
            interp.func.writer.close()
            interp.func.writer = None


def test_file_open_with_save_dialog_options_and_cancel(tmp_path: pathlib.Path):
    target = tmp_path / "chosen.txt"
    t_str = str(target).replace("\\", "/")
    out = _run_macro_last(
        'f = File.open("");'
        'print(f, "from_dialog");'
        'File.close(f);'
        'print(f);',
        options=f"path=[{t_str}]",
    )
    assert out == "~0~"
    assert target.read_text(encoding="utf-8").splitlines() == ["from_dialog"]

    # Cancelled SaveDialog returns "".
    macro.set_options(None)
    save_dialog.show_listener = lambda title, default_dir, default_name: None
    assert _run_macro_last('f = File.open(""); print("[" + f + "]");') == "[]"


# -- 3. File.openAsRawString -------------------------------------------------------------


def test_file_open_as_raw_string_latin1_and_byte_cap(tmp_path: pathlib.Path):
    # Raw binary file > 5000 bytes: no count caps at 5000; explicit count caps at count.
    raw_bytes = bytes(range(256)) * 25  # 6400 bytes
    bin_file = tmp_path / "blob.bin"
    bin_file.write_bytes(raw_bytes)
    p_bin = str(bin_file).replace("\\", "/")

    # CRLF + high-bit Latin-1 bytes in .txt (> 5000 bytes): .txt without count reads whole file.
    txt_bytes = (b"abc\r\n\xe9\xff" * 800)  # 5600 bytes
    txt_file = tmp_path / "big.txt"
    txt_file.write_bytes(txt_bytes)
    p_txt = str(txt_file).replace("\\", "/")

    out = _run_macro_last(
        f's_bin_def = File.openAsRawString("{p_bin}");'
        f's_bin_cap = File.openAsRawString("{p_bin}", 12);'
        f's_bin_big = File.openAsRawString("{p_bin}", 99999);'
        f's_txt_def = File.openAsRawString("{p_txt}");'
        f's_txt_cap = File.openAsRawString("{p_txt}", 7);'
        'print("" + lengthOf(s_bin_def) + "|" + lengthOf(s_bin_cap) + "|" '
        '+ lengthOf(s_bin_big) + "|" + lengthOf(s_txt_def) + "|" + lengthOf(s_txt_cap) + "|" '
        '+ charCodeAt(s_txt_cap, 3) + "," + charCodeAt(s_txt_cap, 4) + "," '
        '+ charCodeAt(s_txt_cap, 5) + "," + charCodeAt(s_txt_cap, 6));'
    )
    assert out == "5000|12|6400|5600|7|13,10,233,255"

    # Missing file raises MacroError("File not found").
    missing = str(tmp_path / "missing.bin").replace("\\", "/")
    with pytest.raises(MacroError) as caught:
        Interpreter().run_with_argument(f's = File.openAsRawString("{missing}");', None)
    assert "File not found" in caught.value.message


# -- 4. File.directory / File.name / File.nameWithoutExtension & DefaultDir --------------


def test_file_last_dir_name_and_default_dir_builtins(tmp_path: pathlib.Path):
    # Initial unset last dir/name return "".
    assert _run_macro_last(
        'print("[" + File.directory + "|" + File.name + "|" + File.nameWithoutExtension + "]");'
    ) == "[||]"

    open_dialog.set_last_directory(str(tmp_path) + "/")
    open_dialog.set_last_name("sample_01.tif")
    assert _run_macro_last(
        'print(File.directory() + "|" + File.name() + "|" + File.nameWithoutExtension());'
    ) == f"{tmp_path}/|sample_01.tif|sample_01"

    # IJ1 Functions.nameWithoutExtension only strips extensions with (len - dotIndex) <= 5.
    open_dialog.set_last_name("archive.tar.gz")
    assert _run_macro_last("print(File.nameWithoutExtension);") == "archive.tar"
    open_dialog.set_last_name("report.longext")
    assert _run_macro_last("print(File.nameWithoutExtension);") == "report.longext"
    open_dialog.set_last_name("plain")
    assert _run_macro_last("print(File.nameWithoutExtension);") == "plain"

    # setDefaultDir / setDefaultDirectory and getDefaultDir (both with and without parens).
    d1 = str(tmp_path / "dir_one").replace("\\", "/")
    d2 = str(tmp_path / "dir_two").replace("\\", "/")
    out = _run_macro_last(
        f'File.setDefaultDir("{d1}");'
        'g1 = File.getDefaultDir;'
        'g2 = File.getDefaultDir();'
        f'File.setDefaultDirectory("{d2}");'
        'g3 = File.getDefaultDirectory();'
        'print(g1 + "|" + g2 + "|" + g3);'
    )
    assert out == f"{d1}/|{d1}/|{d2}/"


# -- 5. File.openSequence ----------------------------------------------------------------


def test_file_open_sequence_full_and_with_options(tmp_path: pathlib.Path):
    seq_dir = tmp_path / "seq"
    seq_dir.mkdir()
    for idx, fill in enumerate((10, 20, 30), start=1):
        arr = np.full((1, 8, 8), fill, dtype=np.uint8)
        imp = ImagePlus(f"img_0{idx}.tif", arr, GRAY8)
        FileSaver(imp).save_as_tiff(str(seq_dir / f"img_0{idx}.tif"))
    # Excluded .txt file should be ignored by FolderOpener.
    (seq_dir / "notes.txt").write_text("ignore me", encoding="utf-8")

    d_str = str(seq_dir).replace("\\", "/")
    out = _run_macro_last(
        f'File.openSequence("{d_str}");'
        'getDimensions(w, h, c, s, f);'
        'setSlice(2); v2 = getPixel(0, 0);'
        't1 = getTitle();'
        'close();'
        f'File.openSequence("{d_str}", "filter=img_ start=1 step=2 count=2");'
        'getDimensions(w2, h2, c2, s2, f2);'
        'setSlice(2); v_step = getPixel(0, 0);'
        'close();'
        'print("" + w + "x" + h + "x" + s + ":" + v2 + ":" + t1 + "|" + s2 + ":" + v_step);'
    )
    assert out == "8x8x3:20:seq|2:30"


# -- 6. Table.saveColumnHeaders / Table.applyMacro / Table.showArrays --------------------


def test_table_save_column_headers_singular_and_plural(tmp_path: pathlib.Path):
    no_hdr_path = tmp_path / "no_headers.csv"
    with_hdr_path = tmp_path / "with_headers.csv"
    p_no = str(no_hdr_path).replace("\\", "/")
    p_yes = str(with_hdr_path).replace("\\", "/")

    _run_macro(
        'Table.create("Hdr");'
        'Table.set("A", 0, 10);'
        'Table.set("B", 0, 20);'
        'Table.showRowNumbers(false, "Hdr");'
        'Table.saveColumnHeaders(false, "Hdr");'
        f'Table.save("{p_no}", "Hdr");'
        'Table.saveColumnHeader(true, "Hdr");'
        f'Table.save("{p_yes}", "Hdr");'
    )
    no_hdr_lines = no_hdr_path.read_text(encoding="utf-8").splitlines()
    with_hdr_lines = with_hdr_path.read_text(encoding="utf-8").splitlines()
    assert no_hdr_lines == ["10,20"]
    assert with_hdr_lines == ["A,B", "10,20"]


def test_table_apply_macro_updates_creates_and_uses_row_and_labels():
    # Update existing columns, create uppercase column, ignore lowercase temp, use `row`, and Label.
    out = _run_macro_last(
        'Table.create("Calc");'
        'Table.set("Area", 0, 10); Table.set("Count", 0, 2); Table.set("Label", 0, "a");'
        'Table.set("Area", 1, 30); Table.set("Count", 1, 5); Table.set("Label", 1, "b");'
        'Table.set("1st col", 0, 1); Table.set("1st col", 1, 4);'
        'Table.applyMacro("tmp = Area / Count; Ratio = tmp + row; Area = Area * 2 + _1st_col; Label = Label + row;", "Calc");'
        'print("" + Table.get("Area", 0, "Calc") + "," + Table.get("Area", 1, "Calc")'
        '+ "|" + Table.get("Ratio", 0, "Calc") + "," + Table.get("Ratio", 1, "Calc")'
        '+ "|" + Table.columnExists("tmp", "Calc")'
        '+ "|" + Table.getString("Label", 0, "Calc") + "," + Table.getString("Label", 1, "Calc"));'
    )
    assert out == "21,64|5,7|0|a0,b1"

    # Supports "Results" both as second arg and as IJ1's reversed first arg ("Results", macro).
    out_res = _run_macro_last(
        'setResult("X", 0, 3); setResult("X", 1, 7); updateResults();'
        'Table.applyMacro("X = X + 10;");'
        'Table.applyMacro("Results", "Y = X * 2;");'
        'print("" + getResult("X", 0) + "," + getResult("Y", 0) + "," + getResult("Y", 1));'
    )
    assert out_res == "13,26,34"

    # Macro error inside Table.applyMacro does not break outer batch-mode macro execution.
    out_err = _run_macro_last(
        'setBatchMode(true);'
        'Table.create("Safe"); Table.set("V", 0, 9);'
        'Table.applyMacro("V = undefinedVar + 1;", "Safe");'
        'print("" + Table.get("V", 0, "Safe") + "|" + is("Batch Mode"));'
    )
    assert out_err == "9|1"


def test_table_show_arrays_single_multi_mismatched_and_options():
    out = _run_macro_last(
        'x = newArray(1, 2, 3);'
        'y = newArray(10, 20);'
        'tags = newArray("p", "q", "r");'
        'Table.showArrays("Joined", x, y, tags);'
        'single = newArray(7, 8);'
        'Table.showArray(single);'
        'Table.showArrays("Indexed (index)", x, y);'
        'Table.showArrays("Numbered (row)", x, y);'
        'print("" + Table.size("Joined") + ":" + Table.get("x", 2, "Joined")'
        '+ ":" + Table.getString("y", 2, "Joined") + ":" + Table.getString("tags", 1, "Joined")'
        '+ "|" + Table.size("single") + ":" + Table.get("Value", 1, "single")'
        '+ "|" + Table.getString("Index", 2, "Indexed") + ":" + Table.size("Numbered"));'
    )
    assert out == "3:3::q|2:8|2:3"
