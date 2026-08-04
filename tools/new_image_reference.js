// What ij1 1.54p itself makes of `ij.gui.NewImage` — every creator, every fill, and the
// five doors `ij.IJ` opens onto it.
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/new_image_reference.js
//   "…/jjs.exe" -cp …/ij-1.54p.jar tools/new_image_reference.js -- dlg
//   python tools/new_image_survey.py --compare
//
// Writes `docs/wayfinder/new-image-reference.tsv` and `-env.tsv` (the windowless groups) and
// `new-image-dialog.tsv` with its own `new-image-dialog-env.tsv` (the `showDialog` group).
// `tests/test_new_image.py` reads all four back and compares them cell for cell against
// PyFiji's `new_image`, `ij.create_image` and `java_random`. Findings in
// `docs/wayfinder/new-image.md` (#93).
//
// WHY THE ROW AND THE CALL SITE SHARE A MECHANISM RATHER THAN A CLASS
// ------------------------------------------------------------------
// `File ▸ New ▸ Image...` is `ij.plugin.Commands("new")`, whose whole body is
// `new NewImage()` (`Commands.java:18-22`) — the dialog. `smFRETSpotFinder` never touches the
// dialog: its three calls are `IJ.createImage(title, "16-bit black", w, h, 1)`
// (`IJ.java:2297-2322`), a **separate static** that parses a type string into a bit depth and
// an options bitfield. Both doors end in `NewImage.createImage(…, options)`, which is nobody's
// `klass` in `command-inventory.tsv`. So the subject is the class, and the option mapping is a
// layer over it — measured here as its own group so a disagreement has one home.
//
// TWO GROUPS, TWO LAUNCHES, AND THE SECOND ONE IS A DIFFERENT INSTRUMENT
// ---------------------------------------------------------------------
// #94's rule: dialog work is a different instrument from windowless work even when both are
// `measuring.md` technique 1 — a modal dialog wants a JVM that has not already opened one. So
// the sweep below runs windowless and `-- dlg` runs `showDialog` in a fresh JVM, into its own
// table with its own environment file.
//
// **And `Macro.getOptions()` gates on the *thread's name*, not on the table it fills**
// (`Macro.java:86-95`): it returns null unless the name starts with `Run$_` or `RMI TCP`. Under
// `jjs` the thread is `main`, so a `Macro.setOptions(…)` that looks like it worked leaves
// `GenericDialog` latching `macro=false` — and `showDialog` then shows a **real modal dialog on
// somebody's screen** and blocks until the process is killed. It happened once while this file
// was being written. `Thread.currentThread().setName("Run$_…")` is the whole fix, and it is a
// precondition of driving *any* ij1 dialog from `jjs`, not a quirk of this one.
//
// NOTHING IS OPENED AND NO PREFERENCE IS READ — MEASURED, THREE TIMES
// ------------------------------------------------------------------
// `measuring.md` §3 explains why `jjs` with `ij-1.54p.jar` measures `ij/gui` with no Fiji
// anywhere, and #89's correction explains why resolving `ij.io.Opener` would load this
// machine's `IJ_Prefs.txt` first. `NewImage` is the class #88's rule already reached: its five
// `staticWidth`/`staticHeight`/`staticSlices`/`staticType`/`staticFillWith` field initialisers
// are `Prefs.getInt` calls, so naming the class is exactly the hazard that rule is about.
// #92's rule wants the reading taken **three** times — before any `Java.type`, immediately
// after all of them, and after the sweep — because two samples say the file was loaded and not
// by what. All three are in the env table.
//
// `NewImage.open()` and `IJ.newImage()` are **not** driven: both end in `imp.show()`, which
// builds an `ImageWindow` on somebody's desktop. What they add over `createImage` is a
// `WindowManager.checkForDuplicateName = true`, the show, and a status line — named in
// `new-image.md` §7 rather than measured, because the measurement's cost is a window nobody
// asked for. Every row below stops where the pixels stop.
//
// THE NOISE FILLS ARE DIFFABLE, AND ONE OF THEM IS NOT
// ---------------------------------------------------
// `fillNoiseByte/Short/Float/RGB` go through `ImageProcessor.noise`, which reads a **static**
// `seed` set by `ImageProcessor.setRandomSeed(double)` and clears it to NaN on use
// (`ByteProcessor.java:872-877` and its three siblings). So one seed before the call makes the
// whole fill reproducible — measured: two runs at seed 1234 agree, two unseeded runs do not.
// That is what lets the noise arms be compared pixel for pixel instead of statistically, and
// it is why the `random` group pins `java.util.Random`'s own stream as exact bit patterns:
// PyFiji has to reproduce the 48-bit LCG and `nextGaussian`, and a digest of noisy pixels
// would say only *that* it failed.
//
// **`fillNoiseInt` is the exception and it is irreducible.** `NewImage.java:265-271` builds
// its own `new Random()` instead of using the shared static, so the `SIGNED_INT` noise arm
// cannot be seeded from outside. Those rows are recorded as `UNSEEDABLE` in the `answer` cell
// with every non-pixel column still measured, rather than dropped — a row that vanishes is how
// a divergence becomes invisible (`measuring.md` §1).
//
// NASHORN, ES5.1 — no `Math.trunc`, no `String.endsWith`, no arrow functions. #90's varargs
// rule applies to every reflected call here, and with a twist this script paid for: a Nashorn
// number handed to `Method.invoke` for an `int` parameter arrives as a **Double** and Java
// answers `argument type mismatch`, so the primitives are boxed as `java.lang.Integer` by hand.

var Prefs = Java.type("ij.Prefs");

// ------------------------------------------------------------------ ambient state, reading 1
// **Before anything else**, because it cannot be taken twice in one JVM (#89's first rule).
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var PROPS_FIELD = Prefs.class.getDeclaredField("props");
PROPS_FIELD.setAccessible(true);
var IJPREFS_BEFORE = IJPREFS_FIELD.get(null).size();
var PROPS_BEFORE = PROPS_FIELD.get(null).size();

var IJ = Java.type("ij.IJ");
var NewImage = Java.type("ij.gui.NewImage");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var CompositeImage = Java.type("ij.CompositeImage");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Macro = Java.type("ij.Macro");
var TextPanel = Java.type("ij.text.TextPanel");
var Integer = Java.type("java.lang.Integer");
var Double = Java.type("java.lang.Double");
var Random = Java.type("java.util.Random");
var Properties = Java.type("java.util.Properties");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");
var Unsafe = Java.type("sun.misc.Unsafe");

// ------------------------------------------------------------------ ambient state, reading 2
// #92's middle sample: one line, and the only one that can attribute a change to a class
// resolution rather than to a measurement.
var IJPREFS_AFTER_TYPES = IJPREFS_FIELD.get(null).size();
var PROPS_AFTER_TYPES = PROPS_FIELD.get(null).size();

var REPO = System.getProperty("user.dir");
// `arguments`, not `$ARG` — the latter needs `jjs -scripting` and is a `ReferenceError`
// without it, which is a failure before any measurement rather than a wrong one.
var ONLY = arguments.length > 0 ? String(arguments[0]) : "main";
var DIALOG_MODE = ONLY === "dlg";
var OOM_MODE = ONLY === "oom";
var STEM = DIALOG_MODE ? "new-image-dialog" : OOM_MODE ? "new-image-oom"
                                                       : "new-image-reference";
var OUT = REPO + "/docs/wayfinder/" + STEM + ".tsv";
var ENV = REPO + "/docs/wayfinder/" + (OOM_MODE ? "new-image-oom-env"
          : DIALOG_MODE ? "new-image-dialog-env" : "new-image-env") + ".tsv";

// ------------------------------------------------------------------ the log
// `IJ.log` writes **nowhere** when `logPanel==null && ij==null` (`IJ.java:554-561`), so the
// column would be empty on every row rather than absent (#91). `NewImage` itself never logs;
// the panel is here because `HyperStackMaker.labelHyperstack` and `IJ.error`'s redirect can,
// and a column that could not have shown a line is not evidence that none was written.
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

// `IJ.getErrorMessage()` **clears** `lastErrorMessage` as it reads (`IJ.java:868-872`), so it
// is drained before each row and read exactly once after.
function drainError() { IJ.getErrorMessage(); }

// **The memory error's numbers are this machine's, so the cell is masked.** `createStack`
// interpolates `available/(1024*1024)` and `IJ.freeMemory()` into its message (`:60-66`), and
// committing that verbatim would pin one desktop's heap in a reference about arithmetic — and
// name how much RAM a teammate has. Every run of digits becomes `#`, which keeps the message's
// *shape* diffable; the real heap is in the env table, once, where it belongs.
function readError() {
    var m = IJ.getErrorMessage();
    if (m === null) return "-";
    return String(m).replace(/[\r\n]+/g, "\\n").replace(/[0-9]+/g, "#");
}

// ------------------------------------------------------------------ reflection
// `getFill`, `getSize` and `createStack` are package-private or private statics, and
// `showDialog` is package-private. Rebuilding any of them here would have measured the script.
var GET_FILL = NewImage.class.getDeclaredMethod("getFill", Integer.TYPE);
GET_FILL.setAccessible(true);
var GET_SIZE = NewImage.class.getDeclaredMethod("getSize", Integer.TYPE, Integer.TYPE);
GET_SIZE.setAccessible(true);
var SIGNED_INT_FIELD = ImageStack.class.getDeclaredField("signedInt");
SIGNED_INT_FIELD.setAccessible(true);

// **The varargs box, by hand, with the primitives boxed** (#90, and one step further). Nashorn
// spreads a Java array across `invoke`'s `Object...`, and it also hands a JS number over as a
// `Double` — which for an `int` parameter is `IllegalArgumentException: argument type mismatch`,
// a message that reads like a finding about the subject.
function invokeStatic(method, args) {
    var box = new (Java.type("java.lang.Object[]"))(args.length);
    for (var i = 0; i < args.length; i++) box[i] = args[i];
    return method.invoke(null, box);
}

function iBox(n) { return new Integer(n | 0); }

// ------------------------------------------------------------------ digests and cells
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

function js(x) {
    // Nashorn's own printing of a double, which the survey's `_js` reproduces.
    return String(x);
}

// The stack's bytes, little-endian, slice 1 first — the same bytes numpy's `tobytes()` gives
// for a `(depth, height, width)` array. **Every put is a bulk put**: reading `px[i]` in
// Nashorn converts through a JS double, and a float NaN's payload need not survive that.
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
        // A bulk `put` on the ByteBuffer advances its position; a view buffer's does not.
        if (bits != 8) buf.position(buf.position() + n * per);
    }
    return buf;
}

function stackDigest(st) {
    if (st === null || st.size() === 0) return "-";
    if (st.getWidth() === 0 || st.getHeight() === 0) return "empty";
    return md5OfBytes(stackBytes(st).array());
}

// **A digest per slice**, because every fill here treats slice 1 differently from the rest:
// `createStack` copies the first processor's pixels forward only under `FILL_WHITE||FILL_RAMP`
// (`:108-109`), so an RGB black stack is opaque on slice 1 and transparent everywhere else and
// a single whole-stack digest cannot say which slice moved.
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

// **Slice 1's first row, verbatim, up to 18 values.** A ramp is a function of `x` alone —
// `ramp[i] = (byte)((i*256.0)/width)` and its three siblings — so one row *is* the rule, and a
// digest that disagrees says only that something is wrong. Four bit depths write four
// different ramps and the RGB one goes through a `(byte)` cast that a reader would not expect,
// so this column is where that arithmetic is actually pinned. Float values print as Nashorn
// doubles, matching `js()`.
function firstRow(st) {
    if (st === null || st.size() === 0) return "-";
    var w = st.getWidth();
    if (w === 0 || st.getHeight() === 0) return "empty";
    var px = st.getPixels(1);
    var k = Math.min(w, 18);
    var out = [];
    for (var i = 0; i < k; i++) out.push(js(px[i]));
    return out.join(",");
}

// The colour model as a digest plus its two ends, because `FILL_WHITE` on a 16- or 32-bit
// image is **not a pixel value** — `createShortImage:298-299` and `createFloatImage:346-347`
// leave the pixels at zero and call `ip.invertLut()`, so "white" is an inverted grey ramp over
// black data. The ends are here as well as the digest so a reader can see which way it runs.
function paletteOf(imp) {
    var cm = imp.getProcessor().getColorModel();
    if (cm === null) return "null";
    if (!(cm instanceof IndexColorModel)) return "direct:" + cm.getClass().getSimpleName();
    var n = cm.getMapSize();
    var r = new (Java.type("byte[]"))(n); cm.getReds(r);
    var g = new (Java.type("byte[]"))(n); cm.getGreens(g);
    var b = new (Java.type("byte[]"))(n); cm.getBlues(b);
    var raw = new (Java.type("byte[]"))(n * 3);
    System.arraycopy(r, 0, raw, 0, n);
    System.arraycopy(g, 0, raw, n, n);
    System.arraycopy(b, 0, raw, n * 2, n);
    return "idx" + n + ":" + md5OfBytes(raw).substring(0, 8)
        + " " + (r[0] & 255) + "," + (g[0] & 255) + "," + (b[0] & 255)
        + "->" + (r[n - 1] & 255) + "," + (g[n - 1] & 255) + "," + (b[n - 1] & 255);
}

function lutDigest(lut) {
    if (lut === null) return "-";
    var b = lut.getBytes();
    if (b === null) return "notsize256";
    return md5OfBytes(b).substring(0, 8);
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
        if (l === null) { out.push("~"); continue; }
        if (l.length() > 40)
            out.push("len" + l.length() + ":"
                     + md5OfBytes(l.getBytes("UTF-8")).substring(0, 8));
        else out.push(String(l).replace(/[\r\n\t|]/g, " "));
    }
    return out.join("|");
}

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

// Everything a created `ImagePlus` is, as a row's cells.
//
// **`iprange` sits beside `range` deliberately.** `getDisplayRangeMin()` reads `lut[c].min`
// where `getProcessor().getMin()` reads the processor's own field, and #94 measured a composite
// answering `(0,0)` from one and `(0,255)` from the other. Here the pair is what shows that
// `createShortImage`'s unconditional `setMinAndMax(0, 65535)` (`:305`) reaches both, and that
// `createIntImage` sets neither — its 0..255 is `ColorProcessor`'s field initialiser showing
// through `IntProcessor`, which has a `findMinAndMax` nothing has called.
function imageCells(imp) {
    if (imp === null) return {outcome: "NULL"};
    var o = {outcome: "OK"};
    var ip = imp.getProcessor();
    o.title = imp.getTitle();
    o.type = String(imp.getType());
    o.bits = String(imp.getBitDepth());
    o.size = imp.getWidth() + "x" + imp.getHeight();
    o.dims = imp.getNChannels() + "/" + imp.getNSlices() + "/" + imp.getNFrames();
    o.stacksize = String(imp.getStackSize());
    o.imgstacksize = String(imp.getImageStackSize());
    o.hyper = imp.isHyperStack() ? "true" : "false";
    o.openhyper = imp.getOpenAsHyperStack() ? "true" : "false";
    o.composite = imp.isComposite() ? "true" : "false";
    o.mode = imp.isComposite() ? String(imp.getMode()) : "-";
    o.luts = channelLuts(imp);
    o.ipclass = ip.getClass().getSimpleName();
    o.range = js(imp.getDisplayRangeMin()) + "/" + js(imp.getDisplayRangeMax());
    o.iprange = js(ip.getMin()) + "/" + js(ip.getMax());
    o.palette = paletteOf(imp);
    o.invlut = ip.isInvertedLut() ? "true" : "false";
    var st = imp.getStack();
    o.out_md5 = stackDigest(st);
    // **`slices_md5`, not `slices`.** The recipe column is called `slices` and holds the count
    // the row asked for; a first draft called this one `slices` too and `mix()` silently
    // overwrote the request with the answer — so every OK row lost the input it was about and
    // `slices_md5` was `-` throughout. The kind of collision that leaves the table full.
    o.slices_md5 = sliceDigests(st);
    o.firstrow = firstRow(st);
    // **`ImageStack.signedInt` is a reading and not a recipe**, because `createStack` sets it
    // through `setOptions("32-bit int")` only when `type==RGB && signedInt` (`:73-74`) — so a
    // single-plane `SIGNED_INT` image never reaches that line and answers false.
    o.signedint = String(SIGNED_INT_FIELD.get(st));
    o.labels = labelsOf(st);
    o.position = imp.getC() + "," + imp.getZ() + "," + imp.getT()
        + "@" + imp.getCurrentSlice();
    o.changes = imp.changes ? "true" : "false";
    var c = calCells(imp.getCalibration());
    for (var k in c) o[k] = c[k];
    return o;
}

// ------------------------------------------------------------------ the table
// **`title` is a recipe column, and it is here because leaving it out cost a wrong diff.**
// The groups pass different titles — `t`, `n`, `huge`, `oom` — and the mirror had no way to
// know which, so 34 rows disagreed on the `title` *reading* for a reason that was the harness's
// choice and not the subject's answer. #92's rule wants recipe in the table; a title is recipe
// **and** reading here, because `createImage` passes it through and `open` would uniquify it.
var COLUMNS = ["group", "door", "arg", "title", "bd", "fill", "opts", "seed", "w", "h", "slices",
               "outcome", "title", "type", "bits", "size", "dims",
               "stacksize", "imgstacksize", "hyper", "openhyper", "composite", "mode", "luts",
               "ipclass", "range", "iprange", "palette", "invlut",
               "out_md5", "slices_md5", "firstrow", "signedint", "labels", "position",
               "changes", "calfunc", "calcoeff", "calunit", "calorigin",
               "log", "error", "answer", "note"];

var rows = [];

// **Every cell is escaped here, not per column** — #94's writer bug, where one column's guard
// read as the writer's and a label with newlines in it added rows to the TSV.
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

// **The table is rewritten at every group boundary**, because a writer that only flushes on
// `close()` leaves nothing behind for a stall that is not a throw — and this subject has two:
// an out-of-memory request that allocates 16 GB before answering, and a modal dialog that
// blocks forever when the thread is misnamed.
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

// One row that drives one creation. `fn()` returns the `ImagePlus`, or null; anything it throws
// becomes a `THREW` row carrying the exception's class, message and **the frame it came from**,
// never a Nashorn stack trace — which would name this script's absolute path, a redaction leak
// arriving looking like a diagnostic (`measuring.md` §1).
function makeRow(recipe, fn) {
    clearLog();
    drainError();
    // The seed is a *recipe* column and it is set here so that every row's random state is
    // stated rather than inherited. `setRandomSeed` is one-shot: `noise` clears it to NaN on
    // use, so a row that does not set one is genuinely unseeded and says so.
    if (recipe.seed !== undefined && recipe.seed !== "-")
        ImageProcessor.setRandomSeed(recipe.seed);
    var cells;
    try {
        cells = imageCells(fn());
    } catch (e) {
        var cn = e.getClass ? String(e.getClass().getName()) : String(e);
        var m = null;
        try { m = e.getMessage(); } catch (ignored) { m = null; }
        var at = "";
        try {
            var tr = e.getStackTrace();
            if (tr !== null && tr.length > 0)
                at = " at " + tr[0].getClassName() + "." + tr[0].getMethodName()
                     + ":" + tr[0].getLineNumber();
        } catch (ignored2) { at = ""; }
        cells = {outcome: "THREW",
                 answer: cn + (m === null ? "" : ": " + String(m)) + at};
    }
    var o = mix(recipe, cells);
    o.log = readLog();
    o.error = readError();
    row(o);
}

// ==================================================================
//                        the windowless sweep
// ==================================================================

var FILL_NAME = {0: "OLD_WHITE", 1: "BLACK", 2: "RAMP", 3: "NOISE", 4: "WHITE",
                 5: "five", 6: "six", 7: "seven"};

// The four `createImage` accepts (`:387-398`); 24 with `SIGNED_INT` is a fifth creator behind
// the same number. Shared by the windowless sweep and the out-of-memory launch.
var BITDEPTHS = [8, 16, 32, 24];

function sweep() {
    // ------------------------------------------------------------------ getFill
    // **Exhaustive over 0..17, because the method is `options&7` plus two remaps** and
    // exhaustive is cheaper than choosing. 0 is `OLD_FILL_WHITE` and becomes `FILL_WHITE=4`;
    // 5, 6 and 7 become `FILL_BLACK`; 4 is already `FILL_WHITE` and passes through; and 8..15
    // repeat 0..7 because the mask drops the `CHECK_AVAILABLE_MEMORY` bit. So the table is its
    // own proof that the fill and the two flag bits do not interact.
    step("getFill 0..17");
    for (var o = 0; o <= 17; o++) {
        var ans = invokeStatic(GET_FILL, [iBox(o)]);
        row({group: "getfill", door: "getFill", opts: o, answer: String(ans),
             outcome: "OK", log: "-", error: "-"});
    }

    // ------------------------------------------------------------------ getSize
    // The 2-gigapixel guard, at its boundary. `(long)width*height > Integer.MAX_VALUE` is the
    // test, so 46340² = 2147395600 passes and 46341² = 2147488281 does not — and the refusal is
    // an `IJ.error` plus `-1`, not an exception. The `1x1` and `0x0` rows are here because a
    // guard's boundary is worth as much as its middle.
    step("getSize");
    var SIZES = [[1, 1], [4, 3], [0, 0], [0, 5], [5, 0], [46340, 46340], [46341, 46341],
                 [65536, 65536], [46340, 46341], [2147483647, 1], [2147483647, 2]];
    for (var i = 0; i < SIZES.length; i++) {
        drainError();
        var ans2 = invokeStatic(GET_SIZE, [iBox(SIZES[i][0]), iBox(SIZES[i][1])]);
        row({group: "getsize", door: "getSize", w: SIZES[i][0], h: SIZES[i][1],
             answer: String(ans2), outcome: "OK", log: readLog(), error: readError()});
    }

    // ------------------------------------------------------------------ createImage
    // The cross product. Widths are chosen for the **ramps**, which are the only fill whose
    // arithmetic depends on a dimension: 1 is the degenerate divisor, 3 and 7 make
    // `(i*256.0)/width` non-integral, 4 makes it exactly 64 a step, 255/256/257 straddle the
    // point where the byte ramp's `(byte)` cast wraps and where the short ramp's `+0.5`
    // matters. Heights are small because a ramp is constant down a column and a digest over
    // more rows says nothing more.
    //
    // Slice counts are 1, 2 and 3 because `createStack` is called only for `slices>1` and its
    // loop starts at 2 — so 1 skips it, 2 runs the body once, and 3 is the first count that
    // could tell a loop from an unrolled line.
    var SHAPES = [[1, 1], [4, 3], [3, 2], [7, 5], [255, 2], [256, 2], [257, 2]];
    var FILLS = [0, 1, 2, 3, 4];
    step("createImage cross product");
    for (var bi = 0; bi < BITDEPTHS.length; bi++) {
        var bd = BITDEPTHS[bi];
        for (var fi = 0; fi < FILLS.length; fi++) {
            var fill = FILLS[fi];
            for (var si = 0; si < SHAPES.length; si++) {
                var w = SHAPES[si][0], h = SHAPES[si][1];
                for (var ns = 1; ns <= 3; ns++) {
                    // A fixed seed on every row, so the NOISE rows are diffable and the others
                    // are unaffected — `noise` is the only reader of it.
                    makeRow({group: "create", door: "createImage", title: "t", bd: bd,
                             fill: FILL_NAME[fill], opts: fill, seed: 1234,
                             w: w, h: h, slices: ns},
                            (function (bd, w, h, ns, fill) {
                                return function () {
                                    return NewImage.createImage("t", w, h, ns, bd, fill);
                                };
                            })(bd, w, h, ns, fill));
                }
            }
        }
        step("  createImage bd=" + bd);
    }

    // The `SIGNED_INT` arm, which is `bitDepth==24` with bit 16 set and reaches
    // `createIntImage` instead of `createRGBImage` (`:391-396`). Its NOISE rows are the
    // unseedable ones.
    step("createImage SIGNED_INT");
    for (var fi2 = 0; fi2 < FILLS.length; fi2++) {
        var f2 = FILLS[fi2];
        for (var si2 = 0; si2 < SHAPES.length; si2++) {
            for (var ns2 = 1; ns2 <= 3; ns2++) {
                var w2 = SHAPES[si2][0], h2 = SHAPES[si2][1];
                var unseedable = (f2 === 3);
                makeRow({group: "signed", door: "createImage", title: "t", bd: 24,
                         fill: FILL_NAME[f2], opts: (f2 | NewImage.SIGNED_INT),
                         seed: 1234, w: w2, h: h2, slices: ns2,
                         // `fillNoiseInt` builds its own `Random` (`:265-271`), so no seed
                         // reaches it and the pixel columns of these rows are not diffable.
                         note: unseedable ? "UNSEEDABLE" : "-"},
                        (function (w, h, ns, f) {
                            return function () {
                                return NewImage.createImage("t", w, h, ns, 24,
                                                            f | NewImage.SIGNED_INT);
                            };
                        })(w2, h2, ns2, f2));
            }
        }
    }

    // The `options` values no door of `IJ`'s produces, driven straight at `createImage` so
    // `getFill`'s remap arms are exercised through the real path and not only in isolation.
    step("createImage odd options");
    var ODD = [5, 6, 7, 8, 9, 10, 11, 12, 16, 17, 20, 24];
    for (var oi = 0; oi < ODD.length; oi++) {
        for (var bi2 = 0; bi2 < BITDEPTHS.length; bi2++) {
            makeRow({group: "odd", door: "createImage", title: "t", bd: BITDEPTHS[bi2],
                     fill: FILL_NAME[ODD[oi] & 7], opts: ODD[oi], seed: 1234,
                     w: 4, h: 3, slices: 2},
                    (function (bd, opt) {
                        return function () {
                            return NewImage.createImage("t", 4, 3, 2, bd, opt);
                        };
                    })(BITDEPTHS[bi2], ODD[oi]));
        }
    }
    // The invalid bit depth, which is a `throw` and not a null (`:397`).
    var BAD_BD = [0, 1, 12, 23, 25, 64, -8];
    for (var bbi = 0; bbi < BAD_BD.length; bbi++) {
        makeRow({group: "odd", door: "createImage", title: "t", bd: BAD_BD[bbi], fill: "BLACK",
                 opts: 1, w: 4, h: 3, slices: 1},
                (function (bd) {
                    return function () {
                        return NewImage.createImage("t", 4, 3, 1, bd, 1);
                    };
                })(BAD_BD[bbi]));
    }

    // ------------------------------------------------------------------ the memory check
    // `CHECK_AVAILABLE_MEMORY` is bit 3, set by `IJ.createImage(title,type,…)` and by nothing
    // else — the menu row never sets it, because `openImage` passes `gfill` as the whole
    // options word (`:451`). Two things are measured: that the check changes nothing when the
    // request fits, and **that two of the five creators dereference the null they just
    // assigned** when it does not. `createShortImage:303-305` and `createFloatImage:351-354`
    // both do `if (!ok) imp = null;` and then `imp.getProcessor().setMinAndMax(…)`, so a
    // 16- or 32-bit out-of-memory request throws `NullPointerException` where the byte, RGB
    // and int creators return null.
    //
    // **The failing shape has to be cheap in its first plane and impossible in its stack, and
    // it has to be impossible on *both* sides of the port.** Two drafts got this wrong in
    // opposite directions and both are worth recording.
    //
    // `createByteImage` and its siblings allocate plane 1 *before* `createStack` runs, so a
    // shape that overflows by being enormous in x and y pays for the overflow twice: at
    // 20000x20000x40 the 8-bit row **succeeded**, allocating 16 GB on the way. Then
    // 10000x10000x1000 — 100 MB of first plane, 93 GiB of stack — overflowed ij1's 26.6 GB heap
    // and **not** PyFiji's ceiling, which is physical RAM and 128 GB on this desktop. Same
    // rule, different ceiling, opposite verdict, and the row would have read as a defect.
    //
    // 1000x1000x1000000 is 1 MB of first plane and 931 GiB of stack, which exceeds any ceiling
    // either side can report. `new_image_survey.py` still checks that PyFiji's own
    // `max_memory()` is below the request and prints `NO SPECIMEN` if a future machine's is
    // not, because a row whose meaning depends on the desktop should say when it has expired
    // (`CONTEXT.md`'s forty-fifth caution).
    step("memory check");
    for (var bi3 = 0; bi3 < BITDEPTHS.length; bi3++) {
        makeRow({group: "mem", door: "createImage", title: "t", bd: BITDEPTHS[bi3], fill: "BLACK",
                 opts: (1 | NewImage.CHECK_AVAILABLE_MEMORY), seed: 1234,
                 w: 4, h: 3, slices: 3, note: "fits"},
                (function (bd) {
                    return function () {
                        return NewImage.createImage("t", 4, 3, 3, bd,
                            1 | NewImage.CHECK_AVAILABLE_MEMORY);
                    };
                })(BITDEPTHS[bi3]));
    }
    for (var bi4 = 0; bi4 < BITDEPTHS.length; bi4++) {
        makeRow({group: "mem", door: "createImage", title: "huge", bd: BITDEPTHS[bi4], fill: "BLACK",
                 opts: (1 | NewImage.CHECK_AVAILABLE_MEMORY),
                 w: 1000, h: 1000, slices: 1000000, note: "overflows"},
                (function (bd) {
                    return function () {
                        return NewImage.createImage("huge", 1000, 1000, 1000000, bd,
                            1 | NewImage.CHECK_AVAILABLE_MEMORY);
                    };
                })(BITDEPTHS[bi4]));
        step("  mem bd=" + BITDEPTHS[bi4]);
    }
    // The control for those rows — the same overflow with the bit **clear** — is not here. It
    // reaches `createStack`'s `catch(OutOfMemoryError)` (`:114-117`), and driving that inside a
    // 26 GB heap means allocating 26 GB first. It is measured in its own launch instead
    // (`-- oom`, `-J-Xmx64m`), where the arm costs milliseconds and the heap is stated.
    row({group: "mem", door: "createImage", note: "overflows nocheck", outcome: "POINTER",
         answer: "SEE new-image-oom.tsv",
         calfunc: "-", log: "-", error: "-"});

    // ------------------------------------------------------------------ IJ.createImage, 5-arg
    // The type-string parser, which is four `contains` tests for the bit depth and four more
    // for the fill — **in that order**, so `"8-bit 32-bit"` is 32-bit and `"32-bit int"` is
    // 24-bit with `SIGNED_INT`. The default fill is the finding: `options = FILL_WHITE` and
    // then `FILL_BLACK` for 16 and 32 only, so a bare `"8-bit"` is **white** and a bare
    // `"16-bit"` is black. The 7-argument overload's own javadoc calls black "the default",
    // which is true only because that overload appends the word itself.
    step("IJ.createImage 5-arg");
    var TYPES = ["8-bit", "16-bit", "32-bit", "RGB", "24-bit", "32-bit int", "",
                 "8-bit white", "8-bit black", "8-bit ramp", "8-bit noise", "8-bit random",
                 "16-bit white", "16-bit black", "16-bit ramp", "16-bit noise",
                 "32-bit white", "32-bit black", "32-bit ramp", "32-bit noise",
                 "rgb white", "rgb black", "rgb ramp", "rgb noise",
                 "32-bit int white", "32-bit int black", "32-bit int ramp",
                 "8-BIT RAMP", "8-bit 32-bit", "24", "16", "32", "rgb", "RANDOM",
                 "white ramp", "ramp white", "noise random", "black white"];
    for (var ti = 0; ti < TYPES.length; ti++) {
        for (var d = 1; d <= 3; d++) {
            makeRow({group: "ij5", door: "IJ.createImage5", arg: TYPES[ti], title: "t", seed: 1234,
                     w: 5, h: 3, slices: d},
                    (function (t, d) {
                        return function () { return IJ.createImage("t", t, 5, 3, d); };
                    })(TYPES[ti], d));
        }
    }

    // ------------------------------------------------------------------ IJ.createImage, 4-arg
    // One line — `NewImage.createImage(title, w, h, depth, bitdepth, NewImage.FILL_BLACK)`
    // (`:2289-2290`) — and the door `ImageStack.create` goes through, which is how every
    // `Stack` PyFiji builds from scratch is already reaching this class.
    step("IJ.createImage 4-arg");
    for (var bi6 = 0; bi6 < BITDEPTHS.length; bi6++) {
        for (var d2 = 1; d2 <= 3; d2++) {
            makeRow({group: "ij4", door: "IJ.createImage4", title: "t", bd: BITDEPTHS[bi6],
                     fill: "BLACK", w: 5, h: 3, slices: d2},
                    (function (bd, d) {
                        return function () { return IJ.createImage("t", 5, 3, d, bd); };
                    })(BITDEPTHS[bi6], d2));
        }
    }
    // `ImageStack.create` itself, which is the same door plus a min/max overwrite for 16 and
    // 32 (`ImageStack.java:652-659`). Its answer is a `Stack` and not an `ImagePlus`, so the
    // cells are the stack's own.
    for (var bi7 = 0; bi7 < BITDEPTHS.length; bi7++) {
        for (var d3 = 1; d3 <= 3; d3++) {
            (function (bd, d) {
                clearLog(); drainError();
                var st = ImageStack.create(5, 3, d, bd);
                var minF = ImageStack.class.getDeclaredField("min");
                minF.setAccessible(true);
                var maxF = ImageStack.class.getDeclaredField("max");
                maxF.setAccessible(true);
                row({group: "stackcreate", door: "ImageStack.create", title: "", bd: bd,
                     fill: "BLACK", w: 5, h: 3, slices: d, outcome: "OK",
                     size: st.getWidth() + "x" + st.getHeight(),
                     stacksize: String(st.size()), bits: String(st.getBitDepth()),
                     range: js(minF.get(st)) + "/" + js(maxF.get(st)),
                     out_md5: stackDigest(st), slices_md5: sliceDigests(st),
                     firstrow: firstRow(st), signedint: String(SIGNED_INT_FIELD.get(st)),
                     labels: labelsOf(st), log: readLog(), error: readError()});
            })(BITDEPTHS[bi7], d3);
        }
    }

    // ------------------------------------------------------------------ the hyperstack doors
    // `IJ.createImage(title,type,w,h,c,z,t)` (`:2335-2352`) rewrites the type string before
    // delegating — `label` appends `ramp` and anything without `white` or `ramp` gets `black`
    // — then sets the dimensions, wraps in a `CompositeImage` when `channels>1 && bitDepth!=24`
    // and sets `openAsHyperStack`. The `label` rows go on into
    // `HyperStackMaker.labelHyperstack`, which **fills each plane black and draws 24 px text
    // into it** (`:102-120`) — so the ramp those rows asked for is overwritten, and PyFiji
    // refuses that arm rather than half-building a text renderer.
    step("IJ.createImage 7-arg");
    var HYPER = [["8-bit", 1, 1, 1], ["8-bit", 2, 3, 1], ["8-bit", 2, 1, 1],
                 ["8-bit", 1, 2, 1], ["8-bit", 1, 1, 2], ["8-bit", 3, 2, 2],
                 ["16-bit", 2, 2, 2], ["32-bit", 2, 1, 3], ["RGB", 2, 2, 1],
                 ["RGB", 1, 2, 2], ["8-bit composite", 2, 2, 1],
                 ["16-bit composite", 2, 2, 2], ["8-bit color-mode", 2, 1, 1],
                 ["8-bit grayscale-mode", 2, 1, 1], ["8-bit white", 2, 1, 1],
                 ["8-bit ramp", 2, 1, 1], ["8-bit black", 2, 1, 1],
                 ["32-bit int", 2, 2, 1], ["8-bit label", 1, 2, 1],
                 ["8-bit label", 2, 2, 1], ["RGB label", 2, 1, 1]];
    for (var hi = 0; hi < HYPER.length; hi++) {
        var hc = HYPER[hi];
        makeRow({group: "ij7", door: "IJ.createImage7", arg: hc[0], title: "t", seed: 1234,
                 w: 5, h: 3, slices: hc[1] + "/" + hc[2] + "/" + hc[3]},
                (function (t, c, z, f) {
                    return function () { return IJ.createImage("t", t, 5, 3, c, z, f); };
                })(hc[0], hc[1], hc[2], hc[3]));
    }
    // `IJ.createHyperStack` (`:2364-2372`), which takes a bit depth instead of a type string
    // and is therefore always FILL_BLACK and always `IJ.COMPOSITE` where the other is
    // `IJ.COLOR` by default. Two doors onto one shape that disagree about the display mode.
    step("IJ.createHyperStack");
    var HB = [[1, 1, 1], [2, 1, 1], [2, 2, 2], [1, 3, 1], [3, 1, 2]];
    for (var bi8 = 0; bi8 < BITDEPTHS.length; bi8++) {
        for (var hbi = 0; hbi < HB.length; hbi++) {
            var g = HB[hbi];
            makeRow({group: "hyperbd", door: "IJ.createHyperStack", title: "t", bd: BITDEPTHS[bi8],
                     fill: "BLACK", w: 5, h: 3,
                     slices: g[0] + "/" + g[1] + "/" + g[2]},
                    (function (bd, c, z, f) {
                        return function () {
                            return IJ.createHyperStack("t", 5, 3, c, z, f, bd);
                        };
                    })(BITDEPTHS[bi8], g[0], g[1], g[2]));
        }
    }

    // ------------------------------------------------------------------ the seeded noise sweep
    // The fills that read the shared `Random`, at four seeds each, so the transcription of
    // `java.util.Random` is under assertion through the subject rather than only on its own.
    // A seed of 0 is here because `setSeed(0)` is the one value a "no seed" bug would produce,
    // and negative seeds because `noise` casts the double to `(int)` before `setSeed`.
    step("seeded noise");
    var SEEDS = [0, 1, 7, 99, 1234, -3, 2147483647, -2147483648];
    for (var bi9 = 0; bi9 < BITDEPTHS.length; bi9++) {
        for (var sdi = 0; sdi < SEEDS.length; sdi++) {
            for (var ns3 = 1; ns3 <= 2; ns3++) {
                makeRow({group: "noise", door: "createImage", title: "n", bd: BITDEPTHS[bi9],
                         fill: "NOISE", opts: 3, seed: SEEDS[sdi],
                         w: 5, h: 4, slices: ns3},
                        (function (bd, ns) {
                            return function () {
                                return NewImage.createImage("n", 5, 4, ns, bd, 3);
                            };
                        })(BITDEPTHS[bi9], ns3));
            }
        }
    }
    // **The control that makes "seeded" mean something**: the same call twice with no seed
    // between them. If these two rows ever agree, the seeding column is measuring nothing.
    for (var un = 0; un < 2; un++) {
        makeRow({group: "noise", door: "createImage", title: "n", bd: 8, fill: "NOISE", opts: 3,
                 seed: "-", w: 5, h: 4, slices: 1, note: "unseeded control " + un},
                function () { return NewImage.createImage("n", 5, 4, 1, 8, 3); });
    }
    // And the seeded repeat, which is the other half of the control.
    for (var rp = 0; rp < 2; rp++) {
        makeRow({group: "noise", door: "createImage", title: "n", bd: 8, fill: "NOISE", opts: 3,
                 seed: 1234, w: 5, h: 4, slices: 1, note: "seeded repeat " + rp},
                function () { return NewImage.createImage("n", 5, 4, 1, 8, 3); });
    }

    // ------------------------------------------------------------------ java.util.Random
    // **The generator itself, as exact bit patterns.** The noise fills are a function of this
    // stream, so a disagreement in a noisy digest has two possible homes; these rows put the
    // stream under assertion on its own. `Double.doubleToRawLongBits` rather than a printed
    // double, because `nextGaussian` ends in `StrictMath.sqrt(-2*StrictMath.log(s)/s)` and
    // whether Python's libm agrees with fdlibm in the last bit is a question this reference
    // exists to answer rather than to assume.
    step("java.util.Random");
    var RSEEDS = [0, 1, 7, 42, 99, 1234, -1, -3, 123456789, 2147483647, -2147483648];
    for (var ri = 0; ri < RSEEDS.length; ri++) {
        var s = RSEEDS[ri];
        var rd = new Random(); rd.setSeed(s);
        var dd = [];
        for (var k = 0; k < 12; k++)
            dd.push(java.lang.Long.toHexString(Double.doubleToRawLongBits(rd.nextDouble())));
        var rg = new Random(); rg.setSeed(s);
        var gg = [];
        for (var k2 = 0; k2 < 12; k2++)
            gg.push(java.lang.Long.toHexString(Double.doubleToRawLongBits(rg.nextGaussian())));
        var rn = new Random(); rn.setSeed(s);
        var nn = [];
        for (var k3 = 0; k3 < 12; k3++) nn.push(String(rn.nextInt()));
        row({group: "random", door: "java.util.Random", seed: s, outcome: "OK",
             firstrow: dd.join(","), out_md5: gg.join(","), answer: nn.join(","),
             log: "-", error: "-"});
    }
    // `setSeed` clears `haveNextNextGaussian` (`Random.java`'s own contract), so a reseed
    // between two `nextGaussian` calls **discards** the cached second value of the pair. A
    // transcription that kept it would agree with every row above and disagree here.
    var rr = new Random(); rr.setSeed(1234);
    var pair1 = Double.doubleToRawLongBits(rr.nextGaussian());
    rr.setSeed(1234);
    var pair2 = Double.doubleToRawLongBits(rr.nextGaussian());
    var rr2 = new Random(); rr2.setSeed(1234);
    rr2.nextGaussian();
    var pair3 = Double.doubleToRawLongBits(rr2.nextGaussian());
    row({group: "random", door: "setSeed clears the pair", seed: 1234, outcome: "OK",
         firstrow: java.lang.Long.toHexString(pair1),
         out_md5: java.lang.Long.toHexString(pair2),
         answer: java.lang.Long.toHexString(pair3),
         note: "first / after reseed / second of the pair", log: "-", error: "-"});

    // ------------------------------------------------------------------ StrictMath.log
    // **Directed inputs, because `nextGaussian` reaches three of fdlibm's branches and no
    // more.** #93's mutation pass is what asked for this group: mutants on the sqrt(2)/2 split
    // constant, on the `|f| < 2**-20` short series and on the `i>0`/`i<=0` grouping all
    // **survived** the 132 gaussian patterns, because `s = v1*v1 + v2*v2` for uniform `v1`,
    // `v2` never lands in those arms. Reading a survivor as a claim about the *specimens* first
    // (#85's rule), the answer is to widen the reference rather than to name the gap — the
    // instrument is `jjs` and a row costs nothing.
    //
    // The inputs are given as **raw bit patterns** so each one is exactly the double it means:
    // three straddling the mantissa where `hx + 0x95F64` crosses `0x100000`, six within
    // 2**-20 of 1.0 on both sides, six on the two ends of the `[0x6147A, 0x6B851]` interval
    // test, and ten ordinary values including two subnormals, which are the only inputs that
    // reach the `k -= 54` scale-up.
    step("StrictMath.log");
    var LOG_CASES = [
        ["split hx=0x6a09b", "0x3ff6a09b00000000"],
        ["split hx=0x6a09c", "0x3ff6a09c00000000"],
        ["split hx=0x6a09d", "0x3ff6a09d00000000"],
        ["nearone exact", "0x3ff0000000000000"],
        ["nearone +2**-25", "0x3ff0000008000000"],
        ["nearone -2**-25", "0x3feffffff0000000"],
        ["nearone +2**-21", "0x3ff0000080000000"],
        ["nearone -2**-21", "0x3fefffff00000000"],
        ["nearone +2**-19", "0x3ff0000200000000"],
        ["fork hx=0x6147a", "0x3ff6147a00000000"],
        ["fork hx=0x61479", "0x3ff6147900000000"],
        ["fork hx=0x6b851", "0x3ff6b85100000000"],
        ["fork hx=0x6b852", "0x3ff6b85200000000"],
        ["fork hx=0xfffff", "0x3fffffff00000000"],
        ["plain 0.5", "0x3fe0000000000000"],
        ["plain 2.0", "0x4000000000000000"],
        ["plain 3.0", "0x4008000000000000"],
        ["plain 1e-300", "0x01a56e1fc2f8f359"],
        ["plain 1e300", "0x7e37e43c8800759c"],
        ["subnormal 1e-320", "0x00000000000007e8"],
        ["subnormal 5e-324", "0x0000000000000001"],
        ["plain 0.75", "0x3fe8000000000000"],
        ["plain 0.9999999", "0x3fefffffca501acb"],
        ["plain 1.0000001", "0x3ff000001ad7f29b"],
        // **Eight inputs found by searching, not by choosing** — and the search is the point.
        // The tidy candidates above *reach* the sqrt(2)/2 split and the `|f| < 2**-20` short
        // series, and at every one of them the two arms agree to the last bit, so mutants on
        // both still survived. The separating inputs are rarer than that: at the split it takes
        // a **low word** of all ones as well as the boundary mantissa, and the short series
        // disagrees with the general path on only about **44 doubles in 200,000** sampled
        // across the band it owns. So the rule is: reaching a branch is not the same as
        // separating it, and the way to find the second is to apply the mutation and search.
        //
        // **And a boundary has two sides.** `i = (hx + 0x95F64) & 0x100000` fires for
        // `hx >= 0x6a09c`, so moving the constant *down* one moves the branch at `hx=0x6a09c`
        // and moving it *up* one moves the branch at `hx=0x6a09b` — two mutants, two disjoint
        // separating sets, and the first input below kills only the first of them. The `upsplit`
        // rows are the other side: mantissa `0x6a09b` with a *small* low word, where the low
        // word decides which way the last bit falls (`...57fd` against `...57fc` on the first,
        // `...581e` against `...581f` on the second — the error is one ulp in either
        // direction). One boundary, one constant, and it still took two searches.
        ["split lowbits", "0x3ff6a09cffffffff"],
        ["upsplit lowbits 5", "0x3ff6a09b00000005"],
        ["upsplit lowbits 11", "0x3ff6a09b00000011"],
        // **The `fork` rows above sit on the boundary, which is the worst place to look.**
        // `i>0` and `i<=0` choose between two groupings that are algebraically equal and round
        // differently, and a mutant swapping them survived all five `fork` rows — because on the
        // boundary the two formulas are as close as they ever get. Sampled across the *interior*
        // instead, they disagree on 708 of 16,324 doubles: **4%**, not rare at all, just nowhere
        // near where a boundary test looks. So for a *rounding* difference the branch's edge is
        // the least informative input there is, and these three come from the middle of each
        // region — one from the `hfsq` side, two from the `s*(f-r)` side, and the last of the
        // three is the one whose last bit falls the other way.
        ["grouping middle", "0x3ff6181200000000"],
        ["grouping ends", "0x3ff02a2a00000000"],
        ["grouping ends down", "0x3ff0c9c97fffffff"],
        ["shortseries 1", "0x3ff000008e3e16e3"],
        ["shortseries 2", "0x3ff00000d05c4293"],
        ["shortseries 3", "0x3ff0000085c5ed4e"],
        ["shortseries 4", "0x3ff00000b7c7d069"],
        ["shortseries 5", "0x3ff00000dd2723c9"]
    ];
    var StrictMath = Java.type("java.lang.StrictMath");
    var Long = Java.type("java.lang.Long");
    for (var li = 0; li < LOG_CASES.length; li++) {
        var raw = Long.parseUnsignedLong(LOG_CASES[li][1].substring(2), 16);
        var x = Double.longBitsToDouble(raw);
        row({group: "strictlog", door: "StrictMath.log", arg: LOG_CASES[li][0],
             outcome: "OK",
             firstrow: LOG_CASES[li][1],
             answer: java.lang.Long.toHexString(
                 Double.doubleToRawLongBits(StrictMath.log(x))),
             // `Math.log` beside it, because the two are **allowed** to differ — the JLS gives
             // `Math` a 1 ulp licence and HotSpot answers it with an intrinsic. A row where they
             // disagree is the measurement that says which one a transcription must follow.
             note: "Math.log=" + java.lang.Long.toHexString(
                 Double.doubleToRawLongBits(java.lang.Math.log(x))),
             log: "-", error: "-"});
    }

    // ------------------------------------------------------------------ ByteProcessor.noise
    // **The rejection loop's two bounds, which `NewImage` cannot reach.** `fillNoiseByte`
    // offsets a zeroed plane to 127 and draws at sd 31, which is four sigma from either end —
    // so `v>=0 && v<=255` almost never rejects, and mutants that clamped instead of redrawing
    // or made the bound exclusive both survived. Driving `ByteProcessor.noise` **directly** on
    // a pre-filled plane is the same method with a specimen that reaches the branch, which is
    // what #85's caution asks for: read a survivor as a claim about the specimens first.
    //
    // 255 at sd 90 rejects hard at the top, 0 at sd 90 at the bottom, 128 at sd 200 at both,
    // and **255 at sd 1** is the one that separates `<=255` from `<255`, because a draw of
    // exactly 0 is then common and lands the pixel back on the bound.
    step("ByteProcessor.noise");
    var ByteProcessor = Java.type("ij.process.ByteProcessor");
    var BP_CASES = [[255, 90], [0, 90], [128, 200], [255, 1], [0, 1], [255, 40], [1, 3]];
    for (var bpi = 0; bpi < BP_CASES.length; bpi++) {
        for (var bps = 0; bps < 3; bps++) {
            var seedv = [1234, 99, 7][bps];
            var bp = new ByteProcessor(5, 4);
            bp.add(BP_CASES[bpi][0] | 0);
            ImageProcessor.setRandomSeed(seedv);
            bp.noise(BP_CASES[bpi][1]);
            var px = bp.getPixels();
            var vals = [];
            for (var pxi = 0; pxi < px.length; pxi++) vals.push(px[pxi] & 255);
            row({group: "bpnoise", door: "ByteProcessor.noise",
                 arg: "fill=" + BP_CASES[bpi][0] + " sd=" + BP_CASES[bpi][1],
                 seed: seedv, w: 5, h: 4, outcome: "OK",
                 firstrow: vals.join(","),
                 out_md5: md5OfBytes(px),
                 log: "-", error: "-"});
        }
    }

    // ------------------------------------------------------------------ savePreferences
    // The five keys, read off the statics the dialog last wrote. Driven here rather than in the
    // dialog launch because the windowless sweep never touches a static, so this row records
    // the **field initialisers** — which are `Prefs.getInt(key, default)` against a `Prefs`
    // nothing has loaded, and therefore the defaults.
    step("savePreferences");
    var props = new Properties();
    NewImage.savePreferences(props);
    var keys = ["new.type", "new.fill", "new.width", "new.height", "new.slices"];
    var kv = [];
    for (var ki = 0; ki < keys.length; ki++) kv.push(keys[ki] + "=" + props.get(keys[ki]));
    row({group: "prefs", door: "savePreferences", outcome: "OK",
         answer: kv.join(" "), note: "size=" + props.size(), log: "-", error: "-"});

    step("done: " + rows.length + " rows");
}

// ==================================================================
//                       the showDialog launch
// ==================================================================

var DIALOG_COLUMNS = ["group", "options", "presetType", "presetFill", "answer",
                      "gwidth", "gheight", "gslices", "gtype", "gfill",
                      "name", "staticWidth", "staticHeight", "staticSlices",
                      "staticType", "staticFillWith", "canceled", "log", "error", "note"];

function dialogSweep() {
    // **The thread has to be named `Run$_…` before anything constructs a dialog.** See the
    // header: `Macro.getOptions()` reads the name, so without this the options table is
    // written and never read and `showDialog` opens a real modal window.
    java.lang.Thread.currentThread().setName("Run$_new_image_reference");

    var SHOW = NewImage.class.getDeclaredMethod("showDialog");
    SHOW.setAccessible(true);
    var UF = Unsafe.class.getDeclaredField("theUnsafe");
    UF.setAccessible(true);
    var UNSAFE = UF.get(null);

    function field(name) {
        var f = NewImage.class.getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }
    var STATICS = ["name", "staticWidth", "staticHeight", "staticSlices", "staticType",
                   "staticFillWith"];
    var GS = ["gwidth", "gheight", "gslices", "gtype", "gfill"];

    var drows = [];
    function drow(o) {
        var line = [];
        for (var i = 0; i < DIALOG_COLUMNS.length; i++) {
            var v = o[DIALOG_COLUMNS[i]];
            line.push(v === undefined || v === null ? "-"
                      : String(v).replace(/[\r\n]+/g, "\\n").replace(/\t/g, "\\t"));
        }
        drows.push(line.join("\t"));
        write(OUT, [DIALOG_COLUMNS.join("\t")].concat(drows));
    }

    // `NewImage`'s only constructor runs `openImage()`, which would `show()` a window. So the
    // instance is allocated **without** running it, and `showDialog` is driven alone — which
    // is the same trick #94 used to reach a `protected` dialog builder, one rung further out.
    function drive(tag, options, presetType, presetFill, note) {
        if (presetType !== undefined) field("staticType").setInt(null, presetType);
        if (presetFill !== undefined) field("staticFillWith").setInt(null, presetFill);
        clearLog();
        drainError();
        Macro.setOptions(options);
        var inst = UNSAFE.allocateInstance(NewImage.class);
        var answer;
        var canceled = "-";
        try {
            answer = String(SHOW.invoke(inst, new (Java.type("java.lang.Object[]"))(0)));
        } catch (e) {
            var c = null;
            try { c = e.getCause(); } catch (ig) { c = null; }
            var t = c === null ? e : c;
            var at = "";
            try {
                var tr = t.getStackTrace();
                if (tr !== null && tr.length > 0)
                    at = " at " + tr[0].getClassName() + "." + tr[0].getMethodName()
                         + ":" + tr[0].getLineNumber();
            } catch (ig2) { at = ""; }
            answer = "THREW " + t.getClass().getName()
                     + (t.getMessage() === null ? "" : ": " + t.getMessage()) + at;
        }
        Macro.setOptions(null);
        var o = {group: tag, options: options, answer: answer, canceled: canceled,
                 presetType: presetType === undefined ? "-" : presetType,
                 presetFill: presetFill === undefined ? "-" : presetFill,
                 note: note === undefined ? "-" : note};
        for (var i = 0; i < GS.length; i++) o[GS[i]] = String(field(GS[i]).get(inst));
        for (var j = 0; j < STATICS.length; j++) o[STATICS[j]] = String(field(STATICS[j]).get(null));
        o.log = readLog();
        o.error = readError();
        drow(o);
    }

    // The five fields, one row per thing the parse can do. The type parse is **not** the
    // inverse of the Choice list it was built from: `startsWith("8")`, `startsWith("16")`,
    // `endsWith("RGB")||endsWith("rgb")`, else GRAY32 (`:419-426`) — so `"32-bit"` reaches
    // GRAY32 through the `else` and a lowercase `"rgb"` has its own arm that the dialog's own
    // list can never produce.
    var CASES = [
        ["plain", "name=Untitled type=8-bit fill=Black width=7 height=5 slices=1"],
        ["plain", "name=Foo type=16-bit fill=Ramp width=9 height=4 slices=3"],
        ["plain", "name=N type=32-bit fill=Noise width=4 height=4 slices=1"],
        ["plain", "name=R type=RGB fill=White width=4 height=4 slices=1"],
        ["typeparse", "name=R type=rgb fill=White width=4 height=4 slices=1"],
        ["typeparse", "name=R type=32-bit fill=White width=4 height=4 slices=1"],
        ["typeparse", "name=R type=8 fill=White width=4 height=4 slices=1"],
        ["typeparse", "name=R type=16 fill=White width=4 height=4 slices=1"],
        ["typeparse", "name=R type=nonsense fill=White width=4 height=4 slices=1"],
        ["typeparse", "name=R type=RGB-ish fill=White width=4 height=4 slices=1"],
        ["fillparse", "name=R type=8-bit fill=White width=4 height=4 slices=1"],
        ["fillparse", "name=R type=8-bit fill=Ramp width=4 height=4 slices=1"],
        ["fillparse", "name=R type=8-bit fill=Noise width=4 height=4 slices=1"],
        ["clamp", "name=Z type=8-bit fill=Black width=4 height=4 slices=0"],
        ["clamp", "name=Z type=8-bit fill=Black width=4 height=4 slices=-5"],
        ["clamp", "name=Z type=8-bit fill=Black width=0 height=4 slices=1"],
        ["clamp", "name=Z type=8-bit fill=Black width=4 height=0 slices=1"],
        ["clamp", "name=Z type=8-bit fill=Black width=-3 height=4 slices=1"],
        ["clamp", "name=Z type=8-bit fill=Black width=0 height=0 slices=1"],
        ["truncate", "name=Z type=8-bit fill=Black width=7.9 height=5.2 slices=2.8"],
        ["truncate", "name=Z type=8-bit fill=Black width=-0.5 height=5 slices=1"],
        ["missing", "type=8-bit fill=Black width=4 height=4 slices=1"],
        ["missing", "name=Z fill=Black width=4 height=4 slices=1"],
        ["missing", "name=Z type=8-bit width=4 height=4 slices=1"],
        ["missing", "name=Z type=8-bit fill=Black height=4 slices=1"]
    ];
    for (var ci = 0; ci < CASES.length; ci++) drive(CASES[ci][0], CASES[ci][1]);

    // The two clamps at the top of `showDialog`, with an out-of-range static preset. The type
    // clamp is benign — `staticType = GRAY8` and `types[0]` exists. **The fill clamp is not:**
    // `if (staticFillWith<OLD_FILL_WHITE||staticFillWith>FILL_NOISE) staticFillWith =
    // FILL_WHITE;` sets it to **4**, and `fill` is a four-element array, so `fill[4]` at `:410`
    // throws `ArrayIndexOutOfBoundsException` before the dialog is built. A guard that turns an
    // out-of-range preference into a guaranteed exception — and it leaves the static at 4, so
    // every later open throws too.
    var PRESET_TYPES = [-1, 0, 1, 2, 3, 4, 9];
    for (var pti = 0; pti < PRESET_TYPES.length; pti++)
        drive("typeclamp", "name=Z type=8-bit fill=Black width=4 height=4 slices=1",
              PRESET_TYPES[pti], 1, "staticType preset");
    var PRESET_FILLS = [-1, 0, 1, 2, 3, 4, 5, 9];
    for (var pfi = 0; pfi < PRESET_FILLS.length; pfi++)
        drive("fillclamp", "name=Z type=8-bit fill=Black width=4 height=4 slices=1",
              0, PRESET_FILLS[pfi], "staticFillWith preset");

    // `savePreferences` after the sweep, so the keys are read off statics a dialog has written
    // rather than off the field initialisers.
    var props2 = new Properties();
    NewImage.savePreferences(props2);
    var ks = ["new.type", "new.fill", "new.width", "new.height", "new.slices"];
    var kvs = [];
    for (var kj = 0; kj < ks.length; kj++) kvs.push(ks[kj] + "=" + props2.get(ks[kj]));
    drive("final", "name=End type=8-bit fill=Black width=11 height=13 slices=2");
    var props3 = new Properties();
    NewImage.savePreferences(props3);
    var kvs3 = [];
    for (var kk = 0; kk < ks.length; kk++) kvs3.push(ks[kk] + "=" + props3.get(ks[kk]));
    drow({group: "prefs", options: "-", answer: kvs3.join(" "),
          note: "savePreferences after the sweep; before it was " + kvs.join(" "),
          log: "-", error: "-"});

    // **The one arm the macro door cannot reach, named rather than omitted.**
    // `GenericDialog.show` calls `dispose()` under macro options (`:1509-1512`) and never sets
    // `wasCanceled`, so `showDialog`'s `if (gd.wasCanceled()) return false` (`:415-416`) has no
    // route here. #94 transcribed that method — it is the getter with the `Macro.abort()` side
    // effect — so PyFiji's own test drives the arm directly and this row says why the
    // reference cannot.
    drow({group: "unreachable", options: "-", answer: "NO INSTRUMENT",
          note: "wasCanceled(): GenericDialog.show disposes under macro options "
                + "(:1509-1512), so the cancel arm of showDialog:415-416 has no macro route",
          log: "-", error: "-"});

    System.out.println("dialog rows: " + drows.length);
}

// ==================================================================
//                        the out-of-memory launch
// ==================================================================

// `createStack`'s `catch(OutOfMemoryError)` (`:114-117`) is the arm the main sweep cannot
// afford: with the `CHECK_AVAILABLE_MEMORY` bit clear it allocates until the heap is gone, and
// this desktop's heap is 26 GB. Run in a **small** JVM instead —
//
//   "…/jjs.exe" -J-Xmx256m -cp …/ij-1.54p.jar tools/new_image_reference.js -- oom
//
// **What this group is evidence about is narrower than it looks, and saying which half is
// which is the point.** `ImageStack.trim()` is a rule and is pinned exactly: it deletes
// `(int)Math.round(Math.log(nSlices)+1.0)` slices from the end (`ImageStack.java:386-392`) over
// the **natural** log, so 40 slices lose 5 and 1000 lose 8, and a reader who assumes log10 gets
// 3. Those rows are deterministic and diffable.
//
// The `oom` rows are not a rule. Whether `catch(OutOfMemoryError)` is even *reached* depends on
// where the heap runs out: the handler's own body allocates — `IJ.outOfMemory(imp.getTitle())`
// builds a message and reaches `IJ.error` — so on a tight heap the `OutOfMemoryError` escapes
// instead of being caught, and at `-Xmx64m` one row's error came out of **Nashorn's** class
// writer (`MethodWriter.visitLabel`), which is the instrument dying rather than the subject
// answering. So these rows record *what happened at a stated heap* and nothing more general,
// and PyFiji's own arm is a declared divergence: there is no JVM heap, `IJ.max_memory` reports
// physical RAM, and numpy raises `MemoryError` where ij1 catches an `Error`.
function oomSweep() {
    step("out-of-memory arm, -Xmx" + Math.round(HEAP_MAX / 1048576) + "m");
    var SHAPES = [[512, 512, 2000], [512, 512, 200], [256, 256, 4000], [64, 64, 4]];
    for (var bi = 0; bi < BITDEPTHS.length; bi++) {
        for (var si = 0; si < SHAPES.length; si++) {
            var s = SHAPES[si];
            makeRow({group: "oom", door: "createImage", title: "oom", bd: BITDEPTHS[bi], fill: "BLACK",
                     opts: 1, w: s[0], h: s[1], slices: s[2], note: "nocheck"},
                    (function (bd, w, h, n) {
                        return function () {
                            return NewImage.createImage("oom", w, h, n, bd, 1);
                        };
                    })(BITDEPTHS[bi], s[0], s[1], s[2]));
        }
        step("  oom bd=" + BITDEPTHS[bi]);
    }
    // `ImageStack.trim()` on its own, at the slice counts the rows above reach, because the
    // rule is `(int)Math.round(Math.log(nSlices)+1.0)` over the **natural** log and a reader
    // who assumes log10 gets 3 where ij1 gets 8.
    var COUNTS = [1, 2, 3, 4, 5, 8, 10, 20, 40, 100, 200, 1000];
    for (var ci = 0; ci < COUNTS.length; ci++) {
        (function (n) {
            var st = ImageStack.create(2, 2, n, 8);
            var before = st.size();
            st.trim();
            row({group: "trim", door: "ImageStack.trim", title: "", w: 2, h: 2, slices: n,
                 outcome: "OK", stacksize: String(st.size()),
                 answer: before + "->" + st.size(), log: "-", error: "-"});
        })(COUNTS[ci]);
    }
    step("done: " + rows.length + " rows");
}

// ==================================================================
//                              run
// ==================================================================

var HEAP_MAX = IJ.maxMemory();
if (DIALOG_MODE) dialogSweep();
else if (OOM_MODE) oomSweep();
else sweep();

// ------------------------------------------------------------------ ambient state, reading 3
var ENV_ROWS = [
    ["key", "value"],
    ["subject", "ij.gui.NewImage + ij.IJ's five createImage doors"],
    ["mode", DIALOG_MODE ? "showDialog (its own JVM)"
             : OOM_MODE ? "createStack's OutOfMemoryError arm (-J-Xmx64m)" : "windowless"],
    ["jar", "ij-1.54p.jar"],
    ["instrument", "jjs (bundled JRE), no Fiji running"],
    ["java.version", System.getProperty("java.version")],
    ["os.name", System.getProperty("os.name")],
    // #92's three readings. The middle one is the only one that can attribute a change to a
    // class resolution rather than to a measurement.
    ["Prefs.ijPrefs size before any Java.type", String(IJPREFS_BEFORE)],
    ["Prefs.ijPrefs size after all Java.type", String(IJPREFS_AFTER_TYPES)],
    ["Prefs.ijPrefs size after the sweep", String(IJPREFS_FIELD.get(null).size())],
    ["Prefs.props size before any Java.type", String(PROPS_BEFORE)],
    ["Prefs.props size after all Java.type", String(PROPS_AFTER_TYPES)],
    ["Prefs.props size after the sweep", String(PROPS_FIELD.get(null).size())],
    // The heap is here **once**, because it is what the `mem` group's masked message hides and
    // what would otherwise make those rows a measurement of this desktop.
    ["IJ.maxMemory() bytes", String(HEAP_MAX)],
    ["NewImage.FILL_BLACK/RAMP/NOISE/WHITE",
     NewImage.FILL_BLACK + "/" + NewImage.FILL_RAMP + "/" + NewImage.FILL_NOISE
     + "/" + NewImage.FILL_WHITE],
    ["NewImage.CHECK_AVAILABLE_MEMORY/SIGNED_INT",
     NewImage.CHECK_AVAILABLE_MEMORY + "/" + NewImage.SIGNED_INT],
    ["NewImage.GRAY8/GRAY16/GRAY32/RGB",
     NewImage.GRAY8 + "/" + NewImage.GRAY16 + "/" + NewImage.GRAY32 + "/" + NewImage.RGB],
    ["IJ.COMPOSITE/COLOR/GRAYSCALE",
     IJ.COMPOSITE + "/" + IJ.COLOR + "/" + IJ.GRAYSCALE],
    ["rows", String(rows.length)],
    ["WHAT AGREED WITH THIS TABLE",
     "nothing yet — the pixel columns are this run's only witness. The generator's own "
     + "stream is pinned separately in the `random` group as raw bit patterns, so a "
     + "disagreement there is about java.util.Random and one in `noise` is about NewImage."]
];
var envLines = [];
for (var ei = 0; ei < ENV_ROWS.length; ei++) envLines.push(ENV_ROWS[ei].join("\t"));
write(ENV, envLines);
System.out.println("wrote " + OUT + " and " + ENV);

java.lang.Runtime.getRuntime().halt(0);
