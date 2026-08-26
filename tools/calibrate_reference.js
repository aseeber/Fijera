// What ij1 1.54p makes of `Image ▸ Type ▸ 8-bit` when *Calibrate* is ticked.
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/calibrate_reference.js
//   .venv/Scripts/python.exe tools/calibrate_survey.py --compare
//
// Writes `docs/wayfinder/calibrate-reference.tsv`, which `tests/test_calibrate.py` reads
// back and compares cell for cell against PyFiji's own calibrated conversion. Findings in
// `docs/wayfinder/the-calibrated-arm.md` ([#224](https://github.com/aseeber/PyFiji/issues/224)).
//
// THE ARM THAT HAS NO REFERENCE, AND WHY IT HAD NONE
// -------------------------------------------------
// `docs/wayfinder/convert-reference.tsv` (#59) was taken against a running Fiji whose
// `Prefs.calibrateConversions` was at its startup value, and that value cannot be anything
// but `false`: both the load and the save are commented out (`Prefs.java:600`, `:633`). So
// every one of its 30-odd rows measures `convertToGray8`'s **else** arm at `:36-37`, and
// the `if` at `:31-35` — the one that reaches `convertAndCalibrate` — has never been
// measured at all. That is not a gap in the table's coverage of its own subject; it is a
// second subject the table's own preconditions exclude, which is why this is a reference of
// its own rather than four more rows over there.
//
// **The field is reachable, and `Options.java:187` is how.** #189 corrected the claim that
// the branch was dead. A session that accepts `Edit ▸ Options ▸ Conversions...` with
// *Calibrate* ticked leaves the static true for every conversion after it, and nothing
// persists it, so this is a **session-scoped** input exactly as `doScaling` is.
//
// THE FIVE THINGS THIS TABLE IS FOR
// --------------------------------
//   1. The pixels. `convertAndCalibrate` scales by the **reset** range and not by the
//      display range, which is the whole behavioural difference from the else arm.
//   2. The display range afterwards, which is put back through the *new* calibration
//      (`:115-116`) and is therefore in calibrated units.
//   3. The calibration function it installs — `STRAIGHT_LINE` with two coefficients and
//      the unit `"8-bit converted"` (`:114`).
//   4. **`setDoScaling(true)` at `:80`**, which is a write that outlives the row and does
//      not come from the dialog -- reached from `Image ▸ Type` rather than from
//      `Edit ▸ Options`, which is why the census that watches that submenu cannot see it.
//
//      **And the `scale` group is what witnesses it.** Every other row starts `doScaling`
//      at ij1's own startup value of `true`, so that the `calib=0` control arm is the same
//      conversion `convert-reference.tsv` measures -- and both `scaling_*` columns then read
//      `true` on every row, so the table cannot see `:80` at all. Starting *all* rows at
//      `false` fixes that and breaks something worse: the else arm at `:36` passes
//      `doScaling` straight into `convertToByte`, so the control arm would silently become
//      the **unscaled** conversion and every "the flag moved the pixels" comparison would be
//      measuring two changes at once. One group of two rows starts `false`; the rest do not.
//   5. The two-point `CurveFitter` fit, in float bit patterns, because a closed form is
//      the difference between transcribing this method and refusing it.
//
// WHY THE STACK ARM IS MEASURED AND NOT ONLY THE ONE ARM
// -----------------------------------------------------
// `convertToGray8` returns to `StackConverter` at `:25-28`, **before** the
// `Prefs.calibrateConversions` test at `:31`, so a stack never reaches the calibrate branch
// through *this* method. It reaches it all the same: **`StackConverter.convertToGray8`
// carries its own copy of the branch** at `StackConverter.java:45-50` and calls straight
// back here. This paragraph said the arm was reachable only from `convertToGray16` (`:72`)
// until the table below disproved it -- `st16`'s two `ic` rows differ, and a stack that
// returned early could not have moved. Kept as a correction rather than silently rewritten,
// because a reading that survives into an instrument's own header is the shape this
// repository distrusts most.
//
// The `cac` group drives the method directly so the arm is measured apart from the guard
// that reaches it, and `stcal16` pins the one order of operations inside it (`:91` before
// `:92`) that no value can witness on its own.

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ImageConverter = Java.type("ij.process.ImageConverter");
var Converter = Java.type("ij.plugin.Converter");
var WindowManager = Java.type("ij.WindowManager");
var Prefs = Java.type("ij.Prefs");
var CurveFitter = Java.type("ij.measure.CurveFitter");
var Calibration = Java.type("ij.measure.Calibration");
var Undo = Java.type("ij.Undo");
var Macro = Java.type("ij.Macro");
var TextPanel = Java.type("ij.text.TextPanel");
var Roi = Java.type("ij.gui.Roi");
var Integer = Java.type("java.lang.Integer");
var Long = Java.type("java.lang.Long");
var Float = Java.type("java.lang.Float");
var Double = Java.type("java.lang.Double");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/calibrate-reference.tsv";

// `measuring.md` §1, with #91's correction: `IJ.log` writes nowhere when both the panel and
// the instance are null, so the private static gets a peerless `TextPanel` and `getText()`
// is the readable end. `convertAndCalibrate` logs its two numbers under `IJ.debugMode`
// (`:117`) and the `dbg` door is here to read them.
var LOG_FIELD = IJ.class.getDeclaredField("logPanel");
LOG_FIELD.setAccessible(true);
var LOG_PANEL = new TextPanel();
LOG_FIELD.set(null, LOG_PANEL);

function clearLog() { LOG_PANEL.clear(); }

function readLog() {
    var t = LOG_PANEL.getText();
    if (t === null || t.length() === 0) return "-";
    return String(t).replace(/[\r\n]+$/, "").replace(/[\r\n]+/g, "\\n");
}

// `IJ.getErrorMessage()` clears as it reads (`IJ.java:868-872`), so it is drained before
// every row and read exactly once after.
function drainError() { IJ.getErrorMessage(); }

function readError() {
    var m = IJ.getErrorMessage();
    return m === null ? "-" : String(m).replace(/[\r\n]+/g, "\\n");
}

var ABORT_FIELD = Macro.class.getDeclaredField("abort");
ABORT_FIELD.setAccessible(true);
function clearAbort() { ABORT_FIELD.set(null, false); }
function readAbort() { return ABORT_FIELD.get(null) ? "true" : "false"; }

// ------------------------------------------------------------------ the specimens
// **The same recipe as `tools/convert32_survey.py`'s `SPECIMENS`**, narrowed to the types
// that can reach the branch, and `in_md5` is what says the two agree. Keeping the recipe
// identical is deliberate: a specimen that is *the same specimen* as the 32-bit table's
// lets the two references be read against each other, which matters here because the
// GRAY16-and-calibrated case detours through `convertToGray32` (`:32-33`) and its outcome
// is that table's subject on the way through.
var SPECIMENS = {
    // 8-bit, and the control: the branch is guarded on `type==GRAY16 || type==GRAY32`
    // (`:30`), so *Calibrate* must make no difference at all here. A reference that only
    // held the rows the flag moves could not say that.
    a8: {bits: 8, d: 1, h: 4, w: 5, title: "plain8", fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255],
        [0, 1, 3, 4, 0, 1, 0]]},
    // Unsigned 16-bit, uncalibrated, autoscaled range. The plain case, and the one PyFiji
    // can reach: `ip.convertToByte(true)` on a `ShortProcessor` is `convertShortToByte`.
    b16: {bits: 16, d: 1, h: 4, w: 5, title: "plain16", fills: [
        [0, 1, 0, 4, 0, 5, 1000], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535],
        [0, 1, 3, 4, 0, 1, 0]]},
    // **The specimen the whole reference turns on.** Its display range is 500..3000 and its
    // pixel extent is 0..65535, so `resetMinAndMax` at `:86` moves the numbers the
    // conversion scales by. In the else arm the same specimen scales by 500..3000; here it
    // scales by 0..65535 and the display range afterwards is a calibrated 500..3000. One
    // specimen, two arms, and every difference between them is visible in three cells.
    b16r: {bits: 16, d: 1, h: 4, w: 5, title: "ranged16", range: [500, 3000], fills: [
        [0, 1, 0, 4, 0, 5, 1000], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535]]},
    // Signed 16-bit — an unsigned image carrying the calibration that subtracts 32,768
    // (`Calibration.java:495-500`). `getCalibration().calibrated()` is **true**, so `:32-33`
    // fires and this row converts to 32-bit first.
    s16: {bits: 16, d: 1, h: 4, w: 5, title: "signed16", cal: {signed: true}, fills: [
        [0, 1, 0, 4, 0, 5, 32768], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535],
        [0, 1, 3, 4, 0, 1, 0]]},
    // A 16-bit calibration that is not the signed one, so `:32-33` fires for a second
    // reason and the two rows can be told apart.
    cal16: {bits: 16, d: 1, h: 4, w: 5, title: "cal16",
            cal: {func: 0, coeff: [100.0, 0.5], unit: "OD"}, fills: [
        [0, 1, 0, 4, 0, 5, 1000], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535]]},
    // 32-bit. `type==GRAY32` passes the guard at `:30` but **not** the inner test at `:32`,
    // so no detour: straight to `convertAndCalibrate` and `ip.convertToByte(true)` on a
    // `FloatProcessor`. Carries a chosen NaN payload, which is why every put below is bulk.
    f32: {bits: 32, d: 1, h: 4, w: 5, title: "float32", fills: [
        [0, 1, 0, 4, 0, 5, 1.5], [0, 1, 0, 4, 3, 5, -12.25],
        [0, 1, 1, 2, 1, 2, ["bits", 0x7FC0DEAD]]]},
    f32r: {bits: 32, d: 1, h: 4, w: 5, title: "float32 ranged", range: [-5.5, 20.25],
           fills: [[0, 1, 0, 4, 0, 5, 1.5], [0, 1, 0, 4, 3, 5, -12.25]]},
    // A stack, for the claim that `:25-28` returns before the flag is ever read.
    st16: {bits: 16, d: 3, h: 3, w: 4, title: "stack16", labels: ["a", "b", "c"], fills: [
        [0, 3, 0, 3, 0, 4, 1000], [0, 1, 0, 3, 0, 2, 40000], [2, 3, 0, 3, 0, 4, 65535]]},
    // **A calibrated 16-bit stack, and it is the only specimen here that exists to pin an
    // order of operations rather than a value.** `:91` disables the density calibration and
    // `:92` constructs a `StackStatistics` that reports calibrated values, so on this
    // specimen the two lines produce raw extremes and either line alone would not. No menu
    // row reaches it — `StackConverter.java:46-47` sends a calibrated 16-bit stack through
    // `convertToGray32` first — so the door is the `public static` method, which ADR 0020's
    // hosted code can call.
    // **A stack whose extremes sit outside a small selection, and it exists because the
    // first attempt at the `roi` group could not discriminate.** `st16`'s minimum is its
    // background and its maximum fills a whole slice, so *every* rectangle contains both and
    // a ROI-restricted histogram answers exactly what a whole-plane scan does. Two rows came
    // back byte-identical and that reads as "the ROI does not matter", which is the wrong
    // conclusion from a specimen that cannot tell. Here 100 and 60000 sit in opposite
    // corners of every slice and the interior is flat, so a 2x1 rectangle at (1,1) excludes
    // both.
    stroi16: {bits: 16, d: 3, h: 3, w: 4, title: "roistack16", fills: [
        [0, 3, 0, 3, 0, 4, 5000], [0, 3, 0, 1, 0, 1, 100], [0, 3, 2, 3, 3, 4, 60000]]},
    stcal16: {bits: 16, d: 3, h: 3, w: 4, title: "calstack16",
              cal: {func: 0, coeff: [100.0, 0.5], unit: "OD"}, fills: [
        [0, 3, 0, 3, 0, 4, 1000], [0, 1, 0, 3, 0, 2, 40000], [2, 3, 0, 3, 0, 4, 65535]]}
};

var SINGLE = ["a8", "b16", "b16r", "s16", "cal16", "f32", "f32r"];
var ORDER = SINGLE.concat(["st16", "stroi16", "stcal16"]);

function fillValue(v) {
    if (v instanceof Array) return Float.intBitsToFloat(v[1] | 0);
    return v;
}

function makeStack(name) {
    var s = SPECIMENS[name];
    var st = ImageStack.create(s.w, s.h, s.d, s.bits);
    for (var fi = 0; fi < s.fills.length; fi++) {
        var f = s.fills[fi], v = fillValue(f[6]);
        for (var z = f[0]; z < f[1]; z++)
            for (var y = f[2]; y < f[3]; y++)
                for (var x = f[4]; x < f[5]; x++)
                    st.setVoxel(x, y, z, v);
    }
    if (s.labels)
        for (var li = 0; li < s.labels.length; li++)
            st.setSliceLabel(s.labels[li], li + 1);
    return st;
}

function makeImage(name) {
    var s = SPECIMENS[name];
    var imp = new ImagePlus(s.title, makeStack(name));
    if (s.cal) {
        // Installed through `setCalibration` and not by mutating the live object, because
        // `setCalibration` copies and runs `setImage` — the step that sets `bitDepth`.
        var cal = imp.getCalibration();
        if (s.cal.signed) cal.setSigned16BitCalibration();
        else cal.setFunction(s.cal.func,
                             s.cal.coeff === null ? null : Java.to(s.cal.coeff, "double[]"),
                             s.cal.unit, false);
        imp.setCalibration(cal);
    }
    // Last, so nothing above can read it back from the same field. `convert32_reference.js`
    // fixes the same order for the same reason.
    if (s.range) imp.getProcessor().setMinAndMax(s.range[0], s.range[1]);
    return imp;
}

// ------------------------------------------------------------------ observables
function md5OfBytes(bytes) {
    var d = MessageDigest.getInstance("MD5");
    d.update(bytes);
    var b = d.digest(), s = "";
    for (var i = 0; i < b.length; i++) {
        var v = b[i] & 0xff;
        s += (v < 16 ? "0" : "") + Integer.toHexString(v);
    }
    return s;
}

// Little-endian, slice 1 first — the bytes numpy's `tobytes()` gives for a
// `(depth, height, width)` array. Every put is a bulk put: reading `px[i]` in Nashorn
// converts through a JS double and a float NaN payload need not survive that.
function stackBytes(st) {
    var bits = st.getBitDepth();
    var n = st.getWidth() * st.getHeight();
    var per = bits == 8 ? 1 : bits == 16 ? 2 : 4;
    var buf = ByteBuffer.allocate(n * per * st.size()).order(ByteOrder.LITTLE_ENDIAN);
    for (var z = 1; z <= st.size(); z++) {
        var px = st.getPixels(z);
        if (bits == 8) buf.put(px);
        else if (bits == 16) buf.asShortBuffer().put(px);
        else if (bits == 32) buf.asFloatBuffer().put(px);
        else buf.asIntBuffer().put(px);
        if (bits != 8) buf.position(buf.position() + n * per);
    }
    return buf;
}

function stackDigest(st) {
    if (st === null || st.size() === 0) return "-";
    return md5OfBytes(stackBytes(st).array());
}

function hex8(v) {
    var s = Integer.toHexString(v | 0);
    while (s.length < 8) s = "0" + s;
    return s;
}

// **A double as its bit pattern, always.** The subject here is a curve fit and a display
// range derived from it, and a decimal rendering of a double both rounds and cannot
// distinguish two NaNs. `js()` beside it is for the cells a human reads.
// **Through `Long.toHexString` and never through JS bitwise operators.** Nashorn applies
// ECMAScript semantics to `>>>` and `|`, which convert to a *32-bit* int and mask the shift
// count by 31 — so `b >>> 32` is `b >>> 0` and `b | 0` truncates. The first draft of this
// function did exactly that and rendered **every** double as sixteen zeros, which is not a
// visible failure: `rangev` beside it still read correctly, and the `fit` group's
// `got === closed` comparison passed because both sides were equally destroyed. It was
// caught by the survey, where PyFiji's own `struct.pack` disagreed with it. A comparison
// between two values that have both been through the same lossy rendering is not a
// measurement, and this is what that looks like when it happens to you.
function hex16(v) {
    var s = Long.toHexString(Double.doubleToRawLongBits(v));
    while (s.length() < 16) s = "0" + s;
    return String(s);
}

function js(v) {
    if (v === null || v === undefined) return "-";
    var d = Number(v);
    if (d !== d) return "nan";
    if (d === Infinity) return "inf";
    if (d === -Infinity) return "-inf";
    return String(java.math.BigDecimal.valueOf(d).stripTrailingZeros().toPlainString());
}

// Nine probes at coordinates computed from the shape alone, so the survey can compute the
// same list without reading it out of the table.
function probeOf(st) {
    if (st === null || st.size() === 0) return "-";
    var w = st.getWidth(), h = st.getHeight(), d = st.size(), bits = st.getBitDepth();
    var pts = [[0, 0, 0], [w - 1, h - 1, 0], [0, 0, d - 1], [w - 1, h - 1, d - 1],
               [Math.floor(w / 2), Math.floor(h / 2), Math.floor(d / 2)],
               [1, 1, 0], [w - 1, 0, 0], [0, h - 1, 0], [1, 0, Math.max(0, d - 1)]];
    var out = [];
    for (var i = 0; i < pts.length; i++) {
        var p = pts[i];
        var v = st.getVoxel(p[0], p[1], p[2]);
        out.push(bits == 32 ? hex8(Float.floatToRawIntBits(v)) : js(v));
    }
    return out.join(";");
}

function calCells(cal) {
    var coeff = cal.getCoefficients();
    var cs = "-";
    if (coeff !== null) {
        var parts = [];
        for (var i = 0; i < coeff.length; i++) parts.push(hex16(coeff[i]));
        cs = parts.join(",");
    }
    return {calfunc: String(cal.getFunction()),
            calcoeff: cs,
            calunit: cal.getValueUnit() === null ? "-" : String(cal.getValueUnit()),
            calibrated: cal.calibrated() ? "true" : "false"};
}

function imageCells(imp) {
    var st = imp.getImageStack();
    // **The calibration is read through `imp` and not through the `cal` the conversion
    // held**, because `setProcessor` runs `setImage` on the installed copy
    // (`ImagePlus.java:2743-2750`) and that is the step that can disable what
    // `convertAndCalibrate` just set. Reading the local would report the intent; reading
    // this reports the outcome, and the two are the same question the 32-bit table's
    // `setimg` group exists for.
    return mix({outcome: "OK",
                bits: String(imp.getBitDepth()),
                type: String(imp.getType()),
                stacksize: String(imp.getStackSize()),
                out_md5: stackDigest(st),
                probe: probeOf(st),
                range: hex16(imp.getDisplayRangeMin()) + "," +
                       hex16(imp.getDisplayRangeMax()),
                rangev: js(imp.getDisplayRangeMin()) + ".." + js(imp.getDisplayRangeMax()),
                changes: imp.changes ? "true" : "false"},
               calCells(imp.getCalibration()));
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "door", "specimen", "calib", "in_md5", "intype", "inrange",
               "incalibrated", "scaling_in", "outcome", "type", "bits", "stacksize",
               "out_md5", "probe", "range", "rangev",
               "calfunc", "calcoeff", "calunit", "calibrated",
               "scaling_out", "changes", "abort", "log", "error", "answer"];

var rows = [];

function row(o) {
    var line = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = o[COLUMNS[i]];
        line.push(v === undefined || v === null ? "-" : String(v));
    }
    rows.push(line.join("\t"));
}

function step(s) { print(s); }

function mix(a, b) {
    var o = {};
    for (var k in a) o[k] = a[k];
    for (var k2 in b) o[k2] = b[k2];
    return o;
}

// One row that drives a whole conversion under a chosen `calibrateConversions`.
//
// **`doScaling` is reset to `true` before every row and read back after**, which is the
// point of the two `scaling_*` cells: `convertAndCalibrate` writes it at `:80` and nothing
// puts it back, so without the reset the second row of a group would be measuring the
// first row's leftovers. That is the same hazard #189 found 292 rows of in the effect
// reference, reproduced deliberately at a scale where it can be seen.
function convertRow(group, door, name, calib, fn, scalingStart) {
    var imp = makeImage(name);
    var inMd5 = stackDigest(imp.getImageStack());
    var inCal = imp.getCalibration();
    var pre = {intype: String(imp.getType()),
               inrange: js(imp.getDisplayRangeMin()) + ".." + js(imp.getDisplayRangeMax()),
               incalibrated: inCal.calibrated() ? "true" : "false"};
    // **`true`, which is ij1's own startup value** (`ImageConverter.java:15` hard-codes it),
    // so the `calib=0` control arm measures the same conversion `convert-reference.tsv`
    // measures and the two tables can be read against each other. The `scale` group below is
    // where a row starts from `false` instead, because a table whose every row starts `true`
    // cannot witness the `:80` write.
    ImageConverter.setDoScaling(scalingStart === undefined ? true : scalingStart);
    Prefs.calibrateConversions = (calib === 1);
    clearLog();
    drainError();
    clearAbort();
    Undo.reset();
    var scalingIn = ImageConverter.getDoScaling() ? "true" : "false";
    var cells;
    try {
        fn(imp);
        cells = imageCells(imp);
    } catch (e) {
        var cn = e.getClass ? String(e.getClass().getName()) : String(e);
        var m = e.getMessage ? e.getMessage() : null;
        var after;
        try { after = imageCells(imp); } catch (e2) { after = {}; }
        cells = mix(after, {outcome: "THREW",
                            answer: cn + (m === null ? "" : ": " + String(m))});
    }
    Prefs.calibrateConversions = false;
    row(mix(mix({group: group, door: door, specimen: name, calib: String(calib),
                 in_md5: inMd5, scaling_in: scalingIn}, pre),
            mix(cells, {scaling_out: ImageConverter.getDoScaling() ? "true" : "false",
                        abort: readAbort(), log: readLog(), error: readError()})));
}

// ------------------------------------------------------------------ group: ic
// `new ImageConverter(imp).convertToGray8()`, both values of the flag, every specimen.
// The pairs are the measurement: a specimen whose two rows agree is one the flag cannot
// reach, and saying which those are is half of what this table is for.
step("group ic");
for (var ci = 0; ci < 2; ci++) {
    for (var i = 0; i < ORDER.length; i++) {
        (function (name, calib) {
            convertRow("ic", "ImageConverter.convertToGray8", name, calib,
                       function (imp) { new ImageConverter(imp).convertToGray8(); });
        })(ORDER[i], ci);
    }
}

// ------------------------------------------------------------------ group: cac
// The method **direct**, so it is measured apart from the guard that reaches it — and so
// the stack arm at `:90-96` gets a row at all. `convertToGray8` cannot deliver a stack
// here (`:25-28` returns first), so a reference taken only through the `ic` door would
// leave `convertStack` and `StackStatistics` unmeasured while looking complete.
step("group cac");
for (var i = 0; i < ORDER.length; i++) {
    (function (name) {
        convertRow("cac", "ImageConverter.convertAndCalibrate", name, 1,
                   function (imp) { ImageConverter.convertAndCalibrate(imp, "8-bit"); });
    })(ORDER[i]);
}
// And the `"16-bit"` argument, which is the other caller's (`:72`). `eightBitConversion`
// is false, so `maxRange` is 65535 and the fit is over a different x — the one cell that
// says the fit is a function of the argument and not a constant.
for (var i = 0; i < SINGLE.length; i++) {
    (function (name) {
        convertRow("cac16", "ImageConverter.convertAndCalibrate", name, 1,
                   function (imp) { ImageConverter.convertAndCalibrate(imp, "16-bit"); });
    })(SINGLE[i]);
}

// ------------------------------------------------------------------ group: cmd
// The command door: `Converter.run("8-bit")` with the image on `WindowManager`'s
// thread-local, where `Executer` would have put it. What these rows add is everything
// `Converter` does around the conversion — the lock, the ROI, `changes`, `Undo.setup` —
// under a flag none of the committed tables has ever had set.
step("group cmd");
for (var ci = 0; ci < 2; ci++) {
    for (var i = 0; i < ORDER.length; i++) {
        (function (name, calib) {
            convertRow("cmd", "Converter.run", name, calib, function (imp) {
                WindowManager.setTempCurrentImage(imp);
                try { new Converter().run("8-bit"); }
                finally { WindowManager.setTempCurrentImage(null); }
            });
        })(ORDER[i], ci);
    }
}

// ------------------------------------------------------------------ group: dbg
// `convertAndCalibrate` logs its two numbers under `IJ.debugMode` (`:117`), and they are
// `min` and `max` **after** `getRawValue` — i.e. the display range it is about to set, in
// calibrated units. That makes the Log a second witness for the one cell most likely to be
// wrong by a rounding rule, and it is the only place the *unquantised* pair is visible: the
// `range` cell is read back off a `ByteProcessor`, which stores ints.
step("group dbg");
var DEBUG_FIELD = IJ.class.getDeclaredField("debugMode");
DEBUG_FIELD.setAccessible(true);
for (var i = 0; i < ORDER.length; i++) {
    (function (name) {
        DEBUG_FIELD.set(null, true);
        try {
            convertRow("dbg", "ImageConverter.convertAndCalibrate", name, 1,
                       function (imp) { ImageConverter.convertAndCalibrate(imp, "8-bit"); });
        } finally {
            DEBUG_FIELD.set(null, false);
        }
    })(ORDER[i]);
}

// ------------------------------------------------------------------ group: scale
// `:80`'s `setDoScaling(true)`, witnessed. Two rows that start the static at `false` and
// read it back after, so `scaling_in`/`scaling_out` are `false`/`true` here and `true`/`true`
// everywhere else. That asymmetry is the measurement: the write happens inside
// `convertAndCalibrate` and nowhere in the else arm, which is why `b16` appears in both
// halves of this group and only the `cac` half flips.
step("group scale");
for (var i = 0; i < 2; i++) {
    (function (viaCalibrate) {
        convertRow("scale", viaCalibrate ? "convertAndCalibrate" : "convertToGray8/else",
                   "b16", viaCalibrate ? 1 : 0,
                   function (imp) {
                       if (viaCalibrate) ImageConverter.convertAndCalibrate(imp, "8-bit");
                       else new ImageConverter(imp).convertToGray8();
                   },
                   false);
    })(i === 0);
}

// ------------------------------------------------------------------ group: roi
// **`StackStatistics` restricts its histogram to the selection, and a whole-plane scan does
// not.** `StackStatistics.sum16BitHistograms` (`:255-263`) does
// `Roi roi = imp.getRoi(); ... if (roi!=null) ip.setRoi(roi); int[] hist = ip.getHistogram();`
// so `min2`/`max2` at `ImageConverter.java:93-94` come from *inside* the selection. Any
// stand-in that scans whole planes is therefore wrong whenever a selection exists.
//
// **No menu row can reach that**, and the reason is one line in a third class:
// `Converter.convert` deletes the ROI at `Converter.java:50` before converting and puts it
// back at `:141-142`. So the divergence is real and its population is the `public static`
// door alone. Measured rather than reasoned, because "no menu row reaches it" is exactly the
// kind of claim this reference exists to stop being a reading.
step("group roi");
var ROI_CASES = ["st16", "stroi16", "b16r"];
for (var i = 0; i < ROI_CASES.length * 2; i++) {
    (function (name, withRoi) {
        convertRow(withRoi ? "roi" : "noroi", "ImageConverter.convertAndCalibrate/roi",
                   name, 1,
                   function (imp) {
                       if (withRoi) imp.setRoi(new Roi(1, 1, 2, 1));
                       ImageConverter.convertAndCalibrate(imp, "8-bit");
                   });
    })(ROI_CASES[i % ROI_CASES.length], i < ROI_CASES.length);
}

// ------------------------------------------------------------------ group: stats
// **The one thing between transcribing the stack arm and refusing it.**
//
// `convertAndCalibrate`'s stack arm takes its scaling range from `new StackStatistics(imp)`
// (`:92-94`) rather than from `resetMinAndMax`, and `StackStatistics` is a histogram, not a
// scan. If its `min`/`max` are the stack's raw extremes then the arm is two numpy calls; if
// they are bin edges then PyFiji owes a refusal naming `StackStatistics`. Reading
// `ImageStatistics` to decide would be a reading, so this measures both and prints the
// difference.
//
// **Two doors per specimen, and the second is the one the arm actually takes.**
// `StackStatistics` reports *calibrated* values, so on a calibrated specimen it answers
// something that is not a pixel at all — and `cal.disableDensityCalibration()` runs one line
// **before** it is constructed (`:91-92`). A reference that only had the first door would
// say `StackStatistics` is untranscribable on two specimens it is fine on, which is the
// same order-of-operations trap `convert32_reference.js`'s `setimg` group exists for.
step("group stats");
var StackStatistics = Java.type("ij.process.StackStatistics");
for (var i = 0; i < ORDER.length * 2; i++) {
    (function (name, disable) {
        var imp = makeImage(name);
        if (disable) {
            var dcal = imp.getCalibration();
            dcal.disableDensityCalibration();
        }
        var st = imp.getImageStack();
        var raw = null, rawMin = null, rawMax = null;
        for (var z = 1; z <= st.size(); z++)
            for (var y = 0; y < st.getHeight(); y++)
                for (var x = 0; x < st.getWidth(); x++) {
                    var v = st.getVoxel(x, y, z - 1);
                    if (v !== v) continue;               // a NaN is not an extreme
                    if (rawMin === null || v < rawMin) rawMin = v;
                    if (rawMax === null || v > rawMax) rawMax = v;
                }
        var ss = new StackStatistics(imp);
        row({group: "stats", door: disable ? "StackStatistics/disabled" : "StackStatistics",
             specimen: name, calib: disable ? "disabled" : "-",
             in_md5: stackDigest(st), intype: String(imp.getType()),
             inrange: js(rawMin) + ".." + js(rawMax), incalibrated: "-", scaling_in: "-",
             outcome: "OK", type: "-", bits: String(imp.getBitDepth()),
             stacksize: String(imp.getStackSize()),
             out_md5: hex16(ss.min) + "," + hex16(ss.max),
             probe: hex16(rawMin) + "," + hex16(rawMax),
             range: "-", rangev: js(ss.min) + ".." + js(ss.max),
             calfunc: "-", calcoeff: "-", calunit: "-", calibrated: "-",
             scaling_out: "-", changes: "-", abort: "-", log: "-", error: "-",
             answer: (ss.min === rawMin && ss.max === rawMax) ? "raw-extremes" : "DIFFERS"});
    })(ORDER[i % ORDER.length], i >= ORDER.length);
}

// ------------------------------------------------------------------ group: fit
// **The arithmetic question, and the only group that is not a conversion.**
//
// `convertAndCalibrate` fits a straight line through exactly two points — `(0, min2)` and
// `(maxRange, max2)` (`:104-108`) — and a two-point straight line has a closed form. If
// ij1's `CurveFitter` returns that closed form *bit for bit*, the method is transcribable
// without transcribing `CurveFitter`; if it does not, PyFiji owes a refusal naming
// `CurveFitter.doFit`. The difference is one measurement and it is this group.
//
// Both parameters are recorded as bit patterns, beside the closed form computed here in
// the same JVM, so the comparison is exact rather than to some number of decimals.
step("group fit");
var FIT_CASES = [];
(function () {
    // The (min2, max2) pairs the rows above actually produce, plus the degenerate and
    // signed cases a specimen set this small would otherwise miss.
    var pairs = [[0, 65535], [0, 40000], [1000, 65535], [-32768, 32767],
                 [-12.25, 1.5], [0, 0], [5, 5], [-1.5, -0.25], [100, 32867.5]];
    var ranges = [255, 65535];
    for (var i = 0; i < pairs.length; i++)
        for (var j = 0; j < ranges.length; j++)
            FIT_CASES.push([pairs[i][0], pairs[i][1], ranges[j]]);
})();

for (var i = 0; i < FIT_CASES.length; i++) {
    var c = FIT_CASES[i], min2 = c[0], max2 = c[1], maxRange = c[2];
    var x = Java.to([0, maxRange], "double[]");
    var y = Java.to([min2, max2], "double[]");
    var cf = new CurveFitter(x, y);
    cf.doFit(CurveFitter.STRAIGHT_LINE, false);
    var np = cf.getNumParams();
    var p = cf.getParams();
    var got = [];
    for (var k = 0; k < np; k++) got.push(hex16(p[k]));
    // The closed form, computed here so the comparison is inside one JVM's arithmetic.
    var a = min2, b = (max2 - min2) / maxRange;
    var closed = hex16(a) + "," + hex16(b);
    // What the row is *for*: whether the calibration ij1 installs from `p` and the one a
    // closed form would install are the same object. `setFunction` copies `np` of them.
    var cal = new Calibration();
    cal.setFunction(Calibration.STRAIGHT_LINE, Java.to([p[0], p[1]], "double[]"),
                    "8-bit converted");
    row({group: "fit", door: "CurveFitter.doFit", specimen: js(min2) + "/" + js(max2),
         calib: String(maxRange), in_md5: "-",
         intype: "-", inrange: "-", incalibrated: "-", scaling_in: "-",
         outcome: "OK", type: "-", bits: String(np), stacksize: "-",
         out_md5: got.join(","), probe: closed,
         range: "-", rangev: js(p[0]) + "," + js(p[1]),
         calfunc: String(cal.getFunction()), calcoeff: "-",
         calunit: String(cal.getValueUnit()),
         calibrated: cal.calibrated() ? "true" : "false",
         scaling_out: "-", changes: "-", abort: "-", log: "-", error: "-",
         answer: got.join(",") === closed ? "closed-form" : "DIFFERS"});
}

// ------------------------------------------------------------------ write
function write(path, lines) {
    var w = new BufferedWriter(new OutputStreamWriter(
        new FileOutputStream(path), "UTF-8"));
    for (var i = 0; i < lines.length; i++) {
        w.write(lines[i]);
        w.write("\n");
    }
    w.close();
}

write(OUT, [COLUMNS.join("\t")].concat(rows));
step("wrote " + rows.length + " rows to " + OUT);
