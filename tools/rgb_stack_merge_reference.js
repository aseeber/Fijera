// What ij1 1.54p itself makes of `RGBStackMerge`, on eleven specimens chosen to disagree.
//
// Run:
//   python tools/rgb_stack_merge_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/rgb_stack_merge_reference.js
//   python tools/rgb_stack_merge_survey.py --compare
//
// Writes `docs/wayfinder/rgb-stack-merge-reference.tsv` and `-env.tsv`, which
// `tests/test_rgb_stack_merge.py` reads back and compares cell for cell against PyFiji's
// own `rgb_stack_merge`. Findings in `docs/wayfinder/rgb-stack-merge.md` (#90).
//
// NOTHING IS OPENED, AND THIS SUBJECT READS NO PREFERENCE AT ALL
// --------------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin` with no Fiji anywhere, and #89's correction explains why resolving
// `ij.io.Opener` would load this machine's `IJ_Prefs.txt` before anything is measured.
//
// #87's subject read `Prefs.getThreads()` and #88's used it as a **divisor**. This one
// reads no preference on any path the reference drives: `mergeChannels` is
// `new RGBStackMerge()` and `mergeHyperstacks`, and neither that nor `mergeStacks`,
// `getPixels`, `invert`, `isDuplicate`, `getInitialNames` or
// `CompositeConverter.makeComposite` mentions `Prefs`. So the env table's job here is to
// say the run stayed preference-free **by measurement** rather than to record which value
// it took — #88's rule extended one hop further, to every class the *specimens* travel
// through: `ij.ImagePlus`, `ij.ImageStack`, `ij.CompositeImage`, `ij.process.LUT`,
// `ij.process.ColorProcessor` and `ij.gui.NewImage` (`ImageStack.create`'s route, whose
// five static field initialisers are `Prefs.getInt` calls).
//
// NOTHING IS SHOWN EITHER, WHICH IS A SEPARATE PROMISE
// ---------------------------------------------------
// `imp.show()` reaches `WindowManager` and `ImageJ`, so no specimen and no result is ever
// shown. That is what confines the reference to the two static doors (`mergeChannels`,
// `mergeStacks`) plus the private decisions reachable by reflection, and it is why the
// row's own `mergeStacks()` — a `GenericDialog` over `WindowManager.getIDList()` — is
// measured here only as the *decisions* it makes and not as a click.
//
// SEVEN GROUPS
// ------------
//   names    `getInitialNames(titles)`, private, by reflection. The seven Choice defaults
//            the dialog opens on, and the only stateful thing in the class: `getName` is
//            called for channels 1..7 in order against one `firstChannelName` and one
//            `autoFillDisabled`, both of which channel 1 can set for every later channel.
//   merge    `mergeChannels(images, keep)`, the public static — **smFRETanalyzer's one
//            call**, at `[target, null, source]` with `keep=false`. The hole in the array
//            is the thing to get right: the channels compact but the *colours* are read
//            at the original index, so a merge of C1 and C3 is red and **blue**.
//   sources  the same call, then every source image re-read. `mergeHyperstacks` with
//            `keep=false` calls `stacks[c].deleteSlice(1)` once per plane, so the static
//            **empties the stacks it was given** — and `getStackSize()` still says 1.
//   stacks   `mergeStacks(w, h, d, red, green, blue, keep)`, the seven-argument instance
//            method, driven with **nulls** (the shared `blank` array, which `filterRGB`
//            can never reach), an inverting LUT (the `invert` arm), a 16- and a 32-bit
//            stack (the `convertToByte` arm) and the same stack twice (the aliasing
//            guards at `:390-392`).
//   composite `CompositeConverter.makeComposite`, which the row calls when the sources are
//            RGB and Create-composite is ticked, plus its `null` for every other depth.
//   lut      `LUT.createLutFromColor` for the seven default colours and
//            `ImageProcessor.isColorLut` for the palettes `mergeHyperstacks` scans.
//   duplicate `isDuplicate`, private, by reflection — the whole of the decision that sends
//            a repeated `ImagePlus` through `imp.duplicate()`.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list. And `Method.invoke`
// takes `Object...`, so a JS number arrives as a `Double`: an `int` parameter needs
// `Integer.valueOf` and a `boolean` one `Boolean.valueOf`.
//
// **A reflected method whose one parameter is an array needs the varargs box built by
// hand.** `INITIAL_NAMES.invoke(merge, titles)` **spreads** the `String[]` across
// `invoke`'s varargs, so a four-title case arrives as four arguments and Java answers
// `IllegalArgumentException: wrong number of arguments` — seventeen rows of this reference
// on its first run, every one of them looking like a bug in the subject. Allocate a real
// `Object[1]`, put the array in it, and pass that. #88 never met this because both of its
// reflected methods take scalars.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before anything else**, because it cannot be read twice in one JVM (#89's
// first rule). Nothing below is expected to load the file; the point is to say so with
// a pair of measurements rather than with a paragraph.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var PROPS_FIELD = Prefs.class.getDeclaredField("props");
PROPS_FIELD.setAccessible(true);

var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();
var PROPS_SIZE_BEFORE = PROPS_FIELD.get(null).size();

var ImageStack = Java.type("ij.ImageStack");
var ImagePlus = Java.type("ij.ImagePlus");
var CompositeImage = Java.type("ij.CompositeImage");
var LUT = Java.type("ij.process.LUT");
var RGBStackMerge = Java.type("ij.plugin.RGBStackMerge");
var CompositeConverter = Java.type("ij.plugin.CompositeConverter");
var Color = Java.type("java.awt.Color");
var Boolean = Java.type("java.lang.Boolean");
var Integer = Java.type("java.lang.Integer");
var Long = Java.type("java.lang.Long");
var Double = Java.type("java.lang.Double");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/rgb-stack-merge-reference.tsv";
var ENV = REPO + "/docs/wayfinder/rgb-stack-merge-env.tsv";

// `getInitialNames` and `isDuplicate` are private instance methods, and rebuilding either
// in the script would have measured the script. `getName` is reached only *through*
// `getInitialNames`, on purpose: its two mutable fields make the seven calls one
// measurement rather than seven.
var INITIAL_NAMES = RGBStackMerge.class.getDeclaredMethod(
    "getInitialNames", Java.type("java.lang.String[]").class);
INITIAL_NAMES.setAccessible(true);
var IS_DUPLICATE = RGBStackMerge.class.getDeclaredMethod(
    "isDuplicate", Integer.TYPE, Java.type("ij.ImagePlus[]").class);
IS_DUPLICATE.setAccessible(true);

// `RGBStackMerge.ignoreLuts` is the field that decides, inside `mergeHyperstacks`,
// whether a source's own palette survives (`:332`). The static door never sets it, so it
// is the field initialiser **false** on every row this reference drives — read back per
// row rather than asserted, because a `mergeStacks()` click *does* set it.
var IGNORE_LUTS = RGBStackMerge.class.getDeclaredField("ignoreLuts");
IGNORE_LUTS.setAccessible(true);

// `CompositeImage.lut[]` is the per-channel palette store, package-private (`:26`).
// `getChannelLut(c)` is public and is the readable end, so no reflection is owed —
// but `nChannels` worth of them is what a merge's whole colour decision comes to.

// ------------------------------------------------------------------ the specimens
// **The same fill recipe as `tools/rgb_stack_merge_survey.py`'s `SPECIMENS`**, and
// `in_md5` is what says the two agree. A fill is [z0, z1, y0, y1, x0, x1, value]; a value
// written as ["bits", n] is a float32 **bit pattern**.
//
// `title` is part of the specimen and not decoration: `mergeHyperstacks` derives the
// result's title from `images[0]`'s (`:313-317`) and `getInitialNames` scans the titles
// for `C1`..`C7` and for the seven colour words.
//
// `dims` is [nc, nz, nt] where the specimen is a hyperstack, and `lut` is `"invert"` or a
// colour name where the specimen carries a palette other than the grey ramp.
var SPECIMENS = {
    // The smFRET shape: two 8-bit single planes, target and transformed source. Their
    // titles are what `smFRETChannelMapper` leaves on them, which is not a `C1-` name.
    tgt8: {bits: 8, d: 1, h: 4, w: 5, title: "target", fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255],
        [0, 1, 3, 4, 0, 1, 0]]},
    src8: {bits: 8, d: 1, h: 4, w: 5, title: "transformed source", fills: [
        [0, 1, 0, 4, 0, 5, 90], [0, 1, 2, 4, 0, 5, 3], [0, 1, 0, 1, 4, 5, 250]]},
    // A third and fourth 8-bit plane, so a merge can have four, five, six or seven
    // channels and reach `defaultColors`' white, cyan, magenta and yellow.
    thr8: {bits: 8, d: 1, h: 4, w: 5, title: "C3-cells", fills: [
        [0, 1, 0, 4, 0, 5, 128], [0, 1, 1, 3, 2, 4, 1]]},
    fou8: {bits: 8, d: 1, h: 4, w: 5, title: "C4-cells", fills: [
        [0, 1, 0, 4, 0, 5, 7], [0, 1, 0, 2, 0, 2, 255]]},
    fiv8: {bits: 8, d: 1, h: 4, w: 5, title: "C5-cells", fills: [
        [0, 1, 0, 4, 0, 5, 33]]},
    // Two 8-bit **stacks** of three slices, whose titles start `C1-` and `C2-` so the
    // merged title takes `substring(3)` rather than the literal `"Composite"`.
    stk8: {bits: 8, d: 3, h: 3, w: 4, title: "C1-movie.tif", fills: [
        [0, 3, 0, 3, 0, 4, 20], [0, 1, 0, 3, 0, 4, 5], [2, 3, 0, 3, 0, 4, 255],
        [1, 2, 1, 2, 2, 3, 128]]},
    stk8b: {bits: 8, d: 3, h: 3, w: 4, title: "C2-movie.tif", fills: [
        [0, 3, 0, 3, 0, 4, 60], [1, 2, 0, 3, 0, 4, 0], [0, 1, 2, 3, 3, 4, 200]]},
    // 16-bit and 32-bit, so the bit-depth guard at `:153-156` and `getPixels`'
    // `convertToByte(true)` arm at `:432-434` both have a case. The float one carries a
    // NaN, a negative number and 1e6 — `convertToByte` scales to the processor's own
    // display range, so the range is part of what is measured.
    s16: {bits: 16, d: 1, h: 4, w: 5, title: "C1-16bit", fills: [
        [0, 1, 0, 4, 0, 5, 1000], [0, 1, 0, 4, 3, 5, 65535], [0, 1, 2, 3, 1, 2, 0]]},
    f32: {bits: 32, d: 1, h: 4, w: 5, title: "C2-32bit", fills: [
        [0, 1, 0, 4, 0, 5, -1000.0], [0, 1, 0, 4, 2, 5, 1000000.0],
        [0, 1, 1, 2, 1, 2, 0.25], [0, 1, 3, 4, 4, 5, ["bits", 0x7FC0DEAD]]]},
    // 24-bit RGB with one alpha-0 voxel, for the `isRGB` branches and for `getChannel`.
    rgb: {bits: 24, d: 1, h: 4, w: 5, title: "RGB blue", fills: [
        [0, 1, 0, 4, 0, 5, 0xFF0A14C8], [0, 1, 0, 4, 3, 5, 0xFFC81400],
        [0, 1, 1, 2, 1, 2, 0xFFFFFFFF], [0, 1, 2, 3, 2, 3, 0x00FFFFFF]]},
    // A one-channel hyperstack, 3 slices x 2 frames. `mergeHyperstacks`' triple loop is
    // `t` outermost, `z`, then `c` — so a merge of two of these interleaves the channels
    // *within* each (t, z) and the slice order is the thing to get right.
    hyp8: {bits: 8, d: 6, h: 3, w: 4, title: "C1-hyper", dims: [1, 3, 2], fills: [
        [0, 6, 0, 3, 0, 4, 11], [0, 1, 0, 3, 0, 4, 1], [1, 2, 0, 3, 0, 4, 2],
        [2, 3, 0, 3, 0, 4, 3], [3, 4, 0, 3, 0, 4, 4], [4, 5, 0, 3, 0, 4, 5],
        [5, 6, 0, 3, 0, 4, 250]]},
    hyp8b: {bits: 8, d: 6, h: 3, w: 4, title: "C2-hyper", dims: [1, 3, 2], fills: [
        [0, 6, 0, 3, 0, 4, 70], [0, 3, 1, 2, 1, 3, 0], [3, 6, 0, 1, 0, 4, 255]]},
    // An 8-bit plane carrying an **inverting** LUT, which is the only way to reach
    // `mergeStacks`' three `isInvertedLut()` tests and the `invert` at `:442-448`.
    inv8: {bits: 8, d: 1, h: 4, w: 5, title: "inverted red", lut: "invert", fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255],
        [0, 1, 3, 4, 0, 1, 0]]},
    // And one carrying a **colour** LUT, which makes `mergeHyperstacks`' `allGrayLuts`
    // scan false — so *every* channel keeps its own palette rather than being recoloured.
    col8: {bits: 8, d: 1, h: 4, w: 5, title: "cyan channel", lut: "cyan", fills: [
        [0, 1, 0, 4, 0, 5, 40], [0, 1, 2, 4, 1, 3, 190]]}
};

var SPECIMEN_ORDER = ["tgt8", "src8", "thr8", "fou8", "fiv8", "stk8", "stk8b", "s16",
                      "f32", "rgb", "hyp8", "hyp8b", "inv8", "col8"];

// The seven `defaultColors` of `mergeHyperstacks` (`:271`), by name, so a `lut:` recipe
// can name one. `Color.white` and not `Color.gray` is channel 4, which is why the dialog
// says `C4 (gray)` and the composite shows white — two words for one channel.
var COLORS = {red: Color.red, green: Color.green, blue: Color.blue, white: Color.white,
              cyan: Color.cyan, magenta: Color.magenta, yellow: Color.yellow};

function fillValue(v) {
    // ["bits", n] is a float32 bit pattern. A plain number is itself.
    if (v instanceof Array) return Java.type("java.lang.Float").intBitsToFloat(v[1] | 0);
    return v;
}

// A fresh `ImagePlus` per row. Built through `ImageStack.create` and `setVoxel` rather
// than by handing arrays to `addSlice`, so the specimen goes in through the same coercion
// a merged stack's pixels come out through — #88's rule, and the one that caught its own
// first bug at `in_md5`.
//
// **`| 0` for RGB.** `setVoxel`'s 24-bit arm is a bare `(int)value` and a Java narrowing
// cast saturates, so an unsigned `0xFF0A14C8` arriving as a Nashorn 4279240904.0 would
// come out `Integer.MAX_VALUE`. `| 0` is JS's ToInt32, the signed pattern a Java caller
// would have written.
function makeStack(name) {
    var s = SPECIMENS[name];
    var st = ImageStack.create(s.w, s.h, s.d, s.bits);
    for (var fi = 0; fi < s.fills.length; fi++) {
        var f = s.fills[fi], v = fillValue(f[6]);
        if (s.bits == 24) v = v | 0;
        for (var z = f[0]; z < f[1]; z++)
            for (var y = f[2]; y < f[3]; y++)
                for (var x = f[4]; x < f[5]; x++)
                    st.setVoxel(x, y, z, v);
    }
    return st;
}

function makeImage(name) {
    var s = SPECIMENS[name];
    var imp = new ImagePlus(s.title, makeStack(name));
    if (s.dims) imp.setDimensions(s.dims[0], s.dims[1], s.dims[2]);
    if (s.lut) {
        var ip = imp.getProcessor();
        if (s.lut === "invert") {
            // `ImageProcessor.invertLut` (`:1093-1105`) reverses the ramp in place, which
            // is what `Image ▸ Lookup Tables ▸ Invert LUT` does and what makes
            // `isInvertedLut()` true. Not the same thing as inverting the pixels.
            ip.invertLut();
        } else {
            ip.setColorModel(LUT.createLutFromColor(COLORS[s.lut]));
        }
    }
    return imp;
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

// The stack's bytes, little-endian, slice 1 first — the same bytes numpy's `tobytes()`
// produces for a `(depth, height, width)` array.
//
// **Every put is a bulk put**, and that is not an optimisation: reading `px[i]` in Nashorn
// converts the element to a JS `double` and back, and a float NaN's payload is not
// guaranteed to survive that round trip. `f32` carries `0x7fc0dead` precisely so that
// `getPixels`' `convertToByte` arm can be measured on a NaN, so the instrument must not be
// the thing that canonicalises it.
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
        // A view's position is independent of the backing buffer's.
        if (bits != 8) buf.position(buf.position() + n * per);
    }
    return buf;
}

function stackDigest(st) {
    if (st === null || st.size() === 0) return "-";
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

// The nine probes, at coordinates computed from the shape alone — the same
// `probe_points` the survey computes. Read out of the byte buffer, for the reason above.
function probeOf(st) {
    if (st === null || st.size() === 0) return "-";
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

// A `LUT`'s 768 planar bytes, digested. `getBytes()` returns null for a map size other
// than 256, so this says which of those two a palette is.
function lutDigest(lut) {
    if (lut === null) return "-";
    var b = lut.getBytes();
    if (b === null) return "notsize256";
    return md5OfBytes(b);
}

// The whole colour decision of a merge, as one cell: per channel, the palette digest and
// the range that travels with it (`LUT.min`/`LUT.max`, which is ij1 keeping the display
// range *inside* the colour model — `LUT.java:11`).
function channelLuts(imp) {
    if (!imp.isComposite()) return "-";
    var ci = imp, out = [];
    for (var c = 1; c <= imp.getNChannels(); c++) {
        var lut = ci.getChannelLut(c);
        out.push(lutDigest(lut) + "@" + js(lut.min) + ":" + js(lut.max));
    }
    return out.join("|");
}

function js(x) {
    // Nashorn's own printing of a double, which the survey's `_js` reproduces.
    return String(x);
}

function d64(x) {
    return hex16(Double.doubleToRawLongBits(x));
}

// Everything a merged `ImagePlus` is, as a row's cells. Read in an order that touches
// nothing: `getStack()` is called **last**, because on a single-plane image it builds and
// *caches* a one-slice stack (`ImagePlus.java:1769-1786`) and sets `oneSliceStack`.
function imageCells(imp) {
    if (imp === null) return {outcome: "NULL"};
    var o = {outcome: "OK"};
    o.title = imp.getTitle();
    o.dims = imp.getNChannels() + "/" + imp.getNSlices() + "/" + imp.getNFrames();
    o.stacksize = imp.getStackSize();
    o.bits = imp.getBitDepth();
    o.composite = imp.isComposite() ? "true" : "false";
    o.mode = imp.isComposite() ? String(imp.getMode()) : "-";
    o.hyper = imp.getOpenAsHyperStack() ? "true" : "false";
    o.customluts = (imp.isComposite() && imp.hasCustomLuts()) ? "true" : "false";
    o.luts = channelLuts(imp);
    o.range = js(imp.getDisplayRangeMin()) + "/" + js(imp.getDisplayRangeMax());
    var st = imp.getImageStack();
    o.out_md5 = stackDigest(st);
    o.probe = probeOf(st);
    o.outdepth = st.size();
    return o;
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "door", "specimen", "in_md5", "channels", "keep", "value",
               "outcome", "title", "dims", "stacksize", "bits", "composite", "mode",
               "hyper", "customluts", "luts", "range", "out_md5", "probe", "outdepth",
               "srcsizes", "srcstacksizes", "ignoreluts", "names", "answer", "note"];

var rows = [];

function row(o) {
    var line = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = o[COLUMNS[i]];
        line.push(v === undefined || v === null ? "-" : String(v));
    }
    rows.push(line.join("\t"));
}

function step(s) { print(s); }

function mix(a, b) {
    var o = {};
    for (var k in a) o[k] = a[k];
    for (var k2 in b) o[k2] = b[k2];
    return o;
}

// A JS array of specimen names (with `null` for a hole) as an `ImagePlus[]`, plus the
// `in_md5` join over the ones that are there.
function makeChannels(names) {
    var arr = [], digests = [];
    for (var i = 0; i < names.length; i++) {
        if (names[i] === null) { arr.push(null); digests.push("-"); continue; }
        var imp = makeImage(names[i]);
        arr.push(imp);
        digests.push(stackDigest(imp.getImageStack()));
    }
    return {images: Java.to(arr, "ij.ImagePlus[]"), digests: digests.join("|"),
            names: names};
}

// ------------------------------------------------------------------ group: merge
// `mergeChannels(images, keep)`, the public static at `:28` — two lines that are
// `new RGBStackMerge()` and `mergeHyperstacks`. **smFRETanalyzer's one call site** is the
// first case: `[target, null, transformed source]` with `keep = false`.
//
// Every case is [names..., keep], where a `null` is a hole in the array. The colour a
// channel gets is `defaultColors[i]` at its **original** index (`:277-278`) while the
// channel's *position* in the result is the compacted `j` (`:276`) — so the hole moves the
// position and not the colour, which is the whole of what the reference has to say about
// a null channel.
var MERGE_CASES = [
    // smFRETanalyzer: target red, nothing green, source blue. keep=false.
    [["tgt8", null, "src8"], false],
    [["tgt8", null, "src8"], true],
    // The same two with no hole, so the pair differs only in which colour channel 2 got.
    [["tgt8", "src8"], false],
    [["tgt8", "src8"], true],
    // A hole at the **front**: channel 1 of the result is `defaultColors[1]`, green.
    [[null, "tgt8", "src8"], false],
    [[null, null, "tgt8", "src8"], false],
    // Two holes between, so the compaction skips two indices at once.
    [["tgt8", null, null, "src8"], false],
    // Three, four, five, six and seven channels — reaching white, cyan, magenta, yellow.
    [["tgt8", "src8", "thr8"], false],
    [["tgt8", "src8", "thr8", "fou8"], false],
    [["tgt8", "src8", "thr8", "fou8", "fiv8"], false],
    [["tgt8", "src8", "thr8", "fou8", "fiv8", "tgt8"], true],
    [["tgt8", "src8", "thr8", "fou8", "fiv8", "tgt8", "src8"], true],
    // **Fewer than two channels is null**, not an error and not a one-channel composite
    // (`:269`). Both the one-image and the all-null cases.
    [["tgt8"], false],
    [[null, "tgt8"], false],
    [[null, null], false],
    [[], false],
    // Stacks, so the triple loop runs more than once and the title takes `substring(3)`.
    [["stk8", "stk8b"], false],
    [["stk8", "stk8b"], true],
    [["stk8", null, "stk8b"], false],
    // A hyperstack pair: `t` outermost, then `z`, then `c`, so the interleave is what
    // decides the slice order.
    [["hyp8", "hyp8b"], false],
    [["hyp8", "hyp8b"], true],
    // Mixed bit depths. The static door does **no** bit-depth check — that guard is in the
    // row's `mergeStacks()` at `:153-156`, not here — so this is a merge ij1's own dialog
    // would refuse and its static accepts.
    [["s16", "f32"], true],
    [["tgt8", "s16"], true],
    [["rgb", "tgt8"], true],
    // Palettes. `col8` carries a colour LUT, which makes `allGrayLuts` false and so
    // **every** channel keeps its own palette rather than taking a default colour.
    [["col8", "tgt8"], true],
    [["tgt8", "col8"], true],
    [["inv8", "tgt8"], true],
    // The same `ImagePlus` twice, which is `isDuplicate`'s whole reason: the second
    // occurrence is duplicated first, so `keep=false` does not consume it twice.
    [["tgt8", "tgt8"], false],
    [["tgt8", "tgt8"], true],
    [["tgt8", "src8", "tgt8"], false],
    // ---- appended after the first run, for four arms the cases above cannot reach ----
    // **`"Merged"`.** The title at `:313-317` is `substring(3)` when `images[0]`'s title
    // starts `C1-` and otherwise `frames>1?"Merged":"Composite"` — and every case above
    // either starts `C1-` or has one frame, so the `Merged` arm was unmeasured. `hyp8b` is
    // titled `C2-hyper` and has two frames.
    [["hyp8b", "hyp8"], true],
    // **`colors[j]==null`, which only an array longer than `defaultColors` reaches.**
    // `colors` is `new Color[channels]` filled only `if (i<defaultColors.length)`
    // (`:277-278`), so channel 8 has no default colour and takes the `else` at `:336-337`
    // — its **source's own palette** with the source's range. `mergeStacks()`'s dialog caps
    // at seven, so this is a static-door-only arm.
    [["tgt8", "src8", "thr8", "fou8", "fiv8", "tgt8", "src8", "thr8"], true],
    // Nine, which is past `CompositeImage.MAX_CHANNELS`: the constructor drops COMPOSITE to
    // COLOR at `CompositeImage.java:66-67`, so the merged image comes back in a different
    // display mode than every other row here.
    [["tgt8", "src8", "thr8", "fou8", "fiv8", "tgt8", "src8", "thr8", "fou8"], true],
    // **Mismatched stack sizes.** The row refuses this politely at `:121-124`; the static
    // has no such guard and walks off the end of the shorter stack.
    [["tgt8", "stk8"], true],
    // ---- appended after the mutation pass, for two lines it could not observe ----
    // **`frames>1?"Merged":"Composite"` asks the *frame* count.** `stk8b` is titled
    // `C2-movie.tif`, so the `C1-` arm is skipped, and it has three **slices** and one
    // frame — so a mutant that asked `slices>1` instead would say `Merged` here and every
    // case above would still agree.
    [["stk8b", "stk8"], true],
    // **`addSlice`'s `if (nSlices==0)` copies the range off the *first* slice only**
    // (`ImageStack.java:115-119`). Every case above has a second channel whose converted
    // range happens to match the first's; this one does not — `f32` spans -1000..1e6 and
    // `s16` converted to float spans 0..65535, so a mutant that let every slice overwrite
    // the range would report the second.
    [["f32", "s16"], true]
];

step("merge group");
(function () {
    for (var i = 0; i < MERGE_CASES.length; i++) {
        var names = MERGE_CASES[i][0], keep = MERGE_CASES[i][1];
        var ch = makeChannels(names);
        var label = [];
        for (var n = 0; n < names.length; n++)
            label.push(names[n] === null ? "-" : names[n]);
        var o = {group: "merge", door: "mergeChannels", specimen: "-",
                 in_md5: ch.digests, channels: label.join("+") || "empty",
                 keep: keep ? "true" : "false"};
        try {
            var merge = new RGBStackMerge();
            var out = merge.mergeHyperstacks(ch.images, keep);
            o = mix(o, imageCells(out));
            o.ignoreluts = IGNORE_LUTS.getBoolean(merge) ? "true" : "false";
            // The sources, **after** the call. `keep=false` deletes slice 1 of each source
            // stack once per plane, so this is where the destruction shows — and it shows
            // in `getStack().size()` while `getStackSize()` still says 1.
            var sizes = [], ssizes = [];
            for (var s = 0; s < ch.images.length; s++) {
                var src = ch.images[s];
                if (src === null) { sizes.push("-"); ssizes.push("-"); continue; }
                sizes.push(String(src.getImageStack().size()));
                ssizes.push(String(src.getStackSize()));
            }
            o.srcsizes = sizes.join("|");
            o.srcstacksizes = ssizes.join("|");
        } catch (e) {
            o.outcome = "THREW";
            o.note = String(e);
        }
        row(o);
    }
})();

// ------------------------------------------------------------------ group: stacks
// `mergeStacks(w, h, d, red, green, blue, keep)` — the seven-argument instance method at
// `:366`, which `mergeStacks()`' non-composite arm and `ZProjector.doRGBProjection` both
// call and which `Filters3D.filterRGB` reaches through the four-argument static at `:361`.
//
// Three things only reachable here:
//
//   * **`null` for a channel.** `getPixels` returns the shared `blank` array (`:425-426`),
//     which is `new byte[w*h]` allocated once per call (`:372`) — so all the null channels
//     of one merge alias **one** array. `filterRGB` always passes three stacks.
//   * **an inverting LUT**, which is the only way to reach `invert` (`:442-448`). It looks
//     wrong and is not: `(byte)(255-pixels2[i]&255)` binds as `(255 - signed) & 255`, and
//     `511 - v` is congruent to `255 - v` mod 256.
//   * **aliasing.** `:390-392` guards `green!=red` and `blue!=red && blue!=green`, so
//     passing one stack twice deletes its slices once and not twice.
//
// Every case is [red, green, blue, keep], where a name may be null. `w`, `h` and `d` come
// from **red** alone in the four-argument static (`:363`), so the seven-argument form is
// driven with red's shape here too — and a case whose red is null has to name its own.
var STACK_CASES = [
    ["tgt8", "src8", "thr8", false],
    ["tgt8", "src8", "thr8", true],
    ["tgt8", null, "src8", false],           // the smFRET colour assignment, RGB-wise
    ["tgt8", null, "src8", true],
    [null, "tgt8", "src8", true],
    ["tgt8", null, null, true],
    [null, null, null, true],                // three blanks: an all-black RGB stack
    ["stk8", "stk8b", null, false],          // three slices, so the loop runs three times
    ["stk8", "stk8b", null, true],
    ["inv8", "tgt8", null, true],            // the invert arm, on red
    ["tgt8", "inv8", null, true],            // and on green
    ["inv8", "inv8", "inv8", true],
    ["s16", "tgt8", null, true],             // convertToByte(true): scaled per processor
    ["f32", "tgt8", null, true],             // and on a float stack carrying a NaN
    ["rgb", "tgt8", null, true],             // getChannel(1) — the RGB arm of getPixels
    ["tgt8", "tgt8", "tgt8", false],         // aliasing: one stack, three roles
    ["tgt8", "tgt8", "tgt8", true]
];

step("stacks group");
(function () {
    for (var i = 0; i < STACK_CASES.length; i++) {
        var c = STACK_CASES[i], keep = c[3];
        var imps = [], stacks = [], label = [], digests = [];
        for (var k = 0; k < 3; k++) {
            if (c[k] === null) { imps.push(null); stacks.push(null); label.push("-");
                                 digests.push("-"); continue; }
            var imp = makeImage(c[k]);
            imps.push(imp);
            var st = imp.getImageStack();
            stacks.push(st);
            label.push(c[k]);
            digests.push(stackDigest(st));
        }
        // Aliasing: where the same name appears twice, pass the **same stack object**, so
        // the `green!=red` guards are exercised rather than merely present.
        for (var a = 1; a < 3; a++)
            for (var b = 0; b < a; b++)
                if (c[a] !== null && c[a] === c[b]) stacks[a] = stacks[b];
        // `w`, `h` and `d` come from **red** in the four-argument static (`:363`) and are
        // explicit parameters in the seven-argument form, so an all-null case has no
        // stack to take them from — it is driven at the specimens' own 5x4x1 and is the
        // purest reading of the `blank` arm: three shared zero arrays and an RGB stack of
        // `ff000000`. The row's own `mergeStacks()` cannot reach it, because `width==0`
        // errors out first (`:112-115`).
        var first = null;
        for (var f = 0; f < 3; f++) if (stacks[f] !== null) { first = stacks[f]; break; }
        var W = first === null ? 5 : first.getWidth();
        var H = first === null ? 4 : first.getHeight();
        var D = first === null ? 1 : first.size();
        var o = {group: "stacks", door: "mergeStacks", specimen: "-",
                 in_md5: digests.join("|"), channels: label.join("+"),
                 keep: keep ? "true" : "false"};
        try {
            var merge = new RGBStackMerge();
            var out = merge.mergeStacks(W, H, D, stacks[0], stacks[1], stacks[2],
                                        Boolean.valueOf(keep));
            o.outcome = "OK";
            o.out_md5 = stackDigest(out);
            o.probe = probeOf(out);
            o.outdepth = out.size();
            o.bits = out.getBitDepth();
            var sizes = [];
            for (var s = 0; s < 3; s++)
                sizes.push(stacks[s] === null ? "-" : String(stacks[s].size()));
            o.srcsizes = sizes.join("|");
        } catch (e) {
            o.outcome = "THREW";
            o.note = String(e);
        }
        row(o);
    }
})();

// ------------------------------------------------------------------ group: names
// `getInitialNames(titles)`, private, by reflection — the seven Choice defaults the
// dialog opens on, and the class's only stateful decision.
//
// `getName(channel, titles)` runs for channels 1..7 against **one** `firstChannelName` and
// **one** `autoFillDisabled`, both instance fields. So:
//
//   * channel 1 failing sets `autoFillDisabled` and every later channel returns `*None*`
//     without looking (`:229-230`, `:255-256`);
//   * channel 1 succeeding sets `firstChannelName` to `name.substring(3)` — the title with
//     its `C1` prefix cut — and every later channel must `contains` that;
//   * the scans run **backwards** (`:233`, `:245`), so the *last* matching title wins;
//   * the first scan is `startsWith("C"+channel)`, the second `indexOf(colors[channel-1])`
//     anywhere in the title, and the second sets `firstChannelName` from
//     `substring(0, index-1)` — guarded by `index>0`, without which `"red x"` would throw.
//
// The `titles` array a click passes has `*None*` appended as its **last** element
// (`:41-46`), so it is part of every case here. A `null` element would throw; the caller
// writes `""` for an image that vanished (`:44`).
var NAME_CASES = [
    // The smFRET titles: no `C1`, no colour word, so channel 1 fails and autofill is off
    // for all seven.
    ["target", "transformed source", "*None*"],
    // A clean `C1-`/`C2-`/`C3-` set: `firstChannelName` becomes `cells.tif` and the other
    // channels must contain it.
    ["C1-cells.tif", "C2-cells.tif", "C3-cells.tif", "*None*"],
    // The same, out of order, to show the scan direction does not depend on it.
    ["C3-cells.tif", "C1-cells.tif", "C2-cells.tif", "*None*"],
    // Two `C1-` titles from **different** images: the backwards scan takes the last.
    ["C1-a.tif", "C1-b.tif", "C2-b.tif", "*None*"],
    // A `C1` title too short for `substring(3)`: `name.length()<3` returns `*None*` at
    // `:237-238` — and note it does **not** set `autoFillDisabled`, because `name` was
    // not null.
    ["C1", "C2-x", "*None*"],
    // Exactly three characters, which is the boundary the `<3` test sits on.
    ["C1-", "C2-", "*None*"],
    // No `C` names at all, but colour words: the **second** scan, whose `firstChannelName`
    // comes from `substring(0, index-1)`.
    ["cells red", "cells green", "cells blue", "*None*"],
    // A colour word at index 0, which is what `index>0` guards.
    ["red", "green", "blue", "*None*"],
    // A colour word at index 0 for channel 1 and elsewhere for the rest.
    ["red", "x green", "*None*"],
    // `green` contains no `red`, but `Rgreen` does not contain `red` either — the test is
    // case-sensitive, so an upper-case colour word never matches.
    ["cells RED", "cells GREEN", "*None*"],
    // The trap in the second scan: `"grey"` contains no colour word but `"gray"` is
    // channel 4's, and `"magenta"` contains none of the first three.
    ["C1-x", "gray thing", "magenta thing", "*None*"],
    // A title that is *both* a `C2` name and carries a colour word.
    ["C1-cells", "C2-cells red", "*None*"],
    // `firstChannelName` as a filter: `C2-other` does not contain `cells`, so channel 2
    // finds nothing even though the title starts `C2`.
    ["C1-cells", "C2-other", "*None*"],
    // Just the sentinel, which is what an ij1 dialog shows with one image open... and
    // `*None*` itself contains none of the seven colour words.
    ["*None*"],
    ["only.tif", "*None*"],
    // A `""`, which is what `:44` writes for an image `getImage` returned null for.
    ["", "C1-x", "*None*"],
    // Seven `C1`..`C7` titles, so every channel takes the first scan.
    ["C1-s", "C2-s", "C3-s", "C4-s", "C5-s", "C6-s", "C7-s", "*None*"],
    // ---- appended after the mutation pass, for five lines it could not observe ----
    // **The colour scan's direction.** Two titles both carrying `red`, so backwards takes
    // the second and `firstChannelName` becomes `more` rather than `cells` — which then
    // decides what channel 2 may match. Every case above has at most one title per colour.
    ["cells red", "more red", "*None*"],
    // **`substring(0, index-1)` and not `substring(0, index)`.** `ax red`'s `red` is at 3,
    // so the filter is `ax` and `axgreen` contains it; keeping the separator would make the
    // filter `ax ` and channel 2 would find nothing.
    ["ax red", "axgreen", "*None*"],
    // **`channel==1 &&` in front of `autoFillDisabled = true`.** Channel 2 finds nothing
    // here and channel 3 does, so a mutant that let *any* failure disable autofill would
    // lose `C3-s`.
    ["C1-s", "C3-s", "*None*"],
    // **`autoFillDisabled` being consulted at all.** Channel 1 finds nothing and channel 2
    // would, so the sticky field is the only thing stopping it.
    ["nothing", "C2-x", "*None*"],
    // **`colors[3]` is the string `gray`**, which is the dialog's word for a channel whose
    // `defaultColors` entry is `Color.white`. Channel 4's colour scan is the only reader,
    // and it needs a title carrying that word and no `C4` title to shadow it. `C1-`'s
    // `substring(3)` is the empty string, so the filter admits everything.
    ["C1-", "a gray b", "*None*"]
];

step("names group");
(function () {
    for (var i = 0; i < NAME_CASES.length; i++) {
        var titles = Java.to(NAME_CASES[i], "java.lang.String[]");
        var o = {group: "names", door: "getInitialNames",
                 channels: NAME_CASES[i].join(","), specimen: "-"};
        try {
            var merge = new RGBStackMerge();
            // The varargs box, by hand — see the header note.
            var args = new (Java.type("java.lang.Object[]"))(1);
            args[0] = titles;
            var names = INITIAL_NAMES.invoke(merge, args);
            var out = [];
            for (var n = 0; n < names.length; n++) out.push(String(names[n]));
            o.outcome = "OK";
            o.names = out.join("|");
        } catch (e) {
            o.outcome = "THREW";
            o.note = String(e);
        }
        row(o);
    }
})();

// ------------------------------------------------------------------ group: duplicate
// `isDuplicate(index, images)`, private, by reflection — the whole of the decision at
// `:286-287` that sends a repeated `ImagePlus` through `imp.duplicate()`.
//
// It scans `i < index` only, so the **first** occurrence is never a duplicate and every
// later one is. And it compares by **identity**, so two images with identical pixels are
// not duplicates of each other — which is the case that separates it from anything a
// digest could tell you.
step("duplicate group");
(function () {
    var a = makeImage("tgt8"), b = makeImage("src8"), c = makeImage("tgt8");
    var cases = [
        {label: "a,b", arr: [a, b]},
        {label: "a,a", arr: [a, a]},
        {label: "a,b,a", arr: [a, b, a]},
        {label: "a,a,a", arr: [a, a, a]},
        // `c` has the same pixels as `a` and is a different object.
        {label: "a,c", arr: [a, c]},
        {label: "a,b,c,a", arr: [a, b, c, a]}
    ];
    for (var i = 0; i < cases.length; i++) {
        var arr = Java.to(cases[i].arr, "ij.ImagePlus[]");
        for (var k = 0; k < arr.length; k++) {
            var o = {group: "duplicate", door: "isDuplicate", specimen: "-",
                     channels: cases[i].label, value: k};
            try {
                o.outcome = "OK";
                o.answer = IS_DUPLICATE.invoke(new RGBStackMerge(),
                                               Integer.valueOf(k), arr) ? "true" : "false";
            } catch (e) {
                o.outcome = "THREW";
                o.note = String(e);
            }
            row(o);
        }
    }
})();

// ------------------------------------------------------------------ group: composite
// `CompositeConverter.makeComposite(imp)` — what `mergeStacks()` calls at `:192` when the
// sources were RGB and Create-composite was ticked. Two arms and one refusal:
//
//   * a **24-bit single plane** is `new CompositeImage(imp, COMPOSITE)`, whose own
//     constructor splits the packed pixels through `getRGBStack` (`CompositeImage.java:53-57`);
//   * a **24-bit stack** goes through `convertRGBToComposite`, which walks the stack
//     deleting slice 1 and appending R, G and B — so it **empties its argument** too, and
//     the result is `3 x z x t` rather than `3 x 1 x 1`;
//   * **every other bit depth returns null** (`:86-87`), which a Java caller then
//     dereferences.
step("composite group");
(function () {
    var cases = ["rgb", "tgt8", "s16", "f32"];
    for (var i = 0; i < cases.length; i++) {
        var name = cases[i];
        var imp = makeImage(name);
        var o = {group: "composite", door: "makeComposite", specimen: name,
                 in_md5: stackDigest(imp.getImageStack())};
        try {
            var out = CompositeConverter.makeComposite(imp);
            o = mix(o, imageCells(out));
            o.srcsizes = String(imp.getImageStack().size());
        } catch (e) {
            o.outcome = "THREW";
            o.note = String(e);
        }
        row(o);
    }
    // And an RGB **stack**, which is the `convertRGBToComposite` arm. Built by hand rather
    // than as a specimen, because the recipe table has no multi-slice RGB entry and this
    // is the only case that wants one.
    (function () {
        var st = ImageStack.create(4, 3, 2, 24);
        for (var z = 0; z < 2; z++)
            for (var y = 0; y < 3; y++)
                for (var x = 0; x < 4; x++)
                    st.setVoxel(x, y, z, (0xFF000000 | (x << 16) | (y << 8) | z) | 0);
        var imp = new ImagePlus("RGB stack", st);
        var o = {group: "composite", door: "makeComposite", specimen: "rgbstack",
                 in_md5: stackDigest(st)};
        try {
            var out = CompositeConverter.makeComposite(imp);
            o = mix(o, imageCells(out));
            o.srcsizes = String(imp.getImageStack().size());
        } catch (e) {
            o.outcome = "THREW";
            o.note = String(e);
        }
        row(o);
    })();
})();

// ------------------------------------------------------------------ group: lut
// `LUT.createLutFromColor` for the seven `defaultColors`, and `isColorLut` for the
// palettes `mergeHyperstacks`' `allGrayLuts` scan reads. Small, and it is the join between
// this reference and `composite_image.lut_from_color`, which #52 built and nothing has
// measured against ij1's own bytes until now.
step("lut group");
(function () {
    var order = ["red", "green", "blue", "white", "cyan", "magenta", "yellow"];
    // `LUT` has no `isInvertedLut` — that method is `ImageProcessor`'s (`:299-319`), and
    // ij1 asks it of a *processor* rather than of a palette. So the palette is installed on
    // a one-pixel `ByteProcessor` and the processor is asked, which is the door
    // `mergeHyperstacks`' own `isColorLut()` scan uses too.
    var ByteProcessor = Java.type("ij.process.ByteProcessor");
    for (var i = 0; i < order.length; i++) {
        var lut = LUT.createLutFromColor(COLORS[order[i]]);
        var bp = new ByteProcessor(1, 1);
        bp.setColorModel(lut);
        row({group: "lut", door: "createLutFromColor", channels: order[i],
             outcome: "OK", luts: lutDigest(lut),
             answer: (bp.isInvertedLut() ? "inverted" : "ascending") + "/"
                     + (bp.isColorLut() ? "color" : "gray")});
    }
    // `isColorLut` on the four palettes a specimen can carry, through the processor,
    // because that is how `:323` asks.
    var probes = ["tgt8", "col8", "inv8", "s16", "f32", "rgb"];
    for (var p = 0; p < probes.length; p++) {
        var imp = makeImage(probes[p]);
        var ip = imp.getProcessor();
        row({group: "lut", door: "isColorLut", specimen: probes[p], outcome: "OK",
             answer: ip.isColorLut() ? "true" : "false",
             range: js(ip.getMin()) + "/" + js(ip.getMax()),
             note: ip.isInvertedLut() ? "invertedLut" : "-"});
    }
})();

// ------------------------------------------------------------------ write
step("writing " + rows.length + " rows");
(function () {
    // UTF-8 explicitly, not `new FileWriter` — `measuring.md` §1's charset rule. And
    // flushed per row, so a throw leaves a partial dump that names what failed rather
    // than a 0-byte file.
    var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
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

    var env = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
    function e(k, v) { env.write(k + "\t" + v); env.newLine(); env.flush(); }
    e("key", "value");
    e("jar", "ij-1.54p.jar");
    e("jjs", System.getProperty("java.version"));
    e("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
    e("prefs.ijPrefsSizeAfter", IJPREFS_FIELD.get(null).size());
    e("prefs.propsSizeBefore", PROPS_SIZE_BEFORE);
    e("prefs.propsSizeAfter", PROPS_FIELD.get(null).size());
    e("prefs.loaded", IJPREFS_FIELD.get(null).size() > 0 ? "true" : "false");
    e("specimens", SPECIMEN_ORDER.length);
    e("merge.cases", MERGE_CASES.length);
    e("stacks.cases", STACK_CASES.length);
    e("names.cases", NAME_CASES.length);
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
