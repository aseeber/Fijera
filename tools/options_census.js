// Statics and preference keys no watched key reads: the terms seven empty cells want -- #174.
//
// Run inside Fiji (docs/agents/measuring.md technique 1), through the launcher that holds the
// `fiji-session` lock. **Four times**, because two things vary and neither may be read off the
// other: the arm, and the specimen.
//   python tools/fiji_locks.py --launch tools/options_census.js --env PYFIJI_OC_ARM=pristine --env PYFIJI_OC_SPECIMEN=a
//   python tools/fiji_locks.py --launch tools/options_census.js --env PYFIJI_OC_ARM=pristine --env PYFIJI_OC_SPECIMEN=b
//   python tools/fiji_locks.py --launch tools/options_census.js --env PYFIJI_OC_ARM=armed --env PYFIJI_OC_SPECIMEN=a
//   python tools/fiji_locks.py --launch tools/options_census.js --env PYFIJI_OC_ARM=armed --env PYFIJI_OC_SPECIMEN=b
//   python tools/options_census.py --check
//
// #185's rule, applied rather than re-derived: one specimen per launch, so every pass is its
// row's FIRST invocation and no reading is partly a reading of invocation order. #173's
// `tools/image_census.js` is this file's shape, and its header explains the four launches.
//
// WHAT IS MISSING, AND WHY SEVEN ROWS LOOK LIKE SUCCESS
// ----------------------------------------------------
// Seven rows of `docs/wayfinder/empty-cells.tsv` write a Java **static** or a preference key,
// the reference records `OK` with `obs = -` on both passes, and every one of the 42 watched
// keys is blind to what moved. So a port implementing `Analyze > Set Measurements...` as a
// no-op passes -- that row's own ruling says so in as many words.
//
// THE TICKET PROPOSED A DIGEST. THE DIGEST IS THE WRONG INSTRUMENT, AND THIS FILE IS WHY
// -------------------------------------------------------------------------------------
// #174 asks whether one `Prefs.saveOptions(new Properties())` digest covers
// `Conversions...`, `Misc...` and `DICOM...`. It cannot, for three separate reasons, and each
// one is a column below rather than an argument.
//
//   * **It does not reach the fields.** `saveOptions` packs 41 booleans into two ints and
//     nothing else. Of the writes those three rows make, EIGHT are outside it:
//     `ImageConverter.doScaling`, `ColorProcessor`'s three weights, `Prefs.calibrateConversions`
//     (commented out of both `loadOptions` and `saveOptions`, Prefs.java:600,633),
//     `Prefs.fullRange16bitInversions` and `Prefs.openDicomsAsFloat` (in neither list at all),
//     `IJ.debugMode`, `IJ.hideProcessStackDialog` and `FloatBlitter.divideByZeroValue`. Three of
//     those eight are public statics ON `Prefs`, so "digest `Prefs.saveOptions`" is not even a
//     complete reading of `Prefs`. The `opts` and `prefsx`/`conv`/`ijx`/`divzero` terms below
//     are that claim as two readings a diff can separate.
//   * **A digest cannot name what moved**, and a build ticket needs the field. `opts` is
//     therefore the two INTEGERS rather than a hash, and `tools/options_census.py` decodes the
//     bit delta by name off ij1's own constants.
//   * **The blast radius is the other rows.** 39 of the 41 have an assignment outside
//     `Prefs.java`, over 19 files, and **59 of the 424 corpus rows are backed by one of those
//     classes** -- an upper bound, since a class is not a row. A single whole-digest key is a
//     column up to 59 rows can move and no reader can attribute.
//
// THE ANSWER IS ABOUT THE RESTORE, NOT THE READ -- CONTEXT.md's HUNDRED-AND-NINETEENTH CAUTION
// --------------------------------------------------------------------------------------------
// Every term here lives in a Java static, and `reset()` restores `Prefs.ijPrefs`, files, windows
// and window positions -- none of which is a static. So each of these terms would publish a
// column that steps once, mid-table, and stays stepped: #173 measured exactly that for
// `Analyzer.drawLabels` and priced it at the 178 rows after `Overlay Options...`. Seven rows
// here, and the cost is counted the same way.
//
// The cheap half of the repair is ij1's own and nobody has named it: **`Prefs.loadOptions()` is
// a package-private no-arg static that re-derives all 41 booleans from `ijPrefs`**
// (Prefs.java:551), which `restorePrefs()` already restores. One reflective call, and it cannot
// drift from `saveOptions` because it is the same class's other half. What it CANNOT reach is
// enumerated in `restoreStatics()` below, and the `<reset+restore>` control row is the proof it
// is complete rather than the claim that it is.
//
// TWO HAZARDS THAT COST A LAUNCH IF READ SECOND
// ---------------------------------------------
//   * **`getNextBoolean`'s macro key needs a TRAILING SPACE.** `GenericDialog.isMatch` searches
//     for `" key "` (:1356-1381) and `IJ.run` passes the options string verbatim (IJ.java:315),
//     so a checkbox token at the very end of the string never matches. Every armed options
//     string below ends with a space, and that is why.
//   * **`IJ.setDebugMode(true)` is not a flag write.** It calls
//     `LogStream.redirectSystem(true)` (IJ.java:143-146), which replaces `System.out` and
//     `System.err` with streams that write into ij1's Log window. So the term's restore is the
//     SETTER and not a field write -- a field write would leave the redirect standing, which is
//     a state no user can reach. `say()` below holds the original stream for this reason.
//
// WHAT `session_witness.py --sweep` READS OF THIS FILE
// ---------------------------------------------------
// `threw`, on the arm guard below, and that is the honest outcome: the sweep runs every session
// instrument under `jjs` with no environment, so `PYFIJI_OC_ARM` is null and the guard refuses
// before a single Fiji API is touched.

var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var CountDownLatch = Java.type("java.util.concurrent.CountDownLatch");
var TimeUnit = Java.type("java.util.concurrent.TimeUnit");
var CowList = Java.type("java.util.concurrent.CopyOnWriteArrayList");
var Properties = Java.type("java.util.Properties");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var AwtWindow = Java.type("java.awt.Window");
var Dialog = Java.type("java.awt.Dialog");
var Container = Java.type("java.awt.Container");
var FileDialog = Java.type("java.awt.FileDialog");
var EventQueue = Java.type("java.awt.EventQueue");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var Color = Java.type("java.awt.Color");

var IJ = Java.type("ij.IJ");
var Prefs = Java.type("ij.Prefs");
var WindowManager = Java.type("ij.WindowManager");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageConverter = Java.type("ij.process.ImageConverter");
var Roi = Java.type("ij.gui.Roi");
var Overlay = Java.type("ij.gui.Overlay");
var Toolbar = Java.type("ij.gui.Toolbar");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var Undo = Java.type("ij.Undo");
var FileSaver = Java.type("ij.io.FileSaver");

// The original stream, taken before any row can redirect it. See the `setDebugMode` hazard.
var STDOUT = System.out;

var REPO = "F:/PyFiji";
var RUN_DIR = System.getenv("PYFIJI_RUN_DIR");
var OUT = (RUN_DIR !== null && String(RUN_DIR).length > 0)
    ? String(RUN_DIR).replace(/\\/g, "/")
    : REPO + "/build/options-census";
new File(OUT).mkdirs();
var W = OUT + "/w";
new File(W).mkdirs();
var PRIS = OUT + "/pristine";
new File(PRIS).mkdirs();

// BOTH ARE REQUIRED AND NEITHER IS DEFAULTED. A default would make one of the four launches
// indistinguishable from a launch whose environment did not arrive.
var ARM = System.getenv("PYFIJI_OC_ARM");
if (ARM === null || (String(ARM) !== "pristine" && String(ARM) !== "armed")) {
    STDOUT.println("[optcensus] PYFIJI_OC_ARM must be `pristine` or `armed`; got " + ARM);
    throw new java.lang.IllegalStateException("PYFIJI_OC_ARM must be pristine or armed");
}
ARM = String(ARM);
var SPECIMEN = System.getenv("PYFIJI_OC_SPECIMEN");
if (SPECIMEN === null || (String(SPECIMEN) !== "a" && String(SPECIMEN) !== "b")) {
    STDOUT.println("[optcensus] PYFIJI_OC_SPECIMEN must be `a` or `b`; got " + SPECIMEN);
    throw new java.lang.IllegalStateException("PYFIJI_OC_SPECIMEN must be a or b");
}
SPECIMEN = String(SPECIMEN);

// Table names SPELLED OUT rather than composed, so `session_witness.py` can attribute each one
// to this instrument without a `RENAMED` entry -- #172's lesson, and #173 followed it too.
var KEY = ARM + "." + SPECIMEN;
var TSV = OUT + "/" + (KEY === "pristine.a" ? "options-census.pristine.a.tsv"
                     : KEY === "pristine.b" ? "options-census.pristine.b.tsv"
                     : KEY === "armed.a"    ? "options-census.armed.a.tsv"
                     :                        "options-census.armed.b.tsv");
var ENV = OUT + "/" + (KEY === "pristine.a" ? "options-census-env.pristine.a.tsv"
                     : KEY === "pristine.b" ? "options-census-env.pristine.b.tsv"
                     : KEY === "armed.a"    ? "options-census-env.armed.a.tsv"
                     :                        "options-census-env.armed.b.tsv");

var SPEC = {
    a: { w: 64, h: 64, n: 17, bd: 8 },
    b: { w: 96, h: 64, n: 16, bd: 16 }
};
var ROI_X = 32, ROI_Y = 32, ROI_W = 16, ROI_H = 16;

// `command_effects.js`'s options string, and for its reason: `path=` is what `OpenDialog`'s
// two-argument constructor falls back to, so a row that would open a file chooser does not.
var OPTIONS = "path=" + W + "/o.tif";
var CMD_TIMEOUT_MS = 60000;
var SETTLE_MS = 300;

var STARTUP_MACRO = null;      // <fiji>/macros/RunAtStartup.ijm, resolved below
var STARTUP_BACKUP = OUT + "/RunAtStartup.ijm.backup";
var startupBackedUp = false;

// The seven labels in `docs/wayfinder/command-effects.tsv`'s own row order, with that order
// spelled beside each. Columns: order, label, plugin, arg (documentation -- `IJ.run` takes the
// label), what the row moves, and the `armed` options string. An armed string of `""` means the
// arm is not an options string: `Startup...`'s other arm is the absence of a file.
//
// EVERY ARMED STRING ENDS WITH A SPACE. See the `isMatch` hazard in the header.
var ROWS = [
    [86, "Page Setup...", "ij.plugin.filter.Printer", "setup",
     "seven private statics at Printer.java:14-20, written at :52-62; `center` is the one that moves on a bare arm",
     "scale=50 draw center print selection rotate print_actual "],
    [129, "Conversions...", "ij.plugin.Options", "conv",
     "ImageConverter.doScaling, Prefs.calibrateConversions/weightedColor/"
     + "fullRange16bitInversions and ColorProcessor's three weights (Options.java:186-195)",
     "scale calibrate weighted full "],
    [130, "DICOM...", "ij.plugin.Options", "dicom",
     "five Prefs fields at Options.java:217-221, of which openDicomsAsFloat is in no preference "
     + "key at all (Prefs.java:122)",
     "open ignore fixed rotate flip "],
    [134, "Misc...", "ij.plugin.Options", "misc",
     "FloatBlitter.divideByZeroValue, IJ.hideProcessStackDialog, IJ.debugMode and six Prefs "
     + "bits (Options.java:59-86); the debug write at :86 redirects System.out",
     "divide=0 use hide require move run enhanced reverse non-blocking debug "],
    [140, "Startup...", "ij.plugin.Startup", "",
     "writes <fiji>/macros/RunAtStartup.ijm when the file is absent (Startup.java:35-39,51); "
     + "with the file present at 0 bytes the guard at :35 holds and nothing is written",
     ""],
    [351, "Set Measurements...", "ij.plugin.filter.Analyzer", "set",
     "Analyzer.systemMeasurements (private static, Analyzer.java:242-244), precision, "
     + "redirectTarget and redirectTitle; `perimeter` is in the armed string because "
     + "`area mean min` alone is AREA+MEAN+MIN_MAX = 19, which is this desktop's CURRENT value, "
     + "so #155's recorded string is the identity arm of :248 rather than a second reading",
     "area mean min perimeter redirect=second decimal=5 "],
    [381, "Remove Shortcut...", "ij.plugin.Hotkeys", "remove",
     "removes an element of Menus.pluginsPrefs (Menus.java:1529-1543); the bare arm removes ONE "
     + "because getNextChoice returns \"\" and contains(\"\") is true of the first entry",
     "remove "]
];

// ---------------------------------------------------------------- output
var HEADER = ["arm", "spec", "order", "label", "klass", "arg", "armed_how", "outcome", "ms",
              "opts", "prefsx", "conv", "ijx", "divzero", "meas", "printer", "shortcuts",
              "startup", "drawlab", "moved", "dlg", "note"];
var tsvw = new OutputStreamWriter(new FileOutputStream(TSV), "UTF-8");
var envw = new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8");

function cell(v) {
    return String(v === null || v === undefined ? "" : v)
        .replace(/[\t\r\n]/g, " ").replace(/[\u0000-\u001f]/g, "?");
}
function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++) out.push(cell(cols[i]));
    return out.join("\t");
}
tsvw.write(tsv(HEADER) + "\n");
tsvw.flush();
envw.write("what\tvalue\n");
envw.flush();
function writeRow(cols) { tsvw.write(tsv(cols) + "\n"); tsvw.flush(); }
function env(what, value) { envw.write(tsv([what, value]) + "\n"); envw.flush(); }
// The stream captured before the walk, not `System.out`: the armed `Misc...` row redirects
// `System.out` into ij1's Log window and never puts it back. And not `IJ.log`, because that
// opens an `ij.text.TextWindow[Log]` that would sit in every later reading.
function say(s) { STDOUT.println("[optcensus] " + s); }
function trace(e) {
    // The exception's own toString, never a Nashorn stack trace: a stack trace names this
    // script's absolute path, which is a redaction leak arriving as a diagnostic.
    try { return String(e); } catch (x) { return "UNPRINTABLE"; }
}

// ---------------------------------------------------------------- redaction
var FIJI_DIR = "";
var HOME = "";
try { FIJI_DIR = String(IJ.getDirectory("imagej")).replace(/\\/g, "/").replace(/\/$/, ""); }
catch (e) {}
try { HOME = String(System.getProperty("user.home")).replace(/\\/g, "/"); } catch (e) {}
function path(s) {
    var t = String(s).replace(/\\/g, "/");
    t = t.split(W).join("<tmp>");
    t = t.split(PRIS).join("<tmp>");
    t = t.split(OUT).join("<tmp>");
    t = t.split(REPO).join("<repo>");
    if (FIJI_DIR.length > 3) t = t.split(FIJI_DIR).join("<fiji>");
    if (HOME.length > 3) t = t.split(HOME).join("<home>");
    t = t.replace(/<home>\/[^\r\n]*/g, "<home>/...");
    t = t.replace(/(^|[^A-Za-z0-9])([A-Za-z]:\/)[^\r\n]*/g, "$1<elsewhere>");
    return t;
}
// `/` is this instrument's own term separator, so `=` and `;` and `"; "` can never appear in a
// free-text term. #173's reason, and it applies to a new key exactly as it does to a widening:
// `command_effects_join.parse_terms` cuts each value at the NEXT key's marker.
function safe(s) {
    if (s === null || s === undefined) return "null";
    return path(s).replace(/[;=]/g, "_").replace(/\//g, "_").replace(/\s+/g, " ");
}

// ---------------------------------------------------------------- reflection handles
// Every one verified reachable under `jjs -cp ij-1.54p.jar` before this file was written; a
// handle that fails here costs its cell and never the row.
function field(cls, name) {
    var f = Java.type(cls).class.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}
function getBool(cls, name) {
    try { return field(cls, name).getBoolean(null) ? "1" : "0"; } catch (e) { return "ERR"; }
}
function getInt(cls, name) {
    try { return String(field(cls, name).getInt(null)); } catch (e) { return "ERR"; }
}
function getDouble(cls, name) {
    try { return String(field(cls, name).getDouble(null)); } catch (e) { return "ERR"; }
}
function getObj(cls, name) {
    try { return field(cls, name).get(null); } catch (e) { return null; }
}
function setBool(cls, name, v) {
    try { field(cls, name).setBoolean(null, v); return true; } catch (e) { return false; }
}
function setInt(cls, name, v) {
    try { field(cls, name).setInt(null, v); return true; } catch (e) { return false; }
}
function setDouble(cls, name, v) {
    try { field(cls, name).setDouble(null, v); return true; } catch (e) { return false; }
}
function setObj(cls, name, v) {
    try { field(cls, name).set(null, v); return true; } catch (e) { return false; }
}

// ---------------------------------------------------------------- the ten terms
// `opts` is the ticket's proposed digest, recorded as ij1's own two integers rather than a hash
// so `options_census.py` can name the bit that moved. The four terms after it are what the
// digest cannot reach, split by owner so the table says which owner each row touches.
function optsStr() {
    try {
        var p = new Properties();
        var m = Prefs.class.getDeclaredMethod("saveOptions", Properties.class);
        m.setAccessible(true);
        m.invoke(null, p);
        return p.getProperty("prefs.options") + "/" + p.getProperty("prefs.options2");
    } catch (e) { return "ERR"; }
}
// The three public statics ON `Prefs` that `saveOptions` omits: `calibrateConversions` is
// commented out of both halves (Prefs.java:600,633) and the other two appear in neither.
function prefsxStr() {
    return "calib=" + getBool("ij.Prefs", "calibrateConversions")
         + "/full=" + getBool("ij.Prefs", "fullRange16bitInversions")
         + "/dcmf=" + getBool("ij.Prefs", "openDicomsAsFloat");
}
function convStr() {
    var scale = "ERR", w = "ERR";
    try { scale = ImageConverter.getDoScaling() ? "1" : "0"; } catch (e) {}
    try {
        var f = ColorProcessor.getWeightingFactors();
        w = String(f[0]) + "," + String(f[1]) + "," + String(f[2]);
    } catch (e) {}
    return "scale=" + scale + "/w=" + w;
}
function ijxStr() {
    return "debug=" + getBool("ij.IJ", "debugMode")
         + "/hideps=" + getBool("ij.IJ", "hideProcessStackDialog");
}
function divzeroStr() {
    try { return String(field("ij.process.FloatBlitter", "divideByZeroValue").getFloat(null)); }
    catch (e) { return "ERR"; }
}
// `isRedirectImage()` is included because the `Set Measurements...` ruling asks for it, and it
// is `redirectTarget != 0` (Analyzer.java:313-315) rather than anything about a window -- so it
// is a one-bit view of `rtgt`, which is why both are here. A pre-flight under bare `jjs` is what
// settled that: the first draft of this comment said the accessor was inert on every drivable
// arm, on a misreading of `setRedirectImage`'s null branch, and `redirect=second` moved it 0>1.
function measStr() {
    var m = "ERR", p = "ERR", ri = "ERR";
    try { m = String(Analyzer.getMeasurements()); } catch (e) {}
    try { p = String(Analyzer.getPrecision()); } catch (e) {}
    try { ri = Analyzer.isRedirectImage() ? "1" : "0"; } catch (e) {}
    var t = getObj("ij.plugin.filter.Analyzer", "redirectTitle");
    return "m=" + m + "/p=" + p + "/ri=" + ri
         + "/rt=" + (t === null ? "null" : safe(String(t)))
         + "/rtgt=" + getInt("ij.plugin.filter.Analyzer", "redirectTarget");
}
// The seven the row writes. `fontSize` is the eighth static on the class and `pageSetup` never
// touches it, so it is deliberately not here: a term wider than the row's product would make
// every cell of every other row a little less legible for nothing.
function printerStr() {
    return "sc=" + getDouble("ij.plugin.filter.Printer", "scaling")
         + "/bd=" + getBool("ij.plugin.filter.Printer", "drawBorder")
         + "/ct=" + getBool("ij.plugin.filter.Printer", "center")
         + "/lb=" + getBool("ij.plugin.filter.Printer", "label")
         + "/ps=" + getBool("ij.plugin.filter.Printer", "printSelection")
         + "/rt=" + getBool("ij.plugin.filter.Printer", "rotate")
         + "/as=" + getBool("ij.plugin.filter.Printer", "actualSize");
}
// `Menus.pluginsPrefs` is a private static Vector of `menuCode,"Command[k]",plugin` strings
// (Menus.java:1524). Recorded as a count plus the entries, not a digest: the row's whole
// product is WHICH entry went, and a digest would say only that one did.
function shortcutsStr() {
    var v = getObj("ij.Menus", "pluginsPrefs");
    if (v === null) return "null";
    try {
        var parts = [];
        for (var i = 0; i < v.size(); i++) parts.push(safe(String(v.get(i))));
        return "n=" + v.size() + (parts.length === 0 ? "" : "/" + parts.join(" "));
    } catch (e) { return "ERR"; }
}
// The `files` term the `Startup...` ruling asks for, narrowed to the one path the row can write.
// A whole-directory term would be a bigger key for no extra row.
function startupStr() {
    if (STARTUP_MACRO === null) return "ERR";
    try {
        var f = new File(STARTUP_MACRO);
        if (!f.exists()) return "-";
        return String(f.length()) + "b";
    } catch (e) { return "ERR"; }
}
// #173's term, carried here because it is the same class as `Set Measurements...`'s product and
// therefore the same restore. A launch that fixes one and not the other has done half a job.
function drawlabStr() { return getBool("ij.plugin.filter.Analyzer", "drawLabels"); }

var TERMS = ["opts", "prefsx", "conv", "ijx", "divzero", "meas", "printer", "shortcuts",
             "startup", "drawlab"];
function snapshot() {
    return [optsStr(), prefsxStr(), convStr(), ijxStr(), divzeroStr(), measStr(), printerStr(),
            shortcutsStr(), startupStr(), drawlabStr()];
}
// A term column always carries `before>after`, even when the two are equal, so a reader never
// has to know a convention to tell "did not move" from "moved to what it held".
function pair(bef, aft) { return bef + ">" + aft; }
function movedOf(before, after) {
    var out = [];
    for (var i = 0; i < TERMS.length; i++) if (before[i] !== after[i]) out.push(TERMS[i]);
    return out.length === 0 ? "-" : out.join(",");
}

// ---------------------------------------------------------------- the baseline and the restore
// Captured before the first reset, so it is what the launch started with rather than what any
// row left. `BASE` is the restore's target and the control row's expected reading.
var BASE = null;
function captureBase() {
    var v = getObj("ij.Menus", "pluginsPrefs");
    var shortcuts = [];
    if (v !== null) { try { for (var i = 0; i < v.size(); i++) shortcuts.push(v.get(i)); }
                      catch (e) {} }
    var weights = [1 / 3, 1 / 3, 1 / 3];
    try { var f = ColorProcessor.getWeightingFactors();
          weights = [f[0], f[1], f[2]]; } catch (e) {}
    return {
        calib: getBool("ij.Prefs", "calibrateConversions") === "1",
        full: getBool("ij.Prefs", "fullRange16bitInversions") === "1",
        dcmf: getBool("ij.Prefs", "openDicomsAsFloat") === "1",
        doScaling: ImageConverter.getDoScaling(),
        weights: weights,
        debug: getBool("ij.IJ", "debugMode") === "1",
        hideps: getBool("ij.IJ", "hideProcessStackDialog") === "1",
        divzero: field("ij.process.FloatBlitter", "divideByZeroValue").getFloat(null),
        meas: Analyzer.getMeasurements(),
        precision: Analyzer.getPrecision(),
        redirectTarget: field("ij.plugin.filter.Analyzer", "redirectTarget").getInt(null),
        redirectTitle: getObj("ij.plugin.filter.Analyzer", "redirectTitle"),
        redirectImage: getObj("ij.plugin.filter.Analyzer", "redirectImage"),
        drawLabels: getBool("ij.plugin.filter.Analyzer", "drawLabels") === "1",
        printer: [field("ij.plugin.filter.Printer", "scaling").getDouble(null),
                  getBool("ij.plugin.filter.Printer", "drawBorder") === "1",
                  getBool("ij.plugin.filter.Printer", "center") === "1",
                  getBool("ij.plugin.filter.Printer", "label") === "1",
                  getBool("ij.plugin.filter.Printer", "printSelection") === "1",
                  getBool("ij.plugin.filter.Printer", "rotate") === "1",
                  getBool("ij.plugin.filter.Printer", "actualSize") === "1"],
        shortcuts: shortcuts,
        opts: optsStr()
    };
}

// THE PROPOSED REPAIR, AS CODE RATHER THAN AS A PARAGRAPH IN #202.
//
// Two halves, and the split is the whole finding. The first half is ONE reflective call into
// ij1's own `Prefs.loadOptions()`, which re-derives all 41 booleans `saveOptions` packs from
// `ijPrefs` -- the table `command_effects.js`'s `restorePrefs()` already restores. The second
// half is the enumerated remainder, and there is no way to shorten it: nothing in ij1 puts
// these back, so they are written one at a time.
//
// `loadOptions()` is called FIRST and the enumerated writes after it, because loadOptions also
// calls `ColorProcessor.setWeightingFactors(0.299, 0.587, 0.114)` when `weightedColor` is true
// (Prefs.java:562-565) and never restores 1/3 in the false branch -- so the weights must be
// written after it, not before.
var restoreDetail = [];
function restoreStatics() {
    restoreDetail = [];
    var ok = 0, bad = 0;
    function note(what, good) { if (good) ok++; else { bad++; restoreDetail.push(what); } }

    // 41 booleans, one call, ij1's own arithmetic.
    var loaded = false;
    try {
        var m = Prefs.class.getDeclaredMethod("loadOptions");
        m.setAccessible(true);
        m.invoke(null);
        loaded = true;
    } catch (e) {}
    note("Prefs.loadOptions()", loaded);

    note("Prefs.calibrateConversions", setBool("ij.Prefs", "calibrateConversions", BASE.calib));
    note("Prefs.fullRange16bitInversions",
         setBool("ij.Prefs", "fullRange16bitInversions", BASE.full));
    note("Prefs.openDicomsAsFloat", setBool("ij.Prefs", "openDicomsAsFloat", BASE.dcmf));
    try { ImageConverter.setDoScaling(BASE.doScaling); note("ImageConverter.doScaling", true); }
    catch (e) { note("ImageConverter.doScaling", false); }
    try {
        ColorProcessor.setWeightingFactors(BASE.weights[0], BASE.weights[1], BASE.weights[2]);
        note("ColorProcessor weights", true);
    } catch (e) { note("ColorProcessor weights", false); }
    // The SETTER, not the field: it also reverts `LogStream.redirectSystem`.
    try { IJ.setDebugMode(BASE.debug); note("IJ.setDebugMode", true); }
    catch (e) { note("IJ.setDebugMode", false); }
    note("IJ.hideProcessStackDialog", setBool("ij.IJ", "hideProcessStackDialog", BASE.hideps));
    var dz = false;
    try { field("ij.process.FloatBlitter", "divideByZeroValue").setFloat(null, BASE.divzero);
          dz = true; } catch (e) {}
    note("FloatBlitter.divideByZeroValue", dz);
    try { Analyzer.setMeasurements(BASE.meas); note("Analyzer.setMeasurements", true); }
    catch (e) { note("Analyzer.setMeasurements", false); }
    try { Analyzer.setPrecision(BASE.precision); note("Analyzer.setPrecision", true); }
    catch (e) { note("Analyzer.setPrecision", false); }
    note("Analyzer.redirectTarget",
         setInt("ij.plugin.filter.Analyzer", "redirectTarget", BASE.redirectTarget));
    note("Analyzer.redirectTitle",
         setObj("ij.plugin.filter.Analyzer", "redirectTitle", BASE.redirectTitle));
    note("Analyzer.redirectImage",
         setObj("ij.plugin.filter.Analyzer", "redirectImage", BASE.redirectImage));
    note("Analyzer.drawLabels",
         setBool("ij.plugin.filter.Analyzer", "drawLabels", BASE.drawLabels));
    note("Printer.scaling",
         setDouble("ij.plugin.filter.Printer", "scaling", BASE.printer[0]));
    note("Printer.drawBorder",
         setBool("ij.plugin.filter.Printer", "drawBorder", BASE.printer[1]));
    note("Printer.center", setBool("ij.plugin.filter.Printer", "center", BASE.printer[2]));
    note("Printer.label", setBool("ij.plugin.filter.Printer", "label", BASE.printer[3]));
    note("Printer.printSelection",
         setBool("ij.plugin.filter.Printer", "printSelection", BASE.printer[4]));
    note("Printer.rotate", setBool("ij.plugin.filter.Printer", "rotate", BASE.printer[5]));
    note("Printer.actualSize",
         setBool("ij.plugin.filter.Printer", "actualSize", BASE.printer[6]));
    // The Vector is mutated in place, never replaced: `Menus.savePreferences` and
    // `installPlugins` both close over this object.
    var sc = false;
    try {
        var v = getObj("ij.Menus", "pluginsPrefs");
        if (v !== null) {
            v.removeAllElements();
            for (var i = 0; i < BASE.shortcuts.length; i++) v.addElement(BASE.shortcuts[i]);
            sc = true;
        }
    } catch (e) {}
    note("Menus.pluginsPrefs", sc);
    note("<fiji>/macros/RunAtStartup.ijm", restoreStartupMacro());
    return ok + " restored, " + bad + " failed"
        + (bad === 0 ? "" : ": " + restoreDetail.join(", "));
}

// ---------------------------------------------------------------- the startup macro file
function resolveStartupMacro() {
    try {
        var dir = IJ.getDirectory("macros");
        if (dir === null) return null;
        return String(dir).replace(/\\/g, "/") + "RunAtStartup.ijm";
    } catch (e) { return null; }
}
function backupStartupMacro() {
    if (STARTUP_MACRO === null) return "no macros directory";
    var f = new File(STARTUP_MACRO);
    if (!f.exists()) { startupBackedUp = false; return "absent at launch"; }
    try {
        Files.copy(Paths.get(STARTUP_MACRO), Paths.get(STARTUP_BACKUP),
                   Java.type("java.nio.file.StandardCopyOption").REPLACE_EXISTING);
        startupBackedUp = true;
        return "backed up, " + f.length() + " bytes";
    } catch (e) { return "BACKUP FAILED: " + trace(e); }
}
// Called by `restoreStatics()` and again in `finally`, because the armed arm DELETES a file in
// the Fiji install and a launch that dies must not leave it deleted.
function restoreStartupMacro() {
    if (STARTUP_MACRO === null) return false;
    try {
        if (startupBackedUp) {
            Files.copy(Paths.get(STARTUP_BACKUP), Paths.get(STARTUP_MACRO),
                       Java.type("java.nio.file.StandardCopyOption").REPLACE_EXISTING);
            return true;
        }
        // It was absent when the launch began, so absent is the state to restore.
        var f = new File(STARTUP_MACRO);
        if (f.exists()) f["delete"]();
        return true;
    } catch (e) { return false; }
}

// ---------------------------------------------------------------- the dismisser
// `command_effects.js`'s, in the same shape: a modal dialog blocks the thread that opened it,
// and every one of these seven rows is a `GenericDialog` row. `Remove Shortcut...`'s removeAll
// arm opens a SECOND dialog inside the first (`IJ.showMessageWithCancel`, IJ.java:876-881) --
// and it is a GenericDialog, so macro mode disposes it and `wasCanceled()` is false.
//
// COPIED FROM THE HARNESS, CHARACTER FOR CHARACTER, AND THAT IS #210's RULING.
// Five Nashorn scripts, no import mechanism: the shared thing is `docs/agents/measuring.md`'s
// modal-dialog recipe and each copy carries a citation. What copying by hand had produced
// instead was five copies and FOUR spellings of the one predicate that decides which branch a
// dialog takes, so `findButton`, `click` and `hideDialog` here are the harness's verbatim and
// `settle_and_sweep.button_matchers()` fails when any of the five drifts from the others again.
//
// The two defects that ruling fixes here:
//   1. `hideDialog` POSTS TO THE EDT. `Window.dispose()` off the EDT is an
//      `EventQueue.invokeAndWait` (`Window.doDispose`, `Window.java:1210`), so a sweep thread
//      that calls it can park in the queue it exists to unblock. #177 measured that costing the
//      reference the last 84 rows of every launch.
//   2. THE LABEL COMPARISON REACHES A SWING BUTTON. This copy already trimmed, so ij1's
//      `"  OK  "` matched here; what it could not see was a `javax.swing.JButton`, and the one
//      Swing chooser in the reference walk is the window the harness parked in.
var dialogs = new CowList();
var watchOn = true;
var AwtButton = Java.type("java.awt.Button");
var CANCEL_ORDER = ["cancel", "don't save", "no", "ok", "yes", "close"];
function describe(win) {
    var kind = "Window";
    try { kind = String(win.getClass().getSimpleName()); } catch (e) {}
    var title = "";
    try { title = String(win.getTitle()); } catch (e) {}
    return kind + "[" + title + "]";
}
function findButton(c, want) {
    var kids;
    try { kids = c.getComponents(); } catch (e) { return null; }
    for (var i = 0; i < kids.length; i++) {
        var k = kids[i];
        var text = null;
        try {
            if (k instanceof AwtButton) text = String(k.getLabel());
            else if (String(k.getClass().getName()).indexOf("javax.swing.JButton") === 0)
                text = String(k.getText());
        } catch (e) {}
        if (text !== null && String(text).toLowerCase().replace(/^\s+|\s+$/g, "") === want)
            return k;
        if (k instanceof Container) {
            var found = findButton(k, want);
            if (found !== null) return found;
        }
    }
    return null;
}
function click(b) {
    var isSwing = String(b.getClass().getName()).indexOf("javax.swing.") === 0;
    // On the EDT: the command's thread is blocked inside the modal dialog's own event
    // pump, and that pump still dispatches invokeLater runnables.
    EventQueue.invokeLater(function () {
        try {
            if (isSwing) b.doClick();
            else b.dispatchEvent(new ActionEvent(b, ActionEvent.ACTION_PERFORMED,
                                                 b.getLabel()));
        } catch (e) {}
    });
}
function hideDialog(w) {
    // On the EDT, never here -- see 1 in the header above. `click` already went through
    // `invokeLater` for exactly this reason, which is what made the two halves of one sweep
    // disagree about which thread may touch a window.
    EventQueue.invokeLater(function () {
        try { w.setVisible(false); } catch (e) {}
        try { w.dispose(); } catch (e) {}
    });
}
function sweepDialogs() {
    var ws = AwtWindow.getWindows();
    for (var i = 0; i < ws.length; i++) {
        var d = ws[i];
        var showing = false;
        try { showing = d.isShowing(); } catch (e) {}
        if (!showing || !(d instanceof Dialog)) continue;
        var desc = describe(d);
        if (!dialogs.contains(desc)) dialogs.add(desc);
        // A native FileDialog has no reachable button; hiding it makes getFile() null, which
        // every ij1 caller treats as a cancel.
        if (d instanceof FileDialog) { hideDialog(d); continue; }
        var b = null;
        for (var j = 0; j < CANCEL_ORDER.length && b === null; j++)
            b = findButton(d, CANCEL_ORDER[j]);
        if (b !== null) click(b);
        else hideDialog(d);
    }
}
var dismisser = new Thread(function () {
    while (watchOn) {
        try { sweepDialogs(); } catch (e) {}
        try { Thread.sleep(120); } catch (e) { return; }
    }
}, "optcensus-dismisser");
dismisser.setDaemon(true);
dismisser.start();

// ---------------------------------------------------------------- bounded everything
function drainEdt() {
    try {
        var latch = new CountDownLatch(1);
        EventQueue.invokeLater(function () { latch.countDown(); });
        latch.await(3, TimeUnit.SECONDS);
    } catch (e) {}
}
function settle() { try { Thread.sleep(SETTLE_MS); } catch (e) {} drainEdt(); }

function runBounded(label, options) {
    var err = [null];
    var latch = new CountDownLatch(1);
    var th = new Thread(function () {
        try { IJ.run(label, options); } catch (e) { err[0] = trace(e); }
        latch.countDown();
    }, "optcensus-run");
    th.setDaemon(true);
    var t0 = System.currentTimeMillis();
    th.start();
    var ok = false;
    try { ok = latch.await(CMD_TIMEOUT_MS, TimeUnit.MILLISECONDS); } catch (e) {}
    return { ms: System.currentTimeMillis() - t0,
             outcome: !ok ? "TIMED OUT" : (err[0] === null ? "OK" : "THREW"),
             err: err[0] };
}

// ---------------------------------------------------------------- the specimen
// `command_effects.js`'s two specimens, byte for byte: specimen a is a 64x64x17 8-bit stack and
// b a 96x64x16 16-bit one whose slice 1 holds neither the global min nor the global max.
function buildSpecimen(p, which) {
    var st = new ImageStack(p.w, p.h);
    for (var z = 1; z <= p.n; z++) {
        var ip;
        if (which === "a") {
            ip = new ByteProcessor(p.w, p.h);
            for (var y = 0; y < p.h; y++)
                for (var x = 0; x < p.w; x++) ip.set(x, y, (x * 4 + y * 7 + z * 11) % 256);
            if (z === 1) { ip.set(0, 0, 0); ip.set(1, 0, 255); ip.set(2, 0, 127);
                           ip.set(3, 0, 128); }
        } else {
            ip = new ShortProcessor(p.w, p.h);
            for (var y2 = 0; y2 < p.h; y2++)
                for (var x2 = 0; x2 < p.w; x2++) {
                    var v = (z === 1) ? 61000 + ((x2 * 5 + y2 * 13) % 2000)
                                      : 60000 + ((x2 * 5 + y2 * 13 + z * 29) % 5536);
                    ip.set(x2, y2, v);
                }
            if (z === 2) { ip.set(0, 0, 65535); ip.set(1, 0, 60000); }
        }
        st.addSlice(which.toUpperCase() + z, ip);
    }
    var imp = new ImagePlus("s", st);
    if (which === "b") imp.setDisplayRange(60000, 65535);
    return imp;
}
function writeSpecimen() {
    var imp = buildSpecimen(SPEC[SPECIMEN], SPECIMEN);
    new FileSaver(imp).saveAsTiffStack(PRIS + "/s.tif");
    var o = new ImagePlus("o", new ByteProcessor(8, 8));
    new FileSaver(o).saveAsTiff(PRIS + "/o.tif");
}
function copyFile(from, to) {
    var opt = Java.type("java.nio.file.StandardCopyOption").REPLACE_EXISTING;
    Files.copy(Paths.get(from), Paths.get(to), opt);
}

function closeEverything() {
    try {
        var ids = WindowManager.getIDList();
        if (ids !== null) for (var i = 0; i < ids.length; i++) {
            var imp = WindowManager.getImage(ids[i]);
            if (imp === null) continue;
            imp.changes = false;
            try { imp.close(); } catch (e) {}
        }
    } catch (e) {}
    try {
        var ws = WindowManager.getNonImageWindows();
        if (ws !== null) for (var j = 0; j < ws.length; j++) {
            try { ws[j].close(); } catch (e) { try { ws[j].dispose(); } catch (x) {} }
        }
    } catch (e) {}
    drainEdt();
}

// THE PRECONDITION, AND WHAT IT DELIBERATELY DOES NOT DO.
//
// The same two-window order, roi, overlay, threshold and toolbar tool as
// `command_effects.js`'s `reset()` -- `Page Setup...` reads the roi (`roi.isArea()` decides
// whether a sixth checkbox exists, Printer.java:37,43) and `Set Measurements...` reads the
// window titles, so both are inputs here.
//
// It does NOT restore a single one of the ten terms, and that is the experiment: the
// `<reset only>` sentinel after the last row is what measures the leak, exactly as #173's did.
// `restoreStatics()` runs once, after the sentinel, so the same launch carries the leak and its
// repair without one hiding the other.
function reset() {
    closeEverything();
    var fs = new File(W).listFiles();
    if (fs !== null) for (var i = 0; i < fs.length; i++) { try { fs[i]["delete"](); } catch (e) {} }
    copyFile(PRIS + "/s.tif", W + "/s.tif");
    copyFile(PRIS + "/o.tif", W + "/o.tif");
    try { Java.type("ij.io.OpenDialog").setDefaultDirectory(W); } catch (e) {}
    try { Toolbar.getInstance().setTool(Toolbar.RECTANGLE); } catch (e) {}
    try { Toolbar.setForegroundColor(Color.white); } catch (e) {}
    try { Toolbar.setBackgroundColor(Color.black); } catch (e) {}

    // The second window first, so the specimen ends up frontmost and current. `second` is also
    // the title the armed `Set Measurements...` arm redirects to.
    var second = new ImagePlus("second", new ByteProcessor(16, 16));
    second.show();

    var imp = IJ.openImage(W + "/s.tif");
    if (imp === null) throw new java.lang.RuntimeException("could not reopen the specimen");
    imp.show();
    drainEdt();
    try { WindowManager.setCurrentWindow(imp.getWindow()); } catch (e) {}
    imp.setSlice(1);
    var ip = imp.getProcessor();
    var st = imp.getStatistics();
    var lo = Math.round(st.min + 0.20 * (st.max - st.min));
    var hi = Math.round(st.min + 0.78 * (st.max - st.min));
    imp.setRoi(new Roi(ROI_X, ROI_Y, ROI_W, ROI_H));
    var ov = new Overlay();
    ov.add(new Roi(4, 4, 8, 8));
    imp.setOverlay(ov);
    ip.setThreshold(lo, hi, ImageProcessor.NO_LUT_UPDATE);
    Undo.setup(Undo.FILTER, imp);
    imp.changes = true;
    drainEdt();
    try { WindowManager.setCurrentWindow(imp.getWindow()); } catch (e) {}
    try { imp.getWindow().toFront(); } catch (e) {}
    drainEdt();
    return imp;
}

// ---------------------------------------------------------------- the `armed` arm
// Six of the seven arms are an options string and the seventh is the absence of a file. Five of
// the seven rulings in `tools/empty_cells.py` owe exactly one of these readings and none has it,
// because the harness has no way to express a per-row precondition -- which is
// [#205](https://github.com/aseeber/PyFiji/issues/205)'s whole subject.
function armFor(order, armed) {
    if (ARM !== "armed") return { how: "-", options: OPTIONS };
    if (order === 140) {
        // `Startup...`'s other arm is the file being ABSENT: `getStartupMacro()` then returns
        // null (IJ.openAsString answers "Error: file not found", IJ.java:2233-2234) while
        // `gd.getNextText()` returns "", so :35's `!macro.equals(macro2)` passes and :36-38
        // writes. This is the exact re-drive the ruling prescribes.
        var removed = false;
        try {
            var f = new File(STARTUP_MACRO);
            if (f.exists()) removed = f["delete"]();
        } catch (e) {}
        return { how: removed ? "deleted <fiji>/macros/RunAtStartup.ijm"
                              : "RunAtStartup.ijm already absent",
                 options: OPTIONS };
    }
    return { how: "options: " + armed.replace(/\s+$/, ""), options: OPTIONS + " " + armed };
}

// ---------------------------------------------------------------- the walk
try {
    env("fiji.version", String(IJ.getVersion()));
    env("java.version", String(System.getProperty("java.version")));
    env("arm", ARM + (ARM === "pristine"
        ? " -- the precondition as reset() leaves it, so these cells are what the reference "
          + "would have recorded had the terms been present"
        : " -- each row's own guard pre-satisfied so the fork's OTHER arm runs; `armed_how` "
          + "says what was done and these are NOT reference cells"));
    env("specimen", SPECIMEN + " (" + SPEC[SPECIMEN].w + "x" + SPEC[SPECIMEN].h + "x"
        + SPEC[SPECIMEN].n + " " + SPEC[SPECIMEN].bd + "-bit) -- the other specimen is a "
        + "separate launch, so every pass is its row's first invocation");
    env("options string", path(OPTIONS));
    env("terms", TERMS.join(", ") + " -- `opts` is the digest #174 proposed, as ij1's own two "
        + "integers rather than a hash; the nine after it are what the digest cannot reach");
    env("row order", "the `order` column is each label's index in command-effects.tsv, and the "
        + "labels are driven in it");

    writeSpecimen();
    env("specimen written", "s.tif and o.tif under <tmp>/pristine");

    // A control: a pass that resets and runs nothing. Anything that moves here is this
    // instrument's own footprint rather than a row's, and its BEFORE value is what the two
    // rows after the walk are compared against.
    //
    // THE BASELINE IS CAPTURED AFTER THE FIRST RESET, NOT BEFORE IT, AND THE PRE-FLIGHT IS WHY.
    // Under a bare `jjs` the same file read `prefs.options=155648` here and `549601296` one row
    // later, because nothing had yet called `Prefs.load` and the first `IJ.run` did. Inside a
    // real Fiji that cannot happen -- startup loads the preferences long before this line -- but
    // a baseline that is only right on one rung is a baseline that will be read on the other.
    // Taken here, `BASE` is the control row's own before-value by construction, which is exactly
    // what `restoreStatics()` should be aiming at.
    reset();
    STARTUP_MACRO = resolveStartupMacro();
    env("startup macro path", STARTUP_MACRO === null ? "UNRESOLVED" : path(STARTUP_MACRO));
    env("startup macro backup", backupStartupMacro());
    BASE = captureBase();
    env("baseline opts", BASE.opts + " -- prefs.options/prefs.options2 as the launch found them");
    env("baseline shortcuts", "n=" + BASE.shortcuts.length
        + " -- Menus.pluginsPrefs as installPlugins left it (Menus.java:603,633)");
    settle();
    var beforeC = snapshot();
    settle();
    var afterC = snapshot();
    var cols = [ARM, SPECIMEN, "-", "<no command>", "-", "-", "-", "CONTROL", "0"];
    for (var i = 0; i < TERMS.length; i++) cols.push(pair(beforeC[i], afterC[i]));
    cols.push(movedOf(beforeC, afterC), "-",
              "reset() and a settle, nothing driven; anything moved here is the instrument's");
    writeRow(cols);
    say("control " + movedOf(beforeC, afterC));

    for (var r = 0; r < ROWS.length; r++) {
        var order = ROWS[r][0], label = ROWS[r][1], klass = ROWS[r][2];
        var argv = ROWS[r][3], note = ROWS[r][4], armed = ROWS[r][5];
        reset();
        var a = armFor(order, armed);
        settle();
        var before = snapshot();
        var res = runBounded(label, a.options);
        settle();
        var after = snapshot();
        var dlg = dialogs.isEmpty() ? "-" : String(dialogs.toString());
        dialogs.clear();
        cols = [ARM, SPECIMEN, String(order), label, klass, argv, a.how, res.outcome,
                String(res.ms)];
        for (var t = 0; t < TERMS.length; t++) cols.push(pair(before[t], after[t]));
        cols.push(movedOf(before, after), dlg,
                  res.err === null ? note : note + "; threw: " + res.err);
        writeRow(cols);
        say(KEY + " " + order + " " + label + " " + res.outcome + " " + res.ms + " ms  moved="
            + movedOf(before, after));
    }

    // THE SENTINEL, AND IT IS THE ONLY ROW THAT CAN SEE A LEAK. A row's own before/after pair
    // cannot: it says what the row did, not what survived the next reset. This row resets and
    // drives nothing, so its BEFORE value is the reading -- compare it with the control's.
    reset();
    settle();
    var beforeS = snapshot();
    settle();
    var afterS = snapshot();
    cols = [ARM, SPECIMEN, "-", "<reset only>", "-", "-", "-", "SENTINEL", "0"];
    for (var i2 = 0; i2 < TERMS.length; i2++) cols.push(pair(beforeS[i2], afterS[i2]));
    cols.push(movedOf(beforeS, afterS), "-",
              "after the last row; the BEFORE value is the reading -- what reset() restored");
    writeRow(cols);

    var leaked = [];
    for (var i3 = 0; i3 < TERMS.length; i3++)
        if (beforeS[i3] !== beforeC[i3]) leaked.push(TERMS[i3]);
    say("sentinel leaked: " + (leaked.length === 0 ? "-" : leaked.join(",")));
    env("terms that leak past reset()", leaked.length === 0
        ? "none -- every term reads what the control read"
        : leaked.join(", ") + " -- " + leaked.length + " of " + TERMS.length
          + " terms differ from the control, so reset() does not restore them");

    // THE REPAIR, MEASURED IN THE SAME LAUNCH. `restoreStatics()` then a reset, and the BEFORE
    // value is again the reading: a term still differing from the control is a term the
    // proposed repair cannot reach, and that residue is the honest cost of the key.
    var detail = restoreStatics();
    reset();
    settle();
    var beforeR = snapshot();
    settle();
    var afterR = snapshot();
    cols = [ARM, SPECIMEN, "-", "<reset+restore>", "-", "-", "-", "RESTORE", "0"];
    for (var i4 = 0; i4 < TERMS.length; i4++) cols.push(pair(beforeR[i4], afterR[i4]));
    cols.push(movedOf(beforeR, afterR), "-",
              "restoreStatics() then reset(); the BEFORE value is the reading -- " + detail);
    writeRow(cols);

    var residue = [];
    for (var i5 = 0; i5 < TERMS.length; i5++)
        if (beforeR[i5] !== beforeC[i5]) residue.push(TERMS[i5]);
    say("restore residue: " + (residue.length === 0 ? "-" : residue.join(",")));
    env("restoreStatics()", detail);
    env("terms the repair cannot reach", residue.length === 0
        ? "none -- every term is back at the control's reading, so the repair is complete"
        : residue.join(", ") + " -- still differ from the control after restoreStatics()");
    say("complete");
} catch (e) {
    env("FATAL", trace(e));
    say("FATAL " + trace(e));
} finally {
    watchOn = false;
    // THE ARMED ARM DELETED A FILE IN THE FIJI INSTALL. Restore it whatever happened, and say
    // so in the table, because a launch that dies must not leave the desktop changed.
    var putBack = false;
    try { putBack = restoreStartupMacro(); } catch (e) {}
    try {
        env("startup macro restored", putBack ? "yes" : "NO -- check " + path(STARTUP_BACKUP));
        env("startup macro final", startupStr());
    } catch (e) {}
    try { tsvw.flush(); tsvw.close(); } catch (e) {}
    try { envw.flush(); envw.close(); } catch (e) {}
    // `halt(0)`, not `quit()`: ij1's quit rewrites `~/.imagej/IJ_Prefs.txt`, and every reference
    // in this repo rests on that file being byte-identical across a launch.
    Runtime.getRuntime().halt(0);
}
