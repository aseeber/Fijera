// ij1 1.54p reference for ij.plugin.filter.Rotator and ImageProcessor.rotate, under jjs, with
// no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/rotator_survey.py --write-synth
//   .venv/Scripts/python.exe tools/rotator_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/rotator_reference.js
//   .venv/Scripts/python.exe tools/rotator_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes docs/wayfinder/rotator-reference.tsv and rotator-env.tsv, which tests/test_rotator.py
// reads back. Findings in docs/wayfinder/rotator-rows.md
// ([#431](https://github.com/aseeber/PyFiji/issues/431)).
//
// THE ROW IS ONE CALL AND THE CALL IS FOUR METHODS
// ================================================
// `Rotator.run:74` is `ip.rotate(angle)`, and `rotate` is abstract on `ImageProcessor` with
// four overrides that agree on sixty lines and disagree on six. The `rotate` group drives all
// four over every interpolation method, every angle that selects a branch, and both background
// states; `out_md5` is what discriminates and the probes are so a diff names the branch.
//
// Four of those six disagreements have a group of their own, because each is one statement:
//
//   * `angle%360==0` returns early on **ByteProcessor and ColorProcessor only**
//     (`ByteProcessor.java:1055`, `ColorProcessor.java:1038`). `ShortProcessor` and
//     `FloatProcessor` have no such line, so a 360-degree rotation of a 16- or 32-bit image
//     resamples about a centre `Math.sin(-2*PI)` misses by 2.4e-16. Angles 0, 360 and -360 are
//     in the sweep for that one statement.
//   * The **bicubic** arm's edge interpolator needs a background, and `ShortProcessor.rotate`
//     is the one class of the three that never gives its `ip2` one (`:744-745` against
//     `ByteProcessor.java:1060-1062` and `FloatProcessor.java:683-684`). The `bg` sweep at a
//     non-zero background is what separates it.
//   * `FloatProcessor.get(x,y)` is `Float.floatToIntBits` (`:309-311`), and the gather reads
//     `ip2.get(u,v)` (`ImageProcessor.java:2043`). So a **32-bit bicubic rotation convolves
//     IEEE-754 bit patterns**. The `gather` group calls the method directly so the claim is a
//     measurement and not a reading.
//   * RGB has no bicubic of its own: `ColorProcessor.rotate:1040-1043` leaves into
//     `filterRGB(RGB_ROTATE)`, three `ByteProcessor` rotations repacked by `setRGB:578` under
//     a forced `0xff000000`. The `rgb` specimen carries an alpha-0 pixel so the two arms'
//     answers about the alpha byte are in the table rather than in this comment.
//
// AND THE DIALOG IS MEASURED WITHOUT BEING SHOWN
// ==============================================
// `GenericDialog.showDialog:1509-1512` disposes rather than showing when `Macro.getOptions()`
// is non-null, and `Macro.getOptions` gates on the **thread's name** (`Macro.java:86-95`), so
// the thread is renamed `Run$_rotator` before the `row` group runs. `dispose:1948` calls
// `finalizeRecording:1573`, which calls the first dialog listener -- so `dialogItemChanged`
// runs, the five statics are written, and the whole of `showDialog` is graded by reading them
// back. That is the chain `docs/wayfinder/rotator-rows.md` is about.
//
// The `slider` group is the same trick one level down: `addSlider` is called on a real
// `GenericDialog` and its `defaultText`, `sliderScales` and `sliderDigits` vectors are read by
// reflection. `PyFiji has no java.awt.Scrollbar peer metric, so `generic_dialog.add_slider`
// refuses -- but `generic_dialog.slider_parameters` is everything the method computes, and this
// group is what grades it. The one statement it exists for is `:890-891`:
//
//     int digits = digits(stepSize);
//     if (digits==1 && "Angle:".equals(label))
//         digits = 2;
//
// a **string comparison against the caller's label**, with exactly one customer in ij1's tree
// and it is this row. The group drives `"Angle:"` and three near misses.
//
// WHY NO FILE IS OPENED AND NO WINDOW SHOWS
// =========================================
// `ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md`
// §3), so a reference that read a TIFF would have loaded this machine's preferences before it
// measured anything. Every specimen is built from a fill recipe mirrored literally in
// `tools/rotator_survey.py`, and `in_md5` is the join. The env table records the preference
// **key set** before and after -- #426's sharper form of #89's rule.
//
// NASHORN, ES5.1 -- no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS array is
// not a Java one (`Java.to`). `measuring.md` §1 has the list.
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
var Rotator = Java.type("ij.plugin.filter.Rotator");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var Roi = Java.type("ij.gui.Roi");
var LineRoi = Java.type("ij.gui.Line");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var ByteArray = Java.type("byte[]");
var ShortArray = Java.type("short[]");
var FloatArray = Java.type("float[]");
var IntArray = Java.type("int[]");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/rotator-reference.tsv";
var ENV = REPO + "/docs/wayfinder/rotator-env.tsv";

function step(msg) { System.out.println("[rotator] " + msg); }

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

Thread.currentThread().setName("Run$_rotator");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection: Rotator's five statics, and GenericDialog's four slider vectors.
//
// `setAccessible(true)` is what turns "read the source" into "measure the field". All five of
// Rotator's are `private static` (`:13-16`, `:24`) and `dialogItemChanged` writes every one of
// them, so a case that did not reset them would measure the cases before it as much as itself.
var STATIC_NAMES = ["angle", "fillWithBackground", "enlarge", "gridLines",
                    "interpolationMethod"];
var STATIC_FIELDS = {};
var STATIC_INITIAL = {};
for (var si = 0; si < STATIC_NAMES.length; si++) {
    var sf = Rotator.class.getDeclaredField(STATIC_NAMES[si]);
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
        out.push([STATIC_NAMES[i], "" + STATIC_FIELDS[STATIC_NAMES[i]].get(null)]);
    return out;
}

var GD_FIELDS = {};
var GD_NAMES = ["defaultText", "sliderScales", "sliderDigits", "sliderIndexes"];
for (var gi = 0; gi < GD_NAMES.length; gi++) {
    var gf = GenericDialog.class.getDeclaredField(GD_NAMES[gi]);
    gf.setAccessible(true);
    GD_FIELDS[GD_NAMES[gi]] = gf;
}
var DIGITS_METHOD = GenericDialog.class.getDeclaredMethod(
    "digits", Java.type("double").class);
DIGITS_METHOD.setAccessible(true);

// `getBicubicInterpolatedPixel` is public; its edge arm is package-private final, which is why
// this one needs the reflection and the other does not.
var GET_BILINEAR = ImageProcessor.class.getDeclaredMethod(
    "getBilinearInterpolatedPixel", Java.type("double").class, Java.type("double").class);
GET_BILINEAR.setAccessible(true);

// ---------------------------------------------------------------------------
// The specimens. `[bits, h, w, fills]`, a fill being `[y0, y1, x0, x1, value]` applied in order
// over a zero background. **Mirrored literally in tools/rotator_survey.py**; `in_md5` is what
// says the two agree, and `--compare` re-derives it before it diffs a single cell.
//
//   * `b8` is 24x18 8-bit: a hard vertical edge, a bright block off-centre so a rotation is not
//     symmetric about either axis, and a 255 plateau so the bicubic arm's clamp is live.
//   * `inv8` is the same pixels under an **inverted LUT**, which is the only specimen that can
//     reach `ByteProcessor.rotate:1066`'s `if (!bgColorSet && isInvertedLut()) bgColor = 0` --
//     and only at the `unset` background, because setting one to zero still sets the flag.
//   * `s16` is 20x16 16-bit with both ends of the range.
//   * `sig16` is the same array with a **signed** calibration, so `isSigned16Bit()` is true and
//     `ShortProcessor.java:761`'s `bgValue+32768` is the background actually written.
//   * `f32` carries a `0x7FC0DEAD` NaN, both infinities and a negative zero: the float arm
//     neither clamps nor rounds, and the gather reads bit patterns.
//   * `rgb` is 24-bit with an **alpha-0** pixel, which is the one specimen that separates the
//     bicubic arm (repacked opaque by `setRGB:578`) from the other two (`bgColor` raw).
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

// Every angle here selects a branch nothing else reaches.
//
//   15      the static default (`Rotator.java:13`) -- what a click with every default does.
//   -15     the same magnitude the other way, which is the sign of `sa` and nothing else.
//   45      the corners furthest outside the image, so the background arm writes the most.
//   90      `Math.cos(-PI/2)` is 6.1e-17 and not zero: a "quarter turn" through this door is
//           not `Rotate 90 Degrees Right` and does not have to agree with it.
//   7.3     no symmetry at all.
//   180     `sa` is -1.2e-16, the smallest non-zero shear in the sweep.
//   0       the `angle%360` guard's first arm.
//   360     its second, and the two classes without the guard are what this angle is for.
//   -360    `Java`'s `%` keeps the dividend's sign, so `-360.0%360` is `-0.0` and `==0` is
//           still true -- the guard fires. A transcription using Python's `%` agrees here and
//           would not on a negative operand that is not a multiple.
var ANGLES = [15, -15, 45, 90, 7.3, 180, 0, 360, -360];
var METHODS = [0, 1, 2];
var METHOD_NAMES = ["None", "Bilinear", "Bicubic"];

// `-1` is the **unset** field, which is not a background value: no `setBackgroundValue` call is
// made at all, so `ByteProcessor`'s `bgColor` is its `255` initialiser and `bgColorSet` is
// false. Every other entry is a call.
var BACKGROUNDS = [-1, 0, 200];

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "w", "h", "angle", "method", "roi", "bg",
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

// ---------------------------------------------------------------------------
// Building a specimen, and digesting one.
//
// One `ImageProcessor` per case, built from the recipe rather than read from a file -- see the
// header. `duplicate()` off a template would be faster and is not used, because `rotate` writes
// in place and a template shared between cases would carry the previous case's answer.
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
        var bitsMode = false;
        if (typeof value === "object" && value !== null && value[0] === "bits") {
            bitsMode = true;
            value = Float_.intBitsToFloat(value[1] | 0);
        }
        for (var y = f[0]; y < f[1]; y++) {
            for (var x = f[2]; x < f[3]; x++) {
                if (bits === 32) ip.setf(x, y, value);
                else ip.set(x, y, value | 0);
            }
        }
        if (bitsMode) value = value;   // keep the branch honest under a linter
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
    // `ip.getPixels()` already hands back a Java array, so there is no `Java.to` here —
    // that one converts a *JS* array and throws `is not an Object` on a real `byte[]`.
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

// Four corners and the centre, named so a diff says *where* rather than only *that*. The
// corners are the pixels a rotation fills from the background and the centre is the one it
// fills from the source on every angle.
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
// The five `private static` field initialisers, read out of the class. Every number in
// `ij1/rotator.py`'s constant block is one of these, and this is where they come from.
step("statics");
var initial = [];
for (var ti = 0; ti < STATIC_NAMES.length; ti++)
    initial.push([STATIC_NAMES[ti], "" + STATIC_INITIAL[STATIC_NAMES[ti]]]);
initial.push(["GRID", "" + Rotator.GRID]);
// A Java `String[]` has no `.join` in Nashorn; `Arrays.toString` would add brackets.
var IM_METHODS = ImageProcessor.getInterpolationMethods();
var imNames = [];
for (var ii = 0; ii < IM_METHODS.length; ii++) imNames.push("" + IM_METHODS[ii]);
initial.push(["interpolationMethods", imNames.join(",")]);
emit({group: "statics", door: "fields",
      note: "Rotator.java:11,13-16,24 -- the class's whole mutable state"}, initial);

// ------------------------------------------------------------------ 2. slider
//
// `addSlider`'s arithmetic, through a real `GenericDialog` under macro options. The dialog is
// never shown: nothing here calls `showDialog`, so the `Scrollbar` and the `TextField` are
// constructed and disposed without a peer ever being realised.
//
// `digits(double)` is called directly as well, because it is the half of the answer that has
// nothing to do with the label and the two are worth failing independently.
step("slider");
var SLIDER_CASES = [
    ["Angle:", -90, 90, 15.0, 0.1, "Rotator.showDialog:149 -- the row's own call"],
    ["Angle:", -90, 90, 15.0, 1.0, "the special case needs digits==1; a whole step is 0"],
    ["Angle", -90, 90, 15.0, 0.1, "no colon, so :891's equals() is false"],
    ["angle:", -90, 90, 15.0, 0.1, "lower case, so :891's equals() is false"],
    ["Value:", 0.0, 5.0, 1.0, 0.02, "ImageMath.getGammaValue:167 -- the other caller"],
    ["Angle:", -90, 90, 120.0, 0.1, "default above max, clamped at :895"],
    ["Angle:", -90, 90, -120.0, 0.1, "default below min, clamped at :894"],
    ["Angle:", -90, 90, 15.0, 0.0, "step<=0 becomes 1 at :888"],
    ["Angle:", -90, 90, 15.0, -0.25, "a negative step: abs() at :892, digits() at :889"],
    ["Angle:", -90, 90, 15.0, 0.001, "three digits, so the special case does not fire"],
    ["Width:", 0, 10, 2.5, null, "the four-argument overload, span 10 -- no float arm"],
    ["Width:", 0, 4, 2.5, null, "the four-argument overload, span 4 and not whole: scale 50"]
];
for (var sc = 0; sc < SLIDER_CASES.length; sc++) {
    var C = SLIDER_CASES[sc];
    setOptions("");
    var gd = new GenericDialog("Rotate");
    var base = {group: "slider", door: C[4] === null ? "addSlider/4" : "addSlider/5",
                state: C[0] + " " + C[1] + ".." + C[2] + " @" + d2s(C[3]) +
                       (C[4] === null ? "" : " step " + d2s(C[4])),
                note: C[5]};
    try {
        if (C[4] === null) gd.addSlider(C[0], C[1], C[2], C[3]);
        else gd.addSlider(C[0], C[1], C[2], C[3], C[4]);
        var dt = GD_FIELDS["defaultText"].get(gd);
        var scales = GD_FIELDS["sliderScales"].get(gd);
        var digs = GD_FIELDS["sliderDigits"].get(gd);
        emit(base, [["defaultText", "" + dt.elementAt(dt.size() - 1)],
                    ["scale", d2s(scales.get(scales.size() - 1))],
                    ["digits", "" + digs.get(digs.size() - 1)],
                    ["digitsOfStep", C[4] === null ? "-" :
                        "" + DIGITS_METHOD.invoke(null, C[4])]]);
    } catch (e) {
        emitThrew(base, e, false);
    }
    gd.dispose();
    setOptions(null);
}

// `digits(double)` on its own, over the strings `Double.toString` prints. This is the half of
// the slider's answer that is arithmetic rather than a label comparison.
var DIGIT_STEPS = [0.1, 0.02, 1.0, 0.0, 2.5, 0.001, 1e-5, 1.5e-4, 0.30000000000000004, 100.0];
for (var di = 0; di < DIGIT_STEPS.length; di++) {
    emit({group: "slider", door: "digits", state: d2s(DIGIT_STEPS[di]),
          note: di === 0 ? "GenericDialog.java:901-920 -- it counts the printed string" : ""},
         [["digits", "" + DIGITS_METHOD.invoke(null, DIGIT_STEPS[di])],
          ["printed", "" + Double_.toString(DIGIT_STEPS[di])]]);
}

// ------------------------------------------------------------------ 3. background
//
// `setBackgroundValue` and `setBackgroundColor`, the two setters `Rotator.run:70-73` chooses
// between, over all four classes. Four clamps and three arithmetics; `rotate` reads the answer.
step("background");
var BG_VALUES = [0, 200, -5, 300, 70000, 0.7, 255.7];
var BG_COLORS = [["white", 0xFFFFFF], ["black", 0x000000], ["red", 0xFF0000],
                 ["grey", 0x808080]];
for (var bi = 0; bi < SPECIMEN_ORDER.length; bi++) {
    var bname = SPECIMEN_ORDER[bi];
    for (var bv = 0; bv < BG_VALUES.length; bv++) {
        var bip = build(bname);
        var bb = baseFor("background", bname,
                         {door: "setBackgroundValue", state: d2s(BG_VALUES[bv]),
                          bg: d2s(BG_VALUES[bv])});
        try {
            bip.setBackgroundValue(BG_VALUES[bv]);
            emit(bb, [["value", d2s(bip.getBackgroundValue())]]);
        } catch (e) { emitThrew(bb, e, false); }
    }
    for (var bc = 0; bc < BG_COLORS.length; bc++) {
        var cip = build(bname);
        var cb = baseFor("background", bname,
                         {door: "setBackgroundColor", state: BG_COLORS[bc][0],
                          bg: BG_COLORS[bc][0],
                          note: bc === 0 && bi === 0 ?
                              "four overrides, three arithmetics -- ByteProcessor.java:330, " +
                              "ShortProcessor.java:1003, FloatProcessor.java:1033, " +
                              "ColorProcessor.java:119" : ""});
        try {
            cip.setBackgroundColor(new Color(BG_COLORS[bc][1] | 0));
            emit(cb, [["value", d2s(cip.getBackgroundValue())],
                      ["bestIndex", "" + cip.getBestIndex(new Color(BG_COLORS[bc][1] | 0))],
                      ["min", d2s(cip.getMin())], ["max", d2s(cip.getMax())]]);
        } catch (e) { emitThrew(cb, e, false); }
    }
}

// ------------------------------------------------------------------ 4. gather
//
// `getBicubicInterpolatedPixel` and its edge arm, driven directly at coordinates chosen to sit
// on both sides of `:2035`'s test. The 32-bit rows are the group's reason: `ip2.get(u,v)` is
// `Float.floatToIntBits` and the kernel convolves bit patterns.
step("gather");
var GATHER_POINTS = [[6.5, 6.5], [6.25, 7.75], [1.0, 1.0], [0.5, 0.5], [2.0, 2.0],
                     [-0.5, 3.0], [-1.5, 3.0], [3.0, -0.5], [16.0, 6.0], [11.0, 11.0],
                     [0.0, 0.0], [5.0, 12.999]];
for (var gj = 0; gj < SPECIMEN_ORDER.length; gj++) {
    var gname = SPECIMEN_ORDER[gj];
    if (gname === "rgb") continue;     // no route reaches the gather on a ColorProcessor
    for (var gp = 0; gp < GATHER_POINTS.length; gp++) {
        var gip = build(gname);
        gip.setBackgroundValue(77);
        var P = GATHER_POINTS[gp];
        var gb = baseFor("gather", gname,
                         {door: "getBicubicInterpolatedPixel", bg: "77",
                          state: d2s(P[0]) + "," + d2s(P[1]),
                          note: gp === 0 && gj === 0 ?
                              "ImageProcessor.java:2032-2048; the edge arm is :2050-2059" : ""});
        try {
            emit(gb, [["bicubic", d2s(gip.getBicubicInterpolatedPixel(P[0], P[1], gip))],
                      ["bilinearEdge", d2s(GET_BILINEAR.invoke(gip, P[0], P[1]))],
                      ["get", "" + gip.get(
                          Math.max(0, Math.min(gip.getWidth() - 1, Math.floor(P[0]))),
                          Math.max(0, Math.min(gip.getHeight() - 1, Math.floor(P[1]))))]]);
        } catch (e) { emitThrew(gb, e, false); }
    }
}
// `cubic(double)` itself, public and static, over the whole support and past both ends.
var CUBIC_XS = [0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.9999, 2.0, 2.5, -0.5, -1.75, -3.0];
for (var ci = 0; ci < CUBIC_XS.length; ci++) {
    emit({group: "gather", door: "cubic", state: d2s(CUBIC_XS[ci]),
          note: ci === 0 ? "ImageProcessor.java:2062-2070, a=0.5" : ""},
         [["cubic", d2s(ImageProcessor.cubic(CUBIC_XS[ci]))]]);
}

// ------------------------------------------------------------------ 4b. trig
//
// `rotate`'s three lines of trigonometry (`:1068-1070`), as raw 64-bit patterns, over every
// angle in the sweep and one more. **`Math.sin` and `Math.cos` are 1-ulp methods and not
// `StrictMath`'s**, so this group is what says which of the two this JVM answers with and
// where a Python libm can legitimately differ. `image_processor.rotate_trig`'s docstring is
// the finding; `--compare` re-drives every disagreeing pixel cell with the pair measured here
// and requires an exact match, so the divergence cannot cover a second defect.
step("trig");
var Math_ = Java.type("java.lang.Math");
var StrictMath_ = Java.type("java.lang.StrictMath");
var TRIG_ANGLES = ANGLES.concat([33]);
for (var gi2 = 0; gi2 < TRIG_ANGLES.length; gi2++) {
    var a2 = TRIG_ANGLES[gi2];
    var rad = -a2 / (180.0 / Math_.PI);
    emit({group: "trig", door: "Math.cos/sin", angle: d2s(a2), state: d2s(a2),
          note: gi2 === 0 ? "ByteProcessor.java:1068-1070 and its three twins" : ""},
         [["radBits", "" + Double_.doubleToLongBits(rad)],
          ["cosBits", "" + Double_.doubleToLongBits(Math_.cos(rad))],
          ["sinBits", "" + Double_.doubleToLongBits(Math_.sin(rad))],
          ["strictCosBits", "" + Double_.doubleToLongBits(StrictMath_.cos(rad))],
          ["strictSinBits", "" + Double_.doubleToLongBits(StrictMath_.sin(rad))]]);
}

// ------------------------------------------------------------------ 5. rotate
//
// The sweep. Four classes, three interpolation methods, nine angles, three background states
// and two selections -- and `out_md5` is what a transcription has to reproduce.
step("rotate");
var ROI_RECTS = {"b8": [3, 2, 14, 11], "inv8": [3, 2, 14, 11], "s16": [2, 3, 12, 9],
                 "sig16": [2, 3, 12, 9], "f32": [2, 2, 11, 8], "rgb": [4, 3, 11, 10]};
function rotateCase(name, angle, method, bg, roiName) {
    var ip = build(name);
    var bits = SPECIMENS[name][0];
    var base = baseFor("rotate", name,
                       {door: "rotate", angle: d2s(angle), method: METHOD_NAMES[method],
                        roi: roiName, bg: bg < 0 ? "unset" : "" + bg,
                        state: METHOD_NAMES[method] + " @" + d2s(angle)});
    try {
        if (roiName !== "none") {
            var r = ROI_RECTS[name];
            ip.setRoi(new Roi(r[0], r[1], r[2], r[3]));
        }
        ip.setInterpolationMethod(method);
        if (bg >= 0) ip.setBackgroundValue(bg);
        ip.rotate(angle);
        emit(base, [["out_md5", digest(ip, bits)],
                    ["probe", probes(ip, bits)],
                    ["bgValue", d2s(ip.getBackgroundValue())]]);
    } catch (e) { emitThrew(base, e, false); }
}
for (var ri = 0; ri < SPECIMEN_ORDER.length; ri++) {
    var rname = SPECIMEN_ORDER[ri];
    for (var mi2 = 0; mi2 < METHODS.length; mi2++) {
        for (var ai = 0; ai < ANGLES.length; ai++)
            rotateCase(rname, ANGLES[ai], METHODS[mi2], 0, "none");
        // The background sweep at one angle that fills every corner, and the selection at the
        // row's own default angle.
        for (var bgi = 0; bgi < BACKGROUNDS.length; bgi++)
            rotateCase(rname, 33, METHODS[mi2], BACKGROUNDS[bgi], "none");
        rotateCase(rname, 15, METHODS[mi2], 0, "inner");
        rotateCase(rname, 15, METHODS[mi2], 200, "inner");
    }
}

// ------------------------------------------------------------------ 6. row
//
// The plugin, driven end to end under macro options. `setup` is called with every kind of
// image the class branches on, then `showDialog` -- which disposes rather than showing and
// calls `dialogItemChanged` on the way -- and the five statics are read back.
//
// **The options rewriting at `:140-147` is what this group is for.** A string naming no
// interpolation gets ` interpolation=None` appended, so a macro rotates with *nearest
// neighbour* where a click rotates with bilinear.
step("row");
var ROW_OPTIONS = [
    ["", "no key at all -- :144-145 appends interpolation=None"],
    ["angle=30", "the recorder's own shape, still no interpolation key"],
    ["angle=30 interpolate", "the pre-1.46 boolean, rewritten to Bilinear at :143"],
    ["angle=30 interpolation=Bicubic", "already named, so :144 is false and nothing is added"],
    ["angle=30 grid=4 interpolation=None fill", "every widget named"],
    ["angle=30 enlarge", "enlarge is only read when canEnlarge"],
    ["interpolate angle=12", "the word without its leading space -- neither branch matches"],
    ["angle=abc", "an invalid number: dialogItemChanged vetoes at :183-185"]
];
for (var oi = 0; oi < ROW_OPTIONS.length; oi++) {
    for (var oj = 0; oj < SPECIMEN_ORDER.length; oj++) {
        var oname = SPECIMEN_ORDER[oj];
        if (oname === "inv8" || oname === "sig16") continue;   // the dialog cannot see a LUT
        resetStatics();
        var oip = build(oname);
        var oimp = new ImagePlus(oname, oip);
        var ob = baseFor("row", oname,
                         {door: "setup+showDialog", roi: "none",
                          state: ROW_OPTIONS[oi][0] === "" ? "(empty)" : ROW_OPTIONS[oi][0],
                          note: oj === 0 ? ROW_OPTIONS[oi][1] : ""});
        try {
            setOptions(ROW_OPTIONS[oi][0]);
            var rot = new Rotator();
            var flags = rot.setup("", oimp);
            var shown = rot.showDialog(oimp, "Rotate... ", null);
            var fields = [["setupFlags", "" + flags], ["showDialogFlags", "" + shown],
                          ["options", "" + Macro.getOptions()],
                          ["error", "" + IJ.getErrorMessage()]];
            var st = readStatics();
            for (var sj = 0; sj < st.length; sj++) fields.push(st[sj]);
            emit(ob, fields);
        } catch (e) {
            emitThrew(ob, e, false);
        }
        setOptions(null);
    }
}

// `setup` on its own, over the four shapes `:32-50` branches on. No options, so the overlay
// warning's third conjunct is live -- and that is the one case this table expects to stop,
// because `IJ.showMessageWithCancel` with no ImageJ instance takes `IJ.java`'s headless arm.
step("setup");
var SETUP_CASES = [
    ["none", "no selection: canEnlarge is true"],
    ["all", "a selection that is exactly the image: canEnlarge is still true"],
    ["inner", "a selection inside the image: canEnlarge is false"],
    ["line", "a line, which :33-34 turns into no selection at all"]
];
for (var ui = 0; ui < SETUP_CASES.length; ui++) {
    resetStatics();
    var uip = build("b8");
    var uimp = new ImagePlus("b8", uip);
    var kind = SETUP_CASES[ui][0];
    if (kind === "all") uimp.setRoi(new Roi(0, 0, uimp.getWidth(), uimp.getHeight()));
    else if (kind === "inner") uimp.setRoi(new Roi(3, 2, 6, 5));
    else if (kind === "line") uimp.setRoi(new LineRoi(0, 0, 5, 5));
    var ub = baseFor("setup", "b8", {door: "setup", roi: kind, state: kind,
                                     note: SETUP_CASES[ui][1]});
    try {
        setOptions(null);
        var rot2 = new Rotator();
        var f2 = rot2.setup("", uimp);
        var canField = Rotator.class.getDeclaredField("canEnlarge");
        canField.setAccessible(true);
        emit(ub, [["setupFlags", "" + f2],
                  ["canEnlarge", "" + canField.get(rot2)],
                  ["roiAfter", "" + uimp.getRoi()],
                  ["angle", "" + Rotator.getAngle()]]);
    } catch (e) { emitThrew(ub, e, false); }
}

resetStatics();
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
    for (var pj = 0; pj < PREF_KEYS_BEFORE.length; pj++) {
        if (PREF_KEYS_BEFORE[pj] === k0) { seen = true; break; }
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
envRow("GRID", "" + Rotator.GRID);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("angles", ANGLES.length);
envRow("methods", METHODS.length);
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
