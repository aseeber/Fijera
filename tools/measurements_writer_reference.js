// What ij1 makes of `File > Save As > Results...`, measured by ij1 itself with no Fiji
// running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/measurements_writer_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/measurements_writer_reference.js
//   .venv/Scripts/python.exe tools/measurements_writer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. No Fiji, no window, no file opened: the *neither* bucket.
//
// Writes `docs/wayfinder/measurements-writer-reference.tsv` and `-env.tsv`, which
// `tools/measurements_writer_survey.py --compare` diffs PyFiji against cell by cell. Findings
// in `docs/wayfinder/measurements-writer-rows.md`
// ([#373](https://github.com/aseeber/PyFiji/issues/373)).
//
// A CASE IS A TABLE, A DOOR AND A BASENAME, AND THE DOOR IS THE POINT
// ===================================================================
//
// `MeasurementsWriter.save` has three arms and they end at **two** writers:
// `ResultsTable.saveAndRename` on `:20` and `:35`, `ResultsTable.save` on `:44`. Those two
// differ by one field — `renameWhenSaving` — whose only effect is `title = new
// File(path).getName()` at `ResultsTable.java:1391`. It changes no byte of the file. So a
// reference that graded only the file could not see the fork at all, which is #430's lesson
// read forward: **if a class takes an object and writes bytes, record the object too.**
//
// Every case therefore records the table *after* the call as well as the file: `title2`,
// `delim2`, `rownums2`, `quote2`, `size2` and `headings2`. The last is the one that earns its
// place twice over — `getColumnHeadings` re-renders with whatever `delimiter` currently is,
// so a save that threw is visible in the table's own headings and not only in a file that is
// not there.
//
// REFLECTION, AND WHY IT IS THE INSTRUMENT RATHER THAN A SHORTCUT
// ===============================================================
//
// `title`, `delimiter`, `quoteCommas`, `saveColumnHeaders`, `precision` and
// `renameWhenSaving` are all `private` in `ij.measure.ResultsTable` (`:57-70`) and `title`
// has **no setter at all**: `show(String)` writes it at `:1070` and needs a `TextWindow`, and
// `saveAs` writes it at `:1391`. So the one specimen this row's headline finding is about —
// a table called something other than `"Results"` — cannot be built through ij1's public API
// without putting a window on somebody's screen, which is the one thing this instrument is
// built not to do.
//
// `Field.setAccessible(true)` is how it is built instead. #338 reached a package-private
// *method* this way and #432 a package-private *field*; this is the same axis on a private
// one, and it is what makes a window-gated behaviour measurable headlessly. `env.reflect.*`
// records every field the run opened, so the reading is declared rather than assumed.
//
// `java.awt.headless` is still not set, for `xy_writer_reference.js`'s reason — it is
// unavailable on this desktop — and what replaces it is a bound rather than a hope. Every
// call runs on its own `Run$_` thread joined with a timeout; a survivor is a thread sitting
// in a modal `setVisible(true)`, and the driver records `TIMEOUT`, flushes what it has and
// calls `Runtime.halt(1)`, which takes the window with it. `env.threads.timed.out` and
// `env.windows.open` are the two cells that say it held, and `--measure` refuses a non-zero
// in either.
//
// The path is never recorded. `tools/redaction_sweep.py` sweeps every tracked file for
// absolute user paths and `IJ.error`'s message here is one by construction — ij1 writes
// `"Error saving results:\n   " + e.getMessage()` and the exception's message is the absolute
// path it could not open. So each case records the **first line** of that message and the
// exception's **simple class name**, and nothing else from either.
var IJ = Java.type("ij.IJ");
var Prefs = Java.type("ij.Prefs");
var Macro = Java.type("ij.Macro");
var WindowManager = Java.type("ij.WindowManager");
var ResultsTable = Java.type("ij.measure.ResultsTable");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var MeasurementsWriter = Java.type("ij.plugin.MeasurementsWriter");

var JThread = Java.type("java.lang.Thread");
var JRunnable = Java.type("java.lang.Runnable");
var JFile = Java.type("java.io.File");
var JSystem = Java.type("java.lang.System");
var PrintStream = Java.type("java.io.PrintStream");
var ByteArrayOutputStream = Java.type("java.io.ByteArrayOutputStream");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var MessageDigest = Java.type("java.security.MessageDigest");
var Objects = Java.type("java.util.Objects");

var REPO = new JFile(".").getAbsoluteFile().getParentFile();
var OUT_DIR = new JFile(REPO, "build/measurements-writer-out");
var WAYFINDER = new JFile(REPO, "docs/wayfinder");
var TIMEOUT_MS = 20000;

// ---------------------------------------------------------------- reflection

//: The six private fields this run opens, in the order `env.reflect.*` records them. Read
//: rather than guessed: `title` has no setter, and the other five have no getter that is not
//: also a side effect (`getColumnHeadings` renders with `delimiter`, `getTitle` *writes*
//: `title` when the table is the accumulator — `:1577-1578`).
var FIELD_NAMES = ["title", "delimiter", "quoteCommas", "saveColumnHeaders", "precision",
                   "renameWhenSaving"];
var FIELDS = {};
for (var f = 0; f < FIELD_NAMES.length; f++) {
    var fld = ResultsTable.class.getDeclaredField(FIELD_NAMES[f]);
    fld.setAccessible(true);
    FIELDS[FIELD_NAMES[f]] = fld;
}

function peek(rt, name) {
    return FIELDS[name].get(rt);
}

function poke(rt, name, value) {
    FIELDS[name].set(rt, value);
}

// ---------------------------------------------------------------- small helpers

function md5(bytes) {
    var digest = MessageDigest.getInstance("MD5").digest(bytes);
    var hex = "";
    for (var i = 0; i < digest.length; i++)
        hex += (0x100 + (digest[i] & 0xff)).toString(16).substring(1);
    return hex;
}

/** One TSV cell: tabs, CR and LF spelled, so a case is always one row. */
function cell(value) {
    if (value === null || value === undefined) return "<null>";
    var s = Objects.toString(value);
    if (s.length() === 0) return "<empty>";
    return s.replace(/\t/g, "\\t").replace(/\r/g, "\\r").replace(/\n/g, "\\n");
}

/** The first line of a message, which is the only part of ij1's that carries no path. */
function firstLine(message) {
    if (message === null || message === undefined) return null;
    var s = Objects.toString(message);
    var nl = s.indexOf("\n");
    return nl < 0 ? s : s.substring(0, nl);
}

// ---------------------------------------------------------------- the tables
//
// Mirrored, not shared: `tools/measurements_writer_survey.py` spells the same recipes against
// `ij1/results_table.py`. `env.table.<recipe>` is the assertion that the two agree, diffed by
// `mirror_check` before a single graded cell — a reference that graded only the write would
// report a table built one column over as a disagreement about the writer.
//
// The set is chosen around **what `saveAs` reads**: `emptyTable` needs both an empty table and
// a table with headings and no rows; `saveColumnHeaders`, `showRowNumbers` and
// `Prefs.dontSaveRowNumbers` are three separate suppressions of the same header; `quoteCommas`
// and the label's `,`→`;` substitution are two different things the delimiter switches on; and
// `titled`/`results` are the two sides of `saveAndRename`'s `:1353` guard.

var RECIPES = ["empty", "cols", "two", "rownums", "noheads", "label", "string", "nan",
               "wide", "titled", "results"];

function makeTable(kind) {
    var rt = new ResultsTable();
    var i;
    if (kind === "empty")
        return rt;
    if (kind === "cols") {
        rt.incrementCounter();
        rt.addValue("Area", 1.0);
        rt.deleteRow(0);
        return rt;
    }
    if (kind === "label") {
        rt.incrementCounter();
        rt.addLabel("Label", "a,b");
        rt.addValue("V", 1.0);
        return rt;
    }
    if (kind === "string") {
        rt.incrementCounter();
        rt.addValue("Name", "x,y");
        rt.addValue("V", 2.0);
        return rt;
    }
    if (kind === "nan") {
        rt.incrementCounter();
        rt.addValue("Area", NaN);
        rt.addValue("Mean", 1.0);
        rt.incrementCounter();
        rt.addValue("Area", 5.0);
        rt.addValue("Mean", NaN);
        return rt;
    }
    if (kind === "wide") {
        rt.setPrecision(6);
        for (i = 0; i < 3; i++) {
            rt.incrementCounter();
            rt.addValue("Area", 1.0 / (i + 7));
            rt.addValue("Mean", 1000000.0 + i);
        }
        return rt;
    }
    // `two` and the three that are `two` plus one statement.
    for (i = 0; i < 2; i++) {
        rt.incrementCounter();
        rt.addValue("Area", 10.0 + i);
        rt.addValue("Mean", 1.0 / (i + 3));
    }
    if (kind === "rownums") rt.showRowNumbers(true);
    if (kind === "noheads") rt.saveColumnHeaders(false);
    // `poke` and not a setter, because there is none — see the header.
    if (kind === "titled") poke(rt, "title", "My Data");
    if (kind === "results") poke(rt, "title", "Results");
    return rt;
}

/** Everything about a table that a writer can read, in one cell. */
function tableDescription(rt) {
    var rows = [];
    for (var i = 0; i < rt.size(); i++)
        rows.push(rt.getRowAsString(i));
    return ["size=" + rt.size(),
            "last=" + rt.getLastColumn(),
            "title=" + peek(rt, "title"),
            "delim=" + cell(peek(rt, "delimiter")),
            "rn=" + rt.showRowNumbers(),
            "heads=" + peek(rt, "saveColumnHeaders"),
            "prec=" + peek(rt, "precision"),
            "quote=" + peek(rt, "quoteCommas"),
            "hdr=" + cell(rt.getColumnHeadings()),
            "rows=" + cell(rows.join("|"))].join(" ");
}

// ---------------------------------------------------------------- the cases
//
// `door` is which of the three writers this row reaches is called:
//
//   save    ResultsTable.save(path)          `MeasurementsWriter.java:44`, the third arm
//   rename  ResultsTable.saveAndRename(path) `TextPanel.java:1028`, the first and second
//   saveas  ResultsTable.saveAs(path)        the method both of the above wrap
//   writer  MeasurementsWriter.save(path)    the row itself, over the accumulator
//
// `saveas` is here because `save` is *only* a `try`/`catch` around it and the catch's second
// statement is the finding of §3 — `delimiter = '\t'` at `:1346`, which `saveAs` alone never
// reaches when it throws.

var CASES = [
    // The bytes: every recipe through the arm a click takes, at both delimiters.
    {name: "empty", table: "empty", door: "save", fname: "out.csv"},
    {name: "cols", table: "cols", door: "save", fname: "out.csv"},
    {name: "two", table: "two", door: "save", fname: "out.csv"},
    {name: "two-txt", table: "two", door: "save", fname: "out.txt"},
    {name: "rownums", table: "rownums", door: "save", fname: "out.csv"},
    {name: "rownums-txt", table: "rownums", door: "save", fname: "out.txt"},
    {name: "noheads", table: "noheads", door: "save", fname: "out.csv"},
    {name: "noheads-txt", table: "noheads", door: "save", fname: "out.txt"},
    {name: "label", table: "label", door: "save", fname: "out.csv"},
    {name: "label-txt", table: "label", door: "save", fname: "out.txt"},
    {name: "string", table: "string", door: "save", fname: "out.csv"},
    {name: "string-txt", table: "string", door: "save", fname: "out.txt"},
    {name: "nan", table: "nan", door: "save", fname: "out.csv"},
    {name: "nan-txt", table: "nan", door: "save", fname: "out.txt"},
    {name: "wide", table: "wide", door: "save", fname: "out.csv"},
    {name: "wide-txt", table: "wide", door: "save", fname: "out.txt"},
    {name: "titled", table: "titled", door: "save", fname: "out.csv"},
    {name: "results", table: "results", door: "save", fname: "out.csv"},
    // The rename, which is the fork: same table, same path, the other writer.
    {name: "rename-titled", table: "titled", door: "rename", fname: "out.csv"},
    {name: "rename-titled-txt", table: "titled", door: "rename", fname: "out.txt"},
    {name: "rename-results", table: "results", door: "rename", fname: "out.csv"},
    {name: "rename-plain", table: "two", door: "rename", fname: "out.csv"},
    // The catch, which is the other one-field difference.
    {name: "saveas", table: "two", door: "saveas", fname: "out.csv"},
    {name: "saveas-bad", table: "two", door: "saveas", fname: "missing/out.csv"},
    {name: "save-bad", table: "two", door: "save", fname: "missing/out.csv"},
    {name: "rename-bad", table: "titled", door: "rename", fname: "missing/out.csv"},
    // The extension, read off the path and nothing else.
    {name: "upper", table: "two", door: "save", fname: "out.CSV"},
    {name: "noext", table: "two", door: "save", fname: "out"},
    {name: "tsvext", table: "two", door: "save", fname: "out.tsv"},
    // The row itself, over the accumulator `Analyzer` owns.
    {name: "writer", table: "two", door: "writer", fname: "out.txt"},
    {name: "writer-csv", table: "two", door: "writer", fname: "out.csv"},
    {name: "writer-empty", table: "empty", door: "writer", fname: "out.txt"},
    {name: "writer-cols", table: "cols", door: "writer", fname: "out.csv"},
    {name: "writer-titled", table: "titled", door: "writer", fname: "out.csv"},
    {name: "writer-bad", table: "two", door: "writer", fname: "missing/out.csv"}
];

// ---------------------------------------------------------------- the driver

/** One call, on its own thread, with the clock on it. */
function driveOnce(rt, door, path, label) {
    var result = {started: false, returned: null, threw: null, errhead: null, log: ""};
    var captured = new ByteArrayOutputStream();
    var originalOut = JSystem.out;

    var body = new (Java.extend(JRunnable))({
        run: function () {
            try {
                result.started = true;
                if (door === "save")
                    result.returned = rt.save(path);
                else if (door === "rename")
                    result.returned = rt.saveAndRename(path);
                else if (door === "saveas")
                    rt.saveAs(path);
                else if (door === "writer") {
                    Analyzer.setResultsTable(rt);
                    result.returned = new MeasurementsWriter().save(path);
                } else
                    throw "GUARD: unknown door " + door;
            } catch (e) {
                // The **class** and the **first line**, and nothing else. `"" + e` and
                // `e.getMessage()` both carry the absolute path ij1 could not open, which
                // `tools/redaction_sweep.py` sweeps every tracked file for.
                result.threw = (e !== null && typeof e.getClass === "function")
                    ? "" + e.getClass().getSimpleName() : "" + e;
            }
        }
    });

    var thread = new JThread(body, "Run$_mw_" + label);
    JSystem.setOut(new PrintStream(captured, true, "UTF-8"));
    try {
        thread.start();
        thread.join(TIMEOUT_MS);
        result.timedOut = thread.isAlive();
    } finally {
        JSystem.setOut(originalOut);
    }
    // Read once and last: `getErrorMessage` **clears** the slot as it reads
    // (`IJ.java:868-872`), so a second reader would find nothing and record agreement.
    result.errhead = firstLine(IJ.getErrorMessage());
    result.log = captured.toString("UTF-8");
    return result;
}

/** The file as `[bytes, md5, text]`, or the absent triple. */
function readBlob(target) {
    if (!target.exists()) return [-1, "<null>", "<null>"];
    var bytes = Files.readAllBytes(Paths.get(target.getAbsolutePath()));
    return [bytes.length, md5(bytes), new java.lang.String(bytes, "UTF-8")];
}

function runOneCase(spec) {
    var rt = makeTable(spec.table);
    var target = new JFile(OUT_DIR, spec.fname);
    if (target.exists()) target["delete"]();
    // `missing/` is never created: `save-bad` and its neighbours are about the throw.

    var row = {"case": spec.name, table: spec.table, door: spec.door, fname: spec.fname};
    var call = driveOnce(rt, spec.door, target.getAbsolutePath(), spec.name);
    if (call.timedOut) {
        row.outcome = "TIMEOUT";
        return {row: row, timedOut: true};
    }
    row.outcome = call.threw === null ? (call.started ? "OK" : "NOTRUN") : "THREW";
    row.returned = call.returned === null ? "<absent>" : "" + call.returned;
    row.threw = call.threw;
    row.errhead = call.errhead;

    var blob = readBlob(target);
    row.bytes = blob[0];
    row.md5 = blob[1];
    row.text = blob[2];

    // The subject, after. Every one of these is read off the **field** rather than off a
    // getter: `getTitle` writes `title` when the table is the accumulator (`:1577-1578`), so
    // asking the question would answer it.
    row.title2 = peek(rt, "title");
    row.delim2 = peek(rt, "delimiter");
    row.rownums2 = rt.showRowNumbers();
    row.quote2 = peek(rt, "quoteCommas");
    row.size2 = rt.size();
    row.headings2 = rt.getColumnHeadings();
    row.log = call.log;
    return {row: row, timedOut: false};
}

// ---------------------------------------------------------------- run

OUT_DIR.mkdirs();

var envRows = [];
function env(key, value) {
    envRows.push([key, value === null || value === undefined ? "<null>"
                        : cell(Objects.toString(value))]);
}

env("ij.version", IJ.getVersion());
env("ij.instance", IJ.getInstance());
env("ij.headless", java.awt.GraphicsEnvironment.isHeadless());
env("file.encoding", JSystem.getProperty("file.encoding"));
env("line.separator", JSystem.getProperty("line.separator"));
env("prefs.use.jfilechooser", Prefs.useJFileChooser);
//: Both are read by `saveAs` and neither is loaded from a file here — nothing in this run
//: calls `Prefs.load`, so these are 1.54p's compiled-in defaults and not this install's.
//: `ij1/prefs.py` answers from the same defaults, which is a claim `--compare` checks rather
//: than one this comment asserts.
env("prefs.dont.save.row.numbers", Prefs.dontSaveRowNumbers);
env("prefs.dont.save.headers", Prefs.dontSaveHeaders);
//: `:39`'s third argument. Recorded because the refusal sentence names it and because a
//: future `SaveDialog` would default the filename's extension to it.
env("prefs.default.results.extension", Prefs.defaultResultsExtension());
//: The three window tests `save` makes before it reaches the chooser, all three false on a
//: JVM with no Fiji on it — which is the state `measurements_writer.save` is transcribed
//: against and the reason its two window arms have no reachable body.
env("front.window", WindowManager.getFrontWindow());
env("is.results.window", IJ.isResultsWindow());
env("frame.results", WindowManager.getFrame("Results"));

for (var r = 0; r < FIELD_NAMES.length; r++)
    env("reflect." + FIELD_NAMES[r], FIELDS[FIELD_NAMES[r]].isAccessible());

for (var t = 0; t < RECIPES.length; t++)
    env("table." + RECIPES[t], tableDescription(makeTable(RECIPES[t])));

var COLUMNS = ["case", "table", "door", "fname", "outcome", "returned", "threw", "errhead",
               "bytes", "md5", "text",
               "title2", "delim2", "rownums2", "quote2", "size2", "headings2", "log"];

var rows = [];
var timedOut = 0;
for (var i = 0; i < CASES.length; i++) {
    var outcome = runOneCase(CASES[i]);
    rows.push(outcome.row);
    if (outcome.timedOut) {
        timedOut++;
        break;
    }
}

env("threads.timed.out", timedOut);
//: **`windows.open` counts *showing* windows, not constructed ones.** Nothing on any path
//: this run takes constructs a `java.awt.Window`: `IJ.error` with `IJ.getInstance()` null
//: prints and returns, and `SaveDialog` is never reached because every case hands the writer
//: a path. `isShowing()` is what `--measure` refuses a non-zero in.
var showing = 0;
var allWindows = java.awt.Window.getWindows();
for (var w = 0; w < allWindows.length; w++)
    if (allWindows[w].isShowing()) showing++;
env("windows.open", showing);
env("frames.up", java.awt.Frame.getFrames().length);
env("macro.options", Macro.getOptions());
env("cases", CASES.length);
env("rows", rows.length);

function write(file, text) {
    var writer = new OutputStreamWriter(new FileOutputStream(file), "UTF-8");
    writer.write(text);
    writer.flush();
    writer.close();
}

var lines = [COLUMNS.join("\t")];
for (var q = 0; q < rows.length; q++) {
    var out = [];
    for (var j = 0; j < COLUMNS.length; j++)
        out.push(cell(rows[q][COLUMNS[j]]));
    lines.push(out.join("\t"));
}
write(new JFile(WAYFINDER, "measurements-writer-reference.tsv"), lines.join("\n") + "\n");

var envLines = ["key\tvalue"];
for (var e = 0; e < envRows.length; e++)
    envLines.push(envRows[e][0] + "\t" + envRows[e][1]);
write(new JFile(WAYFINDER, "measurements-writer-env.tsv"), envLines.join("\n") + "\n");

JSystem.out.println("measurements_writer_reference: " + rows.length + " row(s), "
    + timedOut + " timed out, " + showing + " window(s) showing");
if (timedOut > 0) {
    JSystem.out.flush();
    java.lang.Runtime.getRuntime().halt(1);
}
