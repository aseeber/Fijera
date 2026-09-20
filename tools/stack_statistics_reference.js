// ij1 1.54p reference for ij.plugin.Stack_Statistics, under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/stack_statistics_survey.py --write-synth
//   .venv/Scripts/python.exe tools/stack_statistics_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/stack_statistics_reference.js
//   .venv/Scripts/python.exe tools/stack_statistics_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes docs/wayfinder/stack-statistics-reference.tsv and stack-statistics-env.tsv, which
// tests/test_stack_statistics.py reads back. Findings in
// docs/wayfinder/stack-statistics-rows.md ([#392](https://github.com/aseeber/PyFiji/issues/392)).
//
// WHY THE `limit` GROUP IS THE FIRST GROUP
// ========================================
// `Stack_Statistics.java:15` is
//
//     Analyzer.setMeasurements(measurements | Measurements.LIMIT);
//
// and it is the only statement in ij1 1.54p that turns that bit on without being asked to --
// a grep over `ij/` finds `Functions.java:4739` (the macro `setOption`), `:5835`, and this.
// The three methods behind `new StackStatistics(imp)` then read the bit back
// (`StackStatistics.java:32`, `:164`, `:246`), and every one of them spends it on a
// **conjunction**: `:36` and `:168` are `limitToThreshold && ip.isThreshold()` and `:250` is
// `limitToThreshold && ip.getMinThreshold()!=ImageProcessor.NO_THRESHOLD`, which
// `ImageProcessor.java:804` says is the same test.
//
// So the bit alone is not a guard. This group drives all four corners of
// (bit set or clear) x (threshold set or not) on every specimen, so the claim is a measured
// table rather than a reading of three `if`s.
//
// WHAT `run` IS DRIVEN THROUGH, AND WHY NO WINDOW OPENS
// =====================================================
// `run(String)` opens with `IJ.getImage()`, which is `WindowManager.getCurrentImage()`
// (`IJ.java:1806-1816`) -- and `WindowManager.java:69-76` reads a table keyed by the calling
// **thread**, so `setTempCurrentImage` hands the plugin an image without a window existing.
// It closes with `rt.show("Results")`, and `ResultsTable.java:1083-1084` is
//
//     tp = IJ.getTextPanel();
//     if (tp==null) return;
//
// with `IJ.getTextPanel()` (`IJ.java:730-734`) answering null whenever `ij` is null, which it
// is here. So the whole plugin runs, end to end, one statement short of a text window.
//
// NASHORN, ES5.1 -- no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var StackStatistics = Java.type("ij.process.StackStatistics");
var StackStatisticsPlugin = Java.type("ij.plugin.Stack_Statistics");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var Measurements = Java.type("ij.measure.Measurements");
var WindowManager = Java.type("ij.WindowManager");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var LineRoi = Java.type("ij.gui.Line");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/stack-statistics-reference.tsv";
var ENV = REPO + "/docs/wayfinder/stack-statistics-env.tsv";

function step(msg) { System.out.println("[stack-statistics] " + msg); }

// The ambient state, read before anything else -- #89's first rule, in #426's sharper form:
// the witness is the **key set** and not the table's size, because `ij.gui.PointRoi`'s static
// initialiser writes two of its own keys having read nothing. A key this script's own classes
// put there is not this desktop's preferences leaking in; a key from anywhere else is.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeys() {
    var t = IJPREFS_FIELD.get(null);
    var keys = [];
    var e = t.keys();
    while (e.hasMoreElements()) keys.push("" + e.nextElement());
    keys.sort();
    return keys;
}
var PREF_KEYS_BEFORE = prefKeys();

// ---------------------------------------------------------------------------
// The specimens. `(bits, slices, h, w, fills)`, a fill being
// `[z0, z1, y0, y1, x0, x1, value]` applied in order over a zero background.
// **Mirrored literally in tools/stack_statistics_survey.py**; `in_md5` is what says the two
// agree, and `--compare` re-derives it before it diffs a single cell.
//
// The dimensions and the values are the experiment:
//
//   * `g8` is **64x64x17, 8-bit**, and `g16` is **96 wide, 64 tall, 16 slices, 16-bit** --
//     the two specimens `docs/wayfinder/command-effects.tsv:192` recorded a click against.
//     Their thresholds below are that row's too. `g8` carries pixels at exactly 51 and 199
//     and `g16` at exactly 61259 and 62009, so the band's own endpoints are graded: ij1's
//     tests are `v>=minThreshold` and `v<=maxThreshold`, both inclusive.
//   * `g8` and `rgb` reach `sum8BitHistograms`, `g16` and `hi16` reach `sum16BitHistograms`,
//     and `f32` is the only specimen here that reaches `doCalculations` -- the one-argument
//     constructor sends nothing else there (`StackStatistics.java:14`, `:22-27`).
//   * `flat8` is single-valued at 77 and its band is 0..50, so **it selects no pixel at all**:
//     `longPixelCount` is 0, `mean` is `0.0/0` and `getRawMinAndMax` walks both ends past
//     each other to `min=255, max=0`.
//   * `one8` has one slice, so `getStackSize()` is 1 and `run`'s `images` term is 1.
//   * `hi16` sits at the top of the 16-bit range, where `binSize` is
//     `(histMax-histMin+1)/256` over a narrow span and `dmode` stops being a pixel value.
//   * `f32` carries a NaN and a +Infinity. Both fail `v>=-Float.MAX_VALUE` or
//     `v<=Float.MAX_VALUE` (`StackStatistics.java:33-34`, `:93`), so neither reaches the
//     extremes scan or the histogram -- the float arm's own exclusion, spelled as pixels.
var SPECIMENS = {
    "g8": [8, 17, 64, 64, [
        [0, 17, 0, 64, 0, 64, 10],
        [0, 17, 0, 32, 0, 32, 90],
        [0, 9, 32, 64, 32, 64, 200],
        [0, 17, 30, 34, 30, 34, 255],
        [5, 6, 10, 50, 10, 50, 51],
        [7, 8, 10, 50, 10, 50, 199],
        [2, 3, 20, 40, 20, 40, 128],
        [0, 1, 0, 1, 0, 1, 0]]],
    "g16": [16, 16, 64, 96, [
        [0, 16, 0, 64, 0, 96, 61000],
        [0, 16, 0, 32, 0, 48, 61259],
        [0, 8, 32, 64, 48, 96, 62009],
        [0, 16, 30, 34, 40, 44, 65535],
        [4, 5, 10, 50, 10, 50, 61600],
        [9, 10, 10, 50, 10, 50, 62500],
        [0, 1, 0, 1, 0, 1, 0]]],
    "f32": [32, 5, 16, 16, [
        [0, 5, 0, 16, 0, 16, 1.5],
        [0, 5, 0, 8, 0, 8, -1000.75],
        [0, 3, 8, 16, 8, 16, 1000000.5],
        [1, 2, 4, 5, 4, 5, 0.0],
        [2, 3, 6, 7, 6, 7, NaN],
        [3, 4, 6, 7, 6, 7, Infinity]]],
    "rgb": [24, 4, 16, 16, [
        [0, 4, 0, 16, 0, 16, 0xFF204060],
        [0, 2, 0, 8, 0, 8, 0xFF80C0FF],
        [0, 4, 7, 9, 7, 9, 0xFFFFFFFF],
        [0, 1, 0, 1, 0, 1, 0xFF000000]]],
    "one8": [8, 1, 8, 8, [
        [0, 1, 0, 8, 0, 8, 30],
        [0, 1, 2, 5, 2, 5, 120],
        [0, 1, 7, 8, 7, 8, 240]]],
    "flat8": [8, 3, 8, 8, [
        [0, 3, 0, 8, 0, 8, 77]]],
    "hi16": [16, 3, 8, 8, [
        [0, 3, 0, 8, 0, 8, 60000],
        [0, 3, 2, 5, 2, 5, 60500],
        [0, 1, 7, 8, 7, 8, 61500]]]
};

var SPECIMEN_ORDER = ["g8", "g16", "f32", "rgb", "one8", "flat8", "hi16"];

// `(lower, upper)` per specimen, and every pair is inside that specimen's own value set.
// **`rgb` is here to be refused**: `ImageProcessor.setThreshold` returns at `:511-512` for a
// `ColorProcessor`, so an RGB stack cannot be thresholded and the `limit` group's two arms
// must therefore agree on it -- the control that says the bit is doing nothing by itself.
var THRESHOLDS = {
    "g8": [51, 199],
    "g16": [61259, 62009],
    "f32": [0.0, 1000.0],
    "rgb": [60, 200],
    "one8": [10, 100],
    "flat8": [0, 50],
    "hi16": [60000, 61000]
};

// `kind, x, y, w, h`. `big*` fit the two 64-tall specimens only; the rest fit every specimen
// here, the smallest of which is 8x8.
//
//   * `line` is the **non-area** selection, and it is the one that makes `run` mutate its
//     image: `:21-24` calls `imp.deleteRoi()` and carries on with no selection.
//   * `oval` is the non-rectangular **area** selection, which is the arm at `:32-37` --
//     a *second* `StackStatistics` with the LIMIT bit taken back out, built for no other
//     reason than to get `%Volume`'s denominator.
var ROIS = {
    "none": null,
    "rect": ["rect", 2, 1, 4, 5],
    "oval": ["oval", 2, 1, 4, 5],
    "line": ["line", 1, 1, 6, 6],
    "bigrect": ["rect", 32, 32, 16, 16],
    "bigoval": ["oval", 32, 32, 16, 16]
};

var ROI_ORDER = ["none", "rect", "oval", "line", "bigrect", "bigoval"];

//: The rois each specimen is driven with. The two 64-tall specimens take the recorded
//: rectangle as well; nothing smaller can hold it.
var SPECIMEN_ROIS = {
    "g8": ["none", "rect", "oval", "line", "bigrect", "bigoval"],
    "g16": ["none", "rect", "oval", "line", "bigrect", "bigoval"],
    "f32": ["none", "rect", "oval", "line"],
    "rgb": ["none", "rect", "oval", "line"],
    "one8": ["none", "rect", "oval", "line"],
    "flat8": ["none", "rect", "oval", "line"],
    "hi16": ["none", "rect", "oval", "line"]
};

// The default measurement word, `Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)`
// (`Analyzer.java:40`), read out of the class rather than spelled -- on a JVM that never
// loaded a preferences file this is the 19 ij1 ships, and the env table records it.
var BASE_MEASUREMENTS = Analyzer.getMeasurements();

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "slices", "roi", "thr", "limit",
               "in_md5", "outcome", "field", "value", "note"];
var rows = [];
function row(r) {
    var cells = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = r[COLUMNS[i]];
        v = (v === undefined || v === null || v === "") ? "-" : "" + v;
        // A tab would split the cell and a newline the row. The headings cell carries tabs
        // by construction -- `ResultsTable.getColumnHeadings` joins with them -- so this is
        // an escape rather than a substitution, and the survey puts them back.
        v = v.split("\t").join("\\t").split("\n").join("\\n");
        cells.push(v);
    }
    rows.push(cells.join("\t"));
}

function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xff;
        if (b < 16) s += "0";
        s += b.toString(16);
    }
    return s;
}

// `Double.toString`, which is the shortest decimal that round-trips -- so `float(cell)` on
// the Python side recovers the same 64 bits. `NaN` and `Infinity` are spelled the way
// `float()` reads them back, which is Java's own spelling.
function d2s(v) { return "" + Double_.toString(v); }

var STACKS = {};
function stackOf(name) {
    if (STACKS[name] !== undefined) return STACKS[name];
    var s = SPECIMENS[name];
    var bits = s[0], nz = s[1], h = s[2], w = s[3], fills = s[4];
    var stack = new ImageStack(w, h);
    for (var z = 0; z < nz; z++) {
        var ip;
        if (bits === 8) ip = new ByteProcessor(w, h);
        else if (bits === 16) ip = new ShortProcessor(w, h);
        else if (bits === 32) ip = new FloatProcessor(w, h);
        else ip = new ColorProcessor(w, h);
        for (var fi = 0; fi < fills.length; fi++) {
            var f = fills[fi];
            if (z < f[0] || z >= f[1]) continue;
            for (var y = f[2]; y < f[3]; y++) {
                for (var x = f[4]; x < f[5]; x++) {
                    if (bits === 32) ip.setf(x, y, f[6]);
                    else ip.set(x, y, f[6] | 0);
                }
            }
        }
        stack.addSlice("s" + (z + 1), ip);
    }
    STACKS[name] = stack;
    return stack;
}

// A fresh `ImagePlus` over the shared stack. Fresh because `run` can delete a selection and
// because `getProcessor()` caches the object a threshold is written onto; shared because
// `ImageStack.getProcessor(n)` builds a new processor per call, so nothing a case does to
// one reaches the next.
function freshImp(name) { return new ImagePlus(name, stackOf(name)); }

var DIGESTS = {};
function digestOf(name) {
    if (DIGESTS[name] !== undefined) return DIGESTS[name];
    var s = SPECIMENS[name];
    var bits = s[0], nz = s[1], h = s[2], w = s[3];
    var per = (bits === 8) ? 1 : ((bits === 16) ? 2 : 4);
    var bb = ByteBuffer.allocate(nz * h * w * per).order(ByteOrder.LITTLE_ENDIAN);
    var stack = stackOf(name);
    for (var z = 1; z <= nz; z++) {
        var px = stack.getProcessor(z).getPixels();
        for (var i = 0; i < w * h; i++) {
            if (bits === 8) bb.put(px[i]);
            else if (bits === 16) bb.putShort(px[i]);
            else if (bits === 32) bb.putFloat(px[i]);
            else bb.putInt(px[i]);
        }
    }
    var d = hex(MessageDigest.getInstance("MD5").digest(bb.array()));
    DIGESTS[name] = d;
    return d;
}

function applyRoi(imp, roiName) {
    var r = ROIS[roiName];
    if (r === null) { imp.deleteRoi(); return; }
    if (r[0] === "rect") imp.setRoi(new Roi(r[1], r[2], r[3], r[4]));
    else if (r[0] === "oval") imp.setRoi(new OvalRoi(r[1], r[2], r[3], r[4]));
    else imp.setRoi(new LineRoi(r[1], r[2], r[3], r[4]));
}

// `ImageProcessor.setThreshold(double,double,int)` and not an `ImagePlus` method: ij1 keeps
// the pair on the processor (`ImageProcessor.java:510-521`), and `imp.getProcessor()` is the
// current slice's -- which is the one all three `StackStatistics` methods read at `:31`,
// `:167` and `:249` before they touch a stack.
function applyThreshold(imp, on, name) {
    if (!on) { imp.getProcessor().resetThreshold(); return; }
    var t = THRESHOLDS[name];
    imp.getProcessor().setThreshold(t[0], t[1], ImageProcessor.NO_LUT_UPDATE);
}

//: The scalars every statistics row reports, in one order, so a group is a block of
//: like-named rows and a diff names the field that moved.
function statFields(st) {
    return [
        ["longPixelCount", "" + st.longPixelCount],
        ["pixelCount", "" + st.pixelCount],
        ["min", d2s(st.min)],
        ["max", d2s(st.max)],
        ["mean", d2s(st.mean)],
        ["stdDev", d2s(st.stdDev)],
        ["median", d2s(st.median)],
        ["mode", "" + st.mode],
        ["dmode", d2s(st.dmode)],
        ["histMin", d2s(st.histMin)],
        ["histMax", d2s(st.histMax)],
        ["binSize", d2s(st.binSize)],
        ["nBins", "" + st.nBins],
        ["maxCount", "" + st.maxCount],
        ["area", d2s(st.area)],
        ["stackStatistics", "" + st.stackStatistics],
        ["histogram.md5", intsDigest(st.histogram)],
        ["histogram16.md5", intsDigest(st.histogram16)]
    ];
}

function intsDigest(arr) {
    if (arr === null) return "null";
    var bb = ByteBuffer.allocate(arr.length * 4).order(ByteOrder.LITTLE_ENDIAN);
    for (var i = 0; i < arr.length; i++) bb.putInt(arr[i]);
    return hex(MessageDigest.getInstance("MD5").digest(bb.array())) + ":" + arr.length;
}

var okCount = 0;
var threwCount = 0;

function emitStats(group, name, roiName, thrOn, limitOn, note) {
    var s = SPECIMENS[name];
    var base = {group: group, specimen: name, bits: s[0], slices: s[1], roi: roiName,
                thr: thrOn ? "band" : "none", limit: limitOn ? "on" : "off",
                in_md5: digestOf(name), note: note};
    var imp = freshImp(name);
    applyRoi(imp, roiName);
    applyThreshold(imp, thrOn, name);
    Analyzer.setMeasurements(limitOn ? (BASE_MEASUREMENTS | Measurements.LIMIT)
                                     : (BASE_MEASUREMENTS & ~Measurements.LIMIT));
    var st = null;
    var threw = null;
    try {
        st = new StackStatistics(imp);
    } catch (e) {
        threw = "" + e;
    }
    Analyzer.setMeasurements(BASE_MEASUREMENTS);
    if (threw !== null) {
        base.outcome = "THREW";
        base.field = "exception";
        base.value = threw;
        row(base);
        threwCount++;
        return;
    }
    base.outcome = "OK";
    var fields = statFields(st);
    for (var i = 0; i < fields.length; i++) {
        base.field = fields[i][0];
        base.value = fields[i][1];
        base.note = (i === 0) ? note : "";
        row(base);
    }
    okCount++;
}

// ------------------------------------------------------------------ 1. limit
//
// The four corners, on every specimen, with no selection. Where the threshold is absent the
// two `limit` arms have to agree cell for cell; where it is present they must not -- except
// on `rgb`, which cannot hold a threshold at all.
step("group limit");
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var nm = SPECIMEN_ORDER[si];
    emitStats("limit", nm, "none", false, false, "the bit clear and no threshold");
    emitStats("limit", nm, "none", false, true, "the bit Stack_Statistics.java:15 sets");
    emitStats("limit", nm, "none", true, false, "a threshold the bit does not read");
    emitStats("limit", nm, "none", true, true, "the conjunction, both halves true");
}

// ------------------------------------------------------------------ 2. stats
//
// `new StackStatistics(imp)` under the word the plugin itself installs, across every
// selection shape. This is the class the row is made of, graded wider than the row reaches.
step("group stats");
for (var si2 = 0; si2 < SPECIMEN_ORDER.length; si2++) {
    var nm2 = SPECIMEN_ORDER[si2];
    var rl = SPECIMEN_ROIS[nm2];
    for (var ri = 0; ri < rl.length; ri++) {
        emitStats("stats", nm2, rl[ri], false, true, "");
        emitStats("stats", nm2, rl[ri], true, true, "");
    }
}

// ------------------------------------------------------------------ 3. row
//
// `Stack_Statistics.run("")` end to end, and the columns it wrote.
//
// `Analyzer.setResultsTable(null)` before each case is what makes a case one row rather than
// row N of a running total: `ResultsTable.java` has no clear that also resets the headings,
// and `:1051-1052` reads a null argument as *a fresh empty one*.
function emitRow(group, name, roiName, thrOn, calib, note) {
    var s = SPECIMENS[name];
    var base = {group: group, specimen: name, bits: s[0], slices: s[1], roi: roiName,
                thr: thrOn ? "band" : "none", limit: calib ? "calibrated" : "-",
                in_md5: digestOf(name), note: note};
    var imp = freshImp(name);
    applyRoi(imp, roiName);
    applyThreshold(imp, thrOn, name);
    if (calib) {
        var cal = imp.getCalibration();
        cal.pixelWidth = 0.5;
        cal.pixelHeight = 0.25;
        cal.pixelDepth = 2.0;
        cal.setUnit("micron");
    }
    Analyzer.setMeasurements(BASE_MEASUREMENTS);
    Analyzer.setResultsTable(null);
    WindowManager.setTempCurrentImage(imp);
    var threw = null;
    try {
        new StackStatisticsPlugin().run("");
    } catch (e) {
        threw = "" + e;
    }
    WindowManager.setTempCurrentImage(null);
    if (threw !== null) {
        base.outcome = "THREW";
        base.field = "exception";
        base.value = threw;
        row(base);
        threwCount++;
        Analyzer.setMeasurements(BASE_MEASUREMENTS);
        return;
    }
    base.outcome = "OK";
    var rt = Analyzer.getResultsTable();
    var out = [];
    out.push(["headings", "" + rt.getColumnHeadings()]);
    out.push(["counter", "" + rt.size()]);
    var headings = rt.getColumnHeadings().split("\t");
    for (var hi = 0; hi < headings.length; hi++) {
        var hname = "" + headings[hi];
        if (hname === "" || hname === " ") continue;
        out.push(["col." + hname, d2s(rt.getValue(hname, 0))]);
    }
    // The two side effects `run` leaves behind, and both are observable without a window:
    // `:21-24` discards a non-area selection outright, and `:17` puts the measurement word
    // back -- so a row that measured with the LIMIT bit on leaves it off.
    out.push(["roi.after", imp.getRoi() === null ? "null" : "" + imp.getRoi().getType()]);
    out.push(["measurements.after", "" + Analyzer.getMeasurements()]);
    for (var oi = 0; oi < out.length; oi++) {
        base.field = out[oi][0];
        base.value = out[oi][1];
        base.note = (oi === 0) ? note : "";
        row(base);
    }
    okCount++;
    Analyzer.setMeasurements(BASE_MEASUREMENTS);
}

step("group row");
for (var si3 = 0; si3 < SPECIMEN_ORDER.length; si3++) {
    var nm3 = SPECIMEN_ORDER[si3];
    var rl3 = SPECIMEN_ROIS[nm3];
    for (var ri3 = 0; ri3 < rl3.length; ri3++) {
        emitRow("row", nm3, rl3[ri3], false, false, "");
        emitRow("row", nm3, rl3[ri3], true, false, "");
    }
}

// ------------------------------------------------------------------ 4. calib
//
// `:40-43` -- `scale` is `pixelWidth*pixelHeight*pixelDepth`, and a scale that is not 1.0
// adds a whole column whose **name carries the unit**. `getUnits()` is the plural form
// (`Calibration.java:173-175`), so the heading reads `Volume(microns^3)` for a `micron` unit.
step("group calib");
emitRow("calib", "g8", "none", false, true, "pixelWidth 0.5, pixelHeight 0.25, pixelDepth 2");
emitRow("calib", "g8", "bigrect", true, true, "the recorded rectangle, calibrated");
emitRow("calib", "g16", "none", true, true, "");
emitRow("calib", "one8", "oval", false, true, "");

// ------------------------------------------------------------------ 5. voxels
//
// `%Volume`'s denominator, which is three different expressions (`:27-37`) and only one of
// them costs a second pass over the stack. Recorded as the three terms rather than as the
// ratio, so a transcription that got the right percentage the wrong way is still visible.
step("group voxels");
function emitVoxels(name, roiName) {
    var s = SPECIMENS[name];
    var imp = freshImp(name);
    applyRoi(imp, roiName);
    var base = {group: "voxels", specimen: name, bits: s[0], slices: s[1], roi: roiName,
                thr: "none", limit: "-", in_md5: digestOf(name), outcome: "OK"};
    var roi = imp.getRoi();
    var arm;
    if (roi !== null && !roi.isArea()) arm = "deleted";
    else if (roi === null) arm = "whole";
    else if (roi.getType() === Roi.RECTANGLE) arm = "bounds";
    else arm = "second-pass";
    base.field = "arm";
    base.value = arm;
    base.note = "which of run:27-37's three denominators";
    row(base);
    base.note = "";
    base.field = "images";
    base.value = "" + imp.getStackSize();
    row(base);
    if (arm === "second-pass") {
        Analyzer.setMeasurements(BASE_MEASUREMENTS & ~Measurements.LIMIT);
        var st2 = new StackStatistics(imp);
        Analyzer.setMeasurements(BASE_MEASUREMENTS);
        base.field = "stackVoxels";
        base.value = d2s(st2.longPixelCount);
        row(base);
    }
    okCount++;
}
for (var si4 = 0; si4 < SPECIMEN_ORDER.length; si4++) {
    var nm4 = SPECIMEN_ORDER[si4];
    var rl4 = SPECIMEN_ROIS[nm4];
    for (var ri4 = 0; ri4 < rl4.length; ri4++) emitVoxels(nm4, rl4[ri4]);
}

// ------------------------------------------------------------------ 6. roi
//
// The selections themselves, because a selection is an **input** to every group above and an
// input nobody measured is a guess. `Line(1,1,6,6)` does not have the 5x5 bounds its
// coordinates span: `Roi.setIntBounds:532-536` takes the open-line subpixel convention, which
// is `floor(x + width + 1.5) - x`, so the box is 6x6 and encloses both endpoints. The `stats`
// group's `line` rows count 36 pixels a slice for that reason and not for the obvious one.
//
// `mask.on` is the count of non-zero bytes in `Roi.getMask()`, which is null for a rectangle
// (ij1's own answer) and null for a line -- so `ImageProcessor.setRoi(Roi)` at `:909-910`
// gives the line its bounding box and no mask at all.
step("group roi");
for (var rn = 0; rn < ROI_ORDER.length; rn++) {
    var rname = ROI_ORDER[rn];
    var base6 = {group: "roi", specimen: "-", bits: "-", slices: "-", roi: rname,
                 thr: "-", limit: "-", in_md5: "-", outcome: "OK"};
    if (ROIS[rname] === null) {
        base6.field = "bounds";
        base6.value = "null";
        row(base6);
        continue;
    }
    var probe = freshImp("g8");
    applyRoi(probe, rname);
    var pr = probe.getRoi();
    var b = pr.getBounds();
    base6.field = "bounds";
    base6.value = b.x + "," + b.y + "," + b.width + "," + b.height;
    base6.note = "Roi.setIntBounds:531-543";
    row(base6);
    base6.note = "";
    base6.field = "type";
    base6.value = "" + pr.getType();
    row(base6);
    base6.field = "isArea";
    base6.value = "" + pr.isArea();
    row(base6);
    var mk = pr.getMask();
    base6.field = "mask.on";
    if (mk === null) {
        base6.value = "null";
    } else {
        var on = 0;
        var mpx = mk.getPixels();
        for (var mi = 0; mi < mpx.length; mi++) if (mpx[mi] !== 0) on++;
        base6.value = on + "/" + mpx.length;
    }
    row(base6);
    okCount++;
}

// ------------------------------------------------------------------ write
var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w.write(rows[wi] + "\n");
    w.flush();
}
w.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pi = 0; pi < PREF_KEYS_AFTER.length; pi++) {
    var k = PREF_KEYS_AFTER[pi];
    var seen = false;
    for (var pj = 0; pj < PREF_KEYS_BEFORE.length; pj++) {
        if (PREF_KEYS_BEFORE[pj] === k) { seen = true; break; }
    }
    if (!seen) foreign.push(k);
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("prefs.loaded", PREF_KEYS_AFTER.length > 0);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("analyzer.measurements", BASE_MEASUREMENTS);
envRow("analyzer.limitBit", Measurements.LIMIT);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("rois", ROI_ORDER.length);
envRow("rows", rows.length);
envRow("rows.ok", okCount);
envRow("rows.threw", threwCount);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("prefs: " + PREF_KEYS_BEFORE.length + " -> " + PREF_KEYS_AFTER.length +
     " keys, foreign=" + (foreign.length === 0 ? "none" : foreign.join(",")));
step("cases: " + okCount + " OK, " + threwCount + " threw");

System.exit(0);
