// What ij1 1.54p itself makes of `ij.plugin.filter.Shadows` and the `convolve3x3` door
// underneath it, on twelve specimens chosen to disagree.
//
// Run:
//   .venv/Scripts/python.exe tools/shadows_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/shadows_reference.js
//   .venv/Scripts/python.exe tools/shadows_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/shadows-reference.tsv` and `-env.tsv`, which
// `tests/test_shadows.py` reads back and compares cell for cell against PyFiji's own
// `shadows` and `image_processor.convolve3x3`. Findings in
// `docs/wayfinder/shadows-rows.md` ([#433](https://github.com/aseeber/PyFiji/issues/433)).
//
// NOTHING IS OPENED, AND NOTHING PUTS A WINDOW ON THIS DESKTOP
// -----------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin/filter` without a Fiji anywhere, and #89 found the sharp edge: resolving
// `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a reference that
// opens a TIFF has loaded this machine's preferences before it measures anything. **So no
// file is opened** — every specimen is a constructor call — and the env table records
// `ijPrefs` before and after to say the run stayed preference-free rather than promise it.
//
// Two windows were available to this oracle and neither is opened:
//
//   * `Shadows.setup`'s `demo`-on-a-stack guard (`:17`) is `IJ.error`, which is
//     `IJ.showMessage` — and that is `System.out.println` when `IJ.getInstance()` is null
//     (`IJ.java:805`, `:816-817`). With no Fiji behind this JVM it is null, so the arm is
//     **measured** rather than transcribed, through `IJ.getErrorMessage()`
//     (`IJ.java:868-872`), which is the only channel that survives a println. The `ij`
//     env row records that the instance really was absent.
//   * `setup` then ends in `IJ.setupDialog(imp, DOES_ALL+SUPPORTS_MASKING)` (`:20`), whose
//     stack arm is a modal `YesNoCancelDialog`. `measuring.md` §1 makes the fix a
//     precondition rather than a tactic: `Macro.getOptions()` gates on the *thread's name*
//     (`Macro.java:86-95`), so the thread is renamed `Run$_shadows` and an options string
//     is installed before the `setup` group runs. That takes `IJ.java:1262`'s
//     `macroOptions!=null` arm, which returns the flags unchanged — the same arm
//     `tools/command_effects.js` recorded for all 424 of its rows, and the one
//     `docs/wayfinder/the-macro-fork.md` is the account of. The ten arms of `setupDialog`
//     itself belong to `tools/macro_fork_arms.js` and are not re-measured here.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var Shadows = Java.type("ij.plugin.filter.Shadows");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var IJ = Java.type("ij.IJ");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Integer = Java.type("java.lang.Integer");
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
var OUT = REPO + "/docs/wayfinder/shadows-reference.tsv";
var ENV = REPO + "/docs/wayfinder/shadows-env.tsv";

// ------------------------------------------------------------------ ambient state
// **Read before anything else** (#89's first rule): `ij.Prefs.ijPrefs` is empty until
// something loads it, and knowing it stayed empty is the whole claim that this run
// measured ij1 rather than this machine.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[shadows] " + msg); }

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/shadows_survey.py`'s `SPECIMENS`**, and `in_md5` is
// what says the two agree. A fill is [y0, y1, x0, x1, value]; a value written as
// ["bits", n] is a float32 **bit pattern**, kept in the shape both languages share even
// though no specimen here needs one.
var SPECIMENS = {
    plain8: {bits: 8, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]},
    tiny8: {bits: 8, h: 3, w: 5, fills: [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]},
    column8: {bits: 8, h: 6, w: 1, fills: [
        [0, 6, 0, 1, 30], [2, 3, 0, 1, 200], [5, 6, 0, 1, 0]]},
    row8: {bits: 8, h: 1, w: 6, fills: [
        [0, 1, 0, 6, 40], [0, 1, 2, 3, 210], [0, 1, 5, 6, 0]]},
    flat8: {bits: 8, h: 8, w: 8, fills: [
        [0, 8, 0, 8, 77]]},
    imp16: {bits: 16, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]},
    f32: {bits: 32, h: 24, w: 16, fills: [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]},
    rgb: {bits: 24, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]},
    impulse8: {bits: 8, h: 7, w: 7, fills: [[3, 4, 3, 4, 100]]},
    impulse16: {bits: 16, h: 7, w: 7, fills: [[3, 4, 3, 4, 1000]]},
    impulse32: {bits: 32, h: 7, w: 7, fills: [[3, 4, 3, 4, 1.0]]},
    impulseRGB: {bits: 24, h: 7, w: 7, fills: [
        [0, 7, 0, 7, 0xFF204060], [3, 4, 3, 4, 0xFF6432C8]]}
};

var SPECIMEN_ORDER = ["plain8", "tiny8", "column8", "row8", "flat8", "imp16", "f32",
                      "rgb", "impulse8", "impulse16", "impulse32", "impulseRGB"];

// `Shadows.java:60-98`, in the order the class declares the methods; the key is the
// `IJ_Props.txt` argument (`:256-263`) and the method name is the same word.
var DIRECTION_ORDER = ["north", "northeast", "east", "southeast",
                       "south", "southwest", "west", "northwest"];

// Kernels no Shadows row carries — `tools/shadows_survey.py`'s `KERNELS`, and its
// docstring says which branch each one reaches.
var KERNELS = {
    mean9: [1, 1, 1, 1, 1, 1, 1, 1, 1],
    zero: [1, 1, 1, 0, 0, 0, -1, -1, -1],
    negsum: [-1, 0, 0, 0, 0, 0, 0, 0, 0],
    neg4: [-1, -1, 0, -1, -1, 0, 0, 0, 0],
    big: [30, 30, 30, 30, 30, 30, 30, 30, 30]
};
var KERNEL_ORDER = ["mean9", "zero", "negsum", "neg4", "big"];

var ROIS = {
    origin: [0, 0, 6, 5],
    inner: [3, 2, 7, 6],
    corner: [17, 11, 7, 5],
    point: [9, 8, 1, 1]
};
var ROI_ORDER = ["origin", "inner", "corner", "point"];

function fillValue(v) {
    if (v instanceof Array) return Float.intBitsToFloat(v[1] | 0);
    return v;
}

// `Shadows`' eight direction methods, dispatched by name. Written out rather than reached
// as `sh[name](ip)`: the eight are distinct public methods of a Java class, and a switch
// is what makes the reference say which one it called.
function runDirection(sh, name, ip) {
    if (name === "north") { sh.north(ip); return; }             // Shadows.java:60
    if (name === "northeast") { sh.northeast(ip); return; }     // :90
    if (name === "east") { sh.east(ip); return; }               // :70
    if (name === "southeast") { sh.southeast(ip); return; }     // :85
    if (name === "south") { sh.south(ip); return; }             // :65
    if (name === "southwest") { sh.southwest(ip); return; }     // :95
    if (name === "west") { sh.west(ip); return; }               // :75
    if (name === "northwest") { sh.northwest(ip); return; }     // :80
    throw "no such direction: " + name;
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
// to a JS `double` and back, which is a round trip this instrument has no reason to make.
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

// `shadows_survey.probe_points`: the four corners, the four edge midpoints and the
// centre, deduplicated, y outer and x inner.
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

// `x,y=<hex>` per probe point: two digits for 8-bit, four for 16, eight for a float32 bit
// pattern and eight for a packed RGB int. Read out of the same little-endian buffer the
// digest is taken from, so the two cells cannot disagree about what the pixels are.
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

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "door", "arg", "kernel", "roi", "state",
               "w", "h", "bits", "in_md5", "outcome", "out_md5", "value", "probe",
               "note"];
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
// **The throw is caught into a cell** rather than allowed to end the run: a table with one
// hole and an `outcome=THREW` in it is evidence, and a run that died at row 40 is not.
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
        body(ip);
        base.outcome = "OK";
        base.out_md5 = pixelDigest(ip, s.bits);
        base.probe = probe(ip, s.bits);
    } catch (e) {
        base.outcome = "THREW";
        base.out_md5 = "-";
        base.probe = "-";
        base.note = "" + e;
    }
    row(base);
}

// ------------------------------------------------------------------ group: direction
// The eight menu rows, each through the method `Shadows.run` would reach for it
// (`:42-49`), over every specimen. This is the row's whole answer: a `Shadows` instance
// carries no state that a direction method reads, so the method **is** the command.
step("direction group");
for (var di = 0; di < DIRECTION_ORDER.length; di++) {
    var dir = DIRECTION_ORDER[di];
    for (var sj = 0; sj < SPECIMEN_ORDER.length; sj++) {
        (function (d, n) {
            pixelRow({group: "direction", door: "Shadows." + d, arg: d, kernel: d},
                     n, null, function (ip) { runDirection(new Shadows(), d, ip); });
        })(dir, SPECIMEN_ORDER[sj]);
    }
}

// ------------------------------------------------------------------ group: roi
// The same eight methods with a rectangle set, over the two specimens big enough to hold
// all four rectangles. `convolve3x3` reads the roi through four tests — `roiX>0`, `y>0`,
// `y<height-1` and `x<width-1` (`ByteProcessor.java:528-540`) — and `ROIS` partitions
// them. The RGB arm is a **different method** with different bounds
// (`ColorProcessor.java:1105-1189` loops `yMin..yMax` and `xMin..xMax`, the interior,
// where the three grey arms loop the roi itself), so `rgb` is in this group too.
step("roi group");
for (var dk = 0; dk < DIRECTION_ORDER.length; dk++)
    for (var rk = 0; rk < ROI_ORDER.length; rk++) {
        var names = ["plain8", "imp16", "rgb"];
        for (var nk = 0; nk < names.length; nk++)
            (function (d, rn, n) {
                pixelRow({group: "roi", door: "Shadows." + d, arg: d, kernel: d},
                         n, rn, function (ip) { runDirection(new Shadows(), d, ip); });
            })(DIRECTION_ORDER[dk], ROI_ORDER[rk], names[nk]);
    }

// ------------------------------------------------------------------ group: kernels
// `ImageProcessor.convolve3x3` itself (`:2259`, abstract; four overrides), with kernels no
// Shadows row carries. Every Shadows kernel sums to **1**, so on the rows above the
// `if (scale==0) scale = 1` guard and the `(sum + scale/2)/scale` rounding are both dead;
// these five reach them. Four overrides, four different arithmetics — the byte and short
// arms round and clamp, the float arm multiplies by a float32 reciprocal and does neither,
// and the RGB arm divides without a rounding term and writes only the interior.
step("kernels group");
for (var ki = 0; ki < KERNEL_ORDER.length; ki++) {
    var kn = KERNEL_ORDER[ki];
    for (var sk = 0; sk < SPECIMEN_ORDER.length; sk++)
        (function (k, n) {
            pixelRow({group: "kernels", door: "convolve3x3", arg: "-", kernel: k},
                     n, null, function (ip) {
                         ip.convolve3x3(Java.to(KERNELS[k], "int[]"));
                     });
        })(kn, SPECIMEN_ORDER[sk]);
}
// And the same five over one roi, because the roi tests live in `convolve3x3` rather than
// in `Shadows` and a kernel whose scale is not 1 is the only way to see the divide happen
// on a clamped edge pixel.
for (var km = 0; km < KERNEL_ORDER.length; km++)
    (function (k) {
        pixelRow({group: "kernels", door: "convolve3x3", arg: "-", kernel: k},
                 "plain8", "inner", function (ip) {
                     ip.convolve3x3(Java.to(KERNELS[k], "int[]"));
                 });
    })(KERNEL_ORDER[km]);

// ------------------------------------------------------------------ group: setup
// `setup(arg, imp)` (`:13-21`), which is the whole of `Shadows Demo`'s answer: the guard at
// `:16` is the only branch in this class that refuses anything, and it refuses on
// `getStackSize()>1 && arg.equals("demo")` — a **conjunction**, so seven of the nine
// arguments cannot reach it however many slices are in front of them.
//
// The thread is renamed and macro options installed first; the header says why, and the
// `macro.options` env row is what records that this table is the suppressed arm.
step("setup group");
Thread.currentThread().setName("Run$_shadows");
Macro.setOptions(Thread.currentThread(), "shadowsreference=1 ");
(function () {
    var args = DIRECTION_ORDER.concat(["demo", "notadirection"]);
    var states = {"null": 0, n1: 1, n17: 17};
    var stateOrder = ["null", "n1", "n17"];
    for (var ai = 0; ai < args.length; ai++)
        for (var st = 0; st < stateOrder.length; st++) {
            var name = "plain8", s = SPECIMENS[name];
            var arg = args[ai], state = stateOrder[st];
            var base = {group: "setup", specimen: name, door: "setup", arg: arg,
                        kernel: "-", roi: "-", state: state,
                        w: s.w, h: s.h, bits: s.bits, in_md5: IN_MD5[name]};
            try {
                IJ.getErrorMessage();                  // drain, IJ.java:868-872
                var imp = makeImage(name, states[state]);
                base.value = new Shadows().setup(arg, imp);
                base.outcome = "OK";
                var msg = IJ.getErrorMessage();
                base.note = msg === null ? "-" : msg;
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
})();
Macro.setOptions(null);                       // Macro.java:97-103, remove

// ------------------------------------------------------------------ group: demo
// `run(ip)`'s `demo` arm (`:24-41`): twenty iterations of eight directions, each followed
// by `update`, which calls `ip.reset()` (`:56`).
//
// **`reset()` needs a snapshot, and the runner only takes one when the selection is not a
// rectangle** — `PlugInFilterRunner.java:243` snapshots for `SUPPORTS_MASKING` only when
// `ip.getMask()!=null`, and Shadows asks for no `SNAPSHOT` flag. So the same loop has two
// answers: with a snapshot each direction is undone and the image ends where it started;
// without one the 160 convolutions compose. Both are measured, and the `state` column is
// which.
//
// Twenty iterations at `IJ.wait(50)` per update is eight seconds a row, which is the
// price of measuring the loop ij1 wrote rather than a shortened one.
step("demo group (about 16 s of IJ.wait)");
(function () {
    var name = "tiny8", s = SPECIMENS[name];
    var states = ["snapshot", "nosnapshot"];
    for (var i = 0; i < states.length; i++) {
        var base = {group: "demo", specimen: name, door: "run", arg: "demo",
                    kernel: "-", roi: "-", state: states[i],
                    w: s.w, h: s.h, bits: s.bits, in_md5: IN_MD5[name]};
        try {
            var imp = makeImage(name, 1);
            var ip = imp.getProcessor();
            if (states[i] === "snapshot") ip.snapshot();
            var sh = new Shadows();
            sh.setup("demo", imp);
            sh.run(ip);
            base.outcome = "OK";
            base.out_md5 = pixelDigest(ip, s.bits);
            base.probe = probe(ip, s.bits);
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        row(base);
    }
})();

// **The `value` cell of the two demo rows is `-`, and that is a statement rather than an
// omission.** `IJ.showStatus` (`Shadows.java:54`) writes to `ij.getStatusBar()` behind an
// `ij!=null` test, so with no `ImageJ` instance in this JVM the eight-per-iteration status
// line leaves no trace anything here can read: a count in this column would have been the
// script's arithmetic over `iterations = 20` (`:25`) wearing a measurement's clothes.
// The loop's shape is in the pixels instead — 160 composed convolutions of a 3x5 image is
// as specific a digest as this table holds — and `tests/test_shadows.py` pins the 160
// against the source, saying in as many words that it is a reading.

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
envRow("macro.options", "shadowsreference=1 ");
envRow("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("directions", DIRECTION_ORDER.length);
envRow("kernels", KERNEL_ORDER.length);
envRow("rois", ROI_ORDER.length);
envRow("demo.iterations", 20);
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

System.exit(0);
