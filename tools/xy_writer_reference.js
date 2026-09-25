// What ij1 makes of `File > Save As > XY Coordinates...`, measured by ij1 itself with no
// Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/xy_writer_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/xy_writer_reference.js
//   .venv/Scripts/python.exe tools/xy_writer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. No Fiji, no window, no file opened: the *neither* bucket.
//
// Writes `docs/wayfinder/xy-writer-reference.tsv` and `-env.tsv`, which
// `tools/xy_writer_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/xy-writer-rows.md`
// ([#450](https://github.com/aseeber/PyFiji/issues/450)).
//
// THE SPECIMEN IS A CALIBRATION AND A SELECTION, AND NOT A SINGLE PIXEL
// =====================================================================
// `XYWriter.saveXYCoordinates` reads three things off the image and **none of them is a
// pixel**: `getRoi()` at `:29`, `getTitle()` at `:32` for the chooser's default name, and
// `getCalibration()` at `:46`. So every case here shares one 16x12 `ByteProcessor` left at
// zero, and what varies is the calibration and the selection. `env.pixels.*` — the assertion
// every other reference in this tree opens with — has nothing to assert and is replaced by
// `env.roi.<kind>`, which records the selection ij1 built from each recipe so the mirrored
// recipe on the Python side can be diffed before a single graded cell.
//
// THE CHOOSER IS DRIVEN, NOT AVOIDED
// ==================================
// `:32`'s `new SaveDialog("Save Coordinates as Text...", imp.getTitle(), ".txt")` is the
// first statement of the method a click cannot do, and `SaveDialog`'s constructor returns
// before it builds anything when `isMacro()` answers (`SaveDialog.java:28-29`, `:57-79`): it
// reads `Macro.getValue` under the dialog's own title first and then under the literal key
// `path`, and a `path=` naming a file hands back `Opener.getDir`/`getName` with no chooser.
// `Macro.getOptions()` is the **thread name** (`Macro.java:86-95`), so one renamed thread per
// case suppresses it. There is no `GenericDialog` anywhere in this class, which is the
// difference from `xy_coordinates_reference.js` one submenu over: this row asks nothing.
//
// `java.awt.headless` is still not set, for that file's reason — it is unavailable on this
// desktop — and what replaces it is a bound rather than a hope. Every case runs on its own
// `Run$_` thread joined with a timeout; a survivor is a thread sitting in a modal
// `setVisible(true)`, and the driver records `TIMEOUT`, flushes what it has and calls
// `Runtime.halt(1)`, which takes the window with it. `env.threads.timed.out` and
// `env.windows.open` are the two cells that say it held, and `--measure` refuses a non-zero
// in either.
//
// WHAT IS MEASURED
// ================
// One row per case. A case is a calibration and a selection; what it records is the **file on
// disk** — length, md5, line count, first line, last line and the whole body escaped onto one
// cell — plus the two predicates the class forks on, `roi.subPixelResolution()` at `:48` and
// `cal.scaled()` at `:54`.
//
// The body is recorded whole and not only digested because these files are a handful of lines
// and md5 alone cannot say *where* a disagreement is; the separator is visible in it, which
// is the one thing the digest hides and the one thing `System.getProperty("line.separator")`
// at `:47` decides.
//
// The path is never recorded. `tools/redaction_sweep.py` sweeps every tracked file for
// absolute user paths and the `path=` key is one by construction, so the file is named by its
// case alone and the options column is not written at all.
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var PolygonRoi = Java.type("ij.gui.PolygonRoi");
var PointRoi = Java.type("ij.gui.PointRoi");
var Line = Java.type("ij.gui.Line");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Calibration = Java.type("ij.measure.Calibration");
var XYWriter = Java.type("ij.plugin.filter.XYWriter");

var JThread = Java.type("java.lang.Thread");
var JRunnable = Java.type("java.lang.Runnable");
var JFile = Java.type("java.io.File");
var JString = Java.type("java.lang.String");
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
var OUT_DIR = new JFile(REPO, "build/xy-writer-out");
var WAYFINDER = new JFile(REPO, "docs/wayfinder");
var TIMEOUT_MS = 20000;

var WIDTH = 16;
var HEIGHT = 12;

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

/** `Double.toString`, and never `"" + d` — the second converts through a *JavaScript*
 *  number and prints `1` where Java prints `1.0`. `docs/agents/measuring.md` §3 paid for
 *  that once already. */
function doubleString(d) {
    return Objects.toString(java.lang.Double.valueOf(d));
}

// ---------------------------------------------------------------- the calibrations
//
// Mirrored, not shared: `tools/xy_writer_survey.py` spells the same four recipes and builds
// its own `Calibration`. `env.cal.<name>` is the assertion that the two agree, diffed by
// `cal_check` before a single graded cell — #429's rule, one field further out because this
// row reads no pixels at all.

var CALIBRATIONS = {
    // The default, and the only one of the four `scaled()` answers false for.
    raw: {pw: 1.0, ph: 1.0, unit: null},
    // Anisotropic, so a transcription that swapped pixelWidth and pixelHeight is visible in
    // the file rather than only in the second column.
    um: {pw: 0.25, ph: 0.5, unit: "micron"},
    // **A unit and nothing else.** `Calibration.scaled():92-94` tests the unit as well as the
    // three pixel sizes, so this one is `scaled()` with both multipliers at 1.0 — the integer
    // arm therefore prints `IJ.d2s(x*1.0,4)` and the file is the plain-integer file with four
    // zeros glued to every number.
    unitonly: {pw: 1.0, ph: 1.0, unit: "mm"},
    // A repeating fraction, so `IJ.d2s(...,4)` has to round rather than pad.
    third: {pw: 1.0 / 3.0, ph: 1.0 / 3.0, unit: "inch"}
};

function applyCalibration(imp, name) {
    var spec = CALIBRATIONS[name];
    var cal = new Calibration(imp);
    cal.pixelWidth = spec.pw;
    cal.pixelHeight = spec.ph;
    if (spec.unit !== null)
        cal.setUnit(spec.unit);
    imp.setCalibration(cal);
    return cal;
}

/** How a calibration is spelled in `env.cal.<name>`: the two multipliers this class reads,
 *  the unit `scaled()` tests, and `scaled()`'s own answer. */
function calDescription(name) {
    var imp = new ImagePlus("cal", new ByteProcessor(WIDTH, HEIGHT));
    var cal = applyCalibration(imp, name);
    return doubleString(cal.pixelWidth) + ";" + doubleString(cal.pixelHeight) + ";"
        + cal.getUnit() + ";" + cal.scaled();
}

// ---------------------------------------------------------------- the selections
//
// Eleven recipes, and the set is chosen around one predicate: `:48` forks on
// `roi.subPixelResolution()`, which is `return subPixel` in `Roi.java:2367-2369` and the
// literal `return true` in `Line.java:654-657` and `PointRoi.java:614-617`. So `line` and
// `point` are built from **integer** coordinates and still take the float arm, and `rectint`
// is the control: the same four corners as `rect`, built through the double constructor,
// which sets `subPixel` at `Roi.java:186`.

function makeRoi(kind) {
    if (kind === "-") return null;
    if (kind === "rect") return new Roi(3, 2, 7, 5);
    if (kind === "rectint") return new Roi(3.0, 2.0, 7.0, 5.0);
    if (kind === "rectf") return new Roi(3.25, 2.5, 7.5, 5.25);
    if (kind === "oval") return new OvalRoi(3, 2, 9, 7);
    if (kind === "ovalf") return new OvalRoi(3.25, 2.5, 9.0, 7.0);
    if (kind === "poly")
        return new PolygonRoi(Java.to([2, 11, 6], "int[]"), Java.to([1, 3, 9], "int[]"),
                              3, Roi.POLYGON);
    if (kind === "polyf")
        return new PolygonRoi(Java.to([2.5, 11.25, 6.75], "float[]"),
                              Java.to([1.5, 3.25, 9.5], "float[]"), 3, Roi.POLYGON);
    if (kind === "line") return new Line(1, 1, 12, 9);
    if (kind === "linef") return new Line(1.5, 1.25, 12.75, 9.5);
    if (kind === "polyline")
        return new PolygonRoi(Java.to([1, 7, 13], "int[]"), Java.to([2, 8, 4], "int[]"),
                              3, Roi.POLYLINE);
    if (kind === "point") return new PointRoi(4, 3);
    throw "unknown roi " + kind;
}

/** How a selection is spelled in `env.roi.<kind>` and in the `roi` column: the type, the
 *  integer box, and the answer to `:48`'s predicate. */
function roiDescription(roi) {
    if (roi === null) return "<null>";
    var b = roi.getBounds();
    var parts = [roi.getTypeAsString(), b.x + "," + b.y + "," + b.width + "," + b.height,
                 roi.subPixelResolution()];
    return parts.join(";");
}

// THE TWO ACCESSORS ARE MEASURED BESIDE THE FILE, NOT ONLY THROUGH IT
// ===================================================================
// `:49` and `:53` are the only two statements of this class that ask the selection for
// anything, and between them they reach **eight implementations across four classes** —
// `Roi`, `OvalRoi`, `PolygonRoi` and `Line` each define one or both of the two methods. Any
// one case reaches exactly one of the eight, and the twenty-four cases below reach **seven**:
// `Line.getPolygon` is unreachable through this row at all, because a `Line` answers `:48`
// with a literal `true` and never arrives at `:53`.
//
// So `env.poly.<kind>` and `env.fpoly.<kind>` record both accessors for **every** selection,
// including the arm no file reaches. That is what makes this reference grade `ij1/roi.py`'s
// outline surface rather than only this row: eleven selections times two accessors covers the
// whole of what `Roi.getPolygon` and `Roi.getFloatPolygon` answer in the pinned tree, minus
// the composite and text families ADR 0007 declines.

/** `java.awt.Polygon` as `x,y;x,y;…` — ints, so no formatter is involved. */
function polygonString(p) {
    var parts = [];
    for (var i = 0; i < p.npoints; i++)
        parts.push(p.xpoints[i] + "," + p.ypoints[i]);
    return parts.join(";");
}

/** `ij.process.FloatPolygon` as `x,y;x,y;…`, each through `Float.toString` — the spelling
 *  `ij1/image_plus.py:java_float_string` reproduces, and never `"" + f`, which converts
 *  through a JavaScript number and prints `1` where Java prints `1.0`. */
function floatPolygonString(p) {
    var parts = [];
    for (var i = 0; i < p.npoints; i++)
        parts.push(Objects.toString(java.lang.Float.valueOf(p.xpoints[i])) + ","
                   + Objects.toString(java.lang.Float.valueOf(p.ypoints[i])));
    return parts.join(";");
}

// ---------------------------------------------------------------- the cases
//
// The first eleven are one calibration and every selection, which is the table the headline
// finding is read off: `rect` and `rectint` are the same four corners and different files.
// The rest re-run four representative selections under the three calibrations that are
// `scaled()`.

var CASES = [
    {name: "rect", cal: "raw", roi: "rect"},
    {name: "rectint", cal: "raw", roi: "rectint"},
    {name: "rectf", cal: "raw", roi: "rectf"},
    {name: "oval", cal: "raw", roi: "oval"},
    {name: "ovalf", cal: "raw", roi: "ovalf"},
    {name: "poly", cal: "raw", roi: "poly"},
    {name: "polyf", cal: "raw", roi: "polyf"},
    {name: "line", cal: "raw", roi: "line"},
    {name: "linef", cal: "raw", roi: "linef"},
    {name: "polyline", cal: "raw", roi: "polyline"},
    {name: "point", cal: "raw", roi: "point"},
    {name: "noroi", cal: "raw", roi: "-"},
    {name: "umrect", cal: "um", roi: "rect"},
    {name: "umoval", cal: "um", roi: "oval"},
    {name: "umpoly", cal: "um", roi: "poly"},
    {name: "umline", cal: "um", roi: "line"},
    {name: "umrectf", cal: "um", roi: "rectf"},
    {name: "umlinef", cal: "um", roi: "linef"},
    {name: "unitrect", cal: "unitonly", roi: "rect"},
    {name: "unitoval", cal: "unitonly", roi: "oval"},
    {name: "unitpoly", cal: "unitonly", roi: "poly"},
    {name: "unitline", cal: "unitonly", roi: "line"},
    {name: "thirdrect", cal: "third", roi: "rect"},
    {name: "thirdline", cal: "third", roi: "line"}
];

// The `IJ.d2s(n,4)` calls `env.d2s.<n>` records, sampled where Java's `DecimalFormat` and
// Python's `format` can part company: an exact tie at the fifth decimal, a value whose
// shortest decimal spelling is a tie and whose binary value is not, a negative zero, and the
// products the four calibrations actually make. `:51` and `:57` are the only two callers in
// this class and both pass 4.
var D2S_SAMPLES = [0.0, -0.0, 1.0, 3.0, 0.00005, 0.000049999999999999996, 2.00005, 2.00015,
                   -2.00005, 0.25, 0.75, 1.0 / 3.0, 2.0 / 3.0, 12.0 / 3.0, 3.25, 6.5,
                   1234.56785, 0.12345];

// ---------------------------------------------------------------- the driver

var envRows = [];
function env(key, value) { envRows.push([key, cell(value)]); }

function runOneCase(spec) {
    var imp = new ImagePlus(spec.name, new ByteProcessor(WIDTH, HEIGHT));
    applyCalibration(imp, spec.cal);
    var roi = makeRoi(spec.roi);
    if (roi !== null) imp.setRoi(roi);
    var target = new JFile(OUT_DIR, spec.name + ".txt");
    if (target.exists()) target["delete"]();
    var options = "path=[" + target.getAbsolutePath().replace(/\\/g, "/") + "]";

    var captured = new ByteArrayOutputStream();
    var originalOut = JSystem.out;
    var result = {threw: null, message: null, started: false};

    var body = new (Java.extend(JRunnable))({
        run: function () {
            try {
                Macro.setOptions(options);
                if (Macro.getOptions() === null || Macro.getOptions().indexOf("path=") < 0)
                    throw "GUARD: this thread has no path= in its macro options";
                result.started = true;
                new XYWriter().saveXYCoordinates(imp);
            } catch (e) {
                result.threw = "" + e;
                // The **message** beside the full spelling, because the class is the one
                // cell no port can match: `:31`'s `IllegalArgumentException` has no Python
                // counterpart and `ij1/binary_processor.py:241` fixes the translation as
                // `ValueError`. So `message` is graded and `threw` is recorded.
                result.message = (e !== null && typeof e.getMessage === "function")
                    ? "" + e.getMessage() : ("" + e);
            } finally {
                Macro.setOptions(null);
            }
        }
    });

    var thread = new JThread(body, "Run$_xyw_" + spec.name);
    JSystem.setOut(new PrintStream(captured, true, "UTF-8"));
    var timedOut = false;
    try {
        thread.start();
        thread.join(TIMEOUT_MS);
        timedOut = thread.isAlive();
    } finally {
        JSystem.setOut(originalOut);
    }

    var row = {"case": spec.name, cal: spec.cal, roi: spec.roi};
    if (timedOut) {
        row.outcome = "TIMEOUT";
        return {row: row, timedOut: true};
    }
    row.outcome = result.threw === null ? (result.started ? "OK" : "NOTRUN") : "THREW";
    row.threw = result.threw;
    row.message = result.message;
    // The two predicates the class forks on, asked of the same objects the run used.
    row.subpixel = roi === null ? "<null>" : "" + roi.subPixelResolution();
    row.scaled = "" + imp.getCalibration().scaled();
    row.log = captured.toString("UTF-8");
    if (target.exists()) {
        var bytes = Files.readAllBytes(Paths.get(target.getAbsolutePath()));
        var text = "" + new JString(bytes, "UTF-8");
        var lines = text.split(/\r\n|\n|\r/);
        while (lines.length > 0 && lines[lines.length - 1] === "") lines.pop();
        row.bytes = bytes.length;
        row.md5 = md5(bytes);
        row.lines = lines.length;
        row.first = lines.length > 0 ? lines[0] : "";
        row.last = lines.length > 0 ? lines[lines.length - 1] : "";
        row.body = text;
    } else {
        row.bytes = -1;
        row.md5 = "<null>";
        row.lines = -1;
        row.first = "<null>";
        row.last = "<null>";
        row.body = "<null>";
    }
    return {row: row, timedOut: false};
}

// ---------------------------------------------------------------- run

OUT_DIR.mkdirs();

env("ij.version", IJ.getVersion());
env("ij.instance", IJ.getInstance());
env("ij.headless", java.awt.GraphicsEnvironment.isHeadless());
env("line.separator", JSystem.getProperty("line.separator"));
env("file.encoding", JSystem.getProperty("file.encoding"));
env("prefs.use.jfilechooser", Prefs.useJFileChooser);

var calNames = Object.keys(CALIBRATIONS).sort();
for (var c = 0; c < calNames.length; c++)
    env("cal." + calNames[c], calDescription(calNames[c]));

var roiKinds = ["rect", "rectint", "rectf", "oval", "ovalf", "poly", "polyf", "line",
                "linef", "polyline", "point"];
for (var k = 0; k < roiKinds.length; k++) {
    var probe = makeRoi(roiKinds[k]);
    env("roi." + roiKinds[k], roiDescription(probe));
    env("poly." + roiKinds[k], polygonString(probe.getPolygon()));
    env("fpoly." + roiKinds[k], floatPolygonString(probe.getFloatPolygon()));
}

for (var d = 0; d < D2S_SAMPLES.length; d++)
    env("d2s." + doubleString(D2S_SAMPLES[d]), IJ.d2s(D2S_SAMPLES[d], 4));

var COLUMNS = ["case", "cal", "roi", "outcome", "threw", "message", "subpixel", "scaled",
               "bytes", "md5", "lines", "first", "last", "body", "log"];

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
//: **`windows.open` counts *showing* windows, not constructed ones.** Nothing in this class
//: constructs a `java.awt.Window` at all — `SaveDialog` returns from its constructor before
//: it builds one and there is no `GenericDialog` on either side of it — so the raw count is
//: expected to be zero here where `xy-coordinates-env.tsv`'s is twelve-ish and churns with
//: the collector. `isShowing()` is what `--measure` refuses a non-zero in.
var showing = 0;
var allWindows = java.awt.Window.getWindows();
for (var w = 0; w < allWindows.length; w++)
    if (allWindows[w].isShowing()) showing++;
env("windows.open", showing);
env("frames.up", java.awt.Frame.getFrames().length);
env("cases", CASES.length);
env("rows", rows.length);

function write(file, text) {
    var writer = new OutputStreamWriter(new FileOutputStream(file), "UTF-8");
    writer.write(text);
    writer.flush();
    writer.close();
}

var lines = [COLUMNS.join("\t")];
for (var r = 0; r < rows.length; r++) {
    var out = [];
    for (var j = 0; j < COLUMNS.length; j++)
        out.push(cell(rows[r][COLUMNS[j]]));
    lines.push(out.join("\t"));
}
write(new JFile(WAYFINDER, "xy-writer-reference.tsv"), lines.join("\n") + "\n");

var envLines = ["key\tvalue"];
for (var e = 0; e < envRows.length; e++)
    envLines.push(envRows[e][0] + "\t" + envRows[e][1]);
write(new JFile(WAYFINDER, "xy-writer-env.tsv"), envLines.join("\n") + "\n");

JSystem.out.println("xy_writer_reference: " + rows.length + " row(s), "
    + timedOut + " timed out, " + showing + " window(s) showing");
if (timedOut > 0) {
    JSystem.out.flush();
    java.lang.Runtime.getRuntime().halt(1);
}
