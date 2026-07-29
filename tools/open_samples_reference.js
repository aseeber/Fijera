// What the team's own Fiji makes of `File > Open Samples` — every item in order,
// **separators included**, which is the one thing no committed asset can tell us.
//
// Run:
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//        --run tools/open_samples_reference.js
//
// Writes two files into `build/open-samples-reference/`, committed as
// `docs/wayfinder/open-samples-menu.tsv` and `open-samples-quirks.tsv`. Findings
// in `docs/wayfinder/open-samples.md` (#47).
//
// WHY THIS RUN EXISTS WHEN #43 ALREADY INVENTORIED EVERY COMMAND
// -------------------------------------------------------------
// `docs/wayfinder/command-inventory.tsv` holds all 42 leaves of this submenu with
// their labels, arguments, classes and accelerators — everything except the shape
// of the menu, because `tools/command_inventory.js` **counts separators and then
// drops them**:
//
//     if (label === "-") { separators++; continue; }
//
// So a submenu's separator positions are unmeasured by construction there. #45's
// spec read that file and concluded *"No separators anywhere in this submenu"*,
// and two things say otherwise:
//
//   * `Menus.java:114-116` is
//         Menu openSamples = getMenu("File>Open Samples", true);
//         openSamples.addSeparator();
//         addPlugInItem(openSamples, "Cache Sample Images ", ...);
//     — an unconditional separator between the thirty `open01`-`open30` rows and
//     `Cache Sample Images `.
//   * `docs/wayfinder/fiji-vs-imagej1.md` counts this submenu at **32 → 45**
//     items. 30 props rows + 1 separator + `Cache Sample Images ` is exactly 32,
//     and 42 measured leaves + 3 separators is exactly 45.
//
// Both are readings. ADR 0005 makes the *running* Fiji the target, so the shape
// gets measured: one row per `getItemCount()` index, `kind` distinguishing item
// from separator, and `Prefs.props` read in the same run as the control. That is
// what makes "Fiji injected this row" a subtraction rather than a claim — the same
// argument `tools/import_reference.js` step 1 makes for `File > Import`.
//
// Three more things this run settles that a source read cannot:
//
//   * **Blobs' accelerator.** `open04="Blobs[B]"` and an uppercase letter means
//     Ctrl+Shift by `Menus.convertShortcutToCode`'s +200 encoding. The live
//     `MenuShortcut` is the check on PyFiji's parser, read as
//     `getKey()`/`usesShiftModifier()` rather than as a rendered string.
//   * **The two trailing spaces.** `Cache Sample Images ` and `Spirals ` are
//     primary keys in `Menus.getCommands()`, so the space has to survive onto the
//     screen. Recorded as its own column, because a trailing space in a TSV cell
//     is invisible on inspection.
//   * **Where the five `.ijm` rows come from.** They have `origin=NOT_LOADED` in
//     the inventory, meaning no class was resolvable; the command-table entry read
//     here says whether ij1 holds a `script:` value for them at all.
//
// NOTHING HERE RUNS A COMMAND
// ---------------------------
// The whole run reads menus and one `Properties` object. No `IJ.run`, no window
// opened, no preference written — `Prefs.savePreferences()` has exactly two call
// sites in v1.54p and neither is reachable from here. The exit is still `halt(0)`
// and the launch is still bracketed by a backup-and-compare of
// `~/.imagej/IJ_Prefs.txt`, because `docs/agents/measuring.md` records a 400-row
// sweep whose *window closing* rewrote the file through a listener ij1 registers
// on itself. A read-only run is a smaller risk, not a different one.

var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var Prefs = Java.type("ij.Prefs");
var Menu = Java.type("java.awt.Menu");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");

var OUT = "F:/PyFiji/build/open-samples-reference";
var WATCHDOG_MS = 300000;

new File(OUT).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/open-samples-log.txt"),
                                 "UTF-8");
var step = 0;
function say(msg) {
    step++;
    logw.write("[" + step + "] " + msg + "\n");
    logw.flush();
    print("[" + step + "] " + msg);
}
function trace(e) {
    var sw = new StringWriter();
    var pw = new PrintWriter(sw, true);
    pw.println("" + e);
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

function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++) {
        out.push(String(cols[i]).replace(/[\t\r\n]+/g, " "));
    }
    return out.join("\t");
}

var quirks = [tsv(["what", "input", "result"])];
function quirk(what, input, result) { quirks.push(tsv([what, input, result])); }

// A `FileWriter` only flushes on close, so a throw loses the whole run — write
// each file as soon as its rows exist rather than all of them at the end.
function writeTsv(name, rows) {
    var w = new OutputStreamWriter(new FileOutputStream(OUT + "/" + name), "UTF-8");
    w.write(rows.join("\n") + "\n");
    w.close();
    say("wrote " + name + "  (" + (rows.length - 1) + " rows)");
}

function staticFieldOf(type, name) {
    var f = type.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(null);
}

// `MenuShortcut` and not the AWT label: `getKey()` is the Java key code and
// `usesShiftModifier()` is the flag `convertShortcutToCode` encoded as +200, and
// those are the two values PyFiji's parser has to produce.
function accelOf(item) {
    try {
        var sc = item.getShortcut();
        if (sc === null) return ["", ""];
        return [sc.getKey(), sc.usesShiftModifier() ? "yes" : ""];
    } catch (e) { return ["ERR", ""]; }
}

// ============================================================== step 1
// The live submenu. `Menus.getMenuBar()` rather than `ij.getMenuBar()` so this
// reads the same table `Menus` built, and `getItemCount()` rather than a filtered
// walk so index N of the TSV really is index N of the menu.
say("step 1: the live File > Open Samples menu, every index");
var menuRows = [tsv(["idx", "kind", "label", "trailing", "enabled", "accel",
                     "accel_shift", "entry", "props_key", "props_value"])];
// Declared out here, initialised to null, because step 2 reads it too: a `var`
// assigned inside a `try` that threw would be `undefined` rather than null, and
// then step 2's null guard passes and its `getProperty` throws instead.
var props = null;
try {
    props = staticFieldOf(Prefs, "props");
    quirk("Prefs.props size", "IJ_Props.txt, with IJ_Prefs.txt behind it as defaults",
          props === null ? "null" : props.size());

    var mb = Menus.getMenuBar();
    var fileMenu = null;
    for (var m = 0; m < mb.getMenuCount(); m++) {
        if (String(mb.getMenu(m).getLabel()) === "File") { fileMenu = mb.getMenu(m); break; }
    }
    if (fileMenu === null) throw new Error("no File menu");

    var samples = null;
    for (var n = 0; n < fileMenu.getItemCount(); n++) {
        var it = fileMenu.getItem(n);
        if (String(it.getLabel()) === "Open Samples") {
            samples = it;
            quirk("Open Samples index within File", "0-based", n);
            break;
        }
    }
    if (samples === null) throw new Error("no Open Samples submenu");
    quirk("Open Samples class", "", samples.getClass().getName());
    quirk("Open Samples item count", "getItemCount()", samples.getItemCount());

    var cmds = Menus.getCommands();
    var separators = 0, leaves = 0, trailing = 0;
    for (var q = 0; q < samples.getItemCount(); q++) {
        var item = samples.getItem(q);
        var label = String(item.getLabel());
        var kind = (item instanceof Menu) ? "submenu" :
            (label === "-" ? "separator" : "item");
        if (kind === "separator") separators++; else leaves++;
        var hasTrailing = /\s$/.test(label);
        if (hasTrailing) trailing++;
        var ac = accelOf(item);
        // The command table is keyed by the exact label, trailing space included,
        // so a null here for a row that is on screen is the "labelled, enabled and
        // silent" shape rather than a lookup mistake.
        var entry = kind === "item" ? cmds.get(label) : null;
        // `open01`-`open30` line up with indices 0-29 only if Fiji has not moved
        // anything, so emit the key positionally and let the comparison fail
        // rather than searching for a match.
        var key = "open" + (q + 1 < 10 ? "0" : "") + (q + 1);
        var val = props === null ? null : props.getProperty(key);
        menuRows.push(tsv([q, kind, label, hasTrailing ? "yes" : "",
                           item.isEnabled() ? "yes" : "no", ac[0], ac[1],
                           entry === null ? "" : entry,
                           key, val === null ? "" : val]));
    }
    quirk("separators on screen", "counted while walking", separators);
    quirk("leaves on screen", "counted while walking", leaves);
    quirk("labels ending in whitespace", "counted while walking", trailing);
    say("  Open Samples has " + samples.getItemCount() + " items on screen: " +
        leaves + " leaves and " + separators + " separators");
    writeTsv("open-samples-menu.tsv", menuRows);
} catch (e1) {
    say("step 1 FAILED: " + trace(e1));
    quirk("step 1", "the live submenu", "THREW " + e1);
}

// ============================================================== step 2
// ij1's own thirty rows, in ij1's own order, read from the same `Properties`
// object in the same run. This is the control: a row present here and absent from
// step 1 is a row Fiji removed, and a row whose index differs is a row Fiji moved.
say("step 2: IJ_Props.txt's own open01-open99, as the control");
try {
    var declared = 0;
    for (var r = 1; r <= 99; r++) {
        var k = "open" + (r < 10 ? "0" : "") + r;
        var v = props === null ? null : props.getProperty(k);
        if (v === null) continue;
        declared++;
        quirk("IJ_Props " + k, "", v);
    }
    quirk("open<NN> keys declared", "1..99, gaps included", declared);
    // `addSubMenu` stops at the first missing index, so a gap truncates the
    // submenu. Recorded as its own fact because "30 keys" and "30 keys with no
    // gap" are different claims and only the second explains the screen.
    var firstGap = 0;
    for (var g = 1; g <= 99 && firstGap === 0; g++) {
        var kg = "open" + (g < 10 ? "0" : "") + g;
        if (props === null || props.getProperty(kg) === null) firstGap = g;
    }
    quirk("first missing open<NN>", "where addSubMenu's loop breaks", firstGap);
} catch (e2) {
    say("step 2 FAILED: " + trace(e2));
    quirk("step 2", "the props control", "THREW " + e2);
}

// ============================================================== step 3
// The images-location preference, which #48 needs and which is one line to read
// while a Fiji is up. `IJ_Props.txt:437` declares it; reading it through
// `Prefs.getString` is what `URLOpener.imageURL` itself does.
say("step 3: the images-location preference and the sample cache directory");
try {
    quirk("images.location", "Prefs.getString", "" + Prefs.getString("images.location"));
    // Redacted deliberately: `IJ.getDirectory("imagej")` returns the team's own
    // install path, which the redaction sweep rejects. Its *shape* is the fact
    // worth having — that it ends in a separator, which is what
    // `openCachedImage`'s `ijDir + "samples"` concatenation relies on.
    var ijDir = IJ.getDirectory("imagej");
    quirk("IJ.getDirectory(\"imagej\")", "redacted -- shape only",
          ijDir === null ? "null"
              : "ends with separator: " + (/[\\\/]$/.test(String(ijDir)) ? "yes" : "no"));
} catch (e3) {
    say("step 3 FAILED: " + trace(e3));
    quirk("step 3", "the preferences", "THREW " + e3);
}

// ============================================================== step 4
say("step 4: writing the quirks");
try {
    quirk("exit", "", "halt(0) -- prefs never written to disk");
    writeTsv("open-samples-quirks.tsv", quirks);
} catch (e4) {
    say("step 4 FAILED: " + trace(e4));
}

say("done");
logw.close();

Runtime.getRuntime().halt(0);
