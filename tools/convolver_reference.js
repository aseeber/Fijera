// ij.plugin.filter.Convolver, measured under Nashorn with no Fiji running.
//
//   .venv/Scripts/python.exe tools/convolver_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/convolver_reference.js
//   .venv/Scripts/python.exe tools/convolver_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. No Fiji, no window, no file: this is the *neither* bucket.
//
// WHAT IS DRIVEN, AND WHY MOST OF IT IS NOT THE ROW
// ================================================
// `Process > Filters > Convolve...` is one menu row and `Convolver.java` is 461 lines, of
// which the click reaches about ninety. The public `convolve(ip, kernel, kw, kh)` is the
// other entry point — the one eleven ij1 classes call directly — and it is where the
// arithmetic is. Eight groups:
//
//   scale     `Convolver.getScale(kernel)`, one row per kernel. The default kernel sums to
//             zero, so this group is where the `sum!=0.0` guard at `:360` is a number.
//   convolve  `convolve(ip, kernel, kw, kh)` with normalize on, every kernel x specimen.
//   nonorm    the same with `setNormalize(false)`, so `scale` is 1.0 and the sums stand.
//   float1d   the three kernels with a unit axis, which `:207` diverts to convolveFloat1D.
//   roi       a rectangle set on the processor first, so `:237-241` bounds the write.
//   guard     the two refusals `convolve` makes itself: an even kernel throws (`:198`), a
//             kernel whose length disagrees with kw*kh returns false (`:196`).
//   decode    the real `showDialog` under macro options, read back by reflection. This is
//             the chain `docs/wayfinder/convolver-rows.md` is about: showDialog's macro arm
//             is `gd.dispose()` and nothing else, and `GenericDialog.dispose:1948` calls
//             `finalizeRecording:1573`, which calls the first dialog listener once — so the
//             kernel is decoded by a window-closing method.
//   setup     the flags, for three stack states and both of setup's arguments.
//
// THE TWO SUPPRESSED DIALOGS
// ==========================
// `Macro.getOptions()` gates on the *thread's name* (`Macro.java:86-95`), so the thread is
// renamed `Run$_convolver` once and an options string is installed for the whole run. That
// makes `GenericDialog.showDialog:1509-1512` dispose without showing and `IJ.java:1262`'s
// `IJ.setupDialog` return its flags unchanged. `docs/wayfinder/the-macro-fork.md` is the
// account of the fork; `tools/filters_reference.js` is where this tree first used it.
//
// THE ARM THIS ORACLE CANNOT REACH
// ================================
// **`gd.wasCanceled()` is false under macro options and there is no way to make it true**,
// so `showDialog:88-89`'s `return DONE` is transcribed from source and measured nowhere —
// `filters_reference.js`'s finding one class over. `save()`, `open()` and `actionPerformed`
// are AWT button handlers behind `!GraphicsEnvironment.isHeadless()` at `:82`, reachable by
// a pointer and by nothing else, and they are named absences rather than gaps.
//
// NASHORN IS ES5.1: no `let`, no arrow functions, no template literals, no `Math.trunc`, no
// `String.prototype.endsWith`. Java arrays are built with `Java.to`.

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var Convolver = Java.type("ij.plugin.filter.Convolver");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Integer = Java.type("java.lang.Integer");
var Long = Java.type("java.lang.Long");
var Double = Java.type("java.lang.Double");
var Float = Java.type("java.lang.Float");
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/convolver-reference.tsv";
var ENV = REPO + "/docs/wayfinder/convolver-env.tsv";

// The ambient state, read before anything else — #89's first rule.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[convolver] " + msg); }

var MACRO_OPTIONS = "convolverreference=1 ";
Thread.currentThread().setName("Run$_convolver");
Macro.setOptions(Thread.currentThread(), MACRO_OPTIONS);

function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// The four private fields the `decode` group reads back. `kernelError` is the one the click
// consults (`run:66`) and the three others are what it consults it about.
var CLS = Convolver.class;
function priv(name) {
    var f = CLS.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}
var F_KW = priv("kw"), F_KH = priv("kh"), F_KERNEL = priv("kernel");
var F_ERROR = priv("kernelError"), F_NORMALIZE = priv("normalize");

// ------------------------------------------------------------------ specimens
var SPECIMENS = {
    "impulse32": {bits: 32, h: 7, w: 7, fills: [[3, 4, 3, 4, 1.0]]},
    "ramp32": {bits: 32, h: 6, w: 8, fills: [
        [0, 6, 0, 8, 1.0], [0, 1, 0, 8, 2.0], [1, 2, 0, 8, 3.0], [2, 3, 0, 8, 5.0],
        [3, 4, 0, 8, 8.0], [4, 5, 0, 8, 13.0], [5, 6, 0, 8, 21.0], [2, 3, 5, 6, 0.5]]},
    "neg32": {bits: 32, h: 5, w: 9, fills: [
        [0, 5, 0, 9, -1000.0], [0, 5, 4, 9, 1000000.0], [2, 3, 2, 3, 0.25],
        [0, 1, 0, 1, -0.5], [4, 5, 8, 9, 0.0]]},
    "column32": {bits: 32, h: 6, w: 1, fills: [
        [0, 6, 0, 1, -2.5], [2, 3, 0, 1, 1000.0], [5, 6, 0, 1, 0.0]]},
    "row32": {bits: 32, h: 1, w: 6, fills: [
        [0, 1, 0, 6, 4.0], [0, 1, 2, 3, 210.0], [0, 1, 5, 6, 0.0]]},
    "plain8": {bits: 8, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]},
    "impulse8": {bits: 8, h: 7, w: 7, fills: [[3, 4, 3, 4, 100]]},
    "imp16": {bits: 16, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]},
    "impulse16": {bits: 16, h: 7, w: 7, fills: [[3, 4, 3, 4, 1000]]},
    "rgb": {bits: 24, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]}
};
var SPECIMEN_ORDER = ["impulse32", "ramp32", "neg32", "column32", "row32",
                      "plain8", "impulse8", "imp16", "impulse16", "rgb"];

var KERNELS = {
    "default5": {kw: 5, kh: 5, v: [-1, -1, -1, -1, -1,
                                   -1, -1, -1, -1, -1,
                                   -1, -1, 24, -1, -1,
                                   -1, -1, -1, -1, -1,
                                   -1, -1, -1, -1, -1]},
    "sobel3": {kw: 3, kh: 3, v: [1, 2, 1, 0, 0, 0, -1, -2, -1]},
    "sharpen3": {kw: 3, kh: 3, v: [-1, -1, -1, -1, 12, -1, -1, -1, -1]},
    "mean3": {kw: 3, kh: 3, v: [1, 1, 1, 1, 1, 1, 1, 1, 1]},
    "identity3": {kw: 3, kh: 3, v: [0, 0, 0, 0, 1, 0, 0, 0, 0]},
    "neg3": {kw: 3, kh: 3, v: [0, 0, 0, 0, -1, 0, 0, 0, 0]},
    "frac3": {kw: 3, kh: 3, v: [0.1, 0.2, 0.1, 0.2, 0.3, 0.2, 0.1, 0.2, 0.1]},
    "row1x3": {kw: 3, kh: 1, v: [1, 2, 1]},
    "col3x1": {kw: 1, kh: 3, v: [1, 2, 1]},
    "one1x1": {kw: 1, kh: 1, v: [3]},
    "wide5x3": {kw: 5, kh: 3, v: [1, 1, 1, 1, 1,
                                  1, 2, 4, 2, 1,
                                  1, 1, 1, 1, 1]},
    "even2x2": {kw: 2, kh: 2, v: [1, 1, 1, 1]},
    "mismatch3": {kw: 3, kh: 3, v: [1, 1, 1, 1, 1, 1, 1, 1]}
};
var KERNEL_ORDER = ["default5", "sobel3", "sharpen3", "mean3", "identity3", "neg3",
                    "frac3", "row1x3", "col3x1", "one1x1", "wide5x3",
                    "even2x2", "mismatch3"];
var CONVOLVE_KERNELS = ["default5", "sobel3", "sharpen3", "mean3", "identity3", "neg3",
                        "frac3"];
var ONED_KERNELS = ["row1x3", "col3x1", "one1x1", "wide5x3"];
var ONED_SPECIMENS = ["impulse32", "column32", "row32", "ramp32"];
var GUARD_KERNELS = ["even2x2", "mismatch3"];

var ROIS = {"origin": [0, 0, 4, 3], "inner": [2, 2, 4, 3],
            "corner": [4, 3, 4, 3], "point": [5, 4, 1, 1]};
var ROI_ORDER = ["origin", "inner", "corner", "point"];
var ROI_SPECIMEN = "ramp32";

var STATE_SLICES = {"null": 0, "n1": 1, "n17": 17};
var STATE_ORDER = ["null", "n1", "n17"];
var SETUP_ARGS = ["", "final"];

var DECODE_TEXTS = {
    "newline_3x3": "text1=[1 2 1\n2 4 2\n1 2 1\n] normalize ",
    "newline_5x3": "text1=[1 1 1 1 1\n1 2 4 2 1\n1 1 1 1 1\n] normalize ",
    "newline_1x3": "text1=[1 2 1\n] normalize ",
    "newline_3x1": "text1=[1\n2\n1\n] normalize ",
    "newline_even": "text1=[1 1\n1 1\n] normalize ",
    "newline_ragged": "text1=[1 2 1\n2 4\n1 2 1\n] normalize ",
    "newline_garbage": "text1=[1 x 1\n2 4 2\n1 2 1\n] normalize ",
    "nonewline_9": "text1=[1 2 1 2 4 2 1 2 1] normalize ",
    "nonewline_10": "text1=[1 2 1 2 4 2 1 2 1 99] normalize ",
    "nonewline_4": "text1=[1 1 1 1] normalize ",
    "nonewline_garbage": "text1=[1 x 1 2 4 2 1 2 1] normalize ",
    "nonewline_nonorm": "text1=[1 2 1 2 4 2 1 2 1] "
};
var DECODE_ORDER = ["newline_3x3", "newline_5x3", "newline_1x3", "newline_3x1",
                    "newline_even", "newline_ragged", "newline_garbage",
                    "nonewline_9", "nonewline_10", "nonewline_4", "nonewline_garbage",
                    "nonewline_nonorm"];

function fillValue(v) {
    if (v instanceof Array) return Float.intBitsToFloat(v[1] | 0);
    return v;
}

// A fresh processor per row: every door here mutates its argument's pixel array.
function makeProcessor(name) {
    var s = SPECIMENS[name], n = s.w * s.h, i;
    var js = [];
    for (i = 0; i < n; i++) js.push(0);
    for (var fi = 0; fi < s.fills.length; fi++) {
        var f = s.fills[fi], v = fillValue(f[4]);
        for (var y = f[0]; y < f[1]; y++)
            for (var x = f[2]; x < f[3]; x++)
                js[y * s.w + x] = v;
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

// An `ImagePlus` of `slices` copies of the specimen, or null for zero.
function makeImage(name, slices) {
    if (slices === 0) return null;
    if (slices === 1) return new ImagePlus(name, makeProcessor(name));
    var s = SPECIMENS[name];
    var stack = new ImageStack(s.w, s.h);
    for (var i = 0; i < slices; i++) stack.addSlice("" + (i + 1), makeProcessor(name));
    return new ImagePlus(name, stack);
}

function makeKernel(name) {
    var k = KERNELS[name], js = [];
    for (var i = 0; i < k.v.length; i++) js.push(k.v[i]);
    return Java.to(js, "float[]");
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

// The pixel bytes, little-endian and in C order — the same bytes numpy's `tobytes()`
// produces. **Every put is a bulk put**: reading `px[i]` in Nashorn converts the element to
// a JS `double` and back, which is a round trip this instrument has no reason to make.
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

function hexPad(v, digits) {
    var s = Integer.toHexString(v | 0);
    if (s.length > digits) s = s.substring(s.length - digits);
    while (s.length < digits) s = "0" + s;
    return s;
}

// One `double` as its sixteen-hex-digit IEEE bit pattern — `convolver_survey.hex64`.
// Printing a Java `double` through Nashorn gives a JavaScript number, which is a different
// string for the same bits; `measuring.md` §1.
function hex64(d) {
    var s = Long.toHexString(Double.doubleToLongBits(d));
    while (s.length < 16) s = "0" + s;
    return s;
}

function rangeCell(ip) {
    return hex64(ip.getMin()) + "/" + hex64(ip.getMax());
}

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

// `x,y=<hex>` per probe point, read out of the same little-endian buffer the digest is taken
// from, so the two cells cannot disagree about what the pixels are.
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

// A decoded kernel as `i=<float32 bit pattern>` — `convolver_survey._kernel_cells`. Bit
// patterns rather than decimals because the square decoder parses an unparsable token to
// **NaN**, and every printed form of a NaN is a formatter's choice while its bits are ij1's.
function kernelCells(arr) {
    if (arr === null) return "-";
    var cells = [];
    for (var i = 0; i < arr.length; i++)
        cells.push(i + "=" + hexPad(Float.floatToRawIntBits(arr[i]), 8));
    return cells.join("|");
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "kernel", "door", "state", "roi",
               "w", "h", "bits", "in_md5", "outcome", "out_md5", "range", "value",
               "probe", "note"];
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

// The digest of an untouched specimen, computed once so that every row carrying it is
// carrying the same number rather than a recomputation.
var IN_MD5 = {};
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var sn = SPECIMEN_ORDER[si];
    IN_MD5[sn] = pixelDigest(makeProcessor(sn), SPECIMENS[sn].bits);
}

// A row that runs `body(ip)` over a fresh specimen and records what the pixels became.
//
// **Two failure cells, not one.** `RAISED` is a throw the class makes on purpose — `:199`'s
// odd-dimension check and `:204`'s RGB refusal — and it is an answer. `THREW` is everything
// else, and `convolver_survey.measure` fails the run on any of them. A table that spelled
// both the same way would let a real fault hide behind a predicted one.
function pixelRow(base, name, roiName, body) {
    var s = SPECIMENS[name];
    base.specimen = name;
    base.w = s.w; base.h = s.h; base.bits = s.bits;
    base.in_md5 = IN_MD5[name];
    base.roi = roiName === null ? "-" : roiName;
    try {
        var ip = makeProcessor(name);
        if (roiName !== null) {
            var r = ROIS[roiName];
            ip.setRoi(r[0], r[1], r[2], r[3]);
        }
        base.value = body(ip);
        base.outcome = "OK";
        base.out_md5 = pixelDigest(ip, s.bits);
        base.range = rangeCell(ip);
        base.probe = probe(ip, s.bits);
    } catch (e) {
        var msg = "" + e;
        var raised = msg.indexOf("IllegalArgumentException") >= 0;
        base.outcome = raised ? "RAISED" : "THREW";
        base.out_md5 = "-";
        base.range = "-";
        base.probe = "-";
        base.value = "-";
        // A predicted throw records its **message** and an unpredicted one its whole
        // `toString`. The message is what both languages produce for the same refusal; the
        // class name in front of it is Java's, and grading PyFiji against it would be
        // grading it on being written in Java.
        base.note = raised ? ("" + e.getMessage()) : msg;
    }
    row(base);
}

// `Convolver.convolve` through its own public method, with the snapshot the runner would
// have taken already in place — `convolveFloat:245-247` reads `getSnapshotPixels()` and
// falls back to `getPixelsCopy()`, and a row that left the snapshot unset would measure the
// fall-back rather than the arm a click takes.
function runConvolve(ip, kernelName, normalize) {
    var c = new Convolver();
    c.setNormalize(normalize);
    var k = KERNELS[kernelName];
    ip.snapshot();
    return "" + c.convolve(ip, makeKernel(kernelName), k.kw, k.kh);
}

// ------------------------------------------------------------------ scale
step("scale group");
(function () {
    for (var ki = 0; ki < KERNEL_ORDER.length; ki++) {
        var kn = KERNEL_ORDER[ki];
        // **Summed off the `float[]` and not off the recipe**, because those are two
        // different numbers and only one of them is `getScale`'s. `frac3`'s nine decimals
        // sum to exactly 1.5; the nine float32s they round to sum to `3ff8000008000000`,
        // which is what the scale beside it is the reciprocal of.
        var karr = makeKernel(kn);
        var sum = 0.0;
        for (var i = 0; i < karr.length; i++) sum += karr[i];
        row({group: "scale", specimen: "-", kernel: kn, door: "getScale",
             state: "-", roi: "-", w: "-", h: "-", bits: "-", in_md5: "-",
             outcome: "OK", out_md5: "-", range: "-",
             value: hex64(Convolver.getScale(makeKernel(kn))),
             probe: "-", note: "sum=" + hex64(sum)});
    }
})();

// ------------------------------------------------------------------ convolve / nonorm
step("convolve and nonorm groups");
(function () {
    var groups = [["convolve", true], ["nonorm", false]];
    for (var gi = 0; gi < groups.length; gi++) {
        for (var ki = 0; ki < CONVOLVE_KERNELS.length; ki++) {
            for (var sj = 0; sj < SPECIMEN_ORDER.length; sj++) {
                (function (g, norm, kn, name) {
                    pixelRow({group: g, kernel: kn, door: "convolve", state: "-",
                              note: "-"}, name, null, function (ip) {
                        return runConvolve(ip, kn, norm);
                    });
                })(groups[gi][0], groups[gi][1], CONVOLVE_KERNELS[ki], SPECIMEN_ORDER[sj]);
            }
        }
    }
})();

// ------------------------------------------------------------------ float1d
step("float1d group");
(function () {
    for (var ki = 0; ki < ONED_KERNELS.length; ki++) {
        for (var sj = 0; sj < ONED_SPECIMENS.length; sj++) {
            for (var ni = 0; ni < 2; ni++) {
                (function (kn, name, norm) {
                    pixelRow({group: "float1d", kernel: kn, door: "convolve",
                              state: norm ? "norm" : "raw", note: "-"},
                             name, null, function (ip) {
                        return runConvolve(ip, kn, norm);
                    });
                })(ONED_KERNELS[ki], ONED_SPECIMENS[sj], ni === 0);
            }
        }
    }
})();

// ------------------------------------------------------------------ roi
step("roi group");
(function () {
    for (var ki = 0; ki < CONVOLVE_KERNELS.length; ki++) {
        for (var rj = 0; rj < ROI_ORDER.length; rj++) {
            (function (kn, rn) {
                pixelRow({group: "roi", kernel: kn, door: "convolve", state: "-",
                          note: "-"}, ROI_SPECIMEN, rn, function (ip) {
                    return runConvolve(ip, kn, true);
                });
            })(CONVOLVE_KERNELS[ki], ROI_ORDER[rj]);
        }
    }
})();

// ------------------------------------------------------------------ guard
step("guard group");
(function () {
    for (var ki = 0; ki < GUARD_KERNELS.length; ki++) {
        for (var sj = 0; sj < 2; sj++) {
            (function (kn, name) {
                pixelRow({group: "guard", kernel: kn, door: "convolve", state: "-",
                          note: "-"}, name, null, function (ip) {
                    return runConvolve(ip, kn, true);
                });
            })(GUARD_KERNELS[ki], sj === 0 ? "impulse32" : "impulse8");
        }
    }
})();

// ------------------------------------------------------------------ decode
//
// The whole chain, driven rather than read. `showDialog` under macro options is
// `gd.dispose()` and nothing else, and `dispose` calls `finalizeRecording`, which calls the
// **first** dialog listener once — so `dialogItemChanged` runs, `getNextText` takes
// `Macro.getValue(macroOptions, "text1", …)`, and `decodeKernel` forks on the newline. The
// four private fields below are what that fork left behind.
step("decode group");
(function () {
    for (var di = 0; di < DECODE_ORDER.length; di++) {
        (function (state) {
            var base = {group: "decode", specimen: "-", kernel: "-",
                        door: "showDialog", state: state, roi: "-",
                        w: "-", h: "-", bits: "-", in_md5: "-", range: "-", note: "-"};
            setOptions(DECODE_TEXTS[state]);
            try {
                var imp = makeImage("impulse32", 1);
                var c = new Convolver();
                c.setup("", imp);
                c.showDialog(imp, "Convolve...", null);
                var kernel = F_KERNEL.get(c);
                base.outcome = "OK";
                base.value = F_KW.getInt(c) + "x" + F_KH.getInt(c) + "/" +
                             (F_ERROR.getBoolean(c) ? "err" : "ok") + "/" +
                             (F_NORMALIZE.getBoolean(c) ? "norm" : "raw");
                base.probe = kernelCells(kernel);
                // **Not the flags.** `showDialog` returns `IJ.setupDialog(imp, flags)` and
                // that number is already the `setup` group's `value` for the `n1` state, so
                // putting it here would grade one reading twice — and it would make this
                // group ungradeable against a port whose `showDialog` stops at `:81`. What
                // this group is for is the four fields `decodeKernel` left behind.
                base.out_md5 = "-";
                base.note = cell(IJ.getErrorMessage());
            } catch (e) {
                base.outcome = "THREW";
                base.value = "-";
                base.probe = "-";
                base.out_md5 = "-";
                base.note = "" + e;
            } finally {
                setOptions(MACRO_OPTIONS);
            }
            row(base);
        })(DECODE_ORDER[di]);
    }
})();

// ------------------------------------------------------------------ setup
//
// `value` is the flags, `out_md5` carries `imp.getProcessor().getMin()/getMax()` after the
// call — because `setup("final", imp)` **resets the display range, and only when there is no
// roi** (`:46-50`), which is the one thing this method does to an image.
step("setup group");
(function () {
    for (var ai = 0; ai < SETUP_ARGS.length; ai++) {
        for (var sj = 0; sj < STATE_ORDER.length; sj++) {
            (function (arg, state) {
                var base = {group: "setup", specimen: "impulse16", kernel: "-",
                            door: arg === "" ? "(none)" : arg, state: state, roi: "-",
                            w: "-", h: "-", bits: "-", in_md5: "-", range: "-",
                            probe: "-", note: "-"};
                IJ.getErrorMessage();
                try {
                    var imp = makeImage("impulse16", STATE_SLICES[state]);
                    if (imp !== null) imp.getProcessor().setMinAndMax(100.0, 400.0);
                    var c = new Convolver();
                    base.value = "" + c.setup(arg, imp);
                    base.outcome = "OK";
                    base.out_md5 = imp === null ? "-" : rangeCell(imp.getProcessor());
                    base.note = cell(IJ.getErrorMessage());
                } catch (e) {
                    base.outcome = "THREW";
                    base.value = "-";
                    base.out_md5 = "-";
                    base.note = "" + e;
                }
                row(base);
            })(SETUP_ARGS[ai], STATE_ORDER[sj]);
        }
    }
})();

// ------------------------------------------------------------------ write
Macro.setOptions(null);                       // Macro.java:97-103, remove

var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w.write(rows[wi] + "\n");
    w.flush();
}
w.close();

var IJPREFS_SIZE_AFTER = IJPREFS_FIELD.get(null).size();

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("ij.instance", IJ_INSTANCE === null ? "null" : "" + IJ_INSTANCE);
envRow("macro.options", MACRO_OPTIONS);
envRow("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("kernels", KERNEL_ORDER.length);
envRow("rois", ROI_ORDER.length);
envRow("decode.texts", DECODE_ORDER.length);
envRow("default.kernel.sum", hex64(0.0));
envRow("rows", rows.length);
var okCount = 0, threwCount = 0, raisedCount = 0;
for (var ri2 = 0; ri2 < rows.length; ri2++) {
    if (rows[ri2].indexOf("\tOK\t") >= 0) okCount++;
    if (rows[ri2].indexOf("\tTHREW\t") >= 0) threwCount++;
    if (rows[ri2].indexOf("\tRAISED\t") >= 0) raisedCount++;
}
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

step("wrote " + rows.length + " rows (" + okCount + " OK, " + raisedCount +
     " raised, " + threwCount + " threw) to " + OUT);
step("prefs: ijPrefs " + IJPREFS_SIZE_BEFORE + " -> " + IJPREFS_SIZE_AFTER +
     " entries, so the run " + (IJPREFS_SIZE_AFTER > 0 ? "DID" : "did NOT") +
     " load this machine's preferences");

System.exit(0);
