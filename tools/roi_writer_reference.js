// What ij1 makes of `File > Save As > Selection...`, measured by ij1 itself with no Fiji
// running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/roi_writer_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/roi_writer_reference.js
//   .venv/Scripts/python.exe tools/roi_writer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. No Fiji, no window, no file opened: the *neither* bucket.
//
// Writes `docs/wayfinder/roi-writer-reference.tsv` and `-env.tsv`, which
// `tools/roi_writer_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/roi-writer-rows.md`
// ([#430](https://github.com/aseeber/PyFiji/issues/430)).
//
// EVERY CASE IS SAVED TWICE, AND THAT IS THE WHOLE POINT OF THIS REFERENCE
// =======================================================================
// `RoiWriter.saveRoi` does not stop at the write. `:49-51` strips a trailing `.roi` from the
// filename and calls `roi.setName(name)` — so the selection is renamed *after* the blob that
// was supposed to describe it has already been written, and `RoiEncoder.java:89`'s
// `roi.getName()` saw the old value. On an unnamed selection the first file carries no name
// tail at all and the second, of the same untouched selection to the same path, carries one.
//
// So a row here is **two saves**, recorded whole as hex, with the selection's own state
// recorded three times: before, between and after. A reference that had saved once would have
// graded `RoiEncoder` a second time and this class not at all.
//
// THE SPECIMEN IS A SELECTION AND A FILENAME, AND NOT A PIXEL
// ===========================================================
// `saveRoi` reads `getRoi()` and `getTitle()` off the image and **touches no sample**, so
// every case shares one 16x12 `ByteProcessor` left at zero and there is no `env.pixels.*`
// group to mirror. What replaces it is `env.roi.<kind>` and `env.attrs.<kind>`, which record
// the geometry and the thirteen fields `RoiEncoder` reads off a selection, so the mirrored
// recipe on the Python side is diffed before a single graded cell.
//
// `getTitle()` is read at `:41` only when the selection has no name, and it feeds
// `defaultName` — which the macro arm discards. So the title is held constant at `blob` and
// **nothing in this table grades `:39-41`**; `docs/wayfinder/roi-writer-rows.md` §6 says so in
// as many words rather than letting a column imply otherwise.
//
// THE CHOOSER IS DRIVEN, NOT AVOIDED
// ==================================
// `:42`'s `new SaveDialog("Save Selection...", name, ".roi")` is the first statement a click
// cannot do, and `SaveDialog`'s constructor returns before it builds anything when
// `isMacro()` answers (`SaveDialog.java:28-29`, `:57-79`): it reads `Macro.getValue` under the
// dialog's own title first and then under the literal key `path`, and a `path=` naming a file
// hands back `Opener.getDir`/`getName` with no chooser. `Macro.getOptions()` is the **thread
// name** (`Macro.java:86-95`), so one renamed thread per save suppresses it. There is no
// `GenericDialog` anywhere in this class.
//
// **The macro arm returns before `setExtension`** (`SaveDialog.java:29` against `:31`), which
// is why the filename variants in the case list work at all: a `.txt`, a `.ROI` and a bare
// `.roi` reach `:49` exactly as spelled. `env.sdname.<fname>` is that fact measured rather
// than read — one `SaveDialog` per distinct basename, asked what name it answers.
//
// `java.awt.headless` is still not set, for `xy_writer_reference.js`'s reason — it is
// unavailable on this desktop — and what replaces it is a bound rather than a hope. Every
// save runs on its own `Run$_` thread joined with a timeout; a survivor is a thread sitting in
// a modal `setVisible(true)`, and the driver records `TIMEOUT`, flushes what it has and calls
// `Runtime.halt(1)`, which takes the window with it. `env.threads.timed.out` and
// `env.windows.open` are the two cells that say it held, and `--measure` refuses a non-zero in
// either.
//
// The path is never recorded. `tools/redaction_sweep.py` sweeps every tracked file for
// absolute user paths and the `path=` key is one by construction, so each case records the
// **basename** it drove and nothing else.
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var PolygonRoi = Java.type("ij.gui.PolygonRoi");
var PointRoi = Java.type("ij.gui.PointRoi");
var Line = Java.type("ij.gui.Line");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var SaveDialog = Java.type("ij.io.SaveDialog");
var RoiWriter = Java.type("ij.plugin.filter.RoiWriter");

var JThread = Java.type("java.lang.Thread");
var JRunnable = Java.type("java.lang.Runnable");
var JColor = Java.type("java.awt.Color");
var JFile = Java.type("java.io.File");
var JSystem = Java.type("java.lang.System");
var PrintStream = Java.type("java.io.PrintStream");
var ByteArrayOutputStream = Java.type("java.io.ByteArrayOutputStream");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var MessageDigest = Java.type("java.security.MessageDigest");
var Objects = Java.type("java.util.Objects");

var REPO = new JFile(".").getAbsoluteFile().getParentFile();
var OUT_DIR = new JFile(REPO, "build/roi-writer-out");
var WAYFINDER = new JFile(REPO, "docs/wayfinder");
var TIMEOUT_MS = 20000;

var WIDTH = 16;
var HEIGHT = 12;
//: `:41`'s `imp.getTitle()`, held constant — see the header. One value, so a case that moved
//: it would be measuring the chooser's default, which under a macro has no effect at all.
var TITLE = "blob";

// ---------------------------------------------------------------- small helpers

function md5(bytes) {
    var digest = MessageDigest.getInstance("MD5").digest(bytes);
    var hex = "";
    for (var i = 0; i < digest.length; i++)
        hex += (0x100 + (digest[i] & 0xff)).toString(16).substring(1);
    return hex;
}

function hex(bytes) {
    var out = "";
    for (var i = 0; i < bytes.length; i++)
        out += (0x100 + (bytes[i] & 0xff)).toString(16).substring(1);
    return out;
}

/** One TSV cell: tabs, CR and LF spelled, so a case is always one row. */
function cell(value) {
    if (value === null || value === undefined) return "<null>";
    var s = Objects.toString(value);
    if (s.length() === 0) return "<empty>";
    return s.replace(/\t/g, "\\t").replace(/\r/g, "\\r").replace(/\n/g, "\\n");
}

/** `Double.toString`, and never `"" + d` — the second converts through a *JavaScript*
 *  number and prints `1` where Java prints `1.0`. `docs/agents/measuring.md` §3 paid for
 *  that once already. */
function doubleString(d) {
    return Objects.toString(java.lang.Double.valueOf(d));
}

/** `Color.getRGB()` as eight hex digits, alpha included — the whole int `RoiEncoder`
 *  writes and `RoiDecoder` reads three bytes of. `-` for an unset colour. */
function colourString(c) {
    if (c === null) return "-";
    // `>>> 0` and not `& 0xffffffff`: JavaScript's bitwise `and` yields a **signed** 32-bit
    // number, so `0xFFFF0000` comes back as -65536 and any padding built on it is one digit
    // short. This is `measuring.md` §3's `"" + d` hazard on a different operator.
    var v = (c.getRGB() >>> 0).toString(16);
    while (v.length < 8) v = "0" + v;
    return v;
}

// ---------------------------------------------------------------- the selections
//
// Mirrored, not shared: `tools/roi_writer_survey.py` spells the same recipes and builds its
// own flat `Roi`. `env.roi.<kind>` and `env.attrs.<kind>` are the assertion that the two
// agree, diffed by `mirror_check` before a single graded cell.
//
// The set is chosen around **what `RoiEncoder` reads**, because that is the whole of what is
// below the chooser: a geometry per stored type, and then one specimen per header2 field.
// Two of them are here to be *refused* on the PyFiji side — `point` and `polyf` — and ij1's
// bytes are recorded for both, so each is a measurement waiting on a mechanism rather than an
// agreement nobody took.

function makeRoi(kind) {
    if (kind === "-") return null;
    if (kind === "rect") return new Roi(3, 2, 7, 5);
    if (kind === "rectsub") return new Roi(3.25, 2.5, 7.5, 5.25);
    if (kind === "oval") return new OvalRoi(3, 2, 9, 7);
    if (kind === "poly")
        return new PolygonRoi(Java.to([2, 11, 6], "int[]"), Java.to([1, 3, 9], "int[]"),
                              3, Roi.POLYGON);
    if (kind === "polyf")
        return new PolygonRoi(Java.to([2.5, 11.25, 6.75], "float[]"),
                              Java.to([1.5, 3.25, 9.5], "float[]"), 3, Roi.POLYGON);
    if (kind === "polyline")
        return new PolygonRoi(Java.to([1, 7, 13], "int[]"), Java.to([2, 8, 4], "int[]"),
                              3, Roi.POLYLINE);
    if (kind === "line") return new Line(1, 1, 12, 9);
    if (kind === "linef") return new Line(1.5, 1.25, 12.75, 9.5);
    if (kind === "point") return new PointRoi(4, 3);
    if (kind === "named") { var n = new Roi(3, 2, 7, 5); n.setName("spot"); return n; }
    if (kind === "props") { var p = new Roi(3, 2, 7, 5); p.setProperty("kind", "spot"); return p; }
    // **`setGroup` reaches the filesystem** (`Roi.java:1888-1898`, `:1901-1918`): any group
    // above zero calls `setStrokeColor(getGroupColor(group))`, which opens
    // `IJ.getDir("luts")+"Glasbey.lut"` and falls back to `Roi.getColor()` when it is not
    // there. Under `jjs` with `user.dir` at the repo it is never there, so the colour that
    // arrives is this JVM's default and not ij1's answer — `env.groupcolor` and
    // `env.roicolor` are that recorded — and the specimen **overwrites it** with an explicit
    // green so the byte this case is about, the group at the end of header2, is graded
    // against a colour nobody's install decides.
    if (kind === "group") {
        var g = new Roi(3, 2, 7, 5);
        g.setGroup(7);
        g.setStrokeColor(new JColor(0, 255, 0));
        return g;
    }
    if (kind === "stroke") {
        var s = new Roi(3, 2, 7, 5);
        s.setStrokeWidth(3.5);
        s.setStrokeColor(new JColor(255, 0, 0));
        return s;
    }
    // `fill` and `linefill` are the **same two setters in the same order** on an area
    // selection and on a line, and they do not leave the same object behind:
    // `Roi.setFillColor:1984-1988` nulls `strokeColor` when the ROI `isArea()`, so an area
    // selection cannot carry both colours and a line can. Two of `RoiEncoder`'s `putInt`s
    // (`:296-301`) therefore cannot both fire for a rectangle, ever.
    if (kind === "fill") {
        var af = new Roi(3, 2, 7, 5);
        af.setStrokeColor(new JColor(255, 0, 0));
        af.setFillColor(new JColor(0, 0, 255));
        return af;
    }
    if (kind === "linefill") {
        var lf = new Line(1, 1, 12, 9);
        lf.setStrokeColor(new JColor(255, 0, 0));
        lf.setFillColor(new JColor(0, 0, 255));
        return lf;
    }
    if (kind === "czt") { var c = new Roi(3, 2, 7, 5); c.setPosition(2, 3, 4); return c; }
    if (kind === "position") { var f = new Roi(3, 2, 7, 5); f.setPosition(7); return f; }
    if (kind === "corner") return new Roi(3, 2, 7, 5, 8);
    // `:82-83`'s overflow promotion, and the only case in the table that reaches it. The
    // header's four shorts cannot hold 70000, so `RoiEncoder` calls
    // `enableSubPixelResolution()` on the selection it was handed — **it mutates its
    // argument** — and writes the box as four floats instead.
    if (kind === "huge") return new Roi(70000, 1, 10, 10);
    throw "unknown roi " + kind;
}

/** How a selection is spelled in `env.roi.<kind>` and in the three `roi<n>` columns: the
 *  type, the integer box, and `subPixelResolution()`.
 *
 *  **`getFloatBounds()` is deliberately not in it.** PyFiji's `Roi.bounds` carries a line's
 *  *endpoints* where ij1's carries its envelope (`ij1/roi.py:1329-1341`), so a float box in
 *  this cell would read as a disagreement on every line in the table. The float box is graded
 *  where it is written instead — bytes 18..33 of the blob — and what this cell has to catch is
 *  `:82-83`'s promotion, which moves `subPixelResolution()` from false to true. */
function roiDescription(roi) {
    if (roi === null) return "<null>";
    var b = roi.getBounds();
    return [roi.getTypeAsString(), b.x + "," + b.y + "," + b.width + "," + b.height,
            roi.subPixelResolution()].join(";");
}

/** The thirteen fields `RoiEncoder` reads off a selection that are not its outline —
 *  `env.attrs.<kind>`, and the mirror `roi_encoder_survey`'s `RECIPE_COLUMNS` is for that
 *  table. Recorded for every kind, including the two PyFiji refuses. */
function attrDescription(roi) {
    if (roi === null) return "<null>";
    return [roi.getName() === null ? "-" : roi.getName(),
            roi.getProperties() === null ? "-"
                : String(roi.getProperties()).replace(/\n/g, "\\n"),
            roi.getGroup(),
            doubleString(roi.getStrokeWidth()),
            roi.getStroke() === null ? "false" : "true",
            roi.getScaleStrokeWidth(),
            roi.getCornerDiameter(),
            colourString(roi.getStrokeColor()),
            colourString(roi.getFillColor()),
            roi.getPosition(),
            roi.getCPosition() + "," + roi.getZPosition() + "," + roi.getTPosition(),
            roi.hasHyperStackPosition(),
            // `RoiEncoder.java:124-129`'s `n`, and **not** `getFloatPolygon().npoints`:
            // the encoder's coordinate count comes off `getNonSplineCoordinates()` and is
            // zero for everything outside the `PolygonRoi` family. An oval has 24 float
            // points and writes none of them.
            (roi instanceof PolygonRoi) ? roi.getNonSplineCoordinates().npoints : 0
            ].join(";");
}

// ---------------------------------------------------------------- the cases
//
// A case is a selection and a **basename**. The first seventeen vary the selection under one
// filename rule; the last four hold the selection at `rect` and vary the filename, which is
// the only input `:49-50` reads.

var CASES = [
    {name: "rect", roi: "rect", fname: "rect.roi"},
    {name: "rectsub", roi: "rectsub", fname: "rectsub.roi"},
    {name: "oval", roi: "oval", fname: "oval.roi"},
    {name: "poly", roi: "poly", fname: "poly.roi"},
    {name: "polyf", roi: "polyf", fname: "polyf.roi"},
    {name: "polyline", roi: "polyline", fname: "polyline.roi"},
    {name: "line", roi: "line", fname: "line.roi"},
    {name: "linef", roi: "linef", fname: "linef.roi"},
    {name: "point", roi: "point", fname: "point.roi"},
    {name: "named", roi: "named", fname: "named.roi"},
    {name: "props", roi: "props", fname: "props.roi"},
    {name: "group", roi: "group", fname: "group.roi"},
    {name: "stroke", roi: "stroke", fname: "stroke.roi"},
    {name: "fill", roi: "fill", fname: "fill.roi"},
    {name: "linefill", roi: "linefill", fname: "linefill.roi"},
    {name: "czt", roi: "czt", fname: "czt.roi"},
    {name: "position", roi: "position", fname: "position.roi"},
    {name: "corner", roi: "corner", fname: "corner.roi"},
    {name: "huge", roi: "huge", fname: "huge.roi"},
    {name: "noroi", roi: "-", fname: "noroi.roi"},
    // The filename arm. `:49`'s test is `endsWith(".roi")` and `:50`'s arithmetic is
    // `length()-4`, so all four of these are answers to one statement pair.
    {name: "txtext", roi: "rect", fname: "rect.txt"},
    {name: "upper", roi: "rect", fname: "rect.ROI"},
    {name: "bare", roi: "rect", fname: ".roi"},
    {name: "noext", roi: "rect", fname: "selection"}
];

//: The basenames `env.sdname.<fname>` measures `SaveDialog.getFileName()` for. Every
//: distinct `fname` above, because what the port does with a path is take its basename and
//: that claim is only worth making if the chooser it stands in for agrees.
var SD_NAMES = ["rect.roi", "rect.txt", "rect.ROI", ".roi", "selection"];

// ---------------------------------------------------------------- the driver

var envRows = [];
function env(key, value) { envRows.push([key, cell(value)]); }

/** One `saveRoi` on its own `Run$_` thread, with `path=` answering the chooser.
 *
 *  Returns `{threw, message, started, timedOut, log}`. The caller reads the file and the
 *  selection itself — this only runs the row. */
function driveOnce(imp, target, label) {
    var options = "path=[" + target.getAbsolutePath().replace(/\\/g, "/") + "]";
    var captured = new ByteArrayOutputStream();
    var originalOut = JSystem.out;
    var result = {threw: null, message: null, started: false};

    var body = new (Java.extend(JRunnable))({
        run: function () {
            try {
                Macro.setOptions(options);
                if (Macro.getOptions() === null || Macro.getOptions().indexOf("path=") < 0)
                    throw "GUARD: this thread has no path= in its macro options";
                result.started = true;
                new RoiWriter().saveRoi(imp);
            } catch (e) {
                result.threw = "" + e;
                // The **message** beside the full spelling, because the class is the one
                // cell no port can match: `:38`'s `IllegalArgumentException` has no Python
                // counterpart and `ij1/binary_processor.py:241` fixes the translation as
                // `ValueError`. So `message` is graded and `threw` is recorded.
                result.message = (e !== null && typeof e.getMessage === "function")
                    ? "" + e.getMessage() : ("" + e);
            } finally {
                Macro.setOptions(null);
            }
        }
    });

    var thread = new JThread(body, "Run$_roiw_" + label);
    JSystem.setOut(new PrintStream(captured, true, "UTF-8"));
    try {
        thread.start();
        thread.join(TIMEOUT_MS);
        result.timedOut = thread.isAlive();
    } finally {
        JSystem.setOut(originalOut);
    }
    result.log = captured.toString("UTF-8");
    return result;
}

/** The file as `[bytes, md5, hex]`, or the absent triple. */
function readBlob(target) {
    if (!target.exists()) return [-1, "<null>", "<null>"];
    var bytes = Files.readAllBytes(Paths.get(target.getAbsolutePath()));
    return [bytes.length, md5(bytes), hex(bytes)];
}

function runOneCase(spec) {
    var imp = new ImagePlus(TITLE, new ByteProcessor(WIDTH, HEIGHT));
    var roi = makeRoi(spec.roi);
    if (roi !== null) imp.setRoi(roi);
    var target = new JFile(OUT_DIR, spec.fname);
    if (target.exists()) target["delete"]();

    var row = {"case": spec.name, roi: spec.roi, fname: spec.fname};
    // `imp.getRoi()` and never the local — `:51` renames whatever the image holds, and
    // `ImagePlus.setRoi` is entitled to clone (`ImagePlus.java:2068-2070`). It does not, for
    // a freshly built selection whose `getImage()` is null, and reading it back is how that
    // stays a fact rather than an assumption.
    var held = imp.getRoi();
    row.name0 = held === null ? "<null>" : (held.getName() === null ? "<null>"
                                            : held.getName());
    row.roi0 = roiDescription(held);

    var first = driveOnce(imp, target, spec.name + "_1");
    if (first.timedOut) {
        row.outcome = "TIMEOUT";
        return {row: row, timedOut: true};
    }
    row.outcome = first.threw === null ? (first.started ? "OK" : "NOTRUN") : "THREW";
    row.threw = first.threw;
    row.message = first.message;
    var blob1 = readBlob(target);
    row.bytes1 = blob1[0];
    row.md51 = blob1[1];
    row.hex1 = blob1[2];
    held = imp.getRoi();
    row.name1 = held === null ? "<null>" : (held.getName() === null ? "<null>"
                                            : held.getName());
    row.roi1 = roiDescription(held);

    // The second save, of the **same untouched selection to the same path**. Nothing about
    // the image, the file or the options changes between the two; what changes is `:51`,
    // which ran in between.
    var second = driveOnce(imp, target, spec.name + "_2");
    if (second.timedOut) {
        row.outcome = "TIMEOUT2";
        return {row: row, timedOut: true};
    }
    var blob2 = readBlob(target);
    row.bytes2 = blob2[0];
    row.md52 = blob2[1];
    row.hex2 = blob2[2];
    held = imp.getRoi();
    row.name2 = held === null ? "<null>" : (held.getName() === null ? "<null>"
                                            : held.getName());
    row.roi2 = roiDescription(held);
    row.log = first.log + second.log;
    return {row: row, timedOut: false};
}

/** `sd.getFileName()` for one basename, driven the way a case is driven. */
function saveDialogName(fname) {
    var target = new JFile(OUT_DIR, fname);
    var options = "path=[" + target.getAbsolutePath().replace(/\\/g, "/") + "]";
    var answer = {name: null};
    var body = new (Java.extend(JRunnable))({
        run: function () {
            try {
                Macro.setOptions(options);
                var sd = new SaveDialog("Save Selection...", TITLE, ".roi");
                answer.name = sd.getFileName();
            } finally {
                Macro.setOptions(null);
            }
        }
    });
    var thread = new JThread(body, "Run$_roiw_sd");
    thread.start();
    thread.join(TIMEOUT_MS);
    if (thread.isAlive()) return "TIMEOUT";
    return answer.name;
}

// ---------------------------------------------------------------- run

OUT_DIR.mkdirs();

env("ij.version", IJ.getVersion());
env("ij.instance", IJ.getInstance());
env("ij.headless", java.awt.GraphicsEnvironment.isHeadless());
env("file.encoding", JSystem.getProperty("file.encoding"));
env("prefs.use.jfilechooser", Prefs.useJFileChooser);
env("title", TITLE);

// **Recorded and not graded**, because both are this JVM's rather than ij1's: `setGroup`
// reads a Glasbey LUT off the filesystem and falls back to `Roi.getColor()` when it is
// absent, which under `jjs` at the repo root it always is. The two cells together are that
// fallback, said out loud — `groupcolor == roicolor` is the shape of a LUT that was not
// found, and the `group` specimen pins its own colour so no graded cell depends on it.
env("roicolor", colourString(Roi.getColor()));
var groupProbe = new Roi(0, 0, 4, 4);
groupProbe.setGroup(7);
env("groupcolor", colourString(groupProbe.getStrokeColor()));

var roiKinds = ["rect", "rectsub", "oval", "poly", "polyf", "polyline", "line", "linef",
                "point", "named", "props", "group", "stroke", "fill", "linefill", "czt",
                "position", "corner", "huge"];
for (var k = 0; k < roiKinds.length; k++) {
    var probe = makeRoi(roiKinds[k]);
    env("roi." + roiKinds[k], roiDescription(probe));
    env("attrs." + roiKinds[k], attrDescription(probe));
}

for (var s = 0; s < SD_NAMES.length; s++)
    env("sdname." + SD_NAMES[s], saveDialogName(SD_NAMES[s]));

var COLUMNS = ["case", "roi", "fname", "outcome", "threw", "message",
               "name0", "roi0",
               "bytes1", "md51", "hex1", "name1", "roi1",
               "bytes2", "md52", "hex2", "name2", "roi2", "log"];

var rows = [];
var timedOut = 0;
for (var i = 0; i < CASES.length; i++) {
    var outcome = runOneCase(CASES[i]);
    rows.push(outcome.row);
    if (outcome.timedOut) {
        timedOut++;
        break;
    }
}

env("threads.timed.out", timedOut);
//: **`windows.open` counts *showing* windows, not constructed ones.** Nothing in this class
//: constructs a `java.awt.Window` at all — `SaveDialog` returns from its constructor before
//: it builds one and there is no `GenericDialog` on either side of it — so the raw count is
//: expected to be zero. `isShowing()` is what `--measure` refuses a non-zero in.
var showing = 0;
var allWindows = java.awt.Window.getWindows();
for (var w = 0; w < allWindows.length; w++)
    if (allWindows[w].isShowing()) showing++;
env("windows.open", showing);
env("frames.up", java.awt.Frame.getFrames().length);
env("cases", CASES.length);
env("rows", rows.length);

function write(file, text) {
    var writer = new OutputStreamWriter(new FileOutputStream(file), "UTF-8");
    writer.write(text);
    writer.flush();
    writer.close();
}

var lines = [COLUMNS.join("\t")];
for (var r = 0; r < rows.length; r++) {
    var out = [];
    for (var j = 0; j < COLUMNS.length; j++)
        out.push(cell(rows[r][COLUMNS[j]]));
    lines.push(out.join("\t"));
}
write(new JFile(WAYFINDER, "roi-writer-reference.tsv"), lines.join("\n") + "\n");

var envLines = ["key\tvalue"];
for (var e = 0; e < envRows.length; e++)
    envLines.push(envRows[e][0] + "\t" + envRows[e][1]);
write(new JFile(WAYFINDER, "roi-writer-env.tsv"), envLines.join("\n") + "\n");

JSystem.out.println("roi_writer_reference: " + rows.length + " row(s), "
    + timedOut + " timed out, " + showing + " window(s) showing");
if (timedOut > 0) {
    JSystem.out.flush();
    java.lang.Runtime.getRuntime().halt(1);
}
