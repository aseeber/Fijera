// What ij1 makes of `Image > Stacks > Tools > Grouped Z Project...`, measured by ij1
// itself with no Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/grouped_z_project_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/grouped_z_project_reference.js
//   .venv/Scripts/python.exe tools/grouped_z_project_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs — a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes `docs/wayfinder/grouped-z-project-reference.tsv` and `-env.tsv`, which
// `tools/grouped_z_project_survey.py --compare` diffs PyFiji against cell by cell.
// Findings in `docs/wayfinder/grouped-z-project-rows.md`
// ([#368](https://github.com/aseeber/PyFiji/issues/368)).
//
// WHAT IS BEING MEASURED, AND IT IS MOSTLY SOMEBODY ELSE'S ARITHMETIC
// ==================================================================
// `GroupedZProjector` owns no pixel loop. Its four statements re-cut the input's
// dimensions and call `ZProjector.doHyperStackProjection`, so what this table grades is
// (a) the re-cut and the restore, (b) the window arithmetic inside that arm, and (c) the
// dialog that chooses the group size. The projections themselves are `ZProjector`'s and
// `docs/wayfinder/zproject-reference.tsv` already grades those on Fiji's own pixels -- but
// **not through this arm**, which no earlier reference reached, and not on a float stack.
//
// NOTHING IS OPENED, BECAUSE `ij.io.Opener` LOADS THE PREFERENCES
// ==============================================================
// #89's rule, and it bites here: `ZProjector`'s method field is
// `(int)Prefs.get("zproject.method", AVG_METHOD)` read per instance
// (`ZProjector.java:27`), so a run that had loaded this machine's `IJ_Prefs.txt` would
// have measured the team's `.zproject.method=1` as though it were ij1's default. Every
// specimen is built from a rule mirrored literally in the survey, `in_md5` is the join,
// and `prefs.loaded` in the env table is what says the run stayed clean.
//
// THE `dialog` GROUP READS A WIDGET, AND THE ONLY HONEST WAY IS AWT'S OWN REGISTER
// ==============================================================================
// `showDialog` builds its `GenericDialog` as a **local** (`GroupedZProjector.java:62`) and
// disposes it inside `showDialog()`, so there is no field to reflect. The message it adds
// at `:74` is pure display -- nothing downstream reads it -- and it carries the one finding
// of that method that is not an outcome: the factor list stops at ten. So the dialog is
// recovered from `java.awt.Window.getWindows()`, AWT's own register of every window the JVM
// has constructed, and the newest `GenericDialog` whose title is `Z Project` is the one
// `showDialog` just built. Read, never shown: `showDialog()` under macro options is
// `dispose(); return;` (`GenericDialog.java:1509-1512`) and no peer is ever realised.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS
// array is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var CompositeImage = Java.type("ij.CompositeImage");
var WindowManager = Java.type("ij.WindowManager");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ZProjector = Java.type("ij.plugin.ZProjector");
var GroupedZProjector = Java.type("ij.plugin.GroupedZProjector");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Window = Java.type("java.awt.Window");
var Label = Java.type("java.awt.Label");
var MultiLineLabel = Java.type("ij.gui.MultiLineLabel");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var Objects_ = Java.type("java.util.Objects");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/grouped-z-project-reference.tsv";
var ENV = REPO + "/docs/wayfinder/grouped-z-project-env.tsv";

function step(msg) { System.out.println("[grouped-z-project] " + msg); }

// The ambient state, read before anything else -- #89's rule in #426's sharper form: the
// witness is the **key set**, because a class's own static initialiser can write keys
// having read nothing.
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

Thread.currentThread().setName("Run$_grouped_z_project");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection.
//
// `method` is `private static` (`GroupedZProjector.java:10`) and `showDialog` writes it, so
// a case that did not reset it would measure the cases before it as much as itself.
// `groupSize` is a `private` instance field with no initialiser (`:11`), which is what
// makes Java's `0` the value `run` would see if `showDialog` had not written one.
var METHOD_FIELD = GroupedZProjector.class.getDeclaredField("method");
METHOD_FIELD.setAccessible(true);
var METHOD_INITIAL = METHOD_FIELD.get(null);
var GROUPSIZE_FIELD = GroupedZProjector.class.getDeclaredField("groupSize");
GROUPSIZE_FIELD.setAccessible(true);

// `boolean showDialog(ImagePlus)` has no access modifier -- package-private, so it is not
// callable from a script without this.
var SHOW_DIALOG = GroupedZProjector.class.getDeclaredMethod("showDialog", ImagePlus.class);
SHOW_DIALOG.setAccessible(true);

// `ZProjector`'s own state, for the `statics` group's claim that `new ZProjector(imp)`
// leaves `isHyperstack` false whatever it is handed.
var ZP_FIELDS = {};
var ZP_NAMES = ["isHyperstack", "startSlice", "stopSlice", "method", "increment",
                "allTimeFrames", "simpleComposite"];
for (var zi = 0; zi < ZP_NAMES.length; zi++) {
    var zf = ZProjector.class.getDeclaredField(ZP_NAMES[zi]);
    zf.setAccessible(true);
    ZP_FIELDS[ZP_NAMES[zi]] = zf;
}

// `IJ.macroRunning` is `private static` (`IJ.java:69`) and `ImagePlus.show()` reads it
// through `IJ.isMacro()`: with it set and no ImageJ instance, `show()` takes the
// `setTempCurrentImage` arm (`ImagePlus.java:1123-1131`) and never builds a window. That is
// the whole reason the `run` group can drive the real door on this desktop.
var MACRO_RUNNING = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING.setAccessible(true);
function setMacroRunning(v) { MACRO_RUNNING.set(null, v); }

// `IJ.error(title, msg)` ends in `Macro.abort()` for any non-null title (`IJ.java:843`,
// `:852`), which sets a static this script has to put back -- it does not throw here (the
// throw is gated on a thread name ending in `Macro$`, `Macro.java:74`) and it would
// otherwise ride from one error case into every case after it.
var MACRO_ABORT = Macro.class.getDeclaredField("abort");
MACRO_ABORT.setAccessible(true);
var LAST_ERROR = IJ.class.getDeclaredField("lastErrorMessage");
LAST_ERROR.setAccessible(true);
function resetErrors() {
    MACRO_ABORT.set(null, false);
    LAST_ERROR.set(null, null);
}

// **And the preference table, because one arm of this row writes to it.** `:20-22` hands a
// hyperstack to `ZProjector.run2`, whose `:174` is `Prefs.set(METHOD_KEY, method)` — so the
// `run` group mutates the very key `new ZProjector()` reads its default method out of, and a
// case after that one would measure the case before it. Cleared to the key set this JVM
// started with rather than to an empty table, which is what makes `prefs.written` in the env
// table mean *"this run added a key and did not put it back"*.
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
    METHOD_FIELD.set(null, METHOD_INITIAL);
    resetErrors();
    setOptions(null);
    setMacroRunning(false);
    WindowManager.setTempCurrentImage(null);
    clearForeignPrefs();
}

// ---------------------------------------------------------------------------
// The specimens.
//
// `[bits, slices, h, w, nc, nz, nt]`, with the pixel at (slice, x, y) given by the rule in
// `valueAt` below. **Rules rather than fill rectangles**, which is `fractal_box_counter`'s
// second shape: a stack wants a value per plane and a rectangle list per slice would be
// seventeen of them. The rule is mirrored character for character in the survey and
// `in_md5` is what says the two agree.
//
//   z17    8-bit, 17 slices. The count `docs/wayfinder/command-effects.tsv:198` measured,
//          and a **prime** one: `1` and `17` are the only group sizes the dialog accepts,
//          so this specimen is where the refusal arm is not a hypothetical.
//   z12    16-bit, 12 slices. Six divisors, so the group loop runs 1, 2, 3, 4, 6 and 12
//          turns -- and at 2 the mean of two integers can end in .5, which is the only
//          place `makeOutputImage`'s round-half-up can be told from `np.round`.
//   f32    32-bit, 6 slices, carrying a quiet NaN, both infinities and a negative zero.
//          The specimen that grades `MaxIntensity`/`MinIntensity`'s float arms, where
//          `if (v>f)` and a numpy reduction disagree twice over.
//   t6     8-bit, 6 planes declared `1 x 1 x 6` -- a **t-series**, not a z-stack. Three
//          dimensions, so `isHyperStack()` is false and `run` does not delegate; but
//          `dim[3]` is 1 where `dim[4]` is 6, so `:49-54` writes the projected count into
//          the frame axis and the output comes back a t-series too.
//   z60    8-bit, 60 planes, tiny. Twelve divisors, which is what makes `:67`'s `count<10`
//          visible: the message names ten of them and never 30 or 60, the two a user
//          asking for two projections or one would want.
//   one    a single image. `:16-19`'s refusal, which is before the dialog.
//   hyper  2 channels x 2 z x 2 t. Four dimensions, so `:20-22` hands the click to
//          `ZProjector.run2` and this row becomes the other one.
var SPECIMENS = {
    "z17": [8, 17, 9, 12, 1, 17, 1],
    "z12": [16, 12, 8, 10, 1, 12, 1],
    "f32": [32, 6, 6, 8, 1, 6, 1],
    "t6": [8, 6, 5, 7, 1, 1, 6],
    "z60": [8, 60, 3, 4, 1, 60, 1],
    "one": [8, 1, 6, 6, 1, 1, 1],
    "hyper": [8, 8, 5, 6, 2, 2, 2]
};
var SPECIMEN_ORDER = ["z17", "z12", "f32", "t6", "z60", "one", "hyper"];

// The four planted floats in `f32`, by `(slice, x, y)`. Spelled as raw bits because a NaN
// payload and a negative zero have no decimal form that survives either language's parser.
var F32_SPECIALS = {
    "1,0,0": 0x7FC0DEAD,          // a quiet NaN with a payload
    "2,1,0": 0x7F800000,          // +Infinity
    "3,2,0": 0xFF800000,          // -Infinity
    "4,3,0": 0x80000000           // -0.0, against the +0.0 the rule gives at (4,4,0)
};

function valueAt(name, s, x, y) {
    if (name === "f32") {
        var key = s + "," + x + "," + y;
        if (F32_SPECIALS[key] !== undefined)
            return Float_.intBitsToFloat(F32_SPECIALS[key] | 0);
        if (s === 4 && x === 4 && y === 0) return 0.0;
        return (s * 3) + (x * 0.25) - (y * 0.5);
    }
    if (name === "z12") return (s * 5419 + x * 97 + y * 13) % 65536;
    if (name === "z17") return (s * 37 + x * 5 + y * 11) % 256;
    if (name === "t6") return (s * 13 + x * 3 + y * 7) % 256;
    if (name === "z60") return (s + x * 2 + y * 3) % 256;
    if (name === "one") return (x * 7 + y * 3) % 256;
    return (s * 29 + x * 3 + y * 5) % 256;            // hyper
}

function newProcessor(bits, w, h) {
    if (bits === 8) return new ByteProcessor(w, h);
    if (bits === 16) return new ShortProcessor(w, h);
    if (bits === 32) return new FloatProcessor(w, h);
    return new ColorProcessor(w, h);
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
        stack.addSlice(null, ip);
    }
    var imp = new ImagePlus(name, stack);
    imp.setDimensions(s[4], s[5], s[6]);
    return imp;
}

// ---------------------------------------------------------------------------
// The table
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "specimen", "bits", "w", "h", "nc", "nz", "nt", "method",
               "groupsize", "options", "door", "state", "in_md5", "outcome", "field",
               "value", "note"];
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

// Every plane of an image, in stack order, as one digest. Java's own byte order
// throughout, so the Python side's `tobytes()` on a big-endian view is the same array.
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

// Four corners and the centre of the **first** projected plane, because a digest says
// "different" and nothing else. `floatToRawIntBits` and not `floatToIntBits`: the `f32`
// specimen carries a NaN with a payload precisely so that a NaN arriving by a different
// route can be told from the one that was planted, and the collapsing form would hide it.
function probes(imp) {
    var ip = imp.getStack().getProcessor(1);
    var w = ip.getWidth(), h = ip.getHeight();
    var pts = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1], [(w / 2) | 0, (h / 2) | 0]];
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

// ------------------------------------------------------------------ 1. statics
//
// The class's whole mutable state, and `ZProjector`'s after the one-argument constructor.
// Every constant in `ij1/grouped_z_projector.py` is one of these.
step("statics");
resetStatics();
var staticFields = [["method.initial", jstr(METHOD_INITIAL)],
                    ["groupSize.initial", jstr(GROUPSIZE_FIELD.get(new GroupedZProjector()))],
                    ["ZProjector.METHODS.length", "" + ZProjector.METHODS.length]];
for (var si = 0; si < ZProjector.METHODS.length; si++)
    staticFields.push(["ZProjector.METHODS[" + si + "]", "" + ZProjector.METHODS[si]]);
staticFields.push(["ZProjector.AVG_METHOD", "" + ZProjector.AVG_METHOD]);
staticFields.push(["ZProjector.MEDIAN_METHOD", "" + ZProjector.MEDIAN_METHOD]);
emit({group: "statics", door: "fields",
      note: "GroupedZProjector.java:10-11 -- one static, one uninitialised instance field"},
     staticFields);

// `new ZProjector(imp)` on a **hyperstack**, which is the claim that matters: `:62`'s
// `setImage` sets three fields and `isHyperstack` is not one of them, so the object
// `groupZProject:40` builds is one that will take `doProjection()`'s non-hyperstack arm at
// `:351-354` however the image is shaped.
step("statics: the one-argument constructor");
var ctorSpecimens = ["z17", "hyper"];
for (var ci = 0; ci < ctorSpecimens.length; ci++) {
    resetStatics();
    var cimp = build(ctorSpecimens[ci]);
    var cb = baseFor("statics", ctorSpecimens[ci],
                     {door: "new ZProjector(imp)", state: "after the constructor",
                      note: ci === 0 ? "ZProjector.java:61-63 -- setImage and nothing else"
                                     : ""});
    try {
        var zp0 = new ZProjector(cimp);
        var cf = [["imp.isHyperStack", "" + cimp.isHyperStack()]];
        for (var cj = 0; cj < ZP_NAMES.length; cj++)
            cf.push([ZP_NAMES[cj], jstr(ZP_FIELDS[ZP_NAMES[cj]].get(zp0))]);
        emit(cb, cf);
    } catch (e0) { emitThrew(cb, e0, false); }
}

// ------------------------------------------------------------------ 2. group
//
// `groupZProject(imp, method, groupSize)` -- the whole of the class's arithmetic, driven
// directly because it is public and because the dialog above it only chooses the two
// numbers this takes as arguments.
//
// **The source is rebuilt for every case.** `:39` mutates the input's dimensions and `:45`
// puts them back, so a shared specimen would be measuring the restore as much as the
// projection -- which is a claim worth making, and it is made explicitly by the
// `srcDims`/`src_md5` cells below rather than by reusing an object and hoping.
step("group");
var GROUP_CASES = [
    ["z17", [1, 17]],
    ["z12", [1, 2, 3, 4, 6, 12]],
    ["f32", [1, 2, 3, 6]],
    ["t6", [1, 2, 3, 6]]
];
var METHOD_NAMES = ["AVG", "MAX", "MIN", "SUM", "SD", "MEDIAN"];
var groupCaseCount = 0;
for (var gi = 0; gi < GROUP_CASES.length; gi++) {
    var gname = GROUP_CASES[gi][0], sizes = GROUP_CASES[gi][1];
    for (var gj = 0; gj < sizes.length; gj++) {
        for (var gm = 0; gm < 6; gm++) {
            resetStatics();
            var gimp = build(gname);
            var gb = baseFor("group", gname,
                             {door: "groupZProject", method: METHOD_NAMES[gm],
                              groupsize: sizes[gj],
                              state: "m=" + gm + " g=" + sizes[gj]});
            groupCaseCount++;
            try {
                var out = new GroupedZProjector().groupZProject(gimp, gm, sizes[gj]);
                if (out === null) {
                    emit(gb, [["projection", "null"]]);
                    continue;
                }
                emit(gb, [["title", "" + out.getTitle()],
                          ["bitDepth", "" + out.getBitDepth()],
                          ["w", "" + out.getWidth()],
                          ["h", "" + out.getHeight()],
                          ["dims", dims(out)],
                          ["stackSize", "" + out.getStackSize()],
                          ["dispMin", d2s(out.getDisplayRangeMin())],
                          ["dispMax", d2s(out.getDisplayRangeMax())],
                          ["isComposite", "" + out.isComposite()],
                          ["isHyperStack", "" + out.isHyperStack()],
                          ["openAsHyperStack", "" + out.getOpenAsHyperStack()],
                          ["out_md5", digest(out)],
                          ["probe", probes(out)],
                          ["calDepth", d2s(out.getCalibration().pixelDepth)],
                          // The restore, `:45`. Measured on the object the call mutated.
                          ["srcDims", dims(gimp)],
                          ["srcStackSize", "" + gimp.getStackSize()],
                          ["src_md5", digest(gimp)]]);
            } catch (eg) { emitThrew(gb, eg, false); }
        }
    }
}

// The `:35-36` guard, which is the only validation `groupZProject` does itself.
step("group: the method guard");
var BAD_METHODS = [-1, 6, 99];
for (var bi = 0; bi < BAD_METHODS.length; bi++) {
    resetStatics();
    var bimp = build("z12");
    var bb = baseFor("group", "z12",
                     {door: "groupZProject", method: "" + BAD_METHODS[bi], groupsize: 2,
                      state: "out-of-range method",
                      note: bi === 0 ? "GroupedZProjector.java:35-36 -- null, not an error"
                                     : ""});
    try {
        var bout = new GroupedZProjector().groupZProject(bimp, BAD_METHODS[bi], 2);
        emit(bb, [["projection", bout === null ? "null" : "" + bout.getTitle()],
                  ["srcDims", dims(bimp)],
                  ["src_md5", digest(bimp)]]);
    } catch (eb) { emitThrew(bb, eb, false); }
}

// ------------------------------------------------------------------ 3. dialog
//
// `showDialog(imp)` under macro options -- the outcome, the two values it writes, and the
// three widget facts nothing downstream reads.
step("dialog");
var DIALOG_CASES = [
    ["z17", "", "no options at all: every field takes its own default"],
    ["z17", "group=17", "the default, said out loud"],
    ["z17", "group=1", "one group per slice, which the next group shows is not a copy"],
    ["z17", "group=5", "17 % 5 -- the refusal at :80-83"],
    ["z17", "group=0", "the <1 arm of the same test"],
    ["z17", "group=18", "the >size arm"],
    ["z17", "group=abc", "an unparseable number: NaN, and (int)NaN is 0"],
    ["z17", "group=2.9", "(int) truncates toward zero"],
    ["z17", "projection=[Median] group=17", "the choice, read at :78"],
    ["z12", "", "six divisors and the message names all six"],
    ["z60", "", "twelve divisors and :67 stops at ten"],
    ["t6", "", "a t-series: the default is the stack size, not the frame count"]
];

// The dialog `showDialog` built, out of AWT's register -- see the header.
function lastDialog(title) {
    var ws = Window.getWindows();
    for (var i = ws.length - 1; i >= 0; i--) {
        var w = ws[i];
        if (w instanceof GenericDialog && ("" + w.getTitle()) === title) return w;
    }
    return null;
}

function messageText(gd) {
    var c = gd.getMessage();
    if (c === null) return "null";
    if (c instanceof MultiLineLabel) return "" + c.getText();
    if (c instanceof Label) return "" + c.getText();
    return "" + c.getClass().getName();
}

for (var di = 0; di < DIALOG_CASES.length; di++) {
    resetStatics();
    var dname = DIALOG_CASES[di][0], dopts = DIALOG_CASES[di][1];
    var dimp = build(dname);
    var db = baseFor("dialog", dname,
                     {door: "showDialog", options: dopts === "" ? "(empty)" : dopts,
                      state: dopts === "" ? "(empty)" : dopts, note: DIALOG_CASES[di][2]});
    try {
        setOptions(dopts);
        var gz = new GroupedZProjector();
        var accepted = SHOW_DIALOG.invoke(gz, dimp);
        var gd = lastDialog("Z Project");
        var fields = [["accepted", "" + accepted],
                      ["method", jstr(METHOD_FIELD.get(null))],
                      ["groupSize", jstr(GROUPSIZE_FIELD.get(gz))],
                      ["error", "" + IJ.getErrorMessage()]];
        if (gd === null) {
            fields.push(["dialog", "NOT FOUND"]);
        } else {
            fields.push(["message", messageText(gd)]);
            var choices = gd.getChoices();
            var choice = choices === null || choices.size() === 0 ? null : choices.get(0);
            fields.push(["choiceItems", choice === null ? "null" :
                         "" + choice.getItemCount()]);
            fields.push(["choiceSelected", choice === null ? "null" :
                         "" + choice.getSelectedItem()]);
            var nums = gd.getNumericFields();
            var nf = nums === null || nums.size() === 0 ? null : nums.get(0);
            fields.push(["numericDefault", nf === null ? "null" : "" + nf.getText()]);
        }
        emit(db, fields);
    } catch (ed) { emitThrew(db, ed, false); }
}
resetStatics();

// ------------------------------------------------------------------ 4. run
//
// The click path, end to end, with no window anywhere: `macroRunning` set by reflection
// sends `ImagePlus.show()` down its `setTempCurrentImage` arm, so the projection arrives as
// the current image and is read back from there.
step("run");
var RUN_CASES = [
    ["z17", "", "the default click -- command-effects.tsv:198's own drive"],
    ["z17", "group=1", "one slice per group: the output is slice 1 alone"],
    ["z12", "projection=[Max Intensity] group=3", "four groups of three"],
    ["t6", "group=2", "a t-series comes back a t-series"],
    ["one", "", "GroupedZProjector.java:16-19 -- refused before the dialog"],
    ["hyper", "start=1 stop=2 projection=[Max Intensity]",
     "GroupedZProjector.java:20-22 -- the click becomes Z Project..."],
    ["z17", "group=5", "the dialog refuses and run returns with nothing shown"]
];
for (var ri = 0; ri < RUN_CASES.length; ri++) {
    resetStatics();
    var rname = RUN_CASES[ri][0], ropts = RUN_CASES[ri][1];
    var rimp = build(rname);
    var rb = baseFor("run", rname,
                     {door: "run", options: ropts === "" ? "(empty)" : ropts,
                      state: ropts === "" ? "(empty)" : ropts, note: RUN_CASES[ri][2]});
    try {
        setOptions(ropts);
        setMacroRunning(true);
        WindowManager.setTempCurrentImage(rimp);
        new GroupedZProjector().run("");
        var front = WindowManager.getCurrentImage();
        var made = front !== null && front !== rimp;
        var rf = [["shown", "" + made],
                  ["error", "" + IJ.getErrorMessage()],
                  ["srcDims", dims(rimp)],
                  ["src_md5", digest(rimp)]];
        if (made) {
            var cal = front.getCalibration();
            rf.push(["title", "" + front.getTitle()]);
            rf.push(["bitDepth", "" + front.getBitDepth()]);
            rf.push(["dims", dims(front)]);
            rf.push(["stackSize", "" + front.getStackSize()]);
            rf.push(["isComposite", "" + front.isComposite()]);
            rf.push(["openAsHyperStack", "" + front.getOpenAsHyperStack()]);
            rf.push(["dispMin", d2s(front.getDisplayRangeMin())]);
            rf.push(["dispMax", d2s(front.getDisplayRangeMax())]);
            rf.push(["out_md5", digest(front)]);
            rf.push(["probe", probes(front)]);
            rf.push(["calWidth", d2s(cal.pixelWidth)]);
            rf.push(["calDepth", d2s(cal.pixelDepth)]);
            rf.push(["srcCalDepth", d2s(rimp.getCalibration().pixelDepth)]);
        }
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
// **The witness is `before`, and on this row it has to be.** Every other reference in this
// tree can read `after > 0` as *"a file was loaded"* because none of them writes a
// preference; `ZProjector.run2:174` does, so the two questions come apart here and are asked
// separately. `prefs.written` is what `clearForeignPrefs` is supposed to leave empty.
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("prefs.written", foreign.length === 0 ? "-" : foreign.join(","));
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("method.initial", jstr(METHOD_INITIAL));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("groupCases", groupCaseCount);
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
