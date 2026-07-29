// Measure what `Edit > Undo` actually does in the team's own Fiji.
//
//     ImageJ-win64.exe -- --allow-multiple --run F:/PyFiji/tools/undo_reference.js
//
// Written for PyFiji issue #33. The claim under test is a *source read*: that
// `Undo.setup(Undo.TYPE_CONVERSION, imp)` sits only on `Converter`'s
// single-image branch (`Converter.java:96`) and not on the stack branch above
// it, so converting a stack to 8-bit is not undoable in Fiji either -- which
// makes milestone 1's own fixture one Fiji cannot undo. That is exactly the kind
// of claim `docs/agents/measuring.md` says to confirm rather than trust: it is a
// rule, so reading finds it, but it contradicts the ticket that raised it and
// two of PyFiji's own documents, so it is worth a running Fiji.
//
// Four cases, each starting from `Undo.setup(NOTHING, null)` -- which is
// `SimpleCommands.java:102`'s own idiom for emptying the slot -- because `Undo`
// is static state shared by every case and a leak between them would measure the
// previous case's buffer.
//
//   plane_undo    one single-plane PGM: 16-bit -> 8-bit -> Undo.  Expect the
//                 original bytes back, plus whatever else the restore carries.
//   stack_undo    the 2-slice TIFF: 16-bit -> 8-bit -> Undo.  Expect NOTHING,
//                 which is the finding.
//   plane_twice   as plane_undo, then Undo again.  `TYPE_CONVERSION` reaches
//                 `reset()` at `Undo.java:201`, so there is no redo -- unlike
//                 `FILTER`, which returns at `:141` without resetting and so
//                 toggles.
//   foreign       convert image A, then Undo with image B in front.
//                 `Undo.java:124-132` does not refuse: it calls
//                 `swapPixelArrays()` on B.  Expect B unchanged, because both
//                 processors return early when `snapshotPixels` is null.
//
// Everything is driven through `IJ.run(imp, cmd, "")`, which sets the temp
// current image, so `Commands.undo()` and `Undo.undo()` both see the image we
// mean without a window being shown -- the same trick `tools/convert_reference.js`
// relies on, and the reason this measures the real menu path rather than a
// private call.
//
// Exits with `Runtime.getRuntime().halt(0)` so ij1's `quit()` never runs and
// `IJ_Prefs.txt` is never rewritten. Back it up anyway.

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var Undo = Java.type("ij.Undo");
var Opener = Java.type("ij.io.Opener");
var WindowManager = Java.type("ij.WindowManager");
var MessageDigest = Java.type("java.security.MessageDigest");
var File = Java.type("java.io.File");
var FileWriter = Java.type("java.io.FileWriter");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var System = Java.type("java.lang.System");
var FileInputStream = Java.type("java.io.FileInputStream");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var BufferedReader = Java.type("java.io.BufferedReader");

var REPO = "F:/PyFiji";
var OUT = REPO + "/build/undo-reference";
// ---------------------------------------------------------------- the fixture
// The team's private specimen folder, which no checkout carries and which used to be
// written out here as an absolute path under one teammate's home directory. Two doors,
// in the order `tools/fixture.py` tries them: `PYFIJI_FIXTURE_DIR` in the environment,
// then the first real line of `<repo>/fixture.local`. Inline rather than `load()`ed
// because every generator here is deliberately standalone, and it throws before Fiji
// opens anything -- a run against a null path writes a file that looks full.
//
// Still absolute once resolved, because Fiji runs a script with its own install
// directory as the working directory -- a relative path here lands in `Fiji.app/build`.
var SPECIMEN = "zstack_Y65p498_bottom_fine_1000exposures-20260714T234213Z-1-001/" +
    "zstack_Y65p498_bottom_fine_1000exposures";

function firstLine(path) {
    if (!new File(path).exists()) return null;
    // UTF-8 explicitly: a `FileReader` reads this box's windows-1252.
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(path), "UTF-8"));
    try {
        var line;
        while ((line = br.readLine()) !== null) {
            var s = String(line).replace(/^\s+|\s+$/g, "");
            if (s.length > 0 && s.charAt(0) !== "#") return s;
        }
    } finally {
        br.close();
    }
    return null;
}

function fixtureRoot() {
    var v = System.getenv("PYFIJI_FIXTURE_DIR");
    if (v === null || String(v).length === 0) v = firstLine(REPO + "/fixture.local");
    if (v === null || String(v).length === 0)
        throw "no specimen folder: set PYFIJI_FIXTURE_DIR, or put its path on one " +
              "line in " + REPO + "/fixture.local -- see tools/fixture.py";
    return String(v).replace(/\\/g, "/").replace(/\/+$/, "");
}

var DIR = fixtureRoot() + "/" + SPECIMEN + "/";
var PLANE = DIR + "z35250_green_cam0.pgm";          // one plane, 16-bit
var STACK = DIR + "z35250_green_cam0_l12decon.tif";  // two planes, 16-bit
var OTHER = DIR + "z35250_green_cam1.pgm";           // the foreign image

var WATCHDOG_SEC = 300;

new File(OUT).mkdirs();
var LOG = OUT + "/undo-log.txt";
var lastStep = "start";

function step(s) {
    lastStep = s;
    var w = new FileWriter(LOG, true);
    w.write(s + "\n");
    w.close();
}

var dog = new Thread(function () {
    Thread.sleep(WATCHDOG_SEC * 1000);
    step("WATCHDOG fired, last step was: " + lastStep);
    Runtime.getRuntime().halt(3);
});
dog.setDaemon(true);
dog.start();
step("=== run begins, watchdog " + WATCHDOG_SEC + "s ===");

function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xff;
        s += (b < 16 ? "0" : "") + b.toString(16);
    }
    return s;
}

// Identical to `tools/convert_reference.js`'s, so a digest here is comparable
// with the ones already committed there and with numpy's `tobytes()`.
function planeMd5(ip) {
    var px = ip.getPixels();
    var bytes;
    if (ip.getBitDepth() === 8) {
        bytes = px;
    } else if (ip.getBitDepth() === 16) {
        var n = ip.getWidth() * ip.getHeight();
        var bb = ByteBuffer.allocate(n * 2).order(ByteOrder.LITTLE_ENDIAN);
        bb.asShortBuffer().put(px);
        bytes = bb.array();
    } else {
        throw new Error("unexpected bit depth " + ip.getBitDepth());
    }
    return hex(MessageDigest.getInstance("MD5").digest(bytes));
}

// Everything about the image that a restore could plausibly bring back, so the
// answer is not only "the pixels" -- the display range and the calibration are
// separate stores in PyFiji (ADR 0007) where ij1 gets them free by holding the
// whole ImageProcessor, so whether they come back is a build instruction.
function snap(imp) {
    var ip = imp.getProcessor();
    var cal = imp.getCalibration();
    return {
        bitDepth: imp.getBitDepth(),
        md5: planeMd5(ip),
        w: imp.getWidth(),
        h: imp.getHeight(),
        slices: imp.getStackSize(),
        slice: imp.getCurrentSlice(),
        rangeMin: IJ.d2s(imp.getDisplayRangeMin(), 4),
        rangeMax: IJ.d2s(imp.getDisplayRangeMax(), 4),
        invertedLut: ip.isInvertedLut(),
        calibrated: cal.calibrated(),
        pw: IJ.d2s(cal.pixelWidth, 6),
        unit: String(cal.getUnit()),
        changes: imp.changes
    };
}

function fmt(s) {
    return "bits=" + s.bitDepth + " md5=" + s.md5 +
        " " + s.w + "x" + s.h + " slices=" + s.slices + " slice=" + s.slice +
        " range=[" + s.rangeMin + "," + s.rangeMax + "]" +
        " invLut=" + s.invertedLut + " cal=" + s.calibrated +
        " pw=" + s.pw + " unit='" + s.unit + "'" + " changes=" + s.changes;
}

function same(a, b) {
    for (var k in a) if (String(a[k]) !== String(b[k])) return false;
    return true;
}

function open(path) {
    var imp = new Opener().openImage(path);
    if (imp === null) throw new Error("could not open " + path);
    return imp;
}

// `Undo.setup(NOTHING, null)` takes `Undo.java:42-46`'s early return, which sets
// NOTHING *and* calls reset() -- so it empties the slot whatever state it was in,
// including the two types whose reset returns early (`:109-110`).
function emptyTheSlot() {
    Undo.setup(Undo.NOTHING, null);
}

var rows = [];
function record(name, text) {
    rows.push(name + ": " + text);
    step("  " + name + ": " + text);
}

try {
    step("ij1 " + IJ.getVersion() + ", macroRunning=" + IJ.macroRunning());

    // ---- 1. one plane: does Undo bring the 16-bit image back? -------------
    step("case plane_undo");
    emptyTheSlot();
    var a = open(PLANE);
    var before = snap(a);
    record("plane_before", fmt(before));
    IJ.run(a, "8-bit", "");
    var converted = snap(a);
    record("plane_converted", fmt(converted));
    IJ.run(a, "Undo", "");
    var undone = snap(a);
    record("plane_undone", fmt(undone));
    record("plane_VERDICT", same(before, undone) ? "IDENTICAL to before"
        : "DIFFERS from before");

    // ---- 2. the stack: the claim under test -------------------------------
    step("case stack_undo");
    emptyTheSlot();
    var s = open(STACK);
    var sBefore = snap(s);
    record("stack_before", fmt(sBefore));
    IJ.run(s, "8-bit", "");
    var sConverted = snap(s);
    record("stack_converted", fmt(sConverted));
    IJ.run(s, "Undo", "");
    var sUndone = snap(s);
    record("stack_undone", fmt(sUndone));
    record("stack_VERDICT", same(sConverted, sUndone)
        ? "UNDO DID NOTHING -- still 8-bit, as the source read says"
        : "undo changed something");

    // ---- 3. undo twice: is there a redo? ---------------------------------
    step("case plane_twice");
    emptyTheSlot();
    var b = open(PLANE);
    var bBefore = snap(b);
    IJ.run(b, "8-bit", "");
    IJ.run(b, "Undo", "");
    var once = snap(b);
    IJ.run(b, "Undo", "");
    var twice = snap(b);
    record("twice_after_1", fmt(once));
    record("twice_after_2", fmt(twice));
    record("twice_VERDICT", same(once, twice)
        ? "NO REDO -- the second undo is a no-op"
        : "the second undo changed the image (a redo)");

    // ---- 4. a foreign image in front -------------------------------------
    step("case foreign");
    emptyTheSlot();
    var c = open(PLANE);
    var other = open(OTHER);
    var otherBefore = snap(other);
    IJ.run(c, "8-bit", "");          // buffer now belongs to c
    IJ.run(other, "Undo", "");       // ...but other is what Undo sees
    var otherAfter = snap(other);
    var cAfter = snap(c);
    record("foreign_other_before", fmt(otherBefore));
    record("foreign_other_after", fmt(otherAfter));
    record("foreign_c_after", fmt(cAfter));
    record("foreign_VERDICT", (same(otherBefore, otherAfter) ? "other UNTOUCHED"
        : "OTHER WAS MODIFIED") + "; c stayed " + cAfter.bitDepth + "-bit");

    var w = new FileWriter(OUT + "/undo-reference.txt", false);
    w.write("# ij1 " + IJ.getVersion() + " -- Edit > Undo, measured\n");
    for (var i = 0; i < rows.length; i++) w.write(rows[i] + "\n");
    w.close();
    step("=== wrote undo-reference.txt, " + rows.length + " rows ===");
} catch (e) {
    var sw = new StringWriter();
    if (e.printStackTrace) e.printStackTrace(new PrintWriter(sw));
    step("EXCEPTION at " + lastStep + ": " + e + "\n" + sw.toString());
    Runtime.getRuntime().halt(2);
}

Runtime.getRuntime().halt(0);
