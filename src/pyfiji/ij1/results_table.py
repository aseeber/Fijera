"""TRANSCRIPTION — ij/measure/ResultsTable.java, the **format** and not the window.

The growable table, `d2s`'s auto-format rule, and the CSV pair `saveAs`/`open` read and
write. Sixty-odd other methods and the whole `TextWindow` side are declined by name at the
bottom of this header, which is the shape [`overlay.py`](overlay.py) has: three methods
built because a caller reaches them, thirty named because none does.

WHY *THE FORMAT* IS THE SCOPE, AND WHAT DECIDED IT
==================================================

[#96](https://github.com/aseeber/PyFiji/issues/96) put a test under
[ADR 0020](../../../docs/adr/0020-python-plugin-contract.md)'s addendum — *does the
mechanism decide a byte in an output the reference can check?* — and this class answers it
in two halves. The **formatting, the line endings and the row-number column** decide every
byte of `docs/wayfinder/smfret-reference/hel1_spotf_spots.csv`. The **window** decides
none. So the window is not here, and neither is `Analyzer`'s process-wide accumulator that
`show("Results")` would need.

Two consumers, and the first one is PyFiji's own. `maximum_finder`'s `LIST` and `COUNT`
output types build a table (`MaximumFinder.java:787-821`); what still stops them is
`Analyzer.getResultsTable()` and `rt.show`, named there. The second is map
[#77](https://github.com/aseeber/PyFiji/issues/77)'s port, where the CSV is a contract
between two of smFRETanalyzer's three commands: stage 2 writes it with `saveAs`, stage 3
reads it back with `open2`, and the seven call sites between them are `open2`,
`getCounter`, `getValue`, `incrementCounter`, `addValue` and `saveAs`.

`d2s` IS FOUR BOUNDARIES AND A ROUNDING MODE, AND NONE OF THEM IS GUESSABLE
==========================================================================

`ResultsTable.d2s(double,int)` (`:917-964`) is **not** `IJ.d2s` — ij1's own comment calls
it *"a version of IJ.d2s() that uses scientific notation for small numbes that would
otherwise display as zero"*, and the two differ in more than that: `IJ.java:1000-1029` has
neither the small-value arm nor the `>999999999999` one. Both are public and they disagree
on ordinary numbers, so a citation that says only *"d2s"* names neither.

Measured across all 40 values and 10 precisions of `docs/wayfinder/results-table.tsv`'s
`d2s` group:

  * **`df[0]` alone is `HALF_UP`** (`:961`) and the other nine `DecimalFormat`s keep Java's
    default `HALF_EVEN`. `d2s(2.5, 0)` is `3` where `f"{2.5:.0f}"` is `2` — one array index
    apart, and 0 places is exactly the arm every integral value in the spots file takes.
  * **`HALF_EVEN` rounds the *exact binary value*, which is what makes the other nine arms
    plain Python.** `d2s(2.675, 2)` is `2.67`, because Java 8's `DigitList` carries whether
    the shortest decimal representation was already rounded (JDK-7131459) and declines the
    tie when it was. That agrees with `f"{2.675:.2f}"` on every row of the reference, which
    is why the fractional arm below is an f-string and not a `Decimal`.
  * **The scientific arm fires below `1/10^places`**, so at 0 places *every* non-zero value
    under 1 goes exponential — `d2s(0.5, 0)` is `5.000E-1`. The comparison is `<` and not
    `<=`, so `d2s(0.001, 3)` is `0.001` and stays decimal.
  * **The upper cutover is `> 999999999999`**, twelve nines and strictly greater. `1e12`
    is `1.000E12` and `999999999999` is not.
  * **`n()`'s integrality test is a Java `(int)` cast** (`:834`), which *saturates*. So
    `3e9` is "not an integer" to this table and prints `3000000000.000`, and the door that
    decides it is `float_processor.java_int` — whose own docstring named `getValueAsString`
    as its next caller before this module existed.

**And the negative-`places` arm is reachable from a table**, not only from a direct `d2s`
call: `setPrecision(-1)` puts `precision` at -1, `n()`'s `precision>=0` guard then fails
for integral values too, and every cell in the table goes exponential. The `auto` group
sweeps it.

THE COLUMN FLAG HAS A LIFETIME, AND IT IS THE DEFECT THIS TICKET EXISTS TO PREVENT
=================================================================================

A column is `AUTO_FORMAT` until something pins it to `precision`, and once pinned **every**
value in it prints at that precision — including the integral ones. That is why the spots
file's `prominence` column writes `2.000` on row 24 where its `x` column writes `35` on
row 0: the same table, two rules, decided per column and not per value.

What pins a column is not symmetric between the two doors:

    addValue(int,double)     :214-216  pins only while `counter<25`
    setValue(int,int,double) :587-588  pins always

So the same thirty values render three different ways depending on which door they came
through and which row the first fractional one landed on. `results-table.tsv`'s `pin`
group has all three side by side, and `add.late` — a fraction arriving on row 26 — is the
one a reading of either method alone gets wrong.

A port reaching for `f"{v:.3f}"` writes `35.000` at row 1 column 1 and loses the file;
a port reaching for *"integral values print bare"* writes `2` for that `2.000` and loses
it 30 rows later. Both are the same missing fact.

THE CSV IS FOUR MORE FACTS, ALL OF THEM MEASURED
================================================

  * **CRLF, from `PrintWriter.println`** — the platform separator, so a Linux ij1 writes
    LF and this transcription does the same through `os.linesep`. `save_as` takes a
    keyword to override it, which exists so the reference assertion is a statement about
    ij1 and not about this desktop.
  * **The delimiter is chosen from the path suffix** (`:1369-1370`), `,` for `.csv`/`.CSV`
    and a tab for everything else, and it is *restored to a tab* on the way out (`:1388`).
  * **`quoteCommas` is on for a CSV and off for a tab file** (`:1382`, `:1385`), so a cell
    containing a comma — or an empty one — comes back quoted, while a **row label**
    containing a comma has its commas turned into semicolons instead (`:714-715`). Two
    different repairs for the same character, one column apart.
  * **`showRowNumbers` on the way back in is decided by the path**, not by the file:
    `open` calls `showRowNumbers(path.contains("Results"))` (`:1277`). A file with no
    row-number column reopens with row numbers turned on if it happens to be called
    `Results.csv`.

`Prefs.dontSaveHeaders` AND `Prefs.dontSaveRowNumbers` ARE WRITE-ONLY IN 1.54p
=============================================================================

Both gate `saveAs` (`:70`, `:1376`) and both are read here through `prefs.bit`, which
answers `False` for them however `IJ_Prefs.txt` is set — because `Prefs.java:578-579`, the
two load lines, are **commented out** while `:616-617` still saves the bits. So a session
starts with a header row and no row numbers whatever the file says, and only
`Edit ▸ Options ▸ Input/Output...` moves them. That is the same shape `prefs.py`'s
`ANTIALIASED_TOOLS_BIT` has and the two new `Bit`s there record it.

`Analyzer.getPrecision()` IS A PREFERENCE, AND IT IS THE ONE AMBIENT VALUE HERE
==============================================================================

`init()` (`:88-94`) raises a new table's precision to `Analyzer.getPrecision()` if that is
higher than 3, and `Analyzer.precision` is `Prefs.getInt("precision", 3)`
(`Analyzer.java:42`) — a static field initialiser, so it is the file's value at class load
and nothing else's. PyFiji has no `Analyzer`; `prefs.PRECISION` is that initialiser, read
here, and the team's file says 3. `docs/wayfinder/results-table-env.tsv` records the value
the reference did *not* depend on, because every table in it calls `set_precision`
explicitly.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * **The window, and everything that reaches it.** `show`, `update`, `addResults`,
    `updateResults`, `getResultsWindow`, `getActiveTable`, `getResultsTable()`'s two static
    forms, `setIsResultsTable`, `selectRow`. All of them want a `TextWindow` or
    `Analyzer`'s process-wide accumulator, and ADR 0020's #96 addendum leaves both in map
    #77's fog with the Log window. This is the boundary the word *format* buys.
  * **`Analyzer` itself** — `getPrecision` is read as the preference above; `getMeasurements`,
    `resetCounter` and the `LABELS` bit that `MaximumFinder`'s `COUNT` output needs have no
    stand-in and are what that output still refuses on.
  * **`applyMacro`, `getColumnAsVariables`, `setColumn`, `getHeadingsAsVariableNames`**
    (`:1453-1574`) — the `Table.*` macro functions, which need `ij.macro.Interpreter`.
  * **`sort`, `deleteRow`, `deleteRows`, `deleteColumn`, `renameColumn`, `reset`,
    `clone`, `toString`, `getTableAsImage`, `createTableFromImage`, `update`,
    `setValues`, `getColumnAsStrings`, `disableRowLabels`, `saveAndRename`, `save`.** No
    caller here. `save` is `saveAs` wrapped in a `catch` that calls `IJ.error`, which is
    what `open2` does on the other side and is built there because the plugin calls it.
  * **`addValue(int,double)` and `setHeading`, the two doors that can leave a column
    *hole*.** ij1 pre-allocates 150 heading slots and finds a free column by scanning for
    the first null, so writing to column 40 of an empty table leaves 40 nulls behind and
    `getColumnIndex` stops at the first of them. Every door built here appends, so the
    columns are dense and that scan cannot end early. The day a caller needs the indexed
    write, this is where the sparse model goes.
  * **`addColumns()`, `maxRows`, and the doubling** (`:161-177`, `:138-155`). An allocation
    strategy. The one place it is nearly observable is `NaNEmptyCells`, which ij1 applies
    to the *newly allocated half* rather than per row; here the fill is chosen per appended
    cell, so a table whose flag changed mid-fill would differ. Nothing sets the flag —
    `Analyzer` is its only caller in ij1 — and `set_nan_empty_cells` is built so the
    `gaps` row of the reference has a stated default rather than an implicit one.
  * **`MAX_COLUMNS`'s 150 and `TABLE_FULL`.** The constant is exported because it is public
    API; nothing enforces it, since `addColumns` is what grew past it and is not here.
  * **`getColumnHeadings`'s `headingSet` workaround** (`:645-651`). It repairs a bug in
    `setHeading`, which is not built.
  * **`renameWhenSaving`** (`:1389-1392`) — `saveAs` renames the table after writing when
    `saveAndRename` set the flag. Both are window-side.
  * **The unused parameters in `getTableType`** (`:1303-1322`): `firstRow` is never read and
    `boolean csv = path.endsWith(".csv")` is assigned and never used. Kept out of the
    signature rather than transcribed as dead weight, and named here so a reader comparing
    the two does not go looking for the arm they feed.
"""
from __future__ import annotations

import locale
import math
import os
import pathlib
import re
from decimal import ROUND_HALF_UP, Decimal

from . import prefs
from .float_processor import java_int

#: `ResultsTable.MAX_COLUMNS` (`:26`), ij1's own *"Obsolete; use getLastColumn()"*.
MAX_COLUMNS = 150

#: `:28-30`. `TABLE_FULL` is ij1's own *"no longer used"* and is here for the same reason
#: `MAX_COLUMNS` is: both are public constants a plugin may name.
COLUMN_NOT_FOUND = -1
COLUMN_IN_USE = -2
TABLE_FULL = -3

#: `:31`, `Short.MIN_VALUE` — the sentinel in `decimalPlaces[]` that means *"decide per
#: value"*. A real short in ij1, so a column pinned to 9 places and one left automatic are
#: distinguished by a number no precision can be.
AUTO_FORMAT = -32768

#: `:32`, `0x08B3` — the character `replaceQuotedCommas` puts where a quoted comma was, so
#: that `String.split(",")` cannot see it. Arabic letter, chosen for being absent from any
#: table ij1 expects to meet.
COMMA_SUBSTITUTE = "ࢳ"

#: `Float.MAX_VALUE` as a double, which `d2s` compares against by *value* (`:920-921`) with
#: the comment *"divide by 0 in FloatProcessor"*. So this is a magic number in ij1 and a
#: float32 that reached this table through a division is printed `3.4e38` rather than
#: formatted. Its negative is **not** caught, which the reference's `negfloatmax` rows show.
FLOAT_MAX_VALUE = 3.4028234663852886e38

#: `Double.MAX_VALUE`, negated, is `open`'s sentinel for *"this cell is not a number"*
#: (`:1285`). A cell that really holds `-1.7976931348623157E308` is therefore read as a
#: string, which is ij1's own answer and not an accident of this transcription.
DOUBLE_MAX_VALUE = 1.7976931348623157e308

#: `PrintWriter` and `FileReader` both use the **platform** charset, windows-1252 on this
#: desktop — the same dependency `dicom.PLATFORM_CHARSET` records for `new String(byte[])`
#: and `docs/agents/measuring.md` for `FileWriter`. Every byte of the spots file is ASCII,
#: so the choice is unevidenced there and is made the faithful way rather than the
#: convenient one. Unmappable characters are replaced, as Java's encoder replaces them.
PLATFORM_CHARSET = locale.getpreferredencoding(False)

_OMITTED = object()


# ---------------------------------------------------------------------------
# `d2s`, and the two formatters under it
# ---------------------------------------------------------------------------

def d2s(n: float, decimal_places: int) -> str:
    """`ResultsTable.d2s(double,int)`, `:917-964` — **not** `IJ.d2s`.

    Read the header for the four boundaries. In statement order, so that a reader with
    `ResultsTable.java` open can follow it line for line:

        if (Double.isNaN(n)||Double.isInfinite(n)) return ""+n;
        if (n==Float.MAX_VALUE) return "3.4e38";
        double np = n;  if (n<0.0) np = -n;
        if ((np!=0.0 && np<1.0/Math.pow(10,decimalPlaces)) || np>999999999999d
                || decimalPlaces<0) { ... return sf[decimalPlaces].format(n); }
        if (decimalPlaces<0) decimalPlaces = 0;
        if (decimalPlaces>9) decimalPlaces = 9;
        return df[decimalPlaces].format(n);

    **`sf[0]` does not exist**, and no argument reaches it: the scientific arm is entered
    either with `decimalPlaces<0`, where the negation makes it at least 1, or with it
    forced to 3. A `decimalPlaces` of 0 that took the small-value branch is one of those,
    which is why `d2s(0.5, 0)` is `5.000E-1` and not an `ArrayIndexOutOfBounds`.
    """
    n = float(n)
    if math.isnan(n) or math.isinf(n):                       # :918-919
        return _java_double_to_string(n)
    if n == FLOAT_MAX_VALUE:                                 # :920-921
        return "3.4e38"
    np = -n if n < 0.0 else n                                # :922-923
    if ((np != 0.0 and np < _one_over_pow10(decimal_places))  # :924
            or np > 999999999999.0 or decimal_places < 0):
        if decimal_places < 0:                               # :925-927
            decimal_places = -decimal_places
            if decimal_places > 9:
                decimal_places = 9
        else:                                                # :928-929
            decimal_places = 3
        return _scientific(n, decimal_places)                # :944
    if decimal_places < 0:                                   # :946
        decimal_places = 0
    if decimal_places > 9:                                   # :947
        decimal_places = 9
    if decimal_places == 0:
        return _half_up(n)                                   # :961's HALF_UP
    return f"{n:.{decimal_places}f}"                         # :963, HALF_EVEN


def _one_over_pow10(decimal_places: int) -> float:
    """`1.0/Math.pow(10, decimalPlaces)`, the small-value threshold at `:924`.

    Its own line because Java's IEEE arithmetic and Python's exceptions part company at
    both ends of it, and `d2s` is a public promised name that must not raise where ij1
    returns a string. `set_decimal_places(col, 400)` is enough to reach both:

      * **Java overflows to `Infinity` where Python raises.** `Math.pow(10, 400)` is
        `Infinity` and `1.0/Infinity` is `0.0`, so nothing is below the threshold and the
        value formats normally; `10.0 ** 400` is an `OverflowError`.
      * **Java divides by zero where Python raises.** `Math.pow(10, -400)` underflows to
        `0.0` and `1.0/0.0` is `Infinity`, so *everything* is below the threshold; Python
        answers `ZeroDivisionError`. Unobservable in the end — `decimalPlaces<0` is the
        third disjunct and fires anyway — but the exception would come first.
    """
    try:
        power = math.pow(10.0, decimal_places)
    except OverflowError:
        power = math.inf
    if power == math.inf:
        return 0.0
    if power == 0.0:
        return math.inf
    return 1.0 / power


def _java_double_to_string(n: float) -> str:
    """`""+n` for the three values `d2s` hands to it (`:919`).

    Only NaN and the two infinities arrive, so this is not `Double.toString` — that one
    has a shortest-round-trip algorithm Python's `repr` agrees with only by luck, and
    nothing here needs it."""
    if math.isnan(n):
        return "NaN"
    return "Infinity" if n > 0 else "-Infinity"


def _half_up(n: float) -> str:
    """`df[0]`, whose rounding mode is set to `HALF_UP` at `:961` and only there.

    The exact binary value is what is rounded — `Decimal(float)` is exact — so this is
    the same reading `f"{n:.Nf}"` gives for every other index, with the tie broken away
    from zero instead of to even. `d2s(2.5, 0)` is `3` and `f"{2.5:.0f}"` is `2`.

    Reachable only with `1 <= |n| <= 999999999999` or `n == 0`, since anything else took
    the scientific arm — so twelve integer digits at most, well inside `Decimal`'s default
    28 and unable to raise `InvalidOperation`. `-0.0` comes back `-0`, as ij1's does."""
    return str(Decimal(n).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _scientific(n: float, decimal_places: int) -> str:
    """`sf[decimalPlaces]`, the `DecimalFormat("0.000E0")` family (`:934-942`, formatted at `:944`).

    Java's pattern writes the exponent bare — no `+`, no padding — so `1e12` at three
    places is `1.000E12` and `0.5` is `5.000E-1`. Python's `e` format writes `e+12` and
    `e-01`, and `int()` on the exponent is the whole of the difference."""
    mantissa, exponent = f"{n:.{decimal_places}e}".split("e")
    return f"{mantissa}E{int(exponent)}"


# ---------------------------------------------------------------------------
# The three Java library calls `open` leans on, which Python's near-equivalents
# are not
# ---------------------------------------------------------------------------

#: `Double.valueOf(String)`'s grammar, copied from its javadoc — which publishes the
#: regular expression rather than describing it. The differences from Python's `float()`
#: decide whether a cell becomes a number or a string: Java takes `1.0f`, `1.0d` and the
#: hexadecimal `0x1.8p3`, and refuses `nan`, `inf`, `infinity` and `1_000`, all four of
#: which Python takes.
_DIGITS = r"(\d+)"
_HEX_DIGITS = r"([0-9a-fA-F]+)"
_EXP = r"[eE][+-]?" + _DIGITS
_JAVA_DOUBLE = re.compile(
    r"[\x00-\x20]*[+-]?(NaN|Infinity|(((" + _DIGITS + r"(\.)?(" + _DIGITS + r"?)("
    + _EXP + r")?)|(\.(" + _DIGITS + r")(" + _EXP + r")?)|(((0[xX]" + _HEX_DIGITS
    + r"(\.)?)|(0[xX]" + _HEX_DIGITS + r"?(\.)" + _HEX_DIGITS + r"))[pP][+-]?"
    + _DIGITS + r"))[fFdD]?))[\x00-\x20]*\Z")

#: `String.trim()` removes every character **<= U+0020** and no others (`String.java`),
#: where Python's `str.strip()` removes anything `str.isspace()` calls whitespace — which
#: includes U+00A0 and U+2028. A heading padded with a non-breaking space is trimmed by one
#: and not by the other.
_JAVA_TRIM_CHARS = "".join(chr(c) for c in range(0x21))


def _java_trim(s: str) -> str:
    """`String.trim()`."""
    return s.strip(_JAVA_TRIM_CHARS)


def _java_short(value: int) -> int:
    """A Java `(short)` cast of an `int`, which `int()` is not — JLS §5.1.3.

    `precision` and `decimalPlaces[]` are both `short[]` in ij1 and both are written
    through this cast (`:869`, `:879`), so the values a caller can put in them wrap rather
    than saturate. `float_processor.java_int` is the same conversion one width up, and
    this one has the same reason to exist: `AUTO_FORMAT` **is** `Short.MIN_VALUE`, so the
    wrap is not a curiosity — it is the one input that turns a fixed column automatic."""
    return (int(value) + 0x8000) % 0x10000 - 0x8000


def parse_double(s: str | None, default_value: float = math.nan) -> float:
    """`ij.util.Tools.parseDouble(String,double)`, `Tools.java:186-193`.

    `Double.parseDouble` inside a `catch (NumberFormatException)` that returns the
    default, which is `Double.NaN` for the one-argument form (`:203-205`). `open` passes
    `-Double.MAX_VALUE` instead so that a genuine NaN cell stays a number.

    The regex above is the whole of the decision; what is left is handing what it accepted
    to Python, which takes two repairs. A trailing `[fFdD]` is stripped — the grammar puts
    it only at the very end, and a hexadecimal literal ends in its `p` exponent's digits,
    so a trailing `d` is never a hex digit here (`0xAd` has no `p` and does not match at
    all). And `float()` cannot read `0x1.8p1`, where `float.fromhex` can.
    """
    if s is None:                                            # Tools.java:187-188
        return default_value
    if not _JAVA_DOUBLE.match(s):
        return default_value
    body = _java_trim(s)
    if body[-1:] in ("f", "F", "d", "D"):
        body = body[:-1]
    if "x" in body or "X" in body:
        return float.fromhex(body)
    return float(body)


def _java_split(text: str, separator: str) -> list[str]:
    """`String.split(String)` with the default limit, which is **not** `str.split`.

    Two differences, both load-bearing here:

      * **Trailing empty strings are discarded.** A CSV row `1,` splits to one item, so
        `open`'s `j<items.length` guard fails for the second column and that cell arrives
        as NaN rather than as an empty string.
      * **A subject with no match comes back whole, even when it is empty.** `"".split(",")`
        is `[""]` in Java (`Pattern.split`'s `if (off == 0)` fast path) and would be `[]`
        if the rule above were applied to it — which is what makes an empty line a row
        with one empty cell rather than a row with none.
    """
    if separator not in text:
        return [text]
    parts = text.split(separator)
    while parts and parts[-1] == "":
        parts.pop()
    return parts


def _read_lines(text: str) -> list[str]:
    """`BufferedReader.readLine()` to exhaustion.

    Line terminators are `\\n`, `\\r` and `\\r\\n` and nothing else — where
    `str.splitlines` also breaks on `\\v`, `\\f`, `\\x1c`-`\\x1e`, `\\x85` and U+2028/9. A
    final terminator ends the file rather than starting an empty line."""
    lines = re.split(r"\r\n|\r|\n", text)
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def open_as_string(path) -> str:
    """`IJ.openAsString(String)`, `IJ.java:2223-2252`, in the one shape `open` uses it.

    **It normalises the line endings, and that is why `open` never meets a `\\r`.** The
    body is `readLine()` in a loop with `sb.append(s+"\\n")`, so a CRLF file arrives with
    LF endings and a trailing newline whatever it had before. The `\\n` `open` then splits
    on is this method's, not the file's.

    A missing file is reported as the *string* `"Error: file not found"` (`:2233-2234`),
    which `open` detects with `startsWith("Error:")` — so a table whose first heading
    really began with `Error:` would be read as a failure. ij1's own hazard, transcribed.
    """
    p = pathlib.Path(path)
    if not p.exists():                                       # IJ.java:2233-2234
        return "Error: file not found"
    text = p.read_bytes().decode(PLATFORM_CHARSET, errors="replace")
    return "".join(line + "\n" for line in _read_lines(text))


def _replace_quoted_commas(text: str) -> str:
    """`replaceQuotedCommas`, `:1324-1334`.

    A single pass toggling on every `"`, with no escape convention at all: a quoted field
    containing a doubled `""` closes and reopens, and an unbalanced quote leaves the rest
    of the *file* quoted. That is ij1's CSV, and it is not RFC 4180."""
    out = []
    in_quotes = False
    for c in text:
        if c == '"':
            in_quotes = not in_quotes
        out.append(COMMA_SUBSTITUTE if (in_quotes and c == ",") else c)
    return "".join(out)


def _get_table_type(lines: list[str], cell_separator: str) -> int:
    """`getTableType`, `:1303-1322` — which of four shapes the second line looks like.

    ij1's signature also takes `path` and `firstRow`; `firstRow` is never read and `path`
    feeds a `boolean csv` that is assigned and never used. Both are left out rather than
    transcribed as dead weight (named in the header).

    The answer decides `labelsIndex` alone: type 2 is *"row labels and no row numbers"*, so
    the label is column 0; everything else puts it at column 1.
    """
    if len(lines) < 2:                                       # :1304
        return 0
    items = _java_split(lines[1], cell_separator)            # :1305
    non_numeric_count = 0
    non_numeric_index = 0
    for i, item in enumerate(items):                         # :1308-1313
        if item != "NaN" and math.isnan(parse_double(item)):
            non_numeric_count += 1
            non_numeric_index = i
    if non_numeric_count == 0:                               # :1315-1316
        return 0
    if non_numeric_count == 1 and non_numeric_index == 1:    # :1317-1318
        return 1
    if non_numeric_count == 1 and non_numeric_index == 0:    # :1319-1320
        return 2
    return 3                                                 # :1321


# ---------------------------------------------------------------------------
# The table
# ---------------------------------------------------------------------------

class ResultsTable:
    """`ij.measure.ResultsTable`, the growable table and its two file doors.

    **The columns are dense here and sparse in ij1**, which is the one structural
    difference and it is invisible through the doors that are built. ij1 pre-allocates 150
    heading slots and `getFreeColumn` takes the first null one, so `addValue(int,double)`
    at column 40 of an empty table leaves 40 nulls behind — and `getColumnIndex`, which
    stops at the first null, would then never find anything past them. Every door here
    appends, so no hole can exist; `addValue(int,double)` is named in the header as the
    one that could make one.
    """

    def __init__(self, n_rows: int | None = None):
        """`ResultsTable()` (`:77-79`) and `ResultsTable(Integer)` (`:82-86`)."""
        self.counter = 0
        self._headings: list[str] = []
        self._columns: list[list[float]] = []
        self._keep: list[bool] = []
        self._decimal_places: list[int] = []
        self.precision = 3                                   # :57
        self.row_label_heading = ""                          # :58
        self.delimiter = "\t"                                # :59
        self._show_row_numbers = False                       # :61
        self.base_row_number = 1                             # :63
        self._row_labels: list[str | None] | None = None     # :54
        self._string_columns: dict[int, list[str]] | None = None   # :64
        self.nan_empty_cells = False                         # :65
        self._quote_commas = False                           # :66
        #: `:70`, and `Prefs.dontSaveHeaders` is one of the eleven bits `loadOptions` no
        #: longer reads — so this is `True` at every process start however the file is set.
        self.save_column_headers = not prefs.bit(prefs.DONT_SAVE_HEADERS_BIT)
        self._init()
        if n_rows is not None:                               # :83-85
            for _ in range(n_rows):
                self.increment_counter()

    def _init(self):
        """`init()`, `:88-94`.

        `Analyzer.getPrecision()` is `Prefs.getInt("precision", 3)` read at class load
        (`Analyzer.java:42`), and PyFiji has no `Analyzer` — so the preference is read
        directly and named as standing in for that initialiser. The `>` is ij1's: a
        preference *below* 3 does not lower a new table."""
        p = prefs.get(prefs.PRECISION)                       # :89
        if p > self.precision:                               # :90-91
            self.precision = p
        # `:92-93` fills `decimalPlaces[]` with AUTO_FORMAT. Here a column is created with
        # it (`get_free_column`), because the array does not exist before the column does.

    def _allocation_value(self) -> float:
        """What an unwritten cell holds — `new double[maxRows]`'s zero, or the NaN
        `Arrays.fill` puts there when `NaNEmptyCells` is set (`:206-208`, `:146-147`).

        One method because ij1 writes the same two lines at every allocation site and the
        answer has to agree across them: a column created late reads it at every row below
        its own first, and `increment_counter` appends it to every column that already
        exists."""
        return math.nan if self.nan_empty_cells else 0.0

    # -------------------------------------------------------------- rows

    def add_row(self):
        """`addRow()`, `:132-134` — `incrementCounter` under another name."""
        self.increment_counter()

    def increment_counter(self):
        """`incrementCounter()`, `:137-156`.

        ij1's body is the array doubling; what is *observable* is that every existing
        column gains a cell holding its allocation value — `0.0`, or NaN when
        `NaNEmptyCells` is set. That is what makes a column created on row 1 read `0` at
        row 0 rather than raising, and the reference's `gaps` case is exactly it."""
        self.counter += 1
        fill = self._allocation_value()
        for column in self._columns:
            column.append(fill)
        if self._row_labels is not None:
            self._row_labels.append(None)

    def get_counter(self) -> int:
        """`getCounter()`, `:181-183`."""
        return self.counter

    def size(self) -> int:
        """`size()`, `:186-188` — the same field, and ij1's preferred spelling."""
        return self.counter

    # -------------------------------------------------------------- columns

    def get_column_index(self, heading: str) -> int:
        """`getColumnIndex(String)`, `:431-439`. `COLUMN_NOT_FOUND` when absent."""
        for i, existing in enumerate(self._headings):
            if existing == heading:
                return i
        return COLUMN_NOT_FOUND

    def get_free_column(self, heading: str) -> int:
        """`getFreeColumn(String)`, `:444-465`.

        `COLUMN_IN_USE` for a duplicate heading (`:454-455`), which no door here can
        provoke — every caller asks `get_column_index` first. Kept because the constant is
        public and a plugin calling this directly gets ij1's answer."""
        index = self.get_column_index(heading)
        if index != COLUMN_NOT_FOUND:
            return COLUMN_IN_USE
        fill = self._allocation_value()
        self._columns.append([fill] * self.counter)
        self._headings.append(heading)
        self._keep.append(False)
        self._decimal_places.append(AUTO_FORMAT)             # :92-93
        return len(self._columns) - 1

    def column_exists(self, column) -> bool:
        """`columnExists(String)` (`:502-508`) and `columnExists(int)` (`:422-427`)."""
        if isinstance(column, str):
            return self.get_column_index(column) != COLUMN_NOT_FOUND
        return 0 <= column < len(self._columns)

    def get_last_column(self) -> int:
        """`getLastColumn()`, `:1035-1037`."""
        return len(self._columns) - 1

    def get_column_heading(self, column: int) -> str:
        """`getColumnHeading(int)`, `:692-696`."""
        if column < 0 or column >= MAX_COLUMNS:
            raise ValueError(f"Index out of range: {column}")
        return self._headings[column]

    def get_headings(self) -> list[str]:
        """`getHeadings()`, `:670-690` — the row-label column first when there is one."""
        out = []
        if self._row_labels is not None:                     # :678-679
            out.append(self.row_label_heading)
        for i, heading in enumerate(self._headings):         # :681-687
            out.append(heading if heading is not None else f"C{i + 1}")
        return out

    def get_column(self, column: str) -> list[float]:
        """`getColumn(String)`, `:309-314`, through `getColumnAsDoubles`.

        A **copy**, as ij1's is, and only the rows below `counter` — the allocated tail is
        not part of the column."""
        col = self.get_column_index(column)
        if col == COLUMN_NOT_FOUND:
            raise ValueError(f'"{column}" column not found')
        return list(self._columns[col][:self.counter])

    # -------------------------------------------------------------- values

    def add_value(self, column: str, value):
        """`addValue(String,double)` (`:238-246`) and `addValue(String,String)`
        (`:255-264`), told apart by the type of `value` as Java tells them apart by
        overload.

        The string form writes NaN into the numeric column *and then* the string beside
        it (`:261-262`), which is what makes `getValueAsString` reach the string table
        through a NaN test rather than through a per-column type.
        """
        if column is None:                                   # :239-240, :256-257
            raise ValueError("Column is null")
        index = self.get_column_index(column)                # :241-244
        if index == COLUMN_NOT_FOUND:
            index = self.get_free_column(column)
        if isinstance(value, str):
            self._add_value(index, math.nan)                 # :261
            self.set_value(column, self.size() - 1, value)   # :262
        else:
            self._add_value(index, float(value))             # :244
        self._keep[index] = True                             # :245, :263

    def _add_value(self, column: int, value: float):
        """`addValue(int,double)`, `:198-218`, in the shape the String door reaches it.

        **`counter<25` is the whole quirk** (`:214`): a column is pinned to `precision`
        only if a non-integral value arrives in its first 24 rows. Past that the column
        stays `AUTO_FORMAT` and decides per value — so an integral cell prints bare while
        the fractional one two rows down prints at `precision`, in the same column.

        `setValue` has no such guard, and the two doors are what `results-table.tsv`'s
        `pin` group separates. The header says what a reading of either alone gets wrong.
        """
        if self.counter == 0:                                # :203-204
            self.increment_counter()
        self._columns[column][self.counter - 1] = value       # :213
        if self.counter < 25:                                # :214
            if int(java_int(value)) != value and not math.isnan(value):   # :215
                self._decimal_places[column] = self.precision             # :216

    def set_value(self, column, row: int, value):
        """`setValue(String,int,double)` (`:556-563`), `setValue(String,int,String)`
        (`:596-603`), and the `int`-column forms they delegate to (`:567-589`, `:607-625`).

        `column` may be a heading or an index; `value` may be a number or a string. Two of
        Java's four overloads collapse into each Python parameter, and the delegation is
        ij1's: the String-column forms look the column up and call the int ones.
        """
        if isinstance(column, str):
            if column is None:                               # :557-558
                raise ValueError("Column is null")
            col = self.get_column_index(column)              # :559-561
            if col == COLUMN_NOT_FOUND:
                col = self.get_free_column(column)
        else:
            col = column
        if isinstance(value, str):
            self._set_string_value(col, row, value)
        else:
            self._set_value(col, row, float(value))

    def _set_value(self, column: int, row: int, value: float):
        """`setValue(int,int,double)`, `:567-589`.

        **The pin at `:587-588` has no `counter<25` guard**, unlike `addValue`'s. That is
        not a simplification of the same rule; it is the difference the `pin` group
        measures.

        `row==counter` grows the table by one and `row>counter` throws (`:572-577`), so a
        caller can append through this door but not leave a gap."""
        if row >= self.counter:                              # :572
            if row == self.counter:                          # :573-574
                self.increment_counter()
            else:
                raise ValueError("row>counter")              # :576
        self._columns[column][row] = value                   # :584
        if int(java_int(value)) != value and not math.isnan(value):   # :587
            self._decimal_places[column] = self.precision             # :588

    def _set_string_value(self, column: int, row: int, value: str):
        """`setValue(int,int,String)`, `:607-625`.

        NaN into the numeric column first (`:608`), then the string into a parallel list
        padded with `""` up to `row` (`:616-624`)."""
        self._set_value(column, row, math.nan)               # :608
        if self._string_columns is None:                     # :609-610
            self._string_columns = {}
        string_column = self._string_columns.setdefault(column, [])   # :611-615
        while len(string_column) < row:                      # :617-619
            string_column.append("")
        if row == len(string_column):                        # :621-622
            string_column.append(value)
        else:                                                # :623-624
            string_column[row] = value

    def get_value_as_double(self, column: int, row: int) -> float:
        """`getValueAsDouble(int,int)`, `:470-476`."""
        if column >= len(self._columns) or row >= self.counter:
            raise ValueError(f"Index out of range: {column},{row}")
        return self._columns[column][row]

    def get_value(self, column: str, row: int) -> float:
        """`getValue(String,int)`, `:491-500`.

        ij1's `getValue(int,int)` is the *deprecated* one and returns a **float**;
        `get_value_as_double` is the door that takes an index here, so the narrowing
        cannot be reached by mistake."""
        if row < 0 or row >= self.size():                    # :492-493
            raise ValueError("Row out of range")
        col = self.get_column_index(column)                  # :494-496
        if col == COLUMN_NOT_FOUND:
            raise ValueError(f'"{column}" column not found')
        return self.get_value_as_double(col, row)            # :498

    def get_string_value(self, column, row: int) -> str:
        """`getStringValue(String,int)` (`:513-528`) and `getStringValue(int,int)`
        (`:533-539`).

        The String form falls back to the row **label** when the heading is `"Label"` and
        no such column exists (`:517-522`), which is how a table read back from a CSV
        answers for a column that is not in `columns[]` at all."""
        if isinstance(column, str):
            if row < 0 or row >= self.size():                # :514-515
                raise ValueError("Row out of range")
            col = self.get_column_index(column)              # :516
            if col == COLUMN_NOT_FOUND:                      # :517-524
                label = self.get_label(row) if column == "Label" else None
                if label is not None:
                    return label
                raise ValueError(f'"{column}" column not found')
            return self._get_value_as_string(col, row)
        if column >= len(self._columns) or row >= self.counter:   # :534-535
            raise ValueError(f"Index out of range: {column},{row}")
        return self._get_value_as_string(column, row)

    def _get_value_as_string(self, column: int, row: int) -> str:
        """`getValueAsString(int,int)`, private, `:807-830` — the whole format in one
        method.

        The `AUTO_FORMAT` test is what decides between `n()` and a fixed precision, and
        `stringColumns!=null` is what decides whether a NaN is a missing number or a
        string. A NaN in a table that has never held a string takes the *numeric* arm and
        comes out `"NaN"` from `d2s`; a NaN in a table that has takes the string arm and
        comes out `"NaN"` from `:811`. Both answer the same, and they are two lines apart
        in ij1 for a reason worth keeping."""
        value = self._columns[column][row]                   # :808
        if math.isnan(value) and self._string_columns is not None:    # :810
            string_column = self._string_columns.get(column)          # :812
            if string_column is None:                                 # :813-814
                return "NaN"
            if 0 <= row < len(string_column):                         # :816-821
                string = string_column[row]
                if string is not None and "\n" in string:
                    string = string.replace("\n", "\\n")
                return string
            return "NaN"                                              # :821-822
        places = self._decimal_places[column]                # :824
        if places == AUTO_FORMAT:                            # :825-826
            return self._n(value)
        return d2s(value, places)                            # :828

    def _n(self, n: float) -> str:
        """`n(double)`, private, `:832-839` — the auto-format rule itself.

            if ((int)n==n && precision>=0) s = d2s(n, 0); else s = d2s(n, precision);

        **`(int)n` is a Java narrowing cast and it saturates**, so `3e9` fails the test and
        prints at `precision`. `float_processor.java_int` is that cast; its docstring named
        this method as its next caller.

        `precision>=0` is the second half, and it is not decoration: `setPrecision(-1)`
        sends *integral* values down the `d2s(n, -1)` arm, which is the scientific one."""
        if int(java_int(n)) == n and self.precision >= 0:    # :834
            return d2s(n, 0)                                 # :835
        return d2s(n, self.precision)                        # :837

    # -------------------------------------------------------------- labels

    def add_label(self, column_heading: str, label=_OMITTED):
        """`addLabel(String)` (`:267-271`) with one argument, and the deprecated
        `addLabel(String,String)` (`:277-286`) with two — ij1's argument order, so the
        two-argument form reads the same in both languages.

        The one-argument form names the column `"Label"` if it has no name yet, which is
        the only place that string is chosen."""
        if label is _OMITTED:                                # :267-271
            label = column_heading
            if self.row_label_heading == "":                 # :268-269
                self.row_label_heading = "Label"
            column_heading = self.row_label_heading
        if self.counter == 0:                                # :278-279
            raise ValueError("Counter==0")
        if self._row_labels is None:                         # :280-281
            self._row_labels = [None] * self.counter
        self._row_labels[self.counter - 1] = label           # :282
        if column_heading is not None:                       # :283-284
            self.row_label_heading = column_heading

    def set_label(self, label: str, row: int):
        """`setLabel(String,int)`, `:291-300`."""
        if row < 0 or row >= self.counter:                   # :292-293
            raise ValueError("row>=counter")
        if self._row_labels is None:                         # :294-295
            self._row_labels = [None] * self.counter
        if self.row_label_heading == "":                     # :296-297
            self.row_label_heading = "Label"
        self._row_labels[row] = label                        # :298

    def get_label(self, row: int) -> str | None:
        """`getLabel(int)`, `:542-550` — None when the row has no label."""
        if row < 0 or row >= self.size():                    # :543-544
            raise ValueError("Row out of range")
        if self._row_labels is not None and self._row_labels[row] is not None:
            return self._row_labels[row]
        return None

    # -------------------------------------------------------------- display flags

    def set_precision(self, precision: int):
        """`setPrecision(int)`, `:867-874`.

        Clamped **above** at 9 and not below at 0, so a negative precision is a legal
        state and sends the whole table exponential through `n()`. Every column already
        pinned is re-pinned to the new value; the automatic ones stay automatic."""
        if precision > 9:                                    # :868
            precision = 9
        self.precision = _java_short(precision)              # :869
        for i, places in enumerate(self._decimal_places):    # :870-873
            if places != AUTO_FORMAT:
                self._decimal_places[i] = self.precision

    def set_decimal_places(self, column: int, digits: int):
        """`setDecimalPlaces(int,int)`, `:876-880`.

        **`(short)digits` is a narrowing cast and it wraps** (`:879`), so `digits=32768`
        lands on `Short.MIN_VALUE`, which is `AUTO_FORMAT` — asking for 32768 decimals
        turns the column *automatic* rather than fixing it. Absurd input, transcribed
        rather than clamped, because a clamp would be PyFiji inventing an answer where
        ij1 has one."""
        if column < 0 or column >= MAX_COLUMNS:
            raise ValueError(f"Column out of range: {column}")
        self._decimal_places[column] = _java_short(digits)   # :879

    def set_nan_empty_cells(self, nan_empty_cells: bool):
        """`setNaNEmptyCells(boolean)`, `:883-885` — what an *unwritten* cell reads as.

        `Analyzer` is its only caller in ij1 and PyFiji has none, so this exists to give
        the reference's `gaps` case a stated default rather than an implicit one. Set it
        before the columns are made: ij1 applies it at allocation and here at append, and
        that is the one place the dense model and the doubling one could differ."""
        self.nan_empty_cells = nan_empty_cells

    def show_row_numbers(self, show_numbers=_OMITTED):
        """`showRowNumbers(boolean)` (`:887-896`) as a setter and `showRowNumbers()`
        (`:898-900`) as a getter — one name in ij1, told apart by arity.

        ij1's setter refuses for the process-wide `Results` table with a beep and a status
        line (`:888-892`); PyFiji has neither that table nor a status bar on this path, so
        the guard has nothing to test and is named rather than written."""
        if show_numbers is _OMITTED:
            return self._show_row_numbers
        self._show_row_numbers = show_numbers                # :893
        self.base_row_number = 1                             # :894
        return None

    def show_row_indexes(self, show_indexes: bool):
        """`showRowIndexes(boolean)`, `:902-905` — `showRowNumbers` counting from 0.

        The only writer of `baseRowNumber` other than the setter above, and the only way
        the printed number is not 1-based."""
        self._show_row_numbers = show_indexes                # :903
        self.base_row_number = 0 if show_indexes else 1      # :904

    def save_column_headings(self, save: bool):
        """`saveColumnHeaders(boolean)`, `:907-909`."""
        self.save_column_headers = save

    # -------------------------------------------------------------- rendering

    def get_column_headings(self) -> str:
        """`getColumnHeadings()`, `:644-668` — the header line, in the current delimiter.

        The delimiter is a *field*, set by `saveAs` from the path and reset to a tab after,
        so calling this outside a save gives the tab form even for a table that was last
        written as CSV.

        `:645-651`'s `headingSet` block repairs a bug in `setHeading`, which is not built.
        """
        out = []
        if self._show_row_numbers:                           # :653-654
            out.append(" " + self.delimiter)
        if self._row_labels is not None:                     # :655-656
            out.append(self.row_label_heading + self.delimiter)
        last_column = self.get_last_column()
        for i in range(last_column + 1):                     # :658-666
            heading = self._headings[i]
            if heading is None:
                heading = f"C{i + 1}"
            out.append(heading)
            if i != last_column:
                out.append(self.delimiter)
        return "".join(out)

    def get_row_as_string(self, row: int) -> str:
        """`getRowAsString(int)`, `:700-734`.

        **Two different repairs for the comma, one column apart.** A row *label* has its
        commas turned into semicolons when the delimiter is one (`:714-715`); a *cell* is
        wrapped in quotes instead, and so is an empty cell (`:723-726`). The second is
        gated on `quoteCommas`, which only `saveAs` turns on — so this method's answer
        depends on whether a save is in progress, which is ij1's design and is why
        `_quote_commas` is a field here too."""
        if row < 0 or row >= self.counter:                   # :701-702
            raise ValueError(f"Row out of range: {row}")
        out = []
        if self._show_row_numbers:                           # :707-710
            out.append(str(row + self.base_row_number))
            out.append(self.delimiter)
        if self._row_labels is not None:                     # :711-718
            if self._row_labels[row] is not None:
                label = self._row_labels[row]
                if self.delimiter == ",":                    # :714-715
                    label = label.replace(",", ";")
                out.append(label)
            out.append(self.delimiter)
        last_column = self.get_last_column()
        for i in range(last_column + 1):                     # :719-732
            value = self._get_value_as_string(i, row)
            if self._quote_commas:                           # :723-726
                if value is not None and ("," in value or value == ""):
                    value = f'"{value}"'
            out.append(value)
            if i != last_column:
                out.append(self.delimiter)
        return "".join(out)

    # -------------------------------------------------------------- the file pair

    def save_as(self, path, *, line_separator: str | None = None):
        """`saveAs(String)`, `:1360-1394`.

        **The line separator is `PrintWriter.println`'s**, which is the platform's — CRLF
        on this desktop and LF on a Linux ij1, and there is no way to ask ij1 for the other
        one. `line_separator` exists so that the reference assertion is a statement about
        ij1 rather than about `os.linesep`, and passing it is what
        `tests/test_results_table_reference.py` does to compare bytes on any platform.

        **The delimiter is chosen from the suffix and restored on the way out** (`:1370`,
        `:1388`), so a table saved as CSV renders with tabs again immediately afterwards.
        `quoteCommas` has the same shape, on for the CSV rows and off again at `:1385`.

        **An empty table writes an empty file**: `emptyTable` (`:1361`) suppresses the
        header, and there are no rows, so nothing at all is written — not even a newline.
        It needs *both* halves, so a table with columns and no rows still gets its header.

        `SaveDialog` for an empty path (`:1362-1368`) and `renameWhenSaving` (`:1389-1392`)
        are window-side and named in the header.
        """
        path = str(path)
        empty_table = self.size() == 0 and self.get_last_column() < 0      # :1361
        csv = path.endswith(".csv") or path.endswith(".CSV")              # :1369
        self.delimiter = "," if csv else "\t"                             # :1370
        separator = os.linesep if line_separator is None else line_separator
        saved_show_row_numbers = self._show_row_numbers                   # :1375
        if prefs.bit(prefs.DONT_SAVE_ROW_NUMBERS_BIT):                    # :1376-1377
            self._show_row_numbers = False
        lines = []
        if self.save_column_headers and not empty_table:                  # :1378-1381
            lines.append(self.get_column_headings())
        self._quote_commas = csv                                          # :1382
        for i in range(self.size()):                                      # :1383-1384
            lines.append(self.get_row_as_string(i))
        self._quote_commas = False                                        # :1385
        self._show_row_numbers = saved_show_row_numbers                   # :1386
        payload = "".join(line + separator for line in lines)
        pathlib.Path(path).write_bytes(
            payload.encode(PLATFORM_CHARSET, errors="replace"))
        self.delimiter = "\t"                                             # :1388

    @staticmethod
    def open2(path):
        """`open2(String)`, `:1186-1195` — `open` with the `try/catch` around it.

        The catch calls `IJ.error("Open Results", …)`, which PyFiji records and logs rather
        than showing (`ij.Ij.error`), and then returns None. So a caller that does not
        check gets None where ij1's would, and the message is on the log where a test can
        read it."""
        from pyfiji.ij1.ij import IJ

        try:
            return ResultsTable.open(path)                   # :1189
        except OSError as e:                                 # :1190-1193
            IJ.error("Open Results", str(e))
            return None

    @staticmethod
    def open(path):
        """`open(String)`, `:1201-1301` — a tab or comma delimited file, as a table.

        The separator is `"\\n"` and it is `open_as_string`'s rather than the file's; see
        there for why no `\\r` reaches this method.

        **Four decisions this method makes that a caller cannot see it making:**

          * **`showRowNumbers(path.contains("Results"))`** (`:1277`) — decided by the
            *path*, not by the file. A table saved without row numbers reopens with them
            on if it is called `Results.csv`.
          * **All-numeric headings mean there is no header row** (`:1236-1243`): the
            columns are renamed `C1`, `C2`, … and the first line is read as data.
          * **A leading `" "` heading is a row-number column and is skipped** (`:1245`), so
            the numbers ij1 wrote are dropped rather than becoming a column.
          * **`-Double.MAX_VALUE` is the not-a-number sentinel** (`:1285-1287`), so a cell
            that really holds it is stored as a string.

        `OpenDialog` for an empty path (`:1203-1210`) is window-side.
        """
        line_separator = "\n"                                # :1202
        path = str(path)
        text = open_as_string(path)                          # :1211
        if text is None:                                     # :1212-1213
            return None
        if len(text) == 0:                                   # :1214-1215
            return ResultsTable()
        if text.startswith("Error:"):                        # :1216-1217
            raise OSError(f"Error opening {path}")
        csv = path.endswith(".csv") or path.endswith(".CSV")  # :1218
        cell_separator = "," if csv else "\t"                # :1219
        commas_replaced = False                              # :1220
        if csv and '"' in text:                              # :1221-1224
            text = _replace_quoted_commas(text)
            commas_replaced = True
        lines = _java_split(text, line_separator)            # :1226
        if len(lines) == 0 or (len(lines) == 1 and len(lines[0]) == 0):   # :1227-1228
            raise OSError("Table is empty or invalid")
        headings = _java_split(lines[0], cell_separator)     # :1229
        if len(headings) < 1:                                # :1230-1231
            raise OSError("This is not a tab or comma delimited text file.")
        # `:1232`'s local is named `zeroWidthSpace` and holds U+FEFF, which is the byte
        # order mark. ij1's name for it, kept so the citation resolves.
        if headings[0].startswith("﻿"):                 # :1233-1234
            headings[0] = headings[0][1:]
        numbers_in_headings = 0                              # :1235
        for heading in headings:                             # :1236-1239
            if heading == "NaN" or not math.isnan(parse_double(heading)):
                numbers_in_headings += 1
        all_numeric_headings = numbers_in_headings == len(headings)       # :1240
        if all_numeric_headings:                             # :1241-1243
            headings = [f"C{i + 1}" for i in range(len(headings))]
        first_column = 1 if (len(headings) > 0 and headings[0] == " ") else 0   # :1245
        for i in range(len(headings)):                       # :1246-1252
            headings[i] = _java_trim(headings[i])
            if commas_replaced:
                if headings[i].startswith('"') and headings[i].endswith('"'):
                    headings[i] = headings[i][1:-1]
        first_row = 0 if all_numeric_headings else 1         # :1253
        labels = first_column == 1 and headings[1] == "Label"             # :1254
        table_type = _get_table_type(lines, cell_separator)  # :1255
        labels_index = 0 if table_type == 2 else 1           # :1258
        if lines[0].startswith("\t"):                        # :1259-1266
            headings = [" "] + headings
            first_column = 1
        rt = ResultsTable()                                  # :1267
        if first_row >= len(lines):                          # :1268-1276
            for heading in headings:
                if heading is None:
                    continue
                if rt.get_column_index(heading) == COLUMN_NOT_FOUND:
                    rt.get_free_column(heading)
            return rt
        rt.show_row_numbers("Results" in path)               # :1277
        for i in range(first_row, len(lines)):               # :1278-1299
            rt.increment_counter()
            items = _java_split(lines[i], cell_separator)
            for j in range(first_column, len(headings)):
                if j == labels_index and labels:             # :1282-1283
                    rt.add_label(headings[labels_index], items[labels_index])
                    continue
                default_value = -DOUBLE_MAX_VALUE            # :1285
                value = (parse_double(items[j], default_value)   # :1286
                         if j < len(items) else math.nan)
                if value == default_value:                   # :1287-1294
                    item = items[j] if j < len(items) else ""
                    if commas_replaced:
                        item = item.replace(COMMA_SUBSTITUTE, ",")
                        if item.startswith('"') and item.endswith('"'):
                            item = item[1:-1]
                    rt.add_value(headings[j], item)
                else:                                        # :1295-1296
                    rt.add_value(headings[j], value)
        return rt
