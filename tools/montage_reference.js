// What ij1 makes of `Image > Stacks > Make Montage...`, measured by ij1 itself with no Fiji
// running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/montage_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/montage_reference.js
//   .venv/Scripts/python.exe tools/montage_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/montage-reference.tsv` and `-env.tsv`, which
// `tools/montage_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/montage-rows.md` ([#374](https://github.com/aseeber/PyFiji/issues/374)).
//
// WHAT IS BEING MEASURED, AND THE CLASS IS THREE OPERATIONS WIDE
// ==============================================================
// `MontageMaker` owns one pixel loop (`makeMontage2:207-227`) and everything in it is a call:
// `ImageProcessor.resize(int,int,boolean)` for the scale, `insert` for the paste, and `fill`
// for the background and for the border bars. What the class itself decides is (a) the cell
// geometry and the `break`, (b) which two colours those fills use -- and that is a **measured
// property of the input**, not a constant -- and (c) the calibration it divides afterwards.
//
// THE TWO COLOURS ARE CHOSEN BY A HISTOGRAM OF THE BOTTOM TWELVE ROWS
// ===================================================================
// `:178-185`: for a `ByteProcessor` or a `ColorProcessor` only, ij1 sets a ROI of
// `(0, stackHeight-12, stackWidth, 12)` on the **current** processor, takes `MODE`, and calls
// the background white when the mode is 200 or more -- then flips that again when the image
// has an inverting LUT. On a stack less than twelve rows high that origin is *negative* and
// `ImageProcessor.setRoi` clips it to the image (`:856-865`) rather than refusing, so the
// heuristic silently reads whatever rows there are. `s17` is nine rows high and is where that
// happens; `tall8` and `inv8` are sixteen and are where the flip does.
//
// A 16-bit or 32-bit stack never enters that branch at all, so its montage is white on black
// whatever it contains -- and the border bars are drawn in the **foreground** colour, because
// `:196-199` is the last `setColor` before `:228-237`.
//
// NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
// ==============================================================
// #89's rule, and this row is one where it decides a cell rather than being hygiene:
// `Toolbar.foregroundColor` is `Prefs.getColor(Prefs.FCOLOR, Color.white)` at its declaration
// (`Toolbar.java:102-103`), so a JVM that had read this machine's `IJ_Prefs.txt` would have
// measured the team's toolbar and called it ij1's default. Every specimen is built from a rule
// mirrored literally in the survey, `in_md5` is the join, and `prefs.loaded` in the env table
// is what says the run stayed clean.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
// is not a Java one (`Java.to`). `docs/agents/measuring.md` section 1 has the list.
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
var MontageMaker = Java.type("ij.plugin.MontageMaker");
var Toolbar = Java.type("ij.gui.Toolbar");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Color = Java.type("java.awt.Color");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var Objects_ = Java.type("java.util.Objects");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var JByte = Java.type("byte[]");
var Integer_ = Java.type("java.lang.Integer");
var Boolean_ = Java.type("java.lang.Boolean");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/montage-reference.tsv";
var ENV = REPO + "/docs/wayfinder/montage-env.tsv";

function step(msg) { System.out.println("[montage] " + msg); }

// The ambient state, read before anything else -- #89's rule in #426's sharper form: the
// witness is the **key set**, because a class's own static initialiser can write keys having
// read nothing. `Toolbar`'s reads two and writes none, which is the distinction.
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

Thread.currentThread().setName("Run$_montage");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection.
//
// Ten of the class's eleven fields are `private static` (`MontageMaker.java:13-20`), so a case
// that did not reset them would measure the cases before it as much as itself -- and `columns`
// is the one `:74` tests to decide whether to recompute the defaults at all, which makes the
// reset load-bearing rather than hygiene. `hyperstack` is a `private` instance field written
// only by `run` (`:29-31`), so the `montage` group sets it directly to reach
// `makeHyperstackMontage` without the click.
var STATIC_NAMES = ["columns", "rows", "first", "last", "inc", "borderWidth", "scale",
                    "label", "useForegroundColor", "saveID", "saveStackSize", "fontSize"];
var STATIC_FIELDS = {};
var STATIC_INITIAL = {};
for (var fi = 0; fi < STATIC_NAMES.length; fi++) {
    var sf = MontageMaker.class.getDeclaredField(STATIC_NAMES[fi]);
    sf.setAccessible(true);
    STATIC_FIELDS[STATIC_NAMES[fi]] = sf;
    STATIC_INITIAL[STATIC_NAMES[fi]] = sf.get(null);
}
var DEFAULT_FONT_SIZE_FIELD = MontageMaker.class.getDeclaredField("defaultFontSize");
DEFAULT_FONT_SIZE_FIELD.setAccessible(true);
var HYPERSTACK_FIELD = MontageMaker.class.getDeclaredField("hyperstack");
HYPERSTACK_FIELD.setAccessible(true);

// `private ImagePlus makeHyperstackMontage(...)`, `:249`. Package-private `drawLabel` at `:267`
// is never called from here -- its only caller is `makeMontage2`'s `labels` arm, which the
// `montage` group drives through the public method so the truncation loop runs where ij1 runs
// it.
var MAKE_HYPER = MontageMaker.class.getDeclaredMethod(
    "makeHyperstackMontage", ImagePlus.class, java.lang.Integer.TYPE, java.lang.Integer.TYPE,
    java.lang.Double.TYPE, java.lang.Integer.TYPE, java.lang.Integer.TYPE,
    java.lang.Boolean.TYPE);
MAKE_HYPER.setAccessible(true);

// The toolbar's four statics. `foregroundColor`/`backgroundColor` are initialised from `Prefs`
// (`Toolbar.java:102-103`) and the two `double`s from `Double.NaN` (`:104-105`); the montage
// reads all four and writes none, so the only way to grade the non-NaN arm is to plant it.
var TB_NAMES = ["foregroundColor", "backgroundColor", "foregroundValue", "backgroundValue"];
var TB_FIELDS = {};
var TB_INITIAL = {};
for (var ti = 0; ti < TB_NAMES.length; ti++) {
    var tf = Toolbar.class.getDeclaredField(TB_NAMES[ti]);
    tf.setAccessible(true);
    TB_FIELDS[TB_NAMES[ti]] = tf;
    TB_INITIAL[TB_NAMES[ti]] = tf.get(null);
}
function setToolbar(fg, bg, fgv, bgv) {
    TB_FIELDS["foregroundColor"].set(null, fg === null ? TB_INITIAL["foregroundColor"] : fg);
    TB_FIELDS["backgroundColor"].set(null, bg === null ? TB_INITIAL["backgroundColor"] : bg);
    TB_FIELDS["foregroundValue"].set(null, fgv);
    TB_FIELDS["backgroundValue"].set(null, bgv);
}

// `IJ.macroRunning` is `private static` (`IJ.java:69`) and `ImagePlus.show()` reads it through
// `IJ.isMacro()`: with it set and no ImageJ instance, `show()` takes the `setTempCurrentImage`
// arm (`ImagePlus.java:1123-1131`) and never builds a window. That is the whole reason the
// `run` group can drive the real door on this desktop.
var MACRO_RUNNING = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING.setAccessible(true);
function setMacroRunning(v) { MACRO_RUNNING.set(null, v); }

// `IJ.error(title, msg)` ends in `Macro.abort()` for any non-null title (`IJ.java:843`, `:852`)
// and `MontageMaker.error` passes one (`:264`), so both refusal arms leave a static this script
// has to put back -- it does not throw here (the throw is gated on a thread name ending in
// `Macro$`, `Macro.java:74`) and it would otherwise ride into every case after it.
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
    setToolbar(null, null, Double_.NaN, Double_.NaN);
    resetErrors();
    setOptions(null);
    setMacroRunning(false);
    WindowManager.setTempCurrentImage(null);
    clearForeignPrefs();
}

// ---------------------------------------------------------------------------
// The specimens.
//
// `[bits, slices, h, w, nc, nz, nt, invertedLut]`, with the pixel at (slice, x, y) given by the
// rule in `valueAt` below. **Rules rather than fill rectangles**, mirrored character for
// character in the survey; `in_md5` is what says the two agree.
//
//   s17    8-bit, 17 slices, 12x9. The count and the aspect
//          `docs/wayfinder/command-effects.tsv:184` measured, shrunk. **Nine rows high**, so
//          `:179`'s `setRoi(0, -3, 12, 12)` is the clipped case.
//   s16    16-bit, 16 slices, 10x8. A perfect square, so `:77`'s remainder is zero and
//          `columns` stays at `sqrt(n)`; and 16-bit, so the whole `whiteBackground` branch is
//          skipped and the montage is white-on-black however bright the pixels are.
//   f6     32-bit, 6 slices, 8x6, carrying a quiet NaN with a payload, both infinities and a
//          negative zero -- the values a downsize table and a `fill` have never been handed
//          here, and the first float pixels to reach `ImageProcessor.resize`'s averaging arm.
//   rgb4   RGB, 4 slices, 7x5. `ColorProcessor` takes `:178`'s branch **and** `getBestIndex`
//          returns 0 for it (`ColorProcessor.java:1404-1406`), so the colour written is
//          `color.getRGB()` and not a LUT index.
//   tall8  8-bit, 5 slices, 6x16. Sixteen rows, so the ROI is unclipped, and its bottom twelve
//          are 210 -- mode 210, which is >= 200, so the background comes out **white**.
//   inv8   the same pixels under an inverting LUT, which is `:183-184` flipping it back.
//   one    a single image. `:25-28`'s refusal, which is before everything.
//   hyperc 8-bit, 2 channels x 3 z. `run` sets `hyperstack` and `makeHyperstackMontage` splits,
//          montages each channel and merges.
//   hyper5 2c x 2z x 2t. `:32-35`'s second refusal -- the one about a shape, not a size.
//   cal8   8-bit, 6 slices, 8x6, and the only **calibrated** one. `:240-242` divides the
//          montage's own pixel width and height by the scale, and `cal.scaled()` is false on
//          every other specimen here -- so without this one those two statements are dead and
//          `setCalibration`'s copy (`ImagePlus.java:2747`) is untested.
var SPECIMENS = {
    "s17": [8, 17, 9, 12, 1, 17, 1, false],
    "s16": [16, 16, 8, 10, 1, 16, 1, false],
    "f6": [32, 6, 6, 8, 1, 6, 1, false],
    "rgb4": [24, 4, 5, 7, 1, 4, 1, false],
    "tall8": [8, 5, 16, 6, 1, 5, 1, false],
    "inv8": [8, 5, 16, 6, 1, 5, 1, true],
    "one": [8, 1, 6, 6, 1, 1, 1, false],
    "hyperc": [8, 6, 5, 6, 2, 3, 1, false],
    "hyper5": [8, 8, 5, 6, 2, 2, 2, false],
    "cal8": [8, 6, 6, 8, 1, 6, 1, false]
};
var SPECIMEN_ORDER = ["s17", "s16", "f6", "rgb4", "tall8", "inv8", "one", "hyperc", "hyper5",
                      "cal8"];

// `pixelWidth, pixelHeight, pixelDepth, unit` for the one calibrated specimen. Spelled here
// rather than in `SPECIMENS` because every other entry of that table is a shape and this is
// not one; the survey holds the same four numbers.
var CALIBRATED = {"cal8": [0.5, 0.25, 2.0, "micron"]};

// The four planted floats in `f6`, by `(slice, x, y)`. Spelled as raw bits because a NaN
// payload and a negative zero have no decimal form that survives either language's parser.
var F32_SPECIALS = {
    "1,0,0": 0x7FC0DEAD,          // a quiet NaN with a payload
    "2,1,0": 0x7F800000,          // +Infinity
    "3,2,0": 0xFF800000,          // -Infinity
    "4,3,0": 0x80000000           // -0.0, against the +0.0 the rule gives at (4,4,0)
};

function valueAt(name, s, x, y) {
    if (name === "f6") {
        var key = s + "," + x + "," + y;
        if (F32_SPECIALS[key] !== undefined)
            return Float_.intBitsToFloat(F32_SPECIALS[key] | 0);
        if (s === 4 && x === 4 && y === 0) return 0.0;
        return (s * 3) + (x * 0.25) - (y * 0.5);
    }
    if (name === "s16") return (s * 5419 + x * 97 + y * 13) % 65536;
    if (name === "rgb4") {
        // `0xAARRGGBB` with the alpha byte opaque, which is what a `ColorProcessor` holds.
        var r = (s * 53 + x * 11) % 256, g = (s * 29 + y * 17) % 256,
            b = (x * 37 + y * 23) % 256;
        return (0xFF000000 | (r << 16) | (g << 8) | b) | 0;
    }
    if (name === "tall8" || name === "inv8") {
        // The bottom twelve rows of a sixteen-row image, flat at 210 so the mode is 210 and
        // `:182`'s `>=200` is true without depending on how a tie is broken.
        if (y >= 4) return 210;
        return (s * 17 + x * 3 + y * 5) % 190;
    }
    if (name === "s17") return (s * 37 + x * 5 + y * 11) % 256;
    if (name === "cal8") return (s * 23 + x * 9 + y * 3) % 256;
    if (name === "one") return (x * 7 + y * 3) % 256;
    return (s * 29 + x * 3 + y * 5) % 256;            // hyperc, hyper5
}

function newProcessor(bits, w, h) {
    if (bits === 8) return new ByteProcessor(w, h);
    if (bits === 16) return new ShortProcessor(w, h);
    if (bits === 32) return new FloatProcessor(w, h);
    return new ColorProcessor(w, h);
}

// A descending grey ramp, which is what `ImagePlus.isInvertedLut` tests for
// (`ImagePlus.java:2478`'s `getRed(0)>getRed(255)`).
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
    if (CALIBRATED[name] !== undefined) {
        var c = CALIBRATED[name];
        var cal = imp.getCalibration();
        cal.pixelWidth = c[0];
        cal.pixelHeight = c[1];
        cal.pixelDepth = c[2];
        cal.setUnit(c[3]);
        imp.setCalibration(cal);
    }
    return imp;
}

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "w", "h", "nc", "nz", "nt", "params", "toolbar",
               "door", "state", "options", "in_md5", "outcome", "field", "value", "note"];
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

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python side
// recovers the same 64 bits.
function d2s(v) { return "" + Double_.toString(v); }

// **`"" + aJavaDouble` is not `Double.toString(it)` in Nashorn** -- the conversion goes through
// a JS number and prints `15` for `15.0`. Every reflected field goes through this.
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

// Every plane of an image, in stack order, as one digest. Java's own byte order throughout, so
// the Python side's `tobytes()` on a big-endian view is the same array.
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

function dims(imp) {
    return imp.getNChannels() + "," + imp.getNSlices() + "," + imp.getNFrames();
}

// Nine probes off the **first** plane of the montage, because a digest says "different" and
// nothing else: the four corners, the centre, and the four pixels either side of the first
// vertical border bar. `floatToRawIntBits` and not `floatToIntBits` -- `f6` carries a NaN with
// a payload precisely so that a NaN arriving by a different route can be told from the one that
// was planted, and the collapsing form would hide it.
function probes(imp) {
    var ip = imp.getStack().getProcessor(1);
    var w = ip.getWidth(), h = ip.getHeight();
    var cx = (w / 2) | 0, cy = (h / 2) | 0;
    var pts = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1], [cx, cy],
               [cx, 0], [0, cy], [w - 1, cy], [cx, h - 1]];
    var out = [];
    for (var i = 0; i < pts.length; i++) {
        if (imp.getBitDepth() === 32)
            out.push("" + Float_.floatToRawIntBits(ip.getf(pts[i][0], pts[i][1])));
        else
            out.push("" + ip.get(pts[i][0], pts[i][1]));
    }
    return out.join(",");
}

var IN_MD5 = {};
for (var mi = 0; mi < SPECIMEN_ORDER.length; mi++)
    IN_MD5[SPECIMEN_ORDER[mi]] = digest(build(SPECIMEN_ORDER[mi]));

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
// `--measure` refuses the reference when `rows.threw` is not zero.
function emitThrew(base, e, expected) {
    base.outcome = expected ? "RAISED" : "THREW";
    base.field = "exception";
    base.value = ("" + e).split(":")[0].split("(")[0];
    row(base);
    if (expected) raisedCount++; else threwCount++;
}

function baseFor(group, name, extra) {
    var s = SPECIMENS[name];
    var b = {group: group, specimen: name, bits: s[0], w: s[3], h: s[2],
             nc: s[4], nz: s[5], nt: s[6], in_md5: IN_MD5[name]};
    if (extra) for (var k in extra) b[k] = extra[k];
    return b;
}

// Everything an output image can be asked, in one list, so the four groups grade the same cells
// and a divergence in one is a divergence in all of them.
function outputFields(out) {
    var cal = out.getCalibration();
    return [["title", "" + out.getTitle()],
            ["bitDepth", "" + out.getBitDepth()],
            ["w", "" + out.getWidth()],
            ["h", "" + out.getHeight()],
            ["dims", dims(out)],
            ["stackSize", "" + out.getStackSize()],
            ["dispMin", d2s(out.getDisplayRangeMin())],
            ["dispMax", d2s(out.getDisplayRangeMax())],
            ["isInvertedLut", "" + out.isInvertedLut()],
            ["out_md5", digest(out)],
            ["probe", probes(out)],
            ["calWidth", d2s(cal.pixelWidth)],
            ["calHeight", d2s(cal.pixelHeight)],
            ["calDepth", d2s(cal.pixelDepth)],
            ["calUnit", "" + cal.getUnit()],
            // `getProperty` and **not** `getProp`: `:244`'s `setProperty(String,Object)` writes
            // the `Hashtable properties` (`ImagePlus.java:2470-2478`) and `getProp` reads the
            // separate string map `imageProperties` added in 1.53. The first measured run read
            // the second store and answered `null` for a key the class had just written.
            ["info", jstr(out.getProperty("Info"))]];
}

// **`saveID` is reported as a predicate and not as a number**, and it is the one field of the
// twelve that has to be. `:62` stores `imp.getID()`, which is a counter
// (`ImagePlus.java:78`, assigned by `setID()`) whose value depends on how many images the JVM
// has made -- so the raw cell would grade PyFiji's allocator against ij1's and disagree on
// every case that ran. What the field is *for* is `:74`'s `imp.getID()==saveID` test, and that
// is a comparison; `runFields` adds `saveIDIsSource` for the other half of it.
function staticsFields() {
    var out = [];
    for (var i = 0; i < STATIC_NAMES.length; i++) {
        var v = STATIC_FIELDS[STATIC_NAMES[i]].get(null);
        if (STATIC_NAMES[i] === "saveID")
            out.push(["saveID", (v | 0) === 0 ? "0" : "nonzero"]);
        else
            out.push([STATIC_NAMES[i], jstr(v)]);
    }
    return out;
}

function saveIDIsSource(imp) {
    return "" + ((STATIC_FIELDS["saveID"].get(null) | 0) === imp.getID());
}

// ------------------------------------------------------------------ 1. statics
//
// `MontageMaker.java:13-20`. Ten `private static`s, a `private static final int` and a
// `private boolean`, and the only one of them with a non-Java-default initialiser is
// `fontSize`. Every constant in `ij1/montage_maker.py` is one of these.
step("statics");
resetStatics();
var sf0 = staticsFields();
sf0.push(["defaultFontSize", jstr(DEFAULT_FONT_SIZE_FIELD.get(null))]);
sf0.push(["hyperstack.initial", jstr(HYPERSTACK_FIELD.get(new MontageMaker()))]);
sf0.push(["Toolbar.foregroundColor", jstr(TB_INITIAL["foregroundColor"])]);
sf0.push(["Toolbar.backgroundColor", jstr(TB_INITIAL["backgroundColor"])]);
sf0.push(["Toolbar.foregroundValue", d2s(TB_INITIAL["foregroundValue"])]);
sf0.push(["Toolbar.backgroundValue", d2s(TB_INITIAL["backgroundValue"])]);
emit({group: "statics", door: "fields",
      note: "MontageMaker.java:13-21 -- ten statics, one final, one instance flag"}, sf0);

// ------------------------------------------------------------------ 2. montage
//
// `makeMontage2` is public and takes every parameter the dialog would have written, so this
// group is the pixel loop with the statics out of the way -- all but two of them.
// `useForegroundColor` (`:173`) and `fontSize` (`:200`) are still read from the class, which is
// why they are in `state` rather than in `params`.
//
// `params` is `columns/rows/scale/first/last/inc/border/labels`, and `toolbar` is
// `fg/bg/fgValue/bgValue` with `-` meaning *the declaration's own value*.
var PARAM_SETS = {
    "s17": [["5,4,1.0,1,17,1,0,false", "the recorded default click's geometry"],
            ["5,4,0.5,1,17,1,0,false", "width 6 < 200, so resize averages"],
            ["5,4,2.0,1,17,1,0,false", "upsizing: the averaging guard is >= on both axes"],
            ["5,4,1.0,1,17,1,3,false", "border bars, drawn in the FOREGROUND colour"],
            ["3,2,1.0,3,14,2,0,false", "first/last/inc, and 6 cells for 6 of 17 slices"],
            ["2,2,1.0,1,17,1,0,false", ":222-223 breaks with 13 slices unplaced"],
            ["5,4,0.25,1,17,1,2,false", "3px cells and a 2px border"],
            ["5,4,1.0,1,17,1,0,true", "labels -- ImageProcessor.drawString"],
            ["3,2,1.0,3,3,1,0,false", ":225's denominator is zero and Java's division is not"]],
    "s16": [["4,4,1.0,1,16,1,0,false", "16-bit: :178 is skipped, so white on black"],
            ["4,4,0.5,1,16,1,0,false", "a 16-bit averaging downsize"],
            ["4,4,1.0,1,16,1,2,false", "border bars on a 16-bit montage"],
            ["2,2,1.0,1,16,1,0,false", "the break again, on an even count"]],
    "f6": [["3,2,1.0,1,6,1,0,false", "NaN, both infinities and a -0.0 through insert"],
           ["3,2,0.5,1,6,1,0,false", "and through FloatProcessor.downsize"],
           ["3,2,2.0,1,6,1,0,false", "and through a bilinear upsize"],
           ["3,2,1.0,1,6,1,2,false", "fill over a float montage"]],
    "rgb4": [["2,2,1.0,1,4,1,0,false", "getBestIndex returns 0 and the colour is packed"],
             ["2,2,0.5,1,4,1,0,false", "an RGB averaging downsize, three channels"],
             ["2,2,1.0,1,4,1,2,false", "RGB border bars"]],
    "tall8": [["3,2,1.0,1,5,1,0,false", "mode 210 over the bottom twelve rows: white ground"],
              ["3,2,1.0,1,5,1,2,false", "so the border bars come out black"]],
    "inv8": [["3,2,1.0,1,5,1,0,false", ":183-184 flips the same mode back"],
             ["3,2,1.0,1,5,1,2,false", "and the bars with it"]],
    "cal8": [["3,2,1.0,1,6,1,0,false", "calibrated, and :241-242 divides by 1.0"],
             ["3,2,0.5,1,6,1,0,false", "at half scale the pixel size doubles"],
             ["3,2,2.0,1,6,1,0,false", "and at double scale it halves"]]
};
var MONTAGE_ORDER = ["s17", "s16", "f6", "rgb4", "tall8", "inv8", "cal8"];

// `useForegroundColor` and the four toolbar statics, as states. `-` is the declaration's own
// value and is the state every other case runs in.
var TOOLBAR_STATES = [
    ["false", "-", "the shipped toolbar, useForegroundColor false"],
    ["true", "-", ":174-175 reads Toolbar.getForegroundColor/getBackgroundColor"],
    ["true", "fg", "a coloured foreground, so getBestIndex weights the query"],
    ["false", "bgv", "Toolbar.backgroundValue set: :191-194 takes setGlobalBackgroundColor"],
    ["false", "both", "both values set, so neither fill goes through a Color"]
];
function applyToolbar(which) {
    if (which === "-") { setToolbar(null, null, Double_.NaN, Double_.NaN); return; }
    if (which === "fg") { setToolbar(new Color(200, 30, 30), new Color(20, 20, 90),
                                     Double_.NaN, Double_.NaN); return; }
    if (which === "bgv") { setToolbar(null, null, Double_.NaN, 7.0); return; }
    setToolbar(null, null, 251.0, 7.0);                      // "both"
}

function parseParams(s) {
    var p = s.split(",");
    return [parseInt(p[0], 10), parseInt(p[1], 10), parseFloat(p[2]), parseInt(p[3], 10),
            parseInt(p[4], 10), parseInt(p[5], 10), parseInt(p[6], 10), p[7] === "true"];
}

var montageCaseCount = 0;
step("montage");
for (var pi2 = 0; pi2 < MONTAGE_ORDER.length; pi2++) {
    var pname = MONTAGE_ORDER[pi2];
    var sets = PARAM_SETS[pname];
    for (var pj = 0; pj < sets.length; pj++) {
        // Only the first parameter set of each specimen is run through every toolbar state;
        // the rest run in the shipped one. The cross product would be four times the table for
        // one more relation, and `:171-199` reads the toolbar **before** the loop, so a colour
        // that is right on one geometry is right on all of them.
        var states = (pj === 0) ? TOOLBAR_STATES : [TOOLBAR_STATES[0]];
        for (var pk = 0; pk < states.length; pk++) {
            resetStatics();
            var st = states[pk];
            STATIC_FIELDS["useForegroundColor"].set(null, st[0] === "true");
            applyToolbar(st[1]);
            var mp = parseParams(sets[pj][0]);
            var mimp = build(pname);
            var mb = baseFor("montage", pname,
                             {door: "makeMontage2", params: sets[pj][0],
                              toolbar: st[0] + "/" + st[1], state: st[2],
                              note: pk === 0 ? sets[pj][1] : ""});
            montageCaseCount++;
            try {
                var mm = new MontageMaker();
                var out = mm.makeMontage2(mimp, mp[0], mp[1], mp[2], mp[3], mp[4], mp[5],
                                          mp[6], mp[7]);
                var mf = outputFields(out);
                // The source, read back **after** the call: `:179-181` sets and resets a ROI on
                // the input's own processor and `:169` hands it a calibration that `:240-242`
                // then divides, so "the input is unchanged" is a claim and not an axiom.
                mf.push(["srcDims", dims(mimp)]);
                mf.push(["src_md5", digest(mimp)]);
                mf.push(["srcCalWidth", d2s(mimp.getCalibration().pixelWidth)]);
                mf.push(["srcRoi", jstr(mimp.getProcessor().getRoi())]);
                emit(mb, mf);
            } catch (em) { emitThrew(mb, em, mp[7]); }
        }
    }
}
resetStatics();

// ------------------------------------------------------------------ 3. hyper
//
// `makeHyperstackMontage` (`:249-261`) is private and `run` is the only caller, so the field it
// branches on is set here rather than clicked. What it grades is that the montage of a
// multi-channel image is **n montages merged**, not one montage of the flat stack: the channel
// axis survives and the z axis becomes the grid.
step("hyper");
var HYPER_SETS = [["2,2,1.0,1,0,false", "3 z per channel into a 2x2 grid"],
                  ["3,1,1.0,1,0,false", "one row of three"],
                  ["2,2,0.5,1,0,false", "and the same halved"]];
var hyperCaseCount = 0;
for (var hi = 0; hi < HYPER_SETS.length; hi++) {
    resetStatics();
    var hp = HYPER_SETS[hi][0].split(",");
    var himp = build("hyperc");
    var hb = baseFor("hyper", "hyperc",
                     {door: "makeHyperstackMontage", params: HYPER_SETS[hi][0],
                      toolbar: "false/-", state: "hyperstack=true",
                      note: HYPER_SETS[hi][1]});
    hyperCaseCount++;
    try {
        var hmm = new MontageMaker();
        HYPERSTACK_FIELD.set(hmm, true);
        // **Every argument boxed by hand.** `Method.invoke` takes an `Object[]` and matches
        // the boxed type exactly; Nashorn hands a JS number over as a `java.lang.Double`, so
        // an unboxed `parseInt` reaches an `int` parameter as a Double and the call fails with
        // `IllegalArgumentException` before the method runs. Three cases said so.
        var hout = MAKE_HYPER.invoke(hmm, himp, Integer_.valueOf(parseInt(hp[0], 10)),
                                     Integer_.valueOf(parseInt(hp[1], 10)),
                                     Double_.valueOf(parseFloat(hp[2])),
                                     Integer_.valueOf(parseInt(hp[3], 10)),
                                     Integer_.valueOf(parseInt(hp[4], 10)),
                                     Boolean_.valueOf(hp[5] === "true"));
        var hf = outputFields(hout);
        hf.push(["srcDims", dims(himp)]);
        hf.push(["src_md5", digest(himp)]);
        emit(hb, hf);
    } catch (eh) { emitThrew(hb, eh, false); }
}
resetStatics();

// ------------------------------------------------------------------ 4. dialog
//
// `makeMontage(ImagePlus)` under macro options -- the whole of `:66-149`, which is the default
// computation, the dialog, the clamps and the call. **The macro arm forces four statics before
// the dialog and five after it** (`:88-93`, `:142-148`), and `columns=0` is the last of them,
// which is what makes `:74` recompute for the next image; but the *values* it forces are the
// fields' shown defaults, not the answers -- a macro that says `border=4` still gets 4 at
// `:121`. Both halves are graded.
var DIALOG_CASES = [
    ["s17", "columns=5 rows=4 scale=1", "the recorded macro, verbatim"],
    ["s17", "", "no keys at all: every field falls back to its own default text"],
    ["s17", "columns=3 rows=3 scale=1 first=2 last=9 increment=2", "a sub-range"],
    ["s17", "columns=5 rows=4 scale=1 border=4", ":89-92 zeroes the default, :121 reads the key"],
    ["s17", "columns=5 rows=4 scale=1 label font=18", "and the label arm through the macro"],
    ["s17", "columns=5 rows=4 scale=1 first=9 last=3", ":126-127 swaps a crossed pair for the lot"],
    ["s17", "columns=3 rows=2 scale=1 first=3 last=3", ":124-127 lets first==last past every clamp"],
    ["s17", "columns=5 rows=4 scale=1 increment=0 border=-3", ":123 and :128 clamp upward"],
    ["s17", "columns=5 rows=4 scale=x", ":129-132's invalidNumber refusal"],
    ["s16", "columns=4 rows=4 scale=1", "the second measured specimen's own geometry"],
    ["s16", "", "sqrt(16) is exact, so :77's remainder is zero"],
    ["f6", "columns=3 rows=2 scale=1", "a float montage through the door"],
    ["rgb4", "columns=2 rows=2 scale=1", "an RGB one"],
    ["tall8", "", "the defaults on a 6-wide image: :80-83 leaves scale at 1"],
    ["inv8", "", "and the inverting LUT's ground"],
    ["cal8", "columns=3 rows=2 scale=0.5", "a calibrated montage through the door"]
];
step("dialog");
for (var di = 0; di < DIALOG_CASES.length; di++) {
    resetStatics();
    var dname = DIALOG_CASES[di][0];
    var dopts = DIALOG_CASES[di][1];
    var dimp = build(dname);
    var db = baseFor("dialog", dname,
                     {door: "makeMontage(imp)", options: dopts === "" ? "(empty)" : dopts,
                      toolbar: "false/-", state: "macro", note: DIALOG_CASES[di][2]});
    try {
        setMacroRunning(true);
        setOptions(dopts);
        WindowManager.setTempCurrentImage(null);
        var dmm = new MontageMaker();
        dmm.makeMontage(dimp);
        setOptions(null);
        var front = WindowManager.getTempCurrentImage();
        var df = [["error", jstr(IJ.getErrorMessage())],
                  ["front", front === null ? "null" : "" + front.getTitle()]];
        var dstat = staticsFields();
        for (var dj = 0; dj < dstat.length; dj++) df.push(["static." + dstat[dj][0],
                                                           dstat[dj][1]]);
        if (front !== null) {
            var dof = outputFields(front);
            for (var dk = 0; dk < dof.length; dk++) df.push(dof[dk]);
        }
        df.push(["srcDims", dims(dimp)]);
        df.push(["src_md5", digest(dimp)]);
        emit(db, df);
    } catch (ed) { emitThrew(db, ed, false); }
    WindowManager.setTempCurrentImage(null);
}
resetStatics();

// ------------------------------------------------------------------ 5. run
//
// The click, end to end. `run("")` reads `WindowManager.getCurrentImage()`, refuses twice,
// decides `hyperstack`, and hands over. `setTempCurrentImage` is what `getCurrentImage` falls
// back to with no ImageJ instance (`WindowManager.java:78-84`), so the front image is set that
// way and read back the same way.
var RUN_CASES = [
    ["s17", "columns=5 rows=4 scale=1", "the row's own default click"],
    ["s17", "", "and with no options at all"],
    ["one", "", ":25-28 -- a single image is not a stack"],
    ["hyper5", "", ":32-35 -- a 5D hyperstack, which is about the shape"],
    ["hyperc", "columns=2 rows=2 scale=1", ":29-31 sets hyperstack and :136-137 splits"],
    ["s16", "columns=4 rows=4 scale=1", "a 16-bit click"],
    ["tall8", "", "the white-ground click"],
    ["cal8", "", "and the calibrated one"]
];
step("run");
for (var ri = 0; ri < RUN_CASES.length; ri++) {
    resetStatics();
    var rname = RUN_CASES[ri][0];
    var ropts = RUN_CASES[ri][1];
    var rimp = build(rname);
    var rb = baseFor("run", rname,
                     {door: "run(\"\")", options: ropts === "" ? "(empty)" : ropts,
                      toolbar: "false/-", state: "macro", note: RUN_CASES[ri][2]});
    try {
        setMacroRunning(true);
        WindowManager.setTempCurrentImage(rimp);
        setOptions(ropts);
        new MontageMaker().run("");
        setOptions(null);
        var rfront = WindowManager.getTempCurrentImage();
        var rf = [["error", jstr(IJ.getErrorMessage())],
                  ["front", rfront === null ? "null" : "" + rfront.getTitle()],
                  ["frontIsSource", "" + (rfront === rimp)],
                  ["saveIDIsSource", saveIDIsSource(rimp)]];
        var rstat = staticsFields();
        for (var rj = 0; rj < rstat.length; rj++) rf.push(["static." + rstat[rj][0],
                                                           rstat[rj][1]]);
        if (rfront !== null && rfront !== rimp) {
            var rof = outputFields(rfront);
            for (var rk = 0; rk < rof.length; rk++) rf.push(rof[rk]);
        }
        rf.push(["srcDims", dims(rimp)]);
        rf.push(["src_md5", digest(rimp)]);
        emit(rb, rf);
    } catch (er) { emitThrew(rb, er, false); }
    WindowManager.setTempCurrentImage(null);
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
for (var pi3 = 0; pi3 < PREF_KEYS_AFTER.length; pi3++) {
    var k0 = PREF_KEYS_AFTER[pi3];
    var seen0 = false;
    for (var pj3 = 0; pj3 < PREF_KEYS_BEFORE.length; pj3++) {
        if (PREF_KEYS_BEFORE[pj3] === k0) { seen0 = true; break; }
    }
    if (!seen0) foreign.push(k0);
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
// The witness is `before`, in the two halves #368 split it into: `Toolbar`'s static initialiser
// **reads** `Prefs` (`Toolbar.java:102-103`) and nothing here writes one, so `loaded` is the
// question that decides whether the toolbar cells are ij1's or this machine's, and `written`
// is the negative that says no case left a key for the next.
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("prefs.written", foreign.length === 0 ? "-" : foreign.join(","));
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("toolbar.foreground", jstr(TB_INITIAL["foregroundColor"]));
envRow("toolbar.background", jstr(TB_INITIAL["backgroundColor"]));
envRow("fontSize.initial", jstr(STATIC_INITIAL["fontSize"]));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("montageCases", montageCaseCount);
envRow("hyperCases", hyperCaseCount);
envRow("dialogCases", DIALOG_CASES.length);
envRow("runCases", RUN_CASES.length);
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
