// The reference run for #79: smFRETanalyzer's three stages, inside the team's Fiji, AFK.
//
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/smfret_reference.js
//
// then `python tools/smfret_reference.py --run <the directory this printed>`.
//
// THE DOOR, AND WHY IT IS NOT THE DIALOG.  All three commands are SciJava `Command`s and
// every one of their inputs is a `File` or a boxed number -- there is no `Dataset` and no
// open image, because `inputImageName` is a `File` with `style="open"`.  So
// `CommandService.run(class, true, map)` with EVERY input supplied leaves the input
// harvester nothing to ask for and no dialog opens.  That is measuring.md's *"vary a
// parameter the dialog cannot reach by using the plugin's static entry point -- and record
// which door you used"*: the click path is three dialogs and an operator, and this door
// writes all 18 parameters into the reference by construction, which is what #79 asks for
// (*"every parameter value used -- including the ones nobody changes"*).
//
// measuring.md's rules, each load-bearing here:
//   * `Java.type`, never `importClass` -- Fiji's Nashorn has no `mozilla_compat` shim.
//   * A HARDCODED output path; the launcher swallows a `-D` holding a Windows path.
//   * UTF-8 `OutputStreamWriter`, flushed after every row, so a throw leaves a partial
//     reference naming the stage it died in rather than 0 bytes.
//   * The Log is a COLUMN, not a diagnostic -- cleared before each stage, read after.
//     (It comes back EMPTY, and that is the finding: this plugin logs through SciJava's
//     `LogService`, which writes `[INFO]` to the console and never touches `IJ.log`.)
//   * `IJ.getErrorMessage()` CLEARS as it reads, so it is drained before each stage.
//   * `Executer.run` swallows every Throwable into a TextWindow titled "Exception", so
//     that window is looked for rather than trusted not to exist.
//   * ij1's own window listener is REMOVED: `halt(0)` governs the exit *this* script
//     takes, and `ImageJ.windowClosing` -> `quit()` -> `savePreferences()` is a different
//     one. Three earlier launches lost `IJ_Prefs.txt` through it.
//   * A dialog is RECORDED rather than allowed to hang -- a daemon for the whole launch.
//   * Never a Nashorn stack trace in a committed column: it names this script's path.

var System = Java.type("java.lang.System");
var File = Java.type("java.io.File");
var FileInputStream = Java.type("java.io.FileInputStream");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var BufferedReader = Java.type("java.io.BufferedReader");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Files = Java.type("java.nio.file.Files");
var Runtime_ = Java.type("java.lang.Runtime");
var Class_ = Java.type("java.lang.Class");
var Thread_ = Java.type("java.lang.Thread");
var HashMap = Java.type("java.util.HashMap");
var Integer_ = Java.type("java.lang.Integer");
var Double_ = Java.type("java.lang.Double");
var Window_ = Java.type("java.awt.Window");
var IJ = Java.type("ij.IJ");

// Absolute, because Fiji runs a script with its own install directory as the working
// directory -- a relative path here lands in `Fiji.app/`.
var REPO = "F:/PyFiji";
var SPECIMEN = "hel1.tif";

function firstLine(path) {
    if (!new File(path).exists()) { return null; }
    // UTF-8 explicitly: a `FileReader` reads this box's windows-1252.
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(path), "UTF-8"));
    try {
        var line;
        while ((line = br.readLine()) !== null) {
            var s = String(line).replace(/^\s+|\s+$/g, "");
            if (s.length > 0 && s.charAt(0) !== "#") { return s; }
        }
    } finally { br.close(); }
    return null;
}

// THREE DOORS, and the third is why this is not `tools/fixture.py`'s helper verbatim.
// `hel1.tif` is one of two files that live UNTRACKED at the repo root on purpose -- the
// author shared it directly, so it is not in the specimen folder the other generators
// read. Try the environment, then the fixture root, then the repo root, and throw naming
// all three before Fiji opens anything: a run against a null path writes a file that
// looks full.
function specimen() {
    var explicit = System.getenv("PYFIJI_SMFRET_SPECIMEN");
    if (explicit !== null && String(explicit).length > 0) { return String(explicit); }
    var root = System.getenv("PYFIJI_FIXTURE_DIR");
    if (root === null || String(root).length === 0) {
        root = firstLine(REPO + "/fixture.local");
    }
    if (root !== null && String(root).length > 0) {
        var viaFixture = String(root).replace(/\\/g, "/").replace(/\/+$/, "") + "/" + SPECIMEN;
        if (new File(viaFixture).exists()) { return viaFixture; }
    }
    var viaRepo = REPO + "/" + SPECIMEN;
    if (new File(viaRepo).exists()) { return viaRepo; }
    throw "no specimen: set PYFIJI_SMFRET_SPECIMEN, or put " + SPECIMEN +
          " in the folder fixture.local names, or at the repo root";
}

// A THROWAWAY run directory, because the plugin writes its outputs NEXT TO THE INPUT and
// three UUID-prefixed scratch files into `java.io.tmpdir` that it never deletes. Never run
// it in the specimen folder.
var RUN = String(Files.createTempDirectory("pyfiji-smfret-").toAbsolutePath());
var INPUT = RUN + "/" + SPECIMEN;
Files.copy(new File(specimen()).toPath(), new File(INPUT).toPath());

var w = new OutputStreamWriter(new FileOutputStream(RUN + "/smfret-run.tsv"), "UTF-8");
function row() {
    var cells = [];
    for (var i = 0; i < arguments.length; i++) { cells.push(String(arguments[i])); }
    w.write(cells.join("\t") + "\n");
    w.flush();
}
function flat(s) {
    return s === null ? "" : String(s).replace(/[\r\n]+/g, " \\n ").replace(/\t/g, " ");
}

row("key", "value");
row("java.version", System.getProperty("java.version"));
row("java.io.tmpdir", System.getProperty("java.io.tmpdir"));
row("ij.version", IJ.getFullVersion());
row("input", SPECIMEN);

// -- ij1's self-registered window listener, removed --------------------------------
var dialogs = [];
try {
    var ij = IJ.getInstance();
    var ls = ij.getWindowListeners(), removed = 0;
    for (var i = 0; i < ls.length; i++) {
        if (ls[i] === ij) { ij.removeWindowListener(ls[i]); removed++; }
    }
    row("windowListener.removed", removed);
} catch (e) {
    row("windowListener.removed", "THREW " + e);
}

// -- a daemon that records any dialog, for the whole launch -------------------------
// With every input supplied none should appear. If one does it must be a ROW and not a
// hang: measuring.md, *"recording each dialog turns a hang into a measurement"*.
var watcher = new Thread_(function () {
    var seen = {};
    while (true) {
        try {
            var ws = Window_.getWindows();
            for (var i = 0; i < ws.length; i++) {
                var win = ws[i];
                if (!win.isVisible()) { continue; }
                var cls = win.getClass().getName();
                if (cls.indexOf("Dialog") < 0 && cls.indexOf("Harvester") < 0) { continue; }
                if (seen[cls]) { continue; }
                seen[cls] = true;
                dialogs.push(cls + " title=" + (win.getTitle ? win.getTitle() : "?"));
            }
        } catch (ignored) { }
        Thread_.sleep(500);
    }
});
watcher.setDaemon(true);
watcher.start();

// -- the CommandService, off the legacy service's own context -----------------------
// `LegacyService.getInstance()` is not public in every version, so it is reflected and
// the failure is a row rather than a stack trace.
var cmdService = null;
try {
    var LegacyService = Java.type("net.imagej.legacy.LegacyService");
    var m = LegacyService.class.getDeclaredMethod("getInstance");
    m.setAccessible(true);
    var ctx = m.invoke(null).getContext();
    cmdService = ctx.getService(Java.type("org.scijava.command.CommandService").class);
    row("commandService", cmdService.getClass().getName());
} catch (e) {
    row("commandService", "THREW " + e);
    row("RUN_DIR", RUN);
    w.close();
    Runtime_.getRuntime().halt(1);
}

function box(map, k, v) { map.put(k, v); return k + "=" + v; }

function listing() {
    var names = new File(RUN).list(), out = [];
    for (var i = 0; i < names.length; i++) { out.push(String(names[i])); }
    out.sort();
    return out;
}

function runStage(n, label, cls, inputs, spelled) {
    row("");
    row("stage" + n + ".command", label);
    row("stage" + n + ".params", spelled.join(" "));

    var before = listing();
    IJ.log("\\Clear");
    IJ.getErrorMessage();                     // drains as it reads

    var t0 = System.nanoTime(), status = "ok", result = "";
    try {
        result = String(cmdService.run(Class_.forName(cls), true, inputs).get());
    } catch (e) {
        status = "THREW";
        result = String(e);                   // toString only, never a trace
    }
    row("stage" + n + ".status", status);
    row("stage" + n + ".result", flat(result));
    row("stage" + n + ".wall_ms", Math.round((System.nanoTime() - t0) / 1000000));
    row("stage" + n + ".log", flat(IJ.getLog()));
    row("stage" + n + ".error", flat(IJ.getErrorMessage()));
    row("stage" + n + ".dialogs", dialogs.length === 0 ? "none" : dialogs.join(" ; "));

    var after = listing(), added = [];
    for (var i = 0; i < after.length; i++) {
        if (before.indexOf(after[i]) < 0) { added.push(after[i]); }
    }
    row("stage" + n + ".new_files", added.length + ": " + added.join(" "));

    try {
        var wf = Java.type("ij.WindowManager").getFrame("Exception");
        row("stage" + n + ".exception_window",
            wf === null ? "none" : flat(wf.getTextPanel().getText()));
    } catch (e) {
        row("stage" + n + ".exception_window", "THREW " + e);
    }
}

// Find a stage's output rather than deriving its name: stage 3 does not re-derive
// `saveRootName` either, it reads `"root name"` back out of the spot-finder JSON.
function findOutput(needle) {
    var files = listing(), hit = null;
    for (var i = 0; i < files.length; i++) {
        if (files[i].indexOf(needle) >= 0) { hit = RUN + "/" + files[i]; }
    }
    return hit;
}

// ---- stage 1: Channel Mapping ----------------------------------------------------
var in1 = new HashMap(), sp1 = [];
sp1.push(box(in1, "inputImageName", new File(INPUT)));
sp1.push(box(in1, "startSlice", new Integer_(1)));
sp1.push(box(in1, "endSlice", new Integer_(30)));
runStage(1, "Plugins>smFRET>smFRET Channel Mapping", "smFRETChannelMapper", in1, sp1);

var mapping = findOutput("_mapping.json");
row("stage2.mapping_found", mapping === null ? "NOT FOUND" : "yes");

if (mapping !== null) {
    // ---- stage 2: Spot Finder ----------------------------------------------------
    // The thirteen defaults, written as values because the defaults ARE the contract.
    var in2 = new HashMap(), sp2 = [];
    sp2.push(box(in2, "inputImageName", new File(INPUT)));
    sp2.push(box(in2, "mappingFile", new File(mapping)));
    sp2.push(box(in2, "startSlice", new Integer_(1)));
    sp2.push(box(in2, "endSlice", new Integer_(30)));
    sp2.push(box(in2, "spotThreshold", new Double_(6.0)));
    sp2.push(box(in2, "spotTolerance", new Double_(10.0)));
    sp2.push(box(in2, "spotProminence", new Double_(1.8)));
    sp2.push(box(in2, "spotSigma", new Double_(2.0)));
    sp2.push(box(in2, "cameraBlackLevel", new Integer_(0)));
    sp2.push(box(in2, "cameraGain", new Double_(1.0)));
    sp2.push(box(in2, "spotSpacing", new Integer_(3)));
    sp2.push(box(in2, "spotMargin", new Integer_(4)));
    sp2.push(box(in2, "edgeMargin", new Integer_(5)));
    runStage(2, "Plugins>smFRET>smFRET Spot Finder", "smFRETSpotFinder", in2, sp2);

    var spotJSON = findOutput("_spotf_finding.json");
    row("stage3.spotjson_found", spotJSON === null ? "NOT FOUND" : "yes");

    if (spotJSON !== null) {
        // ---- stage 3: Time Traces ------------------------------------------------
        var in3 = new HashMap(), sp3 = [];
        sp3.push(box(in3, "spotJSONFile", new File(spotJSON)));
        sp3.push(box(in3, "backgroundAverageNFrames", new Integer_(30)));
        runStage(3, "Plugins>smFRET>smFRET Time Traces", "smFRETAnalyzer", in3, sp3);
    }
}

row("");
row("final.listing", listing().join(" "));
row("final.dialogs", dialogs.length === 0 ? "none" : dialogs.join(" ; "));
row("RUN_DIR", RUN);
row("DONE", "1");
w.close();
System.out.println("RUN_DIR=" + RUN);
Runtime_.getRuntime().halt(0);
