// What ij1 1.54p itself makes of `ij.plugin.filter.FFTFilter` -- the Bandpass Filter row --
// on six specimens, eight parameter sets and three rectangles.
//
// Run:
//   .venv/Scripts/python.exe tools/fft_filter_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/fft_filter_reference.js
//   .venv/Scripts/python.exe tools/fft_filter_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/fft-filter-reference.tsv` and `-env.tsv`, which
// `tests/test_fft_filter.py` reads back and compares cell for cell against PyFiji's own
// `ij1/fft_filter.py`. Findings in `docs/wayfinder/fft-filter-rows.md`
// ([#414](https://github.com/aseeber/PyFiji/issues/414)).
//
// THE FIRST REFERENCE TO PUT *FLOAT* PIXELS THROUGH `ij.process.FHT`
// ------------------------------------------------------------------
// `FHT.transform` arrived with [#352](https://github.com/aseeber/PyFiji/issues/352), and the
// engine has had exactly one measured cell behind it since: `command-effects.tsv:316`,
// `Process > FFT > FFT`, whose observable is a **16x16 8-bit power spectrum** -- a log scale
// and a quadrant swap over a 64x64 transform, forward only. #352's own row, `Custom
// Filter...`, is `THREW` at `command-effects.tsv:321` on a guard eleven statements above its
// first transform, so `inverseTransform` has never been reached by anything at all.
//
// Every `filter` row below is a forward transform, a filter and an inverse transform compared
// byte for byte at float precision. That is the evidence
// `docs/wayfinder/fft-invariant-rows.md`'s *What is left* asks for by name -- whether
// `makeSinCosTables`' tables agree entry for entry rather than after an 8-bit log scaling has
// quantised the difference away.
//
// NOTHING IS OPENED AND NOTHING IS SHOWN
// --------------------------------------
// `measuring.md` §3: `jjs` with `ij-1.54p.jar` on the classpath measures `ij/plugin/filter`
// with no Fiji anywhere. #89 found the sharp edge -- resolving `ij.io.Opener` runs a static
// initialiser that reaches `Prefs.load` -- so no file is opened here: every specimen is a
// constructor call over an explicit fill recipe, and the env table records `ijPrefs` before
// and after rather than promising it.
//
// **`displayFilter` is never set true, and that is a refusal rather than an omission.**
// `filterLargeSmall:400-404` ends `new ImagePlus("Filter", f).show()` when the static is set,
// which is a window on somebody's desktop. This instrument is in `fiji-locks.md`'s *neither*
// bucket and would leave it the moment that branch ran, so the branch is left to
// `tests/test_fft_filter.py`, which asserts the two things about it that are readable without
// running it: that it is guarded on `slice==1` as well as on the static, and that what it
// shows is the **filter** array and not the transform.
//
// `showBandpassDialog` IS NOT DRIVEN, FOR THE SAME REASON `unsharp_mask_reference` DOES NOT
// -----------------------------------------------------------------------------------------
// `:410` is `new GenericDialog(...)`, a `java.awt.Dialog`. The defaults behind it are the
// eight private statics, and those are read by reflection in the `statics` group -- which is
// also the only place ij1 writes them down. What the dialog *builds* is asserted against the
// source in the test, where `generic_dialog`'s own measured geometry already lives.
//
// WHY `filter` IS INVOKED BY REFLECTION AND `setup` IS NOT INVOKED AT ALL
// -----------------------------------------------------------------------
// `void filter(ImageProcessor)` is package-private (`:61`) and `setup` (`:39-54`) ends in the
// dialog. `PlugInFilterRunner` is what stands between them in a real click, and this class
// asks it for nothing but `DOES_ALL` -- no `CONVERT_TO_FLOAT`, no `SUPPORTS_MASKING`, no
// `SNAPSHOT` -- so the runner's contribution to a single-image click is `ip.setRoi(roi)` and
// a write-back. That is spelled out here in two lines rather than driven, and PyFiji's side
// drives its **real** runner through `command-effects.tsv:320`'s two cells in
// `tests/test_fft_filter.py`. The comparison is therefore ij1's arithmetic against PyFiji's
// arithmetic here, and ij1's whole measured click against PyFiji's whole click there.
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var FFTFilter = Java.type("ij.plugin.filter.FFTFilter");
var PlugInFilter = Java.type("ij.plugin.filter.PlugInFilter");
var FHT = Java.type("ij.process.FHT");
var IJ = Java.type("ij.IJ");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Rectangle = Java.type("java.awt.Rectangle");
var Integer = Java.type("java.lang.Integer");
var Float = Java.type("java.lang.Float");
var Double = Java.type("java.lang.Double");
var Long = Java.type("java.lang.Long");
var System = Java.type("java.lang.System");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/fft-filter-reference.tsv";
var ENV = REPO + "/docs/wayfinder/fft-filter-env.tsv";

// #89's witness: `Prefs.ijPrefs` is empty until something loads it, and every row below is
// worthless if it filled up mid-run.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[fftfilter] " + msg); }

// ------------------------------------------------------------------ specimens
// `(bits, w, h, fills)`, a fill being `[y0, y1, x0, x1, value]` applied in order over a zero
// background. **Mirrored literally in `tools/fft_filter_survey.py`**; `in_md5` is what says
// the two agree rather than a comment claiming they do.
//
// What each one separates:
//
//   edge8    the default click's shape -- a hard vertical edge is what a bandpass has an
//            opinion about, and 32x24 pads to 64 so the mirrored border is a whole tile.
//   tiny8    5x3. The smallest image the row accepts: `maxN` is 5, the pad loop stops at 8,
//            and `maxN/2` is 4 -- so the three meeting-point statements at `:284-312` are a
//            quarter of every pixel touched instead of a rounding detail.
//   ramp16   16-bit over most of the type's range, so `convertToShort(true)`'s scaling is
//            driven from a range that is not the type's.
//   odd16    17x9. Both sides odd, so `Math.round((i-w)/2.0)` lands on a half and the two
//            halves of the mirrored border differ by one pixel -- the one place a
//            banker's-rounding transcription answers a different image.
//   f32      32-bit spanning five decades with a negative. No conversion at the end
//            (`:139`'s `case 32: break;`), so this specimen is the filtered floats bare.
//   rgb      24-bit. The one arm PyFiji refuses, measured here so the refusal is priced.
var SPECIMENS = {
    edge8: {bits: 8, w: 32, h: 24, fills: [
        [0, 24, 0, 32, 10], [0, 24, 16, 32, 200], [5, 6, 7, 8, 255],
        [0, 1, 0, 1, 0], [23, 24, 31, 32, 255], [10, 14, 12, 20, 60]]},
    tiny8: {bits: 8, w: 5, h: 3, fills: [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]},
    ramp16: {bits: 16, w: 40, h: 28, fills: [
        [0, 28, 0, 40, 1000], [0, 28, 20, 40, 60000], [3, 4, 21, 22, 65535],
        [12, 18, 4, 12, 300], [27, 28, 0, 1, 0]]},
    odd16: {bits: 16, w: 17, h: 9, fills: [
        [0, 9, 0, 17, 4000], [0, 9, 9, 17, 40000], [4, 5, 8, 9, 65535],
        [0, 1, 0, 1, 0]]},
    f32: {bits: 32, w: 24, h: 24, fills: [
        [0, 24, 0, 24, -1000.0], [0, 24, 12, 24, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.125]]},
    rgb: {bits: 24, w: 24, h: 16, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]}
};
var SPECIMEN_ORDER = ["edge8", "tiny8", "ramp16", "odd16", "f32", "rgb"];

// ------------------------------------------------------------------ parameter sets
// `[filterLargeDia, filterSmallDia, choiceIndex, toleranceDia, doScalingDia, saturateDia]`.
// `displayFilter` and `processStack` are held at false for every row -- see the header.
//
//   default  the statics as a fresh session finds them.
//   hor/vert the two stripe arms, which are three separate switch statements
//            (`:268-271`, `:297-312`, `:322-354`, `:366-398`) and not one.
//   noscale  `doScaling` false: no `ContrastEnhancer` and an unscaled narrowing.
//   nosat    autoscale with `saturated=0.0` rather than `1.0`.
//   narrow   a band that actually removes most of the spectrum.
//   tol0     `sharpness = 1.0`. The widest stripe filter.
//   tol100   `sharpness = 0.0`, so `scaleStripes` is 0, every `Math.exp(-k*0)` is 1 and every
//            `(1 - factStripes)` is 0 -- the stripe arms erase a whole row and column of the
//            transform rather than tapering them. Only visible on `hor` and `vert`, so this
//            row carries `choiceIndex = 1`.
var PARAMS = {
    "default": [40.0, 3.0, 0, 5.0, true, true],
    hor: [40.0, 3.0, 1, 5.0, true, true],
    vert: [40.0, 3.0, 2, 5.0, true, true],
    noscale: [40.0, 3.0, 0, 5.0, false, true],
    nosat: [40.0, 3.0, 0, 5.0, true, false],
    narrow: [8.0, 1.0, 0, 5.0, true, true],
    tol0: [40.0, 3.0, 1, 0.0, true, true],
    tol100: [40.0, 3.0, 1, 100.0, true, true]
};
var PARAM_ORDER = ["default", "hor", "vert", "noscale", "nosat", "narrow", "tol0", "tol100"];

// The rectangles the `filter` group drives, as `(x, y, w, h)` or `null` for the whole image.
//
// `inner` is what makes the row's *first* line load-bearing: `ip2.getRoi()` decides `maxN`,
// the pad size and the rectangle `copyBits` writes back to, so a filter on a selection is a
// different transform and not the same transform masked.
// A rectangle is skipped for a specimen it does not fit inside, so `tiny8` gets `full` and
// `small` and nothing else -- `ip.setRoi` clips rather than refusing, and a clipped rectangle
// would be a different measurement wearing the name of the one asked for.
var ROIS = {full: null, inner: [4, 3, 16, 12], edge: [0, 0, 7, 5],
            small: [1, 1, 3, 2], mid: [2, 1, 9, 6]};
var ROI_ORDER = ["full", "inner", "edge", "small", "mid"];

// The `bank` group's transform sizes. 8 is `tiny8`'s pad, 64 is `edge8`'s.
var BANK_SIZES = [8, 16, 32, 64];

function fillValue(v) { return v; }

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

// The `bank` group's input, and it is **dyadic on purpose**: every term is a quarter, a half
// or a whole, so the array is bit-identical in Java and in numpy without either side
// rounding. A recipe with a `/7` in it would have made `in_md5` a test of two libraries'
// division rather than a join.
function bankProcessor(maxN) {
    var n = maxN * maxN, js = [];
    for (var k = 0; k < n; k++)
        js.push(((k % 7) - 3) * 0.25 + ((k % 13) - 6) * 4.0 + ((k / maxN) | 0) * 0.5);
    return new FloatProcessor(maxN, maxN, Java.to(js, "float[]"), null);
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
// `double` and back, which is a round trip this instrument has no reason to make.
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

// `fft_filter_survey.probe_points`: the corners, the edge midpoints and the centre,
// deduplicated, y outer and x inner.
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
// from so the two cells cannot disagree about what the pixels are. Float pixels go out as
// **bits**: a filtered float has no decimal spelling that survives a round trip.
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

function doubleBits(v) {
    return Long.toHexString(Double.doubleToRawLongBits(v));
}

// The display range as the bits of the two doubles. `getMin()` on a `FloatProcessor` is
// "scan if unset, and set it", so reading it is not free of consequence and the order of the
// two reads is ij1's own.
function rangeCell(ip) {
    return doubleBits(ip.getMin()) + "|" + doubleBits(ip.getMax());
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "door", "arg", "params", "roi", "maxN", "w", "h",
               "bits", "in_md5", "outcome", "out_md5", "range", "probe", "value", "note"];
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

function baseFor(group, name) {
    var s = SPECIMENS[name];
    return {group: group, specimen: name, w: s.w, h: s.h, bits: s.bits,
            in_md5: IN_MD5[name]};
}

function recordPixels(base, ip, bits) {
    base.outcome = "OK";
    base.out_md5 = pixelDigest(ip, bits);
    base.range = rangeCell(ip);
    base.probe = probe(ip, bits);
    base.w = ip.getWidth();
    base.h = ip.getHeight();
}

// ------------------------------------------------------------------ reflection
var CLS = FFTFilter.class;
var STATIC_NAMES = ["filterIndex", "filterLargeDia", "filterSmallDia", "choiceIndex",
                    "choiceDia", "toleranceDia", "doScalingDia", "saturateDia",
                    "displayFilter", "processStack"];

function field(name) {
    var f = CLS.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}

var FILTER_M = CLS.getDeclaredMethod("filter", ImageProcessor.class);
FILTER_M.setAccessible(true);
var BANK_M = CLS.getDeclaredMethod("filterLargeSmall", ImageProcessor.class,
                                   Double.TYPE, Double.TYPE, Integer.TYPE, Double.TYPE);
BANK_M.setAccessible(true);

// The eight the dialog writes, set before every `filter` row. `displayFilter` and
// `processStack` are pinned false here and nowhere set true -- the header says why.
function applyParams(name) {
    var p = PARAMS[name];
    field("filterLargeDia").setDouble(null, p[0]);
    field("filterSmallDia").setDouble(null, p[1]);
    field("choiceIndex").setInt(null, p[2]);
    field("toleranceDia").setDouble(null, p[3]);
    field("doScalingDia").setBoolean(null, p[4]);
    field("saturateDia").setBoolean(null, p[5]);
    field("displayFilter").setBoolean(null, false);
    field("processStack").setBoolean(null, false);
}

// ------------------------------------------------------------------ group: statics
// The ten private statics as a fresh class finds them (`:23`, `:28-37`). They are the only
// place ij1 writes the dialog's defaults down, and they are `static` -- so the second click
// in a session gets whatever the first one typed. `filterIndex` is in the list because it is
// **declared at `:23` and read nowhere in the class**; see the findings document.
step("statics group");
(function () {
    for (var i = 0; i < STATIC_NAMES.length; i++) {
        var f = field(STATIC_NAMES[i]);
        var t = "" + f.getType();
        var v = f.get(null);
        var value;
        if (t == "double") value = doubleBits(f.getDouble(null));
        else if (t == "boolean") value = "" + f.getBoolean(null);
        else if (t == "int") value = "" + f.getInt(null);
        else value = "" + v;
        row({group: "statics", door: "field", arg: STATIC_NAMES[i], outcome: "OK",
             value: value, note: t + " = " + v});
    }
    // `choices` (`:31`) is the Choice's item list and the `choiceDia` default is
    // `choices[0]`. Recorded as one row per item so a transcription that reordered them
    // fails here rather than in a stripe arm.
    var chf = field("choices");
    var arr = chf.get(null);
    for (var ci = 0; ci < arr.length; ci++)
        row({group: "statics", door: "choice", arg: "" + ci, outcome: "OK",
             value: arr[ci], note: "choices[" + ci + "]"});
    // **Every method the class declares, from the class file.** `fft_filter.py` has carried
    // a hand-written tuple of what it had *not* transcribed since #352, and a list of names
    // nothing derives is the kind of sentence this repo does not trust. One row per method,
    // sorted, so the tuple has a reader.
    var names = [];
    var ms = CLS.getDeclaredMethods();
    for (var mi = 0; mi < ms.length; mi++) names.push("" + ms[mi].getName());
    names.sort();
    for (var ni = 0; ni < names.length; ni++)
        row({group: "statics", door: "method", arg: names[ni], outcome: "OK",
             value: names[ni], note: "declared by ij.plugin.filter.FFTFilter"});
    // The two flag words `setup` can return (`:53`). Not `final` and not a field -- the
    // expression is evaluated at the `return`, so both are recorded as the ints they are.
    row({group: "statics", door: "flags", arg: "processStack=false", outcome: "OK",
         value: PlugInFilter.DOES_ALL, note: "DOES_ALL"});
    row({group: "statics", door: "flags", arg: "processStack=true", outcome: "OK",
         value: PlugInFilter.DOES_ALL + PlugInFilter.DOES_STACKS
                + PlugInFilter.PARALLELIZE_STACKS,
         note: "DOES_ALL+DOES_STACKS+PARALLELIZE_STACKS"});
})();

// ------------------------------------------------------------------ group: bank
// `filterLargeSmall(ip, filterLarge, filterSmall, stripesHorVert, scaleStripes)` on its own,
// over a dyadic input. This is the class's whole new arithmetic -- 174 lines of it -- and
// isolating it is what makes a disagreement in the `filter` group readable: a `bank` row that
// agrees and a `filter` row that does not is the transform or the conversion, and a `bank`
// row that disagrees is the filter bank.
//
// `filterLarge`/`filterSmall` are `2.0*dia/i` at the call site (`:83-84`), so they are
// derived here from the same parameter set and the same size rather than invented.
step("bank group");
(function () {
    for (var zi = 0; zi < BANK_SIZES.length; zi++) {
        var maxN = BANK_SIZES[zi];
        for (var pi = 0; pi < PARAM_ORDER.length; pi++) {
            var pn = PARAM_ORDER[pi], p = PARAMS[pn];
            var fp = bankProcessor(maxN);
            var inMd5 = pixelDigest(fp, 32);
            var base = {group: "bank", specimen: "dyadic", door: "filterLargeSmall",
                        arg: pn, params: pn, maxN: maxN, w: maxN, h: maxN, bits: 32,
                        in_md5: inMd5};
            var filterLarge = 2.0 * p[0] / maxN;
            var filterSmall = 2.0 * p[1] / maxN;
            var sharpness = (100.0 - p[3]) / 100.0;
            base.note = "large=" + doubleBits(filterLarge) + " small="
                        + doubleBits(filterSmall) + " sharp=" + doubleBits(sharpness);
            try {
                field("displayFilter").setBoolean(null, false);
                var inst = new FFTFilter();
                BANK_M.invoke(inst, fp, filterLarge, filterSmall, p[2], sharpness);
                recordPixels(base, fp, 32);
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
    }
})();

// ------------------------------------------------------------------ group: tile
// `tileMirror` is public and `ij1/fft_filter.py` has carried a transcription of it since
// #352 with **no measured evidence at all** -- it was written for `FFTCustomFilter`, whose
// measured cell stops eleven statements above it. These rows are the first.
//
// The placements are the two `filter` computes for a whole-image click and one that is not
// centred, because `i1`/`j1` are `ceil(x/w2)` and an off-centre insertion changes which of
// the four loops covers which tile.
step("tile group");
(function () {
    var places = [["centre", null], ["origin", [0, 0]], ["offset", [3, 1]]];
    for (var si2 = 0; si2 < SPECIMEN_ORDER.length; si2++) {
        var name = SPECIMEN_ORDER[si2], s = SPECIMENS[name];
        var maxN = Math.max(s.w, s.h);
        var size = 2;
        while (size < 1.5 * maxN) size *= 2;
        for (var pl = 0; pl < places.length; pl++) {
            var base = baseFor("tile", name);
            base.door = "tileMirror";
            base.arg = places[pl][0];
            base.maxN = size;
            var x, y;
            if (places[pl][1] === null) {
                x = Math.round((size - s.w) / 2.0);
                y = Math.round((size - s.h) / 2.0);
            } else {
                x = places[pl][1][0];
                y = places[pl][1][1];
            }
            base.note = "size=" + size + " x=" + x + " y=" + y;
            try {
                var ip = makeProcessor(name);
                // Called directly rather than through `TILE_M`: `tileMirror` is public
                // (`:160`), and Nashorn's reflective `invoke` hands a JS number to an `int`
                // parameter as a boxed `Double` and fails with `argument type mismatch`.
                var out = new FFTFilter().tileMirror(ip, size | 0, size | 0, x | 0, y | 0);
                recordPixels(base, out, s.bits);
            } catch (e) {
                base.outcome = "THREW";
                base.note = base.note + " " + e;
            }
            row(base);
        }
    }
})();

// ------------------------------------------------------------------ group: filter
// The whole of `filter(ImageProcessor)` (`:61-149`), which is the row.
//
// `imp`, `slice` and `stackSize` are the three instance fields it reads and `setup` is what
// assigns them in a click; they are set here directly because `setup` ends in the dialog.
// `imp` is read twice -- `getTitle()` for the wrapper image `ContrastEnhancer` stretches and
// `getBitDepth()` for the narrowing -- and **it is the image's depth and not the
// processor's** that chooses the arm, which is the one line a transcription can get wrong
// without any specimen here noticing, since both always agree on this path.
step("filter group");
(function () {
    for (var si3 = 0; si3 < SPECIMEN_ORDER.length; si3++) {
        var name = SPECIMEN_ORDER[si3], s = SPECIMENS[name];
        for (var pi2 = 0; pi2 < PARAM_ORDER.length; pi2++) {
            var pn2 = PARAM_ORDER[pi2];
            for (var ri = 0; ri < ROI_ORDER.length; ri++) {
                var rn = ROI_ORDER[ri], rect = ROIS[rn];
                if (rect !== null && (rect[0] + rect[2] > s.w || rect[1] + rect[3] > s.h))
                    continue;
                var base = baseFor("filter", name);
                base.door = "filter";
                base.arg = rn;
                base.params = pn2;
                base.roi = rect === null ? "0,0," + s.w + "," + s.h
                                         : rect.join(",");
                var rw = rect === null ? s.w : rect[2];
                var rh = rect === null ? s.h : rect[3];
                var m = Math.max(rw, rh), pad = 2;
                while (pad < 1.5 * m) pad *= 2;
                base.maxN = pad;
                try {
                    applyParams(pn2);
                    var ip2 = makeProcessor(name);
                    var imp = new ImagePlus(name, ip2);
                    var inst2 = new FFTFilter();
                    field("imp").set(inst2, imp);
                    field("slice").setInt(inst2, 1);
                    field("stackSize").setInt(inst2, 1);
                    if (rect !== null)
                        ip2.setRoi(new Rectangle(rect[0], rect[1], rect[2], rect[3]));
                    FILTER_M.invoke(inst2, ip2);
                    recordPixels(base, ip2, s.bits);
                } catch (e) {
                    base.outcome = "THREW";
                    base.note = "" + e;
                }
                row(base);
            }
        }
    }
})();

// ------------------------------------------------------------------ group: scale
// The tail of `filter` on its own: `new ContrastEnhancer().stretchHistogram(imp2, saturate?
// 1.0:0.0)` (`:125`) and the narrowing that reads the range it leaves (`:132-133`).
//
// **This group exists because of a hole the `filter` group has**: `saturate` changes not one
// output digest on any of the 26 specimen-and-rectangle keys, and a table where a parameter
// never separates anything cannot say whether the parameter is reached. Here it is driven on
// an input chosen to have an outlier -- one pixel pushed far past the rest -- so the two
// thresholds land on different histogram bins and the two ranges differ. The `filter` group's
// identity is therefore a fact about bandpass output, which is smooth, and not about the
// call.
step("scale group");
(function () {
    var ContrastEnhancer = Java.type("ij.plugin.ContrastEnhancer");
    for (var zi2 = 0; zi2 < BANK_SIZES.length; zi2++) {
        var maxN = BANK_SIZES[zi2];
        var sats = [1.0, 0.0];
        for (var sj = 0; sj < sats.length; sj++) {
            var fp2 = bankProcessor(maxN);
            // One outlier, which is the whole point of the group: without it every bin the
            // 1.0 threshold would skip is already over the threshold.
            fp2.setf(0, 1.0e6);
            fp2.setf(maxN * maxN - 1, -1.0e6);
            var base = {group: "scale", specimen: "dyadic", door: "stretchHistogram",
                        arg: sats[sj] == 1.0 ? "saturate" : "plain", params: "-",
                        maxN: maxN, w: maxN, h: maxN, bits: 32,
                        in_md5: pixelDigest(fp2, 32)};
            try {
                var imp2 = new ImagePlus("scale-filtered", fp2);
                new ContrastEnhancer().stretchHistogram(imp2, sats[sj]);
                var out = imp2.getProcessor();
                recordPixels(base, out, 32);
                // The two narrowings `:132-133` make out of that range. Both are recorded
                // because `doScaling` is what they are handed and this is the one place the
                // range and the conversion meet.
                base.value = pixelDigest(out.convertToByte(true), 8) + "|"
                             + pixelDigest(out.convertToShort(true), 16);
                base.note = "byte|short digests of convertTo*(true)";
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
    }
})();

// ------------------------------------------------------------------ group: guard
// `setup`'s one reachable refusal (`:45-49`): an image already carrying an `FHT` property is
// a frequency-domain image and this row wants a spatial one. `IJ.redirectErrorMessages()` is
// what keeps the `IJ.error` out of a `java.awt.Dialog` -- with no `ij.ImageJ` instance the
// redirect writes to `System.out` and nothing is shown. `Macro.abort()` then runs and does
// nothing, because this thread's name does not end in `Macro$`.
//
// `setup` itself is still not called: it would reach the dialog two statements later. What is
// measured is the *predicate* -- that `getProperty("FHT")` answers non-null for an image an
// `FHT` was stored on and null otherwise -- and the property's one and only writer.
step("guard group");
(function () {
    var ip = makeProcessor("edge8");
    var imp = new ImagePlus("edge8", ip);
    row({group: "guard", specimen: "edge8", door: "getProperty", arg: "before",
         outcome: "OK", value: imp.getProperty("FHT") === null ? "null" : "set",
         note: "a fresh ImagePlus carries no FHT"});
    imp.setProperty("FHT", new FHT(new FloatProcessor(8, 8)));
    row({group: "guard", specimen: "edge8", door: "getProperty", arg: "after",
         outcome: "OK", value: imp.getProperty("FHT") === null ? "null" : "set",
         note: "setProperty is the only writer ij.plugin.FFT uses (FFT.java:290)"});
    IJ.redirectErrorMessages();
    IJ.error("FFT Filter", "Spatial domain image required");
    row({group: "guard", specimen: "-", door: "error", arg: "title", outcome: "OK",
         value: "FFT Filter", note: "the two strings :47 passes to IJ.error"});
    row({group: "guard", specimen: "-", door: "error", arg: "message", outcome: "OK",
         value: "Spatial domain image required",
         note: "DONE is returned immediately after (:48)"});
    row({group: "guard", specimen: "-", door: "flags", arg: "DONE", outcome: "OK",
         value: PlugInFilter.DONE, note: "what setup returns on both guards"});
})();

// ------------------------------------------------------------------ write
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
envRow("macro.options", Macro.getOptions() === null ? "null" : Macro.getOptions());
envRow("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("displayFilter.set", field("displayFilter").getBoolean(null));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("params", PARAM_ORDER.length);
envRow("rois", ROI_ORDER.length);
envRow("bank.sizes", BANK_SIZES.length);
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

step("wrote " + rows.length + " rows (" + okCount + " OK, " + threwCount + " threw) to "
     + OUT);
step("prefs: ijPrefs " + IJPREFS_SIZE_BEFORE + " -> " + IJPREFS_SIZE_AFTER
     + " entries, so the run " + (IJPREFS_SIZE_AFTER > 0 ? "DID" : "did NOT")
     + " load this machine's preferences");

System.exit(0);
