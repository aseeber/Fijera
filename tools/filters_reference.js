// What ij1 1.54p itself makes of `ij.plugin.filter.Filters` — six menu rows across three
// submenus, the five `ImageProcessor` doors underneath them, and the one dialog.
//
// Run:
//   .venv/Scripts/python.exe tools/filters_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/filters_reference.js
//   .venv/Scripts/python.exe tools/filters_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/filters-reference.tsv` and `-env.tsv`, which
// `tests/test_filters.py` reads back and compares cell for cell against PyFiji's own
// `filters`, `image_processor` and the four processor modules. Findings in
// `docs/wayfinder/filters-rows.md` ([#427](https://github.com/aseeber/PyFiji/issues/427)).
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
// **Two dialogs were available to this oracle and neither is shown**, and the second is why
// the macro options are installed for the whole run rather than around one group:
//
//   * `Filters.setup:26` ends in `IJ.setupDialog(imp, DOES_ALL-DOES_8C+SUPPORTS_MASKING)`,
//     whose stack arm is a modal `YesNoCancelDialog` (`IJ.java:1271`).
//   * `Filters.run:74-76` builds a `GenericDialog("Gaussian Noise")` and shows it, on the
//     first slice of every `Add Specified Noise...` click.
//
// `measuring.md` §1 makes the fix a precondition rather than a tactic: `Macro.getOptions()`
// gates on the *thread's name* (`Macro.java:86-95`), so the thread is renamed `Run$_filters`
// and an options string is installed before the first row. `IJ.java:1262`'s
// `macroOptions!=null` arm then returns the flags unchanged and
// `GenericDialog.showDialog:1509-1512` disposes without showing — which is the arm
// `docs/wayfinder/the-macro-fork.md` is the account of and the one all 424 rows of
// `tools/command_effects.js` were recorded on.
//
// **One arm is therefore unreachable and is not measured**: `gd.wasCanceled()` is written
// only by the Cancel button's action listener, so `Filters.java:77-80` — the arm that sets
// `canceled` and stops the rest of a stack — cannot be driven here. It is transcribed from
// source, and `tools/filters_survey.py`'s module docstring says so in as many words.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var Filters = Java.type("ij.plugin.filter.Filters");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var Line = Java.type("ij.gui.Line");
var IJ = Java.type("ij.IJ");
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
var OUT = REPO + "/docs/wayfinder/filters-reference.tsv";
var ENV = REPO + "/docs/wayfinder/filters-env.tsv";

// ------------------------------------------------------------------ ambient state
// **Read before anything else** (#89's first rule): `ij.Prefs.ijPrefs` is empty until
// something loads it, and knowing it stayed empty is the whole claim that this run measured
// ij1 rather than this machine.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[filters] " + msg); }

// ------------------------------------------------------------------ the macro fork
// Installed once, for the whole run — see the header. `MACRO_OPTIONS` is mirrored in
// `tools/filters_survey.py` and **names no key**, so `GenericDialog.getNextNumber`'s macro
// branch falls back to the field's own text and every `noise` row outside the `sd` group
// uses the static as it stands.
var MACRO_OPTIONS = "filtersreference=1 ";
Thread.currentThread().setName("Run$_filters");
Macro.setOptions(Thread.currentThread(), MACRO_OPTIONS);

function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/filters_survey.py`'s `SPECIMENS`**, and `in_md5` is what
// says the two agree. A fill is [y0, y1, x0, x1, value]; a value written as ["bits", n] is
// a float32 **bit pattern**, kept in the shape both languages share even though no specimen
// here needs one.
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
    impulse8: {bits: 8, h: 7, w: 7, fills: [[3, 4, 3, 4, 100]]},
    imp16: {bits: 16, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]},
    column16: {bits: 16, h: 6, w: 1, fills: [
        [0, 6, 0, 1, 900], [2, 3, 0, 1, 40000], [5, 6, 0, 1, 0]]},
    impulse16: {bits: 16, h: 7, w: 7, fills: [[3, 4, 3, 4, 1000]]},
    f32: {bits: 32, h: 24, w: 16, fills: [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]},
    column32: {bits: 32, h: 6, w: 1, fills: [
        [0, 6, 0, 1, -2.5], [2, 3, 0, 1, 1000.0], [5, 6, 0, 1, 0.0]]},
    impulse32: {bits: 32, h: 7, w: 7, fills: [[3, 4, 3, 4, 1.0]]},
    rgb: {bits: 24, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]},
    columnRGB: {bits: 24, h: 6, w: 1, fills: [
        [0, 6, 0, 1, 0xFF204060], [2, 3, 0, 1, 0xFFC0A080], [5, 6, 0, 1, 0xFF000000]]},
    alphaRGB: {bits: 24, h: 7, w: 7, fills: [
        [0, 7, 0, 7, 0xFF204060], [3, 4, 3, 4, 0x006432C8], [0, 1, 6, 7, 0x80FFFFFF]]}
};

var SPECIMEN_ORDER = ["plain8", "tiny8", "column8", "row8", "flat8", "impulse8",
                      "imp16", "column16", "impulse16",
                      "f32", "column32", "impulse32",
                      "rgb", "columnRGB", "alphaRGB"];

// `Filters.java:35`, `:43`, `:50`, `:57`, `:64`, `:69` — the class's own dispatch order.
var ARGUMENTS = ["invert", "smooth", "sharpen", "edge", "add", "noise"];
var UNKNOWN_ARGUMENT = "notanarg";

// The five `ImageProcessor` methods the six rows reach, driven without `Filters` in front.
var DOORS = ["invert", "smooth", "sharpen", "findEdges", "noise"];

var ROIS = {
    origin: [0, 0, 6, 5],
    inner: [3, 2, 7, 6],
    corner: [9, 11, 7, 5],
    point: [9, 8, 1, 1]
};
var ROI_ORDER = ["origin", "inner", "corner", "point"];
var ROI_SPECIMENS = ["plain8", "imp16", "f32", "rgb"];

var STATE_SLICES = {"null": 0, n1: 1, n17: 17};
var STATE_ORDER = ["null", "n1", "n17"];

var SD_STATES = ["40", "0", "none"];
var INVERT_STATES = ["false/0/-", "true/0/-", "true/12/-", "true/8/-",
                     "false/0/100-40000", "true/0/100-40000"];
var INVERT_SPECIMENS = ["imp16", "impulse16", "f32", "impulse32"];
var STACK_SPECIMENS = ["impulse16", "impulse8"];
var STACK_STATES = ["1", "2", "3"];
var STACK_WINDOW = [100.0, 40000.0];
var STACK_SLICES = 3;

// `tools/filters_survey.py`'s `RANDOM_SEED`. Armed before **every** row that draws a
// gaussian, because `ImageProcessor.seed` is one-shot (`ByteProcessor.java:877`) — so a row
// that did not arm it would be measuring everything that ran before it.
var RANDOM_SEED = 1234;

var ADD_NOISE_SD = 25.0;                                     // Filters.java:65, the literal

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

// One `double` as its sixteen-hex-digit IEEE bit pattern — `filters_survey.hex64`. Printing
// a Java `double` through Nashorn gives a JavaScript number, which is a different string for
// the same bits; `measuring.md` §1.
function hex64(d) {
    var s = Long.toHexString(Double.doubleToLongBits(d));
    while (s.length < 16) s = "0" + s;
    return s;
}

// `filters_survey._range_cell`: `getMin()`/`getMax()` as two bit patterns. The scan-when-
// unset rule is per pixel type and is the reason this is read off the processor rather than
// computed from the pixels.
function rangeCell(ip) {
    return hex64(ip.getMin()) + "/" + hex64(ip.getMax());
}

// `filters_survey.probe_points`: the four corners, the four edge midpoints and the centre,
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

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "door", "arg", "state", "roi",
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
        base.range = rangeCell(ip);
        base.probe = probe(ip, s.bits);
    } catch (e) {
        base.outcome = "THREW";
        base.out_md5 = "-";
        base.range = "-";
        base.probe = "-";
        base.note = "" + e;
    }
    row(base);
}

// `Filters` through its own two public methods, which is what a click does. `imp` is built
// per row because `setup` stores it and the `invert` arm reads three things off it.
function runFilter(arg, name, ip, imp) {
    var f = new Filters();
    f.setup(arg, imp);
    ImageProcessor.setRandomSeed(RANDOM_SEED);               // :2948, one-shot
    f.run(ip);
}

// ------------------------------------------------------------------ group: row
// The six menu rows plus a seventh argument that names nothing, over every specimen. This is
// the whole of what a click does when the runner hands the filter one plane and no
// selection.
step("row group");
(function () {
    var args = ARGUMENTS.concat([UNKNOWN_ARGUMENT]);
    for (var ai = 0; ai < args.length; ai++)
        for (var sj = 0; sj < SPECIMEN_ORDER.length; sj++)
            (function (a, n) {
                pixelRow({group: "row", door: "Filters.run", arg: a, state: "-"},
                         n, null, function (ip) {
                             runFilter(a, n, ip, makeImage(n, 1));
                         });
            })(args[ai], SPECIMEN_ORDER[sj]);
})();

// ------------------------------------------------------------------ group: roi
// The same seven arguments with a rectangle set on the processor, which is what
// `PlugInFilterRunner` does for a selection. Four rectangles against the four `filter` edge
// guards and the `convolve3x3` window's four pointer tests, over one specimen of each type —
// because what a rectangle *means* is decided by the override and not by the row.
step("roi group");
(function () {
    var args = ARGUMENTS.concat([UNKNOWN_ARGUMENT]);
    for (var ai = 0; ai < args.length; ai++)
        for (var ri = 0; ri < ROI_ORDER.length; ri++)
            for (var sj = 0; sj < ROI_SPECIMENS.length; sj++)
                (function (a, rn, n) {
                    pixelRow({group: "roi", door: "Filters.run", arg: a, state: "-"},
                             n, rn, function (ip) {
                                 runFilter(a, n, ip, makeImage(n, 1));
                             });
                })(args[ai], ROI_ORDER[ri], ROI_SPECIMENS[sj]);
})();

// ------------------------------------------------------------------ group: noroi
// `setup:22-24`'s `noRoi` flag, which is the one piece of state `setup` computes: a
// selection that is not an area makes `run:32-33` call `ip.resetRoi()` and filter the whole
// image. Driven with a rectangle *also* set on the processor, so the row that answers is the
// one where the rectangle was thrown away.
step("noroi group");
(function () {
    var args = ARGUMENTS.concat([UNKNOWN_ARGUMENT]);
    for (var ai = 0; ai < args.length; ai++)
        for (var sj = 0; sj < ROI_SPECIMENS.length; sj++)
            (function (a, n) {
                pixelRow({group: "noroi", door: "Filters.run", arg: a, state: "-"},
                         n, "inner", function (ip) {
                             var imp = makeImage(n, 1);
                             imp.setRoi(new Line(2, 3, 9, 7));   // isArea() == false
                             runFilter(a, n, ip, imp);
                         });
            })(args[ai], ROI_SPECIMENS[sj]);
})();

// ------------------------------------------------------------------ group: door
// The five `ImageProcessor` methods with no `Filters` in front of them. Each is abstract or
// overridden four ways, so this is where the type divergences live — the `width>1` guards,
// the four border rules, the four roundings — separated from the four things the class
// itself adds.
step("door group");
(function () {
    for (var di = 0; di < DOORS.length; di++)
        for (var sj = 0; sj < SPECIMEN_ORDER.length; sj++)
            (function (d, n) {
                pixelRow({group: "door", door: d, arg: "-", state: "-"},
                         n, null, function (ip) {
                             ImageProcessor.setRandomSeed(RANDOM_SEED);
                             if (d === "invert") { ip.invert(); return; }
                             if (d === "smooth") { ip.smooth(); return; }
                             if (d === "sharpen") { ip.sharpen(); return; }
                             if (d === "findEdges") { ip.findEdges(); return; }
                             ip.noise(ADD_NOISE_SD);
                         });
            })(DOORS[di], SPECIMEN_ORDER[sj]);
})();

// ------------------------------------------------------------------ group: setup
// `setup(arg, imp)` (`:18-28`) — and it refuses nothing, so the finding is the number. All
// seven arguments against no image, one plane and seventeen; the flags are
// `DOES_ALL-DOES_8C+SUPPORTS_MASKING` on every path a macro-options thread can take.
step("setup group");
(function () {
    var args = ARGUMENTS.concat([UNKNOWN_ARGUMENT]);
    for (var ai = 0; ai < args.length; ai++)
        for (var st = 0; st < STATE_ORDER.length; st++) {
            var name = "plain8", s = SPECIMENS[name];
            var arg = args[ai], state = STATE_ORDER[st];
            var base = {group: "setup", specimen: name, door: "setup", arg: arg,
                        state: state, roi: "-", w: s.w, h: s.h, bits: s.bits,
                        in_md5: IN_MD5[name]};
            try {
                IJ.getErrorMessage();                      // drain, IJ.java:868-872
                var imp = makeImage(name, STATE_SLICES[state]);
                base.value = new Filters().setup(arg, imp);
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

// ------------------------------------------------------------------ group: sd
// The static at `Filters.java:11`, and **the two noise rows pulled apart**. A `standard=`
// option is installed, `Add Specified Noise...` is run — which writes the static at `:81` —
// and the `value` cell is `Filters.getSD()` afterwards. The same states are then driven
// through `Add Noise`, whose `25.0` is a literal and cannot move.
//
// `none` installs the keyless string, which is `getNextNumber`'s fall-back arm: the field's
// own text equals the default, so the static is unchanged.
step("sd group");
(function () {
    var args = ["noise", "add"];
    for (var vi = 0; vi < SD_STATES.length; vi++)
        for (var ai = 0; ai < args.length; ai++)
            (function (v, a) {
                var name = "impulse8";
                var base = {group: "sd", door: "Filters.run", arg: a, state: v};
                pixelRow(base, name, null, function (ip) {
                    setOptions(v === "none" ? MACRO_OPTIONS : "standard=" + v + " ");
                    try {
                        runFilter(a, name, ip, makeImage(name, 1));
                        base.value = hex64(Filters.getSD());
                    } finally {
                        setOptions(MACRO_OPTIONS);
                    }
                });
            })(SD_STATES[vi], args[ai]);
})();

// **The static is not reset between the rows above, and it cannot be**: `Filters.sd` is
// private with no setter, so the only way to move it is the dialog. So the `sd` rows are
// **order dependent by construction** — the `none` row reports whatever the row before it
// typed — and that is the fact rather than a flaw in the instrument, because it is exactly
// what a user's session does. `filters_survey._drive_sd` does not reset PyFiji's module
// static either, and its docstring records that a first draft did and that four `value`
// cells caught it.

// ------------------------------------------------------------------ group: invert16
// `ShortProcessor.invert`'s two arms (`:583`), the two settings that select and size them,
// and a display range set before the call. The 32-bit specimens are the control: neither
// preference reaches `FloatProcessor.invert`, and the window is the whole of its arithmetic.
step("invert16 group");
(function () {
    for (var ii = 0; ii < INVERT_STATES.length; ii++)
        for (var sj = 0; sj < INVERT_SPECIMENS.length; sj++)
            (function (st, n) {
                var parts = st.split("/");
                pixelRow({group: "invert16", door: "invert", arg: "-", state: st},
                         n, null, function (ip) {
                             var beforeFull = Prefs.fullRange16bitInversions;
                             var beforeRange = ImagePlus.getDefault16bitRange();
                             try {
                                 Prefs.fullRange16bitInversions = (parts[0] === "true");
                                 ImagePlus.setDefault16bitRange(parseInt(parts[1], 10));
                                 if (parts[2] !== "-") {
                                     var w = parts[2].split("-");
                                     ip.setMinAndMax(parseFloat(w[0]), parseFloat(w[1]));
                                 }
                                 ip.invert();
                             } finally {
                                 Prefs.fullRange16bitInversions = beforeFull;
                                 ImagePlus.setDefault16bitRange(beforeRange);
                             }
                         });
            })(INVERT_STATES[ii], INVERT_SPECIMENS[sj]);
})();

// ------------------------------------------------------------------ group: stack
// `Filters.java:37-39`'s counter: `slice++`, and a `resetDisplayRange()` only when the image
// is 16-bit, the stack is deeper than one, and the counter has reached the last slice. One
// `Filters` instance across the slices, because the counter is per instance.
//
// **A window is set first and without it the group measures nothing**: `resetDisplayRange`
// ends in `ip.resetMinAndMax()`, and a never-windowed image's range already is its extremes.
// The plane handed to `run` is a fresh processor rather than the image's own, which is the
// one place this table is arranged rather than transcribed —
// `filters_survey._drive_stack`'s docstring says what that gives up and what it keeps.
step("stack group");
(function () {
    for (var si2 = 0; si2 < STACK_SPECIMENS.length; si2++)
        for (var ti = 0; ti < STACK_STATES.length; ti++)
            (function (n, st) {
                var base = {group: "stack", door: "Filters.run", arg: "invert", state: st};
                pixelRow(base, n, null, function (ip) {
                    var imp = makeImage(n, STACK_SLICES);
                    imp.setDisplayRange(STACK_WINDOW[0], STACK_WINDOW[1]);
                    var f = new Filters();
                    f.setup("invert", imp);
                    for (var k = 0; k < parseInt(st, 10); k++) {
                        var fresh = makeProcessor(n);
                        f.run(fresh);
                        if (k === parseInt(st, 10) - 1) {
                            // The last one is the row's pixels; the earlier ones only move
                            // the counter. Copied onto `ip` so the digest and probe describe
                            // the same plane every other group's do.
                            ip.setPixels(fresh.getPixels());
                        }
                    }
                    base.value = hex64(imp.getDisplayRangeMin()) + "/"
                               + hex64(imp.getDisplayRangeMax());
                });
            })(STACK_SPECIMENS[si2], STACK_STATES[ti]);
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
envRow("arguments", ARGUMENTS.length);
envRow("doors", DOORS.length);
envRow("rois", ROI_ORDER.length);
envRow("random.seed", RANDOM_SEED);
envRow("add.sd", ADD_NOISE_SD);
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

step("wrote " + rows.length + " rows (" + okCount + " OK, " + threwCount +
     " threw) to " + OUT);
step("prefs: ijPrefs " + IJPREFS_SIZE_BEFORE + " -> " + IJPREFS_SIZE_AFTER +
     " entries, so the run " + (IJPREFS_SIZE_AFTER > 0 ? "DID" : "did NOT") +
     " load this machine's preferences");

System.exit(0);
