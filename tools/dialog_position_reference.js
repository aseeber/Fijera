// Where Fiji puts a GenericDialog -- measured, not inferred.
//
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/dialog_position_reference.js
//
// Writes five files to F:/PyFiji/build/dialogpos-reference. Exits through
// `Runtime.getRuntime().halt(0)` so `IJ_Prefs.txt` is never rewritten
// (`docs/agents/measuring.md`).
//
// WHAT IS BEING MEASURED
// ======================
// `GenericDialog.showDialog()` packs, then calls `GUI.centerOnImageJScreen(this)`
// under `if (centerDialog)` (`GenericDialog.java:1560-1566`), then `setVisible`. So
// the position is a pure function of the *packed frame size* and one rectangle:
//
//     Rectangle bounds = getMaxWindowBounds(target);          // GUI.java:27
//     Dimension window = win.getSize();
//     if (window.width == 0) return;                          // GUI.java:29-30
//     int left = bounds.x + Math.max(0, (bounds.width  - window.width ) / 2);
//     int top  = bounds.y + Math.max(0, (bounds.height - window.height) / 4);
//
// The `/4` is why #36's ZProjection landed at y=301 and not at the screen centre,
// and it is the whole reason this script exists: reading it is cheap, but a rule
// fitted to two specimens is a guess (`CONTEXT.md`, sixteenth caution). A top-bias,
// a `/3` and a `/4` agree at one height and diverge over a range, so the sweep below
// runs the *real static method* over ~40 sizes rather than reproducing its
// arithmetic in JavaScript and calling that a measurement.
//
// FOUR THINGS THE SWEEP CAN REACH THAT A SHOWN DIALOG CANNOT
// ---------------------------------------------------------
//   1. `Math.max(0, ...)` on both axes -- a window bigger than the screen. No ij1
//      command opens one.
//   2. The `window.width == 0` early return, which leaves the location *unchanged*
//      rather than at the screen origin. A sentinel location makes that visible.
//   3. Heights outside the 100..500 band the real dialogs occupy.
//   4. Which screen the rule reads, by moving `IJ.getInstance()` between monitors
//      (step 4, which runs last because it moves the frame step 3 measures against).
//
// It reaches them because `GUI.center` takes any `Window` and never shows it: one
// unshown `Frame`, resized in a loop, is the whole apparatus. Nothing appears on
// screen and no dialog has to be cancelled.
//
// AND THE ONE THING ONLY A SHOWN DIALOG CAN SETTLE
// -----------------------------------------------
// That `showDialog` really is the caller -- i.e. that the packed frame size fed to
// the rule is the one `pack()` produced and no later layout moved the window. So
// step 3 drives five real commands through `IJ.doCommand`, measures each dialog
// *as shown*, and checks it against the same formula the sweep validated. Five
// heights on the click path, where #36 had two.
//
// THE TERM THIS DESKTOP CANNOT MEASURE
// ------------------------------------
// `bounds.x +` is measurable here: the two monitors are at x=0 and x=2560, so
// moving the ImageJ frame changes it. `bounds.y +` may not be -- both monitors sit
// at y=0, and `shrinkByInsets` only lifts `bounds.y` off zero if a screen has a
// *top* inset (a taskbar at the top of a monitor). Step 1 records the insets so the
// write-up can say which of the two terms has a specimen and which is carried on
// the source read alone.
var IJ = Java.type("ij.IJ");
var Prefs = Java.type("ij.Prefs");
var Macro = Java.type("ij.Macro");
var Menus = Java.type("ij.Menus");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var WindowManager = Java.type("ij.WindowManager");
var GUI = Java.type("ij.gui.GUI");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var Frame = Java.type("java.awt.Frame");
var Window = Java.type("java.awt.Window");
var Point = Java.type("java.awt.Point");
var Rectangle = Java.type("java.awt.Rectangle");
var Toolkit = Java.type("java.awt.Toolkit");
var GraphicsEnvironment = Java.type("java.awt.GraphicsEnvironment");
var EventQueue = Java.type("java.awt.EventQueue");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var System = Java.type("java.lang.System");

var OUT = "F:/PyFiji/build/dialogpos-reference";
var WATCHDOG_MS = 600000;
var DIALOG_WAIT_MS = 30000;
// The sentinel the probe frame is parked at before every call, so a row where
// `GUI.center` returned early is a *visible* pair of coordinates and not a 0,0 that
// reads like a legitimate clamp to the screen origin.
var SENTINEL_X = -9999;
var SENTINEL_Y = -8888;

new File(OUT).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/dialogpos-log.txt"), "UTF-8");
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

// Step 3 opens modal dialogs. A modal dialog that will not cancel blocks its own
// thread forever, so the watchdog is mechanism rather than precaution.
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
        out.push(String(cols[i]).replace(/[\t\r\n]+/g, " "));
    }
    return out.join("\t");
}
var envRows = [tsv(["case", "what", "value"])];
function env(kase, what, value) { envRows.push(tsv([kase, what, value])); }

var centerRows = [tsv(["case", "target", "bounds", "set_w", "set_h", "got_w", "got_h",
    "x", "y", "pred_x", "pred_y", "agree"])];
// `ij_frame` is the column #36 did not have, and its absence is what made that
// ticket's two dialog rows un-re-derivable: the rule reads the ImageJ frame's
// *screen*, so a row that does not say where the frame was cannot be checked. It is
// per-row rather than per-file because step 4 moves the frame, and a step that
// throws between the move and the restore would otherwise silently reinterpret
// every row above it.
var shownRows = [tsv(["case", "command", "class", "title", "frame_w", "frame_h",
    "insets", "client_w", "client_h", "ij_frame", "bounds", "x", "y",
    "pred_x", "pred_y", "agree", "closed_by"])];
var quirks = [tsv(["what", "input", "result"])];
function quirk(what, input, result) { quirks.push(tsv([what, input, result])); }

function writeTsv(name, rows) {
    var w = new OutputStreamWriter(new FileOutputStream(OUT + "/" + name), "UTF-8");
    w.write(rows.join("\n") + "\n");
    w.close();
    say("wrote " + name + "  (" + (rows.length - 1) + " rows)");
}

function rect(r) { return r === null ? "null" : (r.x + "," + r.y + " " + r.width + "x" + r.height); }
function dim(d) { return d === null ? "null" : (d.width + "x" + d.height); }
function insetsStr(i) {
    return i === null ? "null" :
        (i.top + "," + i.left + "," + i.bottom + "," + i.right);
}
function fieldOf(obj, name) {
    var cls = obj.getClass();
    while (cls !== null) {
        try {
            var f = cls.getDeclaredField(name);
            f.setAccessible(true);
            return f.get(obj);
        } catch (e) {
            cls = cls.getSuperclass();
        }
    }
    return null;
}
function edt(fn) { EventQueue.invokeAndWait(new java.lang.Runnable(fn)); }

// `GUI.center`'s arithmetic, in JavaScript, for the `pred_*` columns only. It is
// **not** the measurement -- every `x`/`y` column comes from the real static method.
// Its job is to make a disagreement a column in the file rather than something a
// reader has to notice, which is the same reason #36 recomputed the band sum.
//
// Nashorn has no integer division and **no `Math.trunc`**: it is ES6 and Nashorn is
// ES5.1, which is the same edge `docs/agents/measuring.md` records for
// `String.prototype.endsWith`. The first run of this script died on it in three
// separate places. `idiv` is Java's `/` on int -- toward zero, not floored.
function idiv(a, b) {
    var q = a / b;
    return q < 0 ? Math.ceil(q) : Math.floor(q);
}
function predict(bounds, w, h) {
    if (w === 0) return null;                      // GUI.java:29-30, no move
    return {
        x: bounds.x + Math.max(0, idiv(bounds.width - w, 2)),
        y: bounds.y + Math.max(0, idiv(bounds.height - h, 4))
    };
}

// ============================================================== step 1
// The environment, and the rectangle every later row is relative to.
say("step 1: environment and screens");
var ij = IJ.getInstance();
var ijBoundsOriginal = null;
var mainBounds = null;             // GUI.getMaxWindowBounds(ij) -- the rule's input
try {
    env("env", "IJ.getFullVersion", IJ.getFullVersion());
    env("env", "IJ.getVersion", IJ.getVersion());
    env("env", "java.version", System.getProperty("java.version"));
    env("env", "os.name", System.getProperty("os.name"));
    // Every geometry below is this machine's GUI scale. A scale != 1 would also
    // re-derive the dialog's font and so its packed size (`:1556-1558`).
    env("env", "Prefs.getGuiScale", Prefs.getGuiScale());
    env("env", "Menus.getFontSize", Menus.getFontSize());
    env("env", "IJ.isMacro", IJ.isMacro());
    env("env", "Macro.getOptions", "" + Macro.getOptions());
    env("env", "GraphicsEnvironment.isHeadless", GraphicsEnvironment.isHeadless());
    env("env", "screen (Toolkit)", dim(Toolkit.getDefaultToolkit().getScreenSize()));

    // Per screen: the raw bounds, the insets, and the shrunk rectangle -- which is
    // what `getMaxWindowBounds` returns and therefore the only one the rule sees.
    // The insets row is what decides whether `bounds.y` can ever be non-zero on
    // this desktop.
    var ge = GraphicsEnvironment.getLocalGraphicsEnvironment();
    var devs = ge.getScreenDevices();
    env("env", "screen device count", devs.length);
    for (var d = 0; d < devs.length; d++) {
        var cfg = devs[d].getDefaultConfiguration();
        var b = cfg.getBounds();
        var ins = Toolkit.getDefaultToolkit().getScreenInsets(cfg);
        env("screen" + d, "device", devs[d].getIDstring());
        env("screen" + d, "bounds", rect(b));
        env("screen" + d, "insets (top,left,bottom,right)", insetsStr(ins));
        env("screen" + d, "maxWindowBounds",
            rect(new Rectangle(b.x + ins.left, b.y + ins.top,
                b.width - ins.left - ins.right, b.height - ins.top - ins.bottom)));
        env("screen" + d, "is default",
            devs[d].getIDstring() === ge.getDefaultScreenDevice().getIDstring());
    }
    env("env", "default screen device", ge.getDefaultScreenDevice().getIDstring());
    env("env", "GUI.getScreenBounds()", rect(GUI.getScreenBounds()));
    env("env", "GUI.getMaxWindowBounds()", rect(GUI.getMaxWindowBounds()));
    env("env", "GUI.getZeroBasedMaxBounds()", rect(GUI.getZeroBasedMaxBounds()));
    env("env", "GUI.getUnionOfBounds()", rect(GUI.getUnionOfBounds()));

    // The ImageJ frame. #36 recorded neither its position nor its screen, which is
    // what made its two dialog rows un-re-derivable: the rule reads the frame's
    // *GraphicsConfiguration*, so without this row a reader cannot tell which
    // rectangle produced 1149,301.
    env("ijframe", "IJ.getInstance", ij === null ? "null" : ij.getClass().getName());
    if (ij !== null) {
        ijBoundsOriginal = ij.getBounds();
        env("ijframe", "bounds", rect(ijBoundsOriginal));
        env("ijframe", "isVisible", ij.isVisible());
        var gc = ij.getGraphicsConfiguration();
        env("ijframe", "GraphicsConfiguration bounds", gc === null ? "null" : rect(gc.getBounds()));
        env("ijframe", "device", gc === null ? "null" : gc.getDevice().getIDstring());
        mainBounds = GUI.getMaxWindowBounds(ij);
        env("ijframe", "GUI.getMaxWindowBounds(ij)", rect(mainBounds));
    } else {
        mainBounds = GUI.getMaxWindowBounds();
        env("ijframe", "GUI.getMaxWindowBounds() (no frame)", rect(mainBounds));
    }

    // `centerDialog` is private and defaults to true (`:78`); measured rather than
    // read, because it is the flag the whole behaviour hangs on. And `setLocation`
    // clearing it (`:1691`) is the documented escape hatch -- a dialog that has been
    // positioned explicitly is never re-centred.
    var probeDlg = new GenericDialog("probe");
    env("centerDialog", "default", fieldOf(probeDlg, "centerDialog"));
    probeDlg.setLocation(10, 10);
    env("centerDialog", "after setLocation(10,10)", fieldOf(probeDlg, "centerDialog"));
    probeDlg.centerDialog(true);
    env("centerDialog", "after centerDialog(true)", fieldOf(probeDlg, "centerDialog"));
    probeDlg.dispose();
    say("  bounds the rule reads: " + rect(mainBounds));
} catch (e1) {
    say("step 1 FAILED: " + trace(e1));
    quirk("step 1", "environment", "THREW " + e1);
}

// ============================================================== step 2
// The arithmetic, over ~40 sizes, through the real static method.
//
// One unshown Frame, resized in place. `GUI.center` reads `getSize()` and calls
// `setLocation`, and neither needs a peer -- so this sweep costs nothing, shows
// nothing and cannot disturb the running Fiji.
say("step 2: GUI.center over a size sweep");
var probe = null;
function centerCase(kase, w, h, target, targetName) {
    try {
        probe.setSize(w, h);
        probe.setLocation(SENTINEL_X, SENTINEL_Y);
        var got = probe.getSize();                 // what AWT kept, not what we asked
        GUI.center(probe, target);
        var loc = probe.getLocation();
        var bounds = target === null ? GUI.getMaxWindowBounds() : GUI.getMaxWindowBounds(target);
        var p = predict(bounds, got.width, got.height);
        var agree;
        if (p === null) {
            agree = (loc.x === SENTINEL_X && loc.y === SENTINEL_Y) ?
                "agrees (early return, not moved)" :
                "DIFFERS (expected no move, got " + loc.x + "," + loc.y + ")";
        } else {
            agree = (loc.x === p.x && loc.y === p.y) ? "agrees" :
                "DIFFERS (pred " + p.x + "," + p.y + ")";
        }
        centerRows.push(tsv([kase, targetName, rect(bounds), w, h,
            got.width, got.height, loc.x, loc.y,
            p === null ? "<no move>" : p.x, p === null ? "<no move>" : p.y, agree]));
        return agree;
    } catch (e) {
        centerRows.push(tsv([kase, targetName, "?", w, h, "?", "?", "?", "?", "?", "?",
            "THREW " + e]));
        return "THREW " + e;
    }
}
try {
    probe = new Frame("pyfiji dialog-position probe");   // never shown
    var target = ij !== null ? ij : null;
    var targetName = ij !== null ? "IJ.getInstance()" : "null (default screen)";

    // The two dialogs #36 measured, first, so the file opens on the rows that tie it
    // to the committed reference.
    centerCase("real zprojection", 262, 187, target, targetName);
    centerCase("real importsequence", 586, 435, target, targetName);

    // Heights at one width. A top-bias, a /2, a /3 and a /4 agree somewhere and
    // diverge everywhere else; 18 heights leave one survivor.
    var heights = [1, 2, 3, 4, 5, 7, 100, 187, 200, 435, 500, 696, 1000,
        1391, 1392, 1393, 1400, 2000];
    for (var hi = 0; hi < heights.length; hi++) {
        centerCase("h sweep", 262, heights[hi], target, targetName);
    }
    // Widths at one height, including the two clamp cases and the odd/even parity
    // either side of an exact half.
    var widths = [1, 2, 3, 261, 262, 263, 1000, 2559, 2560, 2561, 5000];
    for (var wi = 0; wi < widths.length; wi++) {
        centerCase("w sweep", widths[wi], 187, target, targetName);
    }
    // The early return. `window.width == 0` leaves the window where it was, which is
    // a different observable from "moved to the origin".
    centerCase("zero width", 0, 187, target, targetName);
    centerCase("zero both", 0, 0, target, targetName);
    // Bigger than the screen on each axis and both, for `Math.max(0, ...)`.
    centerCase("wider than screen", 5000, 187, target, targetName);
    centerCase("taller than screen", 262, 3000, target, targetName);
    centerCase("bigger both ways", 6000, 3000, target, targetName);
    say("  " + (centerRows.length - 1) + " sweep rows");
} catch (e2) {
    say("step 2 FAILED: " + trace(e2));
    quirk("step 2", "sweep", "THREW " + e2);
}

// ============================================================== step 4
// Which screen -- the half of the rule that is about the ImageJ window rather than
// about the dialog.
//
// `centerOnImageJScreen` passes `IJ.getInstance()` to `center`, which reads
// `component.getGraphicsConfiguration()`. So the main window's *coordinates* never
// enter the arithmetic; only which screen they land on does. Moving the frame across
// the boundary is the measurement, and the original position is restored after.
//
// **Deferred behind a function and called last**, because it moves the ImageJ frame
// and step 4's dialogs have to be measured with the frame where Fiji itself put it.
function measureScreens() {
say("step 4: which screen the rule reads");
try {
    if (ij === null) {
        quirk("which screen", "IJ.getInstance()", "null -- cannot move the frame");
    } else {
        var ge2 = GraphicsEnvironment.getLocalGraphicsEnvironment();
        var devs2 = ge2.getScreenDevices();
        for (var di = 0; di < devs2.length; di++) {
            var db = devs2[di].getDefaultConfiguration().getBounds();
            // 100,100 inside the device, so the frame is unambiguously on it.
            var px = db.x + 100, py = db.y + 100;
            edt(function () { ij.setLocation(px, py); });
            Thread.sleep(400);                    // let the WM settle the move
            var gcNow = ij.getGraphicsConfiguration();
            env("ijframe moved", "to " + px + "," + py + " -> device",
                gcNow === null ? "null" : gcNow.getDevice().getIDstring());
            env("ijframe moved", "to " + px + "," + py + " -> maxWindowBounds",
                rect(GUI.getMaxWindowBounds(ij)));
            centerCase("frame on " + devs2[di].getIDstring(), 262, 187, ij,
                "IJ.getInstance() at " + px + "," + py);
        }
        // Straddling the boundary: AWT reports one configuration, and which one is a
        // fact about the toolkit rather than about ij1.
        var union = GUI.getUnionOfBounds();
        if (union.width > 2600) {
            var sx = 2560 - idiv(ijBoundsOriginal.width, 2);
            edt(function () { ij.setLocation(sx, 100); });
            Thread.sleep(400);
            var gcStraddle = ij.getGraphicsConfiguration();
            env("ijframe moved", "straddling at " + sx + ",100 -> device",
                gcStraddle === null ? "null" : gcStraddle.getDevice().getIDstring());
            env("ijframe moved", "straddling -> maxWindowBounds", rect(GUI.getMaxWindowBounds(ij)));
            centerCase("frame straddling", 262, 187, ij, "IJ.getInstance() at " + sx + ",100");
        }
        // `target == null` takes the default screen device (`GUI.java:84`). Reachable
        // from `centerOnImageJScreen` only in a headless-ish JVM with no ImageJ frame,
        // but it is the other arm of the branch and it costs one row.
        centerCase("target null", 262, 187, null, "null (default screen)");
    }
} catch (e4) {
    say("step 4 FAILED: " + trace(e4));
    quirk("step 4", "which screen", "THREW " + e4);
}
// The restore is its own try: a throw in the sweep above must not leave the frame
// parked on the wrong monitor, because the next reader of this script will not know
// that is why their rows disagree.
try {
    if (ij !== null && ijBoundsOriginal !== null) {
        edt(function () { ij.setLocation(ijBoundsOriginal.x, ijBoundsOriginal.y); });
        Thread.sleep(400);
        env("ijframe", "bounds restored", rect(ij.getBounds()));
        quirk("main window position", "moved across both monitors",
            "restored to " + rect(ij.getBounds()) +
            "; only the *screen* enters the rule, never the coordinates");
    }
} catch (eR) {
    quirk("main window position", "restore", "THREW " + eR);
}
}

// ============================================================== step 3
// Five real dialogs, as shown.
//
// `IJ.doCommand` runs the command on its own thread, so this thread stays free to
// poll for the modal window it opens -- the pattern `docs/agents/measuring.md`
// records and #36 proved. Each dialog is cancelled through its own Cancel button so
// the command exits the way a cancel exits; `dispose()` alone would leave it
// believing it had been OK'd, and `Set Measurements...` writing preferences is
// exactly the difference.
say("step 3: real dialogs, as shown");
function openDialogIds() {
    var seen = {};
    var ws = Window.getWindows();
    for (var i = 0; i < ws.length; i++) {
        if (ws[i] instanceof GenericDialog) seen[System.identityHashCode(ws[i])] = true;
    }
    return seen;
}
function waitForNewDialog(before, timeoutMs) {
    var t0 = System.currentTimeMillis();
    while (System.currentTimeMillis() - t0 < timeoutMs) {
        var ws = Window.getWindows();
        for (var i = 0; i < ws.length; i++) {
            var w = ws[i];
            if (!(w instanceof GenericDialog)) continue;
            if (before[System.identityHashCode(w)]) continue;
            if (w.isVisible() && w.getWidth() > 0) return w;
        }
        Thread.sleep(100);
    }
    return null;
}
function cancelDialog(dlg) {
    var btn = fieldOf(dlg, "cancel");
    if (btn === null) { edt(function () { dlg.dispose(); }); return "no cancel field; disposed"; }
    edt(function () {
        btn.dispatchEvent(new ActionEvent(btn, ActionEvent.ACTION_PERFORMED, btn.getLabel()));
    });
    for (var i = 0; i < 50; i++) {
        if (!dlg.isVisible()) return "cancelled via Cancel button";
        Thread.sleep(100);
    }
    edt(function () { dlg.dispose(); });
    return "Cancel button did not close it; disposed";
}
function shownCase(kase, command) {
    say("step 3." + kase + ": " + command);
    try {
        var before = openDialogIds();
        IJ.doCommand(command);
        var dlg = waitForNewDialog(before, DIALOG_WAIT_MS);
        if (dlg === null) {
            shownRows.push(tsv([kase, command, "NEVER APPEARED", "", "", "", "", "",
                "", "", "", "", "", "", "", "", ""]));
            quirk(kase, command, "no dialog within " + DIALOG_WAIT_MS + " ms");
            say("  no dialog");
            return;
        }
        Thread.sleep(500);                     // let the native peers lay out
        // Read the geometry, then **cancel, then compute**. The first run of this
        // script computed first, threw inside `predict`, and left five modal dialogs
        // open with nothing left to close them -- so between opening a modal window
        // and cancelling it, do nothing that can fail.
        var b = dlg.getBounds();
        var ins = dlg.getInsets();
        var cls = dlg.getClass().getName();
        var title = dlg.getTitle();
        var ijNow = ij === null ? null : ij.getBounds();
        var how = cancelDialog(dlg);
        var bounds = ij === null ? GUI.getMaxWindowBounds() : GUI.getMaxWindowBounds(ij);
        var p = predict(bounds, b.width, b.height);
        var agree = (p !== null && b.x === p.x && b.y === p.y) ? "agrees" :
            "DIFFERS (pred " + (p === null ? "<no move>" : p.x + "," + p.y) + ")";
        shownRows.push(tsv([kase, command, cls, title,
            b.width, b.height, insetsStr(ins),
            b.width - ins.left - ins.right, b.height - ins.top - ins.bottom,
            rect(ijNow), rect(bounds), b.x, b.y,
            p === null ? "<no move>" : p.x, p === null ? "<no move>" : p.y,
            agree, how]));
        say("  " + b.width + "x" + b.height + " at " + b.x + "," + b.y + " -- " + agree +
            " -- " + how);
        Thread.sleep(500);
    } catch (e) {
        shownRows.push(tsv([kase, command, "THREW " + e, "", "", "", "", "", "", "",
            "", "", "", "", "", "", ""]));
        quirk(kase, command, "THREW " + e);
        say("  FAILED: " + trace(e));
    }
}
var specimen = null;
try {
    // A synthetic 64x64x17 stack rather than the team's folder: every command below
    // needs *a* current image and two of them need a stack, but none of their dialog
    // *sizes* depend on the pixels -- and the ZProjection row is checked against
    // #36's 262x187 to license exactly that claim. Building it in memory keeps the
    // launch short and touches no file.
    var st = new ImageStack(64, 64);
    for (var s = 0; s < 17; s++) st.addSlice("s" + (s + 1), new ShortProcessor(64, 64));
    specimen = new ImagePlus("specimen17", st);
    edt(function () { specimen.show(); });
    Thread.sleep(700);
    edt(function () { WindowManager.setCurrentWindow(specimen.getWindow()); });
    env("specimen", "image", specimen.getWidth() + "x" + specimen.getHeight() + "x" +
        specimen.getStackSize() + " " + specimen.getBitDepth() + "-bit");
    env("specimen", "window bounds", rect(specimen.getWindow().getBounds()));

    // Five heights on the click path. Cancel-only, so none of them writes anything.
    shownCase("zprojection", "Z Project...");
    shownCase("importsequence", "Image Sequence...");
    shownCase("setmeasurements", "Set Measurements...");
    shownCase("canvassize", "Canvas Size...");
    shownCase("scale", "Scale...");

    edt(function () { specimen.changes = false; specimen.close(); });
} catch (e3) {
    say("step 3 FAILED: " + trace(e3));
    quirk("step 3", "shown dialogs", "THREW " + e3);
}

measureScreens();

// ============================================================== step 5
// The edges, each one a row rather than a sentence.
say("step 5: quirks");
try {
    // `GUI.center(win)` passes the window as its own target. Written expecting a
    // throw -- an unshown component looked like it should have no
    // GraphicsConfiguration -- and the row says otherwise: `java.awt.Window`'s
    // constructor initialises `graphicsConfig` from the *default* screen device
    // before any peer exists, so the one-argument overload centres on the default
    // screen and never throws. Kept because a row that contradicts the comment that
    // asked for it is the reason to run the probe.
    var lone = new Frame("lone");
    lone.setSize(262, 187);
    try {
        GUI.center(lone);
        quirk("GUI.center(win) on an unshown window", "262x187",
            "returned; location " + rect(lone.getBounds()));
    } catch (eLone) {
        quirk("GUI.center(win) on an unshown window", "262x187",
            "THREW " + eLone + " -- getGraphicsConfiguration() is null before the peer exists");
    }
    lone.dispose();

    // A null window is the documented no-op (`GUI.java:25-26`).
    try {
        GUI.center(null, ij);
        quirk("GUI.center(null, target)", "null window", "returned quietly (GUI.java:25-26)");
    } catch (eNull) {
        quirk("GUI.center(null, target)", "null window", "THREW " + eNull);
    }

    // What the javadoc claims against what the code does. `centerDialog(boolean)` is
    // documented as "Display dialog centered on the primary screen" (`:1683`), but
    // the primary screen never enters it: `centerOnImageJScreen` reads the *ImageJ
    // frame's* screen, which step 3 measures by moving the frame.
    quirk("javadoc vs code", "GenericDialog.centerDialog(boolean) says 'primary screen'",
        "the code centres on the ImageJ frame's screen (GUI.java:38-40) -- step 3 measures the difference");

    if (probe !== null) probe.dispose();
} catch (e5) {
    say("step 5 FAILED: " + trace(e5));
    quirk("step 5", "quirks", "THREW " + e5);
}

// ---------------------------------------------------------------- write and exit
try {
    quirk("exit", "", "halt(0) -- prefs never written to disk");
    writeTsv("dialogpos-env.tsv", envRows);
    writeTsv("dialogpos-center.tsv", centerRows);
    writeTsv("dialogpos-shown.tsv", shownRows);
    writeTsv("dialogpos-quirks.tsv", quirks);
} catch (eW) {
    say("WRITE FAILED: " + trace(eW));
}
say("done");
logw.close();
Runtime.getRuntime().halt(0);
