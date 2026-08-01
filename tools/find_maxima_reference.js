// What ij1 1.54p itself makes of `MaximumFinder`, on six specimens chosen to disagree.
//
// Run:
//   python tools/find_maxima_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/find_maxima_reference.js
//
// Writes `docs/wayfinder/find-maxima-reference.tsv`, which
// `tests/test_find_maxima.py` reads back and compares cell for cell against
// PyFiji's own `maximum_finder`. Findings in `docs/wayfinder/find-maxima.md` (#85).
//
// THE FIRST REFERENCE HERE THAT DOES NOT LAUNCH FIJI
// -------------------------------------------------
// Every earlier reference in `tools/` drives the running Fiji, because every
// earlier reference measured something only a running instance knows -- a window's
// geometry, a menu's rows, what a command did to the session's state. This one
// measures **arithmetic**, and `MaximumFinder`'s arithmetic reaches nothing outside
// `ij.process`: `findMaxima` calls `IJ.showStatus`, `IJ.showProgress` and
// `Thread.isInterrupted`, all of which are no-ops with no `ImageJ` instance, and it
// reads no preference at all (`Prefs.blackBackground` is in `run()`, one level
// above, and `run()` is not called here).
//
// So `docs/agents/measuring.md`'s third technique -- the bundled JRE's `jjs`, with
// `ij-1.54p.jar` on the classpath -- is the whole instrument. That is worth saying
// plainly because of what it buys: **`IJ_Prefs.txt` is not merely backed up, it is
// unreachable.** No JVM here can write it, no window opens, nothing is
// always-on-top, there is no 600 s watchdog to lose a run to, and the sweep below
// re-runs in about a second. `measuring.md` says to reach for `jjs` when the
// question is about Java2D's own behaviour rather than ij1's; the wider rule this
// found is that it serves any question about ij1 code that does not touch ij1's
// *session*.
//
// WHY POINT_SELECTION STANDS IN FOR LIST AND COUNT
// -----------------------------------------------
// `analyzeAndMarkMaxima` groups all three as `displayOrCount` (`:653`) and builds
// the same `xyCoordinates` for each; `findMaxima` returns null for all three at the
// same line (`:526`); and `excludeEdgesNow` is computed identically (`:513`). The
// three differ only after `:775`, in *where* the points are shown -- a `PointRoi`, a
// `ResultsTable` row per point, or one count. So sweeping POINT_SELECTION measures
// the maxima for all three, and the two omissions cost no coverage of the
// arithmetic. PyFiji has no `ResultsTable`, which is why that mattered enough to
// check rather than assume.
//
// FOUR GROUPS, BECAUSE THE TICKET IS ABOUT TWO DOORS
// -------------------------------------------------
//   sweep  the main table: specimen x roi x tolerance x strict x excludeOnEdges x
//          output type x threshold, entered through the seven-argument `findMaxima`
//          the menu row uses, with no `setup()` call.
//   setup  the same, but after `setup("", imp)`, so `analyzeAndMarkMaxima`'s
//          `imp.getRoi()` filter at `:764` is live. That filter is invisible in the
//          `sweep` group -- `imp` is null there -- and it is the one place the row's
//          door and a plugin's door see different coordinates for identical pixels.
//   door   `getMaxima(ip,tol,excl)` and `getMaxima(ip,tol,strict,excl)` against the
//          seven-argument call they are supposed to delegate to (`:264`, `:284`).
//          The three-argument overload passes `excludeOnEdges` for **both** `strict`
//          and `excludeOnEdges`, which is the pair check #78 recorded and this
//          group is what proves it.
//   leak   `getMaxima` with the private static `excludeOnEdges` forced true by
//          reflection. `analyzeAndMarkMaxima:761` filters the coordinate list on
//          `this.excludeOnEdges` -- the **static**, set by the dialog -- and not on
//          the `excludeEdgesNow` argument it was given. If that reaches a plugin's
//          door, then whether a user has opened Find Maxima's dialog earlier in the
//          session changes what a plugin's `getMaxima` returns.

var Opener = Java.type("ij.io.Opener");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var MaximumFinder = Java.type("ij.plugin.filter.MaximumFinder");
var Rectangle = Java.type("java.awt.Rectangle");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");

var REPO = System.getProperty("user.dir");
var SYNTH = REPO + "/build/find-maxima-synth";
var OUT = REPO + "/docs/wayfinder/find-maxima-reference.tsv";

var OUTPUT_NAMES = ["SINGLE_POINTS", "IN_TOLERANCE", "SEGMENTED", "POINT_SELECTION",
                    "LIST", "COUNT"];

// The specimens, and what each one is allowed to vary. `roi` is only swept where
// the roi block has something to clip -- it is shape-independent code, so sweeping
// it on all six would multiply rows without separating any rule. `edm` is swept on
// both settings for `edm32` alone: `isEDM` on a non-EDM image is a legitimate call
// (`MaximumFinder` only ever infers it from the title) but it measures nothing new.
var SPECIMENS = [
    {name: "peaks8", roi: true,  edm: [false]},
    {name: "near16", roi: true,  edm: [false]},
    {name: "wide32", roi: false, edm: [false]},
    {name: "edm32",  roi: false, edm: [false, true]},
    {name: "flat8",  roi: false, edm: [false]},
    {name: "ramp8",  roi: false, edm: [false]},
    {name: "bail25", roi: false, edm: [false]}
];

// 0 is degenerate (every pixel within tolerance of itself); 5 merges peaks8's
// shallow pair and not its deep one; 25 lands exactly on the boundary at `:701`
// for the pixel placed 25 below the global maximum; 100 exceeds every feature.
var TOLERANCES = [0, 5, 25, 100];
var OUTPUT_TYPES = [0, 1, 2, 3];        // SINGLE_POINTS, IN_TOLERANCE, SEGMENTED, POINT_SELECTION
var ROI_RECT = [8, 6, 40, 30];          // x, y, w, h -- clips two of peaks8's features

var COLUMNS = ["group", "specimen", "in_md5", "w", "h", "bits", "door", "setup",
               "static_excl", "roi", "tol", "strict", "excl", "out", "thr", "is_edm",
               "outcome", "out_md5", "nonzero", "npoints", "coords_md5", "coords",
               "note"];

function md5OfBytes(bytes) {
    var d = MessageDigest.getInstance("MD5");
    d.update(bytes);
    var b = d.digest();
    var s = "";
    for (var i = 0; i < b.length; i++) {
        var v = b[i] & 0xff;
        s += (v < 16 ? "0" : "") + java.lang.Integer.toHexString(v);
    }
    return s;
}

function md5OfString(s) {
    return md5OfBytes(new java.lang.String(s).getBytes("UTF-8"));
}

// The pixel digest, over the same little-endian C-order bytes numpy's `tobytes()`
// produces -- so `find_maxima_survey.digest()` and this agree on an untouched
// specimen and disagree the moment either side's generator changes.
function pixelDigest(ip) {
    var px = ip.getPixels();
    var n = px.length;
    var bits = ip.getBitDepth();
    var buf;
    if (bits == 8) {
        buf = ByteBuffer.allocate(n);
        for (var i = 0; i < n; i++) buf.put(px[i]);
    } else if (bits == 16) {
        buf = ByteBuffer.allocate(n * 2).order(ByteOrder.LITTLE_ENDIAN);
        for (var i = 0; i < n; i++) buf.putShort(px[i]);
    } else {
        buf = ByteBuffer.allocate(n * 4).order(ByteOrder.LITTLE_ENDIAN);
        for (var i = 0; i < n; i++) buf.putFloat(px[i]);
    }
    return md5OfBytes(buf.array());
}

function outputDigest(out) {
    var px = out.getPixels();
    var buf = ByteBuffer.allocate(px.length);
    for (var i = 0; i < px.length; i++) buf.put(px[i]);
    var nonzero = 0;
    for (var i = 0; i < px.length; i++) if (px[i] != 0) nonzero++;
    return {md5: md5OfBytes(buf.array()), nonzero: nonzero};
}

// The coordinate list, recorded three ways: the count, a digest of the whole
// ordered list, and the first twelve pairs in full. The digest is what
// discriminates; the twelve are so a failure can be read without re-running
// anything, which is the same reason `convert_reference.js` carries probe pixels
// beside its digests.
function coordsOf(poly) {
    if (poly == null) return {n: 0, md5: "-", head: "-"};
    var all = "", head = "";
    for (var i = 0; i < poly.npoints; i++) {
        var pair = poly.xpoints[i] + "," + poly.ypoints[i];
        all += pair + " ";
        if (i < 12) head += pair + " ";
    }
    if (poly.npoints > 12) head += "...";
    return {n: poly.npoints, md5: poly.npoints == 0 ? "-" : md5OfString(all),
            head: poly.npoints == 0 ? "-" : head.trim()};
}

// `xyCoordinates` is private and is the only place POINT_SELECTION's answer lives
// when `imp` is null, so the reference reads it by reflection rather than
// inferring it from a PointRoi that was never set.
var XY_FIELD = MaximumFinder.class.getDeclaredField("xyCoordinates");
XY_FIELD.setAccessible(true);
var EXCL_FIELD = MaximumFinder.class.getDeclaredField("excludeOnEdges");
EXCL_FIELD.setAccessible(true);

function setStaticExcl(v) { EXCL_FIELD.setBoolean(null, v); }
function getStaticExcl() { return EXCL_FIELD.getBoolean(null); }

var rows = [];

function row(o) {
    var line = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = o[COLUMNS[i]];
        line.push(v === undefined || v === null ? "-" : String(v));
    }
    rows.push(line.join("\t"));
}

// One measurement. The finder is fresh per call, because `dirOffset` and
// `xyCoordinates` are instance state and a reused instance would carry the previous
// row's answer into a row that threw.
//
// **What the caller receives differs by door, and the reference records the
// caller's view rather than the instance's.** `findMaxima` hands back a
// `ByteProcessor` (null for the three coordinate output types) and leaves the
// coordinates in the private `xyCoordinates`; `getMaxima` hands back the `Polygon`
// itself, and substitutes an empty one when the field is null (`:286-289`). Reading
// the field in both cases would silently paper over that substitution, which is one
// of the two behaviours this group exists to check.
function measure(base, mf, call) {
    var out = null, outcome = "OK", note = base.note;
    try {
        out = call(mf);
    } catch (e) {
        outcome = "THREW";
        note = String(e);
    }
    var o = {};
    for (var k in base) o[k] = base[k];
    o.outcome = outcome;
    o.note = note;
    var polygonDoor = base.door.indexOf("getMaxima") == 0;
    if (out == null || polygonDoor) {
        o.out_md5 = "-";
        o.nonzero = "-";
    } else {
        var d = outputDigest(out);
        o.out_md5 = d.md5;
        o.nonzero = d.nonzero;
    }
    var poly = null;
    if (outcome == "OK") poly = polygonDoor ? out : XY_FIELD.get(mf);
    var c = coordsOf(poly);
    o.npoints = outcome == "OK" ? c.n : "-";
    o.coords_md5 = c.md5;
    o.coords = c.head;
    row(o);
}

var log = new BufferedWriter(new OutputStreamWriter(
    new FileOutputStream(REPO + "/build/find-maxima-synth/reference-log.txt"), "UTF-8"));
function step(s) {
    log.write(s + "\n");
    log.flush();
    print(s);
}

step("prefs before: " + (new File(System.getProperty("user.home") +
     "/.imagej/IJ_Prefs.txt")).length() + " bytes -- nothing here can write it");

for (var si = 0; si < SPECIMENS.length; si++) {
    var spec = SPECIMENS[si];
    var imp = new Opener().openImage(SYNTH + "/" + spec.name + ".tif");
    if (imp == null) throw "no specimen " + spec.name + " -- run --write-synth first";
    var ip0 = imp.getProcessor();
    var inMd5 = pixelDigest(ip0);
    var bits = imp.getBitDepth();
    var w = imp.getWidth(), h = imp.getHeight();
    step(spec.name + " " + w + "x" + h + " " + bits + "-bit " + inMd5);

    var rois = spec.roi ? [null, ROI_RECT] : [null];
    for (var ri = 0; ri < rois.length; ri++) {
        for (var ei = 0; ei < spec.edm.length; ei++) {
            var isEdm = spec.edm[ei];
            for (var ti = 0; ti < TOLERANCES.length; ti++) {
                for (var st = 0; st < 2; st++) {
                    for (var ex = 0; ex < 2; ex++) {
                        for (var oi = 0; oi < OUTPUT_TYPES.length; oi++) {
                            for (var th = 0; th < 2; th++) {
                                sweepRow(spec, imp, inMd5, w, h, bits, rois[ri],
                                         isEdm, TOLERANCES[ti], st == 1, ex == 1,
                                         OUTPUT_TYPES[oi], th == 1);
                            }
                        }
                    }
                }
            }
        }
    }
}

// The threshold value per specimen: a level inside the range with maxima above and
// below it, so `findMaxima:589`'s `v<threshold` skip changes the answer. Chosen
// from the specimen's own extremes rather than hard-coded, so a specimen edit
// cannot silently make the threshold inert -- which is `CONTEXT.md`'s fifteenth
// caution in the one place it would be invisible.
// **A value the image actually holds**, not a level between two of them. The first
// version returned `lo + 0.75*(hi-lo)`, which no pixel equalled — and the mutation pass
// showed what that costs: `v<threshold` and `v<=threshold` behaved identically in all
// 1024 rows, and so did dropping `:511`'s `threshold -= (globalMax-globalMin)*1e-6`
// rounding fudge, whose entire purpose is to survive a threshold sitting exactly on a
// pixel value. Snapping to the nearest present value makes both lines observable.
function thresholdFor(ip, w, h) {
    var lo = Number.MAX_VALUE, hi = -Number.MAX_VALUE;
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++) {
            var v = ip.getPixelValue(x, y);
            if (v < lo) lo = v;
            if (v > hi) hi = v;
        }
    var want = lo + 0.75 * (hi - lo);
    var best = lo, bestD = Number.MAX_VALUE;
    for (var y2 = 0; y2 < h; y2++)
        for (var x2 = 0; x2 < w; x2++) {
            var v2 = ip.getPixelValue(x2, y2);
            var d = Math.abs(v2 - want);
            if (d < bestD) { bestD = d; best = v2; }
        }
    return best;
}

function sweepRow(spec, imp, inMd5, w, h, bits, roi, isEdm, tol, strict, excl,
                  out, useThr) {
    var mf = new MaximumFinder();
    var ip = imp.getProcessor();
    if (roi == null) ip.resetRoi();
    else ip.setRoi(new Rectangle(roi[0], roi[1], roi[2], roi[3]));
    var thr = useThr ? thresholdFor(ip, w, h) : ImageProcessor.NO_THRESHOLD;
    setStaticExcl(false);
    var base = {group: "sweep", specimen: spec.name, in_md5: inMd5, w: w, h: h,
                bits: bits, door: "findMaxima7", setup: "no",
                static_excl: getStaticExcl(), roi: roi == null ? "-" : roi.join(","),
                tol: tol, strict: strict, excl: excl, out: OUTPUT_NAMES[out],
                thr: useThr ? thr : "-", is_edm: isEdm};
    measure(base, mf, function (m) {
        return m.findMaxima(ip, tol, strict, thr, out, excl, isEdm);
    });
}

// GROUP 2: the same call after `setup`, so `imp.getRoi()` at :764 is live.
step("setup group");
(function () {
    var imp = new Opener().openImage(SYNTH + "/peaks8.tif");
    var inMd5 = pixelDigest(imp.getProcessor());
    var OvalRoi = Java.type("ij.gui.OvalRoi");
    var Roi = Java.type("ij.gui.Roi");
    var cases = [{name: "rect", roi: new Roi(8, 6, 40, 30)},
                 {name: "oval", roi: new OvalRoi(8, 6, 40, 30)}];
    for (var ci = 0; ci < cases.length; ci++) {
        for (var ti = 0; ti < TOLERANCES.length; ti++) {
            for (var ex = 0; ex < 2; ex++) {
                var mf = new MaximumFinder();
                imp.setRoi(cases[ci].roi);
                var ip = imp.getProcessor();
                ip.setRoi(cases[ci].roi);
                mf.setup("", imp);
                setStaticExcl(false);
                var tol = TOLERANCES[ti], excl = ex == 1;
                var base = {group: "setup", specimen: "peaks8", in_md5: inMd5,
                            w: 64, h: 64, bits: 8, door: "findMaxima7",
                            setup: cases[ci].name, static_excl: getStaticExcl(),
                            roi: "8,6,40,30", tol: tol, strict: false, excl: excl,
                            out: "POINT_SELECTION", thr: "-", is_edm: false,
                            note: "imp.getRoi() filters the list at :764"};
                measure(base, mf, function (m) {
                    return m.findMaxima(ip, tol, false, ImageProcessor.NO_THRESHOLD,
                                        3, excl, false);
                });
            }
        }
    }
})();

// GROUP 3: the two `getMaxima` overloads against the call they delegate to.
step("door group");
(function () {
    for (var si = 0; si < SPECIMENS.length; si++) {
        var name = SPECIMENS[si].name;
        var imp = new Opener().openImage(SYNTH + "/" + name + ".tif");
        var inMd5 = pixelDigest(imp.getProcessor());
        var w = imp.getWidth(), h = imp.getHeight(), bits = imp.getBitDepth();
        for (var ti = 0; ti < TOLERANCES.length; ti++) {
            for (var ex = 0; ex < 2; ex++) {
                var tol = TOLERANCES[ti], excl = ex == 1;
                var ip = imp.getProcessor();
                ip.resetRoi();
                var common = {group: "door", specimen: name, in_md5: inMd5, w: w,
                              h: h, bits: bits, setup: "no", roi: "-", tol: tol,
                              excl: excl, out: "POINT_SELECTION", thr: "-",
                              is_edm: false};
                var mf3 = new MaximumFinder();
                setStaticExcl(false);
                var b3 = {door: "getMaxima3", strict: "(=excl)",
                          static_excl: getStaticExcl(),
                          note: "the overload smFRETanalyzer calls"};
                for (var k in common) b3[k] = common[k];
                measure(b3, mf3, function (m) { return m.getMaxima(ip, tol, excl); });

                for (var s2 = 0; s2 < 2; s2++) {
                    var strict = s2 == 1;
                    var mf4 = new MaximumFinder();
                    setStaticExcl(false);
                    var b4 = {door: "getMaxima4", strict: strict,
                              static_excl: getStaticExcl()};
                    for (var k2 in common) b4[k2] = common[k2];
                    measure(b4, mf4, function (m) {
                        return m.getMaxima(ip, tol, strict, excl);
                    });
                }
            }
        }
    }
})();

// GROUP 4: does the dialog's static reach a plugin's door?
step("leak group");
(function () {
    var imp = new Opener().openImage(SYNTH + "/peaks8.tif");
    var inMd5 = pixelDigest(imp.getProcessor());
    for (var ti = 0; ti < TOLERANCES.length; ti++) {
        for (var sv = 0; sv < 2; sv++) {
            var tol = TOLERANCES[ti], stat = sv == 1;
            var ip = imp.getProcessor();
            ip.resetRoi();
            var mf = new MaximumFinder();
            setStaticExcl(stat);
            var base = {group: "leak", specimen: "peaks8", in_md5: inMd5, w: 64,
                        h: 64, bits: 8, door: "getMaxima3", setup: "no",
                        static_excl: getStaticExcl(), roi: "-", tol: tol,
                        strict: "(=excl)", excl: false, out: "POINT_SELECTION",
                        thr: "-", is_edm: false,
                        note: "excludeOnEdges argument false; static as recorded"};
            measure(base, mf, function (m) { return m.getMaxima(ip, tol, false); });
        }
    }
})();

var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t"));
w.write("\n");
for (var i = 0; i < rows.length; i++) {
    w.write(rows[i]);
    w.write("\n");
}
w.close();
step(rows.length + " rows -> " + OUT);
step("prefs after: " + (new File(System.getProperty("user.home") +
     "/.imagej/IJ_Prefs.txt")).length() + " bytes");
log.close();
Runtime.getRuntime().halt(0);
