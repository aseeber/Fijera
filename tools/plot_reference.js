// What ij1's own ij.gui.Plot draws for a default line plot, measured by ij1 itself with no
// Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/plot_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/plot_reference.js
//   .venv/Scripts/python.exe tools/plot_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs. **Neither lock, and this one is the census's first instrument to drive
// a plugin's row end to end and still take neither.** The `cell` group calls
// `IJ.run(imp, "Plot Profile", "")`, which reaches `WindowManager` by name — the grep
// `docs/agents/measuring.md` §3 prescribes — and `Interpreter.batchMode` is what makes that
// safe: `Plot.show:1641` tests it and takes `setTempCurrentImage` instead of
// `new PlotWindow`, so no frame is ever constructed. The mechanical test is a sufficient
// condition for needing the lock and not a necessary one; `docs/wayfinder/fiji-locks.md` §3
// is the entry, and `prefs.loaded`/`prefs.after` in the env table are the witness.
//
// Writes `docs/wayfinder/plot-reference.tsv` and `docs/wayfinder/plot-env.tsv`.
// Findings in `docs/wayfinder/plot-rows.md`
// ([#570](https://github.com/aseeber/PyFiji/issues/570)).
//
// WHY A WHOLE-PLOT REFERENCE AND NOT ONLY THE COMMITTED CELL
// ==========================================================
// `command-effects.tsv:357` grades one plot on two specimens, and both of them are the same
// shape: sixteen points, a positive range, an integer axis, no ticks. A port that got
// `enlargeRange`'s interior test backwards, or `niceNumber`'s epsilon, or `getDigits`'
// resolution term, reproduces those two digests and is wrong on the next plot any row
// makes. The cases below are chosen for the branches the cell cannot reach: a flat series
// (ALWAYS_ENLARGE), a series whose extreme is its last sample (no enlarge at all), a series
// straddling zero (USUALLY_ENLARGE's no-crossing snap), a fractional range (digits > 0) and
// a hundred-point ramp (a second grid spacing).
//
// AND THE FAMILY GROUP IS THE ONE THAT WAS NOT OBVIOUS
// ====================================================
// `Plot.java:189` asks `FontUtil.getFont("Arial", ...)` where every other class this port
// draws text for asks for the logical `SansSerif`. ADR 0003 says the two resolve to the same
// face, and they do for the *glyphs*; they do not for `FontMetrics`, because a logical
// family's ascent and descent are the maximum over its alphabetic, dingbat and symbol slots.
// The `family` group measures both spellings through `getStringBounds`, `getStringWidth` and
// `FontMetrics` so that the equality and the inequality are both on the record.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS
// array is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Plot = Java.type("ij.gui.Plot");
var PlotWindow = Java.type("ij.gui.PlotWindow");
var ProfilePlot = Java.type("ij.gui.ProfilePlot");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var Roi = Java.type("ij.gui.Roi");
var Font = Java.type("java.awt.Font");
var FontUtil = Java.type("ij.util.FontUtil");
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");
var MessageDigest = Java.type("java.security.MessageDigest");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var FA = Java.type("float[]");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/plot-reference.tsv";
var ENV = REPO + "/docs/wayfinder/plot-env.tsv";

function step(msg) { System.out.println("[plot] " + msg); }

// #89's rule: a reference that touched a preference without saying so would be measuring
// this desktop rather than ij1.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeyCount() {
    var t = IJPREFS_FIELD.get(null);
    if (t === null) { return 0; }
    var n = 0, e = t.keys();
    while (e.hasMoreElements()) { e.nextElement(); n++; }
    return n;
}
var PREF_KEYS_BEFORE = prefKeyCount();

var rows = [];
function row(group, kase, field, value) {
    rows.push([group, kase, field, value].join("\t"));
}

function hex8(dg) {
    var s = "";
    for (var i = 0; i < 4; i++) {
        var v = dg[i] & 255;
        s += (v < 16 ? "0" : "") + java.lang.Integer.toHexString(v);
    }
    return s;
}
function digestOf(ip) {
    var md = MessageDigest.getInstance("SHA-256");
    var px = ip.getPixels();
    var cn = String(px.getClass().getName());
    if (cn === "[B") {
        md.update(px);
    } else {
        var ByteBuffer = Java.type("java.nio.ByteBuffer");
        var bb = ByteBuffer.allocate(px.length * 4);
        bb.asIntBuffer().put(px);
        md.update(bb.array());
    }
    return hex8(md.digest());
}

// ---------------------------------------------------------------- the data
// Each case is a y series; x is the index, which is what `Plot(title,x,y,xv,yv)` gets from
// `ProfilePlot.getPlot:123-127` on an uncalibrated image.
var SERIES = {};
SERIES["profileA"] = [159.5, 163.5, 167.5, 171.5, 175.5, 179.5, 183.5, 187.5, 191.5,
                      195.5, 199.5, 187.5, 191.5, 179.5, 183.5, 171.5];
SERIES["profileB"] = [61673.5, 61678.5, 61683.5, 61688.5, 61693.5, 61698.5, 61703.5,
                      61708.5, 61713.5, 61718.5, 61723.5, 61728.5, 61733.5, 61738.5,
                      61743.5, 61748.5];
SERIES["flat"] = [7, 7, 7, 7, 7, 7, 7, 7];
SERIES["endmax"] = [1, 2, 3, 4, 5, 6, 7, 8];
SERIES["zerocross"] = [-4.5, -2.0, 0.5, 3.0, 1.5, -1.0, -3.5, 2.5, 0.0, -2.5];
SERIES["fractional"] = [0.012, 0.0145, 0.0171, 0.0166, 0.0132, 0.0119, 0.0151, 0.0177];
SERIES["ramp100"] = [];
for (var ri = 0; ri < 100; ri++) { SERIES["ramp100"].push(Math.sin(ri / 9.0) * 250 + 300); }
var SERIES_NAMES = ["profileA", "profileB", "flat", "endmax", "zerocross", "fractional",
                    "ramp100"];

// The sizes `src/pyfiji/ij1/glyph_pixels.txt` carries. A size outside them is a refusal in
// the port rather than a wrong glyph, so grading one would grade the refusal.
var SIZES = [9, 12, 14, 15, 18];
var LABELS = [["Distance (pixels)", "Gray Value"], ["", ""], ["x", "mean"]];

var threw = 0;

function measureOne(kase, series, size, noTicks, noGrid, xLab, yLab) {
    PlotWindow.noTicks = noTicks;
    PlotWindow.noGridLines = noGrid;
    PlotWindow.setDefaultFontSize(size);
    var y = new FA(series.length), x = new FA(series.length);
    for (var i = 0; i < series.length; i++) { x[i] = i * 1.0; y[i] = series[i]; }
    var p = new Plot("Plot of s", xLab, yLab, x, y);
    var ip;
    try {
        ip = p.getProcessor();
    } catch (e) {
        row("plot", kase, "outcome", "THREW " + e);
        threw++;
        return;
    }
    var lim = p.getLimits();
    var fr = p.getDrawingFrame();
    row("plot", kase, "outcome", "OK");
    row("plot", kase, "width", ip.getWidth());
    row("plot", kase, "height", ip.getHeight());
    row("plot", kase, "type", ip.getClass().getSimpleName());
    row("plot", kase, "xmin", lim[0]);
    row("plot", kase, "xmax", lim[1]);
    row("plot", kase, "ymin", lim[2]);
    row("plot", kase, "ymax", lim[3]);
    row("plot", kase, "frame.x", fr.x);
    row("plot", kase, "frame.y", fr.y);
    row("plot", kase, "frame.w", fr.width);
    row("plot", kase, "frame.h", fr.height);
    row("plot", kase, "pixels", digestOf(ip));
}

var nCases = 0;
for (var si = 0; si < SERIES_NAMES.length; si++) {
    var name = SERIES_NAMES[si];
    for (var zi = 0; zi < SIZES.length; zi++) {
        for (var ti = 0; ti < 2; ti++) {
            for (var gi = 0; gi < 2; gi++) {
                for (var li = 0; li < LABELS.length; li++) {
                    // The full product is 7*5*2*2*3 = 420 plots; thin it to the diagonal
                    // except at the default size, where every combination is kept because
                    // that is the size every committed cell draws at.
                    if (SIZES[zi] !== 14 && (li !== 0 || ti !== 1 || gi !== 0)) { continue; }
                    var kase = name + "|s" + SIZES[zi] + "|t" + ti + "|g" + gi + "|l" + li;
                    measureOne(kase, SERIES[name], SIZES[zi], ti === 1, gi === 1,
                               LABELS[li][0], LABELS[li][1]);
                    nCases++;
                }
            }
        }
    }
    step(name + " done");
}
PlotWindow.noTicks = false;
PlotWindow.noGridLines = false;
PlotWindow.setDefaultFontSize(14);

// ------------------------------------------------- the two font spellings
// `getStringBounds` is a Rectangle and all four numbers are recorded, because #570 is the
// ticket that found two of them had been thrown away.
var FAMILIES = ["Arial", "SansSerif", "Dialog"];
var STRINGS = ["0169", "Distance (pixels)", "Gray Value", "160", "200", "0", "15",
               "-4.5", "0.015", "61700", "mean", "x"];
for (var fi = 0; fi < FAMILIES.length; fi++) {
    for (var zi2 = 0; zi2 < SIZES.length; zi2++) {
        var ip2 = new ByteProcessor(8, 8);
        var f = FontUtil.getFont(FAMILIES[fi], Font.PLAIN, SIZES[zi2]);
        ip2.setFont(f);
        ip2.setAntialiasedText(true);
        var fm = ip2.getFontMetrics();
        var key = FAMILIES[fi] + "|s" + SIZES[zi2];
        row("family", key, "resolved", f.getFamily());
        row("family", key, "fm.ascent", fm.getAscent());
        row("family", key, "fm.descent", fm.getDescent());
        row("family", key, "fm.height", fm.getHeight());
        for (var ki = 0; ki < STRINGS.length; ki++) {
            var r = ip2.getStringBounds(STRINGS[ki]);
            row("bounds", key + "|" + ki, "text", STRINGS[ki]);
            row("bounds", key + "|" + ki, "x", r.x);
            row("bounds", key + "|" + ki, "y", r.y);
            row("bounds", key + "|" + ki, "w", r.width);
            row("bounds", key + "|" + ki, "h", r.height);
            row("bounds", key + "|" + ki, "stringWidth", ip2.getStringWidth(STRINGS[ki]));
        }
    }
}
step("family done");

// -------------------------------------------------------- ProfilePlot itself
// A small 8-bit stack built from an arithmetic recipe, so the port can rebuild the same
// pixels without a file. `command_effects.js:1922-1941`'s specimen A, shrunk.
function buildSource(w, h) {
    var st = new ImageStack(w, h);
    var ip = new ByteProcessor(w, h);
    for (var y = 0; y < h; y++) {
        for (var x = 0; x < w; x++) { ip.set(x, y, (x * 4 + y * 7 + 11) % 256); }
    }
    st.addSlice("", ip);
    return new ImagePlus("s.tif", st);
}
var PROFILE_RECTS = [[0, 0, 8, 8], [3, 5, 12, 4], [10, 10, 1, 9], [0, 0, 24, 24]];
for (var pi = 0; pi < PROFILE_RECTS.length; pi++) {
    var rc = PROFILE_RECTS[pi];
    for (var vi = 0; vi < 2; vi++) {
        var src = buildSource(24, 24);
        src.setRoi(new Roi(rc[0], rc[1], rc[2], rc[3]));
        var pp = new ProfilePlot(src, vi === 1);
        var prof = pp.getProfile();
        var k = "r" + pi + "|v" + vi;
        row("profile", k, "rect", rc.join(","));
        row("profile", k, "n", prof.length);
        var sb = "";
        for (var qi = 0; qi < prof.length; qi++) { sb += (qi ? "," : "") + prof[qi]; }
        row("profile", k, "values", sb);
        row("profile", k, "min", pp.getMin());
        row("profile", k, "max", pp.getMax());
        row("profile", k, "shortTitle", pp.getPlot() === null ? "-" : "Plot of s");
        row("profile", k, "xInc", src.getCalibration().pixelWidth);
        row("profile", k, "units", src.getCalibration().getUnits());
        row("profile", k, "valueUnit", src.getCalibration().getValueUnit());
    }
}
step("profile done");

// ------------------------------------------- the committed cell, both ways
// ADR 0014's two specimens, rebuilt from `command_effects.js:1922-1955`'s arithmetic, and
// `Analyze > Plot Profile` driven end to end through `IJ.run` with `PlotWindow.noTicks` at
// its declared value and at the value `Edit > Options > Plots...` leaves behind.
//
// **The batch flag is what keeps this instrument out of both locks.** `Plot.show:1641` tests
// `Interpreter.isBatchMode()` and takes `setTempCurrentImage` instead of `new PlotWindow`, so
// nothing is constructed on the screen and `WindowManager` answers out of the batch table.
// Without it this group would open two real frames; `docs/wayfinder/fiji-locks.md` §3's
// `neither` entry for this file is that sentence.
var ImageStack2 = ImageStack;
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var WindowManager = Java.type("ij.WindowManager");
var Interpreter = Java.type("ij.macro.Interpreter");
var ByteBuffer = Java.type("java.nio.ByteBuffer");

function bytesOf(px) {
    var cn = String(px.getClass().getName());
    if (cn === "[B") { return px; }
    var bb;
    if (cn === "[S") { bb = ByteBuffer.allocate(px.length * 2); bb.asShortBuffer().put(px); return bb.array(); }
    if (cn === "[I") { bb = ByteBuffer.allocate(px.length * 4); bb.asIntBuffer().put(px); return bb.array(); }
    if (cn === "[F") { bb = ByteBuffer.allocate(px.length * 4); bb.asFloatBuffer().put(px); return bb.array(); }
    return null;
}
function stackDigest(imp) {
    var st = imp.getStack();
    var md = MessageDigest.getInstance("SHA-256");
    for (var i = 1; i <= st.getSize(); i++) { md.update(bytesOf(st.getPixels(i))); }
    return hex8(md.digest());
}
function buildSpecimen(which) {
    var w = which === "a" ? 64 : 96, h = 64, n = which === "a" ? 17 : 16;
    var st = new ImageStack2(w, h);
    for (var z = 1; z <= n; z++) {
        var ip = which === "a" ? new ByteProcessor(w, h) : new ShortProcessor(w, h);
        for (var y = 0; y < h; y++) {
            for (var x = 0; x < w; x++) {
                if (which === "a") {
                    ip.set(x, y, (x * 4 + y * 7 + z * 11) % 256);
                } else {
                    ip.set(x, y, (z === 1) ? 61000 + ((x * 5 + y * 13) % 2000)
                                           : 60000 + ((x * 5 + y * 13 + z * 29) % 5536));
                }
            }
        }
        if (which === "a" && z === 1) {
            ip.set(0, 0, 0); ip.set(1, 0, 255); ip.set(2, 0, 127); ip.set(3, 0, 128);
        }
        if (which === "b" && z === 2) { ip.set(0, 0, 65535); ip.set(1, 0, 60000); }
        st.addSlice("", ip);
    }
    var imp = new ImagePlus("s.tif", st);
    if (which === "b") { imp.setDisplayRange(60000, 65535); }
    var p = imp.getProcessor();                       // command_effects.js:2224-2225
    p.set(0, 1, (p.get(0, 1) + 1) % (which === "a" ? 256 : 65536));
    imp.setRoi(new Roi(32, 32, 16, 16));              // :2218
    return imp;
}

Interpreter.batchMode = true;
var SPECIMENS = ["a", "b"];
for (var ci = 0; ci < SPECIMENS.length; ci++) {
    for (var ti2 = 0; ti2 < 2; ti2++) {
        PlotWindow.noTicks = (ti2 === 1);
        PlotWindow.interpolate = (ti2 !== 1);
        var src2 = buildSpecimen(SPECIMENS[ci]);
        var k2 = SPECIMENS[ci] + "|noTicks" + (ti2 === 1 ? "1" : "0");
        row("cell", k2, "source", stackDigest(src2));
        WindowManager.setTempCurrentImage(src2);
        IJ.run(src2, "Plot Profile", "");
        var made = Interpreter.getLastBatchModeImage();
        row("cell", k2, "title", made.getTitle());
        row("cell", k2, "width", made.getWidth());
        row("cell", k2, "height", made.getHeight());
        row("cell", k2, "bitDepth", made.getBitDepth());
        row("cell", k2, "pixels", stackDigest(made));
        var cal2 = made.getCalibration();
        row("cell", k2, "pixelWidth", cal2.pixelWidth);
        row("cell", k2, "pixelHeight", cal2.pixelHeight);
        // `setProperty` writes the `Properties` object and `getProp` reads the
        // *string* properties map, which is a different store in ij1.
        row("cell", k2, "label", "" + made.getProperty("Label"));
        WindowManager.setTempCurrentImage(null);
    }
}
PlotWindow.noTicks = false;
PlotWindow.interpolate = true;
Interpreter.batchMode = false;
step("cell done");

var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write("# ij.gui.Plot and ij.gui.ProfilePlot, measured. Written by tools/plot_reference.js;\n");
w0.write("# checked by tools/plot_survey.py --compare. Findings in\n");
w0.write("# docs/wayfinder/plot-rows.md (#570).\n");
w0.write("#\n");
w0.write("# `plot` is one case per (series, font size, noTicks, noGridLines, labels): the\n");
w0.write("# image size and type, the four limits, the drawing frame and a SHA-256 of the\n");
w0.write("# pixels, first four bytes. `family` and `bounds` are the two font spellings\n");
w0.write("# Plot.java:189 and every other class in this port use. `profile` is\n");
w0.write("# ProfilePlot's two area arms over four selections of one arithmetic image.\n");
w0.write("group\tcase\tfield\tvalue\n");
for (var wi = 0; wi < rows.length; wi++) {
    w0.write(rows[wi] + "\n");
    w0.flush();
}
w0.close();

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("cases.plot", nCases);
envRow("rows", rows.length);
envRow("rows.threw", threw);
envRow("sizes", SIZES.length);
envRow("series", SERIES_NAMES.length);
envRow("families", FAMILIES.length);
envRow("strings", STRINGS.length);
envRow("plotWidth", PlotWindow.plotWidth);
envRow("plotHeight", PlotWindow.plotHeight);
envRow("defaultFontSize", PlotWindow.getDefaultFontSize());
envRow("guiScale", Prefs.getGuiScale());
envRow("useInvertingLut", Prefs.useInvertingLut);
envRow("prefs.loaded", PREF_KEYS_BEFORE > 0);
envRow("prefs.after", prefKeyCount());
envRow("ij.instance", IJ.getInstance() !== null);
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows (" + nCases + " plots, " + threw + " threw) to " + OUT);
System.exit(0);
