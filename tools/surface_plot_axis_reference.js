// ij1 1.54p reference for the arm of Analyze > Surface Plot... that DRAWS TEXT, under jjs
// with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/glyph_pixels_survey.py --measure-axis
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/surface_plot_axis_reference.js
//   .venv/Scripts/python.exe tools/glyph_pixels_survey.py --check
//
// The middle line is what `--measure-axis` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs. Neither lock: a bare JVM with one jar on the classpath.
//
// Writes `docs/wayfinder/surface-plot-axis.tsv`.
//
// WHY A SECOND REFERENCE FOR A ROW THAT ALREADY HAS A COMMITTED CELL
// =================================================================
// `command-effects.tsv:358` pins this row's pixels on **both** specimens, and
// `ij1/surface_plotter.py` has reproduced them since it landed. It does not grade the
// statements this ticket built: the reference arm drives the row with every checkbox clear,
// and `Draw Axis` is ticked in the shipped defaults (`SurfacePlotter.java:23`), so the cell
// is a measurement of the arm a **macro** takes and the row stops on the arm a **click**
// takes. That is #525's distinction, and it is the whole reason this file exists: building
// `drawString` makes four statements reachable that no committed cell has ever covered.
//
// THE INPUT IS BUILT ON BOTH SIDES AND NOT OPENED FROM A FILE, which is #87's rule and here
// it is load-bearing twice: a TIFF arrives carrying a display range, and this row's z-axis
// labels ARE that range on anything but an 8-bit image (`:281-287`); and `ij.io.Opener`'s
// static initialiser loads this machine's preferences (#89), which would put the team's
// `Prefs` into a measurement about glyphs.
//
// NO DIALOG IS OPENED. `run` goes through `showDialog` and `IJ.setupDialog`, and a
// `GenericDialog` driven from `jjs` opens a real modal window on somebody's screen, because
// `Macro.getOptions` gates on the thread's NAME (`measuring.md` §1). So the statics the
// dialog would have written are set directly and `makeSurfacePlot` is called the way `:84`
// calls it — which measures the same method the click reaches and skips the window. The
// three fields `run` sets before it (`:48`, `:61`) are set here in the same order.
var System = Java.type("java.lang.System");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ImagePlus = Java.type("ij.ImagePlus");
var Roi = Java.type("ij.gui.Roi");
var Calibration = Java.type("ij.measure.Calibration");
var SurfacePlotter = Java.type("ij.plugin.SurfacePlotter");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var OUT = System.getProperty("user.dir") + "/docs/wayfinder/surface-plot-axis.tsv";
function step(m) { System.out.println("[surface-axis] " + m); }

var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeys() {
    var t = IJPREFS_FIELD.get(null), out = {}, e = t.keys();
    while (e.hasMoreElements()) out["" + e.nextElement()] = true;
    return out;
}
var PREF_BEFORE = prefKeys();

// THE SPECIMEN, written as a recipe both languages run rather than as a file.
// A ramp plus two blobs: the ramp gives the resize something to interpolate and the blobs
// give the profile a shape, so a defect in the plot is not hidden by a flat field.
function specimen(w, h) {
    var ip = new ByteProcessor(w, h);
    var px = ip.getPixels();
    for (var y = 0; y < h; y++) {
        for (var x = 0; x < w; x++) {
            var v = ((x * 3 + y * 2) % 256);
            var dx = x - w / 3, dy = y - h / 2;
            if (dx * dx + dy * dy < 80) v = 250;
            dx = x - 2 * w / 3; dy = y - h / 3;
            if (dx * dx + dy * dy < 40) v = 10;
            px[y * w + x] = (v & 0xff) << 24 >> 24;   // Java's byte, sign and all
        }
    }
    return ip;
}

function sha(ip) {
    var md = MessageDigest.getInstance("SHA-256");
    var px = ip.getPixels();
    for (var i = 0; i < px.length; i++) {
        var v = px[i] | 0;
        md.update((v >> 24) & 0xff); md.update((v >> 16) & 0xff);
        md.update((v >> 8) & 0xff); md.update(v & 0xff);
    }
    var d = md.digest(), s = "";
    for (var j = 0; j < 4; j++) {
        var b = d[j] & 0xff;
        s += (b < 16 ? "0" : "") + java.lang.Integer.toHexString(b);
    }
    return s;
}

var FIELDS = {};
function field(name) {
    if (FIELDS[name] === undefined) {
        var f = SurfacePlotter.class.getDeclaredField(name);
        f.setAccessible(true);
        FIELDS[name] = f;
    }
    return FIELDS[name];
}

// (label, width, height, roi or null, calibration unit or null, pixelWidth, pixelHeight,
//  showAxis, showWireframe, showGrayscale, whiteBackground, blackFill, smooth, oneToOne)
var CASES = [
    ["axis-plain",      64, 64, null,              null,    1.0,  1.0,  true,  false, true,  false, false, true,  false],
    ["axis-roi",        64, 64, [8, 8, 40, 32],    null,    1.0,  1.0,  true,  false, true,  false, false, true,  false],
    ["axis-cal-um",     64, 64, null,              "um",    0.25, 0.25, true,  false, true,  false, false, true,  false],
    ["axis-cal-mixed",  48, 72, null,              "mm",    0.5,  2.0,  true,  false, true,  false, false, true,  false],
    ["axis-nosmooth",   64, 64, null,              null,    1.0,  1.0,  true,  false, true,  false, false, false, false],
    ["axis-wire",       64, 64, null,              null,    1.0,  1.0,  true,  true,  false, false, false, true,  false],
    ["axis-onetoone",   40, 40, null,              null,    1.0,  1.0,  true,  false, true,  false, false, true,  true],
    ["axis-white",      64, 64, null,              null,    1.0,  1.0,  true,  false, true,  true,  false, true,  false],
    ["noaxis-control",  64, 64, null,              null,    1.0,  1.0,  false, false, true,  false, false, true,  false]
];

var rows = [], threw = 0;
for (var c = 0; c < CASES.length; c++) {
    var k = CASES[c];
    var name = k[0], w = k[1], h = k[2], roi = k[3], unit = k[4];
    try {
        var ip = specimen(w, h);
        var imp = new ImagePlus(name, ip);
        if (unit !== null) {
            var cal = new Calibration(imp);
            cal.setUnit(unit);
            cal.pixelWidth = k[5];
            cal.pixelHeight = k[6];
            imp.setCalibration(cal);
        }
        if (roi !== null) imp.setRoi(new Roi(roi[0] | 0, roi[1] | 0, roi[2] | 0, roi[3] | 0));

        field("showAxis").setBoolean(null, k[7]);
        field("showWireframe").setBoolean(null, k[8]);
        field("showGrayscale").setBoolean(null, k[9]);
        field("whiteBackground").setBoolean(null, k[10]);
        field("blackFill").setBoolean(null, k[11]);
        field("smooth").setBoolean(null, k[12]);
        field("oneToOne").setBoolean(null, k[13]);
        field("firstTime").setBoolean(null, false);
        field("plotWidth").setInt(null, 350);
        field("polygonMultiplier").setInt(null, 100);

        var sp = new SurfacePlotter();
        field("img").set(sp, imp);                                  // `run:43`
        field("invertedLut").setBoolean(sp, imp.getProcessor().isInvertedLut());   // `:48`
        field("lut").set(sp, imp.createLut());                      // `:61`
        var plot = sp.makeSurfacePlot(imp.getProcessor());          // `:84`

        rows.push([name, w, h,
                   roi === null ? "-" : roi.join(","),
                   unit === null ? "-" : unit, k[5], k[6],
                   k[7], k[8], k[9], k[10], k[11], k[12], k[13],
                   plot.getWidth(), plot.getHeight(), plot.getBitDepth(),
                   sha(plot)].join("\t"));
        step(name + " " + plot.getWidth() + "x" + plot.getHeight());
    } catch (e) {
        threw++;
        rows.push([name, w, h, "-", "-", k[5], k[6], k[7], k[8], k[9], k[10], k[11],
                   k[12], k[13], "", "", "", "THREW " + e].join("\t"));
        step(name + " THREW " + e);
    }
}

var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write("# ij1 1.54p, ij.plugin.SurfacePlotter.makeSurfacePlot, measured under jjs with no\n");
w0.write("# Fiji running. Written by tools/surface_plot_axis_reference.js; checked by\n");
w0.write("# tools/glyph_pixels_survey.py --check.\n");
w0.write("#\n");
w0.write("# The arm command-effects.tsv:358 does NOT cover. That cell drives the row with\n");
w0.write("# every checkbox clear; Draw Axis is ticked in the shipped defaults\n");
w0.write("# (SurfacePlotter.java:23), so the committed cell measures the arm a macro takes\n");
w0.write("# and a CLICK takes this one. Four statements -- :303, :306, :313, :319 -- put\n");
w0.write("# text on the plot, and no committed pixel in this repository had ever seen them.\n");
w0.write("#\n");
w0.write("# The specimen is a recipe and not a file (#87): a (3x + 2y) mod 256 ramp with a\n");
w0.write("# bright disc of radius^2 < 80 at (w/3, h/2) and a dark one of radius^2 < 40 at\n");
w0.write("# (2w/3, h/3). tests/test_surface_plotter.py builds the same recipe.\n");
w0.write("#\n");
w0.write("# px is the first 4 bytes of the SHA-256 of the plot's pixels, each as a 4-byte\n");
w0.write("# big-endian SIGNED int -- Java's own byte, sign and all.\n");
w0.write("# noaxis-control is the row that must NOT move: it takes the arm the committed\n");
w0.write("# cell already grades, so a change that breaks it has broken something older.\n");
w0.write("case\tw\th\troi\tunit\tpixelWidth\tpixelHeight\tshowAxis\twireframe\tgrayscale"
         + "\twhiteBackground\tblackFill\tsmooth\toneToOne\tplotW\tplotH\tbitDepth\tpx\n");
for (var r = 0; r < rows.length; r++) { w0.write(rows[r] + "\n"); w0.flush(); }

var after = prefKeys(), foreign = [];
for (var pk in after) if (!PREF_BEFORE[pk]) foreign.push(pk);
w0.write("# prefs.keysBefore=" + Object.keys(PREF_BEFORE).length
         + " prefs.keysAfter=" + Object.keys(after).length
         + " prefs.arrived=" + (foreign.length === 0 ? "-" : foreign.join(","))
         + " ij.instance=" + (IJ.getInstance() !== null) + " threw=" + threw + "\n");
w0.close();

step("wrote " + rows.length + " rows, threw " + threw);
System.exit(0);
