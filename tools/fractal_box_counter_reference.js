// What ij1 1.54p itself makes of `ij.plugin.filter.FractalBoxCounter` and the one
// `ij.measure.CurveFitter` fit that needs no minimizer, on ten specimens chosen to disagree.
//
// Run:
//   .venv/Scripts/python.exe tools/fractal_box_counter_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/fractal_box_counter_reference.js
//   .venv/Scripts/python.exe tools/fractal_box_counter_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs — a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/fractal-box-count-reference.tsv` and `-env.tsv`, which
// `tests/test_fractal_box_counter.py` reads back and compares cell for cell against PyFiji's
// own `fractal_box_counter` and `curve_fitter`. Findings in
// `docs/wayfinder/fractal-box-count-rows.md` ([#428](https://github.com/aseeber/PyFiji/issues/428)).
//
// NOTHING IS OPENED AND NOTHING PUTS A WINDOW ON THIS DESKTOP
// ----------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin/filter` without a Fiji anywhere, and #89 found the sharp edge: resolving
// `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a reference that opens
// a TIFF has loaded this machine's preferences before it measures anything. Every specimen here
// is a constructor call and the env table records `ijPrefs` before and after.
//
// **Two members of this row would open a window and neither is touched.** `plot():216-220` is
// `ij.gui.Plot` and `doBoxCounts:237` is `rt.show("Results")`, so the `plot` group below spells
// out `:190-215` by hand — the fit, the hundred-point line and the two ranges — and stops where
// the constructor is, and the `rt` group reads `getColumnHeadings`/`getRowAsString` off a
// `ResultsTable` nothing ever shows. That is the same move `unsharp_mask_reference.js` makes
// for `PlugInFilterRunner`'s four lines: spelling the statements is what lets an instrument
// measure a method whose tail it must not run.
//
// **`run()` IS NEVER CALLED EITHER, AND THAT IS A THIRD DECISION.** `:50` is
// `new GenericDialog(...)`, a `java.awt.Dialog`, and `:54` shows it. So the two statics are read
// by reflection (`statics`), the parse is driven through the **public** `s2ints` (`s2ints`), and
// everything below the dialog is reached by setting `boxSizes`, `maxBoxSize`, `counts`,
// `foreground` and `imp` on a fresh instance by reflection and calling the package-private
// `FindMargins` and `count` — which is `command_lister_reference.js`'s `setAccessible` axis,
// one class along. What that cannot reach is `run`'s own statement *order*, and
// `tests/test_fractal_box_counter.py` pins that against the source text instead and says in as
// many words that it is a reading.
//
// ONE THING THIS INSTRUMENT REFUSES TO MEASURE
// --------------------------------------------
// **A box size of zero hangs ij1.** `:166` is `x+=size`, `:167` tests `x+size>=right`, and
// neither ever changes for `size==0` over a roi of positive width — an infinite loop inside a
// menu click. It is reachable by typing `0` into the dialog's text field. Measuring it would
// hang this script, so the `count` group measures `-2` (which throws) and `1` (which is the
// per-pixel limit) and names the zero rather than taking it.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS array is
// not a Java one (`Java.to`). `measuring.md` §1 has the list.

var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var FractalBoxCounter = Java.type("ij.plugin.filter.FractalBoxCounter");
var PlugInFilter = Java.type("ij.plugin.filter.PlugInFilter");
var CurveFitter = Java.type("ij.measure.CurveFitter");
var ResultsTable = Java.type("ij.measure.ResultsTable");
var Tools = Java.type("ij.util.Tools");
var IJ = Java.type("ij.IJ");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Integer = Java.type("java.lang.Integer");
var Float = Java.type("java.lang.Float");
var Double = Java.type("java.lang.Double");
// **`Long.toHexString` and never `aLong.toString(16)`.** Nashorn converts a Java `long` to a JS
// `Number` — a double — before it can call a JS method on it, so the bottom bits of a 64-bit bit
// pattern are gone before the radix is applied. The static takes the long itself.
var Long = Java.type("java.lang.Long");
var System = Java.type("java.lang.System");
var Rectangle = Java.type("java.awt.Rectangle");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var JavaArray = Java.type("java.lang.reflect.Array");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/fractal-box-count-reference.tsv";
var ENV = REPO + "/docs/wayfinder/fractal-box-count-env.tsv";

// ------------------------------------------------------------------ ambient state
// **Read before anything else** (#89's first rule): `ij.Prefs.ijPrefs` is empty until something
// loads it, and knowing it stayed empty is the whole claim that this run measured ij1.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[fractal] " + msg); }

// ------------------------------------------------------------------ the specimens
// **The same recipes as `tools/fractal_box_counter_survey.py`'s `SPECIMENS`**, and `in_md5` is
// what says the two agree. A recipe is `{bits, w, h, fills}` where a fill is
// `[y0, y1, x0, x1, value]`, or `{rule: name}` for the two patterns a rectangle list cannot
// spell. `lut: "inverted"` gives an 8-bit specimen a descending grey ramp, which is the only
// way to reach `:81-82`.
var SPECIMENS = {
    // A one-pixel-wide square border on black — the shape the class javadoc is about
    // (*"a one pixel wide, binary (black on white) border"*), inset so no scan starts at an
    // edge. Its box counts are the textbook D≈1.
    border: {bits: 8, w: 32, h: 32, fills: [
        [4, 28, 4, 5, 255], [4, 28, 27, 28, 255],
        [4, 5, 4, 28, 255], [27, 28, 4, 28, 255]]},
    // A filled rectangle: every box inside it is full, so D≈2 and `counts` is dominated by one
    // bin. 16 wide by 12 high with a non-square roi, so an x/y swap shows.
    solid: {bits: 8, w: 24, h: 24, fills: [[4, 16, 6, 22, 255]]},
    // The main diagonal, a rule rather than a fill list.
    diag: {bits: 8, w: 32, h: 32, rule: "diag"},
    // The Sierpinski carpet at three levels: 27x27, D = log8/log3 ≈ 1.8928, and the one
    // specimen whose fractal dimension is a number with a closed form to compare against.
    carpet: {bits: 8, w: 27, h: 27, rule: "carpet"},
    // One pixel. `FindMargins` gives a 1x1 roi, every box count is 1, so every log-count is 0
    // — a regression with zero variance in y, which answers a slope of exactly 0 and D of -0.0.
    dot: {bits: 8, w: 16, h: 16, fills: [[7, 8, 9, 10, 255]]},
    // Nothing at all. Binary (`ByteProcessor.isBinary` is a scan for values other than 0 and
    // 255, and there are none), so it reaches `FindMargins` — where foreground 255 is the one
    // specimen that answers `No non-backround pixels found.` and foreground 0 is the whole
    // image.
    empty: {bits: 8, w: 12, h: 12, fills: []},
    // An object touching all four edges, so `right` starts at `width+1` and `bottom` at
    // `height+1` and the first turn of each of those two loops reads a strip ij1 has already
    // clipped to nothing.
    edge: {bits: 8, w: 16, h: 16, fills: [
        [0, 1, 0, 16, 255], [15, 16, 0, 16, 255],
        [0, 16, 0, 1, 255], [0, 16, 15, 16, 255]]},
    // Much wider than it is tall, so `h = bottom-y` narrows on the last row for most box sizes
    // and `w = (size<=roi.width)?size:roi.width` takes its other arm at 64.
    wide: {bits: 8, w: 40, h: 8, fills: [[2, 6, 3, 37, 255], [0, 8, 20, 21, 255]]},
    // 8-bit and **not binary** — a graded ramp plus two blocks. `:73` is false, so this is the
    // specimen `command-effects.tsv:367`'s pass a is made of.
    graded: {bits: 8, w: 24, h: 16, rule: "ramp"},
    // Binary with a **descending** grey ramp for a LUT, which is what `isInvertedLut` reads —
    // the only way to reach `:81-82`'s `foreground = 255 - foreground`.
    invlut: {bits: 8, w: 16, h: 16, lut: "inverted", fills: [
        [3, 13, 3, 4, 255], [3, 13, 12, 13, 255],
        [3, 4, 3, 13, 255], [12, 13, 3, 13, 255], [7, 9, 7, 9, 255]]},
    // 16-bit, and it exists for one row: `ImageProcessor.isBinary` is `return false` with no
    // override on `ShortProcessor`, so a 16-bit image whose samples are only 0 and 255 is still
    // not binary. `command-effects.tsv:367`'s pass b never gets this far — the runner's type
    // check answers first — and this row is what says the guard would have too.
    short16: {bits: 16, w: 16, h: 16, fills: [[4, 12, 4, 12, 255]]}
};

var SPECIMEN_ORDER = ["border", "solid", "diag", "carpet", "dot", "empty", "edge", "wide",
                      "graded", "invlut", "short16"];

// The specimens `FindMargins` and `count` are driven over — the binary 8-bit ones. `graded` and
// `short16` are `isBinary` rows and nothing below the guard is reached with them.
var BINARY_SPECIMENS = ["border", "solid", "diag", "carpet", "dot", "empty", "edge", "wide",
                        "invlut"];

// `:33`'s default list, plus the ones that separate the arithmetic: `1` is one box per pixel,
// `5` divides none of the specimen widths evenly, `64` is wider than every specimen so `w` and
// `h` take their `roi.width`/`roi.height` arms, and `-2` throws.
var BOX_SIZES = [1, 2, 3, 4, 5, 6, 8, 12, 16, 32, 64];

// The box-size strings `s2ints` is driven with. `countTokens` collapses runs of the three
// delimiters, so `"2,,3"` is two sizes; `Integer.parseInt` takes a sign and ASCII digits and
// nothing else, so `"1_0"`, `"٧"` and `"99999999999"` all log and return null.
var SIZE_STRINGS = ["2,3,4,6,8,12,16,32,64", "2", "2,3", "2,,3", ", 2 ,", "2 3\t4",
                    "", " ", "abc", "1_0", "+7", "-2", "99999999999", "2,abc,4",
                    "0", "007", "2.5", "\u0667"];

function makeCarpet(w, h) {
    // The Sierpinski carpet: a cell is background when any base-3 digit pair of (x, y) is
    // (1, 1). Mirrored in `fractal_box_counter_survey.carpet`.
    var px = [];
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++) {
            var xi = x, yi = y, on = 1;
            while (xi > 0 || yi > 0) {
                if (xi % 3 === 1 && yi % 3 === 1) { on = 0; break; }
                xi = Math.floor(xi / 3);
                yi = Math.floor(yi / 3);
            }
            px.push(on ? 255 : 0);
        }
    return px;
}

function makeRule(name, w, h) {
    var px = [], x, y;
    if (name === "carpet") return makeCarpet(w, h);
    for (y = 0; y < h; y++)
        for (x = 0; x < w; x++) {
            if (name === "diag") px.push(x === y ? 255 : 0);
            // `ramp`: a horizontal grey ramp with two flat blocks — anything but 0 and 255, so
            // `isBinary` is false on the first pixel that is neither.
            else px.push((x * 7 + y * 3) % 251);
        }
    return px;
}

// A descending grey ramp: entry i is 255-i in all three channels, which is exactly what
// `ImageProcessor.isInvertedLut` tests for (`ImageProcessor.java:517-528`).
function invertedLut() {
    var r = [], i;
    for (i = 0; i < 256; i++) r.push(255 - i);
    var bytes = Java.to(signed(r), "byte[]");
    return new IndexColorModel(8, 256, bytes, bytes, bytes);
}

function signed(a) {
    var out = [], i;
    for (i = 0; i < a.length; i++) out.push(a[i] > 127 ? a[i] - 256 : a[i]);
    return out;
}

// A fresh processor per row: `count` and `FindMargins` both call `setRoi`, which is state.
function makeProcessor(name) {
    var s = SPECIMENS[name], n = s.w * s.h, i;
    var js;
    if (s.rule) js = makeRule(s.rule, s.w, s.h);
    else {
        js = [];
        for (i = 0; i < n; i++) js.push(0);
        for (var fi = 0; fi < s.fills.length; fi++) {
            var f = s.fills[fi];
            for (var y = f[0]; y < f[1]; y++)
                for (var x = f[2]; x < f[3]; x++)
                    js[y * s.w + x] = f[4];
        }
    }
    if (s.bits === 16)
        return new ShortProcessor(s.w, s.h, Java.to(js, "short[]"), null);
    return new ByteProcessor(s.w, s.h, Java.to(signed(js), "byte[]"),
                             s.lut === "inverted" ? invertedLut() : null);
}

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

// The pixel bytes, little-endian and in C order — the same bytes numpy's `tobytes()` produces.
// **Every put is a bulk put**: reading `px[i]` in Nashorn converts the element to a JS `double`
// and back, which is a round trip this instrument has no reason to make.
function pixelDigest(ip, bits) {
    var px = ip.getPixels();
    var n = px.length;
    var buf = ByteBuffer.allocate(n * (bits === 8 ? 1 : 2)).order(ByteOrder.LITTLE_ENDIAN);
    if (bits === 8) buf.put(px); else buf.asShortBuffer().put(px);
    return md5OfBytes(buf.array());
}

function doubleBits(v) {
    return Long.toHexString(Double.doubleToRawLongBits(v));
}

function floatBits(v) {
    return Long.toHexString(Float.floatToRawIntBits(v) >>> 0);
}

// A `float[]` as its bit patterns, joined — how `px`, `py` and `boxCountSums` are recorded.
// **Bits and not decimals**: a `-0.0` and a `0.0` share a decimal spelling and the `dot`
// specimen produces one of each.
function floatArrayCell(a) {
    var out = [];
    for (var i = 0; i < a.length; i++) out.push(floatBits(a[i]));
    return out.join("|");
}

function floatArrayDigest(a) {
    var buf = ByteBuffer.allocate(a.length * 4).order(ByteOrder.LITTLE_ENDIAN);
    buf.asFloatBuffer().put(a);
    return md5OfBytes(buf.array());
}

function doubleArrayCell(a) {
    var out = [];
    for (var i = 0; i < a.length; i++) out.push(doubleBits(a[i]));
    return out.join("|");
}

function intArrayCell(a) {
    var out = [];
    for (var i = 0; i < a.length; i++) out.push("" + a[i]);
    return out.join(",");
}

// ------------------------------------------------------------------ reflection doors
// `FindMargins`, `count`, `doBoxCounts` and every field but none of the methods are
// package-private or private. `command_lister_reference.js` reached a package-private instance
// *method* the same way and #432 reached a package-private *field*; this needs both.
var FBC = FractalBoxCounter.class;
function field(name) {
    var f = FBC.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}
function method(name, types) {
    var m = FBC.getDeclaredMethod(name, Java.to(types, "java.lang.Class[]"));
    m.setAccessible(true);
    return m;
}
var F_SIZES = field("sizes");
var F_BLACK = field("blackBackground");
var F_BOXSIZES = field("boxSizes");
var F_BOXCOUNTSUMS = field("boxCountSums");
var F_MAXBOXSIZE = field("maxBoxSize");
var F_COUNTS = field("counts");
var F_ROI = field("roi");
var F_FOREGROUND = field("foreground");
var F_IMP = field("imp");
var M_FINDMARGINS = method("FindMargins", [ImageProcessor.class]);
var M_COUNT = method("count", [Integer.TYPE, ImageProcessor.class]);

// The remembered statics, captured once so a group that drives `s2ints` cannot leave them moved
// for a later group. Nothing below calls `run`, so nothing writes them — this is the belt.
var SIZES_AT_LOAD = F_SIZES.get(null);
var BLACK_AT_LOAD = F_BLACK.getBoolean(null);

// An instance with `:64-71`'s five assignments made by hand — `run`'s state at `:83`, reached
// without the dialog at `:50`. `maxBoxSize` is `Math.max` against `:37`'s zero over the list,
// which is exactly `:69-70`.
function primed(name, boxSizes, blackBackground) {
    var fbc = new FractalBoxCounter();
    var imp = makeImage(name, 1);
    F_IMP.set(fbc, imp);
    F_BOXSIZES.set(fbc, Java.to(boxSizes, "int[]"));
    F_BOXCOUNTSUMS.set(fbc, JavaArray.newInstance(Float.TYPE, boxSizes.length));
    var maxBoxSize = 0;
    for (var i = 0; i < boxSizes.length; i++)
        maxBoxSize = Math.max(maxBoxSize, boxSizes[i]);
    F_MAXBOXSIZE.setInt(fbc, maxBoxSize);
    F_COUNTS.set(fbc, JavaArray.newInstance(Integer.TYPE, maxBoxSize * maxBoxSize + 1));
    var ip = imp.getProcessor();
    var foreground = blackBackground ? 255 : 0;                    // :77-80
    if (ip.isInvertedLut()) foreground = 255 - foreground;          // :81-82
    F_FOREGROUND.setInt(fbc, foreground);
    return {fbc: fbc, imp: imp, ip: ip, foreground: foreground};
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "specimen", "door", "arg", "black", "size", "state",
               "w", "h", "bits", "in_md5", "outcome", "value", "roi", "fg",
               "counts", "sums", "params", "d", "label", "px_md5", "py_md5",
               "limits", "headings", "note"];
var rows = [];

// A tab-separated cell inside a tab-separated table. `ResultsTable.getColumnHeadings` and
// `getRowAsString` both join with tabs, and `cell` below would flatten them to spaces and
// lose the column boundaries -- so these two are written with `|` and
// `fractal_box_counter_survey` reads them back through the same substitution.
function pipes(s) { return ("" + s).replace(/	/g, "|"); }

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
    return {group: group, specimen: name, w: s.w, h: s.h, bits: s.bits, in_md5: IN_MD5[name]};
}

// ------------------------------------------------------------------ group: statics
// `:33-34` — the two remembered fields, and `:45`'s flag word. These are the values a first
// click gets and they are the only place ij1 writes the defaults down.
step("statics group");
(function () {
    row({group: "statics", door: "field", arg: "sizes", state: "sizes", outcome: "OK",
         value: SIZES_AT_LOAD, note: ":33, static String"});
    row({group: "statics", door: "field", arg: "blackBackground", state: "blackBackground",
         outcome: "OK", value: BLACK_AT_LOAD, note: ":34, static boolean at its initialiser"});
    var bits = {DOES_8G: PlugInFilter.DOES_8G, NO_CHANGES: PlugInFilter.NO_CHANGES,
                DOES_STACKS: PlugInFilter.DOES_STACKS,
                SUPPORTS_MASKING: PlugInFilter.SUPPORTS_MASKING};
    var order = ["DOES_8G", "NO_CHANGES", "DOES_STACKS", "SUPPORTS_MASKING"];
    var flags = new FractalBoxCounter().setup("", makeImage("border", 1));
    for (var bi = 0; bi < order.length; bi++)
        row({group: "statics", door: "bit", arg: order[bi], state: order[bi], outcome: "OK",
             value: bits[order[bi]],
             note: (flags & bits[order[bi]]) !== 0 ? "set" : "clear"});
    row({group: "statics", door: "bit", arg: "sum", state: "sum", outcome: "OK",
         value: PlugInFilter.DOES_8G + PlugInFilter.NO_CHANGES,
         note: "DOES_8G+NO_CHANGES, :45"});
    // The other two dialog literals, which no other group reaches: `:50`'s window title is not
    // the row's label and `:51`'s column count is the only number in the widget call.
    row({group: "statics", door: "literal", arg: "dialogTitle", state: "dialogTitle",
         outcome: "OK", value: "Fractal Box Counter", note: ":50, not the menu label"});
})();

// ------------------------------------------------------------------ group: flags
// `setup(arg, imp)` is two statements and the second is `return DOES_8G+NO_CHANGES` (`:43-46`)
// — no branch, `arg` unread. That is a claim about a body, so it is measured the way one has to
// be: nine arguments crossed with a null image, a single image and a 17-slice stack, and all 27
// rows must carry the same int. A `setup` with a hidden `getStackSize()` test — `Shadows` has
// one at `:16` — would show here as one row that differs.
step("flags group");
(function () {
    var args = ["", "null", "about", "final", "preview", "demo", "wl", "8-bit",
                "notanargument"];
    var states = {"null": 0, n1: 1, n17: 17};
    var stateOrder = ["null", "n1", "n17"];
    for (var ai = 0; ai < args.length; ai++)
        for (var st = 0; st < stateOrder.length; st++) {
            var arg = args[ai] === "null" ? null : args[ai];
            var state = stateOrder[st];
            var base = baseFor("flags", "border");
            base.door = "setup";
            base.state = state;
            base.arg = args[ai];
            try {
                var fbc = new FractalBoxCounter();
                var imp = makeImage("border", states[state]);
                base.value = fbc.setup(arg, imp);
                // `:44` stores the parameter, and a null one stores null — the only observable
                // `setup` has besides its return, and the reason `find_margins` is the method
                // that fails for a `run` with no `setup`.
                base.note = F_IMP.get(fbc) === null ? "imp=null" : "imp=stored";
                base.outcome = "OK";
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
})();

// ------------------------------------------------------------------ group: s2ints
// `s2ints(String)`, `:90-99` — `public`, so it is graded through its own door. The interesting
// half is `StringTokenizer`'s: runs of `", \t"` collapse and no empty token is ever produced,
// which is what makes `"2,,3"` two sizes rather than a parse failure.
//
// **`IJ.log("" + e)` is a Java exception's `toString` reaching a window** whose text
// `command-effects.tsv` grades, so the message is measured here and not guessed. This JRE is
// zulu8; a newer JDK appends `" under radix 10"` to the same string.
step("s2ints group");
(function () {
    for (var i = 0; i < SIZE_STRINGS.length; i++) {
        var s = SIZE_STRINGS[i];
        var base = {group: "s2ints", door: "s2ints", arg: s === "" ? "(empty)" : s,
                    state: "parse"};
        IJ.getErrorMessage();                                      // drain, :868-872
        try {
            var got = new FractalBoxCounter().s2ints(s);
            base.outcome = "OK";
            base.value = got === null ? "null" : intArrayCell(got);
            base.counts = got === null ? "-" : "" + got.length;
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        row(base);
    }
    // And the exception's own `toString`, which `:96` logs. Taken from `Integer.parseInt`
    // directly rather than from the log, because `IJ.log` with no `ij.ImageJ` instance writes to
    // stdout and there is nothing to read back.
    var badTokens = ["abc", "1_0", "99999999999", "2.5", "\u0667", "+7", "-2", "007"];
    for (var bi = 0; bi < badTokens.length; bi++) {
        var t = badTokens[bi];
        var b = {group: "s2ints", door: "parseInt", arg: t, state: "parseInt"};
        try {
            b.value = Integer.parseInt(t);
            b.outcome = "OK";
        } catch (e2) {
            b.outcome = "THREW";
            b.value = "" + e2;
        }
        row(b);
    }
})();

// ------------------------------------------------------------------ group: binary
// `:73`'s `ip.isBinary()` and `:81`'s `ip.isInvertedLut()` — the two predicates that decide
// whether the row proceeds and which phase it measures. `ImageProcessor.isBinary` is
// `return false` with `ByteProcessor.java:1282-1288` the only override, so the 16-bit specimen
// answers false without a pixel being read.
step("binary group");
(function () {
    for (var si2 = 0; si2 < SPECIMEN_ORDER.length; si2++) {
        var name = SPECIMEN_ORDER[si2];
        var base = baseFor("binary", name);
        base.door = "isBinary";
        base.state = "guard";
        var ip = makeProcessor(name);
        base.value = ip.isBinary();
        base.note = "isInvertedLut=" + ip.isInvertedLut();
        // `:77-82` as it would be computed for both checkbox states.
        var fg0 = ip.isInvertedLut() ? 255 : 0;
        var fg1 = ip.isInvertedLut() ? 0 : 255;
        base.fg = fg0 + "|" + fg1;
        base.outcome = "OK";
        row(base);
    }
})();

// ------------------------------------------------------------------ group: margins
// `FindMargins`, `:101-146` — the bounding box of the foreground phase, over both checkbox
// states. Only the `left` scan is bounded (`:112-115`); the other three rely on it, and this
// group is the evidence rather than the argument.
step("margins group");
(function () {
    var blacks = [false, true];
    for (var si3 = 0; si3 < BINARY_SPECIMENS.length; si3++)
        for (var bi2 = 0; bi2 < blacks.length; bi2++) {
            var name = BINARY_SPECIMENS[si3];
            var base = baseFor("margins", name);
            base.door = "FindMargins";
            base.black = blacks[bi2];
            base.state = "fg" + (blacks[bi2] ? 255 : 0);
            try {
                var p = primed(name, [2], blacks[bi2]);
                base.fg = p.foreground;
                IJ.getErrorMessage();
                var ok = M_FINDMARGINS.invoke(p.fbc, p.ip);
                base.value = ok;
                var r = F_ROI.get(p.fbc);
                base.roi = r === null ? "null"
                    : r.x + "," + r.y + "," + r.width + "," + r.height;
                // **Read once.** `IJ.getErrorMessage` clears as it reads (`IJ.java:868-872`),
                // so testing it and then reading it is a null on the second call and a `-` in
                // the cell — which is what this line did until the test that expects the
                // message here went red.
                base.note = IJ.getErrorMessage();
                base.outcome = "OK";
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
})();

// ------------------------------------------------------------------ group: count
// `count(size, ip)`, `:148-187` — one box size over one specimen, after `FindMargins`. The
// answer is the number of boxes that caught at least one foreground pixel.
//
// **`-2` is here and `0` is not.** A negative size leaves `maxBoxSize` at `:37`'s zero, so
// `counts` is `new int[1]` and `:160` throws on the first index; a zero size never advances `x`
// and loops for ever. The header says why the second is named rather than measured.
step("count group");
(function () {
    var blacks = [false, true];
    for (var si4 = 0; si4 < BINARY_SPECIMENS.length; si4++)
        for (var bi3 = 0; bi3 < blacks.length; bi3++)
            for (var zi = 0; zi < BOX_SIZES.length; zi++) {
                var name = BINARY_SPECIMENS[si4], size = BOX_SIZES[zi];
                var base = baseFor("count", name);
                base.door = "count";
                base.black = blacks[bi3];
                base.size = size;
                base.state = "fg" + (blacks[bi3] ? 255 : 0);
                try {
                    var p = primed(name, BOX_SIZES, blacks[bi3]);
                    base.fg = p.foreground;
                    IJ.getErrorMessage();
                    if (!M_FINDMARGINS.invoke(p.fbc, p.ip)) {
                        base.outcome = "OK";
                        base.value = "-";
                        base.note = "FindMargins false: " + IJ.getErrorMessage();
                        row(base);
                        continue;
                    }
                    var r = F_ROI.get(p.fbc);
                    base.roi = r.x + "," + r.y + "," + r.width + "," + r.height;
                    base.value = M_COUNT.invoke(p.fbc, Integer.valueOf(size), p.ip);
                    // The `counts` histogram-of-a-histogram, as far as `maxCount`: this is what
                    // `boxSum` is summed from and the only witness that the walk visited the
                    // boxes it should have.
                    var c = F_COUNTS.get(p.fbc), got = [];
                    for (var k = 0; k <= size * size && k < c.length; k++) got.push(c[k]);
                    base.counts = intArrayCell(got);
                    base.outcome = "OK";
                } catch (e) {
                    base.outcome = "THREW";
                    base.note = "" + e;
                }
                row(base);
            }
    // The negative size, once, on the one specimen: `maxBoxSize` stays 0 so `counts` is length
    // 1 and `:160` is the throw.
    var nb = baseFor("count", "border");
    nb.door = "count"; nb.black = true; nb.size = -2; nb.state = "negative";
    try {
        var pn = primed("border", [-2], true);
        nb.fg = pn.foreground;
        M_FINDMARGINS.invoke(pn.fbc, pn.ip);
        nb.counts = "" + F_COUNTS.get(pn.fbc).length;
        nb.value = M_COUNT.invoke(pn.fbc, Integer.valueOf(-2), pn.ip);
        nb.outcome = "OK";
    } catch (e) {
        nb.outcome = "THREW";
        // A reflected call wraps the real throw; the cause is the measurement.
        nb.note = "" + (e.getCause ? e.getCause() : e);
    }
    row(nb);
})();

// ------------------------------------------------------------------ group: boxcounts
// `doBoxCounts`' loop, `:230-234`, spelled out — the `C<size>` values and the `float` logs that
// feed the fit. **`(float)Math.log(boxSum)` is a single narrowing of a `double` logarithm**, and
// the `sums` column is its bits, because a `float64` log answers a different slope.
step("boxcounts group");
(function () {
    var blacks = [false, true];
    for (var si5 = 0; si5 < BINARY_SPECIMENS.length; si5++)
        for (var bi4 = 0; bi4 < blacks.length; bi4++) {
            var name = BINARY_SPECIMENS[si5];
            var base = baseFor("boxcounts", name);
            base.door = "doBoxCounts";
            base.black = blacks[bi4];
            base.state = "fg" + (blacks[bi4] ? 255 : 0);
            var defaults = [2, 3, 4, 6, 8, 12, 16, 32, 64];
            base.size = defaults.join("+");
            try {
                var p = primed(name, defaults, blacks[bi4]);
                base.fg = p.foreground;
                IJ.getErrorMessage();
                if (!M_FINDMARGINS.invoke(p.fbc, p.ip)) {
                    base.outcome = "OK";
                    base.note = "FindMargins false: " + IJ.getErrorMessage();
                    row(base);
                    continue;
                }
                var r = F_ROI.get(p.fbc);
                base.roi = r.x + "," + r.y + "," + r.width + "," + r.height;
                var sums = F_BOXCOUNTSUMS.get(p.fbc), boxSums = [];
                for (var i = 0; i < defaults.length; i++) {
                    var boxSum = M_COUNT.invoke(p.fbc, Integer.valueOf(defaults[i]), p.ip);   // :231
                    boxSums.push(boxSum);
                    sums[i] = Math.log(boxSum);                              // :233
                }
                base.value = intArrayCell(boxSums);
                base.sums = floatArrayCell(sums);
                base.outcome = "OK";
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
})();

// ------------------------------------------------------------------ group: plot
// `plot()`'s `:190-215`, by hand and stopping one statement short of `new Plot(...)`. The fit,
// the hundred-point line and the two ranges, which is every number `:216-217` would be given.
step("plot group");
(function () {
    var blacks = [false, true];
    for (var si6 = 0; si6 < BINARY_SPECIMENS.length; si6++)
        for (var bi5 = 0; bi5 < blacks.length; bi5++) {
            var name = BINARY_SPECIMENS[si6];
            var base = baseFor("plot", name);
            base.door = "plot";
            base.black = blacks[bi5];
            base.state = "fg" + (blacks[bi5] ? 255 : 0);
            var defaults = [2, 3, 4, 6, 8, 12, 16, 32, 64];
            try {
                var p = primed(name, defaults, blacks[bi5]);
                if (!M_FINDMARGINS.invoke(p.fbc, p.ip)) {
                    base.outcome = "OK";
                    base.note = "FindMargins false, so plot() is never reached";
                    row(base);
                    continue;
                }
                var rp = F_ROI.get(p.fbc);
                base.roi = rp.x + "," + rp.y + "," + rp.width + "," + rp.height;
                var boxCountSums = F_BOXCOUNTSUMS.get(p.fbc);
                for (var i2 = 0; i2 < defaults.length; i2++)
                    boxCountSums[i2] = Math.log(M_COUNT.invoke(p.fbc, Integer.valueOf(defaults[i2]), p.ip));
                // `:190-198`
                var n = defaults.length;
                var sizes = JavaArray.newInstance(Float.TYPE, n);
                for (var i3 = 0; i3 < n; i3++) sizes[i3] = Math.log(defaults[i3]);
                var cf = new CurveFitter(Tools.toDouble(sizes), Tools.toDouble(boxCountSums));
                cf.doFit(CurveFitter.STRAIGHT_LINE);
                var pp = cf.getParams();
                var D = -pp[1];
                base.params = doubleArrayCell(pp);
                base.d = doubleBits(D);
                base.label = "D=" + IJ.d2s(D, 4);
                // `:199-215`
                var px = JavaArray.newInstance(Float.TYPE, 100);
                var py = JavaArray.newInstance(Float.TYPE, 100);
                var a = Tools.getMinMax(sizes);
                var xmin = a[0], xmax = a[1];
                a = Tools.getMinMax(boxCountSums);
                var ymin = a[0], ymax = a[1];
                var inc = (xmax - xmin) / 99.0;
                var tmp = xmin;
                for (var i4 = 0; i4 < 100; i4++) { px[i4] = tmp; tmp += inc; }
                for (var i5 = 0; i5 < 100; i5++) py[i5] = cf.f(pp, px[i5]);
                a = Tools.getMinMax(py);
                ymin = Math.min(ymin, a[0]);
                ymax = Math.max(ymax, a[1]);
                base.px_md5 = floatArrayDigest(px);
                base.py_md5 = floatArrayDigest(py);
                base.limits = [doubleBits(xmin), doubleBits(xmax),
                               doubleBits(ymin), doubleBits(ymax)].join("|");
                base.sums = floatArrayCell(boxCountSums);
                base.counts = floatArrayCell(sizes);
                base.outcome = "OK";
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
})();

// ------------------------------------------------------------------ group: fit
// `CurveFitter`'s `STRAIGHT_LINE` arm on its own, over data the row cannot make — the edges of
// `doRegression:913-931` that no specimen reaches. One `x` value repeated makes the denominator
// at `:915` exactly zero, an empty table makes `sumWeights` zero, and a NaN pair is dropped by
// the constructor at `:162`.
step("fit group");
(function () {
    var cases = [
        {name: "perfect", x: [1, 2, 3, 4], y: [2, 4, 6, 8]},
        {name: "flat", x: [1, 2, 3, 4], y: [7, 7, 7, 7]},
        {name: "onepoint", x: [2.5], y: [1.5]},
        {name: "samex", x: [1, 1, 1], y: [1, 2, 3]},
        {name: "empty", x: [], y: []},
        {name: "nanpair", x: [1, 2, 0 / 0, 4], y: [1, 2, 3, 4]},
        {name: "neginf", x: [1, 2, 3], y: [0, -1 / 0, 1]},
        {name: "descending", x: [0.6931471824645996, 1.0986123085021973,
                                 1.3862943649291992], y: [5.5, 4.7, 4.1]}
    ];
    for (var ci = 0; ci < cases.length; ci++) {
        var c = cases[ci];
        var b = {group: "fit", door: "doFit", arg: c.name, state: "STRAIGHT_LINE"};
        try {
            var cf2 = new CurveFitter(Java.to(c.x, "double[]"), Java.to(c.y, "double[]"));
            cf2.doFit(CurveFitter.STRAIGHT_LINE);
            var p2 = cf2.getParams();
            b.params = doubleArrayCell(p2);
            b.d = doubleBits(-p2[1]);
            b.label = "D=" + IJ.d2s(-p2[1], 4);
            b.value = cf2.getNumParams();
            b.counts = "" + cf2.getXPoints().length;
            b.outcome = "OK";
        } catch (e) {
            b.outcome = "THREW";
            b.note = "" + e;
        }
        row(b);
    }
})();

// ------------------------------------------------------------------ group: rt
// `doBoxCounts:227-232`'s table, without `:237`'s window. **The table is the system one**, so
// the rows accumulate: two clicks with two different box-size lists leave a table whose columns
// are the union of the two and whose cells are empty where a click did not measure that size.
step("rt group");
(function () {
    var rt = ResultsTable.getResultsTable();
    rt.reset();
    var clicks = [{name: "border", sizes: [2, 4, 8]},
                  {name: "carpet", sizes: [3, 9]},
                  {name: "border", sizes: [2, 4, 8]}];
    for (var ci2 = 0; ci2 < clicks.length; ci2++) {
        var click = clicks[ci2];
        var b = baseFor("rt", click.name);
        b.door = "doBoxCounts";
        b.black = true;
        b.size = click.sizes.join("+");
        b.state = "click" + (ci2 + 1);
        try {
            var p = primed(click.name, click.sizes, true);
            M_FINDMARGINS.invoke(p.fbc, p.ip);
            rt.incrementCounter();                                   // :228
            rt.setLabel(p.imp.getShortTitle(), rt.size() - 1);       // :229
            for (var i6 = 0; i6 < click.sizes.length; i6++)
                rt.addValue("C" + click.sizes[i6],
                            M_COUNT.invoke(p.fbc, Integer.valueOf(click.sizes[i6]), p.ip));   // :232
            b.headings = pipes(rt.getColumnHeadings());
            b.value = pipes(rt.getRowAsString(rt.size() - 1));
            b.counts = "" + rt.size();
            b.outcome = "OK";
        } catch (e) {
            b.outcome = "THREW";
            b.note = "" + e;
        }
        row(b);
    }
    // And the `D` column `:236` adds, on a table that already holds the three rows: the only
    // statement below `plot()` whose effect on the table can be reached without a `Plot`.
    var d = {group: "rt", door: "addValue", arg: "D", state: "after plot", outcome: "OK"};
    rt.addValue("D", 1.8927892607143721);
    d.headings = pipes(rt.getColumnHeadings());
    d.value = pipes(rt.getRowAsString(rt.size() - 1));
    d.counts = "" + rt.size();
    d.note = "the value is Math.log(8)/Math.log(3), the carpet's closed form";
    row(d);
    rt.reset();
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
// The two statics, after everything: nothing here calls `run`, so they must be what they were.
envRow("statics.sizes", F_SIZES.get(null));
envRow("statics.blackBackground", F_BLACK.getBoolean(null));
envRow("statics.unmoved", F_SIZES.get(null).equals(SIZES_AT_LOAD)
       && F_BLACK.getBoolean(null) === BLACK_AT_LOAD);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("specimens.binary", BINARY_SPECIMENS.length);
envRow("boxsizes", BOX_SIZES.length);
envRow("sizestrings", SIZE_STRINGS.length);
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

step("wrote " + rows.length + " rows (" + okCount + " OK, " + threwCount + " threw) to " + OUT);
step("prefs: ijPrefs " + IJPREFS_SIZE_BEFORE + " -> " + IJPREFS_SIZE_AFTER +
     " entries, so the run " + (IJPREFS_SIZE_AFTER > 0 ? "DID" : "did NOT") +
     " load this machine's preferences");

System.exit(0);
