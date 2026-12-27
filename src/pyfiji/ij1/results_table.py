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
and nothing else's. `prefs.PRECISION` is that initialiser's input, the team's file says 3,
and `docs/wayfinder/results-table-env.tsv` records the value the reference did *not* depend
on, because every table in it calls `set_precision` explicitly.

**The read went through `prefs.PRECISION` directly until
[#327](https://github.com/aseeber/PyFiji/issues/327) built `Analyzer`**, and the swap is
not cosmetic: `Analyzer.setPrecision` moves the field at run time, so a preference could
decide only the first table of a session where the field decides every one after it.

NOT TRANSCRIBED, each named rather than dropped
===============================================

  * **The window, and everything that reaches it.** `update`, ~~`addResults`,
    `updateResults`~~, `getResultsWindow`, `getActiveTable`, `selectRow`, and the second half
    of `show`. All of them want a `TextWindow`, and ADR 0020's #96 addendum leaves it in
    map #77's fog with the Log window. This is the boundary the word *format* buys.
    **`show`, `setIsResultsTable` and `getResultsTable()`'s static form left this bullet
    with [#327](https://github.com/aseeber/PyFiji/issues/327)**, and the reason is worth
    keeping: they were declined as *window* methods and only one of the three is. `show`'s
    first thirteen lines write `title`, `showRowNumbers` and `isResultsTable` and arm
    `Analyzer`'s unsaved-measurements flag, all without a panel; the static
    `getResultsTable()` is a one-line delegate to `analyzer.get_results_table`. Grouping
    them under *the window* priced four model writes at a `TextWindow` nobody was going to
    build. See `show` for where the line actually falls.
  * **`Analyzer` itself** — arrived with #327 and is no longer in this list.
    `analyzer.get_precision()` is the ambient value `init` reads, `get_measurements()` and
    `reset_counter()` are built, and what `MaximumFinder`'s `COUNT` output still refuses on
    is the displayed table rather than the accumulator behind it.
  * **`applyMacro`, `getColumnAsVariables`, `setColumn`, `getHeadingsAsVariableNames`**
    (`:1453-1574`) — the `Table.*` macro functions, which need `ij.macro.Interpreter`.
  * **`sort`, `deleteRows`, `deleteColumn`, `renameColumn`,
    `clone`, `toString`, `getTableAsImage`, `createTableFromImage`,
    `setValues`, `getColumnAsStrings`, `disableRowLabels`.** No
    caller here. **`reset` and `deleteRow` left this list with #327**: `Analyze > Clear
    Results` is the first and `Analyzer.clearSummary` is the second, and both had been
    sitting in a bullet whose whole justification was that nobody asked. **`save` and
    `saveAndRename` left it with [#373](https://github.com/aseeber/PyFiji/issues/373)**,
    which built `File ▸ Save As ▸ Results...` — the row whose three arms end at those two
    methods and at nothing else.
  * **~~`addValue(int,double)` and `setHeading`, the two doors that can leave a column
    *hole*.~~ Both arrived with [#508](https://github.com/aseeber/PyFiji/issues/508)
    (`add_value`, `set_heading`):** sparse `_columns` / `_headings` slots are now indexed
    directly, so writing past a null slot leaves a `None` hole that `get_column_index`
    stops at just like ij1 (`:198-218`, `:844-855`). Kept struck rather than deleted so
    the sparse-slot rationale stays readable.
  * **`addColumns()`, `maxRows`, and the doubling** (`:161-177`, `:138-155`). An allocation
    strategy. The one place it is nearly observable is `NaNEmptyCells`, which ij1 applies
    to the *newly allocated half* rather than per row; here the fill is chosen per appended
    cell, so a table whose flag changed mid-fill would differ. `analyzer` is the only
    caller ij1 has and now the only one here, and it sets the flag from the
    `NaN_EMPTY_CELLS` measurement bit at every constructor and at `set_results_table` —
    always before a column exists, which is the order that makes the two models agree.
  * **`MAX_COLUMNS`'s 150 and `TABLE_FULL`.** The constant is exported because it is public
    API; nothing enforces it, since `addColumns` is what grew past it and is not here.
  * **`getColumnHeadings`'s `headingSet` workaround** (`:645-651`). It repairs a bug in
    `setHeading`, which is not built.
  * **`renameWhenSaving` arrived with [#373](https://github.com/aseeber/PyFiji/issues/373)
    and is no longer in this list.** The bullet that used to sit here called it *window-side*,
    and that was half right in a way worth keeping: `saveAndRename` is only ever called from
    `TextPanel.saveAs` (`TextPanel.java:1028`), a class this port has no line of. What the
    bullet missed is that the flag's *effect* — `title = new File(path).getName()` at
    `:1391` — writes a field of the **table**, so the arm the window chooses is the arm that
    decides what this object is called afterwards. See `save_and_rename`.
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
from functools import cmp_to_key

import numpy as np

from . import prefs
from .float_processor import java_int

#: `ResultsTable.MAX_COLUMNS` (`:26`), ij1's own *"Obsolete; use getLastColumn()"*. It is
#: the **initial** width of the four parallel arrays and not a ceiling: `addColumns`
#: doubles them (`:161-178`), which is why a table is `_max_columns` wide rather than this.
MAX_COLUMNS = 150

#: `:28-30`. `TABLE_FULL` is ij1's own *"no longer used"* and is here for the same reason
#: `MAX_COLUMNS` is: both are public constants a plugin may name.
COLUMN_NOT_FOUND = -1
COLUMN_IN_USE = -2
TABLE_FULL = -3

# ---------------------------------------------------------------------------
# The fixed slots, `:33-40`. [#508](https://github.com/aseeber/PyFiji/issues/508).
# ---------------------------------------------------------------------------
#
# **These are not an enumeration of the columns a table has; they are addresses.** ij1's
# headings live in slots, so `Area` is column 0 of *every* results table whether or not
# anything has written an area into it, and `Analyzer.saveResults` writes through the
# index — `rt.addValue(ResultsTable.AREA, stats.area)` and twenty-three more like it
# (`Analyzer.java:556-704`). A measurement word that asks for area, mean and min/max
# therefore fills slots 0, 1, 4 and 5 and leaves 2 and 3 **null**, which is the hole this
# module's header said could not exist here and the whole of what #508 built.
#
# `LAST_HEADING` is 37 and is the same number as `MAX_THRESHOLD`, not one past it:
# `Analyzer.measure`'s first statement asks `getColumnHeading(LAST_HEADING)` and treats
# null as *"this table has not been given the default headings"* (`Analyzer.java:259-262`).
AREA, MEAN, STD_DEV, MODE, MIN, MAX = 0, 1, 2, 3, 4, 5
X_CENTROID, Y_CENTROID, X_CENTER_OF_MASS, Y_CENTER_OF_MASS = 6, 7, 8, 9
PERIMETER, ROI_X, ROI_Y, ROI_WIDTH, ROI_HEIGHT = 10, 11, 12, 13, 14
MAJOR, MINOR, ANGLE, CIRCULARITY, FERET = 15, 16, 17, 18, 19
INTEGRATED_DENSITY, MEDIAN, SKEWNESS, KURTOSIS = 20, 21, 22, 23
AREA_FRACTION, RAW_INTEGRATED_DENSITY, CHANNEL, SLICE, FRAME = 24, 25, 26, 27, 28
FERET_X, FERET_Y, FERET_ANGLE, MIN_FERET = 29, 30, 31, 32
ASPECT_RATIO, ROUNDNESS, SOLIDITY = 33, 34, 35
MIN_THRESHOLD, MAX_THRESHOLD, LAST_HEADING = 36, 37, 37

#: `defaultHeadings`, `:35-39` — thirty-eight strings, **private** in ij1 and reachable
#: only through `setDefaultHeadings`. The spelling is the column name a Results window
#: shows, so `Perim.` keeps its full stop and `%Area` its percent sign.
DEFAULT_HEADINGS = (
    "Area", "Mean", "StdDev", "Mode", "Min", "Max",
    "X", "Y", "XM", "YM", "Perim.", "BX", "BY", "Width", "Height", "Major", "Minor",
    "Angle", "Circ.", "Feret", "IntDen", "Median", "Skew", "Kurt", "%Area", "RawIntDen",
    "Ch", "Slice", "Frame", "FeretX", "FeretY", "FeretAngle", "MinFeret", "AR", "Round",
    "Solidity", "MinThr", "MaxThr")

#: `:31`, `Short.MIN_VALUE` — the sentinel in `decimalPlaces[]` that means *"decide per
#: value"*. A real short in ij1, so a column pinned to 9 places and one left automatic are
#: distinguished by a number no precision can be.
AUTO_FORMAT = -32768

#: What `java.lang.StringBuilder.append(String)` writes for a null — `appendNull()`'s four
#: characters, in `AbstractStringBuilder`. Not an ij1 literal at all, which is why it is a
#: name rather than a string in `get_row_as_string`'s cited statement: `:727` is a bare
#: `sb.append(value)` and the word is the JDK's. `Image > Overlay > List Elements` on an
#: unnamed ROI is what reaches it ([#519](https://github.com/aseeber/PyFiji/issues/519)).
_NULL = "null"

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

# `show`'s window geometry, `:1107-1115` — **eleven literals in nine lines**, and they are the
# whole of how wide and how tall a table's own window is. Named rather than inlined for the
# reason `ij1/command_lister.WINDOW_WIDTH` gives: the numbers are the row's committed
# behaviour, and a reader checking a window's size against ij1 has to be able to find them.
# [#493](https://github.com/aseeber/PyFiji/issues/493).
#
# **Nothing in `command-effects.tsv` grades any of them.** `wins=` is
# `WindowManager.getNonImageTitles()` and never a geometry (`ui/text_window.py` §WHAT IS
# DRAWN), so these are transcribed against the source and not against a measurement — which
# is worth saying in as many words, because every other figure in this module was measured.

#: `:1107`'s `size()>0?getRowAsString(0).length():15` — the width an **empty** table is sized
#: for. A table with no rows still gets a window, and fifteen characters is what ij1 guesses.
NO_ROWS_WIDTH_CHARS = 15

#: `:1108`'s `100 + chars*10`. Ten pixels per character is ij1 assuming a monospaced 10-point
#: face it does not draw with, which is why the clamps below matter more than the estimate.
WINDOW_WIDTH_MARGIN = 100
WINDOW_WIDTH_PER_CHAR = 10

#: `:1109-1110`'s two clamps, applied in that order.
MIN_WINDOW_WIDTH = 180
MAX_WINDOW_WIDTH = 700

#: `:1112`'s `width += 50`, **after** the clamp at `:1110` — so a row-numbered table whose
#: content clamped to 700 comes out 750 wide and the maximum is not a maximum.
ROW_NUMBER_COLUMN_WIDTH = 50

#: `:1113-1115`'s three heights and the two row counts that choose between them. The third
#: arm has a second conjunct on the width, so a narrow thousand-row table is 400 tall and not
#: 500 — a shape ij1 wrote on purpose and the reason this is three constants and not a table.
SHORT_WINDOW_HEIGHT = 300
TALL_WINDOW_ROWS = 15
TALL_WINDOW_HEIGHT = 400
TALLEST_WINDOW_ROWS = 30
TALLEST_WINDOW_MIN_WIDTH = 300
TALLEST_WINDOW_HEIGHT = 500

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

    **The columns were dense here and sparse in ij1 until
    [#508](https://github.com/aseeber/PyFiji/issues/508), and they are sparse now.** ij1
    pre-allocates 150 heading slots and `getFreeColumn` takes the first null one, so
    `addValue(int,double)` at column 40 of an empty table leaves 40 nulls behind — and
    `getColumnIndex`, which stops at the first null, then never finds anything past them.
    Every door used to append here, so no hole could exist, and the header named the day
    that would end: *"`addValue(int,double)` and `setHeading`, the two doors that can leave
    a column hole ... The day a caller needs the indexed write, this is where the sparse
    model goes."*

    `ResultsTable.setDefaultHeadings` is that caller. It writes thirty-eight heading
    strings into slots 0-37 of a table with **no columns** (`:858-863`) so that
    `Analyzer.saveResults` can write through the index, and a measurement word of
    `AREA+MEAN+MIN_MAX` then fills slots 0, 1, 4 and 5 and leaves 2 and 3 null. The
    reference's `Measure` cell is that hole seen from outside: `rthead= ,Area,Mean,Min,Max`
    is four headings off a `lastColumn` of five, because `getColumnHeadings` renders a slot
    only `if (columns[i]!=null)` (`:658-666`).

    So three fields that a reader of the dense model would not expect are load-bearing
    here: `_columns[i] is None` is *"slot i has a name but no values"*, `_last_column` is
    the highest slot anything has written (and **not** a count), and `_max_columns` is the
    array width `_add_columns` doubles.
    """

    # The slot constants, bound to the class as ij1 binds them (`:33-40`), **because the
    # qualification is load-bearing**: `ResultsTable.AREA` is 0 and `Measurements.AREA` is
    # 1, and `Analyzer.saveResults` reads one of each in a single statement —
    # `if ((measurements&AREA)!=0) rt.addValue(ResultsTable.AREA, stats.area)`. A port that
    # imported both into one namespace would have to rename one of them, and renaming
    # either makes that line stop reading like ij1's. They stay module constants as well,
    # which is `d2s`' precedent for a `public static` the class also owns.
    AREA, MEAN, STD_DEV, MODE, MIN, MAX = AREA, MEAN, STD_DEV, MODE, MIN, MAX
    X_CENTROID, Y_CENTROID = X_CENTROID, Y_CENTROID
    X_CENTER_OF_MASS, Y_CENTER_OF_MASS = X_CENTER_OF_MASS, Y_CENTER_OF_MASS
    PERIMETER, ROI_X, ROI_Y = PERIMETER, ROI_X, ROI_Y
    ROI_WIDTH, ROI_HEIGHT = ROI_WIDTH, ROI_HEIGHT
    MAJOR, MINOR, ANGLE, CIRCULARITY, FERET = MAJOR, MINOR, ANGLE, CIRCULARITY, FERET
    INTEGRATED_DENSITY, MEDIAN = INTEGRATED_DENSITY, MEDIAN
    SKEWNESS, KURTOSIS, AREA_FRACTION = SKEWNESS, KURTOSIS, AREA_FRACTION
    RAW_INTEGRATED_DENSITY = RAW_INTEGRATED_DENSITY
    CHANNEL, SLICE, FRAME = CHANNEL, SLICE, FRAME
    FERET_X, FERET_Y, FERET_ANGLE, MIN_FERET = FERET_X, FERET_Y, FERET_ANGLE, MIN_FERET
    ASPECT_RATIO, ROUNDNESS, SOLIDITY = ASPECT_RATIO, ROUNDNESS, SOLIDITY
    MIN_THRESHOLD, MAX_THRESHOLD, LAST_HEADING = (
        MIN_THRESHOLD, MAX_THRESHOLD, LAST_HEADING)

    def __init__(self, n_rows: int | None = None):
        """`ResultsTable()` (`:77-79`) and `ResultsTable(Integer)` (`:82-86`)."""
        self.counter = 0
        #: `:43-51`. Four parallel arrays `maxColumns` wide, and a column *exists* when
        #: `_columns[i]` is not None — which is not the same as having a heading.
        self._max_columns = MAX_COLUMNS                      # :44
        self._headings: list[str | None] = [None] * MAX_COLUMNS        # :45
        self._columns: list[list[float] | None] = [None] * MAX_COLUMNS  # :49
        self._keep: list[bool] = [False] * MAX_COLUMNS       # :46
        self._decimal_places: list[int] = [AUTO_FORMAT] * MAX_COLUMNS   # :47, :92-93
        #: `:51`, ij1's own *"the index of the last used column, or -1 if no columns are
        #: used"*. Every loop that renders a row or a heading line is bounded by it.
        self._last_column = -1
        #: `:60`. Set by `set_heading` alone, read by `get_column_headings` alone, and
        #: cleared there — ij1's comment is *"workaround setHeading() bug"* (`:645`).
        self._heading_set = False
        self.precision = 3                                   # :57
        self.row_label_heading = ""                          # :58
        self.delimiter = "\t"                                # :59
        self._show_row_numbers = False                       # :61
        self.base_row_number = 1                             # :63
        self._row_labels: list[str | None] | None = None     # :54
        self._string_columns: dict[int, list[str]] | None = None   # :64
        self.nan_empty_cells = False                         # :65
        self._quote_commas = False                           # :66
        #: `:62`. Once `showRowNumbers` has been *called*, `show("Results")` stops turning
        #: row numbers on for itself — so a table someone explicitly set to `False` before
        #: displaying it keeps that answer, and one that was never asked gets `True`.
        self._show_row_numbers_set = False
        self.title: str | None = None                        # :67
        #: `:69`, and **private in ij1 with no setter at all** — `show` (`:1070`) and
        #: `save_as`'s own rename (`:1391`) are the only two statements in the class that
        #: write `title`, and the first needs a window. So in ij1 a table whose title is not
        #: None has been displayed; here it is a plain attribute and `save_and_rename`'s arm
        #: is reachable without one. `docs/wayfinder/measurements-writer-rows.md` §4.
        self.rename_when_saving = False                      # :69
        self._column_deleted = False                         # :68
        #: `:71`, and **public** in ij1 — `clone` copies it (`:1411`) and `show` sets it.
        self.is_results_table = False
        #: `:70`, and `Prefs.dontSaveHeaders` is one of the eleven bits `loadOptions` no
        #: longer reads — so this is `True` at every process start however the file is set.
        self.save_column_headers = not prefs.bit(prefs.DONT_SAVE_HEADERS_BIT)
        #: Headless row selection range (`Table.setSelection` / `Table.getSelection*`)
        #: when no `TextPanel` window is attached.
        self._sel_start: int = -1
        self._sel_end: int = -1
        self._init()
        if n_rows is not None:                               # :83-85
            for _ in range(n_rows):
                self.increment_counter()

    def _init(self):
        """`init()`, `:88-94`.

        `Analyzer.getPrecision()` is `Prefs.getInt("precision", 3)` read at class load
        (`Analyzer.java:42`). The `>` is ij1's: a preference *below* 3 does not lower a new
        table.

        **This read went to `prefs.PRECISION` directly until
        [#327](https://github.com/aseeber/PyFiji/issues/327)**, and named itself as standing
        in for an `Analyzer` PyFiji did not have. It has one now, and the substitution was
        not free: `Analyzer.setPrecision` moves that field at run time — `Set Measurements...`
        is its ij1 caller and a macro is another — so a preference could only ever decide
        the *first* table of a session where the field decides every one after it too.

        Imported inside the method because `analyzer` imports this module at its top; see
        `analyzer._system_rt` for the placement that makes the cycle resolve."""
        from . import analyzer

        p = analyzer.get_precision()                         # :89
        if p > self.precision:                               # :90-91
            self.precision = p
        # `:92-93` fills `decimalPlaces[]` with AUTO_FORMAT. Done in the field declaration
        # above, which is where ij1's array is allocated — the loop is ij1 filling an array
        # Java had already zeroed, and `AUTO_FORMAT` is not zero.

    def _add_columns(self):
        """`addColumns()`, `:161-178` — ij1's own *"Obsolete; the addValue() method
        automatically adds columns as needed"*, and still the only thing that widens a
        table past `maxColumns`.

        Public in ij1 and private here: both callers are inside this class
        (`add_value`'s indexed door and `set_value`'s), and a plugin reaching for it would
        be reaching for the growth of an array PyFiji does not expose.

        **`decimalPlaces` is the one of the four that is not simply copied** (`:172-175`):
        the new array is filled with `AUTO_FORMAT` end to end *before* the old one is
        copied over its head, so the slots past the old width read `AUTO_FORMAT` rather
        than a short zero — which would be *"print this column at nought decimal places"*.
        """
        width = self._max_columns
        self._headings += [None] * width                     # :162-164
        self._columns += [None] * width                      # :165-168
        self._keep += [False] * width                        # :169-171
        self._decimal_places += [AUTO_FORMAT] * width        # :172-175
        self._max_columns = width * 2                        # :177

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
        row 0 rather than raising, and the reference's `gaps` case is exactly it.

        `i<=lastColumn` with a `columns[i]!=null` test (`:145-153`) — a named slot with no
        column is not grown, because there is nothing there to grow."""
        self.counter += 1
        fill = self._allocation_value()
        for i in range(self._last_column + 1):               # :145
            column = self._columns[i]
            if column is not None:                           # :146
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
        """`getColumnIndex(String)`, `:431-439`. `COLUMN_NOT_FOUND` when absent.

        **It stops at the first null heading and not at the end of the array** (`:433-434`),
        which is a search that a dense list cannot express and which
        [#508](https://github.com/aseeber/PyFiji/issues/508)'s model makes reachable: a
        table whose slots 0-37 were named by `set_default_headings` is scanned all the way
        to 38 for a heading it does not have, and a heading written into slot 40 of a table
        whose slot 38 is still null **cannot be found at all**. That is ij1's, it is why
        `set_heading` is deprecated there, and it is the one behaviour of this class that a
        reader would call a bug."""
        for i in range(len(self._headings)):                 # :432
            existing = self._headings[i]
            if existing is None:                             # :433-434
                return COLUMN_NOT_FOUND
            if existing == heading:                          # :435-436
                return i
        return COLUMN_NOT_FOUND                              # :438

    def get_free_column(self, heading: str) -> int:
        """`getFreeColumn(String)`, `:444-465` — the **first slot with no heading**, which
        after `set_default_headings` is slot 38 and not slot 0.

        `COLUMN_IN_USE` for a duplicate heading (`:454-455`), which no door here can
        provoke — every caller asks `get_column_index` first. Kept because the constant is
        public and a plugin calling this directly gets ij1's answer.

        The tail (`:459-464`) is the only place `addColumns` is reached from a *String*
        door, and it does not re-scan: it widens the arrays and takes `lastColumn+1`, so a
        table with 150 named slots puts its 151st column at index 150 whatever holes the
        first 150 have."""
        fill = self._allocation_value()
        for i in range(len(self._headings)):                 # :445
            if self._headings[i] is None:                    # :446
                self._columns[i] = [fill] * self.counter     # :447-449
                self._headings[i] = heading                  # :450
                if i > self._last_column:                    # :451
                    self._last_column = i
                return i                                     # :452
            if self._headings[i] == heading:                 # :454-455
                return COLUMN_IN_USE
        self._add_columns()                                  # :458
        self._last_column += 1                               # :459
        self._columns[self._last_column] = [fill] * self.counter       # :460-462
        self._headings[self._last_column] = heading          # :463
        return self._last_column                             # :464

    def column_exists(self, column) -> bool:
        """`columnExists(String)` (`:502-508`) and `columnExists(int)` (`:422-427`).

        The int form is a **null test** and not a bounds test (`:426`), so a slot that
        `set_default_headings` named and nothing filled answers False while holding a
        heading — which is the pair `get_column_heading` answers the other half of."""
        if isinstance(column, str):
            return self.get_column_index(column) != COLUMN_NOT_FOUND
        if column < 0 or column >= self._max_columns:        # :423-424
            return False
        return self._columns[column] is not None             # :426

    def get_last_column(self) -> int:
        """`getLastColumn()`, `:1035-1037` — the **highest written slot**, not a count.

        `-1` for a table with no columns, and 5 for one whose measurement word filled
        slots 0, 1, 4 and 5: the two in between are named and empty and the number does not
        see them."""
        return self._last_column

    def get_column_heading(self, column: int) -> str | None:
        """`getColumnHeading(int)`, `:692-696` — ij1's own *"or null if the column is
        empty"*, and ij1's comment is **wrong about its own method**: it reads the
        *heading* array, so a named slot with no column answers its name.

        That distinction is the whole of `Analyzer.measure`'s first statement
        (`Analyzer.java:259`). It asks for `LAST_HEADING`, which is 37, and treats a
        non-null answer as *"the default headings are already in"* — on a table that has
        no column 37 and never will.

        **The one place this model is visible from outside, and
        [#327](https://github.com/aseeber/PyFiji/issues/327) is the caller that made it
        so.** The bound is `maxColumns` (`:693`), which grows with the arrays; before
        [#508](https://github.com/aseeber/PyFiji/issues/508) it was the module constant,
        because the arrays could not grow."""
        if column < 0 or column >= self._max_columns:        # :693-694
            raise ValueError(f"Index out of range: {column}")
        return self._headings[column]                        # :695

    def get_headings(self) -> list[str]:
        """`getHeadings()`, `:670-690` — the row-label column first when there is one, and
        then **only the slots that hold a column**.

        `C{i+1}` for a slot with a column and no heading (`:685`), which `add_value`'s
        indexed door and `set_value`'s both write for themselves, so it is reachable here
        only through `set_heading`'s null and through a table read back from a file."""
        out = []
        if self._row_labels is not None:                     # :678-679
            out.append(self.row_label_heading)
        for i in range(self._last_column + 1):               # :681-687
            if self._columns[i] is None:                     # :682
                continue
            heading = self._headings[i]
            out.append(heading if heading is not None else f"C{i + 1}")
        return out

    def get_column(self, column) -> list[float] | None:
        """`getColumn(String)`, `:309-314`, and `getColumn(int)`, `:335-346`.

        **Two methods behind one name, and they disagree about everything but the copy.**
        The string one goes through `getColumnAsDoubles`, raises when the heading is absent
        *or* the slot is empty, and never returns null; the int one range-checks against
        `maxColumns`, throws `IllegalArgumentException` outside it, and returns **null** for
        an empty slot. Dispatched on the argument's type here because that is how Java
        dispatches it, and because `HistogramPlot.show:375` depends on the int one's throw:
        `getColumnIndex("value")` answers `-1` on a histogram whose bins are not one unit
        wide, `getColumn(-1)` raises, and `:380`'s `catch (Exception e) {}` turns the whole
        of the macro language's view of that plot into silence.

        A **copy** either way, as ij1's is, and only the rows below `counter` — the
        allocated tail is not part of the column.

        `columns[col]==null` raises the *same* sentence as a heading that is not there
        (`:310-311`), so a slot `set_default_headings` named and nothing filled is
        indistinguishable from an absent column through this door, and distinguishable
        through `get_column_heading`. Both are ij1's."""
        if isinstance(column, (int, np.integer)) and not isinstance(column, bool):
            if column < 0 or column >= MAX_COLUMNS:                   # :336-337
                raise IndexError(f"Index out of range: {column}")
            if self._columns[column] is None:                         # :338-339
                return None
            # `(float)` per cell (`:343`) — the narrowing ij1's `float[]` return forces.
            return [float(np.float32(v)) for v in self._columns[column][:self.counter]]
        col = self.get_column_index(column)
        if col == COLUMN_NOT_FOUND or self._columns[col] is None:     # :310-311
            raise ValueError(f'"{column}" column not found')
        return list(self._columns[col][:self.counter])

    # ------------------------------------------------- the image pair, :364-419

    def get_table_as_image(self):
        """`getTableAsImage()`, `:364-382` — the table's live cells as a `FloatProcessor`.

        `Image ▸ Transform ▸ Results to Image` is its only caller in the 1.54p tree
        (`SimpleCommands.java:183`), and ADR 0007 is why the return is a plain `float32`
        array here rather than a processor object: a plane *is* the processor in this port,
        and `ImagePlus(title, ArrayPlanes(...))` is what `:185` does with it.

        **`col` is a compaction and it is the whole reason this is not a reshape.** `:367-373`
        walks `0..lastColumn` and records the index of each slot that `columnExists` — which
        is a *null* test (`:426`) and not a heading test — so a table whose measurement word
        filled slots 0, 1, 4 and 5 yields a four-wide image whose columns are those four in
        order, and the two named-and-empty slots between them contribute no column at all.
        That is the slot model [#508](https://github.com/aseeber/PyFiji/issues/508) built,
        read from the one method that has to flatten it.

        **Two `null` arms, and they are not the same emptiness** (`:374`, `:376`): no live
        column, and no row. A table with headings and no rows takes the second, so
        `resultsToImage`'s own `rt.size()==0` guard at `SimpleCommands.java:179` is not the
        only thing standing between that row and a zero-height image.

        `getValueAsDouble` at `:380` rather than `getValue`, so a cell of a named-and-empty
        slot would raise — unreachable here, because `col` only holds slots that exist.
        The `(float)` narrowing at `:380` is the array's `float32` dtype.
        """
        columns = 0                                          # :366
        col = [0] * (self._last_column + 1)                  # :367
        for i in range(self._last_column + 1):               # :368-373
            if self.column_exists(i):
                col[columns] = i
                columns += 1
        if columns == 0:                                     # :374
            return None
        rows = self.size()                                   # :375
        if rows == 0:                                        # :376
            return None
        fp = np.zeros((rows, columns), dtype=np.float32)     # :377
        for x in range(columns):                             # :378-380
            for y in range(rows):
                fp[y, x] = np.float32(self.get_value_as_double(col[x], y))
        return fp

    @staticmethod
    def create_table_from_image(imp):
        """`createTableFromImage(ImagePlus)`, `:386-406` — `Image ▸ Transform ▸ Image to
        Results`' half of the pair above.

        **The fork at `:391` is between a rectangle and everything else, and the two arms
        differ in one cell apiece rather than in shape.** A null selection or a
        `Roi.RECTANGLE` hands the processor to the overload below; anything else walks the
        same bounding rectangle and writes `Double.NaN` into every cell `roi.contains(x,y)`
        says is outside it (`:401-402`). So an oval selection and its bounding rectangle
        produce tables of **identical dimensions**, and what tells them apart is NaN.

        **`imp.getProcessor()` at `:390` is where ij1 keeps the rectangle**: `:975-979` of
        `ImagePlus` calls `ip.setRoi(roi.getBounds())` for a selection and `resetRoi()`
        without one, and `:394` then reads it back as `ip.getRoi()`. PyFiji has no
        processor-level ROI (`image_plus.processor`'s *NOT TRANSCRIBED* list says so, and
        ADR 0007's #154 addendum is the ruling), so the rectangle is taken from `imp.roi`
        here and passed down explicitly. **Same rectangle, named one object earlier** — and
        it is named rather than inferred because the overload below is public and a caller
        who has only a plane has no ROI to read it off.

        The label column is `" "`, not `"Label"` (`:397`), because `addLabel(String,String)`
        is the two-argument form and takes the heading it is given — which is what puts the
        second `" ,"` in `command-effects.tsv:224`'s `rthead` for this row, the first being
        `show("Results")`'s row numbers.

        **AND THE NaN ARM CANNOT FIRE IN THIS PORT, WHICH IS `roi.contains`'s GAP AND NOT
        THIS METHOD'S.** `:399`'s test is `roi.contains(x,y)`, and `ij1/roi.py:815-840`
        transcribes `Roi.contains` — *the bounding box*, `Roi.java:1525-1532` — while ij1
        gets its shape from the subclass overrides (`OvalRoi.java:321`, `PolygonRoi.java`),
        which ADR 0007 section 6 does not have. So a `Roi(type=OVAL)` answers True at every
        point of its own box here and the `else` at `:401-402` is unreachable: measured, on
        a 5x5, 6x6 and 8x8 oval, 0 rejected points out of 25, 36 and 64.

        Transcribed rather than refused, and the reason is that the gap belongs one module
        over: `roi.contains` is already the bounding box for every caller it has
        (`maximum_finder` filters its maxima on it, and `#104`'s ROI popup gates on it), its
        own docstring says so, and a refusal raised *here* would make `Image to Results`
        decline a selection ij1 runs while the same wrong answer stayed silent in the two
        callers that already take it. Nothing measured reaches the arm — both ADR 0014
        specimens carry `roi=32,32,16,16`, a rectangle, so the cell is the overload below —
        and `tests/test_simple_commands.py` asserts the divergence in the direction that
        matters: the day `roi.contains` grows a shape, the oval table gains NaN and that
        test fails.
        """
        from .image_processor import pixel_values
        from .roi import RECTANGLE

        if imp is None:                                      # :387-388
            return None
        roi = imp.roi                                        # :389
        plane = imp.processor()                              # :390
        rect = None if roi is None else roi.bounds_rect()
        if roi is None or roi.type == RECTANGLE:             # :391-392
            return ResultsTable.create_table_from_processor(plane, rect)
        rt = ResultsTable()                                  # :393
        x0, y0, width, height = rect                         # :394
        values = pixel_values(plane)
        for y in range(y0, y0 + height):                     # :395-403
            rt.increment_counter()                           # :396
            rt.add_label(" ", f"Y{y}")                       # :397
            for x in range(x0, x0 + width):                  # :398-402
                if roi.contains(x, y):                       # :399-400
                    rt.add_value(f"X{x}", float(values[y, x]))
                else:                                        # :401-402
                    rt.add_value(f"X{x}", float("nan"))
        return rt                                            # :405

    @staticmethod
    def create_table_from_processor(plane, rect=None):
        """`createTableFromImage(ImageProcessor)`, `:409-419` — the rectangle arm, and the
        overload a caller who has only pixels can reach.

        `rect` is ij1's `ip.getRoi()` (`:411`), supplied by the caller for the reason the
        method above states: this port has no processor-level ROI. `None` is ij1's
        `resetRoi` state — the whole plane — which is the arm `Image to Results` takes
        with no selection.

        One row per image row, labelled `Y<y>` with the image's own `y`, and one column per
        image column headed `X<x>` with the image's own `x`. Both coordinates are absolute
        and not offsets into the rectangle, so a 16x16 selection at 32,32 gives sixteen rows
        labelled `Y32`..`Y47` across sixteen columns `X32`..`X47` — which is
        `command-effects.tsv:224` exactly, on both specimens.
        """
        from .image_processor import pixel_values

        rt = ResultsTable()                                  # :410
        values = pixel_values(plane)
        if rect is None:                                     # :411, the resetRoi state
            height, width = values.shape
            x0 = y0 = 0
        else:
            x0, y0, width, height = rect
        for y in range(y0, y0 + height):                     # :412-417
            rt.increment_counter()                           # :413
            rt.add_label(" ", f"Y{y}")                       # :414
            for x in range(x0, x0 + width):                  # :415-416
                rt.add_value(f"X{x}", float(values[y, x]))
        return rt                                            # :418

    # -------------------------------------------------------------- values

    def add_value(self, column, value):
        """`addValue(String,double)` (`:238-246`), `addValue(String,String)` (`:255-264`)
        and `addValue(int,double)` (`:198-218`) — the two string doors told apart by the
        type of `value`, and the **indexed** door told apart by the type of `column`, as
        Java tells all three apart by overload.

        The string form writes NaN into the numeric column *and then* the string beside
        it (`:261-262`), which is what makes `getValueAsString` reach the string table
        through a NaN test rather than through a per-column type.

        **The indexed door is the one `Analyzer.saveResults` uses**, and it is what
        [#508](https://github.com/aseeber/PyFiji/issues/508) opened: `rt.addValue(
        ResultsTable.AREA, stats.area)` writes slot 0 of a table whose only columns are
        the ones a measurement word asked for. `_keep` is **not** set by it — only the two
        String doors set it (`:245`, `:263`), which is ij1's and is why a measured column
        and a named one differ in that array too.
        """
        if column is None:                                   # :239-240, :256-257
            raise ValueError("Column is null")
        if not isinstance(column, str):                      # :198-218
            self._add_value(int(column), float(value))
            return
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
        """`addValue(int,double)`, `:198-218` — **the whole of it** as of
        [#508](https://github.com/aseeber/PyFiji/issues/508), where it used to be the
        shape the String door reaches it in.

        The column-creation block (`:207-213`) is the difference. Reached from the String
        door it is dead, because `get_free_column` has already made the column; reached
        from the indexed door it is the only thing that makes one, and it writes
        `C{column+1}` as the heading **only if the slot has none** (`:210-211`) — which is
        why `setDefaultHeadings` first and `addValue(AREA, ...)` second gets `Area` and
        not `C1`.

        **`counter<25` is the whole quirk** (`:214`): a column is pinned to `precision`
        only if a non-integral value arrives in its first 24 rows. Past that the column
        stays `AUTO_FORMAT` and decides per value — so an integral cell prints bare while
        the fractional one two rows down prints at `precision`, in the same column.

        `setValue` has no such guard, and the two doors are what `results-table.tsv`'s
        `pin` group separates. The header says what a reading of either alone gets wrong.
        """
        if column >= self._max_columns:                      # :199-200
            self._add_columns()
        if column < 0 or column >= self._max_columns:        # :201-202
            raise ValueError("Column out of range")
        if self.counter == 0:                                # :203-204
            self.increment_counter()
        if self._columns[column] is None:                    # :205-212
            self._columns[column] = [self._allocation_value()] * self.counter
            if self._headings[column] is None:               # :210-211
                self._headings[column] = f"C{column + 1}"
            if column > self._last_column:                   # :212
                self._last_column = column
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

        **`None` IS A STRING HERE, AND THAT IS NOT A CONVENIENCE** —
        [#519](https://github.com/aseeber/PyFiji/issues/519). Java picks the overload off
        the *declared type of the argument expression* and not off its value, so
        `setValue("Name", i, rois[i].getName())` reaches `setValue(String,int,String)` with
        a null (`OverlayCommands.java:446`, the one caller in the tree that can pass one) —
        NaN into the numeric column and a null into the parallel string list (`:607-625`).
        A dispatch on `isinstance(value, str)` alone sends the same call to the *numeric*
        arm, where `float(None)` raises; sending it there deliberately with `math.nan` would
        be worse, because the two arms render differently — `_get_value_as_string`'s string
        arm answers the stored null and `get_row_as_string` spells it `null`, where the
        numeric arm answers `"NaN"`.

        So this is the one input that tells Java's two `setValue` overloads apart, and until
        `List Elements` landed nothing in PyFiji could produce it: every other caller passes
        a literal number or a built string.
        """
        if isinstance(column, str):
            if column is None:                               # :557-558
                raise ValueError("Column is null")
            col = self.get_column_index(column)              # :559-561
            if col == COLUMN_NOT_FOUND:
                col = self.get_free_column(column)
        else:
            col = column
        if isinstance(value, str) or value is None:
            self._set_string_value(col, row, value)
        else:
            self._set_value(col, row, float(value))

    def _set_value(self, column: int, row: int, value: float):
        """`setValue(int,int,double)`, `:567-589`.

        **The pin at `:587-588` has no `counter<25` guard**, unlike `addValue`'s. That is
        not a simplification of the same rule; it is the difference the `pin` group
        measures.

        `row==counter` grows the table by one and `row>counter` throws (`:572-577`), so a
        caller can append through this door but not leave a gap.

        **The heading is written after the value here and before it in `addValue`**
        (`:585-586` against `:210-211`), and the two also differ in which array decides:
        this one tests `headings[column]==null` outside the column-creation block, so a
        `setValue` into a slot that already has a column but no name still names it. A
        difference of two statements that no committed cell can see, transcribed because
        the pair is what `results-table.tsv`'s `pin` group is comparing."""
        if column >= self._max_columns:                      # :568-569
            self._add_columns()
        if column < 0 or column >= self._max_columns:        # :570-571
            raise ValueError("Column out of range")
        if row >= self.counter:                              # :572
            if row == self.counter:                          # :573-574
                self.increment_counter()
            else:
                raise ValueError("row>counter")              # :576
        if self._columns[column] is None:                    # :579-583
            self._columns[column] = [self._allocation_value()] * self.counter
            if column > self._last_column:                   # :583
                self._last_column = column
        self._columns[column][row] = value                   # :584
        if self._headings[column] is None:                   # :585-586
            self._headings[column] = f"C{column + 1}"
        if int(java_int(value)) != value and not math.isnan(value):   # :587
            self._decimal_places[column] = self.precision             # :588

    def _set_string_value(self, column: int, row: int, value: str | None):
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
        """`getValueAsDouble(int,int)`, `:470-476` — **two different sentences**, and the
        second is the one a named-but-empty slot gets (`:474-475`)."""
        if column >= self._max_columns or row >= self.counter:        # :471-472
            raise ValueError(f"Index out of range: {column},{row}")
        if self._columns[column] is None:                             # :473-474
            raise ValueError(f"Column not defined: {column}")
        return self._columns[column][row]                             # :475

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
        if column >= self._max_columns or row >= self.counter:    # :534-535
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

    # -------------------------------------------------------------- the headings

    def set_heading(self, column: int, heading: str):
        """`setHeading(int,String)`, `:844-855` — ij1's own `@deprecated`, *"Replaced by
        addValue(String,double) and setValue(String,int,double)"*, and the **only** door
        that names a slot without writing a value into it.

        Built for [#508](https://github.com/aseeber/PyFiji/issues/508) with
        `set_default_headings`, which is the one caller in ij1's own tree that is not a
        plugin. It is deprecated for a reason the class cannot repair: a heading equal to
        `rowLabelHeading` makes `getColumnHeadings` render the label column twice, and
        ij1's fix is to **delete** the offending column the next time anything asks for a
        heading line (`:645-651`) rather than to refuse it here. `_heading_set` is that
        flag and `get_column_headings` is where it is spent.

        **It creates the column** (`:848-852`), which `set_default_headings` does not — so
        the two differ in exactly the thing that makes a slot empty, and only the one that
        leaves it empty is on `Analyze ▸ Measure`'s path."""
        if column < 0 or column >= len(self._headings):      # :845-846
            raise ValueError(f"Column out of range: {column}")
        self._headings[column] = heading                     # :847
        if self._columns[column] is None:                    # :848-852
            self._columns[column] = [self._allocation_value()] * self.counter
        if column > self._last_column:                       # :853
            self._last_column = column
        self._heading_set = True                             # :854

    def set_default_headings(self):
        """`setDefaultHeadings()`, `:858-863` — ij1's own *"Sets the headings used by the
        Measure command"*, and **four lines**.

            for(int i=0; i<defaultHeadings.length; i++)
                    headings[i] = defaultHeadings[i];
            showRowNumbers(true);

        [#508](https://github.com/aseeber/PyFiji/issues/508). It writes the array
        **directly** and calls neither `setHeading` nor `getFreeColumn`, so no column is
        made, `lastColumn` does not move, and `headingSet` stays false: a table that has
        just been given the default headings still renders an empty heading line, and
        `getLastColumn()` still answers -1. Everything observable about this call happens
        later, when `Analyzer.saveResults` writes through the slots.

        **`showRowNumbers(true)` is the second line and it is not decoration.** It is what
        puts the leading `" ,"` on every `rthead` the effects reference recorded for a
        measuring row, and it goes through the setter — so on the process-wide table the
        guard at `:888-889` is live and this call is the `true` arm that never beeps.
        """
        for i, heading in enumerate(DEFAULT_HEADINGS):       # :859-861
            self._headings[i] = heading
        self.show_row_numbers(True)                          # :862

    @staticmethod
    def get_default_heading(index: int) -> str:
        """`getDefaultHeading(int)`, `:1400-1405`."""
        if 0 <= index < len(DEFAULT_HEADINGS):               # :1401-1402
            return DEFAULT_HEADINGS[index]
        return "null"                                        # :1404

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
        if column < 0 or column >= self._max_columns:        # :877-878
            raise ValueError(f"Column out of range: {column}")
        self._decimal_places[column] = _java_short(digits)   # :879

    def set_nan_empty_cells(self, nan_empty_cells: bool):
        """`setNaNEmptyCells(boolean)`, `:883-885` — what an *unwritten* cell reads as.

        `analyzer` is its only caller, in ij1 and here: three constructors and
        `set_results_table`, each passing the `NaN_EMPTY_CELLS` measurement bit. Set it
        before the columns are made — ij1 applies it at allocation and here at append, and
        that is the one place the dense model and the doubling one could differ, which is
        why every one of those four call sites is on a table with no columns yet."""
        self.nan_empty_cells = nan_empty_cells

    def show_row_numbers(self, show_numbers=_OMITTED):
        """`showRowNumbers(boolean)` (`:887-896`) as a setter and `showRowNumbers()`
        (`:898-900`) as a getter — one name in ij1, told apart by arity.

        **The refusal at `:888-892` is written now, and it was named rather than written
        for a reason that was half wrong.** ij1 beeps and puts *"Standard "Results" table
        always has row numbers"* on the status bar when something asks the **process-wide**
        table to stop numbering; the old note here said PyFiji had neither that table nor a
        status bar on this path, and the status bar has been here all along. What arrived
        with [#327](https://github.com/aseeber/PyFiji/issues/327) is the table —
        `analyzer.get_results_table()` — so the guard has an identity to test against, and
        turning row numbers off on the system table is a beep rather than a field write.

        Note the asymmetry: only `False` is refused. `show_row_numbers(True)` on the system
        table is allowed, which is how `Analyzer`'s static block and its no-argument
        constructor turn numbering on at all."""
        from . import analyzer
        from .ij import IJ

        if show_numbers is _OMITTED:
            return self._show_row_numbers
        if not show_numbers and self is analyzer.get_results_table():   # :888-892
            IJ.beep()
            IJ.show_status('Standard "Results" table always has row numbers')
            return None
        self._show_row_numbers = show_numbers                # :893
        self.base_row_number = 1                             # :894
        self._show_row_numbers_set = True                    # :895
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

        `:645-651`'s `headingSet` block repairs a bug in `setHeading`, and
        [#508](https://github.com/aseeber/PyFiji/issues/508) built that door — so the block
        is transcribed now rather than named. It fires at most once per `setHeading` (it
        clears the flag), and what it does is **delete** every column whose heading equals
        the row-label heading: ij1 repairs the duplicate rendering by discarding data.

        **The `columns[i]!=null` gate at `:659` is what the reference's `Measure` cell
        shows.** A measurement word of `AREA+MEAN+MIN_MAX` leaves `lastColumn` at 5 with
        slots 2 and 3 named and empty, and this loop renders four headings, not six."""
        if self._heading_set and self.row_label_heading != "":        # :645
            for i in range(self._last_column + 1):           # :646-649
                if (self._columns[i] is not None
                        and self.row_label_heading == self._headings[i]):
                    self._headings[i] = None
                    self._columns[i] = None
            self._heading_set = False                        # :650
        out = []
        if self._show_row_numbers:                           # :653-654
            out.append(" " + self.delimiter)
        if self._row_labels is not None:                     # :655-656
            out.append(self.row_label_heading + self.delimiter)
        last_column = self.get_last_column()
        for i in range(last_column + 1):                     # :658-666
            if self._columns[i] is None:                     # :659
                continue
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
        `_quote_commas` is a field here too.

        **`sb.append(value)` at `:727` is `StringBuilder.append(String)` and a null appends
        the four characters `null`** — `AbstractStringBuilder.append` tests for it and calls
        `appendNull()`. `_get_value_as_string` hands one back whenever a string column holds
        a null (`:818`, ij1's own `return string` with no null test), which until
        [#519](https://github.com/aseeber/PyFiji/issues/519) nothing could store: the
        `:723-726` quote-commas block already guarded on `value is not None`, so half of
        this was anticipated and the append was not. An unnamed ROI listed by
        `Image > Overlay > List Elements` is what produces one, and ij1's window really does
        show the word `null` in its `Name` column for it."""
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
            if self._columns[i] is None:                     # :720
                continue
            value = self._get_value_as_string(i, row)
            if self._quote_commas:                           # :723-726
                if value is not None and ("," in value or value == ""):
                    value = f'"{value}"'
            out.append(_NULL if value is None else value)    # :727, appendNull()
            if i != last_column:
                out.append(self.delimiter)
        return "".join(out)

    # ------------------------------------------------ emptying, and the window's edge

    def reset(self):
        """`reset()`, `:1019-1032` — every column, heading, label and flag back to a fresh
        table's, in place.

        Built for [#327](https://github.com/aseeber/PyFiji/issues/327): `Analyze > Clear
        Results` is `Analyzer.resetCounter`, whose whole effect on the table is this one
        call. It is **not** a new `ResultsTable` — the object's identity survives, which
        matters because `analyzer.get_results_table()` hands that identity out and a
        plugin holding a reference goes on holding the live table.

        `maxRows = 100` (`:1021`) is the allocation half and has no equivalent here — a
        column list is exactly `counter` long. `maxColumns` is **not** reset (ij1's loop is
        `i<maxColumns`, so a table that had grown to 300 slots keeps all 300 and nulls
        them), and `precision`, `delimiter`, `showRowNumbers` and `rowLabelHeading` are not
        reset either: a cleared Results table keeps its row numbers, which is why
        `command-effects.tsv`'s cell for this row reads a heading line of `" ,"` rather
        than an empty one."""
        self.counter = 0                                     # :1020
        width = self._max_columns                            # :1022
        self._headings = [None] * width                      # :1024
        self._columns = [None] * width                       # :1023
        self._keep = [False] * width                         # :1025
        self._decimal_places = [AUTO_FORMAT] * width         # :1026
        self._last_column = -1                               # :1028
        self._row_labels = None                              # :1029
        self._string_columns = None                          # :1030
        self._column_deleted = False                         # :1031
        self._sel_start = -1
        self._sel_end = -1

    def reset_selection(self) -> None:
        """Clear headless row selection (`sel_start = sel_end = -1`)."""
        self._sel_start = -1
        self._sel_end = -1

    def set_selection(self, start_row: int, end_row: int) -> None:
        """Set headless row selection range, clamped like `TextPanel.setSelection`."""
        n = self.size()
        if start_row > end_row:
            end_row = start_row
        if start_row < 0:
            start_row = 0
        if end_row < 0:
            end_row = 0
        if start_row >= n:
            start_row = n - 1
        if end_row >= n:
            end_row = n - 1
        self._sel_start = start_row
        self._sel_end = end_row

    def get_selection_start(self) -> int:
        """Return start index of headless row selection, or -1 if none."""
        return self._sel_start

    def get_selection_end(self) -> int:
        """Return end index of headless row selection, or -1 if none."""
        return self._sel_end

    def delete_row(self, row_index: int):
        """`deleteRow(int)`, `:967-988` — shift every column up one and decrement.

        Out-of-range is a silent return and not an error (`:968-969`), which is ij1's and
        is what makes `Analyzer.clearSummary`'s four-times loop safe to write without a
        bound.

        ij1 shifts the values left and leaves a stale copy in the slot the counter no
        longer reaches; a column list here is exactly `counter` long, so a `del` is the
        same table. The **row label** is nulled before the shift (`:971`) — visible only if
        the shift is interrupted, which it cannot be.

        `col<=lastColumn` with a null test (`:975-976`): a named slot with no column has no
        row to delete."""
        if self.counter == 0 or row_index < 0 or row_index > self.counter - 1:  # :968
            return
        if self._row_labels is not None:                     # :970-974
            del self._row_labels[row_index]
        for col in range(self._last_column + 1):             # :975-986
            column = self._columns[col]
            if column is None:                               # :976
                continue
            del column[row_index]
        if self._string_columns is not None:                 # :979-985
            for values in self._string_columns.values():
                if len(values) == self.counter:
                    del values[row_index]
        self.counter -= 1                                    # :987

    def update(self, measurements: int, imp, roi) -> None:
        """`update(int, ImagePlus, Roi)`, `:1135-1172` — **a displayed table re-fitted to a
        new measurement word, by measuring a 1x1 image and copying the *shape* of what came
        back.**

        [#596](https://github.com/aseeber/PyFiji/issues/596) built it, reached from
        `Analyzer.saveResults`' `STACK_POSITION` block (`Analyzer.java:685-686`) when a
        stack-position column arrives for the first time with a Results window open.

        **Nothing it measures is kept.** `:1140-1141` is `new ByteProcessor(1,1)` and the
        statistics of one black pixel: the row that `saveResults` writes into `rt2` is
        thrown away and only `rt2`'s *columns* are read. So this method asks the question
        *which columns would this option word produce?* by the only means ij1 has — running
        a measurement and looking at the table it filled.

        **The two arms of `:1155-1162` are not symmetric.** A column `rt2` has and this
        table does not is **created** (with its heading, and `lastColumn` pushed out), and a
        column `rt2` lacks and this table has is **dropped** — but only if `keep[i]` is
        false. So a word that turned a bit off removes the column the bit filled, and that
        is what makes the Results window's heading line agree with the rows arriving under
        it.

        `:1146-1147`'s `while (last+1>=getMaxColumns()) addColumns()` widens *this* table to
        hold `rt2`'s highest slot, and `:1149-1153` then takes the **higher** of the two
        last columns, clamped to `rt2`'s width, so the loop below covers every slot either
        table uses. Transcribed whole rather than simplified: the clamp is reachable only
        when this table is wider than `rt2`, which `addColumns`' doubling makes possible.

        The row-label arm (`:1164-1169`) is the `LABELS` bit seen from here: `rt2` with no
        labels drops this table's, and `rt2` with labels gives an empty one a `"Label"`
        heading.

        `:1171` shows the table, which is the whole point — ij1 calls this *to make the
        window re-read its headings*.

        **`measurements` reaches `Analyzer` and not this class**, so this method knows
        nothing about which bit is which; its entire knowledge of the option word is which
        columns an `Analyzer` built from it chose to fill.
        """
        import numpy as np

        from . import analyzer as _analyzer, image_plus, image_processor, image_statistics

        if roi is None and imp is not None:                  # :1136
            roi = imp.get_roi()
        rt2 = ResultsTable()                                 # :1137
        a = _analyzer.Analyzer(imp, measurements, rt2)       # :1138
        # `:1139-1141` — one black pixel, measured. `ij1/image_statistics.py` is functions
        # over a `Plane` where ij1 has a `ByteStatistics` subclass, so the constructor is
        # `get_statistics(plane, measurements, None)` and the processor is the plane.
        plane = image_processor.Plane(np.zeros((1, 1), dtype=np.uint8), image_plus.GRAY8)
        stats = image_statistics.get_statistics(plane, measurements, None)
        a.save_results(stats, roi)                           # :1142
        last = rt2.get_last_column()                         # :1144
        while last + 1 >= self._max_columns:                 # :1146-1147
            self._add_columns()
        if last < self.get_last_column():                    # :1149-1153
            last = self.get_last_column()
            if last >= rt2._max_columns:
                last = rt2._max_columns - 1
        fill = self._allocation_value()
        for i in range(last + 1):                            # :1154-1162
            if rt2.get_column(i) is not None and self._columns[i] is None:
                self._columns[i] = [fill] * self.counter     # :1156-1158
                self._headings[i] = rt2.get_column_heading(i)     # :1159
                if i > self._last_column:                    # :1160
                    self._last_column = i
            elif (rt2.get_column(i) is None and self._columns[i] is not None
                    and not self._keep[i]):                  # :1161-1162
                self._columns[i] = None
        if rt2._row_labels is None:                          # :1164-1165
            self._row_labels = None
        elif self._row_labels is None:                       # :1166-1169
            self._row_labels = [None] * self.counter
            self.row_label_heading = "Label"
        if self.size() > 0:                                  # :1171
            self.show("Results")

    def column_deleted(self) -> bool:
        """`columnDeleted()`, `:1582-1584`.

        Only `deleteColumn` sets it and only `reset` clears it, so it is False for the
        whole of a PyFiji session — `deleteColumn` is named in the header. Built because
        `Analyzer.displayResults` reads it as its first statement (`Analyzer.java:847`)."""
        return self._column_deleted

    def set_is_results_table(self, is_results_table: bool):
        """`setIsResultsTable(boolean)`, `:1685-1687`."""
        self.is_results_table = is_results_table

    def get_title(self) -> str | None:
        """`getTitle()`, `:1576-1580`.

        **Lazy, and it names the system table by identity**: a table with no title that
        *is* the accumulator becomes `"Results"` the first time anything asks. Any other
        untitled table answers None, and `Analyzer.summarize`'s last line passes that None
        straight back into `show`, which turns it into `"Results"` again (`:1068-1069`).
        """
        from . import analyzer

        if self.title is None and self is analyzer.get_results_table():   # :1577-1578
            self.title = "Results"
        return self.title

    def show(self, window_title: str | None = None):
        """`show(String)`, `:1065-1140` — **the whole of it**, model and window.

        [#493](https://github.com/aseeber/PyFiji/issues/493) built the second half onto
        [#483](https://github.com/aseeber/PyFiji/issues/483)'s `ij.text.TextWindow`. Before it
        this method was a *silent partial*: the first thirteen lines ran, the rest was a pair
        of comments, and seven menu labels refused on a mechanism named *a displayed
        ResultsTable*. The three model writes that were observable with no panel at all are
        still the first thing it does and are unchanged:

          * `title = windowTitle` (`:1070`), which `getTitle` above hands back.
          * `showRowNumbers(true)` **unless something has already set it** (`:1074-1075`),
            which is the whole reason a table displayed as `"Results"` grows the leading
            `" ,"` column in `command-effects.tsv`'s `rthead`.
          * `isResultsTable = true` (`:1076`), and then `Analyzer.setResultsTable(this)`
            for a table that was not the accumulator and
            `Analyzer.setUnsavedMeasurements(true)` for a non-empty one (`:1093-1096`).
            The second is one of the six conjuncts of `Clear Results`' save prompt, so a
            table that was only ever *shown* still arms it.

        **THE TWO ARMS ARE NOT TWO WAYS TO OPEN A WINDOW.** `"Results"` (`:1082-1096`) never
        names a window at all: it asks `IJ.getTextPanel()` for a *panel* and ij1's accessor
        builds the window as a side effect if there is not one (`IJ.java:730-733`, through
        `showResults` at `:548-552`). Everything else (`:1097-1122`) looks the title up on the
        registry and builds a `TextWindow` itself. So the Results window is a singleton ij1
        reaches by a static field and every other table window is reached by title.

        **`newWindow` is computed twice and means two different things.** In the Results arm
        (`:1084`) it is read *before* `IJ.setColumnHeadings` clears the panel; in the other
        (`:1122`) it is read *after* `setColumnHeadings` has, so it is `True` for every
        freshly built window and for every reused one alike. Only `scrollToTop` reads it
        (`:1138`), so what the asymmetry decides is whether a reader's scroll position
        survives a redraw, and it survives exactly in the one case ij1 checked first.

        **The one-row fast path (`:1085-1091`) is the append this class does 99 times in 100.**
        A `Measure` that adds one row to the system table re-enters here, finds the panel
        exactly one line behind, the headings unchanged and `getResultsTable()==this`, and
        appends a single string — which is why a hundred measurements do not redraw a hundred
        tables. Its four conjuncts are transcribed in ij1's order, and the third is an identity
        test against the *static* accumulator and not against `Analyzer`'s copy.

        **`cloneNeeded` is only ever true for a window this call built** (`:1120`), and
        `:1124` is where it is spent. A window that was already open keeps the live table, so
        later rows appended to it are the caller's rows; a new one gets a copy, so
        `TextWindow.close`'s `textPanel.rt.reset()` (`:361`) falls on the copy.
        `ui/text_window.save_contents` is the other end of that sentence.

        `GraphicsEnvironment.isHeadless()` at `:1066` is not transcribed, because PyFiji is
        never headless in the sense that tests — ADR 0001 pins a windowing target.

        **The repaints are the window's here and the panel's in ij1.** `tp.updateDisplay()`
        (`:1136`) and `tp.scrollToTop()` (`:1138`) are `TextCanvas` calls behind a `TextPanel`
        method, and `ij1/text_panel.py`'s header puts the canvas in `ui/text_window.py`; so
        this method holds the window as well as the panel and calls them there. That is the
        one structural divergence in the method and `ui/text_window.update_display` states it
        from the other side.
        """
        from . import analyzer, text_window
        from .ij import IJ
        from .window_manager import WindowManager

        if window_title is None:                             # :1068-1069
            window_title = "Results"
        self.title = window_title                            # :1070
        if window_title != "Results" and self is analyzer.get_results_table():   # :1071
            IJ.log("ResultsTable.show(): the system ResultTable should only be "
                   'displayed in the "Results" window.')     # :1072
        if window_title == "Results":                        # :1073-1077
            if not self._show_row_numbers_set:               # :1074-1075
                self.show_row_numbers(True)
            self.is_results_table = True                     # :1076
        table_headings = self.get_column_headings()          # :1078
        window = None                                        # :1079, TextPanel tp
        new_window = False                                   # :1080
        clone_needed = False                                 # :1081
        if window_title == "Results":                        # :1082
            tp = IJ.get_text_panel()                         # :1083
            if tp is None:                                   # :1084
                return
            window = IJ.get_results_window()
            new_window = tp.get_line_count() == 0            # :1085
            if (not new_window                               # :1086-1087
                    and tp.get_line_count() == self.size() - 1
                    and analyzer.get_results_table() is self
                    and tp.get_column_headings() == table_headings):
                s = self.get_row_as_string(self.size() - 1)  # :1088
                if window is not None:
                    window.append(s)                         # :1089, tp.append(s)
                else:
                    tp.append(s)
                return                                       # :1090
            IJ.set_column_headings(table_headings)           # :1092
            if self is not analyzer.get_results_table():     # :1093-1094
                analyzer.set_results_table(self)
            if self.size() > 0:                              # :1095-1096
                analyzer.set_unsaved_measurements(True)
        else:
            frame = WindowManager.get_frame(window_title)    # :1098
            if frame is not None and text_window.is_text_window(frame):   # :1100
                window = frame                               # :1101
                window.to_front()                            # :1103
                WindowManager.set_window(frame)              # :1104
            else:
                chars = max(len(self.get_row_as_string(0)) if self.size() > 0   # :1107
                            else NO_ROWS_WIDTH_CHARS,
                            len(self.get_column_headings()))
                width = WINDOW_WIDTH_MARGIN + chars * WINDOW_WIDTH_PER_CHAR    # :1108
                width = max(width, MIN_WINDOW_WIDTH)         # :1109
                width = min(width, MAX_WINDOW_WIDTH)         # :1110
                if self._show_row_numbers:                   # :1111-1112
                    width += ROW_NUMBER_COLUMN_WIDTH
                height = SHORT_WINDOW_HEIGHT                 # :1113
                if self.size() > TALL_WINDOW_ROWS:           # :1114
                    height = TALL_WINDOW_HEIGHT
                if (self.size() > TALLEST_WINDOW_ROWS        # :1115
                        and width > TALLEST_WINDOW_MIN_WIDTH):
                    height = TALLEST_WINDOW_HEIGHT
                wtitle = window_title + (                    # :1116
                    text_window.RESULTS_SUFFIX
                    if self.is_results_table and self._show_row_numbers else "")
                window = text_window.open_window(             # :1117
                    wtitle, "", [], width, height)
                clone_needed = True                          # :1118
            tp = window.get_text_panel()                      # :1120
            window.set_column_headings(table_headings)        # :1121
            new_window = tp.get_line_count() == 0             # :1122
        tp.set_results_table(self.clone() if clone_needed else self)    # :1124
        n = self.size()                                       # :1125
        if n > 0:                                             # :1126
            if tp.get_line_count() > 0:                       # :1127
                tp.clear()
            for i in range(n):                                # :1128-1129
                tp.append_without_update(self.get_row_as_string(i))
            if window is not None:
                window.update_display()                       # :1130, tp.updateDisplay()
        if new_window and window is not None:                 # :1132
            window.scroll_to_top()                            # :1132, tp.scrollToTop()

    def add_results(self):
        """`addResults()`, `:1040-1049` — ij1's own *"Adds the last row in this table to the
        Results window without updating it."*

            if (counter==1) IJ.setColumnHeadings(getColumnHeadings());
            TextPanel textPanel = IJ.getTextPanel();
            String s = getRowAsString(counter-1);
            if (textPanel!=null) textPanel.appendWithoutUpdate(s);
            else System.out.println(s);

        `ParticleAnalyzer.saveResults:977` is the caller, once per particle, and
        `update_results` below is the one repaint that follows its loop (`:649`). The pair
        is `Analyzer.displayResults`' first-row heading and its `IJ.write` with the repaint
        taken out: `appendWithoutUpdate` does not redraw, so a thousand particles are one
        `updateDisplay` rather than a thousand. With no panel both lines go to stdout, which
        is what `Analyzer.display_results` prints for a `Measure` on the same table.
        """
        from .ij import IJ

        if self.counter == 1:                                # :1041
            IJ.set_column_headings(self.get_column_headings())   # :1042
        text_panel = IJ.get_text_panel()                     # :1043
        s = self.get_row_as_string(self.counter - 1)         # :1044
        if text_panel is not None:                           # :1045
            text_panel.append_without_update(s)              # :1046
        else:
            print(s)                                         # :1048

    def update_results(self):
        """`updateResults()`, `:1052-1058` — *"Updates the Results window."*

            TextPanel textPanel = IJ.getTextPanel();
            if (textPanel!=null) {
                textPanel.updateColumnHeadings(getColumnHeadings());
                textPanel.updateDisplay();
            }

        **`updateDisplay` is reached the way `show:1130` reaches it**: `TextPanel.java:234-241`
        is four widget statements and no model, so `ij1/text_panel.py` has no such method and
        the repaint is `ui/text_window.update_display`, found through
        `IJ.get_results_window` without `ij1/` importing `ui/`. A panel whose window has left
        the registry has nothing to repaint, which is `show`'s reading of the same state.
        """
        from .ij import IJ

        text_panel = IJ.get_text_panel()                     # :1053
        if text_panel is not None:                           # :1054
            text_panel.update_column_headings(self.get_column_headings())   # :1055
            window = IJ.get_results_window()
            if window is not None:
                window.update_display()                      # :1056, tp.updateDisplay()

    def clone(self) -> ResultsTable:
        """`clone()`, `:1408-1439` — *"Duplicates this ResultsTable."*

        `show:1124` is the caller this port has (`cloneNeeded`); `applyMacro:1643` is the other
        one in ij1's tree and is not built.

        **`super.clone()` is a shallow field copy and ij1 then deepens exactly four things** —
        `headings`, `columns`, `rowLabels` and `stringColumns`. Everything else stays aliased,
        and **`keep[]` and `decimalPlaces[]` are the two arrays that therefore remain shared
        between the copy and the original**: `setDecimalPlaces` on either moves both. That is
        an ij1 aliasing bug of the dormant kind — `show`'s clone is handed to a `TextPanel` and
        nothing ever writes to it — and it is transcribed rather than fixed, because a port
        that quietly deepened it would answer a later `Table ▸ Set Decimal Places` differently
        from ij1 with nothing to say why.

        The row loops are `j<counter` and the column loops `i<=lastColumn` against arrays
        allocated at `maxRows` / `columns.length`, so the copy keeps the original's *capacity*
        and copies only its *live* cells. A column list here is exactly `counter` long, so a
        slice copy is the same observable — but `:1417`'s `columns[i]!=null` **does** have an
        arm to take as of [#508](https://github.com/aseeber/PyFiji/issues/508), and a copy
        that turned a named-and-empty slot into an empty list would be a table with a sixth
        column the original did not have.

        `isResultsTable` is copied by name at `:1411` **although `super.clone()` already
        copied it**, which is ij1 restating a field it had just duplicated; recorded because a
        reader checking the four-deepened list against the source will find a fifth assignment
        and deserves to know it is redundant in both languages.
        """
        rt2 = ResultsTable.__new__(ResultsTable)             # :1410, super.clone()
        rt2.__dict__.update(self.__dict__)
        rt2.is_results_table = self.is_results_table         # :1411, and already copied
        rt2._headings = list(self._headings)                 # :1412-1414
        rt2._columns = [None if column is None else list(column)       # :1415-1423
                        for column in self._columns]
        if self._row_labels is not None:                     # :1424-1428
            rt2._row_labels = list(self._row_labels)
        if self._string_columns is not None:                 # :1429-1437
            rt2._string_columns = {column: list(values)
                                   for column, values in self._string_columns.items()}
        # `keep` and `decimalPlaces` are **not** copied — see the docstring. `__dict__.update`
        # above is `super.clone()` and leaves both aliased, which is ij1's state at `:1438`.
        return rt2                                           # :1438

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

        **The delimiter is restored last and the write is not the last statement that can
        fail** (`:1388`). ij1 sets `delimiter` at `:1370`, opens the stream at `:1372` and
        only puts the delimiter back at `:1388`, so a `saveAs` that throws leaves the table
        comma-delimited — and `get_column_headings` re-renders with whatever `delimiter`
        currently is, so the table's own headings come back comma-joined afterwards. `save`
        below is the only thing that repairs it (`:1346`), which is
        [#373](https://github.com/aseeber/PyFiji/issues/373)'s finding and
        `docs/wayfinder/measurements-writer-rows.md` §3.

        `SaveDialog` for an empty path (`:1362-1368`) is window-side and named in the header.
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
        if self.rename_when_saving:                                       # :1389-1392
            self.title = pathlib.PurePath(path).name

    def save(self, path) -> bool:
        """`save(String)`, `:1341-1350` — `saveAs` wrapped in a `catch`, and the catch does
        two things rather than one.

        `IJ.error("Save As>Results", ...)` is the visible half and
        `ij1/results_table.open2` is its mirror on the reading side. The half that is easy to
        read past is `delimiter = '\\t'` at `:1346`: `saveAs` sets the delimiter at `:1370`
        and restores it at `:1388`, and every statement between them can throw, so **the
        table a failed `saveAs` leaves behind renders comma-delimited and the table a failed
        `save` leaves behind does not**. `get_column_headings` and `get_row_as_string` both
        read the field, so the difference is visible in the next thing anything asks the
        table — not only in the file that was not written.

        The two callers in ij1's tree both pass `""`: `MeasurementsWriter.save:44` and,
        through it, `Analyzer.resetCounter:950`. So `path` is never empty *here*, because a
        caller that reached this door already has one —
        `measurements_writer.MeasurementsWriter.save` refuses at the chooser that would
        produce it.
        """
        from pyfiji.ij1.ij import IJ

        try:
            self.save_as(path)                               # :1343
            return True                                      # :1344
        except OSError as e:                                 # :1345-1349
            self.delimiter = "\t"                            # :1346
            IJ.error("Save As>Results", f"Error saving results:\n   {e}")
            return False

    def save_and_rename(self, path) -> bool:
        """`saveAndRename(String)`, `:1352-1358` — `save` with one flag set around it.

        **The flag is the whole method and it changes no byte of the file.** `:1353` arms
        the rename only when `title` is neither None nor `"Results"`, and `:1391` then sets
        `title` to the saved file's basename. So the same table written to the same path
        through `save` and through this is the same file and two different tables
        afterwards.

        `TextPanel.saveAs:1028` is ij1's only caller, which is why this sat in the module
        header's *no caller here* list until
        [#373](https://github.com/aseeber/PyFiji/issues/373): `File ▸ Save As ▸ Results...`
        reaches it on two of its three arms (`MeasurementsWriter.java:20` and `:35`) and
        reaches `save` on the third, and **which arm a click takes is decided by whether a
        text window is in front** rather than by anything about the table. That is the row's
        finding; `docs/wayfinder/measurements-writer-rows.md` §2 has it whole.

        The `title!=null` guard is not decoration here. ij1 writes `title` in exactly two
        statements — `show:1070`, which needs a `TextWindow`, and `:1391`, which is this — so
        a table ij1 has never displayed has `title==null` and this method **is** `save`.
        """
        if self.title is not None and self.title != "Results":   # :1353
            self.rename_when_saving = True                       # :1354
        ok = self.save(path)                                     # :1355
        self.rename_when_saving = False                          # :1356
        return ok                                                # :1357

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

        **The empty-path arm is live as of #516** (`:1203-1210`). It had been named here as
        *window-side* since the chooser did not exist; `ij1/open_dialog.py` has built it
        since [#482](https://github.com/aseeber/PyFiji/issues/482), and it is the statement
        `File ▸ Import ▸ Results... ` reaches, because `SimpleCommands.java:24` passes `""`
        and `Opener.openResultsTable` passes it straight through. Under a macro's `path=`
        key no dialog is shown (`OpenDialog.java:37-45`), which is the only reason that row
        has a cell at all.

        **A cancel is `None` and not an exception** (`:1206-1207`), so `openResultsTable`'s
        `rt!=null` guard is the cancel path and not only the unreadable-file path.
        """
        from .open_dialog import OpenDialog

        line_separator = "\n"                                # :1202
        if path is None or str(path) == "":                  # :1203-1209
            od = OpenDialog("Open Table", "")                # :1204
            directory = od.get_directory()                   # :1205
            name = od.get_file_name()                        # :1206
            if name is None:                                 # :1207-1208
                return None
            path = directory + name                          # :1209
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
            headings = [" ", *headings]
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

    def sort(self, column):
        """`sort(String)`, `:1613-1663` — ij1's own *"Sorts this table on the specified
        column, with string support. Author: 'mountain_man', 8 April 2019"*.

        Built at [#647](https://github.com/aseeber/PyFiji/issues/647), which is the ticket
        `Plugins > Utilities > Benchmark` had been waiting on since
        [#642](https://github.com/aseeber/PyFiji/issues/642): `Benchmark.run:90` is
        `rt.sort("Time")` and was the last unbuilt statement of that class.

        **THE ORDER IS MEASURED AND NOT REASONED ABOUT**, which is why this landing has an
        oracle rather than a paragraph. `tools/results_table_reference.js`' `sort` group is
        sixteen tables driven through ij1's own method under `jjs`, recorded whole before
        and after as `getRowAsString` renderings, and
        `tests/test_results_table_reference.py` replays every one of them against this
        method. Four of the sixteen answer questions the forty-eight lines above cannot:

        * **`nanmix` and `nanbig` come back in the order they went in.** A numeric NaN is
          not a string to `_ComparableEntry.is_str`, so it falls to `:1681`'s `<`/`>` pair
          and compares **equal to everything**; a column of NaNs alternating with strictly
          *descending* numbers therefore reads to `Arrays.sort` as one already-ascending
          run and is left exactly as it was. Forty rows and ten rows, both untouched, and
          no exception — `java.util.ComparableTimSort` does not detect this particular
          contract violation because it never reaches a merge. **A user who sorts a column
          with a hole in it gets silence, not an error and not a sort.**
        * **`emptycol` throws a `NullPointerException` from `:1636`**, not the
          `IllegalArgumentException` of `:1619`: `getColumnIndex` finds a slot that
          `setDefaultHeadings` named and nothing filled, and `columns[col][i]`
          dereferences null. Reproduced rather than guarded (ADR 0005) —
          `self._columns[col][i]` on a `None` is a `TypeError` here, which is
          `benchmark.analyze_particles`' reading of the same hazard at `:103`'s
          `len(overlay)`.
        * **`unicode` is where a comparator borrowed from Python would be wrong.** Java
          orders `U+1F600` *below* `U+E000`, because `String.compareTo` compares UTF-16
          code units and the supplementary character's first unit is `\\ud83d`; Python's
          `<` compares code points and puts it above. `folder_opener.compare_to` is that
          comparator and this method calls it, so the one spelling serves both.
        * **`renamed` is the pair to `emptycol` and is not the same table.**
          `setDefaultHeadings` after a column exists renames slot 0 over the top
          (`:858-863`), so the sort finds a live column where the other order finds null.

        **WHAT THE OTHER TWELVE CONFIRM**, and it is worth separating from the four: the
        sort is **stable** (`stable`, and `Benchmark`'s own two `29.7` rows keep their
        order), every string sorts below every number (`mixed`), `"NaN"` written as a
        string is *not* a string to `is_str` while `"NaN "` is (`nanstring`), the row
        labels follow the permutation (`labels`), a short string column is padded to
        `size()` before anything is compared (`pad`), a named-but-null slot between two
        live ones is skipped rather than dereferenced (`hole`), an empty table throws
        nothing (`emptytable`), and a column that does not exist throws (`notfound`).

        **THE STABILITY IS EVIDENCE AND NOT A PROOF**, said plainly. `sorted` and
        `Arrays.sort` are both Timsort and both promise stability, which settles every
        case where the comparator is a total order; the NaN arm is *not* one, and two
        Timsorts are only guaranteed to agree there by coincidence of implementation. All
        sixteen measured cases agree. What would overturn it is a seventeenth case that
        does not, and `tools/results_table_reference.js` is where it would be added.
        """
        col = self.get_column_index(column)                  # :1617
        if col == COLUMN_NOT_FOUND:                          # :1618-1619
            raise ValueError("Column not found")
        # `:1621-1627` — ij1's own comment: *"pad short string columns with "NaN" to avoid
        # "holes" after sorting"*. Every string column, not only the one being sorted,
        # because `:1655-1656` writes back through `set` and a list shorter than `size()`
        # is an `IndexOutOfBoundsException` there.
        if self._string_columns is not None:                 # :1622
            for sc in self._string_columns.values():         # :1623-1624
                for _ in range(len(sc), self.size()):        # :1625
                    sc.append("NaN")
        ces = []                                             # :1629
        string_column = None                                 # :1630
        if self._string_columns is not None:                 # :1631-1632
            string_column = self._string_columns.get(col)
        for i in range(self.size()):                         # :1633
            ce = _ComparableEntry()                          # :1634
            ce.index = i                                     # :1635
            # `:1636`, and the one statement of this method that can raise on a table the
            # public doors can build: `columns[col]` is null for a slot `setDefaultHeadings`
            # named and nothing filled. ij1 gets a `NullPointerException` and this gets a
            # `TypeError`; neither is guarded, which is ADR 0005.
            ce.d_value = self._columns[col][i]               # :1636
            if string_column is not None:                    # :1637-1638
                ce.s_value = string_column[i]
            ces.append(ce)                                   # :1639
        ces = sorted(ces, key=cmp_to_key(_ComparableEntry.compare_to))    # :1641
        # `:1642-1643` — ij1's own comment: *"copy sorted values back into rt from a
        # duplicate"*. The clone is taken **after** the padding above, so its string
        # columns are already `size()` long.
        rt2 = self.clone()                                   # :1643
        for i in range(self.get_last_column() + 1):          # :1644
            if self._columns[i] is None:                     # :1645-1646
                continue
            for j in range(self.size()):                     # :1647-1648
                self._columns[i][j] = rt2._columns[i][ces[j].index]
            sc = None                                        # :1649
            scs = self._string_columns                       # :1650
            if scs is not None:                              # :1651-1652
                sc = scs.get(i)
            if sc is not None:                               # :1653
                sc2 = rt2._string_columns[i]                 # :1654
                for j in range(self.size()):                 # :1655-1656
                    sc[j] = sc2[ces[j].index]
        if self._row_labels is not None:                     # :1659
            for i in range(self.size()):                     # :1660-1661
                self._row_labels[i] = rt2._row_labels[ces[i].index]

    def __repr__(self) -> str:
        """Concise Python representation."""
        title = self.title or "Results"
        return f"<ResultsTable {title!r} rows={self.counter} cols={len(self.get_headings())}>"


class _ComparableEntry:
    """`ResultsTable.ComparableEntry`, `:1665-1683` — the comparator `sort` sorts with.

    **A non-static inner class in ij1** with an implicit reference to the enclosing table
    that it never reads, which is why it is a module-level class here and private rather
    than bound to `ResultsTable`: the outer reference is the only thing the nesting buys
    and nothing in these nineteen lines uses it. `sort` above is its one caller, and ij1
    declares it below `sort` for the same reason this file does.

    **THE ORDER IS: EVERY STRING, THEN EVERY NUMBER**, and the test that decides which a
    row is (`is_str`) is three conjuncts rather than a type. A cell is a string here only
    when its *numeric* value is NaN, it has a string beside it, and that string is not
    spelled `"NaN"` — so the padding `sort:1625` writes is deliberately indistinguishable
    from a numeric NaN, and a user's own `"NaN"` is swept up with it.

    That third conjunct is `equals` and not `trim().equals()`, which
    `results-table.tsv`'s `nanstring` case measures from both sides: `"NaN"` sorts with the
    numbers and `"NaN "` sorts with the strings.
    """

    __slots__ = ("d_value", "index", "s_value")

    def __init__(self):
        #: `:1666-1668`. Java zero-initialises the first two and nulls the third; ij1
        #: assigns `index` and `dValue` at every construction site and `sValue` at only
        #: some, so the null is reachable and is what `is_str`'s second conjunct tests.
        self.index = 0
        self.d_value = 0.0
        self.s_value = None

    def is_str(self):
        """`isStr()`, `:1670-1672`."""
        return (math.isnan(self.d_value)                     # :1671
                and self.s_value is not None
                and self.s_value != "NaN")

    def compare_to(self, other):
        """`compareTo(ComparableEntry)`, `:1674-1682`.

        **`:1681` is `<` and `>` and not `Double.compare`**, which is the whole of the
        difference between this and a sane comparator: `Double.compare` orders NaN last
        and `-0.0` below `0.0`, where these two tests answer 0 for *every* pair involving
        a NaN and 0 for `-0.0` against `0.0`. `line_graph_analyzer`'s comparator is the
        other one and the pair is worth reading together.

        The consequence is measured rather than argued: a column holding NaNs between
        descending numbers comes back unsorted and unflagged
        (`results-table.tsv`'s `nanmix` and `nanbig`).
        """
        # The one place the two languages disagree, and it is `folder_opener.compare_to`'s
        # finding: `String.compareTo` is over UTF-16 code units and Python's `<` is over
        # code points. Imported here rather than at the top because `folder_opener` reaches
        # this module through `opener`, which is `_init`'s arrangement and for its reason.
        from .folder_opener import compare_to

        if self.is_str() and other.is_str():                 # :1675-1676
            return compare_to(self.s_value, other.s_value)
        if self.is_str():                                    # :1677-1678
            return -1
        if other.is_str():                                   # :1679-1680
            return +1
        if self.d_value < other.d_value:                     # :1681
            return -1
        return 1 if self.d_value > other.d_value else 0
