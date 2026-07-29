// What the team's own Fiji makes of importing one channel of the z-stack folder
// and projecting it, for every one of `ZProjector`'s six methods.
//
// Run:
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//        --run tools/zproject_reference.js
//
// Writes four files into `build/zproject-reference/`, which
// `tools/zproject_survey.py` reads back. Findings in
// `docs/wayfinder/z-projection.md` (#35).
//
//   zproject-reference.tsv  one row per projection method
//   zproject-source.tsv     one row per source plane, in Fiji's own order
//   zproject-probes.tsv     the arithmetic at fixed coordinates, checkable by hand
//   zproject-quirks.tsv     what/input/result facts the findings rest on
//
// THE WHOLE CLICK PATH, NOT THE TWO STATIC HELPERS
// -----------------------------------------------
// Both plugins have a scripting entry point that skips the dialog --
// `FolderOpener.open(path, options)` (`:73-90`) and `ZProjector.run(imp, method)`
// (`:68`). Neither is the door a menu click opens, and the difference is not
// cosmetic: the click path goes through `showDialog()`, which is where the
// options string is rewritten (`open=` to `dir=`, `file=` to `filter=`,
// `FolderOpener.java:553-560`), where the *dialog's* defaults rather than the
// field initialisers apply, and where `ZProjector` writes
// `Prefs.set("zproject.method", method)` (`ZProjector.java:172`). So this drives
// `IJ.run("Image Sequence...", ...)` and `IJ.run(imp, "Z Project...", ...)`, the
// same as `tools/convert_reference.js` drives `IJ.run(imp, "8-bit", "")`.
//
// A MACRO-MODE CHECKBOX DEFAULTS TO *OFF*, WHICH DECIDES THE SORT
// -------------------------------------------------------------
// `Sort names numerically` is initialised true (`FolderOpener.java:25`) and the
// dialog a teammate sees has it ticked. Under macro options a checkbox is read by
// `gd.getNextBoolean()`, which is true only if its key is **present in the
// options string** -- so an options string that omits `sort` silently imports
// with the sort *off*, which is not what the dialog shows. This run passes `sort`
// explicitly and records both orders so the difference is on the record rather
// than assumed.
//
// WHY THE PREFS RULE STOPS BEING HYGIENE HERE
// ------------------------------------------
// `Z Project...` calls `Prefs.set(METHOD_KEY, method)` on every run
// (`ZProjector.java:172`), so this script *mutates* the preference the team's
// value of `.zproject.method=1` lives in -- six times, ending on 5 (Median). That
// only stays in memory because `Runtime.getRuntime().halt(0)` bypasses ij1's
// `quit()`, which is what would call `Prefs.savePreferences()`. Every earlier
// reference script called halt(0) as a precaution; this is the first one where a
// normal exit would actually overwrite a value the repo has committed. The prefs
// value is read back after every projection so the mutation is measured, not
// inferred.
//
// A STEP LOG AND A WATCHDOG
// ------------------------
// As `tools/convert_reference.js`: `IJ.log` goes to a Log window nobody sees in a
// scripted run, so every step appends to `zproject-log.txt` and flushes, and a
// daemon watchdog halts the JVM if the run overruns and writes where it had got
// to. A `FileWriter` that only flushes on `close()` has already cost one
// five-minute launch that wrote 0 bytes.
//
// The Log *window* is still read, on purpose: `FolderOpener` reports a file it
// skips with `IJ.log(name + ": wrong size; ...")` (`FolderOpener.java:300`) and
// nothing else records that it happened. See the header of step 2.

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var WindowManager = Java.type("ij.WindowManager");
var Prefs = Java.type("ij.Prefs");
var FolderOpener = Java.type("ij.plugin.FolderOpener");
var ZProjector = Java.type("ij.plugin.ZProjector");
var StringSorter = Java.type("ij.util.StringSorter");
var FileSaver = Java.type("ij.io.FileSaver");
var MessageDigest = Java.type("java.security.MessageDigest");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var Arrays = Java.type("java.util.Arrays");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var System = Java.type("java.lang.System");
var FileInputStream = Java.type("java.io.FileInputStream");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var BufferedReader = Java.type("java.io.BufferedReader");

var REPO = "F:/PyFiji";
var FILTER = "green_cam0";
var OUT = REPO + "/build/zproject-reference";
var WATCHDOG_MS = 900000;

// ---------------------------------------------------------------- the fixture
// The slice's own folder, from `docs/wayfinder/first-milestones.md`. It is the team's
// private specimen folder, which no checkout carries and which used to be written out
// here as an absolute path under one teammate's home directory. Two doors, in the order
// `tools/fixture.py` tries them: `PYFIJI_FIXTURE_DIR` in the environment, then the
// first real line of `<repo>/fixture.local`.
//
// Spelled out inline rather than `load()`ed from one place: every generator in this
// directory is deliberately standalone, and a shared include is one more way to lose a
// five-minute launch. It throws here, before Fiji opens anything -- a run that measures
// a null path writes a file that looks full and says nothing, which measuring.md counts
// as the worst outcome available.
//
// Still absolute once resolved, because Fiji runs a script with its own install
// directory as the working directory -- a relative path here lands in `Fiji.app/build`.
var SPECIMEN = "zstack_Y65p498_bottom_fine_1000exposures-20260714T234213Z-1-001/" +
    "zstack_Y65p498_bottom_fine_1000exposures";

function firstLine(path) {
    if (!new File(path).exists()) return null;
    // UTF-8 explicitly: a `FileReader` would read this box's windows-1252, and a path
    // with one non-ASCII character would arrive mangled and merely "not found".
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(path), "UTF-8"));
    try {
        var line;
        while ((line = br.readLine()) !== null) {
            var s = String(line).replace(/^\s+|\s+$/g, "");
            if (s.length > 0 && s.charAt(0) !== "#") return s;
        }
    } finally {
        br.close();
    }
    return null;
}

function fixtureRoot() {
    var v = System.getenv("PYFIJI_FIXTURE_DIR");
    if (v === null || String(v).length === 0) v = firstLine(REPO + "/fixture.local");
    if (v === null || String(v).length === 0)
        throw "no specimen folder: set PYFIJI_FIXTURE_DIR, or put its path on one " +
              "line in " + REPO + "/fixture.local -- see tools/fixture.py";
    return String(v).replace(/\\/g, "/").replace(/\/+$/, "");
}

var FIXTURE_ROOT = fixtureRoot();
var FOLDER = FIXTURE_ROOT + "/" + SPECIMEN;

// How a path is spelled in anything this script commits. Only the **root** is replaced:
// the specimen's own folder and file names are what `trimTitle` returned and what the
// Log named when a file was skipped, so redacting them would hide a measurement rather
// than a person. `split().join()` and not a regex, because a folder name holding a
// regex metacharacter must not silently fail to redact.
function redact(s) {
    return String(s).replace(/\\/g, "/").split(FIXTURE_ROOT).join("<fixture>");
}

new File(OUT).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/zproject-log.txt"), "UTF-8");
var step = 0;
function say(msg) {
    step++;
    logw.write("[" + step + "] " + msg + "\n");
    logw.flush();          // a throw after this must not lose the line
    print("[" + step + "] " + msg);
}
function trace(e) {
    var sw = new StringWriter();
    var pw = new PrintWriter(sw, true);
    pw.println("" + e);
    try { e.printStackTrace(pw); } catch (ignored) {}
    pw.flush();
    return String(sw).replace(/[\r\n]+/g, " | ");
}

var watchdog = new Thread(function () {
    Thread.sleep(WATCHDOG_MS);
    try {
        logw.write("WATCHDOG: overran " + WATCHDOG_MS + " ms at step " + step + "\n");
        logw.flush();
    } catch (e) {}
    Runtime.getRuntime().halt(3);
});
watchdog.setDaemon(true);
watchdog.start();

var HEX = "0123456789abcdef";
function md5hex(bytes) {
    var d = MessageDigest.getInstance("MD5").digest(bytes);
    var s = "";
    for (var i = 0; i < d.length; i++) {
        var b = d[i] & 0xff;
        s += HEX.charAt(b >> 4) + HEX.charAt(b & 0xf);
    }
    return s;
}

// One plane -> little-endian bytes, matching numpy's `<u2` / `uint8` / `<f4`
// `tobytes()`. The convention is `tools/slice_reference.js`'s, unchanged, so a
// source digest here is comparable with one there. Bulk buffer puts only:
// Nashorn would run a per-sample loop 12.3 million times per plane.
function planeBytes(ip, bitDepth) {
    var px = ip.getPixels();
    var n = ip.getWidth() * ip.getHeight();
    if (bitDepth === 8) return px;
    var bpp = (bitDepth === 16) ? 2 : 4;
    var bb = ByteBuffer.allocate(n * bpp).order(ByteOrder.LITTLE_ENDIAN);
    if (bitDepth === 16) bb.asShortBuffer().put(px);
    else if (bitDepth === 24) bb.asIntBuffer().put(px);
    else bb.asFloatBuffer().put(px);
    return bb.array();
}

function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++) {
        out.push(String(cols[i]).replace(/[\t\r\n]+/g, " "));
    }
    return out.join("\t");
}

var quirks = [tsv(["what", "input", "result"])];
function quirk(what, input, result) { quirks.push(tsv([what, input, result])); }

function writeTsv(name, rows) {
    var w = new OutputStreamWriter(new FileOutputStream(OUT + "/" + name), "UTF-8");
    w.write(rows.join("\n") + "\n");
    w.close();
    say("wrote " + name + "  (" + (rows.length - 1) + " rows)");
}

// ============================================================== step 1
// The file list, stage by stage, through FolderOpener's own static helpers.
//
// `Image Sequence...` narrows `File.list()` in four steps and only the last of
// them is the Filter field. Recording each stage separately is what lets a later
// assertion fail at the stage that is actually wrong, instead of reporting "17
// expected, 18 found" and leaving the reason to archaeology.
//
// `getFilteredList` **nulls entries of the array it is given** (`:668`) and then
// compacts, so every call gets a clone. Passing the live list twice would return
// a shorter answer the second time for reasons that look like a filter bug.
say("step 1: the file list, stage by stage");
try {
    var raw = new File(FOLDER).list();
    quirk("File.list", redact(FOLDER), raw.length + " entries");

    // `Arrays.copyOf`, not `.clone()`: Nashorn does not expose a Java array's
    // `clone()` as a callable JS member, and the failure is a TypeError at the
    // call rather than anything about the data.
    var trimmed = new FolderOpener().trimFileList(Arrays.copyOf(raw, raw.length));
    quirk("FolderOpener.trimFileList", raw.length + " entries",
        (trimmed === null ? "null" : trimmed.length + " kept"));

    var filtered = FolderOpener.getFilteredList(
        Arrays.copyOf(trimmed, trimmed.length), FILTER, "Sequence Reader");
    quirk("getFilteredList", "filter=" + FILTER,
        (filtered === null ? "null" : filtered.length + " kept"));
    quirk("getFilteredList kept", "filter=" + FILTER, Arrays.toString(filtered));

    // The two orders, so the fixture's own insensitivity is on the record. All
    // the z values here are five digits, so a numeric sort and a lexical one
    // agree -- which means this folder cannot catch a PyFiji that gets the sort
    // wrong. Said out loud rather than left as a passing test.
    var numeric = StringSorter.sortNumerically(Arrays.copyOf(filtered, filtered.length));
    var lexical = Arrays.copyOf(filtered, filtered.length);
    Arrays.sort(lexical);
    quirk("StringSorter.sortNumerically", "the filtered list", Arrays.toString(numeric));
    quirk("Arrays.sort", "the filtered list", Arrays.toString(lexical));
    quirk("numeric order == lexical order", "the filtered list",
        Arrays.equals(numeric, lexical));

    // A pair that does distinguish them, since the fixture does not. Four digits
    // against five is the case a real z-series hits as soon as it crosses a power
    // of ten.
    // `Java.to` because Nashorn's JS arrays are not `String[]` and both helpers
    // take one.
    var disc = ["z9000_green_cam0.pgm", "z10000_green_cam0.pgm", "z8000_green_cam0.pgm"];
    var discIn = Arrays.toString(Java.to(disc, "java.lang.String[]"));
    var dn = StringSorter.sortNumerically(Java.to(disc, "java.lang.String[]"));
    var dl = Java.to(disc, "java.lang.String[]");
    Arrays.sort(dl);
    quirk("sortNumerically discriminating", discIn, Arrays.toString(dn));
    quirk("Arrays.sort discriminating", discIn, Arrays.toString(dl));

    // Which names the filter catches beyond the 17 slices. `green_cam0` also
    // matches the deconvolved TIFF, which is a different image at a different
    // size -- so the import is 17 slices because a file was *skipped*, not
    // because the filter selected 17.
    // A regex rather than `String.endsWith`: Nashorn is ES5.1 and does not have it.
    var nonPgm = [];
    for (var i = 0; i < filtered.length; i++) {
        if (!/\.pgm$/.test(String(filtered[i]))) nonPgm.push(filtered[i]);
    }
    quirk("filter matched slices vs files", "filter=" + FILTER,
        filtered.length + " files matched, " + (filtered.length - nonPgm.length) + " are .pgm");
    quirk("filter matches that are not .pgm", "filter=" + FILTER, nonPgm.join(","));
} catch (e1) {
    say("step 1 FAILED: " + trace(e1));
    quirk("step 1", "file list", "THREW " + e1);
}

// ============================================================== step 2
// The import, through the click path.
//
// The Log window is cleared first and read after, because `FolderOpener` reports
// a size mismatch with `IJ.log(...)` (`:300`) and there is no other record of it:
// the returned stack simply has one fewer slice than the filter matched. A
// reference that recorded only the slice count would be recording the *outcome*
// of the skip while leaving PyFiji free to reach 17 slices by filtering harder,
// which passes here and diverges on the next folder.
say("step 2: IJ.run(\"Image Sequence...\") through the dialog's own door");
var imp = null;
try {
    IJ.log("\\Clear");
    var opts = "dir=[" + FOLDER + "] filter=" + FILTER + " sort";
    quirk("options string", "IJ.run(\"Image Sequence...\")", redact(opts));
    var t0 = java.lang.System.currentTimeMillis();
    IJ.run("Image Sequence...", opts);
    var elapsed = java.lang.System.currentTimeMillis() - t0;
    say("  import returned after " + elapsed + " ms");

    imp = WindowManager.getCurrentImage();
    if (imp === null) {
        var ids = WindowManager.getIDList();
        if (ids !== null && ids.length > 0) imp = WindowManager.getImage(ids[0]);
    }
    if (imp === null) throw new Error("no image after the import");

    var logText = IJ.getLog();
    quirk("IJ.getLog after the import", "",
        logText === null ? "(empty)" : String(logText).replace(/[\r\n]+/g, " | "));

    quirk("imported title", "", imp.getTitle());
    quirk("imported stackSize", "", imp.getStackSize());
    quirk("imported dimensions", "",
        imp.getWidth() + "x" + imp.getHeight() + " " + imp.getBitDepth() + "-bit");
    quirk("imported nC,nZ,nT", "",
        imp.getNChannels() + "," + imp.getNSlices() + "," + imp.getNFrames());
    quirk("imported display range", "",
        imp.getDisplayRangeMin() + ".." + imp.getDisplayRangeMax());
    quirk("imported isHyperStack", "", imp.isHyperStack());
    var cal = imp.getCalibration();
    quirk("imported calibration", "",
        cal.pixelWidth + "," + cal.pixelHeight + "," + cal.pixelDepth + "," + cal.getUnit());
    quirk("imported Slice_Label prop", "", "" + imp.getProp("Slice_Label"));
    say("  " + imp.getTitle() + "  " + imp.getWidth() + "x" + imp.getHeight() +
        "x" + imp.getStackSize() + "  " + imp.getBitDepth() + "-bit");
    if (imp.getStackSize() !== 17) {
        say("  WARNING: expected 17 slices, got " + imp.getStackSize());
    }
} catch (e2) {
    say("step 2 FAILED: " + trace(e2));
    quirk("step 2", "the import", "THREW " + e2);
}

// ============================================================== step 3
// The source planes, in the order Fiji put them in.
//
// Listed before the projections and not as a convenience: **a max projection is
// order-independent**, so the projected plane is the same whatever order the
// slices arrived in. Only this list can catch a PyFiji that reads the folder in
// the wrong order, and only a per-plane digest can separate a wrong *read* from a
// wrong *projection*.
say("step 3: the 17 source-plane digests");
var sourceRows = [tsv(["index", "sliceLabel", "shortSliceLabel", "planeMd5"])];
var srcPix = [];
try {
    var st = imp.getStack();

    // The slice-to-file mapping, measured rather than assumed. `FolderOpener`
    // passes the opened image's own title as the slice label
    // (`FolderOpener.java:304,368`), so slice n should name the file it came
    // from -- and that mapping is the only thing in this reference that pins the
    // *order*, since a max projection cannot. The first run of this script came
    // back with every label empty, so the label, the short label and the stack's
    // class all get recorded and whichever is populated is the readable end of it.
    quirk("stack class", "", st.getClass().getName());
    quirk("getSliceLabel(1)", "", "" + st.getSliceLabel(1));
    quirk("getShortSliceLabel(1)", "", "" + st.getShortSliceLabel(1));
    quirk("getSliceLabel(17)", "", "" + st.getSliceLabel(17));
    var probe1 = new (Java.type("ij.io.Opener"))().openTempImage(FOLDER + "/", "z35000_green_cam0.pgm");
    quirk("Opener.openTempImage title", "z35000_green_cam0.pgm",
        probe1 === null ? "null" : probe1.getTitle());

    // Where the imported display range comes from: `FolderOpener` accumulates
    // `ip.getMin()`/`ip.getMax()` across every slice (`:364-365`) and calls
    // `setMinAndMax(min, max)` on the finished stack (`:387`). So it is a global
    // range over all 17 planes, not slice 1's own -- a PyFiji that opens with the
    // first slice's range gets a different number for a structural reason.
    quirk("display range rule", "FolderOpener.java:364-365,387",
        "global min/max across all slices");

    for (var s = 1; s <= imp.getStackSize(); s++) {
        var ip = st.getProcessor(s);
        var lab = st.getSliceLabel(s);
        var shortLab = st.getShortSliceLabel(s);
        sourceRows.push(tsv([s, lab === null ? "" : lab,
            shortLab === null ? "" : shortLab,
            md5hex(planeBytes(ip, imp.getBitDepth()))]));
        srcPix.push(ip.getPixels());     // kept for the probes in step 5
    }
    say("  digested " + (sourceRows.length - 1) + " planes");
} catch (e3) {
    say("step 3 FAILED: " + trace(e3));
    quirk("step 3", "source digests", "THREW " + e3);
}

// ============================================================== step 4
// All six projections.
//
// The ticket asked for Max plus "one method that changes the output type as a
// control". There is no such method for a 16-bit input on the AVG side: the
// float accumulator is converted straight back by `makeOutputImage`
// (`ZProjector.java:550-575`) for AVG, MAX and MIN alike, and only SUM and SD
// return the `FloatProcessor` itself (`:359-368`). Rather than assert that from a
// source read, all six run and the table says which type each lands on. That
// also puts the "one method or all six" decision on evidence.
say("step 4: the six projections");
var METHODS = ZProjector.METHODS;
// The prefix per method, from `makeTitle` (`ZProjector.java:606-616`). Note
// `SD_METHOD` produces **`STD_`**, not `SD_`: the constant's name and the string
// it writes disagree, which is the sort of thing a transcription from memory gets
// wrong. Step 4 looks each title up rather than reading whatever window is newest,
// so a wrong entry here shows up as a miss instead of being silently absorbed.
var PREFIXES = ["AVG_", "MAX_", "MIN_", "SUM_", "STD_", "MED_"];
quirk("ZProjector.METHODS", "", Arrays.toString(METHODS));
quirk("makeTitle prefixes under test", "", PREFIXES.join(","));
quirk("prefs zproject.method before any projection", "", Prefs.get("zproject.method", -1));

// The six full-range projections, and then two over slices 1-2 only.
//
// THE 17-SLICE CASE CANNOT TEST THE ROUNDING RULE
// ---------------------------------------------
// `makeOutputImage` writes `(short)(pixels[i]+0.5f)` (`:568`), which is
// round-half-up. Whether PyFiji reproduces that or uses `np.round` (half to even)
// only matters for a mean whose fractional part is exactly 0.5 -- and the mean of
// **17** integers has a fractional part that is a multiple of 1/17, so it lands on
// 8/17 = 0.4706 or 9/17 = 0.5294 and never on 0.5. The scan in step 5 measures the
// closest approach and gets 0.0294, which is 0.5 - 8/17 exactly.
//
// So the milestone's own stack would pass with either rounding rule, and with a
// float64 accumulator too: the float32 division's error is around 1e-7 relative,
// far too small to cross a boundary 0.0294 away. Two extra cases over an **even**
// slice count put the rule back within reach -- with 2 slices the fractional part
// is 0 or exactly 0.5, so round-half-up fires on about half the image.
var CASES = [];
for (var ci = 0; ci < METHODS.length; ci++) {
    CASES.push({ m: ci, start: 1, stop: 17, key: ["AVG", "MAX", "MIN", "SUM", "SD", "MEDIAN"][ci] });
}
CASES.push({ m: ZProjector.AVG_METHOD, start: 1, stop: 2, key: "AVG@1-2" });
CASES.push({ m: ZProjector.MAX_METHOD, start: 1, stop: 2, key: "MAX@1-2" });
var CASE_KEYS = [];
for (var ck = 0; ck < CASES.length; ck++) CASE_KEYS.push(CASES[ck].key);

quirk("why an even slice count is included", "mean of 17 integers",
    "frac is a multiple of 1/17, so it is never exactly 0.5 and round-half-up never fires");

var refRows = [tsv(["case", "method", "name", "start", "stop", "title", "bitDepth",
    "w", "h", "dispMin", "dispMax", "planeMd5", "prefsAfter", "ms"])];
var projPix = {};    // case key -> the projected pixel array, for the probes
var projBits = {};   // case key -> its bit depth, which decides how to read it
try {
    for (var c = 0; c < CASES.length; c++) {
        var m = CASES[c].m, key = CASES[c].key;
        var name = String(METHODS[m]);

        // Snapshot the open image IDs so the projection can be identified as the
        // *new* one. Looking it up by expected title was wrong: by the time the
        // second AVG runs, `AVG_<name>` already resolves to the first one, so the
        // lookup silently returned the earlier window and recorded its digest
        // under the new case's key -- a wrong reference that looked right.
        var idsBefore = {};
        var idl = WindowManager.getIDList();
        if (idl !== null) for (var b = 0; b < idl.length; b++) idsBefore[idl[b]] = true;

        var mt0 = java.lang.System.currentTimeMillis();
        IJ.run(imp, "Z Project...", "start=" + CASES[c].start + " stop=" + CASES[c].stop +
            " projection=[" + name + "]");
        var mms = java.lang.System.currentTimeMillis() - mt0;

        // Find the projection by its *expected* title rather than by "current
        // image" or by newest window. Two reasons: `IJ.run` sets a thread-local
        // temp current image, so `getCurrentImage()` after the call can still be
        // the source stack; and looking the title up is what turns the prefix
        // table into a measurement. If `STD_` were `SD_`, this reports it as a
        // miss instead of quietly recording whatever window happened to be last.
        // The new window, whatever it ended up called. Its title is then compared
        // against what `makeTitle` is expected to produce -- `PREFIXES[m]` plus the
        // source title, then `WindowManager.makeUniqueName` (`:616`), which appends
        // `-1` when the name is already taken. That comparison is the measurement;
        // finding the window is not allowed to depend on it.
        var proj = null, idl2 = WindowManager.getIDList();
        if (idl2 !== null) {
            for (var k = 0; k < idl2.length; k++) {
                if (!idsBefore[idl2[k]]) { proj = WindowManager.getImage(idl2[k]); break; }
            }
        }
        var base = PREFIXES[m] + imp.getTitle();
        quirk("makeTitle", key, proj === null ? "NO NEW WINDOW (expected " + base + ")"
            : proj.getTitle() + (String(proj.getTitle()) === base ? "" : "  [uniquified from " + base + "]"));
        if (proj === null) {
            refRows.push(tsv([key, m, name, CASES[c].start, CASES[c].stop,
                "NO PROJECTION", "", "", "", "", "", "", "", mms]));
            say("  " + key + ": no projection window appeared");
            continue;
        }
        var pbd = proj.getBitDepth();
        var ppx = proj.getProcessor();
        refRows.push(tsv([key, m, name, CASES[c].start, CASES[c].stop,
            proj.getTitle(), pbd, proj.getWidth(), proj.getHeight(),
            proj.getDisplayRangeMin(), proj.getDisplayRangeMax(),
            md5hex(planeBytes(ppx, pbd)),
            Prefs.get("zproject.method", -1), mms]));
        projPix[key] = ppx.getPixels();
        projBits[key] = pbd;
        say("  " + key + " -> " + proj.getTitle() + "  " + pbd + "-bit  range=" +
            proj.getDisplayRangeMin() + ".." + proj.getDisplayRangeMax() +
            "  (" + mms + " ms)");

        // Save Max and Average as real files: the strongest reference for "what
        // does ij1 produce" is a file ij1 has just written, and these two are the
        // ones the milestone's own path and its rounding rule turn on. They go to
        // build/, which is gitignored -- 25 MB each, and the digest above is what
        // travels.
        if (key === "MAX" || key === "AVG") {
            var ok = new FileSaver(proj).saveAsTiff(OUT + "/" + proj.getTitle() + ".tif");
            quirk("FileSaver.saveAsTiff", proj.getTitle(), ok);
        }
        // Deliberately left open. `ImagePlus.close()` flushes, which drops the
        // processor the probes in step 5 still have to read, and the six prefixes
        // differ so `WindowManager.makeUniqueName` never appends a `-1` that
        // would make the recorded titles depend on the order this loop ran in.
    }
} catch (e4) {
    say("step 4 FAILED: " + trace(e4));
    quirk("step 4", "the projections", "THREW " + e4);
}

// ============================================================== step 5
// The arithmetic at fixed coordinates, checkable by hand.
//
// A digest says "different" and nothing else. `tools/convert_reference.js`
// established that a reference row also carries probe pixels; for a projection
// the probe is the whole ray -- the 17 input values at one coordinate, and what
// each method made of them. That is what distinguishes a rounding rule from a
// wrong reduction, and it is the only part of this reference a person can check
// without a computer.
//
// Coordinates come from a strided scan that keeps the *extremes* it finds rather
// than the first few pixels that qualify. The first version of this took the first
// four matches and got four adjacent background pixels all reading 254-256, which
// is a probe set that cannot distinguish anything. So the scan runs to the end and
// keeps the pixel closest to the AVG rounding boundary, the widest ray, and the
// brightest, plus four positions fixed at fifths of the image so the set is not
// only extremes.
//
// The rounding boundary is the one worth hunting. `AverageIntensity` accumulates
// into a **float32** array and `postProcess` divides by a **float32**
// (`ZProjector.java`, AverageIntensity), then `makeOutputImage` writes
// `(short)(pixels[i]+0.5f)` (`:568`) -- a float32 division, round-half-up, and a
// truncating cast. A PyFiji that accumulates in float64, or that uses `np.round`
// (which rounds half to even), diverges exactly at fractional part 0.5. Whether
// any pixel in this image actually sits there is a question about the *data*, so
// it is measured; the full-image version of the check belongs in
// `tools/zproject_survey.py`, where numpy can afford all 12.3 million pixels.
//
// The stride keeps this to a few hundred thousand JS iterations. A full scan would
// be 209 million and Nashorn is not the tool for that.
say("step 5: probe coordinates and their rays");
var probeRows = [tsv(["x", "y", "why", "argmaxSlice", "spread", "meanF64", "meanF32",
    "avgF64Rounded", "mean2F64", "inputs"].concat(CASE_KEYS))];
try {
    var W = imp.getWidth(), H = imp.getHeight(), N = srcPix.length;

    // Exact float32 narrowing: writing a JS number into a Java `float[]` rounds
    // it to float32, and reading it back returns that value as a double. This is
    // how ij1's arithmetic is reproduced rather than approximated.
    var f1 = Java.to([0], "float[]");
    function f32(x) { f1[0] = x; return f1[0]; }

    // ij1's own AVG, step for step.
    function ij1Avg(ray) {
        var acc = 0;
        for (var i = 0; i < ray.length; i++) acc = f32(acc + ray[i]);
        var mean = f32(acc / f32(ray.length));
        return { mean: mean, out: Math.floor(f32(mean + 0.5)) };
    }

    var STRIDE = 1499;                       // coprime with the row length
    var bestBoundary = -1, bestBoundaryD = 9, bestSpread = -1, bestSpreadV = -1;
    var brightest = -1, brightestV = -1, nearBoundaryCount = 0, sampled = 0;
    var oddPair = -1, oddPairCount = 0;
    for (var idx = 0; idx < W * H; idx += STRIDE) {
        var mx = -1, mn = 65536, sum = 0;
        for (var p = 0; p < N; p++) {
            var v = srcPix[p][idx] & 0xffff;
            sum += v;
            if (v > mx) mx = v;
            if (v < mn) mn = v;
        }
        sampled++;
        // An odd two-slice sum means the two-slice mean ends in .5, which is the
        // only place round-half-up and round-half-even disagree.
        if ((((srcPix[0][idx] & 0xffff) + (srcPix[1][idx] & 0xffff)) & 1) === 1) {
            oddPairCount++;
            if (oddPair < 0) oddPair = idx;
        }
        var frac = (sum / N) - Math.floor(sum / N);
        var d = Math.abs(frac - 0.5);
        if (d < 0.01) nearBoundaryCount++;
        if (d < bestBoundaryD) { bestBoundaryD = d; bestBoundary = idx; }
        if (mx - mn > bestSpreadV) { bestSpreadV = mx - mn; bestSpread = idx; }
        if (mx > brightestV) { brightestV = mx; brightest = idx; }
    }
    quirk("probe scan", "stride=" + STRIDE, sampled + " pixels sampled");
    quirk("pixels within 0.01 of the AVG rounding boundary", sampled + " sampled",
        nearBoundaryCount);
    quirk("closest sampled pixel to the rounding boundary", "|frac-0.5|", bestBoundaryD);
    quirk("sampled pixels whose 2-slice mean ends in .5", sampled + " sampled", oddPairCount);

    var picked = [[bestBoundary, "closest to the 17-slice AVG rounding boundary"],
                  [oddPair, "2-slice mean ends in .5, so AVG@1-2 must round half up"],
                  [bestSpread, "widest ray (" + bestSpreadV + ")"],
                  [brightest, "brightest (" + brightestV + ")"]];
    for (var g = 1; g <= 4; g++) {
        picked.push([Math.floor(W * H * g / 5), "fixed at " + g + "/5 of the image"]);
    }

    var seen = {};
    for (var q = 0; q < picked.length; q++) {
        var i2 = picked[q][0];
        if (i2 < 0 || seen[i2]) continue;
        seen[i2] = true;
        var x = i2 % W, y = Math.floor(i2 / W);
        var vals = [], sum2 = 0, mx2 = -1, mn2 = 65536, mxs2 = -1;
        for (var p2 = 0; p2 < N; p2++) {
            var v2 = srcPix[p2][i2] & 0xffff;
            vals.push(v2); sum2 += v2;
            if (v2 > mx2) { mx2 = v2; mxs2 = p2 + 1; }
            if (v2 < mn2) mn2 = v2;
        }
        var a = ij1Avg(vals);
        var outs = [];
        for (var ck2 = 0; ck2 < CASE_KEYS.length; ck2++) {
            var k2 = CASE_KEYS[ck2];
            if (projPix[k2] === undefined) { outs.push(""); continue; }
            // The bit depth decides how to read it, not the value's shape: a
            // 16-bit plane is a signed `short[]` that has to be masked back to
            // unsigned, and a 32-bit one is a `float[]` taken as it is. Guessing
            // from whether the number looks integral gets SUM wrong, whose float
            // values are whole numbers.
            outs.push(projBits[k2] === 16 ? (projPix[k2][i2] & 0xffff) : projPix[k2][i2]);
        }
        // The two-slice mean as well, since that is the one whose fractional part
        // can be exactly 0.5 and so the one the `AVG@1-2` column has to round.
        probeRows.push(tsv([x, y, picked[q][1], mxs2, mx2 - mn2, sum2 / N, a.mean,
            Math.floor(sum2 / N + 0.5), (vals[0] + vals[1]) / 2,
            vals.join(",")].concat(outs)));
    }
    say("  " + (probeRows.length - 1) + " probe rows");
} catch (e5) {
    say("step 5 FAILED: " + trace(e5));
    quirk("step 5", "probes", "THREW " + e5);
}

// ============================================================== step 6
say("step 6: writing the reference");
try {
    writeTsv("zproject-reference.tsv", refRows);
    writeTsv("zproject-source.tsv", sourceRows);
    writeTsv("zproject-probes.tsv", probeRows);
    quirk("prefs zproject.method at exit", "", Prefs.get("zproject.method", -1));
    quirk("exit", "", "halt(0) -- prefs never written to disk");
    writeTsv("zproject-quirks.tsv", quirks);
} catch (e6) {
    say("step 6 FAILED: " + trace(e6));
}

say("done");
logw.close();

// halt, not quit -- see the header. `quit()` would call Prefs.savePreferences()
// and overwrite the team's .zproject.method=1 with whatever the last projection
// left behind.
Runtime.getRuntime().halt(0);
