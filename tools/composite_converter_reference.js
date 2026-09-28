// ij1 1.54p reference for ij.plugin.CompositeConverter.run -- `Image > Color > Make
// Composite`, its four arms and the three predicates that choose between them, under jjs,
// with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/composite_converter_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/composite_converter_reference.js
//   .venv/Scripts/python.exe tools/composite_converter_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
// **Neither lock**: no Fiji is launched, no window is shown and nothing touches the pointer.
// The last of those three is the one this oracle had to buy rather than inherit -- see
// BATCH MODE below.
//
// Writes docs/wayfinder/composite-converter-reference.tsv and composite-converter-env.tsv,
// which tests/test_composite_converter.py reads back. Findings in
// docs/wayfinder/composite-converter-rows.md
// ([#357](https://github.com/aseeber/PyFiji/issues/357)).
//
// THE CLASS ASKS "IS A MACRO RUNNING" THREE TIMES IN THIRTY LINES, WITH TWO PREDICATES
// ====================================================================================
// `:45` is `IJ.isMacro()`, `:47` is `IJ.macroRunning()` and `:74` is `IJ.isMacro()` again.
// `IJ.java:440-442` is `macroRunning || Interpreter.getInstance()!=null` and `:434-436` is
// the bare field, which only `IJ.run`, `IJ.open`, `IJ.openImage` and `IJ.newImage` write --
// so the one of the three that decides **which arm fires** is the narrower, and it is a
// private static nothing on screen can set. `docs/wayfinder/macro-fork.tsv:172` records this
// row as `structural:macro-running@CompositeConverter.run:47` with the arms `unread`; the
// `run` group below is that reading, and `macroRunning` is set here by reflection so the two
// doors differ in that field and in nothing else.
//
// BATCH MODE, AND WHY IT IS THE PRICE OF RUNNING THIS ROW AT ALL
// ===============================================================
// Three of the four arms end in `ImagePlus.show()`. `ImagePlus.java:496` takes the headless
// arm only for `(IJ.isMacro() && ij==null) || Interpreter.isBatchMode()`, and the `plain`
// door below sets `macroRunning` false -- so without the second disjunct that door would
// construct a real `ij.gui.ImageWindow` on this desktop, which is the `desktop` lock. So
// `Interpreter.batchMode` (a **public** static, `Interpreter.java:41`) is set true for every
// drive and `windows.open` is read back into the env table as the post-condition that says
// it held.
//
// It costs exactly one statement of coverage and the env table names it: `:45-46` is
// `if (IJ.isMacro() && !Interpreter.isBatchMode()) IJ.wait(500)`, whose second conjunct this
// oracle falsifies by construction. `:74-75`'s `if (IJ.isMacro()) IJ.wait(250)` has no such
// conjunct and is measured.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, and `"" + aJavaDouble`
// converts through a JS number and prints `16` for `16.0`, so every reflected field goes
// through `jstr` and `java.util.Objects.toString`. `docs/agents/measuring.md` §1 has the
// list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var ImagePlus = Java.type("ij.ImagePlus");
var CompositeImage = Java.type("ij.CompositeImage");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var CompositeConverter = Java.type("ij.plugin.CompositeConverter");
var WindowManager = Java.type("ij.WindowManager");
var Interpreter = Java.type("ij.macro.Interpreter");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var Objects_ = Java.type("java.util.Objects");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/composite-converter-reference.tsv";
var ENV = REPO + "/docs/wayfinder/composite-converter-env.tsv";

function step(msg) { System.out.println("[composite-converter] " + msg); }

// The ambient state, read before anything else -- #89 in #426's sharper form: the witness is
// the preference **key set**, not the table's size, because a class's own static initialiser
// can write keys having read nothing.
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

// `Run$_` and not `...Macro$`: `IJ.error(String)` ends in `Macro.abort()` (`IJ.java:828`),
// and `Macro.abort:74-77` **throws** `Macro canceled` on a thread whose name ends `Macro$`.
// The error arm is one of the four this table grades, so the thread name decides whether
// that arm is an `OK` row or a `RAISED` one; `Run$_` is what `IJ.run` installs and is
// therefore the arm a driven Fiji takes.
Thread.currentThread().setName("Run$_composite_converter");

// `IJ.macroRunning()`'s field. Private, static, and written by four methods of `IJ` alone --
// see the header. The `run` group's two doors differ in this and in nothing else.
var MACRO_RUNNING_FIELD = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING_FIELD.setAccessible(true);

// `Interpreter.imageTable`, the batch-mode image list. Package-private, and cleared between
// cases so that one case's shown image is not the next case's ambient state.
var IMAGE_TABLE_FIELD = Interpreter.class.getDeclaredField("imageTable");
IMAGE_TABLE_FIELD.setAccessible(true);
var IMAGE_ACTIVATIONS_FIELD = Interpreter.class.getDeclaredField("imageActivations");
IMAGE_ACTIVATIONS_FIELD.setAccessible(true);

// `Macro.abort` is a static **field** and a static **method** of the same name, and Nashorn
// resolves the bare name to the method. The field is what `IJ.error(String)` sets one frame
// up (`IJ.java:828`, `Macro.java:71-78`), and it is a graded cell, so it is read reflectively.
var MACRO_ABORT_FIELD = Macro.class.getDeclaredField("abort");
MACRO_ABORT_FIELD.setAccessible(true);
var ByteArray = Java.type("byte[]");

Interpreter.batchMode = true;

// ---------------------------------------------------------------------------
// Specimens. Every one is built from a **rule**, and the rule is written twice -- once here
// and once in `tools/composite_converter_survey.py`. Nothing else ties the two spellings
// together, so `env.pixels.<name>` below is the md5 of the built planes and `--compare`
// refuses if the Python side's digest differs. That is this pair's mirror check.
var W = 6;
var H = 4;

// value(seed, x, y) -- one arithmetic rule for all three pixel types, masked by the type.
function value(seed, x, y) { return (seed * 101 + x * 7 + y * 13) | 0; }

function bytePlane(seed) {
    var ip = new ByteProcessor(W, H);
    for (var y = 0; y < H; y++)
        for (var x = 0; x < W; x++) ip.set(x, y, value(seed, x, y) & 255);
    return ip;
}

function shortPlane(seed) {
    var ip = new ShortProcessor(W, H);
    for (var y = 0; y < H; y++)
        for (var x = 0; x < W; x++) ip.set(x, y, (value(seed, x, y) * 37) & 65535);
    return ip;
}

function colorPlane(seed) {
    var ip = new ColorProcessor(W, H);
    for (var y = 0; y < H; y++)
        for (var x = 0; x < W; x++) {
            var v = value(seed, x, y);
            var r = v & 255, g = (v * 3) & 255, b = (v * 7) & 255;
            ip.set(x, y, (r << 16) | (g << 8) | b);
        }
    return ip;
}

function planeFor(kind, seed) {
    if (kind === "8") return bytePlane(seed);
    if (kind === "16") return shortPlane(seed);
    return colorPlane(seed);
}

// name -> [kind, nPlanes, dims-or-null, compositeMode-or-null]
var SPECIMENS = {
    "rgb1":     ["rgb", 1, null,      null],
    "rgb3":     ["rgb", 3, null,      null],
    "g8one":    ["8",   1, null,      null],
    "g8z2":     ["8",   2, null,      null],
    "g8z3":     ["8",   3, null,      null],
    "g8t3":     ["8",   3, [1, 1, 3], null],
    "g8c2":     ["8",   2, [2, 1, 1], null],
    "g8z17":    ["8",  17, null,      null],
    "g16z16":   ["16", 16, null,      null],
    "cmp2col":  ["8",   2, [2, 1, 1], 2],
    "cmp2comp": ["8",   2, [2, 1, 1], 1]
};
var SPECIMEN_ORDER = ["rgb1", "rgb3", "g8one", "g8z2", "g8z3", "g8t3", "g8c2",
                      "g8z17", "g16z16", "cmp2col", "cmp2comp"];

function build(name) {
    var s = SPECIMENS[name];
    var kind = s[0], n = s[1], dims = s[2], mode = s[3];
    var stack = new ImageStack(W, H);
    for (var i = 0; i < n; i++) stack.addSlice(null, planeFor(kind, i + 1));
    var imp = new ImagePlus(name, stack);
    if (dims !== null) imp.setDimensions(dims[0], dims[1], dims[2]);
    if (mode !== null) imp = new CompositeImage(imp, mode);
    return imp;
}

// The digest the Python side mirrors: every plane's pixels in slice order, as signed bytes
// for 8-bit, big-endian shorts for 16-bit and big-endian ints for RGB.
// **Masked to 24 bits for RGB**, and that is not tidiness: `ColorProcessor.set:306-308`
// writes the packed int raw, so a plane built here carries alpha 0 while ij1's own readers
// and PyFiji's array both have their own opinion about the top byte. The three colour
// channels are what this row moves; the fourth is not measured by anything and masking it
// keeps the digest a statement about the pixels.
function pixelDigest(imp) {
    var md = MessageDigest.getInstance("MD5");
    var stack = imp.getStack();
    var mask = imp.getBitDepth() === 24 ? 0xffffff : -1;
    for (var i = 1; i <= stack.getSize(); i++) {
        var ip = stack.getProcessor(i);
        for (var y = 0; y < ip.getHeight(); y++)
            for (var x = 0; x < ip.getWidth(); x++) {
                var v = (ip.get(x, y) | 0) & mask;
                md.update((v >> 24) & 255);
                md.update((v >> 16) & 255);
                md.update((v >> 8) & 255);
                md.update(v & 255);
            }
    }
    return hex(md.digest());
}

function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 255;
        s += (b < 16 ? "0" : "") + java.lang.Integer.toHexString(b);
    }
    return s;
}

// ---------------------------------------------------------------------------
// The table
var COLUMNS = ["group", "specimen", "door", "arg", "outcome", "field", "value", "note"];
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

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python
// side recovers the same 64 bits.
function d2s(v) { return "" + Double_.toString(v); }

// **`"" + aJavaDouble` is not `Double.toString(aJavaDouble)` in Nashorn** -- a reflected
// boxed `double` of `16.0` comes back and `"" + it` converts through a JS number, which
// prints `16`. `Objects.toString` dispatches to Java's own.
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

var okCount = 0;
var threwCount = 0;
var raisedCount = 0;

function emit(base, fields) {
    base.outcome = "OK";
    for (var i = 0; i < fields.length; i++) {
        base.field = fields[i][0];
        base.value = fields[i][1];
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

// ---------------------------------------------------------------------------
// Reading an image back. The same field list for the source and for whatever the call left
// current, because the whole of this row's observable is *which object is in front and what
// happened to the other one*.
function dimsOf(imp) {
    return imp.getNChannels() + "," + imp.getNSlices() + "," + imp.getNFrames();
}

function labelsOf(imp) {
    var stack = imp.getStack();
    var out = [];
    var any = false;
    for (var i = 1; i <= stack.getSize(); i++) {
        var lab = stack.getSliceLabel(i);
        if (lab !== null) any = true;
        out.push(lab === null ? "-" : "" + lab);
    }
    return any ? out.join("|") : "-";
}

function modeOf(imp) {
    if (!imp.isComposite()) return "-";
    return "" + imp.getMode();
}

function lutDigest(imp) {
    if (!imp.isComposite()) return "-";
    var lut = imp.getChannelLut(1);
    var md = MessageDigest.getInstance("MD5");
    var reds = new ByteArray(256);
    var greens = new ByteArray(256);
    var blues = new ByteArray(256);
    lut.getReds(reds); lut.getGreens(greens); lut.getBlues(blues);
    md.update(reds); md.update(greens); md.update(blues);
    return hex(md.digest()).substring(0, 8);
}

function describe(prefix, imp) {
    if (imp === null) return [[prefix + ".present", "null"]];
    return [[prefix + ".title", "" + imp.getTitle()],
            [prefix + ".bd", "" + imp.getBitDepth()],
            [prefix + ".dims", dimsOf(imp)],
            [prefix + ".stack", "" + imp.getStackSize()],
            // **Not the same number**, and this row is why the pair is two cells:
            // `ImagePlus.getStackSize()` floors an empty stack at 1 (`ImagePlus.java`'s
            // `if (slices<=0) slices = 1`), and `convertRGBToComposite:104` deletes every
            // slice of its argument. So the image `Make Composite` consumed answers
            // `stack=1` and `rawstack=0`, and a table carrying only the first cannot tell
            // it from the single-plane arm, which consumes nothing.
            [prefix + ".rawstack", "" + imp.getStack().getSize()],
            [prefix + ".labels", labelsOf(imp)],
            [prefix + ".composite", "" + imp.isComposite()],
            [prefix + ".mode", modeOf(imp)],
            [prefix + ".hyper", "" + imp.getOpenAsHyperStack()],
            [prefix + ".changes", "" + imp.changes],
            [prefix + ".range", d2s(imp.getDisplayRangeMin()) + "," +
                                d2s(imp.getDisplayRangeMax())],
            [prefix + ".lut1", lutDigest(imp)],
            [prefix + ".px", imp.getStackSize() === 0 ? "-" :
                             pixelDigest(imp).substring(0, 8)]];
}

// ---------------------------------------------------------------------------
// 1. dispatch -- the five predicates `run` reads before it commits to an arm, measured on a
// fresh specimen with nothing driven. `:24-27` are read **before** `:49`'s `setDimensions`
// rewrites the channel count, which is why `c` and `threeSliceStack` are two columns and not
// one derivation.
step("dispatch");
for (var di = 0; di < SPECIMEN_ORDER.length; di++) {
    var dname = SPECIMEN_ORDER[di];
    var dimp = build(dname);
    var dc = dimp.getNChannels();
    var dz = dimp.getNSlices();
    var dt = dimp.getNFrames();
    emit({group: "dispatch", specimen: dname, door: "-", arg: "-"},
         [["isComposite", "" + dimp.isComposite()],                        // :16
          ["mode", modeOf(dimp)],                                          // :18
          ["c", "" + dc],                                                  // :24
          ["z", "" + dz],                                                  // :25
          ["t", "" + dt],                                                  // :26
          ["stackSize", "" + dimp.getStackSize()],
          ["threeSliceStack", "" + (dimp.getStackSize() === 3 && dz === 3)], // :27
          ["bitDepth", "" + dimp.getBitDepth()],                           // :28
          ["cGE2", "" + (dc >= 2)],                                        // :47
          ["zt", "" + (dz * dt)],                                          // :36, :57
          ["defaultMode", (dc === 1 && dz * dt > 7) ? "Grayscale" : "Composite"], // :56-58
          ["pixels", pixelDigest(dimp).substring(0, 8)]]);
}

// ---------------------------------------------------------------------------
// 2. run -- the whole method, twice per specimen, `macroRunning` apart.
//
// `Macro.setOptions` is set on every drive and is **not** the fork: it is what stops
// `GenericDialog.showDialog:1509-1512` from showing a modal dialog, and `getNextChoiceIndex`
// then reads `display=` out of it. The fork is `macroRunning`, two lines above, and the
// options string is identical across both doors.
var DOORS = [["plain", false], ["running", true]];
var ARGS = {"rgb1": ["", "color"], "rgb3": ["", "color"]};

function clearAmbient() {
    WindowManager.setTempCurrentImage(null);
    IMAGE_TABLE_FIELD.set(null, null);
    IMAGE_ACTIVATIONS_FIELD.set(null, null);
    IJ.getErrorMessage();
    MACRO_ABORT_FIELD.setBoolean(null, false);
    Macro.setOptions(Thread.currentThread(), null);
}

step("run");
var driven = 0;
for (var ri = 0; ri < SPECIMEN_ORDER.length; ri++) {
    var rname = SPECIMEN_ORDER[ri];
    var args = ARGS[rname] || [""];
    for (var ai = 0; ai < args.length; ai++) {
        for (var doi = 0; doi < DOORS.length; doi++) {
            var doorName = DOORS[doi][0];
            var running = DOORS[doi][1];
            var arg = args[ai];
            var base = {group: "run", specimen: rname, door: doorName,
                        arg: arg === "" ? "-" : arg};
            clearAmbient();
            var imp = build(rname);
            WindowManager.setTempCurrentImage(imp);
            Macro.setOptions(Thread.currentThread(), "display=Composite ");
            MACRO_RUNNING_FIELD.setBoolean(null, running);
            var t0 = System.currentTimeMillis();
            var err = null;
            var threw = null;
            try {
                new CompositeConverter().run(arg);
            } catch (e) {
                threw = e;
            }
            var elapsed = System.currentTimeMillis() - t0;
            MACRO_RUNNING_FIELD.setBoolean(null, false);
            err = IJ.getErrorMessage();
            if (threw !== null) {
                emitThrew(base, threw, false);
                continue;
            }
            var current = WindowManager.getCurrentImage();
            var fields = [["error", err === null ? "-" : "" + err],
                          ["aborted", "" + MACRO_ABORT_FIELD.getBoolean(null)],
                          ["waited", elapsed >= 200 ? "ge250" : "0"],
                          ["cur.same", "" + (current === imp)]];
            fields = fields.concat(describe("src", imp));
            fields = fields.concat(describe("cur", current));
            emit(base, fields);
            driven++;
        }
    }
}
clearAmbient();
MACRO_RUNNING_FIELD.setBoolean(null, false);

// ---------------------------------------------------------------------------
// 3. statics -- `makeComposite`'s own door, which #90 already transcribed and which this row
// reaches at `:32`. Here so that the row's table says what the two statics answer for the
// same eleven specimens the row is driven on, rather than leaving the reader to join two
// tickets' references on a shape.
step("statics");
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var sname = SPECIMEN_ORDER[si];
    var sbase = {group: "statics", specimen: sname, door: "-", arg: "-"};
    clearAmbient();
    var simp = build(sname);
    var out = null;
    var sthrew = null;
    try {
        out = CompositeConverter.makeComposite(simp);
    } catch (e2) {
        sthrew = e2;
    }
    if (sthrew !== null) {
        emitThrew(sbase, sthrew, false);
        continue;
    }
    var sfields = [["returned", out === null ? "null" : "ImagePlus"],
                   ["srcsize", "" + simp.getStackSize()],
                   ["srcraw", "" + simp.getStack().getSize()]];
    if (out !== null) sfields = sfields.concat(describe("out", out));
    emit(sbase, sfields);
}
clearAmbient();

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
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("prefs.loaded", PREF_KEYS_AFTER.length > 0);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("windows.open", WindowManager.getWindowCount());
envRow("batchMode", "" + Interpreter.batchMode);
envRow("macroRunning.final", "" + IJ.macroRunning());
envRow("macro.options", jstr(Macro.getOptions()));
envRow("width", W);
envRow("height", H);
for (var pxi = 0; pxi < SPECIMEN_ORDER.length; pxi++) {
    var pxn = SPECIMEN_ORDER[pxi];
    envRow("pixels." + pxn, pixelDigest(build(pxn)));
}
envRow("specimens", SPECIMEN_ORDER.length);
envRow("doors", DOORS.length);
envRow("driven", driven);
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
