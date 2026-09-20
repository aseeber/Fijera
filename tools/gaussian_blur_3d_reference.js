// ij1 1.54p reference for ij.plugin.GaussianBlur3D, under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/gaussian_blur_3d_survey.py --write-synth
//   .venv/Scripts/python.exe tools/gaussian_blur_3d_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/gaussian_blur_3d_reference.js
//   .venv/Scripts/python.exe tools/gaussian_blur_3d_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes docs/wayfinder/gaussian-blur-3d-reference.tsv and gaussian-blur-3d-env.tsv, which
// tests/test_gaussian_blur_3d.py reads back. Findings in
// docs/wayfinder/gaussian-blur-3d-rows.md ([#366](https://github.com/aseeber/PyFiji/issues/366)).
//
// THE Z PASS NEVER TOUCHES A SLICE, AND THE `voxels` GROUP IS WHY THIS TABLE OPENS WITH IT
// ========================================================================================
// `GaussianBlur3D.blur` is two halves and they go through different doors. The x/y half walks
// `stack.getProcessor(i)` and hands each processor to `GaussianBlur.blurGaussian` -- the class
// #87 measured and this port has had since. The z half (`blurZ`, `:60-81`) never asks the stack
// for a processor at all: it pulls a `w x 1 x d` slab of **floats** out with
// `ImageStack.getVoxels`, wraps it in one `FloatProcessor`, blurs along that processor's y axis,
// and pushes it back with `setVoxels`.
//
// So the z half's arithmetic is `ImageStack`'s, not `ImageProcessor`'s, and the two are not the
// same arithmetic: `setVoxels`' 8- and 16-bit arms clamp in **float** and add `0.5f` in float
// (`ImageStack.java:540-546`, `:550-556`) where `setVoxel`'s singular clamps and adds in
// **double** (`:433-437`), and the 24-bit arm of the plural with a channel argument is
// `(int)voxels[i] & 0xff` merged into the packed pixel (`:597-602`) with no clamp anywhere.
// The `voxels` group drives both overloads of both methods directly so those four arms are
// measured rather than read, and it records the two asymmetries a transcription trips over:
// `getVoxels` out of bounds **throws** (through `getVoxel:424`) while `setVoxels` out of bounds
// **drops the write** (through `setVoxel:429`'s guard, which has no else.)
//
// AND THE ARRAY IS REUSED, WHICH IS LOAD-BEARING FOR THE PIXELS AND NOT FOR THE SPEED
// ==================================================================================
// `blurZ` builds its `FloatProcessor` **once**, on the first row:
//
//     float[] zpixels = null;
//     FloatProcessor fp = null;
//     for (int y=0; y<h; y++) {
//         zpixels = stack.getVoxels(0, y, 0, w, 1, d, zpixels, channel);   // :72
//         if (fp==null) fp = new FloatProcessor(w, d, zpixels);            // :73-74
//         gb.blur1Direction(fp, sigmaZ, accuracy, false, 0);               // :76
//         stack.setVoxels(0, y, 0, w, 1, d, zpixels, channel);             // :77
//     }
//
// `fp` is aliased to the array `getVoxels` returned at `y==0` and is never rebuilt, so every
// row after the first is blurred only because `getVoxels` **refills the caller's array in
// place** -- `ImageStack.java:461-462` reallocates only when the argument is null or the wrong
// length, and `w*1*d` never changes inside the loop. A `getVoxels` that returned a fresh array
// each call would leave `fp` pointing at row 0's buffer, so `blur1Direction` would re-blur row 0
// forever and `setVoxels` would write back the **unblurred** slab it had just fetched: every row
// but the first comes out untouched. The `reuse` rows in the `voxels` group record the identity
// of the returned array against the argument, both when the length matches and when it does not,
// so that property is a measurement here rather than a promise in a comment.
//
// WHY NO FILE IS OPENED AND NO WINDOW SHOWS
// =========================================
// `ij.io.Opener`'s static initialiser reaches `Prefs.load` (#89, `docs/agents/measuring.md` §3),
// so a reference that read a TIFF would have loaded this machine's preferences before it
// measured anything. Every specimen is built from a fill recipe mirrored literally in
// `tools/gaussian_blur_3d_survey.py`, and `in_md5` is the join. The env table records the
// preference **key set** before and after -- #426's sharper form of #89's rule.
//
// `showDialog` is reached in the `dialog` and `row` groups. `GenericDialog.showDialog` does
// `dispose()` under macro options (`:1509-1512`) rather than `setVisible(true)`, and
// `Macro.getOptions()` gates on the **thread's name** (`Macro.java:86-95`), so the thread is
// renamed `Run$_gb3d` before either group runs. `IJ.error` reaches `showMessage`, whose
// `ij==null` arm is `System.out.println` (`IJ.java:816-817`) and not a `MessageDialog`.
//
// NASHORN, ES5.1 -- no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS array is
// not a Java one (`Java.to`). `measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var GaussianBlur3D = Java.type("ij.plugin.GaussianBlur3D");
var GaussianBlur = Java.type("ij.plugin.filter.GaussianBlur");
var Roi = Java.type("ij.gui.Roi");
var LineRoi = Java.type("ij.gui.Line");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var WindowManager = Java.type("ij.WindowManager");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var Integer_ = Java.type("java.lang.Integer");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var FloatArray = Java.type("float[]");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/gaussian-blur-3d-reference.tsv";
var ENV = REPO + "/docs/wayfinder/gaussian-blur-3d-env.tsv";

function step(msg) { System.out.println("[gaussian-blur-3d] " + msg); }

// The ambient state, read before anything else -- #89's first rule in #426's sharper form: the
// witness is the **key set**, not the table's size, because a class's own static initialiser can
// write keys having read nothing.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeys() {
    var t = IJPREFS_FIELD.get(null);
    var keys = [];
    var e = t.keys();
    while (e.hasMoreElements()) keys.push("" + e.nextElement());
    keys.sort();
    return keys;
}
var PREF_KEYS_BEFORE = prefKeys();

// ---------------------------------------------------------------------------
// Reflection: the three statics and the three private methods.
//
// `setAccessible(true)` is what turns "read the source" into "measure the field". `xsigma`,
// `ysigma` and `zsigma` are `private static double` (`:9`) and `showDialog` both reads and
// writes them, so a case that did not reset them would measure the cases before it as much as
// itself -- `resetStatics()` is what makes the `dialog` group a statement about ij1 rather than
// about the order this file happens to run in.
var SIGMA_NAMES = ["xsigma", "ysigma", "zsigma"];
var SIGMA_FIELDS = {};
for (var fi = 0; fi < SIGMA_NAMES.length; fi++) {
    var f = GaussianBlur3D.class.getDeclaredField(SIGMA_NAMES[fi]);
    f.setAccessible(true);
    SIGMA_FIELDS[SIGMA_NAMES[fi]] = f;
}
var SIGMA_INITIAL = {};
for (var fj = 0; fj < SIGMA_NAMES.length; fj++)
    SIGMA_INITIAL[SIGMA_NAMES[fj]] = SIGMA_FIELDS[SIGMA_NAMES[fj]].get(null);
function resetStatics() {
    for (var i = 0; i < SIGMA_NAMES.length; i++)
        SIGMA_FIELDS[SIGMA_NAMES[i]].set(null, SIGMA_INITIAL[SIGMA_NAMES[i]]);
}

var SHOW_DIALOG = GaussianBlur3D.class.getDeclaredMethod("showDialog");
SHOW_DIALOG.setAccessible(true);
var BLUR_Z = GaussianBlur3D.class.getDeclaredMethod(
    "blurZ", ImageStack.class, Java.type("double").class);
BLUR_Z.setAccessible(true);
var BLUR_HYPER_Z = GaussianBlur3D.class.getDeclaredMethod(
    "blurHyperStackZ", ImagePlus.class, Java.type("double").class);
BLUR_HYPER_Z.setAccessible(true);
var GET_VOLUME = GaussianBlur3D.class.getDeclaredMethod(
    "getVolume", ImagePlus.class, Java.type("int").class, Java.type("int").class);
GET_VOLUME.setAccessible(true);

// ---------------------------------------------------------------------------
// The specimens. `[bits, d, h, w, fills]`, a fill being `[z0, z1, y0, y1, x0, x1, value]`
// applied in order over a zero background. **Mirrored literally in
// tools/gaussian_blur_3d_survey.py**; `in_md5` is what says the two agree, and `--compare`
// re-derives it before it diffs a single cell.
//
//   * `g8` (64x64x17, 8-bit) and `g16` (96x64x16, 16-bit) are the two specimens
//     `docs/wayfinder/command-effects.tsv:334` recorded this row's click against, with the same
//     fill recipes `tools/stack_statistics_reference.js` uses -- so the `row` group's two
//     leading cases are the committed cell re-derived through a second instrument.
//   * `s8` is small enough to read: 7x5x6, a hard vertical edge at x=3, an impulse mid-stack,
//     both z-extreme slices different from the interior and a plateau at 255 so `setVoxels`'
//     `value>255f` clamp is live on the way back.
//   * `two8` is 4x3x**2** -- the smallest stack where a z kernel spans a boundary and neither
//     slice is interior.
//   * `one8` is 5x4x**1**. `blurZ` on one slice is a `w x 1` FloatProcessor blurred along y,
//     which `blur1Direction`'s `lineTo > lineFrom` still enters; the kernel has nothing to
//     reach, so the answer is the specimen and the value of the row is that it says so.
//   * `f32` carries a `0x7FC0DEAD` NaN, both infinities and a negative zero. The 32-bit arm of
//     `setVoxels` is a bare `floats[i] = value` with **no clamp at all**, so an infinity that
//     entered the kernel comes back out.
//   * `rgb` is 24-bit with an **alpha-0** voxel, which is the one specimen that separates the
//     two halves: the x/y half writes through `ColorProcessor.setPixels(int, FloatProcessor)`
//     whose resetMask preserves alpha (`:1459-1460`), and the z half through
//     `setVoxels(..., channel)` which rebuilds the packed int from the **old** one
//     (`ImageStack.java:596-602`) and preserves it too. Both halves are driven on it.
var SPECIMENS = {
    "g8": [8, 17, 64, 64, [
        [0, 17, 0, 64, 0, 64, 10],
        [0, 17, 0, 32, 0, 32, 90],
        [0, 9, 32, 64, 32, 64, 200],
        [0, 17, 30, 34, 30, 34, 255],
        [5, 6, 10, 50, 10, 50, 51],
        [7, 8, 10, 50, 10, 50, 199],
        [2, 3, 20, 40, 20, 40, 128],
        [0, 1, 0, 1, 0, 1, 0]]],
    "g16": [16, 16, 64, 96, [
        [0, 16, 0, 64, 0, 96, 61000],
        [0, 16, 0, 32, 0, 48, 61259],
        [0, 8, 32, 64, 48, 96, 62009],
        [0, 16, 30, 34, 40, 44, 65535],
        [4, 5, 10, 50, 10, 50, 61600],
        [9, 10, 10, 50, 10, 50, 62500],
        [0, 1, 0, 1, 0, 1, 0]]],
    "s8": [8, 6, 5, 7, [
        [0, 6, 0, 5, 0, 7, 10],
        [0, 6, 0, 5, 3, 7, 200],
        [2, 3, 2, 3, 1, 2, 255],
        [0, 1, 0, 5, 0, 7, 40],
        [5, 6, 0, 5, 0, 7, 250],
        [1, 4, 3, 5, 4, 6, 255]]],
    "two8": [8, 2, 3, 4, [
        [0, 2, 0, 3, 0, 4, 30],
        [0, 1, 0, 3, 0, 2, 210],
        [1, 2, 2, 3, 3, 4, 255],
        [1, 2, 0, 1, 0, 1, 0]]],
    "one8": [8, 1, 4, 5, [
        [0, 1, 0, 4, 0, 5, 20],
        [0, 1, 1, 2, 1, 2, 250],
        [0, 1, 0, 4, 3, 4, 90],
        [0, 1, 0, 1, 4, 5, 0]]],
    "s16": [16, 5, 4, 6, [
        [0, 5, 0, 4, 0, 6, 65535],
        [0, 5, 0, 4, 3, 6, 3],
        [2, 3, 1, 2, 4, 5, 65534],
        [0, 1, 2, 4, 0, 2, 0],
        [4, 5, 0, 4, 0, 6, 1000]]],
    "f32": [32, 4, 4, 5, [
        [0, 4, 0, 4, 0, 5, 1.0],
        [1, 2, 1, 2, 2, 3, ["bits", 0x7FC0DEAD]],
        [1, 2, 2, 3, 3, 4, ["bits", 0x7F800000]],
        [2, 3, 1, 2, 1, 2, ["bits", 0xFF800000]],
        [0, 1, 0, 1, 0, 1, ["bits", 0x80000000]],
        [3, 4, 2, 4, 3, 5, 4.0]]],
    "rgb": [24, 4, 4, 5, [
        [0, 4, 0, 4, 0, 5, 0xFF0A14C8],
        [0, 4, 0, 4, 3, 5, 0xFFC81400],
        [1, 2, 1, 2, 1, 2, 0xFFFFFFFF],
        [2, 3, 2, 3, 2, 3, 0x00FFFFFF]]]
};

var SPECIMEN_ORDER = ["g8", "g16", "s8", "two8", "one8", "s16", "f32", "rgb"];

// The specimens small enough to sweep everything on. `g8` and `g16` take the `row` group and one
// `blur` triple apiece: 64 rows of z blur over a 96-wide stack is the reference's whole cost and
// the small specimens separate the same branches.
var SMALL_ORDER = ["s8", "two8", "one8", "s16", "f32", "rgb"];

// `[sigmaX, sigmaY, sigmaZ]`, and each triple is here for a branch it is the only one to reach.
//
//   [2,2,2]    the three static initialisers -- what a click with every default does.
//   [0,0,2]    `sigmaX>0.0 || sigmaY>0.0` is false, so the whole x/y half including
//              `setNPasses` is skipped and the stack is only ever touched through `getVoxels`.
//   [2,2,0]    `sigmaZ>0.0` is false, so `blurZ` never runs and neither does `updateAndDraw`.
//   [0,0,0]    both halves skipped. The only thing `blur` still does is `imp.deleteRoi()`,
//              which is one of the two keys the committed cell records.
//   [0,2,0]    the disjunction's **other** arm: x is 0 and y is not, so `blurGaussian` runs
//              with one direction live and `blurFloat` skips `blur1Direction`'s x pass.
//   [1,3,0.5]  anisotropic in all three, and a z sigma below 1.
//   [0,0,9]    above `blur1Direction`'s downscaling boundary (`sigma > 8.5`) in z, where
//              `reduceBy` is clamped by the **line length** and a 4-slice stack has 4.
//   [9,0,0]    the same boundary in x, through the other door entirely.
//   [0,2,2]    the triple a **NaN** x sigma is: `NaN>0.0` is false everywhere this class
//              tests a sigma, so the `row` group's `badvalue` case has to land on this
//              row's digest -- which is what says a NaN sigma is a zero sigma and not an
//              abort.
var TRIPLES = [[2, 2, 2], [0, 0, 2], [2, 2, 0], [0, 0, 0], [0, 2, 0],
               [1, 3, 0.5], [0, 0, 9], [9, 0, 0], [0, 2, 2]];

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "w", "h", "d", "sigx", "sigy", "sigz",
               "door", "state", "in_md5", "outcome", "field", "value", "note"];
var rows = [];
function row(r) {
    var cells = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = r[COLUMNS[i]];
        v = (v === undefined || v === null || v === "") ? "-" : "" + v;
        v = v.split("\t").join("\\t").split("\n").join("\\n");
        cells.push(v);
    }
    rows.push(cells.join("\t"));
}

function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xff;
        if (b < 16) s += "0";
        s += b.toString(16);
    }
    return s;
}

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python side
// recovers the same 64 bits. `NaN`/`Infinity` come out the way `float()` reads them back.
function d2s(v) { return "" + Double_.toString(v); }

// A float32's raw bits, which is how every float pixel is recorded. A NaN has no decimal
// spelling that survives a round trip and `-0.0` and `0.0` share one.
function f2b(v) {
    var bits = Float_.floatToRawIntBits(v) & 0xffffffff;
    var s = (bits >>> 0).toString(16);
    while (s.length < 8) s = "0" + s;
    return s;
}

function fval(v) {
    // A recipe value: `["bits", n]` is a float32 bit pattern, anything else itself.
    if (v instanceof Array || (v && typeof v === "object" && v.length === 2 && v[0] === "bits"))
        return Float_.intBitsToFloat(v[1] | 0);
    return v;
}

// The specimens are built once, from the recipe, and every case takes a **duplicate**. Nashorn
// interprets, so a per-case `ip.set(x, y, v)` walk over a 64x64x17 recipe is the reference's
// whole cost; `ImageProcessor.duplicate()` is one Java array copy and changes no value.
var TEMPLATES = {};
function buildStack(name) {
    var s = SPECIMENS[name];
    var bits = s[0], nz = s[1], h = s[2], w = s[3], fills = s[4];
    var stack = new ImageStack(w, h);
    for (var z = 0; z < nz; z++) {
        var ip;
        if (bits === 8) ip = new ByteProcessor(w, h);
        else if (bits === 16) ip = new ShortProcessor(w, h);
        else if (bits === 32) ip = new FloatProcessor(w, h);
        else ip = new ColorProcessor(w, h);
        for (var fi2 = 0; fi2 < fills.length; fi2++) {
            var f = fills[fi2];
            if (z < f[0] || z >= f[1]) continue;
            var value = fval(f[6]);
            for (var y = f[2]; y < f[3]; y++) {
                for (var x = f[4]; x < f[5]; x++) {
                    if (bits === 32) ip.setf(x, y, value);
                    else ip.set(x, y, value | 0);
                }
            }
        }
        stack.addSlice("s" + (z + 1), ip);
    }
    return stack;
}

function makeStack(name) {
    if (TEMPLATES[name] === undefined) TEMPLATES[name] = buildStack(name);
    var t = TEMPLATES[name];
    var out = new ImageStack(t.getWidth(), t.getHeight());
    for (var z = 1; z <= t.size(); z++)
        out.addSlice(t.getSliceLabel(z), t.getProcessor(z).duplicate());
    return out;
}

// The bytes go in through a typed view rather than one `put` per pixel, for the same reason:
// a JS loop over 98,304 shorts is minutes and `ShortBuffer.put(short[])` is an `arraycopy`.
// Little-endian, C order, slice 0 first -- which is the order `--compare` rebuilds.
function putSlice(bb, px, bits) {
    if (bits === 8) { bb.put(px); return; }
    var view = bb.slice().order(ByteOrder.LITTLE_ENDIAN);
    if (bits === 16) { view.asShortBuffer().put(px); bb.position(bb.position() + px.length * 2); }
    else if (bits === 32) { view.asFloatBuffer().put(px); bb.position(bb.position() + px.length * 4); }
    else { view.asIntBuffer().put(px); bb.position(bb.position() + px.length * 4); }
}

function stackDigest(stack, bits) {
    var nz = stack.size(), w = stack.getWidth(), h = stack.getHeight();
    var per = (bits === 8) ? 1 : ((bits === 16) ? 2 : 4);
    var bb = ByteBuffer.allocate(nz * h * w * per).order(ByteOrder.LITTLE_ENDIAN);
    for (var z = 1; z <= nz; z++) putSlice(bb, stack.getProcessor(z).getPixels(), bits);
    return hex(MessageDigest.getInstance("MD5").digest(bb.array()));
}

// The digest with every NaN rewritten to `0x7fc00000`, and how many distinct payloads were
// found. #87's instrument: a row whose payloads survive is **copying** a NaN and one that
// canonicalises is **minting** one, and the z pass can do either.
function stackQnan(stack, bits) {
    if (bits !== 32) return ["-", "-", "-"];
    var nz = stack.size(), w = stack.getWidth(), h = stack.getHeight();
    var bb = ByteBuffer.allocate(nz * h * w * 4).order(ByteOrder.LITTLE_ENDIAN);
    var payloads = {}, nPayloads = 0, nNaN = 0;
    for (var z = 1; z <= nz; z++) {
        var px = stack.getProcessor(z).getPixels();
        for (var i = 0; i < w * h; i++) {
            var bits32 = Float_.floatToRawIntBits(px[i]);
            if ((bits32 & 0x7fffffff) > 0x7f800000) {
                nNaN++;
                var key = "" + (bits32 >>> 0);
                if (payloads[key] === undefined) { payloads[key] = 1; nPayloads++; }
                bits32 = 0x7fc00000;
            }
            bb.putInt(bits32);
        }
    }
    return [hex(MessageDigest.getInstance("MD5").digest(bb.array())),
            "" + nPayloads, "" + nNaN];
}

var IN_MD5 = {};
for (var mi = 0; mi < SPECIMEN_ORDER.length; mi++) {
    var mn = SPECIMEN_ORDER[mi];
    IN_MD5[mn] = stackDigest(makeStack(mn), SPECIMENS[mn][0]);
}

// The nine voxels every stack row records in full, from the shape alone. The two z-extreme
// slices come first because that is where a z kernel's shrinking neighbourhood shows up before
// anywhere else; `md5` is what discriminates, these are so a failure can be read.
function probePoints(w, h, d) {
    return [[0, 0, 0], [w - 1, h - 1, 0], [0, 0, d - 1], [w - 1, h - 1, d - 1],
            [(w / 2) | 0, (h / 2) | 0, (d / 2) | 0], [1 % w, 1 % h, 1 % d],
            [(w / 3) | 0, (h / 4) | 0, 0], [w - 1, 0, (d / 2) | 0], [0, h - 1, d - 1]];
}

function stackProbe(stack, bits) {
    var w = stack.getWidth(), h = stack.getHeight(), d = stack.size();
    var pts = probePoints(w, h, d);
    var out = [];
    for (var i = 0; i < pts.length; i++) {
        var p = pts[i];
        var v = stack.getVoxel(p[0], p[1], p[2]);
        if (bits === 32) out.push(f2b(v));
        else out.push("" + (v | 0));
    }
    return out.join("|");
}

function floatsDigest(arr) {
    var bb = ByteBuffer.allocate(arr.length * 4).order(ByteOrder.LITTLE_ENDIAN);
    bb.asFloatBuffer().put(arr);
    return hex(MessageDigest.getInstance("MD5").digest(bb.array())) + ":" + arr.length;
}

// The selections, per specimen. `rect` is `docs/wayfinder/command-effects.tsv:334`'s own
// `32,32,16,16` where the specimen is big enough to hold it and `1,1,2,2` where it is not;
// `line` is the **non-area** shape, and `blur`'s `imp.deleteRoi()` (`:39`) discards both without
// reading either -- which is the whole of this class's relationship with a selection, and is why
// the roi is an input here and never a cell of the blur itself.
var RECTS = {"g8": [32, 32, 16, 16], "g16": [32, 32, 16, 16]};
function applyRoi(imp, name, roiName) {
    if (roiName === null || roiName === "none") return;
    if (roiName === "line") { imp.setRoi(new LineRoi(0, 0, 2, 2)); return; }
    var r = RECTS[name] === undefined ? [1, 1, 2, 2] : RECTS[name];
    imp.setRoi(new Roi(r[0] | 0, r[1] | 0, r[2] | 0, r[3] | 0));
}

var okCount = 0;
var threwCount = 0;
var raisedCount = 0;

function emit(base, fields) {
    base.outcome = "OK";
    for (var i = 0; i < fields.length; i++) {
        base.field = fields[i][0];
        base.value = fields[i][1];
        if (i > 0) base.note = "";
        row(base);
    }
    okCount++;
}

// A throw this table **asked for** is `RAISED`; one nobody predicted is `THREW`, and
// `--measure` refuses the reference when `rows.threw` is not zero. `rank_filters_survey.measure`
// found why the distinction is worth a column: a driver that trusted the process exit status
// alone would go on to `--compare` against a truncated table and report the hole as agreement.
function emitThrew(base, e, expected) {
    base.outcome = expected ? "RAISED" : "THREW";
    base.field = "exception";
    // The class name only. A message carries an index that is a fact about the specimen's
    // shape, and `ArrayIndexOutOfBoundsException: -1` is one of those -- it is recorded in the
    // `state` cell, which is where the shape already lives.
    base.value = ("" + e).split(":")[0].split("(")[0];
    row(base);
    if (expected) raisedCount++; else threwCount++;
}

function baseFor(group, name, extra) {
    var s = SPECIMENS[name];
    var b = {group: group, specimen: name, bits: s[0], w: s[3], h: s[2], d: s[1],
             in_md5: IN_MD5[name]};
    if (extra) for (var k in extra) b[k] = extra[k];
    return b;
}

// What a stack row reports after a blur. The digest discriminates; the rest is so a diff names
// the branch rather than only the row.
function stackCells(stack, bits) {
    var q = stackQnan(stack, bits);
    return [["out_md5", stackDigest(stack, bits)],
            ["qnan_md5", q[0]],
            ["payloads", q[1]],
            ["nan", q[2]],
            ["probe", stackProbe(stack, bits)],
            ["size", "" + stack.size()],
            ["bitdepth", "" + stack.getBitDepth()]];
}

// ------------------------------------------------------------------ 1. statics
//
// The three `private static double` field initialisers (`:9`), read out of the class. Every
// `dialog` case is reset to these, and a click with no macro options is these.
step("group statics");
for (var sti = 0; sti < SIGMA_NAMES.length; sti++) {
    row({group: "statics", specimen: "-", bits: "-", w: "-", h: "-", d: "-",
         door: "field", state: "initial", in_md5: "-", outcome: "OK",
         field: SIGMA_NAMES[sti], value: d2s(SIGMA_INITIAL[SIGMA_NAMES[sti]]),
         note: sti === 0 ? "GaussianBlur3D.java:9" : ""});
}
okCount++;

// ------------------------------------------------------------------ 2. voxels
//
// `ImageStack.getVoxels` and `setVoxels`, both overloads, driven directly. This is the group the
// z pass is made of and PyFiji had neither method before this ticket.
step("group voxels");

// The slabs, as `[name, x0, y0, z0, w, h, d]` with `-1` standing for "the specimen's own".
// `zline` is `blurZ`'s own shape; `plane` is one slice; `whole` is the volume; `oob` runs one
// voxel past every edge, which is the arm that throws.
// `-1` is the **seven**-argument overload, which is a different method and not a default. On a
// 24-bit stack it packs the whole `0xAARRGGBB` int into a float (`ImageStack.java:485-488`), so
// `0xFF0A14C8` comes back as the *signed* -1.6247608E7 and the round trip through `(int)value`
// is exact only because a float32 happens to hold that one; `blurZ` never calls it, and it is
// here so the overload PyFiji had to write has a measured answer rather than a plausible one.
var CHANNELS = {"grey": [-1, 0], "rgb": [-1, 0, 1, 2]};

// `ImageStack.java:460` / `:505`, the one expression both overloads open with. It decides the
// **whole** slab at once, not per voxel, which is why a slab that is out of bounds anywhere
// takes the `getVoxel` arm everywhere -- and `getVoxel:424` throws.
function inBounds(x0, y0, z0, w, h, d, sw, sh, sd) {
    return x0 >= 0 && x0 + w <= sw && y0 >= 0 && y0 + h <= sh && z0 >= 0 && z0 + d <= sd;
}

var SLABS = [["zline", 0, 1, 0, -1, 1, -1],
             ["plane", 0, 0, 1, -1, -1, 1],
             ["whole", 0, 0, 0, -1, -1, -1],
             ["corner", 1, 1, 0, 2, 2, 2],
             ["oob", -1, 0, 0, -1, -1, -1]];

for (var vi = 0; vi < SPECIMEN_ORDER.length; vi++) {
    (function (name) {
        step("  voxels/getVoxels " + name);
        var s = SPECIMENS[name];
        var bits = s[0], nz = s[1], h = s[2], w = s[3];
        var chans = CHANNELS[bits === 24 ? "rgb" : "grey"];
        for (var si = 0; si < SLABS.length; si++) {
            var sl = SLABS[si];
            var sw = sl[4] === -1 ? w : sl[4];
            var sh = sl[5] === -1 ? h : sl[5];
            var sd = sl[6] === -1 ? nz : sl[6];
            if (sl[1] + sw > w + 1 || sh > h || sd > nz) continue;
            for (var ci = 0; ci < chans.length; ci++) {
                var ch = chans[ci];
                var base = baseFor("voxels", name,
                                   {door: "getVoxels", state: sl[0] + ":c" + ch,
                                    sigx: "-", sigy: "-", sigz: "-"});
                var stack = makeStack(name);
                try {
                    var got = ch < 0
                        ? stack.getVoxels(sl[1], sl[2], sl[3], sw, sh, sd, null)
                        : stack.getVoxels(sl[1], sl[2], sl[3], sw, sh, sd, null, ch);
                    emit(base, [["md5", floatsDigest(got)],
                                ["first", f2b(got[0])],
                                ["last", f2b(got[got.length - 1])]]);
                } catch (e) {
                    emitThrew(base, e, !inBounds(sl[1], sl[2], sl[3], sw, sh, sd, w, h, nz));
                }
            }
        }
    })(SPECIMEN_ORDER[vi]);
}

// The reuse property, which is what `blurZ`'s one `FloatProcessor` rests on: an argument of the
// right length is **refilled**, one of the wrong length is replaced (`ImageStack.java:461-462`).
step("group voxels: reuse");
for (var ri0 = 0; ri0 < SPECIMEN_ORDER.length; ri0++) {
    (function (name) {
        step("  voxels/reuse " + name);
        var s = SPECIMENS[name];
        var bits = s[0], nz = s[1], h = s[2], w = s[3];
        var stack = makeStack(name);
        var buf = stack.getVoxels(0, 0, 0, w, 1, nz, null, 0);
        var again = stack.getVoxels(0, h - 1, 0, w, 1, nz, buf, 0);
        var wrong = stack.getVoxels(0, 0, 0, w, 1, nz, new FloatArray(w * nz + 1), 0);
        // The processor `blurZ` builds once: it wraps `buf`, so a write through it is a write
        // into the array the next `setVoxels` will read.
        var fp = new FloatProcessor(w, nz, buf, null);
        var before = f2b(fp.getf(0, 0));
        buf[0] = 42.5;
        var after = f2b(fp.getf(0, 0));
        emit(baseFor("voxels", name, {door: "getVoxels", state: "reuse",
                                      sigx: "-", sigy: "-", sigz: "-"}),
             [["same", "" + (again === buf)],
              ["refilled", floatsDigest(again)],
              ["wronglength.same", "" + (wrong === buf)],
              ["fp.width", "" + fp.getWidth()],
              ["fp.height", "" + fp.getHeight()],
              ["fp.aliased", "" + (before !== after)],
              ["fp.after", f2b(fp.getf(0, 0))]]);
    })(SPECIMEN_ORDER[ri0]);
}

// `setVoxels`, and the arithmetic is the point. These values sit on both clamps, on the
// `+0.5f` rounding and on the three non-finite patterns -- and the 8- and 16-bit arms do that
// addition in **float** where `setVoxel`'s singular does it in double.
step("group voxels: setVoxels");
var SET_VALUES = [0.0, 0.4, 0.5, 0.6, 127.5, 128.5, 254.49, 254.5, 255.0, 255.4, 255.5,
                  256.0, 1000.0, 65534.5, 65535.4, 65536.0, -0.4, -0.5, -1.0, -1000.0,
                  ["bits", 0x7FC0DEAD], ["bits", 0x7F800000], ["bits", 0xFF800000],
                  ["bits", 0x80000000]];
for (var svi = 0; svi < SPECIMEN_ORDER.length; svi++) {
    (function (name) {
        step("  voxels/setVoxels " + name);
        var s = SPECIMENS[name];
        var bits = s[0], nz = s[1], h = s[2], w = s[3];
        var chans2 = CHANNELS[bits === 24 ? "rgb" : "grey"];
        for (var ci2 = 0; ci2 < chans2.length; ci2++) {
            var ch2 = chans2[ci2];
            var stack = makeStack(name);
            // One slab the width of the value list, written into the first row of z.
            var n = Math.min(SET_VALUES.length, w * nz);
            var buf = new FloatArray(w * nz);
            for (var i = 0; i < w * nz; i++) buf[i] = fval(SET_VALUES[i % SET_VALUES.length]);
            if (ch2 < 0) stack.setVoxels(0, 0, 0, w, 1, nz, buf);
            else stack.setVoxels(0, 0, 0, w, 1, nz, buf, ch2);
            emit(baseFor("voxels", name, {door: "setVoxels", state: "values:c" + ch2,
                                          sigx: "-", sigy: "-", sigz: "-"}),
                 stackCells(stack, bits).concat([["n", "" + n]]));
        }
        // Out of bounds: `setVoxel`'s guard has no else, so the write is **dropped** where
        // `getVoxels` would have thrown. The digest is the untouched specimen.
        var stack2 = makeStack(name);
        var buf2 = new FloatArray((w + 2) * (nz + 2));
        for (var j = 0; j < buf2.length; j++) buf2[j] = 7.0;
        var threw = null;
        try {
            stack2.setVoxels(-1, 0, -1, w + 2, 1, nz + 2, buf2, 0);
        } catch (e2) {
            threw = "" + e2;
        }
        var base2 = baseFor("voxels", name, {door: "setVoxels", state: "oob",
                                             sigx: "-", sigy: "-", sigz: "-"});
        if (threw !== null) emitThrew(base2, threw, true);
        else emit(base2, stackCells(stack2, bits));
        // The round trip: fetch and put back unchanged. An 8-bit specimen is exact, and a
        // 32-bit one is exact too because the slab is already float.
        var stack3 = makeStack(name);
        var rt = stack3.getVoxels(0, 0, 0, w, h, nz, null, 0);
        stack3.setVoxels(0, 0, 0, w, h, nz, rt, 0);
        emit(baseFor("voxels", name, {door: "setVoxels", state: "roundtrip",
                                      sigx: "-", sigy: "-", sigz: "-"}),
             stackCells(stack3, bits));
    })(SPECIMEN_ORDER[svi]);
}

// ------------------------------------------------------------------ 3. blurz
//
// `blurZ(ImageStack, double)` by reflection -- `private static`, so nothing but reflection
// reaches it, and it is the half of this class that is not `GaussianBlur`.
step("group blurz");
var Z_SIGMAS = [0.5, 1.0, 2.0, 9.0];
for (var bi = 0; bi < SPECIMEN_ORDER.length; bi++) {
    (function (name) {
        step("  blurz " + name);
        var bits = SPECIMENS[name][0];
        var many = (name === "g8" || name === "g16");
        for (var zi = 0; zi < Z_SIGMAS.length; zi++) {
            if (many && Z_SIGMAS[zi] !== 2.0) continue;
            var sigma = Z_SIGMAS[zi];
            var base = baseFor("blurz", name, {door: "blurZ", state: "-",
                                               sigx: "-", sigy: "-", sigz: d2s(sigma)});
            var stack = makeStack(name);
            try {
                BLUR_Z.invoke(null, stack, sigma);
                emit(base, stackCells(stack, bits));
            } catch (e) {
                emitThrew(base, e, false);
            }
        }
    })(SPECIMEN_ORDER[bi]);
}

// ------------------------------------------------------------------ 4. blur
//
// `public static blur(ImagePlus, double, double, double)` -- the whole method, which is what
// `run` calls and what every other caller in ij1 calls.
step("group blur");
function emitBlur(name, t, roiName) {
    var bits = SPECIMENS[name][0];
    var base = baseFor("blur", name, {door: "blur", state: roiName === null ? "-" : roiName,
                                      sigx: d2s(t[0]), sigy: d2s(t[1]), sigz: d2s(t[2])});
    var stack = makeStack(name);
    var imp = new ImagePlus(name, stack);
    applyRoi(imp, name, roiName);
    try {
        GaussianBlur3D.blur(imp, t[0], t[1], t[2]);
        var cells = stackCells(imp.getStack(), bits);
        cells.push(["roi.after", imp.getRoi() === null ? "null" : "" + imp.getRoi().getType()]);
        cells.push(["display", d2s(imp.getDisplayRangeMin()) + "/" +
                               d2s(imp.getDisplayRangeMax())]);
        emit(base, cells);
    } catch (e) {
        emitThrew(base, e, false);
    }
}
for (var si5 = 0; si5 < SMALL_ORDER.length; si5++)
    for (var ti = 0; ti < TRIPLES.length; ti++)
        emitBlur(SMALL_ORDER[si5], TRIPLES[ti], null);
// The two committed specimens, at the click's own triple, and with the selection the recorded
// cell was driven with -- `deleteRoi` is half that cell.
emitBlur("g8", [2, 2, 2], "rect");
emitBlur("g16", [2, 2, 2], "rect");
emitBlur("s8", [2, 2, 2], "rect");
emitBlur("s8", [2, 2, 2], "line");

// ------------------------------------------------------------------ 5. dialog
//
// `showDialog()` under macro options. It reads the three fields back with `getNextNumber` and
// **never tests `gd.invalidNumber`**, which is safe for a reason worth measuring rather than
// assuming: under macro options `getNextNumber` answers
// `Macro.getValue(macroOptions, label, defaultText)` (`GenericDialog.java:1290-1300`), and the
// default text is the number `addNumericField` was given -- which is the static. So an options
// string that names **no** key is exactly a click on the three defaults, `partial` keeps the two
// it does not name, and the only way to reach a NaN sigma is to name a key and give it something
// that is not a number. `badvalue` is that arm, and `NaN>0.0` is false in both halves of `blur`,
// so it is the one options string that blurs nothing at all.
step("group dialog");
Thread.currentThread().setName("Run$_gb3d");
var DIALOG_CASES = [
    ["defaults", "x=2 y=2 z=2 "],
    ["nokeys", "wontmatch=1 "],
    ["partial", "x=3 "],
    ["zeros", "x=0 y=0 z=0 "],
    ["negative", "x=-1 y=2 z=3 "],
    ["fractional", "x=1.5 y=0.25 z=8.6 "],
    ["big", "x=12 y=0 z=9 "],
    ["badvalue", "x=abc y=2 z=2 "]
];
for (var di = 0; di < DIALOG_CASES.length; di++) {
    (function (c) {
        resetStatics();
        var base = {group: "dialog", specimen: "-", bits: "-", w: "-", h: "-", d: "-",
                    door: "showDialog", state: c[0], in_md5: "-",
                    sigx: "-", sigy: "-", sigz: "-", note: c[1]};
        try {
            Macro.setOptions(Thread.currentThread(), c[1]);
            var ok = SHOW_DIALOG.invoke(new GaussianBlur3D());
            var cells = [["returned", "" + ok]];
            for (var k = 0; k < SIGMA_NAMES.length; k++)
                cells.push([SIGMA_NAMES[k], d2s(SIGMA_FIELDS[SIGMA_NAMES[k]].get(null))]);
            emit(base, cells);
        } catch (e) {
            emitThrew(base, e, false);
        }
        Macro.setOptions(Thread.currentThread(), null);
    })(DIALOG_CASES[di]);
}
resetStatics();

// ------------------------------------------------------------------ 6. row
//
// `new GaussianBlur3D().run("")` end to end, which is what a click does and what `IJ.run` does.
// `run` opens with `IJ.getImage()`, and `WindowManager.java:69-76` reads a table keyed by the
// calling **thread**, so `setTempCurrentImage` hands the plugin an image with no window.
//
// The first two cases are `docs/wayfinder/command-effects.tsv:334`'s own specimens with its own
// selection, so the committed cell is re-derived here through a second instrument.
step("group row");
function emitRow(caseName, name, options, roiName, note) {
    var bits = SPECIMENS[name][0];
    var base = baseFor("row", name, {door: "run", state: caseName,
                                     sigx: "-", sigy: "-", sigz: "-", note: note});
    resetStatics();
    var stack = makeStack(name);
    var imp = new ImagePlus(name, stack);
    applyRoi(imp, name, roiName);
    IJ.getErrorMessage();                              // drain, IJ.java:868-872
    Macro.setOptions(Thread.currentThread(), options);
    WindowManager.setTempCurrentImage(imp);
    try {
        new GaussianBlur3D().run("");
        var cells = stackCells(imp.getStack(), bits);
        cells.push(["roi.after", imp.getRoi() === null ? "null" : "" + imp.getRoi().getType()]);
        for (var k = 0; k < SIGMA_NAMES.length; k++)
            cells.push([SIGMA_NAMES[k], d2s(SIGMA_FIELDS[SIGMA_NAMES[k]].get(null))]);
        var msg = IJ.getErrorMessage();
        cells.push(["error", msg === null ? "null" : "" + msg]);
        emit(base, cells);
    } catch (e) {
        emitThrew(base, e, false);
    }
    WindowManager.setTempCurrentImage(null);
    Macro.setOptions(Thread.currentThread(), null);
    resetStatics();
}
//: `[case, specimen, options, roi, note]`, and **mirrored literally in
//: tools/gaussian_blur_3d_survey.py** -- the case name is the join, so a case added on one side
//: and not the other is a missing row rather than a silently different drive.
var ROW_CASES = [
    ["cellA", "g8", "x=2 y=2 z=2 ", "rect", "command-effects.tsv:334, specimen A"],
    ["cellB", "g16", "x=2 y=2 z=2 ", "rect", "command-effects.tsv:334, specimen B"],
    ["plain", "s8", "x=2 y=2 z=2 ", null, ""],
    ["nokeys", "s8", "wontmatch=1 ", null, "no key named, so the three statics stand"],
    ["badvalue", "s8", "x=abc y=2 z=2 ", null, "a key with no number, which is the NaN arm"],
    ["line", "s8", "x=0 y=0 z=2 ", "line", "a line selection, which deleteRoi discards"],
    ["two", "two8", "x=1 y=1 z=1 ", null, ""],
    ["one", "one8", "x=2 y=2 z=2 ", null, ""],
    ["s16", "s16", "x=2 y=2 z=2 ", null, ""],
    ["f32", "f32", "x=2 y=2 z=2 ", null, ""],
    ["rgb", "rgb", "x=2 y=2 z=2 ", null, ""]
];
for (var rci = 0; rci < ROW_CASES.length; rci++) {
    var rc = ROW_CASES[rci];
    emitRow(rc[0], rc[1], rc[2], rc[3], rc[4]);
}

// ------------------------------------------------------------------ 7. composite
//
// `:13-16` -- the refusal, and it is `isComposite() && getNChannels()==getStackSize()` rather
// than `isComposite()` alone, so a composite with slices **as well as** channels blurs. The
// error goes to `System.out` here (`IJ.java:816-817`) and `IJ.getErrorMessage()` reads it back.
step("group composite");
function emitComposite(name, channels, slices, note) {
    var CompositeImage = Java.type("ij.CompositeImage");
    var bits = SPECIMENS[name][0];
    var base = baseFor("composite", name, {door: "run", state: channels + "c" + slices + "z",
                                           sigx: "-", sigy: "-", sigz: "-", note: note});
    resetStatics();
    var stack = makeStack(name);
    var imp = new ImagePlus(name, stack);
    imp.setDimensions(channels, slices, 1);
    var ci = null;
    try {
        ci = new CompositeImage(imp, CompositeImage.COMPOSITE);
    } catch (e0) {
        emitThrew(base, e0, false);
        return;
    }
    IJ.getErrorMessage();
    Macro.setOptions(Thread.currentThread(), "x=2 y=2 z=2 ");
    WindowManager.setTempCurrentImage(ci);
    try {
        new GaussianBlur3D().run("");
        var cells = [["isComposite", "" + ci.isComposite()],
                     ["nChannels", "" + ci.getNChannels()],
                     ["stackSize", "" + ci.getStackSize()],
                     ["out_md5", stackDigest(ci.getStack(), bits)]];
        var msg = IJ.getErrorMessage();
        cells.push(["error", msg === null ? "null" : "" + msg]);
        emit(base, cells);
    } catch (e) {
        emitThrew(base, e, false);
    }
    WindowManager.setTempCurrentImage(null);
    Macro.setOptions(Thread.currentThread(), null);
    resetStatics();
}
emitComposite("s8", 6, 1, "channels == stackSize, which is the refusal");
emitComposite("s8", 3, 2, "channels and slices, which blurs");

// ------------------------------------------------------------------ 8. hyper
//
// `blurHyperStackZ` and the `getVolume` under it, both `private static`. `getVolume` builds a
// **new** `ImageStack` out of `stack1.getProcessor(n)`, and `addSlice(ImageProcessor)` stores
// that processor's own array -- so the sub-volume shares its pixels with the image and a blur of
// the volume is a blur of the image. That aliasing is the whole mechanism, and `volume.same`
// records it against the parent's slice rather than asserting it.
step("group hyper");
function emitHyper(name, channels, slices, frames, sigma, note) {
    var bits = SPECIMENS[name][0];
    var base = baseFor("hyper", name,
                       {door: "blurHyperStackZ", state: channels + "c" + slices + "z" + frames + "t",
                        sigx: "-", sigy: "-", sigz: d2s(sigma), note: note});
    var stack = makeStack(name);
    var imp = new ImagePlus(name, stack);
    imp.setDimensions(channels, slices, frames);
    imp.setOpenAsHyperStack(true);
    try {
        var vol = GET_VOLUME.invoke(null, imp, 1, 1);
        var same = vol.getPixels(1) === imp.getStack().getPixels(
            imp.getStackIndex(1, 1, 1));
        var cells = [["volume.size", "" + vol.size()],
                     ["volume.md5", stackDigest(vol, bits)],
                     ["volume.same", "" + same],
                     ["isHyperStack", "" + imp.isHyperStack()]];
        BLUR_HYPER_Z.invoke(null, imp, sigma);
        cells = cells.concat(stackCells(imp.getStack(), bits));
        emit(base, cells);
    } catch (e) {
        emitThrew(base, e, false);
    }
}
emitHyper("s8", 2, 3, 1, 2.0, "two channels, three slices");
emitHyper("s8", 3, 1, 2, 2.0, "getVolume's nSlices==1 arm, which walks frames");
emitHyper("s8", 1, 6, 1, 2.0, "one channel, which is blurZ over the whole stack");
emitHyper("s16", 1, 5, 1, 1.0, "");

// ------------------------------------------------------------------ write
var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w0.write(rows[wi] + "\n");
    w0.flush();
}
w0.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pi = 0; pi < PREF_KEYS_AFTER.length; pi++) {
    var k0 = PREF_KEYS_AFTER[pi];
    var seen = false;
    for (var pj = 0; pj < PREF_KEYS_BEFORE.length; pj++) {
        if (PREF_KEYS_BEFORE[pj] === k0) { seen = true; break; }
    }
    if (!seen) foreign.push(k0);
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("prefs.loaded", PREF_KEYS_AFTER.length > 0);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("xsigma.initial", d2s(SIGMA_INITIAL["xsigma"]));
envRow("ysigma.initial", d2s(SIGMA_INITIAL["ysigma"]));
envRow("zsigma.initial", d2s(SIGMA_INITIAL["zsigma"]));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("triples", TRIPLES.length);
envRow("rows", rows.length);
envRow("rows.ok", okCount);
envRow("rows.raised", raisedCount);
envRow("rows.threw", threwCount);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("prefs: " + PREF_KEYS_BEFORE.length + " -> " + PREF_KEYS_AFTER.length +
     " keys, foreign=" + (foreign.length === 0 ? "none" : foreign.join(",")));
step("cases: " + okCount + " OK, " + raisedCount + " raised, " + threwCount + " threw");

System.exit(0);
