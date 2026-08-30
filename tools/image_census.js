// Image state no watched key reads: the six terms nine empty cells want -- #173.
//
// Run inside Fiji (docs/agents/measuring.md technique 1), through the launcher that holds the
// `fiji-session` lock. **Four times**, because two things vary and neither may be read off the
// other: the arm, and the specimen.
//   python tools/fiji_locks.py --launch tools/image_census.js --env PYFIJI_IC_ARM=pristine --env PYFIJI_IC_SPECIMEN=a
//   python tools/fiji_locks.py --launch tools/image_census.js --env PYFIJI_IC_ARM=pristine --env PYFIJI_IC_SPECIMEN=b
//   python tools/fiji_locks.py --launch tools/image_census.js --env PYFIJI_IC_ARM=armed --env PYFIJI_IC_SPECIMEN=a
//   python tools/fiji_locks.py --launch tools/image_census.js --env PYFIJI_IC_ARM=armed --env PYFIJI_IC_SPECIMEN=b
//   python tools/image_census.py --check
//
// ONE SPECIMEN PER LAUNCH, AND THAT IS #185's RULE APPLIED RATHER THAN RE-DERIVED
// ------------------------------------------------------------------------------
// `command_effects.js` used to drive specimen a then specimen b in one JVM, so pass a was a row's
// FIRST invocation there and pass b its SECOND -- a comparison of two things at once, which cost
// the reference ten evidence tiers (measuring.md, *Comparing two arms in one JVM*). Every pass
// here is its row's first invocation by construction, and the arm is a separate launch for the
// same reason. Four launches is the price of not having to argue about either.
//
// WHAT IS MISSING, AND WHY NINE ROWS LOOK LIKE SUCCESS
// ---------------------------------------------------
// Nine rows of `docs/wayfinder/empty-cells.tsv` mutate the specimen and the reference records
// `OK` with an empty observable, because the 42 watched keys sample none of the fields they
// write. `img.roi` is `roiStr()` -- `getType()` plus bounds, plus a mask digest only when the
// type is NOT RECTANGLE -- and `img.ovl` is `ovlStr()`, a size and one `type:bounds` per element.
// Between them they miss a roi's name, position, group, stroke, fill, corner diameter and
// *class*; an overlay's label flags, colour and font; `ImagePlus.hideOverlay`;
// `Analyzer.drawLabels`; `ImageCanvas.scaleToFit`; and `StackWindow.animate`. So a port that
// implements `Image > Overlay > Hide Overlay` as a no-op passes.
//
// SIX TERMS, AND THE SPLIT BETWEEN NEW KEY AND WIDENING IS THE EXPENSIVE PART
// --------------------------------------------------------------------------
// Four of the six are fields nothing watches: `hideovl`, `drawlabels`, `scalefit`, `animate`.
// Each is a NEW KEY, and a new key is not free -- `command_effects_join.py`'s `KEYS` is the
// anchor its `_decompose` parses every committed `after_all` with, key by key, marker by marker,
// so a 43rd entry makes `--check` refuse on all 424 rows. #172 measured that and
// [#202](https://github.com/aseeber/PyFiji/issues/202) owns the three-launch re-take.
//
// The other two are WIDENINGS of `img.roi` and `img.ovl`, and they are a different cost with a
// different shape:
//
//   * A widening leaves `KEYS` alone, so the anchored parse of `after_all` still holds. It is
//     the only one of the two that #202 does not gate.
//   * But it restates the VALUE of a key that 114 committed cells carry (`img.roi`) and 90 carry
//     (`img.ovl`) -- and NONE of those 114 or 90 is one of the nine. The nine all read `-` on
//     both passes. So the widening's whole blast radius lands on rows it buys nothing for.
//   * And it inherits a format constraint the new keys do not. `parse_terms` cuts each value at
//     the NEXT key's marker, and refuses a cell whose earliest and latest cut disagree. `img.roi`
//     is followed by `img.ovl` and `img.ovl` by `img.thr`, so a widened value that spells
//     `"; img.ovl="` or `"; img.thr="` is a refusal -- and a roi's NAME is user text. The digests
//     below therefore use `/` between terms and never `"; "`, and `safe()` strips the separator,
//     `=` and `;` out of every free-text term. A new key carrying the same text would have the
//     same problem; a widening is where it is easy to forget, because the key already parses.
//
// THE ARMS, AND EACH ONE IS A ROW'S OWN FORK RATHER THAN A GLOBAL SWITCH
// ---------------------------------------------------------------------
// `pristine` drives each row against the precondition exactly as `reset()` leaves it, so its
// cells are what the reference would have recorded had the terms been present. That is the
// answer to "what do the rows record once they join".
//
// `armed` pre-satisfies each row's own guard so the fork's OTHER arm runs -- `setAnimate(true)`
// before `Stop Animation`, `setHideOverlay(true)` before `Show Overlay`, an `OvalRoi` before
// `Image to Selection...`, `setScaleToFit(true)` before `Scale to Fit`. Six of the nine rulings
// in `tools/empty_cells.py` owe exactly this reading and none of them has it, because the
// harness has no way to express a per-row precondition. `armed_how` records what was done, per
// row, so no cell in this arm can be mistaken for a reference cell.
//
// WHAT `reset()` RESTORES, AND THE ONE TERM IT CANNOT
// --------------------------------------------------
// Five of the six terms are per-instance state on an object `reset()` rebuilds every row: it
// calls `closeEverything()` and then `imp.show()`, so the `ImagePlus`, its `StackWindow` and its
// `ImageCanvas` are new, and `imp.setOverlay(ov)` forces `hideOverlay` false at
// `ImagePlus.java:3381`. `Analyzer.drawLabels` is a private **static** and `reset()` never names
// it -- so `Overlay Options...` flipping it is a leak into every later row, and this instrument
// drives a `<reset only>` sentinel AFTER the last row so the leak has somewhere to show. A
// before/after pair on one row cannot see a leak; a row that runs nothing can.
//
// WHAT `session_witness.py --sweep` READS OF THIS FILE
// ---------------------------------------------------
// `threw`, on the arm guard below, and that is the honest outcome. The sweep runs every session
// instrument under `jjs` with no environment, so `PYFIJI_IC_ARM` is null and the guard refuses
// before a single Fiji API is touched. Defaulting it to make one census row prettier would trade
// a table nobody can attribute for nothing.

var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var CountDownLatch = Java.type("java.util.concurrent.CountDownLatch");
var TimeUnit = Java.type("java.util.concurrent.TimeUnit");
var CowList = Java.type("java.util.concurrent.CopyOnWriteArrayList");
var AwtWindow = Java.type("java.awt.Window");
var Dialog = Java.type("java.awt.Dialog");
var Container = Java.type("java.awt.Container");
var FileDialog = Java.type("java.awt.FileDialog");
var EventQueue = Java.type("java.awt.EventQueue");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var Color = Java.type("java.awt.Color");

var IJ = Java.type("ij.IJ");
var WindowManager = Java.type("ij.WindowManager");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var Overlay = Java.type("ij.gui.Overlay");
var StackWindow = Java.type("ij.gui.StackWindow");
var Toolbar = Java.type("ij.gui.Toolbar");
var Undo = Java.type("ij.Undo");
var FileSaver = Java.type("ij.io.FileSaver");

// ---------------------------------------------------------------- configuration
var REPO = "F:/PyFiji";
var RUN_DIR = System.getenv("PYFIJI_RUN_DIR");
var OUT = (RUN_DIR !== null && String(RUN_DIR).length > 0)
    ? String(RUN_DIR).replace(/\\/g, "/")
    : REPO + "/build/image-census";
new File(OUT).mkdirs();
var W = OUT + "/w";
new File(W).mkdirs();
var PRIS = OUT + "/pristine";
new File(PRIS).mkdirs();

// Both required, and neither defaulted: a launch that does not say which arm and which specimen
// it drove writes a table nothing can attribute, and a typo must not name a file.
var ARM = System.getenv("PYFIJI_IC_ARM");
ARM = (ARM === null || String(ARM).length === 0) ? null : String(ARM);
if (ARM !== "pristine" && ARM !== "armed")
    throw new java.lang.RuntimeException("PYFIJI_IC_ARM is '" + ARM + "'; it must be 'pristine' " +
        "or 'armed'. See the header: the arm is the fork, and an unnamed arm is an unattributable "
        + "table.");
var SPECIMEN = System.getenv("PYFIJI_IC_SPECIMEN");
SPECIMEN = (SPECIMEN === null || String(SPECIMEN).length === 0) ? null : String(SPECIMEN);
if (SPECIMEN !== "a" && SPECIMEN !== "b")
    throw new java.lang.RuntimeException("PYFIJI_IC_SPECIMEN is '" + SPECIMEN + "'; it must be " +
        "'a' or 'b'. One specimen per launch is #185's rule; see the header.");

// SPELLED OUT, NOT COMPOSED. `tools/session_witness.py` attributes a committed table to an
// instrument by scanning the instrument's source for the table's NAME, so
// `"image-census." + ARM + "." + SPECIMEN + ".tsv"` is invisible to it and the four tables would
// be four committed files no instrument claims. #172 hit this and needed a `RENAMED` entry;
// spelling all eight names costs six lines and needs no entry at all. Named without their
// directory on purpose: `safe_to_run` refuses to sweep an instrument whose live lines still name
// the committed directory, and it cannot tell a path from a sentence.
var KEY = ARM + "." + SPECIMEN;
var TSV = OUT + "/" + (KEY === "pristine.a" ? "image-census.pristine.a.tsv"
                     : KEY === "pristine.b" ? "image-census.pristine.b.tsv"
                     : KEY === "armed.a"    ? "image-census.armed.a.tsv"
                     :                        "image-census.armed.b.tsv");
var ENV = OUT + "/" + (KEY === "pristine.a" ? "image-census-env.pristine.a.tsv"
                     : KEY === "pristine.b" ? "image-census-env.pristine.b.tsv"
                     : KEY === "armed.a"    ? "image-census-env.armed.a.tsv"
                     :                        "image-census-env.armed.b.tsv");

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

// The nine labels, in `docs/wayfinder/command-effects.tsv`'s own row order, with that order
// spelled beside each so a reader can find the row. `Properties... ` CARRIES A TRAILING SPACE
// and that is not a typo: `Edit > Selection > Properties...` and `Image > Properties...` are two
// different rows with two different plugins, and the corpus separates them by exactly that
// space. Driving the wrong one is a silent substitution of `ij.plugin.filter.ImageProperties`
// for `ij.plugin.Selection`, and `IJ.run` would have found a command either way.
//
// Columns: order, label, arg (documentation -- `IJ.run` takes the label), the plugin, what the
// row is here to move, and the `armed` setup by name.
var ROWS = [
    [112, "Properties... ",        "ij.plugin.Selection",       "properties",
     "the roi's name/position/group/stroke/fill, via RoiProperties.java:205-283", "roi-dressed"],
    [123, "Image to Selection...", "ij.plugin.OverlayCommands", "image-roi",
     "installs an ImageRoi typed RECTANGLE (ImageRoi.java:27-28), so roi0 is blind", "roi-oval"],
    [139, "Rounded Rect Tool...",  "ij.plugin.RectToolOptions", "",
     "clamps the roi's strokeWidth 0>1 and sets strokeColor yellow (RectToolOptions.java:60,64)",
     "corner-20"],
    [192, "Stop Animation",        "ij.plugin.Animator",        "stop",
     "setAnimate(false) over an already-false running2 (StackWindow.java:342-345)", "animating"],
    [230, "Scale to Fit",          "ij.plugin.Zoom",            "scale",
     "setScaleToFit(true), false>true (Zoom.java:269-270)", "scalefit-on"],
    [235, "Hide Overlay",          "ij.plugin.OverlayCommands", "hide",
     "setHideOverlay(true), false>true (OverlayCommands.java:275-277)", "hidden"],
    [236, "Show Overlay",          "ij.plugin.OverlayCommands", "show",
     "setHideOverlay(false) over an already-false field (OverlayCommands.java:282)", "hidden"],
    [240, "Toggle Overlay",        "ij.plugin.OverlayCommands", "toggle",
     "setHideOverlay(!hideOverlay), false>true (ImagePlus.java:3428-3430)", "hidden"],
    [245, "Overlay Options...",    "ij.plugin.OverlayCommands", "options",
     "Analyzer.drawLabels(false) and overlay.drawBackgrounds(true) (RoiProperties.java:245-246)",
     "labels-off"]
];

// ---------------------------------------------------------------- output
var HEADER = ["arm", "spec", "order", "label", "klass", "arg", "armed_how", "outcome", "ms",
              "hideovl", "drawlabels", "ovllab", "scalefit", "animate",
              "roi", "ovl", "roi0", "ovl0", "moved", "dlg", "note"];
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
// stdout, not `IJ.log`: an `IJ.log` opens an `ij.text.TextWindow[Log]` that registers in
// `nonImageList` and would sit in every later reading. #172's first probe did exactly that.
function say(s) { System.out.println("[imgcensus] " + s); }
function trace(e) {
    var sw = new StringWriter();
    try { e.printStackTrace(new PrintWriter(sw)); } catch (x) { return String(e); }
    return String(sw).replace(/[\r\n]+/g, " | ").substring(0, 240);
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
// THE FORMAT CONSTRAINT, ENFORCED RATHER THAN DOCUMENTED. See the header: a value that spells
// `"; <nextkey>="` is a `parse_terms` refusal, and a roi's name is user text. `/` is this
// instrument's own term separator, so `=` and `;` and `"; "` can never appear in a free-text
// term whatever the user called the selection.
function safe(s) {
    if (s === null || s === undefined) return "null";
    return path(s).replace(/[;=]/g, "_").replace(/\//g, "_").replace(/\s+/g, " ");
}
function colorStr(c) {
    if (c === null) return "null";
    try { return "0x" + java.lang.Integer.toHexString(c.getRGB()); } catch (e) { return "ERR"; }
}
function fontStr(f) {
    if (f === null) return "null";
    try {
        return safe(f.getName()) + "," + f.getStyle() + "," + f.getSize();
    } catch (e) { return "ERR"; }
}

// ---------------------------------------------------------------- the six terms
// Each returns a short, TSV-safe, `parse_terms`-safe string, and each is the body a re-take
// moves into `command_effects.js`. `-` means "there was no image to ask", which is a different
// reading from any value and must not be conflated with one.
function cur() {
    try { return WindowManager.getCurrentImage(); } catch (e) { return null; }
}

// (1) NEW KEY `img.hide`. The one accessor of the six that is public, named, and reads exactly
// the field the row writes -- `ImagePlus.java:3417-3419`.
function hideovlStr(imp) {
    if (imp === null) return "-";
    try { return imp.getHideOverlay() ? "1" : "0"; } catch (e) { return "ERR"; }
}

// (2) NEW KEY `img.drawlab`. `Analyzer.drawLabels` is a PRIVATE STATIC with a setter and no
// getter (`public static void drawLabels(boolean)`), so reflection is not a shortcut here, it is
// the only route -- the same shape `command_effects.js`'s `staticField` already uses for
// `undoSlot`. And because it is a static, `reset()` cannot restore it; see the header.
function drawLabelsStr() {
    try {
        var f = Java.type("ij.plugin.filter.Analyzer").class.getDeclaredField("drawLabels");
        f.setAccessible(true);
        return f.getBoolean(null) ? "1" : "0";
    } catch (e) { return "ERR"; }
}

// (3) WIDENING of `img.ovl`. The five label accessors #173 names all exist as public methods on
// `ij.gui.Overlay` -- `getDrawLabels`, `getDrawNames`, `getDrawBackgrounds`, `getLabelColor`,
// `getLabelFont`. Kept in its own column here rather than glued onto `ovl` so the widening's
// delta is legible; a re-take appends it to `ovlStr`'s head.
function ovlLabelStr(imp) {
    if (imp === null) return "-";
    var ov = null;
    try { ov = imp.getOverlay(); } catch (e) { return "ERR"; }
    if (ov === null) return "none";
    try {
        return (ov.getDrawLabels() ? "L" : "l")
            + (ov.getDrawNames() ? "N" : "n")
            + (ov.getDrawBackgrounds() ? "B" : "b")
            + "/" + colorStr(ov.getLabelColor())
            + "/" + fontStr(ov.getLabelFont());
    } catch (e) { return "ERR"; }
}

// (4) NEW KEY `img.fit`. `ImageCanvas.getScaleToFit()` is public (`ImageCanvas.java:1772-1773`)
// and `img.mag` reads only `magnification`, which is a different field.
function scaleFitStr(imp) {
    if (imp === null) return "-";
    try {
        var ic = imp.getCanvas();
        if (ic === null) return "nocanvas";
        return ic.getScaleToFit() ? "1" : "0";
    } catch (e) { return "ERR"; }
}

// (5) NEW KEY `img.anim`. `StackWindow.getAnimate()` is public; a single-image window is not a
// `StackWindow` at all, so `nostack` is a third reading and not a false.
function animateStr(imp) {
    if (imp === null) return "-";
    try {
        var win = imp.getWindow();
        if (win === null) return "nowin";
        if (!(win instanceof StackWindow)) return "nostack";
        return win.getAnimate() ? "1" : "0";
    } catch (e) { return "ERR"; }
}

// (6) WIDENING of `img.roi`. Eight terms past `type:bounds`, and the CLASS is the one that buys
// `Image to Selection...` its cell: `ImageRoi`'s constructor calls
// `super(x, y, ip.getWidth(), ip.getHeight())` (`ImageRoi.java:27-28`), which types it RECTANGLE
// -- so `getType()` cannot tell an ImageRoi from the plain Roi it replaced, and `roiStr`'s mask
// digest is behind a `type != RECTANGLE` guard that an ImageRoi never trips.
function roiWideStr(imp) {
    if (imp === null) return "-";
    var roi = null;
    try { roi = imp.getRoi(); } catch (e) { return "ERR"; }
    if (roi === null) return "none";
    try {
        var b = roi.getBounds();
        var cls = String(roi.getClass().getName());
        var dot = cls.lastIndexOf(".");
        return roi.getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height
            + "/" + (dot < 0 ? cls : cls.substring(dot + 1))
            + "/name=" + safe(roi.getName())
            + "/pos=" + roi.getPosition()
            + "/grp=" + roi.getGroup()
            + "/stroke=" + colorStr(roi.getStrokeColor())
            + "/fill=" + colorStr(roi.getFillColor())
            + "/sw=" + roi.getStrokeWidth()
            + "/corner=" + roi.getCornerDiameter();
    } catch (e) { return "ERR"; }
}

// (7)+(8) TODAY's two digests, verbatim from `command_effects.js`, so the table itself says
// whether the widening is what buys the cell or whether the existing key would have moved
// anyway. Copied rather than imported because there is nothing to import from: the harness is
// one script, and a measurement taken with a patch that no longer exists is not reproducible.
function hexOfPixels(ip) {
    try {
        var n = ip.getWidth() * ip.getHeight();
        var h = 0;
        for (var i = 0; i < n; i++) h = (h * 31 + ip.get(i % ip.getWidth(),
            Math.floor(i / ip.getWidth()))) | 0;
        return "px" + java.lang.Integer.toHexString(h);
    } catch (e) { return "ERR"; }
}
function roiStr0(imp) {
    if (imp === null) return "-";
    var roi = null;
    try { roi = imp.getRoi(); } catch (e) { return "ERR"; }
    if (roi === null) return "none";
    try {
        var b = roi.getBounds();
        var s = roi.getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;
        if (roi.getType() !== Roi.RECTANGLE) {
            try {
                var m = roi.getMask();
                if (m !== null) s += ":" + hexOfPixels(m);
            } catch (e) {}
        }
        return s;
    } catch (e) { return "ERR"; }
}
function ovlStr0(imp) {
    if (imp === null) return "-";
    var ov = null;
    try { ov = imp.getOverlay(); } catch (e) { return "ERR"; }
    if (ov === null) return "none";
    try {
        var s = "" + ov.size();
        for (var i = 0; i < ov.size(); i++) {
            var b = ov.get(i).getBounds();
            s += "/" + ov.get(i).getType() + ":" + b.x + "," + b.y + "," + b.width + ","
                + b.height;
        }
        return s;
    } catch (e) { return "ERR"; }
}
// The widened overlay digest: `ovlStr0`'s body with each element's own class and label-bearing
// fields. Separate from `ovllab`, which is the Overlay's own state rather than its elements'.
function ovlWideStr(imp) {
    if (imp === null) return "-";
    var ov = null;
    try { ov = imp.getOverlay(); } catch (e) { return "ERR"; }
    if (ov === null) return "none";
    try {
        var s = "" + ov.size();
        for (var i = 0; i < ov.size(); i++) {
            var r = ov.get(i);
            var b = r.getBounds();
            var cls = String(r.getClass().getName());
            var dot = cls.lastIndexOf(".");
            s += "/" + r.getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height
                + ":" + (dot < 0 ? cls : cls.substring(dot + 1))
                + ":" + safe(r.getName())
                + ":" + colorStr(r.getStrokeColor())
                + ":" + colorStr(r.getFillColor());
        }
        return s;
    } catch (e) { return "ERR"; }
}

var TERMS = ["hideovl", "drawlabels", "ovllab", "scalefit", "animate", "roi", "ovl",
             "roi0", "ovl0"];
function snapshot() {
    var imp = cur();
    return [hideovlStr(imp), drawLabelsStr(), ovlLabelStr(imp), scaleFitStr(imp),
            animateStr(imp), roiWideStr(imp), ovlWideStr(imp), roiStr0(imp), ovlStr0(imp)];
}
// A term column always carries `before>after`, even when the two are equal, so a reader never
// has to know a convention to tell "did not move" from "moved to what it held". `moved` is the
// index: the term names that differ, in term order, and `-` when none does.
function pair(b, a) { return b + ">" + a; }
function movedOf(before, after) {
    var out = [];
    for (var i = 0; i < TERMS.length; i++) if (before[i] !== after[i]) out.push(TERMS[i]);
    return out.length === 0 ? "-" : out.join(",");
}

// ---------------------------------------------------------------- the dismisser
// `command_effects.js`'s, in the same shape: a modal dialog blocks the thread that opened it,
// and `Properties... ` and `Overlay Options...` are both `GenericDialog` rows. Cancel before No
// before OK before Yes, because a cancel does the least.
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
//   2. THE LABEL COMPARISON TRIMS. ij1's OK button is `"  OK  "` -- four spaces, read straight
//      off `getLabel()` in `docs/wayfinder/stackwin-widgets.tsv` -- so an untrimmed
//      `=== "ok"` cannot match it and a box whose only answer is OK fell to the branch above
//      instead of being clicked. That is how a sweep of this shape reaches the park at all.
var dialogs = new CowList();
var watchOn = true;
var AwtButton = Java.type("java.awt.Button");
var CANCEL_ORDER = ["cancel", "don't save", "no", "ok", "yes", "close"];
function describe(win) {
    var cls = "?";
    try { cls = String(win.getClass().getName()); } catch (e) {}
    var title = "";
    try { title = win.getTitle === undefined ? "" : String(win.getTitle()); } catch (e) {}
    return cls + "[" + path(title) + "]";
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
    EventQueue.invokeLater(function () {
        try {
            if (isSwing) b.doClick();
            else b.dispatchEvent(new ActionEvent(b, ActionEvent.ACTION_PERFORMED, b.getLabel()));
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
}, "imgcensus-dismisser");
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
    }, "imgcensus-run");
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
// b a 96x64x16 16-bit one whose slice 1 holds neither the global min nor the global max. Built
// here rather than read from a fixture because the harness builds them the same way -- there is
// no committed specimen file to share.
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
    var Files = Java.type("java.nio.file.Files");
    var Paths = Java.type("java.nio.file.Paths");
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

// The precondition, reduced to what the six terms can see. `command_effects.js`'s `reset()` does
// a dozen more things -- preferences, the window cascade, the clipboard, a results table, an
// undo slot -- and none of them is readable by any term here, so reproducing them would add
// nothing but ways to differ from the harness. What IS reproduced exactly: the two-window
// order, the roi, the overlay, the threshold and the toolbar tool, because every one of those is
// an input to one of the nine rows.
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

    // The second window first, so the specimen ends up frontmost and current -- and `second` is
    // what `Image to Selection...` turns into an ImageRoi (`OverlayCommands.java:235-241`).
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
// One function, one row, and it returns what it did so the cell says so. Every branch here
// pre-satisfies a guard the `pristine` arm leaves unsatisfied -- and six of the nine rulings in
// `tools/empty_cells.py` ask for exactly one of these readings and have none.
function arm(how, imp) {
    if (ARM !== "armed") return "-";
    try {
        if (how === "hidden") {
            // `Show Overlay`'s :282 writes false over false and `Toggle Overlay` flips 0>1; with
            // the field already true, show becomes a real write and toggle gives 1>0.
            imp.setHideOverlay(true);
            drainEdt();
            return "setHideOverlay(true)";
        }
        if (how === "animating") {
            // `Stop Animation` is inert by construction against a stack that is not animating:
            // `running2` is already false, so :345 writes false over false. This is the arm the
            // ruling owes and the harness cannot express.
            var win = imp.getWindow();
            if (!(win instanceof StackWindow)) return "NOT A STACKWINDOW";
            win.setAnimate(true);
            drainEdt();
            try { Thread.sleep(300); } catch (e) {}
            return "setAnimate(true)";
        }
        if (how === "scalefit-on") {
            // `Zoom.java:264-267` -- the SECOND-invocation arm, which clears the mode and calls
            // `ic.unzoom()`. Reachable only with the flag already set.
            var ic = imp.getCanvas();
            if (ic === null) return "NO CANVAS";
            ic.setScaleToFit(true);
            drainEdt();
            return "setScaleToFit(true)";
        }
        if (how === "labels-off") {
            // Both of `Overlay Options...`'s writes pre-applied, so the row becomes an identity
            // arm. If the pristine arm shows the flips and this one shows none, the writes are
            // unguarded and the pristine reading is the whole effect.
            Java.type("ij.plugin.filter.Analyzer").drawLabels(false);
            var ov = imp.getOverlay();
            if (ov !== null) ov.drawBackgrounds(true);
            drainEdt();
            return "Analyzer.drawLabels(false)+overlay.drawBackgrounds(true)";
        }
        if (how === "roi-dressed") {
            // `RoiProperties`'s fields all default off the roi itself, so against a bare roi
            // every write puts back what was there. Dressed, the macro-forced `fillc="none"` at
            // :102-104 has a fill colour to CLEAR -- which is the divergence #173 says is
            // hiding under the missing key, and this is the row that measures it.
            var roi = imp.getRoi();
            roi.setName("dressed");
            roi.setStrokeColor(Color.red);
            roi.setFillColor(Color.blue);
            roi.setStrokeWidth(3.0);
            roi.setPosition(2);
            roi.setGroup(4);
            roi.setCornerDiameter(6);
            imp.setRoi(roi);
            drainEdt();
            return "name+stroke+fill+sw3+pos2+grp4+corner6";
        }
        if (how === "roi-oval") {
            // An OvalRoi trips `roiStr`'s `type != RECTANGLE` guard, so `roi0` carries a mask
            // digest BEFORE and a bare rectangle after. That measures whether dropping the guard
            // alone would buy this row a cell, or whether the class term is what does it.
            imp.setRoi(new OvalRoi(ROI_X, ROI_Y, ROI_W, ROI_H));
            drainEdt();
            return "setRoi(OvalRoi)";
        }
        if (how === "corner-20") {
            // Not a precondition but an options string: `corner=20` is the one arm of this row
            // the existing 42 keys can already see (`prefs` gains `toolbar.arc.size=20`,
            // `Toolbar.java:1035-1040`), driven here so the roi terms and that arm are one
            // reading rather than two.
            return "options corner=20";
        }
    } catch (e) { return "ARM FAILED: " + trace(e); }
    return "UNKNOWN ARM " + how;
}
function optionsFor(how) {
    return (ARM === "armed" && how === "corner-20") ? "corner=20" : OPTIONS;
}

// ---------------------------------------------------------------- the walk
try {
    env("fiji.version", String(IJ.getVersion()));
    env("java.version", String(System.getProperty("java.version")));
    env("arm", ARM + (ARM === "pristine"
        ? " -- the precondition as reset() leaves it, so these cells are what the reference "
          + "would have recorded had the six terms been present"
        : " -- each row's own guard pre-satisfied so the fork's OTHER arm runs; `armed_how` "
          + "says what was done and these are NOT reference cells"));
    env("specimen", SPECIMEN + " (" + SPEC[SPECIMEN].w + "x" + SPEC[SPECIMEN].h + "x"
        + SPEC[SPECIMEN].n + " " + SPEC[SPECIMEN].bd + "-bit) -- the other specimen is a "
        + "separate launch, so every pass is its row's first invocation");
    env("options string", path(OPTIONS));
    env("terms", TERMS.join(", ") + " -- four new keys (hideovl, drawlabels, scalefit, animate), "
        + "two widenings (roi, ovl), and roi0/ovl0 are TODAY's digests verbatim so the table "
        + "says whether the widening is what buys the cell");
    env("row order", "the `order` column is each label's index in command-effects.tsv, and the "
        + "labels are driven in it; `Properties... ` carries a trailing space and it is the "
        + "corpus's own disambiguator against Image > Properties...");

    writeSpecimen();
    env("specimen written", "s.tif and o.tif under <tmp>/pristine");

    // A control: a pass that resets and runs nothing. Anything that moves here is this
    // instrument's own footprint rather than a row's.
    var impC = reset();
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
        var argv = ROWS[r][3], note = ROWS[r][4], how = ROWS[r][5];
        var imp = reset();
        var armed = arm(how, imp);
        settle();
        var before = snapshot();
        var res = runBounded(label, optionsFor(how));
        settle();
        var after = snapshot();
        var dlg = dialogs.isEmpty() ? "-" : String(dialogs.toString());
        dialogs.clear();
        cols = [ARM, SPECIMEN, String(order), label, klass, argv, armed, res.outcome,
                String(res.ms)];
        for (var t = 0; t < TERMS.length; t++) cols.push(pair(before[t], after[t]));
        cols.push(movedOf(before, after), dlg,
                  res.err === null ? note : note + "; threw: " + res.err);
        writeRow(cols);
        say(KEY + " " + order + " " + label + " " + res.outcome + " " + res.ms + " ms  moved="
            + movedOf(before, after));
    }

    // THE SENTINEL, AND IT IS THE ONLY ROW THAT CAN SEE A LEAK. `Overlay Options...` is the last
    // of the nine in corpus order, so nothing follows it and its own after-value cannot say
    // whether the flip it made survives a reset. This row resets and drives nothing: its
    // BEFORE-value is the reading. `drawlabels` is the term at risk, because it is the only one
    // of the six that lives in a static rather than on an object reset() rebuilds.
    var impS = reset();
    settle();
    var beforeS = snapshot();
    settle();
    var afterS = snapshot();
    cols = [ARM, SPECIMEN, "-", "<reset only>", "-", "-", "-", "SENTINEL", "0"];
    for (var i2 = 0; i2 < TERMS.length; i2++) cols.push(pair(beforeS[i2], afterS[i2]));
    cols.push(movedOf(beforeS, afterS), "-",
              "after the last row; the BEFORE value is the reading -- what reset() restored");
    writeRow(cols);
    say("sentinel drawlabels=" + beforeS[1] + " (control had " + beforeC[1] + ")");

    env("reset restored drawlabels", beforeS[1] === beforeC[1]
        ? "yes -- sentinel and control agree at " + beforeC[1]
        : "NO -- control read " + beforeC[1] + " and the post-walk sentinel reads " + beforeS[1]
          + ", so Analyzer.drawLabels leaks past reset()");
    say("complete");
} catch (e) {
    env("FATAL", trace(e));
    say("FATAL " + trace(e));
} finally {
    watchOn = false;
    try { tsvw.flush(); tsvw.close(); } catch (e) {}
    try { envw.flush(); envw.close(); } catch (e) {}
    // `halt(0)`, not `quit()`: ij1's quit rewrites `~/.imagej/IJ_Prefs.txt`, and every reference
    // in this repo rests on that file being byte-identical across a launch.
    Runtime.getRuntime().halt(0);
}
