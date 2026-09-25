// What ij1 makes of `Image > Stacks > Tools  > Reduce...`, measured by ij1 itself with no
// Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/stack_reducer_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/stack_reducer_reference.js
//   .venv/Scripts/python.exe tools/stack_reducer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. No Fiji, no window, no file opened: the *neither* bucket.
//
// Writes `docs/wayfinder/stack-reducer-reference.tsv` and `-env.tsv`, which
// `tools/stack_reducer_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/stack-reducer-rows.md`
// ([#390](https://github.com/aseeber/PyFiji/issues/390)).
//
// THREE DOORS, AND THE ROW IS THE THIRD
// =====================================
// `reduceStack(ImagePlus,int)` (`:56-72`) and `reduceHyperstack(ImagePlus,int,boolean)`
// (`:74-103`) are **public** and take everything the dialog would have produced, so they are
// driven straight. `run(String)` (`:14-34`) is the row: it reaches `showDialog`, which builds
// a `GenericDialog`, and driving it is what makes the click measurable rather than read.
//
// `GenericDialog` latches `Macro.getOptions()` in its constructor (`:120-121`) and
// `showDialog` then `dispose()`s instead of `setVisible(true)` (`:1509-1512`), and
// `Macro.getOptions()` is the **thread name** (`Macro.java:86-95`) -- so one renamed thread
// per case suppresses the chooser. The two keys are `Macro.trimKey`'s, which takes the first
// word before a space or a colon and lowercases it (`Macro.java:159-168`): `Reduction
// Factor:` is `reduction` and `Reduce in Z-Dimension` is `reduce`.
//
// NOTHING PUTS A WINDOW ON THIS DESKTOP, AND THE GUARD IS A JOIN RATHER THAN A HOPE
// ================================================================================
// `java.awt.headless` is **not** available here: `GenericDialog extends Dialog` and
// `java.awt.Window.init` opens with `GraphicsEnvironment.checkHeadless()`, so a headless JVM
// throws out of `new GenericDialog("Reduce Size")` at `:44` and the row is never measured at
// all. #408 paid for that reading; this file inherits it.
//
// What replaces it is a bound. Every case runs on its own `Run$_…` thread and the driver
// `join`s it with a timeout; a thread still alive when the timeout expires is a thread
// sitting in a modal `setVisible(true)`, and the driver records `TIMEOUT`, flushes what it
// has and calls `Runtime.halt(1)` -- which takes the window with it. `env.threads.timed.out`
// and `env.windows.open` are the two cells that say it held, and `--measure` refuses a
// non-zero in either.
//
// **`windows.open` counts *showing* windows, not constructed ones**, and the constructed
// count is not a cell here. A `GenericDialog` is a `java.awt.Window` and a disposed one stays
// in `Window.getWindows()` until it is **collected**, so that number is the collector's and
// not the row's: two runs of this script one edit apart answered 12 and then 6 over the same
// twelve dialogs. `isShowing()` is the question the guard asks.
//
// WHY THERE IS NO `reduction=0` CASE, AND IT IS A FINDING RATHER THAN AN OMISSION
// ==============================================================================
// `:50` is `factor = (int) gd.getNextNumber()` with no validation, and the two methods do
// **opposite** things with a zero. `reduceHyperstack` divides by it at `:83`/`:84` and raises
// `java.lang.ArithmeticException: / by zero`, which is measured here -- the `hzt.f0z` and
// `hzt.f0t` cases. `reduceStack`'s `:61` is `for (int i=1; i<=n; i+=factor)`, which with a
// zero step is an unbounded loop appending a slice per turn, and an oracle cannot bound it:
// the thread would survive the join, the driver would `halt(1)` and the whole table would be
// thrown away. So the `reduceStack` half is a **reading** -- stated in §5 of the rows doc with
// its citation and labelled as one -- and only the half that terminates is a measurement.
//
// THE PROGRESS BAR IS MEASURED, NOT READ
// ======================================
// `IJ.showProgress` is `if (progressBar!=null) progressBar.show(…)` (`IJ.java:774-791`) and
// `IJ.progressBar` is a private static only `IJ.init` writes, so with no ImageJ instance
// every call is a no-op and the sequence would have had to be a source reading. It is not:
// the driver installs a `ij.gui.ProgressBar` subclass by reflection whose `show` overrides
// append to a list -- #408's move, and §1 of the rows doc is what it buys.
//
// **`Java.extend` overrides a name, not a signature**, so one function receives all three of
// `ProgressBar`'s `show` overloads and tells them apart by its second argument: a *number* is
// the `(int,int)` index pair, which is handed back through `Java.super` so ij1's own
// `(abs(current)+1)/abs(final)` (`ProgressBar.java:118-126`) runs and re-enters here with the
// fraction ij1 computed. A `ProgressBar` is a `java.awt.Canvas` and is never added to
// anything, so `repaint()` on it reaches no peer.
//
// WHAT IS MEASURED
// ================
// One row per case. A case is a door, a specimen, a reduction factor, an axis and -- for the
// row -- a macro options string. What it records is the image the call left behind: the stack
// size, the CZT triple, the slice labels, one probe per output slice, an md5 of every plane,
// the whole calibration, `Calibration.scaled()`, the title, the current slice, the Log and the
// sequence of `IJ.showProgress` fractions. Plus `factor.after`, the `private static int` at
// `:11` read back by reflection, which is the only thing a click leaves behind after the image
// is closed.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
// is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var CompositeImage = Java.type("ij.CompositeImage");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var WindowManager = Java.type("ij.WindowManager");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var ProgressBar = Java.type("ij.gui.ProgressBar");
var StackReducer = Java.type("ij.plugin.StackReducer");

var JThread = Java.type("java.lang.Thread");
var JRunnable = Java.type("java.lang.Runnable");
var JFile = Java.type("java.io.File");
var JString = Java.type("java.lang.String");
var JSystem = Java.type("java.lang.System");
var JDouble = Java.type("java.lang.Double");
var PrintStream = Java.type("java.io.PrintStream");
var ByteArrayOutputStream = Java.type("java.io.ByteArrayOutputStream");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var MessageDigest = Java.type("java.security.MessageDigest");
var Objects = Java.type("java.util.Objects");
var ArrayList = Java.type("java.util.ArrayList");

var REPO = new JFile(JSystem.getProperty("user.dir"));
var WAYFINDER = new JFile(REPO, "docs/wayfinder");
var TIMEOUT_MS = 20000;

// ---------------------------------------------------------------- small helpers

function md5OfString(s) {
    var digest = MessageDigest.getInstance("MD5").digest(new JString(s).getBytes("UTF-8"));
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

/** `Double.toString`, which is how every number in this table is spelled.
 *
 * `Objects.toString(Double)` and not `"" + x`: the second converts through a *JavaScript*
 * number and prints `1` where Java prints `1.0`. `docs/agents/measuring.md` §3 paid for that
 * once already.
 */
function doubleString(x) {
    return Objects.toString(JDouble.valueOf(x));
}

// ---------------------------------------------------------------- the specimens
//
// Every specimen is a **recipe**, not a file: the same arithmetic is spelled in
// `tools/stack_reducer_survey.py` and the two sides build their own pixels. That is #429's
// rule -- a plane landing one slice over would otherwise read as a disagreement about the
// reducer -- and `env.pixels.<name>` is the assertion that keeps it honest, diffed before a
// single graded cell.
//
// **Every recipe's `(0,0)` pixel is a function of the flat slice index alone**, and that is
// deliberate: the `probes` column is one `(0,0)` per output slice, so it reads back as the
// list of source slices the reduction kept. A reducer that dropped the wrong ones would say
// so in a cell a human can read rather than in an md5.

var SPECIMENS = {
    // Seven slices, so `factor=2` leaves a remainder and `factor=7` leaves one slice.
    s8: {kind: "8", w: 5, h: 4, c: 1, z: 7, t: 1},
    // 16-bit over a range no byte holds, six slices so `factor=2` and `factor=3` both divide.
    s16: {kind: "16", w: 4, h: 3, c: 1, z: 6, t: 1},
    f32: {kind: "32", w: 4, h: 3, c: 1, z: 5, t: 1},
    srgb: {kind: "rgb", w: 4, h: 3, c: 1, z: 4, t: 1},
    // Spatially calibrated, so `:71`'s `if (cal.scaled()) cal.pixelDepth *= factor` fires.
    cal8: {kind: "8", w: 5, h: 4, c: 1, z: 6, t: 1,
           cal: {pw: 0.5, ph: 0.5, pd: 2.0, unit: "micron"}},
    // **Calibrated in time and in nothing else**, and §2 of the rows doc is this one specimen:
    // `Calibration.scaled()` (`Calibration.java:92-94`) tests the three pixel sizes and the
    // spatial unit and never looks at `frameInterval`, so this image is a movie with a frame
    // interval and `scaled()` answers false.
    tcal8: {kind: "8", w: 5, h: 4, c: 1, z: 1, t: 6, cal: {fi: 0.5, tu: "sec"}},
    // One slice: `run:20`'s `size==1` refusal.
    one8: {kind: "8", w: 5, h: 4, c: 1, z: 1, t: 1},
    // Hyperstack with depth and no frames -- `showDialog:41-42` forces `reduceSlices`.
    hz: {kind: "8", w: 5, h: 4, c: 2, z: 5, t: 1},
    // Hyperstack with frames and no depth -- neither arm of `:39-42` fires, so the field
    // keeps its `false` and the reduction is in T.
    ht: {kind: "8", w: 5, h: 4, c: 2, z: 1, t: 5},
    // Both axes above one, so `showDialog:39-40` shows the checkbox.
    hzt: {kind: "8", w: 5, h: 4, c: 2, z: 3, t: 4},
    hzt16: {kind: "16", w: 4, h: 3, c: 3, z: 4, t: 3},
    // Both axes above one **and both calibrated**, which is the pair §2 turns on: the same
    // specimen reduced in Z and in T, one boolean apart, and only one of the two arms moves a
    // calibration number.
    hcal: {kind: "8", w: 5, h: 4, c: 2, z: 3, t: 4,
           cal: {pw: 0.5, ph: 0.5, pd: 2.0, unit: "micron", fi: 0.5, tu: "sec"}},
    // `nChannels==size && isComposite()` -- `run:20`'s second refusal.
    hcomp: {kind: "8", w: 5, h: 4, c: 3, z: 1, t: 1, composite: true}
};

var SPECIMEN_ORDER = ["s8", "s16", "f32", "srgb", "cal8", "tcal8", "one8",
                      "hz", "ht", "hzt", "hzt16", "hcal", "hcomp"];

/** One pixel of one plane, keyed by the **flat** slice index so `(0,0)` names the slice. */
function valueAt(kind, x, y, idx) {
    if (kind === "8") return (x * 3 + y * 5 + idx * 17) % 251;
    if (kind === "16") return (x * 7 + y * 11 + idx * 1009) % 4001;
    if (kind === "32") return x * 0.25 + y * 0.5 + idx * 3.5;
    return [(x * 31 + idx * 5) & 0xff, (y * 41 + idx * 9) & 0xff,
            ((x + y) * 17 + idx * 13) & 0xff];
}

function planeCount(spec) { return spec.c * spec.z * spec.t; }

function buildSpecimen(name) {
    var spec = SPECIMENS[name];
    var stack = new ImageStack(spec.w, spec.h);
    var n = planeCount(spec);
    for (var idx = 0; idx < n; idx++) {
        var ip;
        if (spec.kind === "8") ip = new ByteProcessor(spec.w, spec.h);
        else if (spec.kind === "16") ip = new ShortProcessor(spec.w, spec.h);
        else if (spec.kind === "32") ip = new FloatProcessor(spec.w, spec.h);
        else ip = new ColorProcessor(spec.w, spec.h);
        for (var y = 0; y < spec.h; y++) {
            for (var x = 0; x < spec.w; x++) {
                var v = valueAt(spec.kind, x, y, idx);
                if (spec.kind === "rgb") ip.set(x, y, (v[0] << 16) | (v[1] << 8) | v[2]);
                else if (spec.kind === "32") ip.setf(x, y, v);
                else ip.set(x, y, v | 0);
            }
        }
        // The labels are real so that a surviving slice's label is a reading rather than an
        // absence: `reduceStack:63` and `reduceHyperstack:94` both carry `getSliceLabel(i)`
        // across, and `probes` and `labels` then say the same thing two ways.
        stack.addSlice("src-" + (idx + 1), ip);
    }
    var imp = new ImagePlus(name, stack);
    imp.setDimensions(spec.c, spec.z, spec.t);
    if (spec.cal) {
        var cal = imp.getCalibration();
        if (spec.cal.pw !== undefined) cal.pixelWidth = spec.cal.pw;
        if (spec.cal.ph !== undefined) cal.pixelHeight = spec.cal.ph;
        if (spec.cal.pd !== undefined) cal.pixelDepth = spec.cal.pd;
        if (spec.cal.unit !== undefined) cal.setUnit(spec.cal.unit);
        if (spec.cal.fi !== undefined) cal.frameInterval = spec.cal.fi;
        if (spec.cal.tu !== undefined) cal.setTimeUnit(spec.cal.tu);
    }
    if (spec.composite) imp = new CompositeImage(imp, CompositeImage.COMPOSITE);
    imp.setSlice(1);
    return imp;
}

/** The md5 `env.pixels.<name>` carries: every plane's values, in a fixed spelling. */
function specimenDigest(name) {
    var spec = SPECIMENS[name];
    var parts = [];
    var n = planeCount(spec);
    for (var idx = 0; idx < n; idx++)
        for (var y = 0; y < spec.h; y++)
            for (var x = 0; x < spec.w; x++)
                parts.push(valueSpelling(spec.kind, valueAt(spec.kind, x, y, idx)));
    return md5OfString(parts.join(";"));
}

/** One value, spelled so two languages can agree on the string without agreeing on bytes. */
function valueSpelling(kind, v) {
    if (kind === "rgb") return v[0] + "," + v[1] + "," + v[2];
    if (kind === "32") return doubleString(v);
    return "" + (v | 0);
}

// ---------------------------------------------------------------- reading an image back

/** `probes` -- one `(0,0)` per output slice, in slice order.
 *
 * Every recipe makes `(0,0)` a function of the flat slice index alone, so this column is the
 * list of source slices the reduction kept, in the order it kept them.
 */
function probesOf(imp) {
    var stack = imp.getStack();
    var out = [];
    for (var i = 1; i <= stack.size(); i++) {
        var ip = stack.getProcessor(i);
        var v;
        if (imp.getBitDepth() === 24) v = ip.get(0, 0) & 0xffffff;
        else if (imp.getBitDepth() === 32) v = doubleString(ip.getPixelValue(0, 0));
        else v = ip.get(0, 0);
        out.push(i + "=" + v);
    }
    return out.join(" ");
}

/** `pixels` -- an md5 over every plane the image now holds, in slice order. */
function pixelsOf(imp) {
    var stack = imp.getStack();
    var bits = imp.getBitDepth();
    var parts = [];
    for (var i = 1; i <= stack.size(); i++) {
        var ip = stack.getProcessor(i);
        for (var y = 0; y < ip.getHeight(); y++)
            for (var x = 0; x < ip.getWidth(); x++) {
                if (bits === 24) parts.push("" + (ip.get(x, y) & 0xffffff));
                else if (bits === 32) parts.push(doubleString(ip.getPixelValue(x, y)));
                else parts.push("" + ip.get(x, y));
            }
    }
    return md5OfString(parts.join(";"));
}

function labelsOf(imp) {
    var stack = imp.getStack();
    var out = [];
    for (var i = 1; i <= stack.size(); i++) {
        var label = stack.getSliceLabel(i);
        out.push(label === null ? "null" : "" + label);
    }
    return out.join("|");
}

/** The whole calibration, as six numbers and two words. */
function calOf(imp) {
    var cal = imp.getCalibration();
    return [doubleString(cal.pixelWidth), doubleString(cal.pixelHeight),
            doubleString(cal.pixelDepth), cal.getUnit(),
            doubleString(cal.frameInterval), cal.getTimeUnit()].join(",");
}

// ---------------------------------------------------------------- the driver

var envRows = [];
function env(key, value) { envRows.push([key, cell(value)]); }

var progressCalls = new ArrayList();

/** `IJ.progressBar`, replaced by one that records instead of painting. #408's arrangement. */
var progressRecorder = null;

function installProgressBar() {
    progressRecorder = new (Java.extend(ProgressBar))(100, 20, {
        show: function (progress, second) {
            if (typeof second === "number") {
                Java.super(progressRecorder).show(progress, second);
                return;
            }
            progressCalls.add(doubleString(progress));
        }
    });
    var field = java.lang.Class.forName("ij.IJ").getDeclaredField("progressBar");
    field.setAccessible(true);
    field.set(null, progressRecorder);
}

/** `StackReducer.factor`, the `private static int` at `:11`.
 *
 * It is the dialog's whole memory between clicks and the only thing a click leaves behind
 * once the image is closed, so it is read back into a column rather than assumed. It is
 * **not** reset between cases: the `memory1`/`memory2` pair below is the reading that it
 * carries, and resetting would erase exactly the thing being measured.
 */
var factorField = java.lang.Class.forName("ij.plugin.StackReducer").getDeclaredField("factor");
factorField.setAccessible(true);

/** `Macro.abort`, a package-private static `IJ.error` sets (`IJ.java:828`, `Macro.java:73`).
 *
 * Nothing on this row's path reads it -- `IJ.java:429` is `IJ.run`'s, which no case here
 * reaches -- but clearing it between cases makes case independence a fact rather than an
 * argument about reach.
 */
var abortField = java.lang.Class.forName("ij.Macro").getDeclaredField("abort");
abortField.setAccessible(true);

function runOneCase(spec) {
    var imp = null;
    var built = null;
    try {
        imp = buildSpecimen(spec.specimen);
    } catch (e) {
        built = "" + e;
    }
    progressCalls.clear();
    abortField.setBoolean(null, false);
    var captured = new ByteArrayOutputStream();
    var originalOut = JSystem.out;
    var result = {threw: null, started: false};

    var body = new (Java.extend(JRunnable))({
        run: function () {
            try {
                WindowManager.setTempCurrentImage(spec.door === "run.noimage" ? null : imp);
                if (spec.options !== null) Macro.setOptions(spec.options);
                if (spec.door !== "run.noimage" && spec.door !== "run"
                        && Macro.getOptions() !== null)
                    throw "GUARD: a public-door case must not carry macro options";
                result.started = true;
                if (spec.door === "stack")
                    new StackReducer().reduceStack(imp, spec.factor);
                else if (spec.door === "hyper")
                    new StackReducer().reduceHyperstack(imp, spec.factor, spec.reduceSlices);
                else
                    new StackReducer().run("");
            } catch (e) {
                result.threw = "" + e;
            } finally {
                Macro.setOptions(null);
                WindowManager.setTempCurrentImage(null);
            }
        }
    });

    var row = {
        "case": spec.name,
        door: spec.door,
        specimen: spec.specimen,
        factor: spec.factor === null ? "-" : spec.factor,
        "reduce.slices": spec.reduceSlices === null ? "-" : spec.reduceSlices,
        options: spec.options === null ? "-" : spec.options
    };
    if (built !== null) {
        row.outcome = "ROW-THREW";
        row.note = built;
        return {row: row, timedOut: false};
    }

    var thread = new JThread(body, "Run$_reduce_" + spec.name);
    JSystem.setOut(new PrintStream(captured, true, "UTF-8"));
    var timedOut = false;
    try {
        thread.start();
        thread.join(TIMEOUT_MS);
        timedOut = thread.isAlive();
    } finally {
        JSystem.setOut(originalOut);
    }
    if (timedOut) {
        row.outcome = "TIMEOUT";
        return {row: row, timedOut: true};
    }

    row.outcome = result.threw === null ? (result.started ? "OK" : "NOTRUN") : "THREW";
    row.note = result.threw;
    row.size = imp.getStack().size();
    row.dims = imp.getNChannels() + "," + imp.getNSlices() + "," + imp.getNFrames();
    row.labels = labelsOf(imp);
    row.probes = probesOf(imp);
    row.pixels = pixelsOf(imp);
    row.cal = calOf(imp);
    row.scaled = imp.getCalibration().scaled();
    row.progress = progressCalls.toString();
    row.title = imp.getTitle();
    row.current = imp.getCurrentSlice();
    row.log = captured.toString("UTF-8");
    row["factor.after"] = factorField.getInt(null);
    return {row: row, timedOut: false};
}

// ---------------------------------------------------------------- the cases
//
// Three doors. `stack` and `hyper` are the two public methods, driven with the factor and the
// axis the dialog would have produced. `run` is the row, driven under macro options; the two
// keys are `reduction` and `reduce`, which is what `Macro.trimKey` makes of the dialog's two
// labels.
//
// **`run.noimage` is `run` with nothing current**, which is the one case whose specimen is
// never handed to `WindowManager` -- `run:16-17`'s `IJ.noImage()`.
//
// The `memory1`/`memory2` pair is ordered and the order is load-bearing: `memory2` carries no
// `reduction=` key at all, so `getNextNumber` returns the field's own text (`:1203-1205`) and
// the factor it reduces by is the one `memory1` left in the static.

function c(name, door, specimen, factor, reduceSlices, options) {
    return {name: name, door: door, specimen: specimen, factor: factor,
            reduceSlices: reduceSlices, options: options === undefined ? null : options};
}

var CASES = [
    // -- reduceStack, the non-hyperstack door -----------------------------------
    c("s8.f2", "stack", "s8", 2, null),
    c("s8.f3", "stack", "s8", 3, null),
    c("s8.f1", "stack", "s8", 1, null),
    c("s8.f7", "stack", "s8", 7, null),
    c("s8.f10", "stack", "s8", 10, null),
    c("s16.f2", "stack", "s16", 2, null),
    c("s16.f3", "stack", "s16", 3, null),
    c("f32.f2", "stack", "f32", 2, null),
    c("srgb.f2", "stack", "srgb", 2, null),
    // `:70-71` -- the one arm of `reduceStack` that reads the calibration.
    c("cal8.f2", "stack", "cal8", 2, null),
    c("cal8.f3", "stack", "cal8", 3, null),
    // §2: `scaled()` is false though the image has a frame interval, so **nothing** is
    // rescaled and the movie comes back claiming the same seconds between frames.
    c("tcal8.f2", "stack", "tcal8", 2, null),
    c("one8.f2", "stack", "one8", 2, null),

    // -- reduceHyperstack, the hyperstack door ----------------------------------
    c("hzt.z2", "hyper", "hzt", 2, true),
    c("hzt.t2", "hyper", "hzt", 2, false),
    c("hzt.z3", "hyper", "hzt", 3, true),
    c("hzt.t3", "hyper", "hzt", 3, false),
    c("hzt.z1", "hyper", "hzt", 1, true),
    c("hzt.t5", "hyper", "hzt", 5, false),
    c("hzt16.z2", "hyper", "hzt16", 2, true),
    c("hzt16.t2", "hyper", "hzt16", 2, false),
    c("hz.z2", "hyper", "hz", 2, true),
    c("ht.t2", "hyper", "ht", 2, false),
    // §2's pair: the same specimen, the same factor, one boolean apart, and only the Z arm
    // moves a number -- `:100`'s `cal.pixelDepth *= zfactor` with `zfactor` pinned to 1 on
    // the other arm and `frameInterval` mentioned by neither.
    c("hcal.z2", "hyper", "hcal", 2, true),
    c("hcal.t2", "hyper", "hcal", 2, false),
    // §5: the half of the zero that terminates. `:83` and `:84` divide by `zfactor`/`tfactor`.
    c("hzt.f0z", "hyper", "hzt", 0, true),
    c("hzt.f0t", "hyper", "hzt", 0, false),
    // A plain stack through the hyperstack door: `channels*slices2*frames2` still tiles it.
    c("s8.hyper2", "hyper", "s8", 2, true),

    // -- run, the row -----------------------------------------------------------
    c("run.s8", "run", "s8", null, null, "reduction=2"),
    c("run.s8f3", "run", "s8", null, null, "reduction=3"),
    c("run.cal8", "run", "cal8", null, null, "reduction=2"),
    c("run.tcal8", "run", "tcal8", null, null, "reduction=2"),
    // The checkbox, both ways, on the specimen `showDialog:39-40` offers it for.
    c("run.hzt.t", "run", "hzt", null, null, "reduction=2"),
    c("run.hzt.z", "run", "hzt", null, null, "reduction=2 reduce"),
    // `showDialog:41-42` sets the field itself, so the key is not needed and not offered.
    c("run.hz", "run", "hz", null, null, "reduction=2"),
    // Neither arm of `:39-42` fires, so the field keeps `false` and the reduction is in T.
    c("run.ht", "run", "ht", null, null, "reduction=2"),
    c("run.hcal.t", "run", "hcal", null, null, "reduction=2"),
    c("run.hcal.z", "run", "hcal", null, null, "reduction=2 reduce"),
    // §5's other half, and the only door a non-number can be measured through.
    // `getNextNumber:1217-1227` answers `Double.NaN` for text it cannot parse **and logs a
    // `Macro Error` on the way**, `:50`'s cast turns the NaN into 0, and `reduceHyperstack`
    // then divides by it. Through `reduceStack` the same options string is the unbounded
    // loop, which is why this case is on a hyperstack.
    c("run.hzt.nan", "run", "hzt", null, null, "reduction=abc reduce"),
    // `run:20-21`, both halves of the refusal.
    c("run.one8", "run", "one8", null, null, "reduction=2"),
    c("run.hcomp", "run", "hcomp", null, null, "reduction=2"),
    // `run:16-17`.
    c("run.noimage", "run.noimage", "s8", null, null, "reduction=2"),
    // `:11`'s static, measured as memory: `memory2` names no factor at all.
    c("memory1", "run", "s16", null, null, "reduction=3"),
    c("memory2", "run", "s16", null, null, "suppress")
];

// ---------------------------------------------------------------- run

function prefsKeyCount() {
    var f = java.lang.Class.forName("ij.Prefs").getDeclaredField("ijPrefs");
    f.setAccessible(true);
    var p = f.get(null);
    return p === null ? -1 : p.size();
}

var keysBefore = prefsKeyCount();

env("jar", "ij-1.54p.jar");
env("instrument", "jjs (bundled Zulu 8 JRE), no Fiji running");
env("ij.version", IJ.getVersion());
env("ij.instance", IJ.getInstance() !== null);
env("headless", java.awt.GraphicsEnvironment.isHeadless());
env("line.separator", JSystem.getProperty("line.separator"));
env("file.encoding", JSystem.getProperty("file.encoding"));
//: `:11`'s field initialiser, read before any case runs. `stack_reducer._factor` starts here.
env("factor.static.initial", factorField.getInt(null));

for (var s = 0; s < SPECIMEN_ORDER.length; s++)
    env("pixels." + SPECIMEN_ORDER[s], specimenDigest(SPECIMEN_ORDER[s]));

installProgressBar();

var COLUMNS = ["case", "door", "specimen", "factor", "reduce.slices", "options",
               "outcome", "size", "dims", "labels", "probes", "pixels", "cal", "scaled",
               "progress", "title", "current", "log", "factor.after", "note"];

var rows = [];
var timedOut = 0;
var threwCount = 0;
var rowThrew = 0;
for (var i = 0; i < CASES.length; i++) {
    var outcome = runOneCase(CASES[i]);
    rows.push(outcome.row);
    if (outcome.row.outcome === "THREW") threwCount++;
    if (outcome.row.outcome === "ROW-THREW" || outcome.row.outcome === "NOTRUN") rowThrew++;
    if (outcome.timedOut) {
        timedOut++;
        break;
    }
}

env("prefs.keysBefore", keysBefore);
env("prefs.keysAfter", prefsKeyCount());
env("prefs.loaded", keysBefore !== prefsKeyCount());

//: **`windows.open` counts *showing* windows, and there is deliberately no cell beside it for
//: the constructed ones.** #408 recorded `windows.constructed` next to this and pinned it at
//: 17; that number is `java.awt.Window.getWindows().length`, which keeps a disposed window
//: until it is **collected**, and two runs of *this* script one edit apart answered 12 and
//: then 6 with the same twelve dialogs built. A cell whose value is the garbage collector's
//: is not a measurement of the row, so it is a comment rather than a column. `isShowing()` is
//: the question the guard actually asks, and `--measure` refuses a non-zero in it.
var showing = 0;
var allWindows = java.awt.Window.getWindows();
for (var w = 0; w < allWindows.length; w++)
    if (allWindows[w].isShowing()) showing++;
env("windows.open", showing | 0);
env("frames.up", java.awt.Frame.getFrames().length | 0);
//: `| 0` on all four, and it is not decoration. Nashorn's `++` makes a `var` a **double**,
//: so an incremented counter writes `2.0` into a cell whose other rows read `0` -- measured
//: on the first run of this file, where `cases.threw` came back `2.0` and `rows.threw` `0`.
env("threads.timed.out", timedOut | 0);
env("cases", CASES.length | 0);
env("rows", rows.length | 0);
env("rows.threw", rowThrew | 0);
env("cases.threw", threwCount | 0);

function write(file, text) {
    var w2 = new OutputStreamWriter(new FileOutputStream(file), "UTF-8");
    w2.write(text);
    w2.flush();
    w2.close();
}

var lines = [COLUMNS.join("\t")];
for (var r = 0; r < rows.length; r++) {
    var out = [];
    for (var k = 0; k < COLUMNS.length; k++)
        out.push(cell(rows[r][COLUMNS[k]]));
    lines.push(out.join("\t"));
}
write(new JFile(WAYFINDER, "stack-reducer-reference.tsv"), lines.join("\n") + "\n");

var envLines = ["key\tvalue"];
for (var e = 0; e < envRows.length; e++)
    envLines.push(envRows[e][0] + "\t" + envRows[e][1]);
write(new JFile(WAYFINDER, "stack-reducer-env.tsv"), envLines.join("\n") + "\n");

JSystem.out.println("stack_reducer_reference: " + (rows.length | 0) + " row(s), "
    + (threwCount | 0) + " raised on purpose, " + (timedOut | 0) + " timed out, "
    + (showing | 0) + " window(s) showing, " + (allWindows.length | 0)
    + " uncollected (not a cell -- see the comment at the count)");
if (timedOut > 0) {
    JSystem.out.flush();
    java.lang.Runtime.getRuntime().halt(1);
}
