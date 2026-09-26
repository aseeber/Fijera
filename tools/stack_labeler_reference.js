// ij1 1.54p reference for ij.plugin.filter.StackLabeler and `Image > Stacks > Label...`,
// under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/stack_labeler_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/stack_labeler_reference.js
//   .venv/Scripts/python.exe tools/stack_labeler_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses. **Neither lock**: no
// Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/stack-labeler-reference.tsv and stack-labeler-env.tsv, which
// tests/test_stack_labeler.py reads back. Findings in docs/wayfinder/stack-labeler-rows.md
// ([#445](https://github.com/aseeber/PyFiji/issues/445)).
//
// THE ROW STOPS AT A **MEASUREMENT**, NOT AT THE DRAW, AND THAT IS WHAT THIS TABLE IS FOR
// =======================================================================================
// A reader of this class expects the refusal at `drawLabel:249`'s `ip.drawString(s)`, which is
// `java.awt.Graphics2D`'s own rasterisation the way `Filler.drawLabel` and
// `HyperStackMaker.labelHyperstack` already name it. It is three statements earlier and in a
// different method. `dialogItemChanged:158` is
//
//     maxWidth = ip.getStringWidth(getString(size, interval, format));
//
// and `ImageProcessor.getStringWidth` (`:1602-1610`) is **not** `FontMetrics.stringWidth`:
//
//     Rectangle2D rect = getStringBounds(s);
//     return (int)Math.max(fontMetrics.getStringBounds(s, fmGraphics).getWidth(),
//                          rect.getX()+rect.getWidth());
//
// The second term comes from `getStringBounds` (`:1615-1620`), which is
// `font.createGlyphVector(fmGraphics.getFontRenderContext(), s).getPixelBounds(...)` -- the
// inked box of the *rasterised* glyphs, off the same `BufferedImage`/`Graphics2D` pair
// `setupFontMetrics:1402-1414` builds under `Java2.setAntialiasedText`. So **measuring the
// string reaches the same rasteriser as drawing it**, and `ij1/filler.py`'s standing sentence
// -- *"Measuring the string is not the missing half: fonts.java_string_bounds_width already
// does that"* -- is true of `TextRoi.stringWidth` and false of this method.
//
// The `width` group is that claim as a measurement rather than as a reading: for each string,
// each font size and each processor type it records `getStringWidth`, both terms of the `max`,
// and which one won.
//
// WHY THE 8-BIT AND 16-BIT SPECIMENS CAN DISAGREE BY A PIXEL
// ==========================================================
// `setupFontMetrics:1406-1407` turns `antialiasedText` **off** for `ShortProcessor` and
// `FloatProcessor`, and the glyph-vector term is a pixel bound, so it shrinks when the
// antialiased fringe goes. `docs/wayfinder/command-effects.tsv:191` drove this row on ADR
// 0014's two specimens -- 64x64x17 8-bit and 96x64x16 16-bit -- and `xloc` is
// `x+maxWidth-textWidth`, so the same label can land one pixel apart on the two. The `width`
// group carries both processor types for exactly this reason.
//
// THE MACRO FORK IS `IJ.macroRunning()` AND THIS SCRIPT DRIVES BOTH ARMS
// ======================================================================
// `docs/wayfinder/macro-fork.tsv:191` records `structural:macro-running@StackLabeler.
// showDialog:59` with both arms `unread` and the verdict `one arm of two`. `IJ.macroRunning()`
// is the bare field (`IJ.java:69, 434-436`), set only by `IJ.run`/`IJ.runMacro`/`IJ.open`
// (`:324`, `:1957`, `:1983`, `:2380`) -- **`Macro.setOptions` does not set it**, which this
// script measured before it relied on it. So a `Macro.setOptions` drive suppresses the dialog
// (`GenericDialog`'s own `macro` flag is `Macro.getOptions()!=null`) and *skips* `:60-66`'s
// reset of six statics, where `command-effects.tsv:191` -- recorded through
// `IJ.run(command, options)` -- took the reset arm. The field is set by reflection so both
// arms are in the table.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, and `"" + aJavaDouble` converts
// through a JS number and prints `16` for `16.0`, so every reflected field goes through `jstr`
// and `java.util.Objects.toString`. `docs/agents/measuring.md` §1 has the list.
var System_ = Java.type("java.lang.System");
var Thread_ = Java.type("java.lang.Thread");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var VirtualStack = Java.type("ij.VirtualStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var StackLabeler = Java.type("ij.plugin.filter.StackLabeler");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var Roi = Java.type("ij.gui.Roi");
var Font = Java.type("java.awt.Font");
var WindowManager = Java.type("ij.WindowManager");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var Objects_ = Java.type("java.util.Objects");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System_.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/stack-labeler-reference.tsv";
var ENV = REPO + "/docs/wayfinder/stack-labeler-env.tsv";

function step(msg) { System_.out.println("[stack-labeler] " + msg); }

// The ambient state, read before anything else -- #89 in #426's sharper form, and this class is
// exactly the shape that form exists for: `:14` **reads** `.label.format` at class load and
// `dialogItemChanged:164` **writes** it, so a `prefs.loaded` taken from the table's size at exit
// would fire on this script's own write. The witness is the key set at entry.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeys() {
    var t = IJPREFS_FIELD.get(null);
    if (t === null) return [];
    var keys = [];
    var e = t.keys();
    while (e.hasMoreElements()) keys.push("" + e.nextElement());
    keys.sort();
    return keys;
}
var PREF_KEYS_BEFORE = prefKeys();
function forgetLabelFormat() {
    var t = IJPREFS_FIELD.get(null);
    if (t !== null) t.remove(".label.format");
}

Thread_.currentThread().setName("Run$_stack_labeler");
function setOptions(s) { Macro.setOptions(Thread_.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection. Every field this class has is private and nothing in ij1 exposes one, and five
// of its eight methods are package-private, so `setAccessible(true)` is what turns "read the
// source" into "measure the method".
var STATIC_NAMES = ["format", "x", "y", "fontSize", "start", "interval", "text",
                    "decimalPlaces", "useOverlay", "useTextToolFont"];
var INSTANCE_NAMES = ["flags", "maxWidth", "fieldWidth", "firstFrame", "lastFrame",
                      "defaultLastFrame", "previewing", "virtualStack", "yoffset"];
var FIELDS = {};
function field(name) {
    if (!FIELDS[name]) {
        var f = StackLabeler.class.getDeclaredField(name);
        f.setAccessible(true);
        FIELDS[name] = f;
    }
    return FIELDS[name];
}
for (var fi = 0; fi < STATIC_NAMES.length; fi++) field(STATIC_NAMES[fi]);
for (var fj = 0; fj < INSTANCE_NAMES.length; fj++) field(INSTANCE_NAMES[fj]);
field("imp"); field("font"); field("color"); field("overlay"); field("baseOverlay");

var FORMATS_FIELD = StackLabeler.class.getDeclaredField("formats");
FORMATS_FIELD.setAccessible(true);
var FORMATS = FORMATS_FIELD.get(null);

var Integer_ = Java.type("java.lang.Integer");
var Double_TYPE = Java.type("double").class;
var Int_TYPE = Java.type("int").class;

var M_GET_RANGE = StackLabeler.class.getDeclaredMethod(
    "getRange", GenericDialog.class, Int_TYPE, Int_TYPE);
M_GET_RANGE.setAccessible(true);
var M_GET_STRING = StackLabeler.class.getDeclaredMethod(
    "getString", Int_TYPE, Double_TYPE, Int_TYPE);
M_GET_STRING.setAccessible(true);
var M_UPDATE_INDEX = StackLabeler.class.getDeclaredMethod("updateIndex", Int_TYPE);
M_UPDATE_INDEX.setAccessible(true);
var M_PAD = StackLabeler.class.getDeclaredMethod("pad", Int_TYPE);
M_PAD.setAccessible(true);
var M_ZERO_FILL = StackLabeler.class.getDeclaredMethod("zeroFill", Int_TYPE);
M_ZERO_FILL.setAccessible(true);

// `IJ.macroRunning` is `private static boolean` (`IJ.java:69`) and `macroRunning()` (`:434-436`)
// is its only public reader. Setting it is what puts `showDialog:59`'s other arm in this table.
var MACRO_RUNNING = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING.setAccessible(true);
var MACRO_RUNNING_INITIAL = MACRO_RUNNING.getBoolean(null);

// `ImageProcessor.fontMetrics` and `fmGraphics` are the two the `max` at `:1609-1610` is taken
// between. Both private, both built lazily by `setupFontMetrics:1402-1414`.
var IP_FM = ImageProcessor.class.getDeclaredField("fontMetrics");
IP_FM.setAccessible(true);
var IP_FMG = ImageProcessor.class.getDeclaredField("fmGraphics");
IP_FMG.setAccessible(true);
var IP_AA = ImageProcessor.class.getDeclaredField("antialiasedText");
IP_AA.setAccessible(true);

// ---------------------------------------------------------------------------
// The specimens. `[w, h, slices, depth, c, z, t]`, mirrored literally in
// tools/stack_labeler_survey.py. `depth` is 8/16/32/24, and a non-zero `c` makes it a
// hyperstack.
//
//   * `a` and `b` are ADR 0014's two, at the sizes `docs/wayfinder/command-effects.tsv:191`
//     recorded -- 64x64x17 8-bit and 96x64x16 16-bit. They are the join back to a running Fiji
//     and they are the pair the `width` group's antialiasing split lands on.
//   * `one` is a single plane, where `setup:42` still adds DOES_STACKS and `IJ.setupDialog`
//     never asks.
//   * `hyper` is 2/3/4 and `hyperz` is 1/5/1: `showDialog:79-84` and `updateIndex:189-196`
//     each fork on `getNFrames()>1` before `getNSlices()>1`, and the two specimens take
//     different arms of both.
//   * `big` is 120 slices and `kilo` is 1000, which is where `fieldWidth`'s four thresholds
//     (`:160-163`) part.
//   * `ten` is exactly 10 slices, and it is the shape that makes `:158`'s off-by-one visible:
//     the width is measured against `getString(defaultLastFrame, ...)` where the last label a
//     click ever draws is `getString(stackSize-1, ...)`, one interval lower. At 17 slices both
//     spellings are two digits wide; at 10 they are `10 ` and `9 `.
//   * `odd` is 101x51x3, `rgb` is a ColorProcessor stack and `flt` a FloatProcessor one --
//     the three processor types `setupFontMetrics` treats differently.
//   * `virt` is an `ij.VirtualStack`, the one specimen where `setup:40` forces `useOverlay`
//     and `:42` withholds DOES_STACKS.
var SPECIMENS = {
    "a":      [64, 64, 17, 8, 0, 0, 0],
    "b":      [96, 64, 16, 16, 0, 0, 0],
    "one":    [64, 64, 1, 8, 0, 0, 0],
    "hyper":  [32, 32, 24, 8, 2, 3, 4],
    "hyperz": [32, 32, 5, 8, 1, 5, 1],
    "big":    [16, 16, 120, 8, 0, 0, 0],
    "kilo":   [8, 8, 1000, 8, 0, 0, 0],
    "ten":    [64, 64, 10, 8, 0, 0, 0],
    "odd":    [101, 51, 3, 8, 0, 0, 0],
    "rgb":    [64, 64, 5, 24, 0, 0, 0],
    "flt":    [32, 32, 4, 32, 0, 0, 0],
    "virt":   [40, 30, 6, 8, 0, 0, 0]
};
var SPECIMEN_ORDER = ["a", "b", "one", "hyper", "hyperz", "big", "kilo", "ten", "odd", "rgb",
                      "flt", "virt"];

function processorFor(depth, w, h) {
    if (depth === 8) return new ByteProcessor(w, h);
    if (depth === 16) return new ShortProcessor(w, h);
    if (depth === 32) return new FloatProcessor(w, h);
    return new ColorProcessor(w, h);
}

// Slice labels with a space and an extension in them, because `LABEL` format reads
// `getShortSliceLabel` (`ImageStack.java:281-293`), which cuts at the first newline and strips
// a four-character extension whose last character is not a digit.
function sliceLabel(i) { return "plane" + i + ".tif"; }

function build(name) {
    var s = SPECIMENS[name];
    var w = s[0], h = s[1], n = s[2], depth = s[3];
    var imp;
    if (name === "virt") {
        var vs = new VirtualStack(w, h, n);
        imp = new ImagePlus(name, vs);
    } else {
        var stack = new ImageStack(w, h);
        for (var i = 1; i <= n; i++) stack.addSlice(sliceLabel(i), processorFor(depth, w, h));
        imp = new ImagePlus(name, stack);
    }
    if (s[4] > 0) {
        imp.setDimensions(s[4], s[5], s[6]);
        imp.setOpenAsHyperStack(true);
    }
    return imp;
}

// ---------------------------------------------------------------------------
// The table
var COLUMNS = ["group", "specimen", "w", "h", "n", "depth", "door", "state",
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

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python side
// recovers the same 64 bits.
function d2s(v) { return "" + Double_.toString(v); }

// **`"" + aJavaDouble` is not `Double.toString(aJavaDouble)` in Nashorn** -- a reflected
// `private static double start` of `16.0` comes back boxed and `"" + it` converts through a JS
// number, which prints `16`. `Objects.toString` dispatches to Java's own.
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

// `java.awt.Rectangle.toString` is `java.awt.Rectangle[x=0,y=0,width=64,height=64]`, which is a
// class name PyFiji has no peer for. The four numbers are the content.
function rectOf(r) {
    return r === null ? "null" : r.x + "," + r.y + "," + r.width + "," + r.height;
}

// **Nashorn's number is a `double` the moment a loop counter has been incremented**, and
// `Method.invoke` then answers `IllegalArgumentException: argument type mismatch` against an
// `int` parameter -- measured: `n=0` boxed as `Integer` and every `n>=1` did not. `|0` is the
// ES5 spelling that forces the int back, and every reflective call below an `int` parameter
// goes through it.
function asInt(v) { return v | 0; }

// **A string cell is bracketed and a number is not**, because `row()` writes `-` for an empty
// cell and `text` is `""` on every shipped default -- so an unbracketed string cell would put
// the class's declared empty text and a missing measurement in the same spelling. The brackets
// are ij1's own macro-options convention for the same problem (`Macro.getValue`), and they also
// make the trailing space `getString`'s NUMBER arm appends visible to a reader.
function sq(v) { return v === null ? "null" : "[" + v + "]"; }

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
// **The cause, not the wrapper.** Every package-private method here is reached through
// `Method.invoke`, which wraps whatever the body threw in an
// `InvocationTargetException` -- so an unwrapped cell would record the reflection and not the
// statement. `getRange("")` throws `ArrayIndexOutOfBoundsException` at `:116` and that is what
// belongs in the table, because it is what a `getRange` called from `dialogItemChanged:139`
// would throw.
function emitThrew(base, e, expected) {
    base.outcome = expected ? "RAISED" : "THREW";
    base.field = "exception";
    var thrown = e;
    if (e !== null && typeof e.getCause === "function" && e.getCause() !== null)
        thrown = e.getCause();
    base.value = ("" + thrown).split(":")[0].split("(")[0];
    row(base);
    if (expected) raisedCount++; else threwCount++;
}

function baseFor(group, name, extra) {
    var s = SPECIMENS[name];
    var b = {group: group, specimen: name, w: s[0], h: s[1], n: s[2], depth: s[3]};
    if (extra) for (var k in extra) b[k] = extra[k];
    return b;
}

// The ten statics, read off the class in one place so every group spells them the same way.
function staticFields(prefix) {
    var out = [];
    for (var i = 0; i < STATIC_NAMES.length; i++) {
        var raw = field(STATIC_NAMES[i]).get(null);
        out.push([prefix + STATIC_NAMES[i],
                  STATIC_NAMES[i] === "text" ? sq(raw) : jstr(raw)]);
    }
    return out;
}

// ij1's own declared values for the ten statics (`:14`, `:17-27`), captured before anything
// runs so every group can put them back. `format` is the one read from a preference.
var STATIC_INITIAL = {};
for (var si0 = 0; si0 < STATIC_NAMES.length; si0++)
    STATIC_INITIAL[STATIC_NAMES[si0]] = field(STATIC_NAMES[si0]).get(null);

function restoreStatics() {
    field("format").setInt(null, Integer_.parseInt("" + STATIC_INITIAL["format"]));
    field("x").setInt(null, Integer_.parseInt("" + STATIC_INITIAL["x"]));
    field("y").setInt(null, Integer_.parseInt("" + STATIC_INITIAL["y"]));
    field("fontSize").setInt(null, Integer_.parseInt("" + STATIC_INITIAL["fontSize"]));
    field("decimalPlaces").setInt(null, Integer_.parseInt("" + STATIC_INITIAL["decimalPlaces"]));
    field("start").setDouble(null, Number(STATIC_INITIAL["start"]));
    field("interval").setDouble(null, Number(STATIC_INITIAL["interval"]));
    field("text").set(null, STATIC_INITIAL["text"]);
    field("useOverlay").setBoolean(null, STATIC_INITIAL["useOverlay"] == true);
    field("useTextToolFont").setBoolean(null, STATIC_INITIAL["useTextToolFont"] == true);
}

// ---------------------------------------------------------------------------
// 1. statics -- the ten the class declares, and the one of them that is a preference read.
//
// `format = (int)Prefs.get("label.format", NUMBER)` is `:14`, a **static** field initialiser, so
// it runs the first time anything touches the class -- which the reflection block above already
// did. `prefs.keysBefore` is 0 under `jjs`, so this is the default arm and the value is ij1's
// own `NUMBER`, which is what `command-effects.tsv:191`'s `+.label.format=0` recorded a running
// Fiji writing back.
step("statics");
var s1 = staticFields("");
s1.push(["formats.length", "" + FORMATS.length]);
for (var fmt = 0; fmt < FORMATS.length; fmt++)
    s1.push(["formats[" + fmt + "]", "" + FORMATS[fmt]]);
s1.push(["prefs.labelFormatBefore",
         PREF_KEYS_BEFORE.indexOf(".label.format") >= 0 ? "present" : "absent"]);
emit({group: "statics", specimen: "-", w: "-", h: "-", n: "-", depth: "-",
      door: "fields", state: "fresh",
      note: "StackLabeler.java:12-27 -- the class's whole static state"}, s1);

// ---------------------------------------------------------------------------
// 2. setup -- `setup(String, ImagePlus)`, `:37-47`, over every specimen.
//
// Four writes and a return, and the one that decides the most is `:42`'s
// `flags += virtualStack?0:DOES_STACKS` -- so a virtual stack is the only image this row will
// not walk, and `:40` has already forced `useOverlay` true for it. `lastFrame` and
// `defaultLastFrame` are both `getStackSize()` here and `showDialog:78-84` computes a *different*
// `defaultLastFrame` as a local, which is the shadowing §3 of the rows doc is about.
step("setup");
for (var ui = 0; ui < SPECIMEN_ORDER.length; ui++) {
    var uname = SPECIMEN_ORDER[ui];
    var ubase = baseFor("setup", uname, {door: "setup", state: "arg=",
                                         note: "StackLabeler.java:37-47"});
    restoreStatics();
    var uimp = build(uname);
    var uplugin = new StackLabeler();
    try {
        var uflags = uplugin.setup("", uimp);
        emit(ubase, [["return", "" + uflags],
                     ["flags", jstr(field("flags").get(uplugin))],
                     ["virtualStack", jstr(field("virtualStack").get(uplugin))],
                     ["firstFrame", jstr(field("firstFrame").get(uplugin))],
                     ["lastFrame", jstr(field("lastFrame").get(uplugin))],
                     ["defaultLastFrame", jstr(field("defaultLastFrame").get(uplugin))],
                     ["baseOverlay", jstr(field("baseOverlay").get(uplugin))],
                     ["useOverlay", jstr(field("useOverlay").get(null))],
                     ["stackSize", "" + uimp.getStackSize()],
                     ["isHyperStack", "" + uimp.isHyperStack()],
                     ["nFrames", "" + uimp.getNFrames()],
                     ["nSlices", "" + uimp.getNSlices()]]);
    } catch (eu) {
        emitThrew(ubase, eu, false);
    }
}
restoreStatics();

// ---------------------------------------------------------------------------
// 3. seed -- `showDialog:50-58`, the selection-derived x, y and font size.
//
//     Rectangle roi = ip.getRoi();
//     if (roi.width<ip.getWidth() || roi.height<ip.getHeight()) {
//         x = roi.x;  y = roi.y+roi.height;
//         fontSize = (int) ((roi.height - 1.10526)/0.934211);
//         if (fontSize<7) fontSize = 7;
//         if (fontSize>80) fontSize = 80;
//     }
//
// Two magic constants with no comment and no citation anywhere in ij1, and they are read off a
// **rectangle**, not off the selection: `ip.getRoi()` is the processor's clip rectangle, so an
// oval or a polygon seeds from its bounds. The whole group is driven through `showDialog` under
// macro options that name none of these three keys, so the field's own default survives
// `getNextNumber` and what is read back is what `:53-57` wrote.
//
// `pfr` is `null` -- `addPreviewCheckbox(null)` is ij1's own "no automatic preview" argument
// (`GenericDialog.java:596`), so the checkbox is added and nothing is wired to it.
step("seed");
var SEED_ROIS = [
    [null, "no selection at all -- ip.getRoi() is the whole plane and :52 is false"],
    [[0, 0, 64, 64], "a selection the size of the image -- :52 is false on both terms"],
    [[32, 32, 16, 16], "command-effects.tsv:191's own roi on specimen a"],
    [[3, 5, 10, 3], "height 3 -> (3-1.10526)/0.934211 = 2.02 -> 2, under the 7 floor"],
    [[1, 2, 20, 90], "height 90 -> 95.2 -> 95, over the 80 ceiling"],
    [[0, 0, 10, 19], "height 19 -> 19.13 -> 19, between the clamps"],
    [[5, 5, 30, 20], "height 20 -> 20.20 -> 20, and y becomes roi.y+roi.height = 25"]
];
for (var di = 0; di < SEED_ROIS.length; di++) {
    var droi = SEED_ROIS[di][0];
    var dbase = baseFor("seed", "a", {
        door: "showDialog", note: "StackLabeler.java:50-58 -- " + SEED_ROIS[di][1],
        state: droi === null ? "roi=none"
                             : "roi=" + droi[0] + "," + droi[1] + "," + droi[2] + "," + droi[3]});
    restoreStatics();
    var dimp = build("a");
    if (droi !== null) dimp.setRoi(new Roi(droi[0], droi[1], droi[2], droi[3]));
    var dplugin = new StackLabeler();
    dplugin.setup("", dimp);
    setOptions("format=0 text=[]");
    try {
        var dret = dplugin.showDialog(dimp, "Label", null);
        emit(dbase, [["return", "" + dret],
                     ["x", jstr(field("x").get(null))],
                     ["y", jstr(field("y").get(null))],
                     ["fontSize", jstr(field("fontSize").get(null))],
                     ["ipRoi", rectOf(dimp.getProcessor().getRoi())]]);
    } catch (ed) {
        emitThrew(dbase, ed, false);
    } finally {
        setOptions(null);
        forgetLabelFormat();
    }
}
restoreStatics();

// ---------------------------------------------------------------------------
// 4. macroarm -- `showDialog:59-76`, both arms of `IJ.macroRunning()`.
//
// The reading `docs/wayfinder/macro-fork.tsv:191` asked for. The arm resets six statics to
// values that are not their declared ones (`format=NUMBER`, `decimalPlaces=0`, `interval=1`,
// `text=""`, `start=0`, `useOverlay=false`, `useTextToolFont=false`) and then rewrites the
// options string twice -- `interval=0` with no `format=` becomes `TEXT` (`:69-70`), and
// ` slice=` becomes ` range=` (`:71-74`), which is a **write to `Macro.setOptions`** and
// therefore visible to every later `getNext*` on the same thread.
//
// Each case is driven twice, once with the field forced true and once false, with the six
// statics pre-set to values the arm would have to overwrite.
step("macroarm");
// **A choice's macro value is the item's *text*, not its index**, and this table paid for that
// reading: `format=1` answered *"1" is not a valid choice for "format"* on `System.err` and
// `getNextChoiceIndex` returned 0 anyway. `formats` is `{"0","0000","00:00","00:00:00","Text",
// "Label"}` (`:12`), so the six spellings are `format=0`, `format=0000`, `format=[00:00]`,
// `format=[00:00:00]`, `format=Text` and `format=Label` -- and the first item's text is the
// digit `0`, which is why `format=0` reads as NUMBER and looks like an index.
var MACRO_CASES = [
    [" format=0000 starting=3 interval=2 x=1 y=2 font=9 text=[hi] range=2-5 ",
     "a plain options string with every key present"],
    [" interval=0 starting=0 ", "interval=0 with no format= -- :69-70 rewrites format to TEXT"],
    [" format=[00:00] interval=0 ", "interval=0 *with* a format= -- the rewrite is suppressed"],
    [" slice=3 interval=1 ", ":71-74 rewrites ` slice=` to ` range=` in Macro.setOptions"],
    [" range=2-9 interval=1 ", "an options string that already says range="]
];
for (var mi = 0; mi < MACRO_CASES.length; mi++) {
    for (var mj = 0; mj < 2; mj++) {
        var running = mj === 0;
        var mbase = baseFor("macroarm", "a", {
            door: "showDialog", state: "running=" + running + "|opt=" + mi,
            note: "StackLabeler.java:59-76 -- " + MACRO_CASES[mi][1]});
        restoreStatics();
        // Six statics set to values the reset arm has to move, so an arm that did not run is
        // visible as the value surviving rather than as a coincidence.
        field("format").setInt(null, 3);
        field("decimalPlaces").setInt(null, 2);
        field("interval").setDouble(null, 7.5);
        field("text").set(null, "seeded");
        field("start").setDouble(null, 99.0);
        field("useOverlay").setBoolean(null, true);
        field("useTextToolFont").setBoolean(null, true);
        var mimp = build("a");
        var mplugin = new StackLabeler();
        mplugin.setup("", mimp);
        setOptions(MACRO_CASES[mi][0]);
        MACRO_RUNNING.setBoolean(null, running);
        try {
            var mret = mplugin.showDialog(mimp, "Label", null);
            var mf = [["return", "" + mret],
                      ["macroRunning", "" + IJ.macroRunning()],
                      ["options.after", sq(Macro.getOptions())],
                      ["firstFrame", jstr(field("firstFrame").get(mplugin))],
                      ["lastFrame", jstr(field("lastFrame").get(mplugin))]];
            var ms = staticFields("");
            for (var mk = 0; mk < ms.length; mk++) mf.push(ms[mk]);
            emit(mbase, mf);
        } catch (em) {
            emitThrew(mbase, em, false);
        } finally {
            MACRO_RUNNING.setBoolean(null, MACRO_RUNNING_INITIAL);
            setOptions(null);
            forgetLabelFormat();
        }
    }
}
restoreStatics();

// ---------------------------------------------------------------------------
// 5. range -- `getRange(gd, start, end)`, `:114-128`, over the string field `addRange` made.
//
// `Tools.split(s, " -")` splits on space **and** hyphen, so a negative bound is not expressible
// and `1 - 17` and `1-17` are the same two tokens. Four repairs follow, in order: NaN becomes
// the bound, out-of-range is clamped, and an inverted pair is thrown away for the *whole*
// range rather than swapped.
//
// Driven with macro options off, so `gd.getNextString()` reads the TextField `addStringField`
// made rather than an options key -- which is the only way to put an arbitrary string in.
step("range");
var RANGE_CASES = [
    ["1-17", "the default addRange writes for a 17-slice stack"],
    ["3-9", "an interior pair"],
    ["0-99", "both bounds outside -- :121-122 clamps each"],
    ["9-3", "inverted -- :123-126 discards both and takes the whole range"],
    ["5", "one token -- d2 is NaN and :120 takes `end`"],
    ["abc", "no number at all -- both parseDouble are NaN"],
    ["1 - 17", "spaces round the hyphen -- the delimiter set has both"],
    ["-4", "a leading hyphen is a *delimiter*, so this is the one token `4`"],
    ["2-5-9", "three tokens -- :117 reads length==2 and falls to NaN"],
    ["", "empty -- Tools.split answers a zero-length array and :116 throws"],
    ["2.7-8.9", "fractional -- :119-120 casts to int, truncating toward zero"]
];
for (var ri = 0; ri < RANGE_CASES.length; ri++) {
    var rbase = baseFor("range", "a", {door: "getRange", state: "text=[" + RANGE_CASES[ri][0] + "]",
                                       note: "StackLabeler.java:114-128 -- " + RANGE_CASES[ri][1]});
    setOptions(null);
    var rgd = new GenericDialog("Label Stacks");
    rgd.addStringField("Range:", RANGE_CASES[ri][0]);
    rgd.resetCounters();
    var rplugin = new StackLabeler();
    try {
        var rr = M_GET_RANGE.invoke(rplugin, rgd, asInt(1), asInt(17));
        emit(rbase, [["result0", d2s(rr[0])], ["result1", d2s(rr[1])]]);
    } catch (er) {
        // `""` is the one case this table asks to throw: `Tools.split` answers a zero-length
        // array and `:116` indexes `range[0]`.
        emitThrew(rbase, er, RANGE_CASES[ri][0] === "");
    } finally {
        rgd.dispose();
    }
}

// ---------------------------------------------------------------------------
// 6. listener -- `dialogItemChanged(gd, null)` through `showDialog`, up to and past `:158`.
//
// Under macro options `GenericDialog.showDialog:1509-1512` disposes without showing, and
// `dispose:1948` calls `finalizeRecording:1573`, which calls the **first** registered listener
// once with a null event. `addDialogListener(this)` is `:100` and `pfr` is null, so this class
// is that first listener and the whole method runs.
//
// Every field below `:158` is in this table too, because ij1 gets there and PyFiji does not:
// `maxWidth`, `fieldWidth` and the `.label.format` write are the measured price of the refusal.
step("listener");
var LISTENER_CASES = [
    ["a", " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-17 ",
     "the shipped defaults, on ADR 0014's 8-bit specimen"],
    ["b", " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-16 ",
     "the same on the 16-bit specimen -- where setupFontMetrics:1406 turns antialiasing off"],
    ["a", " format=0000 starting=1 interval=1 x=5 y=20 font=18 text=[] range=1-17 ",
     "ZERO_PADDED_NUMBER, whose width :158 measures before :159-163 sets fieldWidth"],
    ["a", " format=[00:00] starting=0 interval=90 x=5 y=20 font=18 text=[s] range=1-17 ",
     "MIN_SEC at a 90-second interval -- the minutes field wraps at 60"],
    ["a", " format=[00:00:00] starting=0 interval=3600 x=5 y=20 font=18 text=[] range=1-17 ",
     "HOUR_MIN_SEC at an hour an interval"],
    ["a", " format=Text starting=0 interval=1 x=5 y=20 font=18 text=[hello] range=1-17 ",
     "TEXT -- the string is the text field and nothing else"],
    ["a", " format=Label starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-17 ",
     "LABEL -- getShortSliceLabel, and xloc stops being right-aligned"],
    ["a", " format=0 starting=0 interval=0.25 x=5 y=20 font=18 text=[] range=1-17 ",
     "a fractional interval -- :144-148 reads decimalPlaces off the *typed* string"],
    ["a", " format=0 starting=0 interval=1 x=5 y=4 font=18 text=[] range=1-17 ",
     "y below fontSize -- :154 moves it to fontSize+5"],
    ["a", " format=0 starting=0 interval=1 x=5 y=20 font=7 text=[] range=1-17 ",
     "a 7 px font, where setFont:1572 leaves antialiasing off"],
    ["big", " format=0000 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-120 ",
     "120 slices -- fieldWidth 3"],
    ["kilo", " format=0000 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-1000 ",
     "1000 slices -- fieldWidth 4"],
    ["hyper", " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-4 ",
     "a 2/3/4 hyperstack -- showDialog:79-81 takes nFrames"],
    ["hyperz", " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-5 ",
     "a 1/5/1 hyperstack -- :82-83 takes nSlices"],
    ["a", " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-17 use ",
     "the overlay checkbox ticked"],
    ["virt", " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-6 ",
     "a virtual stack -- :142 forces useOverlay whatever the box said"],
    ["ten", " format=0 starting=0 interval=1 x=5 y=20 font=18 text=[] range=1-10 ",
     "ten slices, where :158's getString(defaultLastFrame) crosses a digit that the widest "
     + "label a click draws -- getString(stackSize-1) -- does not"],
    ["a", " format=0 starting=abc interval=xyz x=5 y=20 font=18 text=[] range=1-17 ",
     "two unparseable numbers -- Tools.parseDouble answers NaN and :149 does not veto"],
    ["a", " format=0 starting=-125 interval=1 x=5 y=20 font=18 text=[] range=1-17 ",
     "a negative start, which getString:256-258 signs by hand"]
];
for (var li = 0; li < LISTENER_CASES.length; li++) {
    var lname = LISTENER_CASES[li][0];
    var lbase = baseFor("listener", lname, {
        door: "dialogItemChanged", state: "opt=" + li,
        note: "StackLabeler.java:130-166 -- " + LISTENER_CASES[li][2]});
    restoreStatics();
    forgetLabelFormat();
    var limp = build(lname);
    var lplugin = new StackLabeler();
    lplugin.setup("", limp);
    setOptions(LISTENER_CASES[li][1]);
    try {
        var lret = lplugin.showDialog(limp, "Label", null);
        var lfont = field("font").get(lplugin);
        var lf = [["return", "" + lret],
                  ["firstFrame", jstr(field("firstFrame").get(lplugin))],
                  ["lastFrame", jstr(field("lastFrame").get(lplugin))],
                  ["maxWidth", jstr(field("maxWidth").get(lplugin))],
                  ["fieldWidth", jstr(field("fieldWidth").get(lplugin))],
                  ["font.name", lfont === null ? "null" : "" + lfont.getName()],
                  ["font.size", lfont === null ? "null" : "" + lfont.getSize()],
                  ["font.style", lfont === null ? "null" : "" + lfont.getStyle()],
                  ["prefs.labelFormat", jstr(IJPREFS_FIELD.get(null) === null ? null
                        : IJPREFS_FIELD.get(null).getProperty(".label.format"))]];
        var ls = staticFields("");
        for (var lk = 0; lk < ls.length; lk++) lf.push(ls[lk]);
        emit(lbase, lf);
    } catch (el) {
        emitThrew(lbase, el, false);
    } finally {
        setOptions(null);
        forgetLabelFormat();
    }
}
restoreStatics();

// ---------------------------------------------------------------------------
// 7. strings -- `getString(index, interval, format)`, `:253-289`, the six formats.
//
// The instance's `start`, `decimalPlaces`, `text`, `firstFrame`, `fieldWidth` and `imp` are set
// by reflection, so this group reaches combinations no options string could produce in one
// dialog -- in particular `fieldWidth` at its **declared zero**, which is the value
// `dialogItemChanged:158` calls this method with and which `:159-163` only assigns afterwards.
step("strings");
var STRING_CASES = [];
var SFORMATS = [0, 1, 2, 3, 4, 5];
var SSTATE = [
    // [start, interval, decimalPlaces, text, firstFrame, fieldWidth, note]
    [0.0, 1.0, 0, "", 1, 0, "the shipped defaults, with fieldWidth at its declared 0"],
    [0.0, 1.0, 0, "", 1, 4, "the same with fieldWidth 4 -- zeroFill's only reader"],
    [0.0, 1.0, 2, "", 1, 4, "two decimal places"],
    [3.0, 2.5, 1, "s", 1, 3, "a fractional interval and a unit suffix"],
    [-125.0, 1.0, 0, "", 1, 2, "a negative time -- :256-258's sign split"],
    [0.0, 90.0, 0, "", 1, 2, "90 a step, so MIN_SEC's minutes wrap and HOUR_MIN_SEC does not"],
    [0.0, 3600.0, 0, "", 1, 2, "an hour a step"],
    [0.0, 1.0, 0, "", 5, 2, "firstFrame 5 -- :254 subtracts it from the index"]
];
var SINDEX = [0, 1, 2, 16, 17, 999];
for (var xi = 0; xi < SSTATE.length; xi++)
    for (var xf = 0; xf < SFORMATS.length; xf++)
        for (var xn = 0; xn < SINDEX.length; xn++)
            STRING_CASES.push([SSTATE[xi], SFORMATS[xf], SINDEX[xn]]);
for (var gi = 0; gi < STRING_CASES.length; gi++) {
    var gst = STRING_CASES[gi][0];
    var gfmt = STRING_CASES[gi][1];
    var gidx = STRING_CASES[gi][2];
    var gbase = baseFor("strings", "a", {
        door: "getString",
        state: "fmt=" + gfmt + "|i=" + gidx + "|st=" + d2s(gst[0]) + "|iv=" + d2s(gst[1]) +
               "|dp=" + gst[2] + "|tx=[" + gst[3] + "]|ff=" + gst[4] + "|fw=" + gst[5],
        note: gfmt === 0 && gidx === 0 ? "StackLabeler.java:253-289 -- " + gst[6] : ""});
    restoreStatics();
    var gimp = build("a");
    var gplugin = new StackLabeler();
    gplugin.setup("", gimp);
    field("start").setDouble(null, gst[0]);
    field("decimalPlaces").setInt(null, gst[2]);
    field("text").set(null, gst[3]);
    field("firstFrame").setInt(gplugin, gst[4]);
    field("fieldWidth").setInt(gplugin, gst[5]);
    try {
        var gs = M_GET_STRING.invoke(gplugin, asInt(gidx), Number(gst[1]), asInt(gfmt));
        emit(gbase, [["string", sq(gs)], ["length", "" + ("" + gs).length]]);
    } catch (eg) {
        emitThrew(gbase, eg, false);
    }
}
restoreStatics();

// ---------------------------------------------------------------------------
// 8. pad and zeroFill -- `:291-302`, the two string helpers.
//
// `pad` widens to two characters and **only** two, so a minute count of 100 comes out three
// characters wide and the colons stop lining up. `zeroFill` widens to `fieldWidth`, which is an
// *instance* field the class assigns three statements below the one that reads it.
step("pad");
var PAD_N = [-5, 0, 1, 9, 10, 59, 60, 100, 1000];
for (var pi = 0; pi < PAD_N.length; pi++) {
    var pbase = baseFor("pad", "a", {door: "pad", state: "n=" + PAD_N[pi],
                                     note: pi === 0 ? "StackLabeler.java:291-295" : ""});
    var pplugin = new StackLabeler();
    try {
        emit(pbase, [["string", sq(M_PAD.invoke(pplugin, asInt(PAD_N[pi])))]]);
    } catch (ep) { emitThrew(pbase, ep, false); }
}
var ZERO_W = [0, 1, 2, 3, 5];
for (var zi = 0; zi < ZERO_W.length; zi++) {
    for (var zj = 0; zj < PAD_N.length; zj++) {
        var zbase = baseFor("pad", "a", {
            door: "zeroFill", state: "fw=" + ZERO_W[zi] + "|n=" + PAD_N[zj],
            note: zi === 0 && zj === 0 ? "StackLabeler.java:297-302" : ""});
        var zplugin = new StackLabeler();
        field("fieldWidth").setInt(zplugin, ZERO_W[zi]);
        try {
            emit(zbase, [["string", sq(M_ZERO_FILL.invoke(zplugin, asInt(PAD_N[zj])))]]);
        } catch (ez) { emitThrew(zbase, ez, false); }
    }
}

// ---------------------------------------------------------------------------
// 9. index -- `updateIndex(n)`, `:189-196`, the hyperstack remap.
//
// `(int)(n*((double)getNFrames()/getStackSize()))`, which is a **rescale and not a lookup**: on
// a 2/3/4 hyperstack of 24 planes the 24 slice indices map onto four frame numbers by
// truncation, so four consecutive planes share a label and the mapping is not the one
// `convertIndexToPosition` gives.
step("index");
for (var ni = 0; ni < SPECIMEN_ORDER.length; ni++) {
    var nname = SPECIMEN_ORDER[ni];
    var nspec = SPECIMENS[nname];
    var nimp = build(nname);
    var nplugin = new StackLabeler();
    nplugin.setup("", nimp);
    var limit = nspec[2] > 26 ? 26 : nspec[2];
    for (var nj = 0; nj < limit; nj++) {
        var nbase = baseFor("index", nname, {
            door: "updateIndex", state: "n=" + nj,
            note: nj === 0 ? "StackLabeler.java:189-196" : ""});
        try {
            var nres = M_UPDATE_INDEX.invoke(nplugin, asInt(nj));
            var npos = nimp.isHyperStack() ? nimp.convertIndexToPosition(asInt(nj + 1)) : null;
            emit(nbase, [["updateIndex", "" + nres],
                         ["isHyperStack", "" + nimp.isHyperStack()],
                         ["position", npos === null ? "-"
                             : npos[0] + "," + npos[1] + "," + npos[2]]]);
        } catch (en) { emitThrew(nbase, en, false); }
    }
}
restoreStatics();

// ---------------------------------------------------------------------------
// 10. width -- `ImageProcessor.getStringWidth`, `:1602-1610`, **and both terms of its max**.
//
// This group is the refusal, measured. `metricBounds` is
// `fontMetrics.getStringBounds(s, fmGraphics).getWidth()` -- a sum of grid-fitted advances, and
// the number `fonts.java_string_bounds_width` already computes from
// `src/pyfiji/ij1/font_advances.txt`. `pixelRight` is `getStringBounds(s).getX()+getWidth()`,
// the right edge of the **inked** box of a `GlyphVector`, which nothing in `src/pyfiji` can
// produce. `winner` says which of the two the `max` took.
//
// `antialiased` is read off the processor after `setFont`, because `setupFontMetrics:1406-1407`
// clears it for `ShortProcessor` and `FloatProcessor` and `setFont:1572-1573` sets it for any
// size >= 14 -- so the same string, the same font and two different bit depths give two
// different pixel bounds.
step("width");
var WIDTH_STRINGS = ["1 ", "17 ", "0", "0001", "00:00", "00:00:00", "Text", "1.0 ",
                     "-01:30 ", "9 ", "10 ", " ", "plane1"];
var WIDTH_SIZES = [7, 12, 18, 24];
var WIDTH_KINDS = [["byte", 8], ["short", 16], ["float", 32], ["color", 24]];
for (var wi = 0; wi < WIDTH_KINDS.length; wi++) {
    for (var wj = 0; wj < WIDTH_SIZES.length; wj++) {
        for (var wk = 0; wk < WIDTH_STRINGS.length; wk++) {
            var wkind = WIDTH_KINDS[wi];
            var wsize = WIDTH_SIZES[wj];
            var wstr = WIDTH_STRINGS[wk];
            var wbase = {group: "width", specimen: "-", w: 64, h: 64, n: "-",
                         depth: wkind[1], door: "getStringWidth",
                         state: "kind=" + wkind[0] + "|size=" + wsize + "|s=[" + wstr + "]",
                         note: (wi === 0 && wj === 0 && wk === 0)
                             ? "ImageProcessor.java:1602-1620, and setupFontMetrics :1402-1414"
                             : ""};
            var wip = processorFor(wkind[1], 64, 64);
            try {
                wip.setFont(new Font("SansSerif", Font.PLAIN, wsize));
                var wtotal = wip.getStringWidth(wstr);
                var wfm = IP_FM.get(wip);
                var wg = IP_FMG.get(wip);
                var wmetric = wfm.getStringBounds(wstr, wg).getWidth();
                var wrect = wip.getStringBounds(wstr);
                var wpixel = wrect.getX() + wrect.getWidth();
                emit(wbase, [["getStringWidth", "" + wtotal],
                             ["metricBounds", d2s(wmetric)],
                             ["pixelRight", d2s(wpixel)],
                             ["fm.stringWidth", "" + wfm.stringWidth(wstr)],
                             ["antialiased", jstr(IP_AA.get(wip))],
                             ["winner", wpixel > wmetric ? "pixel" : "metric"]]);
            } catch (ew) { emitThrew(wbase, ew, false); }
        }
    }
}

// ---------------------------------------------------------------------------
// 11. label -- `ImageStack.getShortSliceLabel`, which `getString`'s LABEL arm reads.
//
// `:281-293`: cut at the first newline, drop a four-character extension whose last character is
// not a digit, then truncate to 60. `getString:281-285` wraps it with an out-of-range guard that
// answers the literal `"void"` and a null guard that answers `"null slice label (n)"`.
step("label");
var LABEL_TEXTS = ["plane1.tif", "two words.tif", "a\nb", "\nlead", "x.tif4", "name",
                   "abcdefghij.tif", null];
for (var bi = 0; bi < LABEL_TEXTS.length; bi++) {
    var bbase = baseFor("label", "a", {
        door: "getShortSliceLabel", state: "label=[" + jstr(LABEL_TEXTS[bi]) + "]",
        note: bi === 0 ? "ImageStack.java:281-293, read by StackLabeler.java:282" : ""});
    var bstack = new ImageStack(8, 8);
    bstack.addSlice(LABEL_TEXTS[bi], new ByteProcessor(8, 8));
    var bimp = new ImagePlus("label", bstack);
    var bplugin = new StackLabeler();
    bplugin.setup("", bimp);
    restoreStatics();
    field("format").setInt(null, 5);
    try {
        emit(bbase, [["short", sq(bstack.getShortSliceLabel(asInt(1)))],
                     ["getString0", sq(M_GET_STRING.invoke(bplugin, asInt(0), 1.0, asInt(5)))],
                     ["getString1", sq(M_GET_STRING.invoke(bplugin, asInt(1), 1.0, asInt(5)))]]);
    } catch (eb) { emitThrew(bbase, eb, false); }
}
restoreStatics();

// ---------------------------------------------------------------------------
setOptions(null);
MACRO_RUNNING.setBoolean(null, MACRO_RUNNING_INITIAL);
forgetLabelFormat();

var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var oi = 0; oi < rows.length; oi++) {
    w0.write(rows[oi] + "\n");
    w0.flush();
}
w0.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pk = 0; pk < PREF_KEYS_AFTER.length; pk++) {
    var k0 = PREF_KEYS_AFTER[pk];
    var seen = false;
    for (var pl = 0; pl < PREF_KEYS_BEFORE.length; pl++) {
        if (PREF_KEYS_BEFORE[pl] === k0) { seen = true; break; }
    }
    if (!seen) foreign.push(k0);
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread_.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("windows.open", WindowManager.getWindowCount());
envRow("macroRunning.initial", "" + MACRO_RUNNING_INITIAL);
envRow("macroRunning.final", "" + IJ.macroRunning());
envRow("macro.options", jstr(Macro.getOptions()));
envRow("format.initial", jstr(STATIC_INITIAL["format"]));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("seedRois", SEED_ROIS.length);
envRow("macroCases", MACRO_CASES.length);
envRow("rangeCases", RANGE_CASES.length);
envRow("listenerCases", LISTENER_CASES.length);
envRow("stringCases", STRING_CASES.length);
envRow("widthStrings", WIDTH_STRINGS.length);
envRow("widthSizes", WIDTH_SIZES.length);
envRow("widthKinds", WIDTH_KINDS.length);
envRow("labelTexts", LABEL_TEXTS.length);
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

System_.exit(0);
