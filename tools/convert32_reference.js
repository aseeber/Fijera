// What ij1 1.54p itself makes of `Image ▸ Type ▸ 32-bit`, on twenty-six specimens.
//
// Run:
//   python tools/convert32_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/convert32_reference.js
//   python tools/convert32_survey.py --compare
//
// Writes `docs/wayfinder/convert32-reference.tsv` and `-env.tsv`, which
// `tests/test_convert32.py` reads back and compares cell for cell against PyFiji's own
// `Image ▸ Type ▸ 32-bit`. Findings in `docs/wayfinder/thirty-two-bit-conversion.md` (#92).
//
// #59 measured `8-bit` against a **running Fiji** (`tools/convert_reference.js`), because
// that was before #85 found the `jjs` instrument. This is the same command's sibling arm
// measured the cheap way — no window, no `IJ_Prefs.txt` in reach, and re-runnable while
// the specimens are sharpened, which is what `measuring.md` §3 is about.
//
// WHY THE SUBJECT IS THE CALIBRATION AND NOT THE PIXELS
// ----------------------------------------------------
// `ImageConverter.convertToGray32` (`:170-189`) reads the display range through the
// **density calibration** before converting and writes it back through the calibration
// afterwards:
//
//     Calibration cal = imp.getCalibration();
//     double min = cal.getCValue(imp.getDisplayRangeMin());     // :177
//     double max = cal.getCValue(imp.getDisplayRangeMax());     // :178
//     ...
//     imp.setProcessor(null, ip.convertToFloat());              // :186
//     imp.setCalibration(cal);                                  // :187
//     IJ.setMinAndMax(imp, min, max);                           // :188
//
// and `IJ.setMinAndMax`'s private four-argument form starts with
// `min = cal.getRawValue(min)` (`IJ.java:1405-1408`). Read as a pair those two cancel —
// except they do not, because `Calibration.setImage` **disables the density calibration
// for a 32-bit image** (`:290-294`), and `setCalibration` runs `setImage` on the copy it
// installs (`ImagePlus.java:2743-2750`). So by the time `getRawValue` is asked, the
// function is `NONE` and it is the identity. A transcription that kept the calibration
// would take a signed 16-bit image's pixels to -32768..32767 and then display them at
// 0..65535.
//
// The `cal`, `ctab` and `setimg` groups exist because that sentence has three moving parts
// and none of them is visible in a pixel digest.
//
// NOTHING IS OPENED, AND THIS CONVERSION READS NO PREFERENCE AT ALL
// ----------------------------------------------------------------
// `convertToGray8` reads two (`Prefs.calibrateConversions`, `Prefs.useInvertingLut`) and
// records a macro option through `ImageConverter.record()`. **`convertToGray32` reads none
// and records nothing** — neither it nor `StackConverter.convertToGray32` calls `record()`,
// where `convertToGray8`, `convertToGray16`, `convertStack` and
// `StackConverter.convertToGray8` all do. So the 32-bit arm is the preference-free one, and
// the env table says so by measurement rather than by reading.
//
// #88's rule — extend the static-initialiser check to every class the *specimens* travel
// through — reaches `ij.gui.NewImage` (`ImageStack.create`'s route, five `Prefs.getInt`
// field initialisers), `ij.CompositeImage`, `ij.process.LUT`, `ij.measure.Calibration` and,
// new here, `ij.WindowManager` and `ij.plugin.Converter`, because the `cmd` group drives
// the command through the door a click uses. `ijPrefs` is therefore sampled **three**
// times: before any `Java.type`, after all of them, and after the whole sweep.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions, and a JS
// array is not a Java one (`Java.to`). Two edges this script owes in particular:
//
//   * **`getCValue` is overloaded on `int` and `double` and they are different methods.**
//     The `int` form indexes the table and falls back to the value itself when out of range
//     (`:419-422`); the `double` form re-enters the `int` form through a **cast**
//     (`:437`) for a table-backed calibration. Nashorn would pick one for a JS number, so
//     both are named explicitly — `cal["getCValue(int)"]`, `cal["getCValue(double)"]`.
//   * **A `double[]` argument needs `Java.to`**, and `setFunction`'s coefficients are one.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before anything else**, because it cannot be read twice in one JVM (#89's first
// rule: resolving `ij.io.Opener` loads this machine's preferences, and the reading that
// says whether that happened has to be taken first).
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
var WindowManager = Java.type("ij.WindowManager");
var Undo = Java.type("ij.Undo");
var Macro = Java.type("ij.Macro");
var Converter = Java.type("ij.plugin.Converter");
var ImageConverter = Java.type("ij.process.ImageConverter");
var StackConverter = Java.type("ij.process.StackConverter");
var Calibration = Java.type("ij.measure.Calibration");
var TextPanel = Java.type("ij.text.TextPanel");
var Roi = Java.type("ij.gui.Roi");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var Color = Java.type("java.awt.Color");
var Integer = Java.type("java.lang.Integer");
var Float = Java.type("java.lang.Float");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");

// The second of the three samples: everything above is resolved, so this says whether any
// *class resolution* loaded the file. `ij.WindowManager` and `ij.plugin.Converter` are the
// two names #91's script did not have.
var IJPREFS_SIZE_RESOLVED = IJPREFS_FIELD.get(null).size();

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/convert32-reference.tsv";
var ENV = REPO + "/docs/wayfinder/convert32-env.tsv";

// ------------------------------------------------------------------ the log and the error
// `measuring.md` §1's rule, with #91's correction: `IJ.log` writes **nowhere** when
// `logPanel==null && ij==null` (`IJ.java:554-561`), so the private static is given a bare
// `ij.text.TextPanel` — which needs no peer — and `getText()` is the readable end.
//
// This subject needs it for `StackConverter`'s status line, and for the `IJ.error`
// redirection below.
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
    return String(t).replace(/[\r\n]+$/, "").replace(/[\r\n]+/g, "\\n");
}

// `IJ.getErrorMessage()` **clears** `lastErrorMessage` as it reads (`IJ.java:868-872`), so
// it is drained before every row and read exactly once after.
function drainError() {
    IJ.getErrorMessage();
}

function readError() {
    var m = IJ.getErrorMessage();
    return m === null ? "-" : String(m).replace(/[\r\n]+/g, "\\n");
}

// `Macro.abort` sets a static flag and only throws on a thread whose name ends `Macro$`
// (`Macro.java:71-78`), so on this thread it is a flag to read rather than an exception to
// catch — and `Converter.convert`'s failure path sets it (`:138`) on top of the one
// `IJ.error` already set (`IJ.java:852-853`). Two writers, one flag, and the row records
// whether it ended up set.
var ABORT_FIELD = Macro.class.getDeclaredField("abort");
ABORT_FIELD.setAccessible(true);

function clearAbort() {
    ABORT_FIELD.set(null, false);
}

function readAbort() {
    return ABORT_FIELD.get(null) ? "true" : "false";
}

// ------------------------------------------------------------------ the specimens
// **The same recipe as `tools/convert32_survey.py`'s `SPECIMENS`**, and `in_md5` is what
// says the two agree. A fill is [z0, z1, y0, y1, x0, x1, value] over the half-open box,
// applied in order; a value written as ["bits", n] is a float32 **bit pattern**, which is
// the only way to put a chosen NaN payload in a specimen and have both languages agree.
//
// Beyond the voxels, six things are part of a specimen, because this conversion reads all
// six:
//
//   range    `getDisplayRangeMin/Max` are `ip.getMin()/getMax()` (`ImagePlus.java:3133-3143`)
//            and `:177-178` puts them through the calibration. An **unset** range is not
//            the same input as a set one: 16- and 32-bit derive theirs from the pixels,
//            8-bit and RGB answer a hard-coded 0..255.
//   cal      the whole point. `signed` is `setSigned16BitCalibration()`; `func`/`coeff`
//            is the general `setFunction`, which reaches `makeCTable`'s **8-bit** arm on
//            an 8-bit image and `make16BitCTable` on a 16-bit one — two different lengths,
//            and `convertByteToFloat`/`convertShortToFloat` test the length rather than
//            trusting the caller (`TypeConverter.java:216`, `:235`).
//   lut      an inverting or a colour palette. `convertToFloat` carries the source's
//            colour model onto the `FloatProcessor` (`TypeConverter.java:213-218`'s
//            siblings), so an inverted ramp is observable in the `palette` column.
//   color256 `setTypeToColor256()`, which makes `getType()` answer COLOR_256 — a type
//            `convertToGray32`'s guard at `:174-175` does **not** allow, so the row is a
//            throw rather than a conversion.
//   dims     `[nc, nz, nt]`. `StackConverter.convertToGray32`'s last branch is
//            `if (imp.isHyperStack() && luts!=null) ((CompositeImage)imp).setLuts(luts)`
//            (`:218-219`), and `isHyperStack()` is `getNDimensions()>3` with no window in
//            it (`ImagePlus.java:1296-1297`).
//   composite a real `CompositeImage`, so `getLuts()` returns one per channel and the
//            `luts.length!=channels` test at `:197` has both answers.
var SPECIMENS = {
    // ---- single plane -------------------------------------------------------
    a8: {bits: 8, d: 1, h: 4, w: 5, title: "plain8", fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255],
        [0, 1, 3, 4, 0, 1, 0]]},
    // A display range that is not the 8-bit default, so `:177-178` reads something other
    // than 0..255 and the restored range is visible as a value rather than as a constant.
    a8r: {bits: 8, d: 1, h: 4, w: 5, title: "ranged8", range: [20, 100], fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255]]},
    // **A calibrated 8-bit image, which is the specimen that separates the two cTable
    // lengths.** `makeCTable` tests `bitDepth==16` first and returns (`:363-364`); an
    // 8-bit calibration therefore gets **256** entries, and `convertByteToFloat` only
    // uses a table when `cTable.length==256` (`TypeConverter.java:216`).
    a8cal: {bits: 8, d: 1, h: 4, w: 5, title: "cal8",
            cal: {func: 0, coeff: [100.0, 0.5], unit: "OD"}, fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255],
        [0, 1, 3, 4, 0, 1, 0]]},
    // The 8-bit table's own `zeroClip` clamp (`:377-380`), which the 16-bit arm has no
    // counterpart for (`:388-392` has no clamp at all). The function goes negative below
    // index 200, so most of this specimen clamps and the top does not.
    a8clip: {bits: 8, d: 1, h: 4, w: 5, title: "clip8",
             cal: {func: 0, coeff: [-50.0, 0.25], unit: "OD", zeroClip: true}, fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 250], [0, 1, 1, 2, 1, 2, 199],
        [0, 1, 3, 4, 0, 1, 201]]},
    // `UNCALIBRATED_OD` — outside the `STRAIGHT_LINE..EXP_RECOVERY` range, so it reaches
    // `makeCTable`'s **logarithm** arm (`:369-372`, `od()` at `:397-405`) and none of the
    // coefficient arms. 8-bit only: `make16BitCTable` has no `UNCALIBRATED_OD` branch, so
    // a 16-bit image carrying it gets a **null** table.
    a8od: {bits: 8, d: 1, h: 4, w: 5, title: "od8",
           cal: {func: 21, coeff: null, unit: "OD"}, fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255],
        [0, 1, 3, 4, 0, 1, 0]]},
    // An **inverting** LUT, so the colour model `convertToFloat` carries over is
    // observable and the `palette` column moves.
    inv8: {bits: 8, d: 1, h: 4, w: 5, title: "inverted8", lut: "invert", fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255]]},
    // A high-variance palette plus `setTypeToColor256()`, so `getType()` is COLOR_256 and
    // the guard at `:174-175` throws. The variance matters: `isPseudoColorLut` accepts
    // anything whose consecutive-difference standard deviation is under 20
    // (`ImageProcessor.java:380-382`), and `setTypeToColor256` needs it to be false.
    c256: {bits: 8, d: 1, h: 4, w: 5, title: "indexed8", lut: "color", color256: true,
           fills: [
        [0, 1, 0, 4, 0, 5, 10], [0, 1, 0, 4, 3, 5, 200], [0, 1, 1, 2, 1, 2, 255]]},
    b16: {bits: 16, d: 1, h: 4, w: 5, title: "plain16", fills: [
        [0, 1, 0, 4, 0, 5, 1000], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535],
        [0, 1, 3, 4, 0, 1, 0]]},
    b16r: {bits: 16, d: 1, h: 4, w: 5, title: "ranged16", range: [500, 3000], fills: [
        [0, 1, 0, 4, 0, 5, 1000], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535]]},
    // **Signed 16-bit**, which in ij1 is an unsigned image carrying a calibration that
    // subtracts 32,768 (`Calibration.java:495-500`). The pixels come out at -32768..32767
    // and the display range has to follow them, which is the whole `getCValue`/`getRawValue`
    // pair in one row.
    s16: {bits: 16, d: 1, h: 4, w: 5, title: "signed16", cal: {signed: true}, fills: [
        [0, 1, 0, 4, 0, 5, 32768], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535],
        [0, 1, 3, 4, 0, 1, 0]]},
    s16r: {bits: 16, d: 1, h: 4, w: 5, title: "signed16 ranged", cal: {signed: true},
           range: [10000, 50000], fills: [
        [0, 1, 0, 4, 0, 5, 32768], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535]]},
    // A 16-bit calibration that is **not** the signed one, so `isSigned16Bit()` is false
    // and `setImage`'s first arm (`:287-289`) does not re-install anything.
    cal16: {bits: 16, d: 1, h: 4, w: 5, title: "cal16",
            cal: {func: 0, coeff: [100.0, 0.5], unit: "OD"}, fills: [
        [0, 1, 0, 4, 0, 5, 1000], [0, 1, 0, 4, 3, 5, 40000], [0, 1, 1, 2, 1, 2, 65535]]},
    // Already 32-bit: `:172-173` returns before anything, so this row's job is to say the
    // display range, the calibration and the pixels are all left exactly as they were.
    f32: {bits: 32, d: 1, h: 4, w: 5, title: "float32", fills: [
        [0, 1, 0, 4, 0, 5, 1.5], [0, 1, 0, 4, 3, 5, -12.25],
        [0, 1, 1, 2, 1, 2, ["bits", 0x7FC0DEAD]]]},
    f32r: {bits: 32, d: 1, h: 4, w: 5, title: "float32 ranged", range: [-5.5, 20.25],
           fills: [[0, 1, 0, 4, 0, 5, 1.5], [0, 1, 0, 4, 3, 5, -12.25]]},
    // RGB. `convertRGBToFloat` is the weighted mean with **no** `+0.5` and no truncation
    // (`TypeConverter.java:123-139`), so this is not the 8-bit conversion's arithmetic.
    rgb: {bits: 24, d: 1, h: 4, w: 5, title: "colour", fills: [
        [0, 1, 0, 4, 0, 5, 0x0A14C8], [0, 1, 0, 4, 3, 5, 0xFF8040],
        [0, 1, 1, 2, 1, 2, 0x00FFFFFF], [0, 1, 3, 4, 0, 1, 0]]},
    // ---- stacks -------------------------------------------------------------
    // Slice labels, because `StackConverter` reads `getSliceLabel(1)` and hands it to
    // `addSlice` (`:200`, `:205`) — a column of nulls would not say the copy happened.
    // **No stack's slice 1 is uniform**, and that is deliberate rather than tidy: the
    // display range this conversion reads is `ip.getMin()/getMax()` of the **current**
    // slice, so a first slice with one value gives `min == max` and a row that cannot tell
    // a min from a max. The reference's first run had exactly that on five specimens.
    st8: {bits: 8, d: 3, h: 3, w: 4, title: "stack8", labels: ["one", "two", "three"],
          fills: [[0, 3, 0, 3, 0, 4, 20], [0, 1, 0, 3, 0, 2, 5], [2, 3, 0, 3, 0, 4, 255],
                  [1, 2, 1, 2, 2, 3, 128]]},
    st8r: {bits: 8, d: 3, h: 3, w: 4, title: "stack8 ranged", range: [30, 90],
           labels: ["one", "two", "three"], fills: [
        [0, 3, 0, 3, 0, 4, 20], [0, 1, 0, 3, 0, 2, 5], [2, 3, 0, 3, 0, 4, 255]]},
    st16: {bits: 16, d: 3, h: 3, w: 4, title: "stack16", labels: ["a", "b", "c"], fills: [
        [0, 3, 0, 3, 0, 4, 1000], [0, 1, 0, 3, 0, 2, 40000], [2, 3, 0, 3, 0, 4, 65535]]},
    // A calibrated stack. `:202` installs `cal.getCTable()` on **every** slice, so the
    // whole stack comes out in calibrated values — and `:220`'s
    // `else if (!cal.calibrated())` means `StackConverter` does **not** restore the display
    // range for it. Only `ImageConverter`'s `IJ.setMinAndMax` at `:181` does.
    sts16: {bits: 16, d: 3, h: 3, w: 4, title: "stack signed16", cal: {signed: true},
            labels: ["a", "b", "c"], fills: [
        [0, 3, 0, 3, 0, 4, 32768], [0, 1, 0, 3, 0, 2, 40000], [2, 3, 0, 3, 0, 4, 65535]]},
    stcal8: {bits: 8, d: 3, h: 3, w: 4, title: "stack cal8",
             cal: {func: 0, coeff: [100.0, 0.5], unit: "OD"},
             labels: ["a", "b", "c"], fills: [
        [0, 3, 0, 3, 0, 4, 20], [0, 1, 0, 3, 0, 2, 5], [2, 3, 0, 3, 0, 4, 255]]},
    strgb: {bits: 24, d: 3, h: 3, w: 4, title: "stack rgb", labels: ["a", "b", "c"],
            fills: [[0, 3, 0, 3, 0, 4, 0x0A14C8], [0, 1, 0, 3, 0, 2, 0xFF8040],
                    [2, 3, 0, 3, 0, 4, 0x00FFFFFF]]},
    st32: {bits: 32, d: 3, h: 3, w: 4, title: "stack32", labels: ["a", "b", "c"], fills: [
        [0, 3, 0, 3, 0, 4, 1.5], [0, 1, 0, 3, 0, 2, -12.25],
        [2, 3, 0, 3, 0, 4, ["bits", 0x7FC0DEAD]]]},
    stc256: {bits: 8, d: 3, h: 3, w: 4, title: "stack indexed", lut: "color",
             color256: true, labels: ["a", "b", "c"], fills: [
        [0, 3, 0, 3, 0, 4, 20], [0, 1, 0, 3, 0, 2, 5], [2, 3, 0, 3, 0, 4, 255]]},
    // **One channel, three slices, two frames, not a composite.** `isHyperStack()` is
    // `getNDimensions()>3` and needs no window, `getLuts()` returns a one-element array for
    // a non-composite (`ImagePlus.java:410-420`), and one equals `getNChannels()` — so
    // `:218`'s `luts!=null` holds and `:219` casts an `ImagePlus` to `CompositeImage`.
    // Whether that is a `ClassCastException` is exactly what a reference is for.
    hyp8: {bits: 8, d: 6, h: 3, w: 4, title: "hyper8", dims: [1, 3, 2], fills: [
        [0, 6, 0, 3, 0, 4, 100], [0, 1, 0, 3, 0, 2, 1], [5, 6, 0, 3, 0, 4, 200]]},
    // Two channels, two slices — a real `CompositeImage`, so `getLuts()` is two long and
    // matches `getNChannels()`, and `:219`'s cast is legitimate.
    cmp8: {bits: 8, d: 4, h: 3, w: 4, title: "composite8", dims: [2, 2, 1],
           composite: "cyan", fills: [
        [0, 4, 0, 3, 0, 4, 150], [0, 1, 0, 3, 0, 2, 151], [1, 2, 0, 3, 0, 2, 40],
        [3, 4, 0, 3, 0, 4, 159]]},
    // The same composite **calibrated**, which is the other half of `:197`: `luts` is
    // dropped for a calibrated image whatever its channel count, so `:218` fails and
    // `:220` is reached — and its own `!cal.calibrated()` then fails too, so neither
    // branch runs.
    cmp8cal: {bits: 8, d: 4, h: 3, w: 4, title: "composite8 cal", dims: [2, 2, 1],
              composite: "cyan", cal: {func: 0, coeff: [100.0, 0.5], unit: "OD"}, fills: [
        [0, 4, 0, 3, 0, 4, 150], [0, 1, 0, 3, 0, 2, 151], [1, 2, 0, 3, 0, 2, 40],
        [3, 4, 0, 3, 0, 4, 159]]}
};

var SINGLE = ["a8", "a8r", "a8cal", "a8clip", "a8od", "inv8", "c256", "b16", "b16r",
              "s16", "s16r", "cal16", "f32", "f32r", "rgb"];
var STACKS = ["st8", "st8r", "st16", "sts16", "stcal8", "strgb", "st32", "stc256",
              "hyp8", "cmp8", "cmp8cal"];
var SPECIMEN_ORDER = SINGLE.concat(STACKS);

function fillValue(v) {
    if (v instanceof Array) return Float.intBitsToFloat(v[1] | 0);
    return v;
}

// A 256-entry palette with a large consecutive-difference variance, so `isColorLut()` is
// true and `isPseudoColorLut()` is false — the pair `setTypeToColor256` requires
// (`ImagePlus.java:1422-1430`). Deterministic, so both languages build the same one.
function colourModel() {
    var r = new (Java.type("byte[]"))(256);
    var g = new (Java.type("byte[]"))(256);
    var b = new (Java.type("byte[]"))(256);
    for (var i = 0; i < 256; i++) {
        // Nashorn narrows to `byte` the way a Java cast does, so `200` lands as `-56` with
        // the same bit pattern — which is what numpy's `uint8` holds on the other side. An
        // explicit `- 128` here would have been a *different palette*, not a signedness
        // detail, and the `palette` column caught it.
        r[i] = (i * 7) & 255;
        g[i] = (i * 61) & 255;
        b[i] = (i * 151) & 255;
    }
    return new IndexColorModel(8, 256, r, g, b);
}

// A fresh specimen per row, built through `ImageStack.create` and `setVoxel` — #88's rule,
// so the input goes in through the same coercion the output comes out through.
//
// **`| 0` for RGB**: `setVoxel`'s 24-bit arm is a bare `(int)value` and a Java narrowing
// cast saturates, so an unsigned pattern arriving as a Nashorn double would come out
// `Integer.MAX_VALUE`.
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
    if (s.lut === "invert") imp.getProcessor().invertLut();
    if (s.lut === "color") imp.getProcessor().setColorModel(colourModel());
    if (s.cal) {
        // **The calibration is installed through `setCalibration`, not by mutating the
        // live object** — because `setCalibration` copies and runs `setImage`, which is
        // the step that sets `bitDepth` and can disable what was just set. Doing it the
        // other way would leave `bitDepth` at UNKNOWN and `makeCTable` would guess 8.
        var cal = imp.getCalibration();
        if (s.cal.signed) cal.setSigned16BitCalibration();
        else cal.setFunction(s.cal.func,
                             s.cal.coeff === null ? null
                                 : Java.to(s.cal.coeff, "double[]"),
                             s.cal.unit, s.cal.zeroClip ? true : false);
        imp.setCalibration(cal);
    }
    // **After the calibration**, because `setTypeToColor256` reads the processor and
    // `getProcessor` installs the calibration table.
    if (s.color256) imp.setTypeToColor256();
    // **And the range last**, because `setCalibration` -> `setImage` can change nothing
    // about the range but `invertLut` and `setColorModel` both go through the processor
    // and a range set before them would be read back from the same field either way. The
    // order is fixed so the two languages cannot disagree about it.
    if (s.range) imp.getProcessor().setMinAndMax(s.range[0], s.range[1]);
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
// gives for a `(depth, height, width)` array. **Every put is a bulk put**: reading `px[i]`
// in Nashorn converts through a JS double and a float NaN's payload need not survive that,
// and `f32`/`st32` carry `0x7fc0dead` on purpose.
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

// Nine probes at coordinates computed from the shape alone — the same `probe_points` the
// survey computes. A 32-bit result is recorded as the **float32 bit pattern**, because a
// decimal rendering of a float64 cannot distinguish two NaN payloads and rounds the rest.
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
// has a `DirectColorModel` and so no palette at all, which is the `-` case; a composite is
// excluded for #91's documented reason (ij1 answers the grey ramp until `updateImage`
// runs, PyFiji's getter derives the channel's palette eagerly).
function paletteOf(imp) {
    if (imp.isComposite()) return "composite";
    var icm = imp.getProcessor().getColorModel();
    if (icm === null || !(icm instanceof IndexColorModel)) return "-";
    if (icm.getMapSize() !== 256) return "notsize256";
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

// The density calibration, as four cells. `calibrated()` is `function!=NONE` and is the
// gate `getProcessor` uses to install a table at all (`ImagePlus.java:982-985`), so it is
// recorded beside the function rather than derived from it — a transcription can get one
// right and the other wrong.
function calCells(c) {
    var coeff = c.getCoefficients();
    var cs = "-";
    if (coeff !== null) {
        var parts = [];
        for (var i = 0; i < coeff.length; i++) parts.push(js(coeff[i]));
        cs = parts.join(",");
    }
    return {calfunc: String(c.getFunction()), calcoeff: cs,
            calbits: String(calBitDepth(c)), calunit: c.getValueUnit(),
            calibrated: c.calibrated() ? "true" : "false",
            calzero: c.zeroClip() ? "true" : "false"};
}

// `Calibration.bitDepth` is package-private (`:73`), and it is what `makeCTable` branches
// on — so it is read by reflection rather than inferred from the image, which is the whole
// point of having it as a column.
var CAL_BITDEPTH_FIELD = Calibration.class.getDeclaredField("bitDepth");
CAL_BITDEPTH_FIELD.setAccessible(true);

function calBitDepth(cal) {
    return CAL_BITDEPTH_FIELD.get(cal);
}

// The table's length and four of its entries. `getCTable()` **memoises** (`:335-337`), so
// it is read once per row; the entries are recorded as float32 bit patterns for the reason
// `probeOf` gives.
function ctabCells(cal) {
    var t = cal.getCTable();
    if (t === null) return {ctablen: "-", ctabvals: "-"};
    var n = t.length;
    var idx = [0, 1, Math.floor(n / 2), n - 1], out = [];
    for (var i = 0; i < idx.length; i++)
        out.push(hex8(Float.floatToRawIntBits(t[idx[i]])));
    return {ctablen: String(n), ctabvals: out.join("|")};
}

// Everything a converted `ImagePlus` is, as a row's cells.
function imageCells(imp) {
    if (imp === null) return {outcome: "NULL"};
    var o = {outcome: "OK"};
    o.title = imp.getTitle();
    o.type = String(imp.getType());
    o.bits = String(imp.getBitDepth());
    o.dims = imp.getNChannels() + "/" + imp.getNSlices() + "/" + imp.getNFrames();
    o.stacksize = String(imp.getStackSize());
    o.hyper = imp.isHyperStack() ? "true" : "false";
    o.composite = imp.isComposite() ? "true" : "false";
    o.mode = imp.isComposite() ? String(imp.getMode()) : "-";
    o.luts = channelLuts(imp);
    o.range = js(imp.getDisplayRangeMin()) + "/" + js(imp.getDisplayRangeMax());
    o.palette = paletteOf(imp);
    var st = imp.getImageStack();
    o.out_md5 = stackDigest(st);
    o.probe = probeOf(st);
    o.outdepth = String(st.size());
    o.labels = labelsOf(st);
    o.changes = imp.changes ? "true" : "false";
    o.locked = imp.isLocked() ? "true" : "false";
    o.roi = imp.getRoi() === null ? "-" : String(imp.getRoi().getBounds());
    var cal = imp.getCalibration();
    var c = calCells(cal);
    for (var k in c) o[k] = c[k];
    var t = ctabCells(cal);
    for (var k2 in t) o[k2] = t[k2];
    return o;
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "door", "specimen", "in_md5", "arg",
               "intype", "inrange", "inctab",
               "outcome", "title", "type", "bits", "dims", "stacksize", "hyper",
               "composite", "mode", "luts", "range", "palette",
               "calfunc", "calcoeff", "calbits", "calunit", "calibrated", "calzero",
               "ctablen", "ctabvals",
               "out_md5", "probe", "outdepth", "labels",
               "changes", "locked", "roi", "abort", "log", "error", "answer", "note"];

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

// One row that drives a whole conversion. Anything the call throws becomes a `THREW` row
// carrying the exception's **class name and message** and not a Nashorn stack trace, which
// would name this script's absolute path (`measuring.md` §1 — a redaction leak arriving
// looking like a diagnostic).
function convertRow(group, door, name, arg, extra, fn) {
    var imp = makeImage(name);
    if (extra && extra.roi) imp.setRoi(new Roi(1, 1, 2, 2));
    if (extra && extra.changes) imp.changes = true;
    if (extra && extra.lock) imp.lock();
    var inMd5 = stackDigest(imp.getImageStack());
    // **The pre-conversion state, as three cells**, so a row says what it was given and not
    // only what came back. `inctab` is the one that earns its place: `makeCTable` tests
    // `bitDepth==16` first and returns (`Calibration.java:363-364`), so an 8-bit
    // calibration's table is **256** entries and a 16-bit one's is 65536 — and
    // `convertByteToFloat`/`convertShortToFloat` test the length rather than trusting the
    // caller (`TypeConverter.java:216`, `:235`). A table of the wrong length is therefore
    // not an error but a **silent fall through to the uncalibrated arm**.
    var inCal = imp.getCalibration();
    var inTable = inCal.getCTable();
    var pre = {intype: String(imp.getType()),
               inrange: js(imp.getDisplayRangeMin()) + "/" + js(imp.getDisplayRangeMax()),
               inctab: inTable === null ? "-" : String(inTable.length)};
    clearLog();
    drainError();
    clearAbort();
    Undo.reset();
    var cells;
    try {
        fn(imp);
        cells = imageCells(imp);
    } catch (e) {
        var cn = e.getClass ? String(e.getClass().getName()) : String(e);
        var m = e.getMessage ? e.getMessage() : null;
        // The image is still read after a throw: which of the conversion's steps had
        // already landed is exactly what a half-applied conversion looks like.
        var after;
        try {
            after = imageCells(imp);
        } catch (e2) {
            after = {};
        }
        cells = mix(after, {outcome: "THREW",
                            answer: cn + (m === null ? "" : ": " + String(m))});
    }
    row(mix(mix({group: group, door: door, specimen: name, in_md5: inMd5,
                 arg: arg === undefined ? "-" : arg}, pre),
            mix(cells, {abort: readAbort(), log: readLog(), error: readError()})));
}

// ------------------------------------------------------------------ group: ic
// `new ImageConverter(imp).convertToGray32()` — the method both of `Converter.convert`'s
// 32-bit arms reach (`:77` for a stack, `:103` for one image), which is the asymmetry this
// ticket is about: every other type's stack arm calls `StackConverter` directly.
step("group ic");
for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
    (function (name) {
        convertRow("ic", "ImageConverter.convertToGray32", name, "-", null,
                   function (imp) { new ImageConverter(imp).convertToGray32(); });
    })(SPECIMEN_ORDER[i]);
}

// ------------------------------------------------------------------ group: sc
// `new StackConverter(imp).convertToGray32()` **direct**, so the two columns that differ
// from the `ic` rows are the ones `ImageConverter` adds: its own type guard at `:174-175`
// and `IJ.setMinAndMax(imp, min, max)` at `:181`.
step("group sc");
for (var i = 0; i < STACKS.length; i++) {
    (function (name) {
        convertRow("sc", "StackConverter.convertToGray32", name, "-", null,
                   function (imp) { new StackConverter(imp).convertToGray32(); });
    })(STACKS[i]);
}
// And the constructor's own guard: `nSlices<2` throws `IllegalArgumentException("Stack
// required")` before `convertToGray32` is entered (`StackConverter.java:19-21`), which is
// the reason `ImageConverter` tests `getStackSize()>1` rather than always delegating.
convertRow("sc", "StackConverter.convertToGray32", "a8", "-", null,
           function (imp) { new StackConverter(imp).convertToGray32(); });

// ------------------------------------------------------------------ group: cmd
// The command door. `IJ.doCommand` IS the click path (`measuring.md` §1), and
// `ImageJ.actionPerformed` ends in the same `new Executer(cmd, imp)` — but with no ImageJ
// instance there is no Executer to run, so this drives `Converter.run(arg)` directly with
// the image on `WindowManager`'s thread-local, which is where `Executer` would have put it.
//
// What these rows add over `ic` is everything `Converter` does around the conversion: the
// lock, the ROI delete and restore, the `changes` flag, `Undo.setup`, and the failure path
// with its error dialog and its two `Macro.abort()` calls.
step("group cmd");
var CMD_CASES = [
    ["a8", null], ["a8r", null], ["b16", null], ["b16r", null],
    ["s16", null], ["s16r", null], ["cal16", null], ["a8cal", null],
    ["f32", null], ["rgb", null], ["inv8", null],
    // COLOR_256 is the refusal: `IllegalArgumentException` out of `convertToGray32`'s
    // guard, caught at `:132`, so the row carries the *Supported Conversions* text and
    // `changes` restored to what it was.
    ["c256", null], ["stc256", null],
    ["st8", null], ["st16", null], ["sts16", null], ["strgb", null], ["st32", null],
    ["hyp8", null], ["cmp8", null], ["cmp8cal", null],
    // A selection, so `:49-50`'s delete and `:141-142`'s restore are both visible.
    ["a8", {roi: true}],
    // `changes` already true, so `:53`'s save-and-restore has something to restore on the
    // refusal path — and on the success path `:54` sets it true anyway.
    ["c256", {changes: true}],
    // **Already locked**, which is `run`'s `else`: `IJ.log("<<Converter: image is locked
    // …>>")` and no conversion at all (`:32-33`). The one row where the Log is the whole
    // observable difference.
    ["a8", {lock: true}]
];
for (var i = 0; i < CMD_CASES.length; i++) {
    (function (c) {
        var extra = c[1];
        convertRow("cmd", "Converter.run", c[0], "32-bit", extra, function (imp) {
            WindowManager.setTempCurrentImage(imp);
            try {
                new Converter().run("32-bit");
            } finally {
                WindowManager.setTempCurrentImage(null);
            }
        });
    })(CMD_CASES[i]);
}
// The two other doors into `Converter.convert`, for the arms `32-bit` does not take:
// an unknown label returns at `:123-125` **without** the error dialog, restoring `changes`;
// and `16-bit` on an already-16-bit image returns at `ImageConverter:59-60`. Both are here
// because a transcription that routed `32-bit` correctly could still have collapsed these.
convertRow("cmd", "Converter.run", "a8", "wobble", null, function (imp) {
    WindowManager.setTempCurrentImage(imp);
    try { new Converter().run("wobble"); }
    finally { WindowManager.setTempCurrentImage(null); }
});
// And no image at all: `run` reaches `IJ.noImage()` (`:35`), which is
// `IJ.error("No Image", msg)` (`IJ.java:742-748`) — a **non-null** title, so `abortMacro`
// is true and `Macro.abort()` runs. Worth a row precisely because the obvious reading is
// that a "there are no images" notice is not an abort.
(function () {
    clearLog();
    drainError();
    clearAbort();
    WindowManager.setTempCurrentImage(null);
    var cells = {outcome: "OK"};
    try {
        new Converter().run("32-bit");
    } catch (e) {
        cells = {outcome: "THREW",
                 answer: String(e.getClass ? e.getClass().getName() : e)};
    }
    row(mix({group: "cmd", door: "Converter.run", specimen: "-", in_md5: "-",
             arg: "32-bit", note: "no current image"},
            mix(cells, {abort: readAbort(), log: readLog(), error: readError()})));
})();

// ------------------------------------------------------------------ group: cal
// `getCValue` and `getRawValue`, the pair `convertToGray32` brackets the conversion with.
// Four calibrations and eight values, and **three** answers per row, because the two
// `getCValue` overloads are different methods: the `int` one indexes the table and falls
// back to the value itself when the index is out of range (`:419-422`), the `double` one
// re-enters it through a **cast** for a table-backed function (`:437`).
//
// `getRawValue` is the asymmetric half. For `STRAIGHT_LINE` with a non-zero slope it is
// closed-form (`:445-446`); for anything else it is a **nearest-neighbour scan of the whole
// table returning an index** (`:447-461`), so it is not the inverse of `getCValue` and the
// round trip does not have to come back where it started.
step("group cal");
var CAL_CASES = [
    ["none", 0, null, 0],
    ["signed", 0, [-32768.0, 1.0], 16],
    ["affine", 0, [100.0, 0.5], 16],
    ["affine8", 0, [100.0, 0.5], 8],
    // A slope of zero, which is `:445`'s `coefficients[1]!=0.0` guard: the closed form
    // would divide by zero, so ij1 falls through to the table scan instead.
    ["flat", 0, [42.0, 0.0], 8],
    ["od", 21, null, 8],
    // `EXP_RECOVERY` is the top of the range `makeCTable` accepts, so this one builds a
    // table from `CurveFitter.f` and `getRawValue` has to scan it.
    ["exprec", 13, [10.0, 0.001, 2.0], 8]
];
// **The last two are the mutation pass's**, and they are the only values chosen
// arithmetically rather than for coverage.
//
//   `105.250001` sits a hair above the midpoint of the `affine`/`affine8` tables' entries 10
//   and 11, so the two `getCValue` overloads part company on it as well as on `12.7`.
//
//   `2.0049975514411926` is the witness for `getRawValue`'s **float32 narrowing** at `:449`.
//   The table is float32 on both sides, so narrowing the *query* changes the answer only when
//   the query lies within half a float32 ulp of a midpoint between two entries that are more
//   than an ulp apart. `exprec`'s entries 0 and 1 are 2.0 and 2.0099950…, and this value is
//   just above their midpoint in float64 (picking index 1) and lands on or below it once
//   narrowed (index 0, the strict `diff<smallestDiff` keeping the lower). Every other value in
//   this list agrees whichever precision the comparison uses, which is why the arm needed one
//   computed rather than guessed.
var CAL_VALUES = [0, 1, 100, 255, 256, 1000, 32768, 65535, 70000, -5, 12.7, 105.250001,
                  2.0049975514411926];
for (var i = 0; i < CAL_CASES.length; i++) {
    var cc = CAL_CASES[i];
    for (var v = 0; v < CAL_VALUES.length; v++) {
        var cal = new Calibration();
        CAL_BITDEPTH_FIELD.set(cal, cc[3]);
        if (cc[1] !== 0 || cc[2] !== null)
            cal.setFunction(cc[1], cc[2] === null ? null : Java.to(cc[2], "double[]"),
                            "OD");
        var val = CAL_VALUES[v];
        var answer;
        try {
            answer = js(cal["getCValue(double)"](val)) + "|"
                + js(cal["getCValue(int)"](val | 0)) + "|"
                + js(cal.getRawValue(val));
        } catch (e) {
            answer = "THREW:" + String(e.getClass ? e.getClass().getName() : e);
        }
        row(mix({group: "cal", door: cc[0], specimen: "-", in_md5: "-",
                 arg: js(val), outcome: "OK", answer: answer},
                mix(calCells(cal), ctabCells(cal))));
    }
}

// ------------------------------------------------------------------ group: setimg
// `Calibration.setImage(imp)` (`:282-296`) — the method that makes the `getCValue` /
// `getRawValue` pair *not* cancel, because for a 32-bit image it calls
// `disableDensityCalibration()` and keeps only `valueUnit`.
//
// Three arms and they are ordered: a 16-bit image whose **local** calibration is the signed
// one re-installs it (`:287-289`); otherwise a changed bit depth, GRAY32 or COLOR_RGB
// disables (`:290-294`); and `bitDepth` is assigned last, whichever arm ran (`:295`).
step("group setimg");
var SETIMG_CASES = [
    ["a8", "affine"], ["b16", "affine"], ["b16", "signed"], ["f32", "affine"],
    ["f32", "signed"], ["rgb", "affine"], ["a8", "none"], ["f32", "none"],
    ["b16", "od"], ["f32", "od"],
    // **The mutation pass's rows.** `:287-289` reads `imp.getLocalCalibration()`, not the
    // calibration being attached — so the arm fires when the *image* is signed 16-bit and the
    // incoming calibration is anything else, and it **replaces** that calibration with the
    // signed one. Every case above has an image whose own calibration is uncalibrated, so
    // none of them could tell the arm from its absence: with `bitDepth` at UNKNOWN the
    // second arm does not fire either, and the answer is the same either way.
    ["s16", "affine"], ["s16", "od"], ["s16", "none"]
];
for (var i = 0; i < SETIMG_CASES.length; i++) {
    (function (c) {
        var imp = makeImage(c[0]);
        var cal = new Calibration();
        if (c[1] === "signed") cal.setSigned16BitCalibration();
        else if (c[1] === "affine")
            cal.setFunction(0, Java.to([100.0, 0.5], "double[]"), "OD");
        else if (c[1] === "od") cal.setFunction(21, null, "OD");
        var before = "f=" + cal.getFunction() + " bd=" + calBitDepth(cal)
            + " u=" + cal.getValueUnit();
        cal.setImage(imp);
        var after = "f=" + cal.getFunction() + " bd=" + calBitDepth(cal)
            + " u=" + cal.getValueUnit() + " cal=" + cal.calibrated();
        row({group: "setimg", door: c[1], specimen: c[0], in_md5: "-",
             arg: "-", outcome: "OK", type: String(imp.getType()),
             bits: String(imp.getBitDepth()),
             answer: before + " -> " + after,
             calfunc: String(cal.getFunction()), calbits: String(calBitDepth(cal)),
             calunit: cal.getValueUnit(),
             calibrated: cal.calibrated() ? "true" : "false"});
    })(SETIMG_CASES[i]);
}

// ------------------------------------------------------------------ group: live
// **The finding the rest of the reference cannot state on its own.** `convertToGray32` and
// `StackConverter.convertToGray32` both hold `cal` in a local taken from
// `imp.getCalibration()`, which returns the **live** object and not a copy
// (`ImagePlus.java:2729-2740`, the no-global-calibration branch). Replacing the pixels then
// runs `setType`, which calls `getLocalCalibration().setImage(this)` **only when the type
// actually changed** (`:1414-1418`) — and `setImage` disables the density calibration in
// place for a 32-bit image.
//
// So `cal.calibrated()` answers **true before the conversion and false after**, with no
// assignment in between. That is why `StackConverter:197` drops the LUTs (still calibrated)
// while `:220`'s `else if (!cal.calibrated())` fires (no longer calibrated), and why
// `IJ.setMinAndMax`'s `getRawValue` at the end of `convertToGray32` is the identity rather
// than the inverse of the `getCValue` at the start.
step("group live");
(function () {
    var imp = makeImage("a8cal");
    var cal = imp.getCalibration();
    var sameObject = (imp.getCalibration() === cal);
    var before = "cal=" + cal.calibrated() + " f=" + cal.getFunction()
        + " bd=" + calBitDepth(cal);
    var ip = imp.getProcessor();
    imp.setProcessor(null, ip.convertToFloat());
    var mid = "cal=" + cal.calibrated() + " f=" + cal.getFunction()
        + " bd=" + calBitDepth(cal);
    // And `setCalibration` installs a **copy**, so the local and the image's calibration
    // part company here — which is why `:187`'s `setCalibration(cal)` can hand over an
    // object whose function has already been cleared.
    imp.setCalibration(cal);
    var stillSame = (imp.getCalibration() === cal);
    row({group: "live", door: "setProcessor", specimen: "a8cal", in_md5: "-", arg: "-",
         outcome: "OK", type: String(imp.getType()),
         answer: "sameObjectBefore=" + sameObject + " " + before + " -> " + mid
             + " sameObjectAfterSetCalibration=" + stillSame,
         note: "the local cal is the image's own, and setType disables it in place"});
})();
// The control: an image whose type does **not** change takes `setType`'s early return, so
// the calibration survives. A 16-bit image handed a ShortProcessor is that case.
(function () {
    var imp = makeImage("cal16");
    var cal = imp.getCalibration();
    var before = "cal=" + cal.calibrated();
    imp.setProcessor(null, imp.getProcessor().convertToShort(true));
    row({group: "live", door: "setProcessor same type", specimen: "cal16", in_md5: "-",
         arg: "-", outcome: "OK", type: String(imp.getType()),
         answer: "sameObject=" + (imp.getCalibration() === cal) + " " + before
             + " -> cal=" + cal.calibrated(),
         note: "setType returns early when the type is unchanged, so nothing is disabled"});
})();

// ------------------------------------------------------------------ group: sentinel
// `ImagePlus.setDisplayRange(min, max)` is one line — `ip.setMinAndMax(min, max)` — and
// **the (0, 0) reset sentinel belongs to two of the four processors, not to the method.**
// `ShortProcessor` (`:268-271`) and `FloatProcessor` intercept it and reset to the data
// range; `ByteProcessor` and `ColorProcessor` store it.
//
// `StackConverter:221` reaches `setDisplayRange(0, 0)` for a calibrated composite whose
// channel-1 LUT is unranged (an unranged colour LUT answers 0/0 — #91), so which arm runs
// is load-bearing here and not a curiosity. The RGB row also records the **pixel** effect:
// `ColorProcessor.setMinAndMax` applies a 256-entry table in place (`:181-185`), so a range
// is baked in rather than stored.
step("group sentinel");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var SENTINEL = [
    ["ByteProcessor", function () {
        return new ByteProcessor(2, 2, Java.to([7, 8, 9, 200], "byte[]"), null); }],
    ["ShortProcessor", function () {
        return new ShortProcessor(2, 2, Java.to([7, 8, 9, 200], "short[]"), null); }],
    ["FloatProcessor", function () {
        return new FloatProcessor(2, 2, Java.to([1.0, 2.0, 3.0, 4.0], "float[]"), null); }],
    ["ColorProcessor", function () {
        return new ColorProcessor(2, 2, Java.to([0x00aabbcc, 0x00112233, 0x00445566,
                                                0x00778899], "int[]")); }]
];
for (var i = 0; i < SENTINEL.length; i++) {
    (function (c) {
        var ip = c[1]();
        var before = js(ip.getMin()) + "/" + js(ip.getMax()) + " px0=" + hex8(ip.get(0, 0));
        ip.setMinAndMax(0, 0);
        var zero = js(ip.getMin()) + "/" + js(ip.getMax()) + " px0=" + hex8(ip.get(0, 0));
        var ip2 = c[1]();
        ip2.setMinAndMax(10, 20);
        var set = js(ip2.getMin()) + "/" + js(ip2.getMax()) + " px0=" + hex8(ip2.get(0, 0));
        row({group: "sentinel", door: c[0], specimen: "-", in_md5: "-", arg: "0,0",
             outcome: "OK",
             answer: "before " + before + " | (0,0) -> " + zero + " | (10,20) -> " + set});
    })(SENTINEL[i]);
}

// ------------------------------------------------------------------ the files
step("writing " + rows.length + " rows");

function write(path, lines) {
    // **`OutputStreamWriter` with an explicit UTF-8**, not `FileWriter`, which writes the
    // platform charset — windows-1252 on this box (`measuring.md` §1).
    var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(path), "UTF-8"));
    for (var i = 0; i < lines.length; i++) {
        w.write(lines[i]);
        w.write("\n");
        w.flush();
    }
    w.close();
}

write(OUT, [COLUMNS.join("\t")].concat(rows));

var IJPREFS_SIZE_AFTER = IJPREFS_FIELD.get(null).size();
var PROPS_SIZE_AFTER = PROPS_FIELD.get(null).size();

write(ENV, [
    "key\tvalue",
    "jar\tij-1.54p.jar",
    "instrument\tjjs (bundled Zulu 8 JRE), no Fiji running",
    // Three samples, not two: the middle one is the only thing that can say a *class
    // resolution* rather than a *measurement* loaded the file.
    "prefs.ijPrefsSizeBefore\t" + IJPREFS_SIZE_BEFORE,
    "prefs.ijPrefsSizeResolved\t" + IJPREFS_SIZE_RESOLVED,
    "prefs.ijPrefsSizeAfter\t" + IJPREFS_SIZE_AFTER,
    "prefs.propsSizeBefore\t" + PROPS_SIZE_BEFORE,
    "prefs.propsSizeAfter\t" + PROPS_SIZE_AFTER,
    "prefs.loaded\t" + (IJPREFS_SIZE_AFTER > 0),
    // `convertToGray8` reads both of these and `convertToGray32` reads neither. Recorded
    // so the claim is a measurement: if a future ij1 wires one in, the value moves.
    "prefs.calibrateConversions\t" + Prefs.calibrateConversions,
    "prefs.useInvertingLut\t" + Prefs.useInvertingLut,
    "imageconverter.doScaling\t" + ImageConverter.getDoScaling(),
    "ij.instance\t" + (IJ.getInstance() === null ? "null" : "present"),
    "specimens\t" + SPECIMEN_ORDER.length,
    "rows\t" + rows.length
]);

step("done");
