// What every one of Fiji's ij1-backed menu rows actually changes, against two
// specimens chosen to disagree. The effect reference of ADR 0014.
//
// Run inside Fiji (docs/agents/measuring.md technique 1), through the launcher that holds the
// `fiji-session` lock -- two of these on one output file produce a table that looks complete
// (#61), and the lock is what makes the second one refuse instead:
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/command_effects.js
//
// Sibling of `command_inventory.js`, which it extends: the inventory says what the
// rows *are*, this says what they *do*. Every row runs against an 8-bit odd-count
// square stack and a 16-bit even-count non-square one, and an observable identical
// on both is **invariant** — its evidence is this file. One that differs is
// specimen-dependent and owes a purpose-built reference. That is the whole decision
// of ADR 0014, and this script is the instrument.
//
// TWO OF THE TICKET'S PREMISES WERE WRONG, AND BOTH MOVE A NUMBER
// ---------------------------------------------------------------
// **422 labels, not 436 rows.** `Menus.getCommands()` is keyed by *label*, and
// `Executer.runCommand` looks the label up in it — so two menu paths sharing a label
// are one command, and running it twice measures the same thing twice. 14 labels sit
// at two paths: 12 of them are the image right-click menu repeating a `Plugins`,
// `Image` or `Edit` row, and `Plugin`/`Plugin Filter`/`Plugin Frame`/`Plugin Tool`
// appear in both `Plugins > New` and `Help > Examples > Java`. The `paths` column
// carries every path a label was found at, so nothing is lost.
//
// **`Help > Update ImageJ...` is a second irreducible row.** Under macro options
// `ImageJ_Updater.showDialog` is not shown, `wasCanceled()` is false and
// `getNextChoice()` returns `versions[0]` — so the row downloads a jar,
// **`Prefs.savePreferences()`** (ImageJ_Updater.java:78), **overwrites the running
// `ij-1.54p.jar` in the team's Fiji** (`saveJar`, :80) and then `System.exit(0)`
// (:87). That is three of this repo's standing disciplines in one click: the
// byte-for-byte preferences check every reference here rests on, the fidelity target
// itself, and the run. It keeps its jar's *filename* while changing its contents,
// which is the kind of damage nothing downstream would notice. Excluded beside
// `Quit`, so **420 rows run**. `Refresh Menus` is the same class at `arg=menus` and
// takes the `updateMenus()` early return, so it stays.
//
// A corollary that looked like a guarantee and was not, which is worth keeping as a
// worked example of a reading that measurement overturned.
// `Prefs.savePreferences()` has exactly **two** call sites in the whole v1.54p tree —
// `ImageJ.quit()` (`:864`) and `ImageJ_Updater` (`:78`) — so with `Quit` and
// `Update ImageJ...` excluded and the exit through `Runtime.getRuntime().halt(0)`, a
// rewrite of `IJ_Prefs.txt` looked unreachable. **`Edit > Options > Reset... ` breaks
// it**, not by writing the file but by *arming* a flag that any other exit path fires;
// see `excluded()`. `halt(0)` protects the path this script controls and no other. So
// the backup-and-verify around every launch is the assertion, not the precaution — it
// is what caught this.
//
// THE DOOR: `IJ.run(label, options)`, AND WHY IT IS SAFE HERE
// -----------------------------------------------------------
// `IJ.run` is the macro layer's own entry point, and the macro layer is the thing
// that legitimately suppresses dialogs: it sets `Macro.setOptions` for the calling
// thread, renames the thread `Run$_*` (which is what `Macro.getOptions()` tests,
// Macro.java:89), sets `macroRunning` — which is what stops `ImageWindow.close()`
// prompting to save (ImageWindow.java:426) — and then runs `Executer` on *this*
// thread rather than a new one (IJ.java:325-326). So the command is joinable and can
// be timed out.
//
// Its one hazard is `convert()` (IJ.java:343), a 53-entry rename table that would
// silently redirect a row to a different command. **It rewrites none of the 422**:
// every key is an old name and 52 of the 53 targets are current menu labels. So one
// door serves every row, with no per-row branching and no reflection.
//
// FOUR HAZARDS, EACH ANSWERED
// ---------------------------
// **Dialogs.** Macro options are necessary and not sufficient. `GenericDialog.show`
// does `dispose()` under them and every `getNext*` reads the options string
// (GenericDialog.java:1509-1512), so ~200 dialogs never appear. But
// `OpenDialog(title, defaultDir, defaultName)` checks only a *title*-keyed option and
// has **no `path=` fallback** (OpenDialog.java:64-77), `DirectoryChooser` the same,
// and `YesNoCancelDialog` has no macro escape at all — `Analyzer`, `TextWindow`,
// `RoiManager`, `ThresholdAdjuster`, `Histogram` and `NextImageOpener` all reach one.
// So an always-on daemon **dismisser** polls `java.awt.Window.getWindows()`, records
// each showing `Dialog` and cancels it through its own Cancel button, per
// measuring.md's modal-dialog recipe: `dispose()` alone leaves the command believing
// it was OK'd. It runs for the whole launch, not just during a command, because the
// *precondition reset* closes a Results window and that alone prompts.
//
// This turns a hang into a measurement, which is a better outcome than ADR 0014
// expected: a row whose only effect is a message dialog now records
// `dlg=MessageDialog"About ImageJ"` instead of timing out.
//
// **A hang looks exactly like a slow run.** Per-command timeout, flush per row, and
// **resume**: a launch reads back the rows already in the TSV and skips them, so a
// watchdog halt costs one row rather than the run. That is what makes the 600 s
// daemon watchdog survivable.
//
// **Sequencing.** The precondition is re-established from scratch before every row,
// including wiping and rewriting the working directory, so `Close All`, `Revert` and
// `Save` disturb nothing but themselves.
//
// **Redaction.** This runs commands that touch the filesystem, so titles, the Log,
// image properties, `FileInfo`, preference values and dialog messages can all carry
// paths. Redaction is in the generator, per column: the working directory becomes
// `<tmp>`, the repo `<repo>`, the Fiji install `<fiji>` and the user's home `<home>` —
// and **naming the root is not enough**, which the first sweep of the output proved
// twice. See `path()`.
//
// THE OBSERVABLE, THE EFFECT, AND WHY THEY ARE NOT THE SAME COLUMN
// -----------------------------------------------------------------
// A first pass over twelve rows classified **every one of them** specimen-dependent,
// including `Edit > Undo` and `File > Open...`, which cannot be. Three of the causes
// were the instrument and one was a real distinction the ticket had not drawn.
//
// **A before-value belongs to the precondition, not to the effect.** `Open...` changes
// the front image from the specimen to `o.tif`, so every front-image field reads
// `64>8` on one pass and `96>8` on the other — the *after* values agree exactly and
// only the *before* values differ, because the precondition differs by construction.
// Comparing full diffs therefore reports "specimen-dependent" for every row that
// touches the front image at all, which is nearly all of them, and the tier
// discriminates nothing. So there are two columns per pass and they have different
// jobs: **`obs`** is the observable, the readable diff `field=before>after`, and it is
// what PyFiji is asserted against; **`after`** is the observable's *after-side* alone,
// `field=after`, and it is what the tier compares. `Edit > Selection > Select None` then
// reads `img.roi=none` on both and is invariant, while `Edit > Invert` reads two
// different pixel digests and is not.
//
// The column is `after`, not `eff`: in CONTEXT.md's glossary an **effect** is
// *everything* a command changes and an **observable** is the part of it this reference
// can see, so a column called `eff` would name the broadest thing in the vocabulary
// while holding the narrowest projection of it.
//
// **`.recent.command*` is the harness watching itself.** Fiji installs a
// `CommandListener` that writes the command just run into the preferences, so every
// single row shows a `prefs` diff whose *value* is the previous row's label — that is,
// a function of run order, and different between the two passes by definition. Those
// keys are dropped from the preferences dump and counted in the env table. Nothing else
// is dropped: the 12 rows that write a real preference still show it, named.
//
// **A window's location is preference-mediated, and resetting the class's statics does
// not fix it.** `ImageWindow` cascades from `xbase`/`count`/`xloc`/`yloc`
// (ImageWindow.java:41-45, :212), so the four statics are reset by reflection before
// every row. That was not enough, and measuring is what said so: the same command still
// landed its output 24,32 px further on every pass. The base is not a static —
// `setLocationAndSize` reads `Prefs.getLocation("image.loc")` (:164) and
// `ImageWindow.close()` **writes it back** (:458), so the position of the last window to
// close becomes the origin of the next one, through the preferences. A four-pass probe
// showed `xbase` tracking it exactly: 1552 → 1576 → 1600 → 1624.
//
// So `image.loc` is pinned to a fixed point before every row. The point is not invented:
// one calibration window is opened with the key *removed*, which sends
// `setLocationAndSize` down its `loc==null` branch to derive a base from the ImageJ
// frame, and whatever ij1 puts there is frozen and reused. That is what lets
// `Window > Cascade` show up as an effect rather than drown in drift.
//
// TWO CONTROLS, ANSWERING DIFFERENT QUESTIONS
// --------------------------------------------
// `<no command>` runs the precondition and nothing else: whatever it moves is drift in
// the reset, and every other row's observable is contaminated by exactly that much.
// `<unrecognised command>` sends a label no command table has through the whole harness
// — the `Run$_` thread, the options string, `macroRunning`, `Executer`'s dispatch chain
// and its error path — so what *it* records is the harness's own footprint, made
// visible instead of assumed absent. measuring.md: sample a change with a control, or
// the reading says nothing.
//
// ONE DESIGN CHOICE THAT REMOVES A WHOLE CLASS OF FALSE DIVERGENCE
// ----------------------------------------------------------------
// Both specimens are opened from a file named `s.tif` in the *same* directory, one
// pass after the other. If they were `a.tif` and `b.tif`, every observable carrying a
// title — a new window's name, a Log line, a dialog message — would differ between
// the passes for a naming reason, and `Image > Duplicate...` would read as
// specimen-dependent because its output is called `a-1.tif` on one pass and `b-1.tif`
// on the other. Identical names and one redacted directory make the two passes
// differ in exactly what the specimens differ in.
//
// PATHS, AND WHAT IS NOT REDACTED
// -------------------------------
// Labels are never redacted: `Start Animation [\]` contains a backslash and
// normalising slashes across every column would corrupt it into `[/]`. Nothing is
// trimmed either — ij1 disambiguates duplicate labels with a *trailing space*.

var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var JString = Java.type("java.lang.String");
var Integer = Java.type("java.lang.Integer");
var File = Java.type("java.io.File");
var FileInputStream = Java.type("java.io.FileInputStream");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var BufferedReader = Java.type("java.io.BufferedReader");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteArray = Java.type("byte[]");
var CowList = Java.type("java.util.concurrent.CopyOnWriteArrayList");
var AwtMenu = Java.type("java.awt.Menu");
var Dialog = Java.type("java.awt.Dialog");
var Container = Java.type("java.awt.Container");
var AwtWindow = Java.type("java.awt.Window");
var AwtButton = Java.type("java.awt.Button");
var FileDialog = Java.type("java.awt.FileDialog");
var EventQueue = Java.type("java.awt.EventQueue");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var Color = Java.type("java.awt.Color");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");

var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var Prefs = Java.type("ij.Prefs");
var Undo = Java.type("ij.Undo");
var WindowManager = Java.type("ij.WindowManager");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var Macro = Java.type("ij.Macro");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Roi = Java.type("ij.gui.Roi");
var Overlay = Java.type("ij.gui.Overlay");
var Toolbar = Java.type("ij.gui.Toolbar");
var PlugInFrame = Java.type("ij.plugin.frame.PlugInFrame");
var TextWindow = Java.type("ij.text.TextWindow");
var ResultsTable = Java.type("ij.measure.ResultsTable");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var FileSaver = Java.type("ij.io.FileSaver");

// ---------------------------------------------------------------- configuration
var REPO = "F:/PyFiji";

// THE OUTPUT DIRECTORY IS PER RUN, AND THAT IS #61's FIX RATHER THAN A TIDINESS CHANGE.
// `OUT` used to be the constant `REPO + "/build/cef"`, so two runs shared one TSV, one working
// directory and one pristine copy -- and #61 measured what that costs: both truncate at start,
// both append, and the committed file ends up with the new header above the *previous* run's
// rows. Every row agreed with itself.
//
// `PYFIJI_RUN_DIR` comes from `tools/fiji_locks.py --launch`, which also holds the `fiji-session`
// lock. Two defences, deliberately, because they fail differently: the lock makes a second run
// **refuse**, and the per-run directory makes a second run that somehow started **harmless**.
// A `-D` cannot carry this path (the launcher swallowed one whose value was absolute, see
// `prefs_reference.js`); the environment goes through untouched.
//
// The fallback is the old constant, so a hand-run still works -- and it is the only path two runs
// can collide on, which is why the launcher is now what every docstring here names.
var RUN_DIR = System.getenv("PYFIJI_RUN_DIR");
var OUT = (RUN_DIR !== null && String(RUN_DIR).length > 0)
        ? String(RUN_DIR) + "/cef"      // per run: build/runs/fiji-session-<pid>/cef
        : REPO + "/build/cef";          // deliberately dull: see OPTIONS below
var W = OUT + "/w";                     // the working directory, redacted to <tmp>
var PRIS = OUT + "/pristine";           // written once, never touched by a command
var TSV = OUT + "/command-effects.tsv";
var ONLY = OUT + "/only.txt";           // optional: one label per line, a smoke subset

var WATCHDOG_MS = 3300000;              // 55 min; a halt here is survivable, see resume
var CMD_TIMEOUT_MS = 300000;            // 5 min per command: `Cache Sample Images ` downloads
                                       // all 36 samples, so a generous ceiling is cheaper
                                       // than a halt-and-resume on a row that is merely slow
var SETTLE_MS = 60;                     // after a command, before the snapshot

// The one options string every row gets. It must be non-empty, or `Macro.setOptions`
// removes the thread's entry and `getOptions()` returns null — which is the whole
// dialog suppression. `path=` is what `OpenDialog`'s two-argument constructor and
// `SaveDialog.isMacro()` fall back to (OpenDialog.java:38, SaveDialog.java:63).
//
// The value is chosen, not convenient. measuring.md: "A bare substring test in an
// options parser will fire on your filter" — `FolderOpener.setOptions` computes
// `openAsVirtualStack` from `options.contains("virtual") || options.contains("use")`
// over the *whole* string. There are **123** such sniffed tokens across ij1, and they
// include `"z"`, `"1"`, `"no"`, `"row"`, `"open"` and `"save"`, so most paths trip
// something. `F:/PyFiji/build/cef/w/o.tif` trips **none of the 123**. Do not make
// this directory more readable without re-running that check.
//
// AND IT IS A FORK, NOT ONLY A SUPPRESSION (#144)
// ----------------------------------------------
// Non-empty options is what makes `Macro.getOptions()` answer, and a **click** gets null there
// (`Executer.java:47` names its thread after the command; `Macro.java:86-95` gates on that name).
// So every cell in `command-effects.tsv` is evidence about **one arm**, and `docs/wayfinder/
// macro-fork.tsv` says which arm per row: **174 of the 424 rows record one arm of two.**
//
// The arm is a real click's, which is why this door is still the right one. Six of
// `GenericDialog`'s seven readers pass the widget's own text as `Macro.getValue`'s default, so an
// absent key *is* a click on OK. Two things it is not free for, and both are named here rather
// than only in the findings doc, because this is the line a reader arrives at:
//
//   * `getNextBoolean` (`GenericDialog.java:1340-1354`) reads `cb.getState()` and **discards it**,
//     answering `isMatch(options, key+" ")`. `isMatch` skips a position preceded by `=`, so no key
//     of this string can match: **every checkbox of every dialog in this run read false.**
//   * `IJ.setupDialog` (`IJ.java:1268-1285`) returns `flags` without `DOES_STACKS`, so all 78 rows
//     that reach it were measured processing **one plane of a stack**. That is the "No" answer
//     exactly — the same `return flags` a user clicking No reaches — and adding `stack` to this
//     string is the "Yes" answer, because ij1 records a Yes as `Recorder.recordOption("stack")`.
//
// Anything measuring the other arms re-drives a **named row list** and appends; it does not re-run
// these 424. That is #155.
var OPTIONS = "path=" + W + "/o.tif";

// Keyed on class and argument rather than on label, because the labels are generic:
// `Image`, `Plugins`, `Macros`, `LUTs`, `ImageJ`, `temp`, `Home` and `Help` would all
// be ambiguous, and a NO INSTRUMENT set matched by label is a set that silently
// grows. `SimpleCommands`' seven `showdir*` rows spawn a Windows file browser and
// `BrowserLauncher`'s five spawn a browser: the effect is outside what this can see,
// and returning "nothing moved" with a full precondition is indistinguishable from a
// row that genuinely does nothing. Their observable is still recorded — the outcome
// names the gap, it does not remove the row.
function noInstrument(klass, arg) {
    if (klass === "ij.plugin.BrowserLauncher") return true;
    if (klass === "ij.plugin.SimpleCommands" && arg.indexOf("showdir") === 0) return true;
    return false;
}

// Four rows are irreducible. Two were found by reading and two by running.
//
// `Quit` ends the JVM. `Update ImageJ...` is `ImageJ_Updater` at the empty argument
// (`Refresh Menus` is the same class at `arg=menus` and is not excluded).
//
// **`Print...` is excluded on a fidelity argument, not only a safety one.**
// `Printer.print()` reads `if (IJ.macroRunning() || pj.printDialog())`
// (Printer.java:73) — so the very door that suppresses dialogs *removes the
// confirmation a click gets*, and `pj.print()` then submits a job to whatever printer
// is configured. Measuring it would measure something no user of the menu can
// experience, on shared hardware. Observed: it did not return, because the native
// "Save Print Output As" dialog a print-to-PDF driver puts up is not a
// `java.awt.Window` and so is invisible to the dismisser — the one modal surface in
// the tree that this instrument cannot reach.
function excluded(klass, arg) {
    if (klass === "ij.plugin.Commands" && arg === "quit")
        return "ends the JVM";
    if (klass === "ij.plugin.ImageJ_Updater" && arg === "")
        return "rewrites IJ_Prefs.txt, overwrites the running ij-1.54p.jar, then System.exit(0)";
    // Found by running it, and it contradicts what this file said before. The header
    // used to argue `Reset...` was harmless because `Prefs.resetPreferences()` only sets
    // a flag consumed *inside* `savePreferences()`, which `halt(0)` bypasses. That is
    // true and it is not enough: the flag survives, and **any other exit path detonates
    // it**. `ImageJ.windowClosing` calls `quit()` (`:665-669`) and `quit()` calls
    // `savePreferences()` (`:864`), which with the flag set does `f.delete()`
    // (Prefs.java:527-531). A later row killed the JVM through that path and
    // `~/.imagej/IJ_Prefs.txt` was gone — the file every reference in this repo rests on.
    //
    // Its recorded observable was `-`. **Nothing moved.** That is ADR 0014's fifteenth
    // caution in its purest form: an effect with no observable reads as a no-op, and
    // this one arms the destruction of the measurement's own foundation. It is the best
    // argument in the run for why `NO INSTRUMENT` has to be a published outcome, and for
    // why the backup-and-verify is the assertion rather than the precaution.
    if (klass === "ij.plugin.Options" && arg === "reset")
        return "sets Prefs.resetPreferences(), and any exit path other than halt(0) then " +
               "deletes ~/.imagej/IJ_Prefs.txt; its observable is empty, so it reads as a no-op";
    if (klass === "ij.plugin.filter.Printer" && arg === "print")
        return "IJ.macroRunning() bypasses the print dialog (Printer.java:73), so this " +
               "door submits a job a click would let you cancel; and its native save " +
               "dialog is not a java.awt.Window, so the dismisser cannot see it";
    return null;
}

new File(OUT).mkdirs();
new File(W).mkdirs();
new File(PRIS).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/command-effects-log.txt", true), "UTF-8");
var step = 0;
var stepLabel = "(startup)";
function say(msg) {
    step++;
    logw.write("[" + step + "] " + msg + "\n");
    logw.flush();           // a throw after this must not lose the line
    print("[" + step + "] " + msg);
}
function excMsg(e) {
    try {
        if (e !== null && e.getClass !== undefined)
            return String(e.getClass().getName()) + ": " + e.getMessage();
    } catch (ignored) {}
    return String(e);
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
        logw.write("WATCHDOG: overran " + WATCHDOG_MS + " ms at step " + step +
                   ", row " + stepLabel + "\n");
        logw.flush();
    } catch (e) {}
    Runtime.getRuntime().halt(3);
});
watchdog.setDaemon(true);
watchdog.start();

// ---------------------------------------------------------------- redaction
var FIJI_DIR = "";
var HOME = "";
try { FIJI_DIR = String(IJ.getDirectory("imagej")).replace(/\\/g, "/").replace(/\/$/, ""); } catch (e) {}
try { HOME = String(System.getProperty("user.home")).replace(/\\/g, "/"); } catch (e) {}

// Longest first: `W` is inside `OUT` is inside `REPO`. `split().join()` rather than a
// regex, so a directory name holding a regex metacharacter cannot silently fail to
// redact. Applied only to columns that can hold a path, never to a label.
//
// NAMING THE ROOT IS NOT ENOUGH, AND THE FIRST SWEEP PROVED IT
// -----------------------------------------------------------
// Prefix substitution alone let a project name and a compound name through, twice:
//
//   File ▸ Import ▸ AVI...      the Log carried `java.io.FileNotFoundException:` and
//                               `OpenDialog`'s remembered directory, which is the last
//                               file this person opened
//   File ▸ Save As ▸ Image Sequence...   the same directory, this time inside a
//                               *preference value* the command wrote
//
// Both read `<home>/<a user folder>/<project> <dose> <compound> - vid1...`: the root was
// named and the leaf still said everything. And no punctuation terminator is safe,
// because those names contain `(`, `)`, `[` and spaces. So **the home subpath is
// collapsed to the end of its line**, and any path still absolute after the known roots
// have been named — a company drive, a UNC share — becomes `<elsewhere>` the same way.
// Losing the tail of a stack trace is the right direction to fail in.
//
// A URL is deliberately left alone: `http://imagej.net/images/blobs.gif` is what
// `URLOpener` fetches and is the row's whole behaviour. That is why the drive-letter
// pattern requires a *single* letter not preceded by another one — in `http:/` the
// candidate `p` is preceded by `t` — and why the UNC pattern refuses a `//` preceded
// by a colon.
var collapsed = 0;

function path(s) {
    var t = String(s).replace(/\\/g, "/");
    t = t.split(W).join("<tmp>");
    t = t.split(PRIS).join("<pristine>");
    t = t.split(OUT).join("<tmp>");
    t = t.split(REPO).join("<repo>");
    if (FIJI_DIR.length > 3) t = t.split(FIJI_DIR).join("<fiji>");
    if (HOME.length > 3) t = t.split(HOME).join("<home>");
    var before = t;
    t = t.replace(/<home>\/[^\r\n]*/g, "<home>/...");
    t = t.replace(/(^|[^A-Za-z0-9])([A-Za-z]:\/)[^\r\n]*/g, "$1<elsewhere>");
    t = t.replace(/(^|[^A-Za-z0-9:])\/\/[A-Za-z0-9][^\r\n]*/g, "$1<elsewhere>");
    if (t !== before) collapsed++;
    return t;
}

// ---------------------------------------------------------------- digests
var MD = MessageDigest.getInstance("SHA-256");
function hex8(bytes) {
    var s = "";
    for (var i = 0; i < 4; i++) {
        var v = bytes[i] & 255;
        s += (v < 16 ? "0" : "") + Integer.toHexString(v);
    }
    return s;
}
function dstr(s) {
    MD.reset();
    MD.update(new JString(String(s)).getBytes("UTF-8"));
    return hex8(MD.digest());
}
// A Java primitive array to bytes. Nashorn has no way to hash a `short[]` directly,
// and `String(px)` on a 6 000-element array is both enormous and lossy for float.
function bytesOf(px) {
    var cn = String(px.getClass().getName());
    if (cn === "[B") return px;
    var n = px.length;
    var bb;
    if (cn === "[S") { bb = ByteBuffer.allocate(n * 2); bb.asShortBuffer().put(px); return bb.array(); }
    if (cn === "[I") { bb = ByteBuffer.allocate(n * 4); bb.asIntBuffer().put(px); return bb.array(); }
    if (cn === "[F") { bb = ByteBuffer.allocate(n * 4); bb.asFloatBuffer().put(px); return bb.array(); }
    return new JString("" + px).getBytes("UTF-8");
}
function dfile(f) {
    try {
        MD.reset();
        var in_ = new FileInputStream(f);
        var buf = new ByteArray(8192);
        var n = in_.read(buf);
        while (n > 0) { MD.update(buf, 0, n); n = in_.read(buf); }
        in_.close();
        return hex8(MD.digest());
    } catch (e) { return "ERR"; }
}

// ---------------------------------------------------------------- writers
// Every C0 control and DEL, not just tab/CR/LF — because two rows read a *binary* file
// as text and echoed it. `File ▸ Import ▸ Results... ` and
// `File ▸ Import ▸ Stack From List...` are handed the `path=` option like everything
// else, and it points at a TIFF, so `MM\0*` and the rest of the header arrived in a
// ResultsTable heading and a Log line — including a **vertical tab**, which
// `[\t\r\n]` does not catch and which Python's `str.splitlines()` *does* treat as a
// line break. Eight of them turned 168 rows into 176 for one reader and not another,
// which is the quiet kind of corruption: every line still had 17 columns.
//
// Not `.trim()` and nothing else: ij1 disambiguates duplicate labels with a *trailing
// space* (`Text Image... ` in Import against `Text Image...` in Save As), so trimming
// would silently merge nine distinct commands. The `paths` column names each one.
function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++)
        out.push(String(cols[i]).replace(/[\x00-\x1F\x7F]+/g, " "));
    return out.join("\t");
}
var HEADER = ["label", "paths", "klass", "arg", "outcome", "tier",
              "pre_a", "outcome_a", "ms_a", "after_a", "obs_a",
              "pre_b", "outcome_b", "ms_b", "after_b", "obs_b", "note"];

var envRows = [];
function env(what, value) { envRows.push(tsv([what, value])); }

// ---------------------------------------------------------------- resume
// A row is appended the moment both passes are done, so a halt loses at most the row
// it was on. Reading the file back is what makes a watchdog halt survivable, and it
// doubles as the mechanism for a smoke subset.
var done = {};
var doneCount = 0;
(function () {
    var f = new File(TSV);
    if (!f.exists()) return;
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(f), "UTF-8"));
    var line = br.readLine();                      // header
    line = br.readLine();
    while (line !== null) {
        var s = String(line);
        if (s.length > 0) {
            var tab = s.indexOf("\t");
            done[tab < 0 ? s : s.substring(0, tab)] = true;
            doneCount++;
        }
        line = br.readLine();
    }
    br.close();
})();
say("resuming: " + doneCount + " row(s) already recorded");

var only = null;
(function () {
    var f = new File(ONLY);
    if (!f.exists()) return;
    only = {};
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(f), "UTF-8"));
    var line = br.readLine();
    while (line !== null) {
        if (String(line).length > 0) only[String(line)] = true;
        line = br.readLine();
    }
    br.close();
    say("only.txt present: restricting the sweep");
})();

var tsvw = new OutputStreamWriter(new FileOutputStream(TSV, true), "UTF-8");
if (doneCount === 0) { tsvw.write(tsv(HEADER) + "\n"); tsvw.flush(); }
function writeRow(cols) { tsvw.write(tsv(cols) + "\n"); tsvw.flush(); }

// ---------------------------------------------------------------- the dismisser
// measuring.md's modal-dialog recipe, run as a daemon for the whole launch: poll for
// a showing `Dialog`, record it, then cancel it through its own button so ij1's
// `actionPerformed` runs. Cancel before No before OK before Yes, because a cancel
// does the least — `Plugins > Utilities > Reset...`'s dialog is the reason that order
// is not arbitrary.
// A CopyOnWriteArrayList, not a JS array: the dismisser thread writes it while the
// main thread reads and clears it, and a JS array is not thread-safe.
var dialogs = new CowList();
var watchOn = true;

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

function describe(w) {
    var cls = String(w.getClass().getSimpleName());
    var title = "";
    try { title = path(String(w.getTitle())); } catch (e) {}
    return cls + "[" + title + "]";
}

function sweepDialogs() {
    var ws = AwtWindow.getWindows();
    for (var i = 0; i < ws.length; i++) {
        var w = ws[i];
        var showing = false;
        try { showing = w.isShowing(); } catch (e) {}
        if (!showing) continue;
        if (!(w instanceof Dialog)) continue;
        var desc = describe(w);
        if (!dialogs.contains(desc)) dialogs.add(desc);
        // A native FileDialog has no reachable button; hiding it makes getFile()
        // null, which every ij1 caller treats as a cancel.
        if (w instanceof FileDialog) {
            try { w.setVisible(false); } catch (e) {}
            try { w.dispose(); } catch (e) {}
            continue;
        }
        var b = null;
        for (var j = 0; j < CANCEL_ORDER.length && b === null; j++)
            b = findButton(w, CANCEL_ORDER[j]);
        if (b !== null) click(b);
        else {
            try { w.setVisible(false); } catch (e) {}
            try { w.dispose(); } catch (e) {}
        }
    }
}

// ---------------------------------------------------------------- the quit guard
// Two launches ended mid-sweep with no exception, no final log line and no env table —
// once at row 167 and once at row 130, so not a row — and each time
// `~/.imagej/IJ_Prefs.txt` had been rewritten (or, while `Reset... ` was still in the
// sweep, deleted). Only `ImageJ.quit()` does that (`:864`), and its reachable caller is
// `ImageJ.windowClosing` (`:665-669`), which ij1 registers on itself at
// `ImageJ.java:191`.
//
// So the listener is **removed**. This reference must not be able to quit ImageJ, because
// quitting rewrites the preferences file that every measurement in this repo is verified
// against — and a sweep that closes the application it is measuring has failed whatever
// else it recorded. A listener of our own goes on in its place, so the *next* attempt is
// logged with the stack of whoever made it rather than vanishing again.
function guardAgainstQuit() {
    var ij = IJ.getInstance();
    if (ij === null) return "no ImageJ instance";
    var removed = 0;
    var ls = ij.getWindowListeners();
    for (var i = 0; i < ls.length; i++) {
        // ij1's own: `ImageJ implements WindowListener` and `addWindowListener(this)`.
        if (ls[i] === ij) { ij.removeWindowListener(ls[i]); removed++; }
    }
    ij.addWindowListener(new (Java.type("java.awt.event.WindowAdapter"))({
        windowClosing: function (e) {
            var t = new java.lang.Throwable("a close was attempted on the ImageJ window");
            say("QUIT ATTEMPT REFUSED at row " + stepLabel + ": " + trace(t));
        }
    }));
    return removed + " ij1 listener(s) removed, one logging listener added";
}

var dismisser = new Thread(function () {
    while (watchOn) {
        try { sweepDialogs(); } catch (e) {}
        try { Thread.sleep(120); } catch (e) { return; }
    }
});
dismisser.setDaemon(true);
dismisser.start();

// ---------------------------------------------------------------- reflection
// measuring.md: reflection reaches ij1's package-private and private statics, and
// these three are the readable end of state no public getter exposes.
function staticField(cls, name) {
    try {
        var f = Java.type(cls).class.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    } catch (e) { return null; }
}
function setStaticInt(cls, name, value) {
    try {
        var f = Java.type(cls).class.getDeclaredField(name);
        f.setAccessible(true);
        f.setInt(null, value);
        return true;
    } catch (e) { return false; }
}
// `xbase = -1` is ij1's own sentinel for "start the cascade over"
// (ImageWindow.java:181), so this is the reset ij1 already has, called deliberately
// rather than waited for. Necessary and NOT sufficient — see WIN_LOC below.
function resetWindowCascade() {
    var ok = setStaticInt("ij.gui.ImageWindow", "xbase", -1);
    ok = setStaticInt("ij.gui.ImageWindow", "count", 0) && ok;
    ok = setStaticInt("ij.gui.ImageWindow", "xloc", 0) && ok;
    ok = setStaticInt("ij.gui.ImageWindow", "yloc", 0) && ok;
    return ok;
}

// PREFERENCES ARE PART OF THE PRECONDITION
// ----------------------------------------
// Found by reading the finished run: **14 of 174 specimen-dependent rows differed only in
// the `prefs` term**, and every one of them read `(+some.key=...)` on pass A and `-` on
// pass B. The reason is one-directional: pass A always runs first, so a key it *creates*
// already exists by the time pass B writes the same value, and a created key is a delta
// while an unchanged one is not. `Edit ▸ Options ▸ Input/Output...`,
// `Plugins ▸ Utilities ▸ Monitor Memory...` and `Image ▸ Adjust ▸ Canvas Size...` are
// three of the fourteen. Nothing about the *specimen* is involved.
//
// So `Prefs.ijPrefs` is snapshotted once and restored before every pass, the same move as
// fixing the ROI and the window cascade. Mutated in place, never replaced:
// `Prefs.props` is `new Properties(ijPrefs)` (Prefs.java:208), so `ijPrefs` is its
// defaults table and swapping the object would sever that link.
//
// The gap this leaves, stated rather than hidden: ij1 caches many preference values in
// **statics** that are read instead of the table — `Prefs.blackBackground`,
// `IJ.debugMode` and their kind. Restoring the table does not restore those, and a row
// that sets one (`Edit ▸ Options ▸ Fresh Start` sets `blackBackground`) still leaks into
// the pass after it. Doing better would mean reflecting over every public static on
// `Prefs`, which is a different measurement.
var PREFS_BASE = null;
var Properties = Java.type("java.util.Properties");

function snapshotPrefs() {
    var p = staticField("ij.Prefs", "ijPrefs");
    if (p === null) return null;
    var copy = new Properties();
    copy.putAll(p);
    return copy;
}
function restorePrefs() {
    if (PREFS_BASE === null) return;
    var p = staticField("ij.Prefs", "ijPrefs");
    if (p === null) return;
    var names = [];
    var e = p.propertyNames();
    while (e.hasMoreElements()) names.push(String(e.nextElement()));
    for (var i = 0; i < names.length; i++)
        if (!PREFS_BASE.containsKey(names[i])) p.remove(names[i]);
    var e2 = PREFS_BASE.propertyNames();
    while (e2.hasMoreElements()) {
        var k = String(e2.nextElement());
        p.setProperty(k, PREFS_BASE.getProperty(k));
    }
}

// The other half: the cascade's *origin* is `Prefs.getLocation(ImageWindow.LOC_KEY)`,
// which every closing window overwrites. Calibrated once from ij1's own arithmetic
// rather than picked, because `Prefs.getLocation` rejects a point on a screen the
// ImageJ window is not on (Prefs.java:658-667) and this desktop has two.
var WIN_LOC = null;
function calibrateWindowLoc() {
    var Point = Java.type("java.awt.Point");
    var ImageWindow = Java.type("ij.gui.ImageWindow");
    Prefs.saveLocation(ImageWindow.LOC_KEY, null);      // -> the loc==null branch
    resetWindowCascade();
    var imp = new ImagePlus("calibrate", new ByteProcessor(64, 64));
    imp.show();
    drainEdt();
    var b = imp.getWindow().getBounds();
    WIN_LOC = new Point(b.x, b.y);
    imp.changes = false;
    imp.close();
    drainEdt();
    Prefs.saveLocation(ImageWindow.LOC_KEY, WIN_LOC);
    return WIN_LOC.x + "," + WIN_LOC.y;
}
function pinWindowLoc() {
    if (WIN_LOC === null) return;
    try { Prefs.saveLocation(Java.type("ij.gui.ImageWindow").LOC_KEY, WIN_LOC); } catch (e) {}
}
function undoSlot() {
    var v = staticField("ij.Undo", "whatToUndo");
    return v === null ? "ERR" : String(v);
}
// Fiji's Recent Commands installs an `Executer.CommandListener` that writes the label
// just run into the preferences, so every row would show a `prefs` diff whose value is
// the *previous* row's label — the harness watching itself, and different between the
// two passes by definition since pass A always runs first. Dropped and counted, never
// silently: a redaction that removes rows reads as a shorter menu.
var PREFS_SKIP = ".recent.command";
var prefsSkipped = 0;

function prefsDump() {
    // `Prefs.ijPrefs` is the Properties object the whole preferences architecture
    // rests on (Prefs.java:207). Dumped rather than digested, so the diff can name
    // *which* key a command wrote — 12 rows write one.
    var out = {};
    var p = staticField("ij.Prefs", "ijPrefs");
    if (p === null) return null;
    try {
        var e = p.propertyNames();
        while (e.hasMoreElements()) {
            var k = String(e.nextElement());
            if (k.indexOf(PREFS_SKIP) === 0) { prefsSkipped++; continue; }
            out[k] = path(String(p.getProperty(k)));
        }
    } catch (ex) {}
    return out;
}

// ---------------------------------------------------------------- the snapshot
// Fixed key order, so the diff string is canonical. Every read is guarded: one bad
// accessor must cost a cell, not the row (measuring.md — a FileWriter that only
// flushes on close() once left a five-minute launch having written 0 bytes).
var KEYS = ["nimg", "titles", "front", "nwin", "wins", "log", "rtn", "rthead", "rt",
            "clip", "fg", "bg", "tool", "undo", "roiman", "prefs", "props", "files",
            "img.w", "img.h", "img.bd", "img.n", "img.dims", "img.slice", "img.pos",
            "img.title", "img.chg", "img.lock", "img.dmin", "img.dmax", "img.lut",
            "img.px", "img.labels", "img.roi", "img.ovl", "img.thr", "img.cal",
            "img.prop", "img.fi", "img.mag", "img.win"];

function g(fn) {
    try {
        var v = fn();
        return v === null || v === undefined ? "none" : String(v);
    } catch (e) {
        return "ERR:" + String(e.getClass ? e.getClass().getSimpleName() : e);
    }
}

function roiStr(roi) {
    if (roi === null) return "none";
    var b = roi.getBounds();
    var s = roi.getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;
    if (roi.getType() !== Roi.RECTANGLE) {
        try {
            var m = roi.getMask();
            if (m !== null) s += ":" + hexOfPixels(m);
        } catch (e) {}
    }
    return s;
}
function hexOfPixels(ip) {
    MD.reset();
    MD.update(bytesOf(ip.getPixels()));
    return hex8(MD.digest());
}
function stackDigest(imp) {
    var st = imp.getStack();
    MD.reset();
    for (var i = 1; i <= st.getSize(); i++)
        MD.update(bytesOf(st.getPixels(i)));
    return hex8(MD.digest());
}
function labelsDigest(imp) {
    var st = imp.getStack();
    var s = "";
    for (var i = 1; i <= st.getSize(); i++)
        s += "|" + st.getSliceLabel(i);
    return dstr(path(s));
}
function lutStr(ip) {
    var cm = ip.getColorModel();
    if (cm === null) return "none";
    if (!(cm instanceof IndexColorModel)) return "direct";
    var icm = cm;
    var n = icm.getMapSize();
    var r = new ByteArray(n), gg = new ByteArray(n), b = new ByteArray(n);
    icm.getReds(r); icm.getGreens(gg); icm.getBlues(b);
    MD.reset(); MD.update(r); MD.update(gg); MD.update(b);
    return n + ":" + hex8(MD.digest());
}
function ovlStr(imp) {
    var ov = imp.getOverlay();
    if (ov === null) return "none";
    var s = "" + ov.size();
    for (var i = 0; i < ov.size(); i++) {
        var b = ov.get(i).getBounds();
        s += ";" + ov.get(i).getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;
    }
    return s;
}
function filesStr() {
    var fs = new File(W).listFiles();
    if (fs === null) return "none";
    var names = [];
    for (var i = 0; i < fs.length; i++) names.push(String(fs[i].getName()));
    names.sort();
    var out = [];
    for (var j = 0; j < names.length; j++) {
        var f = new File(W, names[j]);
        out.push(path(names[j]) + ":" + f.length() + ":" + dfile(f));
    }
    return out.join(";");
}
function titlesStr() {
    var ids = WindowManager.getIDList();
    if (ids === null) return "none";
    var out = [];
    for (var i = 0; i < ids.length; i++) {
        var im = WindowManager.getImage(ids[i]);
        out.push(im === null ? "?" : path(String(im.getTitle())));
    }
    return out.join("|");
}
function winsStr() {
    var t = WindowManager.getNonImageTitles();
    if (t === null || t.length === 0) return "none";
    var out = [];
    for (var i = 0; i < t.length; i++) out.push(path(String(t[i])));
    return out.join("|");
}

function snapshot() {
    var s = {};
    var imp = null;
    try { imp = WindowManager.getCurrentImage(); } catch (e) {}

    s["nimg"] = g(function () { return WindowManager.getImageCount(); });
    s["titles"] = g(titlesStr);
    s["front"] = g(function () { return imp === null ? "none" : path(String(imp.getTitle())); });
    s["nwin"] = g(function () { return WindowManager.getWindowCount(); });
    s["wins"] = g(winsStr);
    // measuring.md: the Log is a column of the reference, not a diagnostic —
    // `FolderOpener` records a skipped file with IJ.log and nothing else. Kept as
    // text rather than a digest, capped, because the text is the finding.
    s["log"] = g(function () {
        var t = IJ.getLog();
        if (t === null) return "none";
        var f = path(String(t)).replace(/[\r\n]+/g, " \\n ");
        return f.length > 240 ? f.substring(0, 240) + "..." : f;
    });
    s["rtn"] = g(function () {
        var rt = Analyzer.getResultsTable();
        return rt === null ? "none" : rt.size();
    });
    s["rthead"] = g(function () {
        var rt = Analyzer.getResultsTable();
        return rt === null ? "none" : String(rt.getColumnHeadings()).replace(/\t/g, ",");
    });
    s["rt"] = g(function () {
        var rt = Analyzer.getResultsTable();
        if (rt === null) return "none";
        var b = "";
        for (var i = 0; i < rt.size(); i++) b += rt.getRowAsString(i) + "|";
        return dstr(path(b));
    });
    s["clip"] = g(function () {
        var c = ImagePlus.getClipboard();
        if (c === null) return "none";
        return c.getWidth() + "x" + c.getHeight() + ":" + c.getBitDepth() + ":" + stackDigest(c);
    });
    s["fg"] = g(function () { return Toolbar.getForegroundColor().getRGB(); });
    s["bg"] = g(function () { return Toolbar.getBackgroundColor().getRGB(); });
    s["tool"] = g(function () { return Toolbar.getToolId(); });
    s["undo"] = g(undoSlot);
    s["roiman"] = g(function () {
        var rm = Java.type("ij.plugin.frame.RoiManager").getInstance();
        return rm === null ? "none" : rm.getCount();
    });
    var pd = prefsDump();
    s["_prefs"] = pd;                                   // not a column; see compare()
    s["prefs"] = g(function () {
        if (pd === null) return "ERR";
        var ks = [];
        for (var k in pd) ks.push(k);
        ks.sort();
        var b = "";
        for (var i = 0; i < ks.length; i++) b += ks[i] + "=" + pd[ks[i]] + "\n";
        return ks.length + ":" + dstr(b);
    });
    s["props"] = g(function () {
        // `IJ_Props.txt` is in `Prefs.props`, not `Menus.menus` — measuring.md.
        var p = staticField("ij.Prefs", "props");
        return p === null ? "ERR" : p.size();
    });
    s["files"] = g(filesStr);

    if (imp === null) {
        for (var i = 0; i < KEYS.length; i++)
            if (KEYS[i].indexOf("img.") === 0) s[KEYS[i]] = "noimage";
        return s;
    }
    var ip = null;
    try { ip = imp.getProcessor(); } catch (e) {}

    s["img.w"] = g(function () { return imp.getWidth(); });
    s["img.h"] = g(function () { return imp.getHeight(); });
    s["img.bd"] = g(function () { return imp.getBitDepth(); });
    s["img.n"] = g(function () { return imp.getStackSize(); });
    s["img.dims"] = g(function () {
        return imp.getNChannels() + "," + imp.getNSlices() + "," + imp.getNFrames();
    });
    s["img.slice"] = g(function () { return imp.getCurrentSlice(); });
    s["img.pos"] = g(function () { return imp.getC() + "," + imp.getZ() + "," + imp.getT(); });
    s["img.title"] = g(function () { return path(String(imp.getTitle())); });
    s["img.chg"] = g(function () { return imp.changes ? 1 : 0; });
    s["img.lock"] = g(function () { return imp.isLocked() ? 1 : 0; });
    s["img.dmin"] = g(function () { return imp.getDisplayRangeMin(); });
    s["img.dmax"] = g(function () { return imp.getDisplayRangeMax(); });
    s["img.lut"] = g(function () { return ip === null ? "none" : lutStr(ip); });
    s["img.px"] = g(function () { return stackDigest(imp); });
    s["img.labels"] = g(function () { return labelsDigest(imp); });
    s["img.roi"] = g(function () { return roiStr(imp.getRoi()); });
    s["img.ovl"] = g(function () { return ovlStr(imp); });
    s["img.thr"] = g(function () {
        if (ip === null) return "none";
        var lo = ip.getMinThreshold();
        return lo === ImageProcessor.NO_THRESHOLD ? "none" : lo + "-" + ip.getMaxThreshold();
    });
    s["img.cal"] = g(function () {
        var c = imp.getCalibration();
        return c.pixelWidth + "," + c.pixelHeight + "," + c.pixelDepth + "," +
               c.getUnit() + "," + c.fps + "," + c.frameInterval + "," + c.getFunction();
    });
    s["img.prop"] = g(function () {
        var p = imp.getProperties();
        if (p === null) return "none";
        var ks = [];
        var e = p.propertyNames();
        while (e.hasMoreElements()) ks.push(String(e.nextElement()));
        ks.sort();
        var b = "";
        for (var i = 0; i < ks.length; i++) b += ks[i] + "=" + p.getProperty(ks[i]) + "\n";
        return ks.length + ":" + dstr(path(b));
    });
    s["img.fi"] = g(function () {
        var fi = imp.getOriginalFileInfo();
        if (fi === null) return "none";
        var d = fi.directory === null ? "" : path(String(fi.directory));
        var n = fi.fileName === null ? "" : path(String(fi.fileName));
        var u = fi.url === null || String(fi.url).length === 0 ? "" : path(String(fi.url));
        return (d + n === "" ? "-" : d + n) + "|" + (u === "" ? "-" : u);
    });
    s["img.mag"] = g(function () {
        var c = imp.getCanvas();
        return c === null ? "none" : c.getMagnification();
    });
    s["img.win"] = g(function () {
        var w = imp.getWindow();
        if (w === null) return "none";
        var b = w.getBounds();
        return b.x + "," + b.y + "," + b.width + "," + b.height;
    });
    return s;
}

// Two pseudo-fields, appended after the state ones. `Executer.run` catches every
// Throwable and opens a TextWindow titled "Exception" (Executer.java:74-118) — a throw
// is a window, not a stack trace on our thread — and a dialog the dismisser cancelled is
// an effect too. Both are after-side facts, so both take part in the tier.
var EXTRA_KEYS = ["threw", "dlg", "stopped"];

// `obs` is the readable diff, `field=before>after`: what a person reads and what PyFiji
// is asserted against. `prefs` gets its changed keys named inside it, because a digest
// that moved tells a reader nothing about which of the 12 preference writers wrote what.
function compare(before, after, extras) {
    var moved = [];
    var changed = [];
    var pdelta = "";
    for (var i = 0; i < KEYS.length; i++) {
        var k = KEYS[i];
        var b = before[k], a = after[k];
        if (b === a) continue;
        changed.push(k);
        if (k === "prefs") {
            pdelta = prefsDelta(before["_prefs"], after["_prefs"]);
            moved.push(k + "=" + b + ">" + a + pdelta);
        } else {
            moved.push(k + "=" + b + ">" + a);
        }
    }
    for (var j = 0; j < EXTRA_KEYS.length; j++) {
        var ek = EXTRA_KEYS[j];
        if (extras[ek] === undefined) continue;
        changed.push(ek);
        moved.push(ek + "=" + extras[ek]);
    }
    return { obs: moved.length === 0 ? "-" : moved.join("; "), changed: changed,
             after: after, extras: extras, pdelta: pdelta };
}

// The observable's after-side: the after-value of every field *either* pass touched.
//
// The union is the whole point, and the smoke pass is what found it. "Did not move" and
// "moved to the value it already held" are the same outcome and not the same diff:
// `File > Open...` fronts an 8-bit image, so `img.bd` moves on the 16-bit specimen and
// stays put on the 8-bit one while both end at 8. Comparing changed-field sets calls
// that specimen-dependent; comparing after-values over the union calls it invariant,
// which is what it is.
//
// `prefs` contributes its *delta* rather than its digest, because the digest is a
// function of every other key and so differs across passes whenever anything else does.
function afterSide(m, union) {
    if (m.after === undefined) return m.obs;            // a pass that never ran
    var out = [];
    for (var i = 0; i < union.length; i++) {
        var k = union[i];
        if (k === "prefs")
            out.push("prefs=" + (m.pdelta === "" ? "-" : m.pdelta));
        else if (k === "threw" || k === "dlg" || k === "stopped")
            out.push(k + "=" + (m.extras[k] === undefined ? "-" : m.extras[k]));
        else
            out.push(k + "=" + m.after[k]);
    }
    return out.length === 0 ? "-" : out.join("; ");
}

function inList(arr, v) {
    for (var i = 0; i < arr.length; i++) if (arr[i] === v) return true;
    return false;
}
function unionOf(a, b) {
    var out = [];
    var i;
    for (i = 0; i < KEYS.length; i++)
        if (inList(a, KEYS[i]) || inList(b, KEYS[i])) out.push(KEYS[i]);
    for (i = 0; i < EXTRA_KEYS.length; i++)
        if (inList(a, EXTRA_KEYS[i]) || inList(b, EXTRA_KEYS[i])) out.push(EXTRA_KEYS[i]);
    return out;
}
function prefsDelta(b, a) {
    if (b === null || a === null) return "";
    var out = [];
    var k;
    for (k in a) {
        if (b[k] === undefined) out.push("+" + k + "=" + a[k]);
        else if (b[k] !== a[k]) out.push("~" + k + "=" + b[k] + ">" + a[k]);
    }
    for (k in b) if (a[k] === undefined) out.push("-" + k);
    out.sort();
    return out.length === 0 ? "" : "(" + out.join(",") + ")";
}

// ---------------------------------------------------------------- specimens
// measuring.md: make Fiji *write* the specimen, not only read one. Both are saved
// with ij1's own FileSaver and reopened through ij1's own Opener, so the reference's
// input is a file ij1 authored.
//
// Four rules with somewhere to show, and the two specimens disagree on each:
//   a rounding rule        A is 8-bit and holds 127 and 128; B is 16-bit
//   a display-range fallback  A's slice 1 holds the global extremes, B's holds neither
//   an overflow            B's values sit against the 16-bit ceiling
//   an axis transposition  A is square, B is 96x64 and asymmetric in x and y
var SPEC = {
    a: { file: PRIS + "/a.tif", w: 64, h: 64, n: 17, bd: 8 },
    b: { file: PRIS + "/b.tif", w: 96, h: 64, n: 16, bd: 16 }
};

function buildSpecimenA(p) {
    var st = new ImageStack(p.w, p.h);
    for (var z = 1; z <= p.n; z++) {
        var ip = new ByteProcessor(p.w, p.h);
        for (var y = 0; y < p.h; y++)
            for (var x = 0; x < p.w; x++)
                ip.set(x, y, (x * 4 + y * 7 + z * 11) % 256);
        if (z === 1) { ip.set(0, 0, 0); ip.set(1, 0, 255); ip.set(2, 0, 127); ip.set(3, 0, 128); }
        st.addSlice("A" + z, ip);
    }
    return new ImagePlus("s", st);
}
function buildSpecimenB(p) {
    var st = new ImageStack(p.w, p.h);
    for (var z = 1; z <= p.n; z++) {
        var ip = new ShortProcessor(p.w, p.h);
        for (var y = 0; y < p.h; y++)
            for (var x = 0; x < p.w; x++) {
                // Slice 1 is confined to 61000..62999, so it holds neither the global
                // minimum nor the global maximum: a display range taken from slice 1
                // and one taken from the stack are different numbers, which is the
                // only way that rule has anywhere to show.
                var v = (z === 1)
                    ? 61000 + ((x * 5 + y * 13) % 2000)
                    : 60000 + ((x * 5 + y * 13 + z * 29) % 5536);
                ip.set(x, y, v);
            }
        if (z === 2) { ip.set(0, 0, 65535); ip.set(1, 0, 60000); }
        st.addSlice("B" + z, ip);
    }
    var imp = new ImagePlus("s", st);
    imp.setDisplayRange(60000, 65535);
    return imp;
}

function writeSpecimens() {
    var k, p, imp;
    for (k in SPEC) {
        p = SPEC[k];
        if (new File(p.file).exists()) { p.digest = dfile(new File(p.file)); continue; }
        imp = (k === "a") ? buildSpecimenA(p) : buildSpecimenB(p);
        if (!new FileSaver(imp).saveAsTiffStack(p.file))
            throw new java.lang.RuntimeException("could not save specimen " + k);
        imp.close();
        p.digest = dfile(new File(p.file));
        say("wrote specimen " + k + " " + p.w + "x" + p.h + "x" + p.n +
            " " + p.bd + "-bit  " + p.digest);
    }
    // The fixed third image every row's `path=` option points at. Deliberately
    // specimen-independent: `File > Open...` opening this must be the same operation
    // on both passes, or it reads as specimen-dependent for no reason.
    var of = PRIS + "/o.tif";
    if (!new File(of).exists()) {
        var oi = new ByteProcessor(8, 8);
        for (var y = 0; y < 8; y++) for (var x = 0; x < 8; x++) oi.set(x, y, x * 8 + y);
        new FileSaver(new ImagePlus("o", oi)).saveAsTiff(of);
        say("wrote o.tif  " + dfile(new File(of)));
    }
}

function copyFile(src, dst) {
    var in_ = new FileInputStream(src);
    var out = new FileOutputStream(dst);
    var buf = new ByteArray(65536);
    var n = in_.read(buf);
    while (n > 0) { out.write(buf, 0, n); n = in_.read(buf); }
    in_.close();
    out.close();
}

// ---------------------------------------------------------------- precondition
// ADR 0014's fixed rich precondition, re-established before every row and printed as
// its own column. `Edit > Selection > Select None` on a freshly-opened image is
// null -> null, and "nothing moved" then reads as *this row does nothing* — false,
// and worse than a missing measurement because it arrives with evidence attached.
// 46 rows in four classes have nothing to move without a ROI or a clipboard.
//
// Two terms are specimen-relative and cannot be otherwise: a threshold in raw values
// means nothing across an 8-bit and a 16-bit image, and neither does a pixel edit. So
// the *rule* is fixed (20% and 78% of the specimen's own range) and the resolved
// numbers go in the per-pass column, where a reader can see them.
var ROI_X = 32, ROI_Y = 32, ROI_W = 16, ROI_H = 16;

function closeEverything() {
    var ids = WindowManager.getIDList();
    if (ids !== null) {
        for (var i = 0; i < ids.length; i++) {
            var im = WindowManager.getImage(ids[i]);
            if (im === null) continue;
            try { im.changes = false; } catch (e) {}
            try { im.unlock(); } catch (e) {}
            try { im.close(); } catch (e) {}
        }
    }
    var ws = WindowManager.getAllNonImageWindows();
    if (ws !== null) {
        for (var j = 0; j < ws.length; j++) {
            var w = ws[j];
            // TextWindow.close(false) rather than close(): a Results window holding
            // rows prompts "Save N measurements?" (TextWindow.java:353) and our reset
            // runs outside IJ.run, so IJ.macroRunning() is false and the guard does
            // not fire. The dismisser is the backstop; this is the belt.
            try {
                if (w instanceof TextWindow) w.close(false);
                else if (w instanceof PlugInFrame) w.close();
                else { WindowManager.removeWindow(w); w.dispose(); }
            } catch (e) {
                try { WindowManager.removeWindow(w); } catch (e2) {}
                try { w.dispose(); } catch (e2) {}
            }
        }
    }
    try { Undo.reset(); } catch (e) {}
    try { ImagePlus.resetClipboard(); } catch (e) {}
    try { Analyzer.setResultsTable(null); } catch (e) {}
    try { IJ.resetEscape(); } catch (e) {}
    drainEdt();
}

// Bounded, and that is the whole point. `EventQueue.invokeAndWait` has no timeout, and
// this is called from `reset()` — *outside* the per-command timeout — so a busy or blocked
// EDT stalls the sweep with nothing to end it. That is what happened: a launch stopped
// after one row with no timeout firing and no exception, because the stall was in the
// reset rather than in a command. `invokeLater` plus a latch gives the same barrier when
// the EDT is free and costs three seconds when it is not.
var CountDownLatch = Java.type("java.util.concurrent.CountDownLatch");
var TimeUnit = Java.type("java.util.concurrent.TimeUnit");
var edtStalls = 0;

function drainEdt() {
    try {
        var latch = new CountDownLatch(1);
        EventQueue.invokeLater(function () { latch.countDown(); });
        if (!latch.await(3, TimeUnit.SECONDS)) edtStalls++;
    } catch (e) {}
}

function reset(which) {
    closeEverything();

    // Wipe and repopulate the working directory, so a file a previous row wrote is
    // never a later row's input and `Save` has a file of its own to overwrite.
    var fs = new File(W).listFiles();
    if (fs !== null) for (var i = 0; i < fs.length; i++) { try { fs[i]["delete"](); } catch (e) {} }
    copyFile(SPEC[which].file, W + "/s.tif");
    copyFile(PRIS + "/o.tif", W + "/o.tif");

    // Preferences first, then the window pin, because the restore would undo the pin.
    restorePrefs();

    // Before any window opens, so the cascade starts from the same place every row and
    // `img.win` measures what a command did rather than how many windows preceded it.
    // Both halves: the statics, and the preference the statics are derived from.
    resetWindowCascade();
    pinWindowLoc();

    // A static that pass A can move and pass B would inherit, and it holds the last
    // directory a *person* opened a file from — so pinning it is a redaction measure as
    // much as a determinism one.
    try { Java.type("ij.io.OpenDialog").setDefaultDirectory(W); } catch (e) {}

    try { Toolbar.getInstance().setTool(Toolbar.RECTANGLE); } catch (e) {}
    try { Toolbar.setForegroundColor(Color.white); } catch (e) {}
    try { Toolbar.setBackgroundColor(Color.black); } catch (e) {}

    // The second window first, so the specimen ends up frontmost and current.
    var second = new ImagePlus("second", new ByteProcessor(16, 16));
    second.show();

    var imp = IJ.openImage(W + "/s.tif");
    if (imp === null) throw new java.lang.RuntimeException("could not reopen specimen " + which);
    imp.show();
    drainEdt();
    try { WindowManager.setCurrentWindow(imp.getWindow()); } catch (e) {}

    imp.setSlice(1);                 // slice 1 is the slice both specimens shape
    var ip = imp.getProcessor();

    // The specimen's own range, so the threshold selects a comparable fraction of
    // both. `ImageStatistics` over the current slice, which is what a thresholding
    // command would see.
    var st = imp.getStatistics();
    var lo = Math.round(st.min + 0.20 * (st.max - st.min));
    var hi = Math.round(st.min + 0.78 * (st.max - st.min));

    imp.setRoi(new Roi(ROI_X, ROI_Y, ROI_W, ROI_H));
    var ov = new Overlay();
    ov.add(new Roi(4, 4, 8, 8));
    imp.setOverlay(ov);
    ip.setThreshold(lo, hi, ImageProcessor.NO_LUT_UPDATE);

    // An undoable edit just performed: the slot set the way a filter sets it, then a
    // pixel actually changed, so `Undo` has something to restore and `Revert` has a
    // difference from the file on disk to undo.
    Undo.setup(Undo.FILTER, imp);
    var was = ip.get(0, 1);
    var now = (was + 1) % (imp.getBitDepth() === 8 ? 256 : 65536);
    ip.set(0, 1, now);
    imp.changes = true;

    imp.copy(false);                 // a clipboard, for Edit > Paste and Clipboard's 6

    var rt = new ResultsTable();
    rt.incrementCounter(); rt.addValue("X", 1); rt.addValue("Y", 2);
    rt.incrementCounter(); rt.addValue("X", 3); rt.addValue("Y", 4);
    Analyzer.setResultsTable(rt);
    rt.show("Results");
    drainEdt();
    try { WindowManager.setCurrentWindow(imp.getWindow()); } catch (e) {}
    try { imp.getWindow().toFront(); } catch (e) {}
    drainEdt();

    var mag = "none";
    try { mag = imp.getCanvas().getMagnification(); } catch (e) {}
    var pre = "img=" + imp.getWidth() + "x" + imp.getHeight() + "x" + imp.getStackSize() +
        ":" + imp.getBitDepth() + "bit slice=1 mag=" + mag +
        " roi=" + ROI_X + "," + ROI_Y + "," + ROI_W + "," + ROI_H +
        " ovl=1:4,4,8,8 thr=" + lo + "-" + hi +
        " undo=FILTER edit=0,1:" + was + ">" + now + " chg=1" +
        " clip=" + ROI_W + "x" + ROI_H + " rt=2 wins=2 file=<tmp>/s.tif wpos=reset";
    return pre;
}

// ---------------------------------------------------------------- one command
function exceptionWindow() {
    // Executer.run swallows every Throwable and opens a TextWindow titled
    // "Exception" (Executer.java:113-117). That window *is* the THREW outcome.
    var ws = WindowManager.getNonImageWindows();
    if (ws === null) return null;
    for (var i = 0; i < ws.length; i++) {
        var w = ws[i];
        var t = "";
        try { t = String(w.getTitle()); } catch (e) {}
        if (t !== "Exception") continue;
        var text = "";
        try { text = String(w.getTextPanel().getText()); } catch (e) {}
        try { w.close(false); } catch (e) { try { w.dispose(); } catch (e2) {} }
        var f = path(text).replace(/[\r\n]+/g, " | ");
        return f.length > 300 ? f.substring(0, 300) + "..." : f;
    }
    return null;
}

// Some rows do not return **by design**, and a timeout alone turns each of them into a
// halt-and-relaunch. `Image ▸ Stacks ▸ Animation ▸ Start Animation [\]` is the clear
// case: `Animator.startAnimation` spins in `while (swin.getAnimate())` on the *calling*
// thread (`:112`), so it runs until something else stops it. That something is ij1's own
// `Stop Animation`, and this is the same switch it throws.
//
// Called only after the timeout has already fired, so it never touches a row that
// returned. What it stopped is recorded as a `stopped=` pseudo-field rather than left to
// be inferred from a bare `TIMED OUT` — the row's effect is that an animation is now
// running, and that is the legible form of it.
function quiesce() {
    var stopped = [];
    var ids = WindowManager.getIDList();
    if (ids === null) return null;
    for (var i = 0; i < ids.length; i++) {
        var im = WindowManager.getImage(ids[i]);
        if (im === null) continue;
        var w = null;
        try { w = im.getWindow(); } catch (e) {}
        if (w === null) continue;
        try {
            if (w.getAnimate !== undefined && w.getAnimate()) {
                w.setAnimate(false);
                stopped.push("animation");
            }
        } catch (e) {}
        try {
            if (w.running || w.running2) { w.running = false; w.running2 = false;
                                          stopped.push("window loop"); }
        } catch (e) {}
    }
    return stopped.length === 0 ? null : stopped.join(",");
}

function runCommand(label) {
    var res = { outcome: "OK", ms: 0, err: null, stopped: null };
    var body = new java.lang.Runnable(function () {
        try {
            // Best effort: makes IJ.error log instead of opening a modal
            // MessageDialog. runPlugIn clears the flag when it returns
            // (IJ.java:229), so it is set per command and the dismisser covers the
            // rest. IJ.error also calls Macro.abort(), which IJ.run turns into a
            // RuntimeException("Macro canceled") out of testAbort() — so a command
            // that *refuses* arrives here as a throw, with its message in the Log.
            IJ.redirectErrorMessages(true);
            IJ.run(label, OPTIONS);
        } catch (e) {
            res.outcome = "THREW";
            // The exception's own string, not the stack: a Nashorn stack trace names
            // this script's absolute path, which would put `F:\PyFiji\tools\...` into a
            // committed column. The Log already carries what a refusal said.
            res.err = path(excMsg(e));
        }
    });
    // Named Run$_ so Macro.getOptions() answers on this thread (Macro.java:89) —
    // IJ.run would rename it anyway, but naming it here keeps the log readable.
    var th = new Thread(body, "Run$_cef");
    th.setDaemon(true);
    var t0 = System.currentTimeMillis();
    th.start();
    th.join(CMD_TIMEOUT_MS);
    if (th.isAlive()) {
        res.outcome = "TIMED OUT";
        res.stopped = quiesce();        // a loop ij1 has its own switch for
        th.join(5000);
        if (th.isAlive()) {
            try { th.interrupt(); } catch (e) {}
            th.join(3000);
        }
    }
    res.ms = System.currentTimeMillis() - t0;
    res.alive = th.isAlive();           // still alive => the run cannot continue safely
    return res;
}

function dialogsSeen() {
    var out = [];
    for (var i = 0; i < dialogs.size(); i++) out.push(String(dialogs.get(i)));
    return out.join(";");
}

function measure(label, which) {
    var pre = reset(which);
    dialogs.clear();
    var before = snapshot();
    var res = runCommand(label);
    drainEdt();
    try { Thread.sleep(SETTLE_MS); } catch (e) {}
    drainEdt();

    var extras = {};
    var exc = exceptionWindow();
    if (exc !== null) {
        if (res.outcome === "OK") res.outcome = "THREW";
        extras["threw"] = exc;
    } else if (res.err !== null) {
        extras["threw"] = res.err.length > 200 ? res.err.substring(0, 200) + "..." : res.err;
    }
    var dlg = dialogsSeen();
    if (dlg.length > 0) extras["dlg"] = dlg;
    if (res.stopped !== null && res.stopped !== undefined) extras["stopped"] = res.stopped;

    var m = compare(before, snapshot(), extras);
    m.pre = pre;
    m.outcome = res.outcome;
    m.ms = res.ms;
    m.alive = res.alive;
    return m;
}

// ---------------------------------------------------------------- the walk
// Same walk and the same classification as command_inventory.js, so the two files
// agree on what "an ij1-backed row" is. `splitEntry` is copied verbatim rather than
// paraphrased: the argument is what distinguishes eleven `Commands` rows from each
// other, and it is what the NO INSTRUMENT and excluded sets are keyed on.
function splitEntry(entry) {
    var s = String(entry);
    var open = s.indexOf("(");
    if (open < 0) return [s, ""];
    var arg = s.substring(open + 1, s.lastIndexOf(")"));
    arg = arg.replace(/^["']/, "").replace(/["']$/, "");
    return [s.substring(0, open), arg];
}

function isRecentFile(prefix, label) {
    return / > Open Recent$/.test(prefix)
        || /^[A-Za-z]:[\\\/]/.test(label)
        || /^\\\\/.test(label);
}

var rowsByLabel = {};
var order = [];
var leaves = 0, ij1Rows = 0;

function walkMenu(menu, prefix, cmds) {
    var n = menu.getItemCount();
    for (var i = 0; i < n; i++) {
        var item;
        try { item = menu.getItem(i); } catch (e) { continue; }
        var label = String(item.getLabel());
        if (item instanceof AwtMenu) { walkMenu(item, prefix + " > " + label, cmds); continue; }
        if (label === "-") continue;
        leaves++;
        if (isRecentFile(prefix, label)) continue;
        var entry = cmds.get(label);
        if (entry === null) continue;
        var pair = splitEntry(entry);
        var klass = pair[0];
        if (klass.indexOf("ij.") !== 0) continue;      // the survey's own rule
        ij1Rows++;
        var full = prefix + " > " + label;
        if (rowsByLabel[label] === undefined) {
            rowsByLabel[label] = { label: label, klass: klass, arg: pair[1], paths: [full] };
            order.push(label);
        } else {
            rowsByLabel[label].paths.push(full);
        }
    }
}

// ---------------------------------------------------------------- run
var halted = false;
try {

var ij = IJ.getInstance();
if (ij === null) throw new java.lang.RuntimeException("no ImageJ instance");

env("fiji.version", IJ.getVersion());
env("java.version", System.getProperty("java.version"));

var cmds = Menus.getCommands();
env("Menus.getCommands().size()", cmds.size());

var mbar = ij.getMenuBar();
for (var m = 0; m < mbar.getMenuCount(); m++) {
    var top = mbar.getMenu(m);
    walkMenu(top, String(top.getLabel()), cmds);
}
try {
    var popup = Menus.getPopupMenu();
    if (popup !== null) walkMenu(popup, "<popup>", cmds);
} catch (e) { say("popup walk failed: " + trace(e)); }

env("menu leaves walked", leaves);
env("ij1-backed rows", ij1Rows);
env("distinct labels", order.length);
say("walk: " + ij1Rows + " ij1-backed rows on " + order.length + " distinct labels");

env("quit guard", guardAgainstQuit());

writeSpecimens();
PREFS_BASE = snapshotPrefs();
env("preferences restored before every pass",
    (PREFS_BASE === null ? "NO - reflection failed"
                         : PREFS_BASE.size() + " keys snapshotted at startup") +
    "; ij1's *static* caches of preference values are NOT restored, so a row that sets " +
    "one (Fresh Start sets Prefs.blackBackground) still reaches the pass after it");
env("window location pinned at", calibrateWindowLoc() +
    " (derived by ij1 itself with `" + Java.type("ij.gui.ImageWindow").LOC_KEY +
    "` removed, then frozen)");
env("specimen a", SPEC.a.w + "x" + SPEC.a.h + "x" + SPEC.a.n + " " + SPEC.a.bd + "-bit  sha256/8=" + SPEC.a.digest);
env("specimen b", SPEC.b.w + "x" + SPEC.b.h + "x" + SPEC.b.n + " " + SPEC.b.bd + "-bit  sha256/8=" + SPEC.b.digest);
env("options string", OPTIONS.split(W).join("<tmp>"));

// Two controls. measuring.md: sample a change with a control, or the reading says
// nothing — and read the thing you expect to move beside the thing you expect not to.
var CONTROLS = [
    ["<no command>", null,
     "the precondition and nothing else; anything here is drift in the reset"],
    ["<unrecognised command>", "<pyfiji-no-such-command>",
     "a label no command table has, driven through the whole harness; anything here " +
     "is the harness's own footprint"]
];
for (var c = 0; c < CONTROLS.length; c++) {
    var name = CONTROLS[c][0];
    if (done[name] === true) continue;
    if (only !== null && only[name] !== true) continue;
    stepLabel = name;
    var ca = measureControl("a", CONTROLS[c][1]);
    var cb = measureControl("b", CONTROLS[c][1]);
    var cu = unionOf(ca.changed, cb.changed);
    var cea = afterSide(ca, cu), ceb = afterSide(cb, cu);
    writeRow([name, "-", "-", "-", "CONTROL",
              cea === ceb ? "invariant" : "specimen-dependent",
              ca.pre, ca.outcome, ca.ms, cea, ca.obs,
              cb.pre, cb.outcome, cb.ms, ceb, cb.obs,
              CONTROLS[c][2]]);
    say("control " + name + ": a=" + ca.obs + "   b=" + cb.obs);
}

var ran = 0, skipped = 0;
for (var r = 0; r < order.length; r++) {
    var label = order[r];
    var row = rowsByLabel[label];
    if (done[label] === true) { skipped++; continue; }
    if (only !== null && only[label] !== true) { skipped++; continue; }

    stepLabel = label;
    var why = excluded(row.klass, row.arg);
    if (why !== null) {
        writeRow([label, row.paths.join(" | "), row.klass, row.arg, "NOT RUN", "",
                  "-", "NOT RUN", 0, "-", "-",
                  "-", "NOT RUN", 0, "-", "-", "excluded: " + why]);
        say((r + 1) + "/" + order.length + "  " + label + "  NOT RUN (" + why + ")");
        ran++;
        continue;
    }

    var ni = noInstrument(row.klass, row.arg);
    // Per row, not per run: `reset` can throw (a specimen that will not reopen because
    // the previous row left the file locked, say), and one such row must cost a cell
    // rather than the 400 rows after it.
    var a, b, stop;
    try {
        a = measure(label, "a");
    } catch (e) {
        a = resetFailed(e);
    }
    stop = a.alive;
    if (stop) {
        b = { pre: "-", outcome: "NOT RUN", ms: 0, obs: "-", changed: [], extras: {},
              pdelta: "", alive: false };
    } else {
        try {
            b = measure(label, "b");
        } catch (e2) {
            b = resetFailed(e2);
        }
    }

    var oa = ni && a.outcome === "OK" ? "NO INSTRUMENT" : a.outcome;
    var ob = ni && b.outcome === "OK" ? "NO INSTRUMENT" : b.outcome;
    var combined = worst(oa, ob);
    var union = unionOf(a.changed, b.changed);
    var ea = afterSide(a, union), eb = afterSide(b, union);
    var tier = "";
    if (measured(oa) && measured(ob))
        tier = (ea === eb) ? "invariant" : "specimen-dependent";

    writeRow([label, row.paths.join(" | "), row.klass, row.arg, combined, tier,
              a.pre, oa, a.ms, ea, a.obs,
              b.pre, ob, b.ms, eb, b.obs,
              ni ? "effect outside the JVM: recorded, but the instrument cannot see all of it" : ""]);
    ran++;
    say((r + 1) + "/" + order.length + "  " + label + "  " + combined +
        (tier === "" ? "" : "  " + tier) + "  " + a.ms + "/" + b.ms + " ms");

    if (stop || b.alive) {
        // The command's thread is still running and owns state nothing can take back.
        // The row is on disk, so the next launch resumes past it.
        say("HALTING: " + label + " did not return within " + CMD_TIMEOUT_MS + " ms");
        env("halted on", label);
        halted = true;
        break;
    }
}

env("window-cascade statics reset per row",
    resetWindowCascade() ? "yes (ImageWindow xbase/count/xloc/yloc)" : "NO - reflection failed");
env("preference keys dropped from the dump",
    "keys under `" + PREFS_SKIP + "*`, which Fiji's Recent Commands CommandListener " +
    "writes on every command: " + Math.round(prefsSkipped / Math.max(1, 2 * (ran + 1))) +
    " per snapshot");
env("field reads collapsed by redaction", collapsed +
    " -- counted per read, not per row, and dominated by preference values: `path()` runs " +
    "over every one of ~200 keys in every snapshot. A `<home>` subpath or a path still " +
    "absolute after the roots were named loses its tail, because the private names hold " +
    "`(`, `)`, `[` and spaces and so no punctuation terminator is safe.");
// The env table is rewritten by whichever launch finishes, and a sweep this size takes
// several. So the cumulative figure is stated outright rather than left to be added up
// from the two per-launch ones.
env("EDT drains that timed out", edtStalls +
    " (each cost 3 s rather than the run; an unbounded invokeAndWait in the reset is " +
    "outside the per-command timeout and stalled a launch after one row)");
env("rows in the reference", (doneCount + ran) + " of " + (order.length + 2) +
    " (422 labels plus 2 controls)");
env("rows recorded this launch", ran);
env("rows skipped (already done or not in only.txt)", skipped);
env("rows already recorded before this launch", doneCount);
env("excluded rows", "4 of " + order.length + ": Quit (ends the JVM); " +
    "Update ImageJ... (rewrites IJ_Prefs.txt, overwrites ij-1.54p.jar, System.exit(0)); " +
    "Print... (macroRunning bypasses the print dialog, so this door prints without the " +
    "confirmation a click gets, and its native save dialog is not a java.awt.Window); " +
    "Reset...  (arms Prefs.resetPreferences, which any exit other than halt(0) turns " +
    "into deleting ~/.imagej/IJ_Prefs.txt -- and its observable is empty)");

} catch (e) {
    say("FAILED: " + trace(e));
    env("FAILED", trace(e));
}

// `reset` can throw — a specimen that will not reopen because the previous row left the
// file locked, say — and one such pass must cost a cell, not the 400 rows after it.
function resetFailed(e) {
    return { pre: "-", outcome: "THREW", ms: 0, obs: "reset=" + path(excMsg(e)),
             changed: [], extras: {}, pdelta: "", alive: false };
}

function worst(x, y) {
    var RANK = { "TIMED OUT": 5, "NOT RUN": 4, "THREW": 3, "NO INSTRUMENT": 2, "OK": 1 };
    return (RANK[x] || 0) >= (RANK[y] || 0) ? x : y;
}
function measured(o) { return o === "OK" || o === "THREW" || o === "NO INSTRUMENT"; }

// `label === null` is the first control: the precondition and nothing else. A non-null
// label is the second: it goes through `measure`'s own path, so what it records is the
// harness rather than a special case of it.
function measureControl(which, label) {
    if (label !== null) {
        var m = measure(label, which);
        m.outcome = "CONTROL";
        return m;
    }
    var pre = reset(which);
    dialogs.clear();
    var before = snapshot();
    drainEdt();
    try { Thread.sleep(SETTLE_MS); } catch (e) {}
    drainEdt();
    var extras = {};
    var dlg = dialogsSeen();
    if (dlg.length > 0) extras["dlg"] = dlg;
    var m = compare(before, snapshot(), extras);
    m.pre = pre;
    m.outcome = "CONTROL";
    m.ms = 0;
    m.alive = false;
    return m;
}

// ---------------------------------------------------------------- out
watchOn = false;
try {
    closeEverything();
} catch (e) { say("final close failed: " + trace(e)); }

var envw = new OutputStreamWriter(new FileOutputStream(OUT + "/command-effects-env.tsv"), "UTF-8");
envw.write(tsv(["what", "value"]) + "\n");
if (envRows.length > 0) envw.write(envRows.join("\n") + "\n");
envw.close();
say("wrote command-effects-env.tsv");

tsvw.close();
logw.close();
Runtime.getRuntime().halt(halted ? 4 : 0);
