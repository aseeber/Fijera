// What ij1 1.54p itself makes of `Image ▸ Duplicate...`, on eighteen specimens.
//
// Run:
//   python tools/duplicator_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/duplicator_reference.js
//   python tools/duplicator_survey.py --compare
//
// Writes `docs/wayfinder/duplicator-reference.tsv` and `-env.tsv`, which
// `tests/test_duplicator.py` reads back and compares cell for cell against PyFiji's own
// `Image ▸ Duplicate...`. Findings in `docs/wayfinder/duplicate.md` (#94).
//
// WHY THIS ROW IS FOUR METHODS AND NOT ONE
// ---------------------------------------
// `Duplicator` has **four public entry points** and the menu row is a fifth thing that
// chooses between them (`Duplicator.java:78-90`):
//
//     run(ImagePlus)                                   :230-289   whole stack, cropped
//     crop(ImagePlus)                                  :295-347   one slice, cropped
//     run(ImagePlus, first, last)                      :350-398   a slice range
//     run(ImagePlus, c1,c2, z1,z2, t1,t2)              :401-471   a subvolume
//
// smFRETanalyzer reaches two of them **thirteen times**, and not through the names you
// would guess: `imp.duplicate()` (11 sites) is `(new Duplicator()).run(this)` bracketed by
// a `deleteRoi`/`setRoi` pair (`ImagePlus.java:2521-2527`), and `imp.crop()` (2 sites) is
// `(new Duplicator()).crop(this)` (`:2549`) — **not** `Image ▸ Crop`, which is
// `ij.plugin.Resizer` and never calls `ImagePlus.crop` at all.
//
// So the four doors are measured separately, and `impdup`/`impcrop` measure the two
// wrappers on top of them, because the wrapper is where the ROI bracket lives and the
// bracket is the difference between duplicating an image and cropping it.
//
// NOTHING IS OPENED, AND ONE PREFERENCE IS IN REACH
// ------------------------------------------------
// #88's rule — extend the static-initialiser check to every class the *specimens* travel
// through — reaches `ij.gui.NewImage` (`ImageStack.create`'s route), `ij.CompositeImage`,
// `ij.process.LUT`, `ij.measure.Calibration`, `ij.WindowManager`, and new here
// `ij.gui.GenericDialog`, `ij.gui.OvalRoi`, `ij.gui.PolygonRoi`, `ij.gui.Line`,
// `ij.gui.ShapeRoi`, `ij.gui.Overlay`, `ij.macro.Interpreter` and `ij.plugin.Duplicator`.
// `ijPrefs` is sampled **three** times: before any `Java.type`, after all of them, and
// after the whole sweep.
//
// The one preference in reach is `Prefs.useInvertingLut`, which `ImagePlus.show()` reads
// at `:504` — and the `cmd` and `intr` groups avoid it by construction, because
// `Interpreter.batchMode` makes `show()` return at `:496-503` before that line. Recorded
// in the env table either way, so the claim is a measurement.
//
// FOUR DOORS INTO THE MENU ROW, AND THE ROW RECORDS WHICH ONE IT USED
// ------------------------------------------------------------------
// `measuring.md` §1: *vary a parameter the dialog cannot reach by using the plugin's static
// entry point — and record which door you used*. Here there are four:
//
//   `cmd`    `Macro.setOptions(...)` then `run("")`. Non-blocking, because
//            `GenericDialog`'s constructor latches `macro = Macro.getOptions()!=null`
//            (`:120-121`) and `showDialog()` then only calls `dispose()` (`:1509-1512`).
//            Reaches every *behavioural* branch of `run(String)`.
//   `intr`   the **interactive** door, which is a different set of values and not only a
//            different mechanism: `showDialog` computes `duplicateStack = stackSize>1 &&
//            duplicateStack && !isMacro` (`:478`), so a macro click can never take the
//            static's value and a real click always does. Driven on a worker thread and
//            dismissed by dispatching an `ActionEvent` at the dialog's own private `okay`
//            or `cancel` Button, which runs ij1's `actionPerformed` — so the command exits
//            the way a click exits. `dispose()` alone would leave it believing it was OK'd.
//   `title`  `getNewTitle()`, package-private, called by reflection over the four states
//            its guard is made of (`:537-552`).
//   `listen` `textValueChanged`/`itemStateChanged` called directly on a real dialog's real
//            widgets — `measuring.md` §5, *drive the listener when the input cannot be
//            faked*. A `TextEvent` needs no mouse and no focus.
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions. Three edges
// this script owes in particular:
//
//   * **`run` is overloaded four ways and `crop` twice**, so every call names its signature
//     (`d["run(ij.ImagePlus,int,int)"]`) rather than letting Nashorn choose. A JS number is
//     a `double` and Nashorn's widening is not Java's overload resolution.
//   * **`Method.invoke` takes `Object...` and Nashorn spreads a Java array across it**
//     (#90), so `cropRoi`'s two arguments go in a hand-built `Object[2]`.
//   * A `Rectangle` prints as `java.awt.Rectangle[x=..,y=..,width=..,height=..]`, which is
//     stable and is what the `outroi` column holds.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state
// **Read before anything else** (#89's first rule): resolving some ij1 classes loads this
// machine's preferences, and the reading that says whether that happened cannot be taken
// twice in one JVM.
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
var Macro = Java.type("ij.Macro");
var Duplicator = Java.type("ij.plugin.Duplicator");
var Calibration = Java.type("ij.measure.Calibration");
var TextPanel = Java.type("ij.text.TextPanel");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var PolygonRoi = Java.type("ij.gui.PolygonRoi");
var ShapeRoi = Java.type("ij.gui.ShapeRoi");
var Line = Java.type("ij.gui.Line");
var Overlay = Java.type("ij.gui.Overlay");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var Interpreter = Java.type("ij.macro.Interpreter");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var Rectangle = Java.type("java.awt.Rectangle");
var Color = Java.type("java.awt.Color");
var TextEvent = Java.type("java.awt.event.TextEvent");
var ItemEvent = Java.type("java.awt.event.ItemEvent");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var EventQueue = Java.type("java.awt.EventQueue");
var Integer = Java.type("java.lang.Integer");
var Float = Java.type("java.lang.Float");
var Thread = Java.type("java.lang.Thread");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");
var ObjectArray = Java.type("java.lang.Object[]");

// The second of the three samples: everything above is resolved, so this says whether any
// *class resolution* loaded the file, which is a different fix from a measurement that did.
var IJPREFS_SIZE_RESOLVED = IJPREFS_FIELD.get(null).size();

var REPO = System.getProperty("user.dir");

// **TWO LAUNCHES, AND THE SPLIT IS A MEASUREMENT.** `jjs … duplicator_reference.js` runs the
// twelve groups that need no window; `jjs … duplicator_reference.js -- intr` runs the
// interactive door on its own.
//
// They are separated because a JVM that has already **built and disposed** AWT dialogs is not
// a clean host for a modal one. The `listen` group constructs seven `GenericDialog`s and
// disposes each; after that the first modal `setVisible(true)` of the `intr` group took tens
// of seconds to unblock its thread on one run and never unblocked on the next two — with the
// OK dispatched directly, and again with it dispatched on the EDT through the Button's own
// `dispatchEvent`, which is `command_effects.js`'s proven `click`. In a fresh JVM the same
// rows run in under a second each.
//
// So the general rule, and it belongs in `measuring.md` §1: **a modal dialog wants a JVM that
// has not already opened one.** Splitting the launch is cheaper than diagnosing AWT, and the
// split is honest — each table records which instrument produced it.
var ONLY = arguments.length > 0 ? String(arguments[0]) : "main";
var INTERACTIVE = ONLY === "intr";
var OUT = REPO + (INTERACTIVE ? "/docs/wayfinder/duplicator-interactive.tsv"
                              : "/docs/wayfinder/duplicator-reference.tsv");
var ENV = REPO + (INTERACTIVE ? "/docs/wayfinder/duplicator-interactive-env.tsv"
                              : "/docs/wayfinder/duplicator-env.tsv");

// ------------------------------------------------------------------ the log and the error
// #91's rule: `IJ.log` writes **nowhere** when `logPanel==null && ij==null`
// (`IJ.java:554-561`), so the private static gets a bare `ij.text.TextPanel` — which needs
// no peer — and `getText()` is the readable end. This subject needs it for
// `duplicateHyperstack`'s `IJ.error` (redirected) and for `run`'s progress status.
var LOG_FIELD = IJ.class.getDeclaredField("logPanel");
LOG_FIELD.setAccessible(true);
var LOG_PANEL = new TextPanel();
LOG_FIELD.set(null, LOG_PANEL);

function clearLog() { LOG_PANEL.clear(); }

function readLog() {
    var t = LOG_PANEL.getText();
    if (t === null || t.length() === 0) return "-";
    return String(t).replace(/[\r\n]+$/, "").replace(/[\r\n]+/g, "\\n");
}

// `IJ.getErrorMessage()` **clears** `lastErrorMessage` as it reads (`IJ.java:868-872`), so
// it is drained before every row and read exactly once after.
function drainError() { IJ.getErrorMessage(); }

function readError() {
    var m = IJ.getErrorMessage();
    return m === null ? "-" : String(m).replace(/[\r\n]+/g, "\\n");
}

// `Macro.abort` sets a static flag and only throws on a thread whose name ends `Macro$`
// (`Macro.java:71-78`), so on this thread it is a flag to read. `IJ.error` sets it whenever
// the title is non-null (`IJ.java:852-853`), which `duplicateHyperstack`'s
// `IJ.error("Duplicator", …)` is.
var ABORT_FIELD = Macro.class.getDeclaredField("abort");
ABORT_FIELD.setAccessible(true);

function clearAbort() { ABORT_FIELD.set(null, false); }
function readAbort() { return ABORT_FIELD.get(null) ? "true" : "false"; }

// ------------------------------------------------------------------ the three statics
// `Duplicator` keeps three private statics that survive between clicks (`:22-24`), and two
// of them are only written on the **interactive** path (`:527-530`). They are reset before
// every row and read after it, so a row says what it inherited and what it left behind —
// which is the whole difference between a first click and a second one.
var STATIC_FIELDS = {};
["staticDuplicateStack", "staticIgnoreSelection", "ignoreNextSelection"]
    .forEach(function (n) {
        var f = Duplicator.class.getDeclaredField(n);
        f.setAccessible(true);
        STATIC_FIELDS[n] = f;
    });

function setStatics(dup, ign, next) {
    STATIC_FIELDS.staticDuplicateStack.set(null, dup);
    STATIC_FIELDS.staticIgnoreSelection.set(null, ign);
    STATIC_FIELDS.ignoreNextSelection.set(null, next);
}

function readStatics() {
    return (STATIC_FIELDS.staticDuplicateStack.get(null) ? "T" : "F")
        + (STATIC_FIELDS.staticIgnoreSelection.get(null) ? "T" : "F")
        + (STATIC_FIELDS.ignoreNextSelection.get(null) ? "T" : "F");
}

// `Interpreter.batchMode` is a **public** static (`Interpreter.java:41`), and setting it is
// what makes `ImagePlus.show()` take its first branch — `setTempCurrentImage(this)` and
// `addBatchModeImage(this)`, then return (`:496-503`) — instead of building a window. That
// is the only reason the `cmd` and `intr` groups can run at all with no ImageJ instance,
// and it is also why `Prefs.useInvertingLut` at `:504` is out of reach here.
//
// `addBatchModeImage` appends to two package-private static Vectors, so they are cleared
// between rows: a table that grows over 60 rows is a leak that changes
// `Interpreter.getLastBatchModeImage()` for whoever reads it next.
var IMAGE_TABLE_FIELD = Interpreter.class.getDeclaredField("imageTable");
IMAGE_TABLE_FIELD.setAccessible(true);
var IMAGE_ACTIVATIONS_FIELD = Interpreter.class.getDeclaredField("imageActivations");
IMAGE_ACTIVATIONS_FIELD.setAccessible(true);

function clearBatchImages() {
    IMAGE_TABLE_FIELD.set(null, null);
    IMAGE_ACTIVATIONS_FIELD.set(null, null);
}

// ------------------------------------------------------------------ the specimens
// **The same recipe as `tools/duplicator_survey.py`'s `SPECIMENS`**, and `in_md5` is what
// says the two agree. A fill is [z0, z1, y0, y1, x0, x1, value] over the half-open box,
// applied in order; a value written as ["bits", n] is a float32 **bit pattern**, the only
// way to put a chosen NaN payload in a specimen and have both languages agree.
//
// Beyond the voxels, nine things are part of a specimen, because this command reads all
// nine:
//
//   range     `run(imp)` and `run(imp,first,last)` read `getDisplayRangeMin/Max` at
//             `:240-241` and `:357-358` — and then use them on **one** branch only, the
//             virtual-stack one. Recorded so the dead read is visible as a dead read.
//   cal       `setCalibration(imp.getCalibration())` at `:268`, and separately the
//             `xOrigin`/`yOrigin` shift at `:97-100` — the one place a *selection* changes
//             the output's calibration rather than its pixels.
//   lut       `crop`'s `:320-326` sets the output processor's colour model from the
//             **channel** LUT of a composite, or to null in GRAYSCALE mode.
//   dims      `[nc, nz, nt]`. `isHyperStack()` is `getNDimensions()>3` with no window in
//             it (`ImagePlus.java:1296-1297`) and it is `run(String)`'s first fork
//             (`:63`).
//   composite a real `CompositeImage`, so `:271-274` wraps the output and copies the LUTs,
//             and `crop`'s `:296-300` can divert the whole call to the six-argument form.
//   mode      COMPOSITE / COLOR / GRAYSCALE, which `crop` (`:302`, `:322`) and
//             `run(imp,c..t)` (`:427`, `:445`) both branch on.
//   labels    `addSlice(stack.getSliceLabel(i), ip2)` on three of the four doors, and
//             `crop`'s own `Slice_Label` **property** at `:313-319` — with a DICOM arm
//             that puts the label in `Info` instead when it is over 250 characters, holds
//             a newline and contains `0002,`.
//   props     `setProperties(getPropertiesAsArray())` at `:267`/`:310`/`:380`, which
//             flattens `imageProperties` — the *other* of ij1's two property maps.
//   slice     the **current slice**, which is what `crop` copies (`:303`, `:313`) and what
//             `run(String)` restores on the output at `:112-113`.
var SPECIMENS = {
    // ---- single plane -------------------------------------------------------
    g8: {bits: 8, d: 1, h: 9, w: 12, title: "plain8", fills: [
        [0, 1, 0, 9, 0, 12, 30], [0, 1, 0, 9, 8, 12, 200], [0, 1, 2, 4, 3, 6, 255],
        [0, 1, 7, 9, 0, 2, 0]]},
    // An **inverting** LUT and a display range that is not the 8-bit default, so the
    // `palette` and `range` columns both move and `crop`'s colour-model handling is
    // visible on a non-composite.
    g8lut: {bits: 8, d: 1, h: 9, w: 12, title: "inverted8", lut: "invert",
            range: [20, 100], fills: [
        [0, 1, 0, 9, 0, 12, 30], [0, 1, 0, 9, 8, 12, 200], [0, 1, 2, 4, 3, 6, 255]]},
    // **A calibration with a non-zero origin**, which is the one input that makes
    // `:97-100` do anything: a duplicate with a selection shifts `xOrigin`/`yOrigin` by
    // the selection's bounds, and a duplicate without one does not.
    g8cal: {bits: 8, d: 1, h: 9, w: 12, title: "cal8",
            cal: {func: 0, coeff: [100.0, 0.5], unit: "OD",
                  origin: [3.5, 2.0], pixel: [0.25, 0.5], unitName: "micron"}, fills: [
        [0, 1, 0, 9, 0, 12, 30], [0, 1, 0, 9, 8, 12, 200], [0, 1, 2, 4, 3, 6, 255]]},
    // Both property maps at once: `imageProperties` (what `getPropertiesAsArray` flattens
    // and `:267`/`:310` carries) and `properties` (where `Info` lives, carried separately
    // at `:264-266`/`:307-309`). ij1 really has two and they are not interchangeable.
    g8p: {bits: 8, d: 1, h: 9, w: 12, title: "props8",
          props: [["Foo", "bar"], ["Baz", "qux"]], info: "hello\ninfo", fills: [
        [0, 1, 0, 9, 0, 12, 30], [0, 1, 2, 4, 3, 6, 255]]},
    // COLOR_256. `crop` has no type guard at all, so unlike `Image ▸ Type ▸ 32-bit` this
    // one duplicates an indexed image happily — which is worth a row precisely because the
    // neighbouring command refuses.
    c256: {bits: 8, d: 1, h: 9, w: 12, title: "indexed8", lut: "color", color256: true,
           fills: [[0, 1, 0, 9, 0, 12, 30], [0, 1, 0, 9, 8, 12, 200],
                   [0, 1, 2, 4, 3, 6, 255]]},
    g16: {bits: 16, d: 1, h: 9, w: 12, title: "plain16", fills: [
        [0, 1, 0, 9, 0, 12, 1000], [0, 1, 0, 9, 8, 12, 40000],
        [0, 1, 2, 4, 3, 6, 65535], [0, 1, 7, 9, 0, 2, 0]]},
    // Signed 16-bit — an unsigned image carrying a calibration that subtracts 32,768
    // (`Calibration.java:495-500`). `setCalibration` copies it onto the output, so the
    // duplicate's pixels and its calibration have to arrive together.
    g16s: {bits: 16, d: 1, h: 9, w: 12, title: "signed16", cal: {signed: true}, fills: [
        [0, 1, 0, 9, 0, 12, 32768], [0, 1, 0, 9, 8, 12, 40000],
        [0, 1, 2, 4, 3, 6, 65535]]},
    g32: {bits: 32, d: 1, h: 9, w: 12, title: "float32", fills: [
        [0, 1, 0, 9, 0, 12, 1.5], [0, 1, 0, 9, 8, 12, -12.25],
        [0, 1, 2, 4, 3, 6, ["bits", 0x7FC0DEAD]]]},
    rgb: {bits: 24, d: 1, h: 9, w: 12, title: "colour", fills: [
        [0, 1, 0, 9, 0, 12, 0x0A14C8], [0, 1, 0, 9, 8, 12, 0xFF8040],
        [0, 1, 2, 4, 3, 6, 0x00FFFFFF], [0, 1, 7, 9, 0, 2, 0]]},
    // ---- stacks -------------------------------------------------------------
    // Slice labels, because three of the four doors copy them and a column of nulls would
    // not say the copy happened. **No slice is uniform**, so a per-slice digest can tell a
    // slice from its neighbour, and the current slice is set to 2 by `makeImage` for every
    // stack — `crop` copies the *current* slice and a stack sitting on slice 1 cannot say
    // which one it took.
    st8: {bits: 8, d: 4, h: 9, w: 12, title: "stack8", slice: 2,
          labels: ["one", "two", "three", "four"], fills: [
        [0, 4, 0, 9, 0, 12, 20], [0, 1, 0, 9, 0, 6, 5], [1, 2, 0, 9, 0, 6, 77],
        [2, 3, 0, 9, 0, 12, 255], [3, 4, 2, 4, 3, 6, 128]]},
    st16: {bits: 16, d: 3, h: 9, w: 12, title: "stack16", slice: 2, range: [500, 3000],
           labels: ["a", "b", "c"], fills: [
        [0, 3, 0, 9, 0, 12, 1000], [0, 1, 0, 9, 0, 6, 40000],
        [1, 2, 0, 9, 0, 6, 7000], [2, 3, 0, 9, 0, 12, 65535]]},
    strgb: {bits: 24, d: 3, h: 9, w: 12, title: "stack rgb", slice: 2,
            labels: ["a", "b", "c"], fills: [
        [0, 3, 0, 9, 0, 12, 0x0A14C8], [0, 1, 0, 9, 0, 6, 0xFF8040],
        [1, 2, 0, 9, 0, 6, 0x123456], [2, 3, 0, 9, 0, 12, 0x00FFFFFF]]},
    // **A t-series**: `nFrames == stackSize`, which is `run(imp,first,last)`'s only fork
    // (`:382-386`) — the output is `setDimensions(1,1,size)` for a t-series and
    // `setDimensions(1,size,1)` for everything else. Two shapes from one method, decided
    // by a property of the *input* that no argument mentions.
    tser: {bits: 8, d: 4, h: 9, w: 12, title: "tseries8", dims: [1, 1, 4], slice: 2,
           labels: ["t1", "t2", "t3", "t4"], fills: [
        [0, 4, 0, 9, 0, 12, 20], [0, 1, 0, 9, 0, 6, 5], [1, 2, 0, 9, 0, 6, 77],
        [3, 4, 0, 9, 0, 12, 250]]},
    // **One channel, three slices, two frames, not a composite** — `isHyperStack()` is
    // true (`getNDimensions()>3`) with no window and no `CompositeImage`, so `run(String)`
    // takes the hyperstack fork at `:63` for an image whose `getLuts()` is one long.
    hyp8: {bits: 8, d: 6, h: 9, w: 12, title: "hyper8", dims: [1, 3, 2], slice: 3,
           labels: ["z1t1", "z2t1", "z3t1", "z1t2", "z2t2", "z3t2"], fills: [
        [0, 6, 0, 9, 0, 12, 100], [0, 1, 0, 9, 0, 6, 1], [2, 3, 0, 9, 0, 6, 44],
        [5, 6, 0, 9, 0, 12, 200]]},
    // Two channels, two slices, a real `CompositeImage` in **COLOR** mode — so
    // `crop`'s `:296` test (`getNChannels()>1 && getCompositeMode()==COMPOSITE`) is false
    // and it takes the single-slice path, reading the channel LUT at `:321`.
    cmp8: {bits: 8, d: 4, h: 9, w: 12, title: "composite8", dims: [2, 2, 1], slice: 3,
           composite: "COLOR", lut1: "cyan", fills: [
        [0, 4, 0, 9, 0, 12, 150], [0, 1, 0, 9, 0, 6, 151], [1, 2, 0, 9, 0, 6, 40],
        [2, 3, 0, 9, 0, 6, 90], [3, 4, 0, 9, 0, 12, 159]]},
    // The same shape in **GRAYSCALE** mode, which is the other arm of `crop`'s `:322-325`:
    // the output processor's colour model is set to **null** rather than to the channel's
    // LUT. Two rows that differ in one field of the input and in the palette of the output.
    cmpgs: {bits: 8, d: 4, h: 9, w: 12, title: "composite8 grey", dims: [2, 2, 1],
            slice: 3, composite: "GRAYSCALE", lut1: "cyan", fills: [
        [0, 4, 0, 9, 0, 12, 150], [0, 1, 0, 9, 0, 6, 151], [1, 2, 0, 9, 0, 6, 40],
        [2, 3, 0, 9, 0, 6, 90], [3, 4, 0, 9, 0, 12, 159]]},
    // **Three channels and nothing else**, `nChannels == stackSize`, in COMPOSITE mode —
    // so `crop`'s `:296-300` diverts the whole call to `run(imp, 1, 3, z, z, t, t)` and
    // `crop` returns a *three-slice* image. The one specimen where "crop one slice" does
    // not return one slice.
    cmp1: {bits: 8, d: 3, h: 9, w: 12, title: "composite1", dims: [3, 1, 1], slice: 2,
           composite: "COMPOSITE", lut1: "cyan", fills: [
        [0, 3, 0, 9, 0, 12, 150], [0, 1, 0, 9, 0, 6, 151], [1, 2, 0, 9, 0, 6, 40],
        [2, 3, 0, 9, 0, 12, 159]]},
    // **The DICOM arm of `crop`'s slice-label handling** (`:315-318`): a label over 250
    // characters that holds a newline and contains `0002,` goes into the `Info` *property*
    // instead of into `Slice_Label`. Three conditions and all three are needed, which is
    // why one specimen carries all three and the `st8` rows carry none of them.
    stdcm: {bits: 8, d: 2, h: 9, w: 12, title: "dicomish", slice: 1, dicomLabel: true,
            fills: [[0, 2, 0, 9, 0, 12, 20], [0, 1, 0, 9, 0, 6, 5],
                    [1, 2, 0, 9, 0, 12, 240]]},
    // **One condition short each** — the four specimens #94's mutation pass earned. Slice 1
    // carries the label because `crop` reads `getCurrentSlice()`'s.
    dcmshort: {bits: 8, d: 2, h: 9, w: 12, title: "dcm short", slice: 1,
               labels: [dcmShort(), "two"], fills: [[0, 2, 0, 9, 0, 12, 20]]},
    dcmnonl: {bits: 8, d: 2, h: 9, w: 12, title: "dcm one line", slice: 1,
              labels: [dcmNoNewline(), "two"], fills: [[0, 2, 0, 9, 0, 12, 21]]},
    dcmuntag: {bits: 8, d: 2, h: 9, w: 12, title: "dcm untagged", slice: 1,
               labels: [dcmUntagged(), "two"], fills: [[0, 2, 0, 9, 0, 12, 22]]},
    dcmlead: {bits: 8, d: 2, h: 9, w: 12, title: "dcm leading nl", slice: 1,
              labels: [dcmLeadingNewline(), "two"], fills: [[0, 2, 0, 9, 0, 12, 23]]},
    // **A single plane carrying a `Slice_Label` *property*** — `crop`'s `else` arm at
    // `:327-331`, which copies it across. Every other single-plane specimen has no such
    // property, so the arm read as inert.
    g8sl: {bits: 8, d: 1, h: 9, w: 12, title: "labelled8", slice: 1,
           props: [["Slice_Label", "solo"]], fills: [[0, 1, 0, 9, 0, 12, 24]]},
    // **An empty slice label on the current slice** — `getNewTitle`'s `:544-545`, which turns
    // a zero-length label back into *no label*. `getShortSliceLabel` answers `""` for it, and
    // `""` is a title a mutant will happily offer.
    stempty: {bits: 8, d: 2, h: 9, w: 12, title: "emptylabel", slice: 1,
              labels: ["", "two"], fills: [[0, 2, 0, 9, 0, 12, 25]]},
    // **Two channels, two slices, COMPOSITE mode** — the one shape that separates
    // `duplicateHyperstack`'s two arms (`:562-567`). `singleComposite` is
    // `isComposite() && nChannels==getStackSize()`, false here (2 != 4), so the `if` fires and
    // **every** channel is duplicated; `cmp8` is the same shape in COLOR mode and `cmp1` has
    // `nChannels == stackSize`, so neither can tell the axis comparison from `isComposite()`
    // alone.
    cmp2: {bits: 8, d: 4, h: 9, w: 12, title: "composite2", dims: [2, 2, 1], slice: 3,
           composite: "COMPOSITE", lut1: "cyan", fills: [
        [0, 4, 0, 9, 0, 12, 150], [0, 1, 0, 9, 0, 6, 151], [1, 2, 0, 9, 0, 6, 40],
        [2, 3, 0, 9, 0, 6, 90], [3, 4, 0, 9, 0, 12, 159]]},
    // **A calibrated hyperstack** — `run(imp,c..t)`'s `:454-456` shifts the calibration
    // origin by the selection's bounds, and it is guarded on the origin being non-zero. The
    // one calibrated specimen (`g8cal`) is a single plane, so no row reached the shift
    // through this door. Same calibration, `hyp8`'s shape.
    hypcal: {bits: 8, d: 6, h: 9, w: 12, title: "hyper cal", dims: [1, 3, 2], slice: 3,
             cal: {func: 0, coeff: [100.0, 0.5], unit: "OD",
                   origin: [3.5, 2.0], pixel: [0.25, 0.5], unitName: "micron"},
             labels: ["z1t1", "z2t1", "z3t1", "z1t2", "z2t2", "z3t2"],
             fills: [[0, 6, 0, 9, 0, 12, 100], [2, 3, 0, 9, 0, 6, 44]]}
};

// Driven through the `crop` group alone, because `crop` (`:311-318`) is the only door that
// reads a slice label at all — adding them to `SPECIMEN_ORDER` would cost 9 `impcrop` rows
// each for cells no condition of `:315` can move.
var LABEL_SPECIMENS = ["dcmshort", "dcmnonl", "dcmuntag", "dcmlead", "g8sl"];

var SINGLE = ["g8", "g8lut", "g8cal", "g8p", "c256", "g16", "g16s", "g32", "rgb"];
var STACKS = ["st8", "st16", "strgb", "tser", "hyp8", "cmp8", "cmpgs", "cmp1", "stdcm"];
var SPECIMEN_ORDER = SINGLE.concat(STACKS);

// ---- the selections ------------------------------------------------------------
// Eight, and each one reaches a different branch. `cropRoi` (`:674-692`) is the funnel:
// it returns null for a zero-area selection, intersects anything that hangs off the edge
// through `ShapeRoi`, and **throws** `IllegalArgumentException("Selection is outside the
// image")` when the intersection is empty — a throw three of the four doors do not catch.
var ROIS = {
    "-": null,
    // Inside, rectangular. `roi.getType()==RECTANGLE` so `run(String)`'s `:103-110` block
    // does **not** put a cropped selection on the output.
    rin: function () { return new Roi(2, 1, 6, 5); },
    // Partially outside — `cropRoi` builds two `ShapeRoi`s and intersects them (`:684-687`),
    // so what comes back is a COMPOSITE roi whose bounds are the clipped box and no longer
    // a rectangle. That changes `:103`'s `getType()!=RECTANGLE` test as a side effect.
    rpart: function () { return new Roi(-3, -2, 6, 5); },
    // Wholly outside. `run(String)` catches this one *before* `cropRoi` sees it
    // (`:49-55` sets `ignoreSelection` and `roiOutside`), and the four public doors do not.
    rout: function () { return new Roi(100, 100, 5, 5); },
    // An area selection that is not a rectangle, entirely inside: the case `:103-110` was
    // written for. `ip2.setRoi(rect)` still crops to the **bounds**, and the shape is put
    // on the output moved to (0,0).
    oval: function () { return new OvalRoi(2, 1, 6, 5); },
    // A polygon hanging off the left edge, so the `ShapeRoi` intersection runs *and* the
    // result is an area non-rectangle — both halves at once.
    poly: function () {
        return new PolygonRoi(Java.to([-2, 8, 5], "int[]"),
                              Java.to([1, 2, 7], "int[]"), 3, Roi.POLYGON);
    },
    // A line: `isArea()` false, so no `rect` is computed and the duplicate is the whole
    // plane — but `run(String)`'s `:97-100` still shifts the calibration origin by the
    // line's bounds, because that test is on `roi!=null` and not on `roi.isArea()`.
    line: function () { return new Line(1, 1, 8, 6); },
    // **A rectangle cannot be zero-area, and this row is what says so.** `Roi(x,y,w,h)`
    // clamps `width` and `height` up to 1 in the constructor (`Roi.java:148-149`), so
    // `new Roi(5,5,0,0)` is a 1×1 selection and `cropRoi`'s `:680-681` null arm is
    // unreachable through it. Measured, because PyFiji's `Roi` is a dataclass that would
    // happily hold a zero — and its `contains` has a `width<=0` branch that ij1's own
    // constructor makes unreachable for a rectangle and a `Line` makes reachable.
    zero: function () { return new Roi(5, 5, 0, 0); },
    // A **horizontal line**: bounds are 7×0, so `cropRoi` returns **null** at `:680-681`.
    // `isArea()` is false, so `run(imp)` would have computed no rect either way — the two
    // reasons for "no crop" arrive at the same place from different tests, and only this
    // specimen separates them.
    hline: function () { return new Line(1, 1, 8, 1); },
    // A **collinear polygon**: bounds 7×0 like the line, but `isArea()` is **true** and the
    // type is not RECTANGLE. That is the one shape that reaches `run(String)`'s `:104-106`,
    // where a null from `cropRoi` makes the command **return without showing the duplicate
    // it has already built**. An image is duplicated, titled, propped — and dropped.
    flatpoly: function () {
        return new PolygonRoi(Java.to([1, 8, 4], "int[]"),
                              Java.to([3, 3, 3], "int[]"), 3, Roi.POLYGON);
    },
    // **The three boundary selections #94's mutation pass earned**, each sitting exactly on
    // one comparison. `rout` is far outside and `rpart` is well over the edge, so neither can
    // tell `>=` from `>` at `:51` nor `>` from `>=` at `:684`.
    //
    //   rfull  0,0,12,9  — exactly the image, so `:684`'s `bx+bw > w` is false by one and
    //                      `cropRoi` returns the selection **unclipped and still RECTANGLE**
    //   redge  12,1,5,5  — `x == width`, which `:51`'s `>=` calls outside
    //   rneg   -5,1,5,5  — `x + width == 0`, which `:51`'s `<= 0` calls outside
    rfull: function () { return new Roi(0, 0, 12, 9); },
    redge: function () { return new Roi(12, 1, 5, 5); },
    rneg: function () { return new Roi(-5, 1, 5, 5); }
};

var ROI_ORDER = ["-", "rin", "rpart", "rout", "oval", "poly", "line", "zero", "hline",
                 "flatpoly"];

// Not in `ROI_ORDER`, because each is a boundary of **one** comparison and the cross product
// would cost 51 rows for one cell each. `croproi` is where the `:684` boundary is adjudicated
// and `cmd` is where the `:51` one is — see both groups below.
var BOUNDARY_ROIS = ["rfull", "redge", "rneg"];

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
        // the same bit pattern — which is what numpy's `uint8` holds on the other side.
        r[i] = (i * 7) & 255;
        g[i] = (i * 61) & 255;
        b[i] = (i * 151) & 255;
    }
    return new IndexColorModel(8, 256, r, g, b);
}

// A slice label that satisfies all three of `crop`'s DICOM conditions at once (`:315`):
// over 250 characters, holding a newline, containing `0002,`.
function dicomLabel() {
    var s = "0002,0000 Group Length: 190\n0002,0001 File Meta Information Version\n";
    while (s.length < 300) s += "0008,0018 SOP Instance UID: 1.2.840.113619\n";
    return s;
}

// **Four labels, each one condition short** — what #94's mutation pass asked for. One
// specimen satisfying all three of `:315`'s conditions cannot show that *any* of them is
// load-bearing: a mutant that drops the length test, the newline test or the `0002,` test
// gives the same answer on `stdcm` as the original does. Each of these drops exactly one,
// and the fourth is the boundary inside the newline test (`find("\n") > 0`, not `>= 0`).
function dcmShort() {                       // has \n and 0002,, but 45 characters
    return "0002,0000 Group Length: 190\n0002,0001 Version\n";
}
function dcmNoNewline() {                   // over 250 and 0002,, but no newline
    var s = "0002,0000 Group Length: 190 ";
    while (s.length < 300) s += "0008,0018 SOP Instance UID: 1.2.840.113619 ";
    return s;
}
function dcmUntagged() {                    // over 250 with a newline, but no 0002,
    var s = "0008,0018 SOP Instance UID\n0008,0020 Study Date\n";
    while (s.length < 300) s += "0008,0018 SOP Instance UID: 1.2.840.113619\n";
    return s;
}
function dcmLeadingNewline() {              // all three, with the newline at index 0
    return "\n" + dicomLabel();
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
    if (s.dicomLabel)
        for (var di = 1; di <= s.d; di++)
            st.setSliceLabel(dicomLabel(), di);
    return st;
}

// **The order here is fixed and the survey copies it exactly**, because several of these
// steps read what an earlier one wrote: `setCalibration` copies and runs `setImage`,
// `setTypeToColor256` reads the processor, and the display range is a field on the
// processor that `invertLut`/`setColorModel` also touch.
function makeImage(name) {
    var s = SPECIMENS[name];
    var imp = new ImagePlus(s.title, makeStack(name));
    if (s.dims) imp.setDimensions(s.dims[0], s.dims[1], s.dims[2]);
    if (s.lut === "invert") imp.getProcessor().invertLut();
    if (s.lut === "color") imp.getProcessor().setColorModel(colourModel());
    if (s.cal) {
        // Installed through `setCalibration`, not by mutating the live object, because
        // `setCalibration` copies and runs `setImage` — the step that sets `bitDepth`.
        var cal = imp.getCalibration();
        if (s.cal.signed) cal.setSigned16BitCalibration();
        else cal.setFunction(s.cal.func,
                             s.cal.coeff === null ? null
                                 : Java.to(s.cal.coeff, "double[]"),
                             s.cal.unit, false);
        if (s.cal.origin) { cal.xOrigin = s.cal.origin[0]; cal.yOrigin = s.cal.origin[1]; }
        if (s.cal.pixel) { cal.pixelWidth = s.cal.pixel[0]; cal.pixelHeight = s.cal.pixel[1]; }
        if (s.cal.unitName) cal.setUnit(s.cal.unitName);
        imp.setCalibration(cal);
    }
    if (s.color256) imp.setTypeToColor256();
    if (s.range) imp.getProcessor().setMinAndMax(s.range[0], s.range[1]);
    if (s.props)
        for (var pi = 0; pi < s.props.length; pi++)
            imp.setProp(s.props[pi][0], s.props[pi][1]);
    if (s.info) imp.setProperty("Info", s.info);
    if (s.composite) {
        var ci = new CompositeImage(imp, CompositeImage[s.composite]);
        if (s.lut1) ci.setChannelLut(LUT.createLutFromColor(Color.cyan), 1);
        imp = ci;
    }
    // **Last**, because `new CompositeImage(imp, mode)` builds a second `ImagePlus` and the
    // position does not travel with the stack.
    if (s.slice) imp.setSlice(s.slice);
    return imp;
}

// An overlay of four ROIs with the three kinds of position ij1's `Roi` can carry — none, a
// flat stack index, and a (c,z,t) triple. They are **mutually exclusive** fields
// (`Roi.java:116-117`, `:2200-2230`): `setPosition(n)` zeroes c/z/t and `setPosition(c,z,t)`
// zeroes `position`. `Overlay.crop(int,int)` reads only the flat one and
// `crop(int,int,int,int,int,int)` reads only the triple, so an overlay with both kinds in it
// is the only specimen that can tell the two overloads apart.
function makeOverlay() {
    var ov = new Overlay();
    var a = new Roi(1, 1, 4, 3);         // no position at all — shows on every plane
    var b = new Roi(6, 4, 5, 4); b.setPosition(2);
    var c = new Roi(-2, 3, 5, 5); c.setPosition(1, 2, 1);
    var d = new Roi(9, 7, 6, 6); d.setPosition(4);
    ov.add(a); ov.add(b); ov.add(c); ov.add(d);
    return ov;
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
// in Nashorn converts through a JS double and a float NaN's payload need not survive that.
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
    if (st.getWidth() === 0 || st.getHeight() === 0) return "empty";
    return md5OfBytes(stackBytes(st).array());
}

function hex8(v) {
    var s = Integer.toHexString(v | 0);
    while (s.length < 8) s = "0" + s;
    return s;
}

// **A digest per slice**, not one over the whole stack, because every door here *selects*
// slices and a single digest cannot say which ones came through. `run(imp,2,3)` and
// `run(imp,1,2)` on a four-slice stack differ in exactly this column.
function sliceDigests(st) {
    if (st === null || st.size() === 0) return "-";
    if (st.getWidth() === 0 || st.getHeight() === 0) return "empty";
    var bits = st.getBitDepth();
    var n = st.getWidth() * st.getHeight();
    var per = bits == 8 ? 1 : bits == 16 ? 2 : 4;
    var out = [];
    for (var z = 1; z <= st.size(); z++) {
        var buf = ByteBuffer.allocate(n * per).order(ByteOrder.LITTLE_ENDIAN);
        var px = st.getPixels(z);
        if (bits == 8) buf.put(px);
        else if (bits == 16) buf.asShortBuffer().put(px);
        else if (bits == 32) buf.asFloatBuffer().put(px);
        else buf.asIntBuffer().put(px);
        out.push(md5OfBytes(buf.array()).substring(0, 8));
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
        // A DICOM-sized label is 300 characters and would be a column of its own, so a
        // label over 40 characters is recorded as its length plus a digest — enough to
        // say the same label came through and not enough to swamp the row.
        if (l === null) { out.push("~"); continue; }
        // `l` is kept as a **Java** String: `String(l)` in Nashorn gives a JS string, which
        // has no `getBytes`, and the digest below needs the bytes.
        if (l.length() > 40)
            out.push("len" + l.length() + ":"
                     + md5OfBytes(l.getBytes("UTF-8")).substring(0, 8));
        else out.push(String(l).replace(/[\r\n\t|]/g, " "));
    }
    return out.join("|");
}

// The front processor's `IndexColorModel` as 768 planar bytes, digested. A `ColorProcessor`
// has a `DirectColorModel` and so no palette at all, which is the `-` case.
//
// **A composite is read the same way here, unlike #92's reference, and on purpose**: what
// `crop`'s `:320-326` does is set the *output processor's* colour model, and the whole
// question is whether it is the channel LUT or null. Excluding composites would have hidden
// the only cell that answers it.
function paletteOf(imp) {
    var ip = imp.getProcessor();
    if (ip === null) return "-";
    var icm = ip.getColorModel();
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

// The density calibration and the spatial one, as four cells. `xOrigin`/`yOrigin` are the
// pair `:97-100` shifts and `:454-457` shifts again, so they are a column rather than a
// note; `pixelWidth`/`pixelHeight` and the unit say `setCalibration` carried the whole
// object and not only the function.
function calCells(c) {
    var coeff = c.getCoefficients();
    var cs = "-";
    if (coeff !== null) {
        var parts = [];
        for (var i = 0; i < coeff.length; i++) parts.push(js(coeff[i]));
        cs = parts.join(",");
    }
    return {calfunc: String(c.getFunction()), calcoeff: cs,
            calunit: c.getValueUnit() + "/" + c.getUnit(),
            calorigin: js(c.xOrigin) + "," + js(c.yOrigin)
                + "@" + js(c.pixelWidth) + "," + js(c.pixelHeight)};
}

// `getPropertiesAsArray()` flattens a `Hashtable`, so its *order* is bucket order and not
// insertion order — the divergence `file_saver._properties_as_array` already records. The
// cell is therefore **sorted**, which is the one place this reference deliberately measures
// less than ij1 does: what is under test here is which properties travel, not in what
// order, and an unsorted cell would fail for a reason no assertion is about.
function propsOf(imp) {
    var a = imp.getPropertiesAsArray();
    if (a === null) return "-";
    var pairs = [];
    // **The value is abbreviated the way `infoOf` abbreviates `Info`**, and for the same
    // reason: `crop` writes the current slice's label into a `Slice_Label` *property*
    // (`:318`), so a 300-character DICOM label can arrive here — which would swamp the row
    // and, before `row()` escaped its cells, broke the file (#94).
    for (var i = 0; i < a.length; i += 2)
        pairs.push(String(a[i]) + "=" + shortValue(a[i + 1]));
    pairs.sort();
    return pairs.join(";");
}

// `len<n>:<8 hex>` over 40 characters, which is `labelsOf`'s and `infoOf`'s rule — enough to
// say the same value came through and not enough to fill the row.
function shortValue(v) {
    if (v === null) return "~";
    if (v.length && v.length() > 40)
        return "len" + v.length() + ":" + md5OfBytes(v.getBytes("UTF-8")).substring(0, 8);
    return String(v).replace(/[\r\n\t]/g, "\\n");
}

function infoOf(imp) {
    var o = imp.getProperty("Info");
    if (o === null) return "-";
    if (!(o instanceof Java.type("java.lang.String"))) return "nonstring";
    if (o.length() > 40)
        return "len" + o.length() + ":" + md5OfBytes(o.getBytes("UTF-8")).substring(0, 8);
    return String(o).replace(/[\r\n\t]/g, "\\n");
}

function roiCell(roi) {
    if (roi === null) return "-";
    var b = roi.getBounds();
    return "t" + roi.getType() + " " + b.x + "," + b.y + " " + b.width + "x" + b.height;
}

// An overlay as one cell per ROI: type, bounds, and **both** kinds of position, because the
// two `Overlay.crop` overloads read different fields and a cell carrying one of them would
// be blind to the other.
function overlayCell(ov) {
    if (ov === null) return "-";
    if (ov.size() === 0) return "empty";
    var out = [];
    for (var i = 0; i < ov.size(); i++) {
        var r = ov.get(i), b = r.getBounds();
        out.push("t" + r.getType() + " " + b.x + "," + b.y + " " + b.width + "x" + b.height
                 + " p" + r.getPosition()
                 + " czt" + r.getCPosition() + "," + r.getZPosition() + ","
                 + r.getTPosition());
    }
    return out.join(" / ");
}

// Everything a duplicated `ImagePlus` is, as a row's cells.
function imageCells(imp) {
    if (imp === null) return {outcome: "NULL"};
    var o = {outcome: "OK"};
    o.title = imp.getTitle();
    o.type = String(imp.getType());
    o.bits = String(imp.getBitDepth());
    o.size = imp.getWidth() + "x" + imp.getHeight();
    o.dims = imp.getNChannels() + "/" + imp.getNSlices() + "/" + imp.getNFrames();
    o.stacksize = String(imp.getStackSize());
    o.hyper = imp.isHyperStack() ? "true" : "false";
    o.openhyper = imp.getOpenAsHyperStack() ? "true" : "false";
    o.composite = imp.isComposite() ? "true" : "false";
    o.mode = imp.isComposite() ? String(imp.getMode()) : "-";
    o.luts = channelLuts(imp);
    o.range = js(imp.getDisplayRangeMin()) + "/" + js(imp.getDisplayRangeMax());
    o.palette = paletteOf(imp);
    var st = imp.getStack();
    o.out_md5 = stackDigest(st);
    o.slices = sliceDigests(st);
    o.labels = labelsOf(st);
    o.props = propsOf(imp);
    o.info = infoOf(imp);
    o.outroi = roiCell(imp.getRoi());
    o.overlay = overlayCell(imp.getOverlay());
    o.position = imp.getC() + "," + imp.getZ() + "," + imp.getT()
        + "@" + imp.getCurrentSlice();
    o.changes = imp.changes ? "true" : "false";
    var c = calCells(imp.getCalibration());
    for (var k in c) o[k] = c[k];
    return o;
}

// ------------------------------------------------------------------ the table
var COLUMNS = ["group", "door", "specimen", "roi", "arg",
               "in_md5", "intype", "inrange", "indims", "inroi", "inpal",
               "outcome", "title", "type", "bits", "size", "dims", "stacksize",
               "hyper", "openhyper", "composite", "mode", "luts", "range", "palette",
               "calfunc", "calcoeff", "calunit", "calorigin",
               "out_md5", "slices", "labels", "props", "info",
               "outroi", "srcroi", "overlay", "position", "changes",
               "statics", "abort", "log", "error", "answer", "note"];

var rows = [];

// **Every cell is escaped here, not per column.** A tab or a newline in any cell adds a field
// or a row, and a `DictReader` then fills the shortfall with `None` — so the file stops being
// a table and the reader crashes three columns later, pointing at the wrong thing. #94 hit it
// through `props`: `crop` puts the current slice's *label* into a `Slice_Label` property, and
// four of its specimens carry a label with newlines in it. `infoOf` had been escaping its own
// column since the first draft, which is exactly the trap — one column's guard reads as the
// writer's.
function row(o) {
    var line = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = o[COLUMNS[i]];
        line.push(v === undefined || v === null ? "-"
                  : String(v).replace(/[\r\n]+/g, "\\n").replace(/\t/g, "\\t"));
    }
    rows.push(line.join("\t"));
}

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

// **The table is rewritten at every group boundary, not once at the end.** `measuring.md`
// §1's rule is that a writer which only flushes on `close()` loses the whole run to one
// throw; this subject sharpened it, because two of its stalls were not throws at all — one
// was `System.exit(0)` inside `IJ.getImage()` and one was an AWT deadlock. Neither would
// have left a byte behind, and both looked exactly like a run that stopped early.
//
// The cost is 13 rewrites of a small file. The gain is that a stalled launch is a *partial
// reference* naming the group it died in.
function step(s) {
    System.out.println(s);
    System.out.flush();
    if (rows.length > 0) write(OUT, [COLUMNS.join("\t")].concat(rows));
}

function mix(a, b) {
    var o = {};
    for (var k in a) o[k] = a[k];
    for (var k2 in b) o[k2] = b[k2];
    return o;
}

// One row that drives one duplication. `fn(imp)` returns the *output* image, or null; the
// **source** is read afterwards too, because half of what this command does happens to the
// image it was given (`deleteRoi`, `setRoi`, the calibration shift, `setSlice`).
//
// Anything the call throws becomes a `THREW` row carrying the exception's **class name and
// message** and not a Nashorn stack trace, which would name this script's absolute path
// (`measuring.md` §1 — a redaction leak arriving looking like a diagnostic).
function dupRow(group, door, name, roiName, arg, extra, fn) {
    var imp = makeImage(name);
    if (ROIS[roiName]) imp.setRoi(ROIS[roiName]());
    if (extra && extra.overlay) imp.setOverlay(makeOverlay());
    if (extra && extra.hideOverlay) { imp.setOverlay(makeOverlay()); imp.setHideOverlay(true); }
    if (extra && extra.changes) imp.changes = true;
    // **`extra` goes in the `note` cell, because it is recipe and nothing else records it.**
    // `group`/`specimen`/`roi`/`arg` name every other input a row has; an overlay was set by a
    // fifth argument no column mentioned, so the mirror built four ROI-less images and
    // disagreed on the `overlay` column for a reason the table could not express. #92's rule
    // wants recipe in the table, and a `{overlay: true}` two rows apart from an identical
    // `{hideOverlay: true}` is the case that makes the omission fatal rather than untidy.
    var note = [];
    if (extra) for (var ek in extra) note.push(ek + "=" + extra[ek]);
    var inMd5 = stackDigest(imp.getStack());
    // **The pre-call state, as three cells.** `in_md5` and `indims` are recipe — the
    // harness built them — but `inrange` is a *reading*: an 8-bit image answers a
    // hard-coded 0..255 while 16- and 32-bit derive theirs from the current slice's pixels,
    // and `:240-241` reads exactly this. #92's rule is recipe against reading, not input
    // against output, so `inrange` is diffed and the other two are joined on.
    var pre = {intype: String(imp.getType()),
               inrange: js(imp.getDisplayRangeMin()) + "/" + js(imp.getDisplayRangeMax()),
               indims: imp.getNChannels() + "/" + imp.getNSlices() + "/" + imp.getNFrames()
                   + "@" + imp.getCurrentSlice(),
               // **The selection as ij1 built it, which is a reading and not a recipe.**
               // `Roi(x,y,w,h)` clamps width and height up to 1 (`Roi.java:148-149`) and
               // `Line`/`PolygonRoi` compute their own bounds, so what the constructor made
               // is not what the case asked for — and PyFiji has one `Roi` dataclass with no
               // constructor arithmetic at all. Without this column the two sides would
               // build different selections and every downstream cell would disagree for a
               // reason no column named. #92's rule: recipe against reading.
               inroi: roiCell(imp.getRoi()),
               // **The input's own front palette, for the reason `inrange` is here.**
               // `run(imp)` builds its output stack out of the input's front colour
               // model (`:258`), so a disagreement in the `palette` column has two
               // possible homes and without this cell there is no telling which. It
               // answered that on the first run: `cmp8` is COLOR mode with cyan in
               // `luts[0]` and its front palette is the **grey ramp**, because the line
               // that follows the channel lives in `CompositeImage.updateImage` and
               // nothing has drawn.
               inpal: paletteOf(imp)};
    clearLog();
    drainError();
    clearAbort();
    clearBatchImages();
    setStatics(false, false, false);
    if (extra && extra.statics) setStatics(extra.statics[0], extra.statics[1],
                                          extra.statics[2]);
    var cells;
    try {
        var out = fn(imp);
        cells = imageCells(out);
    } catch (e) {
        var cn = e.getClass ? String(e.getClass().getName()) : String(e);
        var m = e.getMessage ? e.getMessage() : null;
        cells = {outcome: "THREW",
                 answer: cn + (m === null ? "" : ": " + String(m))};
    }
    // The source, after. `srcroi` is the whole point of the `impdup` group: `duplicate()`
    // deletes the selection and puts it back (`ImagePlus.java:2522-2526`) and `crop()` does
    // not, so a wrapper that forgot the bracket would be invisible in every other column.
    var srcCal = imp.getCalibration();
    var src = roiCell(imp.getRoi()) + " cal" + js(srcCal.xOrigin) + ","
        + js(srcCal.yOrigin) + " s" + imp.getCurrentSlice();
    row(mix(mix({group: group, door: door, specimen: name, roi: roiName,
                 in_md5: inMd5, arg: arg === undefined ? "-" : arg}, pre),
            mix(cells, {srcroi: src, statics: readStatics(), abort: readAbort(),
                        log: readLog(), error: readError(),
                        note: note.length === 0 ? "-" : note.join(" ")})));
}

// ------------------------------------------------------------------ group: dup
// `new Duplicator().run(imp)` — the door `imp.duplicate()` goes through, and the one
// smFRETanalyzer reaches eleven times. `:231-232` diverts a single-slice image straight to
// `crop`, so the `dup` and `crop` rows for a `SINGLE` specimen should agree in every column
// **except** the ones the wrapper adds — which is an assertion the suite makes rather than a
// remark.
windowless: {
if (INTERACTIVE) break windowless;
step("group dup");
for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
    (function (name) {
        dupRow("dup", "Duplicator.run(imp)", name, "-", "-", null, function (imp) {
            return new Duplicator()["run(ij.ImagePlus)"](imp);
        });
    })(SPECIMEN_ORDER[i]);
}
// Every selection, over one single-plane and three stack specimens — the cross product that
// separates `cropRoi`'s five outcomes from the four doors' handling of them.
var ROI_SPECIMENS = ["g8cal", "st8", "cmp1", "hyp8"];
for (var i = 0; i < ROI_SPECIMENS.length; i++) {
    for (var j = 1; j < ROI_ORDER.length; j++) {
        (function (name, roiName) {
            dupRow("dup", "Duplicator.run(imp)", name, roiName, "-", null, function (imp) {
                return new Duplicator()["run(ij.ImagePlus)"](imp);
            });
        })(ROI_SPECIMENS[i], ROI_ORDER[j]);
    }
}
// An overlay, and the same overlay with `hideOverlay` set — `:280` is
// `overlay!=null && !imp.getHideOverlay()`, so hiding an overlay stops it being copied at
// all. Two rows that differ in a boolean nothing else in the row can see.
dupRow("dup", "Duplicator.run(imp)", "st8", "-", "-", {overlay: true}, function (imp) {
    return new Duplicator()["run(ij.ImagePlus)"](imp);
});
dupRow("dup", "Duplicator.run(imp)", "st8", "-", "-", {hideOverlay: true}, function (imp) {
    return new Duplicator()["run(ij.ImagePlus)"](imp);
});
dupRow("dup", "Duplicator.run(imp)", "st8", "rpart", "-", {overlay: true}, function (imp) {
    return new Duplicator()["run(ij.ImagePlus)"](imp);
});

// ------------------------------------------------------------------ group: crop
// `new Duplicator().crop(imp)` — the door `imp.crop()` goes through, and the one
// `smFRETAnalyzer` reaches twice when it splits a frame into two channels.
step("group crop");
for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
    (function (name) {
        dupRow("crop", "Duplicator.crop(imp)", name, "-", "-", null, function (imp) {
            return new Duplicator().crop(imp);
        });
    })(SPECIMEN_ORDER[i]);
}
for (var i = 0; i < ROI_SPECIMENS.length; i++) {
    for (var j = 1; j < ROI_ORDER.length; j++) {
        (function (name, roiName) {
            dupRow("crop", "Duplicator.crop(imp)", name, roiName, "-", null,
                   function (imp) { return new Duplicator().crop(imp); });
        })(ROI_SPECIMENS[i], ROI_ORDER[j]);
    }
}
// **The four one-condition-short labels** (`:315`), which decide between `Slice_Label` and
// `Info` and nothing else — so the `labels`, `props` and `info` cells are the whole of what
// these rows say, and `stdcm` above is the case where all three conditions hold.
for (var i = 0; i < LABEL_SPECIMENS.length; i++) {
    (function (name) {
        dupRow("crop", "Duplicator.crop(imp)", name, "-", "-", null,
               function (imp) { return new Duplicator().crop(imp); });
    })(LABEL_SPECIMENS[i]);
}
// `crop`'s overlay handling is **three** nested decisions where `run(imp)`'s is one
// (`:332-345`): the rectangle crop, then a slice crop for a stack, then a *hyperstack* crop
// by (c,z,t) rather than by slice. All three on one specimen each.
dupRow("crop", "Duplicator.crop(imp)", "st8", "rin", "-", {overlay: true}, function (imp) {
    return new Duplicator().crop(imp);
});
dupRow("crop", "Duplicator.crop(imp)", "hyp8", "rin", "-", {overlay: true},
       function (imp) { return new Duplicator().crop(imp); });
dupRow("crop", "Duplicator.crop(imp)", "g8", "rin", "-", {overlay: true}, function (imp) {
    return new Duplicator().crop(imp);
});

// ------------------------------------------------------------------ group: range
// `new Duplicator().run(imp, first, last)`. **No `cropRoi` here** — this is the one door
// that reads `roi.getBounds()` directly (`:352-354`), so a selection hanging off the edge
// reaches `ip.setRoi(rect)` unclipped and `ImageProcessor.setRoi` does the intersecting
// instead (`:855-866`). Same outcome by a different route, and the route matters because
// `setRoi` answers a 0×0 ROI where `cropRoi` throws.
step("group range");
var RANGE_CASES = [
    ["st8", 1, 4], ["st8", 2, 3], ["st8", 1, 1], ["st8", 4, 4],
    ["st16", 2, 3], ["strgb", 1, 2],
    // The t-series fork at `:382-386`: the same arguments give (1,1,n) here and (1,n,1) on
    // `st8`, decided by `getNFrames()==getStackSize()` on the input.
    ["tser", 1, 4], ["tser", 2, 3],
    ["hyp8", 2, 5], ["cmp8", 1, 3], ["cmp1", 1, 2], ["stdcm", 1, 2]
];
for (var i = 0; i < RANGE_CASES.length; i++) {
    (function (c) {
        dupRow("range", "Duplicator.run(imp,first,last)", c[0], "-", c[1] + "-" + c[2],
               null, function (imp) {
            return new Duplicator()["run(ij.ImagePlus,int,int)"](imp, c[1], c[2]);
        });
    })(RANGE_CASES[i]);
}
for (var j = 1; j < ROI_ORDER.length; j++) {
    (function (roiName) {
        dupRow("range", "Duplicator.run(imp,first,last)", "st8", roiName, "2-3", null,
               function (imp) {
            return new Duplicator()["run(ij.ImagePlus,int,int)"](imp, 2, 3);
        });
    })(ROI_ORDER[j]);
}
dupRow("range", "Duplicator.run(imp,first,last)", "st8", "-", "2-3", {overlay: true},
       function (imp) {
    return new Duplicator()["run(ij.ImagePlus,int,int)"](imp, 2, 3);
});

// ------------------------------------------------------------------ group: hyper
// `new Duplicator().run(imp, firstC, lastC, firstZ, lastZ, firstT, lastT)` — the door
// `run(String)` takes for every hyperstack and every composite, and the one `crop` diverts
// to for a COMPOSITE-mode image whose channels are its whole stack.
step("group hyper");
var HYPER_CASES = [
    ["hyp8", [1, 1, 1, 3, 1, 2]], ["hyp8", [1, 1, 2, 3, 1, 1]], ["hyp8", [1, 1, 2, 2, 2, 2]],
    ["cmp8", [1, 2, 1, 2, 1, 1]], ["cmp8", [1, 1, 1, 2, 1, 1]], ["cmp8", [2, 2, 2, 2, 1, 1]],
    ["cmpgs", [1, 2, 1, 2, 1, 1]], ["cmpgs", [1, 1, 1, 1, 1, 1]],
    ["cmp1", [1, 3, 1, 1, 1, 1]], ["cmp1", [2, 2, 1, 1, 1, 1]],
    // A plain stack through the hyperstack door: `getStackIndex(c,z,t)` clamps rather than
    // raising (`ImagePlus.java:1916-1924`), so this is legal and gives a 1-channel result.
    ["st8", [1, 1, 1, 4, 1, 1]], ["st8", [1, 1, 2, 3, 1, 1]],
    ["g8", [1, 1, 1, 1, 1, 1]],
    // A calibrated hyperstack, so `:454-456`'s origin shift has a non-zero origin to shift.
    // The no-selection row is the control: the guard is
    // `roi!=null && (xOrigin!=0||yOrigin!=0)` and only one of its two conjuncts had ever been
    // false in the same row.
    ["hypcal", [1, 1, 1, 3, 1, 2]]
];
for (var i = 0; i < HYPER_CASES.length; i++) {
    (function (c) {
        var a = c[1];
        dupRow("hyper", "Duplicator.run(imp,c,z,t)", c[0], "-", a.join(","), null,
               function (imp) {
            return new Duplicator()["run(ij.ImagePlus,int,int,int,int,int,int)"](
                imp, a[0], a[1], a[2], a[3], a[4], a[5]);
        });
    })(HYPER_CASES[i]);
}
for (var j = 1; j < ROI_ORDER.length; j++) {
    (function (roiName) {
        dupRow("hyper", "Duplicator.run(imp,c,z,t)", "cmp8", roiName, "1,2,1,2,1,1", null,
               function (imp) {
            return new Duplicator()["run(ij.ImagePlus,int,int,int,int,int,int)"](
                imp, 1, 2, 1, 2, 1, 1);
        });
    })(ROI_ORDER[j]);
}
// The calibrated hyperstack **with** a selection, which is the other half of `:454-456`'s
// guard. `rin` because the shift is by `roi.getBounds()` and an inside rectangle's bounds are
// the ones the arithmetic can be read off.
dupRow("hyper", "Duplicator.run(imp,c,z,t)", "hypcal", "rin", "1,1,1,3,1,2", null,
       function (imp) {
    return new Duplicator()["run(ij.ImagePlus,int,int,int,int,int,int)"](
        imp, 1, 1, 1, 3, 1, 2);
});
// The overlay's third `crop` overload, and its `:464` guard — the (c,z,t) crop is skipped
// entirely when the range is the **whole** volume, so an overlay survives a full-volume
// duplicate with its positions untouched and a partial one has them renumbered.
dupRow("hyper", "Duplicator.run(imp,c,z,t)", "hyp8", "-", "1,1,1,3,1,2", {overlay: true},
       function (imp) {
    return new Duplicator()["run(ij.ImagePlus,int,int,int,int,int,int)"](
        imp, 1, 1, 1, 3, 1, 2);
});
dupRow("hyper", "Duplicator.run(imp,c,z,t)", "hyp8", "-", "1,1,2,3,1,1", {overlay: true},
       function (imp) {
    return new Duplicator()["run(ij.ImagePlus,int,int,int,int,int,int)"](
        imp, 1, 1, 2, 3, 1, 1);
});

// ------------------------------------------------------------------ group: impdup
// `ImagePlus.duplicate()` — eleven of smFRETanalyzer's thirteen sites. It is three lines
// over `run(imp)` and every one of them is observable: the selection is **deleted** before
// the duplicate and **put back** afterwards, so the output never carries it and the source
// still does (`ImagePlus.java:2521-2527`).
step("group impdup");
for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
    (function (name) {
        dupRow("impdup", "ImagePlus.duplicate", name, "-", "-", null, function (imp) {
            return imp.duplicate();
        });
    })(SPECIMEN_ORDER[i]);
}
for (var i = 0; i < ROI_SPECIMENS.length; i++) {
    for (var j = 1; j < ROI_ORDER.length; j++) {
        (function (name, roiName) {
            dupRow("impdup", "ImagePlus.duplicate", name, roiName, "-", null,
                   function (imp) { return imp.duplicate(); });
        })(ROI_SPECIMENS[i], ROI_ORDER[j]);
    }
}

// ------------------------------------------------------------------ group: impcrop
// `ImagePlus.crop()` and `ImagePlus.crop(String)`. The no-argument form is one line
// (`:2549`); the string form is a **five-way parse** (`:2560-2585`) whose default — a null
// or a string containing `stack` — is `run(imp)` and not `crop(imp)`, so the two methods
// with the same name reach different doors.
step("group impcrop");
var CROP_OPTIONS = ["()", "null", "stack", "whole-slice", "slice", "2-3", "3-2", "bogus",
                    "9-99"];
for (var i = 0; i < SPECIMEN_ORDER.length; i++) {
    for (var k = 0; k < CROP_OPTIONS.length; k++) {
        (function (name, opt) {
            dupRow("impcrop", "ImagePlus.crop", name, "-", opt, null, function (imp) {
                if (opt === "()") return imp["crop()"]();
                return imp["crop(java.lang.String)"](opt === "null" ? null : opt);
            });
        })(SPECIMEN_ORDER[i], CROP_OPTIONS[k]);
    }
}
// `whole-slice` is the one option that **mutates the source and restores it** by writing
// the private `roi` field directly (`:2566-2572`), bypassing `deleteRoi`. With a selection
// it is the only way to get an uncropped single slice.
for (var j = 1; j < ROI_ORDER.length; j++) {
    (function (roiName) {
        dupRow("impcrop", "ImagePlus.crop", "st8", roiName, "whole-slice", null,
               function (imp) { return imp["crop(java.lang.String)"]("whole-slice"); });
        dupRow("impcrop", "ImagePlus.crop", "st8", roiName, "()", null,
               function (imp) { return imp["crop()"](); });
    })(ROI_ORDER[j]);
}

// ------------------------------------------------------------------ group: croproi
// `cropRoi(ImagePlus, Roi)`, package-private (`:674-692`) — the funnel three of the four
// doors go through, and the one that decides between a crop, a null and a throw.
//
// **#90's rule**: `Method.invoke` takes `Object...` and Nashorn spreads a Java array across
// it, so the two arguments go in a hand-built `Object[2]`.
step("group croproi");
var CROP_ROI_METHOD = Duplicator.class.getDeclaredMethod(
    "cropRoi", ImagePlus.class, Roi.class);
CROP_ROI_METHOD.setAccessible(true);

function callCropRoi(imp, roi) {
    var args = new ObjectArray(2);
    args[0] = imp;
    args[1] = roi;
    return CROP_ROI_METHOD.invoke(new Duplicator(), args);
}

var CROPROI_ROIS = ROI_ORDER.concat(BOUNDARY_ROIS);
for (var j = 0; j < CROPROI_ROIS.length; j++) {
    (function (roiName) {
        var imp = makeImage("g8");
        var roi = ROIS[roiName] ? ROIS[roiName]() : null;
        clearLog(); drainError(); clearAbort();
        var answer;
        try {
            var out = callCropRoi(imp, roi);
            answer = out === null ? "null" : roiCell(out) + " area"
                + (out.isArea() ? "T" : "F");
        } catch (e) {
            // Reflection wraps the target's throw, so the *cause* is what the row is about.
            var t = e.getCause ? e.getCause() : null;
            var ex = t === null ? e : t;
            var cn = ex.getClass ? String(ex.getClass().getName()) : String(ex);
            var m = ex.getMessage ? ex.getMessage() : null;
            answer = "THREW " + cn + (m === null ? "" : ": " + String(m));
        }
        row({group: "croproi", door: "Duplicator.cropRoi", specimen: "g8", roi: roiName,
             arg: "-", inroi: roiCell(roi), outcome: "OK", answer: answer,
             log: readLog(), error: readError(), abort: readAbort()});
    })(CROPROI_ROIS[j]);
}
// The `imp==null` arm at `:677-678`, which returns the ROI **unclipped** — so a caller with
// no image gets back whatever it passed, off the edge and all.
(function () {
    var answer;
    try {
        var out = callCropRoi(null, new Roi(-3, -2, 6, 5));
        answer = out === null ? "null" : roiCell(out);
    } catch (e) { answer = "THREW"; }
    // The ambient three, as the loop above reads them (`:1164`). A first draft omitted them
    // on this one arm — so the row recorded `-` where its nine siblings recorded `false`, and
    // the survey could not tell "the instrument did not look" from "nothing happened". Three
    // columns on one row, and it is the only row of the whole table where the two tables'
    // shapes disagreed.
    row({group: "croproi", door: "Duplicator.cropRoi", specimen: "-", roi: "rpart",
         arg: "imp=null", outcome: "OK", answer: answer,
         log: readLog(), error: readError(), abort: readAbort()});
})();

// ------------------------------------------------------------------ group: ovl
// `Overlay.crop`'s three overloads (`Overlay.java:223-289`). One takes a `Rectangle` and
// returns a **new** overlay; the other two **mutate in place** and return void, one reading
// the flat `position` field and the other the (c,z,t) triple. The specimen carries both
// kinds of position for exactly that reason.
step("group ovl");
var OVL_CASES = [
    ["crop(Rectangle)", "null", function (ov) { return ov.crop(null); }],
    ["crop(Rectangle)", "0,0,12,9", function (ov) {
        return ov.crop(new Rectangle(0, 0, 12, 9)); }],
    ["crop(Rectangle)", "2,1,6x5", function (ov) {
        return ov.crop(new Rectangle(2, 1, 6, 5)); }],
    // A negative origin, which is the `dx = bounds.x>0?bounds.x:0` clamp at `:235-236`: a
    // selection hanging off the top-left translates the survivors by **zero**, not by the
    // negative offset.
    ["crop(Rectangle)", "-3,-2,6x5", function (ov) {
        return ov.crop(new Rectangle(-3, -2, 6, 5)); }],
    // Zero width, which `:230-231` bumps to 1 **on the ROI** and not on the bounds — so a
    // zero-width bounds intersects nothing and a zero-width *ROI* still can.
    ["crop(Rectangle)", "1,1,0x0", function (ov) {
        return ov.crop(new Rectangle(1, 1, 0, 0)); }],
    ["crop(int,int)", "2-3", function (ov) { ov.crop(2, 3); return ov; }],
    ["crop(int,int)", "1-1", function (ov) { ov.crop(1, 1); return ov; }],
    ["crop(int,int)", "3-4", function (ov) { ov.crop(3, 4); return ov; }],
    ["crop(c,z,t)", "1,1,1,3,1,2", function (ov) { ov.crop(1, 1, 1, 3, 1, 2); return ov; }],
    ["crop(c,z,t)", "1,1,2,3,1,1", function (ov) { ov.crop(1, 1, 2, 3, 1, 1); return ov; }],
    ["crop(c,z,t)", "1,2,1,2,1,1", function (ov) { ov.crop(1, 2, 1, 2, 1, 1); return ov; }],
    ["crop(c,z,t)", "2,2,2,2,2,2", function (ov) { ov.crop(2, 2, 2, 2, 2, 2); return ov; }]
];
for (var i = 0; i < OVL_CASES.length; i++) {
    (function (c) {
        var ov = makeOverlay();
        var before = overlayCell(ov);
        var out;
        try {
            out = c[2](ov);
        } catch (e) {
            var cn = e.getClass ? String(e.getClass().getName()) : String(e);
            row({group: "ovl", door: c[0], specimen: "-", roi: "-", arg: c[1],
                 outcome: "THREW", answer: cn, note: before});
            return;
        }
        row({group: "ovl", door: c[0], specimen: "-", roi: "-", arg: c[1], outcome: "OK",
             overlay: overlayCell(out), answer: "n" + (out === null ? 0 : out.size()),
             note: before});
    })(OVL_CASES[i]);
}

// ------------------------------------------------------------------ group: procrop
// `ImageProcessor.setRoi(Rectangle)` then `crop()`, on all four processor classes. Two
// things are under test and only one of them is the pixels.
//
// **`createProcessor` propagates the display range on three of the four and not on the
// fourth** — `ShortProcessor` and `FloatProcessor` unconditionally
// (`ShortProcessor.java:185`, `FloatProcessor.java:238`), `ByteProcessor` **only when
// `baseCM!=null`** (`ByteProcessor.java:139-140`, which means an inverting or indexed LUT
// has been installed), and `ColorProcessor` not at all (`:98-102`). So a cropped 8-bit
// image's range depends on whether it had a colour model, which nothing in `Duplicator`
// mentions.
//
// **And `setRoi` intersects rather than refusing** (`:855-866`), answering 0×0 for a
// rectangle wholly outside — which is the difference between `run(imp,first,last)` and the
// two doors that go through `cropRoi`.
step("group procrop");
var PROC_RECTS = ["null", "0,0,4,3", "1,1,2,2", "-1,-1,3,3", "3,2,4,4", "9,9,2,2",
                  "1,1,0,0"];
var PROC_MAKERS = [
    ["ByteProcessor", false, function () {
        return new ByteProcessor(4, 3, Java.to([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 200, 255],
                                               "byte[]"), null); }],
    ["ByteProcessor+cm", true, function () {
        var ip = new ByteProcessor(4, 3, Java.to([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 200, 255],
                                                "byte[]"), null);
        ip.invertLut();
        return ip; }],
    ["ShortProcessor", false, function () {
        return new ShortProcessor(4, 3, Java.to([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20000,
                                                 65535], "short[]"), null); }],
    ["FloatProcessor", false, function () {
        return new FloatProcessor(4, 3, Java.to([1.5, 2, 3, 4, 5, 6, 7, 8, 9, 10, -20.25,
                                                 300], "float[]"), null); }],
    ["ColorProcessor", false, function () {
        return new ColorProcessor(4, 3, Java.to([0x010203, 0x040506, 0x070809, 0x0a0b0c,
                                                 0x0d0e0f, 0x101112, 0x131415, 0x161718,
                                                 0x191a1b, 0x1c1d1e, 0xff8040, 0xffffff],
                                                "int[]")); }]
];
for (var i = 0; i < PROC_MAKERS.length; i++) {
    for (var k = 0; k < PROC_RECTS.length; k++) {
        (function (maker, rectStr) {
            var ip = maker[2]();
            ip.setMinAndMax(3, 40);
            var rect = null;
            if (rectStr !== "null") {
                var p = rectStr.split(",");
                rect = new Rectangle(p[0] | 0, p[1] | 0, p[2] | 0, p[3] | 0);
            }
            var answer, dig = "-";
            try {
                // **Named overload, because `setRoi(null)` is ambiguous under Nashorn.**
                // `ImageProcessor` has `setRoi(Roi)` and `setRoi(Rectangle)`, and a JS `null`
                // fits both — so the plain call threw `NoSuchMethodException: Can't
                // unambiguously select…` on three rows and recorded that as if it were ij1's
                // answer. It is the harness's answer. `resetRoi()` is what the Rectangle
                // overload does with a null (`ImageProcessor.java:845-846`), and it is the arm
                // `ImagePlus.getProcessor` takes for a non-area selection, so it is the one
                // worth measuring.
                ip["setRoi(java.awt.Rectangle)"](rect);
                var ip2 = ip.crop();
                answer = ip2.getWidth() + "x" + ip2.getHeight()
                    + " range" + js(ip2.getMin()) + "/" + js(ip2.getMax())
                    + " cm" + (ip2.getColorModel() === null ? "-"
                               : (ip2.getColorModel() instanceof IndexColorModel
                                  ? "index" : "direct"))
                    + " inv" + (ip2.isInvertedLut() ? "T" : "F");
                if (ip2.getWidth() > 0 && ip2.getHeight() > 0) {
                    var st = new ImageStack(ip2.getWidth(), ip2.getHeight());
                    st.addSlice("s", ip2);
                    dig = stackDigest(st);
                }
            } catch (e) {
                var cn = e.getClass ? String(e.getClass().getName()) : String(e);
                var m = e.getMessage ? e.getMessage() : null;
                answer = "THREW " + cn + (m === null ? "" : ": " + String(m));
            }
            row({group: "procrop", door: maker[0], specimen: "-", roi: "-", arg: rectStr,
                 outcome: "OK", answer: answer, out_md5: dig,
                 note: "roi" + ip.getRoi().x + "," + ip.getRoi().y + " "
                     + ip.getRoi().width + "x" + ip.getRoi().height});
        })(PROC_MAKERS[i], PROC_RECTS[k]);
    }
}

// ------------------------------------------------------------------ group: title
// `WindowManager.getUniqueName(imp, title)` (`WindowManager.java:361-382`) and
// `Duplicator.getNewTitle()` (`:537-552`), which is package-private and called by
// reflection.
//
// `getUniqueName` is the **first** thing `run(String)` does with the title (`:58`), and it
// is not a simple suffix: it strips an extension of under six characters, strips a
// trailing `-<digit>` **only if the image already claims a unique name** (`:372-373`, the
// `UniqueName` property `:102` sets), and then counts up from 1 against the open windows.
// With no windows open `isDuplicateName` is always false, so the answer is always `-1` —
// which makes the *stripping* the whole of what these rows measure.
step("group title");
var TITLE_CASES = [
    ["plain", null], ["plain.tif", null], ["plain.tiff", null],
    ["a.verylongextension", null], ["trailing.", null],
    ["stack-1", null], ["stack-1", "unique"], ["stack-12", "unique"],
    ["stack-123", "unique"], ["stack-0", "unique"], ["stack-x", "unique"],
    ["stack-1.tif", "unique"], ["-1", "unique"], ["", null]
];
for (var i = 0; i < TITLE_CASES.length; i++) {
    (function (c) {
        var imp = makeImage("g8");
        imp.setTitle(c[0]);
        if (c[1] === "unique") imp.setProp("UniqueName", "true");
        row({group: "title", door: "WindowManager.getUniqueName", specimen: "g8",
             roi: "-", arg: c[0] + (c[1] === null ? "" : " [unique]"), outcome: "OK",
             answer: String(WindowManager.getUniqueName(imp, c[0]))});
    })(TITLE_CASES[i]);
}

// `getNewTitle()` returns null when `titleChanged`, the slice label when a stack is not
// being duplicated whole, and `defaultTitle` otherwise. Four private fields decide it and
// all four are set by reflection, which is the only way to reach the three states a click
// produces without a click.
var NEWTITLE_FIELDS = {};
["imp", "defaultTitle", "duplicateStack", "legacyMacro", "titleChanged", "stackCheckbox",
 "sliceLabel"].forEach(function (n) {
    var f = Duplicator.class.getDeclaredField(n);
    f.setAccessible(true);
    NEWTITLE_FIELDS[n] = f;
});
var GET_NEW_TITLE = Duplicator.class.getDeclaredMethod("getNewTitle");
GET_NEW_TITLE.setAccessible(true);

// `getShortSliceLabel` is what `getNewTitle` reads, not `getSliceLabel` — it truncates at
// the first newline, drops a trailing extension of under six characters and returns null
// over 60 characters (`ImageStack.java:352-366`). So the *title* a click offers is a
// different string from the label the stack holds, and `stdcm` is the specimen where that
// is 300 characters against null.
var NEWTITLE_CASES = [
    ["st8", false, false, false, "a plain stack, not duplicating: the slice label"],
    ["st8", true, false, false, "duplicating the stack: defaultTitle"],
    ["st8", false, true, false, "a legacy macro: defaultTitle"],
    ["st8", false, false, true, "titleChanged: null"],
    ["g8", false, false, false, "single image: defaultTitle"],
    ["stdcm", false, false, false, "a 300-char DICOM label: getShortSliceLabel"],
    ["hyp8", false, false, false, "a hyperstack on slice 3"]
];
for (var i = 0; i < NEWTITLE_CASES.length; i++) {
    (function (c) {
        var d = new Duplicator();
        var imp = makeImage(c[0]);
        NEWTITLE_FIELDS.imp.set(d, imp);
        NEWTITLE_FIELDS.defaultTitle.set(d, "DEFAULT-1");
        NEWTITLE_FIELDS.duplicateStack.set(d, c[1]);
        NEWTITLE_FIELDS.legacyMacro.set(d, c[2]);
        NEWTITLE_FIELDS.titleChanged.set(d, c[3]);
        var t = GET_NEW_TITLE.invoke(d, new ObjectArray(0));
        row({group: "title", door: "Duplicator.getNewTitle", specimen: c[0], roi: "-",
             arg: "dup" + (c[1] ? "T" : "F") + " legacy" + (c[2] ? "T" : "F")
                 + " changed" + (c[3] ? "T" : "F"),
             outcome: "OK",
             answer: t === null ? "null" : String(t),
             note: c[4] + "; sliceLabel="
                 + (NEWTITLE_FIELDS.sliceLabel.get(d) === null ? "null"
                    : String(NEWTITLE_FIELDS.sliceLabel.get(d)))});
    })(NEWTITLE_CASES[i]);
}

// ------------------------------------------------------------------ group: listen
// `measuring.md` §5 — drive the listener when the input cannot be faked. A `TextEvent`
// needs no keyboard and an `ItemEvent` no mouse, so both of `Duplicator`'s listener methods
// (`:698-716`) run against **real** widgets from a real `GenericDialog`.
//
// The pair is a two-way binding and neither half is obvious from one side: typing in the
// title field sets `titleChanged` **only if** the text differs from what `getNewTitle`
// would offer, typing in the *range* field ticks the stack checkbox, and ticking the
// checkbox rewrites the title back. So a transcription that wired one direction would leave
// a dialog that looks right until you type in it.
step("group listen");
var LISTEN_FIELDS = {};
["titleField", "rangeField", "gd"].forEach(function (n) {
    var f = Duplicator.class.getDeclaredField(n);
    f.setAccessible(true);
    LISTEN_FIELDS[n] = f;
});

// A dialog with the two string fields and the checkbox `showDialog` builds for a stack
// (`:484-499`), assembled here rather than by calling `showDialog` — which would show it.
function listenerRig(name, typed, checkboxState) {
    var d = new Duplicator();
    var imp = makeImage(name);
    var stackSize = imp.getStackSize();
    var gd = new GenericDialog("Duplicate...");
    gd.addStringField("Title: ", "DEFAULT-1", 15);
    gd.addCheckbox("Duplicate stack", checkboxState);
    gd.addStringField("Range:", "1-" + stackSize);
    var cbs = gd.getCheckboxes();
    var sfs = gd.getStringFields();
    NEWTITLE_FIELDS.imp.set(d, imp);
    NEWTITLE_FIELDS.defaultTitle.set(d, "DEFAULT-1");
    NEWTITLE_FIELDS.duplicateStack.set(d, checkboxState);
    NEWTITLE_FIELDS.legacyMacro.set(d, false);
    NEWTITLE_FIELDS.titleChanged.set(d, false);
    NEWTITLE_FIELDS.stackCheckbox.set(d, cbs.elementAt(0));
    LISTEN_FIELDS.titleField.set(d, sfs.elementAt(0));
    LISTEN_FIELDS.rangeField.set(d, sfs.elementAt(1));
    LISTEN_FIELDS.gd.set(d, gd);
    if (typed !== null) sfs.elementAt(0).setText(typed);
    return {d: d, gd: gd, cb: cbs.elementAt(0), title: sfs.elementAt(0),
            range: sfs.elementAt(1)};
}

var LISTEN_CASES = [
    // The title field, holding what `getNewTitle` would offer — so `titleChanged` stays
    // false and a later checkbox tick can still rewrite it.
    ["st8", "title", "two", false],
    // The title field, holding something else — `titleChanged` latches true and never
    // clears, which is what makes `getNewTitle` answer null for the rest of the dialog.
    ["st8", "title", "mine", false],
    // The *range* field. `textValueChanged`'s `else` is `stackCheckbox.setState(true)`
    // (`:704`) — typing a range ticks the box, which is a side effect no label mentions.
    ["st8", "range", "two", false],
    // The checkbox, ticked: `itemStateChanged` reads its state into `duplicateStack` and
    // then rewrites the title from `getNewTitle` (`:707-715`).
    ["st8", "item", "two", true],
    ["st8", "item", "mine", true],
    ["st8", "item", "two", false],
    ["g8", "item", "two", false]
];
for (var i = 0; i < LISTEN_CASES.length; i++) {
    (function (c) {
        var rig = listenerRig(c[0], c[2], c[3]);
        var before = "title=" + rig.title.getText() + " cb"
            + (rig.cb.getState() ? "T" : "F");
        try {
            if (c[1] === "title")
                rig.d.textValueChanged(new TextEvent(rig.title,
                                                     TextEvent.TEXT_VALUE_CHANGED));
            else if (c[1] === "range")
                rig.d.textValueChanged(new TextEvent(rig.range,
                                                     TextEvent.TEXT_VALUE_CHANGED));
            else
                rig.d.itemStateChanged(new ItemEvent(rig.cb, ItemEvent.ITEM_STATE_CHANGED,
                                                     rig.cb, c[3] ? ItemEvent.SELECTED
                                                         : ItemEvent.DESELECTED));
            row({group: "listen", door: "Duplicator." + c[1], specimen: c[0], roi: "-",
                 arg: c[1] + " typed=" + c[2] + " cb" + (c[3] ? "T" : "F"),
                 outcome: "OK",
                 answer: "title=" + rig.title.getText() + " cb"
                     + (rig.cb.getState() ? "T" : "F")
                     + " changed"
                     + (NEWTITLE_FIELDS.titleChanged.get(rig.d) ? "T" : "F")
                     + " dup"
                     + (NEWTITLE_FIELDS.duplicateStack.get(rig.d) ? "T" : "F"),
                 note: before});
        } catch (e) {
            var cn = e.getClass ? String(e.getClass().getName()) : String(e);
            row({group: "listen", door: "Duplicator." + c[1], specimen: c[0], roi: "-",
                 arg: c[1], outcome: "THREW", answer: cn, note: before});
        }
        rig.gd.dispose();
    })(LISTEN_CASES[i]);
}

// ------------------------------------------------------------------ group: cmd
// The **macro** door into the menu row. `Macro.setOptions` makes `GenericDialog`'s
// constructor latch `macro = true` (`:120-121`), so `showDialog()` disposes without showing
// (`:1509-1512`) and every `getNext*` reads the options string by the field's trimmed label.
//
// `Interpreter.batchMode` makes `imp2.show()` return at `:496-503` after
// `setTempCurrentImage(this)`, so the output is read off `WindowManager` rather than out of
// a window — which is also what keeps `Prefs.useInvertingLut` at `:504` out of reach.
//
// **Three things a macro click cannot do**, and they are why the `intr` group exists:
// `duplicateStack` is forced false at `:478`, `ignoreSelection` is forced false at `:61`,
// and the two statics are not written back (`:527-530`).
//
// AND THE OPTIONS ARE ONLY VISIBLE FROM A THREAD WITH THE RIGHT NAME
// -----------------------------------------------------------------
// `Macro.getOptions()` returns the table entry **only when the current thread's name starts
// with `Run$_` or `RMI TCP`** (`Macro.java:86-94`) — the macro interpreter's prefix and the
// RMI listener's. `setOptions` has no such gate, so a script that sets options on the main
// thread and calls the command there gets a dialog rather than a macro: the whole group
// would have measured the interactive door while claiming to measure the macro one.
//
// So every `cmd` row runs on a thread named `Run$_dup`. The name is the mechanism; nothing
// else about the thread matters. Note the *other* name rule in the same class:
// `Macro.abort()` throws only on a thread whose name **ends** `Macro$` (`:71-78`), so a
// `Run$_` thread sets the flag and does not unwind — which is what makes `IJ.getImage()`'s
// no-image path a returned refusal here and a throw under the interpreter.
//
// PyFiji declines the gate outright (`ij1/macro.py`'s "one declared divergence"), on the
// ground that no PyFiji thread could ever match it, so this is a property of the
// *instrument* rather than a cell either side has to agree on.
step("group cmd");

// Runs `fn` on a thread named `Run$_dup` and hands back what it returned, rethrowing what
// it threw. A bounded join, because a wedged command has to become a row rather than a hang.
function onMacroThread(fn) {
    var holder = {value: null, err: null};
    var t = new Thread(function () {
        try {
            holder.value = fn();
        } catch (e) {
            holder.err = e;
        }
    }, "Run$_dup");
    t.setDaemon(true);
    t.start();
    t.join(8000);
    // **A join that times out is not an answer, and the first draft recorded one as if it
    // were.** `Macro.setOptions("")` *removes* the table entry rather than storing an empty
    // string (`Macro.java:99-100`), so the `<empty>` case is not the macro door at all —
    // `GenericDialog` latches `macro = false`, `showDialog()` shows a real modal dialog on
    // this worker, and the join gives up on it. The row came out `outcome=NULL` with a `-`
    // in every other cell, which reads exactly like *"the command returned null"*. It reads
    // that way because the worker is still in `setVisible(true)`; `halt(0)` collects it.
    if (t.isAlive()) throw new Error(
        "WORKERSTUCK: the worker was still running after 8000 ms — a modal dialog, which "
        + "means this case is the interactive door and not the macro one");
    if (holder.err !== null) throw holder.err;
    return holder.value;
}
var CMD_CASES = [
    ["g8", "-", "title=copy"],
    ["g8", "-", ""],
    ["g8", "rin", "title=copy"],
    ["g8", "rin", "title=copy ignore"],
    ["g8", "oval", "title=copy"],
    ["g8", "rout", "title=copy"],
    ["g8", "zero", "title=copy"],
    ["g8", "hline", "title=copy"],
    // The row that duplicates an image and then drops it — `:104-106`.
    ["g8", "flatpoly", "title=copy"],
    ["st8", "flatpoly", "title=copy duplicate"],
    ["g8cal", "rin", "title=copy"],
    ["g8cal", "line", "title=copy"],
    ["g8p", "-", "title=copy"],
    ["c256", "-", "title=copy"],
    ["g16s", "-", "title=copy"],
    ["rgb", "rin", "title=copy"],
    // A stack with no `duplicate` keyword: `duplicateStack` false, so `:88` takes
    // `crop(imp)` and the answer is **one slice** of a four-slice stack.
    ["st8", "-", "title=copy"],
    // With it: `run(imp)`, the whole stack.
    ["st8", "-", "title=copy duplicate"],
    // With a range: `:82-83` takes `run(imp,first,last)`.
    ["st8", "-", "title=copy duplicate range=2-3"],
    ["st8", "-", "title=copy duplicate range=3-2"],
    ["st8", "-", "title=copy duplicate range=0-99"],
    ["st8", "-", "title=copy duplicate range=bogus"],
    ["st8", "rin", "title=copy duplicate range=2-3"],
    ["st8", "rin", "title=copy"],
    ["st8", "oval", "title=copy duplicate"],
    ["st8", "rout", "title=copy duplicate"],
    ["st16", "-", "title=copy duplicate"],
    ["strgb", "-", "title=copy"],
    ["tser", "-", "title=copy duplicate range=2-3"],
    ["stdcm", "-", "title=copy"],
    // The hyperstack fork at `:62-69`, which never reaches `showDialog` at all — it calls
    // `showHSDialog` and `run(imp,c..t)` and **returns** before the whole tail of `run`.
    ["hyp8", "-", "title=copy"],
    ["hyp8", "-", "title=copy duplicate"],
    ["hyp8", "-", "title=copy duplicate slices=2-3 frames=1-1"],
    ["hyp8", "-", "title=copy duplicate slices=9-99 frames=0-0"],
    ["hyp8", "rin", "title=copy duplicate"],
    ["hyp8", "rout", "title=copy duplicate"],
    ["cmp8", "-", "title=copy"],
    ["cmp8", "-", "title=copy duplicate"],
    ["cmp8", "-", "title=copy duplicate channels=1-1 slices=1-2"],
    ["cmp8", "oval", "title=copy duplicate"],
    ["cmpgs", "-", "title=copy"],
    // `nChannels == stackSize` and COMPOSITE mode, so `duplicateHyperstack`'s
    // `singleComposite` is true (`:562`) and the `!duplicateStack` branch takes
    // `firstC = lastC = getChannel()` rather than the whole channel range.
    ["cmp1", "-", "title=copy"],
    ["cmp1", "-", "title=copy duplicate"],
    // **The selection wholly outside an image `run(String)` sends down the hyperstack
    // fork**: `:64-65` deletes it first, so `run(imp,c..t)` never sees it and there is no
    // throw — the one place the outside-the-image case is handled rather than raised.
    ["cmp8", "rout", "title=copy duplicate"],
    // **The two boundaries of `:51`**, on the same door as `rout` above, because
    // `roiOutside` is read in exactly one place (`:64-65`) and this is the only group that
    // reaches it. `redge` sits on the `>=` and `rneg` on the `<= 0`: if either comparison
    // were strict the selection would survive and `cropRoi` would throw instead.
    ["cmp8", "redge", "title=copy duplicate"],
    ["cmp8", "rneg", "title=copy duplicate"],
    ["hyp8", "zero", "title=copy duplicate"],
    // **Two macros with no `title=`**, which is the only way `getNewTitle`'s answer survives
    // to the output: with a `title=` key `getNextString` returns the macro's value and the
    // default is discarded, so `legacyMacro` (`:479`) was unobservable on every row above.
    // `duplicate` alone has no `use`, so it **is** a legacy macro and gets the image's name;
    // `use duplicate` is not, so it gets slice 2's label — `two`.
    ["st8", "-", "duplicate"],
    ["st8", "-", "use"],
    // **A range open at one end**, which is what `:82`'s `||` is for: `2-4` on a four-slice
    // stack has `first>1` and `last==stackSize`, `1-3` has the other one, and a range open at
    // neither end (or at both) cannot tell `||` from `&&`. Both reach `run(imp,first,last)`
    // and a whole-stack range reaches `run(imp)`.
    ["st8", "-", "title=copy duplicate range=2-4"],
    ["st8", "-", "title=copy duplicate range=1-3"],
    // **An empty slice label**, which `:544-545` turns back into *no label* — so the title
    // falls back to the image's name rather than to the empty string. Every other stack
    // specimen's labels are non-empty, so the two lines read as inert.
    ["stempty", "-", "use"],
    // **The `!duplicateStack` arm of `duplicateHyperstack`**, on the one specimen whose
    // `singleComposite` is false while it is a COMPOSITE-mode composite with more than one
    // channel — so `:564-565` takes the whole channel range and the `else` at `:566-567` would
    // take one. No `duplicate` in the options, because that is what reaches `:560` at all.
    ["cmp2", "-", "title=copy"],
    ["cmp2", "-", "title=copy duplicate"]
];
for (var i = 0; i < CMD_CASES.length; i++) {
    (function (c) {
        step("  cmd " + c[0] + " " + c[1] + " [" + c[2] + "]");
        dupRow("cmd", "Duplicator.run(macro)", c[0], c[1], c[2] === "" ? "<empty>" : c[2],
               null, function (imp) {
            Interpreter.batchMode = true;
            try {
                return onMacroThread(function () {
                    // **Per thread**, both of them: `setTempCurrentImage(ImagePlus)` and
                    // `Macro.setOptions(String)` key off `Thread.currentThread()`, so they
                    // are set *inside* the worker and not around it.
                    WindowManager.setTempCurrentImage(imp);
                    Macro.setOptions(c[2]);
                    try {
                        new Duplicator()["run(java.lang.String)"]("");
                        var out = WindowManager.getCurrentImage();
                        return out === imp ? null : out;
                    } finally {
                        Macro.setOptions(null);
                        WindowManager.setTempCurrentImage(null);
                    }
                });
            } finally {
                Interpreter.batchMode = false;
            }
        });
    })(CMD_CASES[i]);
}
// **THE NO-IMAGE ROW IS NOT HERE, AND WHY IT CANNOT BE IS THE MEASUREMENT.**
//
// `run(String)`'s first line is `imp = IJ.getImage()` (`:40`), and `IJ.getImage()` with no
// image open is not a refusal that returns and not an exception that unwinds:
//
//     if (img==null) {
//         IJ.noImage();
//         if (ij==null)
//             System.exit(0);              // IJ.java:1810-1811
//         else
//             abort();
//     }
//
// **`ij==null` is exactly this instrument's situation**, so the row killed the JVM with
// status 0 — after `noImage()` had printed *"There are no images open"* to stdout, which is
// the only trace. The whole sweep was lost, because the writer runs at the end; the shell
// saw exit 0; and the log looked like a run that had simply stopped early. Three launches
// went that way before the line was found, and the worst part is that **nothing about it
// says failure**: no exception, no stack trace, no non-zero status.
//
// It is measured, just not in this table — `build/probe94.js` is one launch whose only job
// is to call `IJ.getImage()` with nothing open and let the shell report the status. See
// `docs/wayfinder/duplicate.md` §"The row that ended the JVM" and the new `measuring.md`
// §1 rule. PyFiji's `IJ.get_image` transcribes the branch and diverges on it deliberately
// (`ij1/ij.py`), which is why the survey has a `KNOWN_DIVERGENCES` entry and not a gap.

step("after cmd, rows=" + rows.length);
}   // end windowless

// ------------------------------------------------------------------ group: intr
// The **interactive** door, and it is a different set of answers rather than a different
// mechanism: `:478`'s `duplicateStack = stackSize>1 && duplicateStack && !isMacro` reads the
// static that a previous click left behind, and `:527-530` writes it back. So a click on a
// stack is *stateful* in a way a macro click never is, and the four `statics` combinations
// are the whole point.
//
// `measuring.md` §1's dialog technique, one rung down: the command runs on a worker thread
// and the dialog is dismissed by dispatching an `ActionEvent` at its own private `okay` or
// `cancel` Button, which runs ij1's `actionPerformed` — so the command exits the way a click
// exits. **`dispose()` alone would leave it believing it was OK'd.**
//
// Between finding the dialog and dismissing it, nothing that can throw: the fields are read
// into locals, the dismiss happens, and every derived cell is computed afterwards.
interactive: {
if (!INTERACTIVE) break interactive;
step("group intr");
var GD_INSTANCE_FIELD = GenericDialog.class.getDeclaredField("instance");
GD_INSTANCE_FIELD.setAccessible(true);
var GD_OKAY = GenericDialog.class.getDeclaredField("okay");
GD_OKAY.setAccessible(true);
var GD_CANCEL = GenericDialog.class.getDeclaredField("cancel");
GD_CANCEL.setAccessible(true);

// The dialog registers itself in a static as its **first** paint step
// (`GenericDialog.paint`), which is not reliable without a peer — so the window list is
// what is polled, the same way `measuring.md` §1 does it.
function findDialog() {
    var ws = Java.type("java.awt.Window").getWindows();
    for (var i = 0; i < ws.length; i++)
        if (ws[i] instanceof GenericDialog && ws[i].isShowing()) return ws[i];
    return null;
}

// **On the EDT, through the Button's own `dispatchEvent`** — which is
// `tools/command_effects.js`'s `click` and the pattern `measuring.md` §1 documents.
//
// Calling `gd.actionPerformed(...)` directly from this thread also works, and it worked in
// `build/probe94b.js` — and then hung the sweep. The difference is that `actionPerformed`
// ends in `dispose()`, and disposing a modal dialog from a thread that is not the EDT races
// with the dialog's own event pump: two rows of one run took tens of seconds, and a later run
// wedged for six minutes with the main thread inside `dispose` and nothing left to time out.
//
// `invokeLater` is safe *because* the command's thread is blocked inside the modal pump:
// that pump still dispatches queued runnables, which is the whole reason the recipe works.
function pressButton(gd, which) {
    var b = (which === "ok" ? GD_OKAY : GD_CANCEL).get(gd);
    EventQueue.invokeLater(function () {
        try {
            b.dispatchEvent(new ActionEvent(b, ActionEvent.ACTION_PERFORMED, b.getLabel()));
        } catch (e) { /* the worker's own timeout is the backstop */ }
    });
}

// Drives one interactive click. Returns a cell describing the dialog as shown — which is
// itself part of the measurement, because the *default* title and the *default* checkbox
// state are what a user sees and what a transcription has to reproduce.
//
// **NOTHING IS TYPED INTO THE DIALOG HERE, AND THAT IS A DECISION.** The first version set
// widget values from this thread, and an AWT `Checkbox.setState` **fires an ItemEvent to its
// registered listeners** — which for this dialog is the `Duplicator`, whose
// `itemStateChanged` then calls `TextField.setText` back. Doing that from a thread other
// than the EDT while the EDT is pumping a modal dialog wedged the launch: 420 seconds, no
// output, three orphaned JVMs holding 110 MB each. Driving it properly would mean posting
// events to the system queue and waiting for them with a bounded latch, and what that would
// buy is already measured elsewhere — the `listen` group drives both listener methods
// directly on real widgets (`measuring.md` §5), and the range field's own parse
// (`:510-521`) is the same code the `cmd` rows run. So this group measures the dialog **as
// shown** and the two buttons, and says so.
//
// The general form, worth carrying: *a harness that writes into a widget is not observing
// the widget, it is entering the toolkit's threading model.* Read, dismiss, and get the
// state change from a door that does not need a peer.
function interactiveRow(name, roiName, statics, which, fields, note) {
    var imp = makeImage(name);
    if (ROIS[roiName]) imp.setRoi(ROIS[roiName]());
    var inMd5 = stackDigest(imp.getStack());
    var pre = {intype: String(imp.getType()),
               inrange: js(imp.getDisplayRangeMin()) + "/" + js(imp.getDisplayRangeMax()),
               indims: imp.getNChannels() + "/" + imp.getNSlices() + "/" + imp.getNFrames()
                   + "@" + imp.getCurrentSlice(),
               // **The selection as ij1 built it, which is a reading and not a recipe.**
               // `Roi(x,y,w,h)` clamps width and height up to 1 (`Roi.java:148-149`) and
               // `Line`/`PolygonRoi` compute their own bounds, so what the constructor made
               // is not what the case asked for — and PyFiji has one `Roi` dataclass with no
               // constructor arithmetic at all. Without this column the two sides would
               // build different selections and every downstream cell would disagree for a
               // reason no column named. #92's rule: recipe against reading.
               inroi: roiCell(imp.getRoi()),
               // **The input's own front palette, for the reason `inrange` is here.**
               // `run(imp)` builds its output stack out of the input's front colour
               // model (`:258`), so a disagreement in the `palette` column has two
               // possible homes and without this cell there is no telling which. It
               // answered that on the first run: `cmp8` is COLOR mode with cyan in
               // `luts[0]` and its front palette is the **grey ramp**, because the line
               // that follows the channel lives in `CompositeImage.updateImage` and
               // nothing has drawn.
               inpal: paletteOf(imp)};
    clearLog(); drainError(); clearAbort(); clearBatchImages();
    setStatics(statics[0], statics[1], statics[2]);
    Interpreter.batchMode = true;
    var holder = {out: null, err: null, done: false};
    // **Both of the things the command reads are thread-locals**, so they are set inside the
    // worker: `WindowManager`'s temp current image (which `IJ.getImage()` reads) and — for
    // this group, deliberately — *no* macro options, because `Macro.getOptions()` is what
    // decides whether the dialog shows at all. The output is read inside the worker too,
    // because `imp2.show()`'s batch branch puts it in the **worker's** slot.
    var worker = new Thread(function () {
        WindowManager.setTempCurrentImage(imp);
        try {
            new Duplicator()["run(java.lang.String)"]("");
            var o = WindowManager.getCurrentImage();
            holder.out = (o === imp) ? null : o;
        } catch (e) {
            holder.err = e;
        } finally {
            WindowManager.setTempCurrentImage(null);
            holder.done = true;
        }
    });
    worker.setDaemon(true);
    var shown = "nodialog";
    var dismissed = "none";
    worker.start();
    // Poll for the dialog. A bounded wait, because a dialog that never appears has to
    // become a row rather than a hang (`measuring.md` §4).
    var gd = null;
    for (var t = 0; t < 200 && gd === null && !holder.done; t++) {
        gd = findDialog();
        if (gd === null) {
            try { Thread.sleep(25); } catch (e0) { break; }
        }
    }
    if (gd !== null) {
        // **A beat before touching it.** `isShowing()` goes true when the dialog is mapped,
        // which is *before* `setVisible(true)` has finished entering the modal loop — and an
        // OK dispatched into that window raced: the first dialogs of a launch took tens of
        // seconds to unblock their thread, every later one under a second. 150 ms of patience
        // is cheaper than a 30-second timeout per row, and the timeout stays as the backstop.
        try { Thread.sleep(150); } catch (eS) { /* fall through to the dismiss */ }
        // **Measure, then dismiss, then compute** — and the measuring is inside its own
        // `try` so that a dialog whose shape surprises us is still dismissed. A modal
        // dialog left open with nothing to close it ends the whole launch
        // (`measuring.md` §1).
        try {
            var sf = gd.getStringFields();
            var cb = gd.getCheckboxes();
            var texts = [];
            if (sf !== null)
                for (var si = 0; si < sf.size(); si++)
                    texts.push(String(sf.elementAt(si).getText()));
            var states = [], labels = [];
            if (cb !== null)
                for (var ci = 0; ci < cb.size(); ci++) {
                    states.push(cb.elementAt(ci).getState() ? "T" : "F");
                    labels.push(String(cb.elementAt(ci).getLabel()));
                }
            shown = "fields=" + texts.join("|") + " cb=" + labels.join("|") + ":"
                + states.join("|");
        } catch (e1) {
            shown = "harness " + (e1.getClass ? String(e1.getClass().getName())
                                  : String(e1));
        }
        try {
            pressButton(gd, which);
            dismissed = which;
        } catch (e2) {
            gd.dispose();
            dismissed = "disposed";
        }
    }
    // **30 seconds, not 8**, and the number is measured rather than chosen: the *first two*
    // modal dialogs of a launch took longer than 8 s to unblock their thread after the OK
    // was dispatched, and every one after that took well under a second. So the first
    // `setVisible(true)` of a JVM pays a one-off AWT cost that a per-row timeout has to
    // cover, and a row that times out is indistinguishable from a command that returned
    // nothing — `WORKERSTUCK` in the note is what keeps those two apart.
    try { worker.join(30000); } catch (e3) { /* the row records `done` below */ }
    if (!holder.done) shown += " WORKERSTUCK";
    var out = holder.out;
    var cells;
    if (holder.err !== null) {
        var ex = holder.err;
        var cn = ex.getClass ? String(ex.getClass().getName()) : String(ex);
        var m = ex.getMessage ? ex.getMessage() : null;
        cells = {outcome: "THREW", answer: cn + (m === null ? "" : ": " + String(m))};
    } else {
        cells = imageCells(out);
    }
    var srcCal = imp.getCalibration();
    var src = roiCell(imp.getRoi()) + " cal" + js(srcCal.xOrigin) + ","
        + js(srcCal.yOrigin) + " s" + imp.getCurrentSlice();
    var statAfter = readStatics();
    Interpreter.batchMode = false;
    row(mix(mix({group: "intr", door: "Duplicator.run(click)", specimen: name,
                 roi: roiName, in_md5: inMd5,
                 arg: which + " statics=" + (statics[0] ? "T" : "F")
                     + (statics[1] ? "T" : "F") + (statics[2] ? "T" : "F")
                     + (fields ? " " + JSON.stringify(fields) : "")}, pre),
            mix(cells, {srcroi: src, statics: statAfter, abort: readAbort(),
                        log: readLog(), error: readError(),
                        note: note + "; shown " + shown + "; dismissed " + dismissed})));
}

var INTR_CASES = [
    ["g8", "-", [false, false, false], "ok", null, "one image, OK"],
    ["g8", "-", [false, false, false], "cancel", null, "one image, Cancel"],
    ["g8", "rin", [false, false, false], "ok", null, "a selection, so the box appears"],
    ["g8", "rin", [false, true, false], "ok", null,
     "staticIgnoreSelection true ticks the box"],
    ["g8", "rin", [false, false, true], "ok", null,
     "ignoreNextSelection ticks it and is cleared"],
    // **The dead store at `:52`.** A selection wholly outside the image sets
    // `ignoreSelection = true` at `:52` and `:61` overwrites it nine lines later, so the
    // guard survives only as `roiOutside` — which the non-hyperstack path never reads. The
    // answer is a **0×0 image**, through both doors, and this row is the interactive half.
    ["g8", "rout", [false, false, false], "ok", null,
     "a selection wholly outside: :52's write is dead"],
    ["g8", "flatpoly", [false, false, false], "ok", null,
     "a zero-area area selection: duplicated and dropped"],
    // The default first click on a stack: `staticDuplicateStack` false, so the checkbox is
    // clear and the answer is **one slice** — and the title offered is the slice label.
    ["st8", "-", [false, false, false], "ok", null, "a stack, first click"],
    // The second click, with the static the first one left: the whole stack.
    ["st8", "-", [true, false, false], "ok", null, "a stack, static set"],
    ["st8", "-", [false, false, false], "cancel", null, "a stack, Cancel"],
    ["st8", "rin", [true, false, false], "ok", null, "a stack with a selection"],
    ["st8", "rin", [true, true, false], "ok", null,
     "a stack, selection ignored by the static"],
    ["tser", "-", [true, false, false], "ok", null, "a t-series, whole"],
    ["stdcm", "-", [false, false, false], "ok", null,
     "the DICOM label offered as a title"],
    // The hyperstack dialog, which is a different dialog: `showHSDialog` has one checkbox
    // and up to three range fields (`:589-668`).
    ["hyp8", "-", [false, false, false], "ok", null, "the hyperstack dialog"],
    ["hyp8", "-", [true, false, false], "ok", null, "duplicateStack ticked by the static"],
    ["hyp8", "-", [false, false, false], "cancel", null, "the hyperstack dialog, Cancel"],
    ["cmp8", "-", [false, false, false], "ok", null, "a composite in COLOR mode"],
    ["cmp1", "-", [false, false, false], "ok", null,
     "nChannels==stackSize, so the box is ticked whatever the static"],
    ["cmpgs", "-", [false, false, false], "ok", null, "a composite in GRAYSCALE mode"]
];
for (var i = 0; i < INTR_CASES.length; i++) {
    (function (c) {
        interactiveRow(c[0], c[1], c[2], c[3], c[4], c[5]);
    })(INTR_CASES[i]);
}
}   // end interactive

// ------------------------------------------------------------------ the files
step("writing " + rows.length + " rows");

write(OUT, [COLUMNS.join("\t")].concat(rows));

var IJPREFS_SIZE_AFTER = IJPREFS_FIELD.get(null).size();
var PROPS_SIZE_AFTER = PROPS_FIELD.get(null).size();

write(ENV, [
    "key\tvalue",
    "jar\tij-1.54p.jar",
    "instrument\tjjs (bundled Zulu 8 JRE), no Fiji running",
    // Three samples, not two: the middle one is the only thing that can attribute a change
    // to a class resolution rather than to a measurement.
    "prefs.ijPrefsSizeBefore\t" + IJPREFS_SIZE_BEFORE,
    "prefs.ijPrefsSizeResolved\t" + IJPREFS_SIZE_RESOLVED,
    "prefs.ijPrefsSizeAfter\t" + IJPREFS_SIZE_AFTER,
    "prefs.propsSizeBefore\t" + PROPS_SIZE_BEFORE,
    "prefs.propsSizeAfter\t" + PROPS_SIZE_AFTER,
    "prefs.loaded\t" + (IJPREFS_SIZE_AFTER > 0),
    // `ImagePlus.show()` reads this at `:504` and `Interpreter.batchMode` keeps it out of
    // reach. Recorded so the claim is a measurement: if the batch branch ever stops being
    // taken, an inverting LUT would appear in the `palette` column of every `cmd` row.
    "prefs.useInvertingLut\t" + Prefs.useInvertingLut,
    "prefs.blackCanvas\t" + Prefs.blackCanvas,
    "ij.instance\t" + (IJ.getInstance() === null ? "null" : "present"),
    "ij.recording\t" + IJ.recording(),
    "interpreter.batchMode\t" + Interpreter.batchMode,
    // **Every specimen and selection defined, not every one in an order list.** Three of the
    // specimens the mutation pass earned are driven through `cmd` and `hyper` alone and would
    // not have been counted by `SPECIMEN_ORDER.length` — and a count that misses a specimen is
    // exactly the shape of omission the survey's mirror check exists to catch.
    "specimens\t" + Object.keys(SPECIMENS).length,
    "rois\t" + Object.keys(ROIS).length,
    "rows\t" + rows.length
]);

System.out.println("done");
System.out.flush();

// **`halt(0)`, and here it is not about the preferences file.** The `listen` and `intr`
// groups construct real AWT dialogs, which starts the event-dispatch thread — and the EDT is
// **not** a daemon, so `jjs` keeps the JVM alive after the script's last line. Three runs of
// this reference left orphaned JVMs behind before that was noticed; `halt` is what makes the
// launch end when the sweep does. It also keeps ij1's own `savePreferences` out of reach,
// which is `measuring.md` §1's reason for the same call.
Java.type("java.lang.Runtime").getRuntime().halt(0);
