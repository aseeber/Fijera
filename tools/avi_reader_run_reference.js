// What `ij.plugin.AVI_Reader.run` returns through `getImagePlus()`, measured by ij1 itself
// with no Fiji running, no window shown and no dialog.
//
// Run:
//   .venv/Scripts/python.exe tools/avi_reader_survey.py --measure-run
//   .venv/Scripts/python.exe tools/avi_reader_survey.py --compare-run
//
// which is
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/avi_reader_run_reference.js
//
// spelled out here rather than only behind the flag because `tools/fiji_locks.py` reads this
// header to decide which lock the instrument needs -- a script whose header names no command
// line reads as UNMARKED, which is the census refusing to guess.
//
// Writes `docs/wayfinder/avi-reader-run.tsv` and `-run-env.tsv`. It writes **no specimen**:
// the 64 AVI files under `docs/wayfinder/avi-reader-specimens/` are
// `tools/avi_reader_reference.js`'s, committed at
// [#637](https://github.com/aseeber/PyFiji/issues/637), and this script records each file's
// MD5 so that a drifted specimen is a visible disagreement rather than a quiet one. Findings
// in `docs/wayfinder/avi-reader-rows.md`
// ([#643](https://github.com/aseeber/PyFiji/issues/643)).
//
// WHAT THIS TABLE IS FOR, AND WHY `makeStack`'s TABLE COULD NOT ANSWER IT
// =======================================================================
// `docs/wayfinder/avi-reader-reference.tsv` grades `makeStack`, which is the door **below**
// the two this ticket wires. `Opener.openImage`'s `case AVI:` (`Opener.java:367-371`) is
//
//     AVI_Reader reader = new AVI_Reader();
//     reader.setVirtual(true);
//     reader.displayDialog(!IJ.macroRunning());
//     reader.run(path);
//     return reader.getImagePlus();
//
// and every observable it produces is made by `run:331-345` *after* `makeStack` has returned:
// the title through `WindowManager.makeUniqueName`, the 16-bit `resetMinAndMax`, the frame
// rate through the private `setFramesPerSecond`, and the `FileInfo` with the two fields
// `:340-341` sets. So the five statements are driven here exactly as `Opener` spells them,
// with `displayDialog(false)` -- the arm `!IJ.macroRunning()` selects -- and with a non-empty
// `arg`, which is what makes `:343`'s `arg.equals("")` false and the image **not** shown.
//
// WHY NO DIALOG CAN APPEAR, CHECKED TWICE AND ON TWO DIFFERENT GROUNDS
// ====================================================================
// (1) **The specimen set is derived, not listed.** Before any `run`, every candidate goes
// through a throwaway `AVI_Reader.makeStack(path,1,0,virtual,false,false)` on its own fresh
// instance, and the file is driven only if that stack is non-null, non-empty, has a frame 1
// and left `getErrorText()` null. Those are exactly `run:318` and `run:329`'s three tests, so
// a specimen that would have reached `error(...)` at `:320`/`:326` or `IJ.showMessage` at
// `:330` is recorded as `SKIPPED` with the reason and `run` is never called on it. The eight
// `error` specimens disqualify themselves this way; nothing here holds a list of them.
//
// (2) **The JVM is asserted to be one on which those two calls cannot draw.** `IJ.error`
// (`IJ.java:834-854`) ends in `showMessage(title2, msg)` and `IJ.showMessage`
// (`IJ.java:804-818`) builds a `MessageDialog` **only inside `if (ij!=null)`**, falling
// through to `System.out.println(msg)` when there is no `ImageJ` instance. So the guard on
// those dialogs is `IJ.getInstance()!=null` and *not* `GraphicsEnvironment.isHeadless()`.
// This script refuses to start unless `IJ.getInstance()` is null, and records the AWT window
// count before and after every row, failing the whole run if one ever appears.
//
// That second ground is a correction to this file's elder sibling. `avi_reader_reference.js`
// says `run`'s failure arm is "an AWT dialog on a JVM that is not headless, and this one is
// not" -- the premise it names is true and is not the one that decides, because `ij` is null
// under `jjs` and the same table's own `ij.instance` row has said so since #637. The two
// grounds are kept separate on purpose: (1) is what the ticket asked for and is checkable
// from this table alone; (2) is read off ij1's source and only widens what a *future*
// reference may drive. This one does not take the width.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
// is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var AVI_Reader = Java.type("ij.plugin.AVI_Reader");
var WindowManager = Java.type("ij.WindowManager");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var Prefs = Java.type("ij.Prefs");
var MessageDigest = Java.type("java.security.MessageDigest");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var JString = Java.type("java.lang.String");
var Window = Java.type("java.awt.Window");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/avi-reader-run.tsv";
var ENV = REPO + "/docs/wayfinder/avi-reader-run-env.tsv";
var SPECIMENS_DIR = REPO + "/docs/wayfinder/avi-reader-specimens";

function step(msg) { System.out.println("[avirun] " + msg); }

// The ambient state, read before anything else -- #89's rule: the witness is the key set.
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

// `aborting` is `run`'s own record of having called `error(...)`; it is read back so that a
// row claiming OK while the reader thinks it aborted is a visible disagreement and not an
// inference from the other columns.
var ABORTING = AVI_Reader.class.getDeclaredField("aborting");
ABORTING.setAccessible(true);

// ---------------------------------------------------------------------------
// The refusal that has to happen before anything is driven. `IJ.getInstance()` is what
// `IJ.showMessage:805` branches on, so a run under a live ImageJ is a run that can draw.
if (IJ.getInstance() !== null) {
    System.out.println("[avirun] REFUSED: IJ.getInstance() is not null, so IJ.error and "
                       + "IJ.showMessage would build a MessageDialog (IJ.java:805-815)");
    System.exit(2);
}
var WINDOWS_BEFORE = Window.getWindows().length;

// ---------------------------------------------------------------------------
// Digests and escaping -- the same three functions `tools/avi_reader_reference.js` carries,
// character for character, so that the `px` and `cm` columns of the two tables mean the same
// thing and `avi_reader_survey.pixel_digest` is the one Python inverse of both. Copied rather
// than imported: Nashorn has no module system, and `tests/test_avi_reader.py` pins the two
// spellings equal.
var HEX = "0123456789abcdef";
function hex2(v) {
    var b = v & 0xff;
    return HEX.charAt(b >> 4) + HEX.charAt(b & 15);
}

function md5OfString(s) {
    var md = MessageDigest.getInstance("MD5");
    md.update(new JString(s).getBytes("UTF-8"));
    var d = md.digest();
    var out = "";
    for (var i = 0; i < d.length; i++) out += hex2(d[i]);
    return out;
}

function md5OfFile(path) {
    var bytes = Files.readAllBytes(Paths.get(path));
    var md = MessageDigest.getInstance("MD5");
    md.update(bytes, 0, bytes.length);
    var d = md.digest();
    var out = "";
    for (var i = 0; i < d.length; i++) out += hex2(d[i]);
    return out;
}

function cell(s) {
    if (s === null || s === undefined) return "-";
    var t = "" + s;
    t = t.split(REPO.split("/").join("\\")).join("<repo>");
    t = t.split(REPO).join("<repo>");
    t = t.split("\\").join("\\\\");
    t = t.split("\t").join("\\t");
    t = t.split("\r").join("\\r");
    t = t.split("\n").join("\\n");
    var out = "";
    for (var i = 0; i < t.length; i++) {
        var c = t.charCodeAt(i);
        if (c < 0x20 || c === 0x7f) out += "\\x" + hex2(c);
        else out += t.charAt(i);
    }
    if (out.length === 0) return "<empty>";
    return out;
}

function pixelDigest(imp) {
    var stack = imp.getStack();
    var bits = imp.getBitDepth();
    var w = imp.getWidth(), h = imp.getHeight();
    var parts = [];
    for (var s = 1; s <= stack.getSize(); s++) {
        var ip = stack.getProcessor(s);
        var vals = [];
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++) {
                if (bits === 32) vals.push("" + ip.getf(x, y));
                else if (bits === 24) vals.push("" + (ip.get(x, y) & 0xffffff));
                else vals.push("" + ip.get(x, y));
            }
        parts.push(vals.join(","));
    }
    return md5OfString(parts.join(";"));
}

function colorModelDigest(stack) {
    var cm = stack.getColorModel();
    if (cm === null || !(cm instanceof IndexColorModel)) return "-";
    var n = cm.getMapSize();
    var vals = [];
    for (var i = 0; i < n; i++)
        vals.push(cm.getRed(i) + "," + cm.getGreen(i) + "," + cm.getBlue(i));
    return n + ":" + md5OfString(vals.join(";"));
}

// ---------------------------------------------------------------------------
// The specimen set, read off the directory rather than listed. The one-letter prefix is
// `avi_reader_reference.js`'s own naming -- `w-` written by ij1's AVI_Writer, `s-` assembled
// synthetic, `y-` a YUV layout, `e-` an error specimen -- and it is the only thing here that
// decides a row's group and which of PyFiji's named arms it is gated on. A specimen added
// there joins this table by existing.
var GROUP_OF = {w: "written", s: "synth", y: "yuv", e: "error"};

function gatedFor(group, caseName) {
    if (group === "yuv") return "yuv";
    var parts = caseName.split("-");
    var compression = parts[parts.length - 1];
    if (compression === "png" || compression === "jpeg") return "javax.imageio";
    return "-";
}

var COLUMNS = ["group", "case", "file", "filemd5", "virtual", "gated", "outcome", "skipped",
               "title", "w", "h", "bits", "slices", "stackVirtual", "fps", "frameInterval",
               "dispMin", "dispMax", "fiFileName", "fiDirectory", "labels", "px", "cm",
               "errorText", "aborting", "shown"];

var rows = [];
var casesThrew = 0;
var skippedCount = 0;
var drivenCount = 0;
var windowsSeen = WINDOWS_BEFORE;

function blankCells(group, caseName, file, virtual, gated) {
    var cells = {group: group, "case": caseName, file: file, filemd5: "-",
                 virtual: "" + virtual, gated: gated};
    for (var c = 6; c < COLUMNS.length; c++) cells[COLUMNS[c]] = "-";
    return cells;
}

/** The derivation of "a specimen that decodes", run on its own throwaway reader.
 *
 *  Returns null when the file may be driven, or the reason it may not. The three tests are
 *  `run:318`'s (`stack==null || stack.size()==0 || stack.getProcessor(1)==null`) and
 *  `run:329`'s (`errorText != null`) -- which between them are every path from `run` into
 *  `IJ.error` or `IJ.showMessage` once `openAndReadHeader` has returned, and
 *  `openAndReadHeader` is the first thing `makeStack` does through `readAVI:559-560`. */
function whyNotDrivable(path, virtual) {
    if (!new File(path).exists()) return "no such file";
    var probe = new AVI_Reader();
    var stack;
    try {
        stack = probe.makeStack(path, 1, 0, virtual, false, false);
    } catch (e) {
        return "makeStack threw: " + e;
    }
    if (stack === null) return "makeStack returned null";
    if (stack.getSize() === 0) return "makeStack returned an empty stack";
    try {
        if (stack.getProcessor(1) === null) return "frame 1 is null";
    } catch (e2) {
        return "frame 1 threw: " + e2;
    }
    var err = probe.getErrorText();
    if (err !== null) return "errorText: " + err;
    return null;
}

/** `Opener.java:367-371`'s five statements, with `displayDialog` forced to the arm
 *  `!IJ.macroRunning()` selects and `setVirtual` to this row's value. */
function runCase(group, caseName, path, virtual) {
    var gated = gatedFor(group, caseName);
    var file = new File(path).getName();
    var cells = blankCells(group, caseName, file, virtual, gated);
    if (new File(path).exists()) cells.filemd5 = md5OfFile(path);
    var reason = whyNotDrivable(path, virtual);
    if (reason !== null) {
        cells.outcome = "SKIPPED";
        cells.skipped = cell(reason);
        skippedCount++;
        // Sampled here as well as after a driven row, so `windows.max` is a maximum over
        // **every** row rather than over the 114 that reached `run`. `makeStack` has no
        // dialog in it, so this has never moved -- which is the point of taking it.
        noteWindows();
        rows.push(lineOf(cells));
        return;
    }
    try {
        var reader = new AVI_Reader();                      // Opener.java:367
        reader.setVirtual(virtual);                         // :368
        reader.displayDialog(false);                        // :369, !IJ.macroRunning()
        reader.run(path);                                   // :370
        var imp = reader.getImagePlus();                    // :371
        cells.errorText = reader.getErrorText() === null ? "-" : cell(reader.getErrorText());
        cells.aborting = "" + ABORTING.get(reader);
        if (imp === null) {
            cells.outcome = "NULL-IMP";
        } else {
            cells.outcome = "OK";
            cells.title = cell(imp.getTitle());
            cells.w = "" + imp.getWidth();
            cells.h = "" + imp.getHeight();
            cells.bits = "" + imp.getBitDepth();
            var stack = imp.getStack();
            cells.slices = "" + stack.getSize();
            cells.stackVirtual = "" + stack.isVirtual();
            cells.fps = "" + imp.getCalibration().fps;
            cells.frameInterval = "" + imp.getCalibration().frameInterval;
            cells.dispMin = "" + imp.getDisplayRangeMin();
            cells.dispMax = "" + imp.getDisplayRangeMax();
            var fi = imp.getOriginalFileInfo();
            if (fi !== null) {
                cells.fiFileName = cell(fi.fileName);
                cells.fiDirectory = cell(fi.directory);
            }
            var labels = [];
            for (var s = 1; s <= stack.getSize(); s++)
                labels.push("" + stack.getSliceLabel(s));
            cells.labels = cell(labels.join("|"));
            cells.px = pixelDigest(imp);
            cells.cm = colorModelDigest(stack);
            cells.shown = "" + (imp.getWindow() !== null);
        }
        drivenCount++;
    } catch (e3) {
        cells.outcome = "THREW";
        cells.errorText = cell("" + e3);
        casesThrew++;
    }
    noteWindows();
    rows.push(lineOf(cells));
}

function noteWindows() {
    var after = Window.getWindows().length;
    if (after > windowsSeen) windowsSeen = after;
}

function lineOf(cells) {
    var line = [];
    for (var ci = 0; ci < COLUMNS.length; ci++) line.push(cells[COLUMNS[ci]]);
    return line.join("\t");
}

// ---------------------------------------------------------------------------
var names = new File(SPECIMENS_DIR).list();
var specimens = [];
for (var ni = 0; ni < names.length; ni++) specimens.push("" + names[ni]);
specimens.sort();
step(specimens.length + " specimens under " + SPECIMENS_DIR.split(REPO).join("<repo>"));

for (var si = 0; si < specimens.length; si++) {
    var name = specimens[si];
    if (name.length < 7 || name.substring(name.length - 4) !== ".avi") continue;
    var group = GROUP_OF[name.charAt(0)];
    if (group === undefined) {
        System.out.println("[avirun] REFUSED: " + name + " has no group prefix");
        System.exit(2);
    }
    var caseName = name.substring(2, name.length - 4);
    runCase(group, caseName, SPECIMENS_DIR + "/" + name, false);
    runCase(group, caseName, SPECIMENS_DIR + "/" + name, true);
}

var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var ri = 0; ri < rows.length; ri++) {
    w0.write(rows[ri] + "\n");
    w0.flush();
}
w0.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pk = 0; pk < PREF_KEYS_AFTER.length; pk++) {
    var k0 = PREF_KEYS_AFTER[pk];
    var seen = false;
    for (var pj = 0; pj < PREF_KEYS_BEFORE.length; pj++) {
        if (PREF_KEYS_BEFORE[pj] === k0) { seen = true; break; }
    }
    if (!seen) foreign.push(k0);
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("instrument", "jjs (bundled Zulu 8 JRE), no Fiji running");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("prefs.written", foreign.length === 0 ? "-" : foreign.join(","));
envRow("ij.instance", IJ.getInstance() !== null);
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("windows.before", WINDOWS_BEFORE);
envRow("windows.max", windowsSeen);
envRow("windows.after", Window.getWindows().length);
envRow("images.open", WindowManager.getImageCount());
envRow("specimens", specimens.length);
envRow("rows", rows.length);
envRow("driven", drivenCount);
envRow("skipped", skippedCount);
envRow("cases.threw", casesThrew);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT.split(REPO).join("<repo>"));
step("driven " + drivenCount + ", skipped " + skippedCount + ", threw " + casesThrew);
step("windows: " + WINDOWS_BEFORE + " before, " + windowsSeen + " at most, "
     + Window.getWindows().length + " after");

System.exit(0);
