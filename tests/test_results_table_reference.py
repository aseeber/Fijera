"""ij1's `ResultsTable` is a format, and every byte of it is measured.

The reference is `docs/wayfinder/results-table.tsv` — 1283 cells recorded by
`tools/results_table_reference.js` under the bundled JRE's `jjs` with **no Fiji
running**, plus `-env.tsv` saying the run never loaded this machine's preferences.
Findings in `docs/wayfinder/results-table.md`
([#122](https://github.com/aseeber/PyFiji/issues/122)); scope decided in
`docs/wayfinder/plugin-mechanisms.md` §4.

WHAT THIS FILE IS DEFENDING AGAINST, IN ONE SENTENCE
====================================================
`docs/wayfinder/smfret-reference/hel1_spotf_spots.csv` writes `35` where a port reaching
for `f"{v:.3f}"` writes `35.000`, and `2.000` where a port reaching for *"integral values
print bare"* writes `2` — in the same file, thirty rows apart, because the rule is decided
**per column** and not per value.

SIX TIERS, FAILING DIFFERENTLY ON PURPOSE
=========================================
- **`d2s` against ij1, cell for cell** — 40 values at 10 precisions, each value carried as
  its raw IEEE bits so a Python literal that rounds differently cannot stand in for the
  double ij1 measured (`docs/agents/measuring.md`, #93's rule).
- **The table against ij1** — the same values through `getValueAsString`, plus the `pin`
  group, which is the only tier that can see the `counter<25` guard at all.
- **The file against ij1** — eight `saveAs` outputs asserted as *bytes*, and each one
  reopened, because a format that round-trips through its own writer and reader can still
  be the wrong format.
- **The committed 4144-byte file** — opened, re-saved, and compared to the file itself
  rather than to this module's output. ij1 is a **fixed point** of that round trip
  (`spots/resave/fixedPoint` in the reference) and so this assertion is a reproduction of
  a measured property rather than a hope.
- **Three arms that raise rather than answer** — the `edge` group, appended after the
  first run because a review found them and not the sweep. Absurd input reachable through
  a public promised name, where a faithful-looking Python transcription throws an
  `OverflowError` or a `ValueError` and ij1 returns a string. Measured rather than
  reasoned about, which is the difference between this tier and a paragraph.
- **Seventeen permutations** — the `sort` group, appended by
  [#647](https://github.com/aseeber/PyFiji/issues/647) when `ResultsTable.sort(String)`
  was built for `Benchmark.run:90`. Every tier above grades a *rendering*; this one grades
  an *order*, and four of its cases are orders a reading of ij1's forty-eight lines gets
  wrong. See the block above `SORT_BENCH`.

WHY THE BYTE ASSERTIONS PASS A LINE SEPARATOR IN
================================================
`saveAs` writes with `PrintWriter.println`, which is the **platform's** separator — CRLF
here and LF on a Linux ij1, with no way to ask for the other. `save_as`'s
`line_separator` keyword exists for exactly this test, so that the byte comparison is a
statement about ij1's format rather than about this desktop's `os.linesep`;
`test_the_default_separator_is_the_platforms_and_not_a_constant` is what keeps the default
honest.
"""
from __future__ import annotations

import csv
import math
import os
import pathlib
import struct

import pytest

from pyfiji.ij1 import prefs, results_table
from pyfiji.ij1.results_table import ResultsTable, d2s

REPO = pathlib.Path(__file__).resolve().parent.parent
REFERENCE = REPO / "docs" / "wayfinder" / "results-table.tsv"
ENV = REPO / "docs" / "wayfinder" / "results-table-env.tsv"
SPOTS = REPO / "docs" / "wayfinder" / "smfret-reference" / "hel1_spotf_spots.csv"

#: ij1's `PrintWriter.println` on the machine the reference was measured on. Passed
#: explicitly wherever bytes are compared, so this file asserts the same thing on a
#: platform whose `os.linesep` is not this.
CRLF = "\r\n"


def _rows():
    with REFERENCE.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def _env():
    with ENV.open(newline="", encoding="utf-8") as handle:
        return {r["key"]: r["value"] for r in csv.DictReader(handle, delimiter="\t")}


def _group(name):
    return [r for r in _rows() if r["group"] == name]


def _double(bits: str) -> float:
    """The reference carries every value as `Double.doubleToRawLongBits`.

    A literal would be a second transcription of the number and could differ in the last
    bit — which is the whole subject here, since `d2s`'s answer at 2 places for `2.675`
    turns on the value being *below* the decimal literal rather than equal to it."""
    return struct.unpack(">d", bytes.fromhex(bits))[0]


def _unescape(text: str) -> bytes:
    """The reference's `escapeBytes`, read back.

    Deliberately strict — an unknown escape raises rather than passing through, so a
    reference written by a future version of the script cannot be silently half-read."""
    out = bytearray()
    i = 0
    while i < len(text):
        if text[i] != "\\":
            out.extend(text[i].encode("latin-1"))
            i += 1
            continue
        kind = text[i + 1]
        if kind in "rnt\\":
            out.append({"r": 0x0D, "n": 0x0A, "t": 0x09, "\\": 0x5C}[kind])
            i += 2
        elif kind == "x":
            out.append(int(text[i + 2:i + 4], 16))
            i += 4
        else:
            raise AssertionError(f"unknown escape {text[i:i + 4]!r}")
    return bytes(out)


def _tabs(text: str) -> str:
    """A tab-delimited heading or row line, in the reference's escaped spelling."""
    return text.replace("\t", "\\t")


# ---------------------------------------------------------------------------
# The reference's own shape and provenance
# ---------------------------------------------------------------------------

def test_the_reference_still_carries_all_seven_groups_at_full_size():
    """A reference that quietly lost a group still reports that every cell agrees.

    The `pin` group is the one worth counting: it is four cases of thirty rows, and three
    of the four exist only to *differ* from each other."""
    rows = _rows()
    assert len(rows) == 1283
    sizes = {name: len(_group(name))
             for name in ["d2s", "auto", "pin", "csv", "spots", "edge", "sort"]}
    assert sizes["d2s"] == 400, "40 values x 10 precisions"
    assert sizes["auto"] == 240, "the same 40 values x 6 precisions, through a table"
    assert sizes["pin"] == 120, "four doors x thirty rows"
    assert sizes["spots"] == 41
    assert sizes["edge"] == 33, "appended after the first run, never inserted"
    assert sizes["sort"] == 370, "appended at #647, never inserted"
    assert {r["name"] for r in _group("sort")} == set(SORT_CASES), (
        "every measured case has a builder here and every builder has a case")
    assert sum(sizes.values()) == len(rows), "every row belongs to a named group"
    assert {r["name"] for r in _group("pin")} == {
        "add.early", "add.late", "add.never", "set.late"}


def test_the_run_that_measured_this_never_read_this_machines_preferences():
    """#89's rule, and here it has teeth twice over.

    `new ResultsTable()` reads `Analyzer.getPrecision()`, which is `.precision` from
    `IJ_Prefs.txt`, and `saveAs` reads two option bits. If the sweep had loaded the
    team's file it would have measured their `Set Measurements` value and said nothing
    about it. It did not, and the two write-only bits read `false` because the
    *declaration* is what a JVM without `Prefs.load` keeps."""
    env = _env()
    assert env["prefs.loaded"] == "false"
    assert env["prefs.ijPrefsSizeBefore"] == "0"
    assert env["prefs.ijPrefsSizeAfter"] == "0"
    assert env["analyzer.precision"] == "3", "ij1's default, which the team's file agrees with"
    assert env["prefs.dontSaveHeaders"] == "false"
    assert env["prefs.dontSaveRowNumbers"] == "false"
    assert env["lineSeparator"] == "\\r\\n", "PrintWriter.println, on the target desktop"


def test_the_two_write_only_bits_read_false_here_for_ij1s_own_reason():
    """`Prefs.java:578-579` are commented out and `:616-617` are not.

    So both bits are *saved* and never *loaded*, and `prefs.bit` answers the declared
    value however `IJ_Prefs.txt` is set — which is what puts a header row and no row
    numbers in every CSV `save_as` writes."""
    assert prefs.DONT_SAVE_HEADERS_BIT.loaded is False
    assert prefs.DONT_SAVE_ROW_NUMBERS_BIT.loaded is False
    assert prefs.bit(prefs.DONT_SAVE_HEADERS_BIT) is False
    assert prefs.bit(prefs.DONT_SAVE_ROW_NUMBERS_BIT) is False
    assert ResultsTable().save_column_headers is True


# ---------------------------------------------------------------------------
# Tier 1 — `d2s` against ij1
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("row", _group("d2s"), ids=lambda r: f"{r['name']}@{r['arg']}")
def test_d2s_reproduces_ij1_at_every_value_and_precision(row):
    assert d2s(_double(row["bits"]), int(row["arg"])) == row["value"]


def test_the_four_boundaries_d2s_has_are_all_in_the_reference():
    """The sweep is only evidence if it straddles the arms, so this names them.

    Each of these is a *pair* — one row either side — and each pair is a place a
    reimplementation can be wrong while agreeing everywhere else."""
    answers = {(r["name"], r["arg"]): r["value"] for r in _group("d2s")}
    # HALF_UP at index 0, HALF_EVEN at every other index.
    assert answers[("twohalf", "0")] == "3", "df[0] is HALF_UP"
    assert f"{2.5:.0f}" == "2", "and Python's own default is not"
    assert answers[("twohalf", "1")] == "2.5"
    assert answers[("p2_675", "2")] == "2.67", "HALF_EVEN on the exact binary value"
    # The small-value arm, and that its comparison is `<` rather than `<=`.
    assert answers[("half", "0")] == "5.000E-1", "every non-zero |n| < 1 at 0 places"
    assert answers[("tiny1e_3", "3")] == "0.001", "exactly 1/10^3 stays decimal"
    assert answers[("tiny1e_3", "2")] == "1.000E-3"
    # The upper cutover: `> 999999999999`, strictly.
    assert answers[("nines12", "3")] == "999999999999.000"
    assert answers[("over12", "3")] == "1.000E12"
    # `Float.MAX_VALUE`'s hard-coded string, and that its negative is not caught.
    assert answers[("floatmax", "3")] == "3.4e38"
    assert answers[("negfloatmax", "3")] == "-3.403E38"


def test_the_float_max_constant_is_the_value_that_arm_compares_against():
    """`:920`'s `n==Float.MAX_VALUE` is a comparison against a **float** widened to
    double, so the constant here has to be that exact double and not `3.4e38`."""
    assert results_table.FLOAT_MAX_VALUE == float(struct.unpack(
        ">f", struct.pack(">I", 0x7F7FFFFF))[0])
    assert d2s(results_table.FLOAT_MAX_VALUE, 3) == "3.4e38"
    assert d2s(math.nextafter(results_table.FLOAT_MAX_VALUE, 0.0), 3) != "3.4e38"


def test_d2s_is_not_ij_d2s_and_the_difference_is_two_whole_arms():
    """`IJ.d2s` (`IJ.java:1000-1029`) has neither the small-value arm nor the
    `>999999999999` one, so the two public `d2s` methods disagree on ordinary numbers.

    Nothing in PyFiji builds `IJ.d2s`; this test exists so that the day something does,
    it cannot be pointed at this function. Both rows below are `ResultsTable.d2s`'s
    measured answers and both are places `IJ.d2s` would return something else — `0.5` and
    `1.000000000000` respectively."""
    assert d2s(0.5, 0) == "5.000E-1"
    assert d2s(1e12, 3) == "1.000E12"


# ---------------------------------------------------------------------------
# Tier 2 — the table's own formatting
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("row", _group("auto"), ids=lambda r: f"{r['name']}@{r['arg']}")
def test_a_one_row_table_formats_its_cell_as_ij1_does(row):
    """`getValueAsString` -> `n()` -> `d2s`, which is a different function from `d2s`
    alone: it chooses the precision, and the choice is what the spots file turns on."""
    table = ResultsTable()
    table.set_precision(int(row["arg"]))
    table.increment_counter()
    table.add_value("v", _double(row["bits"]))
    assert table.get_string_value("v", 0) == row["value"]


def test_the_integrality_test_is_a_java_int_cast_and_therefore_saturates():
    """`n()`'s `(int)n==n` at `:834`, and 2^31 is where it stops meaning what it says.

    `3e9` is an integer by any reading of the word and is not one to this table, so it
    prints at `precision` — three decimals on a value with no fractional part. That is
    `float_processor.java_int`'s contract doing the work, and the reference's
    `int31max`/`int31over` pair is the smallest step across it."""
    answers = {(r["name"], r["arg"]): r["value"] for r in _group("auto")}
    assert answers[("int31max", "3")] == "2147483647"
    assert answers[("int31over", "3")] == "2147483648.000"
    table = ResultsTable()
    table.increment_counter()
    table.add_value("v", 3e9)
    assert table.get_string_value("v", 0) == "3000000000.000"


def test_a_negative_precision_sends_the_whole_table_exponential():
    """`n()`'s second conjunct, `precision>=0` (`:834`), which is not decoration.

    `setPrecision` clamps above at 9 and not below at 0, so -1 is a reachable state and
    it changes how *integral* values print, not only fractional ones."""
    answers = {(r["name"], r["arg"]): r["value"] for r in _group("auto")}
    assert answers[("x35", "-1")] == "3.5E1"
    assert answers[("x35", "0")] == "35"
    table = ResultsTable()
    table.set_precision(-1)
    assert table.precision == -1, "clamped above at 9 only"
    table.set_precision(50)
    assert table.precision == 9


@pytest.mark.parametrize("case", ["add.early", "add.late", "add.never", "set.late"])
def test_the_column_pin_has_ij1s_lifetime_through_both_doors(case):
    """The `counter<25` guard on `addValue` (`:232`) and its absence on `setValue`
    (`:587`).

    Thirty rows, integral except one, and the row that one lands on decides how the other
    twenty-nine print. This is the tier that separates the two doors; `d2s` alone cannot
    see the difference and neither can a single-row table."""
    door = "set" if case.startswith("set") else "add"
    fractional_row = {"add.early": 5, "add.late": 26, "add.never": -1, "set.late": 26}[case]
    table = ResultsTable()
    table.set_precision(3)
    for i in range(30):
        value = 1.5 if i == fractional_row else (i + 1) * 1.0
        if door == "add":
            table.increment_counter()
            table.add_value("v", value)
        else:
            table.set_value("v", i, value)
    expected = {int(r["arg"]): r["value"] for r in _group("pin") if r["name"] == case}
    assert len(expected) == 30
    for row in range(30):
        assert table.get_string_value(0, row) == expected[row], f"{case} row {row}"


def test_the_three_pin_cases_actually_disagree_with_each_other():
    """Otherwise the test above passes on a module that ignores the guard entirely.

    `add.early` pins and `add.late` does not, on the same thirty values — so row 0 reads
    `1.000` in one and `1` in the other, and `set.late` is `add.late`'s door with the
    guard removed."""
    pin = {(r["name"], r["arg"]): r["value"] for r in _group("pin")}
    assert pin[("add.early", "0")] == "1.000"
    assert pin[("add.late", "0")] == "1"
    assert pin[("add.never", "0")] == "1"
    assert pin[("set.late", "0")] == "1.000"
    # And the fractional cell itself prints the same in all three, which is why the
    # *other* twenty-nine rows are the discriminator.
    assert pin[("add.late", "26")] == pin[("set.late", "26")] == "1.500"


# ---------------------------------------------------------------------------
# Tier 3 — the file
# ---------------------------------------------------------------------------

def _build(name: str, table: ResultsTable) -> None:
    """`tools/results_table_reference.js`'s eight `saveCase` bodies, in Python.

    Written twice rather than driven from a shared file, for #87's reason: the *input* is
    part of what is under test here, so a specimen file would launder the thing being
    measured. What joins the two statements is the byte comparison itself."""
    if name == "plain":
        rows = [(35, 236, 21.325, 2.387), (138, 137, 21.037, 4.412),
                (122, 67, 19.359, 2.887)]
        for x, y, snr, prominence in rows:
            table.increment_counter()
            table.add_value("x", x)
            table.add_value("y", y)
            table.add_value("snr", snr)
            table.add_value("prominence", prominence)
    elif name in ("rownumbers", "tabs"):
        for i in range(3):
            table.increment_counter()
            table.add_value("a", i + 1)
            table.add_value("b", (i + 1) / 4.0)
        if name == "rownumbers":
            table.show_row_numbers(True)
    elif name == "rowindexes":
        for i in range(3):
            table.increment_counter()
            table.add_value("a", i + 1)
        table.show_row_indexes(True)
    elif name == "labels":
        for i, label in enumerate(["first", "sec,ond", "third"]):
            table.increment_counter()
            table.add_label(label)
            table.add_value("a", i + 1)
    elif name == "strings":
        for i, text in enumerate(["plain", "with,comma", ""]):
            table.increment_counter()
            table.add_value("a", i + 1)
            table.add_value("s", text)
    elif name == "titledResults":
        for i in range(3):
            table.increment_counter()
            table.add_value("a", i + 1)
    elif name == "gaps":
        table.increment_counter()
        table.add_value("a", 1)
        table.increment_counter()
        table.add_value("a", 2)
        table.add_value("late", 7.25)
    else:
        raise AssertionError(f"no builder for {name}")


#: The file names are part of the measurement: `save_as` picks its delimiter from the
#: suffix and `open` turns row numbers on for a path *containing* `Results`.
CASE_FILES = {
    "plain": "pyfiji_rt_plain.csv",
    "rownumbers": "pyfiji_rt_rownumbers.csv",
    "rowindexes": "pyfiji_rt_rowindexes.csv",
    "labels": "pyfiji_rt_labels.csv",
    "strings": "pyfiji_rt_strings.csv",
    "tabs": "pyfiji_rt_tabs.xls",
    "titledResults": "pyfiji_rt_Results.csv",
    "gaps": "pyfiji_rt_gaps.csv",
}


@pytest.mark.parametrize("case", sorted(CASE_FILES))
def test_save_as_writes_ij1s_bytes_and_open_reads_them_back_as_ij1_does(case, tmp_path):
    expected = {r["arg"]: r["value"] for r in _group("csv") if r["name"] == case}
    assert expected, f"{case} is not in the reference"

    table = ResultsTable()
    table.set_precision(3)
    _build(case, table)
    path = tmp_path / CASE_FILES[case]
    table.save_as(path, line_separator=CRLF)

    written = path.read_bytes()
    assert written == _unescape(expected["bytes"])
    assert len(written) == int(expected["len"])
    assert _tabs(table.get_column_headings()) == expected["headings"], \
        "the delimiter is restored to a tab on the way out of save_as"

    back = ResultsTable.open(path)
    assert back.get_counter() == int(expected["reopen.counter"])
    assert _tabs(back.get_column_headings()) == expected["reopen.headings"]
    assert str(back.show_row_numbers()).lower() == expected["reopen.showRowNumbers"]
    for key, want in expected.items():
        if key.startswith("reopen.row"):
            row = int(key[len("reopen.row"):])
            assert _tabs(back.get_row_as_string(row)) == want, f"{case} {key}"


def test_the_eight_cases_cover_the_four_things_that_decide_a_csvs_bytes():
    """Named so that a case deleted from `CASE_FILES` fails here rather than silently
    narrowing the tier above."""
    csv_rows = {(r["name"], r["arg"]): r["value"] for r in _group("csv")}
    assert set(CASE_FILES) == {r["name"] for r in _group("csv")}
    # CRLF and a header row, on every case.
    assert csv_rows[("plain", "bytes")].startswith("x,y,snr,prominence\\r\\n")
    # The row-number column, and that `showRowIndexes` is the same flag from 0.
    assert csv_rows[("rownumbers", "bytes")].startswith(" ,a,b\\r\\n1,1,")
    assert csv_rows[("rowindexes", "bytes")].startswith(" ,a\\r\\n0,1\\r\\n")
    # Two repairs for one character, one column apart: a label's commas become
    # semicolons, a cell's get the whole cell quoted -- and so does an empty cell.
    assert "sec;ond,2" in csv_rows[("labels", "bytes")]
    assert '2,"with,comma"' in csv_rows[("strings", "bytes")]
    assert '3,""' in csv_rows[("strings", "bytes")]
    # The delimiter comes from the suffix, not from a setting.
    assert csv_rows[("tabs", "bytes")].startswith("a\\tb\\r\\n")
    # `open` decides row numbers from the path, and this file has none of its own.
    assert csv_rows[("titledResults", "bytes")] == "a\\r\\n1\\r\\n2\\r\\n3\\r\\n"
    assert csv_rows[("titledResults", "reopen.showRowNumbers")] == "true"


def test_the_default_separator_is_the_platforms_and_not_a_constant(tmp_path):
    """`line_separator` is a keyword for the tier above's benefit, so the default has to
    be asserted separately or CRLF could be hard-coded and every byte test still pass.

    ij1's is `PrintWriter.println`, which is `System.lineSeparator()` — LF on a Linux
    ij1, and there is no way to ask ij1 for the other one."""
    table = ResultsTable()
    table.increment_counter()
    table.add_value("a", 1)
    path = tmp_path / "default.csv"
    table.save_as(path)
    assert path.read_bytes() == f"a{os.linesep}1{os.linesep}".encode()


def test_an_empty_table_writes_an_empty_file_and_a_column_only_table_does_not(tmp_path):
    """`emptyTable` at `:1361` is `size()==0 && lastColumn<0`, and it needs both halves.

    So a table that was given a column and then no rows still writes its header, which is
    the arm a `size()==0` test on its own would get wrong."""
    empty = tmp_path / "empty.csv"
    ResultsTable().save_as(empty, line_separator=CRLF)
    assert empty.read_bytes() == b""

    headed = ResultsTable()
    headed.get_free_column("a")
    assert headed.size() == 0 and headed.get_last_column() == 0
    path = tmp_path / "headed.csv"
    headed.save_as(path, line_separator=CRLF)
    assert path.read_bytes() == b"a\r\n"


def test_save_as_leaves_the_table_exactly_as_it_found_it(tmp_path):
    """Three fields are set for the duration of the write and restored: the delimiter
    (`:1370`, `:1388`), `quoteCommas` (`:1382`, `:1385`) and `showRowNumbers` (`:1375`,
    `:1387`). A transcription that forgot the restores would pass every byte assertion
    above and change what the *next* call renders."""
    table = ResultsTable()
    table.increment_counter()
    table.add_value("a", 1)
    table.show_row_numbers(True)
    before = (table.delimiter, table._quote_commas, table.show_row_numbers())
    table.save_as(tmp_path / "x.csv", line_separator=CRLF)
    assert (table.delimiter, table._quote_commas, table.show_row_numbers()) == before
    assert table.delimiter == "\t", "restored to a tab and not to whatever it was"


# ---------------------------------------------------------------------------
# Tier 4 — the committed file, which is the port's own contract
# ---------------------------------------------------------------------------

def test_the_committed_spots_file_is_still_the_one_the_reference_measured():
    """The join between this file and the reference. Without it, `resave` below would be
    comparing PyFiji's output against a file ij1 never saw."""
    spots = _group("spots")
    source = {r["arg"]: r["value"] for r in spots if r["name"] == "source"}
    written = SPOTS.read_bytes()
    assert len(written) == int(source["len"]) == 4144
    import hashlib
    assert hashlib.md5(written).hexdigest() == source["md5"]


def test_opening_the_spots_file_gives_ij1s_own_table():
    """199 rows, four columns, no row-number column — and `x` bare beside `snr` at three
    places, which is the whole of §4's finding in two cells."""
    spots = {(r["name"], r["arg"]): r for r in _group("spots")}
    table = ResultsTable.open2(SPOTS)
    assert table is not None
    assert table.get_counter() == int(spots[("open", "counter")]["value"]) == 199
    assert table.get_last_column() == int(spots[("open", "lastColumn")]["value"]) == 3
    assert str(table.show_row_numbers()).lower() == spots[("open", "showRowNumbers")]["value"]
    assert _tabs(table.get_column_headings()) == spots[("open", "headings")]["value"]
    for (name, arg), row in spots.items():
        if name.startswith("value."):
            column = name[len("value."):]
            assert table.get_value(column, int(arg)) == _double(row["bits"]), (name, arg)
            assert table.get_string_value(column, int(arg)) == row["value"], (name, arg)


def test_the_column_flag_is_visible_in_the_committed_file_itself():
    """Not a synthetic case: row 24 of `prominence` holds exactly 2.0 and is written
    `2.000`, while row 0 of `x` holds 35.0 and is written `35`.

    Same file, same table, two integral values, two different renderings — because
    `prominence` was pinned by a fraction in its first 24 rows and `x` never was."""
    table = ResultsTable.open2(SPOTS)
    assert table.get_value("prominence", 24) == 2.0
    assert table.get_string_value("prominence", 24) == "2.000"
    assert table.get_value("x", 0) == 35.0
    assert table.get_string_value("x", 0) == "35"


def test_the_spots_file_round_trips_byte_for_byte_through_open_and_save_as(tmp_path):
    """The acceptance criterion, and it is asserted against the **committed file** rather
    than against this module's own output.

    ij1 is a fixed point of this round trip — measured, not assumed: `spots/resave/md5`
    in the reference equals `spots/source/md5`. So a disagreement here is PyFiji's, and
    it is the failure that would break the port's stage-2-to-stage-3 contract."""
    spots = {(r["name"], r["arg"]): r["value"] for r in _group("spots")}
    assert spots[("resave", "fixedPoint")] == "true", "ij1's own round trip, measured"
    assert spots[("resave", "md5")] == spots[("source", "md5")]

    table = ResultsTable.open2(SPOTS)
    out = tmp_path / "hel1_spotf_spots.csv"
    table.save_as(out, line_separator=CRLF)
    assert out.read_bytes() == SPOTS.read_bytes()
    assert len(out.read_bytes()) == int(spots[("resave", "len")])

    # And the other leg, write-then-read: the file this module wrote reads back into a
    # table that renders identically, cell for cell. The byte comparison above cannot see
    # a column whose *flag* came back different, because two tables can agree on all 199
    # rendered rows and disagree on what a 200th would render as.
    back = ResultsTable.open2(out)
    assert back.get_counter() == table.get_counter()
    assert back.get_headings() == table.get_headings()
    for column in ["x", "y", "snr", "prominence"]:
        for row in range(back.get_counter()):
            assert back.get_value(column, row) == table.get_value(column, row)
            assert back.get_string_value(column, row) == table.get_string_value(column, row)


# ---------------------------------------------------------------------------
# The three Java library calls the transcription could not borrow
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "row", [r for r in _group("edge") if r["name"] == "d2s1_25"],
    ids=lambda r: f"places{r['arg']}")
def test_d2s_answers_rather_than_raising_at_absurd_precisions(row):
    """`1.0/Math.pow(10, decimalPlaces)` at `:924` overflows and underflows in IEEE
    arithmetic where Python raises `OverflowError` and `ZeroDivisionError`.

    Reachable from a public promised name, so ij1's answer is measured rather than
    reasoned about — the `edge` group of the reference exists for this and the two below."""
    assert d2s(_double(row["bits"]), int(row["arg"])) == row["value"]


@pytest.mark.parametrize(
    "row", [r for r in _group("edge") if r["name"] == "setDecimalPlaces"],
    ids=lambda r: f"digits{r['arg']}")
def test_set_decimal_places_narrows_to_a_short_and_therefore_wraps(row):
    """`(short)digits` at `:879`, and `AUTO_FORMAT` **is** `Short.MIN_VALUE`.

    So `32768` and `-32768` both land on the sentinel and turn the column *automatic* —
    the one input where the wrap is not a curiosity. Compare the `d2s1_25` rows at the
    same argument, which take no such cast and clamp to 9 instead."""
    table = ResultsTable()
    table.set_precision(3)
    table.increment_counter()
    table.add_value("v", _double(row["bits"]))
    table.set_decimal_places(0, int(row["arg"]))
    assert table.get_string_value(0, 0) == row["value"]


def test_the_two_edge_arms_disagree_where_the_short_cast_is_the_only_difference():
    """Otherwise the two tests above pass on a module that ignores the cast."""
    edge = {(r["name"], r["arg"]): r["value"] for r in _group("edge")}
    assert edge[("d2s1_25", "32768")] == "1.250000000", "clamped to 9 places"
    assert edge[("setDecimalPlaces", "32768")] == "1.250", "AUTO_FORMAT, so precision 3"
    assert results_table._java_short(32768) == results_table.AUTO_FORMAT


@pytest.mark.parametrize(
    "row", [r for r in _group("edge") if r["name"] == "parseDouble"],
    ids=lambda r: repr(r["arg"]))
def test_parse_double_is_javas_grammar_measured_through_javas_own_method(row):
    """`Tools.parseDouble(s, -1.0)`, run under `jjs` on 23 spellings.

    `-1.0` is the reference's "refused" sentinel and no spelling in the list parses to it,
    so a row reading `-1` is Java declining and any other row is Java accepting."""
    got = results_table.parse_double(_unescape(row["arg"]).decode("cp1252"), -1.0)
    want = _double(row["bits"])
    assert (math.isnan(got) and math.isnan(want)) or got == want, row["value"]


def test_java_split_discards_trailing_empties_and_str_split_does_not():
    """`String.split` decides whether a short CSV row's missing cells are empty strings
    or absent — and absent is NaN, which prints differently."""
    assert results_table._java_split("1,", ",") == ["1"]
    assert "1,".split(",") == ["1", ""]
    assert results_table._java_split("", ",") == [""], "no match returns the whole subject"
    assert results_table._java_split(",", ",") == []
    assert results_table._java_split("a,,b", ",") == ["a", "", "b"]


def test_parse_double_is_javas_grammar_and_not_pythons(tmp_path):
    """Four spellings Python's `float()` and Java's `Double.parseDouble` disagree about,
    and each one changes a cell from a number into a string or back."""
    # Refused by Java, accepted by `float()` -- so the default comes back, and the cell
    # `open` is reading becomes a *string*.
    assert results_table.parse_double("nan", -1.0) == -1.0
    assert results_table.parse_double("infinity", -1.0) == -1.0
    assert results_table.parse_double("inf", -1.0) == -1.0
    assert results_table.parse_double("1_000", -1.0) == -1.0
    # Accepted by Java, refused by `float()` -- so the cell stays a number.
    assert results_table.parse_double("1.5f") == 1.5, "a type suffix"
    assert results_table.parse_double("0x1.8p1") == 3.0, "and a hex literal"
    # Agreed on, and load-bearing: `getTableType` compares the cell to `"NaN"` by hand
    # precisely because this spelling parses.
    assert math.isnan(results_table.parse_double("NaN"))
    assert results_table.parse_double("Infinity") == math.inf
    assert results_table.parse_double(" 2.5 ") == 2.5, "trimmed at <= U+0020"
    assert results_table.parse_double("2.5\xa0", -1.0) == -1.0, "and no further"
    assert math.isnan(results_table.parse_double(""))
    assert results_table.parse_double(None, -1.0) == -1.0


def test_open_as_string_normalises_the_line_endings_before_open_sees_them(tmp_path):
    """`IJ.openAsString` is `readLine()` in a loop appending `"\\n"`, so `open` splits on
    a separator the file never had. A CR reaching `Tools.parseDouble` would be a bug this
    method makes impossible."""
    path = tmp_path / "mixed.csv"
    path.write_bytes(b"a,b\r\n1,2\r3,4\n5,6\r\n")
    assert results_table.open_as_string(path) == "a,b\n1,2\n3,4\n5,6\n"
    table = ResultsTable.open(path)
    assert table.get_counter() == 3
    assert table.get_value("b", 0) == 2.0

    missing = tmp_path / "nope.csv"
    assert results_table.open_as_string(missing) == "Error: file not found"
    with pytest.raises(OSError):
        ResultsTable.open(missing)
    assert ResultsTable.open2(missing) is None, "open2 catches it and answers None"


# ===========================================================================
# The fixed slots, #508 — the sparse model, against ij1's own constants
# ===========================================================================

JAVA = (REPO / "build" / "ij1src" / "ImageJ-1.54p" / "ij" / "measure"
        / "ResultsTable.java").read_text(encoding="utf-8")

#: `:33-40`, written out here so the pairing below is a comparison and not a restatement of
#: the module it is checking. Slot, constant name, heading — the three things ij1 declares
#: in two places with nothing tying them together.
SLOTS = [
    (0, "AREA", "Area"), (1, "MEAN", "Mean"), (2, "STD_DEV", "StdDev"),
    (3, "MODE", "Mode"), (4, "MIN", "Min"), (5, "MAX", "Max"),
    (6, "X_CENTROID", "X"), (7, "Y_CENTROID", "Y"),
    (8, "X_CENTER_OF_MASS", "XM"), (9, "Y_CENTER_OF_MASS", "YM"),
    (10, "PERIMETER", "Perim."), (11, "ROI_X", "BX"), (12, "ROI_Y", "BY"),
    (13, "ROI_WIDTH", "Width"), (14, "ROI_HEIGHT", "Height"),
    (15, "MAJOR", "Major"), (16, "MINOR", "Minor"), (17, "ANGLE", "Angle"),
    (18, "CIRCULARITY", "Circ."), (19, "FERET", "Feret"),
    (20, "INTEGRATED_DENSITY", "IntDen"), (21, "MEDIAN", "Median"),
    (22, "SKEWNESS", "Skew"), (23, "KURTOSIS", "Kurt"),
    (24, "AREA_FRACTION", "%Area"), (25, "RAW_INTEGRATED_DENSITY", "RawIntDen"),
    (26, "CHANNEL", "Ch"), (27, "SLICE", "Slice"), (28, "FRAME", "Frame"),
    (29, "FERET_X", "FeretX"), (30, "FERET_Y", "FeretY"),
    (31, "FERET_ANGLE", "FeretAngle"), (32, "MIN_FERET", "MinFeret"),
    (33, "ASPECT_RATIO", "AR"), (34, "ROUNDNESS", "Round"),
    (35, "SOLIDITY", "Solidity"), (36, "MIN_THRESHOLD", "MinThr"),
    (37, "MAX_THRESHOLD", "MaxThr"),
]


def test_the_thirty_eight_slots_are_ij1s_own_numbers_and_ij1s_own_spellings():
    """`:33-40`, checked against the Java text and not only against a reading of it.

    **The constants are addresses and the array is the names**, and they are two
    declarations in ij1 that have to agree slot for slot: `ResultsTable.AREA` is 0 *and*
    `defaultHeadings[0]` is `"Area"`, with nothing in the language tying them together.
    A transcription that got one of the thirty-eight pairs out of step would put the right
    number under the wrong heading in every measured row — a defect no digest of a single
    row could localise, because the row would still be the right length.

    `LAST_HEADING` is 37 and is the **same** number as `MAX_THRESHOLD`, not one past it;
    that is what makes `getColumnHeading(LAST_HEADING)` a test for *"has this table been
    given the default headings"* in `Analyzer.measure` (`Analyzer.java:259`).

    Both spellings are asserted — the module constant and the class attribute — because
    `ResultsTable.AREA` is 0 while `Measurements.AREA` is 1 and `Analyzer.saveResults`
    reads one of each in a single statement.
    """
    declared = JAVA.replace(" ", "").replace("\n", "").replace("\t", "")
    headings = JAVA.split("defaultHeadings = {")[1].split("};")[0]
    for slot, name, heading in SLOTS:
        assert f"{name}={slot}" in declared, name
        assert getattr(results_table, name) == slot, name
        assert getattr(ResultsTable, name) == slot, name
        assert f'"{heading}"' in headings, heading
        assert results_table.DEFAULT_HEADINGS[slot] == heading, name
    assert "LAST_HEADING=37" in declared
    assert results_table.LAST_HEADING == results_table.MAX_THRESHOLD == 37
    assert len(results_table.DEFAULT_HEADINGS) == 38
    assert len(SLOTS) == 38


def test_set_default_headings_names_thirty_eight_slots_and_creates_no_column():
    """`:858-863` — four lines, and the second of the two things they do is the surprise.

    The headings go in by direct array write, so **no column is made**: `getLastColumn()`
    is still -1, `getHeadings()` is still empty, `getColumnHeadings()` is still just the
    row-number field, and `columnExists(AREA)` is false while `getColumnHeading(AREA)`
    answers `"Area"`. That pair is the whole of what the sparse model buys and it is
    unreachable through any other door in this class.

    `showRowNumbers(true)` is the second line and is why every measured row in
    `command-effects.tsv` has a leading `" ,"`.
    """
    rt = ResultsTable()
    assert rt.get_last_column() == -1
    assert rt.show_row_numbers() is False
    rt.set_default_headings()
    assert rt.show_row_numbers() is True
    assert rt.get_last_column() == -1
    assert rt.get_headings() == []
    assert rt.get_column_headings() == " \t"
    for slot, _name, heading in SLOTS:
        assert rt.get_column_heading(slot) == heading
        assert rt.column_exists(slot) is False
    assert rt.get_column_heading(38) is None


def test_the_indexed_write_leaves_the_hole_the_measure_cell_shows():
    """`addValue(int,double)` at `:198-218`, driven with ij1's default measurement word.

    `AREA+MEAN+MIN_MAX` fills slots 0, 1, 4 and 5. `lastColumn` is 5, four columns exist,
    and `getColumnHeadings`/`getRowAsString` render four fields each because both loops
    are `i<=lastColumn` **with a `columns[i]!=null` gate** (`:659`, `:720`). Those two
    gates are the difference between the reference's `rthead= ,Area,Mean,Min,Max` and a
    six-field line with two empties in it.

    The row's own formatting is the `pin` group's rule at a menu row: `256` prints bare and
    `180.500` prints at three places, in one row, because only the second arrived
    non-integral in the column's first 24 values.
    """
    rt = ResultsTable()
    rt.set_default_headings()
    rt.increment_counter()
    rt.add_value(ResultsTable.AREA, 256.0)
    rt.add_value(ResultsTable.MEAN, 180.5)
    rt.add_value(ResultsTable.MIN, 0.0)
    rt.add_value(ResultsTable.MAX, 254.0)
    assert rt.get_last_column() == 5
    assert rt.get_headings() == ["Area", "Mean", "Min", "Max"]
    assert rt.get_column_headings() == " \tArea\tMean\tMin\tMax"
    assert rt.get_row_as_string(0) == "1\t256\t180.500\t0\t254"
    assert rt.column_exists(ResultsTable.STD_DEV) is False
    assert rt.get_column_heading(ResultsTable.STD_DEV) == "StdDev"
    with pytest.raises(ValueError, match="Column not defined: 2"):
        rt.get_value_as_double(ResultsTable.STD_DEV, 0)
    with pytest.raises(ValueError, match="column not found"):
        rt.get_column("StdDev")


def test_get_column_index_stops_at_the_first_null_heading_and_that_is_ij1s():
    """`:431-439` — the search ij1's array shape makes, and the one behaviour of this class
    a reader would call a bug.

    After `setDefaultHeadings` the first null heading is slot **38**, so a lookup for a name
    that is not among the default thirty-eight scans all of them and then stops. Put a
    column at slot 40 by hand and its heading becomes unfindable, because slot 38 is still
    null and the loop returns there — which is why `setHeading` is deprecated in ij1 and why
    `getFreeColumn` takes the first *unnamed* slot rather than the first unused one.
    """
    rt = ResultsTable()
    rt.set_default_headings()
    assert rt.get_column_index("Area") == results_table.AREA
    assert rt.get_column_index("MaxThr") == results_table.LAST_HEADING
    assert rt.get_column_index("X") == results_table.X_CENTROID, "a default heading"
    assert rt.get_column_index("Nope") == results_table.COLUMN_NOT_FOUND

    rt.set_value(40, 0, 1.5)
    assert rt.get_column_heading(40) == "C41"
    assert rt.get_last_column() == 40
    assert rt.get_column_index("C41") == results_table.COLUMN_NOT_FOUND, "slot 38 is null"
    assert rt.get_free_column("Later") == 38, "and the free one is 38, not 41"
    assert rt.get_free_column("Later") == results_table.COLUMN_IN_USE
    assert rt.get_last_column() == 40, "a lower free slot does not move lastColumn"


def test_set_heading_creates_the_column_and_arms_ij1s_duplicate_repair():
    """`:844-855` and the `headingSet` block at `:645-651`.

    `setHeading` is the one door that names a slot **and** makes a column, which is what
    separates it from `setDefaultHeadings`. The flag it sets is spent by the next
    `getColumnHeadings`, and what that block does is **delete** every column whose heading
    equals the row-label heading — ij1 repairing a duplicated header by discarding data,
    once, and then clearing the flag so a second call leaves the table alone.

    **The repair leaves a trailing delimiter and that is ij1's, not a transcription slip.**
    The block nulls `columns[1]` and does **not** move `lastColumn`, so both rendering
    loops still run to 1: slot 0 emits its field and its delimiter because `i!=lastColumn`,
    slot 1 is skipped by the null gate, and the line ends in a tab with nothing after it.
    The heading line and the rows trail it alike — the two loops have the same shape
    (`:658-666`, `:719-732`) — so the table stays self-consistent and what it has is one
    empty column at the end that any reader splitting on the delimiter will see. Asserted
    on both lines, because *"the repair is harmless"* and *"the repair is harmless because
    it is symmetric"* are different claims and only the second is true.
    """
    rt = ResultsTable()
    rt.increment_counter()
    rt.add_value("X", 1.0)
    rt.add_label("Label", "first")
    assert rt.row_label_heading == "Label"
    rt.set_heading(1, "Label")
    assert rt.column_exists(1) is True
    assert rt.get_last_column() == 1
    assert rt.get_column_headings() == "Label\tX\t", "the duplicate column is gone"
    assert rt.column_exists(1) is False
    assert rt.get_column_heading(1) is None
    assert rt.get_last_column() == 1, "and lastColumn still points at the hole"
    assert rt.get_row_as_string(0) == "first\t1\t", "and the row trails one too"
    assert rt.get_column_headings() == "Label\tX\t", "and the flag is spent"


def test_reset_nulls_every_slot_and_keeps_the_width_it_grew_to():
    """`:1017-1032`. `maxColumns` is **not** reset — ij1's loop is `i<maxColumns` — so a
    table that had grown past 150 keeps the wider arrays and nulls them, and `lastColumn`
    goes back to -1.
    """
    rt = ResultsTable()
    rt.set_value(200, 0, 1.0)
    assert rt._max_columns == 300, "doubled once by addColumns"
    assert rt.get_last_column() == 200
    rt.reset()
    assert rt._max_columns == 300
    assert rt.get_last_column() == -1
    assert rt.get_column_heading(299) is None
    assert rt.size() == 0


# ---------------------------------------------------------------------------
# The `sort` group — `ResultsTable.sort(String)` and `ComparableEntry`
# ---------------------------------------------------------------------------
#
# Sixteen tables driven through ij1's own `sort` under `jjs` and recorded whole, before
# and after, as `getRowAsString` renderings
# ([#647](https://github.com/aseeber/PyFiji/issues/647)). The builders below are the
# script's, statement for statement, so that the only thing the comparison can be about is
# the method.
#
# **THIS TIER FAILS DIFFERENTLY FROM THE FIVE ABOVE IT**, which is why it is a tier and not
# a handful of cases bolted onto `auto`. The others grade a *rendering* — one value in, one
# string out. This one grades a *permutation*, and the four cases that earn it are the ones
# where the permutation is not what the source reads like: `nanmix` and `nanbig` come back
# untouched because the comparator answers 0 for every pair involving a NaN, `emptycol`
# throws from a dereference rather than from ij1's own `throw`, `renamed` is a different
# table from `emptycol` written in the other order, and `unicode` orders a supplementary
# character below U+E000 where Python's `<` would not.

#: `Benchmark.java:15-28`, verbatim and in ij1's order — the script's `BENCH`.
SORT_BENCH = [
    (" 6.3", "Custom PC (AMD 9700X, Zen 5, 2024)"),
    (" 6.8", "MacBook Pro (M3 Pro, 2023)"),
    (" 9.5", "MacBook Pro (M1 Max, 2021)"),
    ("10.5", "Custom PC (12th Gen Core i9, 2022)"),
    ("10.9", "MacBook Air (M1, 2020, Native)"),
    ("17.2", "iMac Pro (2017)"),
    ("18.1", "MacBook Air (M1, 2020, Rosetta)"),
    ("22.8", "Dell T7920 (Dual Xeon, 282GB RAM, 2018)"),
    ("24.7", '27" iMac (Early 2015)'),
    ("29.7", '13" MacBook Pro (Late 2015)'),
    ("29.7", '15" MacBook Pro (Early 2013)'),
    ("62.3", "Acer Aspire laptop (Core i5, 2014)"),
]

#: Which Python exception this port raises for each Java throwable the reference recorded,
#: and nothing else.
#:
#: `IllegalArgumentException -> ValueError` is already this class's mapping —
#: `_add_value` raises `ValueError("Column out of range")` where `:201-202` throws one.
#: `NullPointerException -> TypeError` is a *dereference* rather than a mapping:
#: `sort:1636` indexes a null column and the Python statement indexes a `None`, which is
#: `benchmark.analyze_particles`' reading of the same hazard at `:103`. The message is
#: compared for the first and not for the second, because Java's is the bare word `null`
#: and Python's names the subscript.
SORT_THROWS = {
    "java.lang.IllegalArgumentException": ValueError,
    "java.lang.NullPointerException": TypeError,
}


def _sort_bench(this_time):
    """`Benchmark.run:75-89`, which is what `:90`'s `sort("Time")` is handed."""
    rt = ResultsTable()
    rt.show_row_numbers(True)
    for time_, computer in SORT_BENCH:
        rt.add_row()
        rt.add_value("Time", time_)
        rt.add_value("Computer", computer)
    rt.add_row()
    rt.add_value("Time", this_time)
    rt.add_value("Computer", "<<THIS MACHINE (8 THREADS)>>")
    return rt


def _sort_id_table(n):
    """An `Id` column holding each row's pre-sort index, so the permutation is data."""
    rt = ResultsTable()
    for i in range(n):
        rt.add_row()
        rt.add_value("Id", float(i))
    return rt


def _sort_numeric():
    values = [3.0, -1.0, 0.0, -0.0, 2.5, 1e300,
              math.nan, math.inf, -math.inf, 1.0]
    rt = _sort_id_table(len(values))
    for i, value in enumerate(values):
        rt.set_value("V", i, value)
    return rt


def _sort_nan_run(n):
    rt = _sort_id_table(n)
    for i in range(n):
        rt.set_value("V", i, math.nan if i % 2 == 0 else float(n - i))
    return rt


def _sort_mixed():
    values = ["pear", 3.0, "apple", 1.0, "Zebra", 2.0, "banana", 10.0]
    rt = _sort_id_table(len(values))
    for i, value in enumerate(values):
        rt.set_value("V", i, value)
    return rt


def _sort_nanstring():
    rt = _sort_id_table(6)
    rt.set_value("V", 0, "NaN")
    rt.set_value("V", 1, "banana")
    rt.set_value("V", 2, 2.0)
    rt.set_value("V", 3, "NaN ")
    rt.set_value("V", 4, math.nan)
    rt.set_value("V", 5, "apple")
    return rt


def _sort_pad():
    names = ["delta", "alpha", "echo", "charlie", "bravo", "golf", "foxtrot", "hotel"]
    rt = _sort_id_table(8)
    for i in range(8):
        rt.set_value("A", i, names[i])
        if i < 3:
            rt.set_value("B", i, f"b{i}")
    return rt


def _sort_labels():
    rt = _sort_id_table(6)
    for i in range(6):
        rt.set_value("V", i, float(6 - i))
        rt.set_label(f"L{i}", i)
    return rt


def _sort_stable():
    keys = [2.0, 1.0, 2.0, 1.0, 2.0, 1.0]
    rt = _sort_id_table(6)
    for i in range(6):
        rt.set_value("V", i, keys[i])
        rt.set_value("Tag", i, f"t{i}")
    return rt


def _sort_unicode():
    values = ["a", "B", "A", "b", "\ue000", "\U0001f600"]
    rt = _sort_id_table(len(values))
    for i, value in enumerate(values):
        rt.set_value("V", i, value)
    return rt


def _sort_emptycol():
    """`setDefaultHeadings` **first**, so `Id` goes to slot 38 and slot 0 stays null."""
    rt = ResultsTable()
    rt.set_default_headings()
    for i in range(3):
        rt.add_row()
        rt.add_value("Id", float(i))
    return rt


def _sort_renamed():
    """The same two statements the other way round, which is not the same table."""
    rt = _sort_id_table(3)
    rt.set_default_headings()
    return rt


def _sort_emptytable():
    rt = ResultsTable()
    rt.set_default_headings()
    return rt


def _sort_hole():
    rt = ResultsTable()
    rt.set_default_headings()
    for i, area in enumerate([3.0, 1.0, 2.0]):
        if i > 0:
            rt.increment_counter()
        rt.add_value(ResultsTable.AREA, area)
        rt.add_value(ResultsTable.MEAN, area * 10)
        rt.add_value(ResultsTable.MIN, area * 100)
        rt.add_value(ResultsTable.MAX, area * 1000)
    return rt


#: name -> (sorted column, builder). The script's seventeen cases in the script's order.
SORT_CASES = {
    "bench9": ("Time", lambda: _sort_bench(" 9.9")),
    "bench12": ("Time", lambda: _sort_bench("12.3")),
    "bench123": ("Time", lambda: _sort_bench("123.4")),
    "numeric": ("V", _sort_numeric),
    "nanmix": ("V", lambda: _sort_nan_run(10)),
    "nanbig": ("V", lambda: _sort_nan_run(40)),
    "mixed": ("V", _sort_mixed),
    "nanstring": ("V", _sort_nanstring),
    "pad": ("A", _sort_pad),
    "labels": ("V", _sort_labels),
    "stable": ("V", _sort_stable),
    "unicode": ("V", _sort_unicode),
    "emptycol": ("Area", _sort_emptycol),
    "renamed": ("Area", _sort_renamed),
    "emptytable": ("Area", _sort_emptytable),
    "notfound": ("Nope", lambda: _sort_id_table(3)),
    "hole": ("Area", _sort_hole),
}


def _sort_case(name):
    return {r["arg"]: r for r in _group("sort") if r["name"] == name}


def _sort_text(cell: str) -> str:
    """The reference's escaped spelling, read back as the UTF-8 it was written as."""
    return _unescape(cell).decode("utf-8")


def _sort_bits(rt, col, index):
    """`bitsAt` from the script: the cell's double, or the throwable it answers with."""
    if col < 0:
        return ""
    try:
        return struct.pack(">d", rt.get_value_as_double(col, index)).hex()
    except ValueError as exc:
        return f"ValueError|{exc}"


def _sort_rendering(rt, col, prefix, recorded):
    """Every row of the table against the reference's `pre.` or `post.` rows."""
    assert len(recorded) == rt.size()
    for index in range(rt.size()):
        row = recorded[index]
        assert _sort_text(row["value"]) == rt.get_row_as_string(index), (
            f"{prefix}.{index}")
        expected = row["bits"]
        if "|" in expected:
            java_class, message = expected.split("|", 1)
            assert SORT_THROWS[java_class] is ValueError
            assert _sort_bits(rt, col, index) == f"ValueError|{message}"
        else:
            assert _sort_bits(rt, col, index) == expected, f"{prefix}.{index} bits"


@pytest.mark.parametrize("name", sorted(SORT_CASES))
def test_sort_reproduces_ij1s_permutation_on_every_measured_table(name):
    """`sort(String)` against ij1, row for row, before and after.

    The `pre.` rows are asserted as well as the `post.` ones, and that is not padding: a
    builder that produced a different table here would make the `post.` comparison a
    statement about two different inputs. The `pre.` half is what makes the `post.` half
    about `sort`.
    """
    column, build = SORT_CASES[name]
    recorded = _sort_case(name)
    assert recorded, f"the reference has no case {name!r}"
    rt = build()
    col = rt.get_column_index(column)
    assert col == int(recorded["col"]["value"])
    assert rt.get_column_headings() == _sort_text(recorded["headings"]["value"])
    assert rt.size() == int(recorded["size"]["value"])

    pre = [recorded[f"pre.{i}"] for i in range(rt.size())]
    _sort_rendering(rt, col, "pre", pre)

    thrown = recorded["throw"]["value"]
    if thrown:
        java_class, _message = thrown.split("|", 1)
        with pytest.raises(SORT_THROWS[java_class]):
            rt.sort(column)
    else:
        rt.sort(column)

    post = [recorded[f"post.{i}"] for i in range(rt.size())]
    _sort_rendering(rt, col, "post", post)


def test_the_sort_group_covers_the_four_things_the_source_cannot_settle():
    """A case list that quietly lost `nanbig` would still report seventeen green cases.

    Each clause below is the *finding* rather than the case name, so a case renamed into
    existence without its measurement cannot satisfy it."""
    case = _sort_case("nanbig")
    size = int(case["size"]["value"])
    assert size == 40, "past Arrays.sort's MIN_MERGE of 32, so past the merge path"
    assert not case["throw"]["value"], "TimSort did not detect this contract violation"
    assert all(case[f"pre.{i}"]["value"] == case[f"post.{i}"]["value"]
               for i in range(size)), "a NaN in every other row makes sort a no-op"

    assert _sort_case("emptycol")["throw"]["value"] == (
        "java.lang.NullPointerException|null"), "the dereference at :1636, not :1619's throw"
    assert _sort_case("notfound")["throw"]["value"] == (
        "java.lang.IllegalArgumentException|Column not found"), ":1618-1619"
    assert not _sort_case("renamed")["throw"]["value"], (
        "the same two statements in the other order find a live column")

    unicode_case = _sort_case("unicode")
    order = [_sort_text(unicode_case[f"post.{i}"]["value"]).split("\t")[0]
             for i in range(int(unicode_case["size"]["value"]))]
    assert order == ["2", "1", "0", "3", "5", "4"], (
        "A B a b U+1F600 U+E000 -- the supplementary character below the private-use one, "
        "which is String.compareTo's UTF-16 order and not Python's code-point order")

    stable = _sort_case("stable")
    tags = [_sort_text(stable[f"post.{i}"]["value"]).split("\t")[2] for i in range(6)]
    assert tags == ["t1", "t3", "t5", "t0", "t2", "t4"], "stable, and Benchmark needs it"


# ===========================================================================
# addResults and updateResults, `ResultsTable.java:1040-1058`
# ===========================================================================

def _two_row_table():
    rt = ResultsTable()
    rt.increment_counter()
    rt.add_value("Area", 9)
    return rt


def test_add_results_with_no_panel_prints_the_headings_on_row_one_and_only_the_row_after(
        capsys):
    """`:1041-1048`: `IJ.setColumnHeadings` when `counter==1` — which prints with no panel
    (`IJ.java:635`) — then `System.out.println(getRowAsString(counter-1))`."""
    from pyfiji.ij1.ij import IJ

    assert IJ.get_text_panel() is None
    rt = _two_row_table()
    rt.add_results()
    assert capsys.readouterr().out.splitlines() == [
        rt.get_column_headings(), rt.get_row_as_string(0)]
    rt.increment_counter()
    rt.add_value("Area", 5)
    rt.add_results()
    assert capsys.readouterr().out.splitlines() == [rt.get_row_as_string(1)]
    rt.update_results()                                      # :1054, no panel: nothing
    assert capsys.readouterr().out == ""


def test_add_results_appends_to_the_panel_without_touching_the_table_and_update_reheads():
    """With a panel: the heading line clears it on row one (`TextPanel.setColumnHeadings`),
    each row is `appendWithoutUpdate`, and `updateResults` re-reads the headings without
    the clear (`updateColumnHeadings`, `:1055`) so a column added after row one shows up
    over the rows already there."""
    from pyfiji.ij1.ij import IJ
    from pyfiji.ij1.text_panel import TextPanel

    panel = TextPanel("Results")
    panel.append_line("stale")
    IJ.set_text_panel(panel)
    try:
        rt = _two_row_table()
        rt.add_results()
        assert panel.get_line_count() == 1, "row one's heading line cleared the stale row"
        assert panel.get_line(0) == rt.get_row_as_string(0)
        assert panel.get_column_headings() == "Area"
        rt.increment_counter()
        rt.add_value("Area", 5)
        rt.add_value("Mean", 200)
        rt.add_results()
        assert panel.get_line_count() == 2
        assert panel.get_line(1) == rt.get_row_as_string(1)
        assert panel.get_column_headings() == "Area", "no re-head until updateResults"
        rt.update_results()
        assert panel.get_column_headings() == rt.get_column_headings() == "Area\tMean"
        assert panel.get_line_count() == 2, "updateColumnHeadings keeps the rows"
        assert rt.size() == 2
    finally:
        IJ.set_text_panel(None)
