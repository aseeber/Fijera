// What the team's own Fiji puts on screen for the four surfaces milestone 2
// introduces: the stack window's slider band, the play-pause icon on it, and the
// two dialogs `Image Sequence...` and `Z Project...` open. Plus the one list no
// source can give -- what Fiji injects into `Image > Stacks`.
//
// Run:
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//        --run tools/stackwindow_reference.js
//
// Writes into `build/stackwin-reference/`. Findings in
// `docs/wayfinder/stack-window.md` (#36).
//
//   stackwin-geometry.tsv   one row per measured quantity, per window case
//   stackwin-widgets.tsv    one row per component of each dialog, with its
//                           GridBagConstraints
//   stacks-menu.tsv         the live Image > Stacks rows against ij1's own props
//   stackwin-quirks.tsv     what/input/result facts the findings rest on
//   playpause-*.png         the icon painted straight out of the component, in
//                           both branches and at both of its two sizes
//   sliderletter-*.png      the same icon's letter branch, from a hyperstack
//   stackband-*.png         the band as Windows draws it, native scrollbar and all
//   *-dialog-fiji-*.png     each dialog, captured off the screen
//
// THREE MEASUREMENTS, THREE KINDS OF REFERENCE PIXEL
// -------------------------------------------------
// `docs/agents/measuring.md` names three kinds, and this one script needs all
// three because the surfaces are drawn by three different things:
//
//   - The **band's geometry** is not a pixel measurement at all. It is arithmetic
//     AWT does: `ScrollbarWithLabel.getPreferredSize()` over a `java.awt.Scrollbar`
//     whose preferred height is the *platform's*, summed with `ImageWindow.VGAP`
//     per selector and pushed through `setSliderHeight` (`StackWindow.java:76,89,
//     102,113`). So it is read off the live objects.
//   - The **play-pause icon** is a *widget* reference pixel and the cleanest kind
//     available: `ScrollbarWithLabel.Icon.paint` draws with Java2D into whatever
//     `Graphics` it is handed (`:172-215`), so handing it a `BufferedImage`'s
//     returns exactly the pixels the screen gets. No capture, no occlusion, no
//     always-on-top fight.
//   - The **dialogs** cannot be had that way. `GenericDialog extends
//     java.awt.Dialog` and its fields are `TextField`, `Choice`, `Checkbox`,
//     `Button` -- AWT components with **native Win32 peers**, which draw
//     themselves and paint nothing into an offscreen image. Their pixels are a
//     *platform* reference, so they are taken with `java.awt.Robot` off the real
//     screen and validated against the dialog's own background colour, the way
//     `tools/capture.py` validates against a signature colour. Their *layout*,
//     though, is Java's: a `GridBagLayout` whose constraints per component are
//     readable, and that is the stronger half of the measurement.
//
// THE DIALOG IS SHOWN, NOT REBUILT
// --------------------------------
// `ZProjector.buildControlDialog` is `protected` and returns the dialog without
// showing it (`ZProjector.java:293-300`), so that one could be measured cold. But
// `FolderOpener.showDialog()` is package-private and *builds and shows* in one
// method (`FolderOpener.java:551-605`), so the only way to the real object is to
// let it appear. Transcribing the eleven `add*` calls into this script instead
// would measure this script. So both go the same way, and it is the way a
// teammate goes: `IJ.doCommand(label)`, then find the new `GenericDialog` among
// `java.awt.Window.getWindows()`, measure it, capture it, and cancel it by
// dispatching an `ActionEvent` to the dialog's own Cancel button.
//
// Doing it live is also the only way to see the two things prefs decide:
// `Z Project...` opens on whatever `.zproject.method` holds -- the team's value
// is 1, so a teammate sees **Max Intensity** where a PyFiji reading nothing would
// show Average -- and `Image Sequence...` fills its Dir field from `.dir.image
// sequence` and then *lists that directory* to fill Count (`:570-575`). Neither
// is in any source file.
//
// WHY halt(0) IS STILL THE EXIT
// -----------------------------
// Cancelling is load-bearing for the prefs rule as well as for tidiness:
// `ZProjector` writes `Prefs.set(METHOD_KEY, method)` only *after*
// `if (gd.wasCanceled()) return;` (`:157-172`), and `FolderOpener` writes its
// directory key the same way. So a cancelled dialog writes nothing -- but the
// exit is still `Runtime.getRuntime().halt(0)`, because that is what makes the
// backup-and-compare of `IJ_Prefs.txt` an assertion rather than a hope.
//
// A STEP LOG AND A WATCHDOG
// -------------------------
// As `tools/zproject_reference.js`: `IJ.log` goes to a window nobody sees, so
// every step appends to a log file and flushes. The watchdog matters more here
// than anywhere before it -- a **modal** dialog that fails to cancel blocks the
// thread that opened it forever, and without the watchdog the launch would hang
// until the harness timed out with no output at all.

var IJ = Java.type("ij.IJ");
var ImageJ = Java.type("ij.ImageJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var WindowManager = Java.type("ij.WindowManager");
var Prefs = Java.type("ij.Prefs");
var Macro = Java.type("ij.Macro");
var Menus = Java.type("ij.Menus");
var ImageWindow = Java.type("ij.gui.ImageWindow");
var StackWindow = Java.type("ij.gui.StackWindow");
var ScrollbarWithLabel = Java.type("ij.gui.ScrollbarWithLabel");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var Menu = Java.type("java.awt.Menu");
var MenuItem = Java.type("java.awt.MenuItem");
var Window = Java.type("java.awt.Window");
var Container = Java.type("java.awt.Container");
var Rectangle = Java.type("java.awt.Rectangle");
var Color = Java.type("java.awt.Color");
var Robot = Java.type("java.awt.Robot");
var EventQueue = Java.type("java.awt.EventQueue");
var GridBagLayout = Java.type("java.awt.GridBagLayout");
var GridBagConstraints = Java.type("java.awt.GridBagConstraints");
var FlowLayout = Java.type("java.awt.FlowLayout");
var GridLayout = Java.type("java.awt.GridLayout");
var BorderLayout = Java.type("java.awt.BorderLayout");
var Toolkit = Java.type("java.awt.Toolkit");
var GraphicsEnvironment = Java.type("java.awt.GraphicsEnvironment");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var BufferedImage = Java.type("java.awt.image.BufferedImage");
var ImageIO = Java.type("javax.imageio.ImageIO");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var MessageDigest = Java.type("java.security.MessageDigest");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var FileInputStream = Java.type("java.io.FileInputStream");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var BufferedReader = Java.type("java.io.BufferedReader");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var System = Java.type("java.lang.System");

var REPO = "F:/PyFiji";
var FILTER = "green_cam0";
var OUT = REPO + "/build/stackwin-reference";
// ---------------------------------------------------------------- the fixture
// The team's private specimen folder, which no checkout carries and which used to be
// written out here as an absolute path under one teammate's home directory. Two doors,
// in the order `tools/fixture.py` tries them: `PYFIJI_FIXTURE_DIR` in the environment,
// then the first real line of `<repo>/fixture.local`. Inline rather than `load()`ed
// because every generator here is deliberately standalone, and it throws before Fiji
// opens anything -- a run against a null path writes a file that looks full.
//
// Still absolute once resolved, because Fiji runs a script with its own install
// directory as the working directory -- a relative path here lands in `Fiji.app/build`.
var SPECIMEN = "zstack_Y65p498_bottom_fine_1000exposures-20260714T234213Z-1-001/" +
    "zstack_Y65p498_bottom_fine_1000exposures";

function firstLine(path) {
    if (!new File(path).exists()) return null;
    // UTF-8 explicitly: a `FileReader` reads this box's windows-1252.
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

var FOLDER = fixtureRoot() + "/" + SPECIMEN;

var WATCHDOG_MS = 600000;
var DIALOG_WAIT_MS = 30000;

new File(OUT).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/stackwin-log.txt"), "UTF-8");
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

// The watchdog is not a precaution in this script -- see the header. A modal
// dialog that will not cancel blocks its own thread forever.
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
var geoRows = [tsv(["case", "what", "value"])];
function geo(kase, what, value) { geoRows.push(tsv([kase, what, value])); }

var widRows = [tsv(["dialog", "idx", "depth", "parent", "class", "text",
    "x", "y", "w", "h", "font", "layout", "gbc"])];
var menuRows = [tsv(["idx", "kind", "label", "shortcut", "props_key", "props_value"])];
var quirks = [tsv(["what", "input", "result"])];
function quirk(what, input, result) { quirks.push(tsv([what, input, result])); }

function writeTsv(name, rows) {
    var w = new OutputStreamWriter(new FileOutputStream(OUT + "/" + name), "UTF-8");
    w.write(rows.join("\n") + "\n");
    w.close();
    say("wrote " + name + "  (" + (rows.length - 1) + " rows)");
}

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

// ---------------------------------------------------------------- reflection
// Walks the superclass chain, so one helper reaches `ImageWindow.textGap` from a
// `StackWindow` and `Icon.type` from an inner class whose name is not spelled
// anywhere in this file.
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
function staticFieldOf(type, name) {
    var f = type.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(null);
}
function dim(d) { return d === null ? "null" : (d.width + "x" + d.height); }
function rect(r) { return r === null ? "null" : (r.x + "," + r.y + " " + r.width + "x" + r.height); }
function fontStr(f) {
    return f === null ? "null" :
        (f.getName() + " " + f.getSize() + " style=" + f.getStyle());
}
function insetsStr(i) {
    return i === null ? "null" :
        (i.top + "," + i.left + "," + i.bottom + "," + i.right);
}
function edt(fn) { EventQueue.invokeAndWait(new java.lang.Runnable(fn)); }

// ============================================================== step 1
// The environment every later number is relative to.
//
// `Prefs.getGuiScale()` is the multiplier the whole icon is built from --
// `WIDTH=(int)(12*SCALE)`, `HEIGHT=(int)(14*SCALE)` and a `BasicStroke(2*SCALE)`
// (`ScrollbarWithLabel.java:149-152`) -- and it is read **once, at construction**,
// into a `private final double`. So every dimension below is this machine's scale
// and not a constant, which is exactly the kind of thing a committed asset has to
// say out loud.
//
// `IJ.isMacro()` is recorded because it decides whether a dialog appears at all:
// `GenericDialog.showDialog()` returns immediately without showing when macro
// options are set, and `FolderOpener.showDialog` skips listing the directory for
// its Count field (`:570`). A run where it is true would measure nothing and look
// like a hang.
say("step 1: environment");
try {
    geo("env", "IJ.getFullVersion", IJ.getFullVersion());
    geo("env", "IJ.getVersion", IJ.getVersion());
    geo("env", "java.version", System.getProperty("java.version"));
    geo("env", "Prefs.getGuiScale", Prefs.getGuiScale());
    geo("env", "ImageWindow.HGAP", ImageWindow.HGAP);
    geo("env", "ImageWindow.VGAP", ImageWindow.VGAP);
    geo("env", "ImageWindow.MIN_WIDTH", ImageWindow.MIN_WIDTH);
    geo("env", "ImageWindow.MIN_HEIGHT", ImageWindow.MIN_HEIGHT);
    geo("env", "IJ.isMacro", IJ.isMacro());
    geo("env", "Macro.getOptions", "" + Macro.getOptions());
    geo("env", "Prefs.blackCanvas", Prefs.blackCanvas);
    geo("env", "Prefs.noBorder", Prefs.noBorder);
    geo("env", "Prefs.get zproject.method", Prefs.get("zproject.method", -1));
    geo("env", "screen (Toolkit)", dim(Toolkit.getDefaultToolkit().getScreenSize()));
    var ij = IJ.getInstance();
    geo("env", "IJ.getInstance", ij === null ? "null" : ij.getClass().getName());
    if (ij !== null) {
        // `GenericDialog` takes its font from the ImageJ frame (`:108`), so this
        // is the font every label and field below inherits.
        geo("env", "ImageJ frame font", fontStr(ij.getFont()));
    }
    geo("env", "IJ.font10", fontStr(IJ.font10));
    geo("env", "ImageJ.SansSerif14", fontStr(ImageJ.SansSerif14));
    var ge = GraphicsEnvironment.getLocalGraphicsEnvironment();
    var devs = ge.getScreenDevices();
    for (var d = 0; d < devs.length; d++) {
        geo("env", "screen device " + d,
            devs[d].getIDstring() + " " + rect(devs[d].getDefaultConfiguration().getBounds()));
    }
    say("  guiScale=" + Prefs.getGuiScale() + "  isMacro=" + IJ.isMacro());
} catch (e1) {
    say("step 1 FAILED: " + trace(e1));
    quirk("step 1", "environment", "THREW " + e1);
}

// ---------------------------------------------------------------- the band
// One window's whole geometry, in the order the layout builds it: the frame, then
// what `ImageWindow` adds to the insets, then the canvas, then each selector and
// the two numbers that come out of them -- `sliderHeight`, which `addScrollbars`
// sums, and the frame height it is a term of.
//
// The arithmetic is re-derived here rather than trusted, because that is the
// difference between a reference and a copy: if `sliderHeight` is not the sum of
// `preferredSize.height + VGAP` over the selectors, this file says so in a row
// called `band sum check` instead of quietly agreeing with itself.
function measureWindow(kase, imp) {
    var win = imp.getWindow();
    if (win === null) { geo(kase, "window", "NONE"); return; }
    geo(kase, "window class", win.getClass().getName());
    geo(kase, "image", imp.getWidth() + "x" + imp.getHeight() +
        "x" + imp.getStackSize() + " " + imp.getBitDepth() + "-bit");
    geo(kase, "nC,nZ,nT", imp.getNChannels() + "," + imp.getNSlices() + "," + imp.getNFrames());
    geo(kase, "isHyperStack", imp.isHyperStack());
    geo(kase, "window title", win.getTitle());
    geo(kase, "window bounds", rect(win.getBounds()));
    geo(kase, "window insets", insetsStr(win.getInsets()));
    geo(kase, "window insets(false)", insetsStr(win.getInsets(false)));
    geo(kase, "layout class", win.getLayout().getClass().getName());
    geo(kase, "componentCount", win.getComponentCount());

    // Private on `ImageWindow`, and the readable end of the band: `TEXT_GAP` is
    // scaled by guiScale in the constructor (`ImageWindow.java:71`), `textGap` is
    // 0 for a centred window, and `sliderHeight` is what `addScrollbars` pushed
    // in.
    geo(kase, "TEXT_GAP field", fieldOf(win, "TEXT_GAP"));
    geo(kase, "textGap field", fieldOf(win, "textGap"));
    geo(kase, "sliderHeight field", fieldOf(win, "sliderHeight"));

    // The background matters more than it looks: the icon's Canvas is stretched
    // to the selector's height but only paints 12x14 of it (see step 5), so the
    // rows it does not paint show *this* colour.
    geo(kase, "window background", "" + win.getBackground());
    geo(kase, "subtitle", win.createSubtitle());

    var ic = imp.getCanvas();
    if (ic !== null) {
        geo(kase, "canvas bounds", rect(ic.getBounds()));
        geo(kase, "canvas preferredSize", dim(ic.getPreferredSize()));
        geo(kase, "canvas magnification", ic.getMagnification());
        geo(kase, "canvas srcRect", rect(ic.getSrcRect()));
    }

    var sum = 0, nsel = 0;
    var names = ["cSelector", "zSelector", "tSelector"];
    for (var s = 0; s < names.length; s++) {
        var sel = fieldOf(win, names[s]);
        if (sel === null) { geo(kase, names[s], "null"); continue; }
        nsel++;
        var pref = sel.getPreferredSize();
        sum += pref.height + ImageWindow.VGAP;
        geo(kase, names[s] + " preferredSize", dim(pref));
        geo(kase, names[s] + " minimumSize", dim(sel.getMinimumSize()));
        geo(kase, names[s] + " bounds", rect(sel.getBounds()));
        var lay = sel.getLayout();
        geo(kase, names[s] + " layout",
            lay.getClass().getName() +
            (lay instanceof BorderLayout ? " hgap=" + lay.getHgap() + " vgap=" + lay.getVgap() : ""));
        var bar = fieldOf(sel, "bar");
        if (bar !== null) {
            geo(kase, names[s] + " bar class", bar.getClass().getName());
            geo(kase, names[s] + " bar preferredSize", dim(bar.getPreferredSize()));
            geo(kase, names[s] + " bar minimumSize", dim(bar.getMinimumSize()));
            geo(kase, names[s] + " bar bounds", rect(bar.getBounds()));
            geo(kase, names[s] + " bar range",
                bar.getMinimum() + ".." + bar.getMaximum() +
                " value=" + bar.getValue() + " visible=" + bar.getVisibleAmount() +
                " unit=" + bar.getUnitIncrement() + " block=" + bar.getBlockIncrement());
            geo(kase, names[s] + " bar focusable", bar.isFocusable());
        }
        var icon = fieldOf(sel, "icon");
        if (icon !== null) {
            geo(kase, names[s] + " icon class", icon.getClass().getName());
            geo(kase, names[s] + " icon preferredSize", dim(icon.getPreferredSize()));
            geo(kase, names[s] + " icon bounds", rect(icon.getBounds()));
            geo(kase, names[s] + " icon type char", "'" + fieldOf(icon, "type") + "'");
            geo(kase, names[s] + " icon background", "" + icon.getBackground());
        }
    }
    geo(kase, "selector count", nsel);
    if (win instanceof StackWindow) {
        geo(kase, "getNScrollbars", win.getNScrollbars());
        geo(kase, "getAnimate", win.getAnimate());
    }
    // The two checks. `band sum` is what `addScrollbars` computes; the frame
    // height should be canvas + band + insets + 2*VGAP by `ImageLayout`
    // (`preferredLayoutSize`), and any residual is the interesting number.
    geo(kase, "band sum (recomputed)", sum);
    var stored = fieldOf(win, "sliderHeight");
    geo(kase, "band sum check", (("" + stored) === ("" + sum)) ?
        "agrees (" + sum + ")" : "DIFFERS stored=" + stored + " recomputed=" + sum);
    var ins = win.getInsets();
    var canvasH = imp.getCanvas() === null ? 0 : imp.getCanvas().getBounds().height;
    var predicted = ins.top + ins.bottom + 2 * ImageWindow.VGAP + canvasH + sum;
    geo(kase, "frame height predicted", predicted +
        "  (insets " + (ins.top + ins.bottom) + " + 2*VGAP " + (2 * ImageWindow.VGAP) +
        " + canvas " + canvasH + " + band " + sum + ")");
    geo(kase, "frame height actual", win.getBounds().height);
    geo(kase, "frame height residual", win.getBounds().height - predicted);
}

// ============================================================== step 2
// The real thing: the milestone's own 17 slices, imported the way
// `tools/zproject_reference.js` imports them, so the window measured here is the
// window that stack gets.
say("step 2: import the milestone's 17 slices");
var imp = null;
try {
    var opts = "dir=[" + FOLDER + "] filter=" + FILTER + " sort";
    IJ.run("Image Sequence...", opts);
    imp = WindowManager.getCurrentImage();
    if (imp === null) throw new Error("no image after the import");
    say("  " + imp.getTitle() + " " + imp.getWidth() + "x" + imp.getHeight() +
        "x" + imp.getStackSize());
    if (imp.getStackSize() !== 17) say("  WARNING: expected 17 slices");
    // `pack()` before believing any geometry -- measuring.md's rule, and the one
    // that turned a 599x21 toolbar into the real 609x31. `StackWindow`'s
    // constructor packs, but it packs before `setSlice` and before the subtitle
    // exists, so pack again and record whether it moved anything.
    var before = rect(imp.getWindow().getBounds());
    edt(function () { imp.getWindow().pack(); });
    Thread.sleep(300);
    var after = rect(imp.getWindow().getBounds());
    quirk("pack() after show", before, after + (before === after ? "  (unchanged)" : "  MOVED"));
    measureWindow("real17", imp);
} catch (e2) {
    say("step 2 FAILED: " + trace(e2));
    quirk("step 2", "the import", "THREW " + e2);
}

// ============================================================== step 3
// The dialogs, live.
//
// `IJ.doCommand` runs the command on its own thread (that is what `Executer`
// does), so this thread stays free to poll for the window the command opens --
// which is the only reason a *modal* dialog can be measured from inside the same
// JVM at all.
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

// A field's text is a measurement except when it is a path out of the team's own
// preferences -- `Image Sequence...` fills its Dir field from `.import.sequence.dir`
// (`FolderOpener.java:568`), and `docs/wayfinder/ij-prefs-audit.md` already carries
// that key as `<path, redacted>`. What is measurable about it without publishing
// where the team keeps its data is its length and whether the directory still
// exists -- and the second one is the more interesting half, because a Dir field
// pointing at a directory that has gone is why the Count field reads `---`.
function redact(text) {
    var s = String(text);
    if (!/(^[A-Za-z]:[\\\/])|(^[\\\/][\\\/])/.test(s)) return s;
    var f = new File(s);
    return "<path, redacted len=" + s.length + " exists=" + f.exists() +
        " isDirectory=" + f.isDirectory() + ">";
}

// One row per component, depth-first, with the constraints its own parent's
// layout holds. `GridBagLayout.getConstraints` returns a clone, so reading it
// cannot disturb the dialog. `parent` is the row index of the containing
// component, not its index within that container -- the first run wrote the
// latter and produced a `Panel@15` that pointed at row 17.
function walk(kase, container, depth, parentName, counter) {
    var lay = container.getLayout();
    var n = container.getComponentCount();
    for (var i = 0; i < n; i++) {
        var comp = container.getComponent(i);
        var b = comp.getBounds();
        var text = "";
        try {
            if (comp.getClass().getName().indexOf("Choice") >= 0) {
                var items = [];
                for (var k = 0; k < comp.getItemCount(); k++) items.push(comp.getItem(k));
                text = "[" + items.join("|") + "] selected=" + comp.getSelectedItem();
            } else if (comp.getClass().getName().indexOf("Checkbox") >= 0) {
                text = comp.getLabel() + " state=" + comp.getState();
            } else if (comp.getClass().getName().indexOf("Button") >= 0) {
                text = "<" + comp.getLabel() + ">";     // "  OK  " keeps its spaces
            } else {
                text = redact(comp.getText());
            }
        } catch (e) {
            text = "";
        }
        var layStr = "";
        try {
            var clay = comp instanceof Container ? comp.getLayout() : null;
            if (clay !== null) {
                layStr = clay.getClass().getSimpleName();
                if (clay instanceof FlowLayout)
                    layStr += " align=" + clay.getAlignment() + " hgap=" + clay.getHgap() + " vgap=" + clay.getVgap();
                else if (clay instanceof GridLayout)
                    layStr += " " + clay.getRows() + "x" + clay.getColumns() +
                        " hgap=" + clay.getHgap() + " vgap=" + clay.getVgap();
            }
        } catch (e) {}
        var gbc = "";
        if (lay instanceof GridBagLayout) {
            var c = lay.getConstraints(comp);
            gbc = "gridx=" + c.gridx + " gridy=" + c.gridy +
                " gridwidth=" + c.gridwidth + " anchor=" + c.anchor +
                " fill=" + c.fill + " insets=" + insetsStr(c.insets);
        }
        var myRow = counter.n++;
        widRows.push(tsv([kase, myRow, depth, parentName,
            comp.getClass().getName(), text, b.x, b.y, b.width, b.height,
            fontStr(comp.getFont()), layStr, gbc]));
        if (comp instanceof Container && comp.getComponentCount() > 0)
            walk(kase, comp, depth + 1, "row" + myRow, counter);
    }
}

// A Robot capture is a *platform* reference pixel, and the hazard is that this
// desktop keeps a browser on top. So: always-on-top, to front, settle, capture,
// then check the pixel just inside the insets against the dialog's own
// background. A capture that fails that check is recorded as OCCLUDED rather
// than committed as though it showed the dialog.
function capture(kase, win, name) {
    try {
        edt(function () {
            win.setAlwaysOnTop(true);
            win.toFront();
            win.requestFocus();
        });
        Thread.sleep(700);
        var b = win.getBounds();
        var img = new Robot().createScreenCapture(new Rectangle(b.x, b.y, b.width, b.height));
        var ins = win.getInsets();
        var probeX = ins.left + 3, probeY = ins.top + 3;
        var got = img.getRGB(probeX, probeY) & 0xffffff;
        var want = win.getBackground().getRGB() & 0xffffff;
        var verdict = (got === want) ? "matches dialog background" :
            "OCCLUDED? got #" + got.toString(16) + " want #" + want.toString(16);
        var file = name + "-" + b.width + "x" + b.height + ".png";
        ImageIO.write(img, "png", new File(OUT + "/" + file));
        geo(kase, "capture file", file);
        geo(kase, "capture validation", "probe(" + probeX + "," + probeY + ") " + verdict);
        say("  captured " + file + " -- " + verdict);
        return file;
    } catch (e) {
        geo(kase, "capture", "FAILED " + e);
        say("  capture FAILED: " + trace(e));
        return null;
    }
}

// Cancel the way a click cancels: `showDialog()` registers the dialog as its own
// Cancel button's ActionListener (`GenericDialog.java:1522`), so dispatching an
// ActionEvent to that button runs ij1's own `actionPerformed` -- which sets
// `wasCanceled` and disposes. `dispose()` alone would leave the command thread
// believing it had been OK'd.
function cancelDialog(dlg) {
    var btn = fieldOf(dlg, "cancel");
    if (btn === null) { dlg.dispose(); return "no cancel field; disposed"; }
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

function dialogCase(kase, command, pngName) {
    say("step 3." + kase + ": " + command);
    try {
        var before = openDialogIds();
        IJ.doCommand(command);
        var dlg = waitForNewDialog(before, DIALOG_WAIT_MS);
        if (dlg === null) {
            geo(kase, "dialog", "NEVER APPEARED within " + DIALOG_WAIT_MS + " ms");
            quirk(kase + " dialog", command, "never appeared");
            say("  no dialog");
            return;
        }
        Thread.sleep(500);            // let the native peers lay out
        geo(kase, "dialog class", dlg.getClass().getName());
        geo(kase, "dialog title", dlg.getTitle());
        geo(kase, "dialog bounds", rect(dlg.getBounds()));
        geo(kase, "dialog insets", insetsStr(dlg.getInsets()));
        geo(kase, "dialog modal", dlg.isModal());
        geo(kase, "dialog resizable", dlg.isResizable());
        geo(kase, "dialog font", fontStr(dlg.getFont()));
        geo(kase, "dialog background", "" + dlg.getBackground());
        geo(kase, "dialog foreground", "" + dlg.getForeground());
        geo(kase, "dialog layout", dlg.getLayout().getClass().getName());
        geo(kase, "dialog componentCount", dlg.getComponentCount());
        var okB = fieldOf(dlg, "okay"), cancelB = fieldOf(dlg, "cancel");
        if (okB !== null) geo(kase, "OK button label", "<" + okB.getLabel() + ">");
        if (cancelB !== null) geo(kase, "Cancel button label", "<" + cancelB.getLabel() + ">");
        // Every Choice's selected index, because that is where a preference shows
        // up on screen: `.zproject.method=1` is the reason a teammate's ZProjection
        // dialog opens on Max Intensity, and this is the row that says so.
        var choices = fieldOf(dlg, "choice");
        if (choices !== null) {
            for (var ci = 0; ci < choices.size(); ci++) {
                var ch = choices.elementAt(ci);
                geo(kase, "choice " + ci + " selected",
                    ch.getSelectedIndex() + " = " + ch.getSelectedItem() +
                    " of " + ch.getItemCount());
            }
        }
        // The client area is what PyFiji draws; the frame around it is Windows'.
        var ins = dlg.getInsets();
        geo(kase, "client size",
            (dlg.getWidth() - ins.left - ins.right) + "x" +
            (dlg.getHeight() - ins.top - ins.bottom));
        walk(kase, dlg, 0, "dialog", { n: 0 });
        capture(kase, dlg, pngName);
        var how = cancelDialog(dlg);
        geo(kase, "closed by", how);
        say("  " + how);
        Thread.sleep(500);
    } catch (e) {
        say("step 3." + kase + " FAILED: " + trace(e));
        quirk(kase + " dialog", command, "THREW " + e);
    }
}

if (imp !== null) {
    // `Z Project...` needs a current image, and it must be the 17-slice stack:
    // `run2` refuses a single image and reads `getStackSize()` for its Stop
    // slice default.
    try {
        edt(function () { WindowManager.setCurrentWindow(imp.getWindow()); });
        quirk("current image before Z Project", "",
            "" + WindowManager.getCurrentImage().getTitle());
    } catch (e) { quirk("current image before Z Project", "", "FAILED " + e); }
    dialogCase("zprojection", "Z Project...", "zprojection-dialog-fiji");
}
dialogCase("importsequence", "Image Sequence...", "import-sequence-dialog-fiji");

// ============================================================== step 4
// Two controls, so the band's rule is measured instead of inferred from one
// sample.
//
//   small17   the same 17 slices at 64x64, which separates the band's height
//             from the image's size and from the zoom the real stack forces.
//   hyper234  2 channels x 3 slices x 4 frames, which is the only way to see
//             the *sum*: three selectors, three `preferredSize.height + VGAP`
//             terms, one `sliderHeight`. A one-selector window cannot tell a sum
//             from an assignment.
//
// The hyperstack is fog for this map (its `c`/`t` selectors and the `drawLetter`
// branch are in *Not yet specified*), and it is measured here anyway because it
// costs one window and it is what makes `setSliderHeight`'s arithmetic evidence.
say("step 4: two synthetic controls");
var hyperImp = null;
try {
    var st = new ImageStack(64, 64);
    for (var i = 0; i < 17; i++) st.addSlice("s" + (i + 1), new ShortProcessor(64, 64));
    var small = new ImagePlus("small17", st);
    edt(function () { small.show(); });
    Thread.sleep(700);
    measureWindow("small17", small);

    var st2 = new ImageStack(64, 64);
    for (var j = 0; j < 24; j++) st2.addSlice("h" + (j + 1), new ShortProcessor(64, 64));
    hyperImp = new ImagePlus("hyper234", st2);
    hyperImp.setDimensions(2, 3, 4);
    hyperImp.setOpenAsHyperStack(true);
    edt(function () { hyperImp.show(); });
    Thread.sleep(700);
    measureWindow("hyper234", hyperImp);
} catch (e4) {
    say("step 4 FAILED: " + trace(e4));
    quirk("step 4", "controls", "THREW " + e4);
}

// ============================================================== step 5
// The icon's own pixels -- the one surface here that is a *widget* reference and
// so needs no capture at all.
//
// `Icon.paint` fills its whole box white and then draws (`:172-181`), so the
// image is pre-filled magenta and checked afterwards: a magenta pixel left
// behind would mean `paint` did not cover the box, and an all-magenta image would
// mean it never ran. That check is the difference between a PNG of the icon and
// a PNG of nothing.
var MAGENTA = 0xffff00ff;
// `atBounds` chooses which of the icon's two sizes to paint:
//
//   false  its `getPreferredSize()`, 12x14 -- the extent `paint` actually covers
//   true   its `getBounds()`, 12x17 -- the box on screen, because BorderLayout.WEST
//          stretches the Canvas to the panel's height and `paint` still fills only
//          12x14 white. The remaining rows are the component's *background*, which
//          the peer clears before `paint` runs, so that is what the pre-fill has to
//          be for the image to be what a teammate sees.
function paintIcon(kase, icon, name, atBounds) {
    var d = atBounds ? icon.getBounds() : icon.getPreferredSize();
    var w = d.width, h = d.height;
    var bi = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
    var g = bi.createGraphics();
    var fill = atBounds ? icon.getBackground() : new Color(255, 0, 255);
    g.setColor(fill);
    g.fillRect(0, 0, w, h);
    icon.paint(g);
    g.dispose();
    // Row-major ARGB ints, digested as little-endian `<u4` -- so numpy
    // reproduces it from the PNG with
    // `(0xff000000 | r<<16 | g<<8 | b).astype("<u4").tobytes()`. A bulk
    // `asIntBuffer().put` and not a per-element loop: assigning an int into a
    // Java `byte[]` from Nashorn is a narrowing conversion this does not need to
    // rely on.
    var px = bi.getRGB(0, 0, w, h, null, 0, w);
    var bb = ByteBuffer.allocate(px.length * 4).order(ByteOrder.LITTLE_ENDIAN);
    bb.asIntBuffer().put(px);

    var magenta = 0, ink = 0, minx = w, miny = h, maxx = -1, maxy = -1;
    for (var y = 0; y < h; y++) {
        for (var x = 0; x < w; x++) {
            var p = px[y * w + x];
            if (p === MAGENTA) magenta++;
            if ((p & 0xffffff) !== 0xffffff) {
                ink++;
                if (x < minx) minx = x;
                if (y < miny) miny = y;
                if (x > maxx) maxx = x;
                if (y > maxy) maxy = y;
            }
        }
    }
    var file = name + "-" + w + "x" + h + ".png";
    ImageIO.write(bi, "png", new File(OUT + "/" + file));
    geo(kase, "png", file);
    geo(kase, "size", w + "x" + h);
    geo(kase, "argb md5", md5hex(bb.array()));
    geo(kase, "non-white pixels", ink);
    geo(kase, "ink extent", maxx < 0 ? "none" :
        (minx + "," + miny + " to " + maxx + "," + maxy));
    if (!atBounds)
        geo(kase, "magenta left", magenta + (magenta === 0 ? " (paint covered the box)" :
            " NOT COVERED -- paint does not reach the whole box"));
    say("  " + file + "  ink=" + ink + (atBounds ? "" : " magenta=" + magenta));
    return bi;
}

// The band on screen, as Windows draws it.
//
// The scrollbar in it is a `java.awt.Scrollbar` -- a **native Win32 control** --
// so no amount of Java2D reproduces it and the only reference available is a
// screen capture: a *platform* reference pixel, the same kind
// `tools/native_menubar.py` needed for the menu bar.
//
// It carries its own validation, and a better one than a signature colour: the
// strip's left 12x17 is the play-pause icon, whose pixels were painted straight
// out of the component two steps earlier. If the capture's icon is byte-identical
// to the widget's, then nothing occluded the window *and* the widget reference is
// confirmed against the screen. Two kinds of reference pixel checking each other.
function captureBandNamed(kase, win, sel, name) {
    return captureBand(kase, win, sel, null, name);
}
function captureBand(kase, win, sel, iconImg, name) {
    try {
        edt(function () {
            win.setAlwaysOnTop(true);
            win.toFront();
        });
        Thread.sleep(700);
        var p = sel.getLocationOnScreen();
        var b = sel.getBounds();
        var img = new Robot().createScreenCapture(new Rectangle(p.x, p.y, b.width, b.height));
        var file = (name === undefined ? "stackband-fiji" : name) +
            "-" + b.width + "x" + b.height + ".png";
        ImageIO.write(img, "png", new File(OUT + "/" + file));
        geo(kase, "png", file);
        geo(kase, "band origin on screen", p.x + "," + p.y);
        geo(kase, "band size", b.width + "x" + b.height);

        if (iconImg !== null) {
            var differing = 0, iw = iconImg.getWidth(), ih = iconImg.getHeight();
            var firstDiff = "";
            for (var y = 0; y < ih; y++) {
                for (var x = 0; x < iw; x++) {
                    var a = iconImg.getRGB(x, y) & 0xffffff;
                    var c = img.getRGB(x, y) & 0xffffff;
                    if (a !== c) {
                        differing++;
                        if (firstDiff === "")
                            firstDiff = " first at " + x + "," + y +
                                " widget #" + a.toString(16) + " screen #" + c.toString(16);
                    }
                }
            }
            geo(kase, "icon widget vs screen", differing === 0 ?
                "identical over " + iw + "x" + ih + " -- capture validated, widget validated" :
                differing + " of " + (iw * ih) + " differ" + firstDiff);
            say("  band captured; icon differs in " + differing + " px");
        }
        return file;
    } catch (e) {
        geo(kase, "band capture", "FAILED " + e);
        say("  band capture FAILED: " + trace(e));
        return null;
    }
}

say("step 5: the icon's pixels, both branches");
try {
    if (imp !== null) {
        var win = imp.getWindow();
        var sel = fieldOf(win, "zSelector");
        var icon = fieldOf(sel, "icon");
        geo("icon", "type char", "'" + fieldOf(icon, "type") + "'");
        geo("icon", "SCALE field", fieldOf(icon, "SCALE"));
        geo("icon", "stroke", "" + fieldOf(icon, "stroke").getLineWidth());
        geo("icon", "animationSelector is zSelector",
            "" + (fieldOf(win, "animationSelector") === sel));

        // Idle first: this is what a teammate sees, because nothing is animating.
        // Twice, at both of the icon's sizes -- the 12x14 `paint` covers and the
        // 12x17 box the layout gives it.
        paintIcon("icon idle", icon, "playpause-fiji", false);
        var onScreen = paintIcon("icon idle box", icon, "playpause-box-fiji", true);

        // Then the other branch of the same paint. `setAnimate` only flips a flag
        // and repaints (`StackWindow.java:342-346`) -- no thread, nothing to stop
        // -- so both branches can be had from one window without an animation
        // ever running.
        edt(function () { win.setAnimate(true); });
        geo("icon animating", "getAnimate", win.getAnimate());
        paintIcon("icon animating", icon, "playpause-animating-fiji", false);
        paintIcon("icon animating box", icon, "playpause-animating-box-fiji", true);
        edt(function () { win.setAnimate(false); });
        geo("icon", "getAnimate restored", win.getAnimate());

        captureBand("band", win, sel, onScreen);

        // And the band greyed. ADR 0009 has ij1 disabling the sliders for the
        // duration of a locked image, and PyFiji's `_sliders_enabled` already
        // claims to reproduce that -- on no evidence at all, because a disabled
        // native scrollbar is drawn by Windows and nothing in this repo has ever
        // seen one. Going through `setSlidersEnabled` rather than
        // `bar.setEnabled` keeps it ij1's own path, including the
        // `EventQueue.invokeLater` it wraps itself in (`StackWindow.java:117-127`).
        win.setSlidersEnabled(false);
        Thread.sleep(500);
        geo("band disabled", "selector isEnabled", sel.isEnabled());
        geo("band disabled", "bar isEnabled", fieldOf(sel, "bar").isEnabled());
        captureBandNamed("band disabled", win, sel, "stackband-disabled-fiji");
        win.setSlidersEnabled(true);
        Thread.sleep(500);
        geo("band disabled", "bar isEnabled restored", fieldOf(sel, "bar").isEnabled());
    }
    // The letter branch, from the hyperstack control. Fog for this map, one call
    // to have it on the record.
    if (hyperImp !== null) {
        var hz = fieldOf(hyperImp.getWindow(), "zSelector");
        var hicon = fieldOf(hz, "icon");
        geo("icon letter", "type char", "'" + fieldOf(hicon, "type") + "'");
        paintIcon("icon letter", hicon, "sliderletter-z-fiji", false);
        var hc = fieldOf(hyperImp.getWindow(), "cSelector");
        if (hc !== null) paintIcon("icon letter c", fieldOf(hc, "icon"), "sliderletter-c-fiji", false);
    }
} catch (e5) {
    say("step 5 FAILED: " + trace(e5));
    quirk("step 5", "the icon", "THREW " + e5);
}

// ============================================================== step 6
// The one list no source can give: what is actually in `Image > Stacks`.
//
// `IJ_Props.txt` has `stacks01`-`stacks17`; ADR 0005 makes *Fiji's* window the
// target and Fiji adds rows to ij1's menus. So the live `java.awt.Menu` is the
// measurement and ij1's own loaded `Menus.menus` properties are the control --
// both read in one run, which is what makes "Fiji injected this row" a
// subtraction rather than a claim.
say("step 6: the live Image > Stacks menu");
try {
    // `IJ_Props.txt` lands in `Prefs.props`, not in `Menus.menus` -- the first run
    // of this script read `Menus.menus` and got 90 entries with no `stacks01`
    // among them, because that Properties maps menu *paths* to the `java.awt.Menu`
    // objects `getMenu` has built (`Menus.java:104`). `Prefs.props` is the jar's
    // property file, with the user's `IJ_Prefs.txt` behind it as defaults
    // (`Prefs.java:207-208`), which is the chain ADR 0011 transcribes.
    var props = staticFieldOf(Prefs, "props");
    var menuPaths = staticFieldOf(Menus, "menus");
    geo("menu", "Prefs.props size", props === null ? "null" : props.size());
    geo("menu", "Menus.menus size (built menus, not props)",
        menuPaths === null ? "null" : menuPaths.size());
    var mb = Menus.getMenuBar();
    geo("menu", "menu bar class", mb === null ? "null" : mb.getClass().getName());
    geo("menu", "menu count", mb === null ? 0 : mb.getMenuCount());
    var imageMenu = null;
    for (var m = 0; m < mb.getMenuCount(); m++) {
        if (String(mb.getMenu(m).getLabel()) === "Image") { imageMenu = mb.getMenu(m); break; }
    }
    if (imageMenu === null) throw new Error("no Image menu");
    geo("menu", "Image item count", imageMenu.getItemCount());
    var stacks = null;
    for (var n2 = 0; n2 < imageMenu.getItemCount(); n2++) {
        var it = imageMenu.getItem(n2);
        if (String(it.getLabel()) === "Stacks") { stacks = it; break; }
    }
    if (stacks === null) throw new Error("no Stacks submenu");
    geo("menu", "Stacks class", stacks.getClass().getName());
    geo("menu", "Stacks item count", stacks.getItemCount());
    for (var q = 0; q < stacks.getItemCount(); q++) {
        var item = stacks.getItem(q);
        var label = String(item.getLabel());
        var kind = (item instanceof Menu) ? "submenu" :
            (label === "-" ? "separator" : "item");
        var sc = item.getShortcut();
        // ij1 numbers its own rows from 01, so row q+1 is `stacks<q+1>` *if* the
        // on-screen order is the props order -- which is a claim this column
        // tests rather than assumes. A row with an empty props value is a row
        // IJ_Props.txt does not have: either Fiji injected it or ij1 added it in
        // code.
        var key = "stacks" + (q + 1 < 10 ? "0" : "") + (q + 1);
        var val = props === null ? null : props.getProperty(key);
        menuRows.push(tsv([q + 1, kind, label, sc === null ? "" : "" + sc,
            key, val === null ? "" : val]));
    }
    // And ij1's own rows, in their own order, so a row Fiji *moved* is visible
    // and not only a row Fiji added.
    if (props !== null) {
        for (var r = 1; r <= 30; r++) {
            var k = "stacks" + (r < 10 ? "0" : "") + r;
            var v = props.getProperty(k);
            if (v !== null) quirk("IJ_Props " + k, "", v);
        }
        quirk("Prefs.props size", "IJ_Props.txt, with IJ_Prefs.txt behind it as defaults",
            props.size());
    }
    say("  Stacks has " + stacks.getItemCount() + " rows on screen");
} catch (e6) {
    say("step 6 FAILED: " + trace(e6));
    quirk("step 6", "the Stacks menu", "THREW " + e6);
}

// ============================================================== step 7
say("step 7: writing the reference");
try {
    quirk("prefs zproject.method at exit", "", Prefs.get("zproject.method", -1));
    quirk("exit", "", "halt(0) -- prefs never written to disk");
    writeTsv("stackwin-geometry.tsv", geoRows);
    writeTsv("stackwin-widgets.tsv", widRows);
    writeTsv("stacks-menu.tsv", menuRows);
    writeTsv("stackwin-quirks.tsv", quirks);
} catch (e7) {
    say("step 7 FAILED: " + trace(e7));
}

say("done");
logw.close();

// halt, not quit -- `quit()` calls Prefs.savePreferences(). Both dialogs here
// read preference keys and one of them writes one on OK, so the backup-and-
// compare of IJ_Prefs.txt is this run's assertion that cancelling wrote nothing.
Runtime.getRuntime().halt(0);
