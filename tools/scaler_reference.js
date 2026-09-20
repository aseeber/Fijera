// What ij1 1.54p itself makes of `ij.plugin.Scaler` and the `ImageProcessor.scale` door
// underneath it -- the door `Image > Scale...` takes when `Create new window` is unticked,
// which is the arm `docs/wayfinder/command-effects.tsv:216` recorded.
//
// Run:
//   .venv/Scripts/python.exe tools/scaler_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/scaler_reference.js
//   .venv/Scripts/python.exe tools/scaler_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/scaler-reference.tsv` and `-env.tsv`, which `tests/test_scaler.py`
// reads back and compares cell for cell against PyFiji's own `scaler`,
// `image_processor.scale` and `stack_processor.StackProcessor.scale`. Findings in
// `docs/wayfinder/scaler-rows.md` ([#379](https://github.com/aseeber/PyFiji/issues/379)).
//
// NOTHING IS OPENED, AND NOTHING PUTS A WINDOW ON THIS DESKTOP
// -----------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/process` and `ij/plugin` without a Fiji anywhere, and #89 found the sharp edge:
// resolving `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a
// reference that opens a TIFF has loaded this machine's preferences before it measures
// anything. **So no file is opened** -- every specimen is a constructor call -- and the env
// table records `ijPrefs` before and after to say the run stayed preference-free rather than
// promise it.
//
// **This script constructs `GenericDialog`s and shows none.** `Scaler.showDialog` is
// reached in the `dialog` and `row` groups, and `GenericDialog.showDialog` does `dispose()`
// under macro options (`:1509-1512`) rather than `setVisible(true)` -- the line that puts a
// window on somebody's screen is `setVisible`, not `new`, which is #413's finding arriving
// at a second class. The precondition is `measuring.md` §3's and it is not optional:
// `Macro.getOptions()` gates on the **thread's name** (`Macro.java:86-95`), so the thread is
// renamed `Run$_scaler` and an options string installed before any of those groups runs. A
// script that skipped it would block inside `setVisible(true)` until it was killed.
//
// AND THE SEVEN STATICS ARE RESET BETWEEN EVERY DIALOG CASE
// ---------------------------------------------------------
// `Scaler` keeps `xstr`, `ystr`, `newWidth`, `newHeight`, `averageWhenDownsizing`,
// `newWindow`, `staticInterpolationMethod`, `fillWithBackground` and `processStack` as
// `private static` (`:15-27`), and `showDialog` both reads and writes them. So case N would
// otherwise measure cases 1..N-1 as much as itself. `resetStatics()` below puts all nine
// back at their field initialisers by reflection, and the `statics` group records what those
// initialisers are -- which is the only way this table can be read as a statement about ij1
// rather than about the order this file happens to run in.
//
// NASHORN, ES5.1 -- no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var Scaler = Java.type("ij.plugin.Scaler");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var StackProcessor = Java.type("ij.process.StackProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var IJ = Java.type("ij.IJ");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var WindowManager = Java.type("ij.WindowManager");
var Integer = Java.type("java.lang.Integer");
var Float = Java.type("java.lang.Float");
var Boolean = Java.type("java.lang.Boolean");
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/scaler-reference.tsv";
var ENV = REPO + "/docs/wayfinder/scaler-env.tsv";

// ------------------------------------------------------------------ ambient state
// **Read before anything else** (#89's first rule): `ij.Prefs.ijPrefs` is empty until
// something loads it, and knowing it stayed empty is the whole claim that this run measured
// ij1 rather than this machine. #426 sharpened the test from a size to a **key set**, so the
// keys are recorded too and `--measure` refuses a table with a foreign one.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefsKeys() {
    var e = IJPREFS_FIELD.get(null).keys(), out = [];
    while (e.hasMoreElements()) out.push("" + e.nextElement());
    out.sort();
    return out;
}
var KEYS_BEFORE = prefsKeys();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[scaler] " + msg); }

// ------------------------------------------------------------------ Scaler's own fields
// Nine statics (`:15-27`) and the seven instance fields the dialog settles. All private; a
// `setAccessible(true)` is what turns "read the source" into "measure the field".
function field(name) {
    var f = Scaler.class.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}
var STATIC_NAMES = ["xstr", "ystr", "newWidth", "newHeight", "averageWhenDownsizing",
                    "newWindow", "staticInterpolationMethod", "fillWithBackground",
                    "processStack"];
var INSTANCE_NAMES = ["zstr", "newDepth", "doZScaling", "interpolationMethod",
                      "xscale", "yscale", "zscale", "title", "bgValue", "oldDepth"];
var FIELDS = {};
for (var fi = 0; fi < STATIC_NAMES.length; fi++) FIELDS[STATIC_NAMES[fi]] = field(STATIC_NAMES[fi]);
for (var fj = 0; fj < INSTANCE_NAMES.length; fj++) FIELDS[INSTANCE_NAMES[fj]] = field(INSTANCE_NAMES[fj]);
var IMP_FIELD = field("imp");

// The field initialisers, read once before anything has run. `resetStatics` puts these back.
var INITIALISERS = {};
for (var fk = 0; fk < STATIC_NAMES.length; fk++)
    INITIALISERS[STATIC_NAMES[fk]] = FIELDS[STATIC_NAMES[fk]].get(null);

function resetStatics() {
    for (var i = 0; i < STATIC_NAMES.length; i++)
        FIELDS[STATIC_NAMES[i]].set(null, INITIALISERS[STATIC_NAMES[i]]);
}

// `boolean showDialog(ImageProcessor)` is package-private (`:229`), so it is reachable and
// only by reflection. Driving it directly is what lets the dialog's arithmetic be measured
// without `run` going on to change an image.
var SHOW_DIALOG = Scaler.class.getDeclaredMethod("showDialog", ImageProcessor.class);
SHOW_DIALOG.setAccessible(true);

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/scaler_survey.py`'s `SPECIMENS`**, and `in_md5` is what
// says the two agree. A fill is [y0, y1, x0, x1, value]; a value written as ["bits", n] is a
// float32 **bit pattern**, so a value no decimal literal spells survives the trip.
var SPECIMENS = {
    plain8: {bits: 8, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]},
    ramp8: {bits: 8, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 1], [0, 4, 0, 24, 64], [4, 8, 0, 24, 128],
        [8, 12, 0, 24, 192], [12, 16, 0, 24, 254]]},
    cell8: {bits: 8, h: 64, w: 64, fills: [
        [0, 64, 0, 64, 17], [0, 64, 32, 64, 201], [32, 48, 32, 48, 5],
        [40, 41, 40, 41, 255], [0, 1, 63, 64, 0], [20, 30, 10, 20, 137]]},
    row8: {bits: 8, h: 1, w: 6, fills: [
        [0, 1, 0, 6, 40], [0, 1, 2, 3, 210], [0, 1, 5, 6, 0]]},
    col8: {bits: 8, h: 6, w: 1, fills: [
        [0, 6, 0, 1, 30], [2, 3, 0, 1, 200], [5, 6, 0, 1, 0]]},
    imp16: {bits: 16, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]},
    f32: {bits: 32, h: 24, w: 16, fills: [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1], [20, 21, 1, 2, ["bits", 1078530011]]]},
    rgb: {bits: 24, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]}
};
var SPECIMEN_ORDER = ["plain8", "ramp8", "cell8", "row8", "col8", "imp16", "f32", "rgb"];

// `(xScale, yScale)` pairs, chosen so that every branch of `ImageProcessor.scale` is
// entered: `both>1` expands the destination rectangle (`:905-914`), anything else writes
// inside the selection (`:915-920`), and `checkCoordinates` (`:927`) is on for any factor
// below 1 and off otherwise. `1.5x0.5` and `0.5x1.5` are the two halves of the conjunction.
// The last two shrink by a factor whose **reciprocal is not an integer**, and they are here
// because without them the whole group is blind to the interpolation choice: `xs` is
// `(x - xCenter)/xScale + xCenter`, so a `0.5` or `0.25` over an even-width selection lands
// on exact source pixels and `Bilinear` returns the corner `None` would have taken.
var FACTORS = [[0.5, 0.5], [2.0, 2.0], [1.5, 0.5], [0.5, 1.5], [1.0, 1.0],
               [1.0, 2.0], [0.25, 0.25], [3.0, 1.5], [0.4, 0.4], [0.6, 1.25]];

// `ImageProcessor.getInterpolationMethods()` order, which is `INTERPOLATION_METHODS[i]`.
var METHOD_NAMES = ["None", "Bilinear", "Bicubic"];

var ROIS = {
    inner: [3, 2, 10, 8],
    corner: [14, 9, 8, 5],
    point: [9, 8, 1, 1],
    centre: [32, 32, 16, 16]
};

function fillValue(v) {
    if (v instanceof Array) return Float.intBitsToFloat(v[1] | 0);
    return v;
}

// An inverted LUT: 256 entries descending, so `ImageProcessor.isInvertedLut` finds no
// ascending step (`:299-318`) and `ByteProcessor.scale:903` swaps `bgColor` to 0 -- but only
// when nothing has called `setBackgroundValue`. That conjunction is the `lut` group.
function invertedLut() {
    var r = [], g = [], b = [];
    for (var i = 0; i < 256; i++) { r.push(255 - i); g.push(255 - i); b.push(255 - i); }
    return new IndexColorModel(8, 256, Java.to(r, "byte[]"), Java.to(g, "byte[]"),
                               Java.to(b, "byte[]"));
}

function makeProcessor(name, cm) {
    var s = SPECIMENS[name], n = s.w * s.h, i;
    var js = [];
    for (i = 0; i < n; i++) js.push(0);
    for (var f2 = 0; f2 < s.fills.length; f2++) {
        var f = s.fills[f2], v = fillValue(f[4]);
        for (var y = f[0]; y < f[1]; y++)
            for (var x = f[2]; x < f[3]; x++)
                js[y * s.w + x] = v;
    }
    if (s.bits == 8) {
        for (i = 0; i < n; i++) js[i] = js[i] > 127 ? js[i] - 256 : js[i];
        return new ByteProcessor(s.w, s.h, Java.to(js, "byte[]"),
                                 cm === undefined ? null : cm);
    }
    if (s.bits == 16) {
        for (i = 0; i < n; i++) js[i] = js[i] > 32767 ? js[i] - 65536 : js[i];
        return new ShortProcessor(s.w, s.h, Java.to(js, "short[]"), null);
    }
    if (s.bits == 32)
        return new FloatProcessor(s.w, s.h, Java.to(js, "float[]"), null);
    for (i = 0; i < n; i++) js[i] = js[i] | 0;
    return new ColorProcessor(s.w, s.h, Java.to(js, "int[]"));
}

function makeImage(name, slices) {
    if (slices === 1) return new ImagePlus(name, makeProcessor(name));
    var s = SPECIMENS[name];
    var stack = new ImageStack(s.w, s.h);
    for (var i = 0; i < slices; i++) stack.addSlice("" + (i + 1), makeProcessor(name));
    return new ImagePlus(name, stack);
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

// The pixel bytes, little-endian and in C order -- the same bytes numpy's `tobytes()`
// produces. Every put is a bulk put: reading `px[i]` in Nashorn converts the element to a JS
// `double` and back, a round trip this instrument has no reason to make.
function pixelBytes(ip, bits) {
    var px = ip.getPixels();
    var n = px.length;
    var buf = ByteBuffer.allocate(n * (bits == 8 ? 1 : bits == 16 ? 2 : 4))
                        .order(ByteOrder.LITTLE_ENDIAN);
    if (bits == 8) buf.put(px);
    else if (bits == 16) buf.asShortBuffer().put(px);
    else if (bits == 32) buf.asFloatBuffer().put(px);
    else buf.asIntBuffer().put(px);
    return buf;
}

function pixelDigest(ip, bits) { return md5OfBytes(pixelBytes(ip, bits).array()); }

function hexPad(v, digits) {
    var s = Integer.toHexString(v | 0);
    if (s.length > digits) s = s.substring(s.length - digits);
    while (s.length < digits) s = "0" + s;
    return s;
}

// `scaler_survey.probe_points`: the corners, the edge midpoints and the centre, deduplicated,
// y outer and x inner.
function probePoints(w, h) {
    var xs = [0, Math.floor(w / 2), w - 1];
    var ys = [0, Math.floor(h / 2), h - 1];
    var seen = {}, out = [];
    for (var yi = 0; yi < ys.length; yi++)
        for (var xi = 0; xi < xs.length; xi++) {
            var key = xs[xi] + "," + ys[yi];
            if (!seen[key]) { seen[key] = true; out.push([xs[xi], ys[yi]]); }
        }
    return out;
}

function probe(ip, bits) {
    var buf = pixelBytes(ip, bits), w = ip.getWidth(), h = ip.getHeight();
    var pts = probePoints(w, h), cells = [];
    for (var i = 0; i < pts.length; i++) {
        var x = pts[i][0], y = pts[i][1], p = y * w + x, cell;
        if (bits == 8) cell = hexPad(buf.get(p) & 0xff, 2);
        else if (bits == 16) cell = hexPad(buf.getShort(p * 2) & 0xffff, 4);
        else cell = hexPad(buf.getInt(p * 4), 8);
        cells.push(x + "," + y + "=" + cell);
    }
    return cells.join("|");
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "door", "method", "xscale", "yscale", "roi", "bg",
               "state", "w", "h", "bits", "in_md5", "outcome", "out_md5", "value", "probe",
               "note"];
var rows = [];

function cell(v) {
    if (v === undefined || v === null || v === "") return "-";
    return ("" + v).replace(/[\t\r\n]/g, " ");
}

function row(r) {
    var out = [];
    for (var i = 0; i < COLUMNS.length; i++) out.push(cell(r[COLUMNS[i]]));
    rows.push(out.join("\t"));
}

var IN_MD5 = {};
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var sn = SPECIMEN_ORDER[si];
    IN_MD5[sn] = pixelDigest(makeProcessor(sn), SPECIMENS[sn].bits);
}

// A row that runs `body(ip)` over a fresh specimen and records what the pixels became. The
// throw is caught into a cell rather than allowed to end the run: a table with one hole and
// an `outcome=THREW` in it is evidence, and a run that died at row 40 is not.
function pixelRow(base, name, roiName, body, cm) {
    var s = SPECIMENS[name];
    base.specimen = name;
    base.w = s.w; base.h = s.h; base.bits = s.bits;
    base.in_md5 = IN_MD5[name];
    base.roi = roiName === null ? "-" : roiName;
    try {
        var ip = makeProcessor(name, cm);
        if (roiName !== null) {
            var r = ROIS[roiName];
            ip.setRoi(r[0], r[1], r[2], r[3]);
        }
        body(ip);
        base.outcome = "OK";
        base.out_md5 = pixelDigest(ip, s.bits);
        base.probe = probe(ip, s.bits);
    } catch (e) {
        base.outcome = "THREW";
        base.out_md5 = "-";
        base.probe = "-";
        base.note = "" + e;
    }
    row(base);
}

// ------------------------------------------------------------------ group: statics
// The nine class statics at their field initialisers, read before anything in this file has
// constructed a `Scaler`. `scaler._statics()` is the Python side and `tests/test_scaler.py`
// joins the two -- which is what stops a transcription inventing a default.
step("statics group");
for (var st = 0; st < STATIC_NAMES.length; st++)
    row({group: "statics", door: "field", specimen: "-", roi: "-", state: STATIC_NAMES[st],
         outcome: "OK", value: "" + INITIALISERS[STATIC_NAMES[st]]});

// ------------------------------------------------------------------ group: interp
// `setInterpolationMethod(m)` then `getInterpolate()` then `setInterpolate(that)`, which is
// the two-step `StackProcessor.process:54` takes -- and the step that turns Bicubic into
// Bilinear. Measured on the processor rather than read off the source, because the answer
// depends on the static `useBicubic` whose only writer is a macro function.
step("interp group");
for (var im = 0; im < 3; im++) {
    var ipi = makeProcessor("plain8");
    ipi.setInterpolationMethod(im);
    var flag = ipi.getInterpolate();
    var ipj = makeProcessor("plain8");
    ipj.setInterpolate(flag);
    var after = ipj.getInterpolationMethod();
    row({group: "interp", door: "setInterpolate", specimen: "plain8", method: METHOD_NAMES[im],
         roi: "-", state: "" + flag, outcome: "OK",
         value: "" + after + ":" + METHOD_NAMES[after],
         note: im == after ? "kept" : "downgraded"});
}

// ------------------------------------------------------------------ group: scale
// `ImageProcessor.scale(double,double)` over the whole image, every specimen, every factor
// pair, every method. This is the door `Scaler.scale:207` takes and the row's whole answer
// when `Create new window` is unticked.
step("scale group");
for (var mi = 0; mi < 3; mi++)
    for (var sj = 0; sj < SPECIMEN_ORDER.length; sj++)
        for (var fi2 = 0; fi2 < FACTORS.length; fi2++)
            (function (m, n, f) {
                pixelRow({group: "scale", door: "ImageProcessor.scale",
                          method: METHOD_NAMES[m], xscale: f[0], yscale: f[1], bg: "unset"},
                         n, null, function (ip) {
                             ip.setInterpolationMethod(m);
                             ip.scale(f[0], f[1]);
                         });
            })(mi, SPECIMEN_ORDER[sj], FACTORS[fi2]);

// ------------------------------------------------------------------ group: roi
// The same door with a rectangle set. `scale` reads the roi five times -- the two centres
// (`:900-901`), the `else` arm's four bounds (`:915-920`) and the `checkCoordinates` test
// (`:956`) -- and the rectangles here partition them: `inner` is interior, `corner` touches
// two edges, `point` is 1x1 and `centre` is the 16x16 selection the effect reference used.
step("roi group");
var ROI_SPECIMENS = ["plain8", "imp16", "f32", "rgb"];
var ROI_ORDER = ["inner", "corner", "point"];
for (var mk = 0; mk < 2; mk++)
    for (var rk = 0; rk < ROI_ORDER.length; rk++)
        for (var nk = 0; nk < ROI_SPECIMENS.length; nk++)
            for (var fk = 0; fk < 4; fk++)
                (function (m, rn, n, f) {
                    pixelRow({group: "roi", door: "ImageProcessor.scale",
                              method: METHOD_NAMES[m], xscale: f[0], yscale: f[1],
                              bg: "unset"},
                             n, rn, function (ip) {
                                 ip.setInterpolationMethod(m);
                                 ip.scale(f[0], f[1]);
                             });
                })(mk, ROI_ORDER[rk], ROI_SPECIMENS[nk], FACTORS[fk]);
// And the 64x64 specimen at the effect reference's own rectangle, which is the shape of the
// row this ticket is about.
for (var mm = 0; mm < 2; mm++)
    (function (m) {
        pixelRow({group: "roi", door: "ImageProcessor.scale", method: METHOD_NAMES[m],
                  xscale: 0.5, yscale: 0.5, bg: "0"},
                 "cell8", "centre", function (ip) {
                     ip.setInterpolationMethod(m);
                     ip.setBackgroundValue(0.0);
                     ip.scale(0.5, 0.5);
                 });
    })(mm);

// ------------------------------------------------------------------ group: bg
// The fill value, which is the one statement the four overrides do not share: `bgColor` for
// byte and RGB, `getMin()` for short and float. So `setBackgroundValue` moves two of the
// four types and is inert on the other two -- measured rather than asserted.
step("bg group");
var BGS = ["unset", "0", "128"];
for (var bi = 0; bi < BGS.length; bi++)
    for (var bj = 0; bj < ROI_SPECIMENS.length; bj++)
        for (var bk = 0; bk < 2; bk++)
            (function (b, n, m) {
                pixelRow({group: "bg", door: "ImageProcessor.scale", method: METHOD_NAMES[m],
                          xscale: 0.5, yscale: 0.5, bg: b},
                         n, null, function (ip) {
                             ip.setInterpolationMethod(m);
                             if (b !== "unset") ip.setBackgroundValue(parseFloat(b));
                             ip.scale(0.5, 0.5);
                         });
            })(BGS[bi], ROI_SPECIMENS[bj], bk);
// And the display range moved out from under the short and float arms, which is the half of
// the finding `setBackgroundValue` cannot reach.
for (var bm = 0; bm < 2; bm++)
    (function (n) {
        pixelRow({group: "bg", door: "ImageProcessor.scale", method: "None",
                  xscale: 0.5, yscale: 0.5, bg: "unset", state: "setMinAndMax"},
                 n, null, function (ip) {
                     ip.setMinAndMax(4.0, 9.0);
                     ip.setInterpolationMethod(0);
                     ip.scale(0.5, 0.5);
                 });
    })(["imp16", "f32"][bm]);

// ------------------------------------------------------------------ group: lut
// `ByteProcessor.scale:903` -- `if (!bgColorSet && isInvertedLut()) bgColor = 0;`. Four rows,
// because the statement is a conjunction: an inverted LUT with the background unset is the
// only one of the four that moves.
step("lut group");
var CM = invertedLut();
for (var li = 0; li < 2; li++)
    for (var lj = 0; lj < 2; lj++)
        (function (inverted, set) {
            pixelRow({group: "lut", door: "ImageProcessor.scale", method: "None",
                      xscale: 0.5, yscale: 0.5, bg: set ? "0" : "unset",
                      state: inverted ? "invertedLut" : "defaultLut"},
                     "plain8", null, function (ip) {
                         ip.setInterpolationMethod(0);
                         if (set) ip.setBackgroundValue(0.0);
                         ip.scale(0.5, 0.5);
                     }, inverted ? CM : null);
        })(li === 1, lj === 1);

// ------------------------------------------------------------------ from here on, macro
// options are in force and the thread is named. `measuring.md` §1 and §3: `Macro.getOptions`
// gates on the thread's name, and without this a `GenericDialog` would block on a real
// modal window.
Thread.currentThread().setName("Run$_scaler");

// ------------------------------------------------------------------ group: stackscale
// `StackProcessor.scale(x, y, fillValue)` (`:96-101` into `process(SCALE_WITH_FILL)`), whose
// only caller in the pinned tree is `Scaler.scale:202`. Two things are being measured: that
// the fill is installed on slice 1's processor and read by every slice (`:48`), and that
// `setInterpolate(getInterpolate())` at `:54` **downgrades Bicubic to Bilinear**.
step("stackscale group");
for (var sm = 0; sm < 3; sm++)
    (function (m) {
        var name = "plain8", s = SPECIMENS[name];
        var base = {group: "stackscale", door: "StackProcessor.scale", specimen: name,
                    method: METHOD_NAMES[m], xscale: 0.5, yscale: 0.5, bg: "7",
                    roi: "-", state: "n3", w: s.w, h: s.h, bits: s.bits,
                    in_md5: IN_MD5[name]};
        try {
            var imp = makeImage(name, 3);
            var ip = imp.getProcessor();
            ip.setInterpolationMethod(m);
            var sp = new StackProcessor(imp.getStack(), ip);
            sp.scale(0.5, 0.5, 7.0);
            base.outcome = "OK";
            var digests = [];
            for (var k = 1; k <= 3; k++)
                digests.push(pixelDigest(imp.getStack().getProcessor(k), s.bits));
            base.out_md5 = digests[0];
            base.value = digests.join("|");
            base.probe = probe(imp.getStack().getProcessor(1), s.bits);
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        row(base);
    })(sm);
// The same three over a **selection**, because `process:53` copies the roi off the caller's
// processor and the three grey arms read it as their whole destination rectangle.
for (var sq = 0; sq < 3; sq++)
    (function (m) {
        var name = "plain8", s = SPECIMENS[name], r = ROIS.inner;
        var base = {group: "stackscale", door: "StackProcessor.scale", specimen: name,
                    method: METHOD_NAMES[m], xscale: 2.0, yscale: 2.0, bg: "7",
                    roi: "inner", state: "n3", w: s.w, h: s.h, bits: s.bits,
                    in_md5: IN_MD5[name]};
        try {
            var imp2 = makeImage(name, 3);
            var ip2 = imp2.getProcessor();
            ip2.setRoi(r[0], r[1], r[2], r[3]);
            ip2.setInterpolationMethod(m);
            new StackProcessor(imp2.getStack(), ip2).scale(2.0, 2.0, 7.0);
            base.outcome = "OK";
            var d2 = [];
            for (var q = 1; q <= 3; q++)
                d2.push(pixelDigest(imp2.getStack().getProcessor(q), s.bits));
            base.out_md5 = d2[0];
            base.value = d2.join("|");
            base.probe = probe(imp2.getStack().getProcessor(1), s.bits);
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        row(base);
    })(sq);

// ------------------------------------------------------------------ group: dialog
// `Scaler.showDialog(ip)` under macro options, with the nine statics reset before each case,
// recording every field the method settles. This is where the options rewrite at `:232-247`
// is visible: a case whose options string names no interpolation comes back with
// `interpolationMethod=0` while `staticInterpolationMethod` is still 1.
step("dialog group");
var DIALOG_CASES = [
    {name: "empty", options: "wontmatch=1 ", specimen: "plain8", slices: 1},
    {name: "effect", options: "path=x/o.tif ", specimen: "cell8", slices: 17},
    {name: "interpolate", options: "wontmatch=1 interpolate ", specimen: "plain8", slices: 1},
    {name: "bicubic", options: "interpolation=Bicubic ", specimen: "plain8", slices: 1},
    {name: "bilinear", options: "interpolation=Bilinear ", specimen: "plain8", slices: 1},
    {name: "wh", options: "width=10 height=7 ", specimen: "plain8", slices: 1},
    {name: "whd", options: "width=10 height=7 depth=4 ", specimen: "plain8", slices: 5},
    {name: "xy", options: "x=3 y=0.25 ", specimen: "plain8", slices: 1},
    {name: "xyz", options: "x=3 y=0.25 z=2 ", specimen: "plain8", slices: 5},
    {name: "zeroheight", options: "width=10 height=0 ", specimen: "plain8", slices: 1},
    {name: "dashwidth", options: "width=- height=7 ", specimen: "plain8", slices: 1},
    {name: "boxes", options: "average process create ", specimen: "plain8", slices: 5},
    {name: "title", options: "title=Renamed ", specimen: "plain8", slices: 1},
    {name: "stack", options: "wontmatch=1 ", specimen: "plain8", slices: 5},
    {name: "rgbfill", options: "fill ", specimen: "rgb", slices: 1},
    {name: "f32", options: "wontmatch=1 ", specimen: "f32", slices: 1}
];
for (var di = 0; di < DIALOG_CASES.length; di++) {
    (function (c) {
        resetStatics();
        var s = SPECIMENS[c.specimen];
        var base = {group: "dialog", door: "showDialog", specimen: c.specimen, roi: "-",
                    state: c.name, w: s.w, h: s.h, bits: s.bits, in_md5: IN_MD5[c.specimen]};
        try {
            Macro.setOptions(Thread.currentThread(), c.options);
            IJ.getErrorMessage();                          // drain, IJ.java:868-872
            var imp = makeImage(c.specimen, c.slices);
            var scaler = new Scaler();
            IMP_FIELD.set(scaler, imp);
            var ok = SHOW_DIALOG.invoke(scaler, imp.getProcessor());
            var parts = ["returned=" + ok];
            for (var k = 0; k < INSTANCE_NAMES.length; k++)
                parts.push(INSTANCE_NAMES[k] + "=" + FIELDS[INSTANCE_NAMES[k]].get(scaler));
            for (var j = 0; j < STATIC_NAMES.length; j++)
                parts.push(STATIC_NAMES[j] + "=" + FIELDS[STATIC_NAMES[j]].get(null));
            base.outcome = "OK";
            base.value = parts.join("|");
            var msg = IJ.getErrorMessage();
            base.note = msg === null ? "-" : msg;
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        Macro.setOptions(Thread.currentThread(), null);
        row(base);
    })(DIALOG_CASES[di]);
}

// ------------------------------------------------------------------ group: row
// `Scaler.run("")` end to end, which is what a click does and what `IJ.run` does. The
// specimen and the options string of the `effect` case are `command_effects.js`'s own, so
// this row is the committed cell re-derived through a different instrument.
step("row group");
var ROW_CASES = [
    {name: "effect", options: "path=x/o.tif ", specimen: "cell8", slices: 17,
     roi: "centre"},
    {name: "single", options: "wontmatch=1 ", specimen: "plain8", slices: 1, roi: null},
    {name: "roi", options: "wontmatch=1 ", specimen: "plain8", slices: 1, roi: "inner"},
    {name: "bilinear", options: "interpolation=Bilinear ", specimen: "plain8", slices: 1,
     roi: null},
    {name: "up", options: "x=2 y=2 ", specimen: "plain8", slices: 1, roi: "inner"},
    {name: "rgb", options: "wontmatch=1 ", specimen: "rgb", slices: 1, roi: null},
    {name: "f32", options: "wontmatch=1 ", specimen: "f32", slices: 1, roi: null},
    {name: "stack", options: "wontmatch=1 ", specimen: "plain8", slices: 3, roi: null}
];
for (var ri = 0; ri < ROW_CASES.length; ri++) {
    (function (c) {
        resetStatics();
        var s = SPECIMENS[c.specimen];
        var base = {group: "row", door: "Scaler.run", specimen: c.specimen,
                    roi: c.roi === null ? "-" : c.roi, state: c.name,
                    w: s.w, h: s.h, bits: s.bits, in_md5: IN_MD5[c.specimen]};
        try {
            Macro.setOptions(Thread.currentThread(), c.options);
            IJ.getErrorMessage();
            var imp = makeImage(c.specimen, c.slices);
            if (c.roi !== null) {
                var r = ROIS[c.roi];
                imp.setRoi(r[0], r[1], r[2], r[3]);
            }
            WindowManager.setTempCurrentImage(imp);
            var before = WindowManager.getImageCount();
            new Scaler().run("");
            base.outcome = "OK";
            base.out_md5 = pixelDigest(imp.getStack().getProcessor(1), s.bits);
            base.probe = probe(imp.getStack().getProcessor(1), s.bits);
            base.value = "w=" + imp.getWidth() + "|h=" + imp.getHeight()
                       + "|n=" + imp.getStackSize()
                       + "|roi=" + (imp.getRoi() === null ? "none" : "" + imp.getRoi())
                       + "|changes=" + imp.changes
                       + "|windows=" + before + ">" + WindowManager.getImageCount();
            var msg = IJ.getErrorMessage();
            base.note = msg === null ? "-" : msg;
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        WindowManager.setTempCurrentImage(null);
        Macro.setOptions(Thread.currentThread(), null);
        row(base);
    })(ROW_CASES[ri]);
}

// ------------------------------------------------------------------ group: newstack
// `Scaler.resize(imp, w, h, d, options)` (`:78-101`), the **static** door -- the one a
// recorded macro replays through `ImagePlus.resize`, with the dialog gone. It ends in
// `createNewStack`, so this is the only group that measures the other half of the fork.
step("newstack group");
var NEW_CASES = [
    {name: "half", specimen: "plain8", slices: 1, w: 12, h: 8, d: 1, options: ""},
    {name: "none", specimen: "plain8", slices: 1, w: 12, h: 8, d: 1, options: "none"},
    {name: "bicubic", specimen: "plain8", slices: 1, w: 12, h: 8, d: 1, options: "bicubic"},
    {name: "up", specimen: "plain8", slices: 1, w: 48, h: 32, d: 1, options: ""},
    {name: "stack", specimen: "plain8", slices: 4, w: 12, h: 8, d: 1, options: ""},
    {name: "zscale", specimen: "plain8", slices: 4, w: 12, h: 8, d: 2, options: ""},
    {name: "short", specimen: "imp16", slices: 1, w: 12, h: 8, d: 1, options: ""},
    {name: "float", specimen: "f32", slices: 1, w: 8, h: 12, d: 1, options: ""},
    {name: "rgb", specimen: "rgb", slices: 1, w: 12, h: 8, d: 1, options: ""},
    {name: "roi", specimen: "plain8", slices: 1, w: 5, h: 4, d: 1, options: "", roi: "inner"}
];
for (var ni = 0; ni < NEW_CASES.length; ni++) {
    (function (c) {
        resetStatics();
        var s = SPECIMENS[c.specimen];
        var base = {group: "newstack", door: "Scaler.resize", specimen: c.specimen,
                    roi: c.roi === undefined ? "-" : c.roi, state: c.name,
                    xscale: c.w, yscale: c.h, method: c.options === "" ? "default" : c.options,
                    w: s.w, h: s.h, bits: s.bits, in_md5: IN_MD5[c.specimen]};
        try {
            var imp = makeImage(c.specimen, c.slices);
            if (c.roi !== undefined) {
                var r = ROIS[c.roi];
                imp.setRoi(r[0], r[1], r[2], r[3]);
            }
            var imp2 = Scaler.resize(imp, c.w, c.h, c.d, c.options);
            base.outcome = "OK";
            base.out_md5 = pixelDigest(imp2.getStack().getProcessor(1), s.bits);
            base.probe = probe(imp2.getStack().getProcessor(1), s.bits);
            var cal = imp2.getCalibration();
            base.value = "w=" + imp2.getWidth() + "|h=" + imp2.getHeight()
                       + "|n=" + imp2.getStackSize() + "|title=" + imp2.getTitle()
                       + "|pw=" + cal.pixelWidth + "|xo=" + cal.xOrigin;
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        row(base);
    })(NEW_CASES[ni]);
}

resetStatics();
Macro.setOptions(Thread.currentThread(), null);

// ------------------------------------------------------------------ write
var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w.write(rows[wi] + "\n");
    w.flush();
}
w.close();

var KEYS_AFTER = prefsKeys();
function minus(a, b) {
    var out = [], seen = {};
    for (var i = 0; i < b.length; i++) seen[b[i]] = true;
    for (var j = 0; j < a.length; j++) if (!seen[a[j]]) out.push(a[j]);
    return out;
}
// #426's sharpening: a class can write two keys into `ijPrefs` at resolve time without
// reading the file, so the witness is the key set and not the size. `PointRoi`'s two are the
// keys a script *can* name; anything else is `Prefs.load`.
var SELF_WRITTEN = [".point.size", ".point.type"];
var ADDED = minus(KEYS_AFTER, KEYS_BEFORE);
var FOREIGN = minus(ADDED, SELF_WRITTEN);

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("ij.instance", IJ_INSTANCE === null ? "null" : "" + IJ_INSTANCE);
envRow("thread.name", "" + Thread.currentThread().getName());
envRow("prefs.keysBefore", KEYS_BEFORE.length);
envRow("prefs.keysAfter", KEYS_AFTER.length);
envRow("prefs.selfWritten", ADDED.length === 0 ? "-" : ADDED.join(","));
envRow("prefs.foreign", FOREIGN.length === 0 ? "-" : FOREIGN.join(","));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("factors", FACTORS.length);
envRow("methods", METHOD_NAMES.length);
envRow("dialog.cases", DIALOG_CASES.length);
envRow("row.cases", ROW_CASES.length);
envRow("newstack.cases", NEW_CASES.length);
envRow("rows", rows.length);
var okCount = 0, threwCount = 0;
for (var ri2 = 0; ri2 < rows.length; ri2++) {
    if (rows[ri2].indexOf("\tOK\t") >= 0) okCount++;
    if (rows[ri2].indexOf("\tTHREW\t") >= 0) threwCount++;
}
envRow("rows.ok", okCount);
envRow("rows.threw", threwCount);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows (" + okCount + " OK, " + threwCount + " threw) to " + OUT);
step("prefs: " + KEYS_BEFORE.length + " -> " + KEYS_AFTER.length + " keys, foreign=["
     + FOREIGN.join(",") + "]");

System.exit(0);
