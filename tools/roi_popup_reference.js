// The image canvas's *second* right-click menu — `ImageCanvas.addRoiPopupMenu`'s
// eight rows — and which image a click on one of them acts on.
//
// Run inside Fiji (docs/agents/measuring.md technique 1):
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//       --run F:/PyFiji/tools/roi_popup_reference.js
//
// WHY THIS IS NOT AN ARM OF `command_inventory.js`
//
// That script walks the menu bar and `Menus.getPopupMenu()` and says of itself that
// *"nothing here calls `IJ.run`, opens a dialog or touches an image"*. This surface
// cannot be reached without an image: `addRoiPopupMenu` is an instance method on an
// `ImageCanvas`, and an `ImageCanvas` is constructed around an `ImagePlus`. Adding an
// image to that script would break a hygiene claim its own header makes, so the third
// surface gets its own script and its own asset — which is also the honest shape,
// because these eight rows are built by neither of the two mechanisms that script's
// `generator` column is about. They are eight literal `addPopupItem` calls
// (`ImageCanvas.java:1807-1814`), so `generator` would read `ij1-source` on all eight
// and carry no information.
//
// THE COLUMNS ARE `command-inventory.tsv`'s FIRST THIRTEEN, plus three of this
// surface's own. The first thirteen are what `command_survey.compare_trees` and
// `report_converse` read, so the rows concatenate onto the measurement without a
// second vocabulary. The twelve provenance columns are *absent rather than empty*:
// there is no props key, no jar and no `getJarFileForMenuEntry` answer for a row
// nobody installed, and a column of blanks would read as "asked and got nothing".
//
// WHAT A CLICK SENDS IS THE POINT OF THE `action` COLUMN. Three of the eight rows
// carry a `setActionCommand` their label is not, and `MenuItem.getActionCommand()`
// returns the label when nothing set one — so the column is the oracle for all eight
// at once, the same reading `command_inventory.js` uses to find a `Help ▸ Examples`
// row. `ROI Properties... `'s command is `Properties... ` **with a trailing space**,
// and that space is load-bearing: `Edit ▸ Selection ▸ Properties... ` has it and
// `Image ▸ Properties...` does not, so the space is what picks the selection command
// out of two. Which is why `tsv` here collapses tabs and newlines and *not*
// whitespace generally.
//
// AND WHICH IMAGE THE CLICK ACTS ON IS MEASURED WITH A CONTROL.
// `ImageJ.actionPerformed` reads `item.getParent()==Menus.getPopupMenu()`
// (`ImageJ.java:369`) to decide whether to take the image off the canvas the popup
// hangs from. This popup is a *different* `PopupMenu` object, so that test is false
// and `imp` stays null — which means the eight rows act on the **front** image and
// not on the canvas that was right-clicked. Reading that off the source is a
// deduction; here it is a measurement, because an `ij.CommandListener` runs inside
// `Executer.run` on the Executer's own thread, where `WindowManager.getCurrentImage()`
// resolves the thread-local `setTempCurrentImage` that `new Executer(cmd, imp)` sets.
// Returning null from the listener aborts the command, so nothing runs and no dialog
// opens. The **control** is the same dispatch through `Menus.getPopupMenu()` after
// re-parenting it to the same canvas, exactly as `handlePopupMenu` does: that one must
// report the canvas's image, or the harness is measuring itself rather than ij1.
//
// HYGIENE. Nothing here writes a preference. One image is shown, because
// `WindowManager.getActiveImage()` needs a `currentWindow` for the control to be able
// to differ from it, and **no window is closed** — `ImageWindow.close()` writes
// `image.loc` back to the preferences file (`ImageWindow.java:458`), which is the
// hazard measuring.md records. The exit is `Runtime.getRuntime().halt(0)`, and ij1's
// own window listener is swapped for a logging one first, because the chain
// `windowClosing` → `quit()` → `savePreferences()` is a *different* exit from the one
// `halt(0)` governs.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var Runtime = Java.type("java.lang.Runtime");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var CountDownLatch = Java.type("java.util.concurrent.CountDownLatch");
var TimeUnit = Java.type("java.util.concurrent.TimeUnit");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var WindowAdapter = Java.type("java.awt.event.WindowAdapter");
var Point = Java.type("java.awt.Point");

var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var Prefs = Java.type("ij.Prefs");
var Executer = Java.type("ij.Executer");
var WindowManager = Java.type("ij.WindowManager");
var CommandListener = Java.type("ij.CommandListener");
var Roi = Java.type("ij.gui.Roi");
var Toolbar = Java.type("ij.gui.Toolbar");
var ImageCanvas = Java.type("ij.gui.ImageCanvas");

var OUT = "F:/PyFiji/build/roi-popup";
var WATCHDOG_MS = 300000;
//: Bounded rather than indefinite, per measuring.md: an `invokeAndWait` with no timeout
//: is how a whole launch stalls with nothing to end it.
var LATCH_S = 5;

new File(OUT).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/roi-popup-log.txt"), "UTF-8");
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
// For committed columns. The trace names this file's absolute path; `toString`
// does not, and it is the part that says what went wrong anyway.
function safe(e) { return String(e).replace(/[\t\r\n]+/g, " "); }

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

// ---------------------------------------------------------------- writers
function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++) {
        // Tabs and newlines only — see the header. A trailing space is a measurement
        // on this surface, not whitespace to tidy.
        out.push(String(cols[i]).replace(/[\t\r\n]+/g, " "));
    }
    return out.join("\t");
}

var FIJI_DIR = "";
var HOME = "";
try { FIJI_DIR = String(IJ.getDirectory("imagej")).replace(/\\/g, "/").replace(/\/$/, ""); } catch (e) {}
try { HOME = String(System.getProperty("user.home")).replace(/\\/g, "/"); } catch (e) {}

function path(s) {
    var t = String(s).replace(/\\/g, "/");
    if (FIJI_DIR.length > 3) t = t.split(FIJI_DIR).join("<fiji>");
    if (HOME.length > 3) t = t.split(HOME).join("<home>");
    return t;
}

function writeTsv(name, rows) {
    var w = new OutputStreamWriter(new FileOutputStream(OUT + "/" + name), "UTF-8");
    w.write(rows.join("\n") + "\n");
    w.close();
    say("wrote " + name + "  (" + (rows.length - 1) + " rows)");
}

var envRows = [tsv(["what", "value"])];
function env(what, value) {
    envRows.push(tsv([what, value]));
    say(what + " = " + value);
}

//: `command-inventory.tsv`'s first thirteen columns, then three of this surface's own:
//:
//:   listener   which object `addActionListener` was handed. All eight are `ij`, which
//:              is the difference from `MacroInstaller`'s popup and the reason the two
//:              popups dispatch differently (#72).
//:   entry      `Menus.getCommands().get(action)` — what the *command table* has for
//:              what this row sends. `NONE` would mean a row ij1 answers with
//:              "Unrecognized command", which is what `<popup>`'s `Duplicate Image...`
//:              is; this surface turns out to have none of those.
//:   at_path    where else in the tree that same command is reachable from. These eight
//:              rows invent no command: every one of them is a second door onto a row
//:              the menu bar already has, which is what makes the eight *leaves* and
//:              not eight commands.
var menuRows = [tsv(["menu", "path", "idx", "depth", "label", "trailing", "kind",
    "n_items", "enabled", "accel", "accel_shift", "accel_text", "action",
    "listener", "entry", "at_path"])];

// ---------------------------------------------------------------- reflection
function declared(cls, name) {
    var f = cls.class.getDeclaredField(name);
    f.setAccessible(true);
    return f;
}

function method(cls, name) {
    var m = cls.class.getDeclaredMethod(name);
    m.setAccessible(true);
    return m;
}

// ---------------------------------------------------------------- the walk
try {

var ij = IJ.getInstance();
if (ij === null) throw new java.lang.RuntimeException("no ImageJ instance");

env("fiji.version", IJ.getVersion());
env("java.version", System.getProperty("java.version"));

// ij1 registers this on itself at `ImageJ.java:191`, and it is the exit `halt(0)` does
// not govern: `windowClosing` → `quit()` → `savePreferences()` rewrites `IJ_Prefs.txt`.
// Swapped rather than merely noted, because a launch that ends this way ends with no
// exception and no final log line — which is indistinguishable from one that never
// started.
try {
    var listeners = ij.getWindowListeners();
    var dropped = 0;
    for (var li = 0; li < listeners.length; li++) {
        if (listeners[li] === ij) { ij.removeWindowListener(listeners[li]); dropped++; }
    }
    ij.addWindowListener(new WindowAdapter({
        windowClosing: function (e) { say("MAIN WINDOW CLOSING - prefs NOT saved"); }
    }));
    env("ImageJ window listener swapped", dropped + " of " + listeners.length);
} catch (e) { env("ImageJ window listener swapped", "THREW " + safe(e)); }

// Two images. `B` is shown so `WindowManager.getActiveImage()` has a `currentWindow`
// (`WindowManager.java:101`); `A` is never shown, because a canvas needs no window —
// `new ImageCanvas(imp)` reads only the image's dimensions (`ImageCanvas.java:94-110`).
// One window on screen rather than two is the smaller footprint, and neither is closed.
var impA = IJ.createImage("roi-popup-A", "8-bit ramp", 64, 48, 1);
var impB = IJ.createImage("roi-popup-B", "8-bit ramp", 32, 24, 1);
impB.show();
IJ.wait(200);
env("front image", WindowManager.getCurrentImage().getTitle());
env("canvas image", impA.getTitle());

var roi = new Roi(8, 8, 20, 16);
impA.setRoi(roi);

var canvas = new ImageCanvas(impA);

// `addRoiPopupMenu` is package-private and its field is private; both are the readable
// end of the same thing. Calling the real method rather than rebuilding its eight calls
// is the point — a hand-built `PopupMenu` here would measure this script.
method(ImageCanvas, "addRoiPopupMenu").invoke(canvas);
var field = declared(ImageCanvas, "roiPopupMenu");
var popup = field.get(canvas);
if (popup === null) throw new java.lang.RuntimeException("roiPopupMenu is null after the call");

env("roiPopupMenu.getItemCount()", popup.getItemCount());
env("roiPopupMenu.getParent() is the canvas", popup.getParent() === canvas ? "yes" : "no");
env("roiPopupMenu.getParent() class", popup.getParent() === null ? "null"
    : String(popup.getParent().getClass().getName()));
// `addRoiPopupMenu` is guarded by `if (roiPopupMenu==null)` at the call site
// (`:1322-1323`), so one canvas builds one popup and shows it again — the same
// build-once shape `Menus.popup` has, but per canvas rather than per program.
env("Menus.getPopupMenu() is the same object", popup === Menus.getPopupMenu() ? "yes" : "no");
// `GUI.scalePopupMenu` (`GUI.java:201-218`) sets a font only when `Menus.getFontSize()`
// is non-zero or the gui scale is not 1. A first draft of this comment said *"on this
// install both are the identity, so the popup keeps AWT's own font"* — measured, the
// font size is **15** and the branch fires, so the popup does get a font set. It is
// `Menus.getFont(false)`, which is what `getCachedFont()` returns to the *image* popup
// (`Menus.java:1195`) as well, so the two popups end up with one font by two different
// calls. Note `new Font("SanSerif", ...)` (`Menus.java:1673`) — ij1's own spelling of
// the logical family, one `s` short of `SansSerif`, which is why the measured font
// reads `family=Dialog,name=SanSerif`: Java falls back to `Dialog`.
env("Menus.getFontSize()", Menus.getFontSize());
env("Prefs.getGuiScale()", Prefs.getGuiScale());
env("roiPopupMenu.getFont()", popup.getFont() === null ? "null" : String(popup.getFont()));

// Where else each command is reachable. Built from the menu bar so the answer is what
// is on screen rather than what the table holds: a command in the table with no row is
// not a second door.
var byCommand = {};
function indexBar() {
    var mbar = ij.getMenuBar();
    function walk(menu, prefix) {
        for (var i = 0; i < menu.getItemCount(); i++) {
            var item = menu.getItem(i);
            var label = String(item.getLabel());
            if (item instanceof java.awt.Menu) { walk(item, prefix + " > " + label); continue; }
            if (label === "-") continue;
            var ac = item.getActionCommand();
            var cmd = ac === null ? label : String(ac);
            if (byCommand[cmd] === undefined) byCommand[cmd] = [];
            byCommand[cmd].push(prefix + " > " + label);
        }
    }
    for (var m = 0; m < mbar.getMenuCount(); m++) {
        var top = mbar.getMenu(m);
        walk(top, String(top.getLabel()));
    }
}
indexBar();
env("menu-bar commands indexed", (function () { var n = 0; for (var k in byCommand) n++; return n; })());

var cmds = Menus.getCommands();
var items = [];
for (var i = 0; i < popup.getItemCount(); i++) {
    var item = popup.getItem(i);
    var label = String(item.getLabel());
    var ac = item.getActionCommand();
    var command = ac === null ? label : String(ac);
    items.push([item, label, command]);

    var lsnrs = "";
    try {
        var arr = item.getActionListeners();
        var names = [];
        for (var k = 0; k < arr.length; k++) names.push(arr[k] === ij ? "ij" : String(arr[k]));
        lsnrs = names.join("|");
    } catch (e) { lsnrs = "THREW " + safe(e); }

    var entry = cmds.get(command);
    var where = byCommand[command];
    menuRows.push(tsv(["<roipopup>", "<roipopup> > " + label, i, 1, label,
        /\s$/.test(label) ? "yes" : "", label === "-" ? "separator" : "item", "",
        item.isEnabled() ? "yes" : "no",
        // `PopupMenu` items never carry a shortcut — `WMenuItemPeer` suppresses the
        // column in popups (JDK 6288578, #20) — so these three are measured empty
        // rather than assumed so.
        (function () {
            var sc = item.getShortcut();
            return sc === null ? "" : sc.getKey();
        })(),
        (function () {
            var sc = item.getShortcut();
            return sc === null ? "" : (sc.usesShiftModifier() ? "yes" : "");
        })(),
        (function () {
            var sc = item.getShortcut();
            return sc === null ? "" : String(sc.toString());
        })(),
        // Empty where the command *is* the label, as `command_inventory.js` writes it,
        // so a non-empty cell is exactly the "sends something else" claim.
        command === label ? "" : command,
        lsnrs,
        entry === null ? "NONE" : path(entry),
        where === undefined ? "" : where.join(" | ")]));
}
say("roi popup: " + items.length + " items");

// ------------------------------------------------ which image a click acts on
// A `CommandListener` runs at the top of `Executer.run` (`:57-62`) on the Executer's
// own thread — the one `new Executer(cmd, imp)` put `imp` on through
// `setTempCurrentImage(thread, imp)` (`:49-50`). So reading
// `WindowManager.getCurrentImage()` from inside it reads exactly the image the command
// would have used, and returning null stops the command before `runCommand`.
var seen = null;
var latch = null;
var probe = new CommandListener(function (command) {
    try {
        var imp = WindowManager.getCurrentImage();
        seen = (imp === null ? "null" : String(imp.getTitle()));
    } catch (e) { seen = "THREW " + safe(e); }
    if (latch !== null) latch.countDown();
    return null;                       // abort: nothing runs, no dialog opens
});
Executer.addCommandListener(probe);

function whichImage(item, command) {
    seen = null;
    latch = new CountDownLatch(1);
    ij.actionPerformed(new ActionEvent(item, ActionEvent.ACTION_PERFORMED, command));
    var got = latch.await(LATCH_S, TimeUnit.SECONDS);
    return got ? seen : "TIMEOUT after " + LATCH_S + "s";
}

var witnessRows = [tsv(["case", "popup", "row", "sends", "acted on", "expected"])];
try {
    // The subject: a row of the ROI popup, whose parent is not `Menus.getPopupMenu()`.
    var subject = items[7];            // `Measure`, the last row and the plainest command
    witnessRows.push(tsv(["subject", "roiPopupMenu", subject[1], subject[2],
        whichImage(subject[0], subject[2]), impB.getTitle() + " (the front image)"]));

    // The control: `Menus.getPopupMenu()`, re-parented to the *same* canvas exactly as
    // `handlePopupMenu` does at `:1331`. Same canvas, same dispatch, same thread — the
    // only difference is which popup the row hangs from, which is the whole claim.
    var imagePopup = Menus.getPopupMenu();
    if (imagePopup === null) {
        witnessRows.push(tsv(["control", "null", "", "", "NO IMAGE POPUP INSTALLED", ""]));
    } else {
        canvas.add(imagePopup);
        var cItem = imagePopup.getItem(1);
        var cAc = cItem.getActionCommand();
        var cCmd = cAc === null ? String(cItem.getLabel()) : String(cAc);
        witnessRows.push(tsv(["control", "Menus.getPopupMenu()", String(cItem.getLabel()),
            cCmd, whichImage(cItem, cCmd), impA.getTitle() + " (the canvas's image)"]));
    }
} catch (e) {
    witnessRows.push(tsv(["FAILED", "", "", "", "THREW " + safe(e), ""]));
    say("witness failed: " + trace(e));
}
Executer.removeCommandListener(probe);

// ------------------------------------------------ the four arms' own inputs
// `handlePopupMenu` (`:1304-1334`) has four outcomes and each gate reads a value from
// somewhere else. Recorded so the transcription's constants are measured rather than
// copied, and so the two arms PyFiji has no tool to reach are named with the numbers
// that would reach them.
env("Toolbar.getToolId()", Toolbar.getToolId());
env("Toolbar.OVAL", Toolbar.OVAL);
env("Toolbar.HAND", Toolbar.HAND);
env("Toolbar.MAGNIFIER", Toolbar.MAGNIFIER);
env("Toolbar.getBrushSize()", Toolbar.getBrushSize());
env("Roi.CONSTRUCTING", Roi.CONSTRUCTING);
env("Roi.NORMAL", Roi.NORMAL);
env("Roi.MOVING_HANDLE", Roi.MOVING_HANDLE);
env("Roi.COMPOSITE", Roi.COMPOSITE);
env("Roi.POLYGON/POLYLINE/ANGLE", Roi.POLYGON + "/" + Roi.POLYLINE + "/" + Roi.ANGLE);
// The state a `Roi(x,y,w,h)` is born in — `NORMAL` (`Roi.java:163`) — against the one
// `Roi(sx,sy,imp)` is, which is `CONSTRUCTING` (`:215`). Two constructors, two states,
// and only the second is the one a drag uses.
env("new Roi(8,8,20,16).getState()", roi.getState());
env("new Roi(8,8,20,16).size()", roi.size());
env("new Roi(8,8,imp).getState()", new Roi(8, 8, impA).getState());
env("new Roi(8,8,imp).size()", new Roi(8, 8, impA).size());
// The gate itself, at the box's four corners and one pixel outside each. `Roi.contains`
// is `new Rectangle(x,y,w,h).contains(x,y)` (`:1525-1532`) — a half-open box — so the
// far edges are *outside*, which is the boundary rather than a sample.
var probes = [[8, 8], [27, 23], [28, 8], [8, 24], [7, 8], [8, 7], [27, 24], [28, 23]];
for (var p = 0; p < probes.length; p++) {
    env("roi.contains(" + probes[p][0] + "," + probes[p][1] + ")",
        roi.contains(probes[p][0], probes[p][1]) ? "yes" : "no");
}
// The long click's own two inputs. `longClickDelay` is a private static with a public
// setter (`:1797-1799`); `getCursorLoc` returns **image** coordinates (`:595-597`), not
// screen ones, which is what the "cursor never moved" test compares.
try {
    env("ImageCanvas.longClickDelay", declared(ImageCanvas, "longClickDelay").get(null));
} catch (e) { env("ImageCanvas.longClickDelay", "THREW " + safe(e)); }
try {
    var loc = canvas.getCursorLoc();
    env("canvas.getCursorLoc()", loc.x + "," + loc.y);
} catch (e) { env("canvas.getCursorLoc()", "THREW " + safe(e)); }
// An instance field with one writer in the whole tree, and that writer is a macro
// function — so PyFiji could never set it. Read, so "false" is a measurement.
try {
    env("canvas.disablePopupMenu", declared(ImageCanvas, "disablePopupMenu").get(canvas));
} catch (e) { env("canvas.disablePopupMenu", "THREW " + safe(e)); }

env("images open at exit", WindowManager.getImageCount());

writeTsv("roi-popup.tsv", menuRows);
writeTsv("roi-popup-witness.tsv", witnessRows);
writeTsv("roi-popup-env.tsv", envRows);
say("done");

} catch (e) {
    say("FAILED: " + trace(e));
    try { writeTsv("roi-popup-env.tsv", envRows); } catch (e2) {}
}

logw.close();
Runtime.getRuntime().halt(0);
