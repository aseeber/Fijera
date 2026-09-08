// What ij1 1.54p itself makes of `ContrastEnhancer`, on twelve specimens chosen to disagree.
//
// Run:
//   .venv/Scripts/python.exe tools/contrast_enhancer_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/contrast_enhancer_reference.js
//   .venv/Scripts/python.exe tools/contrast_enhancer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/contrast-enhancer-reference.tsv` and `-env.tsv`, which
// `tests/test_contrast_enhancer.py` reads back and compares cell for cell against PyFiji's
// own `contrast_enhancer` and `image_statistics`. Findings in
// `docs/wayfinder/contrast-enhancer-rows.md` (#358).
//
// THIS MEASURES `ij.process.ImageStatistics` AS WELL, BECAUSE THE ROW CANNOT BE GRADED WITHOUT IT
// ----------------------------------------------------------------------------------------------
// `ContrastEnhancer` reads seven fields off a statistics object it does not compute —
// `histogram`, `histogram16`, `pixelCount`, `histMin`, `histMax`, `binSize` and `nBins` — and
// PyFiji had no line of that class before #358. So the `stats` and `stackstats` groups record
// the statistics themselves, one row per specimen, rather than only the display range that
// falls out of them: a wrong `binSize` and a wrong scan both come out as one wrong `dmax`, and
// the two are different defects with different fixes.
//
// NOTHING IS OPENED, AND ONE ARM IS LEFT UNCALLED ON PURPOSE
// ---------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/process` and `ij/plugin` without a Fiji anywhere, and #89 found the sharp edge:
// resolving `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a reference
// that opens a TIFF has loaded this machine's preferences before it measures anything.
//
// **So no file is opened.** Both sides build the specimens from the same fill recipe and
// `in_md5` is the join. Two preferences would have decided cells here if they had been loaded:
// `Analyzer`'s `measurements` key, whose `LIMIT` bit is what makes `StackStatistics` restrict
// itself to a threshold (`StackStatistics.java:32`, `:164`, `:246`), and nothing else. The env
// table records `prefs.ijPrefsSize` before and after the whole sweep to say the run stayed
// preference-free rather than to promise it.
//
// `equalize(imp)`'s 32-bit arm is **not called here and is transcribed from source instead**,
// because it puts a window on this desktop: `ContrastEnhancer.java:254` is
// `IJ.showMessage("Contrast Enhancer", ...)`, which with no macro running is
// `new MessageDialog(...)` — a raw modal `java.awt.Dialog`. A reference that called it would
// have taken the `desktop` lock, which `tools/fiji_locks.py --census` is the authority on and
// which the unattended loop refuses. `contrast-enhancer-rows.md` §6 says so in as many words
// rather than leaving the omission to be noticed.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before anything else**, because it cannot be read twice in one JVM (#89's first
// rule): `Prefs.load` is what fills `ijPrefs`, and every later reader answers out of it.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var PROPS_FIELD = Prefs.class.getDeclaredField("props");
PROPS_FIELD.setAccessible(true);

var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var PROPS_SIZE_BEFORE = PROPS_FIELD.get(null).size();

var ContrastEnhancer = Java.type("ij.plugin.ContrastEnhancer");
var ImageStatistics = Java.type("ij.process.ImageStatistics");
var StackStatistics = Java.type("ij.process.StackStatistics");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessorType = Java.type("ij.process.ImageProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var Rectangle = Java.type("java.awt.Rectangle");
var IntArray = Java.type("int[]");
var Integer = Java.type("java.lang.Integer");
var Double = Java.type("java.lang.Double");
var Float = Java.type("java.lang.Float");
var Calibration = Java.type("ij.measure.Calibration");
var System = Java.type("java.lang.System");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/contrast-enhancer-reference.tsv";
var ENV = REPO + "/docs/wayfinder/contrast-enhancer-env.tsv";

var MIN_MAX = 16;                   // ij.measure.Measurements:44

// ------------------------------------------------------------------ reflection
// Six of the doors worth measuring are not public. Rebuilding any of them in the script
// would have measured the script rather than the class.
var M_GET_MIN_AND_MAX = ContrastEnhancer.class.getDeclaredMethod(
    "getMinAndMax", ImageProcessorType.class, Double.TYPE, ImageStatistics.class);
M_GET_MIN_AND_MAX.setAccessible(true);
var M_NORMALIZE = ContrastEnhancer.class.getDeclaredMethod(
    "normalize", ImageProcessorType.class, Double.TYPE, Double.TYPE);
M_NORMALIZE.setAccessible(true);
var M_NORMALIZE_FLOAT = ContrastEnhancer.class.getDeclaredMethod(
    "normalizeFloat", ImageProcessorType.class, Double.TYPE, Double.TYPE);
M_NORMALIZE_FLOAT.setAccessible(true);
var M_EQUALIZE_HIST = ContrastEnhancer.class.getDeclaredMethod(
    "equalize", ImageProcessorType.class, IntArray.class);
M_EQUALIZE_HIST.setAccessible(true);
var M_STRETCH3 = ContrastEnhancer.class.getDeclaredMethod(
    "stretchHistogram", ImageProcessorType.class, Double.TYPE, ImageStatistics.class);
M_STRETCH3.setAccessible(true);

function field(name) {
    var f = ContrastEnhancer.class.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}
var F_UPDATE_SELECTION_ONLY = field("updateSelectionOnly");
var F_CLASSIC = field("classicEqualization");
var F_NORMALIZE = field("normalize");
var F_EQUALIZE = field("equalize");
var F_PROCESS_STACK = field("processStack");
var F_USE_STACK_HISTOGRAM = field("useStackHistogram");
var F_STACK_SIZE = field("stackSize");
var F_SATURATED = field("saturated");
var F_G_SATURATED = field("gSaturated");
var F_G_EQUALIZE = field("gEqualize");
var F_DEFAULT_SATURATED = field("defaultSaturated");

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/contrast_enhancer_survey.py`'s `SPECIMENS`**, and `in_md5`
// is what says the two agree. Every specimen is a *list of slices*, each slice a list of
// fills, so a stack and a single plane are one shape and the stack groups need no second
// recipe. A fill is [y0, y1, x0, x1, value]; a value written as
//
//     ["bits", n]        a float32 bit pattern — the only way to put a chosen NaN payload,
//                        an infinity or a negative zero in a specimen and have both
//                        languages agree on it
//     ["ramp", a, d]     a + d*k for the k-th pixel of the box in row-major order
//
// and anything else is itself. The first fill of every slice covers the whole plane.
var SPECIMENS = {
    // hmin == hmax, so `if (hmax>hmin)` (`:135`) is false and **nothing at all happens** —
    // no `resetRoi`, no `setMinAndMax`, no table. The one specimen that says the guard is
    // there.
    flat8: {bits: 8, h: 8, w: 8, slices: [[[0, 8, 0, 8, 100]]]},

    // 256 pixels, each grey level exactly once. `pixelCount*saturated/200` is under 1 for
    // every saturated below 0.79, so the scan finds bin 0 and bin 255 and the stretch is a
    // no-op — while `equalize`'s cumulative sum is at its most sensitive, because every
    // `getWeightedValue` is 1 and the sqrt arm is unreachable (`h<2` returns `h`, `:334`).
    ramp8: {bits: 8, h: 16, w: 16, slices: [[[0, 16, 0, 16, ["ramp", 0, 1]]]]},

    // 768 pixels, so `(int)(768*0.35/200)` is **1** — and the specimen is built around that
    // one. Exactly one pixel at 5 and exactly two at 9: the cumulative count after bin 5 is
    // 1, which `found = count>threshold` (`:191`) rejects, and after bin 9 it is 3, which it
    // accepts. `hmin` is therefore **9** and a transcription that wrote `>=` says 5.
    spike8: {bits: 8, h: 24, w: 32, slices: [[
        [0, 24, 0, 32, 40], [0, 24, 16, 32, 200], [3, 4, 5, 6, 5],
        [7, 8, 5, 7, 9], [23, 24, 31, 32, 255]]]},

    // Two grey levels, 128 pixels each. `getWeightedValue` returns `sqrt(128)` = 11.3137...
    // where the classic algorithm returns 128, and the two produce different tables — this
    // is the specimen that separates the square-root weighting from the textbook one.
    bimodal8: {bits: 8, h: 16, w: 16, slices: [[
        [0, 16, 0, 16, 20], [0, 16, 8, 16, 220]]]},

    // 16-bit, and everything is up at 60000. Two things at once: `ShortStatistics` takes
    // `getHistogram2()` (`ShortStatistics.java:37`, roi area 768 < 250000), whose array is
    // `max+1` = **60041** entries rather than 65536; and `stretchHistogram`'s
    // `histogram16!=null && ip instanceof ShortProcessor` arm (`:138-141`) throws the binning
    // away and uses the raw indices, so `dmin`/`dmax` come back as 60005-ish and not as a
    // bin edge.
    narrow16: {bits: 16, h: 24, w: 32, slices: [[
        [0, 24, 0, 32, 60000], [0, 24, 16, 32, 60040], [3, 4, 5, 6, 60005],
        [7, 8, 5, 7, 60009]]]},

    // 16-bit spanning the whole range: 256 values, 0 to 65535 in steps of 257. `binSize` is
    // `(65535-0+1)/256` = **256** exactly, and `getHistogram2`'s array is the full 65536, so
    // the 256-bin `histogram` and the raw `histogram16` disagree about every index.
    wide16: {bits: 16, h: 16, w: 16, slices: [[[0, 16, 0, 16, ["ramp", 0, 257]]]]},

    // 32-bit, 384 pixels, none of them integral. `FloatStatistics`' `binSize` is
    // `(histMax-histMin)/nBins` (`FloatStatistics.java:89`) — **no `+1`**, unlike every other
    // type — so `histMin+hmin*binSize` lands between pixel values and a transcription that
    // reused the integer formula is out by `1/256` of the range.
    f32: {bits: 32, h: 16, w: 24, slices: [[
        [0, 16, 0, 24, ["ramp", -12.5, 2.5]], [8, 9, 4, 5, -1000.75],
        [2, 3, 20, 21, 1000000.5]]]},

    // The three float values that are not values. NaN fails `v>=minThreshold` and both
    // infinities fail `v<=maxThreshold` (`FloatStatistics.java:69`, `:101`), so all three are
    // outside `pixelCount` **and** outside min/max — while `-0.0` is inside and equal to 0.
    nan32: {bits: 32, h: 8, w: 12, slices: [[
        [0, 8, 0, 12, ["ramp", 1.0, 0.25]], [3, 4, 4, 5, ["bits", 0x7FC0DEAD]],
        [3, 4, 7, 8, ["bits", 0x7F800000]], [5, 6, 2, 3, ["bits", 0xFF800000]],
        [0, 1, 11, 12, ["bits", 0x80000000]]]]},

    // 24-bit RGB. `ColorStatistics` takes `ColorProcessor.getHistogram()`, which is a
    // histogram of the **weighted brightness** and not of any one channel, and
    // `getRawStatistics` then pins `histMin`/`histMax` at 0/255 (`ImageStatistics.java:140-141`)
    // whatever the pixels are. One pixel has alpha 0, which must survive a `normalize`.
    rgb: {bits: 24, h: 16, w: 24, slices: [[
        [0, 16, 0, 24, 0xFF204080], [0, 16, 12, 24, 0xFFC0F010],
        [4, 5, 3, 4, 0xFFFFFFFF], [0, 1, 0, 1, 0x00000000],
        [9, 11, 1, 5, 0xFF808080]]]},

    // Three 8-bit slices that disagree, so `sum8BitHistograms` (`StackStatistics.java:162`)
    // has something to sum and `processStack`'s per-slice arm has something to differ on:
    // slice 2's own min is above slice 1's max.
    stk8: {bits: 8, h: 12, w: 16, slices: [
        [[0, 12, 0, 16, 30], [0, 12, 8, 16, 90], [2, 3, 1, 2, 10]],
        [[0, 12, 0, 16, 150], [0, 12, 8, 16, 200], [5, 6, 3, 4, 255]],
        [[0, 12, 0, 16, ["ramp", 0, 1]]]]},

    // Three 16-bit slices, for `sum16BitHistograms` (`:244`) — the path that builds a 65536
    // `long[]`, a 256-bin `histogram` from it, and `histMin`/`histMax` from the **stack's**
    // extremes rather than the slice's.
    stk16: {bits: 16, h: 12, w: 16, slices: [
        [[0, 12, 0, 16, 1000], [0, 12, 8, 16, 1200], [2, 3, 1, 2, 40]],
        [[0, 12, 0, 16, 30000], [0, 12, 8, 16, 30500]],
        [[0, 12, 0, 16, ["ramp", 0, 300]]]]},

    // Three 32-bit slices. `new StackStatistics(imp)` sends 32-bit through
    // `doCalculations` (`:27`, since xMax is 0.0 for anything but 8-bit and RGB), which is a
    // different method from both histogram summers and the only one that reads
    // `Analyzer.getMeasurements()`.
    stk32: {bits: 32, h: 12, w: 16, slices: [
        [[0, 12, 0, 16, ["ramp", 0.5, 0.5]]],
        [[0, 12, 0, 16, ["ramp", -50.25, 1.5]]],
        [[0, 12, 0, 16, 7.25], [4, 5, 4, 5, 900.125]]]}
};

var SPECIMEN_ORDER = ["flat8", "ramp8", "spike8", "bimodal8", "narrow16", "wide16",
                      "f32", "nan32", "rgb", "stk8", "stk16", "stk32"];

// The saturated sweep. `0` takes `getMinAndMax`'s `else threshold = 0` arm (`:182-183`);
// `200` makes the threshold the whole pixel count, so no bin's cumulative count is ever
// greater and both do/while loops run to their guard — `hmin` ends at the top index and
// `hmax` at 0, so `hmax>hmin` is false and the row does nothing; `-1` is the same `else` arm
// as 0 and is reachable through the public method, which does no clamping (the clamp is in
// `showDialog:89-90`, not here).
var SATURATED = [0, 0.35, 1, 5, 20, 50, 99.9, 100, 200, -1];

function fillValue(v) {
    if (v instanceof Array && v[0] === "bits") return Float.intBitsToFloat(v[1] | 0);
    return v;
}

// One slice's pixels, as a JS array of numbers in row-major order.
function slicePixels(s, si) {
    var n = s.w * s.h, i;
    var js = [];
    for (i = 0; i < n; i++) js.push(0);
    var fills = s.slices[si];
    for (var fi = 0; fi < fills.length; fi++) {
        var f = fills[fi], v = f[4], k = 0;
        var ramp = v instanceof Array && v[0] === "ramp";
        for (var y = f[0]; y < f[1]; y++) {
            for (var x = f[2]; x < f[3]; x++) {
                js[y * s.w + x] = ramp ? v[1] + v[2] * k : fillValue(v);
                k++;
            }
        }
    }
    return js;
}

// A fresh processor per row: every door here mutates its argument's pixels or its range.
function makeProcessor(name, si) {
    var s = SPECIMENS[name], js = slicePixels(s, si), n = s.w * s.h, i;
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

// `new ImagePlus(title, stack)` for every specimen, one slice or twelve — so the
// single-plane rows and the stack rows go through the same door and a `getStackSize()` of 1
// is a measured fact rather than a second code path.
function makeImage(name) {
    var s = SPECIMENS[name];
    var stack = new ImageStack(s.w, s.h);
    for (var si = 0; si < s.slices.length; si++)
        stack.addSlice("s" + (si + 1), makeProcessor(name, si));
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

// The pixel bytes, little-endian and in C order — the same bytes numpy's `tobytes()`
// produces. **Every put is a bulk put**: reading `px[i]` in Nashorn converts the element to
// a JS `double` and back, and a float NaN's payload is not guaranteed to survive that round
// trip.
function pixelBytes(ip, bits) {
    var px = ip.getPixels();
    var n = px.length;
    var buf = ByteBuffer.allocate(n * (bits == 8 ? 1 : bits == 16 ? 2 : 4))
                        .order(ByteOrder.LITTLE_ENDIAN);
    if (bits == 8) buf.put(px);
    else if (bits == 16) buf.asShortBuffer().put(px);
    else if (bits == 32) buf.asFloatBuffer().put(px);
    else buf.asIntBuffer().put(px);
    return buf.array();
}

function pixelDigest(ip, bits) {
    return md5OfBytes(pixelBytes(ip, bits));
}

// Every slice of an image, in order, through one digest — the observable for a
// `processStack` row, where each slice was filtered against its own statistics.
function stackDigest(imp, bits) {
    var stack = imp.getStack(), n = stack.size();
    var d = MessageDigest.getInstance("MD5");
    for (var i = 1; i <= n; i++)
        d.update(pixelBytes(stack.getProcessor(i), bits));
    var b = d.digest(), s = "";
    for (var i2 = 0; i2 < b.length; i2++) {
        var v = b[i2] & 0xff;
        s += (v < 16 ? "0" : "") + Integer.toHexString(v);
    }
    return s;
}

// Each slice's display range, so a `processStack` row says *which* slice got which window
// rather than only that some pixel moved.
function sliceRanges(imp) {
    var stack = imp.getStack(), n = stack.size(), out = [];
    for (var i = 1; i <= n; i++) {
        var ip = stack.getProcessor(i);
        out.push(String(ip.getMin()) + "," + String(ip.getMax()));
    }
    return out.join("|");
}

// **`putInt` in a loop and not `asIntBuffer().put(arr)`.** The bulk form is what
// `pixelBytes` above uses and it works there; on a statistics object's `histogram` field it
// wrote **nothing** — the first run of this reference put the MD5 of 1024 zero bytes in
// `hist_md5` for all 546 rows, which is a digest that agrees with itself everywhere and
// with no histogram anywhere. `histNonzero` read the same array correctly in the same run,
// so the array was fine and the overload resolution was not. A per-element `putInt` cannot
// be mis-resolved.
function intBytes(arr) {
    var buf = ByteBuffer.allocate(arr.length * 4).order(ByteOrder.LITTLE_ENDIAN);
    for (var i = 0; i < arr.length; i++) buf.putInt(arr[i] | 0);
    return buf.array();
}

function histDigest(h) {
    return h === null ? "-" : md5OfBytes(intBytes(h));
}

// **`h[i] > 0` and not `h[i] !== 0`.** Nashorn hands back a Java `int` from an `int[]`
// subscript without converting it to a JS number, so strict inequality against the literal
// `0` compares across types and is true for *every* bin — the first run of this reference
// reported `hist_nz` equal to the array length for all 546 rows and a `hist_head` of eight
// empty bins, which is a reading that looks like a histogram and says nothing. A relational
// operator coerces; a strict equality does not.
function histNonzero(h) {
    if (h === null) return "-";
    var n = 0;
    for (var i = 0; i < h.length; i++) if (h[i] > 0) n++;
    return n;
}

// The first eight non-empty bins as `index:count`. A digest says two histograms differ; this
// says where, which is the difference between a failing test and a diagnosable one.
function histHead(h) {
    if (h === null) return "-";
    var out = [];
    for (var i = 0; i < h.length && out.length < 8; i++)
        if (h[i] > 0) out.push(i + ":" + h[i]);
    return out.length ? out.join("|") : "-";
}

// ------------------------------------------------------------------ the table
// `flags` and `roi` are **key** columns — they select the measurement and the survey
// echoes them. `nflag`, `roiafter` and `statics` are results: what a setter left behind,
// what rectangle survived the call, and what the class's own statics say.
var COLUMNS = ["group", "specimen", "in_md5", "w", "h", "bits", "slices", "door", "sat",
               "flags", "roi", "outcome", "out_md5", "stack_md5", "dmin", "dmax", "sranges",
               "pixelcount", "smin", "smax", "mean", "stddev", "mode", "dmode",
               "histmin", "histmax", "binsize", "nbins", "hist_md5", "hist_nz", "hist_head",
               "hist16_md5", "hist16_len", "hist16_nz", "hmin", "hmax",
               "nflag", "roiafter", "statics", "note"];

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

// The base cells every row carries: which specimen, and the digest that says both languages
// built it the same way. `in_md5` is over **slice 1** for a single-plane row and over the
// whole stack for a stack row, which is what `stack_md5` is compared against.
function base(group, name, door) {
    var s = SPECIMENS[name];
    var imp = makeImage(name);
    return {o: {group: group, specimen: name, door: door, w: s.w, h: s.h, bits: s.bits,
                slices: s.slices.length,
                in_md5: s.slices.length > 1 ? stackDigest(imp, s.bits)
                                            : pixelDigest(imp.getProcessor(), s.bits)},
            imp: imp, s: s};
}

// Every statistics field `ContrastEnhancer` reads, plus the four `getRawStatistics` fills in
// unconditionally. Written onto the row so a wrong `binSize` and a wrong scan are two
// different failures rather than one wrong `dmax`.
function statCells(o, st) {
    o.pixelcount = st.pixelCount;
    o.smin = st.min;
    o.smax = st.max;
    o.mean = st.mean;
    o.stddev = st.stdDev;
    o.mode = st.mode;
    o.dmode = st.dmode;
    o.histmin = st.histMin;
    o.histmax = st.histMax;
    o.binsize = st.binSize;
    o.nbins = st.nBins;
    o.hist_md5 = histDigest(st.histogram);
    o.hist_nz = histNonzero(st.histogram);
    o.hist_head = histHead(st.histogram);
    o.hist16_md5 = histDigest(st.histogram16);
    o.hist16_len = st.histogram16 === null ? "-" : st.histogram16.length;
    o.hist16_nz = histNonzero(st.histogram16);
}

// ------------------------------------------------------------------ group: stats
// `ImageStatistics.getStatistics(ip, MIN_MAX, null)` — the exact call
// `stretchHistogram:112`/`:119` makes, on every specimen and on three rectangles. The
// rectangles are not decoration: `ShortStatistics` picks `getHistogram2()` on a roi below
// 250000 pixels and `FloatStatistics` scans only the roi box, so the roi changes `nBins`,
// `binSize` and the array length as well as the counts.
step("stats group");
(function () {
    var rois = [null, [4, 3, 8, 6], [0, 0, 1, 1]];
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        for (var ri = 0; ri < rois.length; ri++) {
            var b = base("stats", name, "getStatistics");
            var o = b.o, r = rois[ri];
            var ip = b.imp.getProcessor();
            try {
                if (r !== null) {
                    if (r[0] + r[2] > b.s.w || r[1] + r[3] > b.s.h) continue;
                    ip.setRoi(new Rectangle(r[0], r[1], r[2], r[3]));
                    o.roi = r.join(",");
                }
                statCells(o, ImageStatistics.getStatistics(ip, MIN_MAX, null));
                o.outcome = "OK";
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: minmax
// The scan itself, reflected — `getMinAndMax(ip, saturated, stats)` (`:173-206`), which is
// where `saturated/200.0`, the `(int)` truncation and the strict `count>threshold` live. It
// returns the two bin indices and nothing else, so this group grades the scan without the
// binning arithmetic on top of it.
step("minmax group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        for (var si = 0; si < SATURATED.length; si++) {
            var b = base("minmax", name, "getMinAndMax");
            var o = b.o, sat = SATURATED[si];
            o.sat = sat;
            var ip = b.imp.getProcessor();
            try {
                var st = ImageStatistics.getStatistics(ip, MIN_MAX, null);
                statCells(o, st);
                var a = M_GET_MIN_AND_MAX.invoke(new ContrastEnhancer(), ip, sat, st);
                o.hmin = a[0];
                o.hmax = a[1];
                o.outcome = "OK";
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: stretch
// `stretchHistogram(ImagePlus, double)` (`:100-125`) — the row's own door with every dialog
// answer left at its default, so `normalize`, `processStack` and `useStackHistogram` are all
// false and the only observable is the display range. Pixels are recorded too, because a
// transcription that reached for `normalize` when it should not would move them.
step("stretch group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        for (var si = 0; si < SATURATED.length; si++) {
            var b = base("stretch", name, "stretchHistogram");
            var o = b.o, sat = SATURATED[si];
            o.sat = sat;
            try {
                new ContrastEnhancer().stretchHistogram(b.imp, sat);
                var ip = b.imp.getProcessor();
                o.outcome = "OK";
                o.out_md5 = pixelDigest(ip, b.s.bits);
                o.stack_md5 = stackDigest(b.imp, b.s.bits);
                o.dmin = ip.getMin();
                o.dmax = ip.getMax();
                o.sranges = sliceRanges(b.imp);
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: stretch2
// `stretchHistogram(ImageProcessor, double)` (`:127-130`) — the two-argument overload, which
// is the door `RankFilters.setDisplayRange` (`RankFilters.java:845`) uses after a variance or
// a top-hat. It wraps the processor in `new ImagePlus("", ip)` and clears
// `useStackHistogram`, so it can never see a stack even when the processor came out of one.
step("stretch2 group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        var sats = [0.35, 0.5, 5];
        for (var si = 0; si < sats.length; si++) {
            var b = base("stretch2", name, "stretchHistogramIp");
            var o = b.o, sat = sats[si];
            o.sat = sat;
            var ip = b.imp.getProcessor();
            try {
                new ContrastEnhancer().stretchHistogram(ip, sat);
                o.outcome = "OK";
                o.out_md5 = pixelDigest(ip, b.s.bits);
                o.dmin = ip.getMin();
                o.dmax = ip.getMax();
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: normalize
// `setNormalize(true)` and then the same door. Now the **pixels** carry the answer: `:144`
// diverts to `normalize(ip, min, max)`, which builds a `range`-sized table and applies it.
// Three arms in one method — 256 entries for a byte or an RGB, 65536 for a short, and for a
// float `normalizeFloat` **followed by the table anyway**, because `:214-215` has no
// `return` and `FloatProcessor.applyTable` (`FloatProcessor.java:444`) is an empty body.
step("normalize group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        var sats = [0, 0.35, 5, 50];
        for (var si = 0; si < sats.length; si++) {
            var b = base("normalize", name, "stretchHistogram");
            var o = b.o, sat = sats[si];
            o.sat = sat;
            o.flags = "normalize";
            try {
                var ce = new ContrastEnhancer();
                ce.setNormalize(true);
                ce.stretchHistogram(b.imp, sat);
                var ip = b.imp.getProcessor();
                o.outcome = "OK";
                o.out_md5 = pixelDigest(ip, b.s.bits);
                o.stack_md5 = stackDigest(b.imp, b.s.bits);
                o.dmin = ip.getMin();
                o.dmax = ip.getMax();
                o.sranges = sliceRanges(b.imp);
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: normdirect
// `normalize(ip, min, max)` and `normalizeFloat(ip, min, max)` reflected directly, on
// windows chosen to hit each of the table's three arms: `i<=min` (0), `i>=max` (max2) and
// the ramp between. The `min`/`max` are **doubles** compared against an `int` loop counter
// (`:218-220`), so a window at 10.5 clamps at 10 on one side and at 11 on the other, and a
// transcription that rounded first gets both edges wrong by one.
step("normdirect group");
(function () {
    var windows = [[0, 255], [10, 200], [10.5, 200.5], [-5, 300], [100, 100], [200, 10]];
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        for (var wi = 0; wi < windows.length; wi++) {
            var wd = windows[wi];
            var doors = ["normalize"];
            if (SPECIMENS[name].bits == 32) doors.push("normalizeFloat");
            for (var di = 0; di < doors.length; di++) {
                var b = base("normdirect", name, doors[di]);
                var o = b.o;
                o.flags = wd[0] + ".." + wd[1];
                var ip = b.imp.getProcessor();
                try {
                    var ce = new ContrastEnhancer();
                    if (doors[di] === "normalize")
                        M_NORMALIZE.invoke(ce, ip, wd[0], wd[1]);
                    else
                        M_NORMALIZE_FLOAT.invoke(ce, ip, wd[0], wd[1]);
                    o.outcome = "OK";
                    o.out_md5 = pixelDigest(ip, b.s.bits);
                    o.dmin = ip.getMin();
                    o.dmax = ip.getMax();
                } catch (e) {
                    o.outcome = "THREW";
                    o.note = String(e);
                }
                row(o);
            }
        }
    }
})();

// ------------------------------------------------------------------ group: equalize
// `equalize(ImagePlus)` (`:252-288`) and `equalize(ImageProcessor)` (`:300-302`), plus the
// private `equalize(ip, histogram)` with `classicEqualization` forced both ways. The 32-bit
// specimens go through the **ImagePlus** door only in the `classic`/`weighted` reflected
// rows, because `equalize(imp)`'s first statement on a 32-bit image is `IJ.showMessage` and
// this reference opens no window — see the header.
step("equalize group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        var bits = SPECIMENS[name].bits;

        // `equalize(imp)` — skipped for 32-bit, which is the arm that shows a message box.
        if (bits != 32) {
            var b1 = base("equalize", name, "equalizeImp");
            try {
                new ContrastEnhancer().equalize(b1.imp);
                var ip1 = b1.imp.getProcessor();
                b1.o.outcome = "OK";
                b1.o.out_md5 = pixelDigest(ip1, bits);
                b1.o.stack_md5 = stackDigest(b1.imp, bits);
                b1.o.dmin = ip1.getMin();
                b1.o.dmax = ip1.getMax();
                b1.o.sranges = sliceRanges(b1.imp);
            } catch (e) {
                b1.o.outcome = "THREW";
                b1.o.note = String(e);
            }
            row(b1.o);
        }

        // `equalize(ip)` — the public processor door, which takes `ip.getHistogram()`.
        var b2 = base("equalize", name, "equalizeIp");
        var ip2 = b2.imp.getProcessor();
        try {
            new ContrastEnhancer().equalize(ip2);
            b2.o.outcome = "OK";
            b2.o.out_md5 = pixelDigest(ip2, bits);
            b2.o.dmin = ip2.getMin();
            b2.o.dmax = ip2.getMax();
        } catch (e) {
            b2.o.outcome = "THREW";
            b2.o.note = String(e);
        }
        row(b2.o);

        // The private two-argument form, with the alt-key arm forced on and off. ij1 reaches
        // the `classic` arm only from a held alt key (`:257`), so nothing but reflection can
        // measure it — and nothing in PyFiji can reach it at all (`IJ.alt_key_down` is a flat
        // `return False`), which is why it is measured rather than assumed.
        var classics = [false, true];
        for (var ci = 0; ci < classics.length; ci++) {
            var b3 = base("equalize", name, "equalizeHist");
            var ip3 = b3.imp.getProcessor();
            b3.o.flags = classics[ci] ? "classic" : "weighted";
            try {
                var ce3 = new ContrastEnhancer();
                F_CLASSIC.setBoolean(ce3, classics[ci]);
                M_EQUALIZE_HIST.invoke(ce3, ip3, ip3.getHistogram());
                b3.o.outcome = "OK";
                b3.o.out_md5 = pixelDigest(ip3, bits);
                b3.o.dmin = ip3.getMin();
                b3.o.dmax = ip3.getMax();
            } catch (e) {
                b3.o.outcome = "THREW";
                b3.o.note = String(e);
            }
            row(b3.o);
        }
    }
})();

// ------------------------------------------------------------------ group: stackstats
// `new StackStatistics(imp)` (`StackStatistics.java:13-15`), whose one-argument constructor
// picks between three whole methods on the bit depth: `sum8BitHistograms` for 8 and 24,
// `sum16BitHistograms` for 16, and `doCalculations` for 32. All three are measured, and so is
// the `Analyzer` measurement word the third one reads, because a loaded preferences file
// would have changed it.
step("stackstats group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        var b = base("stackstats", name, "StackStatistics");
        try {
            statCells(b.o, new StackStatistics(b.imp));
            b.o.outcome = "OK";
            b.o.flags = "measurements=" + Analyzer.getMeasurements();
        } catch (e) {
            b.o.outcome = "THREW";
            b.o.note = String(e);
        }
        row(b.o);
    }
})();

// ------------------------------------------------------------------ group: stack
// The two stack checkboxes, in all four combinations, on the three stack specimens and on one
// single-plane specimen as the control. Two findings live here: `setProcessStack(true)` also
// sets `normalize` (`:351-354`), which no other setter does; and `stretchHistogram`'s
// `processStack` arm reads `this.stackSize==0?stack.size():this.stackSize` (`:106`), so
// through the public door the field is 0 and the whole stack is walked.
step("stack group");
(function () {
    var names = ["stk8", "stk16", "stk32", "spike8"];
    var combos = [[false, false], [true, false], [false, true], [true, true]];
    for (var i = 0; i < names.length; i++) {
        for (var ci = 0; ci < combos.length; ci++) {
            var b = base("stack", names[i], "stretchHistogram");
            var o = b.o, c = combos[ci];
            o.sat = 0.35;
            o.flags = (c[0] ? "processStack" : "-") + "+" + (c[1] ? "useStackHistogram" : "-");
            try {
                var ce = new ContrastEnhancer();
                if (c[0]) ce.setProcessStack(true);
                if (c[1]) ce.setUseStackHistogram(true);
                // Read back what the setters left, because `setProcessStack` writes two
                // fields and only one of them is in its name (`:351-354`).
                o.nflag = F_NORMALIZE.getBoolean(ce);
                ce.stretchHistogram(b.imp, 0.35);
                var ip = b.imp.getProcessor();
                o.outcome = "OK";
                o.out_md5 = pixelDigest(ip, b.s.bits);
                o.stack_md5 = stackDigest(b.imp, b.s.bits);
                o.dmin = ip.getMin();
                o.dmax = ip.getMax();
                o.sranges = sliceRanges(b.imp);
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
    // And `equalize(imp)` under the same two flags, which walks the stack through a
    // *different* loop (`:265-280`) whose `histogram==null` test means slice 1's histogram is
    // reused for every later slice when `useStackHistogram` is false — a quirk, not a
    // symmetry with `stretchHistogram`.
    var enames = ["stk8", "stk16"];
    for (var ei = 0; ei < enames.length; ei++) {
        for (var cj = 0; cj < combos.length; cj++) {
            var b2 = base("stack", enames[ei], "equalizeImp");
            var o2 = b2.o, c2 = combos[cj];
            o2.flags = (c2[0] ? "processStack" : "-") + "+" +
                       (c2[1] ? "useStackHistogram" : "-");
            try {
                var ce2 = new ContrastEnhancer();
                if (c2[0]) ce2.setProcessStack(true);
                if (c2[1]) ce2.setUseStackHistogram(true);
                ce2.equalize(b2.imp);
                var ip2 = b2.imp.getProcessor();
                o2.outcome = "OK";
                o2.out_md5 = pixelDigest(ip2, b2.s.bits);
                o2.stack_md5 = stackDigest(b2.imp, b2.s.bits);
                o2.dmin = ip2.getMin();
                o2.dmax = ip2.getMax();
                o2.sranges = sliceRanges(b2.imp);
            } catch (e) {
                o2.outcome = "THREW";
                o2.note = String(e);
            }
            row(o2);
        }
    }
})();

// ------------------------------------------------------------------ group: selonly
// `updateSelectionOnly`, forced through reflection because only `showDialog` sets it
// (`:82`) and only for an area roi. It changes three things at once: `:142-143`'s `resetRoi`
// is skipped, `:147-151` snapshots and resets through the mask, and `applyTable` does the
// same (`:229-235`). With a rectangular roi `ip.getMask()` is **null**, so the snapshot and
// the reset are both skipped and the only effect is the roi that survives — which is what
// these rows say.
step("selonly group");
(function () {
    var names = ["spike8", "narrow16", "f32", "rgb"];
    var flags = [[false, false], [true, false], [false, true], [true, true]];
    for (var i = 0; i < names.length; i++) {
        for (var fi = 0; fi < flags.length; fi++) {
            var b = base("selonly", names[i], "stretchHistogram3");
            var o = b.o, f = flags[fi];
            o.sat = 0.35;
            o.roi = "4,3,8,6";
            o.flags = (f[0] ? "updateSelectionOnly" : "-") + "+" +
                      (f[1] ? "normalize" : "-");
            var ip = b.imp.getProcessor();
            try {
                ip.setRoi(new Rectangle(4, 3, 8, 6));
                var st = ImageStatistics.getStatistics(ip, MIN_MAX, null);
                statCells(o, st);
                var ce = new ContrastEnhancer();
                F_UPDATE_SELECTION_ONLY.setBoolean(ce, f[0]);
                F_NORMALIZE.setBoolean(ce, f[1]);
                M_STRETCH3.invoke(ce, ip, 0.35, st);
                o.outcome = "OK";
                o.out_md5 = pixelDigest(ip, b.s.bits);
                o.dmin = ip.getMin();
                o.dmax = ip.getMax();
                var r = ip.getRoi();
                o.roiafter = r.x + "," + r.y + "," + r.width + "," + r.height;
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: statics
// The two class statics and the one constant. `gSaturated`/`gEqualize` are written only by
// `showDialog` (`:94-95`) and read only by it (`:49-50`), so they are the dialog's memory
// between clicks and nothing else touches them; `defaultSaturated` is the 0.35 the field
// initialiser and the dialog both start from. Recorded because a transcription is free to
// invent a different default and nothing else in the tree would notice.
step("statics group");
(function () {
    var o = {group: "statics", specimen: "-", door: "statics", outcome: "OK"};
    var ce = new ContrastEnhancer();
    o.statics = "defaultSaturated=" + F_DEFAULT_SATURATED.getDouble(null) +
                " gSaturated=" + F_G_SATURATED.getDouble(null) +
                " gEqualize=" + F_G_EQUALIZE.getBoolean(null) +
                " saturated=" + F_SATURATED.getDouble(ce) +
                " stackSize=" + F_STACK_SIZE.getInt(ce) +
                " updateSelectionOnly=" + F_UPDATE_SELECTION_ONLY.getBoolean(ce) +
                " classic=" + F_CLASSIC.getBoolean(ce) +
                " processStack=" + F_PROCESS_STACK.getBoolean(ce) +
                " useStackHistogram=" + F_USE_STACK_HISTOGRAM.getBoolean(ce) +
                " equalize=" + F_EQUALIZE.getBoolean(ce);
    row(o);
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
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.propsSizeBefore", PROPS_SIZE_BEFORE);
envRow("prefs.propsSizeAfter", PROPS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("analyzer.measurements", Analyzer.getMeasurements());
envRow("specimens", SPECIMEN_ORDER.length);
envRow("saturated", SATURATED.length);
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
