// ij1 1.54p reference for ij.ImagePlus.flatten and the Java2D rasterisation underneath it,
// under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/flatten_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/flatten_reference.js
//   .venv/Scripts/python.exe tools/flatten_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses. **Neither lock**: no
// Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/flatten-reference.tsv and flatten-env.tsv, which
// tests/test_flatten.py reads back. Findings in docs/wayfinder/flatten-pixels.md
// ([#526](https://github.com/aseeber/PyFiji/issues/526)).
//
// THE QUESTION THIS TABLE EXISTS TO SETTLE
// ========================================
// `ImagePlus.flatten` (`ImagePlus.java:3211-3243`) sets
// `KEY_ANTIALIASING` to ON (`antialiasRendering` defaults to `true`, `:99`) and then has an
// `ImageCanvas` paint the overlay and the selection into a `TYPE_INT_ARGB` `BufferedImage`.
// A port that wants this row has to match **Java2D's rasteriser**, not ij1's arithmetic, and
// the honest way to decide which shapes it can match is to look at the pixels. So every case
// below commits its WHOLE raster, one `row.NN` cell per image row, 16 pixels of `RRGGBB` each
// -- not a digest, because a digest says *differs* and this question needs *where*.
//
// The discriminator is the `colors` cell. A shape whose ink is **two** colours (the base and
// the stroke) rasterised at full coverage is reproducible by integer drawing; a shape whose
// ink carries blended intermediate values is Java2D's antialiased coverage and is not.
//
// WHY A PEERLESS CANVAS IS THE FIRST THING MEASURED
// =================================================
// `ImageCanvas.paint:217` diverts to `paintDoubleBuffered` whenever a roi or an overlay is
// present, and `:538` is `createImage(w, h)` on a `java.awt.Canvas` that `flatten` never adds
// to a container. `Component.createImage` returns **null** for a peerless heavyweight, and
// `paintDoubleBuffered` catches only `OutOfMemoryError`. So the very path every flatten with
// an overlay takes is the one that looks like it cannot run, and nothing short of running it
// says which way that goes. The `canvas` group is that question asked directly.
//
// WHAT IS DRIVEN AND WHAT IS NOT
// ==============================
// `flatten()` itself, whole, on an `ImagePlus` with no window: `getWindow()` is null so the
// `IJ.wait(100)` at `:3228` is never reached, `getCanvas()` is null so `setShowAllList` is
// skipped, and the stack arm at `:3215` is driven by one multi-slice specimen. Nothing here
// shows a window, and the `env` pane asserts that afterwards rather than claiming it.

var System = Java.type("java.lang.System");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var Thread = Java.type("java.lang.Thread");
var Integer = Java.type("java.lang.Integer");
var Color = Java.type("java.awt.Color");
var Font = Java.type("java.awt.Font");
var BufferedImage = Java.type("java.awt.image.BufferedImage");
var RenderingHints = Java.type("java.awt.RenderingHints");
var BasicStroke = Java.type("java.awt.BasicStroke");

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var WindowManager = Java.type("ij.WindowManager");
var Prefs = Java.type("ij.Prefs");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var Line = Java.type("ij.gui.Line");
var PolygonRoi = Java.type("ij.gui.PolygonRoi");
var PointRoi = Java.type("ij.gui.PointRoi");
var TextRoi = Java.type("ij.gui.TextRoi");
var RotatedRectRoi = Java.type("ij.gui.RotatedRectRoi");
var ShapeRoi = Java.type("ij.gui.ShapeRoi");
var Overlay = Java.type("ij.gui.Overlay");
var ImageCanvas = Java.type("ij.gui.ImageCanvas");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/flatten-reference.tsv";
var ENV = REPO + "/docs/wayfinder/flatten-env.tsv";

var COLUMNS = ["group", "specimen", "shape", "outcome", "field", "value"];
var rows = [];
var okCount = 0, threwCount = 0;

function step(msg) { System.err.println("[flatten] " + msg); }

function esc(s) {
    s = "" + s;
    return s.replace(/\\/g, "\\\\").replace(/\t/g, "\\t").replace(/\r/g, "\\r")
            .replace(/\n/g, "\\n");
}

function emit(base, pairs) {
    okCount++;
    for (var i = 0; i < pairs.length; i++)
        rows.push(base.concat(["OK", pairs[i][0], esc(pairs[i][1])]).join("\t"));
}

function emitThrew(base, e) {
    threwCount++;
    rows.push(base.concat(["THREW", "exception", esc("" + e)]).join("\t"));
}

// --------------------------------------------------------------- the specimens
//: `W` is 16 so a whole raster is 16 cells of 96 hex characters -- small enough to commit
//: entire, which is the point: a digest cannot say WHERE two rasterisers part.
var W = 16, H = 16;

//: A deterministic 8-bit base with no flat region, so a drawn pixel that happens to match
//: its background cannot hide. `(x*13 + y*7) & 0xff` has no run longer than one pixel along
//: either axis.
function basePixels(w, h) {
    var ip = new ByteProcessor(w, h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            ip.set(x, y, (x * 13 + y * 7) & 0xff);
    return ip;
}

function gray(w, h, title) {
    return new ImagePlus(title, basePixels(w, h));
}

function rgb(w, h, title) {
    var cp = new ColorProcessor(w, h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            cp.set(x, y, ((x * 16) << 16) | ((y * 16) << 8) | ((x + y) * 8));
    return new ImagePlus(title, cp);
}

function stack(w, h, n, title) {
    var st = new ImageStack(w, h);
    for (var i = 0; i < n; i++) {
        var ip = basePixels(w, h);
        ip.add(i * 9);
        st.addSlice("s" + (i + 1), ip);
    }
    return new ImagePlus(title, st);
}

// --------------------------------------------------------------- raster readers
function argbOf(imp) {
    //: `flatten` returns an RGB `ImagePlus`; its processor's pixels are the packed ints the
    //: `BufferedImage` held, with the alpha byte dropped by `ColorProcessor`.
    var ip = imp.getProcessor();
    var out = [];
    for (var y = 0; y < ip.getHeight(); y++) {
        var line = "";
        for (var x = 0; x < ip.getWidth(); x++) {
            var v = ip.get(x, y) & 0xffffff;
            var hex = Integer.toHexString(v);
            while (hex.length < 6) hex = "0" + hex;
            line += hex;
        }
        out.push(line);
    }
    return out;
}

function biRaster(bi) {
    var out = [];
    for (var y = 0; y < bi.getHeight(); y++) {
        var line = "";
        for (var x = 0; x < bi.getWidth(); x++) {
            var hex = Integer.toHexString(bi.getRGB(x, y) & 0xffffff);
            while (hex.length < 6) hex = "0" + hex;
            line += hex;
        }
        out.push(line);
    }
    return out;
}

//: Distinct colours and their counts, ordered by count then value. The whole discriminator
//: of this table lives in this one cell: two entries means a crisp rasterisation an integer
//: port can reproduce; more means Java2D blended coverage into the result.
function colorHistogram(raster) {
    var counts = {};
    for (var y = 0; y < raster.length; y++)
        for (var x = 0; x < raster[y].length; x += 6) {
            var k = raster[y].substring(x, x + 6);
            counts[k] = (counts[k] || 0) + 1;
        }
    var keys = Object.keys(counts);
    keys.sort(function (a, b) {
        if (counts[b] !== counts[a]) return counts[b] - counts[a];
        return a < b ? -1 : (a > b ? 1 : 0);
    });
    var parts = [];
    for (var i = 0; i < keys.length; i++) parts.push(keys[i] + ":" + counts[keys[i]]);
    return {n: keys.length, text: parts.join(" ")};
}

//: Where the two rasters differ, as `x,y` pairs. `base` is the same flatten with nothing
//: drawn, so this is exactly the ink the shape laid down.
function inkOf(raster, base) {
    var pts = [];
    for (var y = 0; y < raster.length; y++)
        for (var x = 0; x * 6 < raster[y].length; x++) {
            var a = raster[y].substring(x * 6, x * 6 + 6);
            var b = base[y].substring(x * 6, x * 6 + 6);
            if (a !== b) pts.push(x + "," + y);
        }
    return pts;
}

// --------------------------------------------------------------- the shapes
//: Each entry builds one selection. `overlay` says whether it is hung on the image's overlay
//: or set as the active selection -- `flatten:3226-3230` deletes the selection when BOTH are
//: present, so a shape cannot be measured on both paths in one drive.
var SHAPES = {
    "none":       function () { return null; },
    "rect":       function () { return new Roi(4, 4, 8, 8); },
    "rect-edge":  function () { return new Roi(0, 0, W, H); },
    "rect-odd":   function () { return new Roi(3, 5, 7, 5); },
    "rect-red":   function () { var r = new Roi(4, 4, 8, 8);
                                r.setStrokeColor(Color.red); return r; },
    "rect-w3":    function () { var r = new Roi(4, 4, 8, 8);
                                r.setStrokeWidth(3); return r; },
    "rect-w2":    function () { var r = new Roi(4, 4, 8, 8);
                                r.setStrokeWidth(2); return r; },
    "rect-fill":  function () { var r = new Roi(4, 4, 8, 8);
                                r.setFillColor(Color.blue); return r; },
    "rect-round": function () { var r = new Roi(4, 4, 8, 8);
                                r.setCornerDiameter(4); return r; },
    "oval":       function () { return new OvalRoi(4, 4, 8, 8); },
    "line-h":     function () { return new Line(2, 8, 13, 8); },
    "line-diag":  function () { return new Line(2, 2, 13, 13); },
    "line-odd":   function () { return new Line(2, 3, 13, 11); },
    "polygon":    function () { return new PolygonRoi([2, 13, 8], [2, 5, 13], 3,
                                                      Roi.POLYGON); },
    "polyline":   function () { return new PolygonRoi([2, 8, 13], [3, 12, 4], 3,
                                                      Roi.POLYLINE); },
    "point":      function () { return new PointRoi(8, 8); },
    "freehand":   function () { return new PolygonRoi([2, 12, 12, 2], [2, 2, 12, 12], 4,
                                                      Roi.FREEROI); },
    "rotrect":    function () { return new RotatedRectRoi(3, 3, 13, 12, 5); },
    "composite":  function () { var a = new ShapeRoi(new Roi(2, 2, 8, 8));
                                return a.or(new ShapeRoi(new Roi(6, 6, 8, 8))); },
    "text":       function () { var t = new TextRoi(2, 2, "Ab");
                                t.setCurrentFont(new Font("SansSerif", Font.PLAIN, 9));
                                return t; }
};

//: Order matters only for the table's readability; the join back to PyFiji is the
//: `shape` column.
var SHAPE_ORDER = ["none", "rect", "rect-edge", "rect-odd", "rect-red", "rect-w2", "rect-w3",
                   "rect-fill", "rect-round", "oval", "line-h", "line-diag", "line-odd",
                   "polygon", "polyline", "point", "freehand", "rotrect", "composite",
                   "text"];

// --------------------------------------------------------------- group: canvas
//: The first question, asked before any pixel is graded: does `ic2.paint(g)` survive a
//: canvas with no peer? See the header.
(function () {
    var base = ["canvas", "gray16", "rect"];
    try {
        var imp = gray(W, H, "c");
        var ic = new ImageCanvas(imp);
        var created = ic.createImage(W, H);
        var bi = new BufferedImage(W, H, BufferedImage.TYPE_INT_ARGB);
        var g = bi.getGraphics();
        var painted = "ok";
        var ov = new Overlay();
        ov.add(new Roi(4, 4, 8, 8));
        imp.setOverlay(ov);
        try {
            ic.paint(g);
        } catch (inner) {
            painted = "" + inner;
        }
        emit(base, [["canvas.peer", "" + (ic.getPeer() !== null)],
                    ["createImage", created === null ? "null" : "" + created.getClass()],
                    ["paint.outcome", painted],
                    ["paint.ink", inkOf(biRaster(bi), biRaster(
                        new BufferedImage(W, H, BufferedImage.TYPE_INT_ARGB))).length]]);
    } catch (e) {
        emitThrew(base, e);
    }
})();

// --------------------------------------------------------------- group: flatten
//: One drive per (specimen, shape, where). `where` is folded into the specimen name so the
//: join stays three columns wide.
function driveFlatten(specName, make, shapeName, asOverlay, baseRaster) {
    var base = ["flatten", specName, shapeName];
    try {
        var imp = make();
        var roi = SHAPES[shapeName]();
        if (roi !== null) {
            if (asOverlay) {
                var ov = new Overlay();
                ov.add(roi);
                imp.setOverlay(ov);
            } else {
                imp.setRoi(roi);
            }
        }
        var flat = imp.flatten();
        var raster = argbOf(flat);
        var hist = colorHistogram(raster);
        var pairs = [["title", flat.getTitle()],
                     ["bitDepth", flat.getBitDepth()],
                     ["size", flat.getWidth() + "x" + flat.getHeight()],
                     ["stackSize", flat.getStackSize()],
                     ["roi", flat.getRoi() === null ? "none" : "" + flat.getRoi()],
                     ["overlay", flat.getOverlay() === null ? "none"
                                 : "" + flat.getOverlay().size()],
                     ["colors.n", hist.n],
                     ["colors", hist.text]];
        if (baseRaster !== null) {
            var ink = inkOf(raster, baseRaster);
            pairs.push(["ink.n", ink.length]);
            pairs.push(["ink", ink.join(" ")]);
        }
        for (var y = 0; y < raster.length; y++) {
            var tag = "row." + (y < 10 ? "0" + y : y);
            pairs.push([tag, raster[y]]);
        }
        emit(base, pairs);
        return raster;
    } catch (e) {
        emitThrew(base, e);
        return null;
    }
}

var SPECIMENS = {
    "gray-ovl":  [function () { return gray(W, H, "g"); }, true],
    "gray-sel":  [function () { return gray(W, H, "g"); }, false],
    "rgb-ovl":   [function () { return rgb(W, H, "r"); }, true],
    "stack-ovl": [function () { return stack(W, H, 3, "s"); }, true]
};
var SPECIMEN_ORDER = ["gray-ovl", "gray-sel", "rgb-ovl", "stack-ovl"];

var baseRasters = {};
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    var sname = SPECIMEN_ORDER[si];
    var spec = SPECIMENS[sname];
    baseRasters[sname] = driveFlatten(sname, spec[0], "none", spec[1], null);
}
for (var si2 = 0; si2 < SPECIMEN_ORDER.length; si2++) {
    var sname2 = SPECIMEN_ORDER[si2];
    var spec2 = SPECIMENS[sname2];
    for (var shi = 1; shi < SHAPE_ORDER.length; shi++)
        driveFlatten(sname2, spec2[0], SHAPE_ORDER[shi], spec2[1], baseRasters[sname2]);
}

// --------------------------------------------------------------- group: java2d
//: What Java2D does with the four primitives `Roi.draw` reaches, asked WITHOUT ij1 in the
//: way, under the exact two hints `flatten` leaves in force -- antialiasing ON and the
//: default `STROKE_CONTROL`. This is the group that says whether a crisp result is Java2D's
//: stroke normalisation or an accident of ij1's coordinates.
function drivePrimitive(name, hint, draw) {
    var base = ["java2d", hint, name];
    try {
        var bi = new BufferedImage(W, H, BufferedImage.TYPE_INT_ARGB);
        var g = bi.getGraphics();
        g.setColor(Color.black);
        g.fillRect(0, 0, W, H);
        g.setRenderingHint(RenderingHints.KEY_ANTIALIASING,
            hint === "on" ? RenderingHints.VALUE_ANTIALIAS_ON
                          : RenderingHints.VALUE_ANTIALIAS_OFF);
        g.setColor(Color.white);
        draw(g);
        var raster = biRaster(bi);
        var hist = colorHistogram(raster);
        var pairs = [["stroke.control", "" + g.getRenderingHint(
                          RenderingHints.KEY_STROKE_CONTROL)],
                     ["colors.n", hist.n],
                     ["colors", hist.text]];
        for (var y = 0; y < raster.length; y++) {
            var tag = "row." + (y < 10 ? "0" + y : y);
            pairs.push([tag, raster[y]]);
        }
        emit(base, pairs);
    } catch (e) {
        emitThrew(base, e);
    }
}

var PRIMITIVES = {
    "drawRect":      function (g) { g.drawRect(4, 4, 8, 8); },
    "drawLine-h":    function (g) { g.drawLine(2, 8, 13, 8); },
    "drawLine-diag": function (g) { g.drawLine(2, 2, 13, 13); },
    "drawLine-odd":  function (g) { g.drawLine(2, 3, 13, 11); },
    // The four below are #657's, and they exist because the three above cannot answer the
    // question `raster_painter._bresenham` raises: none of them produces a step that falls
    // **exactly halfway** between two pixels, so nothing in this table could say which way
    // `sun.java2d.loops.DrawLine` breaks that tie. `MemoryMonitor`'s plot reaches one on
    // every segment whose vertical delta is even, which is most frames.
    //
    // A tie needs `2*i*minor % (2*major) == major`. The five vary the four things that could
    // decide it: the direction of the **major** run, which axis is major, whether the minor
    // run is 1, and — the one that distinguishes two candidate rules rather than confirming
    // one — the **sign of the minor delta**. `(2,3)-(3,7)` is dx=1 dy=4 and ties at i=2;
    // `(2,11)-(3,7)` is the same line upward; `(3,2)-(7,3)` transposes it; `(2,2)-(6,5)` is
    // major=4 minor=3, which ties at i=2 with a minor run that is not a single step.
    //
    // `(3,3)-(2,7)` is the fifth and it is the discriminator: dx=-1, so a rule that rounds
    // the half **away from zero** puts the tie step at -1 and a rule that rounds it **toward
    // +infinity** (`Math.round`'s own, on a signed quotient) puts it at 0. The other four
    // cannot tell those apart, because every one of them has a non-negative minor delta.
    "drawLine-tie":      function (g) { g.drawLine(2, 3, 3, 7); },
    "drawLine-tie-up":   function (g) { g.drawLine(2, 11, 3, 7); },
    "drawLine-tie-flat": function (g) { g.drawLine(3, 2, 7, 3); },
    "drawLine-tie-34":   function (g) { g.drawLine(2, 2, 6, 5); },
    "drawLine-tie-neg":  function (g) { g.drawLine(3, 3, 2, 7); },
    // And the two reversals, which #657 added after the five above had already answered what
    // it came for -- a second thing to measure, found by the first measurement. A tie is
    // the one step where a Bresenham run is **not** symmetric under swapping the endpoints:
    // rounding the half away from zero moves the pixel in the minor direction, and the minor
    // direction flips with the line. `drawLine-h`, `-diag` and `-odd` could not ask this,
    // because a run with no tie has the same pixel set either way -- which is why
    // `tests/test_flatten.py` has asserted reversal since #622 and never learnt anything
    // from it. These two draw `drawLine-tie` and `drawLine-tie-neg` backwards.
    "drawLine-tie-rev":     function (g) { g.drawLine(3, 7, 2, 3); },
    "drawLine-tie-neg-rev": function (g) { g.drawLine(2, 7, 3, 3); },
    "drawOval":      function (g) { g.drawOval(4, 4, 8, 8); },
    "drawPolygon":   function (g) { g.drawPolygon([2, 13, 8], [2, 5, 13], 3); },
    "fillRect":      function (g) { g.fillRect(4, 4, 8, 8); },
    "drawRoundRect": function (g) { g.drawRoundRect(4, 4, 8, 8, 4, 4); },
    "stroke3":       function (g) {
                        g.setStroke(new BasicStroke(3));
                        g.drawRect(4, 4, 8, 8); },
    "stroke2":       function (g) {
                        g.setStroke(new BasicStroke(2));
                        g.drawRect(4, 4, 8, 8); },
    "drawString":    function (g) {
                        g.setFont(new Font("SansSerif", Font.PLAIN, 9));
                        g.drawString("Ab", 2, 11); }
};
var PRIMITIVE_ORDER = ["drawRect", "drawLine-h", "drawLine-diag", "drawLine-odd",
                       "drawLine-tie", "drawLine-tie-up", "drawLine-tie-flat",
                       "drawLine-tie-34", "drawLine-tie-neg",
                       "drawLine-tie-rev", "drawLine-tie-neg-rev", "drawOval",
                       "drawPolygon", "fillRect", "drawRoundRect", "stroke2", "stroke3",
                       "drawString"];
for (var pi = 0; pi < PRIMITIVE_ORDER.length; pi++) {
    drivePrimitive(PRIMITIVE_ORDER[pi], "on", PRIMITIVES[PRIMITIVE_ORDER[pi]]);
    drivePrimitive(PRIMITIVE_ORDER[pi], "off", PRIMITIVES[PRIMITIVE_ORDER[pi]]);
}

// --------------------------------------------------------------- group: statics
(function () {
    var base = ["statics", "-", "-"];
    try {
        emit(base, [["flattenTitle", ImagePlus.flattenTitle],
                    ["Roi.getColor", "" + Roi.getColor()],
                    ["Roi.onePixelWide.width", "" + Roi.onePixelWide.getLineWidth()],
                    ["Roi.onePixelWide.cap", "" + Roi.onePixelWide.getEndCap()],
                    ["Roi.onePixelWide.join", "" + Roi.onePixelWide.getLineJoin()],
                    ["Roi.defaultStrokeWidth", "" + Roi.getDefaultStrokeWidth()],
                    ["Prefs.paintDoubleBuffered", "" + Prefs.paintDoubleBuffered],
                    ["Prefs.useInvertingLut", "" + Prefs.useInvertingLut]]);
    } catch (e) {
        emitThrew(base, e);
    }
})();

// ---------------------------------------------------------------------------
var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w0.write(rows[wi] + "\n");
    w0.flush();
}
w0.close();

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("windows.open", WindowManager.getWindowCount());
envRow("images.open", WindowManager.getImageCount());
envRow("specimens", SPECIMEN_ORDER.length);
envRow("shapes", SHAPE_ORDER.length);
envRow("primitives", PRIMITIVE_ORDER.length);
envRow("rows", rows.length);
envRow("rows.ok", okCount);
envRow("rows.threw", threwCount);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("cases: " + okCount + " OK, " + threwCount + " threw");

System.exit(0);
