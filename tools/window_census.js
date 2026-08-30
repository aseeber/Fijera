// A window ij1 did not open: the one term the effect reference is missing -- #172.
//
// Run inside Fiji (docs/agents/measuring.md technique 1), through the launcher that holds the
// `fiji-session` lock. **Twice, once per arm**, and the two arms are the finding:
//   python tools/fiji_locks.py --launch tools/window_census.js --env PYFIJI_WC_ARM=order
//   python tools/fiji_locks.py --launch tools/window_census.js --env PYFIJI_WC_ARM=reset
//   python tools/window_census.py --check
//
// WHAT IS MISSING, AND WHY IT IS MISSING IN A DIRECTION THAT LOOKS LIKE SUCCESS
// ----------------------------------------------------------------------------
// `command_effects.js`'s `wins` and `nwin` are `WindowManager`'s `nonImageList` and nothing else
// (`WindowManager.java:221-231`, filled at `:294-301`). Fiji replaces ij1's editor with a Script
// Editor that never joins that list (`fiji-vs-imagej1.md` 5), and `ControlPanel`'s only
// `WindowManager` call is `setWindow` (`ControlPanel.java:953`), which writes no list at all. So
// six rows of `docs/wayfinder/empty-cells.tsv` open a real window on a real screen and the
// reference records `OK` with an empty observable -- and a port that implements one of them as a
// no-op passes. That is `CONTEXT.md`'s fifteenth caution six times over, on the largest single
// term the reference lacks.
//
// THE TERM, AND THE INVERSION IS THE WHOLE OF IT
// ----------------------------------------------
// `unregStr` below is sourced from `java.awt.Window.getWindows()` and uses `WindowManager` only
// to take windows *out*. So **failing to register is what puts a window IN it**: nothing can hide
// from this term by not registering, which is exactly what the Script Editor does.
//
// FOUR FILTERS, AND EVERY ONE IS A MEASUREMENT RATHER THAN A PREFERENCE
//
//   * **Showing, not visible.** `getWindows()` NEVER FORGETS. A `dispose()`d top-level window
//     stays in the array, invisible, for the life of the JVM: measured over eight disposals in one
//     launch, the array went 3, 4, 6, 8, 10, 12, 14, 16, 17 entries and never once shrank. An
//     unfiltered census is therefore a monotonically growing string -- a column that differs from
//     itself on every row for a reason that is not the row's. `isShowing()` is what makes it a
//     diff, and it drops Fiji's two startup frames (`Tasks`, `Console`) and the Script Editor's
//     `FindAndReplaceDialog` for free: all three exist from startup and none is ever shown.
//     **This is why the ticket's own spelling of the term -- class name + title + `isVisible` --
//     is not the term.** `isVisible` carried as a *field* records the disposal rather than
//     removing it, so every row after the first editor row would differ from every other.
//   * **Not the ij1 main window.** `ij.ImageJ` is showing from startup to `halt` and is in neither
//     of `WindowManager`'s lists, so it would be a constant in all 424 cells. Excluded by identity
//     against `IJ.getInstance()`, never by class name.
//   * **Not a `java.awt.Dialog`.** The reference's `dlg` already owns dialogs, and it owns them
//     race-free because the dismisser records what it cancels. A census sampled 60 ms after the
//     command returns would catch the same dialog mid-cancel, which is `empty-cells.tsv`'s own
//     `sampling race` sub reintroduced on purpose.
//   * **Not known to `WindowManager`.** An image window is `titles`/`front`/`nimg` and a
//     registered non-image window is `wins`/`nwin`; carrying either here would put a second,
//     redundant term into the observable of every row that opens or closes a window. Measured on
//     five ordinary image rows driven with the term live inside the reference's own harness --
//     `Invert`, `Select All`, `Duplicate...`, `Multiply...`, `Gaussian Blur...` -- and the term
//     moved on none of them. What is left is the ticket's own sentence: a window ij1 did not open.
//
// A LIST, NOT A SET, and `Control Panel...` is why: two invocations in one JVM leave **two**
// showing `javax.swing.JFrame[Control Panel]` frames (`ControlPanel.java:715` builds a new
// `JFrame` per call, shown at `:738`). A set reports one and calls the second invocation inert.
//
// The class name is the FULL one, because the package is the finding: `net.imagej.legacy.plugin`
// is what says imagej-legacy opened this window and ij1 did not.
//
// ONE KEY, NOT TWO: THE ORDERING HALF IS REFUSED BY MEASUREMENT
// ------------------------------------------------------------
// #172 asked for a second term for `Window > Main Window [enter]`, whose whole effect is
// `ij.toFront()` (`WindowOrganizer.java:165-169`) -- either `KeyboardFocusManager`'s active window
// or the order of `getWindows()`. **Neither sees it.** With the specimen genuinely active and the
// main window genuinely behind it, `Main Window [enter]` was driven twice and `Show All` once, and
// every one of these was identical before and after: `getActiveWindow()`, `getFocusedWindow()`,
// per-window `isVisible`, `isShowing`, `isActive`, `isFocused`, the `getWindows()` array's length
// and its order. The array's order is **creation order, not z-order** -- across 17 windows in one
// launch no index ever permuted and every new window appended at the end.
//
// So the raise is real work whose result is outside the JVM, which is the same category as
// `BrowserLauncher` and `SimpleCommands.showdir*`: a `Window.toFront()` is a request to the
// native window manager, and no in-JVM accessor reports the answer. That reclassifies
// `Main Window [enter]` from `unwatched channel` to `outside the JVM`, and it is why this
// instrument records the focus terms in a column instead of ruling on them in prose.
//
// WHY THE TERM IS HERE AND NOT A 43rd KEY OF `command_effects.js`
// --------------------------------------------------------------
// Because `KEYS` is not only a list of what to read -- it is the **anchor**
// `command_effects_join.py` parses every committed `after_all` cell with (`_decompose` requires
// each key's marker in order), and `cell_reproducibility.py`'s census digests this half's `obs`.
// So a 43rd key cannot land without re-taking both halves *and* re-deriving the reproducibility
// census from two runs of the new design, which is three launches and a tier ratchet -- #202
// owns it, and moving the term there is that ticket's first step. The term was
// wired into the harness and driven over 16 rows to prove it works there -- `Text Window`,
// `Startup Macros...` and `Control Panel...` each gained a cell, both controls read `unreg=none`,
// and the five ordinary rows above moved nothing -- and then reverted. See
// `docs/wayfinder/the-window-census.md`.
//
// TWO ARMS, AND THE DIFFERENCE BETWEEN THEM IS THE ANSWER TO "CAN `reset()` CLOSE IT"
// ----------------------------------------------------------------------------------
// `order` drives the seven labels in `command-effects.tsv`'s own row order and never closes
// anything, so it is what the reference would have recorded. `reset` disposes every showing
// unregistered window before every pass, so it is what the reference would record if
// `closeEverything` could reach one -- and `closeEverything` cannot, because it walks
// `WindowManager.getAllNonImageWindows()` (`command_effects.js:closeEverything`) and that is the
// list the Script Editor is not in. Reading the two arms side by side is what says whether
// extending the reset would be an improvement or a contamination.

// WHAT `session_witness.py --sweep` READS OF THIS FILE, SAID HERE SO IT IS NOT A SURPRISE
// -------------------------------------------------------------------------------------
// `threw`, on the arm guard below, and that is the honest outcome rather than a broken one. The
// sweep runs every session instrument under `jjs` with no environment, so `PYFIJI_WC_ARM` is null
// and the guard refuses before a single Fiji API is touched. The requirement stays: a launch that
// does not say which arm it drove writes a table nothing can attribute, and defaulting it to make
// one census row prettier would trade that for nothing. What the sweep therefore does NOT learn is
// whether the reading needs a session -- it needs one, and the reason is in the header above: the
// Script Editor is Fiji's, so `jjs -cp ij-1.54p.jar` has nothing to open.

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
var KFM = Java.type("java.awt.KeyboardFocusManager");

var IJ = Java.type("ij.IJ");
var WindowManager = Java.type("ij.WindowManager");
var ImagePlus = Java.type("ij.ImagePlus");
var ByteProcessor = Java.type("ij.process.ByteProcessor");

// ---------------------------------------------------------------- configuration
var REPO = "F:/PyFiji";
var RUN_DIR = System.getenv("PYFIJI_RUN_DIR");
var OUT = (RUN_DIR !== null && String(RUN_DIR).length > 0)
        ? String(RUN_DIR) + "/wincensus"
        : REPO + "/build/wincensus";
new File(OUT).mkdirs();
var W = OUT + "/w";
new File(W).mkdirs();

// The arm is required rather than defaulted, for the reason `command_effects.js` requires its
// specimen: a launch that does not say which arm it drove writes a table nothing can attribute,
// and a typo must not name a table.
var ARM = System.getenv("PYFIJI_WC_ARM");
ARM = (ARM === null || String(ARM).length === 0) ? null : String(ARM);
if (ARM !== "order" && ARM !== "reset")
    throw new java.lang.RuntimeException("PYFIJI_WC_ARM is '" + ARM + "'; it must be 'order' " +
        "(close nothing, what the reference would have recorded) or 'reset' (dispose every " +
        "showing unregistered window before each pass).");

// The options string `command_effects.js` gives every row, rebuilt against this run's own
// directory. Non-empty is what makes `Macro.getOptions()` answer, which is the whole of the
// dialog suppression; `path=` is what `OpenDialog`'s two-argument constructor falls back to.
var OPTIONS = "path=" + W + "/o.tif";

var CMD_TIMEOUT_MS = 60000;
var CLOSE_MS = 4000;
var SETTLE_MS = 400;

// The seven labels, in `docs/wayfinder/command-effects.tsv`'s own row order, with that order
// spelled beside each. The order is not decoration: `Startup Macros...` runs at 376 and `Macro`
// at 400, so in the reference's walk the editor's title is `StartupMacros.fiji.ijm` by the time
// `Macro` opens a tab -- and a cell measured in any other order is a different measurement.
// `Show All` is here because #172 claims the term also gives it a cell; it does not, and the
// claim is refuted in a row rather than in prose.
var ROWS = [
    [4,   "Text Window",         "ij.plugin.NewPlugin",      "text",
     "the Script Editor, as DefaultLegacyEditor$1"],
    [376, "Startup Macros...",   "ij.plugin.Commands",       "startup",
     "IJ.open on StartupMacros.fiji.ijm (Commands.java:149-167)"],
    [387, "Control Panel...",    "ij.plugin.ControlPanel",   "",
     "a Swing JFrame (ControlPanel.java:715,738), registered nowhere"],
    [400, "Macro",               "ij.plugin.NewPlugin",      "macro",
     "the same editor, a tab named Macro.ijm"],
    [401, "Macro Tool",          "ij.plugin.NewPlugin",      "macro-tool",
     "the same editor, the 615-byte macros/Circle_Tool.txt template"],
    [410, "Show All",            "ij.plugin.WindowOrganizer", "show",
     "win.toFront() per image window (WindowOrganizer.java:171-178)"],
    [411, "Main Window [enter]", "ij.plugin.WindowOrganizer", "imagej",
     "ij.toFront() and nothing else (WindowOrganizer.java:165-169)"]
];

// ---------------------------------------------------------------- output
var HEADER = ["arm", "order", "label", "klass", "arg", "pass", "outcome", "ms",
              "before", "after", "moved", "wins_before", "wins_after", "nwin",
              "allwin", "showing", "focus_before", "focus_after", "wins_seen",
              "unreg_seen", "dlg", "disposed", "note"];
var tsvw = new OutputStreamWriter(
    new FileOutputStream(OUT + "/window-census." + ARM + ".tsv"), "UTF-8");
var envw = new OutputStreamWriter(
    new FileOutputStream(OUT + "/window-census-env." + ARM + ".tsv"), "UTF-8");

// C0 controls out, tabs and newlines folded: a cell has to survive a TSV round trip, and a
// window title is under nobody's control.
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
// stdout, not `IJ.log`: an `IJ.log` opens an `ij.text.TextWindow[Log]`, which registers in
// `nonImageList` and would sit in `wins` for the rest of the run. The first draft of this
// instrument's probe did exactly that and put its own logging into every reading.
function say(s) { System.out.println("[wincensus] " + s); }
function trace(e) {
    var sw = new StringWriter();
    try { e.printStackTrace(new PrintWriter(sw)); } catch (x) { return String(e); }
    return String(sw).replace(/[\r\n]+/g, " | ").substring(0, 240);
}

// ---------------------------------------------------------------- redaction
// A Script Editor tab is titled after the file it holds, so a title can be an absolute path.
// Same shape as `command_effects.js`'s `path()`, and `tools/redaction_sweep.py` is what would
// otherwise find it.
var FIJI_DIR = "";
var HOME = "";
try { FIJI_DIR = String(IJ.getDirectory("imagej")).replace(/\\/g, "/").replace(/\/$/, ""); }
catch (e) {}
try { HOME = String(System.getProperty("user.home")).replace(/\\/g, "/"); } catch (e) {}
function path(s) {
    var t = String(s).replace(/\\/g, "/");
    t = t.split(W).join("<tmp>");
    t = t.split(OUT).join("<tmp>");
    t = t.split(REPO).join("<repo>");
    if (FIJI_DIR.length > 3) t = t.split(FIJI_DIR).join("<fiji>");
    if (HOME.length > 3) t = t.split(HOME).join("<home>");
    t = t.replace(/<home>\/[^\r\n]*/g, "<home>/...");
    t = t.replace(/(^|[^A-Za-z0-9])([A-Za-z]:\/)[^\r\n]*/g, "$1<elsewhere>");
    return t;
}

// ---------------------------------------------------------------- the term
// THE ONE DEFINITION. #172's answer, and the body a re-take of the effect reference moves into
// `command_effects.js` beside `winsStr` -- as `s["unreg"]`, sixth in `KEYS`, straight after
// `wins`, with the same entry added to `command_effects_join.py`'s `KEYS` and to
// `command_survey.py`'s `OBSERVABLE_KEYS`, and the `42` ratchets in
// `tests/test_bat_cochlea_volume.py` moved to `43`.
function unregStr() {
    var ws = AwtWindow.getWindows();
    if (ws === null) return "none";
    var ij = null;
    try { ij = IJ.getInstance(); } catch (e) {}
    var out = [];
    for (var i = 0; i < ws.length; i++) {
        var win = ws[i];
        if (win === ij) continue;
        if (win instanceof Dialog) continue;
        var showing = false;
        try { showing = win.isShowing(); } catch (e) { continue; }
        if (!showing) continue;
        if (knownToManager(win)) continue;
        var cls = "?";
        try { cls = String(win.getClass().getName()); } catch (e) {}
        var title = "";
        try { title = win.getTitle === undefined ? "" : String(win.getTitle()); } catch (e) {}
        out.push(cls + "[" + path(title) + "]");
    }
    return out.length === 0 ? "none" : out.join("|");
}
// Identity against BOTH of `WindowManager`'s lists, because they are two lists: an image window
// is in the image list and in nothing `getAllNonImageWindows()` returns. A throw from the
// non-image list answers `true`, which keeps a window OUT of the census -- the conservative
// direction, because a census that gains a window on an error would report the error as an effect.
function knownToManager(win) {
    var ws = null;
    try { ws = WindowManager.getAllNonImageWindows(); } catch (e) { return true; }
    if (ws !== null)
        for (var i = 0; i < ws.length; i++) if (ws[i] === win) return true;
    var ids = null;
    try { ids = WindowManager.getIDList(); } catch (e) { return false; }
    if (ids !== null)
        for (var j = 0; j < ids.length; j++) {
            var im = WindowManager.getImage(ids[j]);
            try { if (im !== null && im.getWindow() === win) return true; } catch (e) {}
        }
    return false;
}

// ---------------------------------------------------------------- what sits beside it
function winsStr() {
    var t = null;
    try { t = WindowManager.getNonImageTitles(); } catch (e) { return "ERR"; }
    if (t === null || t.length === 0) return "none";
    var out = [];
    for (var i = 0; i < t.length; i++) out.push(path(String(t[i])));
    return out.join("|");
}
// `allwin` is the array's length and `showing` the showing count. Committed side by side because
// the gap between them IS the monotonic finding: `allwin` only ever grows.
function counts() {
    var ws = null;
    try { ws = AwtWindow.getWindows(); } catch (e) { return [-1, -1]; }
    var showing = 0;
    for (var i = 0; i < ws.length; i++) {
        try { if (ws[i].isShowing()) showing++; } catch (e) {}
    }
    return [ws.length, showing];
}
function describe(win) {
    var cls = "?";
    try { cls = String(win.getClass().getName()); } catch (e) {}
    var title = "";
    try { title = win.getTitle === undefined ? "" : String(win.getTitle()); } catch (e) {}
    return cls + "[" + path(title) + "]";
}
// The refuted half, recorded rather than argued: both of `KeyboardFocusManager`'s accessors,
// and the identity of the array's first and last entries so a permutation would show.
function focusStr() {
    var a = "none", f = "none", first = "none", last = "none";
    try {
        var kfm = KFM.getCurrentKeyboardFocusManager();
        var aw = kfm.getActiveWindow();
        if (aw !== null) a = describe(aw);
        var fw = kfm.getFocusedWindow();
        if (fw !== null) f = describe(fw);
    } catch (e) { return "ERR:" + e; }
    try {
        var ws = AwtWindow.getWindows();
        if (ws !== null && ws.length > 0) {
            first = describe(ws[0]);
            last = describe(ws[ws.length - 1]);
        }
    } catch (e) {}
    return "active=" + a + " focused=" + f + " [0]=" + first + " [n]=" + last;
}

// ---------------------------------------------------------------- the dismisser
// `command_effects.js`'s, in the same shape and for the same reason: a modal dialog blocks the
// thread that opened it, and a Script Editor asked to close an unsaved tab is exactly that case.
// Cancel before No before OK before Yes, because a cancel does the least.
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
}, "wincensus-dismisser");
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

// WHAT A BEFORE/AFTER OBSERVABLE CANNOT SEE, MEASURED RATHER THAN CONCEDED
// -----------------------------------------------------------------------
// `NewPlugin.java:88` builds an ij1 `Editor`, and `Editor.java:133-135` is
// `WindowManager.addWindow(this)` in the *constructor* -- so the registration `wins` watches
// happens before `:100` hands over to the call ij1-patcher replaces. And six of the nine
// `NewPlugin` rows show exactly that in their committed cell: `JavaScript`, `Plugin`,
// `Plugin Filter`, `Plugin Frame`, `Plugin Tool` and `Text Window...` each move `wins` to
// `Script.js`, `My_Plugin.java`, `Filter_Plugin.java`, `Plugin_Frame.java`,
// `Prototype_Tool.java` and `Untitled`. The three rows of #172 move it to nothing.
//
// Two readings fit that, and they are not the same fact: either the constructor never runs for
// those args, or the row **registers and unregisters inside one call** and a snapshot either side
// of it is blind by construction. So a daemon samples both registries every 2 ms for the length
// of the call and the union of what it saw goes in its own column. A term that only ever reads
// the ends of a call owes this measurement once.
var seenWins = new CowList();
var seenUnreg = new CowList();
function sampleInto(list, value) {
    if (value !== "none" && !list.contains(value)) list.add(value);
}
function startSampler() {
    seenWins.clear();
    seenUnreg.clear();
    var on = [true];
    var th = new Thread(function () {
        while (on[0]) {
            try {
                sampleInto(seenWins, winsStr());
                sampleInto(seenUnreg, unregStr());
            } catch (e) {}
            try { Thread.sleep(2); } catch (e) { return; }
        }
    }, "wincensus-sampler");
    th.setDaemon(true);
    th.start();
    return on;
}
function sampled(list) {
    return list.isEmpty() ? "-" : String(list.toString());
}

function runBounded(label) {
    var err = [null];
    var latch = new CountDownLatch(1);
    var th = new Thread(function () {
        try { IJ.run(label, OPTIONS); } catch (e) { err[0] = trace(e); }
        latch.countDown();
    }, "wincensus-run");
    th.setDaemon(true);
    var t0 = System.currentTimeMillis();
    th.start();
    var ok = false;
    try { ok = latch.await(CMD_TIMEOUT_MS, TimeUnit.MILLISECONDS); } catch (e) {}
    return { ms: System.currentTimeMillis() - t0,
             outcome: !ok ? "TIMED OUT" : (err[0] === null ? "OK" : "THREW"),
             err: err[0] };
}

// The candidate reset. Bounded on a daemon for the reason `closeBounded` is: `Window.dispose()`
// off the EDT is itself an `invokeAndWait`, and this runs outside the per-command timeout.
function disposeUnregistered() {
    if (ARM !== "reset") return "-";
    var ws = AwtWindow.getWindows();
    var ij = null;
    try { ij = IJ.getInstance(); } catch (e) {}
    var done = [];
    for (var i = 0; i < ws.length; i++) {
        var win = ws[i];
        if (win === ij) continue;
        if (win instanceof Dialog) continue;
        var showing = false;
        try { showing = win.isShowing(); } catch (e) { continue; }
        if (!showing) continue;
        if (knownToManager(win)) continue;
        var desc = describe(win);
        var latch = new CountDownLatch(1);
        var how = ["ok"];
        var target = win;
        var th = new Thread(function () {
            try { target.dispose(); } catch (e) { how[0] = "threw:" + trace(e); }
            latch.countDown();
        }, "wincensus-close");
        th.setDaemon(true);
        th.start();
        var ok = false;
        try { ok = latch.await(CLOSE_MS, TimeUnit.MILLISECONDS); } catch (e) {}
        done.push(desc + "=" + (ok ? how[0] : "STALLED"));
        drainEdt();
    }
    settle();
    return done.length === 0 ? "none" : done.join("|");
}

// ---------------------------------------------------------------- the walk
try {
    env("fiji.version", String(IJ.getVersion()));
    env("java.version", String(System.getProperty("java.version")));
    env("arm", ARM + (ARM === "order"
        ? " -- nothing is closed, so this is what the reference would have recorded"
        : " -- every showing unregistered window is disposed before each pass"));
    env("options string", path(OPTIONS));
    // Not spelled with its directory, and that is not cosmetic: `session_witness.py`'s
    // `safe_to_run` refuses to sweep any instrument whose LIVE lines still name the
    // committed directory, and it cannot tell a path from a sentence. Naming the table
    // alone keeps this instrument sweepable, which is what makes its session need a
    // measurement rather than a coverage gap.
    env("row order", "the `order` column is each label's index in "
        + "command-effects.tsv, and the labels are driven in it");

    // The at-rest census, three samples, before anything is shown. A term about to become a
    // column of a 424-row reference owes a reading of its own noise floor.
    for (var s = 1; s <= 3; s++) {
        var c0 = counts();
        env("at rest, sample " + s, "unreg=" + unregStr() + "  wins=" + winsStr()
            + "  allwin=" + c0[0] + " showing=" + c0[1] + "  " + focusStr());
        try { Thread.sleep(600); } catch (e) {}
    }

    // A specimen, because `Show All` needs an image window to raise and `Main Window [enter]`
    // needs something in front of the main window for the raise to be observable at all. The
    // precondition ends with `toFront()` on the image, which is `command_effects.js`'s.
    var imp = new ImagePlus("s.tif", new ByteProcessor(64, 64));
    imp.show();
    settle();
    try { imp.getWindow().toFront(); } catch (e) {}
    settle();
    env("specimen", "64x64 8-bit, shown and raised; nimg="
        + WindowManager.getImageCount() + "  " + focusStr());

    // A control: a pass that runs nothing at all. Anything it moves is this instrument's own
    // footprint rather than a row's -- measuring.md, sample a change with a control.
    var cc = counts();
    var cb = unregStr();
    var winsC = winsStr();
    var focusC = focusStr();
    var disposedC = disposeUnregistered();
    settle();
    var ca = unregStr();
    writeRow([ARM, "-", "<no command>", "-", "-", "1", "CONTROL", "0", cb, ca,
              cb === ca ? "-" : "unreg=" + cb + ">" + ca, winsC, winsStr(),
              String(WindowManager.getWindowCount()), String(cc[0]), String(cc[1]),
              focusC, focusStr(), "-", "-", "-", disposedC,
              "the precondition and nothing else; anything here is this instrument's footprint"]);

    for (var r = 0; r < ROWS.length; r++) {
        var order = ROWS[r][0], label = ROWS[r][1], klass = ROWS[r][2];
        var arg = ROWS[r][3], note = ROWS[r][4];
        // Twice, in one JVM, on purpose: a first-invocation-only effect is exactly what this
        // family of rows has -- three of them open the SAME editor -- and pass 2 is the only
        // place it shows. #185 removed this confound from the reference by giving each specimen
        // its own launch; here the confound is the measurement.
        for (var pass = 1; pass <= 2; pass++) {
            var disposed = disposeUnregistered();
            var before = unregStr();
            var winsBefore = winsStr();
            // The refuted half, before and after, in the committed table rather than in a
            // log: `Main Window [enter]` and `Show All` are here to be REFUTED, and a
            // refusal that a reader cannot check is a claim.
            var focusBefore = focusStr();
            var sampling = startSampler();
            var res = runBounded(label);
            settle();
            sampling[0] = false;
            var after = unregStr();
            var cnt = counts();
            var dlg = dialogs.isEmpty() ? "-" : String(dialogs.toString());
            dialogs.clear();
            var moved = before === after ? "-" : "unreg=" + before + ">" + after;
            var winsNote = winsBefore === winsStr() ? note
                : note + "; wins moved: " + winsBefore + ">" + winsStr();
            writeRow([ARM, String(order), label, klass, arg, String(pass), res.outcome,
                      String(res.ms), before, after, moved, winsBefore, winsStr(),
                      String(WindowManager.getWindowCount()), String(cnt[0]), String(cnt[1]),
                      focusBefore, focusStr(), sampled(seenWins), sampled(seenUnreg),
                      dlg, disposed,
                      res.err === null ? winsNote : winsNote + "; threw: " + res.err]);
            say(ARM + " " + order + " " + label + " p" + pass + " " + res.outcome + " "
                + res.ms + " ms  " + moved);
        }
    }

    var cend = counts();
    env("array length at the end", cend[0] + " entries, " + cend[1] + " of them showing -- "
        + "`java.awt.Window.getWindows()` never forgets a disposed window, which is why the "
        + "term filters on isShowing() rather than carrying isVisible as a field");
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
