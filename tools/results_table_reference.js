// What ij1 1.54p's `ResultsTable` actually writes -- the number formatting, the CSV, and
// the round trip the smFRETanalyzer port runs a file through.
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/results_table_reference.js
//
// Writes `docs/wayfinder/results-table.tsv` and `-env.tsv`, which
// `tests/test_results_table_reference.py` reads back and compares cell for cell against
// `src/pyfiji/ij1/results_table.py`. Findings in `docs/wayfinder/results-table.md`
// ([#122](https://github.com/aseeber/PyFiji/issues/122)), scope decided in
// `docs/wayfinder/plugin-mechanisms.md` §4.
//
// THE DEFECT THIS EXISTS TO MAKE IMPOSSIBLE
// =========================================
// `docs/wayfinder/smfret-reference/hel1_spotf_spots.csv` is 4144 bytes of ij1's own
// output, and it is a contract between two of the plugin's three commands: stage 2 writes
// it with `saveAs`, stage 3 reads it back with `open2`. Its `x` and `y` columns are
// written **bare** on all 199 rows and its `snr` and `prominence` columns at exactly three
// decimals with the trailing zeros kept. A port reaching for `"%.3f"` writes `35.000` and
// loses the file at row 1, column 1.
//
// That rule is `d2s`'s, it has four boundaries and a Java rounding mode, and none of them
// is guessable:
//
//   * **`df[0]` alone is `HALF_UP`** (`ResultsTable.java:961`), and the other nine
//     `DecimalFormat`s keep Java's default `HALF_EVEN`. So `d2s(2.5, 0)` is `3` where
//     Python's `f"{2.5:.0f}"` is `2`, and `d2s(2.675, 2)` is `2.67` where a decimal
//     reading of the literal says `2.68`. The two rounding modes are one array index
//     apart.
//   * **The scientific arm fires below `1/10^places`**, so at 0 places *every* non-zero
//     value under 1 goes exponential: `d2s(0.5, 0)` is `5.000E-1`.
//   * **The upper cutover is `> 999999999999`**, twelve nines and strictly greater, not
//     the `1e9` a summary of this rule can leave you with.
//   * **`n()`'s integrality test is a Java `(int)` cast** (`:834`), which *saturates* at
//     2147483647 -- so `3e9` is "not an integer" to this table and prints
//     `3000000000.000`.
//
// A REFERENCE THAT DOES NOT LAUNCH FIJI, AND MEASURES THAT IT DID NOT
// ==================================================================
// `docs/agents/measuring.md` §3: the bundled JRE's `jjs` with `ij-1.54p.jar` on the
// classpath, so `IJ_Prefs.txt` is never in reach. The hazard #89 named is real here and is
// **named rather than assumed**: `new ResultsTable()` calls `Analyzer.getPrecision()`
// (`:89`), and `Analyzer.precision` is `Prefs.getInt("precision", 3)` -- a *read* of
// `ijPrefs` rather than a `Prefs.load`, so under `jjs` it answers 3 and on a running Fiji
// it answers whatever `Analyze ▸ Set Measurements...` last stored. Every table below calls
// `setPrecision` explicitly for that reason, and `-env.tsv` records `ijPrefs` before and
// after the whole sweep together with the ambient precision it did *not* use.
//
// **`Prefs.dontSaveHeaders` and `Prefs.dontSaveRowNumbers` are write-only in 1.54p**, and
// the env table records that too. `Prefs.java:578-579` -- the two load lines -- are
// commented out, while `:616-617` still *saves* both bits. So the fields hold their
// declared `false` at every process start however `IJ_Prefs.txt` is set, and only
// `Edit ▸ Options ▸ Input/Output...` can move them within a session. That is why `saveAs`
// writes a header row and no row numbers here and would do the same on the team's machine.
//
// SIX GROUPS
// ==========
//   d2s     `ResultsTable.d2s(double,int)` over every boundary it has, at nine precisions,
//           carrying each value's raw IEEE bits so the Python side gets the same double
//           rather than the same literal (#93's rule).
//   auto    the same values through a real one-column table, which is what exercises
//           `getValueAsString` -> `n()` -> `d2s` and the AUTO_FORMAT flag rather than the
//           formatter alone.
//   pin     the flag's own lifetime. `addValue` pins a column to `precision` only while
//           `counter<25` (`:214-216`) and `setValue` pins it with no such guard (`:587-588`)
//           -- so the same thirty values render three different ways depending on which
//           door they came through and which row was the first fractional one.
//   csv     `saveAs` and `open` on eight tables, recorded as the exact bytes. This is where
//           the CRLF, the header row, the row-number column and `quoteCommas` live.
//   spots   the committed 4144-byte file: opened, read, and written back. That it is a
//           **fixed point** of `open`-then-`saveAs` is the property the port's stage 2/3
//           contract rests on, and it is measured here rather than hoped for in Python.
//   edge    appended after the first run: three arms where a faithful-looking Python
//           transcription *raises* where ij1 answers. See the block above the group.
var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// Read before anything else resolves, per #89's first rule -- this reading cannot be
// taken twice in one JVM.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var DONT_SAVE_HEADERS_INIT = Prefs.dontSaveHeaders;
var DONT_SAVE_ROW_NUMBERS_INIT = Prefs.dontSaveRowNumbers;

var ResultsTable = Java.type("ij.measure.ResultsTable");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var Long_ = Java.type("java.lang.Long");
var System_ = Java.type("java.lang.System");
var File_ = Java.type("java.io.File");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var AMBIENT_PRECISION = Analyzer.getPrecision();

var REPO = System_.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/results-table.tsv";
var ENV = REPO + "/docs/wayfinder/results-table-env.tsv";
var SPOTS = REPO + "/docs/wayfinder/smfret-reference/hel1_spotf_spots.csv";
// Scratch lives in the JVM's temp directory and never reaches a committed file: only
// digests, lengths and escaped *contents* are recorded, so no path of this machine's can
// leak into the tsv (`tools/redaction_sweep.py`).
var TMP = System_.getProperty("java.io.tmpdir");

var COLUMNS = ["group", "name", "arg", "bits", "value"];
var rows = [];
function row(group, name, arg, bits, value) {
    rows.push([group, name, arg, bits, value].join("\t"));
}

function bitsOf(v) {
    var h = Long_.toHexString(Double_.doubleToRawLongBits(v));
    while (h.length < 16) h = "0" + h;
    return h;
}

// The exact bytes, escaped so that a CR is visible in a diff and a tsv cell survives them.
function escapeBytes(bytes) {
    var out = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xFF;
        if (b === 0x5C) out += "\\\\";
        else if (b === 0x0D) out += "\\r";
        else if (b === 0x0A) out += "\\n";
        else if (b === 0x09) out += "\\t";
        else if (b >= 0x20 && b < 0x7F) out += String.fromCharCode(b);
        else {
            var h = (b).toString(16);
            out += "\\x" + (h.length < 2 ? "0" + h : h);
        }
    }
    return out;
}

function md5(bytes) {
    var d = MessageDigest.getInstance("MD5").digest(bytes);
    var s = "";
    for (var i = 0; i < d.length; i++) {
        var h = (d[i] & 0xFF).toString(16);
        s += h.length < 2 ? "0" + h : h;
    }
    return s;
}

function readBytes(path) {
    return Files.readAllBytes(Paths.get(path));
}

// ------------------------------------------------------------------ group `d2s`
// Every value carries its bits, so a Python literal that rounds differently cannot
// silently stand in for the double ij1 measured.
var VALUES = [
    ["zero", 0.0],
    ["negzero", Double_.parseDouble("-0.0")],
    ["one", 1.0],
    ["negone", -1.0],
    ["x35", 35.0],                      // the spots file's first `x`
    ["y236", 236.0],                    // its first `y`
    ["snr21_325", 21.325],              // its first `snr`
    ["prom2_387", 2.387],               // its first `prominence`
    ["trailing1_87", 1.87],             // -> `1.870`, the trailing zero the file keeps
    ["half", 0.5],                      // HALF_UP's tie, and below 1 so also scientific
    ["neghalf", -0.5],
    ["onehalf", 1.5],
    ["twohalf", 2.5],                   // HALF_UP: 3. Python's f"{2.5:.0f}": 2
    ["threehalf", 3.5],
    ["p05", 0.05],
    ["p15", 0.15],                      // the shortest repr rounded up; exact value is below
    ["p25", 0.25],                      // exactly representable, a true tie
    ["p35", 0.35],
    ["p2_675", 2.675],                  // the textbook HALF_EVEN trap
    ["p1_0005", 1.0005],
    ["p2_5e_3", 0.0025],
    ["tiny1e_3", 0.001],
    ["tiny1e_4", 1e-4],
    ["tiny1e_5", 1e-5],
    ["tiny1e_10", 1e-10],
    ["negtiny1e_10", -1e-10],
    ["e9", 1e9],
    ["int31max", 2147483647.0],         // the last double `(int)` does not saturate
    ["int31over", 2147483648.0],
    ["e10", 1e10],
    ["nines12", 999999999999.0],        // the cutover is `>`, so this one is NOT scientific
    ["over12", 1000000000000.0],
    ["e13", 1e13],
    ["mantissa_carry", 999999999999.9], // rounds up through the cutover
    ["e300", 1e300],
    ["nan", Number.NaN],
    ["inf", Infinity],
    ["neginf", -Infinity],
    ["floatmax", Float_.MAX_VALUE],     // `:921`'s hard-coded "3.4e38"
    ["negfloatmax", -Float_.MAX_VALUE]  // and its negative, which that arm does not catch
];
var PLACES = [-9, -3, -1, 0, 1, 2, 3, 5, 9, 10];
for (var vi = 0; vi < VALUES.length; vi++) {
    for (var pi = 0; pi < PLACES.length; pi++) {
        var v = VALUES[vi][1], p = PLACES[pi];
        row("d2s", VALUES[vi][0], p, bitsOf(v), ResultsTable.d2s(v, p));
    }
}

// ------------------------------------------------------------------ group `auto`
// One value, one column, one table -- so what is measured is `getValueAsString`'s choice
// between AUTO_FORMAT and a pinned column, not the formatter on its own.
var AUTO_PRECISION = [-1, 0, 1, 3, 5, 9];
for (var vi2 = 0; vi2 < VALUES.length; vi2++) {
    for (var pi2 = 0; pi2 < AUTO_PRECISION.length; pi2++) {
        var av = VALUES[vi2][1], ap = AUTO_PRECISION[pi2];
        var rt = new ResultsTable();
        rt.setPrecision(ap);
        rt.incrementCounter();
        rt.addValue("v", av);
        row("auto", VALUES[vi2][0], ap, bitsOf(av), rt.getStringValue("v", 0));
    }
}

// ------------------------------------------------------------------ group `pin`
// Thirty rows, integral except one. `addValue`'s pin is guarded by `counter<25` and
// `setValue`'s is not, so the row the fraction lands on decides how the other 29 print.
function pinCase(name, door, fracRow) {
    var rt = new ResultsTable();
    rt.setPrecision(3);
    for (var i = 0; i < 30; i++) {
        var value = (i === fracRow) ? 1.5 : (i + 1) * 1.0;
        if (door === "add") {
            rt.incrementCounter();
            rt.addValue("v", value);
        } else {
            rt.setValue("v", i, value);
        }
    }
    for (var r = 0; r < 30; r++)
        row("pin", name, r, bitsOf(rt.getValueAsDouble(0, r)), rt.getStringValue(0, r));
}
pinCase("add.early", "add", 5);      // pins the column: every row gets three decimals
pinCase("add.late", "add", 26);      // counter is 27 at that point, so the pin never fires
pinCase("add.never", "add", -1);     // the control: all thirty integral
pinCase("set.late", "set", 26);      // the same row through the door with no guard

// ------------------------------------------------------------------ group `csv`
// `saveAs` decides its delimiter from the path suffix and `open` decides `showRowNumbers`
// from the path *containing* "Results" (`:1273`), so the file names are part of the
// measurement. Their directory is not recorded.
function saveCase(name, filename, build) {
    var rt = new ResultsTable();
    rt.setPrecision(3);
    build(rt);
    var path = TMP + File_.separator + filename;
    var f = new File_(path);
    if (f.exists()) f["delete"]();
    rt.saveAs(path);
    var bytes = readBytes(path);
    row("csv", name, "bytes", "", escapeBytes(bytes));
    row("csv", name, "len", "", bytes.length);
    row("csv", name, "md5", "", md5(bytes));
    row("csv", name, "headings", "", escapeBytes(String(rt.getColumnHeadings()).getBytes()));

    var back = ResultsTable.open(path);
    row("csv", name, "reopen.counter", "", back.getCounter());
    row("csv", name, "reopen.headings", "",
        escapeBytes(String(back.getColumnHeadings()).getBytes()));
    row("csv", name, "reopen.showRowNumbers", "", back.showRowNumbers());
    for (var r = 0; r < back.getCounter(); r++)
        row("csv", name, "reopen.row" + r, "",
            escapeBytes(String(back.getRowAsString(r)).getBytes()));
    f["delete"]();
}

saveCase("plain", "pyfiji_rt_plain.csv", function (rt) {
    // The spots file's own shape: one integral column and two fractional ones.
    var xs = [35, 138, 122], ys = [236, 137, 67];
    var snr = [21.325, 21.037, 19.359], prom = [2.387, 4.412, 2.887];
    for (var i = 0; i < 3; i++) {
        rt.incrementCounter();
        rt.addValue("x", xs[i]);
        rt.addValue("y", ys[i]);
        rt.addValue("snr", snr[i]);
        rt.addValue("prominence", prom[i]);
    }
});

saveCase("rownumbers", "pyfiji_rt_rownumbers.csv", function (rt) {
    for (var i = 0; i < 3; i++) {
        rt.incrementCounter();
        rt.addValue("a", i + 1);
        rt.addValue("b", (i + 1) / 4.0);
    }
    rt.showRowNumbers(true);
});

saveCase("rowindexes", "pyfiji_rt_rowindexes.csv", function (rt) {
    // `showRowIndexes` is `showRowNumbers` with `baseRowNumber` 0 (`:902-905`), the one
    // thing that moves the printed number off ij1's 1-based default.
    for (var i = 0; i < 3; i++) {
        rt.incrementCounter();
        rt.addValue("a", i + 1);
    }
    rt.showRowIndexes(true);
});

saveCase("labels", "pyfiji_rt_labels.csv", function (rt) {
    var names = ["first", "sec,ond", "third"];
    for (var i = 0; i < 3; i++) {
        rt.incrementCounter();
        rt.addLabel(names[i]);
        rt.addValue("a", i + 1);
    }
});

saveCase("strings", "pyfiji_rt_strings.csv", function (rt) {
    var text = ["plain", "with,comma", ""];
    for (var i = 0; i < 3; i++) {
        rt.incrementCounter();
        rt.addValue("a", i + 1);
        rt.addValue("s", text[i]);
    }
});

saveCase("tabs", "pyfiji_rt_tabs.xls", function (rt) {
    for (var i = 0; i < 3; i++) {
        rt.incrementCounter();
        rt.addValue("a", i + 1);
        rt.addValue("b", (i + 1) / 4.0);
    }
});

saveCase("titledResults", "pyfiji_rt_Results.csv", function (rt) {
    // The path contains "Results", so `open` turns row numbers ON for the table it
    // returns -- while the file itself has none, because this table was saved without.
    for (var i = 0; i < 3; i++) {
        rt.incrementCounter();
        rt.addValue("a", i + 1);
    }
});

saveCase("gaps", "pyfiji_rt_gaps.csv", function (rt) {
    // A column created on row 1 leaves row 0 at its allocation value, which is 0.0 and
    // not NaN unless `setNaNEmptyCells` said so. That zero is written like any other.
    rt.incrementCounter();
    rt.addValue("a", 1);
    rt.incrementCounter();
    rt.addValue("a", 2);
    rt.addValue("late", 7.25);
});

// ------------------------------------------------------------------ group `spots`
// The committed file, and whether ij1 itself reproduces it.
var spotsBytes = readBytes(SPOTS);
row("spots", "source", "len", "", spotsBytes.length);
row("spots", "source", "md5", "", md5(spotsBytes));

var spots = ResultsTable.open2(SPOTS);
row("spots", "open", "counter", "", spots.getCounter());
row("spots", "open", "lastColumn", "", spots.getLastColumn());
row("spots", "open", "showRowNumbers", "", spots.showRowNumbers());
row("spots", "open", "headings", "",
    escapeBytes(String(spots.getColumnHeadings()).getBytes()));
var COLS = ["x", "y", "snr", "prominence"];
var PROBE_ROWS = [0, 1, 8, 24, 25, 100, 197, 198];
for (var ci = 0; ci < COLS.length; ci++) {
    for (var ri2 = 0; ri2 < PROBE_ROWS.length; ri2++) {
        var rr = PROBE_ROWS[ri2];
        var val = spots.getValue(COLS[ci], rr);
        row("spots", "value." + COLS[ci], rr, bitsOf(val),
            spots.getStringValue(COLS[ci], rr));
    }
}

var resavePath = TMP + File_.separator + "pyfiji_rt_spots_resave.csv";
var resaveFile = new File_(resavePath);
if (resaveFile.exists()) resaveFile["delete"]();
spots.saveAs(resavePath);
var resaveBytes = readBytes(resavePath);
row("spots", "resave", "len", "", resaveBytes.length);
row("spots", "resave", "md5", "", md5(resaveBytes));
row("spots", "resave", "fixedPoint", "", md5(resaveBytes) === md5(spotsBytes));
resaveFile["delete"]();

// ------------------------------------------------------------------ group `edge`
// **Appended after the first run**, never inserted, so the 880 rows above come back
// byte-identical and `git diff --stat` shows only insertions (`measuring.md` §3).
//
// Three places where a faithful-looking Python transcription *raises* where ij1 answers,
// found by review rather than by the sweep. Each is absurd input reachable through a
// public promised name, and the point of measuring them is that the alternative is a
// paragraph asserting what Java does from memory:
//
//   * `1.0/Math.pow(10, decimalPlaces)` at `:924` overflows to Infinity and underflows to
//     a zero it then divides by. `10.0 ** 400` is an `OverflowError` in Python and
//     `1.0/0.0` a `ZeroDivisionError`.
//   * `(short)digits` at `:879` **wraps**, and `AUTO_FORMAT` is `Short.MIN_VALUE` -- so
//     one specific enormous request turns a fixed column automatic.
//   * `Tools.parseDouble` is `Double.parseDouble`, whose grammar takes a type suffix and a
//     hexadecimal literal and refuses four spellings `float()` accepts. Measured through
//     ij1's own method so the regex in `results_table.parse_double` is checked and not
//     merely cited.
var EDGE_PLACES = [10, 400, -400, 32768, -32768];
for (var ei2 = 0; ei2 < EDGE_PLACES.length; ei2++) {
    var ep = EDGE_PLACES[ei2];
    row("edge", "d2s1_25", ep, bitsOf(1.25), ResultsTable.d2s(1.25, ep));
    var ert = new ResultsTable();
    ert.setPrecision(3);
    ert.incrementCounter();
    ert.addValue("v", 1.25);
    ert.setDecimalPlaces(0, ep);
    row("edge", "setDecimalPlaces", ep, bitsOf(1.25), ert.getStringValue(0, 0));
}

var Tools = Java.type("ij.util.Tools");
// `"2.5 "` is the one that separates `String.trim()` from Python's
// `str.strip()`: trim removes characters <= U+0020 and a non-breaking space is not
// one, so Java refuses the whole spelling where `float()` would take it.
var PARSE = ["0x1.8p1f", "0x1.8p1", "1.5f", "1.5d", "1.5F", "1.5D", "0xAd", "0x10p0",
             "nan", "inf", "infinity", "1_000", "NaN", "Infinity", "-Infinity",
             " 2.5 ", "2.5 ", "", "+1.5", ".5", "5.", "1e3", "1E3"];
for (var pi3 = 0; pi3 < PARSE.length; pi3++) {
    // -1.0 is the "refused" sentinel here, chosen because no spelling below parses to it.
    var parsed = Tools.parseDouble(PARSE[pi3], -1.0);
    row("edge", "parseDouble", escapeBytes(String(PARSE[pi3]).getBytes()),
        bitsOf(parsed), parsed);
}

// ------------------------------------------------------------------ write
var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var i = 0; i < rows.length; i++) {
    w.write(rows[i] + "\n");
}
w.close();

var IJPREFS_SIZE_AFTER = IJPREFS_FIELD.get(null).size();
var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("lineSeparator", escapeBytes(String(System_.getProperty("line.separator")).getBytes()));
envRow("analyzer.precision", AMBIENT_PRECISION);
envRow("prefs.dontSaveHeaders", DONT_SAVE_HEADERS_INIT);
envRow("prefs.dontSaveRowNumbers", DONT_SAVE_ROW_NUMBERS_INIT);
envRow("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("values", VALUES.length);
envRow("places", PLACES.length);
envRow("rows", rows.length);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
}
we.close();

print("wrote " + rows.length + " rows to " + OUT);
print("prefs: ijPrefs " + IJPREFS_SIZE_BEFORE + " -> " + IJPREFS_SIZE_AFTER +
      " entries, so the run " + (IJPREFS_SIZE_AFTER > 0 ? "DID" : "did NOT") +
      " load this machine's preferences");
