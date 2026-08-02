// What ij1 1.54p itself makes of `Filters3D`, on nine specimens chosen to disagree.
//
// Run:
//   python tools/filters3d_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/filters3d_reference.js
//   python tools/filters3d_survey.py --compare
//
// Writes `docs/wayfinder/filters3d-reference.tsv` and `-env.tsv`, which
// `tests/test_filters3d.py` reads back and compares cell for cell against PyFiji's own
// `filters3d`. Findings in `docs/wayfinder/filters3d.md` (#88).
//
// NOTHING IS OPENED, AND HERE THE PREFERENCE IS LOAD-BEARING
// ----------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin` and `ij/process` with no Fiji anywhere, and #89's correction explains why
// resolving `ij.io.Opener` would load this machine's `IJ_Prefs.txt` before anything is
// measured.
//
// For #87 the preference in question only chose a thread count. Here it chooses the
// **chunk boundaries**: `Filters3D.java:99-102` reads `Prefs.getThreads()` into `n_cpus`
// and then `dec = ceil(depth/n_cpus)`, and `:108`'s loop runs `k < n_cpus`. So a run that
// had loaded the team's file would have chunked their way. Every row therefore calls
// `Prefs.setThreads` explicitly and records what it set, and the env table records
// `ijPrefs` as empty **before and after** the whole sweep. The `threads` group is the
// control: the same filter at 1, 2, 3, 5, 9 and 24 threads has to come back
// byte-identical, which is what licenses a single-threaded transcription.
//
// `ImageStack.create` is the second reason not to open anything: it goes through
// `IJ.createImage` -> `NewImage.createImage`, and `NewImage` has five static field
// initialisers that are `Prefs.getInt` calls (`NewImage.java:26-30`). Measured: resolving
// all eight classes this script names leaves `Prefs.ijPrefs` at size 0.
//
// EIGHT GROUPS
// ------------
//   kernel   `createKernelEllipsoid(radx, rady, radz)`, private, by reflection. The whole
//            of this filter's shape decision: `vx = ceil(radx)` sizes the box while
//            `1/radx²` decides what is inside it, so a **0.5 radius builds a 3x3x3 box
//            with one cell set** and is the identity. The plugin's own FIXME asks
//            exactly this.
//   stats    `ij.util.ArrayUtil`'s six statistics, on arrays whose `size` is deliberately
//            smaller than their length — which is the state `getNeighborhood` leaves
//            behind at every edge voxel, and which sends `sort()` down its copying
//            branch.
//   voxel    `ImageStack.setVoxel`/`getVoxel` per bit depth over 26 values. The whole of
//            the output coercion: two clamps, a `+0.5` in **double**, a truncating
//            narrowing cast, and a 32-bit arm with no clamp at all.
//   create   `ImageStack.create(w, h, d, bitdepth)`, plus its private `min`/`max` fields
//            by reflection — the two it sets to `Double.MAX_VALUE`/`0.0` for 16- and
//            32-bit and leaves alone otherwise (`ImageStack.java:655-658`).
//   sweep    the main table: specimen x filter x radii through the public static
//            `Filters3D.filter`, which is the call smFRETanalyzer makes.
//   chunk    `StackProcessor.filter3D` directly, with `zmin`/`zmax` outside the stack in
//            both directions so the clipping arms at `:281-284` are measured, and with
//            `MAXLOCAL`, which `Filters3D.filter` cannot reach.
//   threads  the control described above.
//   rgb      the 24-bit arm. `insize` is a column of every stack row because
//            `splitRGB(stack, false)` **deletes every slice of the stack it was given**.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list. And `Method.invoke`
// takes `Object...`, so a JS number arrives as a `Double`: a `float` parameter needs
// `Float.valueOf` and an `int` one `Integer.valueOf`.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before anything else**, because it cannot be read twice in one JVM (#89's
// first rule). `Prefs.threads` is 0 until `getThreads()` caches a value into it, and
// `getThreads()` consults `props`, which is backed by `ijPrefs`.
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

var ImageStack = Java.type("ij.ImageStack");
var Filters3D = Java.type("ij.plugin.Filters3D");
var StackProcessor = Java.type("ij.process.StackProcessor");
var ArrayUtil = Java.type("ij.util.ArrayUtil");
var Float = Java.type("java.lang.Float");
var Double = Java.type("java.lang.Double");
var Integer = Java.type("java.lang.Integer");
var Long = Java.type("java.lang.Long");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/filters3d-reference.tsv";
var ENV = REPO + "/docs/wayfinder/filters3d-env.tsv";

var MEAN = Filters3D.MEAN, MEDIAN = Filters3D.MEDIAN, MIN = Filters3D.MIN,
    MAX = Filters3D.MAX, VAR = Filters3D.VAR, MAXLOCAL = Filters3D.MAXLOCAL;

// `createKernelEllipsoid` and `getNeighborhood` are both private, and rebuilding either
// in the script would have measured the script. The kernel is the one worth reaching:
// it is where every radius decision is made.
var KERNEL = StackProcessor.class.getDeclaredMethod(
    "createKernelEllipsoid", Float.TYPE, Float.TYPE, Float.TYPE);
KERNEL.setAccessible(true);

// `ImageStack.min` and `.max` are private (`ImageStack.java:20-21`) and `create` writes
// them from inside the class, so reflection is the only readable end.
var STACK_MIN = ImageStack.class.getDeclaredField("min"); STACK_MIN.setAccessible(true);
var STACK_MAX = ImageStack.class.getDeclaredField("max"); STACK_MAX.setAccessible(true);

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/filters3d_survey.py`'s `SPECIMENS`**, and `in_md5` is
// what says the two agree. A fill is [z0, z1, y0, y1, x0, x1, value]; a value written as
// ["bits", n] is a float32 **bit pattern**, which is the only way to put a chosen NaN
// payload or a negative zero in a specimen and have both languages agree.
var SPECIMENS = {
    plain8: {bits: 8, d: 6, h: 5, w: 7, fills: [
        [0, 6, 0, 5, 0, 7, 10], [0, 6, 0, 5, 3, 7, 200], [2, 3, 2, 3, 1, 2, 255],
        [0, 1, 0, 5, 0, 7, 40], [5, 6, 0, 5, 0, 7, 250], [1, 4, 3, 5, 4, 6, 255]]},
    thin8: {bits: 8, d: 1, h: 4, w: 5, fills: [
        [0, 1, 0, 4, 0, 5, 20], [0, 1, 1, 2, 1, 2, 250], [0, 1, 0, 4, 3, 4, 90],
        [0, 1, 0, 1, 4, 5, 0]]},
    two8: {bits: 8, d: 2, h: 3, w: 4, fills: [
        [0, 2, 0, 3, 0, 4, 30], [0, 1, 0, 3, 0, 2, 210], [1, 2, 2, 3, 3, 4, 255],
        [1, 2, 0, 1, 0, 1, 0]]},
    imp16: {bits: 16, d: 5, h: 4, w: 6, fills: [
        [0, 5, 0, 4, 0, 6, 65535], [0, 5, 0, 4, 3, 6, 3], [2, 3, 1, 2, 4, 5, 65534],
        [0, 1, 2, 4, 0, 2, 0], [4, 5, 0, 4, 0, 6, 1000]]},
    f32: {bits: 32, d: 6, h: 5, w: 4, fills: [
        [0, 6, 0, 5, 0, 4, -1000.0], [0, 6, 0, 5, 2, 4, 1000000.0],
        [3, 4, 2, 3, 1, 2, 0.25], [0, 1, 0, 1, 0, 1, -0.5],
        [4, 6, 1, 4, 0, 2, 0.1]]},
    nan32: {bits: 32, d: 4, h: 4, w: 5, fills: [
        [0, 4, 0, 4, 0, 5, 1.0], [1, 2, 1, 2, 2, 3, ["bits", 0x7FC0DEAD]],
        [1, 2, 2, 3, 3, 4, ["bits", 0x7F800000]],
        [2, 3, 1, 2, 1, 2, ["bits", 0xFF800000]],
        [0, 1, 0, 1, 0, 1, ["bits", 0x80000000]], [3, 4, 2, 4, 3, 5, 4.0]]},
    wide32: {bits: 32, d: 4, h: 3, w: 5, fills: [
        [0, 4, 0, 3, 0, 5, 10000000.0], [2, 3, 1, 2, 2, 3, 10000001.0]]},
    infs32: {bits: 32, d: 3, h: 3, w: 4, fills: [
        [0, 3, 0, 3, 0, 4, 1.0], [1, 2, 1, 2, 1, 2, ["bits", 0x7F800000]],
        [1, 2, 1, 2, 2, 3, ["bits", 0xFF800000]],
        [1, 2, 0, 1, 1, 2, ["bits", 0x7FC0DEAD]]]},
    deep8: {bits: 8, d: 9, h: 3, w: 3, fills: [
        [0, 9, 0, 3, 0, 3, 50], [0, 1, 0, 3, 0, 3, 0], [1, 2, 0, 3, 0, 3, 20],
        [2, 3, 0, 3, 0, 3, 40], [3, 4, 0, 3, 0, 3, 60], [4, 5, 0, 3, 0, 3, 80],
        [5, 6, 0, 3, 0, 3, 100], [6, 7, 0, 3, 0, 3, 120], [7, 8, 0, 3, 0, 3, 140],
        [8, 9, 0, 3, 0, 3, 255]]},
    rgb: {bits: 24, d: 4, h: 4, w: 5, fills: [
        [0, 4, 0, 4, 0, 5, 0xFF0A14C8], [0, 4, 0, 4, 3, 5, 0xFFC81400],
        [1, 2, 1, 2, 1, 2, 0xFFFFFFFF], [2, 3, 2, 3, 2, 3, 0x00FFFFFF]]}
};

var SPECIMEN_ORDER = ["plain8", "thin8", "two8", "imp16", "f32", "nan32", "wide32",
                      "infs32", "deep8", "rgb"];

function fillValue(v) {
    // ["bits", n] is a float32 bit pattern. A plain number is itself.
    if (v instanceof Array) return Float.intBitsToFloat(v[1] | 0);
    return v;
}

// A fresh stack per row: `filter3D` writes into its output, and the RGB arm **empties its
// input**, so a shared specimen would make the second row of that group measure the
// first row's leftovers.
//
// Built through `ImageStack.create` and `setVoxel` rather than by handing arrays to
// `addSlice`, so that the specimen goes in through the same coercion the filter's output
// comes out through — which is why `in_md5` is a measurement of this script and not only
// of the recipe. Every recipe value is exactly representable at its bit depth, so the
// coercion is the identity on the way in; `two8`'s 255 and `imp16`'s 65535 are the
// values that would show it if it were not.
function makeStack(name) {
    var s = SPECIMENS[name];
    var st = ImageStack.create(s.w, s.h, s.d, s.bits);
    for (var fi = 0; fi < s.fills.length; fi++) {
        var f = s.fills[fi], v = fillValue(f[6]);
        // **`| 0` for RGB, and it is not cosmetic.** `setVoxel`'s 24-bit arm is a bare
        // `(int)value` on a `double`, and a Java narrowing cast **saturates**: an
        // unsigned `0xFF0A14C8` arrives as 4279240904.0 and comes out
        // `Integer.MAX_VALUE`. `| 0` is JS's ToInt32, which is the signed pattern a Java
        // caller would have written. Found by `--compare`'s `in_md5` join, which is the
        // check earning its place on the first run.
        if (s.bits == 24) v = v | 0;
        for (var z = f[0]; z < f[1]; z++)
            for (var y = f[2]; y < f[3]; y++)
                for (var x = f[4]; x < f[5]; x++)
                    st.setVoxel(x, y, z, v);
    }
    return st;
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

// The stack's bytes, little-endian, slice 0 first — the same bytes numpy's `tobytes()`
// produces for a `(depth, height, width)` array, so both sides digest the same thing.
//
// **Every put is a bulk put**, and that is not an optimisation. Reading `px[i]` in
// Nashorn converts the element to a JS number, i.e. to a `double`, and back again on the
// way into the buffer; a float NaN's *payload* is not guaranteed to survive that round
// trip. `nan32` carries `0x7fc0dead` precisely to check what a median or a minimum does
// with a payload, so the instrument must not be the thing that canonicalises it.
// `FloatBuffer.put(float[])` hands the array to Java untouched.
function stackBytes(st) {
    var bits = st.getBitDepth();
    var n = st.getWidth() * st.getHeight();
    var per = bits == 8 ? 1 : bits == 16 ? 2 : 4;
    var buf = ByteBuffer.allocate(n * per * st.size()).order(ByteOrder.LITTLE_ENDIAN);
    for (var z = 1; z <= st.size(); z++) {
        var px = st.getPixels(z);
        if (bits == 8) buf.put(px);
        else if (bits == 16) buf.asShortBuffer().put(px);
        else if (bits == 32) buf.asFloatBuffer().put(px);
        else buf.asIntBuffer().put(px);
        // A view's position is independent of the backing buffer's, so advance the
        // backing buffer by hand after a view write.
        if (bits != 8) buf.position(buf.position() + n * per);
    }
    return buf;
}

function stackDigest(st) {
    return md5OfBytes(stackBytes(st).array());
}

function hex8(v) {
    var s = Integer.toHexString(v | 0);
    while (s.length < 8) s = "0" + s;
    return s;
}

function hex16(v) {
    var s = Long.toHexString(v);
    while (s.length < 16) s = "0" + s;
    return s;
}

// The nine probes, at the coordinates `probe_points` computes from the shape alone.
// Read out of the byte buffer rather than out of the arrays, for the reason above.
function probeOf(st) {
    var w = st.getWidth(), h = st.getHeight(), d = st.size(), bits = st.getBitDepth();
    var pts = [[0, 0, 0], [w - 1, h - 1, 0], [0, 0, d - 1], [w - 1, h - 1, d - 1],
               [Math.floor(w / 2), Math.floor(h / 2), Math.floor(d / 2)],
               [1 % w, 1 % h, 1 % d],
               [Math.floor(w / 3), Math.floor(h / 4), 0],
               [w - 1, 0, Math.floor(d / 2)], [0, h - 1, d - 1]];
    var buf = stackBytes(st), out = [], plane = w * h;
    for (var i = 0; i < pts.length; i++) {
        var p = pts[i], idx = p[2] * plane + p[1] * w + p[0];
        if (bits == 8) out.push(String(buf.get(idx) & 0xff));
        else if (bits == 16) out.push(String(buf.getShort(idx * 2) & 0xffff));
        else out.push(hex8(buf.getInt(idx * 4)));
    }
    return out.join("|");
}

function nanCount(st) {
    if (st.getBitDepth() != 32) return "-";
    var buf = stackBytes(st), n = 0;
    var count = st.getWidth() * st.getHeight() * st.size();
    for (var i = 0; i < count; i++) {
        var b = buf.getInt(i * 4) & 0x7fffffff;
        if (b > 0x7f800000) n++;                   // exponent all ones, mantissa != 0
    }
    return String(n);
}

// The digest with every NaN rewritten to `0x7fc00000`, and the number of **distinct**
// NaN payloads the output carries. #87's instrument; here it says whether a row is
// *copying* a payload (min, max, median) or *minting* one (a `0.0/0.0` or an `inf-inf`
// inside a mean or a variance), which is a property of the algorithm and not of the JIT.
function qnanOf(st) {
    if (st.getBitDepth() != 32) return {md5: stackDigest(st), payloads: 0};
    var buf = stackBytes(st);
    var count = st.getWidth() * st.getHeight() * st.size();
    var seen = {}, n = 0;
    for (var i = 0; i < count; i++) {
        var b = buf.getInt(i * 4);
        if ((b & 0x7fffffff) > 0x7f800000) {
            if (!seen[b]) { seen[b] = true; n++; }
            buf.putInt(i * 4, 0x7fc00000);
        }
    }
    return {md5: md5OfBytes(buf.array()), payloads: n};
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "in_md5", "w", "h", "d", "bits", "door", "filter",
               "radx", "rady", "radz", "threads", "zmin", "zmax", "value", "valuebits",
               "roundtrip", "outcome", "out_md5", "qnan_md5", "payloads", "nan", "probe",
               "outbits", "outdepth", "insize", "range", "klen", "knb", "k_md5",
               "mean", "median", "min", "max", "var", "ismax", "note"];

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

function mix(a, b) {
    var o = {};
    for (var k in a) o[k] = a[k];
    for (var k2 in b) o[k2] = b[k2];
    return o;
}

// **The same list as the survey's `RADII`.** Each triple is here for a reason the
// kernel's shape gives it; the survey's docstring has them one by one.
var RADII = [[0, 0, 0], [0.5, 0.5, 0.5], [1, 1, 1], [1, 1, 30], [2, 2, 2],
             [1.5, 1.5, 0], [2, 1, 0.5], [0, 0, 3], [3, 3, 0]];

var FILTERS = [MEAN, MEDIAN, MIN, MAX, VAR];

// The `stats` group's inputs, `[size, values]`, matching the survey's `STATS`.
var STATS = {
    one: [1, [7.0]],
    pair: [2, [3.0, 4.0]],
    triple: [3, [5.0, 1.0, 9.0]],
    sorted: [5, [1.0, 2.0, 3.0, 4.0, 5.0]],
    reversed: [5, [5.0, 4.0, 3.0, 2.0, 1.0]],
    dupes: [6, [2.0, 2.0, 2.0, 2.0, 2.0, 2.0]],
    tail: [3, [10.0, 20.0, 30.0, 999.0, -999.0]],
    tail4: [4, [4.0, 3.0, 2.0, 1.0, 99.0]],
    negs: [4, [-5.0, -1.0, -9.0, -3.0]],
    wide: [3, [10000000.0, 10000001.0, 10000000.0]],
    nanfirst: [4, [["bits", 0x7FC0DEAD], 1.0, 2.0, 3.0]],
    nanmid: [4, [1.0, ["bits", 0x7FC0DEAD], 2.0, 3.0]],
    infs: [4, [["bits", 0x7F800000], 1.0, ["bits", 0xFF800000], 2.0]],
    zeros: [3, [["bits", 0x80000000], 0.0, ["bits", 0x80000000]]],
    frac: [4, [0.1, 0.2, 0.3, 0.4]]
};

var STATS_ORDER = ["one", "pair", "triple", "sorted", "reversed", "dupes", "tail",
                   "tail4", "negs", "wide", "zeros", "frac", "nanfirst", "nanmid",
                   "infs"];

var IS_MAXIMUM_ARGS = [0.0, 3.0, 10000001.0, Number.POSITIVE_INFINITY];

// A `float[]` built through a `ByteBuffer` rather than by assigning elements, so a NaN
// payload in a `stats` input never crosses into a JS number. Same discipline as
// `stackBytes`.
function statsArray(name) {
    var values = STATS[name][1];
    var buf = ByteBuffer.allocate(values.length * 4).order(ByteOrder.LITTLE_ENDIAN);
    for (var i = 0; i < values.length; i++) {
        var v = values[i];
        if (v instanceof Array) buf.putInt(i * 4, v[1] | 0);
        else buf.putFloat(i * 4, v);
    }
    var arr = [];
    for (var j = 0; j < values.length; j++) arr.push(0);
    var out = Java.to(arr, "float[]");
    buf.asFloatBuffer().get(out);
    return out;
}

function floatDigest(arr) {
    var buf = ByteBuffer.allocate(arr.length * 4).order(ByteOrder.LITTLE_ENDIAN);
    buf.asFloatBuffer().put(arr);
    return md5OfBytes(buf.array());
}

function d64(x) {
    return hex16(Double.doubleToRawLongBits(x));
}

function js(x) {
    // Nashorn's own printing of a double, which is what the survey's `_js` reproduces.
    return String(x);
}

// ------------------------------------------------------------------ group: kernel
// The radii of the sweep, plus a wider fan so the `ceil`-sizes-the-box / `1/r²`-fills-it
// split is measured rather than reasoned about.
step("kernel group");
(function () {
    var extra = [[0.1, 0.1, 0.1], [0.9, 0.9, 0.9], [1, 0, 0], [0, 1, 0], [0, 0, 1],
                 [1.2, 1.2, 1.2], [2.5, 2.5, 2.5], [4, 4, 1], [1, 1, 4],
                 [3, 2, 1], [0.5, 1, 2],
                 // **The two radii the mutation pass asked for.** `radx*radx` is a
                 // *float* multiply (`:227-229`) and the sweep's nine radii all have
                 // float32 squares exact enough that a float64 one would agree, so
                 // without these two that cast is unobservable.
                 //
                 // sqrt(3): the float32 square is a hair below 3, so `1/r2` is a hair
                 // above 1/3 and `dist = 3/3` lands **inside** — 27 cells where a float64
                 // square gives 19.
                 [Math.sqrt(3), Math.sqrt(3), Math.sqrt(3)],
                 // 1e-30: the float32 square **underflows to zero**, so the `r2 != 0`
                 // guard fires on a radius that is not zero and `dist` loses that axis
                 // entirely. `ceil(1e-30)` is 1, so an infinitesimal radius gives a
                 // 3x3x3 kernel with **all 27 cells set** — a wider filter than radius 1.
                 [1e-30, 1e-30, 1e-30]];
    var all = RADII.concat(extra);
    var sp = new StackProcessor(makeStack("thin8"));
    for (var i = 0; i < all.length; i++) {
        var r = all[i];
        var o = {group: "kernel", door: "createKernelEllipsoid",
                 radx: r[0], rady: r[1], radz: r[2]};
        try {
            var ker = KERNEL.invoke(sp, Float.valueOf(r[0]), Float.valueOf(r[1]),
                                    Float.valueOf(r[2]));
            var nb = 0;
            var buf = ByteBuffer.allocate(ker.length * 4).order(ByteOrder.LITTLE_ENDIAN);
            buf.asIntBuffer().put(ker);
            for (var k = 0; k < ker.length; k++) nb += ker[k];
            o.outcome = "OK";
            o.klen = ker.length;
            o.knb = nb;
            o.k_md5 = md5OfBytes(buf.array());
        } catch (e) {
            o.outcome = "THREW";
            o.note = String(e);
        }
        row(o);
    }
})();

// ------------------------------------------------------------------ group: stats
// The six statistics, in the order the survey computes them — `medianSort` **last**,
// because it sorts the array in place and on a `size < length` row it rewrites the head
// and leaves the tail.
step("stats group");
(function () {
    for (var i = 0; i < STATS_ORDER.length; i++) {
        var name = STATS_ORDER[i];
        for (var ai = 0; ai < IS_MAXIMUM_ARGS.length; ai++) {
            var arg = IS_MAXIMUM_ARGS[ai];
            var arr = statsArray(name);
            var o = {group: "stats", specimen: name, door: "ArrayUtil",
                     in_md5: floatDigest(arr), value: js(arg)};
            try {
                var tab = new ArrayUtil(arr);
                tab.setSize(STATS[name][0]);
                o.mean = d64(tab.getMean());
                o.min = d64(tab.getMinimum());
                o.max = d64(tab.getMaximum());
                o["var"] = d64(tab.getVariance());
                o.ismax = tab.isMaximum(arg) ? "true" : "false";
                o.median = d64(tab.medianSort());
                o.outcome = "OK";
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: voxel
// `setVoxel` then `getVoxel`, on a 2x2x1 stack, at every bit depth. This is the whole of
// the output coercion for all six filters, so it is measured on its own rather than only
// through a filtered stack.
//
// `roundtrip` is the instrument's own witness: a NaN value is written into the row as a
// float32 bit pattern, converted to a Java float and then to a JS number on the way into
// `setVoxel`, and this column is `floatToRawIntBits` of that same float. If it differs
// from `valuebits`, the payload was lost by Nashorn rather than by ij1, and the row's
// 32-bit output cell is about the instrument.
step("voxel group");
(function () {
    var VALUES = [0.0, 1.0, 0.4, 0.5, 0.6, 127.5, 128.5, 254.49, 254.5, 255.0, 255.4,
                  255.5, 256.0, 65534.5, 65535.4, 65536.0, -0.4, -0.5, -1.0, -1000.0,
                  10000000.0, 0.1, ["bits", 0x7FC0DEAD], ["bits", 0x7F800000],
                  ["bits", 0xFF800000], ["bits", 0x80000000]];
    var depths = [8, 16, 32, 24];
    for (var vi = 0; vi < VALUES.length; vi++) {
        var raw = VALUES[vi];
        var v = fillValue(raw);
        var o0 = {group: "voxel", door: "setVoxel", w: 2, h: 2, d: 1};
        if (raw instanceof Array) {
            o0.valuebits = hex8(raw[1] | 0);
            o0.roundtrip = hex8(Float.floatToRawIntBits(v));
            o0.value = "-";
        } else {
            o0.value = js(v);
        }
        for (var di = 0; di < depths.length; di++) {
            var bits = depths[di];
            var o = mix(o0, {bits: bits});
            try {
                var st = ImageStack.create(2, 2, 1, bits);
                o.in_md5 = stackDigest(st);
                st.setVoxel(1, 0, 0, v);
                o.outcome = "OK";
                o.out_md5 = stackDigest(st);
                var q = qnanOf(st);
                o.qnan_md5 = q.md5;
                o.payloads = q.payloads;
                o.nan = nanCount(st);
                o.probe = probeOf(st);
                o.outbits = st.getBitDepth();
                o.outdepth = st.size();
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: create
// `ImageStack.create`, and its two private fields. The 16- and 32-bit arms are given
// `min = Double.MAX_VALUE` and `max = 0.0`; the 8- and 24-bit arms keep the field
// initialisers, which are the same `Double.MAX_VALUE` and an unassigned `0.0`.
// So the two are indistinguishable here, and saying that is the measurement.
step("create group");
(function () {
    var shapes = [[4, 3, 2], [1, 1, 1], [5, 4, 7]];
    var depths = [8, 16, 32, 24];
    for (var si = 0; si < shapes.length; si++)
        for (var di = 0; di < depths.length; di++) {
            var s = shapes[si], bits = depths[di];
            var o = {group: "create", door: "ImageStack.create",
                     w: s[0], h: s[1], d: s[2], bits: bits};
            try {
                var st = ImageStack.create(s[0], s[1], s[2], bits);
                o.in_md5 = "-";
                o.outcome = "OK";
                o.out_md5 = stackDigest(st);
                var q = qnanOf(st);
                o.qnan_md5 = q.md5;
                o.payloads = q.payloads;
                o.nan = nanCount(st);
                o.probe = probeOf(st);
                o.outbits = st.getBitDepth();
                o.outdepth = st.size();
                o.insize = st.size();
                o.range = js(STACK_MIN.getDouble(st)) + "/" + js(STACK_MAX.getDouble(st));
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
})();

// One measurement of a filtered stack. `call` receives the input stack and returns the
// output stack (or null); everything after it is read off both.
function measure(base, name, threads, call) {
    var s = SPECIMENS[name];
    var st = makeStack(name);
    var o = mix(base, {specimen: name, w: s.w, h: s.h, d: s.d, bits: s.bits,
                       in_md5: stackDigest(st), threads: threads});
    Prefs.setThreads(threads);
    try {
        var out = call(st);
        // `insize` **after** the call, because `splitRGB(stack, false)` deletes every
        // slice of the stack it was given. Recorded on every row and not only on the RGB
        // ones, so the difference is a measurement rather than an expectation.
        o.insize = st.size();
        if (out === null) {
            // `Filters3D.filter` at MAXLOCAL: the `if` at `:90` lists five filters and
            // `res` is never assigned.
            o.outcome = "NULL";
        } else {
            o.outcome = "OK";
            o.out_md5 = stackDigest(out);
            var q = qnanOf(out);
            o.qnan_md5 = q.md5;
            o.payloads = q.payloads;
            o.nan = nanCount(out);
            o.probe = probeOf(out);
            o.outbits = out.getBitDepth();
            o.outdepth = out.size();
        }
    } catch (e) {
        o.outcome = "THREW";
        o.note = String(e);
    }
    row(o);
}

// ------------------------------------------------------------------ group: sweep
// The main table, through the public static `Filters3D.filter(stack, filter, vx, vy, vz)`
// — **the call smFRETanalyzer makes**, at `MEAN, 1, 1, backgroundAverageNFrames`.
step("sweep group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        if (name === "rgb") continue;               // its own group, for `insize`
        for (var fi = 0; fi < FILTERS.length; fi++)
            for (var ri = 0; ri < RADII.length; ri++) {
                var f = FILTERS[fi], r = RADII[ri];
                measure({group: "sweep", door: "Filters3D.filter", filter: f,
                         radx: r[0], rady: r[1], radz: r[2]}, name, 4,
                        (function (ff, rr) {
                            return function (st) {
                                return Filters3D.filter(st, ff, rr[0], rr[1], rr[2]);
                            };
                        })(f, r));
            }
        step("  " + name + " done");
    }
    // MAXLOCAL through the same door, on three specimens: `filter` returns **null**,
    // which is a row rather than an absence.
    var maxlocal = ["plain8", "f32", "deep8"];
    for (var mi = 0; mi < maxlocal.length; mi++)
        measure({group: "sweep", door: "Filters3D.filter", filter: MAXLOCAL,
                 radx: 1, rady: 1, radz: 1,
                 note: "the if at Filters3D.java:90 lists five filters"},
                maxlocal[mi], 4,
                function (st) { return Filters3D.filter(st, MAXLOCAL, 1, 1, 1); });
})();

// ------------------------------------------------------------------ group: chunk
// `StackProcessor.filter3D` directly, which is what the threads inside `Filters3D.filter`
// call one chunk each. Driving it here reaches three things the public door cannot: the
// `zmin<0` and `zmax>size` clipping at `:281-284`, an empty chunk, and `MAXLOCAL`.
step("chunk group");
(function () {
    var names = ["plain8", "deep8", "f32"];
    var filters = [MEAN, MEDIAN, MAXLOCAL];
    for (var ni = 0; ni < names.length; ni++) {
        var name = names[ni], s = SPECIMENS[name];
        var ranges = [[0, s.d], [0, 1], [1, s.d], [-5, s.d + 5], [2, 2],
                      [s.d, s.d + 3]];
        for (var fi = 0; fi < filters.length; fi++)
            for (var zi = 0; zi < ranges.length; zi++) {
                var f = filters[fi], zr = ranges[zi];
                measure({group: "chunk", door: "filter3D", filter: f,
                         radx: 1, rady: 1, radz: 1, zmin: zr[0], zmax: zr[1]},
                        name, 4,
                        (function (ff, z0, z1, sp) {
                            return function (st) {
                                var out = ImageStack.create(sp.w, sp.h, sp.d,
                                                            ff == VAR ? 32 : sp.bits);
                                new StackProcessor(st).filter3D(out, 1, 1, 1, z0, z1, ff);
                                return out;
                            };
                        })(f, zr[0], zr[1], s));
            }
    }
})();

// ------------------------------------------------------------------ group: threads
// The control. `dec = ceil(depth/n_cpus)` and the loop runs `k < n_cpus`, so the chunk
// boundaries move with the thread count on every one of these specimens — `deep8` at 9
// slices gives `dec` = 9, 5, 3, 2, 1 at 1, 2, 3, 5 and 9 threads. Every row has to come
// back byte-identical to every other row of its case.
step("threads group");
(function () {
    var names = ["deep8", "plain8", "f32"];
    var filters = [MEAN, MEDIAN, VAR];
    var counts = [1, 2, 3, 5, 9, 24];
    for (var ni = 0; ni < names.length; ni++)
        for (var fi = 0; fi < filters.length; fi++)
            for (var ci = 0; ci < counts.length; ci++) {
                var f = filters[fi];
                measure({group: "threads", door: "Filters3D.filter", filter: f,
                         radx: 1, rady: 1, radz: 2}, names[ni], counts[ci],
                        (function (ff) {
                            return function (st) {
                                return Filters3D.filter(st, ff, 1, 1, 2);
                            };
                        })(ff = f));
            }
})();

// ------------------------------------------------------------------ group: rgb
// The 24-bit arm: `filterRGB` splits into three byte stacks, filters each through the
// same `filter`, and merges. Two things it does that a reading would not predict —
// `insize` comes back **0**, because `splitRGB(stack, false)` deletes every slice of its
// argument; and the alpha byte does not survive, because `ColorProcessor.setRGB` writes
// `0xff000000` unconditionally.
step("rgb group");
(function () {
    var radii = [[1, 1, 1], [0, 0, 0], [1, 1, 30], [2, 2, 2]];
    for (var fi = 0; fi < FILTERS.length; fi++)
        for (var ri = 0; ri < radii.length; ri++) {
            var f = FILTERS[fi], r = radii[ri];
            measure({group: "rgb", door: "Filters3D.filter", filter: f,
                     radx: r[0], rady: r[1], radz: r[2]}, "rgb", 4,
                    (function (ff, rr) {
                        return function (st) {
                            return Filters3D.filter(st, ff, rr[0], rr[1], rr[2]);
                        };
                    })(f, r));
        }
})();

// ------------------------------------------------------------------ write
step("writing " + rows.length + " rows");
(function () {
    // UTF-8 explicitly, not `new FileWriter` — `measuring.md` §1's charset rule. And
    // flushed per row, so a throw leaves a partial dump that names what failed rather
    // than a 0-byte file.
    var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT),
                                                     "UTF-8"));
    w.write(COLUMNS.join("\t")); w.newLine(); w.flush();
    for (var i = 0; i < rows.length; i++) { w.write(rows[i]); w.newLine(); w.flush(); }
    w.close();

    var okCount = 0, threw = 0, nullCount = 0;
    for (var j = 0; j < rows.length; j++) {
        var cells = rows[j].split("\t");
        var outcome = cells[COLUMNS.indexOf("outcome")];
        if (outcome === "OK") okCount++;
        else if (outcome === "NULL") nullCount++;
        else threw++;
    }

    var env = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV),
                                                       "UTF-8"));
    function e(k, v) { env.write(k + "\t" + v); env.newLine(); env.flush(); }
    e("key", "value");
    e("jar", "ij-1.54p.jar");
    e("jjs", System.getProperty("java.version"));
    e("threads.fieldInit", THREADS_FIELD_INIT);
    e("threads.getThreads", THREADS_DEFAULT);
    e("threads.availableProcessors", Runtime.getRuntime().availableProcessors());
    e("threads.atEnd", THREADS_FIELD.getInt(null));
    e("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
    e("prefs.ijPrefsSizeAfter", IJPREFS_FIELD.get(null).size());
    e("prefs.propsSizeBefore", PROPS_SIZE_BEFORE);
    e("prefs.propsSizeAfter", PROPS_FIELD.get(null).size());
    e("prefs.loaded", IJPREFS_FIELD.get(null).size() > 0 ? "true" : "false");
    e("specimens", SPECIMEN_ORDER.length);
    e("stats", STATS_ORDER.length);
    e("radii", RADII.length);
    e("rows", rows.length);
    e("rows.ok", okCount);
    e("rows.null", nullCount);
    e("rows.threw", threw);
    env.close();
    print("wrote " + OUT);
    print("wrote " + ENV);
    print(rows.length + " rows: " + okCount + " OK, " + nullCount + " NULL, "
          + threw + " THREW");
})();
