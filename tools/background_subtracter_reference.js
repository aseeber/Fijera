// ij1 1.54p reference for ij.plugin.filter.BackgroundSubtracter, its RollingBall, and
// java.awt.Color's two HSB statics, under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/background_subtracter_survey.py --write-synth
//   .venv/Scripts/python.exe tools/background_subtracter_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/background_subtracter_reference.js
//   .venv/Scripts/python.exe tools/background_subtracter_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes docs/wayfinder/background-subtracter-reference.tsv and background-subtracter-env.tsv,
// which tests/test_background_subtracter.py reads back. Findings in
// docs/wayfinder/background-subtracter-rows.md
// ([#411](https://github.com/aseeber/PyFiji/issues/411)).
//
// ONE ROW, TWO ALGORITHMS, AND FOURTEEN METHODS UNDER THEM
// ========================================================
// `Process > Subtract Background...` is `rollingBallBackground`, and the *Sliding paraboloid*
// checkbox picks between two complete implementations that share only their entry and their
// exit. Both are measured whole (`rollball`, `paraboloid`) and through the public door
// (`background`), and every private method either of them calls has a group of its own, because
// a single `out_md5` over a 24x18 image cannot say *which* of nine passes moved.
//
// Every one of those methods is **package-private**, and so is `class RollingBall` and its
// constructor -- `setAccessible(true)` is what turns "read the source" into "measure the
// method", and it is the same door #432 used for a package-private field and #338 for a
// package-private instance method.
//
// THE RGB DEFAULT IS AN HSB ROUND TRIP AND THAT IS NOT ij1 CODE
// =============================================================
// `run:138-139` sends an RGB image through `rollingBallBrightnessBackground` whenever
// *Separate colors* is unticked, which is its static default -- and that method is
// `ColorProcessor.getHSB`, the grey algorithm, `ColorProcessor.setHSB`. Both of those are a
// loop around `java.awt.Color.RGBtoHSB`/`HSBtoRGB`, for which this JRE ships **no source**:
// the JDK directory holds `jre` and nothing else. So the `hsb` group is the citation --
// a 5,832-colour lattice plus every grey and every single-channel ramp, digested -- and
// `src/pyfiji/ij1/java_color.py` is graded against it under ADR 0015.
//
// WHY NO FILE IS OPENED AND NO WINDOW SHOWS
// =========================================
// `ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md`
// section 3), so a reference that read a TIFF would have loaded this machine's preferences
// before it measured anything. Every specimen is built from a fill recipe mirrored literally in
// `tools/background_subtracter_survey.py`, and `in_md5` is the join.
//
// **This class writes a preference, and the statement that does is the one statement of it no
// reference here can reach.** `showDialog:119` is `Prefs.set("bs.background", lightBackground)`
// and it sits on the `Macro.getOptions()==null` arm -- the arm on which `GenericDialog` shows a
// modal window instead of disposing (`GenericDialog.java:1509-1512`). Every `row` case
// therefore runs under options, `prefs.keysAfter` stays 0, and the click arm is graded in
// `tests/test_background_subtracter.py` against the source rather than by a cell.
//
// NASHORN, ES5.1 -- no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS array is
// not a Java one (`Java.to`). `measuring.md` section 1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var Class_ = Java.type("java.lang.Class");
var Color = Java.type("java.awt.Color");
var ImagePlus = Java.type("ij.ImagePlus");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var BackgroundSubtracter = Java.type("ij.plugin.filter.BackgroundSubtracter");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var Integer_ = Java.type("java.lang.Integer");
var Boolean_ = Java.type("java.lang.Boolean");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var FloatArray = Java.type("float[]");
var IntArray = Java.type("int[]");
var ByteArray = Java.type("byte[]");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/background-subtracter-reference.tsv";
var ENV = REPO + "/docs/wayfinder/background-subtracter-env.tsv";

function step(msg) { System.out.println("[background-subtracter] " + msg); }

// The ambient state, read before anything else -- #89's first rule in #426's sharper form: the
// witness is the **key set**, not the table's size, because a class's own static initialiser
// can write keys having read nothing. `BackgroundSubtracter.java:50` is such an initialiser and
// it only *reads*; `showDialog:119` is the one that writes, and this handle is also how the
// `row` group puts the key back.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefTable() { return IJPREFS_FIELD.get(null); }
function prefKeys() {
    var t = prefTable();
    var keys = [];
    var e = t.keys();
    while (e.hasMoreElements()) keys.push("" + e.nextElement());
    keys.sort();
    return keys;
}
var PREF_KEYS_BEFORE = prefKeys();

Thread.currentThread().setName("Run$_bgsub");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection. Six private statics, six private instance fields, eleven package-private
// methods, and a package-private class with a package-private constructor.
var BS = BackgroundSubtracter.class;
var STATIC_NAMES = ["staticRadius", "staticLightBackground", "staticSeparateColors",
                    "staticCreateBackground", "staticUseParaboloid", "staticDoPresmooth"];
var STATIC_FIELDS = {};
var STATIC_INITIAL = {};
for (var si = 0; si < STATIC_NAMES.length; si++) {
    var sf = BS.getDeclaredField(STATIC_NAMES[si]);
    sf.setAccessible(true);
    STATIC_FIELDS[STATIC_NAMES[si]] = sf;
    STATIC_INITIAL[STATIC_NAMES[si]] = sf.get(null);
}
function resetStatics() {
    for (var i = 0; i < STATIC_NAMES.length; i++)
        STATIC_FIELDS[STATIC_NAMES[i]].set(null, STATIC_INITIAL[STATIC_NAMES[i]]);
}

var FIELD_NAMES = ["radius", "lightBackground", "separateColors", "createBackground",
                   "useParaboloid", "doPresmooth", "isRGB", "previewing", "nPasses",
                   "pass", "flags", "calledAsPlugin"];
var FIELDS = {};
for (var fi = 0; fi < FIELD_NAMES.length; fi++) {
    var ff = BS.getDeclaredField(FIELD_NAMES[fi]);
    ff.setAccessible(true);
    FIELDS[FIELD_NAMES[fi]] = ff;
}

var INT = Java.type("int").class;
var FLOAT = Java.type("float").class;
var DOUBLE = Java.type("double").class;
var BOOL = Java.type("boolean").class;
var ClassArray = Java.type("java.lang.Class[]");

// `Method.invoke` takes an `Object[]`, and Nashorn boxes a JS number as `java.lang.Double` --
// which reflection will not unbox into an `int` or a `float` parameter. So every primitive
// argument below is boxed by hand. `new Float(double)` is Java's own narrowing, which is the
// cast the source would have done at the call site.
function JI(n) { return new Integer_(n); }
function JF(x) { return new Float_(x); }
function JB(b) { return new Boolean_(b); }

// `class RollingBall` is package-private in ij.plugin.filter, and so is its constructor.
var RB = Class_.forName("ij.plugin.filter.RollingBall");
var RB_CTOR = RB.getDeclaredConstructor(Java.to([DOUBLE], ClassArray));
RB_CTOR.setAccessible(true);
var RB_FIELDS = {};
var RB_NAMES = ["data", "width", "shrinkFactor"];
for (var ri = 0; ri < RB_NAMES.length; ri++) {
    var rf = RB.getDeclaredField(RB_NAMES[ri]);
    rf.setAccessible(true);
    RB_FIELDS[RB_NAMES[ri]] = rf;
}
function newBall(radius) { return RB_CTOR.newInstance(radius); }

function method(name, types) {
    var m = BS.getDeclaredMethod(name, Java.to(types, ClassArray));
    m.setAccessible(true);
    return m;
}
var F_DIRECTION_PASSES = BS.getDeclaredField("DIRECTION_PASSES");
F_DIRECTION_PASSES.setAccessible(true);
var M_PARABOLOID = method("slidingParaboloidFloatBackground",
                          [FloatProcessor.class, FLOAT, BOOL, BOOL, BOOL]);
var M_FILTER1D = method("filter1D", [FloatProcessor.class, INT, FLOAT,
                                     FloatArray.class, IntArray.class]);
var M_LINESLIDE = method("lineSlideParabola", [FloatArray.class, INT, INT, INT, FLOAT,
                                               FloatArray.class, IntArray.class,
                                               FloatArray.class]);
var M_CORRECT = method("correctCorners", [FloatProcessor.class, FLOAT,
                                          FloatArray.class, IntArray.class]);
var M_ROLLFLOAT = method("rollingBallFloatBackground",
                         [FloatProcessor.class, FLOAT, BOOL, BOOL, RB]);
var M_SHRINK = method("shrinkImage", [FloatProcessor.class, INT]);
var M_ROLLBALL = method("rollBall", [RB, FloatProcessor.class]);
var M_ENLARGE = method("enlargeImage", [FloatProcessor.class, FloatProcessor.class, INT]);
var M_INTERP = method("makeInterpolationArrays",
                      [IntArray.class, FloatArray.class, INT, INT, INT]);
var M_FILTER3X3 = method("filter3x3", [FloatProcessor.class, INT]);

// ---------------------------------------------------------------------------
// The specimens. `[bits, h, w, fills]`, a fill being `[y0, y1, x0, x1, value]` applied in order
// over a zero background. **Mirrored literally in tools/background_subtracter_survey.py**;
// `in_md5` is what says the two agree, and `--compare` re-derives it before it diffs a cell.
//
//   * `b8` is 24x18 8-bit: six vertical bands so the ball has a staircase to roll under, a
//     horizontal band across them, two bright objects and a zero corner.
//   * `inv8` is the same pixels under an **inverted LUT**, which is the only specimen that can
//     separate the two halves of `:201`'s disjunction -- an inverted LUT with *Light
//     background* ticked subtracts exactly as a normal image with it clear.
//   * `s16` is 20x16 16-bit with both ends of the range.
//   * `p32` is 18x14 32-bit and **finite**, which the paraboloid arm needs: see `f32`.
//   * `f32` is the same shape carrying a `0x7FC0DEAD` NaN, both infinities and a negative zero.
//     It is driven through the **rolling ball only**. `lineSlideParabola:428-455` cannot leave
//     a point whose cached value is NaN -- every candidate slope compares false, `i2` keeps its
//     `0` initialiser and `:454` puts `i1` back where it started -- so a paraboloid over a line
//     whose first point is NaN is an infinite loop in ij1, and an oracle that measured it would
//     never write its table.
//   * `rgb` is 24-bit with an **alpha-0** pixel, which is what separates the per-channel arm
//     (whose `resetMask` keeps the alpha) from the brightness arm (whose `HSBtoRGB` forces it).
//   * `flat8` is 6x5 and constant: `saturation == 0` in the HSB conversion, and a parabola that
//     touches only the two ends of every line.
//   * `tiny8` is 5x4, **narrower than a shrink factor of 8**, so `makeInterpolationArrays`
//     computes `smallLength - 2 == -1` and ij1 throws. The one expected exception here.
//   * `g8` and `g16` are `docs/wayfinder/command-effects.tsv:346`'s own two specimens at slice
//     1, with the recipes `tools/gaussian_blur_3d_survey.py` uses -- so the `row` group's first
//     two cases are the committed cell re-derived through a second instrument.
var SPECIMENS = {
    "b8": [8, 18, 24, [
        [0, 18, 0, 24, 10],
        [0, 18, 4, 8, 30],
        [0, 18, 8, 12, 55],
        [0, 18, 12, 16, 85],
        [0, 18, 16, 20, 120],
        [0, 18, 20, 24, 160],
        [6, 10, 0, 24, 45],
        [3, 8, 2, 7, 255],
        [11, 14, 15, 20, 200],
        [0, 1, 0, 1, 0]]],
    "inv8": [8, 18, 24, [
        [0, 18, 0, 24, 10],
        [0, 18, 4, 8, 30],
        [0, 18, 8, 12, 55],
        [0, 18, 12, 16, 85],
        [0, 18, 16, 20, 120],
        [0, 18, 20, 24, 160],
        [6, 10, 0, 24, 45],
        [3, 8, 2, 7, 255],
        [11, 14, 15, 20, 200],
        [0, 1, 0, 1, 0]]],
    "s16": [16, 16, 20, [
        [0, 16, 0, 20, 1000],
        [0, 16, 5, 10, 12000],
        [0, 16, 10, 15, 30000],
        [0, 16, 15, 20, 60000],
        [2, 6, 1, 6, 65535],
        [9, 12, 13, 18, 45000],
        [0, 1, 0, 1, 0]]],
    "p32": [32, 14, 18, [
        [0, 14, 0, 18, 1.0],
        [0, 14, 6, 12, 4.5],
        [0, 14, 12, 18, -2.25],
        [2, 5, 1, 5, 40.5],
        [8, 11, 13, 17, 100.0],
        [0, 1, 0, 1, 0.0]]],
    "f32": [32, 14, 18, [
        [0, 14, 0, 18, 1.0],
        [0, 14, 9, 18, 4.0],
        [2, 5, 1, 5, ["bits", 0x7FC0DEAD]],
        [6, 7, 2, 3, ["bits", 0x7F800000]],
        [8, 9, 3, 4, ["bits", 0xFF800000]],
        [0, 1, 0, 1, ["bits", 0x80000000]],
        [10, 13, 12, 16, 40.5]]],
    "rgb": [24, 16, 20, [
        [0, 16, 0, 20, 0xFF0A14C8],
        [0, 16, 10, 20, 0xFFC81400],
        [2, 6, 1, 6, 0xFFFFFFFF],
        [9, 12, 13, 18, 0x00FFFFFF],
        [0, 1, 0, 1, 0xFF000000]]],
    "flat8": [8, 5, 6, [
        [0, 5, 0, 6, 77]]],
    "tiny8": [8, 4, 5, [
        [0, 4, 0, 5, 20],
        [1, 3, 1, 4, 200]]],
    "g8": [8, 64, 64, [
        [0, 64, 0, 64, 10],
        [0, 32, 0, 32, 90],
        [32, 64, 32, 64, 200],
        [30, 34, 30, 34, 255],
        [0, 1, 0, 1, 0]]],
    "g16": [16, 64, 96, [
        [0, 64, 0, 96, 61000],
        [0, 32, 0, 48, 61259],
        [32, 64, 48, 96, 62009],
        [30, 34, 40, 44, 65535],
        [0, 1, 0, 1, 0]]]
};
var SPECIMEN_ORDER = ["b8", "inv8", "s16", "p32", "f32", "rgb", "flat8", "tiny8",
                      "g8", "g16"];

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "w", "h", "radius", "door", "state",
               "in_md5", "outcome", "field", "value", "note"];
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

function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xff;
        if (b < 16) s += "0";
        s += b.toString(16);
    }
    return s;
}

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python side
// recovers the same 64 bits. `NaN`/`Infinity` come out the way `float()` reads them back.
function d2s(v) { return "" + Double_.toString(v); }
// A float32 as its raw bits, signed the way Nashorn narrows a Java `int`. Every 32-bit pixel
// cell in this table is one of these, because a NaN has no decimal that survives a round trip
// and `-0.0` and `0.0` share one.
function f2i(v) { return "" + Float_.floatToRawIntBits(v); }

// ---------------------------------------------------------------------------
// Building a specimen, and digesting one.
//
// One processor per case, built from the recipe rather than read from a file -- see the header.
// `duplicate()` off a template is not used, because every door here writes in place and a
// template shared between cases would carry the previous case's answer.
function build(name) {
    var s = SPECIMENS[name];
    var bits = s[0], h = s[1], w = s[2], fills = s[3];
    var ip;
    if (bits === 8) ip = new ByteProcessor(w, h);
    else if (bits === 16) ip = new ShortProcessor(w, h);
    else if (bits === 32) ip = new FloatProcessor(w, h);
    else ip = new ColorProcessor(w, h);
    for (var fi2 = 0; fi2 < fills.length; fi2++) {
        var f = fills[fi2];
        var value = f[4];
        if (typeof value === "object" && value !== null && value[0] === "bits")
            value = Float_.intBitsToFloat(value[1] | 0);
        for (var y = f[0]; y < f[1]; y++) {
            for (var x = f[2]; x < f[3]; x++) {
                if (bits === 32) ip.setf(x, y, value);
                else ip.set(x, y, value | 0);
            }
        }
    }
    if (name === "inv8") ip.invertLut();
    return ip;
}

// The pixels, as the bytes a digest is over. Java's own big-endian order throughout, so the
// Python side's `tobytes()` on a big-endian view is the same array.
function digest(ip, bits) {
    var px = ip.getPixels();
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
    var md = MessageDigest.getInstance("MD5");
    md.update(buf.array());
    return hex(md.digest());
}

function digestFloats(arr) {
    var buf = ByteBuffer.allocate(arr.length * 4).order(ByteOrder.BIG_ENDIAN);
    buf.asFloatBuffer().put(arr);
    var md = MessageDigest.getInstance("MD5");
    md.update(buf.array());
    return hex(md.digest()) + ":" + arr.length;
}

function digestBytes(arr) {
    var md = MessageDigest.getInstance("MD5");
    md.update(arr);
    return hex(md.digest()) + ":" + arr.length;
}

// Four corners and the centre, named so a diff says *where* rather than only *that*.
function probes(ip, bits) {
    var w = ip.getWidth(), h = ip.getHeight();
    var pts = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1],
               [(w / 2) | 0, (h / 2) | 0]];
    var out = [];
    for (var i = 0; i < pts.length; i++) {
        var x = pts[i][0], y = pts[i][1];
        if (bits === 32) out.push(f2i(ip.getf(x, y)));
        else out.push("" + ip.get(x, y));
    }
    return out.join(",");
}

// The five cells every pixel-moving case records.
function pixelCells(ip, bits) {
    return [["out_md5", digest(ip, bits)], ["probe", probes(ip, bits)],
            ["min", d2s(ip.getMin())], ["max", d2s(ip.getMax())],
            ["bitdepth", "" + ip.getBitDepth()]];
}

var IN_MD5 = {};
for (var mi = 0; mi < SPECIMEN_ORDER.length; mi++) {
    var nm = SPECIMEN_ORDER[mi];
    IN_MD5[nm] = digest(build(nm), SPECIMENS[nm][0]);
}

var okCount = 0;
var threwCount = 0;
var raisedCount = 0;

function emit(base, fields) {
    base.outcome = "OK";
    for (var i = 0; i < fields.length; i++) {
        base.field = fields[i][0];
        base.value = fields[i][1];
        if (i > 0) base.note = "";
        row(base);
    }
    okCount++;
}

// A throw this table **asked for** is `RAISED`; one nobody predicted is `THREW`, and
// `--measure` refuses the reference when `rows.threw` is not zero.
function emitThrew(base, e, expected) {
    base.outcome = expected ? "RAISED" : "THREW";
    base.field = "exception";
    // The class name only. A reflected call wraps the real one in an
    // InvocationTargetException, so the cause is what is recorded.
    var t = e;
    if (t.getCause && t.getCause() !== null) t = t.getCause();
    base.value = ("" + t).split(":")[0].split("(")[0];
    row(base);
    if (expected) raisedCount++; else threwCount++;
}

function baseFor(group, name, extra) {
    var s = SPECIMENS[name];
    var b = {group: group, specimen: name, bits: s[0], w: s[2], h: s[1],
             in_md5: IN_MD5[name]};
    if (extra) for (var k in extra) b[k] = extra[k];
    return b;
}

// `RollingBall`'s four rungs (`:781-793`), as a predicate rather than as a constructed ball,
// because the `row` group needs the answer for a radius that came out of a macro string. The
// comparisons are `<=` and **NaN takes the last rung**, since every `<=` against a NaN is
// false in Java and in JS alike -- which is how `rolling=abc` ends up shrinking by 8.
function shrinkFactorFor(radius) {
    if (radius <= 10) return 1;
    if (radius <= 30) return 2;
    if (radius <= 100) return 4;
    return 8;
}

// Whether `enlargeImage` will index `sPixels[-1]`. `makeInterpolationArrays:704` clamps the
// small index at `smallLength-2`, which is **-1** for a one-pixel-wide small image -- so any
// specimen thinner than its shrink factor throws, and this table asks for it rather than
// being surprised by it.
function crashes(name, radius) {
    var s = SPECIMENS[name];
    var shrink = shrinkFactorFor(radius);
    if (shrink <= 1) return false;
    var sw = ((s[2] + shrink - 1) / shrink) | 0;
    var sh = ((s[1] + shrink - 1) / shrink) | 0;
    return sw < 2 || sh < 2;
}

// `create/light/paraboloid/smooth` as one compact cell, so the case key is one column.
function corner(create, light, parab, smooth) {
    return "c" + (create ? 1 : 0) + "l" + (light ? 1 : 0) +
           "p" + (parab ? 1 : 0) + "s" + (smooth ? 1 : 0);
}

// ------------------------------------------------------------------ 1. statics
//
// The six `private static` field initialisers plus the three `private final static` constants
// and the `flags` an instance starts with. Every number in `ij1/background_subtracter.py`'s
// constant block is one of these.
step("statics");
var probe0 = new BackgroundSubtracter();
var initial = [];
for (var ti = 0; ti < STATIC_NAMES.length; ti++)
    initial.push([STATIC_NAMES[ti], "" + STATIC_INITIAL[STATIC_NAMES[ti]]]);
initial.push(["DIRECTION_PASSES", "" + F_DIRECTION_PASSES.getInt(null)]);
initial.push(["flags", "" + FIELDS["flags"].get(probe0)]);
initial.push(["nPasses", "" + FIELDS["nPasses"].get(probe0)]);
initial.push(["calledAsPlugin", "" + FIELDS["calledAsPlugin"].get(probe0)]);
initial.push(["prefsBsBackground", "" + Prefs.get("bs.background", true)]);
emit({group: "statics", door: "fields",
      note: "BackgroundSubtracter.java:49-71 -- the class's whole declared state"}, initial);

// ------------------------------------------------------------------ 2. ball
//
// `new RollingBall(radius)`: the four-rung shrink table at `:781-793` and the patch at
// `:802-827`. The radii sit on both sides of every rung boundary, because the boundaries are
// `<=` and a slider cannot tell 10 from 10.0001.
step("ball");
var BALL_RADII = [0.0001, 0.5, 1, 2, 5, 9.999, 10, 10.0001, 15, 29.999, 30, 30.0001,
                  50, 99.999, 100, 100.0001, 150, 1000];
for (var bi = 0; bi < BALL_RADII.length; bi++) {
    var br = BALL_RADII[bi];
    var bb = {group: "ball", door: "RollingBall", radius: d2s(br), state: d2s(br),
              note: bi === 0 ? "BackgroundSubtracter.java:779-827, package-private" : ""};
    try {
        var ball = newBall(br);
        var data = RB_FIELDS["data"].get(ball);
        var bwidth = RB_FIELDS["width"].getInt(ball);
        emit(bb, [["shrinkFactor", "" + RB_FIELDS["shrinkFactor"].getInt(ball)],
                  ["width", "" + bwidth],
                  ["data_md5", digestFloats(data)],
                  ["first", f2i(data[0])],
                  ["centre", f2i(data[((bwidth * bwidth) / 2) | 0])],
                  ["last", f2i(data[data.length - 1])]]);
    } catch (e) { emitThrew(bb, e, false); }
}

// ------------------------------------------------------------------ 3. filter3
//
// `filter3x3(fp, MAXIMUM|MEAN)` (`:718-728`) on every specimen's float conversion. The
// `shiftBy` cell is the whole reason the method returns anything: the maximum arm's average
// rise is what the paraboloid subtracts back out at `:312-314`.
step("filter3");
var F3_SPECIMENS = ["b8", "s16", "p32", "f32", "flat8", "tiny8"];
var F3_TYPES = [["MAXIMUM", 0], ["MEAN", 1]];
for (var fj = 0; fj < F3_SPECIMENS.length; fj++) {
    for (var fk = 0; fk < F3_TYPES.length; fk++) {
        var fname = F3_SPECIMENS[fj];
        var fb = baseFor("filter3", fname,
                         {door: "filter3x3", state: F3_TYPES[fk][0],
                          note: fj === 0 && fk === 0 ?
                              "rows then columns, and the total is a double (:723-727)" : ""});
        try {
            var ffp = build(fname).toFloat(0, null);
            var shift = M_FILTER3X3.invoke(probe0, ffp, JI(F3_TYPES[fk][1]));
            emit(fb, [["out_md5", digest(ffp, 32)], ["probe", probes(ffp, 32)],
                      ["shiftBy", d2s(shift)]]);
        } catch (e) { emitThrew(fb, e, false); }
    }
}

// ------------------------------------------------------------------ 4. lineslide
//
// `lineSlideParabola` (`:403-480`) on synthetic lines, which is the only way to grade it:
// inside `filter1D` its answer is one of nine passes over one image and a single digest cannot
// say which pass moved. Both the `correctedEdges == null` arm and the eight-call edge arm
// `correctCorners` uses are here.
step("lineslide");
var LINES = {
    "vee": [100, 80, 60, 40, 20, 10, 20, 40, 60, 80, 100],
    "plateau": [50, 50, 50, 50, 50, 50, 50, 50],
    "ramp": [0, 10, 20, 30, 40, 50, 60, 70, 80, 90],
    "spike": [10, 10, 10, 200, 10, 10, 10, 10, 10],
    "twospike": [5, 200, 5, 5, 5, 5, 200, 5, 5, 5, 5, 5],
    "edgeparticle": [255, 250, 10, 12, 11, 13, 10, 12, 11, 250, 255],
    "three": [30, 10, 30],
    "two": [7, 9],
    "huge": [1.0e30, 1.0, 2.0, 3.0, 1.0e30],
    "negative": [-5.5, -2.25, -8.0, -1.0, -3.5, -9.25, -2.0]
};
var LINE_ORDER = ["vee", "plateau", "ramp", "spike", "twospike", "edgeparticle",
                  "three", "two", "huge", "negative"];
// Four of the five are coefficients this class really computes: `0.5/radius` is
// `coeff2` at radii 5, 15 and 50, and `1.0/radius` is `coeff2diag` at 15. The fifth is
// a curvature so tight the parabola touches almost every point. **They must be
// distinct**: the `state` and `radius` columns are the case key, and `0.5/50.0` printed
// as `0.01` collided with a literal `0.01` in the first measurement, which drove one
// case and graded two.
var LINE_COEFFS = [0.5 / 5.0, 0.5 / 15.0, 0.5 / 50.0, 1.0 / 15.0, 1.0];
for (var li = 0; li < LINE_ORDER.length; li++) {
    for (var lc = 0; lc < LINE_COEFFS.length; lc++) {
        for (var le = 0; le < 2; le++) {
            var lname = LINE_ORDER[li];
            var src = LINES[lname];
            var n = src.length;
            var arr = new FloatArray(n);
            for (var lk = 0; lk < n; lk++) arr[lk] = src[lk];
            var cache = new FloatArray(n);
            var nextPoint = new IntArray(n);
            var edges = le === 1 ? new FloatArray(2) : null;
            var lb = {group: "lineslide", door: "lineSlideParabola",
                      radius: d2s(LINE_COEFFS[lc]),
                      state: lname + (le === 1 ? " edges" : " plain"),
                      note: li === 0 && lc === 0 && le === 0 ?
                          "static, package-private; the edge arm is :458-478" : ""};
            try {
                M_LINESLIDE.invoke(null, arr, JI(0), JI(1), JI(n), JF(LINE_COEFFS[lc]),
                                   cache, nextPoint, edges);
                var cells = [["out_md5", digestFloats(arr)], ["first", f2i(arr[0])],
                             ["last", f2i(arr[n - 1])]];
                if (le === 1) {
                    cells.push(["edge0", f2i(edges[0])]);
                    cells.push(["edge1", f2i(edges[1])]);
                }
                emit(lb, cells);
            } catch (e) { emitThrew(lb, e, false); }
        }
    }
}

// ------------------------------------------------------------------ 5. resample
//
// `makeInterpolationArrays` (`:701-709`), `shrinkImage` (`:554-579`) and `enlargeImage`
// (`:655-689`). The first is the group's reason: `(i - shrinkFactor/2)/shrinkFactor` divides a
// **negative** numerator for the first half-block of every row, and Java truncates toward zero
// where Python floors.
step("resample");
var INTERP_CASES = [[24, 1], [24, 2], [24, 4], [24, 8], [18, 4], [18, 8], [16, 3],
                    [5, 8], [7, 3], [6, 2]];
for (var ii = 0; ii < INTERP_CASES.length; ii++) {
    var ilen = INTERP_CASES[ii][0], ishrink = INTERP_CASES[ii][1];
    var ismall = ((ilen + ishrink - 1) / ishrink) | 0;
    var idx = new IntArray(ilen);
    var wts = new FloatArray(ilen);
    var ib = {group: "resample", door: "makeInterpolationArrays",
              state: ilen + "/" + ishrink,
              note: ii === 0 ? "the index is a Java int division of a negative numerator" : ""};
    try {
        M_INTERP.invoke(probe0, idx, wts, JI(ilen), JI(ismall), JI(ishrink));
        var ids = [], ws = [];
        for (var ij2 = 0; ij2 < ilen; ij2++) { ids.push("" + idx[ij2]); ws.push(f2i(wts[ij2])); }
        emit(ib, [["smallLength", "" + ismall], ["indices", ids.join(",")],
                  ["weights", ws.join(",")]]);
    } catch (e) { emitThrew(ib, e, false); }
}

var RESAMPLE_SPECIMENS = ["b8", "s16", "p32", "flat8", "tiny8"];
var SHRINKS = [2, 4, 8];
for (var rj = 0; rj < RESAMPLE_SPECIMENS.length; rj++) {
    for (var rk = 0; rk < SHRINKS.length; rk++) {
        var rname = RESAMPLE_SPECIMENS[rj];
        var rshrink = SHRINKS[rk];
        var rb2 = baseFor("resample", rname,
                          {door: "shrink+enlarge", state: "k" + rshrink,
                           note: rj === 0 && rk === 0 ?
                               "a minimum filter that decimates, then bilinear back up" : ""});
        try {
            var rfp = build(rname).toFloat(0, null);
            var small = M_SHRINK.invoke(probe0, rfp, JI(rshrink));
            var cells2 = [["small_w", "" + small.getWidth()],
                          ["small_h", "" + small.getHeight()],
                          ["small_md5", digest(small, 32)],
                          ["small_probe", probes(small, 32)]];
            M_ENLARGE.invoke(probe0, small, rfp, JI(rshrink));
            cells2.push(["out_md5", digest(rfp, 32)]);
            cells2.push(["probe", probes(rfp, 32)]);
            emit(rb2, cells2);
        } catch (e) {
            // A one-pixel small image gives `smallLength-2 == -1` and `sPixels[-1]` throws.
            // Asked for, so it is RAISED and not THREW.
            var rsw = ((SPECIMENS[rname][2] + rshrink - 1) / rshrink) | 0;
            var rsh = ((SPECIMENS[rname][1] + rshrink - 1) / rshrink) | 0;
            emitThrew(rb2, e, rsw < 2 || rsh < 2);
        }
    }
}

// ------------------------------------------------------------------ 6. rollball
//
// `rollingBallFloatBackground` (`:525-551`), the whole ball arm on a FloatProcessor, over the
// three shrink factors a menu radius can select and both booleans.
step("rollball");
var BALL_SPECIMENS = ["b8", "s16", "p32", "f32", "flat8"];
var BALL_SWEEP = [5, 15, 50];
for (var oi = 0; oi < BALL_SPECIMENS.length; oi++) {
    for (var oj = 0; oj < BALL_SWEEP.length; oj++) {
        for (var ok2 = 0; ok2 < 4; ok2++) {
            var oinv = (ok2 & 1) !== 0, osm = (ok2 & 2) !== 0;
            var oname = BALL_SPECIMENS[oi];
            var ob = baseFor("rollball", oname,
                             {door: "rollingBallFloatBackground",
                              radius: d2s(BALL_SWEEP[oj]),
                              state: "i" + (oinv ? 1 : 0) + "s" + (osm ? 1 : 0),
                              note: oi === 0 && oj === 0 && ok2 === 0 ?
                                  "Tools.getMinMax at :536 is assigned and never read" : ""});
            try {
                var ofp = build(oname).toFloat(0, null);
                M_ROLLFLOAT.invoke(probe0, ofp, JF(BALL_SWEEP[oj]), JB(oinv), JB(osm),
                                   newBall(BALL_SWEEP[oj]));
                emit(ob, [["out_md5", digest(ofp, 32)], ["probe", probes(ofp, 32)]]);
            } catch (e) { emitThrew(ob, e, false); }
        }
    }
}

// ------------------------------------------------------------------ 7. paraboloid
//
// `slidingParaboloidFloatBackground` (`:271-316`) and the two methods only it calls. `f32` is
// absent on purpose -- see the specimen list.
step("paraboloid");
var PARA_SPECIMENS = ["b8", "s16", "p32", "flat8"];
var PARA_RADII = [5, 50];
for (var pi2 = 0; pi2 < PARA_SPECIMENS.length; pi2++) {
    for (var pj = 0; pj < PARA_RADII.length; pj++) {
        for (var pk = 0; pk < 8; pk++) {
            var pinv = (pk & 1) !== 0, psm = (pk & 2) !== 0, pcc = (pk & 4) !== 0;
            var pname = PARA_SPECIMENS[pi2];
            var pb = baseFor("paraboloid", pname,
                             {door: "slidingParaboloidFloatBackground",
                              radius: d2s(PARA_RADII[pj]),
                              state: "i" + (pinv ? 1 : 0) + "s" + (psm ? 1 : 0) +
                                     "c" + (pcc ? 1 : 0),
                              note: pi2 === 0 && pj === 0 && pk === 0 ?
                                  "nine filter1D passes in six directions (:299-307)" : ""});
            try {
                var pfp = build(pname).toFloat(0, null);
                M_PARABOLOID.invoke(probe0, pfp, JF(PARA_RADII[pj]), JB(pinv), JB(psm), JB(pcc));
                emit(pb, [["out_md5", digest(pfp, 32)], ["probe", probes(pfp, 32)]]);
            } catch (e) { emitThrew(pb, e, false); }
        }
    }
}

// `filter1D` one direction at a time, and `correctCorners` on its own, so that a disagreement
// in the nine-pass sweep can be attributed to a direction rather than to the sweep.
var DIRECTIONS = ["X", "Y", "D1A", "D1B", "D2A", "D2B"];
for (var di = 0; di < DIRECTIONS.length; di++) {
    for (var dj = 0; dj < PARA_SPECIMENS.length; dj++) {
        var dname = PARA_SPECIMENS[dj];
        var db = baseFor("paraboloid", dname,
                         {door: "filter1D", radius: d2s(50), state: DIRECTIONS[di],
                          note: di === 0 && dj === 0 ?
                              "the line geometry of the six directions (:320-382)" : ""});
        try {
            var dfp = build(dname).toFloat(0, null);
            var dmax = Math.max(dfp.getWidth(), dfp.getHeight());
            M_FILTER1D.invoke(probe0, dfp, JI(di), JF(0.5 / 50.0),
                              new FloatArray(dmax), new IntArray(dmax));
            emit(db, [["out_md5", digest(dfp, 32)], ["probe", probes(dfp, 32)]]);
        } catch (e) { emitThrew(db, e, false); }
    }
}
for (var ci = 0; ci < PARA_SPECIMENS.length; ci++) {
    var cname = PARA_SPECIMENS[ci];
    var cb2 = baseFor("paraboloid", cname,
                      {door: "correctCorners", radius: d2s(50), state: "corners",
                       note: ci === 0 ? "eight lines, three per corner, and a /3" : ""});
    try {
        var cfp = build(cname).toFloat(0, null);
        var cmax = Math.max(cfp.getWidth(), cfp.getHeight());
        M_CORRECT.invoke(probe0, cfp, JF(0.5 / 50.0), new FloatArray(cmax), new IntArray(cmax));
        emit(cb2, [["out_md5", digest(cfp, 32)], ["probe", probes(cfp, 32)]]);
    } catch (e) { emitThrew(cb2, e, false); }
}

// ------------------------------------------------------------------ 8. background
//
// The public door, `rollingBallBackground(ip, radius, create, light, paraboloid, smooth,
// correctCorners)` (`:198-265`), over all four processor types and all sixteen corners of the
// four booleans. This is the group a transcription has to reproduce whole.
//
// `calledAsPlugin` is false on this path, so `:207-208` takes the float snapshot itself.
step("background");
var BG_SPECIMENS = ["b8", "inv8", "s16", "p32", "f32", "rgb", "flat8"];
for (var gi = 0; gi < BG_SPECIMENS.length; gi++) {
    for (var gk = 0; gk < 16; gk++) {
        var gcreate = (gk & 1) !== 0, glight = (gk & 2) !== 0;
        var gparab = (gk & 4) !== 0, gsmooth = (gk & 8) !== 0;
        var gname = BG_SPECIMENS[gi];
        if (gparab && gname === "f32") continue;      // the NaN line, see the specimen list
        var gb = baseFor("background", gname,
                         {door: "rollingBallBackground", radius: d2s(50),
                          state: corner(gcreate, glight, gparab, gsmooth),
                          note: gi === 0 && gk === 0 ?
                              "invert is invertedLut != lightBackground (:200-201)" : ""});
        try {
            var gip = build(gname);
            new BackgroundSubtracter().rollingBallBackground(
                gip, 50.0, gcreate, glight, gparab, gsmooth, true);
            emit(gb, pixelCells(gip, SPECIMENS[gname][0]));
        } catch (e) { emitThrew(gb, e, !gparab && crashes(gname, 50)); }
    }
}
var BG_RADII = [5, 15, 150];
for (var hi = 0; hi < BG_SPECIMENS.length; hi++) {
    for (var hj = 0; hj < BG_RADII.length; hj++) {
        for (var hk = 0; hk < 2; hk++) {
            var hparab = hk === 1;
            var hname = BG_SPECIMENS[hi];
            if (hparab && hname === "f32") continue;
            var hb = baseFor("background", hname,
                             {door: "rollingBallBackground", radius: d2s(BG_RADII[hj]),
                              state: corner(false, false, hparab, true)});
            try {
                var hip = build(hname);
                new BackgroundSubtracter().rollingBallBackground(
                    hip, BG_RADII[hj], false, false, hparab, true, true);
                emit(hb, pixelCells(hip, SPECIMENS[hname][0]));
            } catch (e) { emitThrew(hb, e, !hparab && crashes(hname, BG_RADII[hj])); }
        }
    }
}

// ------------------------------------------------------------------ 9. brightness
//
// `rollingBallBrightnessBackground` (`:170-181`), the arm a default RGB click takes.
step("brightness");
for (var qi = 0; qi < 8; qi++) {
    var qcreate = (qi & 1) !== 0, qlight = (qi & 2) !== 0, qparab = (qi & 4) !== 0;
    var qb = baseFor("brightness", "rgb",
                     {door: "rollingBallBrightnessBackground", radius: d2s(15),
                      state: corner(qcreate, qlight, qparab, true),
                      note: qi === 0 ? "getHSB, the grey algorithm, setHSB (:177-180)" : ""});
    try {
        var qip = build("rgb");
        new BackgroundSubtracter().rollingBallBrightnessBackground(
            qip, 15.0, qcreate, qlight, qparab, true, true);
        emit(qb, pixelCells(qip, 24));
    } catch (e) { emitThrew(qb, e, false); }
}

// ------------------------------------------------------------------ 10. hsb
//
// `ColorProcessor.getHSB(byte[],byte[],byte[])` and `setHSB`, which are a loop around
// `java.awt.Color.RGBtoHSB` and `HSBtoRGB`. **There is no JDK source beside this JRE**, so the
// measurement is the citation -- see the header. The lattice is 18 values on each axis (5,832
// colours) plus every grey and every single-channel ramp, which reaches both `saturation == 0`
// arms, `cmax == 0`, and all six sectors of `HSBtoRGB`'s switch.
step("hsb");
var LATTICE = [0, 1, 2, 3, 7, 15, 16, 31, 63, 64, 100, 127, 128, 129, 170, 200, 254, 255];
var sweep = [];
for (var ai = 0; ai < LATTICE.length; ai++)
    for (var aj = 0; aj < LATTICE.length; aj++)
        for (var ak = 0; ak < LATTICE.length; ak++)
            sweep.push(0xff000000 | (LATTICE[ai] << 16) | (LATTICE[aj] << 8) | LATTICE[ak]);
for (var gv = 0; gv < 256; gv++) {
    sweep.push(0xff000000 | (gv << 16) | (gv << 8) | gv);
    sweep.push(0xff000000 | (gv << 16));
    sweep.push(0xff000000 | (gv << 8));
    sweep.push(0xff000000 | gv);
}
var sweepCp = new ColorProcessor(sweep.length, 1);
var sweepPx = sweepCp.getPixels();
for (var sv = 0; sv < sweep.length; sv++) sweepPx[sv] = sweep[sv] | 0;
var H = new ByteArray(sweep.length);
var S = new ByteArray(sweep.length);
var B = new ByteArray(sweep.length);
sweepCp.getHSB(H, S, B);
var backCp = new ColorProcessor(sweep.length, 1);
backCp.setHSB(H, S, B);
emit({group: "hsb", door: "getHSB+setHSB", state: "lattice",
      note: "java.awt.Color, measured rather than cited -- this JRE ships no src.zip"},
     [["n", "" + sweep.length], ["sweep_md5", digest(sweepCp, 24)],
      ["h_md5", digestBytes(H)], ["s_md5", digestBytes(S)], ["b_md5", digestBytes(B)],
      ["round_md5", digest(backCp, 24)]]);

// Twelve named colours with the raw `float` triple, so a disagreement in the digest above can
// be read without re-running anything. `RGBtoHSB` is called directly here.
var HSB_PROBES = [[0, 0, 0], [255, 255, 255], [255, 0, 0], [0, 255, 0], [0, 0, 255],
                  [255, 255, 0], [0, 255, 255], [255, 0, 255], [128, 128, 128],
                  [10, 20, 30], [200, 100, 50], [1, 0, 0]];
var hsbBuf = new FloatArray(3);
for (var hp = 0; hp < HSB_PROBES.length; hp++) {
    var P = HSB_PROBES[hp];
    hsbBuf = Color.RGBtoHSB(P[0], P[1], P[2], hsbBuf);
    emit({group: "hsb", door: "RGBtoHSB", state: P[0] + "," + P[1] + "," + P[2]},
         [["hue", f2i(hsbBuf[0])], ["saturation", f2i(hsbBuf[1])],
          ["brightness", f2i(hsbBuf[2])],
          ["back", "" + (Color.HSBtoRGB(hsbBuf[0], hsbBuf[1], hsbBuf[2]) | 0)]]);
}

// `HSBtoRGB`'s `switch ((int) h)` handles sectors 0 to 5 and leaves `r`, `g` and `b` at the
// `0` they were declared with, so a seventh sector comes back **black**. Whether that arm is
// reachable is a question about float32 and not about colour: `hue - (float)Math.floor(hue)`
// is strictly below 1 for every hue in [0,1), but for a hue one denormal *below zero* the
// subtraction rounds to exactly `1.0f` and `*6.0f` is `6.0f`. `ColorProcessor.setHSB` divides
// a byte by 255.0 and cannot make one, so this row can never see it -- which is a fact worth
// measuring rather than reasoning, because the reasoning is about a rounding.
var SECTOR_HUES = [
    ["zero", 0],
    ["belowZero", 0x80000001],           // -Float.MIN_VALUE, the seventh sector
    ["justBelowOne", 0x3F7FFFFF],        // the largest float32 under 1
    ["one", 0x3F800000],
    ["justBelowSix", 0x40BFFFFF],
    ["minusHalf", 0xBF000000]
];
for (var hz = 0; hz < SECTOR_HUES.length; hz++) {
    var hv = Float_.intBitsToFloat(SECTOR_HUES[hz][1] | 0);
    emit({group: "hsb", door: "HSBtoRGB", state: SECTOR_HUES[hz][0],
          note: hz === 0 ? "the switch has six cases and r=g=b=0 above it" : ""},
         [["hueBits", "" + Float_.floatToRawIntBits(hv)],
          ["packed", "" + (Color.HSBtoRGB(hv, 1.0, 1.0) | 0)],
          ["grey", "" + (Color.HSBtoRGB(hv, 0.0, 0.5) | 0)]]);
}

// ------------------------------------------------------------------ 11. row
//
// The plugin, driven end to end under macro options. `setup`, then `showDialog` -- which
// disposes rather than showing (`GenericDialog.java:1509-1512`) and calls `dialogItemChanged`
// on the way through `finalizeRecording` -- then `run(ip)`, then the six parameters read back.
//
// **`:87` is what this group is for.** `Macro.setOptions(options.replaceAll("white", "light"))`
// is an unconditional replacement over the whole string, so the pre-1.48 keyword is rewritten
// and so is every other occurrence of those five letters.
step("row");
var ROW_OPTIONS = [
    ["", "no key at all -- every field takes the literal :88-93 reset"],
    ["rolling=50", "the recorder's own shape"],
    ["rolling=12 light", "light background named"],
    ["rolling=12 white", "the pre-1.48 keyword, rewritten by :87's replaceAll"],
    ["rolling=12 whitewash", "the rewrite is unconditional: whitewash becomes lightwash"],
    ["rolling=12 create", "create background, so no subtraction and no SNAPSHOT"],
    ["rolling=12 sliding", "the paraboloid arm"],
    ["rolling=12 disable", "disable smoothing -- the checkbox is the field's negation"],
    ["rolling=12 separate", "separate colors, read only when isRGB"],
    ["rolling=0", "radius 0 -- :126's veto, and the five booleans keep their reset"],
    ["rolling=abc", "an invalid number: getNextNumber is NaN and :126 vetoes"]
];
var ROW_SPECIMENS = ["b8", "s16", "p32", "rgb", "flat8", "g8", "g16"];
for (var wi2 = 0; wi2 < ROW_OPTIONS.length; wi2++) {
    for (var wj = 0; wj < ROW_SPECIMENS.length; wj++) {
        var wname = ROW_SPECIMENS[wj];
        resetStatics();
        var wip = build(wname);
        var wimp = new ImagePlus(wname, wip);
        var wExpected = false;
        var wb = baseFor("row", wname,
                         {door: "setup+showDialog+run", radius: "-",
                          state: ROW_OPTIONS[wi2][0] === "" ? "(empty)" : ROW_OPTIONS[wi2][0],
                          note: wj === 0 ? ROW_OPTIONS[wi2][1] : ""});
        try {
            setOptions(ROW_OPTIONS[wi2][0]);
            var bs2 = new BackgroundSubtracter();
            var wflags = bs2.setup("", wimp);
            var wshown = bs2.showDialog(wimp, "Subtract Background...", null);
            var wfields = [["setupFlags", "" + wflags], ["showDialogFlags", "" + wshown],
                           ["options", "" + Macro.getOptions()]];
            for (var wk2 = 0; wk2 < 6; wk2++)
                wfields.push([FIELD_NAMES[wk2], "" + FIELDS[FIELD_NAMES[wk2]].get(bs2)]);
            wfields.push(["isRGB", "" + FIELDS["isRGB"].get(bs2)]);
            // `showDialog:110-111` adds SNAPSHOT for a 32-bit subtract, and it is
            // `PlugInFilterRunner` that acts on it -- there is no runner here, so the
            // snapshot is taken by hand exactly where the flag says the runner would.
            if ((wshown & 16384) !== 0) wip.snapshot();
            wExpected = !FIELDS["useParaboloid"].getBoolean(bs2) &&
                crashes(wname, FIELDS["radius"].getDouble(bs2));
            bs2.run(wip);
            var pc = pixelCells(wip, SPECIMENS[wname][0]);
            for (var wl = 0; wl < pc.length; wl++) wfields.push(pc[wl]);
            wfields.push(["error", "" + IJ.getErrorMessage()]);
            emit(wb, wfields);
        } catch (e) {
            emitThrew(wb, e, wExpected);
        }
        setOptions(null);
    }
}

// **The one arm of `showDialog` that writes anything outside the object is the arm this oracle
// cannot drive.** `:112-120` -- the six statics written back and
// `Prefs.set("bs.background", lightBackground)` -- is reached only when `Macro.getOptions()` is
// null, and a `GenericDialog` with no macro options does not dispose: `showDialog:1509-1512`
// takes the other branch and calls `setVisible(true)`, which puts a modal window on somebody's
// screen and blocks until they click it. That is the `desktop` lock, and no reference in this
// tree takes it. So the click arm is graded by
// `tests/test_background_subtracter.py::test_the_click_arm_writes_six_statics_and_one_preference`
// against the source, and the table says nothing about it -- which is the honest split, because
// a cell nobody measured is worse than no cell.
resetStatics();
setOptions(null);

// ------------------------------------------------------------------ 12. npasses
//
// `setNPasses` (`:752-759`). Two multiplications, sixteen corners, and the count it produces is
// the progress bar's denominator -- which the paraboloid arm can never reach, because
// `:291` increments `pass` once for the two `filter3x3` calls that `DIRECTION_PASSES+2` counts
// as two.
step("npasses");
var NP_COUNTS = [1, 3, 17];
for (var zi = 0; zi < NP_COUNTS.length; zi++) {
    for (var zk = 0; zk < 16; zk++) {
        var zrgb = (zk & 1) !== 0, zsep = (zk & 2) !== 0;
        var zpar = (zk & 4) !== 0, zsm = (zk & 8) !== 0;
        var zb = {group: "npasses", door: "setNPasses", radius: "-",
                  state: NP_COUNTS[zi] + " r" + (zrgb ? 1 : 0) + "s" + (zsep ? 1 : 0) +
                         "p" + (zpar ? 1 : 0) + "m" + (zsm ? 1 : 0),
                  note: zi === 0 && zk === 0 ? "nPasses *= 3, then *= 9 or 11" : ""};
        try {
            var zbs = new BackgroundSubtracter();
            FIELDS["isRGB"].setBoolean(zbs, zrgb);
            FIELDS["separateColors"].setBoolean(zbs, zsep);
            FIELDS["useParaboloid"].setBoolean(zbs, zpar);
            FIELDS["doPresmooth"].setBoolean(zbs, zsm);
            zbs.setNPasses(NP_COUNTS[zi]);
            emit(zb, [["nPasses", "" + FIELDS["nPasses"].get(zbs)],
                      ["pass", "" + FIELDS["pass"].get(zbs)]]);
        } catch (e) { emitThrew(zb, e, false); }
    }
}

// ---------------------------------------------------------------------------
var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var wi3 = 0; wi3 < rows.length; wi3++) {
    w0.write(rows[wi3] + "\n");
    w0.flush();
}
w0.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pi3 = 0; pi3 < PREF_KEYS_AFTER.length; pi3++) {
    var k0 = PREF_KEYS_AFTER[pi3];
    var seen = false;
    for (var pj3 = 0; pj3 < PREF_KEYS_BEFORE.length; pj3++) {
        if (PREF_KEYS_BEFORE[pj3] === k0) { seen = true; break; }
    }
    if (!seen) foreign.push(k0);
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("prefs.loaded", PREF_KEYS_AFTER.length > 0);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
for (var vi = 0; vi < STATIC_NAMES.length; vi++)
    envRow(STATIC_NAMES[vi] + ".initial", "" + STATIC_INITIAL[STATIC_NAMES[vi]]);
envRow("DIRECTION_PASSES", "" + F_DIRECTION_PASSES.getInt(null));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("ballRadii", BALL_RADII.length);
envRow("lines", LINE_ORDER.length);
envRow("hsbColours", sweep.length);
envRow("rowOptions", ROW_OPTIONS.length);
envRow("rows", rows.length);
envRow("rows.ok", okCount);
envRow("rows.raised", raisedCount);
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
step("cases: " + okCount + " OK, " + raisedCount + " raised, " + threwCount + " threw");

System.exit(0);
