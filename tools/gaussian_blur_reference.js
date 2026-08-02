// What ij1 1.54p itself makes of `GaussianBlur`, on eight specimens chosen to disagree.
//
// Run:
//   python tools/gaussian_blur_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/gaussian_blur_reference.js
//   python tools/gaussian_blur_survey.py --compare
//
// Writes `docs/wayfinder/gaussian-blur-reference.tsv` and `-env.tsv`, which
// `tests/test_gaussian_blur.py` reads back and compares cell for cell against PyFiji's
// own `gaussian_blur`. Findings in `docs/wayfinder/gaussian-blur.md` (#87).
//
// NOTHING IS OPENED, AND THAT IS THE POINT
// ----------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin/filter` without a Fiji anywhere. #89 then found the sharp edge: resolving
// `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a reference that
// opens a TIFF has loaded this machine's preferences before it measures anything.
//
// `GaussianBlur` reads exactly one preference — `Prefs.getThreads()` at
// `GaussianBlur.java:277` — so that would have decided how many threads every row below
// used, silently. **So no file is opened.** The specimens are built from the same fill
// recipe `tools/gaussian_blur_survey.py` uses, `in_md5` is the join, and the env table
// records `prefs.ijPrefsSize` before and after the whole sweep to say the run stayed
// preference-free rather than to promise it.
//
// The thread count is set explicitly on every row for the same reason, and the `threads`
// group is the control: the same blur at 1, 2, 3 and 8 threads has to come back
// byte-identical, which is what licenses a single-threaded transcription.
//
// TEN GROUPS
// ----------
//   kernel   `makeGaussianKernel(sigma, accuracy, maxRadius)` — the whole of the class's
//            branchy arithmetic lives here: the `maxRadius<50` bump, the `kRadius>maxRadius`
//            clamp, the polynomial edge correction and its `kRadius>3` guard, and the two
//            normalisation arms (a summed kernel, or `sigma*sqrt(2*PI)` when the radius was
//            clamped). Measured directly rather than inferred from a blurred image.
//   dkernel  `makeDownscaleKernel(unitLength)`, private static, by reflection.
//   ukernel  `makeUpscaleKernel(unitLength)`, likewise.
//   sweep    the main table: specimen x sigma x accuracy through the four-argument
//            `blurGaussian(ip, sigmaX, sigmaY, accuracy)`.
//   range    the same, with the display range **set before the call**, which is the one
//            thing that changes what `toFloat` hands the blur and what `setPixels` hands
//            back.
//   door     the five entry points against each other. `ip.blurGaussian(sigma)` is what
//            smFRETanalyzer calls seven times; `run(ip)` is the menu row. #78 claims they
//            compute the same accuracy expression character for character, and this group
//            is what makes that an assertion.
//   roi      a rectangular roi, three shapes, through the door that snapshots and the door
//            that does not. The second is expected to **throw**: `resetOutOfRoi` reads
//            `getSnapshotPixels()` and the menu row leaves the snapshot to
//            `PlugInFilterRunner`.
//   aniso    sigmaX != sigmaY, including a zero in either axis, which skips a whole
//            direction.
//   threads  the control described above.
//   deprec   `blur(ip, radius)`, the pre-1.38r door: `0.4*radius` and a hard-coded 0.01.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before anything else**, because it cannot be read twice in one JVM (#89's
// first rule). `Prefs.threads` is 0 until `getThreads()` caches a value into it, and
// `getThreads()` consults `ijPrefs` — so the order of these three lines is the whole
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

var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var GaussianBlur = Java.type("ij.plugin.filter.GaussianBlur");
var Rectangle = Java.type("java.awt.Rectangle");
var Float = Java.type("java.lang.Float");
var Integer = Java.type("java.lang.Integer");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/gaussian-blur-reference.tsv";
var ENV = REPO + "/docs/wayfinder/gaussian-blur-env.tsv";

// The two private statics. `final static private` is still reachable, and rebuilding
// either kernel in the script would have measured the script.
var DKERNEL = GaussianBlur.class.getDeclaredMethod("makeDownscaleKernel",
                                                   Integer.TYPE);
DKERNEL.setAccessible(true);
var UKERNEL = GaussianBlur.class.getDeclaredMethod("makeUpscaleKernel", Integer.TYPE);
UKERNEL.setAccessible(true);

// The menu row's own state. `run(ImageProcessor)` reads `sigma`, `sigmaScaled` and —
// through `blurGaussian` — `calledAsPlugin`, all private, all set by `showDialog`,
// which needs a `GenericDialog` this script will not build.
function rowInstance(sigma, calledAsPlugin) {
    var gb = new GaussianBlur();
    var k = GaussianBlur.class;
    var f = k.getDeclaredField("sigma"); f.setAccessible(true);
    f.setDouble(gb, sigma);
    f = k.getDeclaredField("sigmaScaled"); f.setAccessible(true);
    f.setBoolean(gb, false);
    f = k.getDeclaredField("calledAsPlugin"); f.setAccessible(true);
    f.setBoolean(gb, calledAsPlugin);
    return gb;
}

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/gaussian_blur_survey.py`'s `SPECIMENS`**, and
// `in_md5` is what says the two agree. A fill is [y0, y1, x0, x1, value]; a value
// written as ["bits", n] is a float32 **bit pattern**, which is the only way to put a
// chosen NaN payload or a negative zero in a specimen and have both languages agree.
var SPECIMENS = {
    plain8: {bits: 8, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]},
    tiny8: {bits: 8, h: 3, w: 5, fills: [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]},
    imp16: {bits: 16, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]},
    f32: {bits: 32, h: 24, w: 16, fills: [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]},
    zero32: {bits: 32, h: 6, w: 8, fills: [[0, 6, 0, 8, 0.0]]},
    nan32: {bits: 32, h: 8, w: 12, fills: [
        [0, 8, 0, 12, 1.0], [3, 4, 4, 5, ["bits", 0x7FC0DEAD]],
        [3, 4, 7, 8, ["bits", 0x7F800000]], [5, 6, 2, 3, ["bits", 0xFF800000]],
        [0, 1, 11, 12, ["bits", 0x80000000]], [6, 8, 8, 12, 4.0]]},
    wide32: {bits: 32, h: 12, w: 16, fills: [
        [0, 12, 0, 16, 1.0], [0, 12, 6, 10, 10000000.0],
        [11, 12, 15, 16, -10000000.0]]},
    rgb: {bits: 24, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]}
};

var SPECIMEN_ORDER = ["plain8", "tiny8", "imp16", "f32", "zero32", "nan32",
                      "wide32", "rgb"];

function fillValue(v) {
    // ["bits", n] is a float32 bit pattern. A plain number is itself.
    if (v instanceof Array) return Float.intBitsToFloat(v[1] | 0);
    return v;
}

// A fresh processor per row: `blurGaussian` mutates its argument's pixel array, and
// `pass`/`nPasses` are instance state on the blur.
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
// produces, so both sides digest the same thing.
//
// **Every put is a bulk put**, and that is not an optimisation. Reading `px[i]` in
// Nashorn converts the element to a JS number, i.e. to a `double`, and back again on
// the way into the buffer; a float NaN's *payload* is not guaranteed to survive that
// round trip. `nan32` carries `0x7fc0dead` precisely to check that the payload comes
// out of a convolution intact, so the instrument must not be the thing that
// canonicalises it. `FloatBuffer.put(float[])` hands the array to Java untouched.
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

function floatDigest(arr) {
    return md5OfBytes(floatBytes(arr).array());
}

function hex8(v) {
    var s = Integer.toHexString(v | 0);
    while (s.length < 8) s = "0" + s;
    return s;
}

// The eight probes, at the coordinates `probe_points` computes from the shape alone.
// Read out of the byte buffer rather than out of the array, for the reason above.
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

// The digest with every NaN rewritten to `0x7fc00000`, and the number of **distinct**
// NaN payloads the output carries.
//
// Both exist because the payload is the one thing about this filter that cannot be
// reproduced: it is whichever operand the JIT put in the destination register, and ij1
// gives different answers at different indices of one line (see `gaussian_blur`'s module
// docstring). So `qnan_md5` is the strongest digest that is a property of the
// *algorithm*, and `payloads` is what lets `--compare` exclude the raw digest from
// exactly the rows where the question arises — a rule rather than a list of row numbers.
function qnanOfBuffer(buf, count) {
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

function qnanOf(ip, bits) {
    if (bits != 32) return {md5: pixelDigest(ip, bits), payloads: 0};
    return qnanOfBuffer(pixelBytes(ip, bits), ip.getPixels().length);
}

function qnanOfFloats(arr) {
    return qnanOfBuffer(floatBytes(arr), arr.length);
}

// A float array as float32 bit patterns, in full up to 20 values and then the first six
// and last three — so a failing row can be read without re-running anything, and the
// `lines` group's 16-point arrays are recorded whole. The `kernel` group reaches 414
// values at sigma 100, which is why there is a bound at all.
function headOf(arr) {
    var buf = floatBytes(arr), vals = [];
    for (var i = 0; i < arr.length; i++) vals.push(hex8(buf.getInt(i * 4)));
    if (vals.length <= 20) return vals.join("|");
    return vals.slice(0, 6).join("|") + "|...|" + vals.slice(vals.length - 3).join("|");
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "in_md5", "w", "h", "bits", "range",
               "dmin_before", "dmax_before", "door", "sigma", "sigmay", "accuracy",
               "maxradius", "unit", "roi", "threads", "outcome", "out_md5",
               "qnan_md5", "payloads", "dmin", "dmax", "nan", "probe", "kradius",
               "k0_md5", "k1_md5", "khead", "note"];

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

// The accuracy expression, in the two places ij1 writes it — `GaussianBlur.java:132`
// (the menu row's `run`) and `:164` (the two-argument `blurGaussian` every one of
// smFRETanalyzer's seven calls reaches). #78 says they are the same expression
// character for character; recorded here as one function so a row can assert it.
function accuracyFor(ip) {
    return (ip instanceof ByteProcessor || ip instanceof ColorProcessor)
        ? 0.002 : 0.0002;
}

var SIGMAS = [0, 0.1, 0.5, 1, 2, 4, 8.5, 8.6, 10, 25, 100];
var ACCURACIES = [0.02, 0.01, 0.002, 0.0002];
var MAXRADII = [5, 50, 64, 1000];

// ------------------------------------------------------------------ group: kernel
step("kernel group");
(function () {
    var gb = new GaussianBlur();
    for (var si = 0; si < SIGMAS.length; si++) {
        for (var ai = 0; ai < ACCURACIES.length; ai++) {
            for (var mi = 0; mi < MAXRADII.length; mi++) {
                var sigma = SIGMAS[si], acc = ACCURACIES[ai], mr = MAXRADII[mi];
                var o = {group: "kernel", door: "makeGaussianKernel", sigma: sigma,
                         accuracy: acc, maxradius: mr};
                try {
                    var k = gb.makeGaussianKernel(sigma, acc, mr);
                    o.outcome = "OK";
                    o.kradius = k[0].length;
                    o.k0_md5 = floatDigest(k[0]);
                    o.k1_md5 = floatDigest(k[1]);
                    o.khead = headOf(k[0]);
                } catch (e) {
                    o.outcome = "THREW";
                    o.note = String(e);
                }
                row(o);
            }
        }
    }
})();

// ------------------------------------------- groups: dkernel, ukernel
step("downscale/upscale kernel groups");
(function () {
    for (var u = 1; u <= 8; u++) {
        var pairs = [["dkernel", DKERNEL], ["ukernel", UKERNEL]];
        for (var pi = 0; pi < pairs.length; pi++) {
            var o = {group: pairs[pi][0], door: pairs[pi][0], unit: u};
            try {
                // `Method.invoke` takes `Object...`, so a JS number arrives as a
                // `Double` and an `int` parameter rejects it — `argument type
                // mismatch`, which is what the first run of this group recorded.
                var k = pairs[pi][1].invoke(null, Integer.valueOf(u));
                o.outcome = "OK";
                o.kradius = k.length;
                o.k0_md5 = floatDigest(k);
                o.khead = headOf(k);
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// One measurement of a blur. `call` receives the processor and does whatever the door
// does; everything after it is read off the same processor.
function measure(base, name, call, opts) {
    var s = SPECIMENS[name];
    var ip = makeProcessor(name);
    var o = {};
    for (var k in base) o[k] = base[k];
    o.specimen = name;
    o.w = s.w;
    o.h = s.h;
    o.bits = s.bits;
    o.in_md5 = pixelDigest(ip, s.bits);
    o.range = "unset";
    if (opts && opts.range) {
        ip.setMinAndMax(opts.range[0], opts.range[1]);
        o.range = "fixed";
        o.dmin_before = opts.range[0];
        o.dmax_before = opts.range[1];
    }
    if (opts && opts.roi) {
        ip.setRoi(new Rectangle(opts.roi[0], opts.roi[1], opts.roi[2], opts.roi[3]));
        o.roi = opts.roi.join(",");
    }
    if (opts && opts.snapshot) ip.snapshot();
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
    } catch (e) {
        o.outcome = "THREW";
        o.note = String(e);
    }
    row(o);
}

// ------------------------------------------------------------------ group: sweep
step("sweep group");
(function () {
    for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
        var name = SPECIMEN_ORDER[i];
        for (var si = 0; si < SIGMAS.length; si++) {
            for (var ai = 2; ai < ACCURACIES.length; ai++) {   // 0.002 and 0.0002
                var sigma = SIGMAS[si], acc = ACCURACIES[ai];
                measure({group: "sweep", door: "gb.blurGaussian4", sigma: sigma,
                         sigmay: sigma, accuracy: acc}, name,
                        (function (sg, ac) {
                            return function (ip) {
                                new GaussianBlur().blurGaussian(ip, sg, sg, ac);
                            };
                        })(sigma, acc));
            }
        }
        step("  " + name + " done");
    }
})();

// ------------------------------------------------------------------ group: range
// The display range set **before** the call. `toFloat` copies the source's range onto
// the FloatProcessor for 8- and 16-bit and returns `this` for float, so this is the
// one input that decides whether the range that comes back is the pre-blur one or the
// post-blur one.
step("range group");
(function () {
    var cases = [["plain8", [20, 180]], ["imp16", [100, 60000]],
                 ["f32", [-500, 500]], ["zero32", [0, 0]], ["nan32", [0.5, 3]]];
    var sigmas = [1, 4];
    for (var ci = 0; ci < cases.length; ci++)
        for (var si = 0; si < sigmas.length; si++) {
            var sigma = sigmas[si];
            measure({group: "range", door: "gb.blurGaussian4", sigma: sigma,
                     sigmay: sigma, accuracy: 0.0002}, cases[ci][0],
                    (function (sg) {
                        return function (ip) {
                            new GaussianBlur().blurGaussian(ip, sg, sg, 0.0002);
                        };
                    })(sigma),
                    {range: cases[ci][1]});
        }
})();

// ------------------------------------------------------------------ group: door
// The five entry points. Everything the ticket rests on is here: `ip.blurGaussian`
// is the plugin's seven calls, `run` is the menu row, and the four-argument call at
// the accuracy expression's own value is what they are both supposed to reduce to.
step("door group");
(function () {
    var names = ["plain8", "imp16", "f32", "rgb"];
    var sigmas = [1, 4, 10];
    for (var ni = 0; ni < names.length; ni++) {
        var name = names[ni];
        for (var si = 0; si < sigmas.length; si++) {
            var sigma = sigmas[si];
            var acc = accuracyFor(makeProcessor(name));
            var base = {group: "door", sigma: sigma, sigmay: sigma, accuracy: acc};

            measure(mix(base, {door: "ip.blurGaussian",
                               note: "the call smFRETanalyzer makes seven times"}),
                    name, (function (sg) {
                        return function (ip) { ip.blurGaussian(sg); };
                    })(sigma));

            measure(mix(base, {door: "gb.blurGaussian2"}), name,
                    (function (sg) {
                        return function (ip) {
                            new GaussianBlur().blurGaussian(ip, sg);
                        };
                    })(sigma));

            measure(mix(base, {door: "gb.blurGaussian4"}), name,
                    (function (sg, ac) {
                        return function (ip) {
                            new GaussianBlur().blurGaussian(ip, sg, sg, ac);
                        };
                    })(sigma, acc));

            measure(mix(base, {door: "run", note: "the menu row's run(ip)"}), name,
                    (function (sg) {
                        return function (ip) { rowInstance(sg, true).run(ip); };
                    })(sigma));
        }
    }
    // `blurFloat` takes a FloatProcessor, so only the float specimens reach it.
    var floats = ["f32", "zero32", "nan32", "wide32"];
    for (var fi = 0; fi < floats.length; fi++)
        for (var s2 = 0; s2 < sigmas.length; s2++) {
            var sg2 = sigmas[s2];
            measure({group: "door", door: "gb.blurFloat", sigma: sg2, sigmay: sg2,
                     accuracy: 0.0002,
                     note: "no resetOutOfRoi and no setPixels, so no range change"},
                    floats[fi], (function (sg) {
                        return function (ip) {
                            new GaussianBlur().blurFloat(ip, sg, sg, 0.0002);
                        };
                    })(sg2));
        }
})();

function mix(a, b) {
    var o = {};
    for (var k in a) o[k] = a[k];
    for (var k2 in b) o[k2] = b[k2];
    return o;
}

// ------------------------------------------------------------------ group: deprec
step("deprecated door group");
(function () {
    var names = ["plain8", "f32"];
    var radii = [1, 5, 25];
    for (var ni = 0; ni < names.length; ni++)
        for (var ri = 0; ri < radii.length; ri++) {
            var r = radii[ri];
            measure({group: "deprec", door: "gb.blur", sigma: r, sigmay: r,
                     accuracy: 0.01,
                     note: "0.4*radius and a hard-coded 0.01, GaussianBlur.java:148"},
                    names[ni], (function (rr) {
                        return function (ip) { new GaussianBlur().blur(ip, rr); };
                    })(r));
        }
})();

// ------------------------------------------------------------------ group: roi
// Three shapes, two doors. The interior box through `run` is the row that throws:
// `blurGaussian` snapshots only when `!calledAsPlugin` (`:177-178`), so the menu row
// reaches `resetOutOfRoi` with a null snapshot. **A full-height roi is not a roi**
// here — `hasRoi` tests `getRoi().height != getHeight()` and never the width.
step("roi group");
(function () {
    var cases = [{name: "plain8", rois: [[4, 3, 12, 8], [0, 0, 24, 16],
                                         [8, 0, 6, 16]]},
                 {name: "f32", rois: [[3, 4, 8, 12], [0, 0, 16, 24],
                                      [4, 0, 5, 24]]}];
    // **Sigma 10 is here because the mutation pass asked for it.** With only 1 and 4 the
    // roi group never took the downscaling path, and `kRadius = gaussKernel[0].length *
    // reduceBy` (`:260`) is only observable where a roi makes `readFrom`/`readTo` narrower
    // than the line — so dropping the `* reduceBy` changed nothing in 510 rows. #86's rule:
    // widen the reference rather than name the gap.
    var sigmas = [1, 4, 10];
    for (var ci = 0; ci < cases.length; ci++)
        for (var ri = 0; ri < cases[ci].rois.length; ri++)
            for (var si = 0; si < sigmas.length; si++) {
                var roi = cases[ci].rois[ri], sigma = sigmas[si];
                measure({group: "roi", door: "gb.blurGaussian4", sigma: sigma,
                         sigmay: sigma, accuracy: 0.0002,
                         note: "snapshots itself: calledAsPlugin is false"},
                        cases[ci].name, (function (sg) {
                            return function (ip) {
                                new GaussianBlur().blurGaussian(ip, sg, sg, 0.0002);
                            };
                        })(sigma), {roi: roi});

                measure({group: "roi", door: "run", sigma: sigma, sigmay: sigma,
                         accuracy: accuracyFor(makeProcessor(cases[ci].name)),
                         note: "no snapshot: PlugInFilterRunner's job"},
                        cases[ci].name, (function (sg) {
                            return function (ip) { rowInstance(sg, true).run(ip); };
                        })(sigma), {roi: roi});

                measure({group: "roi", door: "run+snapshot", sigma: sigma,
                         sigmay: sigma,
                         accuracy: accuracyFor(makeProcessor(cases[ci].name)),
                         note: "the snapshot PlugInFilterRunner would have taken"},
                        cases[ci].name, (function (sg) {
                            return function (ip) { rowInstance(sg, true).run(ip); };
                        })(sigma), {roi: roi, snapshot: true});
            }

    // **An anisotropic roi, also because the mutation pass asked.** `blurFloat` tells the
    // x pass about `sigmaY` (`:207`) and every earlier roi row had the two sigmas equal, so
    // swapping them for `sigmaX` changed nothing. These four rows are the only place the
    // asymmetry reaches a pixel.
    // **A narrow roi at the FAR edge, on the downscaling path** — third request from the
    // mutation pass, and it took two attempts to place.
    //
    // `kRadius = gaussKernel[0].length * reduceBy` (`:260`) feeds `readFrom` and `readTo`,
    // and at sigma 8.6 the scaled radius is 36 where the unscaled one is 18. A roi at the
    // *near* edge changes only `readTo`, which changes only the tail of the downscale
    // cache — and `upscaleLine`'s four taps never reach the tail, so the pixels come out
    // identical. What separates them is `readFrom`, which needs `writeFrom > 18`: hence a
    // roi starting at x=20 on a 24-wide line, and at y=20 on f32's 24-**high** one, since
    // f32 is only 16 wide and the x pass cannot reach 18 there.
    for (var wi = 0; wi < cases.length; wi++) {
        var narrow = wi === 0 ? [20, 3, 4, 8] : [4, 20, 4, 4];
        measure({group: "roi", door: "gb.blurGaussian4", sigma: 8.6, sigmay: 8.6,
                 accuracy: 0.0002,
                 note: "narrow and downscaled: the only rows where kRadius*reduceBy " +
                       "changes readTo"},
                cases[wi].name, function (ip) {
                    new GaussianBlur().blurGaussian(ip, 8.6, 8.6, 0.0002);
                }, {roi: narrow});
    }

    var pairs = [[1, 6], [6, 1]];
    for (var ni = 0; ni < cases.length; ni++)
        for (var pi = 0; pi < pairs.length; pi++) {
            var sx = pairs[pi][0], sy = pairs[pi][1];
            measure({group: "roi", door: "gb.blurGaussian4", sigma: sx, sigmay: sy,
                     accuracy: 0.0002,
                     note: "extraLines is ceil(5*sigmaY) and this is the only roi row " +
                           "where that differs from ceil(5*sigmaX)"},
                    cases[ni].name, (function (a, b) {
                        return function (ip) {
                            new GaussianBlur().blurGaussian(ip, a, b, 0.0002);
                        };
                    })(sx, sy), {roi: cases[ni].rois[0]});
        }
})();

// ------------------------------------------------------------------ group: aniso
step("anisotropic group");
(function () {
    var pairs = [[1, 4], [4, 1], [0, 4], [4, 0], [0, 0], [10, 1], [25, 0.5]];
    var names = ["plain8", "f32"];
    for (var ni = 0; ni < names.length; ni++)
        for (var pi = 0; pi < pairs.length; pi++) {
            var sx = pairs[pi][0], sy = pairs[pi][1];
            measure({group: "aniso", door: "gb.blurGaussian4", sigma: sx,
                     sigmay: sy, accuracy: 0.0002}, names[ni],
                    (function (a, b) {
                        return function (ip) {
                            new GaussianBlur().blurGaussian(ip, a, b, 0.0002);
                        };
                    })(sx, sy));
        }
})();

// ------------------------------------------------------------------ group: lines
// The three line kernels, called **directly** on one 16-point line each.
//
// Added after the first comparison, and the reason is worth stating: PyFiji agreed with
// ij1 on 503 of 510 rows, and the seven that did not were all `nan32` on the
// *downscaling* path, differing only in which NaN **payload** came out — `ffc00000` (the
// x86 indefinite, from an invalid operation like `inf*0`) where PyFiji propagated
// `7fc0dead`. A whole-image row cannot say which of `downscaleLine`, `convolveLine` and
// `upscaleLine` is responsible, so this group asks each of them on its own.
//
// All three are `final static private`; `convolveLine` too. That is three more private
// methods measured directly rather than through their composition, which is worth having
// whatever the NaN answer turns out to be: each one's arithmetic is now pinned
// independently of the other two.
step("line-kernel group");
(function () {
    var CONVOLVE = GaussianBlur.class.getDeclaredMethod(
        "convolveLine", Java.type("float[]").class, Java.type("float[]").class,
        Java.type("float[][]").class, Integer.TYPE, Integer.TYPE, Integer.TYPE,
        Integer.TYPE, Integer.TYPE, Integer.TYPE);
    CONVOLVE.setAccessible(true);
    var DOWN = GaussianBlur.class.getDeclaredMethod(
        "downscaleLine", Java.type("float[]").class, Java.type("float[]").class,
        Java.type("float[]").class, Integer.TYPE, Integer.TYPE, Integer.TYPE,
        Integer.TYPE, Integer.TYPE, Integer.TYPE);
    DOWN.setAccessible(true);
    var UP = GaussianBlur.class.getDeclaredMethod(
        "upscaleLine", Java.type("float[]").class, Java.type("float[]").class,
        Java.type("float[]").class, Integer.TYPE, Integer.TYPE, Integer.TYPE,
        Integer.TYPE, Integer.TYPE, Integer.TYPE);
    UP.setAccessible(true);

    // **The same four lines as `tools/gaussian_blur_survey.py`'s `LINES`**, joined by
    // `in_md5` exactly as the specimens are. A value written as ["bits", n] is a float32
    // bit pattern.
    var LINES = {
        ramp: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15],
        edge: [0, 0, 0, 0, 0, 0, 0, 0, 100, 100, 100, 100, 100, 100, 100, 100],
        nanline: [1, 2, ["bits", 0x7FC0DEAD], 4, 5, ["bits", 0x7F800000], 7, 8,
                  ["bits", 0xFF800000], 10, ["bits", 0x80000000], 12, 13, 14, 15, 16],
        wideline: [1, 1, 1, 1, 1, 1, 10000000, 10000000, 10000000, 10000000, 1, 1, 1, 1,
                   1, -10000000]
    };
    var LINE_ORDER = ["ramp", "edge", "nanline", "wideline"];
    var LENGTH = 16, REDUCE_BY = 3, UNSCALED0 = -9;
    var NEW_LENGTH = Math.floor((LENGTH + REDUCE_BY - 1) / REDUCE_BY) + 2 * 3;   // 12
    var gb = new GaussianBlur();
    var kern = gb.makeGaussianKernel(2.0, 0.0002, LENGTH);
    var dkern = DKERNEL.invoke(null, Integer.valueOf(REDUCE_BY));
    var ukern = UKERNEL.invoke(null, Integer.valueOf(REDUCE_BY));

    function toFloats(spec) {
        var js = [];
        for (var i = 0; i < spec.length; i++) js.push(fillValue(spec[i]));
        return Java.to(js, "float[]");
    }
    function zeros(n) {
        var js = [];
        for (var i = 0; i < n; i++) js.push(0);
        return Java.to(js, "float[]");
    }
    function lineRow(name, door, inArr, outArr, unitValue) {
        var q = qnanOfFloats(outArr);
        row({group: "lines", specimen: name, door: door, w: LENGTH, h: 1, bits: 32,
             in_md5: floatDigest(inArr), unit: unitValue, outcome: "OK",
             out_md5: floatDigest(outArr), qnan_md5: q.md5, payloads: q.payloads,
             kradius: outArr.length, khead: headOf(outArr),
             note: "the private static, called directly by reflection"});
    }

    for (var li = 0; li < LINE_ORDER.length; li++) {
        var name = LINE_ORDER[li];

        var inp = toFloats(LINES[name]);
        var out = zeros(LENGTH);
        CONVOLVE.invoke(null, inp, out, kern, Integer.valueOf(0),
                        Integer.valueOf(LENGTH), Integer.valueOf(0),
                        Integer.valueOf(LENGTH), Integer.valueOf(0),
                        Integer.valueOf(1));
        lineRow(name, "convolveLine", inp, out, 1);

        var inp2 = toFloats(LINES[name]);
        var cache = zeros(NEW_LENGTH);
        DOWN.invoke(null, inp2, cache, dkern, Integer.valueOf(REDUCE_BY),
                    Integer.valueOf(0), Integer.valueOf(UNSCALED0),
                    Integer.valueOf(LENGTH), Integer.valueOf(1),
                    Integer.valueOf(NEW_LENGTH));
        lineRow(name, "downscaleLine", inp2, cache, REDUCE_BY);

        // Fed the cache the downscale just produced, so the two rows compose into the
        // path `blur1Direction` actually walks.
        var out3 = zeros(LENGTH);
        UP.invoke(null, cache, out3, ukern, Integer.valueOf(REDUCE_BY),
                  Integer.valueOf(0), Integer.valueOf(UNSCALED0), Integer.valueOf(0),
                  Integer.valueOf(LENGTH), Integer.valueOf(1));
        // `in_md5` is the **recipe line**, not the cache — it is the join with the
        // Python side's `build_line`, and `downscaleLine` does not modify its input.
        lineRow(name, "upscaleLine", inp2, out3, REDUCE_BY);
    }
})();

// ------------------------------------------------------------------ group: threads
// The control. `blur1Direction` hands whole lines to `Prefs.getThreads()` workers, and
// the claim a single-threaded transcription rests on is that a line's answer does not
// depend on who computed it. Sampled at four counts so the claim is measured rather
// than argued — `measuring.md`'s "sample a change with a control".
step("threads group");
(function () {
    var counts = [1, 2, 3, 8];
    var names = ["plain8", "f32"];
    var sigmas = [4, 25];
    for (var ni = 0; ni < names.length; ni++)
        for (var si = 0; si < sigmas.length; si++)
            for (var ci = 0; ci < counts.length; ci++) {
                Prefs.setThreads(counts[ci]);
                var sigma = sigmas[si];
                measure({group: "threads", door: "gb.blurGaussian4", sigma: sigma,
                         sigmay: sigma, accuracy: 0.0002}, names[ni],
                        (function (sg) {
                            return function (ip) {
                                new GaussianBlur().blurGaussian(ip, sg, sg, 0.0002);
                            };
                        })(sigma));
            }
    THREADS_FIELD.setInt(null, THREADS_DEFAULT);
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
