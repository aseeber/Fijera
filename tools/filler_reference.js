// What ij1 1.54p itself makes of `ij.plugin.filter.Filler` — five menu rows across two
// submenus, the ten `ImageProcessor` doors underneath them, and the one question that
// decides whether `Clear Outside` can be built at all.
//
// Run:
//   .venv/Scripts/python.exe tools/filler_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/filler_reference.js
//   .venv/Scripts/python.exe tools/filler_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/filler-reference.tsv` and `-env.tsv`, which
// `tests/test_filler.py` reads back and compares cell for cell against PyFiji's own
// `filler`, `image_processor`, `roi` and `oval_mask`. Findings in
// `docs/wayfinder/filler-rows.md` ([#426](https://github.com/aseeber/PyFiji/issues/426)).
//
// NOTHING IS OPENED, AND NOTHING PUTS A WINDOW ON THIS DESKTOP
// -----------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin/filter` without a Fiji anywhere, and #89 found the sharp edge: resolving
// `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a reference that
// opens a TIFF has loaded this machine's preferences before it measures anything. **So no
// file is opened** — every specimen is a constructor call — and the env table records the
// `ijPrefs` **key set** before and after to say the run stayed preference-free rather than
// promise it. The key set rather than the size, because resolving `ij.gui.PointRoi` writes
// two of its own defaults in; the note on `POINT_ROI_KEYS` below is that account.
//
// **Three ways this class could have put something on the screen, and none of them can.**
//
//   * `Filler.setup` ends in `IJ.setupDialog` on four of its five arms, whose stack arm is a
//     modal `YesNoCancelDialog` (`IJ.java:1271`). Suppressed the way `the-macro-fork.md`
//     describes: `Macro.getOptions()` gates on the *thread's name* (`Macro.java:86-95`), so
//     the thread is renamed `Run$_filler` and an options string is installed before the
//     first row. `IJ.java:1262`'s `macroOptions!=null` arm then returns the flags unchanged.
//   * `Filler.setup` and `Filler.label` call `IJ.error` five times between them. `IJ.error`
//     reaches `IJ.showMessage`, whose **first statement is `if (ij!=null)`**
//     (`IJ.java:805-806`) — with no ImageJ instance it prints to `System.out` and builds no
//     `MessageDialog` at all. So the five refusals are measured rather than suppressed, and
//     `IJ.getErrorMessage()` (`:868-871`) is the cell that carries each one.
//   * `IJ.error(title, msg)` ends in `Macro.abort()` when the title is non-null
//     (`:850-851`), and `Macro.abort` throws **only when the thread's name ends with
//     `"Macro$"`** (`Macro.java:74-77`). This thread's name *starts* with `Run$_`, which is
//     what `Macro.getOptions` wants and is not what `abort` tests — so the five refusals
//     return rather than unwinding, and the `setup` group's `value` cell is the flag word
//     each one returns.
//
// THE TWO ARMS THIS ORACLE CANNOT REACH, AND THEY ARE THE SAME ABSENCE
// -------------------------------------------------------------------
// `Filler.label:124` and `Filler.fill:98` open on `IJ.isMacro()`, which is
// `macroRunning || Interpreter.getInstance()!=null` (`IJ.java:440-442`). `macroRunning` is
// private with no setter and `Interpreter.setInstance` is package-private
// (`Interpreter.java:2178`), so neither disjunct can be made true from a script on this
// classpath without an ImageJ instance — which is the launch this rung exists to avoid.
//
// **That is not a narrowing of the subject.** PyFiji sets `macroRunning` in `executer.run`,
// which is `IJ.run`, and never on the click path (`ij.Ij.set_macro_running`'s docstring), so
// a menu click and this oracle are on the *same* arm of ij1's own fork. What is left
// unmeasured is `label`'s particle and counter arms and `fill`'s `fillValueSet` arm; all
// three are transcribed from source and named in `docs/wayfinder/fiji-locks.md` §3.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var Filler = Java.type("ij.plugin.filter.Filler");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var PolygonRoi = Java.type("ij.gui.PolygonRoi");
var PointRoi = Java.type("ij.gui.PointRoi");
var ShapeRoi = Java.type("ij.gui.ShapeRoi");
var Line = Java.type("ij.gui.Line");
var Toolbar = Java.type("ij.gui.Toolbar");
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
var OUT = REPO + "/docs/wayfinder/filler-reference.tsv";
var ENV = REPO + "/docs/wayfinder/filler-env.tsv";

// ------------------------------------------------------------------ ambient state
// **Read before anything else** (#89's first rule): `ij.Prefs.ijPrefs` is empty until
// something loads it, and knowing it stayed empty is the whole claim that this run measured
// ij1 rather than this machine.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);

// **`ijPrefs` is NOT empty here, and #89's size test would have called that a loaded file.**
// It holds exactly two entries and this script put them there by naming a class:
// `PointRoi`'s static initialiser is `setDefaultType((int)Prefs.get(TYPE_KEY, HYBRID));
// setDefaultSize((int)Prefs.get(SIZE_KEY, 1));` (`PointRoi.java:61-64`), and each of those
// two setters ends in `Prefs.set(KEY, value)` (`:540`, `:568`) — so resolving the class
// reads two defaults out of an empty table and writes them straight back into it. No file
// is touched: `Prefs.load` brings in ~196 entries (`measuring.md`'s own worked example) and
// would bring in far more than a key this run can name.
//
// So the witness is the **key set** and not the size. `prefs.loaded` below is true when
// `ijPrefs` holds anything outside this pair, which is the claim #89 wanted and the size
// test was standing in for. The `point` selection is what needs the class, and no roi
// vocabulary that includes a point can avoid it.
var POINT_ROI_KEYS = [".point.size", ".point.type"];

function prefsKeys() {
    var p = IJPREFS_FIELD.get(null), it = p.keySet().iterator(), out = [];
    while (it.hasNext()) out.push("" + it.next());
    out.sort();
    return out;
}

function prefsForeign(keys) {
    var out = [];
    for (var i = 0; i < keys.length; i++) {
        var known = false;
        for (var j = 0; j < POINT_ROI_KEYS.length; j++)
            if (keys[i] === POINT_ROI_KEYS[j]) known = true;
        if (!known) out.push(keys[i]);
    }
    return out;
}

var IJPREFS_KEYS_BEFORE = prefsKeys();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[filler] " + msg); }

// ------------------------------------------------------------------ the macro fork
var MACRO_OPTIONS = "fillerreference=1 ";
var MACRO_OPTIONS_STACK = "fillerreference=1 stack ";
Thread.currentThread().setName("Run$_filler");
Macro.setOptions(Thread.currentThread(), MACRO_OPTIONS);

function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/filler_survey.py`'s `SPECIMENS`**, and `in_md5` is what
// says the two agree. A fill is [y0, y1, x0, x1, value]; a value written as ["bits", n] is
// a float32 **bit pattern**, kept in the shape both languages share even though no specimen
// here needs one.
var SPECIMENS = {
    plain8: {bits: 8, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]},
    tiny8: {bits: 8, h: 3, w: 5, fills: [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]},
    imp16: {bits: 16, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]},
    f32: {bits: 32, h: 16, w: 24, fills: [
        [0, 16, 0, 24, -1000.0], [0, 16, 12, 24, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]},
    rgb: {bits: 24, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]}
};

var SPECIMEN_ORDER = ["plain8", "tiny8", "imp16", "f32", "rgb"];

// `tools/filler_survey.py`'s `ROIS`, in the same spelling: a kind and its geometry.
var ROIS = {
    none:     {kind: "none",     g: []},
    rect:     {kind: "rect",     g: [3, 2, 10, 8]},
    oval:     {kind: "oval",     g: [3, 2, 11, 9]},
    polygon:  {kind: "polygon",  g: [[2, 14, 18, 8], [1, 3, 9, 13]]},
    line:     {kind: "line",     g: [2, 3, 18, 12, 0.0]},
    wideline: {kind: "line",     g: [2, 3, 18, 12, 5.0]},
    polyline: {kind: "polyline", g: [[2, 10, 18], [2, 11, 4]]},
    point:    {kind: "point",    g: [7, 6]},
    // **The one selection whose mask has an empty border row**, and it is here because the
    // `mask` group found it: `OvalRoi(0,0,2,9).getMask()` is 2x9 with rows 0 and 8 empty, so
    // the polygon `ShapeRoi` traces off it is 2x8 and the two masks have **different
    // bounds**. Eleven of the twelve boxes in `MASK_BOXES` agree and this one does not, which
    // would be an argument about an intermediate — so `fillOutside` is driven over it and the
    // argument becomes a row of pixels.
    ovalthin: {kind: "oval",     g: [3, 2, 2, 9]}
};

var ROI_ORDER = ["none", "rect", "oval", "polygon", "line", "wideline",
                 "polyline", "point"];
var SETUP_ROIS = ["none", "rect", "oval", "line", "polyline", "point"];

// `Filler.run`'s own dispatch order (`:57`, `:61`, `:63`, `:65`, `:67`).
var ARGUMENTS = ["clear", "fill", "draw", "label", "outside"];
var UNKNOWN_ARGUMENT = "notanarg";

// The four arguments the `type` group sweeps over every pixel type. `label` is left out
// because its click arm returns before it touches a pixel, so a per-type sweep of it would
// be five copies of one cell.
var TYPE_ARGUMENTS = ["clear", "fill", "draw", "outside"];
var TYPE_ROIS = ["rect", "oval", "line"];

var STATE_SLICES = {n1: 1, n17: 17, n17stack: 17};
var STATE_ORDER = ["n1", "n17", "n17stack"];

var DOORS = [
    ["fill", "bg"], ["fill", "fg"], ["fillMask", "oval"],
    ["fillOutside", "rect"], ["fillOutside", "oval"], ["fillOutside", "polygon"],
    ["fillOutside", "ovalthin"], ["fillOutside", "line"], ["fillPolygon", "polygon"],
    ["drawRect", "1"], ["drawRect", "3"],
    ["drawLine", "1"], ["drawLine", "2"], ["drawLine", "3"],
    ["drawPolygon", "1"],
    ["drawDot", "1"], ["drawDot", "2"], ["drawDot", "3"], ["drawDot", "5"],
    ["values", "-"]
];

var MASK_BOXES = [[1, 1], [2, 2], [3, 3], [4, 3], [5, 5], [7, 4],
                  [9, 7], [11, 9], [12, 12], [16, 9], [3, 11], [2, 9]];

// The centre `drawDot` is asked for, in the 24x16 four of the five specimens share.
var DOT_CENTRE = [7, 6];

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

function makeImage(name, slices) {
    if (slices === 1) return new ImagePlus(name, makeProcessor(name));
    var s = SPECIMENS[name];
    var stack = new ImageStack(s.w, s.h);
    for (var i = 0; i < slices; i++) stack.addSlice("" + (i + 1), makeProcessor(name));
    return new ImagePlus(name, stack);
}

// `imp.setRoi(roi)`, with the null case spelled as the method ij1 has for it.
//
// **`imp.setRoi(null)` is a `NoSuchMethodException` under Nashorn**, not a no-op: `ImagePlus`
// declares `setRoi(Roi)` and `setRoi(Rectangle)` and a JS `null` matches both, so the first
// run of this oracle recorded 24 rows of *"Can't unambiguously select between fixed arity
// signatures"* — a table full of holes where the subject was *"no selection at all"*, which
// is the arm three of these five rows fork on first. `deleteRoi()` (`ImagePlus.java:1789`)
// is what ij1 itself calls, takes no argument, and cannot be ambiguous.
function selectRoi(imp, roi) {
    if (roi === null) imp.deleteRoi();
    else imp.setRoi(roi);
}

// `filler_survey.make_roi`'s opposite number. ij1 has eleven classes where PyFiji has one
// dataclass with a `type` field, so this is the side where the class is the fact.
function makeRoi(name) {
    var r = ROIS[name], g = r.g;
    if (r.kind === "none") return null;
    if (r.kind === "rect") return new Roi(g[0], g[1], g[2], g[3]);
    if (r.kind === "oval") return new OvalRoi(g[0], g[1], g[2], g[3]);
    if (r.kind === "polygon" || r.kind === "polyline")
        return new PolygonRoi(Java.to(g[0], "int[]"), Java.to(g[1], "int[]"),
                              g[0].length,
                              r.kind === "polygon" ? Roi.POLYGON : Roi.POLYLINE);
    if (r.kind === "line") {
        var l = new Line(g[0], g[1], g[2], g[3]);
        if (g[4] > 0) l.setStrokeWidth(g[4]);
        return l;
    }
    return new PointRoi(g[0], g[1]);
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

// One `double` as its sixteen-hex-digit IEEE bit pattern — `filler_survey.hex64`. Printing
// a Java `double` through Nashorn gives a JavaScript number, which is a different string
// for the same bits; `measuring.md` §1.
function hex64(d) {
    var s = Long.toHexString(Double.doubleToLongBits(d));
    while (s.length < 16) s = "0" + s;
    return s;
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

// The mask of a `ByteProcessor`, digested the same way a specimen is. `getMask()` hands back
// a cached processor, so this reads it without writing to it.
function maskDigest(mask) {
    if (mask === null) return "-";
    return pixelDigest(mask, 8);
}

// How many pixels a mask marks, which is the coarse invariant the `mask` group's digests
// are the exact form of.
function maskCount(mask) {
    if (mask === null) return 0;
    var n = 0;
    for (var y = 0; y < mask.getHeight(); y++)
        for (var x = 0; x < mask.getWidth(); x++)
            if (mask.getPixel(x, y) !== 0) n++;
    return n;
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "door", "arg", "state", "roi",
               "w", "h", "bits", "in_md5", "outcome", "out_md5", "value",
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

var IN_MD5 = {};
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var sn = SPECIMEN_ORDER[si];
    IN_MD5[sn] = pixelDigest(makeProcessor(sn), SPECIMENS[sn].bits);
}

// A row that runs `body(ip)` over a fresh specimen and records what the pixels became.
// **The throw is caught into a cell** rather than allowed to end the run: a table with one
// hole and an `outcome=THREW` in it is evidence, and a run that died at row 40 is not.
// **The throws this oracle expects ij1 to make**, keyed `group/arg/roi` and valued by why.
// Guarded in both directions below: a throw with no entry fails the run, and an entry that
// never fires fails it too — the shape `executer.NO_FAITHFUL_FORM` is guarded with and for
// the same reason, that an authored table rots in whichever direction nobody checks.
//
// One entry, and it is a defect in ij1 that no click can reach. `Filler.setup:40-41` answers
// `draw` with `IJ.setupDialog(imp, DOES_ALL+ROI_REQUIRED)` and never tests the roi, so the
// **runner** is what stops a selectionless `Draw` (`PlugInFilterRunner` refuses on
// `ROI_REQUIRED` before it calls `run`). Call `run` directly, as this oracle does, and
// `Filler.draw:118`'s `roi.drawPixels(ip)` dereferences the null `setup` stored at `:22`.
// The cell is what says the flag word came back as 1055 rather than `DONE`.
var EXPECTED_THROWS = {
    "row/draw/none": "Filler.draw:118 dereferences the roi Filler.setup:40-41 left null, "
                   + "because ROI_REQUIRED is the runner's guard and not this class's"
};
var THROWS_SEEN = {};

function pixelRow(base, name, roiName, body) {
    var s = SPECIMENS[name];
    base.specimen = name;
    base.w = s.w; base.h = s.h; base.bits = s.bits;
    base.in_md5 = IN_MD5[name];
    base.roi = roiName === null ? "-" : roiName;
    try {
        var ip = makeProcessor(name);
        body(ip);
        base.outcome = "OK";
        base.out_md5 = pixelDigest(ip, s.bits);
        base.probe = probe(ip, s.bits);
    } catch (e) {
        base.outcome = "THREW";
        base.out_md5 = "-";
        base.probe = "-";
        base.note = "" + e;
        THROWS_SEEN[base.group + "/" + base.arg + "/" + base.roi] = true;
    }
    row(base);
}

// A row that records no pixels — the `setup` and `mask` groups.
function plainRow(base, name) {
    if (name === null) {
        base.specimen = "-"; base.in_md5 = "-";
    } else {
        var s = SPECIMENS[name];
        base.specimen = name;
        base.w = s.w; base.h = s.h; base.bits = s.bits;
        base.in_md5 = IN_MD5[name];
    }
    base.outcome = base.outcome || "OK";
    row(base);
}

// `IJ.getErrorMessage()` and clear it — `IJ.java:868-871` nulls the static on the way out,
// so this is both the read and the reset the next row needs.
function errorMessage() {
    var m = IJ.getErrorMessage();
    return m === null ? "-" : "" + m;
}

// ------------------------------------------------------------------ group: setup
// `Filler.setup(arg, imp)` over every argument, every selection type it forks on, and both
// sides of `IJ.setupDialog`'s stack fork. The `value` cell is the flag word; the `note` cell
// is `IJ.getErrorMessage()`, which is non-`-` on exactly the arms that return `DONE`.
step("setup group");
(function () {
    var args = ARGUMENTS.concat([UNKNOWN_ARGUMENT]);
    for (var ai = 0; ai < args.length; ai++)
        for (var ri = 0; ri < SETUP_ROIS.length; ri++)
            for (var ti = 0; ti < STATE_ORDER.length; ti++) {
                var a = args[ai], rn = SETUP_ROIS[ri], st = STATE_ORDER[ti];
                var base = {group: "setup", door: "Filler.setup", arg: a, state: st,
                            roi: rn};
                setOptions(st === "n17stack" ? MACRO_OPTIONS_STACK : MACRO_OPTIONS);
                errorMessage();                       // clear anything an earlier row left
                try {
                    var imp = makeImage("plain8", STATE_SLICES[st]);
                    selectRoi(imp, makeRoi(rn));
                    var f = new Filler();
                    base.value = f.setup(a, imp);
                    base.outcome = "OK";
                } catch (e) {
                    base.outcome = "THREW";
                    base.value = "-";
                    base.note = "" + e;
                }
                if (base.note === undefined) base.note = errorMessage();
                plainRow(base, "plain8");
            }
    setOptions(MACRO_OPTIONS);
})();

// ------------------------------------------------------------------ group: row
// `setup` then `run` — a whole menu row, over every selection this class forks on. The
// processor carries the selection the way `PlugInFilterRunner.prepareProcessor` leaves it:
// `ip.setRoi(roi)` sets the bounding rectangle and, for an area selection, the mask.
step("row group");
(function () {
    var args = ARGUMENTS.concat([UNKNOWN_ARGUMENT]);
    for (var ai = 0; ai < args.length; ai++)
        for (var ri = 0; ri < ROI_ORDER.length; ri++)
            (function (a, rn) {
                var base = {group: "row", door: "Filler.run", arg: a, state: "n1"};
                errorMessage();
                pixelRow(base, "plain8", rn, function (ip) {
                    var imp = makeImage("plain8", 1);
                    var roi = makeRoi(rn);
                    selectRoi(imp, roi);
                    if (roi !== null) ip.setRoi(roi);
                    var f = new Filler();
                    base.value = f.setup(a, imp);
                    if (base.value != 4096) f.run(ip);   // 4096 is PlugInFilter.DONE
                    // Read inside the body, because `pixelRow` writes the row as soon as
                    // this returns and touches `note` only on a throw.
                    base.note = errorMessage();
                });
            })(args[ai], ROI_ORDER[ri]);
})();

// ------------------------------------------------------------------ group: type
// The four arguments that reach a pixel, over three selections and every pixel type. What a
// fill *writes* is decided by `setValue`/`setColor` and is graded elsewhere; what this group
// says is that the **geometry** is the same on all four processors, or where it is not.
step("type group");
(function () {
    for (var ai = 0; ai < TYPE_ARGUMENTS.length; ai++)
        for (var ri = 0; ri < TYPE_ROIS.length; ri++)
            for (var sj = 0; sj < SPECIMEN_ORDER.length; sj++)
                (function (a, rn, n) {
                    var base = {group: "type", door: "Filler.run", arg: a, state: "n1"};
                    errorMessage();
                    pixelRow(base, n, rn, function (ip) {
                        var imp = makeImage(n, 1);
                        var roi = makeRoi(rn);
                        selectRoi(imp, roi);
                        if (roi !== null) ip.setRoi(roi);
                        var f = new Filler();
                        base.value = f.setup(a, imp);
                        if (base.value != 4096) f.run(ip);
                        base.note = errorMessage();
                    });
                })(TYPE_ARGUMENTS[ai], TYPE_ROIS[ri], SPECIMEN_ORDER[sj]);
})();

// ------------------------------------------------------------------ group: door
// The ten `ImageProcessor` methods `Filler` reaches, with the class taken out of the way and
// the parameters it holds fixed swept instead. `drawDot`'s two arms are here — `:1374`
// forks on whether the dot's box is wholly inside the clip rectangle, and a class that only
// ever calls it through `lineTo` reaches both without ever naming either.
step("door group");
(function () {
    for (var di = 0; di < DOORS.length; di++)
        for (var sj = 0; sj < SPECIMEN_ORDER.length; sj++)
            (function (door, state, n) {
                var base = {group: "door", door: door, arg: "-", state: state};
                if (door === "values") {
                    var ip0 = makeProcessor(n);
                    var fresh = hex64(ip0.getForegroundValue());
                    var set = ip0.fillValueSet();
                    ip0.setGlobalForegroundColor();
                    var fg = hex64(ip0.getForegroundValue());
                    ip0.setGlobalBackgroundColor();
                    var bg = hex64(ip0.getForegroundValue());
                    base.roi = "-";
                    base.value = fresh + "/" + (set ? "true" : "false") + "/" + fg + "/" + bg;
                    plainRow(base, n);
                    return;
                }
                pixelRow(base, n, state, function (ip) {
                    if (door === "fill") {
                        if (state === "bg") ip.setGlobalBackgroundColor();
                        else ip.setGlobalForegroundColor();
                        var r = ROIS.rect.g;
                        ip.setRoi(r[0], r[1], r[2], r[3]);
                        ip.fill();
                    } else if (door === "fillMask") {
                        ip.setGlobalForegroundColor();
                        ip.setRoi(makeRoi("oval"));
                        ip.fill(ip.getMask());
                    } else if (door === "fillOutside") {
                        ip.setGlobalBackgroundColor();
                        ip.fillOutside(makeRoi(state));
                    } else if (door === "fillPolygon") {
                        ip.setGlobalForegroundColor();
                        ip.fillPolygon(makeRoi("polygon").getPolygon());
                    } else if (door === "drawRect") {
                        ip.setGlobalForegroundColor();
                        ip.setLineWidth(parseInt(state, 10));
                        var q = ROIS.rect.g;
                        ip.drawRect(q[0], q[1], q[2], q[3]);
                    } else if (door === "drawLine") {
                        ip.setGlobalForegroundColor();
                        ip.setLineWidth(parseInt(state, 10));
                        var g = ROIS.line.g;
                        ip.drawLine(g[0], g[1], g[2], g[3]);
                    } else if (door === "drawPolygon") {
                        ip.setGlobalForegroundColor();
                        ip.setLineWidth(parseInt(state, 10));
                        ip.drawPolygon(makeRoi("polygon").getPolygon());
                    } else if (door === "drawDot") {
                        ip.setGlobalForegroundColor();
                        ip.setLineWidth(parseInt(state, 10));
                        ip.drawDot(DOT_CENTRE[0], DOT_CENTRE[1]);
                    } else {
                        throw new Error("no driver for door " + door);
                    }
                });
            })(DOORS[di][0], DOORS[di][1], SPECIMEN_ORDER[sj]);
})();

// ------------------------------------------------------------------ group: mask
// **The question `Clear Outside` turns on.** `ImageProcessor.fillOutside` (`:1756-1770`)
// throws the selection's own mask away and fills a `ShapeRoi` XOR instead, so whether
// PyFiji can build that row at all is whether the detour preserves the pixels.
//
// It is **not** a Java2D question, and that is worth measuring rather than assuming in
// either direction: `ShapeRoi.getMask` (`ShapeRoi.java:1034-1060`) still carries the
// `BufferedImage`/`Graphics2D` version **commented out**, under a note dated January 2018
// saying it deviates by more than 0.8 pixels on a long near-vertical edge. What runs is
// `new PolygonFiller(fpoly.xpoints, fpoly.ypoints, ...)` over a flattened polygon — the
// class `ij1/polygon_filler.py` already is.
//
// The graded cell is `<OvalRoi.getMask>/<ShapeRoi(oval).getMask>`, each **placed into a
// common 32x32 canvas at its own bounds** before being digested. The canvas is what makes
// the pair a claim about *pixels* rather than about two array shapes: `2x9` is a box whose
// oval mask has an empty first and last row, so the polygon `ShapeRoi` traces spans eight
// rows where the mask spans nine, and the raw digests differ while the marked pixels do
// not. `state` carries both raw bounds so that difference is recorded rather than lost, and
// it is outside `RESULT_COLUMNS` because PyFiji has no `ShapeRoi` to have bounds of.
step("mask group");
(function () {
    var CANVAS = 32;
    // The mask's set pixels, drawn into one fixed canvas at `(bx, by)`. Two masks of
    // different shapes that mark the same pixels give the same digest here and different
    // digests from `maskDigest`, which is the whole point of the group.
    function onCanvas(mask, bx, by) {
        if (mask === null) return "-";
        var canvas = new ByteProcessor(CANVAS, CANVAS);
        for (var y = 0; y < mask.getHeight(); y++)
            for (var x = 0; x < mask.getWidth(); x++)
                if (mask.getPixel(x, y) !== 0)
                    canvas.putPixel(bx + x, by + y, 255);
        return pixelDigest(canvas, 8);
    }
    for (var bi = 0; bi < MASK_BOXES.length; bi++) {
        var bw = MASK_BOXES[bi][0], bh = MASK_BOXES[bi][1];
        var base = {group: "mask", door: "OvalRoi.getMask", arg: "-",
                    roi: "oval", w: bw, h: bh, bits: 8};
        try {
            var oval = new OvalRoi(0, 0, bw, bh);
            var ob = oval.getBounds();
            var shape = new ShapeRoi(oval);
            var sb = shape.getBounds();
            base.outcome = "OK";
            base.value = onCanvas(oval.getMask(), ob.x, ob.y) + "/"
                       + onCanvas(shape.getMask(), sb.x, sb.y);
            base.state = ob.x + "," + ob.y + "," + ob.width + "," + ob.height + " "
                       + sb.x + "," + sb.y + "," + sb.width + "," + sb.height;
            // The set-pixel count of each, which is the coarse invariant behind the digests
            // and the one a reader can check against the picture in `filler-rows.md`.
            base.note = maskCount(oval.getMask()) + "/" + maskCount(shape.getMask());
        } catch (e) {
            base.outcome = "THREW";
            base.state = "-";
            base.note = "" + e;
        }
        plainRow(base, null);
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

var IJPREFS_KEYS_AFTER = prefsKeys();
var IJPREFS_FOREIGN = prefsForeign(IJPREFS_KEYS_AFTER);

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("ij.instance", IJ_INSTANCE === null ? "null" : "" + IJ_INSTANCE);
envRow("macro.options", MACRO_OPTIONS);
envRow("macro.options.stack", MACRO_OPTIONS_STACK);
envRow("prefs.keysBefore", IJPREFS_KEYS_BEFORE.join(","));
envRow("prefs.keysAfter", IJPREFS_KEYS_AFTER.join(","));
envRow("prefs.selfWritten", POINT_ROI_KEYS.join(","));
envRow("prefs.foreign", IJPREFS_FOREIGN.length === 0 ? "-" : IJPREFS_FOREIGN.join(","));
envRow("prefs.loaded", IJPREFS_FOREIGN.length > 0);
envRow("toolbar.foreground", "" + Toolbar.getForegroundColor());
envRow("toolbar.background", "" + Toolbar.getBackgroundColor());
envRow("toolbar.foregroundValue", hex64(Toolbar.getForegroundValue()));
envRow("toolbar.backgroundValue", hex64(Toolbar.getBackgroundValue()));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("arguments", ARGUMENTS.length);
envRow("doors", DOORS.length);
envRow("rois", ROI_ORDER.length);
envRow("mask.boxes", MASK_BOXES.length);
envRow("rows", rows.length);
var okCount = 0, threwCount = 0;
for (var ri2 = 0; ri2 < rows.length; ri2++) {
    if (rows[ri2].indexOf("\tOK\t") >= 0) okCount++;
    if (rows[ri2].indexOf("\tTHREW\t") >= 0) threwCount++;
}
envRow("rows.ok", okCount);
envRow("rows.threw", threwCount);

// The two halves of `EXPECTED_THROWS`' guard. `--measure` refuses the table unless both are
// empty, so a throw nobody wrote down and a written-down throw that stopped happening are
// each a failed run rather than a quiet row.
var undeclared = [], unseen = [];
for (var k in THROWS_SEEN) if (!(k in EXPECTED_THROWS)) undeclared.push(k);
for (var k2 in EXPECTED_THROWS) if (!(k2 in THROWS_SEEN)) unseen.push(k2);
envRow("throws.declared", Object.keys(EXPECTED_THROWS).join(","));
envRow("throws.undeclared", undeclared.length === 0 ? "-" : undeclared.join(","));
envRow("throws.unseen", unseen.length === 0 ? "-" : unseen.join(","));

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows (" + okCount + " OK, " + threwCount +
     " threw) to " + OUT);
step("prefs: ijPrefs holds [" + IJPREFS_KEYS_AFTER.join(",") + "], of which [" +
     IJPREFS_FOREIGN.join(",") + "] came from outside this run — so the run " +
     (IJPREFS_FOREIGN.length > 0 ? "DID" : "did NOT") +
     " load this machine's preferences");

System.exit(0);
