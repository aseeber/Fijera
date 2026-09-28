// What ij1 makes of `Analyze > Tools > Analyze Line Graph`, measured by ij1 itself with no
// Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/line_graph_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/line_graph_reference.js
//   .venv/Scripts/python.exe tools/line_graph_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. No Fiji, no window, no file: this is the *neither* bucket.
//
// Writes `docs/wayfinder/line-graph-reference.tsv` and `-env.tsv`, which
// `tools/line_graph_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/line-graph-rows.md`
// ([#429](https://github.com/aseeber/PyFiji/issues/429)).
//
// THE CLASS HAS ONE DOOR AND IT IS THE ROW'S OWN
// ==============================================
// `LineGraphAnalyzer.run(ip)` is one statement — `analyze(imp)` (`:31`) — and `analyze` is
// `public`, so unlike every other plot row in this tree the oracle drives the row itself
// rather than a seam above it. `tools/z_axis_profiler_reference.js` could take `getPlot()`
// because ij1 had split the arithmetic out; here there is no split. The whole of `:37-181`
// runs, `plot.show()` included.
//
// NOTHING PUTS A WINDOW ON THIS DESKTOP, AND TWO GUARDS SAY SO RATHER THAN HOPE IT
// ===============================================================================
// `Plot.show()` (`Plot.java:1635-1664`) has a no-window arm at `:1641`:
//
//     if ((IJ.macroRunning() && IJ.getInstance()==null) || Interpreter.isBatchMode()) {
//
// and `IJ.macroRunning()` (`IJ.java:434-436`) returns a **private static field** that only
// `IJ.run`, `IJ.open` and `IJ.newImage` write. A `Macro.setOptions` on a renamed thread —
// the fork every other reference in this tree uses — does **not** move it, so this oracle
// sets the field itself by reflection and records the fact in the env table. With it set,
// `show()` builds the plot's `ImagePlus`, parks it in `WindowManager.setTempCurrentImage`
// and returns null: no `PlotWindow`, no `java.awt.Frame`.
//
// The second guard is `java.awt.headless`, set before any AWT class loads. It is not how the
// arm is taken — the reflection above is — it is what happens if that reading is ever wrong:
// a headless JVM throws `HeadlessException` out of `new PlotWindow(...)` instead of opening a
// window on somebody's desktop. `docs/agents/measuring.md` says a hazard you have written
// down is not a hazard you have prevented, and this is the half that prevents it.
//
// **Headless cannot move a graded number.** Every cell below is read out of the `PlotObject`s
// `analyze` hands `addPoints` at `:177`, and those are computed by `:37-178`, which reaches no
// AWT class at all. The rendering `getImagePlus()` does after them is not read here.
//
// WHAT IS MEASURED
// ================
// Two row shapes, keyed by the `series` column:
//
//   `*`   one summary row per case: the outcome, how many curves the tracer found, and the
//         plot's title and two axis labels (`:162-164`).
//   `x`, `y1`, `y2`, ...
//         one row per array `addPoints` was handed, in the order it was handed them —
//         `x` is the shared, truncated x array (`:165-167`) and `yN` is a curve, labelled
//         by ij1 at `:177` so `y1` is the curve with the most points.
//
// Values are graded as **raw IEEE-754 bits**, 8 hex digits, because `Float.toString` and
// `numpy.float32.__repr__` are two shortest-repr algorithms and a disagreement between them
// would read as a disagreement about the curve. `md5` is over every element of the array as
// big-endian 4-byte floats, so a cell nobody eyeballs still cannot drift.
//
// THE PREFERENCES ARE NOT LOADED, AND ON THIS ROW THAT DECIDES A CELL
// ==================================================================
// #89's rule in #426's sharper form — the witness is the key **set**, because a class's own
// static initialiser can write keys having read nothing. It is not hygiene here:
// `:173` is `cal.getY(yArray[j], height)`, and `Calibration.getY(double,int)`
// (`Calibration.java:217-226`) branches on
// `(Analyzer.getMeasurements()&Measurements.INVERT_Y)!=0`, which is
// `Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)`. A run that had loaded this machine's
// `IJ_Prefs.txt` would have measured the team's *Set Measurements* dialog instead of ij1's
// default, and every calibrated specimen's y column would be upside down with nothing saying
// so. `analyzer.measurements` in the env table is what says it did not.
//
// NASHORN, ES5.1 — no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
// is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
System.setProperty("java.awt.headless", "true");

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var WindowManager = Java.type("ij.WindowManager");
var Prefs = Java.type("ij.Prefs");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Roi = Java.type("ij.gui.Roi");
var Plot = Java.type("ij.gui.Plot");
var Calibration = Java.type("ij.measure.Calibration");
var LineGraphAnalyzer = Java.type("ij.plugin.filter.LineGraphAnalyzer");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var GraphicsEnvironment = Java.type("java.awt.GraphicsEnvironment");
var Frame = Java.type("java.awt.Frame");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var MessageDigest = Java.type("java.security.MessageDigest");
var Float = Java.type("java.lang.Float");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var ByteArray = Java.type("byte[]");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/line-graph-reference.tsv";
var ENV = REPO + "/docs/wayfinder/line-graph-env.tsv";

function step(msg) { System.out.println("[lga] " + msg); }

// `IJ.macroRunning` is private static and nothing but IJ.run/open/newImage writes it.
var macroField = IJ.class.getDeclaredField("macroRunning");
macroField.setAccessible(true);
macroField.setBoolean(null, true);

// The preference table, before anything has run. `Prefs.ijPrefs` is a private static
// `Properties`; an empty key set is the witness that ij1's defaults are what got measured.
var prefsField = Prefs.class.getDeclaredField("ijPrefs");
prefsField.setAccessible(true);
function prefKeys() {
  var p = prefsField.get(null);
  return p == null ? 0 : p.size();
}
var PREF_KEYS_BEFORE = prefKeys();

// -------------------------------------------------------------------- the specimens
//
// Each is a flat drawing recipe, mirrored statement for statement by
// `line_graph_survey.build`. `strokes` are `[x0, y0, x1, y1, thick, value]` and are painted
// column by column with `floor(t + 0.5)`, so neither side has to agree with a line-drawing
// routine — only with integer arithmetic.
//
//   bits   8, 16, 32 or 24 (RGB)
//   bg     the background value the whole plane is filled with
//   lut    "invert" to hand the ByteProcessor an inverting IndexColorModel
//   thr    [lo, hi] for `ip.setThreshold`, or null
//   roi    [x, y, w, h] for `imp.setRoi`, or null
//   cal    [pixelWidth, pixelHeight, unit] (+ ["fn", a, b, valueUnit]), or null
var SPECIMENS = [
  {name: "single",  bits: 8,  w: 40, h: 30, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 3, 39, 22, 2, 0]]},
  {name: "cross",   bits: 8,  w: 60, h: 40, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 5, 59, 34, 2, 0], [0, 34, 59, 5, 2, 0]]},
  {name: "parallel", bits: 8, w: 60, h: 40, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 5, 59, 20, 2, 0], [0, 18, 59, 33, 2, 0]]},
  {name: "dashed",  bits: 8,  w: 50, h: 30, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 4, 4, 6, 2, 0], [8, 8, 12, 10, 2, 0], [16, 12, 20, 14, 2, 0],
             [24, 16, 28, 18, 2, 0], [32, 20, 36, 22, 2, 0], [40, 24, 44, 26, 2, 0]]},
  {name: "bigap",   bits: 8,  w: 50, h: 30, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 4, 17, 12, 2, 0], [32, 20, 49, 27, 2, 0]]},
  {name: "jump",    bits: 8,  w: 50, h: 30, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 5, 24, 9, 2, 0], [25, 26, 49, 29, 2, 0]]},
  {name: "hop",     bits: 8,  w: 50, h: 30, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 6, 24, 6, 2, 0], [25, 14, 49, 14, 2, 0]]},
  {name: "band",    bits: 8,  w: 40, h: 30, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 4, 39, 16, 7, 0]]},
  {name: "edge",    bits: 8,  w: 40, h: 30, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 10, 39, 34, 2, 0]]},
  {name: "noise",   bits: 8,  w: 50, h: 30, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 6, 49, 20, 2, 0], [7, 25, 7, 25, 1, 0], [19, 2, 19, 2, 1, 0],
             [31, 27, 31, 27, 1, 0], [43, 3, 43, 3, 1, 0]]},
  {name: "empty",   bits: 8,  w: 30, h: 20, bg: 255, lut: null, thr: null, roi: null, cal: null,
   strokes: []},
  {name: "short16", bits: 16, w: 50, h: 30, bg: 4000, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 4, 49, 25, 2, 100]]},
  {name: "float32", bits: 32, w: 50, h: 30, bg: 12.5, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 6, 49, 22, 2, -3.25]]},
  {name: "rgb",     bits: 24, w: 50, h: 30, bg: 16777215, lut: null, thr: null, roi: null, cal: null,
   strokes: [[0, 5, 49, 24, 2, 1056816]]},
  {name: "invlut",  bits: 8,  w: 40, h: 30, bg: 0, lut: "invert", thr: null, roi: null, cal: null,
   strokes: [[0, 4, 39, 23, 2, 255]]},
  {name: "thresh",  bits: 8,  w: 50, h: 30, bg: 255, lut: null, thr: [100, 200], roi: null, cal: null,
   strokes: [[0, 4, 49, 12, 2, 40], [0, 26, 49, 18, 2, 150]]},
  {name: "roi",     bits: 8,  w: 60, h: 40, bg: 255, lut: null, thr: null, roi: [10, 5, 30, 25], cal: null,
   strokes: [[0, 8, 59, 30, 2, 0], [0, 30, 59, 8, 2, 0]]},
  {name: "cal",     bits: 8,  w: 60, h: 40, bg: 255, lut: null, thr: null, roi: null,
   cal: [0.25, 0.5, "micron"],
   strokes: [[0, 6, 59, 31, 2, 0]]},
  {name: "caldense", bits: 8, w: 60, h: 40, bg: 255, lut: null, thr: null, roi: null,
   cal: [0.1, 0.3, "mm"],
   strokes: [[0, 6, 59, 31, 2, 0]]},
  {name: "calfun",  bits: 8,  w: 50, h: 30, bg: 255, lut: null, thr: null, roi: null,
   cal: [1.0, 1.0, "pixel", "fn", 10.0, 2.0, "counts"],
   strokes: [[0, 5, 49, 23, 2, 30]]}
];

function processorFor(spec) {
  var ip;
  var i;
  if (spec.bits == 8) {
    ip = new ByteProcessor(spec.w, spec.h);
  } else if (spec.bits == 16) {
    ip = new ShortProcessor(spec.w, spec.h);
  } else if (spec.bits == 32) {
    ip = new FloatProcessor(spec.w, spec.h);
  } else {
    ip = new ColorProcessor(spec.w, spec.h);
  }
  for (var y = 0; y < spec.h; y++)
    for (var x = 0; x < spec.w; x++)
      putValue(ip, spec.bits, x, y, spec.bg);
  for (i = 0; i < spec.strokes.length; i++)
    stroke(ip, spec.bits, spec.strokes[i]);
  if (spec.lut == "invert") {
    var reds = new ByteArray(256);
    for (i = 0; i < 256; i++) reds[i] = (255 - i) << 24 >> 24;
    ip.setColorModel(new IndexColorModel(8, 256, reds, reds, reds));
  }
  return ip;
}

function putValue(ip, bits, x, y, v) {
  if (bits == 32)
    ip.putPixelValue(x, y, v);
  else
    ip.putPixel(x, y, v);
}

function stroke(ip, bits, s) {
  var x0 = s[0], y0 = s[1], x1 = s[2], y1 = s[3], thick = s[4], value = s[5];
  for (var x = x0; x <= x1; x++) {
    var t = (x1 == x0) ? 0.0 : (x - x0) / (x1 - x0);
    var y = Math.floor(y0 + t * (y1 - y0) + 0.5);
    for (var k = 0; k < thick; k++) {
      var yy = y + k;
      if (yy >= 0 && yy < ip.getHeight())
        putValue(ip, bits, x, yy, value);
    }
  }
}

function imageFor(spec) {
  var ip = processorFor(spec);
  if (spec.thr != null)
    ip.setThreshold(spec.thr[0], spec.thr[1], ImageProcessor.NO_LUT_UPDATE);
  var imp = new ImagePlus(spec.name, ip);
  if (spec.cal != null) {
    var cal = imp.getCalibration();
    cal.pixelWidth = spec.cal[0];
    cal.pixelHeight = spec.cal[1];
    cal.setUnit(spec.cal[2]);
    if (spec.cal.length > 3)
      cal.setFunction(Calibration.STRAIGHT_LINE,
                      Java.to([spec.cal[4], spec.cal[5]], "double[]"), spec.cal[6]);
    imp.setCalibration(cal);
  }
  if (spec.roi != null)
    imp.setRoi(new Roi(spec.roi[0], spec.roi[1], spec.roi[2], spec.roi[3]));
  return imp;
}

// -------------------------------------------------------------------- reading the plot
var allPlotObjects = Plot.class.getDeclaredField("allPlotObjects");
allPlotObjects.setAccessible(true);

function fieldOf(obj, name) {
  var f = obj.getClass().getDeclaredField(name);
  f.setAccessible(true);
  return f.get(obj);
}

function bits(v) {
  var s = java.lang.Integer.toHexString(Float.floatToIntBits(v));
  while (s.length() < 8) s = "0" + s;
  return "" + s;
}

function md5Of(arr) {
  var buf = ByteBuffer.allocate(4 * arr.length).order(ByteOrder.BIG_ENDIAN);
  for (var i = 0; i < arr.length; i++) buf.putFloat(arr[i]);
  var d = MessageDigest.getInstance("MD5").digest(buf.array());
  var out = "";
  for (var j = 0; j < d.length; j++) {
    var h = java.lang.Integer.toHexString(d[j] & 255);
    out += (h.length() == 1 ? "0" : "") + h;
  }
  return out;
}

// The specimen's own pixels, digested the way `line_graph_survey.digest` digests the numpy
// array it builds from the same recipe. Both sides mirror a drawing rule rather than sharing
// a file, and this is what says the mirroring held — a stroke that landed one row down here
// would otherwise read as a disagreement about the tracer.
function pixelsDigest(ip, bits) {
  var px = ip.getPixels();
  var n = java.lang.reflect.Array.getLength(px);
  var width = bits == 8 ? 1 : (bits == 16 ? 2 : 4);
  var buf = ByteBuffer.allocate(n * width).order(ByteOrder.BIG_ENDIAN);
  for (var i = 0; i < n; i++) {
    if (bits == 8) buf.put(px[i]);
    else if (bits == 16) buf.putShort(px[i]);
    else if (bits == 32) buf.putFloat(px[i]);
    else buf.putInt(px[i]);
  }
  var d = MessageDigest.getInstance("MD5").digest(buf.array());
  var out = "";
  for (var j = 0; j < d.length; j++) {
    var h = java.lang.Integer.toHexString(d[j] & 255);
    out += (h.length() == 1 ? "0" : "") + h;
  }
  return out;
}

function nanCount(arr) {
  var n = 0;
  for (var i = 0; i < arr.length; i++) if (Float.isNaN(arr[i])) n++;
  return n;
}

// -------------------------------------------------------------------- the table
var COLUMNS = ["case", "series", "outcome", "ncurves", "title", "xlabel", "ylabel",
               "n", "nans", "first", "last", "md5", "note"];
var writer = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
writer.write(COLUMNS.join("\t"));
writer.newLine();

var rows = 0, rowsOk = 0, rowsNone = 0, rowsThrew = 0, seriesRows = 0;
var pixelDigests = [];

function emit(row) {
  var cells = [];
  for (var i = 0; i < COLUMNS.length; i++) {
    var v = row[COLUMNS[i]];
    cells.push(v === undefined || v === null ? "-" : "" + v);
  }
  writer.write(cells.join("\t"));
  writer.newLine();
  writer.flush();
  rows++;
}

function seriesRow(name, series, arr) {
  emit({"case": name, series: series,
        n: arr.length, nans: nanCount(arr),
        first: arr.length > 0 ? bits(arr[0]) : "-",
        last: arr.length > 0 ? bits(arr[arr.length - 1]) : "-",
        md5: md5Of(arr)});
  seriesRows++;
}

for (var si = 0; si < SPECIMENS.length; si++) {
  var spec = SPECIMENS[si];
  WindowManager.setTempCurrentImage(null);
  var outcome, note = "-";
  var imp = null;
  try {
    imp = imageFor(spec);
    pixelDigests.push([spec.name, pixelsDigest(imp.getProcessor(), spec.bits)]);
    new LineGraphAnalyzer().analyze(imp);
    outcome = WindowManager.getTempCurrentImage() == null ? "NONE" : "OK";
  } catch (e) {
    outcome = "THREW";
    note = ("" + e).replace(/\t/g, " ").replace(/\n/g, " ");
    rowsThrew++;
  }
  var plotImp = WindowManager.getTempCurrentImage();
  if (outcome != "OK") {
    if (outcome == "NONE") rowsNone++;
    emit({"case": spec.name, series: "*", outcome: outcome, ncurves: 0, note: note});
    continue;
  }
  rowsOk++;
  var plot = plotImp.getPlot();
  var objects = allPlotObjects.get(plot);
  var curves = [];
  for (var oi = 0; oi < objects.size(); oi++) {
    var po = objects.get(oi);
    if (fieldOf(po, "type") == 1)                       // PlotObject.XY_DATA
      curves.push(po);
  }
  var pp = fieldOf(plot, "pp");                         // Plot.java:164, PlotProperties
  emit({"case": spec.name, series: "*", outcome: "OK", ncurves: curves.length,
        title: plotImp.getTitle(),
        xlabel: fieldOf(fieldOf(pp, "xLabel"), "label"),
        ylabel: fieldOf(fieldOf(pp, "yLabel"), "label")});
  if (curves.length > 0)
    seriesRow(spec.name, "x", fieldOf(curves[0], "xValues"));
  for (var ci = 0; ci < curves.length; ci++)
    seriesRow(spec.name, "" + fieldOf(curves[ci], "label"), fieldOf(curves[ci], "yValues"));
}

writer.close();
WindowManager.setTempCurrentImage(null);

// -------------------------------------------------------------------- the env table
var envWriter = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
envWriter.write("key\tvalue");
envWriter.newLine();
function envRow(k, v) {
  envWriter.write(k + "\t" + v);
  envWriter.newLine();
}
function staticInt(name) {
  var f = LineGraphAnalyzer.class.getDeclaredField(name);
  f.setAccessible(true);
  return f.getInt(null);
}
envRow("jar", "ij-1.54p.jar");
envRow("instrument", "tools/line_graph_reference.js");
envRow("java.version", System.getProperty("java.version"));
envRow("headless", "" + GraphicsEnvironment.isHeadless());
envRow("ij.instance", "" + IJ.getInstance());
envRow("ij.macroRunning", "" + IJ.macroRunning());
envRow("frames.up", "" + Frame.getFrames().length);
envRow("windows.open", "" + WindowManager.getWindowCount());
envRow("prefs.keysBefore", "" + PREF_KEYS_BEFORE);
envRow("prefs.keysAfter", "" + prefKeys());
envRow("prefs.loaded", "" + (prefKeys() > 0));
envRow("prefs.written", "-");
envRow("analyzer.measurements", "" + Analyzer.getMeasurements());
envRow("max.extrapolate", "" + staticInt("MAX_EXTRAPOLATE"));
envRow("max.y.jump", "" + staticInt("MAX_Y_JUMP"));
envRow("unique.name", "" + WindowManager.getUniqueName("Line Graph"));
envRow("specimens", "" + SPECIMENS.length);
envRow("rows", "" + rows);
envRow("rows.ok", "" + rowsOk);
envRow("rows.none", "" + rowsNone);
envRow("rows.threw", "" + rowsThrew);
envRow("series", "" + seriesRows);
for (var pi = 0; pi < pixelDigests.length; pi++)
  envRow("pixels." + pixelDigests[pi][0], pixelDigests[pi][1]);
envWriter.close();

step(rows + " rows over " + SPECIMENS.length + " specimens, " + seriesRows + " of them series");
step(rowsOk + " OK, " + rowsNone + " with no plot, " + rowsThrew + " threw");
step("wrote " + OUT);
step("wrote " + ENV);
System.exit(0);
