// What ij1 1.54p itself makes of `ij.plugin.Concatenator`, on twenty-five specimens.
//
// Run:
//   python tools/concatenator_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/concatenator_reference.js
//   python tools/concatenator_survey.py --compare
//
// Writes `docs/wayfinder/concatenator-reference.tsv` and `-env.tsv`, which
// `tests/test_concatenator.py` reads back and compares cell for cell against PyFiji's own
// `concatenator`. Findings in `docs/wayfinder/concatenator.md` (#91).
//
// WHY THE SUBJECT IS A PAIR CONTRACT AND NOT ONE CALL
// --------------------------------------------------
// `smFRETSpotFinder.run` concatenates the overlap mask and the background mask into a
// two-slice stack, saves it as `_spotf_masks.tif`, and `smFRETAnalyzer.loadMasks` reads
// slice 1 and slice 2 back out **by index**. So the thing to measure is not only what the
// concatenation contains but what shape it claims to be: `createHypervol` ends in
// `setDimensions(1, stackSize, getStackSize()/stackSize)` and `setOpenAsHyperStack(true)`
// (`:200-203`) whenever every source has the same slice count — and for two single planes
// that makes the result a **two-frame hyperstack whose `getNSlices()` is 1**. `dims`,
// `stacksize` and `hyper` are three columns for exactly that reason.
//
// NOTHING IS OPENED, AND THE SUBJECT READS NO PREFERENCE
// -----------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` on the classpath measures
// `ij/plugin` with no Fiji anywhere, and #89's correction explains why resolving
// `ij.io.Opener` would load this machine's `IJ_Prefs.txt` before anything is measured.
//
// `Concatenator` mentions `Prefs` nowhere. #88's rule — extend the check to the static
// initialiser of every class the *specimens* travel through — reaches `ij.gui.NewImage`
// here as well (`ImageStack.create`'s route, five `Prefs.getInt` field initialisers), plus
// `ij.CompositeImage`, `ij.process.LUT` and `ij.measure.Calibration`. So the env table's
// job is to say the run stayed preference-free **by measurement**.
//
// THREE COLLABORATORS THIS SCRIPT REACHES THAT A SOURCE READING WOULD NOT WARN ABOUT
// ---------------------------------------------------------------------------------
//   `ImagePlus.hide()`   `:187`, and with `win==null` it is three lines — `img = null`,
//                        `Interpreter.removeBatchModeImage(this)`, return
//                        (`ImagePlus.java:456-461`). No window, so nothing to close and no
//                        `image.loc` written back to the preferences file.
//   `ImagePlus.close()`  `:310`, and with `win==null` it reaches `WindowManager` — but only
//                        `getCurrentImage()` and `setTempCurrentImage(null)`
//                        (`ImagePlus.java:473-483`), neither of which loads a preference.
//   `Recorder.scriptMode()` `:124`, a bare static read that is **false** with no Recorder
//                        frame, so `recordCall` is never reached.
//
// THE LOG IS A COLUMN, AND UNDER `jjs` IT HAS TO BE GIVEN SOMEWHERE TO LAND
// ------------------------------------------------------------------------
// `createHypervol` reports an image it **omitted** with `IJ.log` and nothing else
// (`:176-177`) — the returned stack simply has one slice fewer. That is `measuring.md`
// §1's *"the Log is a column of the reference, not a diagnostic"* exactly, and here it
// needs one extra step: `IJ.log` writes nowhere at all when `logPanel==null && ij==null`
// (`IJ.java:554-561`), and `IJ.getLog()` additionally requires `ij!=null` (`:620`). So the
// private static `IJ.logPanel` is given a bare `ij.text.TextPanel` by reflection and read
// back directly. Without it, the `Omitting …` rows would have looked identical to the rows
// that concatenated everything.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). `measuring.md` §1 has the list; §3 has #90's
// varargs-box rule, which this script owes for `findMaxDimensions` and `getInitialNames`
// alike: `Method.invoke` takes `Object...` and Nashorn **spreads** a Java array across it,
// so an array parameter needs a real `Object[1]` built by hand.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before anything else**, because it cannot be read twice in one JVM (#89's first
// rule). Nothing below is expected to load the file; the point is to say so with a pair of
// measurements rather than with a paragraph.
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
var IJ = Java.type("ij.IJ");
var Concatenator = Java.type("ij.plugin.Concatenator");
var TextPanel = Java.type("ij.text.TextPanel");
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
var OUT = REPO + "/docs/wayfinder/concatenator-reference.tsv";
var ENV = REPO + "/docs/wayfinder/concatenator-env.tsv";

// ------------------------------------------------------------------ the log
// See the header. `IJ.logPanel` is `private static TextPanel` (`IJ.java:71`); a bare
// `TextPanel` needs no peer, and `getText()` is the readable end.
var LOG_FIELD = IJ.class.getDeclaredField("logPanel");
LOG_FIELD.setAccessible(true);
var LOG_PANEL = new TextPanel();
LOG_FIELD.set(null, LOG_PANEL);

function clearLog() {
    LOG_PANEL.clear();
}

function readLog() {
    var t = LOG_PANEL.getText();
    if (t === null || t.length() === 0) return "-";
    // One case is one row, so the newlines are flattened — `measuring.md` §1's rule.
    return String(t).replace(/[\r\n]+$/, "").replace(/[\r\n]+/g, "\\n");
}

// `IJ.getErrorMessage()` **clears** `lastErrorMessage` as it reads (`IJ.java:868-872`), so
// it is read exactly once per row and drained before each one.
function drainError() {
    IJ.getErrorMessage();
}

function readError() {
    var m = IJ.getErrorMessage();
    return m === null ? "-" : String(m).replace(/[\r\n]+/g, "\\n");
}

// ------------------------------------------------------------------ reflection
// `createHypervol`, `concat` and `findMaxDimensions` are private; `isDuplicated` is
// package-private. Rebuilding any of them in the script would have measured the script.
var IS_DUPLICATED = Concatenator.class.getDeclaredMethod(
    "isDuplicated", Java.type("ij.ImagePlus").class, Integer.TYPE);
IS_DUPLICATED.setAccessible(true);
var FIND_MAX = Concatenator.class.getDeclaredMethod(
    "findMaxDimensions", Java.type("ij.ImagePlus[]").class);
FIND_MAX.setAccessible(true);
var IMAGES_FIELD = Concatenator.class.getDeclaredField("images");
IMAGES_FIELD.setAccessible(true);
var MAXW_FIELD = Concatenator.class.getDeclaredField("maxWidth");
MAXW_FIELD.setAccessible(true);
var MAXH_FIELD = Concatenator.class.getDeclaredField("maxHeight");
MAXH_FIELD.setAccessible(true);
var IM4D_FIELD = Concatenator.class.getDeclaredField("im4D");
IM4D_FIELD.setAccessible(true);

// **The varargs box, by hand** (`measuring.md` §3, #90). `FIND_MAX.invoke(c, arr)` spreads
// the `ImagePlus[]` across `invoke`'s `Object...`, so a two-image array arrives as two
// arguments and Java answers `wrong number of arguments`.
function invoke1(method, target, arg) {
    var box = new (Java.type("java.lang.Object[]"))(1);
    box[0] = arg;
    return method.invoke(target, box);
}

// ------------------------------------------------------------------ the specimens
// **The same recipe as `tools/concatenator_survey.py`'s `SPECIMENS`**, and `in_md5` is
// what says the two agree. A fill is [z0, z1, y0, y1, x0, x1, value]; a value written as
// ["bits", n] is a float32 **bit pattern**.
//
// Six things beyond the voxels are part of a specimen here, because `Concatenator` reads
// every one of them:
//
//   title       `createHypervol` writes it into the `Image Titles` property (`:184`) and
//               `IJ.log` names it when a type mismatch omits the image (`:176`).
//   dims        `[nc, nz, nt]`. `concatenate` dispatches on `getNChannels()>1` (`:120`),
//               and `concatenateHyperstacks` concatenates along **z** or **t** depending
//               on `slices>1 && frames==1` (`:237`).
//   composite   `isComposite()` is the other half of that dispatch, and `:298-301` copies
//               the source's display mode and LUTs where the source is one.
//   cal         `createHypervol` takes the **first** image's calibration unconditionally
//               (`:159`, `:195`); `concatenateHyperstacks` drops it unless every source
//               agrees (`:252-256`).
//   range       `min`/`max` come off the first image's processor (`:166-167`) and are
//               pushed onto the result at `:199`.
//   labels      `concat` copies `stack1.getSliceLabel(slice)` onto every slice it writes
//               (`:213`, `:224`), and so does `concatenateHyperstacks` (`:283`, `:289`).
//   info        `concatenate` copies `imp0.getProperty("Info")` onto the result (`:131`),
//               and `setProperty(key, null)` **removes** the key rather than storing one.
var SPECIMENS = {
    // The smFRET shape: the two masks `smFRETSpotFinder` concatenates, in its own order.
    msk1: {bits: 8, d: 1, h: 4, w: 5, title: "overlap mask", fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255],
        [0, 1, 3, 4, 0, 1, 0]]},
    msk2: {bits: 8, d: 1, h: 4, w: 5, title: "background mask", fills: [
        [0, 1, 0, 4, 0, 5, 90], [0, 1, 2, 4, 0, 5, 3], [0, 1, 0, 1, 4, 5, 250]]},
    // Two 8-bit stacks of three slices with **slice labels**, plus one of two slices so a
    // pair can have unequal depths — which is what clears `im4D` at `:172-174`.
    stk3: {bits: 8, d: 3, h: 3, w: 4, title: "movie.tif",
           labels: ["one", "two", "three"], fills: [
        [0, 3, 0, 3, 0, 4, 20], [0, 1, 0, 3, 0, 4, 5], [2, 3, 0, 3, 0, 4, 255],
        [1, 2, 1, 2, 2, 3, 128]]},
    stk3b: {bits: 8, d: 3, h: 3, w: 4, title: "third.tif",
            labels: ["alpha", "beta", "gamma"], fills: [
        [0, 3, 0, 3, 0, 4, 60], [1, 2, 0, 3, 0, 4, 0], [0, 1, 2, 3, 3, 4, 200]]},
    stk2: {bits: 8, d: 2, h: 3, w: 4, title: "second.tif",
           labels: ["only", "other"], fills: [
        [0, 2, 0, 3, 0, 4, 33], [1, 2, 0, 1, 0, 4, 111]]},
    // Bigger and odd-bigger, for `findMaxDimensions` and the centred `insert` at
    // `:220-223`. 7x6 against 5x4 gives an offset of (1, 1); 7x6 against 6x5 gives (0, 0),
    // so the pad lands entirely on the right and bottom.
    big8: {bits: 8, d: 1, h: 6, w: 7, title: "bigger", fills: [
        [0, 1, 0, 6, 0, 7, 44], [0, 1, 0, 2, 0, 2, 255], [0, 1, 5, 6, 6, 7, 1]]},
    odd8: {bits: 8, d: 1, h: 5, w: 6, title: "odd", fills: [
        [0, 1, 0, 5, 0, 6, 77], [0, 1, 4, 5, 5, 6, 222]]},
    // 16-bit, and deliberately **larger** than the 8-bit specimens: `findMaxDimensions`
    // skips an image whose type differs from the first's (`:483-484`), so a bigger 16-bit
    // second image does not enlarge the canvas and a bigger 16-bit *first* image does.
    s16: {bits: 16, d: 1, h: 6, w: 7, title: "sixteen", fills: [
        [0, 1, 0, 6, 0, 7, 1000], [0, 1, 0, 6, 5, 7, 65535], [0, 1, 2, 3, 1, 2, 0]]},
    f32: {bits: 32, d: 1, h: 4, w: 5, title: "float", fills: [
        [0, 1, 0, 4, 0, 5, -1000.0], [0, 1, 0, 4, 2, 5, 1000000.0],
        [0, 1, 1, 2, 1, 2, 0.25], [0, 1, 3, 4, 4, 5, ["bits", 0x7FC0DEAD]]]},
    f32b: {bits: 32, d: 1, h: 4, w: 5, title: "float two", fills: [
        [0, 1, 0, 4, 0, 5, 2.5], [0, 1, 0, 1, 0, 5, -0.0]]},
    // 24-bit RGB with one alpha-0 voxel, so a concatenation of two of them says whether
    // the alpha byte rides across.
    rgb24: {bits: 24, d: 1, h: 4, w: 5, title: "rgb one", fills: [
        [0, 1, 0, 4, 0, 5, 0xFF0A14C8], [0, 1, 0, 4, 3, 5, 0xFFC81400],
        [0, 1, 1, 2, 1, 2, 0xFFFFFFFF], [0, 1, 2, 3, 2, 3, 0x00FFFFFF]]},
    rgb24b: {bits: 24, d: 1, h: 4, w: 5, title: "rgb two", fills: [
        [0, 1, 0, 4, 0, 5, 0xFF102030], [0, 1, 3, 4, 0, 5, 0x00000000]]},
    // A calibrated 8-bit plane and a differently-calibrated one, for both calibration
    // rules — `createHypervol`'s unconditional take and `concatenateHyperstacks`' check.
    cal8: {bits: 8, d: 1, h: 4, w: 5, title: "calibrated",
           cal: [0.5, 0.25, 2.0, "micron"], fills: [
        [0, 1, 0, 4, 0, 5, 17], [0, 1, 1, 3, 1, 4, 199]]},
    // A display range that is not the 8-bit default, so `:166-167`'s `getMin()`/`getMax()`
    // and `:199`'s `setMinAndMax` are visible as something other than 0/255.
    rng8: {bits: 8, d: 1, h: 4, w: 5, title: "ranged", range: [20, 100], fills: [
        [0, 1, 0, 4, 0, 5, 55], [0, 1, 0, 1, 0, 5, 5]]},
    // An `Info` property, which `concatenate` copies off `images[0]` at `:130-131`.
    inf8: {bits: 8, d: 1, h: 4, w: 5, title: "with info",
           info: "Concatenator=yes\nSlice=1", fills: [
        [0, 1, 0, 4, 0, 5, 66], [0, 1, 2, 4, 2, 5, 9]]},
    // One-channel hyperstacks, 3 slices x 2 frames. `getNChannels()` is 1, so these go
    // through `createHypervol` and their frame split is **discarded** — the result is
    // re-cut by `setDimensions(1, stackSize, total/stackSize)` at `:201`.
    hyp8: {bits: 8, d: 6, h: 3, w: 4, title: "hyper one", dims: [1, 3, 2], fills: [
        [0, 6, 0, 3, 0, 4, 11], [0, 1, 0, 3, 0, 4, 1], [1, 2, 0, 3, 0, 4, 2],
        [2, 3, 0, 3, 0, 4, 3], [3, 4, 0, 3, 0, 4, 4], [4, 5, 0, 3, 0, 4, 5],
        [5, 6, 0, 3, 0, 4, 250]]},
    hyp8b: {bits: 8, d: 6, h: 3, w: 4, title: "hyper two", dims: [1, 3, 2], fills: [
        [0, 6, 0, 3, 0, 4, 70], [0, 3, 1, 2, 1, 3, 0], [3, 6, 0, 1, 0, 4, 255]]},
    // **Two channels, three slices, one frame** — so `getNChannels()>1` sends these down
    // `concatenateHyperstacks` and `concatSlices` is true: they concatenate along z.
    mc8: {bits: 8, d: 6, h: 3, w: 4, title: "twochan", dims: [2, 3, 1], fills: [
        [0, 6, 0, 3, 0, 4, 100], [0, 1, 0, 3, 0, 4, 1], [1, 2, 0, 3, 0, 4, 2],
        [2, 3, 0, 3, 0, 4, 3], [3, 4, 0, 3, 0, 4, 4], [4, 5, 0, 3, 0, 4, 5],
        [5, 6, 0, 3, 0, 4, 6]]},
    mc8b: {bits: 8, d: 6, h: 3, w: 4, title: "twochan two", dims: [2, 3, 1], fills: [
        [0, 6, 0, 3, 0, 4, 200], [0, 2, 0, 3, 0, 4, 210], [4, 6, 0, 3, 0, 4, 220]]},
    // **Two channels, one slice, three frames** — `concatSlices` false, so these
    // concatenate along t and `slices2` ends up the *last* image's slice count (`:274`).
    mc8t: {bits: 8, d: 6, h: 3, w: 4, title: "framed", dims: [2, 1, 3], fills: [
        [0, 6, 0, 3, 0, 4, 130], [0, 2, 0, 3, 0, 4, 131], [4, 6, 0, 3, 0, 4, 139]]},
    mc8tb: {bits: 8, d: 6, h: 3, w: 4, title: "framed two", dims: [2, 1, 3], fills: [
        [0, 6, 0, 3, 0, 4, 230], [2, 4, 0, 3, 0, 4, 239]]},
    // Real `CompositeImage`s, in COMPOSITE mode and with a **custom** LUT on channel 1, so
    // `copyLuts`' three effects (the palettes, the mode, `customLuts`) are all observable.
    cmp8: {bits: 8, d: 4, h: 3, w: 4, title: "composite", dims: [2, 2, 1],
           composite: "cyan", fills: [
        [0, 4, 0, 3, 0, 4, 150], [0, 1, 0, 3, 0, 4, 151], [3, 4, 0, 3, 0, 4, 159]]},
    cmp8b: {bits: 8, d: 4, h: 3, w: 4, title: "composite two", dims: [2, 2, 1],
            composite: "plain", fills: [
        [0, 4, 0, 3, 0, 4, 250], [1, 2, 0, 3, 0, 4, 251]]},
    // ---- appended by the mutation pass, for two lines nothing above could see ----
    // An **inverting** LUT, which is the only way to make the new stack's `cm` (`:165`)
    // observable: `new ImageStack(w, h, cm)` takes the colour model off the *first* image's
    // processor and every slice the stack hands back then carries it, so a transcription
    // that passed `null` would agree on every column the reference had.
    inv8: {bits: 8, d: 1, h: 4, w: 5, title: "inverted", lut: "invert", fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255]]},
    // A second `Info` carrier, so a concatenation with an omitted image in the middle has
    // **two** filled property slots — which is what separates `propertyArr[count]` (`:183`,
    // compacted) from `propertyArr[i]`. One filled slot is in the same place either way.
    inf8b: {bits: 8, d: 1, h: 4, w: 5, title: "more info",
            info: "Second=yes", fills: [
        [0, 1, 0, 4, 0, 5, 88], [0, 1, 0, 2, 0, 3, 4]]}
};

var SPECIMEN_ORDER = ["msk1", "msk2", "stk3", "stk3b", "stk2", "big8", "odd8", "s16",
                      "f32", "f32b", "rgb24", "rgb24b", "cal8", "rng8", "inf8", "hyp8",
                      "hyp8b", "mc8", "mc8b", "mc8t", "mc8tb", "cmp8", "cmp8b",
                      "inv8", "inf8b"];

function fillValue(v) {
    if (v instanceof Array) return Java.type("java.lang.Float").intBitsToFloat(v[1] | 0);
    return v;
}

// A fresh `ImagePlus` per row, built through `ImageStack.create` and `setVoxel` rather
// than by handing arrays to `addSlice` — #88's rule, so the specimen goes in through the
// same coercion a concatenated stack's pixels come out through.
//
// **`| 0` for RGB.** `setVoxel`'s 24-bit arm is a bare `(int)value` and a Java narrowing
// cast saturates, so an unsigned `0xFF0A14C8` arriving as a Nashorn 4279240904.0 would
// come out `Integer.MAX_VALUE`.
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
    if (s.labels)
        for (var li = 0; li < s.labels.length; li++)
            st.setSliceLabel(s.labels[li], li + 1);
    return st;
}

function makeImage(name) {
    var s = SPECIMENS[name];
    var imp = new ImagePlus(s.title, makeStack(name));
    if (s.dims) imp.setDimensions(s.dims[0], s.dims[1], s.dims[2]);
    if (s.range) imp.getProcessor().setMinAndMax(s.range[0], s.range[1]);
    if (s.cal) {
        var cal = imp.getCalibration();
        cal.pixelWidth = s.cal[0];
        cal.pixelHeight = s.cal[1];
        cal.pixelDepth = s.cal[2];
        cal.setUnit(s.cal[3]);
    }
    if (s.info) imp.setProperty("Info", s.info);
    if (s.lut === "invert") {
        // `ImageProcessor.invertLut` (`:1093-1105`) reverses the ramp in place — what
        // `Image ▸ Lookup Tables ▸ Invert LUT` does, and not the same as inverting pixels.
        imp.getProcessor().invertLut();
    }
    if (s.composite) {
        var ci = new CompositeImage(imp, CompositeImage.COMPOSITE);
        if (s.composite !== "plain")
            ci.setChannelLut(LUT.createLutFromColor(Color.cyan), 1);
        imp = ci;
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
// produces for a `(depth, height, width)` array. **Every put is a bulk put**: reading
// `px[i]` in Nashorn converts through a JS `double` and a float NaN's payload is not
// guaranteed to survive that, and `f32` carries `0x7fc0dead` on purpose.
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

// The nine probes, at coordinates computed from the shape alone — the same `probe_points`
// the survey computes. Read out of the byte buffer, for the reason above.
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

function js(x) {
    // Nashorn's own printing of a double, which the survey's `_js` reproduces.
    return String(x);
}

function lutDigest(lut) {
    if (lut === null) return "-";
    var b = lut.getBytes();
    if (b === null) return "notsize256";
    return md5OfBytes(b);
}

function channelLuts(imp) {
    if (!imp.isComposite()) return "-";
    var out = [];
    for (var c = 1; c <= imp.getNChannels(); c++) {
        var lut = imp.getChannelLut(c);
        out.push(lutDigest(lut) + "@" + js(lut.min) + ":" + js(lut.max));
    }
    return out.join("|");
}

// Every slice label of the result, `|`-joined, with `~` for a null — which is what an
// unlabelled slice carries and what a **padded** slice keeps.
function labelsOf(st) {
    if (st === null || st.size() === 0) return "-";
    var out = [];
    for (var i = 1; i <= st.size(); i++) {
        var l = st.getSliceLabel(i);
        out.push(l === null ? "~" : String(l).replace(/[\r\n\t|]/g, " "));
    }
    return out.join("|");
}

// The front processor's `IndexColorModel` as 768 planar bytes, digested. A `ColorProcessor`
// has a `DirectColorModel` and so no palette at all, which is the `-` case.
function paletteOf(imp) {
    // **Composites excluded, and the reason is a documented PyFiji divergence.** ij1's front
    // processor keeps whatever colour model its stack gave it until `updateImage`'s COLOR arm
    // runs `ip.setLut(lut[currentChannel])` (`CompositeImage.java:226-232`), and nothing here
    // draws — so ij1 answers the grey ramp. PyFiji's `ImagePlus.color_model` getter derives
    // that case from `luts[c]` eagerly (#52's `composite.tif` is where that split was
    // measured), so it answers the channel's palette. Both are right about their own moment
    // and the column cannot hold both, so it measures the arm this column exists for:
    // `new ImageStack(w, h, cm)` at `:165`, on the plain path.
    if (imp.isComposite()) return "composite";
    var ip = imp.getProcessor();
    var icm = ip.getColorModel();
    if (icm === null || !(icm instanceof Java.type("java.awt.image.IndexColorModel")))
        return "-";
    var n = icm.getMapSize();
    if (n !== 256) return "notsize256";
    var raw = new (Java.type("byte[]"))(768);
    var r = new (Java.type("byte[]"))(256);
    var g = new (Java.type("byte[]"))(256);
    var b = new (Java.type("byte[]"))(256);
    icm.getReds(r); icm.getGreens(g); icm.getBlues(b);
    System.arraycopy(r, 0, raw, 0, 256);
    System.arraycopy(g, 0, raw, 256, 256);
    System.arraycopy(b, 0, raw, 512, 256);
    return md5OfBytes(raw);
}

function calOf(imp) {
    var c = imp.getCalibration();
    return js(c.pixelWidth) + "," + js(c.pixelHeight) + "," + js(c.pixelDepth) + ","
        + c.getUnit();
}

// The three properties `createHypervol` writes (`:196-198`) plus the `Info` `concatenate`
// copies (`:131`). `Stacks Properties` is a `Properties[]`, so what is recorded is its
// length and how many entries are non-null — `count` slots are filled and the tail is not.
function propsOf(imp) {
    var n = imp.getProperty("Number of Stacks");
    var titles = imp.getProperty("Image Titles");
    var stacks = imp.getProperty("Stacks Properties");
    var info = imp.getProperty("Info");
    var t = "-";
    if (titles !== null) {
        var parts = [];
        for (var i = 0; i < titles.length; i++)
            parts.push(titles[i] === null ? "~" : String(titles[i]));
        t = parts.join("|");
    }
    var sp = "-";
    if (stacks !== null) {
        // **The pattern, not the count.** `propertyArr[count]` (`:183`) fills the array at
        // the *compacted* index, so an omitted image in the middle leaves a hole at the
        // **end** — and a column that recorded only how many slots were filled could not
        // tell that from `propertyArr[i]`, which leaves the hole in the middle. `P` is a
        // `Properties`, `-` a null.
        var pat = "";
        for (var j = 0; j < stacks.length; j++) pat += stacks[j] !== null ? "P" : "-";
        sp = stacks.length + ":" + pat;
    }
    return {nstacks: n === null ? "-" : String(n),
            imagetitles: t,
            stacksprops: sp,
            info: info === null ? "-" : String(info).replace(/[\r\n]+/g, "\\n")};
}

// Everything a concatenated `ImagePlus` is, as a row's cells. `getImageStack()` is read
// once and reused, because on a single-plane image `getStack()` builds and **caches** a
// one-slice stack (`ImagePlus.java:1769-1786`).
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
    o.cal = calOf(imp);
    var st = imp.getImageStack();
    o.out_md5 = stackDigest(st);
    o.probe = probeOf(st);
    o.outdepth = st.size();
    o.labels = labelsOf(st);
    var p = propsOf(imp);
    o.nstacks = p.nstacks;
    o.imagetitles = p.imagetitles;
    o.stacksprops = p.stacksprops;
    o.info = p.info;
    // `new ImageStack(maxWidth, maxHeight, cm)` (`:165`) takes the colour model off the
    // **first** image's processor, and every processor the stack hands back carries it — so
    // this is the readable end of that argument, and the only column an inverting-LUT source
    // moves.
    o.palette = paletteOf(imp);
    return o;
}

// The sources, **after** the call. Three columns rather than one, because the two paths
// destroy differently and the getters do not agree with the damage:
//
//   `createHypervol`          `concat(..., dup=false)` runs `stack1.deleteSlice(slice)`
//                             once per plane (`:218`), so the source's stack is left
//                             **empty** — and `getStackSize()` then answers 1, because
//                             `if (slices<=0) slices = 1` (`ImagePlus.java:1243`).
//   `concatenateHyperstacks`  no deletion at all; it takes the processors as they are
//                             (duplicating only when `keep`) and then `close()`s every
//                             source (`:307-311`).
//
// `changes` is the third: `createHypervol` clears it before `hide()` (`:186-187`) and
// `concatenateHyperstacks` before `close()` (`:309-310`).
function sourceCells(images) {
    var sizes = [], stacksizes = [], changes = [];
    for (var i = 0; i < images.length; i++) {
        if (images[i] === null) {
            sizes.push("-"); stacksizes.push("-"); changes.push("-");
            continue;
        }
        sizes.push(String(images[i].getImageStack().size()));
        stacksizes.push(String(images[i].getStackSize()));
        changes.push(images[i].changes ? "true" : "false");
    }
    return {srcsizes: sizes.join("|"), srcstacksizes: stacksizes.join("|"),
            srcchanges: changes.join("|")};
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "door", "specimen", "in_md5", "images", "keep", "value",
               "outcome", "title", "dims", "stacksize", "bits", "composite", "mode",
               "hyper", "customluts", "luts", "range", "cal", "out_md5", "probe",
               "outdepth", "labels", "nstacks", "imagetitles", "stacksprops", "info",
               "palette", "srcsizes", "srcstacksizes", "srcchanges", "log", "error",
               "answer", "note"];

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

// A JS array of specimen names as an `ImagePlus[]`, plus the `in_md5` join. **The same
// name twice means the same object**, so `isDuplicated`'s forward scan is exercised rather
// than merely present.
function makeImages(names) {
    var arr = [], digests = [], byName = {};
    for (var i = 0; i < names.length; i++) {
        if (names[i] === null) { arr.push(null); digests.push("-"); continue; }
        var imp;
        if (byName[names[i]] !== undefined) {
            imp = byName[names[i]];
        } else {
            imp = makeImage(names[i]);
            byName[names[i]] = imp;
        }
        arr.push(imp);
        digests.push(stackDigest(imp.getImageStack()));
    }
    return {images: Java.to(arr, "ij.ImagePlus[]"), digests: digests.join("|"),
            list: arr, names: names};
}

function namesCell(names) {
    if (names.length === 0) return "empty";
    var out = [];
    for (var i = 0; i < names.length; i++) out.push(names[i] === null ? "-" : names[i]);
    return out.join("+");
}

// One row of a group that drives a whole concatenation. `fn` receives the `ImagePlus[]`
// and returns the result or null; anything it throws becomes a `THREW` row carrying the
// exception's own `toString` and **not** a Nashorn stack trace (`measuring.md` §1 —
// a trace names this script's absolute path, which is a redaction leak).
function concatRow(group, door, names, keep, value, fn) {
    var built = makeImages(names);
    clearLog();
    drainError();
    var cells;
    try {
        var out = fn(built.images);
        cells = imageCells(out);
    } catch (e) {
        cells = {outcome: "THREW", answer: String(e.getClass
            ? e.getClass().getName() : e)};
    }
    row(mix(mix({group: group, door: door, specimen: "-", in_md5: built.digests,
                 images: namesCell(names), keep: keep ? "true" : "false",
                 value: value === undefined ? "-" : value},
                cells),
            mix(sourceCells(built.list), {log: readLog(), error: readError()})));
}

// ------------------------------------------------------------------ group: concat
// `concatenate(ImagePlus[], boolean)`, the public instance method at `:106` — the array
// overload the **menu row** drives, and the one the two-image overload at `:136` delegates
// to. Every case is [names..., keep].
var CONCAT_CASES = [
    // The smFRET pair through the array door, both ways round on `keep`.
    [["msk1", "msk2"], false],
    [["msk1", "msk2"], true],
    // **One image.** The static door has no minimum-two guard — that is the dialog's, at
    // `:412-415` — so a one-element array concatenates to a one-slice stack.
    [["msk1"], false],
    // An **empty** array: `imp0 = images[0]` at `:119` before anything is checked.
    [[], false],
    // A `null` entry, at the front and in the middle: `:110-115` rejects it with
    // `IJ.error` and returns null, and the loop has already filled `imageTitles` up to it.
    [["msk1", null], false],
    [[null, "msk1"], false],
    // Unequal slice counts clear `im4D` (`:172-174`), so `:200-203` is skipped and the
    // result is a plain z-stack rather than a re-cut hyperstack.
    [["stk3", "stk2"], false],
    [["stk3", "stk2"], true],
    // Equal slice counts keep it, so two 3-slice stacks come back as 1/3/2.
    [["stk3", "stk3b"], false],
    [["stk3", "stk3b"], true],
    // Padding. `findMaxDimensions` gives the canvas and `concat` centres each smaller
    // slice with **integer** division (`:220-223`); `insert` leaves the rest at 0.
    [["msk1", "big8"], false],
    [["big8", "msk1"], false],
    [["big8", "odd8"], false],
    [["odd8", "big8"], false],
    // Type mismatch: `IJ.log("Omitting …")` and `continue` (`:175-178`), so the source is
    // left untouched and the result is one slice short. Both orders, because the **first**
    // image is what sets `dataType` — and `s16` is bigger, so the canvas differs too.
    [["msk1", "s16"], false],
    [["s16", "msk1"], false],
    // The omitted image in the **middle**, which is where `imageTitles[count]` (`:184`,
    // compacted) parts company with `imageTitles[i]` (`:176`, original).
    [["msk1", "s16", "msk2"], false],
    [["msk1", "f32"], false],
    // Same-type 32-bit and 24-bit pairs, so the NaN payload and the alpha byte both have a
    // row that carries them across rather than a row that omits them.
    [["f32", "f32b"], false],
    [["rgb24", "rgb24b"], false],
    [["rgb24", "rgb24b"], true],
    // Calibration: taken off the **first** image and never checked against the others.
    [["cal8", "msk1"], false],
    [["msk1", "cal8"], false],
    // Display range: `min`/`max` off the first image's processor, pushed onto the result.
    [["rng8", "msk1"], false],
    [["msk1", "rng8"], false],
    // `Info`, both ways: copied from `images[0]` at `:131`, and `setProperty(key, null)`
    // **removes** rather than storing a null.
    [["inf8", "msk1"], false],
    [["msk1", "inf8"], false],
    // The same `ImagePlus` twice, which is `isDuplicated`'s whole reason — and its scan
    // runs **forward**, so the *first* occurrence is the duplicated one and the last is
    // consumed. The opposite of `RGBStackMerge.isDuplicate` (#90).
    [["msk1", "msk1"], false],
    [["msk1", "msk1"], true],
    [["msk1", "msk2", "msk1"], false],
    [["msk1", "msk1", "msk1"], false],
    // A one-channel hyperstack pair: `getNChannels()` is 1, so `createHypervol` takes them
    // and re-cuts the result 1/3/4 — their frame split is discarded and rebuilt.
    [["hyp8", "hyp8b"], false],
    // Two channels sends the whole thing down `concatenateHyperstacks` instead (`:120`).
    [["mc8", "mc8b"], false],
    [["mc8", "mc8b"], true],
    [["mc8t", "mc8tb"], false],
    // A real composite first: `:298-301` reads its mode and `copyLuts` copies its palettes.
    [["cmp8", "cmp8b"], false],
    [["cmp8b", "cmp8"], false],
    // A composite beside a plain multi-channel image, and the reverse — `copyLuts` does
    // nothing at all when the source is not a composite (`CompositeImage.java:602-604`).
    [["cmp8", "mc8"], false],
    [["mc8", "cmp8"], false],
    // Dimensions that do not match, on the hyperstack path: `IJ.error` and null (`:249`).
    [["mc8", "msk1"], false],
    // Mixed slice counts on the plain path, three images.
    [["stk3", "msk1"], false],
    [["msk1", "msk2", "stk3"], false],
    // Labels: two labelled stacks, so `concat`'s `getSliceLabel`/`addSlice(label, ip)`
    // pair (`:213`, `:224`) is visible as something other than a column of `~`.
    [["stk3", "stk3b", "stk2"], false],
    // ---- appended while reading the first run, for three arms it could not reach ----
    // **A label on a slice that is also padded.** Every padding case above is unlabelled
    // and every labelled case is one size, so nothing said whether `concat` reads the
    // label before or after it swaps the processor for a bigger one — it reads it first
    // (`:213` against `:220-223`), and these two rows are what say so.
    [["stk3", "big8"], false],
    [["big8", "stk3"], false],
    // **Duplicated *and* padded.** `isDuplicated` sends the first `stk3` through
    // `ip.duplicate()` (`:215`) and the canvas is `big8`'s, so one slice takes both
    // branches — and the second `stk3` is the occurrence that gets consumed.
    [["big8", "stk3", "stk3"], false],
    // ---- appended after the mutation pass, for three lines it could not observe ----
    // **The new stack's `cm`** (`:165`). Every case above starts from a grey-ramp image, so
    // a transcription that passed `null` instead of the first image's colour model agreed
    // everywhere; this one does not.
    [["inv8", "msk1"], false],
    [["msk1", "inv8"], false],
    // **`propertyArr[count]` against `propertyArr[i]`.** Two `Info` carriers with an omitted
    // image between them: the compacted write leaves the hole at the **end** and the
    // original-index write leaves it in the middle, which only a two-filled-slot case can
    // tell apart.
    [["inf8", "s16", "inf8b"], false],
    // **The dispatch asks `images[0]` and nobody else** (`:120`). A single-channel first
    // image beside a two-channel one goes down `createHypervol` and concatenates; a
    // transcription that asked *any* image would take `concatenateHyperstacks` and get a
    // channel-count mismatch instead.
    [["msk1", "mc8"], false]
];

step("concat group");
(function () {
    for (var i = 0; i < CONCAT_CASES.length; i++) {
        var names = CONCAT_CASES[i][0], keep = CONCAT_CASES[i][1];
        concatRow("concat", "concatenate(imps,keep)", names, keep, undefined,
                  function (arr) { return new Concatenator().concatenate(arr, keep); });
    }
})();

// ------------------------------------------------------------------ group: pair
// `concatenate(ImagePlus, ImagePlus, boolean)` at `:136` — **the call smFRETanalyzer
// makes**, with `keep = false`. Three lines that build an `ImagePlus[2]` and delegate, so
// every row here has a twin in the `concat` group and the pair is what says the two doors
// agree.
var PAIR_CASES = [
    [["msk1", "msk2"], false],
    [["msk1", "msk2"], true],
    [["stk3", "stk3b"], false],
    [["msk1", "big8"], false],
    [["msk1", "s16"], false],
    [["msk1", "msk1"], false],
    [["mc8", "mc8b"], false]
];

step("pair group");
(function () {
    for (var i = 0; i < PAIR_CASES.length; i++) {
        var names = PAIR_CASES[i][0], keep = PAIR_CASES[i][1];
        concatRow("pair", "concatenate(a,b,keep)", names, keep, undefined,
                  function (arr) {
                      return new Concatenator().concatenate(arr[0], arr[1], keep);
                  });
    }
})();

// ------------------------------------------------------------------ group: static
// The six `Concatenator.run(...)` statics at `:63-96`. Each is two or three lines that
// build an array and call `concatenate(images, false)` — so `keep` is **false** on every
// one of them and no static door can keep its sources.
step("static group");
(function () {
    var cases = [
        ["run(a,b)", ["msk1", "msk2"]],
        ["run(a,b,c)", ["msk1", "msk2", "stk3"]],
        ["run(a,b,c,d)", ["msk1", "msk2", "msk1", "msk2"]],
        ["run(a,b,c,d,e)", ["msk1", "msk2", "cal8", "rng8", "inf8"]],
        ["run(imps)", ["msk1", "msk2"]],
        ["run(imps)", ["stk3", "stk3b"]]
    ];
    for (var i = 0; i < cases.length; i++) {
        var door = cases[i][0], names = cases[i][1];
        concatRow("static", door, names, false, undefined, function (arr) {
            if (door === "run(a,b)") return Concatenator.run(arr[0], arr[1]);
            if (door === "run(a,b,c)") return Concatenator.run(arr[0], arr[1], arr[2]);
            if (door === "run(a,b,c,d)")
                return Concatenator.run(arr[0], arr[1], arr[2], arr[3]);
            if (door === "run(a,b,c,d,e)")
                return Concatenator.run(arr[0], arr[1], arr[2], arr[3], arr[4]);
            return Concatenator.run(arr);
        });
    }
})();

// ------------------------------------------------------------------ group: hyper
// `concatenateHyperstacks(images, newTitle, keep)` at `:229` — public, documented
// **"Obsolete"**, and still the method `concatenate` dispatches to for a composite or
// multi-channel first image. Driven directly as well, because the direct call reaches
// shapes `concatenate` cannot send it: two single planes, whose `slices>1` is false so
// they concatenate along **t** and come back 1/1/2 with `openAsHyperStack` **false** —
// the same dimensions `createHypervol` produces and a different answer about them.
var HYPER_CASES = [
    [["mc8", "mc8b"], false],
    [["mc8", "mc8b"], true],
    [["cmp8", "cmp8b"], false],
    [["mc8t", "mc8tb"], false],
    [["msk1", "msk2"], false],
    [["msk1", "msk2"], true],
    [["stk3", "stk3b"], false],
    [["mc8", "msk1"], false],
    [["msk1", "big8"], false],
    [["cmp8", "mc8"], false],
    [["msk1", "cal8"], false],
    [["msk1"], false],
    [["hyp8", "hyp8b"], false],
    // ---- appended while reading the first run ----
    // `keep=true` **and** a size mismatch, so `ip.duplicate()` (`:282`) runs before the
    // centred `insert` (`:285-288`) — the only row here where both happen to one slice.
    [["msk1", "big8"], true],
    // ---- appended after the mutation pass ----
    // **`:244-245` clears `concatSlices` before `:246-248` reads it.** A z-stacked first
    // image beside a framed second one: with the flag cleared the slice counts have to match
    // and they do not, so ij1 refuses — where a transcription that dropped `:244-245` would
    // happily concatenate along z.
    [["mc8", "mc8t"], false]
];

step("hyper group");
(function () {
    for (var i = 0; i < HYPER_CASES.length; i++) {
        var names = HYPER_CASES[i][0], keep = HYPER_CASES[i][1];
        concatRow("hyper", "concatenateHyperstacks", names, keep, "Cat",
                  function (arr) {
                      return new Concatenator().concatenateHyperstacks(arr, "Cat", keep);
                  });
    }
})();

// ------------------------------------------------------------------ group: im4d
// `setIm5D(boolean)` at `:466-469`, which writes the instance field **and** a static. The
// instance field is what `createHypervol` reads at `:200`, so clearing it is the only way
// to see the concatenation without `:201-202`'s re-cut — and `im4D`'s field initialiser is
// `true` (`:28`), so every other row here has the re-cut applied.
step("im4d group");
(function () {
    var cases = [[["stk3", "stk3b"], false], [["stk3", "stk3b"], true],
                 [["msk1", "msk2"], false], [["msk1", "msk2"], true]];
    for (var i = 0; i < cases.length; i++) {
        var names = cases[i][0], im4d = cases[i][1];
        concatRow("im4d", "setIm5D+concatenate", names, false, im4d ? "true" : "false",
                  function (arr) {
                      var c = new Concatenator();
                      c.setIm5D(im4d);
                      return c.concatenate(arr, false);
                  });
    }
    // Leave the static as its field initialiser found it, so nothing after this group
    // measures this group's leftovers.
    new Concatenator().setIm5D(true);
})();

// ------------------------------------------------------------------ group: dup
// `isDuplicated(ImagePlus, int)` at `:425-432`, package-private, by reflection. The whole
// of the decision that sends a repeated image through `ip.duplicate()` instead of
// deleting its slices — and it scans **forward** (`i = index+1 .. length-1`), which is the
// opposite of `RGBStackMerge.isDuplicate`'s `i < index` (#90).
//
// `a` and `b` are two specimens; `c` is a **second build of `a`'s recipe**, so it has
// identical pixels and a different identity — `==` is what `:429` asks.
step("dup group");
(function () {
    var cases = [["a,a", 0], ["a,a", 1], ["a,a,a", 0], ["a,a,a", 1], ["a,a,a", 2],
                 ["a,b", 0], ["a,b", 1], ["a,b,a", 0], ["a,b,a", 1], ["a,b,a", 2],
                 ["a,c", 0], ["a,c", 1], ["a", 0], ["a,a,b", 0], ["a,a,b", 2]];
    for (var i = 0; i < cases.length; i++) {
        var label = cases[i][0], index = cases[i][1];
        var a = makeImage("msk1"), b = makeImage("msk2"), c = makeImage("msk1");
        var byLetter = {a: a, b: b, c: c};
        var parts = label.split(","), arr = [];
        for (var j = 0; j < parts.length; j++) arr.push(byLetter[parts[j]]);
        var imps = Java.to(arr, "ij.ImagePlus[]");
        var conc = new Concatenator();
        IMAGES_FIELD.set(conc, imps);
        var answer;
        try {
            answer = IS_DUPLICATED.invoke(conc, arr[index], Integer.valueOf(index))
                ? "true" : "false";
        } catch (e) {
            answer = "THREW";
        }
        row({group: "dup", door: "isDuplicated", specimen: "-",
             in_md5: stackDigest(a.getImageStack()), images: label, keep: "-",
             value: String(index), outcome: "OK", answer: answer});
    }
})();

// ------------------------------------------------------------------ group: maxdim
// `findMaxDimensions(ImagePlus[])` at `:471-491`, private, by reflection — and the answer
// is two fields rather than a return value. Three things it does that a reading skips:
// it **skips a null**, it **skips an image whose type differs from the first non-null
// one's** (`:483-484`), and it starts both fields at 0, so an empty array answers `0x0`.
step("maxdim group");
(function () {
    var cases = [["msk1", "msk2"], ["msk1", "big8"], ["big8", "msk1"], ["msk1", "s16"],
                 ["s16", "msk1"], ["big8", "odd8"], [null, "msk1"], ["rgb24", "big8"],
                 [], ["msk1", null, "big8"], ["s16", "big8"]];
    for (var i = 0; i < cases.length; i++) {
        var built = makeImages(cases[i]);
        var conc = new Concatenator();
        var answer;
        try {
            invoke1(FIND_MAX, conc, built.images);
            answer = MAXW_FIELD.get(conc) + "x" + MAXH_FIELD.get(conc);
        } catch (e) {
            answer = "THREW";
        }
        row({group: "maxdim", door: "findMaxDimensions", specimen: "-",
             in_md5: built.digests, images: namesCell(cases[i]), keep: "-",
             outcome: "OK", answer: answer});
    }
})();

// ------------------------------------------------------------------ group: fields
// The field initialisers `concatenate` runs on, none of which the static door can change.
// `im4D` is the one that decides `:200-203`; `newtitle` is the result's title on every
// programmatic path; `maxEntries` and `pluginName` belong to the dialog.
step("fields group");
(function () {
    var conc = new Concatenator();
    var names = ["pluginName", "maxEntries", "newtitle", "im4D", "keep", "batch",
                 "macro", "none", "min", "max", "stackSize", "showingDialog"];
    for (var i = 0; i < names.length; i++) {
        var f = Concatenator.class.getDeclaredField(names[i]);
        f.setAccessible(true);
        row({group: "fields", door: "field", specimen: names[i], images: "-", keep: "-",
             outcome: "OK", answer: String(f.get(conc))});
    }
    var statics = ["all_option", "keep_option", "im4D_option"];
    for (var s = 0; s < statics.length; s++) {
        var sf = Concatenator.class.getDeclaredField(statics[s]);
        sf.setAccessible(true);
        row({group: "fields", door: "static", specimen: statics[s], images: "-",
             keep: "-", outcome: "OK", answer: String(sf.get(null))});
    }
})();

// ------------------------------------------------------------------ write
step("writing " + rows.length + " rows");
(function () {
    // `new FileWriter` writes the *platform* charset (`measuring.md` §1) and only flushes
    // on `close()`, so a throw loses the whole run. UTF-8 explicitly, flushed per row.
    var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
    w.write(COLUMNS.join("\t"));
    w.write("\n");
    w.flush();
    for (var i = 0; i < rows.length; i++) {
        w.write(rows[i]);
        w.write("\n");
        w.flush();
    }
    w.close();

    var e = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
    e.write("key\tvalue\n");
    function env(k, v) { e.write(k + "\t" + v + "\n"); e.flush(); }
    env("jar", "ij-1.54p.jar");
    env("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
    env("prefs.ijPrefsSizeAfter", IJPREFS_FIELD.get(null).size());
    env("prefs.propsSizeBefore", PROPS_SIZE_BEFORE);
    env("prefs.propsSizeAfter", PROPS_FIELD.get(null).size());
    env("prefs.loaded", IJPREFS_FIELD.get(null).size() > 0 ? "true" : "false");
    env("recorder.scriptMode", Java.type("ij.plugin.frame.Recorder").scriptMode());
    env("ij.instance", IJ.getInstance() === null ? "null" : "present");
    env("specimens", SPECIMEN_ORDER.length);
    env("rows", rows.length);
    e.close();
})();

step("done");
