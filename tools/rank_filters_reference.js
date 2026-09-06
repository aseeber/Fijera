// What ij1 1.54p itself makes of `RankFilters`, on nine specimens chosen to disagree.
//
// Run:
//   .venv/Scripts/python.exe tools/rank_filters_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/rank_filters_reference.js
//   .venv/Scripts/python.exe tools/rank_filters_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/rank-filters-reference.tsv` and `-env.tsv`, which
// `tests/test_rank_filters.py` reads back and compares cell for cell against PyFiji's own
// `rank_filters`. Findings in `docs/wayfinder/rank-filters.md` (#328).
//
// NOTHING IS OPENED, AND TWO ARMS ARE LEFT UNCALLED ON PURPOSE
// -----------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin/filter` without a Fiji anywhere, and #89 found the sharp edge: resolving
// `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a reference that
// opens a TIFF has loaded this machine's preferences before it measures anything.
//
// `RankFilters` reads **two** preferences at field-initialisation time —
// `Prefs.getThreads()` (`:52`) and `Prefs.get("bs.background", true)` (`:35`) — so that
// would have decided how many threads every row below used and which way the top-hat
// sign pointed, silently. **So no file is opened.** The env table records
// `prefs.ijPrefsSize` before and after the whole sweep to say the run stayed
// preference-free rather than to promise it.
//
// Two of the class's arms are **not called here and are transcribed from source
// instead**, because both put a window on this desktop:
//
//   * `showMasks()` (`:919-936`) ends in `new ImagePlus("Masks", stack).show()`.
//   * `setup`'s `nan`-wrong-depth arm (`:95`) and its else arm (`:104`) call `IJ.error`,
//     which is `IJ.showMessage` → `new MessageDialog(...)` when no macro is running.
//
// A reference that opened either would have taken the `desktop` lock, which
// `tools/fiji_locks.py --census` is the authority on and which the unattended loop
// refuses. What they do is short, arithmetic and fully cited; `rank-filters.md` §1 says
// so in as many words rather than leaving the omission to be noticed.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before anything else**, because it cannot be read twice in one JVM (#89's first
// rule). `Prefs.threads` is 0 until `getThreads()` caches a value into it, and
// `getThreads()` consults `ijPrefs` — so the order of these lines is the whole
// measurement.
var THREADS_FIELD = Prefs.class.getDeclaredField("threads");
THREADS_FIELD.setAccessible(true);
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var PROPS_FIELD = Prefs.class.getDeclaredField("props");
PROPS_FIELD.setAccessible(true);

var THREADS_FIELD_INIT = THREADS_FIELD.getInt(null);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var PROPS_SIZE_BEFORE = PROPS_FIELD.get(null).size();
var THREADS_DEFAULT = Prefs.getThreads();
var BS_BACKGROUND = Prefs.get("bs.background", true);

var RankFilters = Java.type("ij.plugin.filter.RankFilters");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var Roi = Java.type("ij.gui.Roi");
var Rectangle = Java.type("java.awt.Rectangle");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var IntArray = Java.type("int[]");
var FloatArray = Java.type("float[]");
var Integer = Java.type("java.lang.Integer");
var Double = Java.type("java.lang.Double");
var Float = Java.type("java.lang.Float");
var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/rank-filters-reference.tsv";
var ENV = REPO + "/docs/wayfinder/rank-filters-env.tsv";

// ------------------------------------------------------------------ reflection
// Four of the five things worth measuring here are not public. Rebuilding any of them in
// the script would have measured the script.
var M_LINE_RADII = RankFilters.class.getDeclaredMethod("makeLineRadii", Double.TYPE);
M_LINE_RADII.setAccessible(true);
var M_CACHE_POINTERS = RankFilters.class.getDeclaredMethod("makeCachePointers",
                                                           IntArray.class, Integer.TYPE);
M_CACHE_POINTERS.setAccessible(true);
var M_KRADIUS = RankFilters.class.getDeclaredMethod("kRadius", IntArray.class);
M_KRADIUS.setAccessible(true);
var M_KHEIGHT = RankFilters.class.getDeclaredMethod("kHeight", IntArray.class);
M_KHEIGHT.setAccessible(true);
var M_KNPOINTS = RankFilters.class.getDeclaredMethod("kNPoints", IntArray.class);
M_KNPOINTS.setAccessible(true);

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/rank_filters_survey.py`'s `SPECIMENS`**, and `in_md5`
// is what says the two agree. A fill is [y0, y1, x0, x1, value]; a value written as
// ["bits", n] is a float32 **bit pattern**, which is the only way to put a chosen NaN
// payload or a negative zero in a specimen and have both languages agree.
//
// `invlut` is a property of the colour model and not of the pixels, so it rides beside
// the fills rather than inside them: `inv8` and a grey-ramp twin have the same `in_md5`
// and different answers from `rank()`.
var SPECIMENS = {
    plain8: {bits: 8, h: 16, w: 24, invlut: false, fills: [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]},
    tiny8: {bits: 8, h: 3, w: 5, invlut: false, fills: [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]},
    flat8: {bits: 8, h: 8, w: 8, invlut: false, fills: [
        [0, 8, 0, 8, 77]]},
    inv8: {bits: 8, h: 12, w: 16, invlut: true, fills: [
        [0, 12, 0, 16, 30], [0, 12, 8, 16, 220], [6, 7, 3, 4, 0],
        [2, 3, 12, 13, 255], [9, 11, 1, 5, 140]]},
    imp16: {bits: 16, h: 16, w: 24, invlut: false, fills: [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]},
    f32: {bits: 32, h: 24, w: 16, invlut: false, fills: [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]},
    wide32: {bits: 32, h: 12, w: 16, invlut: false, fills: [
        [0, 12, 0, 16, 1.0], [0, 12, 6, 10, 10000000.0],
        [11, 12, 15, 16, -10000000.0]]},
    nan32: {bits: 32, h: 8, w: 12, invlut: false, fills: [
        [0, 8, 0, 12, 1.0], [3, 4, 4, 5, ["bits", 0x7FC0DEAD]],
        [3, 4, 7, 8, ["bits", 0x7F800000]], [5, 6, 2, 3, ["bits", 0xFF800000]],
        [0, 1, 11, 12, ["bits", 0x80000000]], [6, 8, 8, 12, 4.0]]},
    rgb: {bits: 24, h: 16, w: 24, invlut: false, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]}
};

var SPECIMEN_ORDER = ["plain8", "tiny8", "flat8", "inv8", "imp16", "f32", "wide32",
                      "nan32", "rgb"];

// `findNthLowestNumber`'s inputs, mirroring `rank_filters_survey.NTH_BUFFERS`.
var NTH_BUFFERS = {
    sorted: [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0],
    reversed: [7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0],
    dups: [5.0, 5.0, 5.0, 1.0, 9.0, 5.0, 5.0],
    two: [3.0, -3.0],
    one: [42.0],
    signs: [-0.0, 0.0, -1.0, 1.0, -1e30, 1e30, 0.5],
    nan: [1.0, ["bits", 0x7FC0DEAD], 3.0, ["bits", 0xFF800000], 5.0]
};
var NTH_ORDER = ["sorted", "reversed", "dups", "two", "one", "signs", "nan"];

function fillValue(v) {
    if (v instanceof Array) return Float.intBitsToFloat(v[1] | 0);
    return v;
}

// The reversed grey ramp `ImageProcessor.invertLut` builds (`:224-247`) — the only colour
// model in this file, and the only thing `isInvertedLut` (`:299-318`) can answer true to.
function invertedColorModel() {
    var r = [], i;
    for (i = 0; i < 256; i++) {
        var v = 255 - i;
        r.push(v > 127 ? v - 256 : v);
    }
    var b = Java.to(r, "byte[]");
    return new IndexColorModel(8, 256, b, b, b);
}

// A fresh processor per row: `rank` mutates its argument's pixel array.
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
        return new ByteProcessor(s.w, s.h, Java.to(js, "byte[]"),
                                 s.invlut ? invertedColorModel() : null);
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
// produces. **Every put is a bulk put**: reading `px[i]` in Nashorn converts the element
// to a JS `double` and back, and a float NaN's payload is not guaranteed to survive that
// round trip. `nan32` carries `0x7fc0dead` precisely to check the payload comes out of a
// median intact, so the instrument must not be the thing that canonicalises it.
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

function floatBytes(arr) {
    var buf = ByteBuffer.allocate(arr.length * 4).order(ByteOrder.LITTLE_ENDIAN);
    buf.asFloatBuffer().put(arr);
    return buf;
}

function hex8(v) {
    var s = Integer.toHexString(v | 0);
    while (s.length < 8) s = "0" + s;
    return s;
}

// A float array as float32 bit patterns, in full up to 20 values and then the first six
// and the last three.
function headOf(arr) {
    var buf = floatBytes(arr), vals = [];
    for (var i = 0; i < arr.length; i++) vals.push(hex8(buf.getInt(i * 4)));
    if (vals.length <= 20) return vals.join("|");
    return vals.slice(0, 6).join("|") + "|...|" + vals.slice(vals.length - 3).join("|");
}

function intsOf(arr) {
    var vals = [];
    for (var i = 0; i < arr.length; i++) vals.push(String(arr[i]));
    return vals.join("|");
}

// The eight probes, at the coordinates `probe_points` computes from the shape alone. Read
// out of the byte buffer rather than out of the array, for `pixelBytes`' reason.
function probeOf(ip, bits, w, h) {
    var pts = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1],
               [Math.floor(w / 2), Math.floor(h / 2)], [1, 1],
               [Math.floor(w / 3), Math.floor(h / 4)],
               [w - 2, Math.floor(h / 2)]];
    var buf = pixelBytes(ip, bits), out = [];
    for (var i = 0; i < pts.length; i++) {
        var p = pts[i][1] * w + pts[i][0];
        if (bits == 8) out.push(String(buf.get(p) & 0xff));
        else if (bits == 16) out.push(String(buf.getShort(p * 2) & 0xffff));
        else out.push(hex8(buf.getInt(p * 4)));
    }
    return out.join("|");
}

function nanCount(ip, bits) {
    if (bits != 32) return 0;
    var buf = pixelBytes(ip, bits), n = 0;
    var px = ip.getPixels();
    for (var i = 0; i < px.length; i++) {
        var w = buf.getInt(i * 4);
        if ((w & 0x7fffffff) > 0x7f800000) n++;
    }
    return n;
}

// The digest with every NaN canonicalised to `0x7fc00000`, and how many distinct payloads
// there were. `gaussian_blur_reference.qnanOfBuffer`'s finding, and it applies here for a
// different reason: `getNaNAwareMedian` picks a survivor by comparison, and which NaN a
// comparison chain leaves behind is the JIT's answer rather than ij1's.
function qnanOf(ip, bits) {
    if (bits != 32) return {md5: pixelDigest(ip, bits), payloads: 0};
    var buf = pixelBytes(ip, bits);
    var px = ip.getPixels(), seen = {}, n = 0;
    for (var i = 0; i < px.length; i++) {
        var w = buf.getInt(i * 4);
        if ((w & 0x7fffffff) > 0x7f800000) {
            var key = hex8(w);
            if (!seen[key]) { seen[key] = true; n++; }
            buf.putInt(i * 4, 0x7fc00000 | 0);
        }
    }
    return {md5: md5OfBytes(buf.array()), payloads: n};
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "in_md5", "w", "h", "bits", "invlut", "door",
               "filter", "radius", "which", "threshold", "light", "dont", "roi",
               "threads", "outcome", "out_md5", "qnan_md5", "payloads", "dmin", "dmax",
               "rmin", "rmax", "nan", "probe", "kradius", "kheight", "npoints", "value",
               "khead", "note"];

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

var FILTERS = {MEAN: 0, MIN: 1, MAX: 2, VARIANCE: 3, MEDIAN: 4, OUTLIERS: 5,
               DESPECKLE: 6, REMOVE_NAN: 7, OPEN: 8, CLOSE: 9, TOP_HAT: 10};

// One measurement of a filtered image. `call` receives the processor and does whatever
// the door does; everything after it is read off the same processor.
//
// `dmin`/`dmax` are read **before** `resetMinAndMax` and `rmin`/`rmax` after, and the two
// are not the same reading: `FloatProcessor`'s constructor scans once (`:106-118`) and
// nothing in `rank` invalidates that cache, so `getMin()` on a filtered float image is
// still reporting the *input's* minimum. `rank-filters.md` §7.
function measure(base, name, call, opts) {
    var s = SPECIMENS[name];
    var ip = makeProcessor(name);
    var o = {};
    for (var k in base) o[k] = base[k];
    o.specimen = name;
    o.w = s.w;
    o.h = s.h;
    o.bits = s.bits;
    o.invlut = s.invlut;
    o.in_md5 = pixelDigest(ip, s.bits);
    if (opts && opts.roi) {
        ip.setRoi(new Rectangle(opts.roi[0], opts.roi[1], opts.roi[2], opts.roi[3]));
        o.roi = opts.roi.join(",");
    }
    o.threads = Prefs.getThreads();
    try {
        call(ip);
        o.outcome = "OK";
        o.out_md5 = pixelDigest(ip, s.bits);
        var q = qnanOf(ip, s.bits);
        o.qnan_md5 = q.md5;
        o.payloads = q.payloads;
        o.dmin = ip.getMin();
        o.dmax = ip.getMax();
        o.nan = nanCount(ip, s.bits);
        o.probe = probeOf(ip, s.bits, s.w, s.h);
        ip.resetMinAndMax();
        o.rmin = ip.getMin();
        o.rmax = ip.getMax();
    } catch (e) {
        o.outcome = "THREW";
        o.note = String(e);
    }
    row(o);
}

// ------------------------------------------------------------------ group: kernel
// `makeLineRadii` (`:866-890`), which is the whole of the class's geometry. The radii
// bracket both back-compatibility snaps — `[1.5,1.75) -> 1.75` and `[2.5,2.85) -> 2.85`
// (`:867-870`) — from below, inside and above, because a transcription that dropped them
// is right everywhere else and wrong on exactly those two intervals.
step("kernel group");
(function () {
    var radii = [0, 0.5, 0.9, 1, 1.4, 1.49, 1.5, 1.6, 1.74, 1.75, 1.9, 2, 2.4, 2.49,
                 2.5, 2.7, 2.84, 2.85, 3, 3.5, 5, 8.5, 10, 25.5];
    for (var i = 0; i < radii.length; i++) {
        var kernel = M_LINE_RADII.invoke(new RankFilters(), radii[i]);
        row({group: "kernel", door: "makeLineRadii", radius: radii[i],
             outcome: "OK", khead: intsOf(kernel),
             kradius: M_KRADIUS.invoke(new RankFilters(), kernel),
             kheight: M_KHEIGHT.invoke(new RankFilters(), kernel),
             npoints: M_KNPOINTS.invoke(new RankFilters(), kernel)});
    }
})();

// ------------------------------------------------------------------ group: cachep
// `makeCachePointers` (`:908-917`) — the kernel turned into flat offsets into the cache
// stripe, and the one place `cacheWidth` enters the arithmetic.
step("cachep group");
(function () {
    var cases = [[1, 8], [2, 16], [2, 5], [3, 30], [5, 44]];
    for (var i = 0; i < cases.length; i++) {
        var kernel = M_LINE_RADII.invoke(new RankFilters(), cases[i][0]);
        row({group: "cachep", door: "makeCachePointers", radius: cases[i][0],
             value: cases[i][1], outcome: "OK",
             khead: intsOf(M_CACHE_POINTERS.invoke(new RankFilters(), kernel,
                                                   cases[i][1]))});
    }
})();

// ------------------------------------------------------------------ group: nth
// `findNthLowestNumber` (`:790-815`), Hoare's find. `public final static`, so it is
// measurable on its own — and it **mutates the buffer**, so the buffer afterwards is
// recorded beside the return. Nothing in ij1 reads that permutation, which is exactly why
// a transcription could get it wrong and never be caught by a median.
step("nth group");
(function () {
    for (var bi = 0; bi < NTH_ORDER.length; bi++) {
        var name = NTH_ORDER[bi], src = NTH_BUFFERS[name];
        for (var n = 0; n < src.length; n++) {
            var js = [];
            for (var i = 0; i < src.length; i++) js.push(fillValue(src[i]));
            var buf = Java.to(js, "float[]");
            var o = {group: "nth", specimen: name, door: "findNthLowestNumber",
                     value: n, outcome: "OK"};
            try {
                var v = RankFilters.findNthLowestNumber(buf, buf.length, n);
                o.probe = hex8(floatBytes(Java.to([v], "float[]")).getInt(0));
                o.khead = headOf(buf);
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: lut
// `isInvertedLut` (`ImageProcessor.java:299-318`) on every specimen. Two of the class's
// three sign decisions are this one boolean (`:255`, `:258`), and a grey ramp and its
// reverse hold the same pixels — so this is measured rather than assumed from the recipe.
step("lut group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i], s = SPECIMENS[name];
        var ip = makeProcessor(name);
        row({group: "lut", specimen: name, door: "isInvertedLut", w: s.w, h: s.h,
             bits: s.bits, invlut: s.invlut, in_md5: pixelDigest(ip, s.bits),
             outcome: "OK", value: ip.isInvertedLut()});
    }
})();

// ------------------------------------------------------------------ group: sweep
// The main table: every specimen through the five filter types a menu row reaches
// directly, at five radii. `rank(ip, radius, filterType)` is the three-argument door
// (`:215-217`), which fills in `whichOutliers=0` and `threshold=50f`.
step("sweep group");
(function () {
    var names = ["MEAN", "MIN", "MAX", "VARIANCE", "MEDIAN"];
    var radii = [0.5, 1, 2, 3, 5];
    for (var si = 0; si < SPECIMEN_ORDER.length; si++)
        for (var fi = 0; fi < names.length; fi++)
            for (var ri = 0; ri < radii.length; ri++) {
                var ft = FILTERS[names[fi]], r = radii[ri];
                measure({group: "sweep", door: "rank3", filter: names[fi], radius: r},
                        SPECIMEN_ORDER[si],
                        (function (rr, tt) {
                            return function (ip) { new RankFilters().rank(ip, rr, tt); };
                        })(r, ft));
            }
})();

// ------------------------------------------------------------------ group: nan
// `REMOVE_NAN` through the same three-argument door, on the three float specimens. The
// only filter type whose output depends on the *input* array as it is being written:
// `values` **is** the pixel array for a float image (`:420`), so `:591`'s
// `Float.isNaN(values[valuesP])` is reading a pixel this line has already replaced.
step("nan group");
(function () {
    var names = ["f32", "wide32", "nan32"];
    var radii = [1, 2, 3];
    for (var si = 0; si < names.length; si++)
        for (var ri = 0; ri < radii.length; ri++) {
            var r = radii[ri];
            measure({group: "nan", door: "rank3", filter: "REMOVE_NAN", radius: r},
                    names[si],
                    (function (rr) {
                        return function (ip) {
                            new RankFilters().rank(ip, rr, FILTERS.REMOVE_NAN);
                        };
                    })(r));
        }
})();

// ------------------------------------------------------------------ group: outliers
// The five-argument door (`:227-229`). `whichOutliers` and `isInvertedLut` are XORed into
// one sign at `:255`, so the two specimens with opposite LUTs and both outlier choices are
// the four corners of that expression.
step("outliers group");
(function () {
    var names = ["plain8", "inv8", "imp16", "f32"];
    var thresholds = [0, 5, 50];
    for (var si = 0; si < names.length; si++)
        for (var wi = 0; wi < 2; wi++)
            for (var ti = 0; ti < thresholds.length; ti++) {
                var th = thresholds[ti], wh = wi;
                measure({group: "outliers", door: "rank5", filter: "OUTLIERS",
                         radius: 2, which: wh, threshold: th}, names[si],
                        (function (w2, t2) {
                            return function (ip) {
                                new RankFilters().rank(ip, 2, FILTERS.OUTLIERS, w2, t2);
                            };
                        })(wh, th));
            }
})();

// ------------------------------------------------------------------ group: multistep
// `OPEN` and `CLOSE` have no `IJ_Props.txt` argument and no menu row — `setup` cannot
// reach them (`:75-106`) — but they are the two-pass machinery `TOP_HAT` runs on, and the
// seven-argument door is public. Measured so that the machinery is pinned separately from
// the subtraction that rides on it.
step("multistep group");
(function () {
    var names = ["plain8", "inv8", "imp16", "f32"];
    var types = ["OPEN", "CLOSE"];
    for (var si = 0; si < names.length; si++)
        for (var ti = 0; ti < types.length; ti++) {
            var ft = FILTERS[types[ti]];
            measure({group: "multistep", door: "rank7", filter: types[ti], radius: 2,
                     which: 0, threshold: 50, light: false, dont: false},
                    names[si],
                    (function (t2) {
                        return function (ip) {
                            new RankFilters().rank(ip, 2, t2, 0, 50, false, false);
                        };
                    })(ft));
        }
})();

// ------------------------------------------------------------------ group: tophat
// Four combinations of `lightBackground` and `dontSubtract` (`:257-261`, `:296-309`) over
// five specimens. `dontSubtract` is a grayscale open or close and leaves the two passes'
// output in place; the other arm subtracts them from the snapshot with an `offset` that is
// `ip.maxValue()` for a non-float image whose sign came out `+1` (`:297-299`).
step("tophat group");
(function () {
    var names = ["plain8", "inv8", "imp16", "f32", "rgb"];
    var radii = [2, 3];
    for (var si = 0; si < names.length; si++)
        for (var li = 0; li < 2; li++)
            for (var di = 0; di < 2; di++)
                for (var ri = 0; ri < radii.length; ri++) {
                    var light = li == 1, dont = di == 1, r = radii[ri];
                    measure({group: "tophat", door: "rank7", filter: "TOP_HAT",
                             radius: r, which: 0, threshold: 50, light: light,
                             dont: dont}, names[si],
                            (function (l2, d2, r2) {
                                return function (ip) {
                                    new RankFilters().rank(ip, r2, FILTERS.TOP_HAT, 0,
                                                           50, l2, d2);
                                };
                            })(light, dont, r));
                }
})();

// ------------------------------------------------------------------ group: roi
// A rectangular roi, through a single-pass filter and through the two-pass one. The second
// is where `resetRoiBoundary` (`:818-834`) runs: the first pass is given a roi grown by
// `(kRadius, kHeight/2)` (`:275-282`) and the grown margin is then put back from the
// snapshot, so an roi that touches an edge and one that does not are different rows.
step("roi group");
(function () {
    var cases = [["plain8", [4, 3, 10, 8]], ["plain8", [0, 0, 6, 5]],
                 ["f32", [2, 6, 9, 11]], ["imp16", [10, 4, 12, 9]]];
    var filters = ["MEAN", "MEDIAN", "MAX"];
    for (var ci = 0; ci < cases.length; ci++) {
        for (var fi = 0; fi < filters.length; fi++) {
            var ft = FILTERS[filters[fi]];
            measure({group: "roi", door: "rank3", filter: filters[fi], radius: 2},
                    cases[ci][0],
                    (function (t2) {
                        return function (ip) { new RankFilters().rank(ip, 2, t2); };
                    })(ft), {roi: cases[ci][1]});
        }
        measure({group: "roi", door: "rank7", filter: "TOP_HAT", radius: 2, which: 0,
                 threshold: 50, light: false, dont: false}, cases[ci][0],
                function (ip) {
                    new RankFilters().rank(ip, 2, FILTERS.TOP_HAT, 0, 50, false, false);
                }, {roi: cases[ci][1]});
    }
})();

// ------------------------------------------------------------------ group: threads
// The control. `doFiltering` runs `Prefs.getThreads()` workers over one shared cache
// (`:319-360`), and the claim a single-threaded transcription rests on is that a line's
// answer does not depend on who computed it. Sampled at four counts, on a specimen taller
// than the largest count and on one shorter than every count but the first — `tiny8` has
// three rows, so `:324`'s `Math.min(roi.height, numThreads)` is the clamp under test.
step("threads group");
(function () {
    var counts = [1, 2, 3, 8];
    var names = ["plain8", "tiny8", "f32"];
    var filters = ["MEAN", "MEDIAN", "MAX"];
    for (var ni = 0; ni < names.length; ni++)
        for (var fi = 0; fi < filters.length; fi++)
            for (var ci = 0; ci < counts.length; ci++) {
                Prefs.setThreads(counts[ci]);
                var ft = FILTERS[filters[fi]];
                measure({group: "threads", door: "rank3", filter: filters[fi],
                         radius: 3}, names[ni],
                        (function (t2) {
                            return function (ip) { new RankFilters().rank(ip, 3, t2); };
                        })(ft));
            }
    THREADS_FIELD.setInt(null, THREADS_DEFAULT);
})();

// ------------------------------------------------------------------ group: flags
// `setup(arg, imp)`'s return (`:73-114`), which is what the `PlugInFilterRunner` acts on.
// Eight of the eleven arms: `masks` and the two `IJ.error` arms are the ones that put a
// window on the screen and are transcribed from source instead (see the header).
//
// `imp` is a 32-bit image for every row, because `nan`'s guard at `:94` is a bit-depth
// test and a wrong-depth image would take the arm this script must not call. The `null`
// rows are the API door, where that guard is skipped entirely.
step("flags group");
(function () {
    var args = ["mean", "min", "max", "variance", "median", "outliers", "despeckle",
                "tophat", "nan"];
    var s = SPECIMENS.f32;
    for (var ai = 0; ai < args.length; ai++) {
        row({group: "flags", specimen: "f32", door: "setup", filter: args[ai],
             value: "null", outcome: "OK",
             npoints: new RankFilters().setup(args[ai], null)});
        var imp = new ImagePlus("s", makeProcessor("f32"));
        row({group: "flags", specimen: "f32", door: "setup", filter: args[ai],
             value: "imp", w: s.w, h: s.h, bits: s.bits, outcome: "OK",
             npoints: new RankFilters().setup(args[ai], imp)});
        // The same arm with a sub-image roi, which is the only way `:107-112` adds
        // `SNAPSHOT` — and it adds it for the multi-step types alone.
        var imp2 = new ImagePlus("s", makeProcessor("f32"));
        imp2.setRoi(new Roi(2, 3, 6, 7));
        row({group: "flags", specimen: "f32", door: "setup", filter: args[ai],
             value: "roi", roi: "2,3,6,7", w: s.w, h: s.h, bits: s.bits, outcome: "OK",
             npoints: new RankFilters().setup(args[ai], imp2)});
    }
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
envRow("threads.fieldInit", THREADS_FIELD_INIT);
envRow("threads.getThreads", THREADS_DEFAULT);
envRow("threads.availableProcessors", Runtime.getRuntime().availableProcessors());
envRow("prefs.bsBackground", BS_BACKGROUND);
envRow("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.propsSizeBefore", PROPS_SIZE_BEFORE);
envRow("prefs.propsSizeAfter", PROPS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("specimens", SPECIMEN_ORDER.length);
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

// **`System.exit` and not a fall off the end**, which is the one thing this oracle needs
// that `gaussian_blur_reference.js` does not. `doFiltering` starts its workers through
// `ij.util.ThreadUtil.start` (`RankFilters.java:352`), which submits to a static
// `ThreadPoolExecutor` (`ThreadUtil.java:113-118`) whose threads are **not daemons** and
// which nothing shuts down. The script therefore finishes, writes both tables and then
// the JVM sits at 459 rows forever waiting on an idle pool — measured: the first run
// wrote its files and had to be killed. Exiting here is what makes `--measure` a command
// that returns.
System.exit(0);
