// ij1 1.54p reference for ij.plugin.Histogram and `Analyze > Histogram`, under jjs,
// with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/histogram_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/histogram_reference.js
//   .venv/Scripts/python.exe tools/histogram_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses. **Neither lock**: no
// Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/histogram-reference.tsv and histogram-env.tsv, which
// tests/test_histogram.py reads back. Findings in docs/wayfinder/histogram-rows.md
// ([#369](https://github.com/aseeber/PyFiji/issues/369)).
//
// THIS SCRIPT NEVER CONSTRUCTS THE WINDOW, AND THAT IS THE ROW'S REFUSAL
// =====================================================================
// `Histogram.run:80` is `plot.show()`, and `HistogramPlot.show():371` is
// `new HistogramWindow(this, ...)` -- a `java.awt.Frame` subclass. `ImageWindow.java:146`
// has a branch for exactly this situation (`IJ.getInstance()==null && this instanceof
// HistogramWindow` skips `show()`), so the construction would probably not put anything on
// screen; `probably` is not a lock this instrument may spend, so the window is not built.
// Everything above it is. `plot.draw(...)` at `run:79` is driven for real and its canvas is
// digested, so the *picture* the row produces is measured without the *frame* that holds it.
//
// THE FIELD THE ROW WAITS ON IS NOT A WINDOW
// ==========================================
// `Histogram.showDialog:85` is `nBins = HistogramWindow.nBins` and `:143` is
// `HistogramWindow.nBins = nBins`, and those two lines are the only reader and the only
// writer of that field in the whole 1.54p tree -- `HistogramWindow.java:44` declares
// `public static int nBins = 256` and its own 727 lines never read it (every other `nBins`
// in that file is `stats.nBins`). So the row's remembered bin count is parked on the class
// PyFiji has ruled absent, by a class that could have kept it itself, and the `statics`
// group below carries it beside `Histogram`'s own six so the two are read together.
//
// WHAT THE `table` GROUP IS FOR
// =============================
// `HistogramPlot.show():374` asks the window's `ResultsTable` for a column called `"value"`.
// `HistogramWindow.getResultsTable():508` is
//
//     String vheading = stats.binSize==1.0?"value":"bin start";
//
// so on any image whose bin width is not exactly 1.0 that column does not exist,
// `rt.getColumn(-1)` throws, and `:380`'s `catch (Exception e) {}` swallows it -- the plot
// is shown with neither `XValues` nor `YValues` set and nothing is logged. The group records
// `binSize` and the heading it implies per specimen. It is confirmed independently, on a
// running Fiji, by `docs/wayfinder/command-effects.tsv:356`: `img.prop=2:03bf2225` on the
// 8-bit specimen and `img.prop=0:e3b0c442` on the 16-bit one.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, no `const`, and `"" + aJavaDouble`
// converts through a JS number and loses digits, so every double goes through `Double.toString`.
// `docs/agents/measuring.md` section 1 is the account of why that matters.

var System_ = Java.type("java.lang.System");
var Thread_ = Java.type("java.lang.Thread");
var Double_ = Java.type("java.lang.Double");
var Integer_ = Java.type("java.lang.Integer");
var Objects_ = Java.type("java.util.Objects");
var File_ = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var MessageDigest = Java.type("java.security.MessageDigest");
var KeyEvent = Java.type("java.awt.event.KeyEvent");

var IJ = Java.type("ij.IJ");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var WindowManager = Java.type("ij.WindowManager");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var StackStatistics = Java.type("ij.process.StackStatistics");
var Calibration = Java.type("ij.measure.Calibration");
var Tools = Java.type("ij.util.Tools");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var PlugInFilter = Java.type("ij.plugin.filter.PlugInFilter");
var Histogram = Java.type("ij.plugin.Histogram");
var HistogramPlot = Java.type("ij.gui.HistogramPlot");
var HistogramWindow = Java.type("ij.gui.HistogramWindow");

var REPO = System_.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/histogram-reference.tsv";
var ENV = REPO + "/docs/wayfinder/histogram-env.tsv";

function step(msg) { print("[histogram] " + msg); }

// ---------------------------------------------------------------------------
// Ambient state, witnessed before anything else runs
// ---------------------------------------------------------------------------
// #89's rule: a reference that read this machine's preferences measured the desktop and not
// ij1. `Prefs.ijPrefs` is the private Properties the whole class reads through, so counting
// its keys before and after is the only witness that says so.
function prefKeys() {
    try {
        var f = Prefs.class.getDeclaredField("ijPrefs");
        f.setAccessible(true);
        var p = f.get(null);
        return p === null ? [] : p.stringPropertyNames().toArray();
    } catch (e) { return []; }
}
var PREF_KEYS_BEFORE = prefKeys();

Thread_.currentThread().setName("Run$_histogram");
Macro.setOptions(null);

// ---------------------------------------------------------------------------
// Reflection -- every private of the two classes this row is made of
// ---------------------------------------------------------------------------
// `ij.plugin.Histogram` has six private statics, six private instance fields and two
// package-private methods, and nothing public but `run(String)` and `textValueChanged`.
// Reading the class through its own door would mean reaching `plot.show()`, which is the
// refusal. So the drive is reflective and the fields are read directly.
function fieldOf(cls, name) {
    var f = cls.class.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}
function methodOf(cls, name, types) {
    var m = cls.class.getDeclaredMethod(name, types);
    m.setAccessible(true);
    return m;
}

var H_FIELDS = ["nBins", "useImageMinAndMax", "xMin", "xMax", "yMax", "stackHistogram",
                "defaultMin", "defaultMax"];
var H_STATICS = ["staticUseImageMinAndMax", "staticXMin", "staticXMax", "staticYMax",
                 "staticStackHistogram", "imageID"];
var HF = {}, HS = {};
var i, k;
for (i = 0; i < H_FIELDS.length; i++) HF[H_FIELDS[i]] = fieldOf(Histogram, H_FIELDS[i]);
for (i = 0; i < H_STATICS.length; i++) HS[H_STATICS[i]] = fieldOf(Histogram, H_STATICS[i]);

var M_showDialog = methodOf(Histogram, "showDialog", [ImagePlus.class]);
var M_setupDialog = methodOf(Histogram, "setupDialog", [ImagePlus.class, Integer_.TYPE]);

var P_stats = fieldOf(HistogramPlot, "stats");
var P_histogram = fieldOf(HistogramPlot, "histogram");
var P_newMaxCount = fieldOf(HistogramPlot, "newMaxCount");
var P_showBins = fieldOf(HistogramPlot, "showBins");
var P_digits = fieldOf(HistogramPlot, "digits");
var P_decimalPlaces = fieldOf(HistogramPlot, "decimalPlaces");
var P_frame = fieldOf(HistogramPlot, "frame");
var P_rows = [fieldOf(HistogramPlot, "row1"), fieldOf(HistogramPlot, "row2"),
              fieldOf(HistogramPlot, "row3"), fieldOf(HistogramPlot, "row4")];
var P_col1 = fieldOf(HistogramPlot, "col1");
var P_col2 = fieldOf(HistogramPlot, "col2");

var IJ_altDown = fieldOf(IJ, "altDown");
var IJ_macroRunning = fieldOf(IJ, "macroRunning");
var IJ_hideStack = null;
try { IJ_hideStack = IJ.class.getDeclaredField("hideProcessStackDialog"); } catch (e) {}

var MACRO_RUNNING_INITIAL = IJ_macroRunning.getBoolean(null);
var ALT_INITIAL = IJ_altDown.getBoolean(null);
var NBINS_INITIAL = HistogramWindow.nBins;

// ---------------------------------------------------------------------------
// Specimens
// ---------------------------------------------------------------------------
// `g8` and `g16` are ADR 0014's two, to the pixel: `command-effects.tsv:356` measured this
//   very row on them and its `img.prop` terms are the `table` group's independent witness.
// `g8one`/`g16one` are the same two with one slice, because `run:40`'s `noDialog` is
//   `stackSize==1` and a one-slice image is the only input that reaches the plot without
//   passing the modal at `setupDialog:170`.
// `hsb` is a three-slice stack whose first slice label is exactly `"Hue"`, which is the only
//   other input `run:41-46` lets through without a dialog; `nothue` is the same stack with
//   the label changed and is the control.
// `f32` is 32-bit, the one bit depth `run:34` sends straight to `showDialog`.
// `rgb` is the `imp.isRGB()` arm of `:55` and of `:69`'s `customHistogram`.
// `cal8` is 8-bit with a *function* calibration, so `cal.calibrated()` is true and `:55`'s
//   8-bit stack arm does not fire where `g8`'s does.
var SPECIMEN_ORDER = ["g8", "g16", "g8one", "g16one", "hsb", "nothue", "f32", "rgb", "cal8"];
var SPECIMENS = {
    g8:     {w: 64, h: 64, n: 17, depth: 8,  kind: "byte",  labels: null,  cal: false},
    g16:    {w: 96, h: 64, n: 16, depth: 16, kind: "short", labels: null,  cal: false},
    g8one:  {w: 64, h: 64, n: 1,  depth: 8,  kind: "byte",  labels: null,  cal: false},
    g16one: {w: 96, h: 64, n: 1,  depth: 16, kind: "short", labels: null,  cal: false},
    hsb:    {w: 64, h: 64, n: 3,  depth: 8,  kind: "byte",
             labels: ["Hue", "Saturation", "Brightness"], cal: false},
    nothue: {w: 64, h: 64, n: 3,  depth: 8,  kind: "byte",
             labels: ["Red", "Green", "Blue"], cal: false},
    f32:    {w: 32, h: 32, n: 1,  depth: 32, kind: "float", labels: null,  cal: false},
    rgb:    {w: 32, h: 32, n: 1,  depth: 24, kind: "rgb",   labels: null,  cal: false},
    cal8:   {w: 64, h: 64, n: 1,  depth: 8,  kind: "byte",  labels: null,  cal: true}
};

// Deterministic content, the same rule the survey mirrors in Python: pixel p of slice s is
// a function of (p, s) alone, so the two sides build the same bytes without shipping a file.
function pixelAt(kind, idx, slice) {
    if (kind === "byte") return (idx * 7 + slice * 31) % 200;
    if (kind === "short") return 60000 + ((idx * 13 + slice * 97) % 5000);
    if (kind === "float") return idx * 0.25 + slice;
    return ((idx * 7) % 200) | (((idx * 11) % 200) << 8) | (((idx * 13) % 200) << 16);
}

function processorFor(spec, slice) {
    var ip, n = spec.w * spec.h, j;
    if (spec.kind === "byte") {
        ip = new ByteProcessor(spec.w, spec.h);
        for (j = 0; j < n; j++) ip.set(j, pixelAt("byte", j, slice));
    } else if (spec.kind === "short") {
        ip = new ShortProcessor(spec.w, spec.h);
        for (j = 0; j < n; j++) ip.set(j, pixelAt("short", j, slice));
    } else if (spec.kind === "float") {
        ip = new FloatProcessor(spec.w, spec.h);
        for (j = 0; j < n; j++) ip.setf(j, pixelAt("float", j, slice));
    } else {
        ip = new ColorProcessor(spec.w, spec.h);
        for (j = 0; j < n; j++) ip.set(j, pixelAt("rgb", j, slice));
    }
    return ip;
}

function build(name) {
    var spec = SPECIMENS[name], imp, stack, s;
    if (spec.n === 1) {
        imp = new ImagePlus(name, processorFor(spec, 1));
    } else {
        stack = new ImageStack(spec.w, spec.h);
        for (s = 1; s <= spec.n; s++) {
            stack.addSlice(spec.labels === null ? null : spec.labels[s - 1],
                           processorFor(spec, s));
        }
        imp = new ImagePlus(name, stack);
    }
    if (spec.cal) {
        // A *function* calibration, because `Calibration.calibrated()` (`:1023-1025`) is
        // `function!=NONE` and has nothing to do with pixel width -- `:55`'s
        // `!cal.calibrated()` is asking about the value axis, not the spatial one.
        var cal = imp.getCalibration();
        cal.setFunction(Calibration.STRAIGHT_LINE, [0.0, 2.0], "gray");
        imp.setCalibration(cal);
    }
    return imp;
}

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "w", "h", "n", "depth", "door", "state",
               "outcome", "field", "value", "note"];
var ROWS = [];
var okCount = 0, raisedCount = 0, threwCount = 0;

function cell(v) {
    if (v === null || v === undefined || v === "") return "-";
    var s = "" + v;
    s = s.split("\t").join("\\t").split("\n").join("\\n").split("\r").join("\\r");
    return s === "" ? "-" : s;
}
function row(r) {
    var out = [], c;
    for (c = 0; c < COLUMNS.length; c++) out.push(cell(r[COLUMNS[c]]));
    ROWS.push(out.join("\t"));
}
function d2s(v) { return "" + Double_.toString(v); }
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }
function sq(v) { return v === null ? "null" : "[" + v + "]"; }

function digestInts(arr) {
    var md = MessageDigest.getInstance("SHA-256"), t, v;
    for (t = 0; t < arr.length; t++) {
        v = arr[t] | 0;
        md.update((v >> 24) & 255); md.update((v >> 16) & 255);
        md.update((v >> 8) & 255); md.update(v & 255);
    }
    var b = md.digest(), s = "", x, p;
    for (p = 0; p < 4; p++) { x = b[p] & 255; s += (x < 16 ? "0" : "") + x.toString(16); }
    return s;
}
function digestLongs(arr) {
    var md = MessageDigest.getInstance("SHA-256"), t, v;
    for (t = 0; t < arr.length; t++) {
        v = Long_bits(arr[t]);
        md.update(v);
    }
    var b = md.digest(), s = "", x, p;
    for (p = 0; p < 4; p++) { x = b[p] & 255; s += (x < 16 ? "0" : "") + x.toString(16); }
    return s;
}
function Long_bits(v) {
    // A `long[]` element arrives as a JS number; counts here are far below 2^53 so the
    // eight bytes are exact. Written out rather than trusted to `"" + v`.
    var out = [], q = 8, n = v;
    for (q = 7; q >= 0; q--) { out[q] = n & 255; n = Math.floor(n / 256); }
    return out;
}

function baseFor(group, specimen, door, state) {
    var spec = specimen === null ? null : SPECIMENS[specimen];
    return {
        group: group,
        specimen: specimen === null ? null : specimen,
        w: spec === null ? null : spec.w,
        h: spec === null ? null : spec.h,
        n: spec === null ? null : spec.n,
        depth: spec === null ? null : spec.depth,
        door: door,
        state: state,
        outcome: null, field: null, value: null, note: null
    };
}

function emit(base, fields, note) {
    var key, first = true;
    base.outcome = "OK";
    for (key in fields) {
        if (!fields.hasOwnProperty(key)) continue;
        base.field = key;
        base.value = fields[key];
        base.note = first && note ? note : null;
        row(base);
        first = false;
    }
    okCount++;
}

function emitThrew(base, e, expected) {
    var cause = e;
    if (e.getCause && e.getCause() !== null) cause = e.getCause();
    base.outcome = expected ? "RAISED" : "THREW";
    base.field = "exception";
    base.value = cause.getClass().getName() + ": " + jstr(cause.getMessage());
    row(base);
    if (expected) raisedCount++; else threwCount++;
}

function resetStatics() {
    // `Histogram`'s six statics survive a click but not a JVM, so every case starts from the
    // values `Histogram.java:17-21` writes at class load. Without this a `seed` case would
    // measure the case before it.
    HS.staticUseImageMinAndMax.setBoolean(null, true);
    HS.staticXMin.setDouble(null, 0.0);
    HS.staticXMax.setDouble(null, 0.0);
    HS.staticYMax.set(null, "Auto");
    HS.staticStackHistogram.setBoolean(null, false);
    HS.imageID.setInt(null, 0);
    HistogramWindow.nBins = 256;
}

// ---------------------------------------------------------------------------
// 1. statics -- the class's whole remembered state, and where one of it lives
// ---------------------------------------------------------------------------
step("statics");
resetStatics();
(function () {
    var base = baseFor("statics", null, "fields", "fresh");
    emit(base, {
        staticUseImageMinAndMax: HS.staticUseImageMinAndMax.getBoolean(null),
        staticXMin: d2s(HS.staticXMin.getDouble(null)),
        staticXMax: d2s(HS.staticXMax.getDouble(null)),
        staticYMax: sq(HS.staticYMax.get(null)),
        staticStackHistogram: HS.staticStackHistogram.getBoolean(null),
        imageID: HS.imageID.getInt(null),
        "HistogramWindow.nBins": HistogramWindow.nBins
    }, "Histogram.java:17-21 plus HistogramWindow.java:44 -- the sixth remembered value "
     + "is a public static on the window class, read at :85 and written at :143");
    var fresh = new Histogram();
    var b2 = baseFor("statics", null, "instance", "fresh");
    emit(b2, {
        nBins: HF.nBins.getInt(fresh),
        useImageMinAndMax: HF.useImageMinAndMax.getBoolean(fresh),
        xMin: d2s(HF.xMin.getDouble(fresh)),
        xMax: d2s(HF.xMax.getDouble(fresh)),
        yMax: sq(HF.yMax.get(fresh)),
        stackHistogram: HF.stackHistogram.getBoolean(fresh)
    }, "Histogram.java:22-26 -- the per-click fields, before run(String) touches them");
})();

// ---------------------------------------------------------------------------
// 2. door -- run:34, three disjuncts and none of them is a pixel
// ---------------------------------------------------------------------------
// `bitDepth==32 || IJ.altKeyDown() || (IJ.isMacro()&&Macro.getOptions()!=null)`. The cases
// walk the two ambient flags as well as the specimens, because two of the three disjuncts
// are application state: a modifier key and a thread's options string.
step("door");
(function () {
    var states = [["alt=0|mr=0|opt=0", false, false, null],
                  ["alt=1|mr=0|opt=0", true, false, null],
                  ["alt=0|mr=1|opt=0", false, true, null],
                  ["alt=0|mr=1|opt=1", false, true, "bins=64 "],
                  ["alt=0|mr=0|opt=1", false, false, "bins=64 "]];
    var s, i2, name, imp, st, base, dialogArm;
    for (s = 0; s < states.length; s++) {
        st = states[s];
        for (i2 = 0; i2 < SPECIMEN_ORDER.length; i2++) {
            name = SPECIMEN_ORDER[i2];
            imp = build(name);
            IJ_altDown.setBoolean(null, st[1]);
            IJ_macroRunning.setBoolean(null, st[2]);
            Macro.setOptions(st[3]);
            base = baseFor("door", name, "run:34", st[0]);
            dialogArm = (imp.getBitDepth() === 32) || IJ.altKeyDown()
                     || (IJ.isMacro() && Macro.getOptions() !== null);
            emit(base, {
                bitDepth: imp.getBitDepth(),
                altKeyDown: IJ.altKeyDown(),
                isMacro: IJ.isMacro(),
                macroRunning: IJ.macroRunning(),
                options: sq(jstr(Macro.getOptions())),
                arm: dialogArm ? "showDialog" : "else"
            }, s === 0 && i2 === 0
               ? "Histogram.java:34 -- and :35 is IJ.setKeyUp(VK_ALT), which clears the "
               + "modifier globally before the dialog it just chose is shown"
               : null);
        }
    }
    IJ_altDown.setBoolean(null, ALT_INITIAL);
    IJ_macroRunning.setBoolean(null, MACRO_RUNNING_INITIAL);
    Macro.setOptions(null);
})();

// ---------------------------------------------------------------------------
// 3. nodialog -- run:39-46, where a slice label decides whether a dialog appears
// ---------------------------------------------------------------------------
step("nodialog");
(function () {
    var i2, name, imp, base, stackSize, noDialog, label1;
    for (i2 = 0; i2 < SPECIMEN_ORDER.length; i2++) {
        name = SPECIMEN_ORDER[i2];
        imp = build(name);
        stackSize = imp.getStackSize();
        noDialog = stackSize === 1;
        label1 = null;
        if (stackSize === 3) {
            label1 = imp.getStack().getSliceLabel(1);
            if ("Hue" === ("" + jstr(label1))) noDialog = true;
        }
        base = baseFor("nodialog", name, "run:39-46", "-");
        emit(base, {
            stackSize: stackSize,
            label1: label1 === null ? "null" : sq(label1),
            noDialog: noDialog
        }, i2 === 0
           ? "Histogram.java:39-46 -- the three-slice arm compares the *first slice label* "
           + "against the literal \"Hue\", so a string decides whether a dialog appears"
           : null);
    }
})();

// ---------------------------------------------------------------------------
// 4. setuparm -- setupDialog:160-183, the private copy of IJ.setupDialog
// ---------------------------------------------------------------------------
// Driven for real through reflection, with macro options set so `:164`'s arm is taken. The
// null-options arm is `:170`'s `YesNoCancelDialog` and is *not* driven: it is modal, and an
// instrument that holds neither lock may not put a modal on this desktop. `IJ.setupDialog`
// is measured beside it on the same inputs, which is what makes the drift visible.
step("setuparm");
//
// **EVERY OPTIONS STRING HERE IS NON-EMPTY AND THE GUARD BELOW ENFORCES IT.** `Macro.setOptions`
// (`Macro.java:97-99`) removes the thread's entry when handed `null` *or* `""`, so an empty
// string in this list is spelled `null` by the time `:163` reads it and the drive falls into
// `:170`. It was written that way once and the run hung on a modal `YesNoCancelDialog` with no
// owner until it was killed. The list is checked against `Macro.getOptions()` per case rather
// than trusted, because the mapping from what is written here to what `:163` sees is not the
// identity.
var SETUP_OPTIONS = ["stack ", "stack", "stack=1", "slice", "use stack ", "restack "];
(function () {
    var i2, o, name, imp, plugin, base, flags, ijflags;
    for (i2 = 0; i2 < SPECIMEN_ORDER.length; i2++) {
        name = SPECIMEN_ORDER[i2];
        imp = build(name);
        for (o = 0; o < SETUP_OPTIONS.length; o++) {
            Macro.setOptions(SETUP_OPTIONS[o]);
            plugin = new Histogram();
            base = baseFor("setuparm", name, "setupDialog:160-183", "opt=" + o);
            if (imp.getStackSize() > 1 && Macro.getOptions() === null) {
                base.outcome = "GATED";
                base.field = "modal";
                base.value = "setupDialog:170 is a YesNoCancelDialog and this instrument "
                           + "holds neither lock";
                row(base);
                continue;
            }
            try {
                flags = M_setupDialog.invoke(plugin, imp, 0);
                ijflags = IJ.setupDialog(imp, 0);
                emit(base, {
                    options: sq(jstr(Macro.getOptions())),
                    flags: flags,
                    isDoesStacks: flags === PlugInFilter.DOES_STACKS,
                    ijSetupDialog: ijflags,
                    agrees: flags === ijflags
                }, i2 === 0 && o === 0
                   ? "Histogram.java:160-183 against IJ.java:1253-1294 -- the private copy "
                   + "has no composite arm, no hideProcessStackDialog escape, and adds "
                   + "DOES_STACKS with + where IJ.setupDialog ors it"
                   : null);
            } catch (e) {
                emitThrew(base, e, false);
            }
        }
    }
    Macro.setOptions(null);
    // The preference every other stack row honours, measured on the helper that reads it.
    if (IJ_hideStack !== null) {
        var imp2 = build("g8"), b3 = baseFor("setuparm", "g8", "IJ.setupDialog:1268", "hide=1");
        // The only null-options drive in this file, and it is safe for one reason: `:1268`
        // returns before `:1270` builds the dialog. `imp2` is not composite, so `:1258`'s arm
        // above it does not fire either.
        IJ.hideProcessStackDialog = true;
        try {
            emit(b3, {
                options: sq("null"),
                ijSetupDialog: IJ.setupDialog(imp2, 0),
                histogramHasTheBranch: false
            }, "IJ.java:1268 reads IJ.hideProcessStackDialog, which Edit > Options > Misc... "
             + "sets (Options.java:38, :74). Histogram.setupDialog:160-183 has no such line, "
             + "so ticking that box silences every other stack row and not this one.");
        } finally {
            IJ.hideProcessStackDialog = false;
        }
    }
})();

// ---------------------------------------------------------------------------
// 5. seed -- showDialog:83-151, driven with macro options so no peer is made
// ---------------------------------------------------------------------------
// `GenericDialog.showDialog():1509-1511` is `if (macro) { dispose(); ... }`, and `macro` is
// set in the constructor from `Macro.getOptions()!=null`, so a dialog driven this way never
// reaches `setVisible`. That is how the whole of `showDialog` -- the seed at `:91-105`, the
// field widths at `:112-119` and the static write-back at `:141-148` -- is measured without
// a window.
step("seed");
var SEED_OPTIONS = ["bins=256 ",
                    "bins=64 ",
                    "bins=64 use ",
                    "bins=256 x_min=10 x_max=200 ",
                    "bins=256 y_max=50 ",
                    "bins=256 stack ",
                    "bins=1 ",
                    "bins=1001 "];
//
// The `mr` axis is `IJ.macroRunning`, and it is the other half of the `HistogramWindow.nBins`
// finding. `:84` and `:141` are both `if (!IJ.isMacro())`, so the read at `:85` and the
// write at `:143` happen only when no macro is running -- and `IJ.run` sets that flag for the
// duration (`IJ.java:324-327`). A dialog driven by options alone therefore touches the absent
// class's static, and the same options through `IJ.run` do not.
(function () {
    var i2, o, mr, name, imp, plugin, base, ok;
    for (i2 = 0; i2 < SPECIMEN_ORDER.length; i2++) {
        name = SPECIMEN_ORDER[i2];
        for (mr = 0; mr < 2; mr++) {
        for (o = 0; o < SEED_OPTIONS.length; o++) {
            resetStatics();
            imp = build(name);
            Macro.setOptions(SEED_OPTIONS[o]);
            IJ_macroRunning.setBoolean(null, mr === 1);
            plugin = new Histogram();
            base = baseFor("seed", name, "showDialog:83-151", "mr=" + mr + "|opt=" + o);
            try {
                ok = M_showDialog.invoke(plugin, imp);
                emit(base, {
                    returned: ok,
                    nBins: HF.nBins.getInt(plugin),
                    useImageMinAndMax: HF.useImageMinAndMax.getBoolean(plugin),
                    xMin: d2s(HF.xMin.getDouble(plugin)),
                    xMax: d2s(HF.xMax.getDouble(plugin)),
                    yMax: sq(HF.yMax.get(plugin)),
                    stackHistogram: HF.stackHistogram.getBoolean(plugin),
                    defaultMin: sq(HF.defaultMin.get(plugin)),
                    defaultMax: sq(HF.defaultMax.get(plugin)),
                    imageID: HS.imageID.getInt(null) === imp.getID() ? "imp" : "other",
                    windowNBins: HistogramWindow.nBins,
                    staticXMin: d2s(HS.staticXMin.getDouble(null)),
                    staticXMax: d2s(HS.staticXMax.getDouble(null)),
                    staticYMax: sq(HS.staticYMax.get(null)),
                    staticUseImageMinAndMax: HS.staticUseImageMinAndMax.getBoolean(null),
                    staticStackHistogram: HS.staticStackHistogram.getBoolean(null),
                    isMacro: IJ.isMacro()
                }, i2 === 0 && mr === 0 && o === 0
                   ? "Histogram.java:83-151 -- :85 reads HistogramWindow.nBins and :143 "
                   + "writes it back under nBins>=2 && nBins<=1000, so opt=6 and opt=7 are "
                   + "the two clicks the guard drops on the floor, and the whole of that "
                   + "is inside :84 and :141's if (!IJ.isMacro())"
                   : null);
            } catch (e) {
                emitThrew(base, e, false);
            }
        }
        }
    }
    Macro.setOptions(null);
    IJ_macroRunning.setBoolean(null, MACRO_RUNNING_INITIAL);
    resetStatics();
})();

// ---------------------------------------------------------------------------
// 6. range -- run:50-69, the arm that never sees a dialog
// ---------------------------------------------------------------------------
// The inputs are ij1's (`cal.calibrated()`, `imp.isRGB()`, `ImagePlus.getDefault16bitRange()`,
// `Tools.parseDouble`), the arithmetic over them is `run:50-69`, and both are recorded so a
// disagreement can be read as one or the other.
step("range");
var RANGE_16BIT = [0, 8, 10, 12, 16];
(function () {
    var i2, sh, dr, name, imp, cal, base, useMM, xMin, xMax, iyMax, custom, bitDepth;
    for (i2 = 0; i2 < SPECIMEN_ORDER.length; i2++) {
        name = SPECIMEN_ORDER[i2];
        for (sh = 0; sh < 2; sh++) {
            for (dr = 0; dr < RANGE_16BIT.length; dr++) {
                ImagePlus.setDefault16bitRange(RANGE_16BIT[dr]);
                imp = build(name);
                cal = imp.getCalibration();
                bitDepth = imp.getBitDepth();
                xMin = 0.0; xMax = 0.0;
                if (bitDepth === 16 && ImagePlus.getDefault16bitRange() !== 0) {
                    xMin = 0.0;
                    xMax = Math.pow(2, ImagePlus.getDefault16bitRange()) - 1;
                    useMM = false;
                } else if (sh === 1 && ((bitDepth === 8 && !cal.calibrated()) || imp.isRGB())) {
                    xMin = 0.0; xMax = 256.0;
                    useMM = false;
                } else {
                    useMM = true;
                }
                if (useMM) { xMin = 0.0; xMax = 0.0; }
                iyMax = Tools.parseDouble("Auto", 0.0) | 0;
                custom = (bitDepth === 8 || imp.isRGB())
                      && (!(xMin === 0.0 && xMax === 0.0) || 256 !== 256 || iyMax > 0);
                base = baseFor("range", name, "run:50-69", "stack=" + sh + "|dr="
                               + RANGE_16BIT[dr]);
                emit(base, {
                    calibrated: cal.calibrated(),
                    isRGB: imp.isRGB(),
                    default16bitRange: ImagePlus.getDefault16bitRange(),
                    useImageMinAndMax: useMM,
                    xMin: d2s(xMin),
                    xMax: d2s(xMax),
                    iyMax: iyMax,
                    customHistogram: custom
                }, i2 === 0 && sh === 0 && dr === 0
                   ? "Histogram.java:50-69 -- :64-67 zeroes the pair that :69 then tests for "
                   + "being zero, so the first disjunct of customHistogram can only fire on "
                   + "the two arms above that set a range"
                   : null);
            }
        }
    }
    ImagePlus.setDefault16bitRange(0);
})();

// ---------------------------------------------------------------------------
// 7. plot -- HistogramPlot.draw, everything run:79 produces short of the frame
// ---------------------------------------------------------------------------
// GATED on the port's side: `ij.gui.HistogramPlot` has no module in `src/pyfiji/ij1`, and
// `drawText:286-290` is `ip.setFont` and `ip.drawString`, which the processor layer has no
// path for at all. Measured here so the size of what is beyond the gate is a number.
step("plot");
(function () {
    var i2, name, imp, plot, base, st, hist, caption;
    for (i2 = 0; i2 < SPECIMEN_ORDER.length; i2++) {
        name = SPECIMEN_ORDER[i2];
        imp = build(name);
        plot = new HistogramPlot();
        base = baseFor("plot", name, "HistogramPlot.draw:52", "bins=256|min=0|max=0|ymax=0");
        try {
            plot.draw(imp, 256, 0.0, 0.0, 0);
            st = P_stats.get(plot);
            hist = P_histogram.get(plot);
            caption = {
                N: "N: " + (st.longPixelCount > 0 ? st.longPixelCount : st.pixelCount),
                Min: "Min: " + hd2s(st.min),
                Mean: "Mean: " + hd2s(st.mean),
                Max: "Max: " + hd2s(st.max),
                StdDev: "StdDev: " + hd2s(st.stdDev),
                Mode: "Mode: " + hd2s(st.dmode) + modeCount(st, hist)
            };
            emit(base, {
                title: sq(plot.getTitle()),
                width: plot.getWidth(),
                height: plot.getHeight(),
                nBins: st.nBins,
                binSize: d2s(st.binSize),
                histMin: d2s(st.histMin),
                histMax: d2s(st.histMax),
                pixelCount: st.pixelCount,
                mode: st.mode,
                maxCount: st.maxCount,
                dmode: d2s(st.dmode),
                mean: d2s(st.mean),
                stdDev: d2s(st.stdDev),
                min: d2s(st.min),
                max: d2s(st.max),
                newMaxCount: P_newMaxCount.getLong(plot),
                showBins: P_showBins.getBoolean(plot),
                digits: P_digits.getInt(plot),
                decimalPlaces: P_decimalPlaces.getInt(plot),
                frame: jstr(P_frame.get(plot)),
                col1: P_col1.getInt(plot),
                col2: P_col2.getInt(plot),
                row1: P_rows[0].getInt(plot),
                row4: P_rows[3].getInt(plot),
                histogram: digestLongs(hist),
                pixels: digestInts(plot.getProcessor().getPixels()),
                xValues: digestInts(quantise(plot.getXValues())),
                capN: sq(caption.N),
                capMin: sq(caption.Min),
                capMean: sq(caption.Mean),
                capMax: sq(caption.Max),
                capStdDev: sq(caption.StdDev),
                capMode: sq(caption.Mode)
            }, i2 === 0
               ? "HistogramPlot.java:52-146 and :285-342 -- drawn into a 300x246 RGB canvas "
               + "made by NewImage.createRGBImage at :40; the six captions are the strings "
               + "drawText:332-337 hands to ip.drawString"
               : null);
        } catch (e) {
            emitThrew(base, e, false);
        }
    }
})();

function hd2s(d) {
    // `HistogramPlot.d2s:344-349` -- `IJ.d2s(d,0)` on an integral value, `IJ.d2s(d,3,8)`
    // otherwise. Not `IJ.d2s` on its own, and the two disagree on every non-integer.
    if ((d | 0) === d) return "" + IJ.d2s(d, 0);
    return "" + IJ.d2s(d, 3, 8);
}
function modeCount(st, hist) {
    // `drawText:322-331` -- the ` (count)` suffix, with a `*` when the modal count is not
    // unique, and dropped whole when the result is longer than twelve characters.
    //
    // `Number(...)` ON BOTH SIDES, AND #569 IS WHY. `hist` is a Java `long[]` and
    // `st.maxCount` an `int`; under Nashorn the first arrives as a boxed value and `===`
    // against a JS number is **false for every element**, so `m` stayed 0 and this helper
    // reported *unique* on every specimen in the table. The `pixels` digest two cells over
    // is drawn by ij1's own `drawText` and carries the `*`, so the reference disagreed
    // with itself and the port that reproduced the pixels failed the caption. A cell a
    // script computes is not a cell the oracle answered -- `==` would have worked here and
    // `Number()` is spelled because it says which conversion is meant.
    var s = " (" + st.maxCount + ")", m = 0, t;
    for (t = 0; t < hist.length; t++) {
        if (Number(hist[t]) === Number(st.maxCount)) m++;
        if (m > 1) break;
    }
    if (m > 1) s = s + "*";
    if (s.length > 12) s = "";
    return s;
}
function quantise(doubles) {
    // `getXValues` returns doubles; digesting them as ints would hide a fractional bin, so
    // each is scaled by 2^10 and floored before the digest. Lossy on purpose and stated.
    var out = [], t;
    for (t = 0; t < doubles.length; t++) out.push(Math.floor(doubles[t] * 1024));
    return out;
}

// ---------------------------------------------------------------------------
// 8. table -- the column heading that decides whether the macro language sees anything
// ---------------------------------------------------------------------------
// GATED: the heading is `HistogramWindow.getResultsTable():508` and reaching it means
// constructing the window. The rule is one comparison on a number this table already
// carries, so it is derived here from `stats.binSize` and the derivation is the finding.
step("table");
(function () {
    var i2, name, imp, plot, base, st, heading;
    for (i2 = 0; i2 < SPECIMEN_ORDER.length; i2++) {
        name = SPECIMEN_ORDER[i2];
        imp = build(name);
        plot = new HistogramPlot();
        plot.draw(imp, 256, 0.0, 0.0, 0);
        st = P_stats.get(plot);
        heading = st.binSize === 1.0 ? "value" : "bin start";
        base = baseFor("table", name, "HistogramWindow:508", "-");
        emit(base, {
            binSize: d2s(st.binSize),
            vheading: sq(heading),
            valueColumnExists: heading === "value",
            xValuesSet: heading === "value",
            yValuesSet: heading === "value"
        }, i2 === 0
           ? "HistogramWindow.java:508 names the column, HistogramPlot.java:374 asks for "
           + "\"value\", and :380 is catch (Exception e) {} -- so a bin width other than 1 "
           + "costs the plot both macro properties and logs nothing"
           : null);
    }
})();

// ---------------------------------------------------------------------------
// Restore, write
// ---------------------------------------------------------------------------
IJ_altDown.setBoolean(null, ALT_INITIAL);
IJ_macroRunning.setBoolean(null, MACRO_RUNNING_INITIAL);
Macro.setOptions(null);
HistogramWindow.nBins = NBINS_INITIAL;

var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(new File_(OUT)), "UTF-8"));
w.write(COLUMNS.join("\t")); w.newLine();
for (i = 0; i < ROWS.length; i++) { w.write(ROWS[i]); w.newLine(); }
w.flush(); w.close();

var after = prefKeys(), beforeSet = {}, foreign = [];
for (k = 0; k < PREF_KEYS_BEFORE.length; k++) beforeSet["" + PREF_KEYS_BEFORE[k]] = true;
for (k = 0; k < after.length; k++) {
    if (!beforeSet["" + after[k]]) foreign.push("" + after[k]);
}

var env = [];
function envRow(key, value) { env.push(key + "\t" + cell(value)); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", after.length);
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread_.currentThread().getName());
envRow("headless", "" + System_.getProperty("java.awt.headless"));
envRow("windows.open", WindowManager.getWindowCount());
envRow("guiScale", d2s(Prefs.getGuiScale()));
envRow("measurements", Analyzer.getMeasurements());
envRow("precision", Analyzer.getPrecision());
envRow("macroRunning.initial", MACRO_RUNNING_INITIAL);
envRow("macroRunning.final", IJ.macroRunning());
envRow("alt.initial", ALT_INITIAL);
envRow("alt.final", IJ.altKeyDown());
envRow("macro.options", jstr(Macro.getOptions()));
envRow("windowNBins.initial", NBINS_INITIAL);
envRow("windowNBins.final", HistogramWindow.nBins);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("doorStates", 5);
envRow("setupOptions", SETUP_OPTIONS.length);
envRow("seedOptions", SEED_OPTIONS.length);
envRow("seedMacroStates", 2);
envRow("rangeDepths", RANGE_16BIT.length);
envRow("rows", ROWS.length);
envRow("rows.ok", okCount);
envRow("rows.raised", raisedCount);
envRow("rows.threw", threwCount);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(new File_(ENV)), "UTF-8"));
we.write("key\tvalue"); we.newLine();
for (i = 0; i < env.length; i++) { we.write(env[i]); we.newLine(); }
we.flush(); we.close();

step("wrote " + ROWS.length + " rows to " + OUT);
step("prefs: " + PREF_KEYS_BEFORE.length + " -> " + after.length + " keys, foreign="
     + (foreign.length === 0 ? "none" : foreign.join(",")));
step("cases: " + okCount + " OK, " + raisedCount + " raised, " + threwCount + " threw");
System_.exit(0);
