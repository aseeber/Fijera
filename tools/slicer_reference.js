// What ij1 makes of `Image > Stacks > Reslice [/]...`, measured by ij1 itself with no Fiji
// running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/slicer_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/slicer_reference.js
//   .venv/Scripts/python.exe tools/slicer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/reslice-reference.tsv` and `-env.tsv`, which
// `tools/slicer_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/reslice-rows.md`
// ([#386](https://github.com/aseeber/PyFiji/issues/386)).
//
// NOTHING PUTS A WINDOW ON THIS DESKTOP, AND THE REAL DOOR IS DRIVEN
// =================================================================
// `Slicer.run(String)` is driven, not a seam below it. Two statements in it would otherwise
// build a peer and both are steered round by one flag:
//
//   * `showDialog:314`'s `gd.showDialog()` — answered by `Macro.setOptions` on a thread named
//     `Run$_reslice`, so `GenericDialog.showDialog` is `dispose(); return;`
//     (`GenericDialog.java:1509-1512`) and every `getNext*` reads the option string.
//   * `run:87`'s `imp2.show()` — `ImagePlus.java:496` is
//     `(IJ.isMacro() && ij==null) || Interpreter.isBatchMode()`, and with `IJ.macroRunning`
//     planted true and no ImageJ instance the arm is `WindowManager.setTempCurrentImage(this)`
//     and a return. That is `tools/montage_reference.js:158-162`'s precondition and the whole
//     reason the click itself can be measured here rather than a public method underneath it.
//
// `run:439`'s `drawLine` is the third and it is not steered — `IJ.isMacro()` is true, so
// `:436-437`'s `IJ.showProgress` arm is taken and the `Graphics2D` is never asked for.
//
// WHAT IS BEING MEASURED
// ======================
// Four groups. `reslice` is the output image — its shape, its calibration, its display range
// and an MD5 over every plane in stack order. `source` is what the click did to the image it
// was handed: whether the planted rectangle was deleted again, whether the *Avoid
// interpolation* calibration swap was undone, and ij1's last error message. `statics` is the
// four `private static`s plus `Prefs.avoidResliceInterpolation`, read once and read again
// after every case — a macro-driven click writes none of them (`:328-333` is inside
// `!macroRunning`) and the group is what says so. `size` drives `getOutputStackSize` by
// reflection, because `:741`'s dead store is otherwise only visible in a dialog label.
//
// THE PREFERENCES ARE NOT LOADED, AND THIS ROW OWNS A BIT OF THEM
// ==============================================================
// #89's rule in #426's sharper form — the witness is the key **set**. It is not hygiene here:
// `Prefs.avoidResliceInterpolation` is bit 29 of `prefs.options`, it is in ij1's own
// `defaultOptions` (`Prefs.java:552`), and `Slicer.java:29` reads it into the field that
// decides whether a reslice interpolates at all. A JVM that never ran `loadOptions` leaves the
// static at Java's **false** while the shipped word says true, so this script **plants** it per
// case instead of reading it, and `statics.avoidResliceInterpolation.initial` records what an
// unloaded JVM answered.
//
// NASHORN, ES5.1 — no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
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
var Slicer = Java.type("ij.plugin.Slicer");
var Calibration = Java.type("ij.measure.Calibration");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var Line = Java.type("ij.gui.Line");
var PolygonRoi = Java.type("ij.gui.PolygonRoi");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Double_ = Java.type("java.lang.Double");
var Integer_ = Java.type("java.lang.Integer");
var Boolean_ = Java.type("java.lang.Boolean");
var Objects_ = Java.type("java.util.Objects");
var JByte = Java.type("byte[]");
var JInt = Java.type("int[]");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/reslice-reference.tsv";
var ENV = REPO + "/docs/wayfinder/reslice-env.tsv";

function step(msg) { System.out.println("[reslice] " + msg); }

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

Thread.currentThread().setName("Run$_reslice");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection.
//
// Four `private static`s (`Slicer.java:20-23`) — the dialog's whole memory between clicks —
// plus `imp`, `nointerpolate` and `gLength`, which the `size` group has to plant because
// `getOutputStackSize` reads all three off the instance and its only live caller is a dialog.
var STATIC_NAMES = ["startAtS", "rotateS", "flipS", "sliceCountS"];
var STATIC_FIELDS = {};
var STATIC_INITIAL = {};
for (var fi = 0; fi < STATIC_NAMES.length; fi++) {
    var sf = Slicer.class.getDeclaredField(STATIC_NAMES[fi]);
    sf.setAccessible(true);
    STATIC_FIELDS[STATIC_NAMES[fi]] = sf;
    STATIC_INITIAL[STATIC_NAMES[fi]] = sf.get(null);
}
var IMP_F = Slicer.class.getDeclaredField("imp");
IMP_F.setAccessible(true);
var NOINTERP_F = Slicer.class.getDeclaredField("nointerpolate");
NOINTERP_F.setAccessible(true);
var GLENGTH_F = Slicer.class.getDeclaredField("gLength");
GLENGTH_F.setAccessible(true);
var SIZE_M = Slicer.class.getDeclaredMethod("getOutputStackSize", java.lang.Double.TYPE,
                                            java.lang.Double.TYPE, java.lang.Integer.TYPE);
SIZE_M.setAccessible(true);
var D2S_M = Slicer.class.getDeclaredMethod("d2s", java.lang.Double.TYPE);
D2S_M.setAccessible(true);

// `Prefs.avoidResliceInterpolation` is a plain `public static boolean` (`Prefs.java:142`)
// whose only writer outside `loadOptions` is `Slicer.showDialog:328`. Read once as the
// unloaded JVM's answer, then planted per case.
var AVOID_INITIAL = Prefs.avoidResliceInterpolation;

// `IJ.macroRunning` is `private static` (`IJ.java:69`) and `ImagePlus.show()` reads it through
// `IJ.isMacro()`; see the header.
var MACRO_RUNNING = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING.setAccessible(true);
function setMacroRunning(v) { MACRO_RUNNING.set(null, v); }

// `IJ.error(title, msg)` ends in `Macro.abort()` for any non-null title (`IJ.java:843`,
// `:852`) and both of `run`'s guards pass one, so a refused case leaves two statics behind.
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
    Prefs.avoidResliceInterpolation = false;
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
// `valueAt` — a **rule** rather than a fill-rectangle list, mirrored character for character
// in the survey, and `in_md5` is what says the two agree.
//
//   z8     8-bit, 7 slices of 6x5. The ordinary stack and the only specimen every option
//          string is driven against.
//   z16    16-bit, values above 255 so a byte-wide gather would be visible.
//   f32    32-bit, carrying a negative and a fractional value — the only specimen that
//          reaches `getInterpolatedValue` rather than `getInterpolatedPixel`.
//   rgb    24-bit. `getLine:625-628` masks the alpha off and smuggles the rest through a
//          `float`, so this specimen is where the output's alpha byte can be read.
//   one    a single image, 4x4. `run:62`'s guard lets it through with no selection and with
//          a rectangle, and refuses it with a line.
//   inv8   the same shape as `z8` under a descending grey ramp — `createOutputStack:469`'s
//          `setColorModel` is what has to carry it to the result.
//   hyz    2 channels x 3 z x 2 t. Four dimensions with `slices>1`, so `resliceHyperstack`.
//   tlap   2 channels x 1 z x 4 t. `:178-179` sends it to `resliceTimeLapseHyperstack`.
var SPECIMENS = {
    "z8": [8, 7, 5, 6, 1, 7, 1, false],
    "z16": [16, 5, 6, 5, 1, 5, 1, false],
    "f32": [32, 4, 5, 6, 1, 4, 1, false],
    "rgb": [24, 3, 4, 5, 1, 3, 1, false],
    "one": [8, 1, 4, 4, 1, 1, 1, false],
    "inv8": [8, 4, 5, 6, 1, 4, 1, true],
    "hyz": [8, 12, 4, 5, 2, 3, 2, false],
    "tlap": [8, 8, 4, 5, 2, 1, 4, false]
};
var SPECIMEN_ORDER = ["z8", "z16", "f32", "rgb", "one", "inv8", "hyz", "tlap"];

function valueAt(name, s, x, y) {
    if (name === "f32") return (s * 2.5) + (x * 0.25) - (y * 1.5);
    if (name === "z16") return (s * 4099 + x * 313 + y * 37) % 65536;
    if (name === "rgb") return ((s * 40 + x * 9) % 256) * 65536
                             + ((s * 17 + y * 11) % 256) * 256
                             + ((s * 5 + x * 3 + y * 7) % 256);
    if (name === "z8") return (s * 7 + x * 3 + y) % 256;
    if (name === "one") return (x * 7 + y * 3) % 256;
    if (name === "inv8") return (s * 13 + x * 5 + y * 2) % 256;
    if (name === "hyz") return (s * 19 + x * 3 + y * 2) % 256;
    return (s * 23 + x * 5 + y * 3) % 256;                 // tlap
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
    return imp;
}

// ---------------------------------------------------------------------------
// The calibrations.
//
//   raw       nothing. `zSpacing` is 1, so `getSlice:505` never resizes.
//   space     pixelWidth 0.5, pixelHeight 0.25 — square-ness broken, which only the
//             oblique arm of `reslice:158-167` can see.
//   depth     pixelWidth 0.5, pixelDepth 1.3 — so `inputZSpacing/pixelWidth` is 2.6 and
//             `getSlice:507-512` **resizes the output**. The one recipe that reaches the
//             only interpolation a Top reslice can get.
//   aniso     pixelWidth 1.0, pixelHeight 2.0 — `reslice:164-166`'s fallback to
//             `1,1,1 pixel`, reachable only with a line or polyline selection.
//   negdep    pixelDepth -0.7, which `showDialog:263-264` negates **on the image's own
//             Calibration** before anything reads it.
//   zerow     pixelWidth 0.0, which `showDialog:266-267` repairs to 1.0 — and the repair is
//             on the live object too, so it survives the click.
var CALIBRATIONS = ["raw", "space", "depth", "aniso", "negdep", "zerow"];

function calibrate(imp, name) {
    if (name === "raw") return;
    var cal = imp.getCalibration();
    cal.setUnit("micron");
    if (name === "space") { cal.pixelWidth = 0.5; cal.pixelHeight = 0.25; }
    if (name === "depth") { cal.pixelWidth = 0.5; cal.pixelHeight = 0.5; cal.pixelDepth = 1.3; }
    if (name === "aniso") { cal.pixelWidth = 1.0; cal.pixelHeight = 2.0; cal.pixelDepth = 1.0; }
    if (name === "negdep") { cal.pixelWidth = 0.5; cal.pixelDepth = -0.7; }
    if (name === "zerow") { cal.pixelWidth = 0.0; cal.pixelDepth = 1.0; }
    imp.setCalibration(cal);
}

// The selections. `run:62-70` admits exactly none, RECTANGLE, LINE, POLYLINE and FREELINE;
// `oval` is here to measure the refusal.
var POLY_X = [0, 3, 5];
var POLY_Y = [0, 2, 1];
var FREE_X = [0, 1, 2, 3, 4, 5];
var FREE_Y = [0, 1, 1, 2, 2, 3];

function makeRoi(name) {
    if (name === "none") return null;
    if (name === "rect") return new Roi(1, 1, 4, 3);
    if (name === "hline") return new Line(1, 1, 5, 1);
    if (name === "vline") return new Line(1, 0, 1, 4);
    if (name === "obliq") return new Line(0, 0, 5, 3);
    // **Both endpoints on a column and the far one off the bottom of the image**, which is the
    // only shape that makes `getOrthoLine:640`'s `checkBounds` true while the coordinate it
    // scans still starts at zero — and therefore the only shape that can tell `:655`'s
    // `x1>0` from the `x1>=0` a reader writes.
    if (name === "vlong") return new Line(2, 0, 2, 7);
    if (name === "oval") return new OvalRoi(1, 1, 3, 3);
    if (name === "poly")
        return new PolygonRoi(Java.to(POLY_X, "int[]"), Java.to(POLY_Y, "int[]"),
                              POLY_X.length, Roi.POLYLINE);
    return new PolygonRoi(Java.to(FREE_X, "int[]"), Java.to(FREE_Y, "int[]"),
                          FREE_X.length, Roi.FREELINE);                  // free
}

// ---------------------------------------------------------------------------
// The cases. `[specimen, calibration, roi, macro options, note]`.
//
// The empty option string is **stored** rather than removed, because `Macro.setOptions(Thread,
// String)` only removes on null (`Macro.java:106-112`) — so `getOptions()` answers `" "` and
// `showDialog:274`'s `macroRunning` is true with every key at its widget default. That is the
// shape a recorder writes for a row whose every parameter is a default, and it is the plain
// click.
var CASES = [
    ["z8", "raw", "none", "", "the plain click: Top, spacing 1, no selection"],
    ["z8", "raw", "none", "start=Left", "the other axis, and the arm that can interpolate"],
    ["z8", "raw", "none", "start=Bottom", "resliceRectOrLine:390-397 -- the -1 the Top arm has not"],
    ["z8", "raw", "none", "start=Right", "the same asymmetry in x"],
    ["z8", "raw", "none", "output=0.5",
     "getSlice:481 -- Top at half spacing is ORTHO, so rows are duplicated, not interpolated"],
    ["z8", "raw", "none", "output=0.5 start=Left",
     "and Left at half spacing is not: (int)x1==x1 fails, so getLine interpolates"],
    ["z8", "raw", "none", "output=2", "outputSlices = (int)(5/2) = 2, and the 5th row is lost"],
    ["z8", "raw", "none", "flip", "getSlice:483 reverses the stack, not the output"],
    ["z8", "raw", "none", "rotate", "putColumn, and reslice:169-172 swaps the calibration"],
    ["z8", "raw", "none", "flip rotate", "both"],
    ["z8", "raw", "none", "avoid", "nointerpolate: reslice:101-113 clears the calibration"],
    ["z8", "raw", "rect", "", "a selection, Top"],
    ["z8", "raw", "rect", "start=Left", "a selection, Left"],
    ["z8", "raw", "rect", "start=Bottom", "the -1 inside a selection"],
    ["z8", "depth", "none", "",
     "zSpacing 2.6, so getSlice:507-512 resizes the output at BILINEAR"],
    ["z8", "depth", "none", "avoid", "and the swap that makes zSpacing 1 again"],
    ["z8", "depth", "none", "rotate", "the resize's other axis"],
    ["z8", "space", "none", "", "scaled, pixelDepth 1: the calibration arithmetic only"],
    ["z8", "negdep", "none", "", "showDialog:263-264 negates pixelDepth on the live object"],
    ["z8", "zerow", "none", "", "showDialog:266-267 repairs pixelWidth 0 to 1"],
    ["z8", "raw", "hline", "", "a horizontal line, slice count 1"],
    ["z8", "raw", "hline", "slice_count=3", "three slices out of a horizontal line"],
    ["z8", "raw", "vline", "slice_count=3", "and out of a vertical one"],
    ["z8", "raw", "obliq", "slice_count=4", "the oblique arm: getLine, and neither cal fork"],
    ["z8", "aniso", "obliq", "slice_count=4",
     "reslice:164-166 -- non-square pixels on an oblique line fall back to 1,1,1 pixel"],
    ["z8", "raw", "obliq", "slice=4",
     "showDialog:277 -- slice= with no input= means an output SPACING"],
    ["z8", "raw", "obliq", "slice=4 input=1",
     "showDialog:275-276 -- slice= beside input= means a slice COUNT"],
    ["z8", "raw", "vlong", "slice_count=2",
     "getOrthoLine:654-655 -- a line running off the image, so checkBounds is on and the "
     + "first row of every slice is zeroed by a bound that tests x1>0"],
    ["z8", "raw", "poly", "", "getIrregularProfile over a POLYLINE"],
    ["z8", "raw", "free", "", "and a FREELINE, whose interior vertices are smoothed"],
    ["z8", "raw", "none", "output=100",
     "resliceRectOrLine:420-424 -- outputSlices 0, so the row errors out"],
    ["z8", "raw", "oval", "", "run:67-70 -- an area selection that is not a rectangle"],
    ["z16", "raw", "none", "", "16-bit, values above 255"],
    ["z16", "depth", "none", "", "16-bit through the resize"],
    ["z16", "raw", "obliq", "slice_count=3", "getInterpolatedPixel on a short[]"],
    ["f32", "raw", "none", "", "32-bit, negatives and fractions"],
    ["f32", "raw", "obliq", "slice_count=3",
     "the only arm that reaches getInterpolatedValue rather than getInterpolatedPixel"],
    ["f32", "raw", "none", "output=0.5", "and the ortho arm on floats"],
    ["rgb", "raw", "none", "", "24-bit: the alpha byte the float round trip drops"],
    ["rgb", "raw", "obliq", "slice_count=3", "getInterpolatedRGBPixel, not getInterpolatedPixel"],
    ["one", "raw", "none", "", "a single image: run:62's guard admits it"],
    ["one", "raw", "rect", "", "and with a rectangle"],
    ["one", "raw", "hline", "", "run:62-65 -- a line on a single image is Stack required"],
    ["inv8", "raw", "none", "", "createOutputStack:469 carries the inverting LUT"],
    ["hyz", "raw", "none", "", "resliceHyperstack over 2 x 3 x 2"],
    ["hyz", "raw", "rect", "start=Left", "the same with a selection and the other axis"],
    ["tlap", "raw", "none", "", "resliceTimeLapseHyperstack: slices==1 sends it to :220"]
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

// **`"" + aJavaDouble` is not `Double.toString(it)` in Nashorn** — the conversion goes
// through a JS number and prints `15` for `15.0`. Every reflected field goes through this.
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

// Every plane in stack order, as one digest — Java's own byte order throughout.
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

// Whether output slices 1 and 2 hold the same pixels — **the `ortho` finding as a cell rather
// than as an inference.** At `output=0.5` a Top reslice samples `(int)y1` twice in a row and a
// Left one interpolates between two columns, so this answers `true` for one and `false` for
// the other over the same specimen and the same spacing. A digest pair says *different*; this
// says *which way*.
function firstTwoAgree(imp) {
    var stack = imp.getStack();
    if (stack.getSize() < 2) return "n/a";
    var a = stack.getProcessor(1).getPixels();
    var b = stack.getProcessor(2).getPixels();
    for (var i = 0; i < a.length; i++)
        if (a[i] !== b[i]) return "false";
    return "true";
}

var IN_MD5 = {};
for (var mi = 0; mi < SPECIMEN_ORDER.length; mi++)
    IN_MD5[SPECIMEN_ORDER[mi]] = digest(build(SPECIMEN_ORDER[mi]));

var okCount = 0;
var threwCount = 0;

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

// ------------------------------------------------------------------ 1. statics
//
// Everything the class remembers, plus the preference it owns. `avoidResliceInterpolation`'s
// initial value is what an unloaded JVM answers; see the header.
// `nointerpolate` is measured **twice, with the preference planted each way**, and that is
// the cell rather than the static's ambient value. `Prefs.avoidResliceInterpolation` is
// `false` in this JVM only because `loadOptions` never ran (the header says so, and
// `avoidResliceInterpolation.unloaded` in the env table records it); the *shipped* answer is
// `true`, because bit 29 is in `defaultOptions`. Comparing the ambient value would be
// comparing two different questions — PyFiji's `prefs.bit` answers the shipped word where an
// unloaded JVM answers a field initialiser. What both sides can be asked is whether
// `Slicer.java:29` **tracks** the preference, and these two cells are that question.
step("statics");
resetStatics();
var startsArr = Slicer.class.getDeclaredField("starts");
startsArr.setAccessible(true);
var starts = startsArr.get(null);
Prefs.avoidResliceInterpolation = true;
var nointerpTrue = jstr(NOINTERP_F.get(new Slicer()));
Prefs.avoidResliceInterpolation = false;
var nointerpFalse = jstr(NOINTERP_F.get(new Slicer()));
emit({group: "statics", specimen: "-", cal: "-", roi: "-",
      note: "Slicer.java:19-23 and the one Prefs bit this row owns"},
     [["starts.length", "" + starts.length],
      ["starts[0]", "" + starts[0]],
      ["starts[1]", "" + starts[1]],
      ["starts[2]", "" + starts[2]],
      ["starts[3]", "" + starts[3]],
      ["startAtS.initial", jstr(STATIC_INITIAL["startAtS"])],
      ["rotateS.initial", jstr(STATIC_INITIAL["rotateS"])],
      ["flipS.initial", jstr(STATIC_INITIAL["flipS"])],
      ["sliceCountS.initial", jstr(STATIC_INITIAL["sliceCountS"])],
      ["nointerpolate.prefTrue", nointerpTrue],
      ["nointerpolate.prefFalse", nointerpFalse]]);

// ------------------------------------------------------------------ 2. reslice / 3. source
step("reslice and source over " + CASES.length + " cases");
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
    var rb = baseFor("reslice", c);
    var sb = baseFor("source", c);
    driven++;
    try {
        new Slicer().run("");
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
                      ["out.p1eq2", firstTwoAgree(out)],
                      ["out.min", d2s(out.getDisplayRangeMin())],
                      ["out.max", d2s(out.getDisplayRangeMax())],
                      ["out.invertedLut", "" + out.isInvertedLut()],
                      ["out.cal.pw", d2s(ocal.pixelWidth)],
                      ["out.cal.ph", d2s(ocal.pixelHeight)],
                      ["out.cal.pd", d2s(ocal.pixelDepth)],
                      ["out.cal.unit", "" + ocal.getUnit()]]);
        }
        var scal = imp.getCalibration();
        emit(sb, [["src.roi", roiCell(imp)],
                  ["src.md5", digest(imp)]].concat(calCells("src.cal", scal))
                 .concat([["error", jstr(LAST_ERROR.get(null))],
                          ["startAtS.after", jstr(STATIC_FIELDS["startAtS"].get(null))],
                          ["rotateS.after", jstr(STATIC_FIELDS["rotateS"].get(null))],
                          ["flipS.after", jstr(STATIC_FIELDS["flipS"].get(null))],
                          ["sliceCountS.after", jstr(STATIC_FIELDS["sliceCountS"].get(null))],
                          ["avoid.after", "" + Prefs.avoidResliceInterpolation]]));
    } catch (e) {
        emitThrew(rb, e);
        emitThrew(sb, e);
    }
}
resetStatics();

// ------------------------------------------------------------------ 4. size
//
// `getOutputStackSize` by reflection, because its one live caller is `getSize:699` inside a
// dialog message string and `:741`'s dead store is otherwise unobservable. Each row plants
// `imp`, `nointerpolate` and `gLength` and asks for the megabytes.
//
// `d2s` is here for the same reason: `showDialog:301-302`'s *Voxel size:* line is the only
// place it is used and nothing reads that line back.
// **The specimens above are too small to answer this.** `getOutputStackSize` returns
// `Math.round(size/1048576.0)`, so a stack of a few hundred bytes answers 0 whatever the
// arithmetic above it did — and 0 is the one value that cannot tell `width = r.height` from
// `height = r.height`. These are zero-filled images of a real size, built without a pixel
// loop because nothing here reads a pixel: `[bits, slices, h, w]`.
step("size");
var SIZE_SPECS = {"big8": [8, 16, 768, 1024], "big16": [16, 16, 768, 1024],
                  "bigrgb": [24, 16, 768, 1024], "bigf32": [32, 16, 768, 1024]};

function buildBig(name) {
    var s = SIZE_SPECS[name];
    var stack = new ImageStack(s[3], s[2]);
    for (var k = 1; k <= s[1]; k++) stack.addSlice(null, newProcessor(s[0], s[3], s[2]));
    return new ImagePlus(name, stack);
}

// `[x, y, w, h]` for the rectangle, or the line's two endpoints. `rect` is deliberately
// **wider than it is tall**, because `:740-741`'s dead store swaps one for the other and a
// square selection would hide it.
function bigRoi(name) {
    if (name === "none") return null;
    if (name === "rect") return new Roi(10, 10, 700, 500);
    return new Line(10, 10, 710, 10);                      // hline
}

var SIZE_CASES = [
    ["big8", "none", false, 1.0, 1.0, 0, "no selection: the image's own width*height*slices"],
    ["big8", "rect", false, 1.0, 1.0, 0,
     "Slicer.java:740-741 -- width is assigned twice and height never, so this is the "
     + "selection's HEIGHT times the image's height"],
    ["big8", "rect", true, 1.0, 0.5, 0, "nointerpolate, so :747's ratio is skipped"],
    ["big8", "rect", false, 1.0, 0.5, 0, "and applied: half the spacing, twice the stack"],
    ["big8", "rect", false, 2.0, 1.0, 0, "the ratio the other way"],
    ["big8", "hline", false, 1.0, 1.0, 300, "the line arm: gLength*count*stackSize"],
    ["big16", "rect", false, 1.0, 1.0, 0, "16-bit doubles it"],
    ["bigrgb", "rect", false, 1.0, 1.0, 0, "24-bit quadruples it"],
    ["bigf32", "rect", false, 1.0, 1.0, 0, "and so does 32-bit"]
];
for (var si = 0; si < SIZE_CASES.length; si++) {
    var sc = SIZE_CASES[si];
    resetStatics();
    var simp = buildBig(sc[0]);
    var sroi = bigRoi(sc[1]);
    if (sroi !== null) simp.setRoi(sroi);
    var inst = new Slicer();
    IMP_F.set(inst, simp);
    NOINTERP_F.set(inst, sc[2]);
    GLENGTH_F.set(inst, 700.0);
    var sbase = {group: "size", specimen: sc[0], bits: SIZE_SPECS[sc[0]][0],
                 dims: SIZE_SPECS[sc[0]][3] + "x" + SIZE_SPECS[sc[0]][2]
                       + "x" + SIZE_SPECS[sc[0]][1],
                 cal: sc[2] ? "avoid" : "raw", roi: sc[1],
                 options: d2s(sc[3]) + "/" + d2s(sc[4]) + "/" + sc[5],
                 in_md5: "-", note: sc[6]};
    emit(sbase, [["size", "" + SIZE_M.invoke(inst, new Double_(sc[3]), new Double_(sc[4]),
                                             new Integer_(sc[5]))]]);
}
resetStatics();

step("d2s");
var D2S_CASES = [1.0, 0.5, 0.25, 1.3, 2.0, 0.05, 100.0, 0.0, -0.7];
var d2sFields = [];
for (var di = 0; di < D2S_CASES.length; di++)
    d2sFields.push(["d2s(" + d2s(D2S_CASES[di]) + ")",
                    "" + D2S_M.invoke(new Slicer(), new Double_(D2S_CASES[di]))]);
emit({group: "size", specimen: "-", cal: "-", roi: "-", options: "d2s",
      note: "Slicer.java:337-346 -- ResultsTable.d2s, then one trailing zero trimmed"},
     d2sFields);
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
envRow("avoidResliceInterpolation.unloaded", "" + AVOID_INITIAL);
envRow("IJ.maxMemory", "" + IJ.maxMemory());
envRow("specimens", SPECIMEN_ORDER.length);
envRow("calibrations", CALIBRATIONS.length);
envRow("cases", CASES.length);
envRow("cases.driven", driven);
envRow("size.cases", SIZE_CASES.length);
envRow("size.shape", "1024x768x16");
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
step("cases: " + okCount + " OK, " + threwCount + " threw");

System.exit(0);
