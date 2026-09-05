// What ij1 1.54p itself makes of `ip.multiply(double)`, `ip.threshold(int)` and
// `ImageMath.run(ip)` at args `mul` and `div`, on seven specimens chosen to disagree.
//
// Run:
//   python tools/image_math_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/image_math_reference.js
//   python tools/image_math_survey.py --compare
//
// Writes `docs/wayfinder/image-math-reference.tsv` and `-env.tsv`, which
// `tests/test_image_math.py` reads back and compares cell for cell against PyFiji.
// Findings in `docs/wayfinder/image-math.md` (#95).
//
// `ImageMath`'S STATIC INITIALISER READS A PREFERENCE, SO THE ORDER OF THE FIRST LINES
// IS PART OF THE MEASUREMENT
// ------------------------------------------------------------------------------------
// #89's rule is that resolving a class can load this machine's preferences before
// anything is measured, and `ImageMath` is the sharpest case yet: line 27 of the class is
//
//     private static String defaultMacro = Prefs.get(MACRO_KEY, "v=v+50*sin(d/10)");
//
// a **static field initialiser that calls `Prefs.get`**. So `Java.type("...ImageMath")`
// cannot be moved earlier without the reference having consulted preferences first.
// `Prefs.get` reads the `ijPrefs` Properties and does *not* call `load()`, so on an
// unloaded JVM it returns the literal default — but that is a fact this file measures
// rather than assumes: `prefs.ijPrefsSizeBefore` is read before the type resolves,
// `...After` after the whole sweep, and `imagemath.defaultMacro` records which string
// came back.
//
// NOTHING IS OPENED. No `ij.io.Opener`, no `IJ.openImage`. Every specimen is built from
// the same fill recipe `tools/image_math_survey.py` uses and `in_md5` is the join.
//
// EIGHT GROUPS
// ------------
//   mult    the main table: every specimen x every one of the eighteen `double`
//           arguments, through `ip.multiply(value)`. `ramp8`'s row **is** the 256-entry
//           LUT `ImageProcessor.process` builds, because that specimen holds 0..255 in
//           order and `applyTable` maps it to `lut[0..255]` in order.
//   signed  the same, on a `ShortProcessor` carrying the calibration table that makes
//           `isSigned16Bit()` true. For ADD the `offset` cancels (#93's finding); for
//           MULT it does **not**, and this group is the difference.
//   range   `ip.multiply` with the display range **set beforehand**, which is what
//           separates `ShortProcessor.process` — it reads `getMin()`/`getMax()` before
//           the switch even for MULT — from `FloatProcessor.process`, which reads them
//           only for INVERT.
//   thr     `ip.threshold(level)` on all four processors at twelve levels, two of which
//           are outside 0..255. Two of the four implementations are `{}`.
//   pair    the smFRET call site whole: `threshold(190)` then `multiply(1.0/255.0)`, on
//           every type, which is the claim #78 made in prose and this group turns into
//           an assertion.
//   roi     a rectangle set on the processor, then both methods. `multiply` walks the
//           roi; `threshold` walks `i<width*height` and ignores it. Same specimen, same
//           rectangle, so the asymmetry is measured rather than reasoned.
//   row     `ImageMath.run(ImageProcessor)` itself, at args `mul` and `div`, driven by
//           reflection into the private `arg`/`mulValue`/`imp`/`canceled` fields that
//           `showDialog` would otherwise set.
//   arms    the same door at the other **fourteen** args — `add`, `sub`, `set`, `and`,
//           `or`, `xor`, `min`, `max`, `log`, `exp`, `sqr`, `sqrt`, `abs`, `reciprocal` —
//           added by #307, the ticket for the rows #95 left named. `gamma`, `nan` and
//           `macro` are not here; see that group's own comment for which mechanism each
//           waits on.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before `ImageMath` resolves**, for the reason in the header comment.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var PROPS_FIELD = Prefs.class.getDeclaredField("props");
PROPS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var PROPS_SIZE_BEFORE = PROPS_FIELD.get(null).size();

var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var Rectangle = Java.type("java.awt.Rectangle");
var Integer = Java.type("java.lang.Integer");
var Long = Java.type("java.lang.Long");
var Double = Java.type("java.lang.Double");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");

// The two that touch preferences on resolution. `ImagePlus` is needed because the `div`
// arm dereferences `imp.getBitDepth()`.
var IJPREFS_SIZE_AT_IMAGEMATH = IJPREFS_FIELD.get(null).size();
var ImageMath = Java.type("ij.plugin.filter.ImageMath");
var ImagePlus = Java.type("ij.ImagePlus");
var IJPREFS_SIZE_AFTER_IMAGEMATH = IJPREFS_FIELD.get(null).size();

var DEFAULT_MACRO_FIELD = ImageMath.class.getDeclaredField("defaultMacro");
DEFAULT_MACRO_FIELD.setAccessible(true);
var DEFAULT_MACRO = String(DEFAULT_MACRO_FIELD.get(null));

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/image-math-reference.tsv";
var ENV = REPO + "/docs/wayfinder/image-math-env.tsv";

// ------------------------------------------------------------------ specimens
// **The same recipe as `tools/image_math_survey.py`'s `SPECIMENS`**, and `in_md5` is what
// says so. `["ramp", start, step]` fills the box in C order; `["bits", n]` is a float32
// bit pattern.
var SPECIMENS = {
    ramp8:  {bits: 8,  h: 16, w: 16, fills: [[0, 16, 0, 16, ["ramp", 0, 1]]]},
    ramp16: {bits: 16, h: 16, w: 16, fills: [[0, 16, 0, 16, ["ramp", 0, 1]]]},
    edge8:  {bits: 8,  h: 2,  w: 8,  fills: [
        [0, 1, 0, 8, 0], [0, 1, 1, 2, 1], [0, 1, 2, 3, 127], [0, 1, 3, 4, 128],
        [0, 1, 4, 5, 189], [0, 1, 5, 6, 190], [0, 1, 6, 7, 191], [0, 1, 7, 8, 255],
        [1, 2, 0, 8, 254], [1, 2, 3, 4, 255], [1, 2, 6, 8, 0]]},
    wide16: {bits: 16, h: 4,  w: 8,  fills: [
        [0, 4, 0, 8, 0], [0, 1, 1, 2, 1], [0, 1, 2, 3, 189], [0, 1, 3, 4, 190],
        [0, 1, 4, 5, 191], [0, 1, 5, 6, 255], [0, 1, 6, 7, 256], [0, 1, 7, 8, 1000],
        [1, 2, 0, 8, 32767], [2, 3, 0, 8, 32768], [3, 4, 0, 4, 65534],
        [3, 4, 4, 8, 65535]]},
    f32:    {bits: 32, h: 4,  w: 8,  fills: [
        [0, 4, 0, 8, 0.0], [0, 1, 1, 2, 1.0], [0, 1, 2, 3, -1.0], [0, 1, 3, 4, 190.0],
        [0, 1, 4, 5, 191.0], [0, 1, 5, 6, 255.0], [0, 1, 6, 7, 10000000.0],
        [0, 1, 7, 8, 0.0000001],
        [1, 2, 0, 1, ["bits", 0x7FC0DEAD]], [1, 2, 1, 2, ["bits", 0x7F800000]],
        [1, 2, 2, 3, ["bits", 0xFF800000]], [1, 2, 3, 4, ["bits", 0x80000000]],
        [2, 3, 0, 8, 0.1], [3, 4, 0, 8, -1000.5]]},
    rgb:    {bits: 24, h: 4,  w: 6,  fills: [
        [0, 4, 0, 6, 0xFF0A14C8], [0, 1, 1, 2, 0xFFC81400], [0, 1, 2, 3, 0xFFFFFFFF],
        [0, 1, 3, 4, 0xFF000000], [1, 2, 0, 6, 0xFFBEBFC0], [2, 3, 0, 6, 0x00FFFFFF],
        [3, 4, 0, 6, 0xFF7F8081]]},
    tiny8:  {bits: 8,  h: 3,  w: 5,  fills: [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0],
        [2, 3, 0, 1, 255]]}
};

var SPECIMEN_ORDER = ["ramp8", "ramp16", "edge8", "wide16", "f32", "rgb", "tiny8"];

// **The same eighteen doubles as `image_math_survey.VALUES`, in the same order** — and
// `vbits` is what proves it rather than this comment. See that file's module docstring.
var VALUES = [
    ["0", 0.0], ["1", 1.0], ["-1", -1.0], ["0.5", 0.5], ["-0.5", -0.5], ["2", 2.0],
    ["1.25", 1.25], ["1/255", 1.0 / 255.0], ["255", 255.0], ["100", 100.0],
    ["0.4999", 0.4999], ["1.5", 1.5], ["3.7", 3.7], ["0.001", 0.001],
    ["1e6", 1000000.0], ["nan", NaN], ["inf", Infinity], ["-inf", -Infinity]
];

var LEVELS = [-1, 0, 1, 100, 189, 190, 191, 254, 255, 256, 65534, 65535];

var ROIS = [[1, 1, 3, 2], [0, 0, 5, 3], [2, 1, 1, 1]];

// The display ranges the `range` group sets. `[0, 0]` is not here because
// `ShortProcessor.setMinAndMax(0, 0)` is a *reset* rather than a setting
// (`ShortProcessor.java:266-269`), which is a different measurement.
var RANGES = [[0, 255], [10, 100], [-32768, 32767]];

function bitsToFloat(n) {
    return Java.type("java.lang.Float").intBitsToFloat(n | 0);
}

function fillValue(v) {
    if (Object.prototype.toString.call(v) === "[object Array]" && v[0] === "bits")
        return bitsToFloat(v[1]);
    return v;
}

// A fresh processor per row: every method here mutates the pixel array in place.
function makeProcessor(name) {
    var s = SPECIMENS[name], n = s.w * s.h, i;
    var js = [];
    for (i = 0; i < n; i++) js.push(0);
    for (var fi = 0; fi < s.fills.length; fi++) {
        var f = s.fills[fi], v = f[4];
        var isRamp = Object.prototype.toString.call(v) === "[object Array]"
                     && v[0] === "ramp";
        var k = 0;
        for (var y = f[0]; y < f[1]; y++)
            for (var x = f[2]; x < f[3]; x++) {
                js[y * s.w + x] = isRamp ? (v[1] + v[2] * k) : fillValue(v);
                k++;
            }
    }
    if (s.bits == 8) {
        for (i = 0; i < n; i++) js[i] = js[i] > 127 ? js[i] - 256 : js[i];
        return new ByteProcessor(s.w, s.h, Java.to(js, "byte[]"), null);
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

// `cTable[i] = i - 32768`, the only shape `ShortProcessor.isSigned16Bit()` accepts: it
// tests entries 0 and 1 against `-32768f` and `-32767f` (`ShortProcessor.java:1264-1266`).
var SIGNED_CTABLE = (function () {
    var t = [];
    for (var i = 0; i < 65536; i++) t.push(i - 32768);
    return Java.to(t, "float[]");
})();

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

// The pixel bytes, little-endian and in C order — the same bytes numpy's `tobytes()`
// produces, so both sides digest the same thing. Every put is a **bulk** put: reading
// `px[i]` in Nashorn converts through a JS double, and `f32`'s `0x7fc0dead` payload is
// not guaranteed to survive that round trip.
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

function pixelDigest(ip, bits) {
    return md5OfBytes(pixelBytes(ip, bits).array());
}

function hex8(v) {
    var s = Integer.toHexString(v | 0);
    while (s.length < 8) s = "0" + s;
    return s;
}

// The eight probes, at the coordinates `probe_points` computes from the shape alone, read
// out of the byte buffer rather than out of the array for the reason above.
function probeOf(ip, bits, w, h) {
    var pts = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1],
               [Math.floor(w / 2), Math.floor(h / 2)], [1, 1],
               [Math.floor(w / 3), Math.floor(h / 4)],
               [w - 2, Math.floor(h / 2)]];
    var buf = pixelBytes(ip, bits), out = [];
    for (var i = 0; i < pts.length; i++) {
        var idx = pts[i][1] * w + pts[i][0];
        if (bits == 8) out.push(String(buf.get(idx) & 0xff));
        else if (bits == 16) out.push(String(buf.getShort(idx * 2) & 0xffff));
        else out.push(hex8(buf.getInt(idx * 4)));
    }
    return out.join("|");
}

function nanCount(ip, bits) {
    if (bits != 32) return "-";
    var buf = pixelBytes(ip, bits), n = 0;
    var count = ip.getPixels().length;
    for (var i = 0; i < count; i++) {
        var b = buf.getInt(i * 4) & 0x7fffffff;
        if (b > 0x7f800000) n++;                   // exponent all ones, mantissa != 0
    }
    return String(n);
}

// A `double` as sixteen hex digits. `Long.toHexString` drops leading zeros and prints a
// negative long unsigned, which is what is wanted — the pad below supplies the rest.
function valueBits(v) {
    var s = Long.toHexString(Double.doubleToRawLongBits(v));
    while (s.length < 16) s = "0" + s;
    return s;
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "in_md5", "w", "h", "bits", "ctable",
               "dmin_before", "dmax_before", "door", "value", "vbits", "level", "roi",
               "outcome", "out_md5", "dmin", "dmax", "nan", "probe", "note"];

var rows = [];

function row(o) {
    var line = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = o[COLUMNS[i]];
        line.push(v === undefined || v === null ? "-" : String(v));
    }
    rows.push(line.join("\t"));
}

var log = [];
function step(s) {
    log.push(s);
    print(s);
}

// `in_md5` per specimen, measured once off an untouched processor.
var IN_MD5 = {};
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        IN_MD5[name] = pixelDigest(makeProcessor(name), SPECIMENS[name].bits);
    }
})();

// One row: build the specimen, optionally install the signed table / a display range / a
// roi, run `act`, record everything.
//
// **`getMin()`/`getMax()` are read last**, because on two of the four processors reading
// them is not free: `ShortProcessor.getMin` and `FloatProcessor.getMin` scan when
// `minMaxSet` is false, so a reference that read the range *before* the digest would have
// changed what the next line measured.
function measure(o, name, act) {
    var s = SPECIMENS[name];
    var ip = makeProcessor(name);
    o.specimen = name;
    o.in_md5 = IN_MD5[name];
    o.w = s.w;
    o.h = s.h;
    o.bits = s.bits;
    if (o.ctable === "signed") ip.setCalibrationTable(SIGNED_CTABLE);
    if (o.dmin_before !== undefined && o.dmin_before !== null)
        ip.setMinAndMax(o.dmin_before, o.dmax_before);
    if (o.roi !== undefined && o.roi !== null && o.roi !== "-") {
        var r = String(o.roi).split(",");
        ip.setRoi(new Rectangle(parseInt(r[0]), parseInt(r[1]),
                                parseInt(r[2]), parseInt(r[3])));
    }
    try {
        act(ip);
        o.outcome = "OK";
        o.out_md5 = pixelDigest(ip, s.bits);
        o.probe = probeOf(ip, s.bits, s.w, s.h);
        o.nan = nanCount(ip, s.bits);
        o.dmin = ip.getMin();
        o.dmax = ip.getMax();
    } catch (e) {
        o.outcome = "THREW";
        o.note = String(e);
    }
    row(o);
}

// ------------------------------------------------------------------ group: mult
// Every specimen against every argument. `ramp8` is the LUT and `ramp16` is its
// no-LUT counterpart; the other five carry the boundaries.
step("mult group");
(function () {
    for (var si = 0; si < SPECIMEN_ORDER.length; si++)
        for (var vi = 0; vi < VALUES.length; vi++) {
            var v = VALUES[vi];
            measure({group: "mult", door: "ip.multiply", value: v[0],
                     vbits: valueBits(v[1])}, SPECIMEN_ORDER[si],
                    (function (val) {
                        return function (ip) { ip.multiply(val); };
                    })(v[1]));
        }
})();

// ------------------------------------------------------------------ group: signed
// The 16-bit specimens with `isSigned16Bit()` true. For ADD the offset is subtracted from
// the pixel and added back to the result, so it cancels; for MULT the multiplication
// happens *between* those two lines and it does not.
step("signed group");
(function () {
    var names = ["ramp16", "wide16"];
    for (var si = 0; si < names.length; si++)
        for (var vi = 0; vi < VALUES.length; vi++) {
            var v = VALUES[vi];
            measure({group: "signed", ctable: "signed", door: "ip.multiply",
                     value: v[0], vbits: valueBits(v[1])}, names[si],
                    (function (val) {
                        return function (ip) { ip.multiply(val); };
                    })(v[1]));
        }
})();

// ------------------------------------------------------------------ group: range
// `ip.multiply` with the range set first. `ShortProcessor.process` reads `getMin()` and
// `getMax()` at `:481-485` **before** the switch, for every op including MULT, so the
// call has a side effect on `minMaxSet` that MULT's own arithmetic never uses;
// `FloatProcessor.process` reads them only inside `if (op==INVERT)`. The `dmin`/`dmax`
// cells of these rows are where that difference shows.
//
// **`rgb` is deliberately not in this group.** `ColorProcessor.setMinAndMax` does not store a
// range and stop — it builds a 256-entry table and rewrites all three samples of every pixel
// in place (`ColorProcessor.java:181-185`). An rgb row here would therefore measure *that*
// method, which is #55's, composed with this one; and `process` never reads a range on the RGB
// path anyway, since `ColorProcessor` inherits the LUT arm. Excluded rather than driven, and
// `docs/wayfinder/image-math.md` says so where a reader would otherwise read the gap as an
// oversight.
step("range group");
(function () {
    var names = ["ramp16", "wide16", "f32", "ramp8"];
    var vals = [["1", 1.0], ["2", 2.0], ["1/255", 1.0 / 255.0]];
    for (var si = 0; si < names.length; si++)
        for (var ri = 0; ri < RANGES.length; ri++) {
            for (var vi = 0; vi < vals.length; vi++) {
                var v = vals[vi];
                measure({group: "range", door: "ip.multiply", value: v[0],
                         vbits: valueBits(v[1]), dmin_before: RANGES[ri][0],
                         dmax_before: RANGES[ri][1]}, names[si],
                        (function (val) {
                            return function (ip) { ip.multiply(val); };
                        })(v[1]));
            }
            // **`threshold` with the range already set, which #95's mutation pass asked for.**
            // `ShortProcessor.threshold` ends in `findMinAndMax()` (`:1209`) and that method
            // returns early when `fixedScale` is true (`:71-72`) — which `setMinAndMax` sets.
            // So a 16-bit threshold moves the display range only on a processor whose range
            // was *unset*, and with no row like this one a transcription that carried the scan
            // unconditionally was indistinguishable. It survived a mutant until these rows
            // existed.
            measure({group: "range", door: "ip.threshold", level: 190,
                     dmin_before: RANGES[ri][0], dmax_before: RANGES[ri][1]}, names[si],
                    function (ip) { ip.threshold(190); });
        }
})();

// ------------------------------------------------------------------ group: thr
// `ip.threshold(level)` — abstract at `ImageProcessor.java:2285`, so four
// implementations and **two of them are `{}`**.
step("thr group");
(function () {
    for (var si = 0; si < SPECIMEN_ORDER.length; si++)
        for (var li = 0; li < LEVELS.length; li++) {
            var lv = LEVELS[li];
            measure({group: "thr", door: "ip.threshold", level: lv},
                    SPECIMEN_ORDER[si],
                    (function (level) {
                        return function (ip) { ip.threshold(level); };
                    })(lv));
        }
})();

// ------------------------------------------------------------------ group: pair
// The smFRET call site, both lines: `createOverlapMask` follows `imp.threshold(190)` with
// `imp.multiply(1.0/255.0)` and then compares the result against 0 and 1.
step("pair group");
(function () {
    for (var si = 0; si < SPECIMEN_ORDER.length; si++)
        measure({group: "pair", door: "threshold+multiply", level: 190,
                 value: "1/255", vbits: valueBits(1.0 / 255.0)}, SPECIMEN_ORDER[si],
                function (ip) {
                    ip.threshold(190);
                    ip.multiply(1.0 / 255.0);
                });
})();

// ------------------------------------------------------------------ group: roi
// One rectangle, both methods. `process` walks `roiX/roiY/roiWidth/roiHeight`;
// `ByteProcessor.threshold` and `ShortProcessor.threshold` walk `i<width*height`.
step("roi group");
(function () {
    var names = ["tiny8", "edge8", "wide16", "f32"];
    for (var si = 0; si < names.length; si++)
        for (var ri = 0; ri < ROIS.length; ri++) {
            var rc = ROIS[ri];
            // The whole-plane rectangle in `ROIS` is 5x3, which only `tiny8` is; for the
            // others the same entry is clipped by `setRoi` to what fits.
            var rs = rc.join(",");
            var pairs = [["2", 2.0], ["1/255", 1.0 / 255.0]];
            for (var vi = 0; vi < pairs.length; vi++) {
                var v = pairs[vi];
                measure({group: "roi", door: "ip.multiply", roi: rs, value: v[0],
                         vbits: valueBits(v[1])}, names[si],
                        (function (val) {
                            return function (ip) { ip.multiply(val); };
                        })(v[1]));
            }
            measure({group: "roi", door: "ip.threshold", roi: rs, level: 190},
                    names[si], function (ip) { ip.threshold(190); });
        }
})();

// ------------------------------------------------------------------ group: row
// `ImageMath.run(ImageProcessor)` at `mul` (`ImageMath.java:61-62`) and `div`
// (`:63-67`). `arg`, `mulValue`, `imp` and `canceled` are all private and all set by
// `setup`/`showDialog`, which want a `GenericDialog` this script will not build.
//
// The `div` arm's guard is `mulValue==0.0 && imp.getBitDepth()!=32`, so `imp` is
// dereferenced on exactly one of the two `0` rows — which is why an `ImagePlus` is built
// per row rather than left null.
step("row group");
(function () {
    var k = ImageMath.class;
    var fArg = k.getDeclaredField("arg"); fArg.setAccessible(true);
    var fMul = k.getDeclaredField("mulValue"); fMul.setAccessible(true);
    var fImp = k.getDeclaredField("imp"); fImp.setAccessible(true);
    var fCanceled = k.getDeclaredField("canceled"); fCanceled.setAccessible(true);

    var args = ["mul", "div"];
    var vals = [["0", 0.0], ["1", 1.0], ["2", 2.0], ["1/255", 1.0 / 255.0],
                ["-0.5", -0.5], ["100", 100.0]];
    for (var ai = 0; ai < args.length; ai++)
        for (var si = 0; si < SPECIMEN_ORDER.length; si++)
            for (var vi = 0; vi < vals.length; vi++) {
                var v = vals[vi];
                measure({group: "row", door: "ImageMath.run(" + args[ai] + ")",
                         value: v[0], vbits: valueBits(v[1])}, SPECIMEN_ORDER[si],
                        (function (arg, val) {
                            return function (ip) {
                                var m = new ImageMath();
                                fArg.set(m, arg);
                                fMul.setDouble(m, val);
                                fCanceled.setBoolean(m, false);
                                fImp.set(m, new ImagePlus("row", ip));
                                m.run(ip);
                            };
                        })(args[ai], v[1]));
            }
    // And the one row that says `canceled` is read before anything else (`:55-56`).
    measure({group: "row", door: "ImageMath.run(mul) canceled", value: "2",
             vbits: valueBits(2.0), note: "canceled=true"}, "edge8",
            function (ip) {
                var m = new ImageMath();
                fArg.set(m, "mul");
                fMul.setDouble(m, 2.0);
                fCanceled.setBoolean(m, true);
                fImp.set(m, new ImagePlus("row", ip));
                m.run(ip);
            });

    // **`mulValue` left unset**, so `defaultMulValue` decides — `ImageMath.java:22` and
    // `:38`'s `private double mulValue = defaultMulValue`. Without this row the literal
    // `1.25` would be a constant no reference checks, which is #87's caution; with it, the
    // *value* is measured rather than read off the source.
    measure({group: "row", door: "ImageMath.run(mul) default", value: "default",
             vbits: "-", note: "mulValue unset"}, "ramp8",
            function (ip) {
                var m = new ImageMath();
                fArg.set(m, "mul");
                fCanceled.setBoolean(m, false);
                fImp.set(m, new ImagePlus("row", ip));
                m.run(ip);
            });
})();

// ------------------------------------------------------------------ group: arms
// **The other fourteen arms of `run(ip)`**, added by
// [#307](https://github.com/aseeber/PyFiji/issues/307), which is the ticket for the
// seventeen `Process ▸ Math` rows #95 left named. The `row` group above measures `mul` and
// `div`; this one measures `add`, `sub`, `set`, `and`, `or`, `xor`, `min`, `max`, `log`,
// `exp`, `sqr`, `sqrt`, `abs` and `reciprocal` on the same seven specimens.
//
// **It is driven through `ImageMath.run` rather than through `ip.add(...)` directly, and
// that is deliberate**: fourteen rows are what is being priced, so the door is the row's
// door. The arm's argument reaches it the way `showDialog` would — by reflection into
// `addValue`, `minValue`, `maxValue` and `andValue` — because the dialog wants a
// `GenericDialog` this script will not build, exactly as the `row` group already argues.
//
// THE THREE ARMS THAT ARE NOT HERE
// -------------------------------
// `gamma`, `nan` and `macro` are absent because PyFiji refuses them by mechanism rather
// than building them, and a reference row for an arm nobody transcribes is a constant no
// test can check — #87's caution, the same one that keeps five `default*` statics out of
// `image_math.py`. `gamma` needs `GenericDialog.addSlider`, `nan` needs the threshold ij1
// keeps on the *processor* and ADR 0007 moved to the image, `macro` needs
// `ij.macro.Interpreter`. See `image_math.MENU_GAPS`.
//
// `IJ.error` IS SAFE HERE, AND IT WAS CHECKED RATHER THAN ASSUMED
// --------------------------------------------------------------
// The `and`/`or`/`xor` arms catch a `NumberFormatException` and call
// `IJ.error("Binary number required")`, and one row below passes a string that is not
// binary so that arm is measured rather than reasoned about. `IJ.showMessage` is
// `if (ij!=null) new MessageDialog(...) else System.out.println(msg)` (`IJ.java:804-818`),
// and under `jjs` there is no `ImageJ` instance — so the refusal prints to the console and
// **no window opens on anybody's desktop**. The one-argument `IJ.error` also passes a null
// title, so `abortMacro` is false (`IJ.java:843`) and nothing aborts.
step("arms group");
(function () {
    var k = ImageMath.class;
    var fArg = k.getDeclaredField("arg"); fArg.setAccessible(true);
    var fAdd = k.getDeclaredField("addValue"); fAdd.setAccessible(true);
    var fMin = k.getDeclaredField("minValue"); fMin.setAccessible(true);
    var fMax = k.getDeclaredField("maxValue"); fMax.setAccessible(true);
    var fAnd = k.getDeclaredField("andValue"); fAnd.setAccessible(true);
    var fCanceled = k.getDeclaredField("canceled"); fCanceled.setAccessible(true);
    var fImp = k.getDeclaredField("imp"); fImp.setAccessible(true);

    // A fresh `ImageMath` per row, because `canceled` is an instance field three arms set
    // as their way of declining and a shared one would carry that decision forward.
    function drive(arg, install, signedCal) {
        return function (ip) {
            var m = new ImageMath();
            fArg.set(m, arg);
            fCanceled.setBoolean(m, false);
            var imp = new ImagePlus("arms", ip);
            if (signedCal) imp.getCalibration().setSigned16BitCalibration();
            fImp.set(m, imp);
            if (install) install(m);
            m.run(ip);
        };
    }

    // Ten of `VALUES`' eighteen. The five numeric arms narrow with `(int)value` before
    // they reach a pixel, so the list is chosen for that cast rather than for spread:
    // `0.5` and `0.4999` truncate to 0, `1.5` to 1, `nan` to 0 and `inf` to
    // `Integer.MAX_VALUE`. `1e6` is the one that overruns every clamp.
    var NUM = ["0", "1", "-1", "0.5", "1.5", "0.4999", "100", "255", "1e6", "inf"];
    var VBYLABEL = {};
    for (var vi0 = 0; vi0 < VALUES.length; vi0++) VBYLABEL[VALUES[vi0][0]] = VALUES[vi0][1];

    // `addValue` backs three arms (`add`, `sub`, `set`), `minValue` and `maxValue` one
    // each — `ImageMath.java:57-60`, `:106-107`, `:89-96`.
    var NUMERIC = [["add", fAdd], ["sub", fAdd], ["set", fAdd],
                   ["min", fMin], ["max", fMax]];
    for (var ai = 0; ai < NUMERIC.length; ai++)
        for (var si = 0; si < SPECIMEN_ORDER.length; si++)
            for (var vi = 0; vi < NUM.length; vi++) {
                var val = VBYLABEL[NUM[vi]];
                measure({group: "arms", door: "ImageMath.run(" + NUMERIC[ai][0] + ")",
                         value: NUM[vi], vbits: valueBits(val)}, SPECIMEN_ORDER[si],
                        drive(NUMERIC[ai][0],
                              (function (field, v) {
                                  return function (m) { field.setDouble(m, v); };
                              })(NUMERIC[ai][1], val), false));
            }

    // The three bitwise arms take a **binary string**, parsed by
    // `Integer.parseInt(andValue, 2)` (`:70`, `:77`, `:84`). `11110000` is
    // `defaultAndValue`; the other two are a single bit and an alternating word, so a
    // transcription that dropped the base-2 parse would disagree on all three rather than
    // on one. `FloatProcessor.and/or/xor` are `{}` (`:532-534`), which the `f32` rows say.
    var BINARY = ["11110000", "1", "1010101010101010"];
    var BITWISE = ["and", "or", "xor"];
    for (var bi = 0; bi < BITWISE.length; bi++)
        for (var si2 = 0; si2 < SPECIMEN_ORDER.length; si2++)
            for (var vi2 = 0; vi2 < BINARY.length; vi2++)
                measure({group: "arms",
                         door: "ImageMath.run(" + BITWISE[bi] + ")",
                         value: BINARY[vi2], vbits: "-"}, SPECIMEN_ORDER[si2],
                        drive(BITWISE[bi],
                              (function (s) {
                                  return function (m) { fAnd.set(m, s); };
                              })(BINARY[vi2]), false));

    // **The four statics, measured rather than read** — one row each with the instance field
    // left exactly as `:37-41` initialised it, so `defaultAddValue`, `defaultMinValue`,
    // `defaultMaxValue` and `defaultAndValue` are what the row records. This is the `row`
    // group's `mulValue unset` applied to the four that #307 gave a built arm; before it,
    // `image_math.py` held one of the seven and said in as many words that the others were
    // absent because *"no reference can check them"*. These are that check.
    //
    // `ramp8` for all four, because a ramp holding 0..255 in order makes the answer readable:
    // the probe column *is* the first eight table entries.
    var DEFAULTS = [["add", "defaultAddValue"], ["set", "defaultAddValue"],
                    ["min", "defaultMinValue"], ["max", "defaultMaxValue"],
                    ["and", "defaultAndValue"]];
    for (var di = 0; di < DEFAULTS.length; di++)
        measure({group: "arms",
                 door: "ImageMath.run(" + DEFAULTS[di][0] + ") default",
                 value: "default", vbits: "-", note: DEFAULTS[di][1] + " unset"},
                "ramp8", drive(DEFAULTS[di][0], null, false));

    // The `NumberFormatException` arm, once. `2` is not a binary digit, so `parseInt`
    // throws, `andValue` is put back to `defaultAndValue` and `IJ.error` prints — and the
    // pixels are left **untouched**, which is the cell this row records.
    measure({group: "arms", door: "ImageMath.run(and) bad", value: "2", vbits: "-",
             note: "not a binary number"}, "edge8",
            drive("and", function (m) { fAnd.set(m, "2"); }, false));

    // The six arms that take no argument at all. `abs` and `reciprocal` are the two that
    // *decline* rather than compute on most types: `abs` needs a `FloatProcessor` or a
    // signed-16-bit **Calibration** (`:130-135`), `reciprocal` needs `getBitDepth()==32`
    // (`:116-119`), and both say so by setting `canceled` — which leaves the pixels alone.
    var NOARG = ["log", "exp", "sqr", "sqrt", "abs", "reciprocal"];
    for (var ni = 0; ni < NOARG.length; ni++)
        for (var si3 = 0; si3 < SPECIMEN_ORDER.length; si3++)
            measure({group: "arms", door: "ImageMath.run(" + NOARG[ni] + ")"},
                    SPECIMEN_ORDER[si3], drive(NOARG[ni], null, false));

    // **The third branch of `abs`**, which no row above reaches: an image whose
    // *`Calibration`* is signed 16-bit. `imp.getCalibration().isSigned16Bit()` reads the
    // calibration function's coefficients (`Calibration.java:489-492`) and is **not**
    // `ShortProcessor.isSigned16Bit()`, which reads two entries of the resulting table —
    // two predicates over two fields for one concept, and this is the one `ImageMath` asks.
    // Both 16-bit specimens, so the arm is measured on a ramp and on the boundaries.
    measure({group: "arms", door: "ImageMath.run(abs) signed-cal", ctable: "signed-cal"},
            "ramp16", drive("abs", null, true));
    measure({group: "arms", door: "ImageMath.run(abs) signed-cal", ctable: "signed-cal"},
            "wide16", drive("abs", null, true));

    // And `min`/`max` with the display range **set beforehand**, because those two arms are
    // the only ones that call `resetMinAndMax()` themselves (`:91-92`, `:95-96`) and only
    // when the processor is not a `ByteProcessor`. With no such row the reset is invisible:
    // an unset range is rescanned by the next `getMin()` anyway, so the two spellings agree.
    //
    // **`rgb` is excluded here for the `range` group's reason**, verbatim:
    // `ColorProcessor.setMinAndMax` rewrites all three samples of every pixel rather than
    // storing a range, so an rgb row would measure that method composed with this one. It
    // is the one specimen where "set the range first" is not a precondition but an edit.
    var RANGED = ["ramp16", "wide16", "f32", "ramp8", "edge8", "tiny8"];
    for (var mi = 0; mi < 2; mi++)
        for (var si4 = 0; si4 < RANGED.length; si4++)
            measure({group: "arms",
                     door: "ImageMath.run(" + ["min", "max"][mi] + ") ranged",
                     dmin_before: 10, dmax_before: 100,
                     value: "100", vbits: valueBits(100.0)}, RANGED[si4],
                    drive(["min", "max"][mi],
                          (function (field) {
                              return function (m) { field.setDouble(m, 100.0); };
                          })([fMin, fMax][mi]), false));
})();

// ------------------------------------------------------------------ write
var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var i = 0; i < rows.length; i++) {
    w.write(rows[i] + "\n");
    w.flush();
}
w.close();

var IJPREFS_SIZE_AFTER = IJPREFS_FIELD.get(null).size();
var PROPS_SIZE_AFTER = PROPS_FIELD.get(null).size();

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
envRow("prefs.ijPrefsSizeAtImageMath", IJPREFS_SIZE_AT_IMAGEMATH);
envRow("prefs.ijPrefsSizeAfterImageMath", IJPREFS_SIZE_AFTER_IMAGEMATH);
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.propsSizeBefore", PROPS_SIZE_BEFORE);
envRow("prefs.propsSizeAfter", PROPS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("imagemath.defaultMacro", DEFAULT_MACRO);
envRow("imagemath.macroKey", String(ImageMath.MACRO_KEY));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("values", VALUES.length);
envRow("levels", LEVELS.length);
envRow("rows", rows.length);
var okCount = 0, threwCount = 0;
for (var ri = 0; ri < rows.length; ri++) {
    if (rows[ri].indexOf("\tOK\t") >= 0) okCount++;
    if (rows[ri].indexOf("\tTHREW\t") >= 0) threwCount++;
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

step("wrote " + rows.length + " rows (" + okCount + " OK, " + threwCount +
     " threw) to " + OUT);
step("prefs: ijPrefs " + IJPREFS_SIZE_BEFORE + " -> " + IJPREFS_SIZE_AFTER +
     " entries, so the run " + (IJPREFS_SIZE_AFTER > 0 ? "DID" : "did NOT") +
     " load this machine's preferences");
step("ImageMath.defaultMacro = " + DEFAULT_MACRO);
