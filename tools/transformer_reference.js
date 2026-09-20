// ij1 1.54p reference for ij.plugin.filter.Transformer and the four ImageProcessor and
// StackProcessor methods under it, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/transformer_survey.py --write-synth
//   .venv/Scripts/python.exe tools/transformer_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/transformer_reference.js
//   .venv/Scripts/python.exe tools/transformer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes docs/wayfinder/transformer-reference.tsv and transformer-env.tsv, which
// tests/test_transformer.py reads back. Findings in docs/wayfinder/transformer-rows.md
// ([#446](https://github.com/aseeber/PyFiji/issues/446)).
//
// THE TWO ROTATIONS ARE ONE CONCRETE METHOD EACH AND BOTH GO THROUGH `int`
// =======================================================================
// `ImageProcessor.rotateRight:1672-1682` and `rotateLeft:1686-1700` are declared in the base
// class with no override anywhere, and their whole body is `getRow` (`:1142-1145`) into
// `putColumn` (`:1187-1190`) -- two loops of `getPixel`/`putPixel`. So a 90-degree rotation of
// a 32-bit image runs every pixel through `Float.floatToIntBits`/`intBitsToFloat`, and that
// pair collapses every NaN to `0x7fc00000` (`FloatProcessor.java:304`, `:385`). The `nan`
// group is that claim as a measurement: `flipVertical` is the control, because it is four
// overrides on the pixel arrays themselves and canonicalises nothing.
//
// The `roi` group is the other half of the same reading. `flipHorizontal` is written in terms
// of `roiWidth`/`roiHeight` and the two rotations in terms of `width`/`height`, so one row of
// Image > Transform honours a selection and the row beside it does not.
//
// AND THE OUTPUT'S DISPLAY RANGE IS `createProcessor`'S, NOT THE ROTATION'S
// ========================================================================
// `:1675` and `:1689` are `createProcessor(width2, height2)`, which is four overrides with
// three different rules: `ShortProcessor:183-188` and `FloatProcessor:236-241` call
// `setMinAndMax(getMin(), getMax())` unconditionally -- and `getMin()` on either **scans the
// pixels** when the range is unset -- `ByteProcessor:136-143` calls it only when `baseCM` is
// non-null, and `ColorProcessor:98-102` is a bare `new ColorProcessor(w,h)` that carries
// neither the range nor the colour model. The `range` group drives all four with the source's
// range set and unset, which is the only way to tell the byte conditional from its siblings.
//
// THE PLUGIN IS DRIVEN WITHOUT A RUNNER AND WITHOUT A DIALOG
// =========================================================
// `Transformer.setup:22` is `IJ.setupDialog`, which puts up a `YesNoCancelDialog` for a click
// on a stack (`IJ.java:1271-1272`). `:1262-1267` is the arm before it: with macro options
// present the answer is decided by whether they contain `"stack "`, and no window is made. So
// every group that touches a stack renames the thread `Run$_transformer` first --
// `Macro.getOptions` gates on the name (`Macro.java:86-95`) -- and installs an options string.
// That is what keeps this oracle out of the `desktop` lock, and it is also why the `setup`
// group grades both arms: the string is the fork.
//
// `run(ip)` is then called directly, once per slice for the flips (which is what `DOES_STACKS`
// makes the runner do) and once for the rotations (which set `NO_CHANGES` and no
// `DOES_STACKS`). The `origin` group's whole finding is that the per-slice call applies the
// calibration reflection once per slice, so its parity is the answer.
//
// WHAT IS NOT MEASURED, AND IT IS ONE CALL
// ========================================
// `rotateOverlay:79-90` needs `ij.plugin.RoiRotator`, which PyFiji has no spelling for --
// `ij1/rotator.py:446` already refuses it by name and these two rows are the only callers in
// the pinned tree. Every specimen here is built with no overlay, so `:80`'s `overlay!=null`
// is false and the arm is not taken; the port's refusal is graded against the source in
// tests/test_transformer.py rather than against a cell here. A cell measuring what ij1 does
// to an overlay would be a number with nothing on the other side of the comparison.

var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var StackProcessor = Java.type("ij.process.StackProcessor");
var Transformer = Java.type("ij.plugin.filter.Transformer");
var Roi = Java.type("ij.gui.Roi");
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

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/transformer-reference.tsv";
var ENV = REPO + "/docs/wayfinder/transformer-env.tsv";

function step(msg) { System.out.println("[transformer] " + msg); }

// #89 -- the private `Properties` behind `Prefs`, read by reflection so a run that loaded this
// machine's `IJ_Prefs.txt` can be told from one that measured ij1.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeys() {
    var p = IJPREFS_FIELD.get(null);
    if (p === null) return [];
    var out = [];
    var it = p.stringPropertyNames().iterator();
    while (it.hasNext()) out.push("" + it.next());
    return out;
}
var PREF_KEYS_BEFORE = prefKeys();

// `Macro.getOptions:86-95` returns null unless the thread's name starts with `Run$_`, so the
// name is the switch and `setOptions` alone is not enough.
var ORIGINAL_THREAD_NAME = "" + Thread.currentThread().getName();
function asMacroThread() { Thread.currentThread().setName("Run$_transformer"); }
function asPlainThread() { Thread.currentThread().setName(ORIGINAL_THREAD_NAME); }
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Specimens. `[bits, h, w, fills]`, a fill being `[y0, y1, x0, x1, value]`.
//
// **Every one is non-square and asymmetric on both axes**, which is the whole requirement
// here: a 90-degree rotation transposes, and a square specimen cannot tell a transpose from a
// transpose-and-flip. The widths and heights are coprime-ish and different per specimen so a
// stride bug reads as garbage rather than as a shifted picture.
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
    // The four NaN payloads are the `nan` group's subject: a quiet NaN with a payload, both
    // infinities, and a negative zero. `floatToIntBits` keeps the infinities and the negative
    // zero exactly and rewrites only the NaN, which is what makes the group a discriminator
    // rather than a blanket assertion.
    "f32": [32, 14, 18, [
        [0, 14, 0, 18, 1.0],
        [0, 14, 9, 18, 4.0],
        [2, 5, 1, 5, ["bits", 0x7FC0DEAD]],
        [6, 7, 2, 3, ["bits", 0x7F800000]],
        [8, 9, 3, 4, ["bits", 0xFF800000]],
        [0, 1, 0, 1, ["bits", 0x80000000]],
        [10, 13, 12, 16, 40.5]]],
    // The alpha-0 pixel at (13..18, 9..12) is what says whether the int detour keeps the high
    // byte. `ColorProcessor.getPixel:295-300` returns the raw int and `putPixel:378-381`
    // writes it back, so it should -- measured rather than assumed.
    "rgb": [24, 16, 20, [
        [0, 16, 0, 20, 0xFF0A14C8],
        [0, 16, 10, 20, 0xFFC81400],
        [2, 6, 1, 6, 0xFFFFFFFF],
        [9, 12, 13, 18, 0x00FFFFFF],
        [0, 1, 0, 1, 0xFF000000]]],
};
var SPECIMEN_ORDER = ["b8", "inv8", "s16", "sig16", "f32", "rgb"];

// `(x, y, w, h)` -- an inner rectangle per specimen, none of them touching an edge and none
// of them square, so `flipHorizontal`'s honouring of it and `rotateRight`'s ignoring of it
// are two different pictures.
var ROI_RECTS = {"b8": [3, 2, 14, 11], "inv8": [3, 2, 14, 11], "s16": [2, 3, 12, 9],
                 "sig16": [2, 3, 12, 9], "f32": [2, 2, 11, 8], "rgb": [4, 3, 11, 10]};

var DOORS = ["rotateRight", "rotateLeft", "flipHorizontal", "flipVertical"];

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "w", "h", "door", "state", "arg", "slices",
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

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python
// side recovers the same 64 bits.
function d2s(v) { return "" + Double_.toString(v); }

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

// Four corners and the centre, named so a diff says *where* rather than only *that*. On a
// transpose the corners are the discriminator: a rotation and its mirror agree on the centre
// of an odd-sized picture and disagree on all four corners.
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

// Every distinct raw bit pattern in a 32-bit processor that is **not** an ordinary finite
// number, sorted, as unsigned hex. This is the `nan` group's whole observable: a rotation
// that canonicalises reports one NaN pattern where the source had one payload, and one that
// does not reports the payload.
function oddBits(ip) {
    var w = ip.getWidth(), h = ip.getHeight();
    var seen = {};
    for (var y = 0; y < h; y++) {
        for (var x = 0; x < w; x++) {
            var v = ip.getf(x, y);
            var b = Float_.floatToRawIntBits(v);
            var exp = (b >> 23) & 0xff;
            // Everything with a saturated exponent (NaN and both infinities) plus the two
            // zeroes, which is where a sign bit can hide.
            if (exp === 0xff || (b & 0x7fffffff) === 0) {
                var k = (b < 0 ? (b + 4294967296) : b).toString(16);
                while (k.length < 8) k = "0" + k;
                seen[k] = true;
            }
        }
    }
    var keys = [];
    for (var k2 in seen) keys.push(k2);
    keys.sort();
    return keys.join(",");
}

// The colour model, as the digest of its 768 lookup bytes -- `null` when the processor carries
// the default grey ramp. `createProcessor` passes `getColorModel()` to three of the four
// constructors and not to the fourth, and this is how a cell says which.
function lutDigest(ip) {
    var cm = ip.getColorModel();
    if (cm === null) return "-";
    // RGB's is a `DirectColorModel` with no table at all (`ColorProcessor.java:56`), where the
    // other three carry an `IndexColorModel` — so the answer for an RGB output is the *kind*
    // and not a digest, which is itself the cell that says `createProcessor` passed none.
    if (!(cm instanceof Java.type("java.awt.image.IndexColorModel"))) return "direct";
    var n = cm.getMapSize();
    var ByteArray = Java.type("byte[]");
    var buf = ByteBuffer.allocate(n * 3);
    var r = new ByteArray(n);
    var g = new ByteArray(n);
    var b = new ByteArray(n);
    cm.getReds(r); cm.getGreens(g); cm.getBlues(b);
    buf.put(r); buf.put(g); buf.put(b);
    var md = MessageDigest.getInstance("MD5");
    md.update(buf.array());
    return hex(md.digest()).substring(0, 12);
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

// The four doors, applied. The two rotations return a new processor; the two flips are void
// and change the one they were given, so the same variable is what a cell is read off either
// way.
function applyDoor(ip, door) {
    if (door === "rotateRight") return ip.rotateRight();
    if (door === "rotateLeft") return ip.rotateLeft();
    if (door === "flipHorizontal") { ip.flipHorizontal(); return ip; }
    ip.flipVertical();
    return ip;
}

// ------------------------------------------------------------------ 1. rotate
//
// Every door over every specimen, with no ROI and no range set. The pixel digest is what
// discriminates and the probes are so a diff names the corner.
step("rotate");
for (var ri = 0; ri < SPECIMEN_ORDER.length; ri++) {
    var rname = SPECIMEN_ORDER[ri];
    for (var rd = 0; rd < DOORS.length; rd++) {
        var rdoor = DOORS[rd];
        var rbase = baseFor("rotate", rname, {door: rdoor, state: "whole",
                                              note: rd === 0 && ri === 0
                                                  ? "ImageProcessor.java:1672-1700 and "
                                                    + ":1656-1668 -- the four doors"
                                                  : ""});
        try {
            var rip = build(rname);
            var rbits = SPECIMENS[rname][0];
            var rout = applyDoor(rip, rdoor);
            emit(rbase, [["out_md5", digest(rout, rbits)],
                         ["out_w", "" + rout.getWidth()],
                         ["out_h", "" + rout.getHeight()],
                         ["probe", probes(rout, rbits)],
                         ["min", d2s(rout.getMin())],
                         ["max", d2s(rout.getMax())],
                         ["lut", lutDigest(rout)],
                         ["invertedLut", "" + rout.isInvertedLut()]]);
        } catch (e) { emitThrew(rbase, e, false); }
    }
}

// ------------------------------------------------------------------ 2. roi
//
// The same four doors with a rectangle set on the source. `flipHorizontal:1660-1667` is
// written in `roiWidth`/`roiHeight` and `rotateRight:1673-1674` in `width`/`height`, so two
// rows of one submenu disagree about whether a selection bounds them -- and the pair of
// digests here is the whole of that claim.
step("roi");
for (var qi = 0; qi < SPECIMEN_ORDER.length; qi++) {
    var qname = SPECIMEN_ORDER[qi];
    var qrect = ROI_RECTS[qname];
    for (var qd = 0; qd < DOORS.length; qd++) {
        var qdoor = DOORS[qd];
        var qbase = baseFor("roi", qname, {
            door: qdoor,
            state: qrect[0] + "," + qrect[1] + "," + qrect[2] + "," + qrect[3],
            note: qi === 0 && qd === 0
                ? "the rotations ignore it and the flips do not" : ""});
        try {
            var qip = build(qname);
            qip.setRoi(qrect[0], qrect[1], qrect[2], qrect[3]);
            var qbits = SPECIMENS[qname][0];
            var qout = applyDoor(qip, qdoor);
            emit(qbase, [["out_md5", digest(qout, qbits)],
                         ["out_w", "" + qout.getWidth()],
                         ["out_h", "" + qout.getHeight()],
                         ["probe", probes(qout, qbits)],
                         // The output's own rectangle: a fresh processor reports the whole
                         // picture, and a flipped one still reports the source's.
                         ["roiAfter", "" + qout.getRoi()]]);
        } catch (e) { emitThrew(qbase, e, false); }
    }
}

// ------------------------------------------------------------------ 3. nan
//
// The 32-bit specimen only, through all four doors. `oddBits` is every saturated-exponent or
// zero pattern the output holds, so a canonicalising door reports `7fc00000` where the source
// had `7fc0dead`.
step("nan");
for (var ni = 0; ni < DOORS.length; ni++) {
    var ndoor = DOORS[ni];
    var nbase = baseFor("nan", "f32", {
        door: ndoor, state: "whole",
        note: ni === 0 ? "FloatProcessor.java:304 and :385 -- the int detour" : ""});
    try {
        var nip = build("f32");
        var nin = oddBits(nip);
        var nout = applyDoor(nip, ndoor);
        emit(nbase, [["bits_in", nin],
                     ["bits_out", oddBits(nout)],
                     ["out_md5", digest(nout, 32)]]);
    } catch (e) { emitThrew(nbase, e, false); }
}

// ------------------------------------------------------------------ 4. range
//
// `createProcessor`'s three rules. Each specimen twice: once as built, once after an explicit
// `setMinAndMax`, which is the only thing that sets `ByteProcessor.baseCM` and therefore the
// only way to tell its conditional from `ShortProcessor`'s unconditional call.
//
// `srcMin`/`srcMax` are read **after** the rotation, because `getMin()` on a 16- or 32-bit
// processor with an unset range *scans and caches*: the rotation is what materialises the
// source's own range, and a cell that read it first would have done the materialising itself.
step("range");
var RANGE_STATES = [["unset", null], ["set", [3.0, 7.0]]];
for (var gi = 0; gi < SPECIMEN_ORDER.length; gi++) {
    var gname = SPECIMEN_ORDER[gi];
    for (var gs = 0; gs < RANGE_STATES.length; gs++) {
        var gstate = RANGE_STATES[gs];
        var gbase = baseFor("range", gname, {
            door: "rotateRight", state: gstate[0],
            note: gi === 0 && gs === 0
                ? "createProcessor: ByteProcessor.java:139-140 is the conditional" : ""});
        try {
            var gip = build(gname);
            if (gstate[1] !== null) gip.setMinAndMax(gstate[1][0], gstate[1][1]);
            var gout = gip.rotateRight();
            emit(gbase, [["min", d2s(gout.getMin())],
                         ["max", d2s(gout.getMax())],
                         ["srcMin", d2s(gip.getMin())],
                         ["srcMax", d2s(gip.getMax())],
                         ["lut", lutDigest(gout)],
                         ["out_md5", digest(gout, SPECIMENS[gname][0])]]);
        } catch (e) { emitThrew(gbase, e, false); }
    }
}

// ------------------------------------------------------------------ 5. setup
//
// `Transformer.setup:16-25`'s two flag words, over five arguments and four image states. The
// sixth argument is not a typo: `:23`'s `else` catches everything that is not `fliph` or
// `flipv`, so `notanarg` takes the rotating flag word and then falls off the end of `run`.
//
// `IJ.setupDialog:1250-1295` decides the flips' answer, and the three arms it can take without
// a window are all here: a null image, a single slice, and a macro options string that does or
// does not contain `"stack "`. The fourth is the `YesNoCancelDialog` and no state here reaches
// it.
step("setup");
var SETUP_ARGS = ["fliph", "flipv", "right", "left", "notanarg"];
var SETUP_STATES = [
    ["null", "IJ.setupDialog:1251-1254 returns the flags untouched"],
    ["single", "stackSize==1, so :1256's block is skipped"],
    ["stack/opts-stack", ":1263 finds \"stack \" and adds DOES_STACKS"],
    ["stack/opts-plain", ":1266 returns the flags without it"]
];
asMacroThread();
for (var si = 0; si < SETUP_ARGS.length; si++) {
    for (var sj = 0; sj < SETUP_STATES.length; sj++) {
        var sarg = SETUP_ARGS[si];
        var sstate = SETUP_STATES[sj][0];
        var sbase = baseFor("setup", "b8", {door: "setup", arg: sarg, state: sstate,
                                            note: si === 0 ? SETUP_STATES[sj][1] : ""});
        try {
            var simp = null;
            if (sstate === "single") {
                simp = new ImagePlus("b8", build("b8"));
                setOptions(null);
            } else if (sstate !== "null") {
                var sstk = new ImageStack(SPECIMENS["b8"][2], SPECIMENS["b8"][1]);
                sstk.addSlice("one", build("b8"));
                sstk.addSlice("two", build("b8"));
                sstk.addSlice("three", build("b8"));
                simp = new ImagePlus("b8", sstk);
                setOptions(sstate === "stack/opts-stack" ? "stack " : "quiet ");
            } else {
                setOptions(null);
            }
            var st = new Transformer();
            var sflags = st.setup(sarg, simp);
            emit(sbase, [["flags", "" + sflags],
                         ["stackSize", simp === null ? "-" : "" + simp.getStackSize()],
                         ["macroOptions", "" + Macro.getOptions()]]);
        } catch (e) { emitThrew(sbase, e, false); }
    }
}
setOptions(null);
asPlainThread();

// ------------------------------------------------------------------ 6. origin
//
// `run:33-34` and `:40-41`'s calibration reflection, once per slice, for one to four slices.
// **The parity is the answer**: `x -> w-1-x` is its own inverse, so an odd slice count leaves
// the origin reflected and an even one puts it back, while every slice's pixels flip either
// way. The rotations are here at the same slice counts and are called **once**, because their
// flag word carries `NO_CHANGES` and no `DOES_STACKS`.
step("origin");
var ORIGIN_ARGS = ["fliph", "flipv", "right", "left"];
var ORIGIN_SLICES = [1, 2, 3, 4];
asMacroThread();
for (var oi = 0; oi < ORIGIN_ARGS.length; oi++) {
    for (var oj = 0; oj < ORIGIN_SLICES.length; oj++) {
        var oarg = ORIGIN_ARGS[oi];
        var on = ORIGIN_SLICES[oj];
        var obase = baseFor("origin", "b8", {
            door: "run", arg: oarg, slices: on, state: "origin 5,3",
            note: oi === 0 && oj === 0
                ? "Transformer.java:33-34 -- once per run(ip) call" : ""});
        try {
            setOptions("stack ");
            var ostk = new ImageStack(SPECIMENS["b8"][2], SPECIMENS["b8"][1]);
            for (var ok = 0; ok < on; ok++) ostk.addSlice("s" + (ok + 1), build("b8"));
            var oimp = new ImagePlus("b8", ostk);
            var ocal = oimp.getCalibration();
            ocal.xOrigin = 5.0;
            ocal.yOrigin = 3.0;
            var ot = new Transformer();
            var oflags = ot.setup(oarg, oimp);
            // What the runner would do with that flag word: `DOES_STACKS` set means one
            // `run(ip)` per slice, and clear means one call on the current slice.
            var perSlice = (oflags & 32) !== 0;         // PlugInFilter.DOES_STACKS
            var ocalls = perSlice ? on : 1;
            for (var oc = 1; oc <= ocalls; oc++) {
                oimp.setSlice(perSlice ? oc : 1);
                ot.run(oimp.getProcessor());
            }
            emit(obase, [["flags", "" + oflags],
                         ["calls", "" + ocalls],
                         ["xOrigin", d2s(ocal.xOrigin)],
                         ["yOrigin", d2s(ocal.yOrigin)],
                         ["w", "" + oimp.getWidth()],
                         ["h", "" + oimp.getHeight()],
                         ["stackSize", "" + oimp.getStackSize()],
                         ["slice1_md5", digest(oimp.getStack().getProcessor(1), 8)]]);
        } catch (e) { emitThrew(obase, e, false); }
    }
}
setOptions(null);
asPlainThread();

// ------------------------------------------------------------------ 7. units
//
// `run:67-74`. `pixelWidth`/`pixelHeight` swap unconditionally; the units swap only when
// `getXUnit()` and `getYUnit()` differ -- and `setXUnit:107-110` is `setUnit`, which writes
// the field `getZUnit:159-161` falls back to. So the third case's z unit changes under a
// rotation nobody asked to touch it.
step("units");
var UNIT_CASES = [
    ["pixel", null, null, "the default: one unit, so :70's test is false"],
    ["mm", "mm", null, "both named and equal -- still no swap"],
    ["mm", "cm", null, "the swap, with no z unit: getZUnit falls back to `unit`"],
    ["mm", "cm", "um", "a z unit of its own, so the fallback is not taken"],
    ["mm", "", null, "setYUnit(\"\") stores null, so getYUnit returns `unit`"]
];
asMacroThread();
for (var ui = 0; ui < UNIT_CASES.length; ui++) {
    for (var ud = 0; ud < 2; ud++) {
        var ucase = UNIT_CASES[ui];
        var uarg = ud === 0 ? "right" : "left";
        var ubase = baseFor("units", "b8", {
            door: "run", arg: uarg,
            state: ucase[0] + "/" + (ucase[1] === null ? "-" : ucase[1] === "" ? "empty"
                                                               : ucase[1])
                   + "/" + (ucase[2] === null ? "-" : ucase[2]),
            note: ud === 0 ? ucase[3] : ""});
        try {
            setOptions(null);
            var uimp = new ImagePlus("b8", build("b8"));
            var ucal = uimp.getCalibration();
            ucal.setXUnit(ucase[0]);
            if (ucase[1] !== null) ucal.setYUnit(ucase[1]);
            if (ucase[2] !== null) ucal.setZUnit(ucase[2]);
            ucal.pixelWidth = 0.25;
            ucal.pixelHeight = 4.0;
            ucal.pixelDepth = 2.0;
            var ut = new Transformer();
            ut.setup(uarg, uimp);
            ut.run(uimp.getProcessor());
            emit(ubase, [["xUnit", "" + ucal.getXUnit()],
                         ["yUnit", "" + ucal.getYUnit()],
                         ["zUnit", "" + ucal.getZUnit()],
                         ["unit", "" + ucal.getUnit()],
                         ["pixelWidth", d2s(ucal.pixelWidth)],
                         ["pixelHeight", d2s(ucal.pixelHeight)],
                         ["pixelDepth", d2s(ucal.pixelDepth)]]);
        } catch (e) { emitThrew(ubase, e, false); }
    }
}
setOptions(null);
asPlainThread();

// ------------------------------------------------------------------ 8. stack
//
// `StackProcessor.rotate90Degrees:154-176` through both doors, driven at the class rather than
// through the plugin, so the **source** stack's fate is a cell. It is emptied one slice at a
// time (`:163`), which is ij1's own *"the orginal stack is deleted as the new stack is
// created"* -- so a caller that wanted to keep it had to hand over a duplicate, and
// `srcSizeAfter` is what says so.
step("stack");
for (var ki = 0; ki < SPECIMEN_ORDER.length; ki++) {
    var kname = SPECIMEN_ORDER[ki];
    for (var kd = 0; kd < 2; kd++) {
        var kdoor = kd === 0 ? "rotateRight" : "rotateLeft";
        var kbase = baseFor("stack", kname, {
            door: kdoor, slices: 3, state: "labelled",
            note: ki === 0 && kd === 0
                ? "StackProcessor.java:154-176 -- and it empties its input" : ""});
        try {
            var kbits = SPECIMENS[kname][0];
            var kstk = new ImageStack(SPECIMENS[kname][2], SPECIMENS[kname][1]);
            kstk.addSlice("alpha", build(kname));
            kstk.addSlice("beta", build(kname));
            kstk.addSlice("gamma", build(kname));
            var ksp = new StackProcessor(kstk, build(kname));
            var kout = kd === 0 ? ksp.rotateRight() : ksp.rotateLeft();
            var klabels = [];
            for (var kl = 1; kl <= kout.getSize(); kl++)
                klabels.push("" + kout.getSliceLabel(kl));
            emit(kbase, [["outSize", "" + kout.getSize()],
                         ["out_w", "" + kout.getWidth()],
                         ["out_h", "" + kout.getHeight()],
                         ["labels", klabels.join(",")],
                         ["srcSizeAfter", "" + kstk.getSize()],
                         ["slice1_md5", digest(kout.getProcessor(1), kbits)],
                         ["slice3_md5", digest(kout.getProcessor(3), kbits)]]);
        } catch (e) { emitThrew(kbase, e, false); }
    }
}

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
    var seen2 = false;
    for (var pj = 0; pj < PREF_KEYS_BEFORE.length; pj++) {
        if (PREF_KEYS_BEFORE[pj] === k0) { seen2 = true; break; }
    }
    if (!seen2) foreign.push(k0);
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
envRow("specimens", SPECIMEN_ORDER.length);
envRow("doors", DOORS.length);
envRow("setup.args", SETUP_ARGS.length);
envRow("origin.slices", ORIGIN_SLICES.length);
envRow("unit.cases", UNIT_CASES.length);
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
