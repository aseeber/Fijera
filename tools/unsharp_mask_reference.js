// What ij1 1.54p itself makes of `ij.plugin.filter.UnsharpMask` and the four lines of
// `PlugInFilterRunner` that feed it, on eight specimens chosen to disagree.
//
// Run:
//   .venv/Scripts/python.exe tools/unsharp_mask_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/unsharp_mask_reference.js
//   .venv/Scripts/python.exe tools/unsharp_mask_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/unsharp-mask-reference.tsv` and `-env.tsv`, which
// `tests/test_unsharp_mask.py` reads back and compares cell for cell against PyFiji's own
// `unsharp_mask` and `plugin_filter_runner`. Findings in
// `docs/wayfinder/unsharp-mask-rows.md` ([#448](https://github.com/aseeber/PyFiji/issues/448)).
//
// NOTHING IS OPENED, AND NOTHING PUTS A WINDOW ON THIS DESKTOP
// -----------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin/filter` without a Fiji anywhere, and #89 found the sharp edge: resolving
// `ij.io.Opener` runs a static initialiser that reaches `Prefs.load`, so a reference that
// opens a TIFF has loaded this machine's preferences before it measures anything.
//
// It matters here for the reason it mattered to #87: everything below runs through
// `GaussianBlur.blur1Direction`, which reads `Prefs.getThreads()` at `GaussianBlur.java:277`
// and would otherwise have silently used the team's thread count. **So no file is opened**
// — every specimen is a constructor call — and the env table records `ijPrefs` before and
// after to say the run stayed preference-free rather than promise it.
//
// `showDialog` IS NOT DRIVEN, AND THAT IS A DECISION
// -------------------------------------------------
// `UnsharpMask.showDialog:69` is `new GenericDialog(command)`, a `java.awt.Dialog`, and
// `:77` shows it. Driving it would be the one thing this header promises not to do, so the
// two things behind it are reached the two ways that do not need a peer: the remembered
// defaults are read off the private statics by reflection (`statics` group) and the
// pre-1.38u macro rewrite is the `String` operation it is (`macro` group). What is left
// — `dialogItemChanged`'s veto predicate — takes a live `GenericDialog` to read numbers
// from, so it is **not measured here at all**; `tests/test_unsharp_mask.py` pins it
// against the source text instead and says in as many words that it is a reading.
//
// EIGHT GROUPS
// ------------
//   statics  the two private statics, `sigma` and `weight`, by reflection. These are the
//            defaults a click gets, and the only place ij1 writes them down.
//   flags    `setup(arg, imp)` — one `return flags` with no branch, over nine arguments
//            and three image states, which is what makes "no branch" a measurement.
//   sharpen  the main table: specimen x sigma x weight through `sharpenFloat`, whole
//            image, with the snapshot `CONVERT_TO_FLOAT|SNAPSHOT` would have taken.
//   weight   the arithmetic's own edges — 0, 1 and the two sides of the dialog's clamp.
//            `sharpenFloat` clamps nothing; `weight == 1` divides by zero.
//   roi      a rectangular roi, three shapes. **Partial height and full height take
//            different snapshots**: `GaussianBlur.blurGaussian:177-179` snapshots when
//            `hasRoi && !calledAsPlugin`, and `new GaussianBlur()` at `UnsharpMask.java:47`
//            leaves `calledAsPlugin` false, so a short roi re-snapshots under the filter.
//   nosnap   the same call with no snapshot at all. Expected to throw: `:51` reads
//            `getSnapshotPixels()` and nothing here would have set it.
//   passes   `setNPasses(n)` forwarded to the `GaussianBlur` field, read back by
//            reflection — the only observable `setNPasses` has in this JVM.
//   runner   the four lines of `PlugInFilterRunner.java:249-260` spelled out around the
//            filter, which is the whole row for an 8-, 16- or 24-bit image, plus the
//            direct arm a 32-bit image takes. **The threshold column is why this group
//            exists**: `command-effects.tsv:331` has `img.thr=...>none` on both specimens
//            and the line that clears it is the runner's `setPixels`, not the filter's.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list.

var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var UnsharpMask = Java.type("ij.plugin.filter.UnsharpMask");
var PlugInFilter = Java.type("ij.plugin.filter.PlugInFilter");
var ExtendedPlugInFilter = Java.type("ij.plugin.filter.ExtendedPlugInFilter");
var GaussianBlur = Java.type("ij.plugin.filter.GaussianBlur");
var IJ = Java.type("ij.IJ");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Integer = Java.type("java.lang.Integer");
var Float = Java.type("java.lang.Float");
var Double = Java.type("java.lang.Double");
// **`Long.toHexString` and never `aLong.toString(16)`.** Nashorn converts a Java `long`
// to a JS `Number` — a double — before it can call a JS method on it, so the bottom bits
// of a 64-bit bit pattern are gone before the radix is applied. The static takes the long
// itself, and it is unsigned, so there is no sign to reconcile on the Python side either.
var Long = Java.type("java.lang.Long");
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/unsharp-mask-reference.tsv";
var ENV = REPO + "/docs/wayfinder/unsharp-mask-env.tsv";

// ------------------------------------------------------------------ ambient state
// **Read before anything else** (#89's first rule): `ij.Prefs.ijPrefs` is empty until
// something loads it, and knowing it stayed empty is the whole claim that this run
// measured ij1 rather than this machine's thread count.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var IJ_INSTANCE = IJ.getInstance();

function step(msg) { System.out.println("[unsharp] " + msg); }

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/unsharp_mask_survey.py`'s `SPECIMENS`**, and `in_md5`
// is what says the two agree. A fill is [y0, y1, x0, x1, value]; a value written as
// ["bits", n] is a float32 **bit pattern**, which is the only way to put a chosen NaN
// payload or a negative zero in a specimen and have both languages agree on it.
var SPECIMENS = {
    // 32-bit, non-square so an x/y swap shows, spanning five decades. The unsharp mask
    // is an *amplifying* combination — `1/(1-w)` is 2.5 at the default weight — so a
    // specimen with a hard edge is where the overshoot this filter exists to make lands.
    f32: {bits: 32, h: 24, w: 16, fills: [
        [0, 24, 0, 16, -1000.0], [0, 24, 8, 16, 1000000.0], [5, 6, 3, 4, 0.25],
        [0, 1, 0, 1, -0.5], [12, 16, 4, 10, 0.1]]},
    // A single impulse on a floor of zero: the textbook case, and the one where the
    // negative lobe the subtraction creates is the whole output.
    impulse32: {bits: 32, h: 9, w: 9, fills: [[4, 5, 4, 5, 100.0]]},
    // Constant. `(c - w*c)/(1-w)` is `c` for every finite `c` and every `w != 1`, so this
    // specimen is the control: a blur of a constant is that constant, and the sharpen
    // must give the input back bit for bit.
    flat32: {bits: 32, h: 8, w: 8, fills: [[0, 8, 0, 8, 77.5]]},
    // NaN, both infinities and a negative zero. `inf - inf` inside the convolution makes
    // a NaN of its own, and the subtraction here makes a second one.
    nan32: {bits: 32, h: 8, w: 12, fills: [
        [0, 8, 0, 12, 1.0],
        [3, 4, 4, 5, ["bits", 0x7FC0DEAD]],
        [3, 4, 7, 8, ["bits", 0x7F800000]],
        [5, 6, 2, 3, ["bits", 0xFF800000]],
        [0, 1, 11, 12, ["bits", 0x80000000]],
        [6, 8, 8, 12, 4.0]]},
    // 8-bit, 24x16. A hard vertical edge, an interior impulse and the two corners, which
    // is where ij1's edge-extension rule gives a pixel the most weight.
    plain8: {bits: 8, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 10], [0, 16, 8, 24, 200], [4, 5, 3, 4, 255],
        [0, 1, 0, 1, 255], [15, 16, 23, 24, 0], [8, 12, 12, 18, 60]]},
    // 5x3 — small enough that `reduceBy` hits `length` and `maxRadius` is bumped to 50
    // from a line five pixels long.
    tiny8: {bits: 8, h: 3, w: 5, fills: [
        [0, 3, 0, 5, 20], [1, 2, 1, 2, 250], [0, 3, 3, 4, 90], [0, 1, 4, 5, 0]]},
    // 16-bit with half of it at the ceiling: `ShortProcessor.setPixels` clamps at 65535f
    // after adding 0.5f, and the unsharp overshoot is the only filter here that can reach
    // that clamp from *below* the ceiling as well as at it.
    imp16: {bits: 16, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 65535], [0, 16, 12, 24, 3], [2, 3, 20, 21, 65534],
        [9, 12, 2, 6, 0]]},
    // 24-bit RGB. Three channels through the same `sharpenFloat`, and one pixel at
    // alpha 0, which `ColorProcessor.setPixels`' resetMask must keep.
    rgb: {bits: 24, h: 16, w: 24, fills: [
        [0, 16, 0, 24, 0xFF0A14C8], [0, 16, 12, 24, 0xFFC81400],
        [3, 4, 5, 6, 0xFFFFFFFF], [10, 11, 2, 3, 0x00FFFFFF]]}
};

var SPECIMEN_ORDER = ["f32", "impulse32", "flat32", "nan32", "plain8", "tiny8",
                      "imp16", "rgb"];

// The specimens `sharpenFloat` can be handed directly. `CONVERT_TO_FLOAT` means the
// filter never sees anything else, so the four integer specimens appear only in the
// `runner` group — which is the point that group is making.
var FLOAT_SPECIMENS = ["f32", "impulse32", "flat32", "nan32"];

// Sigmas. `1.0` is the remembered default; `0` skips both directions of the blur, so the
// blurred copy *is* the original and the combination collapses to the identity; `8.6` is
// one step over `GaussianBlur`'s `sigma > 8.5` downscaling threshold.
var SIGMAS = [0.0, 0.4, 1.0, 3.0, 8.6];

// Weights. `0.6` is the remembered default and `0.9` the top of the label's advertised
// range; the rest live in the `weight` group.
var WEIGHTS = [0.6, 0.9];

var ROIS = {
    // Height less than the image's: `blurGaussian`'s `hasRoi` is true, so it snapshots.
    inner: [3, 2, 7, 6],
    // **Full height, partial width.** `hasRoi` tests the height and never the width
    // (`GaussianBlur.java:177`), so this one takes the *other* arm — no snapshot under
    // the filter, and nothing but the caller's to read at `UnsharpMask.java:51`.
    column: [4, 0, 5, 24],
    // One pixel, in the interior.
    point: [9, 8, 1, 1]
};
var ROI_ORDER = ["inner", "column", "point"];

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

// The digest with every NaN rewritten to `0x7fc00000`, and how many distinct payloads
// there were. **The strongest digest that is a property of the algorithm rather than of
// the JIT**: which of two NaNs survives an addition is whichever operand the compiler put
// in the destination register, and #87 measured ij1 answering it two ways at two indices
// of one line. `payloads` is what tells `--compare` whether `out_md5` is answerable for
// the row at all.
function qnanDigest(ip, bits) {
    if (bits != 32) return {md5: pixelDigest(ip, bits), payloads: 0, nan: 0};
    var buf = pixelBytes(ip, bits);
    var n = ip.getPixels().length, seen = {}, payloads = 0, nan = 0;
    for (var i = 0; i < n; i++) {
        var w = buf.getInt(i * 4);
        if ((w & 0x7fffffff) > 0x7f800000) {
            nan++;
            var key = "" + w;
            if (!seen[key]) { seen[key] = true; payloads++; }
            buf.putInt(i * 4, 0x7fc00000 | 0);
        }
    }
    return {md5: md5OfBytes(buf.array()), payloads: payloads, nan: nan};
}

function hexPad(v, digits) {
    var s = Integer.toHexString(v | 0);
    if (s.length > digits) s = s.substring(s.length - digits);
    while (s.length < digits) s = "0" + s;
    return s;
}

// `unsharp_mask_survey.probe_points`: the four corners, the four edge midpoints and the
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
//
// **Float pixels go out as bits and not as decimals**: a NaN has no decimal spelling that
// survives a round trip and `-0.0` and `0.0` share one.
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

// The display range, as the **bits** of the two doubles. `getMin()` on a FloatProcessor is
// "scan if unset, and set it", so reading it is not free of consequence and the order of
// the two reads is ij1's own (`setMinAndMax(fp.getMin(), fp.getMax())`).
function rangeCell(ip) {
    return doubleBits(ip.getMin()) + "|" + doubleBits(ip.getMax());
}

function doubleBits(v) {
    return Long.toHexString(Double.doubleToRawLongBits(v));
}

// ------------------------------------------------------------------ the table
// `arg` is the **input** column, and every group that has an input other than a specimen
// puts it there: `setup`'s argument, `macro`'s option string or sigma, `statics`' field
// name. It is not diffed — `unsharp_mask_survey.RESULT_COLUMNS` is the answer half — which
// is what lets `--compare` drive PyFiji through the same input rather than guess at it.
var COLUMNS = ["group", "specimen", "door", "arg", "sigma", "weight", "roi", "state",
               "w", "h", "bits", "in_md5", "outcome", "out_md5", "qnan_md5",
               "payloads", "nan", "value", "range", "thr", "probe", "note"];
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

// Fill in everything a pixel row records about one processor. **The throw is caught into a
// cell** rather than allowed to end the run: a table with one hole and an `outcome=THREW`
// in it is evidence, and a run that died at row 40 is not.
function recordPixels(base, ip, bits) {
    var q = qnanDigest(ip, bits);
    base.outcome = "OK";
    base.out_md5 = pixelDigest(ip, bits);
    base.qnan_md5 = q.md5;
    base.payloads = q.payloads;
    base.nan = q.nan;
    base.range = rangeCell(ip);
    base.probe = probe(ip, bits);
}

function baseFor(group, name) {
    var s = SPECIMENS[name];
    return {group: group, specimen: name, w: s.w, h: s.h, bits: s.bits,
            in_md5: IN_MD5[name]};
}

// ------------------------------------------------------------------ group: statics
// `private static double sigma = 1.0` and `weight = 0.6` (`UnsharpMask.java:20-21`). These
// are the values a first click gets, they are the only place ij1 writes the defaults down,
// and they are `static` — so the second click in a session gets whatever the first one
// typed. Read by reflection because the field is private and because *reading the dialog's
// initial contents would have needed the dialog*.
step("statics group");
(function () {
    var names = ["sigma", "weight"];
    for (var i = 0; i < names.length; i++) {
        var f = UnsharpMask.class.getDeclaredField(names[i]);
        f.setAccessible(true);
        row({group: "statics", door: "field", arg: names[i], state: names[i],
             outcome: "OK", value: doubleBits(f.getDouble(null)),
             note: "" + f.getDouble(null)});
    }
    // The flag word, as a literal and as its five names. `flags` is `final` and set at the
    // field initialiser (`:22`), so it is the same int before `setup` runs as after.
    var ff = UnsharpMask.class.getDeclaredField("flags");
    ff.setAccessible(true);
    var got = ff.getInt(new UnsharpMask());
    row({group: "statics", door: "field", arg: "flags", state: "flags", outcome: "OK",
         value: got,
         note: "DOES_ALL|SUPPORTS_MASKING|CONVERT_TO_FLOAT|SNAPSHOT|KEEP_PREVIEW"});
    var bits = {DOES_ALL: PlugInFilter.DOES_ALL,
                SUPPORTS_MASKING: PlugInFilter.SUPPORTS_MASKING,
                CONVERT_TO_FLOAT: PlugInFilter.CONVERT_TO_FLOAT,
                SNAPSHOT: PlugInFilter.SNAPSHOT,
                KEEP_PREVIEW: ExtendedPlugInFilter.KEEP_PREVIEW};
    var order = ["DOES_ALL", "SUPPORTS_MASKING", "CONVERT_TO_FLOAT", "SNAPSHOT",
                 "KEEP_PREVIEW"];
    var union = 0;
    for (var bi = 0; bi < order.length; bi++) {
        union |= bits[order[bi]];
        row({group: "statics", door: "bit", arg: order[bi], state: order[bi],
             outcome: "OK", value: bits[order[bi]],
             note: (got & bits[order[bi]]) != 0 ? "set" : "clear"});
    }
    row({group: "statics", door: "bit", arg: "union", state: "union", outcome: "OK",
         value: union,
         note: union == got ? "exactly the flag word" : "NOT the flag word"});
})();

// ------------------------------------------------------------------ group: flags
// `setup(arg, imp)` is `return flags` (`:31-33`) — no branch, both parameters unread. That
// is a claim about a method body, so it is measured the way a claim about a body has to be:
// nine arguments crossed with a null image, a single image and a 17-slice stack, and every
// one of the 27 rows has to carry the same int. A `setup` with a hidden `getStackSize()`
// test — `Shadows` has one at `:16` — would show here as one row that differs.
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
            var base = baseFor("flags", "plain8");
            base.door = "setup";
            base.state = state;
            base.arg = args[ai];
            try {
                var imp = makeImage("plain8", states[state]);
                base.value = new UnsharpMask().setup(arg, imp);
                base.outcome = "OK";
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
})();

// ------------------------------------------------------------------ group: sharpen
// The main table. `sharpenFloat(fp, sigma, weight)` with a snapshot already on the
// processor, which is the state `PlugInFilterRunner.java:252` leaves it in for a filter
// carrying `SNAPSHOT`.
//
// **`sigma == 0` is in the list because it is the identity and nothing says so.**
// `blurFloat` skips a direction whose sigma is not positive (`:206`, `:209`), so the
// "blurred" copy is the input, and `(s - w*s)/(1-w)` is `s` for every `w != 1`. The row
// that proves the combination is an affine one is the row where the blur does nothing.
step("sharpen group");
(function () {
    for (var si = 0; si < FLOAT_SPECIMENS.length; si++)
        for (var gi = 0; gi < SIGMAS.length; gi++)
            for (var wi = 0; wi < WEIGHTS.length; wi++) {
                var name = FLOAT_SPECIMENS[si];
                var base = baseFor("sharpen", name);
                base.door = "sharpenFloat";
                base.sigma = SIGMAS[gi];
                base.weight = WEIGHTS[wi];
                try {
                    var fp = makeProcessor(name);
                    fp.snapshot();
                    new UnsharpMask().sharpenFloat(fp, SIGMAS[gi], WEIGHTS[wi]);
                    recordPixels(base, fp, 32);
                } catch (e) {
                    base.outcome = "THREW";
                    base.note = "" + e;
                }
                row(base);
            }
})();

// ------------------------------------------------------------------ group: weight
// `sharpenFloat` clamps nothing. `showDialog:71-72` is where `weight` is forced into
// `[0, 0.99]` and `:70` is where `sigma` is made positive — both above the dialog, so a
// caller reaching the public method directly gets the arithmetic raw.
//
// `weight == 1` is the interesting one: `(s - 1*b)/(1 - 1)` is a division by float zero,
// which in Java is an infinity or a NaN and not an exception. `weight == 0` is the second
// identity in this table, and it is a different identity from `sigma == 0` — that one made
// the blur a no-op, this one makes the mask weightless.
step("weight group");
(function () {
    var ws = [0.0, 0.01, 0.5, 0.99, 1.0, 1.5, -0.5];
    var names = ["impulse32", "flat32"];
    for (var ni = 0; ni < names.length; ni++)
        for (var wi = 0; wi < ws.length; wi++) {
            var name = names[ni];
            var base = baseFor("weight", name);
            base.door = "sharpenFloat";
            base.sigma = 1.0;
            base.weight = ws[wi];
            try {
                var fp = makeProcessor(name);
                fp.snapshot();
                new UnsharpMask().sharpenFloat(fp, 1.0, ws[wi]);
                recordPixels(base, fp, 32);
            } catch (e) {
                base.outcome = "THREW";
                base.note = "" + e;
            }
            row(base);
        }
    // And a negative sigma, which `Math.abs` at `:70` would have caught above the dialog.
    // `makeGaussianKernel` is reached with it; the row says what comes out.
    var b = baseFor("weight", "impulse32");
    b.door = "sharpenFloat"; b.sigma = -1.0; b.weight = 0.6; b.state = "negative sigma";
    try {
        var nfp = makeProcessor("impulse32");
        nfp.snapshot();
        new UnsharpMask().sharpenFloat(nfp, -1.0, 0.6);
        recordPixels(b, nfp, 32);
    } catch (e) {
        b.outcome = "THREW"; b.note = "" + e;
    }
    row(b);
})();

// ------------------------------------------------------------------ group: roi
// Three roi shapes, and the `state` column is which snapshot the row ran on.
//
// `sharpenFloat` builds its own `GaussianBlur` at `:47`, so `calledAsPlugin` is false and
// `blurGaussian:177-179` snapshots whenever `hasRoi`. `hasRoi` tests the **height** only,
// so `inner` and `point` re-snapshot under the filter and `column` — full height, five
// columns wide — does not. Both arms end at `:51` reading `getSnapshotPixels()`, and the
// question this group answers is whether they read the same array.
//
// `caller` takes the snapshot the runner would have taken; `filter` leaves it to the blur
// and is the arm that throws for `column`, because nothing snapshotted at all.
step("roi group");
(function () {
    var names = ["f32", "impulse32"];
    var states = ["caller", "filter"];
    for (var ni = 0; ni < names.length; ni++)
        for (var ri = 0; ri < ROI_ORDER.length; ri++)
            for (var st = 0; st < states.length; st++) {
                var name = names[ni], rn = ROI_ORDER[ri], r = ROIS[rn];
                var s = SPECIMENS[name];
                if (r[0] + r[2] > s.w || r[1] + r[3] > s.h) continue;
                var base = baseFor("roi", name);
                base.door = "sharpenFloat";
                base.sigma = 1.0;
                base.weight = 0.6;
                base.roi = rn;
                base.state = states[st];
                try {
                    var fp = makeProcessor(name);
                    fp.setRoi(r[0], r[1], r[2], r[3]);
                    if (states[st] === "caller") fp.snapshot();
                    new UnsharpMask().sharpenFloat(fp, 1.0, 0.6);
                    recordPixels(base, fp, 32);
                } catch (e) {
                    base.outcome = "THREW";
                    base.note = "" + e;
                }
                row(base);
            }
})();

// ------------------------------------------------------------------ group: nosnap
// The whole image, no roi, no snapshot. `hasRoi` is false so the blur takes none either,
// and `:51` reads a null. **This is the row that says why `SNAPSHOT` is in the flag word**:
// without the runner's `fp.snapshot()` the filter does not compute something wrong, it
// throws.
step("nosnap group");
(function () {
    for (var si = 0; si < FLOAT_SPECIMENS.length; si++) {
        var name = FLOAT_SPECIMENS[si];
        var base = baseFor("nosnap", name);
        base.door = "sharpenFloat";
        base.sigma = 1.0;
        base.weight = 0.6;
        base.state = "no snapshot";
        try {
            var fp = makeProcessor(name);
            new UnsharpMask().sharpenFloat(fp, 1.0, 0.6);
            recordPixels(base, fp, 32);
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        row(base);
    }
})();

// ------------------------------------------------------------------ group: passes
// `setNPasses(n)` creates the `GaussianBlur` if `sharpenFloat` has not (`:95-98`) and
// forwards to it, where it becomes `2 * nChannels * n` (`GaussianBlur.java:123-126`) with
// `nChannels` at its field initialiser of 1 — the blur's own `showDialog` is what would
// have set it to 3, and UnsharpMask never calls it. So the RGB row of the `runner` group
// below reports the same pass count as the grey one, three times.
//
// The `gb` field is read back by reflection: `nPasses` is package-private on
// `GaussianBlur` and there is no accessor. `null` means `setNPasses` was never called and
// `sharpenFloat` has not run either, which is the state a fresh instance is in.
step("passes group");
(function () {
    var gbField = UnsharpMask.class.getDeclaredField("gb");
    gbField.setAccessible(true);
    var npField = GaussianBlur.class.getDeclaredField("nPasses");
    npField.setAccessible(true);
    function readPasses(um) {
        var gb = gbField.get(um);
        return gb === null ? "null" : npField.getInt(gb);
    }
    var ns = [0, 1, 2, 3, 17];
    // fresh, before anything
    row({group: "passes", door: "setNPasses", arg: "fresh", state: "fresh",
         outcome: "OK", value: readPasses(new UnsharpMask()),
         note: "gb is created lazily in two places, :47 and :96"});
    for (var i = 0; i < ns.length; i++) {
        var um = new UnsharpMask();
        um.setNPasses(ns[i]);
        row({group: "passes", door: "setNPasses", arg: "" + ns[i],
             state: "n" + ns[i], outcome: "OK",
             value: readPasses(um), note: "2 * nChannels(1) * " + ns[i]});
    }
    // and after a sharpen, which is where `blurGaussian:180`'s `if (nPasses<=1)` can fire
    var um0 = new UnsharpMask();
    um0.setNPasses(0);
    var fp0 = makeProcessor("impulse32");
    fp0.snapshot();
    um0.sharpenFloat(fp0, 1.0, 0.6);
    row({group: "passes", door: "setNPasses", arg: "0", state: "n0 then sharpen",
         outcome: "OK", value: readPasses(um0),
         note: "blurGaussian:180 recomputes when nPasses<=1"});
    var um1 = new UnsharpMask();
    var fp1 = makeProcessor("impulse32");
    fp1.snapshot();
    um1.sharpenFloat(fp1, 1.0, 0.6);
    row({group: "passes", door: "sharpenFloat", arg: "-", state: "sharpen only",
         outcome: "OK", value: readPasses(um1),
         note: "gb created at :47, nPasses untouched at its 2"});
})();

// ------------------------------------------------------------------ group: macro
// `showDialog:61-68` and `:79`, the pre-1.38u compatibility rule, split across the method:
// an options string containing `gaussian=` is rewritten to `radius=` and `sigma` is then
// divided by 2.5 on the way out. Both halves are `String` and `double` work, so they are
// reachable without the dialog between them.
//
// **The test is `indexOf("gaussian=") >= 0` and the rewrite is `replaceAll`**, so an option
// string naming `gaussian` twice has both rewritten and one naming `gaussian` without the
// `=` has neither — measured rather than reasoned, because `replaceAll` takes a *regular
// expression* and the difference would not show in a hand-read.
step("macro group");
(function () {
    var cases = ["gaussian=2.5 mask=0.60",
                 "radius=2.5 mask=0.60",
                 "gaussian=1 gaussian=2",
                 "gaussian 2.5",
                 "mask=0.6 gaussian=3 stack",
                 "GAUSSIAN=2.5",
                 ""];
    for (var i = 0; i < cases.length; i++) {
        var opt = cases[i];
        var old = opt.indexOf("gaussian=") >= 0;
        row({group: "macro", door: "showDialog", arg: opt === "" ? "(empty)" : opt,
             state: old ? "oldMacro" : "modern", outcome: "OK",
             value: old ? ("" + opt).replace(/gaussian=/g, "radius=") : opt,
             note: opt === "" ? "(empty)" : opt});
    }
    // `:79`, `sigma /= 2.5` — the second half, as the arithmetic it is. The bits, because
    // 2.5 divides exactly only for dyadic numerators and the reader should see that.
    var sigmas = [1.0, 2.5, 0.6, 8.6];
    for (var j = 0; j < sigmas.length; j++)
        row({group: "macro", door: "showDialog", arg: "" + sigmas[j],
             state: "sigma/2.5", outcome: "OK",
             value: doubleBits(sigmas[j] / 2.5),
             note: sigmas[j] + " -> " + (sigmas[j] / 2.5)});
})();

// ------------------------------------------------------------------ group: runner
// `PlugInFilterRunner.java:247-262` written out around the filter — the four lines that are
// the whole of what `CONVERT_TO_FLOAT|SNAPSHOT` means:
//
//     fp = ip.toFloat(i, fp);
//     if ((flags&SNAPSHOT)!=0) fp.snapshot();
//     theFilter.run(fp);                  // == sharpenFloat(fp, sigma, weight)
//     ip.setPixels(i, fp);
//
// `convertToFloat` is `(flags&CONVERT_TO_FLOAT)!=0 && !(ip instanceof FloatProcessor)`
// (`:241`), so a 32-bit image takes the **other** arm: no conversion, no per-channel loop,
// and the snapshot comes from `:243-245` instead. Both arms are here and `state` is which.
//
// **The `thr` column is the point.** `command-effects.tsv:331` records `img.thr=51-199>none`
// on specimen A and `61259-62009>none` on B — this row clears the image's threshold, on
// both. The filter cannot be what does it: it is handed a FloatProcessor that the runner
// made and never sees the ByteProcessor at all. Every row here sets a threshold before the
// four lines and reads `getMinThreshold()` after, which is what turns that into a
// measurement of `setPixels` rather than an inference about it.
step("runner group");
(function () {
    var names = ["plain8", "tiny8", "imp16", "rgb", "f32", "impulse32"];
    for (var ni = 0; ni < names.length; ni++) {
        var name = names[ni], s = SPECIMENS[name];
        var floatArm = s.bits != 32;
        var base = baseFor("runner", name);
        base.door = floatArm ? "toFloat+sharpenFloat+setPixels" : "sharpenFloat";
        base.state = floatArm ? "float arm" : "direct arm";
        base.sigma = 1.0;
        base.weight = 0.6;
        try {
            var ip = makeProcessor(name);
            // A threshold the row has to clear. `NO_LUT_UPDATE` so that setting it does
            // not itself build a LUT — and min != max, which is what keeps
            // `PlugInFilterRunner:123`'s `resetBinaryThreshold` a no-op and leaves
            // `setPixels` as the only candidate.
            var lo = s.bits == 8 ? 51 : s.bits == 16 ? 61259 : 1.0;
            var hi = s.bits == 8 ? 199 : s.bits == 16 ? 62009 : 2.0;
            var settable = s.bits == 8 || s.bits == 16 || s.bits == 32;
            if (settable) ip.setThreshold(lo, hi, ImageProcessor.NO_LUT_UPDATE);
            base.note = settable ? ("thr " + lo + "-" + hi + " before") : "no threshold";
            var um = new UnsharpMask();
            if (floatArm) {
                var fp = null;
                for (var i = 0; i < ip.getNChannels(); i++) {
                    fp = ip.toFloat(i, fp);
                    fp.snapshot();                      // :252, the SNAPSHOT flag
                    um.sharpenFloat(fp, 1.0, 0.6);      // :254, run(fp)
                    ip.setPixels(i, fp);                // :260
                }
            } else {
                ip.snapshot();                          // :243-245, the non-float arm
                um.sharpenFloat(ip, 1.0, 0.6);          // :266
            }
            recordPixels(base, ip, s.bits);
            base.thr = ip.getMinThreshold() == ImageProcessor.NO_THRESHOLD
                       ? "none" : ("" + ip.getMinThreshold());
        } catch (e) {
            base.outcome = "THREW";
            base.note = "" + e;
        }
        row(base);
    }
})();

// ------------------------------------------------------------------ write
var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var wi2 = 0; wi2 < rows.length; wi2++) {
    w.write(rows[wi2] + "\n");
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
envRow("threads", Prefs.getThreads());
envRow("specimens", SPECIMEN_ORDER.length);
envRow("specimens.float", FLOAT_SPECIMENS.length);
envRow("sigmas", SIGMAS.length);
envRow("weights", WEIGHTS.length);
envRow("rois", ROI_ORDER.length);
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
