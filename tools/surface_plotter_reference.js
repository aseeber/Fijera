// ij1 1.54p reference for ij.plugin.SurfacePlotter and `Analyze > Surface Plot...`,
// under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/surface_plotter_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/surface_plotter_reference.js
//   .venv/Scripts/python.exe tools/surface_plotter_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses. **Neither lock**: no
// Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/surface-plotter-reference.tsv and surface-plotter-env.tsv, which
// tests/test_surface_plotter.py reads back. Findings in
// docs/wayfinder/surface-plotter-rows.md
// ([#407](https://github.com/aseeber/PyFiji/issues/407)).
//
// THE TWO SPECIMENS ARE ADR 0014'S OWN, REBUILT FROM `command_effects.js`' RECIPE
// ===============================================================================
// `docs/wayfinder/command-effects.tsv:358` is this row driven by a running Fiji on specimens
// a and b, and both cells carry `img.px` -- a SHA-256 of the plot's pixels. A purpose-built
// reference that used its own specimens could not be compared to them, so `SPECIMENS.a` and
// `SPECIMENS.b` below are `buildSpecimenA`/`buildSpecimenB` (`command_effects.js:1922-1955`)
// copied statement for statement, and the `plot@harness` cells of this table are the same
// eight hex characters that file recorded months earlier.
//
// **The digest is `hex8` of SHA-256 over `ImageStack.getPixels(1)`**, which is
// `command_effects.js:1212-1218`' `stackDigest` for a single-slice image, so the two tables
// are directly comparable and `tests/test_surface_plotter.py` asserts they agree.
//
// WHY `harness` AND `click` ARE DIFFERENT ARMS OF THE SAME ROW
// ============================================================
// `command_effects.js` drives every row with one options string, and
// `GenericDialog.getNextBoolean` (`:1340-1354`) reads the widget and **discards** it, so every
// checkbox of this dialog read false. `docs/wayfinder/recorded-defaults.md:117` recorded the
// **click** as `polygon=100 shade draw_axis smooth`, and that document files this row under
// `diverges`. Both arms are in this table: `harness` is the one the committed cell describes
// and `click` is the one a user produces. PyFiji answers the first and refuses the second at
// `drawAndLabelAxis:303` -- `surface_plotter_survey.GATED` is where that is recorded.
//
// WHAT IS REFLECTED AND WHAT IS NOT
// ==================================
// `makeSurfacePlot` is **public** (`:128`), so the plot itself needs no reflection. What does:
//
//   * the ten statics (`:17-27`), because the dialog is the only writer in ij1;
//   * `img`, `lut` and `invertedLut`, three instance fields `run` sets before `:128` reads
//     them;
//   * `p1x`..`p3y` (`:37-39`), the three bottom corners, which are the only part of
//     `:137-179`'s geometry that survives the method -- `polygons`, `xinc`, `yinc`, `xstart`,
//     `ystart` and `ybase` are locals and cannot be read. They are recoverable from the
//     corners and the window size and the `geometry` group records both, which is what lets
//     `surface_plotter.geometry` be graded rather than believed.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, and `"" + aJavaDouble` converts
// through a JS number and prints `16` for `16.0`, so every reflected field goes through `jstr`
// and `java.util.Objects.toString`. `docs/agents/measuring.md` §1 has the list.
var System_ = Java.type("java.lang.System");
var Thread_ = Java.type("java.lang.Thread");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ByteBlitter = Java.type("ij.process.ByteBlitter");
var Blitter = Java.type("ij.process.Blitter");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var LookUpTable = Java.type("ij.LookUpTable");
var SurfacePlotter = Java.type("ij.plugin.SurfacePlotter");
var Calibration = Java.type("ij.measure.Calibration");
var Roi = Java.type("ij.gui.Roi");
var Rectangle = Java.type("java.awt.Rectangle");
var Color = Java.type("java.awt.Color");
var Font = Java.type("java.awt.Font");
var WindowManager = Java.type("ij.WindowManager");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var Objects_ = Java.type("java.util.Objects");
var MessageDigest = Java.type("java.security.MessageDigest");
var Integer_ = Java.type("java.lang.Integer");
var ByteArray = Java.type("byte[]");
var IntArray = Java.type("int[]");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System_.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/surface-plotter-reference.tsv";
var ENV = REPO + "/docs/wayfinder/surface-plotter-env.tsv";

function step(msg) { System_.out.println("[surface-plotter] " + msg); }

// The ambient state, read before anything else -- #89 in #426's sharper form. Nothing in this
// class reads a preference, but `ij.io.Opener`'s static initialiser loads the whole file and
// `IJ.d2s` is one import away, so the witness is taken rather than argued.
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
// `command_effects.js:685-694`, the arms this table can reach.
function bytesOf(px) {
    var cn = String(px.getClass().getName());
    if (cn === "[B") return px;
    var n = px.length, bb;
    if (cn === "[S") { bb = ByteBuffer.allocate(n * 2); bb.asShortBuffer().put(px); return bb.array(); }
    if (cn === "[I") { bb = ByteBuffer.allocate(n * 4); bb.asIntBuffer().put(px); return bb.array(); }
    if (cn === "[F") { bb = ByteBuffer.allocate(n * 4); bb.asFloatBuffer().put(px); return bb.array(); }
    return null;
}
function pixelDigest(ip) {
    MD.reset();
    MD.update(bytesOf(ip.getPixels()));
    return hex8(MD.digest());
}
// The palette, so a plot that differs only in its colour model is not read as identical.
function lutDigest(ip) {
    var cm = ip.getColorModel();
    if (cm === null) return "none";
    if (!(cm instanceof IndexColorModel)) return "direct";
    var n = cm.getMapSize();
    var r = new ByteArray(n), g = new ByteArray(n), b = new ByteArray(n);
    cm.getReds(r); cm.getGreens(g); cm.getBlues(b);
    MD.reset(); MD.update(r); MD.update(g); MD.update(b);
    return n + ":" + hex8(MD.digest());
}

function d2s(v) { return "" + Double_.toString(v); }
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }
function asInt(v) { return v | 0; }

// ---------------------------------------------------------------------------
// The specimens. `a` and `b` are `command_effects.js:1922-1955` statement for statement --
// see the header. The other three exist because the two ADR 0014 specimens share a grey LUT,
// a `NONE` calibration and a non-inverted ramp, so between them they exercise neither
// `fixLut`, nor `:293-296`'s `getCValue`, nor `:151`'s `invert`.
var SPECIMENS = {
    // name        w   h   n  depth  lut        calibrated  invertedLut
    a:        [ 64, 64, 17,  8, "grey",  false, false],
    b:        [ 96, 64, 16, 16, "grey",  false, false],
    fire:     [ 48, 40,  1,  8, "fire",  false, false],
    inverted: [ 48, 40,  1,  8, "inv",   false, true ],
    cal:      [ 48, 40,  1,  8, "grey",  true,  false]
};
var SPECIMEN_ORDER = ["a", "b", "fire", "inverted", "cal"];

function greyLut() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) { r[i] = i; g[i] = i; b[i] = i; }
    return new IndexColorModel(8, 256, r, g, b);
}
function invertedLutModel() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) { r[i] = 255 - i; g[i] = 255 - i; b[i] = 255 - i; }
    return new IndexColorModel(8, 256, r, g, b);
}
// A non-grey ramp with ink at both ends, so `fixLut`'s two reserved indices have somewhere
// to show: `isGrayscale` is false the moment one channel differs from another.
function fireLut() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) {
        r[i] = i;
        g[i] = asInt(i / 2);
        b[i] = 255 - i;
    }
    return new IndexColorModel(8, 256, r, g, b);
}
function modelFor(kind) {
    if (kind === "fire") return fireLut();
    if (kind === "inv") return invertedLutModel();
    return greyLut();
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
// The three extra specimens are one slice of `a`'s arithmetic at a different shape, so their
// pixels are as reproducible in Python as the two real ones.
function buildPlain(w, h, n) {
    var st = new ImageStack(w, h);
    for (var z = 1; z <= n; z++) {
        var ip = new ByteProcessor(w, h);
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++)
                ip.set(x, y, (x * 4 + y * 7 + z * 11) % 256);
        st.addSlice("P" + z, ip);
    }
    return new ImagePlus("s", st);
}

function build(name) {
    var s = SPECIMENS[name];
    var w = s[0], h = s[1], n = s[2], depth = s[3];
    var imp;
    if (name === "a") imp = buildSpecimenA(w, h, n);
    else if (name === "b") imp = buildSpecimenB(w, h, n);
    else imp = buildPlain(w, h, n);
    if (depth === 8) imp.getProcessor().setColorModel(modelFor(s[4]));
    if (s[5]) {
        var cal = new Calibration(imp);
        // `Calibration.setFunction(STRAIGHT_LINE, {a, b}, unit)` -- `getCValue(v)` is then
        // `a + b*v`, which is what `:294-295` runs both ends of the z axis through.
        cal.setFunction(Calibration.STRAIGHT_LINE, [10.0, 0.25], "OD");
        imp.setCalibration(cal);
    }
    return imp;
}

// ---------------------------------------------------------------------------
// The dialog arms. Order is the seven checkboxes' own (`:99-105`) plus the multiplier.
//   [name, polygonMultiplier, wireframe, grayscale, axis, whiteBg, blackFill, oneToOne, smooth]
var CASES = [
    ["harness", 100, false, false, false, false, false, false, false],
    ["click",   100, false, true,  true,  false, false, false, true ],
    ["shade",   100, false, true,  false, false, false, false, false],
    ["smooth",  100, false, false, false, false, false, false, true ],
    ["wire",    100, true,  false, false, false, false, false, false],
    ["wireshade", 100, true, true,  false, false, false, false, false],
    ["white",   100, false, false, false, true,  false, false, false],
    ["black",   100, false, false, false, false, true,  false, false],
    ["one",     100, false, false, false, false, false, true,  false],
    ["axis",    100, false, false, true,  false, false, false, false],
    ["axisblack", 100, false, false, true, false, true,  false, false],
    ["mult10",   10, false, false, false, false, false, false, false],
    ["mult50",   50, false, false, false, false, false, false, false],
    ["mult200", 200, false, false, false, false, false, false, false],
    ["mult400", 400, false, false, false, false, false, false, false]
];

// The selections. `32,32,16,16` is the harness's own precondition and is what
// `command-effects.tsv:358` was driven with; the other two exist because a square selection
// cannot tell `roi.width` from `roi.height` and `:311`/`:317` swap them.
var ROIS = [["sel", 32, 32, 16, 16], ["wide", 4, 8, 40, 12], ["full", -1, -1, -1, -1]];

// ---------------------------------------------------------------------------
// The table
var COLUMNS = ["group", "specimen", "roi", "case", "outcome", "field", "value", "note"];
var rows = [];
var okCount = 0, threwCount = 0, raisedCount = 0;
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

// ---------------------------------------------------------------------------
// Reflection
var STATIC_NAMES = ["plotWidth", "polygonMultiplier", "oneToOne", "firstTime",
                    "showWireframe", "showGrayscale", "showAxis", "whiteBackground",
                    "blackFill", "smooth"];
var STATICS = {};
for (var si = 0; si < STATIC_NAMES.length; si++) {
    var f = SurfacePlotter.class.getDeclaredField(STATIC_NAMES[si]);
    f.setAccessible(true);
    STATICS[STATIC_NAMES[si]] = f;
}
var STATIC_INITIAL = {};
for (var sj = 0; sj < STATIC_NAMES.length; sj++)
    STATIC_INITIAL[STATIC_NAMES[sj]] = jstr(STATICS[STATIC_NAMES[sj]].get(null));

var FIELD_NAMES = ["img", "invertedLut", "lut", "p1x", "p1y", "p2x", "p2y", "p3x", "p3y"];
var FIELDS = {};
for (var fi = 0; fi < FIELD_NAMES.length; fi++) {
    var g = SurfacePlotter.class.getDeclaredField(FIELD_NAMES[fi]);
    g.setAccessible(true);
    FIELDS[FIELD_NAMES[fi]] = g;
}

var MAKE = SurfacePlotter.class.getDeclaredMethod(
    "makeSurfacePlot", ImageProcessor.class);
MAKE.setAccessible(true);
var TRIM = SurfacePlotter.class.getDeclaredMethod(
    "trimPlot", ImageProcessor.class, Java.type("int").class);
TRIM.setAccessible(true);
var CLEAR = SurfacePlotter.class.getDeclaredMethod(
    "clearAboveProfile", ImageProcessor.class, Java.type("double[]").class,
    Java.type("int").class, Java.type("double").class);
CLEAR.setAccessible(true);

function applyCase(c) {
    STATICS["plotWidth"].setInt(null, 350);
    STATICS["polygonMultiplier"].setInt(null, asInt(c[1]));
    STATICS["showWireframe"].setBoolean(null, c[2]);
    STATICS["showGrayscale"].setBoolean(null, c[3]);
    STATICS["showAxis"].setBoolean(null, c[4]);
    STATICS["whiteBackground"].setBoolean(null, c[5]);
    STATICS["blackFill"].setBoolean(null, c[6]);
    STATICS["oneToOne"].setBoolean(null, c[7]);
    STATICS["smooth"].setBoolean(null, c[8]);
    STATICS["firstTime"].setBoolean(null, false);
}

// `run:47` and `:61` are the two statements `makeSurfacePlot` depends on and does not make.
function seed(sp, imp) {
    FIELDS["img"].set(sp, imp);
    FIELDS["invertedLut"].setBoolean(sp, imp.getProcessor().isInvertedLut());
    FIELDS["lut"].set(sp, imp.createLut());
    var names = ["p1x", "p1y", "p2x", "p2y", "p3x", "p3y"];
    for (var i = 0; i < names.length; i++) FIELDS[names[i]].setDouble(sp, 0.0);
}

function roiOf(imp, r) {
    if (r[1] < 0) return null;
    return new Roi(r[1], r[2], r[3], r[4]);
}

// ---------------------------------------------------------------------------
// Group `plot` -- the whole method, per specimen, selection and dialog arm.
step("plot");
for (var pi = 0; pi < SPECIMEN_ORDER.length; pi++) {
    var name = SPECIMEN_ORDER[pi];
    for (var ri = 0; ri < ROIS.length; ri++) {
        var rspec = ROIS[ri];
        for (var ci = 0; ci < CASES.length; ci++) {
            var c = CASES[ci];
            var base = {group: "plot", specimen: name, roi: rspec[0], case: c[0]};
            var imp = build(name);
            var roi = roiOf(imp, rspec);
            if (roi !== null) imp.setRoi(roi);
            applyCase(c);
            var sp = new SurfacePlotter();
            seed(sp, imp);
            try {
                var plot = MAKE.invoke(sp, imp.getProcessor());
                var fields = [["w", plot.getWidth()], ["h", plot.getHeight()],
                              ["bd", plot.getBitDepth()],
                              ["px", pixelDigest(plot)],
                              ["lut", lutDigest(plot)],
                              ["min", d2s(plot.getMin())],
                              ["max", d2s(plot.getMax())]];
                if (c[4]) {
                    fields.push(["p1x", d2s(FIELDS["p1x"].getDouble(sp))]);
                    fields.push(["p1y", d2s(FIELDS["p1y"].getDouble(sp))]);
                    fields.push(["p2x", d2s(FIELDS["p2x"].getDouble(sp))]);
                    fields.push(["p2y", d2s(FIELDS["p2y"].getDouble(sp))]);
                    fields.push(["p3x", d2s(FIELDS["p3x"].getDouble(sp))]);
                    fields.push(["p3y", d2s(FIELDS["p3y"].getDouble(sp))]);
                }
                emit(base, fields);
            } catch (e) {
                emitThrew(base, e, false);
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Group `geometry` -- the window a case produces with no axis and with one, which is the
// only way the six locals of `:137-166` can be read: the difference between the two
// windows is exactly `:169-172`'s four constants.
step("geometry");
for (var gi = 0; gi < CASES.length; gi++) {
    var gc = CASES[gi];
    for (var gr = 0; gr < ROIS.length; gr++) {
        var grs = ROIS[gr];
        var gbase = {group: "geometry", specimen: "a", roi: grs[0], case: gc[0]};
        var gimp = build("a");
        var groi = roiOf(gimp, grs);
        if (groi !== null) gimp.setRoi(groi);
        // The same case twice, axis off then axis on.
        var sizes = [];
        for (var ax = 0; ax < 2; ax++) {
            var gcopy = gc.slice(0);
            gcopy[4] = (ax === 1);
            applyCase(gcopy);
            var gsp = new SurfacePlotter();
            seed(gsp, gimp);
            try {
                var gp = MAKE.invoke(gsp, gimp.getProcessor());
                sizes.push([gp.getWidth(), gp.getHeight()]);
            } catch (ge) {
                sizes.push([-1, -1]);
            }
        }
        emit(gbase, [["noAxis.w", sizes[0][0]], ["noAxis.h", sizes[0][1]],
                     ["axis.w", sizes[1][0]], ["axis.h", sizes[1][1]],
                     ["p1x", d2s(FIELDS["p1x"].getDouble(gsp))],
                     ["p1y", d2s(FIELDS["p1y"].getDouble(gsp))],
                     ["p2x", d2s(FIELDS["p2x"].getDouble(gsp))],
                     ["p2y", d2s(FIELDS["p2y"].getDouble(gsp))],
                     ["p3x", d2s(FIELDS["p3x"].getDouble(gsp))],
                     ["p3y", d2s(FIELDS["p3y"].getDouble(gsp))]]);
    }
}

// ---------------------------------------------------------------------------
// Group `metrics` -- `:278`, `:301-302` and `:305`, which read **two different
// processors'** font metrics four lines apart. The `plot` column is `ip2` after `:264`'s
// `setFont(SansSerif PLAIN 14)`; the `source` column is a processor nothing has called
// `setFont` on, which is `ImageProcessor.font`'s `IJ.font12`.
step("metrics");
var METRIC_STRINGS = ["", "0.0", "255.0", "65535.0", "10.0 OD", "4.0 pixels", "16.0 pixels"];
for (var mi = 0; mi < METRIC_STRINGS.length; mi++) {
    var s = METRIC_STRINGS[mi];
    var mbase = {group: "metrics", specimen: "-", roi: "-",
                 case: s === "" ? "empty" : s.split(" ").join("_")};
    var plotIp = new ByteProcessor(64, 64);
    plotIp.setFont(new Font("SansSerif", Font.PLAIN, 14));
    plotIp.setAntialiasedText(true);
    var srcIp = new ByteProcessor(64, 64);
    emit(mbase, [["plot.stringWidth", plotIp.getFontMetrics().stringWidth(s)],
                 ["plot.height", plotIp.getFontMetrics().getHeight()],
                 ["source.stringWidth", srcIp.getFontMetrics().stringWidth(s)],
                 ["source.height", srcIp.getFontMetrics().getHeight()],
                 ["plot.getStringWidth", plotIp.getStringWidth(s)]]);
}

// ---------------------------------------------------------------------------
// Group `blit` -- `ByteBlitter`'s `COPY_TRANSPARENT` arm (`ByteBlitter.java:68-77`), which
// `:221` is the first caller of in this tree. Driven directly rather than only through the
// plot, because a digest of a 530x585 image is not evidence about one `switch` arm.
step("blit");
var BLIT_CASES = [
    // [name, transparentColour or null for the 255 default, xloc, yloc]
    ["default", null, 0, 0],
    ["offset", null, 2, 1],
    ["negative", null, -3, -2],
    ["outside", null, 40, 40],
    ["white", "white", 0, 0],
    ["black", "black", 0, 0]
];
for (var bi = 0; bi < BLIT_CASES.length; bi++) {
    var bc = BLIT_CASES[bi];
    var bbase = {group: "blit", specimen: "-", roi: "-", case: bc[0]};
    var dst = new ByteProcessor(8, 6);
    for (var y0 = 0; y0 < 6; y0++)
        for (var x0 = 0; x0 < 8; x0++) dst.set(x0, y0, (x0 * 17 + y0 * 29) % 256);
    var src = new ByteProcessor(5, 4);
    for (var y1 = 0; y1 < 4; y1++)
        for (var x1 = 0; x1 < 5; x1++)
            src.set(x1, y1, (x1 === y1) ? 255 : (x1 === 0 ? 0 : (x1 * 31 + y1 * 7) % 256));
    var blitter = new ByteBlitter(dst);
    if (bc[1] === "white") blitter.setTransparentColor(Color.white);
    if (bc[1] === "black") blitter.setTransparentColor(Color.black);
    blitter.copyBits(src, asInt(bc[2]), asInt(bc[3]), Blitter.COPY_TRANSPARENT);
    var flat = [];
    var dp = dst.getPixels();
    for (var k = 0; k < dp.length; k++) flat.push(dp[k] & 255);
    emit(bbase, [["pixels", flat.join(",")], ["digest", pixelDigest(dst)]]);
}

// ---------------------------------------------------------------------------
// Group `line` -- `ImageProcessor.getLine` (`:1116-1139`) as `:216` calls it, and the
// `interpolate` flag the resize does **not** carry across. The second row of each case is
// the same line on a processor `setInterpolate(true)` was called on, which is what a
// transcription that kept the flag would produce.
step("line");
var LINE_SRC = new ByteProcessor(7, 5);
for (var ly = 0; ly < 5; ly++)
    for (var lx = 0; lx < 7; lx++) LINE_SRC.set(lx, ly, (lx * 23 + ly * 41) % 256);
var LINE_CASES = [["row0", 0, 0, 6, 0], ["row3", 0, 3, 6, 3], ["diag", 0, 0, 6, 4],
                  ["point", 2, 2, 2, 2]];
for (var li = 0; li < LINE_CASES.length; li++) {
    var lc = LINE_CASES[li];
    var lbase = {group: "line", specimen: "-", roi: "-", case: lc[0]};
    LINE_SRC.setInterpolate(false);
    var plain = LINE_SRC.getLine(lc[1], lc[2], lc[3], lc[4]);
    LINE_SRC.setInterpolate(true);
    var interp = LINE_SRC.getLine(lc[1], lc[2], lc[3], lc[4]);
    LINE_SRC.setInterpolate(false);
    var pv = [], iv = [];
    for (var pk = 0; pk < plain.length; pk++) pv.push(d2s(plain[pk]));
    for (var ik = 0; ik < interp.length; ik++) iv.push(d2s(interp[ik]));
    emit(lbase, [["n", plain.length], ["plain", pv.join(",")], ["interpolated", iv.join(",")]]);
}

// The resize's flag, measured rather than read: `setInterpolate(true)` then `resize`, and
// `isInterpolate()` on what comes back.
var RESIZED_SRC = new ByteProcessor(7, 5);
RESIZED_SRC.setInterpolate(true);
var RESIZED = RESIZED_SRC.resize(14, 10);
emit({group: "line", specimen: "-", roi: "-", case: "resize_flag"},
     [["source.interpolate", "" + RESIZED_SRC.getInterpolate()],
      ["resized.interpolate", "" + RESIZED.getInterpolate()]]);

// ---------------------------------------------------------------------------
// Group `trim` -- `trimPlot` (`:420-434`), whose `if (trim>10)` discards a small crop and
// whose labelled break leaves `trim` five rows above the first non-background pixel.
step("trim");
var TRIM_CASES = [["blank", -1, 91], ["ink0", 0, 91], ["ink20", 20, 91],
                  ["ink12", 12, 91], ["small", -1, 12], ["tiny", -1, 8]];
for (var ti = 0; ti < TRIM_CASES.length; ti++) {
    var tc = TRIM_CASES[ti];
    var tbase = {group: "trim", specimen: "-", roi: "-", case: tc[0]};
    var plot = new ByteProcessor(40, 120);
    plot.setValue(255); plot.fill();
    if (tc[1] >= 0) { plot.setValue(0); plot.drawLine(0, tc[1], 39, tc[1]); }
    var tsp = new SurfacePlotter();
    try {
        var trimmed = TRIM.invoke(tsp, plot, asInt(tc[2]));
        emit(tbase, [["w", trimmed.getWidth()], ["h", trimmed.getHeight()],
                     ["digest", pixelDigest(trimmed)]]);
    } catch (te) {
        emitThrew(tbase, te, false);
    }
}

// ---------------------------------------------------------------------------
// Group `clear` -- `clearAboveProfile` (`:408-418`), the running `ydelta` and the `(int)`
// truncation under it.
step("clear");
var CLEAR_CASES = [["flat", 100.0], ["zero", 0.0], ["tall", 250.0], ["ramp", -1.0]];
for (var qi = 0; qi < CLEAR_CASES.length; qi++) {
    var qc = CLEAR_CASES[qi];
    var qbase = {group: "clear", specimen: "-", roi: "-", case: qc[0]};
    var width = 12;
    var strip = new ByteProcessor(width, 40);
    strip.setValue(254); strip.fill();
    var profile = new (Java.type("double[]"))(width);
    for (var qx = 0; qx < width; qx++)
        profile[qx] = (qc[1] < 0) ? (qx * 3.5) : qc[1];
    var qsp = new SurfacePlotter();
    try {
        CLEAR.invoke(qsp, strip, profile, asInt(width), 0.25881904510252074);
        var qflat = [];
        var qp = strip.getPixels();
        for (var qk = 0; qk < qp.length; qk++) qflat.push(qp[qk] & 255);
        emit(qbase, [["digest", pixelDigest(strip)], ["pixels", qflat.join(",")]]);
    } catch (qe) {
        emitThrew(qbase, qe, false);
    }
}

// ---------------------------------------------------------------------------
var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var oi = 0; oi < rows.length; oi++) {
    w0.write(rows[oi] + "\n");
    w0.flush();
}
w0.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pk2 = 0; pk2 < PREF_KEYS_AFTER.length; pk2++) {
    var k0 = PREF_KEYS_AFTER[pk2];
    var seen = false;
    for (var pl = 0; pl < PREF_KEYS_BEFORE.length; pl++)
        if (PREF_KEYS_BEFORE[pl] === k0) { seen = true; break; }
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
envRow("macro.options", jstr(Macro.getOptions()));
for (var ek = 0; ek < STATIC_NAMES.length; ek++)
    envRow("static.initial." + STATIC_NAMES[ek], STATIC_INITIAL[STATIC_NAMES[ek]]);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("cases", CASES.length);
envRow("rois", ROIS.length);
envRow("metricStrings", METRIC_STRINGS.length);
envRow("blitCases", BLIT_CASES.length);
envRow("lineCases", LINE_CASES.length);
envRow("trimCases", TRIM_CASES.length);
envRow("clearCases", CLEAR_CASES.length);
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
