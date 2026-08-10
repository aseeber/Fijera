// What ij1 1.54p's `ij.io.RoiEncoder` puts in a ROI blob, byte for byte, on 35 specimens.
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/roi_encoder_reference.js
//
// Writes `docs/wayfinder/roi-encoder-reference.tsv` and `-env.tsv`.
// `tools/roi_encoder_survey.py --compare` replays every row through PyFiji and
// `tests/test_roi_encoder.py` runs that comparison. Findings:
// `docs/wayfinder/roi-encoder.md` (#123).
//
// THE WHOLE BLOB IS A COLUMN
// ==========================
// An encoder has one observable and it is the bytes, so every row carries the **entire
// blob** as hex beside its MD5 and the comparison is equality — no tolerance and no
// "the header fields somebody thought to list". A ROI blob is 64 + 64 bytes of header
// plus its payload, so even the polygons here are under 400 bytes and the whole table
// is small enough to read.
//
// This is what `tiff-writer-reference.tsv`'s two `group=gap` rows could not be: they
// carry one rectangle's blob, embedded in a TIFF, because `FileSaver` is where PyFiji
// met `RoiEncoder` and the writer refused. Those two rows stay as the **independent
// witness** — a blob measured through a different instrument on a different ticket —
// and `roi_encoder_survey.py --compare` checks this table against them.
//
// SPECIMENS ARE BUILT FROM A RECIPE, AND THE RECIPE IS READ BACK OFF THE OBJECT
// ============================================================================
// `measuring.md`'s #88 rule: build the specimen through the class's own doors and
// record what the object then *reports*, so `in_*` measures the instrument too. Every
// row's `in_*` columns are `Roi`'s own getters called on the built ROI, and
// `roi_encoder_survey.py` asserts them before it looks at a single output byte — if
// the two recipes ever drift, `in_corner` or `in_subpixel` fails before `hex` does.
//
// That is not a formality here. `Roi(int,int,int,int)` and `Roi(double,double,double,
// double)` differ in **nine of the blob's 128 bytes** (four float32s, the options word
// and the arc size) and agree on every field a human would list — the `spotbox` row below is
// the case that costs a whole file, and `rect8` is its control.
//
// WHAT THE PREFERENCES MOVE, WHICH IS LESS THAN #89 FEARED AND NOT NOTHING
// =======================================================================
// `measuring.md` §3's #89 correction: resolving `ij.io.Opener` loads this machine's
// `IJ_Prefs.txt`, and a value that moves across a script decides its output. Nothing
// here names `Opener`. But `ij.gui.Roi`'s static initialiser reads **four** colour
// preferences (`Roi.java:72-77`) and `defaultStrokeWidth` is a static any command can
// set, and the constructor at `:171-176` puts `stroke`, `fillColor` and `group` on
// every ROI from those statics. So the env table records all four before the sweep and
// again after it, and every row records the `stroke`/`fill`/`group` the object came out
// with rather than the one this script asked for.

var Prefs = Java.type("ij.Prefs");
var IJPREFS = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS.setAccessible(true);

function prefsSize() {
    var p = IJPREFS.get(null);
    return p == null ? "null" : String(p.size());
}

// READ FIRST, BEFORE ANY CLASS THAT MIGHT LOAD THE PREFERENCES FILE.
var PREFS_BEFORE_TYPES = prefsSize();

var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var Line = Java.type("ij.gui.Line");
var Arrow = Java.type("ij.gui.Arrow");
var PolygonRoi = Java.type("ij.gui.PolygonRoi");
var PointRoi = Java.type("ij.gui.PointRoi");
var TextRoi = Java.type("ij.gui.TextRoi");
var ShapeRoi = Java.type("ij.gui.ShapeRoi");
var EllipseRoi = Java.type("ij.gui.EllipseRoi");
var RotatedRectRoi = Java.type("ij.gui.RotatedRectRoi");
var RoiEncoder = Java.type("ij.io.RoiEncoder");
var Color = Java.type("java.awt.Color");
var Font = Java.type("java.awt.Font");
var BasicStroke = Java.type("java.awt.BasicStroke");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var JInt = Java.type("int[]");

var PREFS_AFTER_TYPES = prefsSize();

var REPO = "F:/PyFiji";
var OUT = REPO + "/docs/wayfinder/roi-encoder-reference.tsv";
var ENV = REPO + "/docs/wayfinder/roi-encoder-env.tsv";

function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var v = bytes[i] & 255;
        s += (v < 16 ? "0" : "") + v.toString(16);
    }
    return s;
}

function md5(bytes) {
    return hex(MessageDigest.getInstance("MD5").digest(bytes));
}

function rgb(c) {
    // `Color.getRGB()` as the encoder writes it, unsigned, or "-" for absent. The
    // alpha byte is part of it: ij1 writes the whole int and `RoiDecoder._rgb` reads
    // only the low three bytes back, so a colour is not round-trippable through the
    // decoder alone and this column is what says so.
    return c == null ? "-" : ((c.getRGB() >>> 0).toString(16));
}

function ints(arr, n) {
    if (arr == null) return "-";
    var out = [];
    for (var i = 0; i < n; i++) out.push(arr[i]);
    return out.join(",");
}

// --- the specimens ------------------------------------------------------------------
//
// Each entry is [group, case, note, builder]. The builder returns the ROI; everything
// recorded about it is then read back off the object.
var CASES = [];
function specimen(group, name, note, build) { CASES.push([group, name, note, build]); }

// -- rect: the arm every other one is a variation of --------------------------------
specimen("rect", "rect1x1", "the blob tiff-writer-reference.tsv's two gap rows carry",
    function () { return new Roi(1, 1, 3, 2); });
specimen("rect", "rect8", "the plain int rectangle, control for spotbox",
    function () { var r = new Roi(96, 196, 8, 8); r.setStrokeColor(Color.green); return r; });
specimen("rect", "spotbox", "smFRETSpotFinder.getSpotOverlay's own Roi, from its bytecode: "
        + "new Roi(x+0.5-size, y+0.5-size, 2*size, 2*size, (int)(2*size))",
    function () {
        var size = 4, d = 2.0 * size;
        var r = new Roi(100 + 0.5 - size, 200 + 0.5 - size, d, d, (d | 0));
        r.setStrokeColor(new Color(0, 255, 0));
        return r;
    });
specimen("rect", "rounded", "an int rounded rectangle: arc size without the sub-pixel floats",
    function () { return new Roi(4, 6, 20, 10, 6); });
specimen("rect", "subpixel", "the double constructor, which is what sets subPixel",
    function () { return new Roi(2.25, 3.75, 10.5, 6.5); });
specimen("rect", "named", "a name, which is header2's variable-length tail",
    function () { var r = new Roi(1, 2, 3, 4); r.setName("spot 7"); return r; });
specimen("rect", "colours", "stroke and fill, both written as the whole ARGB int",
    function () {
        var r = new Roi(1, 2, 30, 40);
        r.setStrokeColor(new Color(255, 0, 0));
        r.setFillColor(new Color(0, 0, 255));
        return r;
    });
specimen("rect", "fillalpha", "a translucent fill — the one row PyFiji's Roi cannot express, "
        + "because RoiEncoder writes Color.getRGB() whole and RoiDecoder reads only the low "
        + "three bytes back, so alpha survives ij1's writer and not its reader",
    function () {
        var r = new Roi(1, 2, 30, 40);
        r.setFillColor(new Color(0, 0, 255, 128));
        return r;
    });
specimen("rect", "strokewidth", "a stroke, which writes BOTH the short at 34 and the float in header2",
    function () { var r = new Roi(1, 2, 30, 40); r.setStrokeWidth(3.5); return r; });
specimen("rect", "position", "setPosition(int) — the flat stack index",
    function () { var r = new Roi(5, 5, 5, 5); r.setPosition(7); return r; });
specimen("rect", "czt", "setPosition(c,z,t) — and hasHyperStackPosition gates Z",
    function () { var r = new Roi(5, 5, 5, 5); r.setPosition(2, 3, 4); return r; });
specimen("rect", "group", "a ROI group, one byte at the end of header2 — and it sets the colour",
    function () { var r = new Roi(5, 5, 5, 5); r.setGroup(3); return r; });
specimen("rect", "props", "properties, header2's second variable-length tail",
    function () { var r = new Roi(5, 5, 5, 5); r.setProperty("kind", "spot"); return r; });
specimen("rect", "big", "past 32767, which is what RoiDecoder's -5000 re-read is for",
    function () { return new Roi(40000, 40000, 1000, 1000); });

// -- oval ---------------------------------------------------------------------------
specimen("oval", "oval", "OvalRoi, stored type 2",
    function () { return new OvalRoi(3, 4, 11, 7); });
specimen("oval", "ovalsub", "the double constructor: getFloatPolygon4, not getFloatPolygon",
    function () { return new OvalRoi(3.5, 4.25, 11.0, 7.0); });

// -- line and arrow -----------------------------------------------------------------
specimen("line", "line", "Line, whose four floats supersede the header box",
    function () { return new Line(2, 3, 20, 30); });
specimen("line", "linefrac", "fractional endpoints, which only the floats carry",
    function () { return new Line(2.5, 3.25, 20.75, 30.5); });
specimen("line", "arrow", "Arrow: subtype 2, plus style and head size as single bytes",
    function () { var a = new Arrow(2, 3, 20, 30); a.setStyle(1); a.setHeadSize(12); return a; });
specimen("line", "arrow2", "double-headed and outlined — options bits 2 and 4",
    function () {
        var a = new Arrow(2, 3, 20, 30);
        a.setDoubleHeaded(true); a.setOutline(true); a.setStyle(3); a.setHeadSize(7);
        return a;
    });

// -- the polygon family: one encoder arm, seven stored types ------------------------
var PX = [10, 30, 25, 12];
var PY = [5, 8, 25, 20];
function poly(type) {
    return function () {
        return new PolygonRoi(Java.to(PX, JInt), Java.to(PY, JInt), PX.length, type);
    };
}
specimen("poly", "polygon", "Roi.POLYGON -> stored 0", poly(Roi.POLYGON));
specimen("poly", "freehand", "Roi.FREEROI -> stored 7", poly(Roi.FREEROI));
specimen("poly", "traced", "Roi.TRACED_ROI -> stored 8", poly(Roi.TRACED_ROI));
specimen("poly", "polyline", "Roi.POLYLINE -> stored 5", poly(Roi.POLYLINE));
specimen("poly", "freeline", "Roi.FREELINE -> stored 4", poly(Roi.FREELINE));
specimen("poly", "angle", "Roi.ANGLE -> stored 9, and an angle is three points",
    function () {
        var ax = [10, 30, 25], ay = [5, 8, 25];
        return new PolygonRoi(Java.to(ax, JInt), Java.to(ay, JInt), 3, Roi.ANGLE);
    });
specimen("poly", "polynamed", "a named polygon: the name sits after the coordinates",
    function () {
        var r = new PolygonRoi(Java.to(PX, JInt), Java.to(PY, JInt), PX.length, Roi.POLYGON);
        r.setName("outline");
        return r;
    });
specimen("poly", "point", "PointRoi -> stored 10, and it writes a point type and a size",
    function () {
        var px = [4, 9], py = [6, 11];
        return new PointRoi(Java.to(px, JInt), Java.to(py, JInt), 2);
    });
specimen("poly", "point1", "a single point, which is the click a size<=1 test reads",
    function () { return new PointRoi(12, 15); });

// -- text ---------------------------------------------------------------------------
specimen("text", "text", "TextRoi: subtype 1, and the payload is font name then text",
    function () { return new TextRoi(5, 6, "hi"); });
specimen("text", "textbold", "a bold font and a justification, packed into one int",
    function () {
        var t = new TextRoi(5, 6, "spot", new Font("SansSerif", Font.BOLD, 18));
        t.setJustification(TextRoi.CENTER);
        return t;
    });

// -- what PyFiji refuses, recorded so the refusal is asserted against a real blob ----
specimen("refused", "composite", "ShapeRoi: shape array size > 0 short-circuits the switch",
    function () { return new ShapeRoi(new Roi(1, 2, 10, 10)).or(new ShapeRoi(new Roi(5, 6, 10, 10))); });
specimen("refused", "ellipse", "EllipseRoi: subtype 3, four floats and an aspect ratio",
    function () { return new EllipseRoi(2, 3, 20, 14, 0.5); });
specimen("refused", "rotrect", "RotatedRectRoi: subtype 5, four floats and a width",
    function () { return new RotatedRectRoi(2, 3, 20, 14, 6); });
specimen("refused", "splinefit", "a spline-fitted polygon: SPLINE_FIT, and fitSpline moves the points",
    function () {
        var r = new PolygonRoi(Java.to(PX, JInt), Java.to(PY, JInt), PX.length, Roi.POLYGON);
        r.fitSpline();
        return r;
    });

// --- the sweep ---------------------------------------------------------------------
var COLUMNS = ["group", "case", "cls", "size", "md5", "hex",
               "in_type", "in_x", "in_y", "in_w", "in_h",
               "in_subpixel", "in_corner", "in_name", "in_props",
               "in_stroke", "in_fill", "in_strokew", "in_hasstroke",
               "in_position", "in_c", "in_z", "in_t", "in_hyper", "in_group",
               "in_scalestroke", "in_npoints", "in_xs", "in_ys",
               "note"];

var out = new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8");
out.write(COLUMNS.join("\t") + "\n");
out.flush();

var PREFS_BEFORE_SWEEP = prefsSize();
var rows = 0, failed = 0;

for (var ci = 0; ci < CASES.length; ci++) {
    var group = CASES[ci][0], name = CASES[ci][1], note = CASES[ci][2], build = CASES[ci][3];
    var cells;
    try {
        var roi = build();
        var blob = RoiEncoder.saveAsByteArray(roi);
        var r = roi.getBounds();
        var fp = null, npoints = 0, xs = "-", ys = "-";
        if (roi instanceof PolygonRoi) {
            var p = roi.getNonSplineCoordinates();
            npoints = p.npoints;
            xs = ints(p.xpoints, p.npoints);
            ys = ints(p.ypoints, p.npoints);
        }
        cells = [group, name, roi.getClass().getSimpleName(),
                 blob.length, md5(blob), hex(blob),
                 roi.getType(), r.x, r.y, r.width, r.height,
                 roi.subPixelResolution(), roi.getCornerDiameter(),
                 roi.getName() == null ? "-" : roi.getName(),
                 roi.getProperties() == null ? "-" : String(roi.getProperties()).replace(/\n/g, "\\n"),
                 rgb(roi.getStrokeColor()), rgb(roi.getFillColor()),
                 roi.getStrokeWidth(), roi.getStroke() != null,
                 roi.getPosition(), roi.getCPosition(), roi.getZPosition(), roi.getTPosition(),
                 roi.hasHyperStackPosition(), roi.getGroup(),
                 roi.getScaleStrokeWidth(), npoints, xs, ys,
                 note];
    } catch (e) {
        failed++;
        cells = [group, name, "THREW", "-", "-", "-",
                 "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-", "-",
                 "-", "-", "-", "-", "-", "-", "-", "-", "-", "-",
                 String(e)];
    }
    out.write(cells.join("\t") + "\n");
    out.flush();                       // measuring.md: a throw must not lose the run
    rows++;
}
out.close();

var PREFS_AFTER_SWEEP = prefsSize();

var env = new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8");
env.write("key\tvalue\n");
function e(k, v) { env.write(k + "\t" + v + "\n"); env.flush(); }
e("ij.version", Java.type("ij.IJ").getVersion());
e("RoiEncoder.VERSION", "228");
e("rows", rows);
e("threw", failed);
// measuring.md's three samples: before any Java.type, after all of them, after the sweep.
// Nothing here names ij.io.Opener, so all three are expected to agree at 0.
e("ijPrefs.beforeTypes", PREFS_BEFORE_TYPES);
e("ijPrefs.afterTypes", PREFS_AFTER_TYPES);
e("ijPrefs.beforeSweep", PREFS_BEFORE_SWEEP);
e("ijPrefs.afterSweep", PREFS_AFTER_SWEEP);
// The four statics Roi's constructor reads onto every ROI it makes. A machine whose
// preferences moved these would produce a different table, and this is where it says so.
e("Roi.defaultStrokeWidth", Roi.getDefaultStrokeWidth());
e("Roi.defaultFillColor", rgb(Roi.getDefaultFillColor()));
e("Roi.defaultGroup", Roi.getDefaultGroup());
e("Roi.color", rgb(Roi.getColor()));
e("WHAT AGREED WITH THIS TABLE",
  "docs/wayfinder/tiff-writer-reference.tsv's two group=gap rows carry the rect1x1 blob "
  + "inside a TIFF, measured at #89 through FileSaver rather than through RoiEncoder; "
  + "tools/roi_encoder_survey.py --compare checks this table against them");
env.close();

print("wrote " + rows + " rows (" + failed + " threw) to " + OUT);
