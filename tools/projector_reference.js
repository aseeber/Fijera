// What ij1 makes of `Image > Stacks > 3D Project...`, measured by ij1 itself with no Fiji
// running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/projector_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/projector_reference.js
//   .venv/Scripts/python.exe tools/projector_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/projector-reference.tsv` and `-env.tsv`, which
// `tools/projector_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/projector-rows.md`
// ([#376](https://github.com/aseeber/PyFiji/issues/376)).
//
// NOTHING PUTS A WINDOW ON THIS DESKTOP, AND THE REAL DOOR IS DRIVEN
// =================================================================
// `Projector.run(String)` is driven, not a seam below it. Three statements in it would
// otherwise build a peer and all three are steered round by two flags:
//
//   * `showDialog:132`'s `gd.showDialog()` -- answered by `Macro.setOptions` on a thread named
//     `Run$_project`, so `GenericDialog.showDialog` is `dispose(); return;`
//     (`GenericDialog.java:1509-1512`) and every `getNext*` reads the option string.
//   * `run:100`'s `imp2.show()`, `doRGBProjections:259`'s and `doHyperstackProjections:228`'s
//     -- one per arm, all answered by planting `IJ.macroRunning`: `ImagePlus.java:496` is
//     `(IJ.isMacro() && ij==null) || Interpreter.isBatchMode()`, whose first arm is
//     `WindowManager.setTempCurrentImage(this)` and a return. That is
//     `tools/slicer_reference.js`'s arrangement and the reason the click itself can be
//     measured here rather than a public method underneath it.
//   * `run:72`'s `IJ.showMessageWithCancel` -- behind `!IJ.isMacro()`, so the same plant.
//
// A CASE IS ALLOWED TO THROW, AND ONE OF THEM IS THE FINDING
// ==========================================================
// `doOneProjectionZ:704-705` takes its z range off the **slice count** where the X and Y arms
// take theirs off the projection's own size, so a one-slice volume makes
// `zmaxminuszmintimes100` zero and `:770`'s depth cue divides by it. That is an
// `ArithmeticException` out of a menu row, and it is a **measurement** rather than a broken
// run: the click's `project` group records `out=ArithmeticException` and the `source` group
// still reports what the dialog wrote before it. `rows.threw` stays the tell for a case that
// failed for a reason nobody predicted -- `emitThrew` is still here and still counts.
//
// THE PREFERENCES ARE NOT LOADED, AND THIS ROW WRITES ONE OF THEM
// ==============================================================
// #89's rule in #426's sharper form -- the witness is the key **set**. It is not hygiene here:
// `doRGBProjections:232-233` clears `Prefs.useInvertingLut` and `:260` puts it back, with no
// `finally` between them, so the `source` group reads the flag after every click and the RGB
// cases are the ones that can leave it moved. `useInvertingLut.unloaded` in the env table
// records what an unloaded JVM answered before any case ran.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
// is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var WindowManager = Java.type("ij.WindowManager");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var LUT = Java.type("ij.process.LUT");
var Projector = Java.type("ij.plugin.Projector");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var Line = Java.type("ij.gui.Line");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Double_ = Java.type("java.lang.Double");
var Objects_ = Java.type("java.util.Objects");
var JByte = Java.type("byte[]");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/projector-reference.tsv";
var ENV = REPO + "/docs/wayfinder/projector-env.tsv";

function step(msg) { System.out.println("[project] " + msg); }

// The ambient state, read before anything else.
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

Thread.currentThread().setName("Run$_project");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection.
//
// The ten `private static`s (`Projector.java:27-36`) are the dialog's whole memory between
// clicks, and unlike `Slicer`'s four they are written on **every** click: `showDialog:152-161`
// has no `!macroRunning` arm, so a scripted 3D Project leaves all ten holding what it used.
// The `source` group is what says so.
var STATIC_NAMES = ["axisOfRotationS", "projectionMethodS", "initAngleS", "totalAngleS",
                    "angleIncS", "opacityS", "depthCueSurfS", "depthCueIntS",
                    "interpolateS", "allTimePointsS"];
var STATIC_FIELDS = {};
var STATIC_INITIAL = {};
for (var fi = 0; fi < STATIC_NAMES.length; fi++) {
    var sf = Projector.class.getDeclaredField(STATIC_NAMES[fi]);
    sf.setAccessible(true);
    STATIC_FIELDS[STATIC_NAMES[fi]] = sf;
    STATIC_INITIAL[STATIC_NAMES[fi]] = sf.get(null);
}

// `:21-25`'s five `private static final`s -- the two label arrays the dialog's Choices are
// built from and the fixed-point scale every rotation goes through.
function constField(name) {
    var f = Projector.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(null);
}
var AXIS_LIST = constField("axisList");
var METHOD_LIST = constField("methodList");
var BIGPOWEROF2 = constField("BIGPOWEROF2");

// `Prefs.useInvertingLut` is a plain `public static boolean` (`Prefs.java:44`) that
// `doRGBProjections` clears and restores. Read once as the unloaded JVM's answer.
var INVERTING_INITIAL = Prefs.useInvertingLut;

// `IJ.macroRunning` is `private static` (`IJ.java:69`) and `ImagePlus.show()` reads it through
// `IJ.isMacro()`; see the header.
var MACRO_RUNNING = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING.setAccessible(true);
function setMacroRunning(v) { MACRO_RUNNING.set(null, v); }

// `IJ.error(title, msg)` ends in `Macro.abort()` for any non-null title (`IJ.java:843`,
// `:852`), and `run:78` and `:87` both pass one.
var MACRO_ABORT = Macro.class.getDeclaredField("abort");
MACRO_ABORT.setAccessible(true);
var LAST_ERROR = IJ.class.getDeclaredField("lastErrorMessage");
LAST_ERROR.setAccessible(true);
function resetErrors() {
    MACRO_ABORT.set(null, false);
    LAST_ERROR.set(null, null);
}

function clearForeignPrefs() {
    var table = IJPREFS_FIELD.get(null);
    var after = prefKeys();
    for (var i = 0; i < after.length; i++) {
        var seen = false;
        for (var j = 0; j < PREF_KEYS_BEFORE.length; j++)
            if (PREF_KEYS_BEFORE[j] === after[i]) { seen = true; break; }
        if (!seen) table.remove(after[i]);
    }
}

function resetStatics() {
    for (var i = 0; i < STATIC_NAMES.length; i++)
        STATIC_FIELDS[STATIC_NAMES[i]].set(null, STATIC_INITIAL[STATIC_NAMES[i]]);
    Prefs.useInvertingLut = false;
    resetErrors();
    setOptions(null);
    setMacroRunning(false);
    WindowManager.setTempCurrentImage(null);
    clearForeignPrefs();
}

// ---------------------------------------------------------------------------
// The specimens.
//
// `[bits, slices, h, w, nc, nz, nt, invertedLut]`, with the pixel at (slice, x, y) given by
// `valueAt` -- a **rule** rather than a fill-rectangle list, mirrored character for character
// in the survey, and `in_md5` is what says the two agree.
//
//   z8     8-bit, 7 slices of 6x5. The ordinary volume and the specimen every option string
//          is driven against.
//   z16    16-bit, 5 slices of 5x6 whose slices have **deliberately different ranges** --
//          `doProjections:276-281` converts each one to a byte on its own min and max, so a
//          specimen with one range per slice is what makes that visible.
//   f32    32-bit, negatives and fractions, through the same per-slice conversion.
//   rgb    24-bit, so `run:95-96` takes `doRGBProjections` and three volumes are projected.
//   one    a single 4x4 image. `run` has no stack-size guard at all, so it projects -- about
//          X and Y. About Z it divides by zero; see the header.
//   inv8   the z8 shape under a descending grey ramp. `allocateArrays:463` reads the colour
//          model off the **field** `imp`, which is what carries it to the result.
//   hyz1   1 channel x 3 z x 2 t. `isHyperStack()` is `getNDimensions()>3`
//          (`ImagePlus.java:1296-1297`), so this is one with no window, and `:219`'s
//          `getNChannels()>1` is false -- the arm that needs no `HyperStackConverter`.
//   hyz2   2 channels x 3 z x 2 t. The same arm plus `:220`'s `toHyperStack`.
//   hytl   2 channels x 1 z x 3 t: four dimensions with **one** z, which is `run:86-87`'s
//          "Hyperstack Z dimension must be greater than 1".
var SPECIMENS = {
    "z8": [8, 7, 5, 6, 1, 7, 1, false],
    "z16": [16, 5, 6, 5, 1, 5, 1, false],
    "f32": [32, 4, 5, 6, 1, 4, 1, false],
    "rgb": [24, 3, 4, 5, 1, 3, 1, false],
    "one": [8, 1, 4, 4, 1, 1, 1, false],
    "inv8": [8, 4, 5, 6, 1, 4, 1, true],
    "hyz1": [8, 6, 4, 5, 1, 3, 2, false],
    "hyz2": [8, 12, 4, 5, 2, 3, 2, false],
    "hytl": [8, 6, 4, 5, 2, 1, 3, false]
};
var SPECIMEN_ORDER = ["z8", "z16", "f32", "rgb", "one", "inv8", "hyz1", "hyz2", "hytl"];

function valueAt(name, s, x, y) {
    if (name === "f32") return (s * 2.5) + (x * 0.25) - (y * 1.5);
    // One range per slice: slice 1 spans 0..499 and slice 5 spans 250..2349, so
    // `convertToByte(true)` scales each by a different factor.
    if (name === "z16") return ((x * 313 + y * 37) % (s * 400 + 100)) + s * 50;
    if (name === "rgb") return ((s * 40 + x * 9) % 256) * 65536
                             + ((s * 17 + y * 11) % 256) * 256
                             + ((s * 5 + x * 3 + y * 7) % 256);
    if (name === "z8") return (s * 7 + x * 3 + y) % 256;
    if (name === "one") return (x * 7 + y * 3) % 256;
    if (name === "inv8") return (s * 13 + x * 5 + y * 2) % 256;
    if (name === "hyz1") return (s * 19 + x * 3 + y * 2) % 256;
    if (name === "hyz2") return (s * 23 + x * 5 + y * 3) % 256;
    return (s * 29 + x * 7 + y * 5) % 256;                 // hytl
}

function newProcessor(bits, w, h) {
    if (bits === 8) return new ByteProcessor(w, h);
    if (bits === 16) return new ShortProcessor(w, h);
    if (bits === 32) return new FloatProcessor(w, h);
    return new ColorProcessor(w, h);
}

// A descending grey ramp, which is what `ImageProcessor.isInvertedLut` tests for.
function invertingLut() {
    var r = new JByte(256), g = new JByte(256), b = new JByte(256);
    for (var i = 0; i < 256; i++) {
        var v = (255 - i) | 0;
        r[i] = v; g[i] = v; b[i] = v;
    }
    return new LUT(r, g, b);
}

function build(name) {
    var s = SPECIMENS[name];
    var bits = s[0], n = s[1], h = s[2], w = s[3];
    var stack = new ImageStack(w, h);
    for (var k = 1; k <= n; k++) {
        var ip = newProcessor(bits, w, h);
        for (var y = 0; y < h; y++) {
            for (var x = 0; x < w; x++) {
                var v = valueAt(name, k, x, y);
                if (bits === 32) ip.setf(x, y, v);
                else ip.set(x, y, v | 0);
            }
        }
        if (s[7]) ip.setColorModel(invertingLut());
        stack.addSlice(null, ip);
    }
    var imp = new ImagePlus(name, stack);
    imp.setDimensions(s[4], s[5], s[6]);
    return imp;
}

// ---------------------------------------------------------------------------
// The calibrations.
//
// `showDialog:116` shows `cal.pixelDepth` as the *Slice spacing* field's default and `:139`
// divides it by `pixelWidth`, so a recipe here is how `sliceInterval` gets a value without a
// `slice=` key in the option string.
//
//   raw       nothing. `sliceInterval` is 1.
//   depth     pixelWidth 0.5, pixelDepth 1.3 -- `sliceInterval` 2.6, which changes
//             `zcenter`, both projection sizes and every `z` in the three arms.
//   zerow     pixelWidth 0.0, which `:138` repairs to 1.0 **on the live object**, so the
//             repair survives the click.
//   negdep    pixelDepth -0.7 and pixelWidth 0.5 -- `sliceInterval` -1.4, and **nothing
//             negates it**: `Slicer.showDialog:263-264` has that repair and this dialog does
//             not, so the depth arithmetic runs on a negative interval.
//   huge      pixelDepth 200 -- `run:77-80`'s one guard, the only input this row refuses.
var CALIBRATIONS = ["raw", "depth", "zerow", "negdep", "huge"];

function calibrate(imp, name) {
    if (name === "raw") return;
    var cal = imp.getCalibration();
    cal.setUnit("micron");
    if (name === "depth") { cal.pixelWidth = 0.5; cal.pixelHeight = 0.5; cal.pixelDepth = 1.3; }
    if (name === "zerow") { cal.pixelWidth = 0.0; cal.pixelDepth = 1.0; }
    if (name === "negdep") { cal.pixelWidth = 0.5; cal.pixelDepth = -0.7; }
    if (name === "huge") { cal.pixelWidth = 1.0; cal.pixelDepth = 200.0; }
    imp.setCalibration(cal);
}

// The selections. `doProjections:303` reads `ip.getRoi()`, which `ImagePlus.getProcessor`
// set two lines earlier from `roi.getBounds()` -- **but only for an area selection**
// (`ImagePlus.java:975-979`), so `line` is here to measure the `resetRoi` arm.
// `thin` is **one pixel tall**, which is the only shape that can collapse the X arm's z range:
// `zmax-zmin` there is `2*(projheight/2)` and `projheight` is `(int)(sqrt(d*d+h*h)+0.5)`, so a
// one-slice volume under a one-pixel-tall selection makes `projheight` 1, the integer halves 0,
// and the denominator 0. The Y arm measures `projwidth` instead and is unmoved by it.
function makeRoi(name) {
    if (name === "none") return null;
    if (name === "rect") return new Roi(1, 1, 4, 3);
    if (name === "oval") return new OvalRoi(1, 1, 3, 3);
    if (name === "thin") return new Roi(0, 1, 4, 1);
    // `narrow` is the same shape turned ninety degrees, and it is the control for `thin`: the Y
    // arm's `zmax-zmin` is `2*(projwidth/2)`, so a one-pixel-wide selection over a one-slice
    // volume should collapse it the same way -- except that `:333-334` bumps an odd `projwidth`
    // to the next even number and `projheight` is left alone. The evening is what saves the Y
    // arm, and this case is what says so.
    if (name === "narrow") return new Roi(1, 0, 1, 4);
    return new Line(1, 1, 4, 3);                           // line
}

// ---------------------------------------------------------------------------
// The cases. `[specimen, calibration, roi, macro options, note]`.
//
// The empty option string is **stored** rather than removed, because `Macro.setOptions(Thread,
// String)` only removes on null (`Macro.java:106-112`) -- so `getOptions()` answers `" "` and
// every key sits at its widget default. That is the plain click.
//
// `total=0 rotation=0` is the one-projection recipe and most cases use it: `:288-289` answers
// `nProjections = 1` for a zero increment, so a case that is about the arithmetic of one ray
// does not pay for thirty-six of them.
var CASES = [
    ["z8", "raw", "none", "", "the plain click: brightest point, Y axis, 36 projections"],
    ["z8", "raw", "none", "total=0 rotation=0", "one projection at 0 degrees"],
    ["z8", "raw", "none", "projection=[Nearest Point] total=0 rotation=0",
     "the z-buffer arm: allocateArrays:469 gives it zBuffer and nothing else"],
    ["z8", "raw", "none", "projection=[Mean Value] total=0 rotation=0",
     "sumBuffer/countBuffer, and :403-409 divides one by the other"],
    ["z8", "raw", "none", "axis=X-Axis total=0 rotation=0",
     "the arm whose offset walks: :541's offset++ is outside the transparency test"],
    ["z8", "raw", "none", "axis=Z-Axis total=0 rotation=0",
     "the arm with its own z range, and :415-425's hole filler"],
    ["z8", "raw", "none", "axis=X-Axis projection=[Nearest Point] total=0 rotation=0",
     "nearest point about x"],
    ["z8", "raw", "none", "axis=Z-Axis projection=[Mean Value] total=0 rotation=0",
     "mean value about z, so the hole filler runs over a mean"],
    ["z8", "raw", "none", "total=90 rotation=30", "four projections, 0 30 60 90"],
    ["z8", "raw", "none", "total=90 rotation=0",
     ":282-283 -- a zero increment with a non-zero total is repaired to 5"],
    ["z8", "raw", "none", "total=350 rotation=10", ":296-297 -- no overshoot, so no decrement"],
    ["z8", "raw", "none", "total=30 rotation=-10",
     ":284-285 and :300 -- a negative increment counts the same and steps the other way"],
    ["z8", "raw", "none", "initial=45 total=90 rotation=45", "a non-zero initial angle"],
    ["z8", "raw", "none", "initial=90 total=0 rotation=0", "one projection at 90 degrees"],
    ["z8", "raw", "none", "initial=180 total=0 rotation=0",
     "180 degrees: costheta is -8192, so every /BIGPOWEROF2 divides a negative"],
    ["z8", "raw", "none", "lower=50 upper=200 total=0 rotation=0", "transparency bounds"],
    ["z8", "raw", "none", "lower=0 total=0 rotation=0", "the default lower bound is 1, not 0"],
    ["z8", "raw", "none", "opacity=50 total=0 rotation=0",
     ":411-414 -- opaArray and projArray mixed at 50/50"],
    ["z8", "raw", "none", "opacity=50 projection=[Nearest Point] total=0 rotation=0",
     ":471 -- nearest point allocates no opaArray, so the mix at :411 is skipped"],
    ["z8", "raw", "none", "opacity=100 projection=[Mean Value] total=0 rotation=0",
     "opacity over a mean: the z-buffer decides opaArray and the mean decides projArray"],
    ["z8", "raw", "none", "surface=0 total=0 rotation=0",
     ":146 -- surface=0 means depthCueSurf=100, so :549's DepthCueSurfLessThan100 is false"],
    ["z8", "raw", "none", "interior=0 total=0 rotation=0",
     ":147 -- interior=0 means depthCueInt=100, so brightest point takes :578's plain max"],
    ["z8", "raw", "none", "interior=100 total=0 rotation=0", "and the whole cue the other way"],
    ["z8", "raw", "none", "surface=100 opacity=50 total=0 rotation=0",
     "the surface cue reaches opaArray only when opacity is on"],
    ["z8", "raw", "rect", "total=0 rotation=0", "a rectangle: left/top/right/bottom move"],
    ["z8", "raw", "rect", "axis=X-Axis total=0 rotation=0", "and the arm that keeps its width"],
    ["z8", "raw", "oval", "total=0 rotation=0", "an oval is an area, so its bounds are used"],
    ["z8", "raw", "line", "total=0 rotation=0",
     "ImagePlus.java:975-979 -- a line is not an area, so getProcessor resets the roi and the "
     + "whole image projects"],
    ["z8", "depth", "none", "total=0 rotation=0", "sliceInterval 2.6"],
    ["z8", "depth", "none", "axis=Z-Axis total=0 rotation=0", "and the z arm's own zmax"],
    ["z8", "depth", "none", "interpolate total=0 rotation=0",
     "run:90-94 -- zScale resamples the volume to one slice per pixel first"],
    ["z8", "zerow", "none", "total=0 rotation=0", ":138 repairs pixelWidth 0 to 1"],
    ["z8", "negdep", "none", "total=0 rotation=0",
     "sliceInterval -1.4: this dialog has no negation where Slicer.showDialog:263-264 does"],
    ["z8", "huge", "none", "", "run:77-80 -- the row's one guard"],
    ["z8", "raw", "none", "slice=2 total=0 rotation=0", "the spacing from the option string"],
    ["z8", "raw", "none", "slice=0.5 total=0 rotation=0", "and below one"],
    ["z16", "raw", "none", "total=0 rotation=0",
     ":276-281 -- every slice converted to a byte on its own min and max"],
    ["z16", "raw", "none", "total=90 rotation=45", "the same over three angles"],
    ["z16", "depth", "none", "interpolate total=0 rotation=0",
     "zScale:786-787's IJ.run(imp, \"8-bit\", \"\") -- the three-argument static"],
    ["f32", "raw", "none", "total=0 rotation=0", "32-bit through the same conversion"],
    ["f32", "raw", "none", "projection=[Mean Value] total=0 rotation=0", "and a mean of it"],
    ["rgb", "raw", "none", "total=0 rotation=0",
     "doRGBProjections: three volumes, and the title has two spaces"],
    ["rgb", "raw", "none", "axis=Z-Axis total=0 rotation=0", "the same about z"],
    ["rgb", "raw", "rect", "total=0 rotation=0", "one Roi object shared by three images"],
    ["rgb", "depth", "none", "interpolate total=0 rotation=0",
     "run:90-91 rescales BEFORE the RGB fork, and zScale:786's bit-depth test lets 24-bit "
     + "past -- so this is getRGBRow/putRGBRow and a ColorProcessor resize"],
    ["one", "raw", "none", "total=0 rotation=0", "a single image projects about y"],
    ["one", "raw", "none", "axis=X-Axis total=0 rotation=0", "and about x"],
    ["one", "raw", "none", "axis=Z-Axis total=0 rotation=0",
     "doOneProjectionZ:704-707 -- zmax==zmin, so the depth cue divides by zero"],
    ["one", "raw", "none", "axis=Z-Axis interior=0 total=0 rotation=0",
     "and the same click with the interior cue off, which never reaches the divide"],
    ["one", "raw", "thin", "axis=X-Axis total=0 rotation=0",
     "doOneProjectionX:508-509 -- one slice under a one-pixel-tall selection makes projheight "
     + "1, so the integer halves are 0 and the X arm divides by zero too"],
    ["one", "raw", "thin", "total=0 rotation=0",
     "and the same selection about Y, which measures projwidth and is unmoved"],
    ["z8", "raw", "thin", "axis=X-Axis total=0 rotation=0",
     "seven slices under the same selection: projheight is 7, so the X arm is fine"],
    ["one", "raw", "narrow", "total=0 rotation=0",
     ":333-334 -- the same degeneracy turned ninety degrees, and projwidth is bumped to an "
     + "even 2 where projheight was left at 1, so the Y arm survives what the X arm did not"],
    ["one", "raw", "narrow", "axis=X-Axis total=0 rotation=0",
     "and the narrow selection about X, where projheight is 4 and nothing collapses"],
    ["inv8", "raw", "none", "total=0 rotation=0", "allocateArrays:463 carries the inverting LUT"],
    ["hyz1", "raw", "none", "total=0 rotation=0",
     "doHyperstackProjections over 1 x 3 x 2, and :215-218 turns slices into frames"],
    ["hyz1", "raw", "none", "all total=0 rotation=0", "every time point, so :208-209 concatenates"],
    ["hyz2", "raw", "none", "total=0 rotation=0", ":219-220 -- two channels need toHyperStack"],
    ["hytl", "raw", "none", "", "run:86-87 -- four dimensions with one z is an error"]
];

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "dims", "cal", "roi", "options", "in_md5",
               "outcome", "field", "value", "note"];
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

var HEX = "0123456789abcdef";
function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xff;
        s += HEX.charAt(b >> 4) + HEX.charAt(b & 0xf);
    }
    return s;
}

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python
// side recovers the same 64 bits.
function d2s(v) { return "" + Double_.toString(v); }

// **`"" + aJavaDouble` is not `Double.toString(it)` in Nashorn** -- the conversion goes
// through a JS number and prints `15` for `15.0`. Every reflected field goes through this.
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

// Every plane in stack order, as one digest -- Java's own byte order throughout.
function digest(imp) {
    var md = MessageDigest.getInstance("MD5");
    var stack = imp.getStack();
    var bits = imp.getBitDepth();
    for (var n = 1; n <= stack.getSize(); n++) {
        var px = stack.getProcessor(n).getPixels();
        var buf;
        if (bits === 8) {
            buf = ByteBuffer.allocate(px.length);
            buf.put(px);
        } else if (bits === 16) {
            buf = ByteBuffer.allocate(px.length * 2).order(ByteOrder.BIG_ENDIAN);
            buf.asShortBuffer().put(px);
        } else if (bits === 32) {
            buf = ByteBuffer.allocate(px.length * 4).order(ByteOrder.BIG_ENDIAN);
            buf.asFloatBuffer().put(px);
        } else {
            buf = ByteBuffer.allocate(px.length * 4).order(ByteOrder.BIG_ENDIAN);
            buf.asIntBuffer().put(px);
        }
        md.update(buf.array());
    }
    return hex(md.digest());
}

// The extremes of the first projection, which say what the depth cue did to the brightest
// voxel without asking for the whole plane. `(byte)` wraps rather than clamps at
// `doOneProjectionY:648-649`, so a plane whose maximum is *lower* than the source's is the
// wrap showing.
function planeRange(imp) {
    var px = imp.getStack().getProcessor(1).getPixels();
    var lo = 255, hi = 0;
    for (var i = 0; i < px.length; i++) {
        var v = px[i] & 0xff;
        if (v < lo) lo = v;
        if (v > hi) hi = v;
    }
    return lo + "/" + hi;
}

// How many pixels of the first projection are non-zero -- the transparency bounds and the
// hole filler both move this and neither moves the digest in a way a reader can see.
function planeInk(imp) {
    var px = imp.getStack().getProcessor(1).getPixels();
    var n = 0;
    for (var i = 0; i < px.length; i++) if ((px[i] & 0xff) !== 0) n++;
    return "" + n;
}

var IN_MD5 = {};
for (var mi = 0; mi < SPECIMEN_ORDER.length; mi++)
    IN_MD5[SPECIMEN_ORDER[mi]] = digest(build(SPECIMEN_ORDER[mi]));

var okCount = 0;
var threwCount = 0;
var caseThrewCount = 0;

function emit(base, fields) {
    base.outcome = "OK";
    var note = base.note;
    for (var i = 0; i < fields.length; i++) {
        base.field = fields[i][0];
        base.value = fields[i][1];
        base.note = i === 0 ? note : "";
        row(base);
    }
    base.note = note;
    okCount++;
}

function emitThrew(base, e) {
    base.outcome = "THREW";
    base.field = "exception";
    base.value = ("" + e).split(":")[0].split("(")[0];
    row(base);
    threwCount++;
}

function baseFor(group, c) {
    var s = SPECIMENS[c[0]];
    return {group: group, specimen: c[0], bits: s[0],
            dims: s[4] + "," + s[5] + "," + s[6], cal: c[1], roi: c[2],
            options: c[3] === "" ? "(none)" : c[3], in_md5: IN_MD5[c[0]], note: c[4]};
}

function calCells(prefix, cal) {
    return [[prefix + ".pw", d2s(cal.pixelWidth)],
            [prefix + ".ph", d2s(cal.pixelHeight)],
            [prefix + ".pd", d2s(cal.pixelDepth)],
            [prefix + ".unit", "" + cal.getUnit()]];
}

function roiCell(imp) {
    var r = imp.getRoi();
    if (r === null) return "none";
    var b = r.getBounds();
    return r.getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;
}

function staticCells(suffix) {
    var out = [];
    for (var i = 0; i < STATIC_NAMES.length; i++)
        out.push([STATIC_NAMES[i] + suffix, jstr(STATIC_FIELDS[STATIC_NAMES[i]].get(null))]);
    return out;
}

// ------------------------------------------------------------------ 1. statics
//
// Everything the class remembers before any click, plus the three `private static final`s the
// dialog and the rotation are built out of.
step("statics");
resetStatics();
var staticFields = [["axisList.length", "" + AXIS_LIST.length],
                    ["axisList[0]", "" + AXIS_LIST[0]],
                    ["axisList[1]", "" + AXIS_LIST[1]],
                    ["axisList[2]", "" + AXIS_LIST[2]],
                    ["methodList.length", "" + METHOD_LIST.length],
                    ["methodList[0]", "" + METHOD_LIST[0]],
                    ["methodList[1]", "" + METHOD_LIST[1]],
                    ["methodList[2]", "" + METHOD_LIST[2]],
                    ["BIGPOWEROF2", "" + BIGPOWEROF2]];
for (var sn = 0; sn < STATIC_NAMES.length; sn++)
    staticFields.push([STATIC_NAMES[sn] + ".initial", jstr(STATIC_INITIAL[STATIC_NAMES[sn]])]);
emit({group: "statics", specimen: "-", cal: "-", roi: "-",
      note: "Projector.java:21-36 -- the five finals and the ten the dialog remembers"},
     staticFields);

// ------------------------------------------------------------------ 2. hyper
//
// The three things `doHyperstackProjections` reads off the image **before** it projects
// anything: whether `run:83` calls it at all, which frame `:177` picks when *All time points*
// is off, and what `:189`'s `Duplicator` hands back for that frame. Without these a
// disagreement in the projected pixels cannot say whether the projection is wrong or the
// sub-volume it was given is, and the first draft of this reference had exactly that hole.
step("hyper");
resetStatics();
var HYPER_SPECIMENS = ["hyz1", "hyz2", "hytl", "z8", "one"];
var Duplicator = Java.type("ij.plugin.Duplicator");
for (var hi = 0; hi < HYPER_SPECIMENS.length; hi++) {
    var hname = HYPER_SPECIMENS[hi];
    var himp = build(hname);
    var hs = SPECIMENS[hname];
    var dup = new Duplicator().run(himp, 1, 1, 1, himp.getNSlices(), 1, 1);
    // `:189` with `f` at the **one-based** frame `:177` put there: the frame after the
    // current one, and one past the last when the current one is the last. `dupOver` is that
    // second case, and it is the same image as `dupLast` because `getStackIndex` clamps
    // (`ImagePlus.java:1917-1928`) -- which is why the off-by-one at `:177` is invisible on
    // the last frame and visible on every other.
    var nf = himp.getNFrames();
    var dupNext = new Duplicator().run(himp, 1, 1, 1, himp.getNSlices(), 2, 2);
    var dupOver = new Duplicator().run(himp, 1, 1, 1, himp.getNSlices(), nf + 1, nf + 1);
    var dupLast = new Duplicator().run(himp, 1, 1, 1, himp.getNSlices(), nf, nf);
    emit({group: "hyper", specimen: hname, bits: hs[0],
          dims: hs[4] + "," + hs[5] + "," + hs[6], cal: "-", roi: "-", options: "-",
          in_md5: IN_MD5[hname],
          note: "what run:83 and doHyperstackProjections:177-189 read before projecting"},
         [["isHyperStack", "" + himp.isHyperStack()],
          ["nDimensions", "" + himp.getNDimensions()],
          ["getFrame", "" + himp.getFrame()],
          ["getCurrentSlice", "" + himp.getCurrentSlice()],
          ["dup.n", "" + dup.getStackSize()],
          ["dup.md5", digest(dup)],
          ["dupNext.md5", digest(dupNext)],
          ["dupOver.md5", digest(dupOver)],
          ["dupOverIsLast", "" + (digest(dupOver) === digest(dupLast))]]);
}
resetStatics();

// ------------------------------------------------------------------ 3. project / 4. source
step("project and source over " + CASES.length + " cases");
var driven = 0;
for (var ci = 0; ci < CASES.length; ci++) {
    var c = CASES[ci];
    resetStatics();
    var imp = build(c[0]);
    calibrate(imp, c[1]);
    var roi = makeRoi(c[2]);
    if (roi !== null) imp.setRoi(roi);
    setOptions(c[3]);
    setMacroRunning(true);
    WindowManager.setTempCurrentImage(imp);
    var rb = baseFor("project", c);
    var sb = baseFor("source", c);
    driven++;
    var thrown = null;
    try {
        new Projector().run("");
    } catch (e) {
        thrown = e;
    }
    try {
        if (thrown !== null) {
            // A case that threw is a measurement here -- see the header. The class name is
            // the cell, because Java's `/ by zero` and Python's are different words for the
            // same arithmetic and `projector_survey` writes both as this one.
            caseThrewCount++;
            emit(rb, [["out", ("" + thrown).split(":")[0].split(" ").join("")]]);
        } else {
            var out = WindowManager.getCurrentImage();
            if (out === null || out === imp) {
                emit(rb, [["out", "null"]]);
            } else {
                var ocal = out.getCalibration();
                emit(rb, [["out.title", "" + out.getTitle()],
                          ["out.w", "" + out.getWidth()],
                          ["out.h", "" + out.getHeight()],
                          ["out.n", "" + out.getStackSize()],
                          ["out.bits", "" + out.getBitDepth()],
                          ["out.dims", out.getNChannels() + "," + out.getNSlices()
                                       + "," + out.getNFrames()],
                          ["out.md5", digest(out)],
                          ["out.range1", planeRange(out)],
                          ["out.ink1", planeInk(out)],
                          ["out.slice", "" + out.getCurrentSlice()],
                          ["out.min", d2s(out.getDisplayRangeMin())],
                          ["out.max", d2s(out.getDisplayRangeMax())],
                          ["out.invertedLut", "" + out.isInvertedLut()],
                          ["out.cal.pw", d2s(ocal.pixelWidth)],
                          ["out.cal.ph", d2s(ocal.pixelHeight)],
                          ["out.cal.pd", d2s(ocal.pixelDepth)],
                          ["out.cal.unit", "" + ocal.getUnit()]]);
            }
        }
        var scal = imp.getCalibration();
        emit(sb, [["src.roi", roiCell(imp)],
                  ["src.md5", digest(imp)],
                  ["src.n", "" + imp.getStackSize()]].concat(calCells("src.cal", scal))
                 .concat([["error", jstr(LAST_ERROR.get(null))],
                          ["useInvertingLut.after", "" + Prefs.useInvertingLut]])
                 .concat(staticCells(".after")));
    } catch (e2) {
        emitThrew(rb, e2);
        emitThrew(sb, e2);
    }
}
resetStatics();

// ---------------------------------------------------------------------------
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
envRow("instrument", "jjs (bundled Zulu 8 JRE), no Fiji running");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("prefs.written", foreign.length === 0 ? "-" : foreign.join(","));
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("useInvertingLut.unloaded", "" + INVERTING_INITIAL);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("calibrations", CALIBRATIONS.length);
envRow("cases", CASES.length);
envRow("cases.driven", driven);
envRow("cases.threw", caseThrewCount);
envRow("rows", rows.length);
envRow("rows.ok", okCount);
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
step("cases: " + okCount + " OK, " + threwCount + " threw, " + caseThrewCount +
     " clicks raised");

System.exit(0);
