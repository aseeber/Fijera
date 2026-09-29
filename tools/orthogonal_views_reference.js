// ij1 1.54p reference for ij.plugin.Orthogonal_Views -- Image > Stacks > Orthogonal Views --
// under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/orthogonal_views_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/orthogonal_views_reference.js
//   .venv/Scripts/python.exe tools/orthogonal_views_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses. **Neither lock**: no
// Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/orthogonal-views-reference.tsv and orthogonal-views-env.tsv, which
// tests/test_orthogonal_views.py reads back. Findings in
// docs/wayfinder/orthogonal-views-rows.md
// ([#375](https://github.com/aseeber/PyFiji/issues/375)).
//
// THE ROW REFUSES AT A LISTENER REGISTRY AND EVERY PIXEL IT WOULD HAVE PRODUCED IS HERE
// =====================================================================================
// `run:110` is `addListeners(canvas)`, and `addListeners:168-177` subscribes to **seven**
// registries -- three on the canvas, three on the window, `ImagePlus.addImageListener` and
// `Executer.addCommandListener`. PyFiji publishes no ij1 event at all
// (`ij1/event_listener.py`'s sentence is the declaration), so that statement is where a click
// stops. What this table grades is everything on the far side of it: the four
// `createProcessors` arms, the three view builders, the resize-and-install body of
// `updateViews`, `calibrate`'s eighteen cells and the three crosses `updateCrosses` draws.
//
// WHY THE CLASS CAN BE DRIVEN AT ALL, AND THE ONE STATEMENT THAT ENDS EVERY `views` CASE
// ======================================================================================
// `run` is never called: `:109` is `canvas = win.getCanvas()` and there is no window, so it
// would throw one statement before the refusal this table is about. Every case instead builds
// the instance by reflection and sets the fields `run:82-119` would have set, then invokes the
// methods **by name** -- which is `docs/agents/measuring.md`'s rule about measuring a method
// rather than a reconstruction of it, and is what `lut_editor_reference.js` did for `scale`'s
// three spellings.
//
// `updateViews` is the exception and it is driven whole, into a throw this table asked for.
// `:291` is `yz_image.show()`; `IJ.macroRunning` is set **true** by reflection for the length
// of the sweep, so `ImagePlus.show:496` takes ij1's own no-window arm
// (`IJ.isMacro() && ij==null`) and returns having registered a temp current image and nothing
// else. The very next statement, `:293`'s `ic.addKeyListener(this)`, then throws a
// `NullPointerException`, because `getCanvas()` reads `win` and `win` is still null. So the
// boundary of this instrument is one statement past the row's whole product: both
// `setProcessor` calls (`:258`/`:261` and `:283`/`:286`) and `calibrate()` (`:289`) are above
// it, and the cells below are read off the two images after the throw. The exception is
// recorded as `RAISED`, per case, so a reader can see where the table stops rather than infer
// it -- and `--measure` refuses the reference on any `rows.threw`.
//
// `ax`, `ay` AND `az` ARE INPUTS OF EVERY CASE, NOT CELLS OF IT
// =============================================================
// `run:101-103` is `ax=1.0; ay=caly/calx; az=calz/calx`, and those three statements are
// unreachable here for the reason above. They are therefore **parameters** -- columns of every
// row, computed by this instrument from the specimen's own calibration and set on the instance
// -- and not measurements of ij1. `tests/test_orthogonal_views.py` grades PyFiji's own
// division against the `az` column as the transcription check it is, and says so; what the
// table measures is what ij1 does *with* the number, which is the resize on `:252` and `:269`,
// the calibration on `:190-206`, and the `zcoord` of `:789-806`.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, and `"" + aJavaDouble` converts
// through a JS number and prints `16` for `16.0`, so every reflected double goes through
// `jstr` and `java.util.Objects.toString`. `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Calibration = Java.type("ij.measure.Calibration");
var Orthogonal_Views = Java.type("ij.plugin.Orthogonal_Views");
var Overlay = Java.type("ij.gui.Overlay");
var Roi = Java.type("ij.gui.Roi");
var GeneralPath = Java.type("java.awt.geom.GeneralPath");
var PathIterator = Java.type("java.awt.geom.PathIterator");
var Point = Java.type("java.awt.Point");
var WindowManager = Java.type("ij.WindowManager");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var Float_ = Java.type("java.lang.Float");
var Boolean_ = Java.type("java.lang.Boolean");
var Integer_ = Java.type("java.lang.Integer");
var Objects_ = Java.type("java.util.Objects");
var MessageDigest = Java.type("java.security.MessageDigest");
var FloatArray = Java.type("float[]");
var ObjectArray = Java.type("java.lang.Object[]");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/orthogonal-views-reference.tsv";
var ENV = REPO + "/docs/wayfinder/orthogonal-views-env.tsv";

function step(msg) { System.out.println("[ortho] " + msg); }

// The ambient state, read before anything else -- #89 in #426's sharper form: the witness is
// the preference **key set**, not the table's size, because a class's own static initialiser
// can write keys having read nothing. `ij.gui.Roi` is resolved by this file (the field
// initialiser at `:45` is `Roi.getColor()`), and `ij.gui.PointRoi` is the class #426 caught
// writing two of its own defaults back into an empty table.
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

Thread.currentThread().setName("Run$_ortho");

// `IJ.macroRunning` true for the length of the sweep, which is what makes `ImagePlus.show`
// inert -- see the header. Restored at the end, and the env table records both readings.
var MACRO_RUNNING_F = IJ.class.getDeclaredField("macroRunning");
MACRO_RUNNING_F.setAccessible(true);
var MACRO_RUNNING_BEFORE = MACRO_RUNNING_F.getBoolean(null);
MACRO_RUNNING_F.setBoolean(null, true);

// ---------------------------------------------------------------------------
// Reflection. Every field of this class is private and every method that builds a pixel is
// package-private, so `setAccessible(true)` is what turns "read the source" into "measure the
// method".
var FIELD_NAMES = ["imp", "rgb", "imageStack", "hyperstack", "xz_image", "yz_image",
                   "fp1", "fp2", "ax", "ay", "az", "rotateYZ", "flipXZ",
                   "cal", "cal_xz", "cal_yz", "min", "max", "crossLoc", "done",
                   "color", "magnification", "syncZoom", "firstTime", "initialized",
                   "sliceSet", "currentChannel", "currentFrame", "currentMode"];
var F = {};
for (var fi = 0; fi < FIELD_NAMES.length; fi++) {
    var ff = Orthogonal_Views.class.getDeclaredField(FIELD_NAMES[fi]);
    ff.setAccessible(true);
    F[FIELD_NAMES[fi]] = ff;
}
var CROSS_F = Orthogonal_Views.class.getDeclaredField("CROSS");
CROSS_F.setAccessible(true);
var CROSS_NAME = "" + CROSS_F.get(null);

function method(name, types) {
    var m = Orthogonal_Views.class.getDeclaredMethod(name, types);
    m.setAccessible(true);
    return m;
}
var INT = Java.type("int").class;
var DOUBLE = Java.type("double").class;
var M_CREATE = method("createProcessors", [ImageStack.class]);
var M_XZ = method("updateXZView", [Point.class, ImageStack.class]);
var M_YZ = method("updateYZView", [Point.class, ImageStack.class]);
var M_ZY = method("updateZYView", [Point.class, ImageStack.class]);
var M_VIEWS = method("updateViews", [Point.class, ImageStack.class]);
var M_CALIBRATE = method("calibrate", []);
var M_DRAW_CROSS = method("drawCross", [ImagePlus.class, Point.class, GeneralPath.class]);
var M_SET_OVERLAY = method("setOverlay", [ImagePlus.class, GeneralPath.class]);
var M_UPDATE_CROSSES = method("updateCrosses", [INT, INT, DOUBLE, DOUBLE]);

// **`Method.invoke` takes `Object...` and Nashorn spreads a Java array across it**, so every
// call below builds its own box (`docs/agents/measuring.md`, #90). Boxing the primitives by
// hand for the same reason: Nashorn hands a JS number to an `int` parameter as a `Double`.
function argv() {
    var a = new ObjectArray(arguments.length);
    for (var i = 0; i < arguments.length; i++) a[i] = arguments[i];
    return a;
}
function boxI(v) { return Integer_.valueOf(v | 0); }
function boxD(v) { return Double_.valueOf(v); }

// ---------------------------------------------------------------------------
// The specimens.
//
//   [kind, w, h, n, pixelWidth, pixelHeight, pixelDepth, unit]
//
// `a` and `b` are ADR 0014's two, rebuilt from `command_effects.js`' own recipe -- the same
// arithmetic `lut_editor_reference.js:243-270` carries -- at the sizes
// `docs/wayfinder/command-effects.tsv:186` recorded, which is this table's join back to a
// running Fiji. The other five exist because between them a and b reach neither of the two
// float arms, neither of the two RGB arms, no `az` but 1.0, no `ay` but 1.0, and neither of
// the two `<1` floors on `:253` and `:270`.
//
//   * `f32` is the only specimen whose `createProcessors` takes `:367`'s FloatProcessor arm
//     and whose views copy a `float[]`.
//   * `rgb` is the `ColorProcessor` arm, and the one specimen where `rgb` is **true**, so
//     `:257`/`:260` skip `setMinAndMax` and the display range is the output's own.
//   * `calz` has `pixelDepth/pixelWidth == 5`, so `:252`'s `height2` is five times `fp1`'s and
//     the interpolated resize on `:256` fires -- the only arm of `updateViews` that resamples.
//   * `aniso` has `pixelWidth != pixelHeight`, which is the only shape where `ay` and `az`
//     part and therefore the only one where `updateCrosses`' `brat` is not `arat`.
//   * `thin` has `az = 0.02`, so `round(11*0.02)` is 0 and `:253`'s `if (height2<1) height2=1`
//     fires -- and `:270`'s `if (width2<1) width2=1` on the same case, one arm over.
//   * `deep` has `az = 100.0` exactly, which is the boundary `run:104`'s `az>100` does **not**
//     refuse; it is here so the widest resize this row can reach is a measured cell rather
//     than an argument about a comparison operator.
var SPECIMENS = {
    "a":     ["byte",  64, 64, 17, 1.0, 1.0, 1.0,  null],
    "b":     ["short", 96, 64, 16, 1.0, 1.0, 1.0,  null],
    "f32":   ["float", 48, 32,  9, 1.0, 1.0, 1.0,  null],
    "rgb":   ["color", 40, 24,  7, 1.0, 1.0, 1.0,  null],
    "calz":  ["byte",  32, 24, 11, 0.5, 0.5, 2.5,  "micron"],
    "aniso": ["byte",  28, 20, 13, 0.4, 0.8, 1.2,  "mm"],
    "thin":  ["byte",  24, 16, 11, 1.0, 1.0, 0.02, "mm"],
    "deep":  ["byte",  20, 12,  5, 0.1, 0.1, 10.0, "mm"]
};
var SPECIMEN_ORDER = ["a", "b", "f32", "rgb", "calz", "aniso", "thin", "deep"];

// `command_effects.js:1922-1955`, character for character -- the same two recipes
// `lut_editor_reference.js` rebuilt, so the two references describe one pair of specimens.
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
// The other six share one filler, so a disagreement is about the arm and never about the
// recipe: every voxel is a function of `(x, y, z)` alone.
function fillPlain(kind, w, h, n) {
    var st = new ImageStack(w, h);
    for (var z = 1; z <= n; z++) {
        var ip;
        if (kind === "float") {
            ip = new FloatProcessor(w, h);
            for (var y = 0; y < h; y++)
                for (var x = 0; x < w; x++)
                    ip.setf(x, y, (x * 0.25 + y * 1.5 + z * 7.125));
        } else if (kind === "color") {
            ip = new ColorProcessor(w, h);
            for (var y2 = 0; y2 < h; y2++)
                for (var x2 = 0; x2 < w; x2++) {
                    var r = (x2 * 6 + z * 11) % 256;
                    var g = (y2 * 9 + z * 3) % 256;
                    var b = (x2 * 2 + y2 * 5 + z * 17) % 256;
                    ip.set(x2, y2, (r << 16) | (g << 8) | b);
                }
        } else {
            ip = new ByteProcessor(w, h);
            for (var y3 = 0; y3 < h; y3++)
                for (var x3 = 0; x3 < w; x3++)
                    ip.set(x3, y3, (x3 * 4 + y3 * 7 + z * 11) % 256);
        }
        st.addSlice(kind.charAt(0).toUpperCase() + z, ip);
    }
    return new ImagePlus("s", st);
}

function build(name) {
    var s = SPECIMENS[name];
    var imp;
    if (name === "a") imp = buildSpecimenA(s[1], s[2], s[3]);
    else if (name === "b") imp = buildSpecimenB(s[1], s[2], s[3]);
    else imp = fillPlain(s[0], s[1], s[2], s[3]);
    if (s[7] !== null) {
        var cal = new Calibration(imp);
        cal.setUnit(s[7]);
        cal.pixelWidth = s[4];
        cal.pixelHeight = s[5];
        cal.pixelDepth = s[6];
        imp.setCalibration(cal);
    }
    return imp;
}

// The two probe points per specimen. `run:117` puts the cross at the **source rectangle's**
// centre, `(r.x+r.width/2, r.y+r.height/2)` with Java's integer division -- with no window the
// rectangle is the whole image, so `mid` is what a first click produces. `corner` is
// `(w-1, 0)`, which is the far column for `updateZYView`'s `x` and row zero for
// `updateXZView`'s `y`: the two indices that would run off the end of an array if either loop
// were one out.
function pointsFor(name) {
    var s = SPECIMENS[name];
    var w = s[1], h = s[2];
    return [["mid", new Point((w / 2) | 0, (h / 2) | 0)],
            ["corner", new Point(w - 1, 0)]];
}

//: The four arms of the two statics ij1 reads out of `Prefs` at `:39-40`. `Image > Stacks >
//: Orthogonal Views` never offers them; `Edit > Options > DICOM...` writes both
//: (`Options.java:204-222`), which is why `ij1/options.py:109-110` already names that dialog.
var ARMS = [["plain", false, false],
            ["flip", false, true],
            ["rot", true, false],
            ["rotflip", true, true]];

// ---------------------------------------------------------------------------
// The table
var COLUMNS = ["group", "specimen", "kind", "w", "h", "n", "az", "arm", "rotateYZ", "flipXZ",
               "point", "px", "py", "slice", "outcome", "field", "value", "note"];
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
// `private double az` comes back boxed and `"" + it` converts through a JS number, which
// prints `5` for `5.0`. `Objects.toString` dispatches to Java's own.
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
// **The cause, not the wrapper.** Every method here is invoked by reflection, so a throw
// arrives as `java.lang.reflect.InvocationTargetException` -- which is a fact about this
// instrument and not about ij1. #90's note in `docs/agents/measuring.md` is the neighbouring
// hazard on the same mechanism: a reflected call's own vocabulary is not the subject's.
function causeOf(e) {
    var t = e;
    while (t !== null && t.getClass().getName() === "java.lang.reflect."
                                                    + "InvocationTargetException"
           && t.getCause() !== null) {
        t = t.getCause();
    }
    return t;
}
function emitThrew(base, e, expected) {
    base.outcome = expected ? "RAISED" : "THREW";
    base.field = "exception";
    base.value = ("" + causeOf(e)).split(":")[0].split("(")[0];
    row(base);
    if (expected) raisedCount++; else threwCount++;
}

function baseFor(group, name, arm, pt) {
    var s = SPECIMENS[name];
    var b = {group: group, specimen: name, kind: s[0], w: s[1], h: s[2], n: s[3],
             az: d2s(azOf(name))};
    if (arm) { b.arm = arm[0]; b.rotateYZ = arm[1]; b.flipXZ = arm[2]; }
    if (pt) { b.point = pt[0]; b.px = pt[1].x; b.py = pt[1].y; }
    return b;
}

// ---------------------------------------------------------------------------
// Readers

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

// A processor as a string of its own samples, row-major. `getf` for a `FloatProcessor`, whose
// values are not integers and whose `get` would hand back the raw bits; `get` for the other
// three, which is the `int` ij1's own `ImageProcessor.get` contract returns -- an unsigned
// byte, an unsigned short, and a packed RGB with the alpha byte masked off.
function Float_toString(v) { return "" + Float_.toString(v); }
// **A float sample is its 32 bits, as a decimal int, and not `Float.toString`.** Java 8's
// `Float.toString` and numpy's `repr` are two different shortest-decimal algorithms, so a
// digest built out of either would compare two *formatters* on top of the pixels it is about.
// `Float.floatToIntBits` is exact in both languages -- `docs/agents/measuring.md`'s "exact
// float32 in a language that only has float64", read in the other direction.
function sampleOf(ip, x, y) {
    var bits = ip.getBitDepth();
    if (bits === 32) return "" + Float_.floatToIntBits(ip.getf(x, y));
    // `ColorProcessor.get` hands back the packed int with the alpha byte set, so the mask is
    // what makes an RGB cell the three channels ij1's own `getPixel` reports.
    return "" + (bits === 24 ? (ip.get(x, y) & 0xffffff) : ip.get(x, y));
}
function pixText(ip) {
    var w = ip.getWidth(), h = ip.getHeight();
    var parts = [];
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            parts.push(sampleOf(ip, x, y));
    return parts.join(",");
}

// Three witnesses beside the digest, so a disagreement says *where* rather than only *that*.
// `docs/agents/measuring.md`'s rule about a probe set that cannot distinguish anything: the
// first sample, the last sample and the sum are three independent projections of one array.
function pixCells(prefix, ip) {
    if (ip === null) return [[prefix, "null"]];
    var w = ip.getWidth(), h = ip.getHeight();
    var isFloat = ip.getBitDepth() === 32;
    var bits = ip.getBitDepth();
    var sum = 0.0;
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            sum += isFloat ? ip.getf(x, y) : (bits === 24 ? (ip.get(x, y) & 0xffffff)
                                                          : ip.get(x, y));
    return [[prefix + ".class", "" + ip.getClass().getSimpleName()],
            [prefix + ".w", "" + w],
            [prefix + ".h", "" + h],
            [prefix + ".bits", "" + bits],
            [prefix + ".md5", md5(pixText(ip))],
            [prefix + ".first", sampleOf(ip, 0, 0)],
            [prefix + ".last", sampleOf(ip, w - 1, h - 1)],
            [prefix + ".sum", d2s(sum)],
            [prefix + ".dmin", d2s(ip.getMin())],
            [prefix + ".dmax", d2s(ip.getMax())]];
}

// The nine cells one output image carries after `calibrate`, read off its own
// `Calibration` -- eighteen per case, because there are two of them.
function calCells(prefix, imp) {
    var c = imp.getCalibration();
    return [[prefix + ".pixelWidth", d2s(c.pixelWidth)],
            [prefix + ".pixelHeight", d2s(c.pixelHeight)],
            [prefix + ".pixelDepth", d2s(c.pixelDepth)],
            [prefix + ".xUnit", "" + c.getXUnit()],
            [prefix + ".yUnit", "" + c.getYUnit()],
            [prefix + ".zUnit", "" + c.getZUnit()],
            [prefix + ".invertY", "" + c.getInvertY()],
            [prefix + ".scaled", "" + c.scaled()],
            [prefix + ".menuBar", "" + imp.setIJMenuBar()]];
}

// One overlay, as `type:x,y,w,h:name` per ROI -- `grid_reference.js`' cell, because `Overlay`
// is a list in PyFiji (ADR 0007 §6) and this is the whole of what both sides can be asked.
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

// The cross an image is actually carrying, read back off the `ShapeRoi` `setOverlay` made.
//
// `ShapeRoi(Shape)` (`ShapeRoi.java:91-97`) takes `s.getBounds()` as its integer box and
// stores `AffineTransform.translate(-x,-y)` of the shape, so `getShape()` is the
// `GeneralPath` `drawCross` built **shifted by the integer origin** -- and every cross starts
// at `(0,0)`, so here the shift is zero and nothing is lost. This is the only reader that can
// see *where* `updateCrosses` put each cross: the roi's box is `(0,0,w,h)` on all three
// images whatever the origin, because the path spans the whole width and the whole height.
function crossPathOf(imp) {
    var ovl = imp.getOverlay();
    if (ovl === null || ovl.size() === 0) return "null";
    var r = ovl.get(0);
    if (!(r instanceof Java.type("ij.gui.ShapeRoi"))) return "not-a-ShapeRoi";
    return pathCell(r.getShape());
}

// A `GeneralPath` as its own segments. `drawCross` emits exactly two `moveTo`/`lineTo` pairs
// (`:573-576`), so four segments is the shape and anything else is the finding.
function pathCell(path) {
    var it = path.getPathIterator(null);
    var co = new FloatArray(6);
    var parts = [];
    while (!it.isDone()) {
        var t = it.currentSegment(co);
        var name = t === PathIterator.SEG_MOVETO ? "M"
                 : t === PathIterator.SEG_LINETO ? "L" : ("?" + t);
        parts.push(name + Float_toString(co[0]) + "," + Float_toString(co[1]));
        it.next();
    }
    return parts.join(" ");
}

// ---------------------------------------------------------------------------
// The instance, built the way `run:82-119` would have built it -- minus `:108-110`, which is
// the window, the canvas and the refusal.
function azOf(name) {
    var s = SPECIMENS[name];
    return s[6] / s[4];
}
function ayOf(name) {
    var s = SPECIMENS[name];
    return s[5] / s[4];
}

function newInstance(imp, name, arm) {
    var ov = new Orthogonal_Views();
    F["imp"].set(ov, imp);
    F["hyperstack"].setBoolean(ov, false);                         // :62, never a hyperstack
    F["rgb"].setBoolean(ov, imp.getBitDepth() === 24);             // :83
    F["done"].setBoolean(ov, false);
    F["rotateYZ"].setBoolean(ov, arm[1]);                          // :39
    F["flipXZ"].setBoolean(ov, arm[2]);                            // :40
    var ip = imp.getProcessor();
    F["min"].setDouble(ov, ip.getMin());                           // :93
    F["max"].setDouble(ov, ip.getMax());                           // :94
    var cal = imp.getCalibration();
    F["cal"].set(ov, cal);                                         // :95
    F["cal_xz"].set(ov, cal.copy());                               // :96
    F["cal_yz"].set(ov, cal.copy());                               // :97
    F["ax"].setDouble(ov, 1.0);                                    // :101
    F["ay"].setDouble(ov, ayOf(name));                             // :102
    F["az"].setDouble(ov, azOf(name));                             // :103
    F["magnification"].setDouble(ov, 1.0);                         // :111
    F["syncZoom"].setBoolean(ov, true);                            // :47
    F["imageStack"].set(ov, imp.getStack());                       // :118, the non-hyper arm
    return ov;
}

// The two output images `run:82-89` makes. With both static IDs at 0 `WindowManager.getImage`
// answers null on every case, so both are always `imp.createImagePlus()` -- the arm a first
// click takes, and the only arm reachable with no window to have left an ID behind.
function outputs(ov, imp) {
    F["yz_image"].set(ov, imp.createImagePlus());                  // :86
    F["xz_image"].set(ov, imp.createImagePlus());                  // :89
}

// ---------------------------------------------------------------------------
// GROUP `create` -- `createProcessors(is)`, `:357-404`
//
// The four `instanceof` arms and the `rotateYZ` fork inside each. `arat`/`brat` are both hard
// **1.0** at `:362-363` -- commented out, in ij1's own source, as `az/ax` and `az/ay` -- so
// `za` and `zb` are the stack's depth whatever the calibration says, and the resize on
// `:252`/`:269` is the only place `az` reaches a dimension.
step("create");
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var sname = SPECIMEN_ORDER[si];
    for (var ai = 0; ai < ARMS.length; ai++) {
        var arm = ARMS[ai];
        // `flipXZ` cannot reach `createProcessors`, so only the two `rotateYZ` arms are new
        // information -- and both flip arms are driven anyway, because a table that skips a
        // case has asserted that the case is uninteresting rather than measured it.
        var imp = build(sname);
        var ov = newInstance(imp, sname, arm);
        var is = imp.getStack();
        var base = baseFor("create", sname, arm, null);
        base.note = "createProcessors:357-404";
        try {
            var ret = M_CREATE.invoke(ov, argv(is));
            var fp1 = F["fp1"].get(ov), fp2 = F["fp2"].get(ov);
            emit(base, [["returned", "" + ret],
                        ["fp1.class", "" + fp1.getClass().getSimpleName()],
                        ["fp1.w", "" + fp1.getWidth()],
                        ["fp1.h", "" + fp1.getHeight()],
                        ["fp2.class", "" + fp2.getClass().getSimpleName()],
                        ["fp2.w", "" + fp2.getWidth()],
                        ["fp2.h", "" + fp2.getHeight()]]);
        } catch (e) {
            emitThrew(base, e, false);
        }
    }
}

// ---------------------------------------------------------------------------
// GROUP `xz` -- `updateXZView(p, is)`, `:406-465`
//
// One `System.arraycopy` per slice of the row `p.y`, into `fp1` at `width*i` or at
// `width*(size-i-1)` when `flipXZ`. Four typed arms, and the array type is the only thing that
// separates them.
step("xz");
for (var si2 = 0; si2 < SPECIMEN_ORDER.length; si2++) {
    var sname2 = SPECIMEN_ORDER[si2];
    var pts2 = pointsFor(sname2);
    for (var ai2 = 0; ai2 < ARMS.length; ai2++) {
        var arm2 = ARMS[ai2];
        for (var pi2 = 0; pi2 < pts2.length; pi2++) {
            var imp2 = build(sname2);
            var ov2 = newInstance(imp2, sname2, arm2);
            var is2 = imp2.getStack();
            M_CREATE.invoke(ov2, argv(is2));
            var base2 = baseFor("xz", sname2, arm2, pts2[pi2]);
            base2.note = "updateXZView:406-465";
            try {
                M_XZ.invoke(ov2, argv(pts2[pi2][1], is2));
                emit(base2, pixCells("fp1", F["fp1"].get(ov2)));
            } catch (e2) {
                emitThrew(base2, e2, false);
            }
        }
    }
}

// ---------------------------------------------------------------------------
// GROUP `zy` -- `updateZYView(p, is)`, `:518-565`, the `rotateYZ == false` arm
//
// `newpix[i + y*ds] = pixels[x + y*width]` -- a column of every slice, laid out left to right
// in slice order. **No flip at the end**, which is the whole difference from `updateYZView`
// below: this method never reads `flipXZ` at all, so both flip arms of a specimen must produce
// identical cells and a table that did not drive both could not say so.
step("zy");
for (var si3 = 0; si3 < SPECIMEN_ORDER.length; si3++) {
    var sname3 = SPECIMEN_ORDER[si3];
    var pts3 = pointsFor(sname3);
    for (var ai3 = 0; ai3 < ARMS.length; ai3++) {
        var arm3 = ARMS[ai3];
        for (var pi3 = 0; pi3 < pts3.length; pi3++) {
            var imp3 = build(sname3);
            var ov3 = newInstance(imp3, sname3, arm3);
            var is3 = imp3.getStack();
            M_CREATE.invoke(ov3, argv(is3));
            var base3 = baseFor("zy", sname3, arm3, pts3[pi3]);
            base3.note = "updateZYView:518-565";
            try {
                M_ZY.invoke(ov3, argv(pts3[pi3][1], is3));
                emit(base3, pixCells("fp2", F["fp2"].get(ov3)));
            } catch (e3) {
                emitThrew(base3, e3, false);
            }
        }
    }
}

// ---------------------------------------------------------------------------
// GROUP `yz` -- `updateYZView(p, is)`, `:467-516`, the `rotateYZ == true` arm
//
// `newpix[(ds-i-1)*height + j] = pixels[x + j*width]` -- the same column, written **backwards
// in slice order** into a `height`-wide processor, and then `:513-514` flips the whole thing
// vertically unless `flipXZ`. Two reversals that cancel, which is why the plain arm and the
// flip arm differ by exactly one `flipVertical`.
//
// The `rotateYZ == false` cases are driven too, and they are not redundant: `fp2` is
// `(zb, height)` there and this method writes `ds*height` values into it, so the arm measures
// what ij1 does when the two are crossed -- which is nothing, because the array is the same
// length either way and only the processor's *shape* differs.
step("yz");
for (var si4 = 0; si4 < SPECIMEN_ORDER.length; si4++) {
    var sname4 = SPECIMEN_ORDER[si4];
    var pts4 = pointsFor(sname4);
    for (var ai4 = 0; ai4 < ARMS.length; ai4++) {
        var arm4 = ARMS[ai4];
        for (var pi4 = 0; pi4 < pts4.length; pi4++) {
            var imp4 = build(sname4);
            var ov4 = newInstance(imp4, sname4, arm4);
            var is4 = imp4.getStack();
            M_CREATE.invoke(ov4, argv(is4));
            var base4 = baseFor("yz", sname4, arm4, pts4[pi4]);
            base4.note = "updateYZView:467-516";
            try {
                M_YZ.invoke(ov4, argv(pts4[pi4][1], is4));
                emit(base4, pixCells("fp2", F["fp2"].get(ov4)));
            } catch (e4) {
                emitThrew(base4, e4, false);
            }
        }
    }
}

// ---------------------------------------------------------------------------
// GROUP `calibrate` -- `calibrate()`, `:179-211`
//
// Twelve assignments over two `Calibration` copies and two `setIJMenuBar(false)` calls. The
// `rotateYZ` fork swaps which axis gets `o_depth/az` and which two units are exchanged;
// `flipXZ` adds `setInvertY(true)` to both. `o_depth/az` is `pixelDepth/(pixelDepth/pixelWidth)`
// -- which is `pixelWidth` for every specimen and is measured rather than reasoned about,
// because the two divisions are `double` and the identity is not one Java guarantees.
step("calibrate");
for (var si5 = 0; si5 < SPECIMEN_ORDER.length; si5++) {
    var sname5 = SPECIMEN_ORDER[si5];
    for (var ai5 = 0; ai5 < ARMS.length; ai5++) {
        var arm5 = ARMS[ai5];
        var imp5 = build(sname5);
        var ov5 = newInstance(imp5, sname5, arm5);
        outputs(ov5, imp5);
        var base5 = baseFor("calibrate", sname5, arm5, null);
        base5.note = "calibrate:179-211";
        try {
            M_CALIBRATE.invoke(ov5, argv());
            var cells5 = calCells("yz", F["yz_image"].get(ov5))
                         .concat(calCells("xz", F["xz_image"].get(ov5)));
            emit(base5, cells5);
        } catch (e5) {
            emitThrew(base5, e5, false);
        }
    }
}

// ---------------------------------------------------------------------------
// GROUP `views` -- `updateViews(p, is)`, `:246-315`, driven into the throw at `:293`
//
// The row's whole product: both view builders, both resize decisions, both titles, both
// `setProcessor` calls and `calibrate()`. See the header for why `:291`'s `show()` is inert
// and why `:293` throws -- `outcome` is `RAISED` on every case and the cells are read off the
// two images afterwards, which is what `arrangeWindows` and the listener registry sit above.
step("views");
for (var si6 = 0; si6 < SPECIMEN_ORDER.length; si6++) {
    var sname6 = SPECIMEN_ORDER[si6];
    var pts6 = pointsFor(sname6);
    for (var ai6 = 0; ai6 < ARMS.length; ai6++) {
        var arm6 = ARMS[ai6];
        for (var pi6 = 0; pi6 < pts6.length; pi6++) {
            var imp6 = build(sname6);
            var ov6 = newInstance(imp6, sname6, arm6);
            outputs(ov6, imp6);
            var is6 = imp6.getStack();
            M_CREATE.invoke(ov6, argv(is6));
            var base6 = baseFor("views", sname6, arm6, pts6[pi6]);
            base6.note = "updateViews:246-315, RAISED at :293";
            var raised6 = null;
            try {
                M_VIEWS.invoke(ov6, argv(pts6[pi6][1], is6));
            } catch (e6) {
                raised6 = e6;
            }
            var xz6 = F["xz_image"].get(ov6), yz6 = F["yz_image"].get(ov6);
            var cells6 = [["xz.title", "" + xz6.getTitle()],
                          ["yz.title", "" + yz6.getTitle()]]
                .concat(pixCells("xz", xz6.getProcessor()))
                .concat(pixCells("yz", yz6.getProcessor()))
                .concat(calCells("yz", yz6))
                .concat(calCells("xz", xz6));
            emit(base6, cells6);
            if (raised6 !== null) emitThrew(base6, raised6, true);
            WindowManager.setTempCurrentImage(null);
        }
    }
}

// ---------------------------------------------------------------------------
// GROUP `crosses` -- `drawCross`, `setOverlay` and `updateCrosses`, `:568-577`/`:773-813`
//
// Three `ShapeRoi`s named `|OV|`, one per image, and the status line `updateCrosses` ends on.
// `zcoord` is `round(arat*zlice)` with `arat = az/ax`, and the `flipXZ` arm reads
// `round(arat*(z-zlice))` -- **`z` and not `z-1`**, so the flipped cross sits one slice's
// worth past the bottom of an unflipped one, which is `:791` as ij1 wrote it and is measured
// here rather than argued about.
//
// `slice` is a column because `zlice` is `imp.getSlice()-1`: every case is driven at slice 1
// and again at the middle slice `arrangeWindows:346` would have moved to.
step("crosses");
for (var si7 = 0; si7 < SPECIMEN_ORDER.length; si7++) {
    var sname7 = SPECIMEN_ORDER[si7];
    var pts7 = pointsFor(sname7);
    var nslices7 = SPECIMENS[sname7][3];
    var slices7 = [1, (nslices7 / 2) | 0];
    for (var ai7 = 0; ai7 < ARMS.length; ai7++) {
        var arm7 = ARMS[ai7];
        for (var pi7 = 0; pi7 < pts7.length; pi7++) {
            for (var zi7 = 0; zi7 < slices7.length; zi7++) {
                var imp7 = build(sname7);
                var ov7 = newInstance(imp7, sname7, arm7);
                outputs(ov7, imp7);
                var is7 = imp7.getStack();
                M_CREATE.invoke(ov7, argv(is7));
                try { M_VIEWS.invoke(ov7, argv(pts7[pi7][1], is7)); } catch (ignore7) {}
                WindowManager.setTempCurrentImage(null);
                // **`getNSlices()` before `setSlice`, and it is not decoration.**
                // `setCurrentSlice:1823-1829` reads the *field* `nSlices` to decide which
                // of `position[]` to update, and that field is **1** on a freshly built
                // stack until `getNSlices()` runs `verifyDimensions` — so a `setSlice`
                // taken before the first getter moves `currentSlice` and leaves
                // `position[1]` at 1, which is what `getSlice()` returns and what
                // `updateCrosses:788` reads. The first run of this table had `zlice` 0 on
                // all 256 cross cases while `status` reported `z=7`, the two readings
                // disagreeing because `getLocationAsString:2836` takes
                // `getCurrentSlice()` on the non-hyperstack arm.
                //
                // A click is never in that state: `arrangeWindows:342-346` is
                // `imp.setSlice(imp.getNSlices()/2)`, and Java evaluates the argument
                // first. This line is that evaluation and nothing else.
                imp7.getNSlices();                                    // :346, the argument
                imp7.setSlice(slices7[zi7]);                          // :346
                F["crossLoc"].set(ov7, pts7[pi7][1]);
                var base7 = baseFor("crosses", sname7, arm7, pts7[pi7]);
                base7.slice = slices7[zi7];
                base7.note = "updateCrosses:785-813";
                try {
                    // `drawCross` on the XY image first, which is `exec:759-764`'s own order:
                    // the path is built, the overlay is created if absent, and `setOverlay`
                    // puts a named `ShapeRoi` on it.
                    var path7 = new GeneralPath();
                    M_DRAW_CROSS.invoke(ov7, argv(imp7, pts7[pi7][1], path7));
                    imp7.setOverlay(new Overlay());                       // :762-763
                    M_SET_OVERLAY.invoke(ov7, argv(imp7, path7));         // :764
                    var arat7 = azOf(sname7) / 1.0;
                    var brat7 = azOf(sname7) / ayOf(sname7);
                    M_UPDATE_CROSSES.invoke(ov7, argv(boxI(pts7[pi7][1].x),
                                                      boxI(pts7[pi7][1].y),
                                                      boxD(arat7), boxD(brat7)));
                    emit(base7, [["xy.path", pathCell(path7)],
                                 ["xy.ovl", overlayCell(imp7)],
                                 ["xz.ovl", overlayCell(F["xz_image"].get(ov7))],
                                 ["yz.ovl", overlayCell(F["yz_image"].get(ov7))],
                                 ["xz.cross", crossPathOf(F["xz_image"].get(ov7))],
                                 ["yz.cross", crossPathOf(F["yz_image"].get(ov7))],
                                 ["arat", d2s(arat7)],
                                 ["brat", d2s(brat7)],
                                 ["zlice", "" + (imp7.getSlice() - 1)],
                                 ["status", "" + imp7.getLocationAsString(
                                     pts7[pi7][1].x, pts7[pi7][1].y)]]);
                } catch (e7) {
                    emitThrew(base7, e7, false);
                }
            }
        }
    }
}

// ---------------------------------------------------------------------------
// GROUP `guard` -- `run:104-107`'s one refusal, and the boundary it sits on
//
// `if (az>100) { IJ.error("Z spacing ("+(int)az+") is too large."); return; }` -- a strict
// `>`, so `deep`'s exactly-100 passes and the message carries `(int)az`, which truncates
// toward zero. Driven through the division alone rather than through `run`, which cannot be
// called here; what is measured is the **message ij1 would write**, formatted by Java.
step("guard");
for (var si8 = 0; si8 < SPECIMEN_ORDER.length; si8++) {
    var sname8 = SPECIMEN_ORDER[si8];
    var base8 = baseFor("guard", sname8, null, null);
    base8.note = "run:104-107";
    var az8 = azOf(sname8);
    var cast8 = az8 < 0 ? Math.ceil(az8) : Math.floor(az8);
    emit(base8, [["az", d2s(az8)],
                 ["ay", d2s(ayOf(sname8))],
                 ["refuses", "" + (az8 > 100)],
                 ["message", "Z spacing (" + cast8 + ") is too large."]]);
}

// ---------------------------------------------------------------------------
var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w0.write(rows[wi] + "\n");
    w0.flush();
}
w0.close();

MACRO_RUNNING_F.setBoolean(null, MACRO_RUNNING_BEFORE);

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
envRow("prefs.rotateYZ", "" + Prefs.rotateYZ);
envRow("prefs.flipXZ", "" + Prefs.flipXZ);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("ij.macroRunning.before", "" + MACRO_RUNNING_BEFORE);
envRow("ij.macroRunning.after", "" + MACRO_RUNNING_F.getBoolean(null));
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("windows.open", WindowManager.getWindowCount());
envRow("cross.name", CROSS_NAME);
envRow("roi.color", "" + (Roi.getColor().getRGB() & 0xffffff));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("arms", ARMS.length);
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
