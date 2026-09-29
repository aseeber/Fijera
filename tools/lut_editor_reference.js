// ij1 1.54p reference for ij.plugin.LUT_Editor and `Image > Color > Edit LUT...`,
// under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/lut_editor_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/lut_editor_reference.js
//   .venv/Scripts/python.exe tools/lut_editor_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses. **Neither lock**: no
// Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/lut-editor-reference.tsv and lut-editor-env.tsv, which
// tests/test_lut_editor.py reads back. Findings in docs/wayfinder/lut-editor-rows.md
// ([#371](https://github.com/aseeber/PyFiji/issues/371)).
//
// WHAT IS NEVER CALLED, AND WHY THE LIST IS SHORT BUT NOT EMPTY
// =============================================================
// `LUT_Editor.run` is **not** driven. Three of its statements put something on this desktop or
// end the JVM:
//
//   * `:22`, `:27` and `:37` are `IJ.showMessage`, which with no ImageJ instance is a raw modal
//     `ij.gui.MessageDialog` -- the `desktop` claim this bucket exists to avoid;
//   * `ColorPanel.setup:114-116` is `IJ.noImage()` on a null image, and `IJ.getImage()`'s own
//     null arm is `System.exit(0)` (`IJ.java:1810-1811`, `docs/agents/measuring.md` section 1),
//     which would end this run with status zero and a table that looks merely short;
//   * `:60` is `gd.showDialog()` on a `GenericDialog` this thread has no macro options for, and
//     `Macro.getOptions()` gates on the thread's NAME (`Macro.java:86-95`), so under `jjs` the
//     dialog would open for real and block until somebody killed the process.
//
// So the `row` group reproduces `run`'s macro arm **statement by statement** out of its own
// pieces -- `:30-33`'s `resetMinAndMax`, `:35`'s `new ColorPanel(imp)`, `:36`'s `getMapSize`,
// `:66`'s `applyLUT` and `:67-69`'s property -- and the three message strings are `literal`
// rows read off the source rather than driven. That is the same trade
// `tools/surface_plotter_reference.js` made one row over.
//
// WHY THE `row` GROUP IS THE MACRO ARM AND NOT A CHOICE
// =====================================================
// `GenericDialog.showDialog` under macro options is `dispose(); return;` (`:1506-1512`) and
// `wasCanceled` stays **false**, so `:62`'s test fails and `:66`'s `applyLUT()` runs. Every
// cell of `docs/wayfinder/command-effects.tsv:175` was taken that way, and this group's numbers
// are that cell's: `img.dmin`, `img.dmax` and `img.thr`, on both ADR 0014 specimens.
//
// THE TWO SPECIMENS ARE ADR 0014'S OWN, REBUILT FROM `command_effects.js`' RECIPE
// ===============================================================================
// `SPECIMENS.a` and `SPECIMENS.b` are `buildSpecimenA`/`buildSpecimenB`
// (`command_effects.js:1922-1955`) statement for statement, and `lutStr` here is
// `command_effects.js:1226-1236` -- `mapSize + ":" + hex8(SHA-256 over reds||greens||blues)` --
// so the `lut` field of this table is directly comparable with that file's `img.lut`.
//
// EVERYTHING IN `ColorPanel` IS PACKAGE-PRIVATE, INCLUDING THE CLASS
// ==================================================================
// `class ColorPanel extends Panel` (`LUT_Editor.java:92`) has no modifier, so
// `Java.type("ij.plugin.ColorPanel")` resolves and `new` on it throws -- the constructor, the
// fields and six of the eight methods this table measures all need
// `setAccessible(true)`. #432's precedent, applied to a whole class rather than to one member.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, and `Method.invoke` takes
// `Object...`, which Nashorn **spreads** a Java array across (`docs/agents/measuring.md`, #90):
// every reflected call below goes through `call()`, which builds a real `Object[]`.
var System_ = Java.type("java.lang.System");
var Class_ = Java.type("java.lang.Class");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var Calibration = Java.type("ij.measure.Calibration");
var SplineFitter = Java.type("ij.measure.SplineFitter");
var Color = Java.type("java.awt.Color");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Integer_ = Java.type("java.lang.Integer");
var Double_ = Java.type("java.lang.Double");
var Objects_ = Java.type("java.util.Objects");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteArray = Java.type("byte[]");
var IntArray = Java.type("int[]");
var ObjectArray = Java.type("java.lang.Object[]");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System_.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/lut-editor-reference.tsv";
var ENV = REPO + "/docs/wayfinder/lut-editor-env.tsv";

function step(msg) { System_.out.println("[lut-editor] " + msg); }

// The ambient state, read before anything else -- #89 in #426's sharper form. `LUT_Editor.java`
// names `Prefs` nowhere, but this script resolves `ij.ImagePlus`, which is one
// `new ImagePlus(String)` away from loading the file (#84), so the witness is the key set and
// not a promise.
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

var MD = MessageDigest.getInstance("SHA-256");
// `command_effects.js:670-677`, verbatim: the first four bytes of the digest as hex.
function hex8(bytes) {
    var s = "";
    for (var i = 0; i < 4; i++) {
        var v = bytes[i] & 255;
        s += (v < 16 ? "0" : "") + Integer_.toHexString(v);
    }
    return s;
}
// `command_effects.js:1226-1236`. The one string this table shares with that one.
function lutStr(ip) {
    var cm = ip.getColorModel();
    if (cm === null) return "none";
    if (!(cm instanceof IndexColorModel)) return "direct";
    var n = cm.getMapSize();
    var r = new ByteArray(n), g = new ByteArray(n), b = new ByteArray(n);
    cm.getReds(r); cm.getGreens(g); cm.getBlues(b);
    MD.reset(); MD.update(r); MD.update(g); MD.update(b);
    return n + ":" + hex8(MD.digest());
}
// Three byte arrays over their first `n` entries, in the order `lutStr` feeds them.
function tripleDigest(r, g, b, n) {
    MD.reset();
    var i;
    for (i = 0; i < n; i++) MD.update(r[i]);
    for (i = 0; i < n; i++) MD.update(g[i]);
    for (i = 0; i < n; i++) MD.update(b[i]);
    return n + ":" + hex8(MD.digest());
}
// A handful of entries spelled out, so a digest that moves says *where*. Unsigned, which is
// `&255` everywhere in this class.
function sample(r, g, b, idx) {
    var out = [];
    for (var i = 0; i < idx.length; i++) {
        var k = idx[i];
        out.push(k + ":" + (r[k] & 255) + "," + (g[k] & 255) + "," + (b[k] & 255));
    }
    return out.join(" ");
}
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }
function asInt(v) { return v | 0; }

// ---------------------------------------------------------------------------
// Reflection into ij.plugin.ColorPanel
var CP_CLASS = Class_.forName("ij.plugin.ColorPanel");
var CP_CTOR = CP_CLASS.getDeclaredConstructor(ImagePlus.class);
CP_CTOR.setAccessible(true);

function field(name) {
    var f = CP_CLASS.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}
function method(name, types) {
    // A real `Class[]`, not a JS array: `getDeclaredMethod` is varargs and Nashorn's mapping of
    // a JS array onto one is not the identity -- the same family as #90's `Method.invoke`.
    var m = CP_CLASS.getDeclaredMethod(name, Java.to(types, "java.lang.Class[]"));
    m.setAccessible(true);
    return m;
}
function call(m, target) {
    var rest = Array.prototype.slice.call(arguments, 2);
    var a = new ObjectArray(rest.length);
    for (var i = 0; i < rest.length; i++) a[i] = rest[i];
    return m.invoke(target, a);
}

var INT = Integer_.TYPE;
var F_MAPSIZE = field("mapSize");
var F_REDS = field("reds");
var F_GREENS = field("greens");
var F_BLUES = field("blues");
var F_C = field("c");
var F_INITIAL = field("initialC");
var F_FINAL = field("finalC");
var F_ROWS = field("rows");
var F_COLUMNS = field("columns");
var F_ENTRY_W = field("entryWidth");
var F_ENTRY_H = field("entryHeight");
var F_SCALE_METHOD = field("scaleMethod");
var F_CHOICES = field("choices");
var F_BITDEPTH = field("bitDepth");
var F_ORIGIN = field("origin");

var M_GET_MAP_SIZE = method("getMapSize", []);
var M_GET_MOUSE_ZONE = method("getMouseZone", [INT, INT]);
var M_COLOR_RAMP = method("colorRamp", []);
var M_GET_INDEX = method("getIndex", [INT]);
var M_INVERT = method("invert", []);
var M_APPLY_LUT = method("applyLUT", []);
var M_CANCEL_LUT = method("cancelLUT", []);
var M_UPDATE_LUT = method("updateLut", []);
var M_SCALE = method("scale", [ByteArray.class, ByteArray.class, ByteArray.class, INT]);
var M_REPLICATION = method("scaleUsingReplication",
                           [ByteArray.class, ByteArray.class, ByteArray.class, INT]);
var M_INTERPOLATION = method("scaleUsingInterpolation",
                             [ByteArray.class, ByteArray.class, ByteArray.class, INT]);
var M_SPLINE = method("scaleUsingSplineFitting",
                      [ByteArray.class, ByteArray.class, ByteArray.class, INT]);

function newPanel(imp) { return CP_CTOR.newInstance(args1(imp)); }
function args1(v) { var a = new ObjectArray(1); a[0] = v; return a; }

// ---------------------------------------------------------------------------
// The specimens. `a` and `b` are `command_effects.js:1922-1955`; the other three exist because
// neither ADR 0014 specimen has a non-grey palette, a calibration, or a map shorter than 256 --
// so between them they reach neither `applyLUT`'s scale-up (`:417-427`), nor `getIndex`'s
// `getCValue` (`:262-264`), nor a `cancelLUT` that restores anything.
var SPECIMEN_ORDER = ["a", "b", "fire", "cal", "short"];

function greyModel() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) { r[i] = i; g[i] = i; b[i] = i; }
    return new IndexColorModel(8, 256, r, g, b);
}
// A non-grey ramp with ink in all three channels, so a palette that moves is visible in the
// digest and `cancelLUT` has an origin to put back.
function fireModel() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) { r[i] = i; g[i] = asInt(i / 2); b[i] = 255 - i; }
    return new IndexColorModel(8, 256, r, g, b);
}
// A 40-entry palette: `LUT_Editor.run:36-39` refuses this image outright, and it is the only
// input that reaches `applyLUT`'s `mapSize<256` arm from the class's own state.
function shortModel() {
    var n = 40;
    var r = new ByteArray(n), g = new ByteArray(n), b = new ByteArray(n);
    for (var i = 0; i < n; i++) { r[i] = i * 6; g[i] = 255 - i * 6; b[i] = (i * 13) % 256; }
    return new IndexColorModel(8, n, r, g, b);
}

function buildSpecimenA(w, h, n) {
    var st = new ImageStack(w, h);
    for (var z = 1; z <= n; z++) {
        var ip = new ByteProcessor(w, h);
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++)
                ip.set(x, y, (x * 4 + y * 7 + z * 11) % 256);
        if (z === 1) { ip.set(0, 0, 0); ip.set(1, 0, 255); ip.set(2, 0, 127); ip.set(3, 0, 128); }
        st.addSlice("A" + z, ip);
    }
    return new ImagePlus("s", st);
}
function buildSpecimenB(w, h, n) {
    var st = new ImageStack(w, h);
    for (var z = 1; z <= n; z++) {
        var ip = new ShortProcessor(w, h);
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++) {
                var v = (z === 1) ? 61000 + ((x * 5 + y * 13) % 2000)
                                  : 60000 + ((x * 5 + y * 13 + z * 29) % 5536);
                ip.set(x, y, v);
            }
        if (z === 2) { ip.set(0, 0, 65535); ip.set(1, 0, 60000); }
        st.addSlice("B" + z, ip);
    }
    var imp = new ImagePlus("s", st);
    imp.setDisplayRange(60000, 65535);
    return imp;
}
function buildPlain8(w, h, model) {
    var ip = new ByteProcessor(w, h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            ip.set(x, y, (x * 4 + y * 7 + 11) % 256);
    ip.setColorModel(model);
    return new ImagePlus("s", ip);
}
function buildPlain16(w, h) {
    var ip = new ShortProcessor(w, h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            ip.set(x, y, 1000 + ((x * 5 + y * 13) % 3000));
    return new ImagePlus("s", ip);
}

// The threshold each specimen carries before the row runs. `a` and `b` are the two
// `command-effects.tsv:175` preconditions, character for character.
var PRE_THRESHOLD = {a: [51, 199], b: [61259, 62009], fire: [10, 20], cal: null, short: null};

function build(name) {
    var imp;
    if (name === "a") {
        imp = buildSpecimenA(64, 64, 17);
        imp.getProcessor().setColorModel(greyModel());
    } else if (name === "b") {
        imp = buildSpecimenB(96, 64, 16);
    } else if (name === "fire") {
        imp = buildPlain8(48, 40, fireModel());
    } else if (name === "cal") {
        imp = buildPlain16(48, 40);
        var cal = new Calibration(imp);
        // `getCValue(v)` is then `a + b*v`, which `getIndex:263-264` runs both ends through.
        cal.setFunction(Calibration.STRAIGHT_LINE, [10.0, 0.25], "OD");
        imp.setCalibration(cal);
        imp.setDisplayRange(1000, 3999);
    } else {
        imp = buildPlain8(48, 40, shortModel());
    }
    var thr = PRE_THRESHOLD[name];
    if (thr !== null)
        imp.getProcessor().setThreshold(thr[0], thr[1], ImageProcessor.NO_LUT_UPDATE);
    return imp;
}

// `command_effects.js:1753-1757`, verbatim.
function thrStr(ip) {
    var lo = ip.getMinThreshold();
    return lo === ImageProcessor.NO_THRESHOLD ? "none" : lo + "-" + ip.getMaxThreshold();
}

// ---------------------------------------------------------------------------
// The table
var COLUMNS = ["group", "case", "field", "value", "note"];
var rows = [];
function row(group, cse, fieldName, value, note) {
    var cells = [group, cse, fieldName, value, note];
    for (var i = 0; i < cells.length; i++) {
        var v = cells[i];
        v = (v === undefined || v === null || v === "") ? "-" : "" + v;
        cells[i] = v.split("\t").join("\\t").split("\n").join("\\n");
    }
    rows.push(cells.join("\t"));
}

// ------------------------------------------------------------------ 1. literal
//
// Not derived: the constants and the three message strings, read off the source. They are here
// so the transcription's literals have an oracle rather than a reading, and because the three
// `IJ.showMessage` arms are the ones this instrument refuses to drive.
var CP0 = newPanel(build("a"));
row("literal", "entryWidth", ":93", "" + F_ENTRY_W.getInt(CP0), "static final");
row("literal", "entryHeight", ":93", "" + F_ENTRY_H.getInt(CP0), "static final");
row("literal", "rows", ":94", "" + F_ROWS.getInt(CP0), "");
row("literal", "columns", ":95", "" + F_COLUMNS.getInt(CP0), "");
row("literal", "preferredSize", ":136-138",
    CP0.getPreferredSize().width + "x" + CP0.getPreferredSize().height,
    "columns*entryWidth by rows*entryHeight");
row("literal", "minimumSize", ":140-142",
    CP0.getMinimumSize().width + "x" + CP0.getMinimumSize().height, "the same pair");
(function () {
    var ch = F_CHOICES.get(null);
    for (var i = 0; i < ch.length; i++)
        row("literal", "choices[" + i + "]", ":105", "" + ch[i], "");
    row("literal", "scaleMethod", ":106", "" + F_SCALE_METHOD.get(null),
        "the class default, choices[1] -- a static, so a Set... survives the dialog");
})();
row("literal", "title", ":42", "LUT Editor", "the GenericDialog's title, and all three messages'");
row("literal", "buttons", ":44-53", "Open...\\tSave...\\tSet...\\tInvert...",
    "the four Buttons, in the order buttonPanel adds them");
row("literal", "buttonGrid", ":43", "4x1 gap 0,5", "new GridLayout(4, 1, 0, 5)");
row("literal", "panelInsets", ":59", "10,0,0,0",
    "gd.addPanel(panel, GridBagConstraints.CENTER, new Insets(10, 0, 0, 0))");
row("literal", "msg.noImage", ":22", "No images are open", "IJ.showMessage, never driven here");
row("literal", "msg.rgb", ":27", "RGB images do not use LUTs", "IJ.showMessage");
row("literal", "msg.mapSize", ":37", "LUT must have 256 entries", "IJ.showMessage");
row("literal", "editedSuffix", ":68-69", " (edited)",
    "appended to the LUT.nameKey property, leading space included");
row("literal", "nameKey", "LUT.java", "" + Java.type("ij.process.LUT").nameKey,
    "the property LUT_Editor:67 reads and :69 writes");
row("literal", "resize.numeric", ":306", "Number of Colors:", "the Set... dialog's numeric field");
row("literal", "resize.choice", ":307", "Scale Using:", "the Set... dialog's choice");
step("literal: done");

// ------------------------------------------------------------------ 2. row
//
// `run`'s macro arm, statement by statement. See the header for why `run` itself is not called.
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var name = SPECIMEN_ORDER[si];
    var imp = build(name);
    var ip = imp.getProcessor();
    var bd = imp.getBitDepth();
    row("row", name, "pre.bitDepth", "" + bd, "");
    row("row", name, "pre.dmin", "" + imp.getDisplayRangeMin(), "");
    row("row", name, "pre.dmax", "" + imp.getDisplayRangeMax(), "");
    row("row", name, "pre.thr", thrStr(ip), "");
    row("row", name, "pre.lut", lutStr(ip), "");
    // `:30-33` -- the non-8-bit arm, and the only statement of `run` that moves a pixel value's
    // meaning rather than its palette.
    if (bd !== 8) {
        ip.resetMinAndMax();                                   // :31
        imp.updateAndDraw();                                   // :32
    }
    row("row", name, "reset.dmin", "" + imp.getDisplayRangeMin(),
        bd === 8 ? "no resetMinAndMax on this arm" : ":31");
    row("row", name, "reset.dmax", "" + imp.getDisplayRangeMax(), "");
    row("row", name, "reset.thr", thrStr(ip),
        bd === 8 ? "still set: :31 is not reached" :
                   "ShortProcessor.resetMinAndMax:282-286 ends resetThreshold()");
    var panel = newPanel(imp);                                 // :35
    var mapSize = call(M_GET_MAP_SIZE, panel);
    row("row", name, "mapSize", "" + mapSize, ":36's test is !=256");
    if (mapSize !== 256) {
        // `:37-39` -- the row stops here and the image is left exactly as `:31` left it.
        row("row", name, "verdict", "refused", "IJ.showMessage(:37) and return");
        row("row", name, "post.lut", lutStr(imp.getProcessor()), "unchanged by the row");
        continue;
    }
    call(M_APPLY_LUT, panel);                                  // :66
    var lutName = imp.getProp(Java.type("ij.process.LUT").nameKey);   // :67
    if (lutName !== null && !/ \(edited\)$/.test("" + lutName))       // :68
        imp.setProp(Java.type("ij.process.LUT").nameKey, lutName + " (edited)");  // :69
    row("row", name, "verdict", "applied", ":66's applyLUT");
    row("row", name, "post.dmin", "" + imp.getDisplayRangeMin(), "");
    row("row", name, "post.dmax", "" + imp.getDisplayRangeMax(), "");
    row("row", name, "post.thr", thrStr(imp.getProcessor()),
        "setColorModel:196 is minThreshold = NO_THRESHOLD");
    row("row", name, "post.lut", lutStr(imp.getProcessor()),
        "the SAME bytes in a NEW IndexColorModel -- command-effects.tsv's img.lut cannot see it");
    row("row", name, "post.prop", jstr(imp.getProp(Java.type("ij.process.LUT").nameKey)),
        "null unless the image carried a LUT name");
}
step("row: " + SPECIMEN_ORDER.length + " specimens");

// ------------------------------------------------------------------ 3. zone
//
// `getMouseZone:144-149`. Integer division on both axes and no bound at all -- the clamping is
// `mouseReleased`'s (`:190-199`), not this method's, so a point below the grid answers an index
// past the end of the map.
var ZONE_PANEL = newPanel(build("a"));
var ZONE_CASES = [
    [0, 0, "the first entry"],
    [11, 11, "still entry 0: the last pixel of a 12x12 cell"],
    [12, 0, "one cell right"],
    [0, 12, "one cell down: +columns"],
    [191, 191, "the last drawn cell"],
    [192, 192, "one cell past the grid on both axes -- 272, outside the map"],
    [5, 400, "far below: vertical 33, index 528"],
    [400, 5, "far right: horizontal 33, no wrap"]
];
for (var zi = 0; zi < ZONE_CASES.length; zi++) {
    var zc = ZONE_CASES[zi];
    row("zone", zc[0] + "," + zc[1], "index",
        "" + call(M_GET_MOUSE_ZONE, ZONE_PANEL, zc[0], zc[1]), zc[2]);
}
step("zone: " + ZONE_CASES.length + " cases");

// ------------------------------------------------------------------ 4. ramp
//
// `colorRamp:151-178`. The two ends come out of `c[]` and the fill is written into
// `reds/greens/blues` -- so the method reads one store and writes another, and `:175-176` then
// copies the second back into the first. `initialC>finalC` swaps them at `:152-156`.
var RAMP_CASES = [
    // name           initial final  c[initial]            c[final]
    ["up",              0,    255,  [0, 0, 0],            [255, 255, 255]],
    ["down",          255,      0,  [255, 255, 255],      [0, 0, 0]],
    ["single",         77,     77,  [10, 200, 30],        [10, 200, 30]],
    ["short",          10,     13,  [0, 0, 0],            [255, 128, 64]],
    ["adjacent",       10,     11,  [255, 0, 0],          [0, 0, 255]],
    ["truncating",      0,      2,  [0, 0, 0],            [1, 1, 1]],
    ["descending",     64,    128,  [200, 200, 200],      [8, 8, 8]]
];
for (var ri = 0; ri < RAMP_CASES.length; ri++) {
    var rc = RAMP_CASES[ri];
    var rp = newPanel(build("a"));
    var carr = F_C.get(rp);
    carr[rc[1]] = new Color(rc[3][0], rc[3][1], rc[3][2]);
    carr[rc[2]] = new Color(rc[4][0], rc[4][1], rc[4][2]);
    F_INITIAL.setInt(rp, rc[1]);
    F_FINAL.setInt(rp, rc[2]);
    call(M_COLOR_RAMP, rp);
    var rr = F_REDS.get(rp), rg = F_GREENS.get(rp), rb = F_BLUES.get(rp);
    var lo = Math.min(rc[1], rc[2]), hi = Math.max(rc[1], rc[2]);
    row("ramp", rc[0], "digest", tripleDigest(rr, rg, rb, 256), "the whole 256-entry map");
    row("ramp", rc[0], "ends", sample(rr, rg, rb, [lo, hi]), "");
    row("ramp", rc[0], "middle",
        sample(rr, rg, rb, [lo + asInt((hi - lo) / 4), lo + asInt((hi - lo) / 2)]), "");
    row("ramp", rc[0], "initialC", "" + F_INITIAL.getInt(rp), "after the :152-156 swap");
    row("ramp", rc[0], "finalC", "" + F_FINAL.getInt(rp), "");
}
step("ramp: " + RAMP_CASES.length + " cases");

// ------------------------------------------------------------------ 5. invert
//
// `invert:288-302`. It allocates at `mapSize` and not at 256, so on a short map the reversal is
// of the used entries only and `applyLUT` then scales the result back up.
var INVERT_CASES = [["full", 256], ["short", 40], ["two", 2]];
for (var ii = 0; ii < INVERT_CASES.length; ii++) {
    var ic = INVERT_CASES[ii];
    var iimp0 = build("fire");
    var ipnl = newPanel(iimp0);
    F_MAPSIZE.setInt(ipnl, ic[1]);
    call(M_INVERT, ipnl);
    var ir = F_REDS.get(ipnl), ig = F_GREENS.get(ipnl), ib = F_BLUES.get(ipnl);
    row("invert", ic[0], "digest", tripleDigest(ir, ig, ib, ic[1]), "");
    row("invert", ic[0], "head", sample(ir, ig, ib, [0, 1]), "");
    row("invert", ic[0], "tail", sample(ir, ig, ib, [ic[1] - 2, ic[1] - 1]), "");
    row("invert", ic[0], "image", lutStr(iimp0.getProcessor()),
        "invert:300 calls applyLUT, so the image moved before the repaint");
}
step("invert: " + INVERT_CASES.length + " cases");

// ------------------------------------------------------------------ 6. scale
//
// The three scaling methods, called directly. `scale:325-334` picks between them, and its first
// test makes the choice moot in one direction: **`newSize<mapSize` is replication whatever the
// Scale Using choice says**, so interpolation and spline fitting only ever grow a map.
var SCALE_SIZES = [
    [256, 128], [256, 64], [40, 256], [40, 128], [40, 41], [2, 256], [16, 200], [200, 16]
];
var SCALE_METHODS = ["Replication", "Interpolation", "Spline Fitting"];
function seedBytes(n) {
    // A palette with structure in all three channels, so a method that reads the wrong index
    // moves the digest. Deterministic and reproducible on the Python side.
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) {
        r[i] = (i * 7) % 256;
        g[i] = (255 - i * 3) & 255;
        b[i] = (i * i) % 251;
    }
    return [r, g, b];
}
for (var ssi = 0; ssi < SCALE_SIZES.length; ssi++) {
    var mapSize0 = SCALE_SIZES[ssi][0], newSize = SCALE_SIZES[ssi][1];
    for (var smi = 0; smi < SCALE_METHODS.length; smi++) {
        var mname = SCALE_METHODS[smi];
        var cse = mname.split(" ").join("") + "/" + mapSize0 + "->" + newSize;
        var sp = newPanel(build("a"));
        F_MAPSIZE.setInt(sp, mapSize0);
        F_SCALE_METHOD.set(null, mname);
        var sb = seedBytes();
        var m = smi === 0 ? M_REPLICATION : (smi === 1 ? M_INTERPOLATION : M_SPLINE);
        var outcome = "OK";
        try {
            call(m, sp, sb[0], sb[1], sb[2], newSize);
        } catch (ex) {
            outcome = "THREW:" + ("" + ex.getClass().getSimpleName());
        }
        row("scale", cse, "outcome", outcome, "the method called directly");
        if (outcome === "OK") {
            row("scale", cse, "digest", tripleDigest(sb[0], sb[1], sb[2], newSize), "");
            row("scale", cse, "head", sample(sb[0], sb[1], sb[2], [0, 1, 2]), "");
            var mid = asInt(newSize / 2);
            row("scale", cse, "mid", sample(sb[0], sb[1], sb[2], [mid]), "");
            row("scale", cse, "tail",
                sample(sb[0], sb[1], sb[2], [newSize - 2, newSize - 1]), "");
        }
        // `scale`'s own dispatch for the same pair, so the three-way test at `:326-333` is
        // graded rather than assumed.
        var dp = newPanel(build("a"));
        F_MAPSIZE.setInt(dp, mapSize0);
        var db = seedBytes();
        var dOutcome = "OK";
        try {
            call(M_SCALE, dp, db[0], db[1], db[2], newSize);
        } catch (ex2) {
            dOutcome = "THREW:" + ("" + ex2.getClass().getSimpleName());
        }
        row("scale", cse, "dispatch.outcome", dOutcome, "scale(), not the method by name");
        if (dOutcome === "OK")
            row("scale", cse, "dispatch.digest",
                tripleDigest(db[0], db[1], db[2], newSize),
                "equal to digest above only where :326-333 picks this method");
    }
}
F_SCALE_METHOD.set(null, "Interpolation");
step("scale: " + (SCALE_SIZES.length * SCALE_METHODS.length) + " cases");

// ------------------------------------------------------------------ 7. spline
//
// `ij.measure.SplineFitter`'s int-array door, which is the only one `LUT_Editor` uses
// (`:392-401`). Measured on its own so a divergence in the fit is attributable to the fitter
// rather than to the caller's knot arithmetic.
var SPLINE_CASES = [
    [[0, 1, 2, 3], [0, 10, 20, 30], "a straight line through four knots"],
    [[0, 2, 4, 6], [0, 100, 0, 100], "alternating, so the second derivative is large"],
    [[0, 1, 3, 7, 15], [5, 5, 5, 5, 5], "constant: every y2 is zero"],
    [[0, 10, 20], [0, 255, 0], "three knots, a peak"],
    [[0, 1], [0, 255], "two knots, which is the smallest the forward pass accepts"]
];
var SPLINE_XP = [0, 0.5, 1, 1.5, 2.5, 3, 7, 10, 15];
for (var spi = 0; spi < SPLINE_CASES.length; spi++) {
    var sc = SPLINE_CASES[spi];
    var xs = Java.to(sc[0], IntArray), ys = Java.to(sc[1], IntArray);
    var fitter = new SplineFitter(xs, ys, sc[0].length);
    for (var xpi = 0; xpi < SPLINE_XP.length; xpi++) {
        var xp = SPLINE_XP[xpi];
        var v = fitter.evalSpline(xs, ys, sc[0].length, xp);
        row("spline", spi + "@" + xp, "value", "" + Double_.toString(v),
            xpi === 0 ? sc[2] : "");
    }
}
step("spline: " + SPLINE_CASES.length + " knot sets");

// ------------------------------------------------------------------ 8. index
//
// `getIndex:256-268`, the status-bar string. On 8-bit it is the index; otherwise it is the
// index plus the calibrated value the display range maps it to, at 2 decimals when the range is
// under 100 and none otherwise.
var INDEX_CASES = ["a", "b", "cal"];
var INDEX_AT = [0, 1, 127, 128, 254, 255];
for (var xi = 0; xi < INDEX_CASES.length; xi++) {
    var iname = INDEX_CASES[xi];
    var iimp = build(iname);
    if (iimp.getBitDepth() !== 8) { iimp.getProcessor().resetMinAndMax(); }
    var ipanel = newPanel(iimp);
    for (var ai = 0; ai < INDEX_AT.length; ai++)
        row("index", iname + "@" + INDEX_AT[ai], "text",
            "" + call(M_GET_INDEX, ipanel, INDEX_AT[ai]),
            ai === 0 ? "bitDepth " + iimp.getBitDepth() : "");
}
// The digits fork at `:266`: `(max-min)<100 ? 2 : 0`. `cal` has a range of 2999*0.25 and `b` of
// 1294, so neither reaches it -- this case does, and it is the only reason it exists.
(function () {
    var narrow = buildPlain16(16, 16);
    narrow.setDisplayRange(1000, 1050);
    var np = newPanel(narrow);
    for (var ai = 0; ai < INDEX_AT.length; ai++)
        row("index", "narrow@" + INDEX_AT[ai], "text", "" + call(M_GET_INDEX, np, INDEX_AT[ai]),
            ai === 0 ? "max-min is 50, so :266 gives 2 digits" : "");
})();
step("index: " + (INDEX_CASES.length + 1) + " specimens");

// ------------------------------------------------------------------ 9. apply
//
// `applyLUT:415-436` with a short map, which is the arm `:417-427` exists for: the used entries
// are copied into a fresh 256-long buffer and `scale` grows them to 256 by whichever method the
// static is parked on.
var APPLY_CASES = [["Replication", 40], ["Interpolation", 40], ["Spline Fitting", 40],
                   ["Interpolation", 2], ["Interpolation", 255], ["Interpolation", 256]];
for (var api = 0; api < APPLY_CASES.length; api++) {
    var meth = APPLY_CASES[api][0], ms = APPLY_CASES[api][1];
    var aimp = build("fire");
    var apanel = newPanel(aimp);
    F_MAPSIZE.setInt(apanel, ms);
    F_SCALE_METHOD.set(null, meth);
    var acase = meth.split(" ").join("") + "@" + ms;
    var aOut = "OK";
    try {
        call(M_APPLY_LUT, apanel);
    } catch (ex3) {
        aOut = "THREW:" + ("" + ex3.getClass().getSimpleName());
    }
    row("apply", acase, "outcome", aOut, "");
    if (aOut === "OK") {
        row("apply", acase, "lut", lutStr(aimp.getProcessor()),
            "what the image is drawn through afterwards");
        row("apply", acase, "thr", thrStr(aimp.getProcessor()), "cleared by setColorModel:196");
        row("apply", acase, "dmin", "" + aimp.getDisplayRangeMin(),
            "a new colour model does not move the range");
    }
}
F_SCALE_METHOD.set(null, "Interpolation");
step("apply: " + APPLY_CASES.length + " cases");

// ------------------------------------------------------------------ 10. cancel
//
// `cancelLUT:405-413`. `origin` is the model `setup:122` captured, so a cancel puts back the
// palette the image arrived with -- and sets `mapSize = 256` on the way, whatever it was.
var CANCEL_CASES = [["untouched", -1], ["afterInvert", -1], ["shortMap", 40]];
for (var ci = 0; ci < CANCEL_CASES.length; ci++) {
    var cname = CANCEL_CASES[ci][0];
    var cimp = build("fire");
    var before = lutStr(cimp.getProcessor());
    var cpanel = newPanel(cimp);
    if (cname === "afterInvert") call(M_INVERT, cpanel);
    if (CANCEL_CASES[ci][1] > 0) F_MAPSIZE.setInt(cpanel, CANCEL_CASES[ci][1]);
    row("cancel", cname, "before", before, "");
    row("cancel", cname, "midway", lutStr(cimp.getProcessor()), "");
    call(M_CANCEL_LUT, cpanel);
    row("cancel", cname, "after", lutStr(cimp.getProcessor()), "");
    row("cancel", cname, "mapSize", "" + call(M_GET_MAP_SIZE, cpanel), ":411 sets 256");
    row("cancel", cname, "restored", "" + (("" + lutStr(cimp.getProcessor())) === ("" + before)),
        "whether the origin came back");
}
step("cancel: " + CANCEL_CASES.length + " cases");

// ------------------------------------------------------------------ 11. updateLut
//
// `updateLut:277-286` re-reads the palette off the image, which is how the `Open...` button's
// result reaches the grid. Driven here by changing the image's model behind the panel's back --
// `IJ.run("LUT... ")` is a menu row and this instrument drives no rows.
(function () {
    var uimp = build("fire");
    var upanel = newPanel(uimp);
    var ur = F_REDS.get(upanel), ug = F_GREENS.get(upanel), ub = F_BLUES.get(upanel);
    row("updatelut", "before", "digest", tripleDigest(ur, ug, ub, 256), "setup:127-129's read");
    uimp.getProcessor().setColorModel(greyModel());
    row("updatelut", "stale", "digest", tripleDigest(ur, ug, ub, 256),
        "the panel has not looked again");
    call(M_UPDATE_LUT, upanel);
    ur = F_REDS.get(upanel); ug = F_GREENS.get(upanel); ub = F_BLUES.get(upanel);
    row("updatelut", "after", "digest", tripleDigest(ur, ug, ub, 256), ":281-283");
    row("updatelut", "after", "image", lutStr(uimp.getProcessor()),
        "equal to the panel's digest once both are 256 long");
})();
step("updatelut: done");

// ------------------------------------------------------------------ write
var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w.write(rows[wi] + "\n");
    w.flush();
}
w.close();

var PREF_KEYS_AFTER = prefKeys();
function minus(a, b) {
    var out = [];
    for (var i = 0; i < a.length; i++) if (b.indexOf(a[i]) < 0) out.push(a[i]);
    return out;
}
var GAINED = minus(PREF_KEYS_AFTER, PREF_KEYS_BEFORE);

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.gained", GAINED.length === 0 ? "-" : GAINED.join(","));
envRow("prefs.loaded", PREF_KEYS_AFTER.length > 0);
envRow("scaleMethod.atExit", "" + F_SCALE_METHOD.get(null));
envRow("specimens", SPECIMEN_ORDER.join(","));
envRow("rows", rows.length);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei2 = 0; ei2 < env.length; ei2++) {
    we.write(env[ei2] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("prefs: " + PREF_KEYS_BEFORE.length + " -> " + PREF_KEYS_AFTER.length + " keys, so the run "
     + (PREF_KEYS_AFTER.length > 0 ? "DID" : "did NOT") + " load this machine's preferences");

System_.exit(0);
