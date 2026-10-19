// What ij1 makes of `Image > Stacks > Plot Z-axis Profile`, measured by ij1 itself with no
// Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/z_axis_profiler_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/z_axis_profiler_reference.js
//   .venv/Scripts/python.exe tools/z_axis_profiler_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/z-axis-profile-reference.tsv` and `-env.tsv`, which
// `tools/z_axis_profiler_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/z-axis-profile-rows.md`
// ([#409](https://github.com/aseeber/PyFiji/issues/409)).
//
// NOTHING PUTS A WINDOW ON THIS DESKTOP, AND TWO STATEMENTS HAD TO BE STEERED ROUND
// ================================================================================
// `ZAxisProfiler.run` is **not driven**. Its third statement is `plot.show()` (`:51`), and
// `ij.gui.PlotWindow` is an `ImageWindow` subclass — a real `java.awt.Frame` — with no macro
// arm to take instead, unlike `ImagePlus.show()`. So the door here is `getPlot()`, which is
// public, returns the `Plot` object without ever showing it, and is the whole of the row bar
// `run`'s four statements. `run`'s one branch that is not `getPlot` is the `stackSize<2`
// guard at `:42-45`, which is transcription carrying a citation on both sides.
//
// The second is `getHyperstackProfile:161`'s `GenericDialog`. Every four-dimensional
// hyperstack reaches it — `options==null && slices>1 && frames>1 && firstTime` is exactly a
// click — and a modal AWT dialog on this desktop is the thing this loop must not build. The
// thread is renamed `Run$_zaxis` and `Macro.setOptions` is set, so `showDialog()` is
// `dispose(); return;` (`GenericDialog.java:1509-1512`) and no peer is ever realised. That is
// `tools/montage_reference.js:102`'s precondition, and here it is the difference between a
// measured arm and a hung oracle.
//
// WHAT IS BEING MEASURED, AND HOW MUCH OF IT PYFIJI CAN ANSWER
// ===========================================================
// `getPlot` spends `:56-65` on the profile, `:68-96` on the x axis, `:98-103` on the title
// and `:105-141` on the `ij.gui.Plot` this tree has no module for. Everything but the first
// is arithmetic PyFiji owns, and the profile is what the row's refusal costs:
// `ZAxisProfiler.java:252` is `analyzer.saveResults(stats, roi)`, whose first statement
// reaches `ResultsTable.setDefaultHeadings`. So the `profile` group's cells are the measured
// statement of the absence and `--compare` reports them **gated** rather than agreeing.
//
// THE PREFERENCES ARE NOT LOADED, AND ON THIS ROW THAT DECIDES A CELL
// ==================================================================
// #89's rule in #426's sharper form — the witness is the key **set**, because a class's own
// static initialiser can write keys having read nothing. It is not hygiene here:
// `Analyzer.getMeasurements()` is `Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)`
// (`Analyzer.java:40`, `:212`), and `getZAxisProfile:223` reads it into the word every
// `ImageStatistics` call on this path is made with. A run that had loaded this machine's
// `IJ_Prefs.txt` would have measured the team's *Set Measurements* dialog instead of ij1's
// default, and `analyzer.measurements` in the env table is what says it did not.
//
// NASHORN, ES5.1 — no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
// is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var WindowManager = Java.type("ij.WindowManager");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ZAxisProfiler = Java.type("ij.plugin.ZAxisProfiler");
var ProfilePlot = Java.type("ij.gui.ProfilePlot");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var Calibration = Java.type("ij.measure.Calibration");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var Line = Java.type("ij.gui.Line");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var Objects_ = Java.type("java.util.Objects");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/z-axis-profile-reference.tsv";
var ENV = REPO + "/docs/wayfinder/z-axis-profile-env.tsv";

function step(msg) { System.out.println("[z-axis-profile] " + msg); }

// The ambient state, read before anything else.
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

Thread.currentThread().setName("Run$_zaxis");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection.
//
// Five private fields and one private static. `imp` and `isPlotMaker` are what `run:41,46`
// writes before it asks for the plot, so setting them by hand is the click's own state minus
// `IJ.getImage()` — which is the one statement in this class that can call `System.exit(0)`
// on a JVM with no image and no ImageJ instance (`docs/agents/measuring.md` §the exit hazard).
// `choice` is `private static` (`:16`), so a case that did not put it back would measure the
// cases before it: the hyperstack dialog writes it at `:166`.
var IMP_F = ZAxisProfiler.class.getDeclaredField("imp");
IMP_F.setAccessible(true);
var PLOTMAKER_F = ZAxisProfiler.class.getDeclaredField("isPlotMaker");
PLOTMAKER_F.setAccessible(true);
var TIMEPROFILE_F = ZAxisProfiler.class.getDeclaredField("timeProfile");
TIMEPROFILE_F.setAccessible(true);
var SHOWINGDIALOG_F = ZAxisProfiler.class.getDeclaredField("showingDialog");
SHOWINGDIALOG_F.setAccessible(true);
var FIRSTTIME_F = ZAxisProfiler.class.getDeclaredField("firstTime");
FIRSTTIME_F.setAccessible(true);
var CHOICE_F = ZAxisProfiler.class.getDeclaredField("choice");
CHOICE_F.setAccessible(true);
var CHOICES_F = ZAxisProfiler.class.getDeclaredField("choices");
CHOICES_F.setAccessible(true);
var CHOICE_INITIAL = "" + CHOICE_F.get(null);

function resetStatics() {
    CHOICE_F.set(null, CHOICE_INITIAL);
    ProfilePlot.setMinAndMax(0.0, 0.0);
    setOptions(null);
    WindowManager.setTempCurrentImage(null);
}

// ---------------------------------------------------------------------------
// The specimens.
//
// `[bits, slices, h, w, nc, nz, nt]`, with the pixel at (slice, x, y) given by `valueAt`
// below — a **rule** rather than a fill-rectangle list, which is `grouped_z_project`'s shape
// and for its reason: a stack wants a value per plane. The rule is mirrored character for
// character in the survey and `in_md5` is what says the two agree.
//
//   z8     8-bit, 7 slices. The ordinary stack, and the only specimen every calibration is
//          driven against.
//   z16    16-bit, 5 slices, values above 255 so a byte-wide histogram would be visible.
//   f32    32-bit, 4 slices, carrying a negative and a fractional value — the arm where
//          `stats.mean` is a float mean of floats rather than of histogram bins.
//   rgb    24-bit, 3 slices. `ColorStatistics` means a **brightness**, so this specimen's
//          profile is not any channel's.
//   t5     8-bit, 5 planes declared `1 x 1 x 5` — a t-series, so `:215` makes `timeProfile`
//          true on an image `isHyperStack()` says is not one. The only way to reach the
//          frame-interval arm of the x axis without the dialog.
//   hyz    2 channels x 3 z x 1 t. Four dimensions, so `getHyperstackProfile` — and
//          `frames>1` is false, so it is the hyperstack arm that does **not** ask.
//   hyper  2 x 3 z x 2 t. The arm that asks, and the reason this script renames its thread.
//   one    a single image. `getPlot` works on it; `run:42-45` is what does not.
var SPECIMENS = {
    "z8": [8, 7, 5, 6, 1, 7, 1],
    "z16": [16, 5, 4, 4, 1, 5, 1],
    "f32": [32, 4, 3, 5, 1, 4, 1],
    "rgb": [24, 3, 4, 4, 1, 3, 1],
    "t5": [8, 5, 4, 5, 1, 1, 5],
    "hyz": [8, 6, 4, 5, 2, 3, 1],
    "hyper": [8, 12, 4, 5, 2, 3, 2],
    "one": [8, 1, 4, 4, 1, 1, 1]
};
var SPECIMEN_ORDER = ["z8", "z16", "f32", "rgb", "t5", "hyz", "hyper", "one"];

function valueAt(name, s, x, y) {
    if (name === "f32") return (s * 2.5) + (x * 0.25) - (y * 1.5);
    if (name === "z16") return (s * 4099 + x * 313 + y * 37) % 65536;
    if (name === "rgb") return ((s * 40 + x * 9) % 256) * 65536
                             + ((s * 17 + y * 11) % 256) * 256
                             + ((s * 5 + x * 3 + y * 7) % 256);
    if (name === "z8") return (s * 7 + x * 3 + y) % 256;
    if (name === "t5") return (s * 23 + x * 5 + y * 3) % 256;
    if (name === "hyz") return (s * 19 + x * 3 + y * 2) % 256;
    if (name === "one") return (x * 7 + y * 3) % 256;
    return (s * 11 + x * 3 + y) % 256;                     // hyper
}

function newProcessor(bits, w, h) {
    if (bits === 8) return new ByteProcessor(w, h);
    if (bits === 16) return new ShortProcessor(w, h);
    if (bits === 32) return new FloatProcessor(w, h);
    return new ColorProcessor(w, h);
}

function build(name) {
    var s = SPECIMENS[name];
    var bits = s[0], n = s[1], h = s[2], w = s[3];
    var stack = new ImageStack(w, h);
    for (var k = 1; k <= n; k++) {
        var ip = newProcessor(bits, w, h);
        for (var y = 0; y < h; y++) {
            for (var x = 0; x < w; x++) {
                var v = valueAt(name, k, x, y);
                if (bits === 32) ip.setf(x, y, v);
                else ip.set(x, y, v | 0);
            }
        }
        stack.addSlice(null, ip);
    }
    var imp = new ImagePlus(name, stack);
    imp.setDimensions(s[4], s[5], s[6]);
    return imp;
}

// ---------------------------------------------------------------------------
// The calibrations.
//
// Eight recipes over the six `Calibration` fields `getPlot:71-94` can read, mirrored in the
// survey. `cal.scaled()` is `pixelWidth!=1 || pixelHeight!=1 || pixelDepth!=1 ||
// !unit.equals("pixel")` (`Calibration.java:296-298`), so **setting the unit alone makes an
// image scaled** — which is why `zdep0` and `fr0` can reach the two zero arms at all.
//
//   raw     nothing. `cal.scaled()` false, so `:74`'s whole block is skipped.
//   space   a spatial calibration with the default `pixelDepth` of 1.0.
//   depth   `pixelDepth=1.3`, `zOrigin=3.0` — the z arm with both its numbers moved, and
//           **1.3 rather than a round number on purpose**: `:85` assigns `(float)
//           cal.pixelDepth` into a `double`, so the series is built from the float32
//           neighbour of 1.3 and not from 1.3, and `:96` narrows the product again. At an
//           exact spacing the two roundings agree on every element and the cast is
//           invisible; at this one they part, which is what `MUTANTS_WORTH` counts.
//   zunit   a `zUnit` of its own, which `getZUnit` prefers over `unit` (`:153-156`).
//   zdep0   `pixelDepth=0.0` — `:87-88`, where the label goes back to `Slice`.
//   frame   `frameInterval=0.3`, `timeUnit=sec` — the time arm, and `0.3` for `depth`'s
//           reason: it is the `:76` cast's own specimen.
//   fr0     `frameInterval=0.0` — `:78-79`, where the label goes back to `Frame`.
//   dense   a `STRAIGHT_LINE` density calibration, whose `getCTable()` is **not** null. The
//           one recipe PyFiji's `image_statistics` refuses on, and it is here so that the
//           narrowing #409 made to that guard has a measured negative beside it: every other
//           recipe hands the statistics a `Calibration` too.
var CALIBRATIONS = ["raw", "space", "depth", "zunit", "zdep0", "frame", "fr0", "dense"];

function calibrate(imp, name) {
    if (name === "raw") return;
    var cal = imp.getCalibration();
    cal.setUnit("micron");
    if (name === "space") { cal.pixelWidth = 0.5; cal.pixelHeight = 0.25; }
    if (name === "depth") { cal.pixelWidth = 0.5; cal.pixelHeight = 0.5;
                            cal.pixelDepth = 1.3; cal.zOrigin = 3.0; }
    if (name === "zunit") { cal.pixelDepth = 1.5; cal.setZUnit("nm"); }
    if (name === "zdep0") { cal.pixelWidth = 0.5; cal.pixelDepth = 0.0; }
    if (name === "frame") { cal.frameInterval = 0.3; cal.setTimeUnit("sec"); }
    if (name === "fr0") { cal.pixelWidth = 0.5; cal.frameInterval = 0.0; }
    if (name === "dense") {
        cal.pixelWidth = 0.5;
        cal.setFunction(Calibration.STRAIGHT_LINE,
                        Java.to([0.0, 2.0], "double[]"), "gray value");
    }
    imp.setCalibration(cal);
}

// The selections. `getPlot:99-102` reads only the **bounds**, so a line's title is its
// bounding box's origin and not its first endpoint — which is why `line` is here beside
// `rect` rather than only for the profile it changes.
function makeRoi(name) {
    if (name === "none") return null;
    if (name === "rect") return new Roi(1, 1, 3, 2);
    if (name === "oval") return new OvalRoi(1, 0, 4, 4);
    return new Line(1, 1, 4, 3);                           // line
}

// ---------------------------------------------------------------------------
// The cases. `[specimen, calibration, roi, macro options, note]`.
var CASES = [
    ["z8", "raw", "none", "", "the plain click: no calibration, no selection"],
    ["z8", "raw", "rect", "", "getPlot:100-101 -- the bounds' origin, not the image's"],
    ["z8", "raw", "oval", "", "a mask: the mean counts inside the shape, the title the box"],
    ["z8", "raw", "line", "", "the ij.gui.ProfilePlot arm at :265, and a title from bounds"],
    ["z8", "space", "none", "", "scaled with the default pixelDepth of 1.0"],
    ["z8", "depth", "none", "", "getPlot:85-91 -- calFactor (float)1.3 and origin 3.0"],
    ["z8", "zunit", "none", "", "getZUnit prefers zUnit over unit (Calibration.java:153-156)"],
    ["z8", "zdep0", "none", "", "getPlot:86-88 -- a scaled image whose label is still Slice"],
    ["z8", "frame", "none", "", "a frame interval on a z profile: :75 is false, so unread"],
    ["z8", "fr0", "none", "", "the same, with the interval zero"],
    ["z8", "dense", "none", "", "a density calibration: the cTable PyFiji refuses on"],
    ["z16", "raw", "none", "", "16-bit, values above 255"],
    ["z16", "depth", "rect", "", "the z arm and a selection together"],
    ["f32", "raw", "none", "", "a float mean of floats, not of histogram bins"],
    ["f32", "depth", "none", "", "the same with the z axis moved"],
    ["rgb", "raw", "none", "", "ColorStatistics means a brightness, not a channel"],
    ["rgb", "raw", "rect", "", "the same inside a selection"],
    ["t5", "raw", "none", "", "getZAxisProfile:215 -- timeProfile true on a 1x1xN image"],
    ["t5", "frame", "none", "", "getPlot:76-83 -- calFactor is a (float) cast of 0.1"],
    ["t5", "fr0", "none", "", "getPlot:78-79 -- zero interval, so the label is Frame"],
    ["t5", "depth", "none", "", "timeProfile with no interval set: the depth is not read"],
    ["one", "raw", "none", "", "one slice. getPlot works; run:42-45 is the guard that does not"],
    ["hyz", "raw", "none", "", "four dimensions, frames==1: the hyperstack arm that does not ask"],
    ["hyz", "depth", "none", "", "the same, calibrated"],
    ["hyper", "raw", "none", "profile=z-axis",
     "getHyperstackProfile:159-167 -- the dialog, answered z-axis"],
    ["hyper", "raw", "none", "profile=time",
     "the same dialog answered time: size becomes the frame count"],
    ["hyper", "frame", "none", "profile=time",
     "a time profile of a calibrated hyperstack -- the only case that reads frameInterval"],
    ["hyper", "depth", "none", "profile=z-axis", "and the z arm of the same image"]
];

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "dims", "cal", "roi", "options", "in_md5",
               "outcome", "field", "value", "note"];
var rows = [];
function row(r) {
    var cells = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = r[COLUMNS[i]];
        v = (v === undefined || v === null || v === "") ? "-" : "" + v;
        v = v.split("\t").join("\\t").split("\n").join("\\n");
        cells.push(v);
    }
    rows.push(cells.join("\t"));
}

var HEX = "0123456789abcdef";
function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xff;
        s += HEX.charAt(b >> 4) + HEX.charAt(b & 0xf);
    }
    return s;
}

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python
// side recovers the same 64 bits.
function d2s(v) { return "" + Double_.toString(v); }

// **`"" + aJavaDouble` is not `Double.toString(it)` in Nashorn** — the conversion goes
// through a JS number and prints `15` for `15.0`. Every reflected field goes through this.
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

// A `float[]` as its raw 32-bit patterns, comma-joined. **Bits and not decimals**: the x
// values come out of a `(float)` narrowing of a `double` product (`:96`) and the y values out
// of `(float)stats.mean`, so a cell written as text would compare two different roundings of
// the same number. Every array this table carries is at most twelve long, so the whole of it
// is written rather than a digest of it — a digest says "different" and nothing else.
function bitsOf(arr) {
    if (arr === null) return "null";
    var out = [];
    for (var i = 0; i < arr.length; i++) out.push("" + Float_.floatToRawIntBits(arr[i]));
    return out.join(",");
}

// Every plane in stack order, as one digest — Java's own byte order throughout.
function digest(imp) {
    var md = MessageDigest.getInstance("MD5");
    var stack = imp.getStack();
    var bits = imp.getBitDepth();
    for (var n = 1; n <= stack.getSize(); n++) {
        var px = stack.getProcessor(n).getPixels();
        var buf;
        if (bits === 8) {
            buf = ByteBuffer.allocate(px.length);
            buf.put(px);
        } else if (bits === 16) {
            buf = ByteBuffer.allocate(px.length * 2).order(ByteOrder.BIG_ENDIAN);
            buf.asShortBuffer().put(px);
        } else if (bits === 32) {
            buf = ByteBuffer.allocate(px.length * 4).order(ByteOrder.BIG_ENDIAN);
            buf.asFloatBuffer().put(px);
        } else {
            buf = ByteBuffer.allocate(px.length * 4).order(ByteOrder.BIG_ENDIAN);
            buf.asIntBuffer().put(px);
        }
        md.update(buf.array());
    }
    return hex(md.digest());
}

var IN_MD5 = {};
for (var mi = 0; mi < SPECIMEN_ORDER.length; mi++)
    IN_MD5[SPECIMEN_ORDER[mi]] = digest(build(SPECIMEN_ORDER[mi]));

var okCount = 0;
var threwCount = 0;

function emit(base, fields) {
    base.outcome = "OK";
    var note = base.note;
    for (var i = 0; i < fields.length; i++) {
        base.field = fields[i][0];
        base.value = fields[i][1];
        base.note = i === 0 ? note : "";
        row(base);
    }
    base.note = note;
    okCount++;
}

function emitThrew(base, e) {
    base.outcome = "THREW";
    base.field = "exception";
    base.value = ("" + e).split(":")[0].split("(")[0];
    row(base);
    threwCount++;
}

function baseFor(group, c) {
    var s = SPECIMENS[c[0]];
    return {group: group, specimen: c[0], bits: s[0],
            dims: s[4] + "," + s[5] + "," + s[6], cal: c[1], roi: c[2],
            options: c[3] === "" ? "(none)" : c[3], in_md5: IN_MD5[c[0]], note: c[4]};
}

// ------------------------------------------------------------------ 1. statics
//
// The class's whole static state plus the three foreign statics `getPlot` reads. Every
// constant in `ij1/z_axis_profiler.py` is one of these, and `analyzer.measurements` is the
// one that would have been this machine's if the preferences had loaded.
step("statics");
resetStatics();
var choicesArr = CHOICES_F.get(null);
emit({group: "statics", specimen: "-", cal: "-", roi: "-",
      note: "ZAxisProfiler.java:15-16 and the three statics getPlot reads"},
     [["choices.length", "" + choicesArr.length],
      ["choices[0]", "" + choicesArr[0]],
      ["choices[1]", "" + choicesArr[1]],
      ["choice.initial", CHOICE_INITIAL],
      ["firstTime.initial", jstr(FIRSTTIME_F.get(new ZAxisProfiler()))],
      ["timeProfile.initial", jstr(TIMEPROFILE_F.get(new ZAxisProfiler()))],
      ["showingDialog.initial", jstr(SHOWINGDIALOG_F.get(new ZAxisProfiler()))],
      ["isPlotMaker.initial", jstr(PLOTMAKER_F.get(new ZAxisProfiler()))],
      ["Analyzer.getMeasurements", "" + Analyzer.getMeasurements()],
      ["ProfilePlot.getFixedMin", d2s(ProfilePlot.getFixedMin())],
      ["ProfilePlot.getFixedMax", d2s(ProfilePlot.getFixedMax())],
      ["ImageProcessor.NO_THRESHOLD", d2s(ImageProcessor.NO_THRESHOLD)]]);

// ------------------------------------------------------------------ 2. plot / 3. profile
//
// One drive per case, two groups out of it: `plot` is what PyFiji answers and `profile` is
// what the refusal costs. They are separate groups rather than separate columns so that
// `--compare`'s gated count is a count of *cells the mechanism owns* and not of cases.
step("plot and profile over " + CASES.length + " cases");
var driven = 0;
for (var ci = 0; ci < CASES.length; ci++) {
    var c = CASES[ci];
    resetStatics();
    var imp = build(c[0]);
    calibrate(imp, c[1]);
    var roi = makeRoi(c[2]);
    if (roi !== null) imp.setRoi(roi);
    setOptions(c[3] === "" ? null : c[3]);
    var pb = baseFor("plot", c);
    var fb = baseFor("profile", c);
    driven++;
    try {
        var zap = new ZAxisProfiler();
        IMP_F.set(zap, imp);
        PLOTMAKER_F.set(zap, true);
        var plot = zap.getPlot();
        if (plot === null) {
            emit(pb, [["plot", "null"]]);
            emit(fb, [["profile", "null"]]);
            continue;
        }
        var xs = plot.getXValues();
        var ys = plot.getYValues();
        emit(pb, [["n", "" + xs.length],
                  ["title", "" + plot.getTitle()],
                  ["xLabel", jstr(plot.getLabel("x".charCodeAt(0)))],
                  ["yLabel", jstr(plot.getLabel("y".charCodeAt(0)))],
                  ["timeProfile", jstr(TIMEPROFILE_F.get(zap))],
                  ["showingDialog", jstr(SHOWINGDIALOG_F.get(zap))],
                  ["choice.after", jstr(CHOICE_F.get(null))],
                  ["x.bits", bitsOf(xs)]]);
        // `firstTime` belongs to the **gated** group and not to `plot`: `:141` writes it
        // false at the bottom of `getPlot`, thirty-six statements below the constructor and
        // two methods below the refusal, so a port that stops at `:252` still has it true.
        // Putting it in `plot` would have been a cell that disagrees for the same reason
        // every `profile` cell is gated, reported as a defect.
        emit(fb, [["y.bits", bitsOf(ys)],
                  ["y.first", d2s(ys[0])],
                  ["y.last", d2s(ys[ys.length - 1])],
                  ["firstTime.after", jstr(FIRSTTIME_F.get(zap))]]);
    } catch (e) {
        emitThrew(pb, e);
        emitThrew(fb, e);
    }
}
resetStatics();

// ------------------------------------------------------------------ 4. cell
//
// ADR 0014's two specimens, rebuilt from `command_effects.js:1922-1955`'s arithmetic, and
// the **whole row** driven through `IJ.run` with `PlotWindow.noTicks` at its declared value
// and at the value `Edit > Options > Plots...` leaves behind. Added by
// [#587](https://github.com/aseeber/PyFiji/issues/587), the ticket that made the row finish.
//
// **This is the group that drives `run` rather than `getPlot`**, which the header above says
// is not driven — and the header is still right about why. What changed is
// `Interpreter.batchMode`: `Plot.show:1641` tests `Interpreter.isBatchMode()` and takes
// `setTempCurrentImage` instead of `new PlotWindow`, so `run`'s third statement constructs
// nothing on the screen. Without the flag this group would open four real frames and the
// whole file would move from `neither` to `fiji-session` in `docs/wayfinder/fiji-locks.md`.
// `tools/plot_reference.js`'s own `cell` group is the precedent and says the same thing.
//
// `source` is written first and on purpose: it is this oracle's rebuild of
// `command-effects.tsv:189`'s `pre` digest, so a disagreement there says the two runtimes
// built different input pixels and every cell below it is meaningless.
var Interpreter = Java.type("ij.macro.Interpreter");
var PlotWindow = Java.type("ij.gui.PlotWindow");

function buildCellSpecimen(which) {
    var w = which === "a" ? 64 : 96, h = 64, n = which === "a" ? 17 : 16;
    var st = new ImageStack(w, h);
    for (var z = 1; z <= n; z++) {
        var ip = which === "a" ? new ByteProcessor(w, h) : new ShortProcessor(w, h);
        for (var y = 0; y < h; y++) {
            for (var x = 0; x < w; x++) {
                if (which === "a") {
                    ip.set(x, y, (x * 4 + y * 7 + z * 11) % 256);
                } else {
                    ip.set(x, y, (z === 1) ? 61000 + ((x * 5 + y * 13) % 2000)
                                           : 60000 + ((x * 5 + y * 13 + z * 29) % 5536));
                }
            }
        }
        if (which === "a" && z === 1) {
            ip.set(0, 0, 0); ip.set(1, 0, 255); ip.set(2, 0, 127); ip.set(3, 0, 128);
        }
        if (which === "b" && z === 2) { ip.set(0, 0, 65535); ip.set(1, 0, 60000); }
        st.addSlice("", ip);
    }
    var imp = new ImagePlus("s.tif", st);
    if (which === "b") { imp.setDisplayRange(60000, 65535); }
    // `command_effects.js:2224-2225`'s one-pixel edit, which arms Undo and is outside the
    // selection on both specimens; then `:2218`'s rectangle, which is the whole input the
    // profile is taken over.
    var p = imp.getProcessor();
    p.set(0, 1, (p.get(0, 1) + 1) % (which === "a" ? 256 : 65536));
    imp.setRoi(new Roi(32, 32, 16, 16));
    return imp;
}

step("cell over 4 cases");
Interpreter.batchMode = true;
var CELL_SPECIMENS = ["a", "b"];
for (var si = 0; si < CELL_SPECIMENS.length; si++) {
    for (var ti = 0; ti < 2; ti++) {
        resetStatics();
        var which = CELL_SPECIMENS[si];
        PlotWindow.noTicks = (ti === 1);
        PlotWindow.interpolate = (ti !== 1);
        var src = buildCellSpecimen(which);
        var cb = {group: "cell", specimen: which, bits: which === "a" ? 8 : 16,
                  dims: which === "a" ? "1,17,1" : "1,16,1", cal: "raw",
                  roi: "32,32,16,16",
                  options: "noTicks" + (ti === 1 ? "1" : "0"),
                  in_md5: digest(src),
                  note: ti === 1 ? "the value command-effects.tsv:137 leaves behind" :
                        "the shipped default"};
        var made = null;
        try {
            WindowManager.setTempCurrentImage(src);
            // **`run("")` and not `IJ.run(src, "Plot Z-axis Profile", "")`**, which is the
            // one place this file parts company with `tools/plot_reference.js`'s `cell`
            // group. `IJ.run` goes through `Menus.getCommands()`, and that loads the
            // machine's whole `IJ_Prefs.txt` — 196 keys, measured: the team's *Set
            // Measurements* word among them, which `getZAxisProfile:223` reads into every
            // `ImageStatistics` call on this path. #89's rule is the one this instrument
            // was built on and `prefs.keysAfter` in the env table is what enforces it, so
            // the drive is the plugin's own entry point with the command table untouched.
            // Everything below `run`'s first statement is identical either way.
            new ZAxisProfiler().run("");
            made = Interpreter.getLastBatchModeImage();
            var ccal = made.getCalibration();
            emit(cb, [["source", digest(src)],
                      ["title", "" + made.getTitle()],
                      ["width", "" + made.getWidth()],
                      ["height", "" + made.getHeight()],
                      ["bitDepth", "" + made.getBitDepth()],
                      ["pixels", digest(made)],
                      ["pixelWidth", d2s(ccal.pixelWidth)],
                      ["pixelHeight", d2s(ccal.pixelHeight)],
                      ["thePlot", "" + (made.getProperty("thePlot") !== null)]]);
        } catch (e) {
            emitThrew(cb, e);
        }
        WindowManager.setTempCurrentImage(null);
    }
}
PlotWindow.noTicks = false;
PlotWindow.interpolate = true;
Interpreter.batchMode = false;
resetStatics();

// ---------------------------------------------------------------------------
var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w0.write(rows[wi] + "\n");
    w0.flush();
}
w0.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pi = 0; pi < PREF_KEYS_AFTER.length; pi++) {
    var k0 = PREF_KEYS_AFTER[pi];
    var seen = false;
    for (var pj = 0; pj < PREF_KEYS_BEFORE.length; pj++) {
        if (PREF_KEYS_BEFORE[pj] === k0) { seen = true; break; }
    }
    if (!seen) foreign.push(k0);
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("instrument", "jjs (bundled Zulu 8 JRE), no Fiji running");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("prefs.written", foreign.length === 0 ? "-" : foreign.join(","));
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("analyzer.measurements", "" + Analyzer.getMeasurements());
envRow("choice.initial", CHOICE_INITIAL);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("calibrations", CALIBRATIONS.length);
envRow("cases", CASES.length);
envRow("cases.driven", driven);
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
