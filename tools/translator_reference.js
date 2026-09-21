// ij1 1.54p reference for ij.plugin.filter.Translator, ImageProcessor.translate and
// getPixelInterpolated, under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/translator_survey.py --write-synth
//   .venv/Scripts/python.exe tools/translator_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/translator_reference.js
//   .venv/Scripts/python.exe tools/translator_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes docs/wayfinder/translator-reference.tsv and translator-env.tsv, which
// tests/test_translator.py reads back. Findings in docs/wayfinder/translator-rows.md
// ([#447](https://github.com/aseeber/PyFiji/issues/447)).
//
// THE ROW IS ONE CALL AND THE CALL IS ONE METHOD
// ==============================================
// `Translator.run:35` is `ip.translate(xOffset, yOffset)`, and `translate` is **concrete on
// `ImageProcessor` with no override in any subclass** -- the only geometry door in that class
// that is not abstract. `rotate`, `resize` and `scale` are four overrides apiece. So there is
// one arithmetic to grade and the per-type difference lives entirely in the three accessors it
// goes through, which is what gives this table its shape:
//
//   * the `translate` group is the sweep -- four classes, three interpolation methods, nine
//     offsets, three background states and a selection -- and `out_md5` is what discriminates.
//   * the `interp` group drives `getPixelInterpolated` **directly**, because that is where the
//     four classes differ: `ColorProcessor.java:370-375` has no method test at all and
//     `FloatProcessor.java:369-379` answers in `Float.floatToIntBits` bit patterns.
//
// AND THE ONE STATEMENT THAT LOOKS DEAD IS WHAT THE TWO GROUPS TOGETHER PROVE LIVE
// ===============================================================================
// `translate:2401-2402` is
//
//     ImageProcessor ip2 = this.duplicate();
//     ip2.setBackgroundValue(0.0);
//
// and the duplicate is only ever read from. `duplicate()` goes through `createProcessor`, which
// copies no background, so ip2's is its class's *initialiser* -- `255` on a `ByteProcessor`
// (`ByteProcessor.java:18`) -- until `:2402` overwrites it. The only read that consults it is
// `getBicubicInterpolatedPixel`'s edge arm (`:2044`), which is `getBilinearInterpolatedPixel`,
// which returns `getBackgroundValue()` a whole pixel outside the image (`:2058`).
//
// The two groups are the two halves of that claim, and neither alone is enough:
//
//   * `interp` sets a background of **77** on the processor it drives and the bicubic rows show
//     it reaching the answer -- so the sensitivity exists.
//   * `translate` sweeps `bg` over `unset`, `0` and `200` and every triple of digests must
//     **agree** -- so inside `translate` the caller's background cannot reach it.
//
// That is why `Translator.run` has no background statement at all where `Rotator.run:70-73`
// has two: the method hard-codes one and the row is not offered the choice.
//
// THE DIALOG IS MEASURED WITHOUT BEING SHOWN, AND `isMacro()` IS NOT WHAT OPTIONS MAKE TRUE
// =========================================================================================
// `GenericDialog.showDialog:1509-1512` disposes rather than showing when `Macro.getOptions()`
// is non-null, and `Macro.getOptions` gates on the **thread's name** (`Macro.java:86-95`), so
// the thread is renamed `Run$_translator` before the `row` group runs. `dispose:1948` calls
// `finalizeRecording:1573`, which calls the first dialog listener -- so `dialogItemChanged`
// runs, the three statics are written, and the whole of `showDialog` is graded by reading them
// back.
//
// **But `IJ.isMacro()` is `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`)
// and `Macro.setOptions` sets neither.** `Translator.showDialog:46-47` branches on it, so a
// reference that only set options would have measured one arm of that `if` and reported the
// other as unreachable. `macroRunning` is `private static` (`IJ.java:69`) and this script sets
// it by reflection, so the `row` group carries both arms with `isMacro` as a column.
//
// WHY NO FILE IS OPENED AND NO WINDOW SHOWS
// =========================================
// `ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md`
// §3), so a reference that read a TIFF would have loaded this machine's preferences before it
// measured anything. Every specimen is built from a fill recipe mirrored literally in
// `tools/translator_survey.py`, and `in_md5` is the join. The env table records the preference
// **key set** before and after -- #426's sharper form of #89's rule.
//
// NASHORN, ES5.1 -- no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS array is
// not a Java one (`Java.to`). `measuring.md` §1 has the list, and this script added two of its
// bullets: **an overload is picked by the argument's value**, so `Overlay.translate` is called
// through `ov["translate(double,double)"](dx, dy)` below rather than by inference; and
// **`"" + aJavaDouble` converts through a JS number** and prints `15` for `15.0`, so every
// reflected field here goes through `jstr` and `java.util.Objects.toString`.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var Color = Java.type("java.awt.Color");
var ImagePlus = Java.type("ij.ImagePlus");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Calibration = Java.type("ij.measure.Calibration");
var Translator = Java.type("ij.plugin.filter.Translator");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var Overlay = Java.type("ij.gui.Overlay");
var Roi = Java.type("ij.gui.Roi");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var Objects_ = Java.type("java.util.Objects");
var Float_ = Java.type("java.lang.Float");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/translator-reference.tsv";
var ENV = REPO + "/docs/wayfinder/translator-env.tsv";

function step(msg) { System.out.println("[translator] " + msg); }

// The ambient state, read before anything else -- #89's first rule in #426's sharper form: the
// witness is the **key set**, not the table's size, because a class's own static initialiser
// can write keys having read nothing.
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

Thread.currentThread().setName("Run$_translator");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection: Translator's three statics, its two dead members, and IJ.macroRunning.
//
// `setAccessible(true)` is what turns "read the source" into "measure the field". All three of
// Translator's statics are `private static` (`:12-13`, `:17`) and `dialogItemChanged` writes
// every one of them, so a case that did not reset them would measure the cases before it as
// much as itself.
var STATIC_NAMES = ["xOffset", "yOffset", "interpolationMethod"];
var STATIC_FIELDS = {};
var STATIC_INITIAL = {};
for (var si = 0; si < STATIC_NAMES.length; si++) {
    var sf = Translator.class.getDeclaredField(STATIC_NAMES[si]);
    sf.setAccessible(true);
    STATIC_FIELDS[STATIC_NAMES[si]] = sf;
    STATIC_INITIAL[STATIC_NAMES[si]] = sf.get(null);
}
function resetStatics() {
    for (var i = 0; i < STATIC_NAMES.length; i++)
        STATIC_FIELDS[STATIC_NAMES[i]].set(null, STATIC_INITIAL[STATIC_NAMES[i]]);
}
function readStatics() {
    var out = [];
    for (var i = 0; i < STATIC_NAMES.length; i++)
        out.push([STATIC_NAMES[i], jstr(STATIC_FIELDS[STATIC_NAMES[i]].get(null))]);
    return out;
}

// `previewing` (`:19`) and `overlayOnly` (`:21`) are instance fields, and `previewing` is the
// one nothing in the class reads -- measured here so that `ij1/translator.py` keeping it is a
// transcription rather than a guess.
var INSTANCE_NAMES = ["previewing", "overlayOnly", "flags"];
var INSTANCE_FIELDS = {};
for (var ii0 = 0; ii0 < INSTANCE_NAMES.length; ii0++) {
    var inf = Translator.class.getDeclaredField(INSTANCE_NAMES[ii0]);
    inf.setAccessible(true);
    INSTANCE_FIELDS[INSTANCE_NAMES[ii0]] = inf;
}

var MACRO_RUNNING = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING.setAccessible(true);
function setMacroRunning(v) { MACRO_RUNNING.set(null, v); }

var GD_FIELDS = {};
var GD_NAMES = ["defaultText", "sliderScales", "sliderDigits"];
for (var gi = 0; gi < GD_NAMES.length; gi++) {
    var gf = GenericDialog.class.getDeclaredField(GD_NAMES[gi]);
    gf.setAccessible(true);
    GD_FIELDS[GD_NAMES[gi]] = gf;
}
var DIGITS_METHOD = GenericDialog.class.getDeclaredMethod(
    "digits", Java.type("double").class);
DIGITS_METHOD.setAccessible(true);

// ---------------------------------------------------------------------------
// The specimens. `[bits, h, w, fills]`, a fill being `[y0, y1, x0, x1, value]` applied in order
// over a zero background. **Mirrored literally in tools/translator_survey.py**; `in_md5` is
// what says the two agree, and `--compare` re-derives it before it diffs a single cell.
//
// The recipes are `tools/rotator_reference.js`' character for character, deliberately: the two
// doors are the two halves of `Image > Transform`'s arithmetic and a difference between their
// tables should be the door and never the picture.
//
//   * `b8` is 24x18 8-bit: a hard vertical edge, a bright block off-centre so a translation is
//     not symmetric about either axis, and a 255 plateau.
//   * `inv8` is the same pixels under an **inverted LUT**, and here it is the specimen that
//     proves a *negative*: `translate` has no `isInvertedLut` arm where `ByteProcessor.rotate`
//     has one at `:1066`, so every `inv8` digest must equal its `b8` twin.
//   * `s16` is 20x16 16-bit with both ends of the range.
//   * `sig16` is the same array with a **signed** calibration. `rotate` writes `bgValue+32768`
//     for it (`ShortProcessor.java:761`); `translate` writes whatever `getPixel` returns
//     outside the array, which is a raw `0` -- so the same submenu vacates one row grey and
//     the other black, and these rows are where that is in the table.
//   * `f32` carries a `0x7FC0DEAD` NaN, both infinities and a negative zero.
//   * `rgb` is 24-bit with an **alpha-0** pixel, which separates the three arms' answers about
//     the alpha byte: the integer loop copies it, the bilinear arm forces it opaque through
//     `ColorProcessor.java:969`, and the bicubic detour forces it opaque over the *whole array*
//     through `setRGB:578`.
var SPECIMENS = {
    "b8": [8, 18, 24, [
        [0, 18, 0, 24, 10],
        [0, 18, 12, 24, 200],
        [3, 8, 2, 7, 255],
        [11, 14, 15, 20, 128],
        [0, 1, 0, 1, 0]]],
    "inv8": [8, 18, 24, [
        [0, 18, 0, 24, 10],
        [0, 18, 12, 24, 200],
        [3, 8, 2, 7, 255],
        [11, 14, 15, 20, 128],
        [0, 1, 0, 1, 0]]],
    "s16": [16, 16, 20, [
        [0, 16, 0, 20, 1000],
        [0, 16, 10, 20, 60000],
        [2, 6, 1, 6, 65535],
        [9, 12, 13, 18, 30000],
        [0, 1, 0, 1, 0]]],
    "sig16": [16, 16, 20, [
        [0, 16, 0, 20, 1000],
        [0, 16, 10, 20, 60000],
        [2, 6, 1, 6, 65535],
        [9, 12, 13, 18, 30000],
        [0, 1, 0, 1, 0]]],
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
        [0, 1, 0, 1, 0xFF000000]]]
};
var SPECIMEN_ORDER = ["b8", "inv8", "s16", "sig16", "f32", "rgb"];

// Every offset pair here selects a branch nothing else reaches.
//
//   15,15        the statics (`Translator.java:12-13`) -- what a click with every default does.
//   -15,-15      the same magnitude the other way. `getPixel` reads off the far edge instead of
//                the near one, and the vacated band moves to the opposite corner.
//   0,0          **not** an early return: `translate` has no `angle%360` guard, so this walks
//                every pixel of the ROI and copies it to itself.
//   2.5,1.5      the first fractional pair -- the interpolated arm, on two half-pixels.
//   3.7,-2.3     fractional, mixed signs. Under `NONE` the disjunction at `:2404` sends it down
//                the **integer** loop, where `(int)3.7` is 3 and `(int)-2.3` is -2, and the
//                answer differs from `getPixelInterpolated`'s own `NONE` arm by a whole pixel.
//   0.5,0.5      exactly half: `(int)0.5` is 0, so the `NONE` arm does not move the image at all
//                while `BILINEAR` moves it by half a pixel.
//   -0.5,-0.5    the same on the other side, where a truncating cast and a floor disagree.
//   3e9,0        a **whole** number that fails `:2403`, because `(int)3e9` saturates to
//                `Integer.MAX_VALUE`. Python's `int()` would have agreed with itself and taken
//                the other branch, so this pair is the one that separates the two languages'
//                casts rather than their arithmetic.
//   100.5,0      further than the image is wide, fractionally.
var OFFSETS = [[15, 15], [-15, -15], [0, 0], [2.5, 1.5], [3.7, -2.3], [0.5, 0.5],
               [-0.5, -0.5], [3e9, 0], [100.5, 0]];
var METHODS = [0, 1, 2];
var METHOD_NAMES = ["None", "Bilinear", "Bicubic"];

// `-1` is the **unset** field, which is not a background value: no `setBackgroundValue` call is
// made at all, so a `ByteProcessor`'s `bgColor` is its `255` initialiser. Every other entry is a
// call, and the whole point of the sweep is that all three must agree.
var BACKGROUNDS = [-1, 0, 200];

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "w", "h", "dx", "dy", "method", "roi", "bg",
               "door", "state", "in_md5", "outcome", "field", "value", "note"];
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

// **`"" + aJavaDouble` is not `Double.toString(aJavaDouble)` in Nashorn**, and the difference
// reaches the table: a reflected `private static double xOffset` of `15.0` comes back as a
// boxed `java.lang.Double`, and `"" + it` converts through a *JS* number, which prints `15`.
// `Objects.toString` dispatches to Java's own, which prints `15.0`. Every cell that carries a
// reflected field goes through this, so the table says what ij1 says rather than what Nashorn
// would rather it said.
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

// ---------------------------------------------------------------------------
// Building a specimen, and digesting one.
//
// One `ImageProcessor` per case, built from the recipe rather than read from a file -- see the
// header. `duplicate()` off a template would be faster and is not used, because `translate`
// writes in place and a template shared between cases would carry the previous case's answer.
function build(name) {
    var s = SPECIMENS[name];
    var bits = s[0], h = s[1], w = s[2], fills = s[3];
    var ip;
    if (bits === 8) ip = new ByteProcessor(w, h);
    else if (bits === 16) ip = new ShortProcessor(w, h);
    else if (bits === 32) ip = new FloatProcessor(w, h);
    else ip = new ColorProcessor(w, h);
    for (var fi = 0; fi < fills.length; fi++) {
        var f = fills[fi];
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
    if (name === "sig16") {
        // `ShortProcessor.isSigned16Bit()` is `cTable!=null && cTable[0]==-32768`
        // (`ImageProcessor.java:2611-2613`), and the only supported way to get that table is
        // `Calibration.setSigned16BitCalibration`.
        var imp = new ImagePlus("sig16", ip);
        var cal = imp.getCalibration();
        cal.setSigned16BitCalibration();
        ip.setCalibrationTable(cal.getCTable());
    }
    return ip;
}

// The pixels, as the bytes a digest is over. Java's own byte order throughout, so the Python
// side's `tobytes()` on a big-endian view is the same array.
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

// Four corners and the centre, named so a diff says *where* rather than only *that*. For this
// door the corners are what a translation vacates and the centre is what it fills from the
// source on every offset smaller than the image.
function probes(ip, bits) {
    var w = ip.getWidth(), h = ip.getHeight();
    var pts = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1],
               [(w / 2) | 0, (h / 2) | 0]];
    var out = [];
    for (var i = 0; i < pts.length; i++) {
        var x = pts[i][0], y = pts[i][1];
        if (bits === 32) out.push("" + Float_.floatToIntBits(ip.getf(x, y)));
        else out.push("" + ip.get(x, y));
    }
    return out.join(",");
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
    base.value = ("" + e).split(":")[0].split("(")[0];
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

// ------------------------------------------------------------------ 1. statics
//
// The three `private static` field initialisers, read out of the class, plus the two instance
// fields a fresh `Translator` starts with. Every number in `ij1/translator.py`'s constant block
// is one of these, and this is where they come from.
//
// `yOffset.initial` is the one worth looking at twice: it is `15`, the same as `xOffset`, and
// that equality is what hides `showDialog:50`'s use of the wrong static from every other group
// in this table.
step("statics");
var initial = [];
for (var ti = 0; ti < STATIC_NAMES.length; ti++)
    initial.push([STATIC_NAMES[ti], jstr(STATIC_INITIAL[STATIC_NAMES[ti]])]);
var fresh = new Translator();
for (var fi0 = 0; fi0 < INSTANCE_NAMES.length; fi0++)
    initial.push([INSTANCE_NAMES[fi0], jstr(INSTANCE_FIELDS[INSTANCE_NAMES[fi0]].get(fresh))]);
var IM_METHODS = ImageProcessor.getInterpolationMethods();
var imNames = [];
for (var ii = 0; ii < IM_METHODS.length; ii++) imNames.push("" + IM_METHODS[ii]);
initial.push(["interpolationMethods", imNames.join(",")]);
initial.push(["NONE", "" + ImageProcessor.NONE]);
emit({group: "statics", door: "fields",
      note: "Translator.java:11-21 -- the class's whole mutable state"}, initial);

// ------------------------------------------------------------------ 2. slider
//
// `addSlider`'s arithmetic, through a real `GenericDialog` under macro options. The dialog is
// never shown: nothing here calls `showDialog`, so the `Scrollbar` and the `TextField` are
// constructed and disposed without a peer ever being realised.
//
// **This group's reason is a negative and it is #431's finding read from the other side.**
// `GenericDialog.java:890-891` is
//
//     int digits = digits(stepSize);
//     if (digits==1 && "Angle:".equals(label)) digits = 2;
//
// a string comparison against the *caller's* label with exactly one customer in ij1's tree --
// `Rotator.showDialog:149`. This row's two fields are called `"X offset:"` and `"Y offset:"`,
// so they take `digits(0.1)` unmodified: the offsets read `15.0` where `Rotate... `'s angle
// reads `15.00`, from the same static value and the same step.
//
// Both of this row's calls are here, and the third case is the finding: `:50` passes `xOffset`
// where `yOffset` belongs, so the Y field's `defaultText` is `xOffset`'s -- indistinguishable
// while the two statics are equal, which they are at every initialiser.
step("slider");
var SLIDER_CASES = [
    ["X offset:", -100, 100, 15.0, 0.1, "Translator.showDialog:49 -- the row's first call"],
    ["Y offset:", -100, 100, 15.0, 0.1, "showDialog:50, and 15.0 is xOffset and not yOffset"],
    ["Y offset:", -100, 100, 5.0, 0.1, "what :50 would read if it passed yOffset after a 5"],
    ["Angle:", -90, 90, 15.0, 0.1, "Rotator's field, for the digits special case at :891"],
    ["X offset:", -100, 100, 120.0, 0.1, "default above max, clamped at :895"],
    ["X offset:", -100, 100, -120.0, 0.1, "default below min, clamped at :894"],
    ["X offset:", -100, 100, 15.0, 1.0, "a whole step: digits(1.0) is 0"],
    ["X offset:", -100, 100, 2.5, 0.1, "a fractional default over a 200-wide span"],
    ["X offset:", -100, 100, 0.0, 0.1, "the default a NaN static would not reach"]
];
for (var sc = 0; sc < SLIDER_CASES.length; sc++) {
    var C = SLIDER_CASES[sc];
    setOptions("");
    var gd = new GenericDialog("Translate");
    // `|`-separated and not space-separated, which `rotator_reference.js` could afford: this
    // row's labels contain a space, so a `state.split(" ", 1)` on the other side would take
    // `"X"` for the label and regrade a different call.
    var base = {group: "slider", door: "addSlider/5",
                state: C[0] + "|" + d2s(C[1]) + "|" + d2s(C[2]) + "|" + d2s(C[3]) +
                       "|" + d2s(C[4]),
                note: C[5]};
    try {
        gd.addSlider(C[0], C[1], C[2], C[3], C[4]);
        var dt = GD_FIELDS["defaultText"].get(gd);
        var scales = GD_FIELDS["sliderScales"].get(gd);
        var digs = GD_FIELDS["sliderDigits"].get(gd);
        emit(base, [["defaultText", "" + dt.elementAt(dt.size() - 1)],
                    ["scale", d2s(scales.get(scales.size() - 1))],
                    ["digits", "" + digs.get(digs.size() - 1)],
                    ["digitsOfStep", "" + DIGITS_METHOD.invoke(null, C[4])]]);
    } catch (e) {
        emitThrew(base, e, false);
    }
    gd.dispose();
    setOptions(null);
}

// ------------------------------------------------------------------ 3. interp
//
// `getPixelInterpolated(double,double)` driven **directly**, over all four classes and all
// three methods, on a processor whose background is **77**. This is the group that separates
// the four overrides, and there are three separations to make:
//
//   * `ColorProcessor.java:370-375` has **no method test**: its answer is the same on all three
//     rows, which is why `translate:2411-2412` needs the `filterRGB` detour to have a bicubic
//     RGB answer at all.
//   * `FloatProcessor.java:369-379` returns `Float.floatToIntBits`, so its `value` cells are
//     bit patterns where the two integer classes' are pixel values.
//   * the bilinear arm's bounds test is `x>=width-1`, one whole pixel narrower on each side
//     than `getBilinearInterpolatedPixel`'s `x<width` forty lines away -- so a coordinate in
//     the last column is `0` through this door and a clamped edge value through that one. The
//     `width-1.001`/`width-1.0`/`width-0.5` triples are what put that in the table.
//
// The background of 77 is what makes the bicubic rows' edge arm visible, and the `translate`
// group below is where the same background is set and provably cannot reach the answer.
step("interp");
var INTERP_POINTS = [[6.5, 6.5], [6.25, 7.75], [0.5, 0.5], [0.0, 0.0], [1.0, 1.0], [2.0, 2.0],
                     [-0.5, 3.0], [-1.5, 3.0], [3.0, -0.5], [11.0, 11.0],
                     [12.999, 5.0], [13.0, 5.0], [16.5, 6.0],
                     [5.0, 12.999], [5.0, 13.0], [5.0, 14.0]];
for (var pj = 0; pj < SPECIMEN_ORDER.length; pj++) {
    var pname = SPECIMEN_ORDER[pj];
    var pbits = SPECIMENS[pname][0];
    for (var pm = 0; pm < METHODS.length; pm++) {
        for (var pp = 0; pp < INTERP_POINTS.length; pp++) {
            var pip = build(pname);
            pip.setBackgroundValue(77);
            pip.setInterpolationMethod(METHODS[pm]);
            var P = INTERP_POINTS[pp];
            var pb = baseFor("interp", pname,
                             {door: "getPixelInterpolated", bg: "77",
                              method: METHOD_NAMES[METHODS[pm]],
                              state: d2s(P[0]) + "," + d2s(P[1]),
                              note: pp === 0 && pm === 0 && pj === 0 ?
                                  "ImageProcessor.java:2001 abstract; ByteProcessor.java:298, " +
                                  "ShortProcessor.java:341, FloatProcessor.java:369, " +
                                  "ColorProcessor.java:370" : ""});
            try {
                emit(pb, [["value", "" + pip.getPixelInterpolated(P[0], P[1])],
                          ["bgValue", d2s(pip.getBackgroundValue())]]);
            } catch (e) { emitThrew(pb, e, false); }
        }
    }
}

// `getPixel(int,int)` off the edge, which is the accessor the integer loop reads through and the
// reason a vacated band is black rather than the background. Four overrides, one `else return 0`.
var EDGE_POINTS = [[0, 0], [-1, 0], [0, -1], [-1, -1], [-15, -15], [1000, 0], [0, 1000]];
for (var ej = 0; ej < SPECIMEN_ORDER.length; ej++) {
    var ename = SPECIMEN_ORDER[ej];
    var eip = build(ename);
    eip.setBackgroundValue(77);
    for (var ep = 0; ep < EDGE_POINTS.length; ep++) {
        var E = EDGE_POINTS[ep];
        emit(baseFor("interp", ename,
                     {door: "getPixel", bg: "77",
                      state: E[0] + "," + E[1],
                      note: ep === 0 && ej === 0 ?
                          "ByteProcessor.java:243-248 and its three twins -- else return 0" : ""}),
             [["value", "" + eip.getPixel(E[0], E[1])]]);
    }
}

// ------------------------------------------------------------------ 4. translate
//
// The sweep. Four classes, three interpolation methods, nine offset pairs, three background
// states and a selection -- and `out_md5` is what a transcription has to reproduce.
//
// The `bg` sweep is an **equality** claim rather than a difference one: every triple of
// `unset`/`0`/`200` digests at one offset must agree, because `:2402` overwrites the duplicate's
// background before any read consults it. A transcription that passed the caller's background
// into the gather's edge arm would break exactly those rows and nothing else.
step("translate");
var ROI_RECTS = {"b8": [3, 2, 14, 11], "inv8": [3, 2, 14, 11], "s16": [2, 3, 12, 9],
                 "sig16": [2, 3, 12, 9], "f32": [2, 2, 11, 8], "rgb": [4, 3, 11, 10]};
function translateCase(name, dx, dy, method, bg, roiName) {
    var ip = build(name);
    var bits = SPECIMENS[name][0];
    var base = baseFor("translate", name,
                       {door: "translate", dx: d2s(dx), dy: d2s(dy),
                        method: METHOD_NAMES[method],
                        roi: roiName, bg: bg < 0 ? "unset" : "" + bg,
                        state: METHOD_NAMES[method] + " @" + d2s(dx) + "," + d2s(dy)});
    try {
        if (roiName !== "none") {
            var r = ROI_RECTS[name];
            ip.setRoi(new Roi(r[0], r[1], r[2], r[3]));
        }
        ip.setInterpolationMethod(method);
        if (bg >= 0) ip.setBackgroundValue(bg);
        ip.translate(dx, dy);
        emit(base, [["out_md5", digest(ip, bits)],
                    ["probe", probes(ip, bits)],
                    ["bgValue", d2s(ip.getBackgroundValue())]]);
    } catch (e) { emitThrew(base, e, false); }
}
for (var ri = 0; ri < SPECIMEN_ORDER.length; ri++) {
    var rname = SPECIMEN_ORDER[ri];
    for (var mi2 = 0; mi2 < METHODS.length; mi2++) {
        for (var oi2 = 0; oi2 < OFFSETS.length; oi2++)
            translateCase(rname, OFFSETS[oi2][0], OFFSETS[oi2][1], METHODS[mi2], 0, "none");
        // The background sweep at the one fractional offset whose bicubic arm reaches past
        // every edge, and the selection at the row's own defaults.
        for (var bgi = 0; bgi < BACKGROUNDS.length; bgi++)
            translateCase(rname, 2.5, 1.5, METHODS[mi2], BACKGROUNDS[bgi], "none");
        translateCase(rname, 15, 15, METHODS[mi2], 0, "inner");
        translateCase(rname, 2.5, 1.5, METHODS[mi2], 0, "inner");
        translateCase(rname, -2.5, -1.5, METHODS[mi2], 200, "inner");
    }
}

// The deprecated `translate(int,int,boolean)` overload (`:2425-2427`), which ignores its
// `eraseBackground` argument and delegates. Both booleans, so the table says so rather than the
// javadoc.
for (var di2 = 0; di2 < 2; di2++) {
    var dip = build("b8");
    dip.setInterpolationMethod(1);
    dip.setBackgroundValue(200);
    dip.translate(3, 2, di2 === 0);
    emit(baseFor("translate", "b8",
                 {door: "translate/3", dx: "3", dy: "2", method: "Bilinear", roi: "none",
                  bg: "200", state: "eraseBackground=" + (di2 === 0),
                  note: di2 === 0 ? "ImageProcessor.java:2422-2427 -- @deprecated, and the " +
                                    "boolean is not read" : ""}),
         [["out_md5", digest(dip, 8)], ["probe", probes(dip, 8)]]);
}

// ------------------------------------------------------------------ 5. overlay
//
// `Overlay.translate(double,double)` (`Overlay.java:196-199`), which `Translator.run:38` is the
// only caller of in ij1's tree, and the `Roi.translate(double,double)` (`Roi.java:293-302`)
// underneath it. Two arms, chosen by `subPixelResolution() || !intArgs`, and the `int` overload
// is **not** the integer arm: it widens its arguments and the same predicate decides again.
//
// This group is why `ij1/overlay.py`'s `translate` changed in this ticket: it had been calling
// `setLocation(roi.x+dx, roi.y+dy)` for every ROI, which is the `else` branch unconditionally,
// and a subpixel selection takes the other one even for a whole-pixel move.
step("overlay");
var OVERLAY_CASES = [
    ["plain", 15, 15, "an ordinary Roi and whole offsets -- the int arm at :299-301"],
    ["plain", 2.5, 1.5, "fractional, so !intArgs and the float arm runs on a plain Roi"],
    ["plain", -15, -15, "whole and negative: (int)-15 is -15, still the int arm"],
    ["sub", 15, 15, "a subpixel Roi and WHOLE offsets -- the float arm all the same"],
    ["sub", 2.5, 1.5, "both disjuncts true"],
    ["plain", 3e9, 0, "(int)3e9 saturates, so intArgs is false and a whole offset floats"]
];
for (var oj2 = 0; oj2 < OVERLAY_CASES.length; oj2++) {
    var OC = OVERLAY_CASES[oj2];
    var ov = new Overlay();
    var roi0 = OC[0] === "sub" ? new Roi(4.25, 4.5, 8.0, 6.0) : new Roi(4, 4, 8, 6);
    ov.add(roi0);
    var ob2 = {group: "overlay", door: "Overlay.translate/double", dx: d2s(OC[1]),
               dy: d2s(OC[2]), state: OC[0] + " @" + d2s(OC[1]) + "," + d2s(OC[2]),
               note: OC[3]};
    try {
        var before = ov.get(0).subPixelResolution();
        // **The signature is named and not inferred.** `Overlay` has both `translate(int,int)`
        // and `translate(double,double)`, and Nashorn picks by the *value*: `translate(15, 15)`
        // resolves to the int overload and `translate(3e9, 0)` resolves to neither and throws
        // `NoSuchMethodException`. Naming it is what makes this group about the overload
        // `Translator.run:38` reaches rather than about Nashorn's arithmetic.
        ov["translate(double,double)"](OC[1], OC[2]);
        var r1 = ov.get(0).getBounds();
        var fb = ov.get(0).getFloatBounds();
        emit(ob2, [["subPixelBefore", "" + before],
                   ["subPixelAfter", "" + ov.get(0).subPixelResolution()],
                   ["bounds", r1.x + "," + r1.y + "," + r1.width + "," + r1.height],
                   ["floatBounds", d2s(fb.getX()) + "," + d2s(fb.getY()) + "," +
                                   d2s(fb.getWidth()) + "," + d2s(fb.getHeight())]]);
    } catch (e) { emitThrew(ob2, e, false); }
}

// The `int` overload (`:188-191`), so the table holds both signatures' answers on the same ROI
// and the claim that they share a body is a measurement.
for (var oj3 = 0; oj3 < 2; oj3++) {
    var ov2 = new Overlay();
    ov2.add(oj3 === 0 ? new Roi(4, 4, 8, 6) : new Roi(4.25, 4.5, 8.0, 6.0));
    var ob3 = {group: "overlay", door: "Overlay.translate/int", dx: "15", dy: "15",
               state: (oj3 === 0 ? "plain" : "sub") + " @15,15",
               note: oj3 === 0 ? "Overlay.java:188-191 -- the same body as :196-199" : ""};
    try {
        ov2["translate(int,int)"](15, 15);
        var r2 = ov2.get(0).getBounds();
        var fb2 = ov2.get(0).getFloatBounds();
        emit(ob3, [["subPixelAfter", "" + ov2.get(0).subPixelResolution()],
                   ["bounds", r2.x + "," + r2.y + "," + r2.width + "," + r2.height],
                   ["floatBounds", d2s(fb2.getX()) + "," + d2s(fb2.getY()) + "," +
                                   d2s(fb2.getWidth()) + "," + d2s(fb2.getHeight())]]);
    } catch (e) { emitThrew(ob3, e, false); }
}

// ------------------------------------------------------------------ 6. row
//
// The plugin, driven end to end under macro options, with `IJ.macroRunning` forced both ways so
// the `if (IJ.isMacro())` at `:46-47` has both arms in the table. `setup` runs, then
// `showDialog` -- which disposes rather than showing and calls `dialogItemChanged` on the way --
// and the three statics are read back.
//
// **The options string cannot reach an interpolated arm when `isMacro()` is true**, which is
// this group's finding: `:47` overwrites the static before `:51` builds the choice, so
// `interpolation=Bicubic` is parsed, recorded and discarded. With `macroRunning` false the same
// string is honoured -- and nothing but a real macro makes it true.
step("row");
var ROW_OPTIONS = [
    ["", "no key at all: both offsets keep their statics"],
    ["x=30 y=5", "the recorder's own shape -- and the two statics end up different"],
    ["x=30 y=5 interpolation=Bicubic", "named, and :46-47 is what decides whether it survives"],
    ["x=2.5 y=1.5 interpolation=Bilinear", "fractional, so translate's else arm is selected"],
    ["x=abc y=5", "an invalid number: dialogItemChanged vetoes at :72-75, after writing y"],
    ["y=5", "only the second field named; x falls back to its static"]
];
for (var oi = 0; oi < ROW_OPTIONS.length; oi++) {
    for (var mr = 0; mr < 2; mr++) {
        for (var oj = 0; oj < SPECIMEN_ORDER.length; oj++) {
            var oname = SPECIMEN_ORDER[oj];
            if (oname === "inv8" || oname === "sig16") continue;   // the dialog sees no LUT
            resetStatics();
            var oip = build(oname);
            var oimp = new ImagePlus(oname, oip);
            var ob = baseFor("row", oname,
                             {door: "setup+showDialog", roi: "none",
                              state: (ROW_OPTIONS[oi][0] === "" ? "(empty)" :
                                      ROW_OPTIONS[oi][0]) + " macroRunning=" + (mr === 1),
                              note: oj === 0 && mr === 0 ? ROW_OPTIONS[oi][1] : ""});
            try {
                setOptions(ROW_OPTIONS[oi][0]);
                setMacroRunning(mr === 1);
                var tr = new Translator();
                var flags = tr.setup("", oimp);
                var shown = tr.showDialog(oimp, "Translate...", null);
                var fields = [["setupFlags", "" + flags], ["showDialogFlags", "" + shown],
                              ["isMacro", "" + IJ.isMacro()],
                              ["options", "" + Macro.getOptions()],
                              ["error", "" + IJ.getErrorMessage()],
                              ["previewing",
                               jstr(INSTANCE_FIELDS["previewing"].get(tr))],
                              ["overlayOnly",
                               jstr(INSTANCE_FIELDS["overlayOnly"].get(tr))]];
                var st = readStatics();
                for (var sj = 0; sj < st.length; sj++) fields.push(st[sj]);
                emit(ob, fields);
            } catch (e) {
                emitThrew(ob, e, false);
            }
            setMacroRunning(false);
            setOptions(null);
        }
    }
}

// `setup` on its own, with and without an overlay -- the only thing `:23-30` branches on, and
// the field `run` reads three times. No options and no `macroRunning`, which is the arm a click
// takes.
step("setup");
var SETUP_CASES = [["none", "no overlay: origOverlay stays null and run's second half is dead"],
                   ["one", "one ROI: the checkbox at :52-53 is offered and run:36 is live"]];
for (var ui = 0; ui < SETUP_CASES.length; ui++) {
    resetStatics();
    var uip = build("b8");
    var uimp = new ImagePlus("b8", uip);
    if (SETUP_CASES[ui][0] === "one") {
        var uov = new Overlay();
        uov.add(new Roi(4, 4, 8, 6));
        uimp.setOverlay(uov);
    }
    var ub = baseFor("setup", "b8", {door: "setup", roi: SETUP_CASES[ui][0],
                                     state: SETUP_CASES[ui][0], note: SETUP_CASES[ui][1]});
    try {
        setOptions(null);
        var tr2 = new Translator();
        var f2 = tr2.setup("", uimp);
        var origField = Translator.class.getDeclaredField("origOverlay");
        origField.setAccessible(true);
        var orig = origField.get(tr2);
        emit(ub, [["setupFlags", "" + f2],
                  ["origOverlay", orig === null ? "null" : "" + orig.size()],
                  ["overlayAfter", uimp.getOverlay() === null ? "null" :
                                   "" + uimp.getOverlay().size()],
                  ["flags", jstr(INSTANCE_FIELDS["flags"].get(tr2))]]);
    } catch (e) { emitThrew(ub, e, false); }
}

resetStatics();
setMacroRunning(false);
setOptions(null);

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
    for (var pj2 = 0; pj2 < PREF_KEYS_BEFORE.length; pj2++) {
        if (PREF_KEYS_BEFORE[pj2] === k0) { seen = true; break; }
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
    envRow(STATIC_NAMES[vi] + ".initial", jstr(STATIC_INITIAL[STATIC_NAMES[vi]]));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("offsets", OFFSETS.length);
envRow("methods", METHODS.length);
envRow("interpPoints", INTERP_POINTS.length);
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
