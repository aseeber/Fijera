// What ij1 makes of `Analyze > Tools > Save XY Coordinates...`, measured by ij1 itself with
// no Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/xy_coordinates_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/xy_coordinates_reference.js
//   .venv/Scripts/python.exe tools/xy_coordinates_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. No Fiji, no window, no file opened: the *neither* bucket.
//
// Writes `docs/wayfinder/xy-coordinates-reference.tsv` and `-env.tsv`, which
// `tools/xy_coordinates_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/xy-coordinates-rows.md`
// ([#408](https://github.com/aseeber/PyFiji/issues/408)).
//
// THE CLASS HAS ONE DOOR AND THE CHOOSER IS INSIDE IT
// ===================================================
// `XYCoordinates.run(String)` is the only public method and both writing loops are inside
// it — `:102-140` inline and `:143-172` in a **private** `saveSelectionCoordinates`. So
// unlike `AVI_Writer`, whose `writeImage(imp, path, …)` is public and takes the path the
// chooser would have produced ([#410](https://github.com/aseeber/PyFiji/issues/410)), there
// is no seam below `new SaveDialog(…)` for an oracle to call. The row is driven whole.
//
// That is possible because `SaveDialog`'s constructor returns before it builds anything
// when `isMacro()` answers (`SaveDialog.java:28-29`, `:57-79`): it reads `Macro.getValue`
// under the dialog's own title first and then under the literal key `path`, and a `path=`
// that names a file hands back `Opener.getDir`/`getName` with no chooser. `GenericDialog`
// latches the same question in its constructor (`:120-121`) and `showDialog` then
// `dispose()`s instead of `setVisible(true)` (`:1509-1512`). Both questions are
// `Macro.getOptions()`, which is the **thread name** (`Macro.java:86-95`), so one renamed
// thread per case suppresses both.
//
// NOTHING PUTS A WINDOW ON THIS DESKTOP, AND THE GUARD IS A JOIN RATHER THAN A HOPE
// ================================================================================
// `java.awt.headless` is **not** available here and that is worth saying plainly, because
// `tools/line_graph_reference.js` sets it and this one cannot: `GenericDialog extends
// Dialog`, and `java.awt.Window.init` opens with `GraphicsEnvironment.checkHeadless()`, so
// a headless JVM throws out of `new GenericDialog("Save XY Coordinates")` at `:57` and the
// row is never measured at all.
//
// What replaces it is a bound. Every case runs on its own `Run$_…` thread and the driver
// `join`s it with a timeout; a thread still alive when the timeout expires is a thread
// sitting in a modal `setVisible(true)`, and the driver records `TIMEOUT`, flushes what it
// has and calls `Runtime.halt(1)` — which takes the window with it. Being wrong about the
// macro arm therefore costs twenty seconds of a dialog nobody is looking at instead of a
// session someone has to come and close. The thread also refuses to start the row at all
// unless `Macro.getOptions()` is non-null **and** contains `path=`, which is the reading
// stated as a precondition rather than assumed.
//
// `env.threads.timed.out` and `env.windows.open` are the two cells that say it held, and
// `--measure` refuses a non-zero in either.
//
// THE PROGRESS BAR IS MEASURED, NOT READ
// ======================================
// `IJ.showProgress` is `if (progressBar!=null) progressBar.show(…)` (`IJ.java:774-791`) and
// `IJ.progressBar` is a private static only `IJ.init` writes, so with no ImageJ instance
// every call is a no-op and the sequence would have had to be a source reading. It is not:
// the driver installs a `ij.gui.ProgressBar` subclass by reflection whose `show` overrides
// append to a list. That is the whole of what makes §4 of the rows doc a measurement —
// `:130`'s fraction is `(height-y)/height` over a `y` that ascends on one arm of the
// `invertY` checkbox and descends on the other.
//
// A `ProgressBar` is a `java.awt.Canvas` and is never added to anything, so `repaint()` on
// it reaches no peer.
//
// WHAT IS MEASURED
// ================
// One row per case in `-reference.tsv`. A case is a specimen, a selection, a value for
// `IJ.macroRunning` and an options string; what it records is the **file on disk** —
// length, md5, line count, first and last line — plus the Log, the selection the row left
// behind, the background value the dialog handed the loop, and the progress sequence.
//
// The path is never recorded. `tools/redaction_sweep.py` sweeps every tracked file for
// absolute user paths, and the `path=` key is one by construction, so the `options` column
// carries the string with the key removed and the file is named by its extension alone.
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var PolygonRoi = Java.type("ij.gui.PolygonRoi");
var Line = Java.type("ij.gui.Line");
var WindowManager = Java.type("ij.WindowManager");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var ResultsTable = Java.type("ij.measure.ResultsTable");
var ProgressBar = Java.type("ij.gui.ProgressBar");
var XYCoordinates = Java.type("ij.plugin.XYCoordinates");

var JThread = Java.type("java.lang.Thread");
var JRunnable = Java.type("java.lang.Runnable");
var JFile = Java.type("java.io.File");
var JString = Java.type("java.lang.String");
var JSystem = Java.type("java.lang.System");
var JFloat = Java.type("java.lang.Float");
var PrintStream = Java.type("java.io.PrintStream");
var ByteArrayOutputStream = Java.type("java.io.ByteArrayOutputStream");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var MessageDigest = Java.type("java.security.MessageDigest");
var Objects = Java.type("java.util.Objects");
var ArrayList = Java.type("java.util.ArrayList");

var REPO = new JFile(".").getAbsoluteFile().getParentFile();
var OUT_DIR = new JFile(REPO, "build/xy-coordinates-out");
var WAYFINDER = new JFile(REPO, "docs/wayfinder");
var TIMEOUT_MS = 20000;

// ---------------------------------------------------------------- small helpers

function md5(bytes) {
    var digest = MessageDigest.getInstance("MD5").digest(bytes);
    var hex = "";
    for (var i = 0; i < digest.length; i++)
        hex += (0x100 + (digest[i] & 0xff)).toString(16).substring(1);
    return hex;
}

function md5OfString(s) {
    return md5(new JString(s).getBytes("UTF-8"));
}

/** One TSV cell: tabs, CR and LF spelled, so a case is always one row. */
function cell(value) {
    if (value === null || value === undefined) return "<null>";
    var s = Objects.toString(value);
    if (s.length() === 0) return "<empty>";
    return s.replace(/\t/g, "\\t").replace(/\r/g, "\\r").replace(/\n/g, "\\n");
}

/** `Float.toString`, which is the printer `:118` reaches through `x+"\t"+…+v`. */
function floatString(f) {
    return Objects.toString(JFloat.valueOf(f));
}

// ---------------------------------------------------------------- the specimens
//
// Every specimen is a **recipe**, not a file: the same arithmetic is spelled in
// `tools/xy_coordinates_survey.py` and the two sides build their own pixels. That is
// #429's rule — a stroke landing one row down would otherwise read as a disagreement about
// the row — and `env.pixels.<name>` is the assertion that keeps it honest: the md5 of the
// specimen's own pixels, diffed before a single graded cell.

var SPECIMENS = {
    // 8-bit, one in eleven pixels equal to the corner's 0.
    g8: {kind: "8", w: 12, h: 9, slices: 1,
         value: function (x, y, z) { return (x * 7 + y * 13) % 11; }},
    // 16-bit over a range no byte holds.
    g16: {kind: "16", w: 10, h: 8, slices: 1,
          value: function (x, y, z) { return (x * 1013 + y * 7919) % 977; }},
    // 32-bit whose corner needs more than the four decimals the dialog shows.
    f32: {kind: "32", w: 9, h: 7, slices: 1,
          value: function (x, y, z) { return (x + 1) * 0.0123456789 + y * 0.25; }},
    // 32-bit with a NaN corner and a second NaN inside it.
    f32nan: {kind: "32", w: 7, h: 5, slices: 1,
             value: function (x, y, z) {
                 if ((x === 0 && y === 0) || (x === 3 && y === 2)) return NaN;
                 return x + y * 0.5;
             }},
    // RGB with a black corner.
    rgb: {kind: "rgb", w: 8, h: 6, slices: 1,
          value: function (x, y, z) {
              return [(x * 31) & 0xff, (y * 41) & 0xff, ((x + y) * 17) & 0xff];
          }},
    // RGB whose corner (3,3,3) and whose (2,1) pixel (9,0,0) are **different colours with
    // the same `getPixelValue`** — 1+1+1 and 3+0+0. §3 of the rows doc is this specimen.
    rgbdup: {kind: "rgb", w: 6, h: 4, slices: 1,
             value: function (x, y, z) {
                 if (x === 0 && y === 0) return [3, 3, 3];
                 if (x === 2 && y === 1) return [9, 0, 0];
                 return [(x * 20 + 40) & 0xff, (y * 30 + 50) & 0xff, ((x * y * 7) + 60) & 0xff];
             }},
    // Three slices, so the `z` column and the per-slice Log line are in reach.
    stk: {kind: "8", w: 6, h: 5, slices: 3,
          value: function (x, y, z) { return (x * 3 + y * 5 + z * 7) % 9; }},
    // **Twenty-five rows high**, and that is the whole of what it is for. `:130` calls
    // `IJ.showProgress` only when `y%10==0`, and `y` is the *image* row rather than the
    // loop counter — so every other specimen here, all under ten rows, calls it exactly
    // once. This one calls it three times, on rows the `invertY` checkbox walks in
    // opposite orders, which is what turns §4 into a measurement.
    tall: {kind: "8", w: 4, h: 25, slices: 1,
           value: function (x, y, z) { return (x * 3 + y) % 7; }}
};

function buildSpecimen(name) {
    var spec = SPECIMENS[name];
    var stack = new ImageStack(spec.w, spec.h);
    for (var z = 0; z < spec.slices; z++) {
        var ip;
        if (spec.kind === "8") ip = new ByteProcessor(spec.w, spec.h);
        else if (spec.kind === "16") ip = new ShortProcessor(spec.w, spec.h);
        else if (spec.kind === "32") ip = new FloatProcessor(spec.w, spec.h);
        else ip = new ColorProcessor(spec.w, spec.h);
        for (var y = 0; y < spec.h; y++) {
            for (var x = 0; x < spec.w; x++) {
                var v = spec.value(x, y, z);
                if (spec.kind === "rgb")
                    ip.set(x, y, (v[0] << 16) | (v[1] << 8) | v[2]);
                else if (spec.kind === "32")
                    ip.setf(x, y, v);
                else
                    ip.set(x, y, v | 0);
            }
        }
        stack.addSlice(null, ip);
    }
    var imp = new ImagePlus(name, stack);
    imp.setSlice(1);
    return imp;
}

/** The md5 `env.pixels.<name>` carries: every slice's pixels, in a fixed spelling. */
function specimenDigest(name) {
    var spec = SPECIMENS[name];
    var parts = [];
    for (var z = 0; z < spec.slices; z++)
        for (var y = 0; y < spec.h; y++)
            for (var x = 0; x < spec.w; x++) {
                var v = spec.value(x, y, z);
                if (spec.kind === "rgb") parts.push(v[0] + "," + v[1] + "," + v[2]);
                else if (spec.kind === "32")
                    parts.push(JFloat.floatToIntBits(v) & 0xffffffff);
                else parts.push(v | 0);
            }
    return md5OfString(parts.join(";"));
}

// ---------------------------------------------------------------- the selections

function makeRoi(kind) {
    if (kind === "-") return null;
    if (kind === "rect") return new Roi(3, 2, 5, 4);
    if (kind === "oval") return new OvalRoi(3, 2, 5, 4);
    if (kind === "poly")
        return new PolygonRoi(Java.to([2, 9, 6], "int[]"), Java.to([1, 3, 7], "int[]"),
                              3, Roi.POLYGON);
    if (kind === "line") return new Line(1, 1, 8, 6);
    throw "unknown roi " + kind;
}

/** How a selection is spelled in the `roi`/`roi.after` columns. */
function roiName(roi) {
    if (roi === null) return "<null>";
    var b = roi.getBounds();
    return roi.getTypeAsString() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;
}

// ---------------------------------------------------------------- the cases
//
// `macro` is `IJ.macroRunning`, the **private static field** `:27`'s `legacyMacro` reads —
// not `Macro.getOptions()`, which is the thread name every other reader in this file asks.
// `legacy`/`notlegacy` are the same specimen, the same selection and the same options
// string with only that field between them, and they are §2 of the rows doc.

var CASES = [
    {name: "plain",     specimen: "g8",     roi: "-",    macro: false, options: "",                  ext: ".txt"},
    {name: "invert",    specimen: "g8",     roi: "-",    macro: false, options: "invert",            ext: ".txt"},
    {name: "suppress",  specimen: "g8",     roi: "-",    macro: false, options: "suppress",          ext: ".txt"},
    {name: "bg3",       specimen: "g8",     roi: "-",    macro: false, options: "background=3",      ext: ".txt"},
    {name: "bgnone",    specimen: "g8",     roi: "-",    macro: false, options: "background=-1",     ext: ".txt"},
    {name: "g16",       specimen: "g16",    roi: "-",    macro: false, options: "",                  ext: ".txt"},
    {name: "f32",       specimen: "f32",    roi: "-",    macro: false, options: "",                  ext: ".txt"},
    {name: "f32typed",  specimen: "f32",    roi: "-",    macro: false, options: "background=0.0123", ext: ".txt"},
    {name: "f32typed2", specimen: "f32",    roi: "-",    macro: false, options: "background=0.01230", ext: ".txt"},
    {name: "f32inv",    specimen: "f32",    roi: "-",    macro: false, options: "invert",            ext: ".txt"},
    {name: "f32nan",    specimen: "f32nan", roi: "-",    macro: false, options: "",                  ext: ".txt"},
    {name: "rgb",       specimen: "rgb",    roi: "-",    macro: false, options: "",                  ext: ".txt"},
    {name: "rgbdup",    specimen: "rgbdup", roi: "-",    macro: false, options: "",                  ext: ".txt"},
    {name: "stack",     specimen: "stk",    roi: "-",    macro: false, options: "process",           ext: ".txt"},
    {name: "stack1",    specimen: "stk",    roi: "-",    macro: false, options: "",                  ext: ".txt"},
    {name: "stackinv",  specimen: "stk",    roi: "-",    macro: false, options: "process invert",    ext: ".txt"},
    {name: "tall",      specimen: "tall",   roi: "-",    macro: false, options: "",                  ext: ".txt"},
    {name: "tallinv",   specimen: "tall",   roi: "-",    macro: false, options: "invert",            ext: ".txt"},
    {name: "line",      specimen: "g8",     roi: "line", macro: false, options: "",                  ext: ".txt"},
    {name: "sel",       specimen: "g8",     roi: "rect", macro: false, options: "",                  ext: ".csv"},
    {name: "seltxt",    specimen: "g8",     roi: "rect", macro: false, options: "",                  ext: ".txt"},
    {name: "seloval",   specimen: "g8",     roi: "oval", macro: false, options: "",                  ext: ".csv"},
    {name: "selpoly",   specimen: "g8",     roi: "poly", macro: false, options: "",                  ext: ".csv"},
    {name: "selrgb",    specimen: "rgb",    roi: "rect", macro: false, options: "",                  ext: ".csv"},
    {name: "legacy",    specimen: "g8",     roi: "rect", macro: true,  options: "background=0",      ext: ".txt"},
    {name: "notlegacy", specimen: "g8",     roi: "rect", macro: false, options: "background=0",      ext: ".txt"}
];

// The float32 values `env.float.<bits>` records `Float.toString` for: the shape of the
// printer `:118` uses, sampled at the boundaries Java's form turns on (1e-3 and 1e7), at
// both infinities, at NaN and at the two extremes of the type, plus the values `f32` and
// `f32nan` actually write.
var FLOAT_EDGES = [0.0, -0.0, 1.0, -1.0, 0.1, 1.0 / 3.0, 0.001, 0.0009999999,
                   1.0e7, 9999999.0, 1.0e-5, 123456792.0, 2.5, 1.0e10, 1.0e-10];

// ---------------------------------------------------------------- the driver

var envRows = [];
function env(key, value) { envRows.push([key, cell(value)]); }

var progressCalls = new ArrayList();

/** `IJ.progressBar`, replaced by one that records instead of painting.
 *
 * **`Java.extend` overrides a name, not a signature**, so this one function receives all
 * three of `ProgressBar`'s `show` overloads and has to tell them apart by its second
 * argument: `false` or `undefined` for the two `double` forms, a *number* for the
 * `(int,int)` index pair. That pair is handed straight back to ij1 through `Java.super`,
 * which runs `(abs(current)+1)/abs(final)` (`ProgressBar.java:118-126`) and then calls
 * `show(progress)` — virtually, so it re-enters here with the fraction ij1 computed.
 *
 * The alternative was to compute that fraction in this file, which is a transcription
 * pretending to be a measurement. `ij1/ij.py:581-607` funnels the same two the same way, so
 * both sides end up recording one flat list of fractions and the index pair is not a second
 * spelling.
 *
 * `super` is never called on the `double` arms, so nothing repaints and the `Canvas` needs
 * no peer.
 */
var progressRecorder = null;

function installProgressBar() {
    progressRecorder = new (Java.extend(ProgressBar))(100, 20, {
        show: function (progress, second) {
            if (typeof second === "number") {
                Java.super(progressRecorder).show(progress, second);
                return;
            }
            // `Objects.toString(Double)` and not `"" + progress`: the second converts through
            // a *JavaScript* number and prints `1` where Java prints `1.0`.
            // `docs/agents/measuring.md` §3 paid for that once already.
            progressCalls.add(Objects.toString(java.lang.Double.valueOf(progress)));
        }
    });
    var field = java.lang.Class.forName("ij.IJ").getDeclaredField("progressBar");
    field.setAccessible(true);
    field.set(null, progressRecorder);
    return field;
}

/** `IJ.macroRunning`, the private static `:27` reads. #429's move, a different field. */
var macroRunningField = java.lang.Class.forName("ij.IJ").getDeclaredField("macroRunning");
macroRunningField.setAccessible(true);

function setMacroRunning(on) { macroRunningField.setBoolean(null, on); }

function runOneCase(spec) {
    var imp = buildSpecimen(spec.specimen);
    var roi = makeRoi(spec.roi);
    if (roi !== null) imp.setRoi(roi);
    var target = new JFile(OUT_DIR, spec.name + spec.ext);
    if (target.exists()) target["delete"]();
    var options = spec.options + (spec.options.length > 0 ? " " : "")
        + "path=[" + target.getAbsolutePath().replace(/\\/g, "/") + "]";

    progressCalls.clear();
    var captured = new ByteArrayOutputStream();
    var originalOut = JSystem.out;
    var result = {threw: null, background: null, started: false};

    var body = new (Java.extend(JRunnable))({
        run: function () {
            try {
                WindowManager.setTempCurrentImage(imp);
                Macro.setOptions(options);
                if (Macro.getOptions() === null || Macro.getOptions().indexOf("path=") < 0)
                    throw "GUARD: this thread has no path= in its macro options";
                result.background = imp.getProcessor().getPixelValue(0, 0);
                result.started = true;
                new XYCoordinates().run("");
            } catch (e) {
                result.threw = "" + e;
            } finally {
                Macro.setOptions(null);
                WindowManager.setTempCurrentImage(null);
            }
        }
    });

    setMacroRunning(spec.macro);
    var thread = new JThread(body, "Run$_xy_" + spec.name);
    JSystem.setOut(new PrintStream(captured, true, "UTF-8"));
    var timedOut = false;
    try {
        thread.start();
        thread.join(TIMEOUT_MS);
        timedOut = thread.isAlive();
    } finally {
        JSystem.setOut(originalOut);
        setMacroRunning(false);
    }

    var row = {
        "case": spec.name,
        specimen: spec.specimen,
        roi: roiName(roi),
        "macro.running": spec.macro,
        options: spec.options.length ? spec.options : "<empty>",
        ext: spec.ext
    };
    if (timedOut) {
        row.outcome = "TIMEOUT";
        return {row: row, timedOut: true};
    }
    row.outcome = result.threw === null ? (result.started ? "OK" : "NOTRUN") : "THREW";
    row.threw = result.threw;
    row["corner"] = result.background === null ? null : floatString(result.background);
    row.log = captured.toString("UTF-8");
    row["roi.after"] = roiName(imp.getRoi());
    row.progress = progressCalls.toString();
    if (target.exists()) {
        var bytes = Files.readAllBytes(Paths.get(target.getAbsolutePath()));
        var text = new JString(bytes, "UTF-8");
        var lines = ("" + text).split(/\r\n|\n|\r/);
        while (lines.length > 0 && lines[lines.length - 1] === "") lines.pop();
        row.bytes = bytes.length;
        row.md5 = md5(bytes);
        row.lines = lines.length;
        row.first = lines.length > 0 ? lines[0] : "";
        row.last = lines.length > 0 ? lines[lines.length - 1] : "";
    } else {
        row.bytes = -1;
        row.md5 = "<null>";
        row.lines = -1;
        row.first = "<null>";
        row.last = "<null>";
    }
    return {row: row, timedOut: false};
}

// ---------------------------------------------------------------- run

OUT_DIR.mkdirs();

env("ij.version", IJ.getVersion());
env("ij.instance", IJ.getInstance());
env("ij.headless", java.awt.GraphicsEnvironment.isHeadless());
env("ij.is.macro.default", IJ.isMacro());
env("line.separator", JSystem.getProperty("line.separator"));
env("file.encoding", JSystem.getProperty("file.encoding"));
env("prefs.dont.save.row.numbers", Prefs.dontSaveRowNumbers);
env("prefs.use.jfilechooser", Prefs.useJFileChooser);
env("prefs.weighted.color", Prefs.weightedColor);
env("results.default.extension", Prefs.defaultResultsExtension());

var specimenNames = Object.keys(SPECIMENS).sort();
for (var s = 0; s < specimenNames.length; s++)
    env("pixels." + specimenNames[s], specimenDigest(specimenNames[s]));

function hexBits(bits) {
    return ("0000000" + (bits >>> 0).toString(16)).slice(-8);
}

for (var f = 0; f < FLOAT_EDGES.length; f++) {
    var asFloat = Java.to([FLOAT_EDGES[f]], "float[]")[0];
    env("float." + hexBits(JFloat.floatToIntBits(asFloat)), floatString(asFloat));
}
var EDGE_BITS = [0x7fc00000, 0x7f800000, 0xff800000, 0x00000001, 0x007fffff, 0x00800000,
                 0x7f7fffff, 0x33d6bf95, 0x4b000000];
for (var b = 0; b < EDGE_BITS.length; b++)
    env("float." + hexBits(EDGE_BITS[b]),
        floatString(JFloat.intBitsToFloat(EDGE_BITS[b] | 0)));

installProgressBar();

var COLUMNS = ["case", "specimen", "roi", "macro.running", "options", "ext", "outcome",
               "threw", "corner", "bytes", "md5", "lines", "first", "last", "log",
               "roi.after", "progress"];

var rows = [];
var timedOut = 0;
for (var c = 0; c < CASES.length; c++) {
    var outcome = runOneCase(CASES[c]);
    rows.push(outcome.row);
    if (outcome.timedOut) {
        timedOut++;
        break;
    }
}

env("threads.timed.out", timedOut);
//: **`windows.open` counts *showing* windows, not constructed ones**, and the distinction
//: is the whole guard. `GenericDialog` is a `java.awt.Dialog`, so every full-door case
//: constructs one and `dispose()`s it inside `showDialog` (`:1509-1512`);
//: `Window.getWindows()` keeps a disposed window until it is collected, so the raw count is
//: the number of dialogs this run built and says nothing about what was on screen.
//: `isShowing()` is what says that, and `--measure` refuses a non-zero.
var showing = 0;
var allWindows = java.awt.Window.getWindows();
for (var w = 0; w < allWindows.length; w++)
    if (allWindows[w].isShowing()) showing++;
env("windows.open", showing);
env("windows.constructed", allWindows.length);
env("frames.up", java.awt.Frame.getFrames().length);
env("cases", CASES.length);
env("rows", rows.length);

function write(file, text) {
    var w = new OutputStreamWriter(new FileOutputStream(file), "UTF-8");
    w.write(text);
    w.flush();
    w.close();
}

var lines = [COLUMNS.join("\t")];
for (var r = 0; r < rows.length; r++) {
    var out = [];
    for (var k = 0; k < COLUMNS.length; k++)
        out.push(cell(rows[r][COLUMNS[k]]));
    lines.push(out.join("\t"));
}
write(new JFile(WAYFINDER, "xy-coordinates-reference.tsv"), lines.join("\n") + "\n");

var envLines = ["key\tvalue"];
for (var e = 0; e < envRows.length; e++)
    envLines.push(envRows[e][0] + "\t" + envRows[e][1]);
write(new JFile(WAYFINDER, "xy-coordinates-env.tsv"), envLines.join("\n") + "\n");

JSystem.out.println("xy_coordinates_reference: " + rows.length + " row(s), "
    + timedOut + " timed out, " + showing + " window(s) showing");
if (timedOut > 0) {
    JSystem.out.flush();
    java.lang.Runtime.getRuntime().halt(1);
}
