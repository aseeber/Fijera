// ij1 1.54p reference for ij.plugin.Grid -- Analyze > Tools > Grid... -- under jjs, with no
// Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/grid_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/grid_reference.js
//   .venv/Scripts/python.exe tools/grid_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses. **Neither lock**: no
// Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/grid-reference.tsv and grid-env.tsv, which tests/test_grid.py reads
// back. Findings in docs/wayfinder/grid-rows.md
// ([#367](https://github.com/aseeber/PyFiji/issues/367)).
//
// THE ROW REFUSES AT A ShapeRoi AND EVERY NUMBER THAT PRODUCES ONE IS HERE
// =======================================================================
// `drawGrid:127` is `new ShapeRoi(shape)` and PyFiji has no `ij.gui.ShapeRoi` -- the same
// absence `ij1/duplicator.py` refuses `cropRoi`'s clip at. So the label is a `NeedsMechanism`
// row, and what this table grades is everything on either side of that one statement: the five
// path builders above it, the six-name dispatch that chooses between them, the arithmetic of
// `dialogItemChanged`, and the overlay bookkeeping `drawGrid`'s *other* arm does -- the arm
// that never builds a ShapeRoi because it is the arm that deletes.
//
// WHY THE ROW CAN BE DRIVEN AT ALL, AND WHICH ARMS THAT COSTS
// ===========================================================
// `IJ.getImage()` reads `WindowManager.getCurrentImage()`, and `setTempCurrentImage` is a
// thread-local that needs no window. `showDialog` would then **show** a modal dialog -- except
// under macro options, where `GenericDialog.showDialog:1509-1512` disposes instead and
// `dispose:1948` calls `finalizeRecording:1573`, which calls the first registered listener once
// with a null event. So the thread is renamed `Run$_grid` and options are set.
//
// The price is three arms and each is named where it is paid:
//
//   * `showDialog:149` is `Macro.getOptions()!=null`, so every `run` drive takes `isMacro`
//     **true** -- `:151`'s `getSettings()` and `:177-181`'s two `Checkbox` handles are skipped,
//     and `run:44-45`'s `saveSettings()` never fires. The `settings` group drives `getSettings`
//     and `saveSettings` directly instead, by reflection.
//   * **the listener runs twice**, at `:182` and again out of `dispose`. For fifteen of the
//     sixteen cases the second call writes the same numbers as the first; for `random` it does
//     not, because `:231-232` draws two more doubles. That is why there are two doors below:
//     `once` invokes `dialogItemChanged` exactly once, which is where PyFiji stops, and `run`
//     drives the whole row and records the state a completed macro click leaves.
//   * `showDialog:184-192`'s cancel arm needs `gd.wasCanceled()`, which under options is always
//     false. The `overlay` group measures its **precondition** instead -- `imp.getOverlay()`
//     after the destroying arm has run -- which is what decides the arm the cancel would take.
//
// THE RANDOM ARM IS SEEDED, SO IT IS GRADED RATHER THAN EXCLUDED
// ==============================================================
// `Grid.java:19` is `private Random random = new Random(System.currentTimeMillis())`, so a
// click's `Random offset` grid is a different grid every time and nothing could diff it. Every
// drive below reseeds that field with `SEED` through reflection before the plugin runs, so
// `:231-232`'s two `(int)(random.nextDouble()*tile)` are ordinary arithmetic on a known stream
// -- and `ij1/java_random.py` is `java.util.Random` bit for bit, so PyFiji answers the same
// two integers. The `random` group states the stream itself, so the seeding is a measurement
// and not an assumption about one.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, and `"" + aJavaDouble` converts
// through a JS number and prints `16` for `16.0`, so every reflected field goes through `jstr`
// and `java.util.Objects.toString`. `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var ImagePlus = Java.type("ij.ImagePlus");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var Calibration = Java.type("ij.measure.Calibration");
var Grid = Java.type("ij.plugin.Grid");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var Overlay = Java.type("ij.gui.Overlay");
var Roi = Java.type("ij.gui.Roi");
var ShapeRoi = Java.type("ij.gui.ShapeRoi");
var Colors = Java.type("ij.plugin.Colors");
var Color = Java.type("java.awt.Color");
var Shape = Java.type("java.awt.Shape");
var PathIterator = Java.type("java.awt.geom.PathIterator");
var WindowManager = Java.type("ij.WindowManager");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var JRandom = Java.type("java.util.Random");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var Objects_ = Java.type("java.util.Objects");
var MessageDigest = Java.type("java.security.MessageDigest");
var FloatArray = Java.type("float[]");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/grid-reference.tsv";
var ENV = REPO + "/docs/wayfinder/grid-env.tsv";

//: The one seed every drive reseeds `Grid.random` with. Any constant would do; this one is
//: the ticket number, so a reader who finds it in `ij1/grid.py`'s test knows where it came
//: from without a second table to look it up in.
var SEED = 367;

function step(msg) { System.out.println("[grid] " + msg); }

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
function prefRemove(key) { IJPREFS_FIELD.get(null).remove(key); }
var PREF_KEYS_BEFORE = prefKeys();

Thread.currentThread().setName("Run$_grid");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection. Every field this class has is private and nothing in ij1 exposes one, so
// `setAccessible(true)` is what turns "read the source" into "measure the field".
var INSTANCE_NAMES = ["tileWidth", "tileHeight", "xstart", "ystart", "linesV", "linesH",
                      "pixelWidth", "pixelHeight", "units", "isMacro", "type",
                      "areaPerPoint", "color", "bold", "randomOffset", "centered"];
var F = {};
for (var fi = 0; fi < INSTANCE_NAMES.length; fi++) {
    var ff = Grid.class.getDeclaredField(INSTANCE_NAMES[fi]);
    ff.setAccessible(true);
    F[INSTANCE_NAMES[fi]] = ff;
}
var IMP_F = Grid.class.getDeclaredField("imp"); IMP_F.setAccessible(true);
var RANDOM_F = Grid.class.getDeclaredField("random"); RANDOM_F.setAccessible(true);
var ENTRY_F = Grid.class.getDeclaredField("gridOnEntry"); ENTRY_F.setAccessible(true);
var CENTERCB_F = Grid.class.getDeclaredField("centerCheckbox"); CENTERCB_F.setAccessible(true);
var RANDOMCB_F = Grid.class.getDeclaredField("randomCheckbox"); RANDOMCB_F.setAccessible(true);

var STATIC_NAMES = ["crossSize", "colors", "types", "saveAreaPerPoint",
                    "LINES", "HLINES", "CROSSES", "POINTS", "CIRCLES", "NONE",
                    "OPTIONS", "GRID"];
var S = {};
for (var si = 0; si < STATIC_NAMES.length; si++) {
    var sf = Grid.class.getDeclaredField(STATIC_NAMES[si]);
    sf.setAccessible(true);
    S[STATIC_NAMES[si]] = sf;
}
var SAVE_AREA_INITIAL = S["saveAreaPerPoint"].get(null);
var TYPES = S["types"].get(null);
var GRID_NAME = "" + S["GRID"].get(null);
var OPTIONS_KEY = "" + S["OPTIONS"].get(null);

var M_ITEM_CHANGED = Grid.class.getDeclaredMethod(
    "dialogItemChanged", GenericDialog.class, Java.type("java.awt.AWTEvent").class);
M_ITEM_CHANGED.setAccessible(true);
var M_DRAW_SHAPE = Grid.class.getDeclaredMethod("drawGrid", Shape.class);
M_DRAW_SHAPE.setAccessible(true);
var M_GET_SETTINGS = Grid.class.getDeclaredMethod("getSettings");
M_GET_SETTINGS.setAccessible(true);
var M_SAVE_SETTINGS = Grid.class.getDeclaredMethod("saveSettings");
M_SAVE_SETTINGS.setAccessible(true);

// ---------------------------------------------------------------------------
// The specimens. `[w, h, unit, pixelWidth, pixelHeight]`, mirrored literally in
// tools/grid_survey.py -- this row never reads a pixel, so a specimen is a shape and a
// calibration and nothing else.
//
//   * `a` and `b` are ADR 0014's two, at the sizes `docs/wayfinder/command-effects.tsv:374`
//     recorded; the `img.ovl` cells there are the join back to a running Fiji.
//   * `odd` is 101x51, where `width%tileWidth` and `height%tileHeight` are both awkward.
//   * `mm` is calibrated 0.25 in both axes, so `tileSize/pixelWidth` is four times the tile.
//   * `aniso` has pixelWidth != pixelHeight, which is the only shape where `tileWidth` and
//     `tileHeight` part -- `:225-226` divides the **same** `sqrt(areaPerPoint)` by each.
//   * `unit` is `scaled()` true with both pixel sizes 1.0, which separates `:156`'s test from
//     the arithmetic under it: `places` becomes 2 and every number stays the same.
//   * `tiny` is 12x12, small enough that `:211`'s `(width*height)/50000.0` is far below both
//     floors and the 9x9 default area lands under them.
var SPECIMENS = {
    "a":     [64, 64, null, 1.0, 1.0],
    "b":     [96, 64, null, 1.0, 1.0],
    "odd":   [101, 51, null, 1.0, 1.0],
    "mm":    [64, 64, "mm", 0.25, 0.25],
    "aniso": [64, 64, "mm", 0.25, 0.5],
    "unit":  [64, 64, "mm", 1.0, 1.0],
    "tiny":  [12, 12, null, 1.0, 1.0]
};
var SPECIMEN_ORDER = ["a", "b", "odd", "mm", "aniso", "unit", "tiny"];
var RUN_ON = ["a", "b", "mm"];

function build(name) {
    var s = SPECIMENS[name];
    var imp = new ImagePlus(name, new ByteProcessor(s[0], s[1]));
    if (s[2] !== null) {
        var cal = new Calibration(imp);
        cal.setUnit(s[2]);
        cal.pixelWidth = s[3];
        cal.pixelHeight = s[3 + 1];
        imp.setCalibration(cal);
    }
    return imp;
}

// The seventeen option strings. `Macro.trimKey` takes the first word of a label up to its colon
// and lower-cases it (`Macro.java:159-168`), so the six widgets of `showDialog:170-175` answer
// to `grid`, `area`, `color`, `bold`, `center` and `random`.
var CASES = [
    ["lines",   "grid=Lines", "the default type, and the one a fresh Prefs string names"],
    ["hlines",  "grid=[Horizontal Lines]", "drawHorizontalLines -- linesV is computed and unused"],
    ["crosses", "grid=Crosses", "drawCrosses, whose arm floors at 3 pixels"],
    ["points",  "grid=Points", "drawCircles(0.01) -- the R<1 floor fires on every specimen"],
    ["circles", "grid=Circles", "drawCircles(0.1), the only caller whose R can exceed 1"],
    ["none",    "grid=None", "the else at :257-258 -- drawGrid(null), the destroying arm"],
    ["bold",    "grid=Lines bold", "setStrokeWidth(2.0): getCanvas() is null so mag is 1.0"],
    ["center",  "grid=Lines center", ":228-229, (width%tileWidth)/2 rounded"],
    ["random",  "grid=Lines random", ":231-232, two nextDouble draws off the seeded stream"],
    ["both",    "grid=Lines center random", ":206-207 -- random wins and centered is cleared"],
    ["area64",  "grid=Lines area=64", "an exactly-dividing tile, uncentred"],
    ["carea64", "grid=Lines area=64 center", "the same tile centred: xstart is 0 and a whole "
                + "column of nodes lands on the far edge"],
    ["ccross",  "grid=Crosses area=64 center", "the same, with arms that run off both edges"],
    ["small",   "grid=Lines area=1", ":216's gate -- the listener returns before drawGrid"],
    ["xsmall",  "grid=Crosses area=20", "Crosses' own 50.0 floor at :212-213"],
    ["lsmall",  "grid=Lines area=20", "the same area as xsmall, one type over: :214-215's "
                + "16.0 lets it through and :212-213's 50.0 does not"],
    ["bogus",   "grid=Lines color=Chartreuse bold", "Colors.getColor's default arm"]
];

// ---------------------------------------------------------------------------
// The table
var COLUMNS = ["group", "specimen", "w", "h", "unit", "pw", "ph", "door", "state",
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

// `Double.toString`, the shortest decimal that round-trips, so `float(cell)` on the Python
// side recovers the same 64 bits.
function d2s(v) { return "" + Double_.toString(v); }

// **`"" + aJavaDouble` is not `Double.toString(aJavaDouble)` in Nashorn** -- a reflected
// `private double tileWidth` comes back boxed and `"" + it` converts through a JS number,
// which prints `8` for `8.0`. `Objects.toString` dispatches to Java's own.
function jstr(v) { return v === null ? "null" : "" + Objects_.toString(v); }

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
    var b = {group: group, specimen: name, w: s[0], h: s[1],
             unit: s[2] === null ? "-" : s[2], pw: d2s(s[3]), ph: d2s(s[4])};
    if (extra) for (var k in extra) b[k] = extra[k];
    return b;
}

// ---------------------------------------------------------------------------
// Readers

// `java.awt.Color` as ij1's own `Colors.getColorName` would not give it: the packed RGB, which
// is what a comparison wants and what `ij1/java_color.py` carries.
function colorCell(c) {
    return c === null ? "null" : "" + (c.getRGB() & 0xffffff);
}

// One overlay, as `type:x,y,w,h:name` per ROI. `Overlay` is a list in PyFiji (ADR 0007 §6), so
// this is the whole of what both sides can be asked.
function overlayCell(imp) {
    var ovl = imp.getOverlay();
    if (ovl === null) return "null";
    var parts = [];
    for (var i = 0; i < ovl.size(); i++) {
        var r = ovl.get(i);
        var b = r.getBounds();
        parts.push(r.getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height
                   + ":" + (r.getName() === null ? "-" : r.getName()));
    }
    return ovl.size() + ";" + parts.join(";");
}

var MD5 = MessageDigest.getInstance("MD5");
function md5(text) {
    MD5.reset();
    var bytes = MD5.digest(text.getBytes("UTF-8"));
    var hex = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xff;
        hex += (b < 16 ? "0" : "") + java.lang.Integer.toHexString(b);
    }
    return hex.substring(0, 8);
}

// The path the row built, read back off the `ShapeRoi` it was handed to.
//
// `ShapeRoi(Shape)` (`ShapeRoi.java:91-97`) takes `s.getBounds()` as its integer box and stores
// `AffineTransform.translate(-x,-y)` of the shape, so what `getShape()` returns is the
// `GeneralPath` the draw method built **shifted by the integer origin**. The shift is an
// integer and the path is `GeneralPath.Float`, so nothing is lost and PyFiji can undo it: the
// `path.*` cells below are the translated path, and `roi.box` is the shift.
function pathCells(roi) {
    if (roi === null || !(roi instanceof ShapeRoi)) return [["path.n", "absent"]];
    var it = roi.getShape().getPathIterator(null);
    var buf = new FloatArray(6);
    var segs = [];
    var ops = "";
    while (!it.isDone()) {
        var kind = it.currentSegment(buf);
        var n = kind === PathIterator.SEG_MOVETO ? 1
              : kind === PathIterator.SEG_LINETO ? 1
              : kind === PathIterator.SEG_QUADTO ? 2
              : kind === PathIterator.SEG_CUBICTO ? 3 : 0;
        var letter = "MLQCZ".charAt(kind);
        var text = letter;
        for (var i = 0; i < n * 2; i++) text += " " + Float_.toString(buf[i]);
        segs.push(text);
        ops += letter;
        it.next();
    }
    var joined = segs.join(";");
    return [["path.n", "" + segs.length],
            ["path.ops", ops.length > 40 ? ops.substring(0, 20) + "..." + ops.length : ops],
            ["path.md5", md5(joined)],
            ["path.head", segs.length === 0 ? "-" : segs[0]],
            ["path.tail", segs.length === 0 ? "-" : segs[segs.length - 1]]];
}

function gridRoi(imp) {
    var ovl = imp.getOverlay();
    if (ovl === null) return null;
    var idx = ovl.getIndex(GRID_NAME);
    return idx < 0 ? null : ovl.get(idx);
}

// Every number `dialogItemChanged` left behind, plus what the draw put on the image.
function stateCells(plugin, imp) {
    var out = [];
    for (var i = 0; i < INSTANCE_NAMES.length; i++)
        out.push([INSTANCE_NAMES[i], jstr(F[INSTANCE_NAMES[i]].get(plugin))]);
    out.push(["nodes", "" + (F["linesV"].getInt(plugin) * F["linesH"].getInt(plugin))]);
    out.push(["overlay", overlayCell(imp)]);
    var roi = gridRoi(imp);
    if (roi === null) {
        out.push(["roi.box", "null"]);
    } else {
        var b = roi.getBounds();
        var fb = roi.getFloatBounds();
        out.push(["roi.type", "" + roi.getType()]);
        out.push(["roi.box", b.x + "," + b.y + "," + b.width + "," + b.height]);
        out.push(["roi.float", d2s(fb.x) + "," + d2s(fb.y) + "," +
                               d2s(fb.width) + "," + d2s(fb.height)]);
        out.push(["roi.name", "" + roi.getName()]);
        out.push(["roi.stroke", colorCell(roi.getStrokeColor())]);
        out.push(["roi.strokeWidth", d2s(roi.getStrokeWidth())]);
        var pc = pathCells(roi);
        for (var pi = 0; pi < pc.length; pi++) out.push(pc[pi]);
    }
    return out;
}

// The six widgets of `showDialog:169-176`, built here so `dialogItemChanged` can be invoked
// once. This is the only place the oracle spells any of ij1's statements a second time, and it
// is six `add*` calls whose *effect* -- what the six `getNext*` read back -- is the thing being
// measured rather than assumed.
function dialogFor(plugin, imp, places, units) {
    var gd = new GenericDialog("Grid...");
    gd.addChoice("Grid type:", TYPES, "" + F["type"].get(plugin));
    gd.addNumericField("Area per point:", F["areaPerPoint"].getDouble(plugin), places, 6,
                       units + "^2");
    gd.addChoice("Color:", S["colors"].get(null), "" + F["color"].get(plugin));
    gd.addCheckbox("Bold", F["bold"].getBoolean(plugin));
    gd.addCheckbox("Center grid on image", F["centered"].getBoolean(plugin));
    gd.addCheckbox("Random offset", F["randomOffset"].getBoolean(plugin));
    gd.addDialogListener(plugin);
    return gd;
}

// `showDialog:149-168`'s prologue, which is what `dialogItemChanged` needs in the fields before
// it can run. Three reads of ij1's own `Calibration` and one division; the `dialog` group below
// grades all four against PyFiji separately, so seeding them here asserts nothing.
//
// **`isMacro` is set here and not skipped**, because `:149` is a statement of `showDialog` and
// PyFiji reaches it: a `once` door that left the field false would have been comparing a state
// no click of either port can produce. The options must therefore already be set when this is
// called, which is why the `once` loop calls `setOptions` first.
function prologue(plugin, imp) {
    var cal = imp.getCalibration();
    var places;
    F["isMacro"].setBoolean(plugin, Macro.getOptions() !== null);   // :149
    if (cal.scaled()) {                                      // :156
        F["pixelWidth"].setDouble(plugin, cal.pixelWidth);
        F["pixelHeight"].setDouble(plugin, cal.pixelHeight);
        F["units"].set(plugin, cal.getUnits());
        places = 2;
    } else {
        F["pixelWidth"].setDouble(plugin, 1.0);
        F["pixelHeight"].setDouble(plugin, 1.0);
        F["units"].set(plugin, "pixels");
        places = 0;
    }
    if (F["areaPerPoint"].getDouble(plugin) === 0.0)          // :167-168
        F["areaPerPoint"].setDouble(
            plugin,
            (imp.getWidth() * cal.pixelWidth * imp.getHeight() * cal.pixelHeight) / 81.0);
    return [places, "" + F["units"].get(plugin)];
}

function freshPlugin(imp) {
    var plugin = new Grid();
    IMP_F.set(plugin, imp);
    RANDOM_F.set(plugin, new JRandom(SEED));
    return plugin;
}

// ---------------------------------------------------------------------------
// 1. statics -- the class's whole declared state, before any row runs.
//
// `CIRCLES` and `NONE` are both read because `Grid.java:17` gives them the **same** value and
// `:18` gives `types` six entries, so `types[NONE]` is `"Circles"` and the sixth name has no
// constant. Nothing indexes by `NONE`, so the collision is unobservable through the row -- and
// a table that only carried what the row observes could not say that.
step("statics");
var freshGrid = new Grid();
var staticFields = [];
for (var ti = 0; ti < STATIC_NAMES.length; ti++) {
    var val = S[STATIC_NAMES[ti]].get(null);
    if (STATIC_NAMES[ti] === "types" || STATIC_NAMES[ti] === "colors") {
        var joined = [];
        for (var tj = 0; tj < val.length; tj++) joined.push("" + val[tj]);
        staticFields.push([STATIC_NAMES[ti], joined.join("|")]);
        staticFields.push([STATIC_NAMES[ti] + ".length", "" + val.length]);
    } else {
        staticFields.push([STATIC_NAMES[ti], jstr(val)]);
    }
}
staticFields.push(["types[CIRCLES]", "" + TYPES[S["CIRCLES"].getInt(null)]]);
staticFields.push(["types[NONE]", "" + TYPES[S["NONE"].getInt(null)]]);
staticFields.push(["CIRCLES==NONE", "" + (S["CIRCLES"].getInt(null) === S["NONE"].getInt(null))]);
for (var fj = 0; fj < INSTANCE_NAMES.length; fj++)
    staticFields.push([INSTANCE_NAMES[fj] + ".initial",
                       jstr(F[INSTANCE_NAMES[fj]].get(freshGrid))]);
staticFields.push(["imp.initial", jstr(IMP_F.get(freshGrid))]);
staticFields.push(["gridOnEntry.initial", jstr(ENTRY_F.get(freshGrid))]);
staticFields.push(["centerCheckbox.initial", jstr(CENTERCB_F.get(freshGrid))]);
staticFields.push(["randomCheckbox.initial", jstr(RANDOMCB_F.get(freshGrid))]);
emit({group: "statics", door: "fields", state: "fresh",
      note: "Grid.java:13-36 -- every field the class declares"}, staticFields);

// ---------------------------------------------------------------------------
// 2. dialog -- `showDialog:152-168`, the four numbers the prologue computes.
//
// `places` is the only one of the four that `cal.scaled()` moves on its own: `unit` has both
// pixel sizes at 1.0 and a unit name, so `:156` is true and `:157-159` assign the same values
// `:162-164` would have. The default area is `(width*cal.pixelWidth*height*cal.pixelHeight)/81`
// and reads `cal` directly rather than the two fields two lines above it.
step("dialog");
for (var pi2 = 0; pi2 < SPECIMEN_ORDER.length; pi2++) {
    var pname = SPECIMEN_ORDER[pi2];
    var pimp = build(pname);
    var pcal = pimp.getCalibration();
    var pplug = freshPlugin(pimp);
    var pres = prologue(pplug, pimp);
    emit(baseFor("dialog", pname, {door: "showDialog", state: "prologue",
                                   note: "Grid.java:152-168"}),
         [["scaled", "" + pcal.scaled()],
          ["pixelWidth", jstr(F["pixelWidth"].get(pplug))],
          ["pixelHeight", jstr(F["pixelHeight"].get(pplug))],
          ["units", "" + F["units"].get(pplug)],
          ["places", "" + pres[0]],
          ["areaPerPoint", jstr(F["areaPerPoint"].get(pplug))],
          ["cal.units", "" + pcal.getUnits()],
          ["minArea.raw", d2s((SPECIMENS[pname][0] * SPECIMENS[pname][1]) / 50000.0)]]);
}

// ---------------------------------------------------------------------------
// 3. once -- `dialogItemChanged(gd, null)` invoked exactly once.
//
// This is the door PyFiji reaches: `showDialog:182` calls the listener before `:183` shows the
// dialog, and `drawGrid:127`'s `new ShapeRoi` is inside it. Fifteen of the sixteen cases leave
// the same state a completed macro click leaves; `random` does not, and the `run` group below
// is where that difference is recorded rather than described.
step("once");
for (var oi = 0; oi < SPECIMEN_ORDER.length; oi++) {
    for (var oj = 0; oj < CASES.length; oj++) {
        var oname = SPECIMEN_ORDER[oi];
        var ocase = CASES[oj];
        var obase = baseFor("once", oname, {door: "dialogItemChanged",
                                            state: ocase[0], note: ocase[2]});
        var oimp = build(oname);
        var oplug = freshPlugin(oimp);
        setOptions(ocase[1]);
        var opro = prologue(oplug, oimp);
        try {
            var ogd = dialogFor(oplug, oimp, opro[0], opro[1]);
            var ores = M_ITEM_CHANGED.invoke(oplug, ogd, null);
            var ofields = [["returned", "" + ores]];
            var ost = stateCells(oplug, oimp);
            for (var ok = 0; ok < ost.length; ok++) ofields.push(ost[ok]);
            ogd.dispose();
            emit(obase, ofields);
        } catch (e1) {
            emitThrew(obase, e1, false);
        } finally {
            setOptions(null);
        }
    }
}

// ---------------------------------------------------------------------------
// 4. run -- `run("")`, the whole row, on the macro arm.
//
// `IJ.getImage()`, `getIndex(GRID)`, `showDialog`, two listener calls and the dispose. The
// state this leaves is the state a completed macro click leaves, and it is the join back to
// `docs/wayfinder/command-effects.tsv:374` -- where a *running* Fiji recorded
// `img.ovl=1;0:4,4,8,8>2;0:4,4,8,8;9:0,0,64,64` for the same two specimens.
step("run");
for (var ri = 0; ri < RUN_ON.length; ri++) {
    for (var rj = 0; rj < CASES.length; rj++) {
        var rname = RUN_ON[ri];
        var rcase = CASES[rj];
        var rbase = baseFor("run", rname, {door: "run", state: rcase[0],
                                           note: "Grid.java:38-46, macro arm -- " + rcase[2]});
        var rimp = build(rname);
        // The recorded click's precondition: one overlay ROI of the user's own at 4,4,8,8.
        var rovl = new Overlay();
        rovl.add(new Roi(4, 4, 8, 8));
        rimp.setOverlay(rovl);
        WindowManager.setTempCurrentImage(rimp);
        setOptions(rcase[1]);
        var rplug = new Grid();
        RANDOM_F.set(rplug, new JRandom(SEED));
        try {
            rplug.run("");
            var rfields = [["isMacro", jstr(F["isMacro"].get(rplug))],
                           ["gridOnEntry", jstr(ENTRY_F.get(rplug))],
                           ["saveAreaPerPoint", jstr(S["saveAreaPerPoint"].get(null))]];
            var rst = stateCells(rplug, rimp);
            for (var rk = 0; rk < rst.length; rk++) rfields.push(rst[rk]);
            emit(rbase, rfields);
        } catch (e2) {
            emitThrew(rbase, e2, false);
        } finally {
            WindowManager.setTempCurrentImage(null);
            setOptions(null);
        }
    }
}

// ---------------------------------------------------------------------------
// 5. overlay -- `drawGrid(null)`, the arm that never builds a ShapeRoi.
//
// **The finding this group exists for.** `:120` is `if (overlay.size()>1)`, a count of
// *everybody's* ROIs, and the two arms under it are not two ways of removing a grid: one is
// `overlay.remove(GRID)` and the other is `imp.setOverlay(null)`. So an image carrying exactly
// one overlay ROI of its own -- which is `command-effects.tsv:374`'s own precondition -- loses
// that ROI to a grid type of `None`, and `showDialog:186`'s cancel arm is then guarded on an
// overlay that is already null.
//
// Four entry states, each driven twice: once through `drawGrid(null)` alone and once through a
// whole `run` with `grid=None`, because the second is the click and the first is the statement.
step("overlay");
var ENTRY_STATES = [
    ["empty", 0, false, "no overlay at all -- getOverlay() is null and :119 is false"],
    ["one", 1, false, "one ROI of the user's own: :120 is false and :124 throws it away"],
    ["two", 2, false, "two of the user's own: :121 removes a name neither carries"],
    ["grid", 1, true, "one ROI, and it is the grid -- the only entry :124 is right about"]
];
function entryOverlay(imp, count, named) {
    if (count === 0) return;
    var ovl = new Overlay();
    for (var i = 0; i < count; i++) {
        // `|0` forces the int32 overload: Nashorn boxes `4 + i*10` as a Double and
        // `Roi(int,int,int,int)` and `Roi(double,double,double,double)` are then ambiguous.
        var r = new Roi((4 + i * 10) | 0, 4, 8, 8);
        if (named && i === 0) ovl.add(r, GRID_NAME); else ovl.add(r);
    }
    imp.setOverlay(ovl);
}
for (var vi = 0; vi < 2; vi++) {
    var vname = ["a", "b"][vi];
    for (var vj = 0; vj < ENTRY_STATES.length; vj++) {
        var ve = ENTRY_STATES[vj];
        // (a) the statement
        var vimp = build(vname);
        entryOverlay(vimp, ve[1], ve[2]);
        var vplug = freshPlugin(vimp);
        var vbase = baseFor("overlay", vname, {door: "drawGrid(null)", state: ve[0],
                                               note: "Grid.java:117-125 -- " + ve[3]});
        try {
            M_DRAW_SHAPE.invoke(vplug, null);
            emit(vbase, [["overlay", overlayCell(vimp)],
                         ["overlay.null", "" + (vimp.getOverlay() === null)],
                         ["cancel.restorable",
                          "" + (vimp.getOverlay() !== null)]]);
        } catch (e3) {
            emitThrew(vbase, e3, false);
        }
        // (b) the click
        var wimp = build(vname);
        entryOverlay(wimp, ve[1], ve[2]);
        WindowManager.setTempCurrentImage(wimp);
        setOptions("grid=None");
        var wplug = new Grid();
        RANDOM_F.set(wplug, new JRandom(SEED));
        var wbase = baseFor("overlay", vname, {door: "run/None", state: ve[0],
                                               note: "Grid.java:38-46 with grid=None"});
        try {
            wplug.run("");
            emit(wbase, [["overlay", overlayCell(wimp)],
                         ["overlay.null", "" + (wimp.getOverlay() === null)],
                         ["gridOnEntry", ENTRY_F.get(wplug) === null ? "null" : "roi"],
                         ["cancel.restorable",
                          "" + (wimp.getOverlay() !== null && ENTRY_F.get(wplug) !== null)]]);
        } catch (e4) {
            emitThrew(wbase, e4, false);
        } finally {
            WindowManager.setTempCurrentImage(null);
            setOptions(null);
        }
    }
}

// ---------------------------------------------------------------------------
// 6. settings -- `getSettings` and `saveSettings`, the two halves the macro arm never reaches.
//
// `Prefs.get(OPTIONS, "Lines,Cyan,-")` with nothing loaded returns the default, so each case
// writes the key first and removes it after. **The key is removed rather than left**, because
// `--measure` refuses a run whose preference table grew: a key this oracle wrote is not this
// machine's `IJ_Prefs.txt` arriving, and the two must not be confusable.
step("settings");
var PREF_CASES = [
    ["default", null, "nothing in the table -- Prefs.get returns \"Lines,Cyan,-\""],
    ["bold", "Crosses,Red,bold ", "one flag, and options[2] is a contains() test"],
    ["centered", "Points,Blue,centered ", ":274-275 -- centered clears randomOffset"],
    ["random", "Circles,Yellow,random ", "the random flag survives when centered is absent"],
    ["both", "Lines,Green,bold centered random ", "both flags set: :274 wins"],
    ["none", "None,Orange,- ", ":267-268 rewrites the stored None back to Lines"],
    ["short", "Lines,Cyan", "two fields -- :265's length>=3 fails and nothing is assigned"],
    ["empty", "", "Tools.split of the empty string"]
];
var PREF_WRITTEN = [];
for (var gi = 0; gi < PREF_CASES.length; gi++) {
    var gc = PREF_CASES[gi];
    var gplug = new Grid();
    var gbase = {group: "settings", door: "getSettings", state: gc[0], note: gc[2]};
    if (gc[1] !== null) { Prefs.set(OPTIONS_KEY, gc[1]); PREF_WRITTEN.push(OPTIONS_KEY); }
    S["saveAreaPerPoint"].setDouble(null, 12.5);
    try {
        M_GET_SETTINGS.invoke(gplug);
        emit(gbase, [["prefs", gc[1] === null ? "absent" : gc[1]],
                     ["type", "" + F["type"].get(gplug)],
                     ["areaPerPoint", jstr(F["areaPerPoint"].get(gplug))],
                     ["color", "" + F["color"].get(gplug)],
                     ["bold", "" + F["bold"].getBoolean(gplug)],
                     ["centered", "" + F["centered"].getBoolean(gplug)],
                     ["randomOffset", "" + F["randomOffset"].getBoolean(gplug)]]);
    } catch (e5) {
        emitThrew(gbase, e5, false);
    } finally {
        prefRemove("." + OPTIONS_KEY);
    }
}
S["saveAreaPerPoint"].setDouble(null, Number(SAVE_AREA_INITIAL));

var SAVE_CASES = [
    ["plain", "Lines", "Cyan", false, false, false, "no flag at all -- options2 becomes \"-\""],
    ["bold", "Crosses", "Red", true, false, false, "one flag, with its trailing space"],
    ["all", "Points", "Blue", true, true, true, "all three, in :281's order"],
    ["none", "None", "Orange", false, false, true, "the type getSettings will rewrite next time"]
];
for (var hi = 0; hi < SAVE_CASES.length; hi++) {
    var hc = SAVE_CASES[hi];
    var hplug = new Grid();
    F["type"].set(hplug, hc[1]);
    F["color"].set(hplug, hc[2]);
    F["bold"].setBoolean(hplug, hc[3]);
    F["centered"].setBoolean(hplug, hc[4]);
    F["randomOffset"].setBoolean(hplug, hc[5]);
    F["areaPerPoint"].setDouble(hplug, 37.25);
    S["saveAreaPerPoint"].setDouble(null, 0.0);
    var hbase = {group: "settings", door: "saveSettings", state: hc[0], note: hc[6]};
    try {
        M_SAVE_SETTINGS.invoke(hplug);
        emit(hbase, [["prefs", "" + Prefs.get(OPTIONS_KEY, "<unset>")],
                     ["saveAreaPerPoint", jstr(S["saveAreaPerPoint"].get(null))]]);
    } catch (e6) {
        emitThrew(hbase, e6, false);
    } finally {
        prefRemove("." + OPTIONS_KEY);
    }
}
S["saveAreaPerPoint"].setDouble(null, Number(SAVE_AREA_INITIAL));

// ---------------------------------------------------------------------------
// 7. random -- `java.util.Random(SEED)`, the stream `:231-232` reads two doubles off.
//
// Stated on its own so the seeding above is a measurement rather than a premise: these are the
// first six doubles of the seeded stream and the two `(int)(nextDouble()*tile)` the row makes
// of the first pair. `ij1/java_random.py` is `java.util.Random` transcribed, and this is what
// says so for this row.
step("random");
var TILES = [7.111063528627322, 8.709166930151541, 4.0, 28.444254114509287];
for (var qi = 0; qi < TILES.length; qi++) {
    var qr = new JRandom(SEED);
    var draws = [];
    var d1 = qr.nextDouble();
    var d2 = qr.nextDouble();
    var d3 = qr.nextDouble();
    var d4 = qr.nextDouble();
    var qbase = {group: "random", door: "nextDouble", state: "tile=" + d2s(TILES[qi]),
                 note: "Grid.java:19 seeded with " + SEED + "; :231-232 reads two"};
    emit(qbase, [["d1", d2s(d1)], ["d2", d2s(d2)], ["d3", d2s(d3)], ["d4", d2s(d4)],
                 ["xstart.first", "" + Math.floor(d1 * TILES[qi])],
                 ["ystart.first", "" + Math.floor(d2 * TILES[qi])],
                 ["xstart.second", "" + Math.floor(d3 * TILES[qi])],
                 ["ystart.second", "" + Math.floor(d4 * TILES[qi])]]);
}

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
// **`prefs.loaded` is the state at entry and not at exit**, which is this oracle's one
// departure from the shape `circular_roi_maker_reference.js` set. The `settings` group writes
// `.grid.options` on purpose -- `saveSettings` is a statement of the class -- so an exit-time
// reading would call this oracle's own write "this machine's IJ_Prefs.txt arriving". The key
// each case wrote is removed in its own `finally`, and `prefs.foreign` above is what says so.
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("prefs.written", OPTIONS_KEY);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("windows.open", WindowManager.getWindowCount());
envRow("seed", SEED);
envRow("saveAreaPerPoint.initial", jstr(SAVE_AREA_INITIAL));
envRow("saveAreaPerPoint.final", jstr(S["saveAreaPerPoint"].get(null)));
envRow("macro.options", jstr(Macro.getOptions()));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("cases", CASES.length);
envRow("runSpecimens", RUN_ON.length);
envRow("entryStates", ENTRY_STATES.length);
envRow("prefCases", PREF_CASES.length);
envRow("saveCases", SAVE_CASES.length);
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
