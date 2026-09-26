// ij1 1.54p reference for ij.plugin.CircularRoiMaker, GenericDialog.addSlider's
// four-argument overload, and the status line showRadius builds, under jjs, with no Fiji
// running.
//
// Run:
//   .venv/Scripts/python.exe tools/circular_roi_maker_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/circular_roi_maker_reference.js
//   .venv/Scripts/python.exe tools/circular_roi_maker_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses. **Neither lock**: no
// Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/circular-roi-maker-reference.tsv and circular-roi-maker-env.tsv, which
// tests/test_circular_roi_maker.py reads back. Findings in
// docs/wayfinder/circular-roi-maker-rows.md
// ([#355](https://github.com/aseeber/PyFiji/issues/355)).
//
// THE ROW IS DRIVEN WHOLE AND THE ROW REFUSES -- BOTH, AND THAT IS THE POINT
// =========================================================================
// `CircularRoiMaker.showDialog:38` is an `addSlider` PyFiji has no peer for, so the label is a
// `NeedsMechanism` row. What this table grades is everything on either side of that statement,
// and there is more of it than the refusal suggests: `:36` is an **unguarded** `drawRoi()`, so
// the selection is already replaced when `:38` is reached. `docs/wayfinder/command-effects.tsv`
// row 324 is a running Fiji's answer for the two ADR 0014 specimens and the `run` group below
// reproduces both boxes from a JVM that never drew anything.
//
// WHY `run` CAN BE CALLED AT ALL, AND WHICH ARM OF `:23` THAT COSTS
// =================================================================
// `IJ.getImage()` reads `WindowManager.getCurrentImage()`, and `setTempCurrentImage` is a
// thread-local that needs no window. `showDialog` would then **show** a modal dialog -- except
// under macro options, where `GenericDialog.showDialog:1509-1512` disposes instead and
// `dispose:1948` calls `finalizeRecording:1573`, which calls the first registered listener once
// with a null event. So the thread is renamed `Run$_circular_roi_maker` and options are set,
// and `run`, `showDialog`, `dialogItemChanged`, `drawRoi` and `showRadius` all execute.
//
// The price is exact and it is one branch: `:22` is `Macro.getOptions()!=null`, so every drive
// here takes `macro == true`. That means `:23`'s `saveRadius` arm is **never** read and `:30`
// is never written -- which is itself the measurement (`save.after` is a column, and it is the
// value the case set), but the arm where a second click inherits the first click's radius
// cannot be reached without showing a dialog, which is the `desktop` lock. The arithmetic on
// that arm is `:24-27`'s two clamps and those are measured through this one.
//
// WHAT COULD NOT BE READ BACK, AND WHAT STANDS IN FOR IT
// ======================================================
// `showRadius:80` ends at `IJ.showStatus(s)`, and `IJ.java:462-464` hands `s` to the
// `ij.ImageJ` instance and keeps no copy -- there is no instance without a main window. So the
// `status` group measures every **term** of the string: `cal.getUnits()`, `cal.scaled()`,
// `cal.pixelWidth`, `imp.getProperty("FHT")!=null` and each of the three `IJ.d2s` calls with
// the arguments the Java builds. The `status` cell is those terms concatenated by this script,
// and `tests/test_circular_roi_maker.py` grades the concatenation against the *source text* of
// `showRadius` rather than against this file's opinion of it.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, and `"" + aJavaDouble` converts
// through a JS number and prints `16` for `16.0`, so every reflected field goes through `jstr`
// and `java.util.Objects.toString`. `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var ImagePlus = Java.type("ij.ImagePlus");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var FHT = Java.type("ij.process.FHT");
var Calibration = Java.type("ij.measure.Calibration");
var CircularRoiMaker = Java.type("ij.plugin.CircularRoiMaker");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var WindowManager = Java.type("ij.WindowManager");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var Double_ = Java.type("java.lang.Double");
var Objects_ = Java.type("java.util.Objects");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/circular-roi-maker-reference.tsv";
var ENV = REPO + "/docs/wayfinder/circular-roi-maker-env.tsv";

function step(msg) { System.out.println("[circular-roi-maker] " + msg); }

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

Thread.currentThread().setName("Run$_circular_roi_maker");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Reflection: the one static, the four instance fields, the private methods, and the three
// GenericDialog vectors addSlider appends to.
//
// `setAccessible(true)` is what turns "read the source" into "measure the field". Every field
// this class has is private and nothing in ij1 exposes one, so without this the table could
// grade the selection and nothing that produced it.
var SAVE_FIELD = CircularRoiMaker.class.getDeclaredField("saveRadius");
SAVE_FIELD.setAccessible(true);
var SAVE_INITIAL = SAVE_FIELD.get(null);

var INSTANCE_NAMES = ["xcenter", "ycenter", "radius", "bAbort"];
var INSTANCE_FIELDS = {};
for (var ii = 0; ii < INSTANCE_NAMES.length; ii++) {
    var inf = CircularRoiMaker.class.getDeclaredField(INSTANCE_NAMES[ii]);
    inf.setAccessible(true);
    INSTANCE_FIELDS[INSTANCE_NAMES[ii]] = inf;
}
var IMP_FIELD = CircularRoiMaker.class.getDeclaredField("imp");
IMP_FIELD.setAccessible(true);
var CAL_FIELD = CircularRoiMaker.class.getDeclaredField("cal");
CAL_FIELD.setAccessible(true);
var SHOW_RADIUS = CircularRoiMaker.class.getDeclaredMethod("showRadius");
SHOW_RADIUS.setAccessible(true);
var DRAW_ROI = CircularRoiMaker.class.getDeclaredMethod("drawRoi");
DRAW_ROI.setAccessible(true);

var GD_FIELDS = {};
var GD_NAMES = ["defaultText", "sliderScales", "sliderDigits"];
for (var gi = 0; gi < GD_NAMES.length; gi++) {
    var gf = GenericDialog.class.getDeclaredField(GD_NAMES[gi]);
    gf.setAccessible(true);
    GD_FIELDS[GD_NAMES[gi]] = gf;
}

// ---------------------------------------------------------------------------
// The specimens. `[w, h, unit, pixelWidth, fht]`, mirrored literally in
// tools/circular_roi_maker_survey.py -- the pixels are never read by this row, so the recipe
// is the shape and the calibration and nothing else.
//
//   * `a` and `b` are ADR 0014's two, at the sizes `docs/wayfinder/command-effects.tsv:324`
//     recorded; the `roi.box` cells there are the join back to a running Fiji.
//   * `odd` is 101x51, where all three integer divisions of `:20-23` are inexact at once.
//   * `flat` is 64x20, the only shape in this set where the `height/2` clamp at `:26-27`
//     fires.
//   * `tiny` is 2x2, where `width/4` is **0** and `Roi(double,...)`'s 1-pixel floor shows.
//   * `span` is 11x11, the widest image whose slider span `width/2` is still `<=5.0` --
//     the four-argument `addSlider`'s floating-point arm is reachable on this one and on
//     nothing wider.
//   * `mm` is calibrated with pixelWidth 0.25 and `unit` with pixelWidth **1.0**: the second
//     is `scaled()` true with `pixelWidth==1.0`, which is where `:72` and `:77` disagree.
//   * the four `fht*` carry an `ij.process.FHT` in the property map, which is what
//     `FFT.doForwardTransform:290` hangs on a power spectrum and the only writer ij1 has.
var SPECIMENS = {
    "a":      [64, 64, null, 1.0, false],
    "b":      [96, 64, null, 1.0, false],
    "odd":    [101, 51, null, 1.0, false],
    "flat":   [64, 20, null, 1.0, false],
    "tiny":   [2, 2, null, 1.0, false],
    "span":   [11, 11, null, 1.0, false],
    "mm":     [64, 64, "mm", 0.25, false],
    "unit":   [64, 64, "mm", 1.0, false],
    "fht":    [64, 64, null, 1.0, true],
    "fhtmm":  [64, 64, "mm", 0.25, true],
    "fhtunit": [64, 64, "mm", 1.0, true],
    "fhttiny": [4, 4, null, 1.0, true]
};
var SPECIMEN_ORDER = ["a", "b", "odd", "flat", "tiny", "span", "mm", "unit",
                      "fht", "fhtmm", "fhtunit", "fhttiny"];

function build(name) {
    var s = SPECIMENS[name];
    var imp = new ImagePlus(name, new ByteProcessor(s[0], s[1]));
    if (s[2] !== null) {
        var cal = new Calibration(imp);
        cal.setUnit(s[2]);
        cal.pixelWidth = s[3];
        cal.pixelHeight = s[3];
        imp.setCalibration(cal);
    }
    if (s[4]) imp.setProperty("FHT", new FHT(imp.getProcessor().convertToFloat()));
    return imp;
}

// ---------------------------------------------------------------------------
// The table
var COLUMNS = ["group", "specimen", "w", "h", "unit", "pw", "fht", "door", "state",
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
// `private static double saveRadius` of `16.0` comes back boxed and `"" + it` converts through
// a JS number, which prints `16`. `Objects.toString` dispatches to Java's own.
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
             unit: s[2] === null ? "-" : s[2], pw: d2s(s[3]), fht: s[4]};
    if (extra) for (var k in extra) b[k] = extra[k];
    return b;
}

// `Roi.getBounds()` and `getFloatBounds()` together, because `Roi(double,double,double,double)`
// truncates the origin and ceilings the size into the first and keeps the exact rectangle in
// the second -- and `tiny` is the case where they part.
function roiFields(imp) {
    var roi = imp.getRoi();
    if (roi === null) return [["roi.box", "null"]];
    var b = roi.getBounds();
    var fb = roi.getFloatBounds();
    return [["roi.type", "" + roi.getType()],
            ["roi.class", "" + roi.getClass().getName()],
            ["roi.box", b.x + "," + b.y + "," + b.width + "," + b.height],
            ["roi.float", d2s(fb.x) + "," + d2s(fb.y) + "," +
                          d2s(fb.width) + "," + d2s(fb.height)],
            ["roi.subpixel", "" + roi.subPixelResolution()]];
}

// ---------------------------------------------------------------------------
// 1. statics -- what a fresh JVM and a fresh instance hold before any row runs.
//
// `saveRadius` is read here **before** anything sets it, so `0.0` is the class initialiser and
// not this script's reset. Every later group restores it to a stated value, and the `run`
// group's `save.after` is what says the macro arm did not write it.
step("statics");
var freshInstance = new CircularRoiMaker();
var staticFields = [["saveRadius", jstr(SAVE_INITIAL)]];
for (var sfi = 0; sfi < INSTANCE_NAMES.length; sfi++)
    staticFields.push([INSTANCE_NAMES[sfi] + ".initial",
                       jstr(INSTANCE_FIELDS[INSTANCE_NAMES[sfi]].get(freshInstance))]);
staticFields.push(["imp.initial", jstr(IMP_FIELD.get(freshInstance))]);
staticFields.push(["cal.initial", jstr(CAL_FIELD.get(freshInstance))]);
emit({group: "statics", door: "fields", state: "fresh",
      note: "CircularRoiMaker.java:9-13 -- the class's whole state"}, staticFields);

// ---------------------------------------------------------------------------
// 2. run -- the row, end to end, on the macro arm.
//
// `save.before` is set to a value the case states and `save.after` is read back, so the pair is
// the measurement of `:29-30` rather than an assumption about it. `7.5` is chosen because it is
// fractional and because `saveRadius!=0.0` is true of it: if `:23`'s first arm were ever taken
// here, `radius` would be `7.5` and every box in the group would move.
step("run");
var SAVE_BEFORE = [0.0, 7.5];
for (var ri = 0; ri < SPECIMEN_ORDER.length; ri++) {
    for (var rj = 0; rj < SAVE_BEFORE.length; rj++) {
        var name = SPECIMEN_ORDER[ri];
        var before = SAVE_BEFORE[rj];
        var base = baseFor("run", name, {door: "run", state: "save=" + d2s(before),
                                         note: "CircularRoiMaker.java:15-32, macro arm"});
        SAVE_FIELD.setDouble(null, before);
        setOptions("pyfiji-suppresses-the-dialog");
        var imp = build(name);
        WindowManager.setTempCurrentImage(imp);
        var plugin = new CircularRoiMaker();
        try {
            plugin.run("");
            var fields = [["xcenter", jstr(INSTANCE_FIELDS["xcenter"].get(plugin))],
                          ["ycenter", jstr(INSTANCE_FIELDS["ycenter"].get(plugin))],
                          ["radius", jstr(INSTANCE_FIELDS["radius"].get(plugin))],
                          ["bAbort", jstr(INSTANCE_FIELDS["bAbort"].get(plugin))],
                          ["save.after", jstr(SAVE_FIELD.get(null))]];
            var rf = roiFields(imp);
            for (var rk = 0; rk < rf.length; rk++) fields.push(rf[rk]);
            emit(base, fields);
        } catch (e) {
            emitThrew(base, e, false);
        } finally {
            WindowManager.setTempCurrentImage(null);
            setOptions(null);
        }
    }
}
SAVE_FIELD.setDouble(null, Number(SAVE_INITIAL));

// ---------------------------------------------------------------------------
// 3. draw -- drawRoi alone, at radii `run` cannot produce on this arm.
//
// The instance's three doubles are set by reflection and the private `drawRoi` is invoked, so
// this group reaches the fractional radii only a typed-in slider field can give the class --
// the arm §6 of the rows doc says the `run` group cannot drive. `0.5` is the one that matters:
// it is below `:70`'s threshold and above zero, so `width/radius` is finite and the string
// still says `Infinity`.
step("draw");
var DRAW_RADII = [0.0, 0.5, 1.0, 2.5, 16.0, 40.0];
var DRAW_ON = ["a", "odd", "mm", "fht", "fhtmm", "fhtunit"];
for (var di = 0; di < DRAW_ON.length; di++) {
    for (var dj = 0; dj < DRAW_RADII.length; dj++) {
        var dname = DRAW_ON[di];
        var dr = DRAW_RADII[dj];
        var dbase = baseFor("draw", dname, {door: "drawRoi", state: "r=" + d2s(dr),
                                            note: "CircularRoiMaker.java:57-63"});
        var dimp = build(dname);
        var dplugin = new CircularRoiMaker();
        IMP_FIELD.set(dplugin, dimp);
        CAL_FIELD.set(dplugin, dimp.getCalibration());
        INSTANCE_FIELDS["xcenter"].setDouble(dplugin, Math.floor(SPECIMENS[dname][0] / 2));
        INSTANCE_FIELDS["ycenter"].setDouble(dplugin, Math.floor(SPECIMENS[dname][1] / 2));
        INSTANCE_FIELDS["radius"].setDouble(dplugin, dr);
        try {
            DRAW_ROI.invoke(dplugin);
            emit(dbase, roiFields(dimp));
        } catch (e2) {
            emitThrew(dbase, e2, false);
        }
    }
}

// ---------------------------------------------------------------------------
// 4. status -- every term of showRadius' string, and the string this script builds from them.
//
// `showRadius` is invoked as well as read: it proves the arm selection runs without throwing on
// a radius of zero, which a reader of `:73`/`:75` would expect to divide by it. Java does not
// throw on a `double` division by zero and Python does, so the guard at `:70` is load-bearing
// for the port in a way it is not for ij1 -- which is why the invocation is here.
step("status");
var STATUS_RADII = [0.0, 0.5, 1.0, 2.5, 16.0, 40.0];
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    for (var sj = 0; sj < STATUS_RADII.length; sj++) {
        var sname = SPECIMEN_ORDER[si];
        var sr = STATUS_RADII[sj];
        var sspec = SPECIMENS[sname];
        var sbase = baseFor("status", sname, {door: "showRadius", state: "r=" + d2s(sr),
                                              note: "CircularRoiMaker.java:65-81"});
        var simp = build(sname);
        var scal = simp.getCalibration();
        var splugin = new CircularRoiMaker();
        IMP_FIELD.set(splugin, simp);
        CAL_FIELD.set(splugin, scal);
        INSTANCE_FIELDS["radius"].setDouble(splugin, sr);
        try {
            SHOW_RADIUS.invoke(splugin);
            var units = "" + scal.getUnits();
            var scaled = scal.scaled();
            var isFht = simp.getProperty("FHT") !== null;
            var width = simp.getWidth();
            var digits = scal.pixelWidth == 1.0 ? 0 : 2;
            var plain = "" + IJ.d2s(sr * scal.pixelWidth, digits);
            var perCycle = "" + IJ.d2s(width / sr, 2);
            var perCycleScaled = "" + IJ.d2s((width / sr) * scal.pixelWidth, 2);
            var arm, s = " radius = ";
            if (isFht) {
                if (sr < 1.0) { arm = "infinity"; s += "Infinity/c"; }
                else if (scaled) { arm = "scaled/c"; s += perCycleScaled + " " + units + "/c"; }
                else { arm = "p/c"; s += perCycle + " p/c"; }
            } else {
                arm = "plain";
                s += plain + " " + units;
            }
            emit(sbase, [["units", units],
                         ["scaled", "" + scaled],
                         ["pixelWidth", jstr(scal.pixelWidth)],
                         ["fhtProperty", "" + isFht],
                         ["digits", "" + digits],
                         ["d2s.plain", plain],
                         ["d2s.perCycle", perCycle],
                         ["d2s.perCycleScaled", perCycleScaled],
                         ["arm", arm],
                         ["status", s]]);
        } catch (e3) {
            emitThrew(sbase, e3, false);
        }
    }
}

// ---------------------------------------------------------------------------
// 5. slider -- `addSlider(String,double,double,double)`, the four-argument overload.
//
// **The first measurement of `GenericDialog.java:869-882` anywhere in this tree.**
// `slider_parameters` has carried its rule since #307 with no caller; `showDialog:38` is the
// caller. The dialog is constructed and disposed and never shown: nothing here calls
// `showDialog()`, so the `Scrollbar` and the `TextField` exist without a peer being realised.
//
// The cases are the row's own arguments -- `("Radius:", 0, width/2, radius)` -- for the widths
// in the specimen set, plus the two that separate `:874`'s arms on an 11-pixel image. `min` is
// the literal `0` and `max` is an integer division, so `defaultValue` is the only one of the
// three disjuncts this caller can make non-integral.
step("slider");
var SLIDER_CASES = [
    [32, 16.0, "showDialog:38 on specimen a -- 64/2 and 64/4"],
    [48, 24.0, "specimen b -- 96/2 and 96/4"],
    [50, 25.0, "specimen odd -- 101/2 and 101/4, both truncating"],
    [32, 10.0, "specimen flat, after the height clamp at :26-27"],
    [1, 0.0, "specimen tiny -- 2/2 and 2/4, and the default is zero"],
    [5, 2.0, "specimen span -- the span is exactly 5.0 and every value is whole"],
    [5, 2.5, "the same span with a fractional radius -- :874's only reachable disjunct"],
    [5, 5.5, "and clamped to max first, which puts it back on the whole-number arm"],
    [6, 2.5, "one pixel wider, so the span is 6.0 and the fraction no longer counts"],
    [32, 40.0, "a saveRadius past the ceiling -- :870-871 clamps before :874 reads"]
];
for (var ci = 0; ci < SLIDER_CASES.length; ci++) {
    var C = SLIDER_CASES[ci];
    var cbase = {group: "slider", door: "addSlider/4",
                 state: "max=" + d2s(C[0]) + "|def=" + d2s(C[1]), note: C[2]};
    var gd = new GenericDialog("Circular ROI");
    try {
        gd.addSlider("Radius:", 0, C[0], C[1]);
        var dt = GD_FIELDS["defaultText"].get(gd);
        var scales = GD_FIELDS["sliderScales"].get(gd);
        var digs = GD_FIELDS["sliderDigits"].get(gd);
        emit(cbase, [["defaultText", "" + dt.elementAt(dt.size() - 1)],
                     ["scale", jstr(scales.get(scales.size() - 1))],
                     ["digits", "" + digs.get(digs.size() - 1)]]);
    } catch (e4) {
        emitThrew(cbase, e4, false);
    } finally {
        gd.dispose();
    }
}

// ---------------------------------------------------------------------------
// 6. divisions -- the three integer divisions of `:20-23`, read off a driven `run`.
//
// Not a second computation: `xcenter`, `ycenter` and `radius` in the `run` group above *are*
// `width/2`, `height/2` and `width/4`, and this group states the same three numbers beside the
// float arithmetic a reader would expect, so the gap is a cell rather than a paragraph.
step("divisions");
for (var vi = 0; vi < SPECIMEN_ORDER.length; vi++) {
    var vname = SPECIMEN_ORDER[vi];
    var vs = SPECIMENS[vname];
    var vbase = baseFor("divisions", vname, {door: "run", state: "ints",
                                             note: "CircularRoiMaker.java:20-27"});
    SAVE_FIELD.setDouble(null, 0.0);
    setOptions("pyfiji-suppresses-the-dialog");
    var vimp = build(vname);
    WindowManager.setTempCurrentImage(vimp);
    var vplugin = new CircularRoiMaker();
    try {
        vplugin.run("");
        var xc = INSTANCE_FIELDS["xcenter"].get(vplugin);
        var yc = INSTANCE_FIELDS["ycenter"].get(vplugin);
        var rr = INSTANCE_FIELDS["radius"].get(vplugin);
        emit(vbase, [["width/2", jstr(xc)],
                     ["height/2", jstr(yc)],
                     ["radius", jstr(rr)],
                     ["exact.width/2", d2s(vs[0] / 2)],
                     ["exact.height/2", d2s(vs[1] / 2)],
                     ["exact.width/4", d2s(vs[0] / 4)],
                     ["heightClampFired",
                      "" + (Number(rr) < Math.floor(vs[0] / 4))]]);
    } catch (e5) {
        emitThrew(vbase, e5, false);
    } finally {
        WindowManager.setTempCurrentImage(null);
        setOptions(null);
    }
}
SAVE_FIELD.setDouble(null, Number(SAVE_INITIAL));
setOptions(null);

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
envRow("saveRadius.initial", jstr(SAVE_INITIAL));
envRow("saveRadius.final", jstr(SAVE_FIELD.get(null)));
envRow("macro.options", jstr(Macro.getOptions()));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("sliderCases", SLIDER_CASES.length);
envRow("drawRadii", DRAW_RADII.length);
envRow("statusRadii", STATUS_RADII.length);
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
