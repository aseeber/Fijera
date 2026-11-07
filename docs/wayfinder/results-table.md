# The auto-format rule is a column flag, and the summary of it that fits in a sentence is wrong

[#122](https://github.com/aseeber/PyFiji/issues/122) built `ij.measure.ResultsTable` as
**the format** — the growable table, `d2s`, and the CSV `saveAs`/`open` pair — under
[`plugin-mechanisms.md`](plugin-mechanisms.md) §4's decision and ADR 0020's #96 addendum.
Module: [`src/pyfiji/ij1/results_table.py`](../../src/pyfiji/ij1/results_table.py).
Reference: `results-table.tsv`, 1283 cells, and `results-table-env.tsv`.
Test: `tests/test_results_table_reference.py`.

Everything below was measured out of `ij-1.54p.jar` under the bundled JRE's `jjs`
(`docs/agents/measuring.md` §3), with **no Fiji running** and `ijPrefs` recorded at 0
entries before and after.

## 1. The rule this ticket exists to state, and the half every summary of it dropped

Three documents carried the same sentence — *"an integral value goes through `d2s(n, 0)`,
everything else at the table's precision"* — and it is right about the spots file's `x`
column and **wrong about its own `prominence` column**:

| cell | value | written |
| --- | --- | --- |
| `x`, row 0 | 35.0 | `35` |
| `prominence`, row 24 | 2.0 | `2.000` |
| `prominence`, row 100 | 3.0 | `3.000` |

Both are integral. The difference is not the value; it is that `prominence` had already
been **pinned**. A column starts at `AUTO_FORMAT` and decides per value; the first time a
non-integral value arrives it can be pinned to `precision`, and after that *every* value in
that column prints at that precision.

**And what pins it is not symmetric between the two doors:**

    addValue(int,double)      :214-216    pins only while `counter<25`
    setValue(int,int,double)  :587-588    pins always

`results-table.tsv`'s `pin` group is four cases of thirty values, integral except one:

| case | the fraction lands on | row 0 renders | row 26 renders |
| --- | --- | --- | --- |
| `add.early` | row 5 (`counter`=6) | `1.000` | `27.000` |
| `add.late` | row 26 (`counter`=27) | `1` | `1.500` |
| `add.never` | nowhere | `1` | `27` |
| `set.late` | row 26, through `setValue` | `1.000` | `1.500` |

`add.late` and `set.late` are the same thirty numbers in the same order, and they differ on
twenty-nine of the thirty rows. A reading of either method alone gets the other wrong.

**A port that took the one-sentence rule loses the file 24 rows in rather than at row 1**,
which is the harder failure to find. That is the concrete reason the sentence was worth
replacing rather than repeating.

## 2. `d2s` has four boundaries and a rounding mode one array index wide

`ResultsTable.d2s(double,int)` (`:917-964`) is **not** `IJ.d2s` (`IJ.java:1000-1029`).
ij1's own comment calls it *"a version of IJ.d2s() that uses scientific notation for small
numbes that would otherwise display as zero"*, and the two also differ in the upper
cutover, which `IJ.d2s` does not have at all. Both are public; a citation saying only
*"d2s"* names neither.

Swept at 40 values × 10 precisions:

- **`df[0]` alone is `HALF_UP`** (`:961`), the other nine keep Java's default `HALF_EVEN`.
  `d2s(2.5, 0)` is `3` where `f"{2.5:.0f}"` is `2` — and 0 places is the arm every integral
  value in the spots file takes.
- **`HALF_EVEN` rounds the exact binary value**, so `d2s(2.675, 2)` is `2.67` and not the
  `2.68` a decimal reading of the literal gives. Java 8's `DigitList` carries whether the
  shortest decimal representation was already rounded (JDK-7131459) and declines the tie
  when it was, which is the same answer `f"{2.675:.2f}"` gives — so the nine fractional
  arms are a plain f-string and only index 0 needs a `Decimal`.
- **The small-value arm fires below `1/10^places`**, with `<` and not `<=`. So
  `d2s(0.001, 3)` is `0.001`, `d2s(0.001, 2)` is `1.000E-3`, and at 0 places *every*
  non-zero value under 1 goes exponential: `d2s(0.5, 0)` is `5.000E-1`.
- **The upper cutover is `> 999999999999`** — twelve nines, strictly greater. `999999999999`
  formats decimal and `1e12` does not. Summaries of this rule have carried `1e9`; that is
  the *other* boundary, below.
- **`n()`'s integrality test is a Java `(int)` cast** (`:834`), which **saturates**. So
  `3e9` is not an integer to this table and prints `3000000000.000`. The reference's
  `int31max`/`int31over` pair is the smallest step across it, and
  `float_processor.java_int` is the door — its docstring had named `getValueAsString` as
  its next caller before this module existed.

Two more that only a sweep finds: `n == Float.MAX_VALUE` short-circuits to the literal
string `"3.4e38"` (`:920-921`, with ij1's comment *"divide by 0 in FloatProcessor"`*), and
its **negative is not caught** — `-Float.MAX_VALUE` formats normally as `-3.403E38`. And
`sf[0]` does not exist in ij1's array, which no argument can reach: the scientific arm is
entered either with a negative `decimalPlaces`, where the negation makes it at least 1, or
with it forced to 3.

## 3. The negative precision is reachable from a table, not only from a `d2s` call

`setPrecision` clamps **above** at 9 and not below at 0 (`:867-874`), so -1 is a legal
state. `n()`'s second conjunct is `precision>=0` (`:834`), so at -1 the *integral* values
stop taking the bare arm too and the whole table goes exponential: `35` becomes `3.5E1`.
The `auto` group sweeps precision -1 alongside 0, 1, 3, 5 and 9 for that reason.

## 4. The CSV is four more facts, and two of them are about a comma

- **CRLF**, because `saveAs` writes through `PrintWriter.println` — the platform separator,
  so a Linux ij1 writes LF and there is no way to ask for the other. The transcription uses
  `os.linesep` and takes a `line_separator` keyword, which exists so the byte assertions in
  the test are statements about ij1 rather than about this desktop.
- **The delimiter comes from the path suffix** (`:1369-1370`), `,` for `.csv`/`.CSV` and a
  tab otherwise, and it is restored to a tab on the way out (`:1388`). So the same table
  renders differently before and during a save, and `getColumnHeadings()` called afterwards
  gives the tab form.
- **Two repairs for one character, one column apart.** A row **label** containing a comma
  has its commas turned into semicolons (`:714-715`); a **cell** containing one is wrapped
  in quotes instead, and so is an *empty* cell (`:723-726`). The second is gated on
  `quoteCommas`, which only `saveAs` turns on — so `getRowAsString`'s answer depends on
  whether a save is in progress.
- **`open` decides `showRowNumbers` from the path** (`:1277`): `path.contains("Results")`.
  A file with no row-number column of its own reopens with row numbers **on** if it happens
  to be called `Results.csv`. The `titledResults` case measures exactly that.

Two smaller ones the eight cases also pin. An **empty** table writes a zero-byte file, and
`emptyTable` needs *both* `size()==0` **and** `lastColumn<0` (`:1361`) — so a table given a
column and no rows still writes its header. And a column created on row 1 reads `0.0` at
row 0 rather than raising, which is the allocation value and is written like any other
number (`gaps`: `1,0.000`).

## 5. `Prefs.dontSaveHeaders` and `dontSaveRowNumbers` are write-only in 1.54p

Both gate `saveAs` (`:70`, `:1376`). Both are **saved** to `IJ_Prefs.txt` (`Prefs.java:616-617`)
and **never loaded** — `:578-579`, the two load lines, are commented out. So both fields
hold their declared `false` at every process start however the file is set, and only
`Edit ▸ Options ▸ Input/Output...` moves them within a session.

Measured `false` under `jjs` in `results-table-env.tsv`, which is the declaration and not
the file. `prefs.py` records them as two more `Bit`s with `loaded=False`, the same shape
`ANTIALIASED_TOOLS_BIT` has, and that is what puts a header row and no row numbers in every
CSV `save_as` writes — including the committed one.

## 6. The one ambient value, and why the sweep does not depend on it

`new ResultsTable()` calls `Analyzer.getPrecision()` (`:89`), and `Analyzer.precision` is
`Prefs.getInt("precision", 3)` (`Analyzer.java:42`) — a static field initialiser, so it is
the file's value at class load. `init()` raises the table's precision to it **only if it is
higher** than 3, so a file saying 1 leaves a new table at 3 and a file saying 5 moves it.
That decides how many decimals every fractional cell of a saved CSV carries.

The team's file says 3, ij1's own default, which is why the spots file is at three places.
The sweep calls `setPrecision` explicitly on every table anyway, per #89's rule, and
`-env.tsv` records the value it did not use. PyFiji has no `Analyzer`; `prefs.PRECISION` is
that initialiser and is named as standing in for it.

## 7. The committed file is a fixed point, and that is what licenses the assertion

`hel1_spotf_spots.csv` — 4144 bytes, md5 `d1734a6448f74482ced9164adbb1a17d` — opened with
`open2` and written straight back with `saveAs` comes out **byte identical**, measured
through ij1 itself (`spots/resave/fixedPoint` in the reference). So the Python assertion
*"this round trip reproduces the committed file"* is a reproduction of a measured property
of ij1 rather than a hope about a transcription, and a failure of it is PyFiji's.

That fixed point is not free. It needs the column pin to land on the same two columns
(`snr` and `prominence` pinned, `x` and `y` not), the precision to be 3, the separator to be
CRLF, the header row to be written and the row-number column not to be — five of the facts
above, all at once, on 199 rows.

## 8. Three Java library calls the transcription could not borrow

Each decides whether a cell is a number or a string, which decides bytes on re-save.

- **`String.split`** discards **trailing** empty strings, where `str.split` keeps them —
  so a short CSV row `1,` has *one* item and the missing cell arrives as NaN rather than as
  `""`. And a subject with no match comes back whole even when it is empty: `"".split(",")`
  is `[""]` in Java and would be `[]` under the first rule.
- **`Double.parseDouble`** takes `1.5f`, `1.0d` and `0x1.8p1`, and refuses `nan`, `inf`,
  `infinity` and `1_000` — all four of which Python's `float()` takes. Transcribed from the
  regular expression `Double.valueOf`'s javadoc publishes.
- **`IJ.openAsString`** is `readLine()` in a loop appending `"\n"`, so it **normalises the
  line endings** before `open` ever sees them. That is why the CRLF in the file never
  reaches `Tools.parseDouble`, and why `open`'s separator is `"\n"` regardless of what was
  written.

`String.trim()` is a fourth, smaller one: it removes characters `<= U+0020` and nothing
else, where `str.strip()` also removes U+00A0 and U+2028. It runs on every heading.

## 9. What this does not build, and what moved because of it

**The window**, and everything reaching it — `show`, `update`, `addResults`,
`getActiveTable`, `Analyzer`'s process-wide accumulator. Out of scope by §4 and named in the
module header, which is [`overlay.py`](../../src/pyfiji/ij1/overlay.py)'s shape.

**And that is now the whole of what `Process ▸ Find Maxima...`'s `List` and `Count` rows are
missing.** They wanted *"a `ResultsTable`"* before; what they want now is
`Analyzer.getResultsTable()` — one process-wide table that must already be **displayed**
(`:98-100`) — plus `rt.show("Results")`, and for `Count` also `IJ.isResultsWindow()` and
`Analyzer.getMeasurements()`'s `LABELS` bit. So both rows wait on the same host surface the
Log window does, rather than on a class. `maximum_finder.py`, `executer.py`,
[`find-maxima.md`](find-maxima.md) and [`watershed.md`](watershed.md) are re-pointed;
*"that is what makes PyFiji's absent `ResultsTable` cost no arithmetic"* is gone, because
the absence it referred to is.

**Whether ij1's CSV is RFC 4180.** It is not, and `replaceQuotedCommas` (`:1324-1334`) says
why in eleven lines: a single pass toggling on every `"`, with no escape convention, so a
doubled `""` closes and reopens and an unbalanced quote leaves the rest of the *file*
quoted. Transcribed as written; not a thing to improve.

## 10. `sort(String)` is a comparator that is not an order, and a sort that can be a no-op

[#647](https://github.com/aseeber/PyFiji/issues/647) built `sort(String)` (`:1613-1663`) and
its private `ComparableEntry` (`:1665-1683`) for `Benchmark.run:90`'s `rt.sort("Time")`. The
`sort` group of `results-table.tsv` is **seventeen tables driven through ij1's own method
under `jjs`**, recorded whole before and after as `getRowAsString` renderings — 370 rows,
appended after `edge` and never inserted, so `git diff --numstat` reads `370 0`.

The method is forty-eight lines and the *order* is not derivable from them. Four findings:

**1. A NaN in a column makes the sort a silent no-op.** `isStr()` is
`Double.isNaN(dValue) && sValue!=null && !sValue.equals("NaN")` (`:1671`), so a numeric NaN
falls to `:1681`'s bare `<`/`>` pair — which answers `0` against **every** other value. The
comparator is therefore not a total order: NaN ties with 3 and with 5 while 5 beats 3. A
column of NaNs alternating with strictly *descending* numbers reads to `Arrays.sort` as one
already-ascending run and comes back unchanged, at ten rows (`nanmix`) and at forty
(`nanbig`) — the second is past `MIN_MERGE`, so past the merge path where
`java.util.ComparableTimSort`'s *"Comparison method violates its general contract!"* check
lives. It does not fire. **A user who sorts a column with a hole in it gets silence: not an
error, and not a sort.**

**2. The throw you get depends on which slot the heading found.** `:1618-1619`'s
`IllegalArgumentException("Column not found")` is the only `throw` ij1 writes, and it is not
the only exception the method raises: `emptycol` — `setDefaultHeadings()` first, then a
column, so `Id` lands at slot 38 and slots 0-37 are named and null — reaches `:1636`'s
`columns[col][i]` on a null and gets a `NullPointerException`. `renamed` is the same two
statements in the other order and is a **different table**: `setDefaultHeadings` after a
column exists renames slot 0 over the top (`:858-863`), so the sort finds a live column. An
empty table (`emptytable`) throws nothing at all, because every loop is empty and
`getLastColumn()` is -1.

**3. The string order is `String.compareTo`, which is UTF-16 and not code points.** `unicode`
puts U+1F600 **below** U+E000, because the supplementary character's first code unit is
`\ud83d`. Python's `<` would put it above. This port calls `folder_opener.compare_to`, which
already existed for ij1's filename sorts; one spelling serves both.

**4. Every string sorts below every number, and `"NaN"` is not a string.** `mixed` is the
first half — only `addValue(String,String)` can produce a mixed column, because it writes NaN
into the numeric column and the text beside it (`:261-262`). `nanstring` is the second:
`:1671`'s third conjunct is `equals` and not `trim().equals()`, so `"NaN"` sorts with the
numbers and `"NaN "` sorts with the strings. That is also what makes `:1625`'s padding — ij1
pads every short string column with the literal `"NaN"` before comparing anything —
indistinguishable from a numeric NaN by design rather than by accident.

The other twelve cases confirm what the source does read like: the sort is **stable**
(`stable`, and `Benchmark`'s own two `29.7` rows keep their order), the row labels follow the
permutation (`labels`, `:1659-1662`), a short string column is padded before anything is
compared (`pad`), and a named-but-null slot between two live ones is skipped rather than
dereferenced (`hole`, `:1645-1646`).

**The stability is evidence and not a proof**, said plainly. `sorted` and `Arrays.sort` are
both Timsort and both promise stability, which settles every case where the comparator is a
total order; the NaN arm is not one, and two Timsorts are only guaranteed to agree there by
coincidence of implementation. All seventeen measured cases agree. What would overturn it is
an eighteenth that does not, and `tools/results_table_reference.js` is where it would be
added.

**Callers.** ij1 has three: `Benchmark.java:90`, `Functions.java:7551`'s `Table.sort` macro
member (built here at the same ticket — six statements, all of which the port already had),
and `TextPanel.java:1207`'s `Table > Sort...`, which wants `getOrCreateResultsTable` and is
not built.
