// Every button and menu the team's Fiji actually has, and what backs each one.
//
// Run inside Fiji (docs/agents/measuring.md technique 1):
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//       --run F:/PyFiji/tools/command_inventory.js
//
// `Menus.getCommands().size()` is 913 here against stock ij1's 416, and that
// aggregate is all any document in this repo has. A count cannot order work. This
// walks the *real* `java.awt.MenuBar` — so a row exists here because it is on
// screen, not because a table says it should be — joins each leaf to the command
// table, and then asks each backing class two questions no source read answers
// cheaply:
//
//   which jar is it in?    `ij-1.54p.jar` means there is ij1 source to transcribe,
//                          which is the only method this project has. Any other jar
//                          is a Fiji plugin with no ij1 source, and a scope
//                          question rather than a ticket.
//   what does it implement? `PlugInFilter` rows share one runner
//                          (`PlugInFilterRunner`), so they are not independent
//                          work — build the runner and the row count that becomes
//                          reachable is the leverage.
//
// Both are read by reflection with `initialize=false`, so no static initialiser
// runs and nothing is instantiated. Nothing here calls `IJ.run`, opens a dialog or
// touches an image; the only mutation risk is the one every launch carries, and
// the exit is `Runtime.getRuntime().halt(0)`, which bypasses ij1's `quit()` and
// therefore `Prefs.savePreferences()`. Back `IJ_Prefs.txt` up anyway.
//
// Writes four TSVs to a hardcoded path (the launcher swallows a `-D` whose value is
// an absolute Windows path), UTF-8 through an OutputStreamWriter because
// `FileWriter` writes windows-1252 and Fiji's menu labels are not all ASCII.
//
// PATHS ARE REDACTED IN THE `entry`, `arg` AND `origin` COLUMNS ONLY. The Fiji
// directory becomes `<fiji>` and the user's home `<home>`, because script-backed
// commands carry their own file paths and these files are committed. Labels are
// *not* redacted: `Start Animation [\]` contains a backslash, and normalising
// slashes across every column would corrupt it into `[/]`.
//
// One kind of label is redacted, and finding out why is what the first run was for:
// **`File ▸ Open Recent`'s rows are the absolute paths of the last fifteen files
// this person opened**, and on this machine that included a company drive with
// project and colleague names in it. Those rows are *user state* wearing a menu
// row's clothing — nothing about them is a fidelity target — so each becomes
// `<recent 1>`..`<recent N>` and the count is written to the env table, because a
// redaction that removes rows silently reads as a menu that is shorter than it is.

var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var Class = Java.type("java.lang.Class");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var KeyEvent = Java.type("java.awt.event.KeyEvent");
var AwtMenu = Java.type("java.awt.Menu");
var CheckboxMenuItem = Java.type("java.awt.CheckboxMenuItem");
var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");

var OUT = "F:/PyFiji/build/command-inventory";
var WATCHDOG_MS = 600000;

new File(OUT).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/command-inventory-log.txt"), "UTF-8");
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

// ---------------------------------------------------------------- writers
function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++) {
        // Tabs and newlines only. NOT whitespace generally: ij1 disambiguates
        // duplicate labels with a *trailing space* (`Text Image... ` in Import
        // against `Text Image...` in Save As), so trimming here would silently
        // merge eight distinct commands. The `trailing` column names each one.
        out.push(String(cols[i]).replace(/[\t\r\n]+/g, " "));
    }
    return out.join("\t");
}

var FIJI_DIR = "";
var HOME = "";
try { FIJI_DIR = String(IJ.getDirectory("imagej")).replace(/\\/g, "/").replace(/\/$/, ""); } catch (e) {}
try { HOME = String(System.getProperty("user.home")).replace(/\\/g, "/"); } catch (e) {}

// Only for columns that hold paths. `split().join()` rather than a regex, so a
// directory name with regex metacharacters in it cannot silently fail to redact.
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
function env(what, value) { envRows.push(tsv([what, value])); }

var menuRows = [tsv(["menu", "path", "label", "trailing", "kind", "enabled",
    "accel", "accel_shift", "entry", "klass", "arg", "origin", "iface", "super"])];
var orphanRows = [tsv(["label", "trailing", "entry", "klass", "arg", "origin",
    "iface", "super"])];
var keyRows = [tsv(["table", "code", "shift", "key_text", "label", "in_menubar",
    "has_command"])];

// ---------------------------------------------------------------- classification
var loader = null;
try { loader = IJ.getClassLoader(); } catch (e) { say("no plugin classloader: " + trace(e)); }

function forName(name) {
    // initialize=false: resolving the class must not run its static initialiser.
    // Some of Fiji's 900 would start threads or read files if it did.
    try { return Class.forName(name, false, loader); } catch (e) {}
    try { return Class.forName(name); } catch (e) {}
    return null;
}

var IFACES = [];
var IFACE_NAMES = ["ij.plugin.filter.ExtendedPlugInFilter",
                   "ij.plugin.filter.PlugInFilter",
                   "ij.plugin.frame.PlugInFrame",
                   "ij.plugin.PlugIn",
                   "ij.plugin.tool.PlugInTool"];   // `.tool.`, not `ij.plugin.`
for (var i = 0; i < IFACE_NAMES.length; i++) {
    var c = forName(IFACE_NAMES[i]);
    if (c === null) say("MISSING BASE TYPE " + IFACE_NAMES[i]);
    else IFACES.push([IFACE_NAMES[i].replace(/^.*\./, ""), c]);
}
env("base types resolved", IFACES.length + " of " + IFACE_NAMES.length);

function originOf(c) {
    try {
        var pd = c.getProtectionDomain();
        if (pd === null) return "NO_PROTECTION_DOMAIN";
        var cs = pd.getCodeSource();
        if (cs === null) return "BOOTSTRAP";
        var loc = path(cs.getLocation());
        var parts = loc.split("/");
        while (parts.length > 0 && parts[parts.length - 1] === "") parts.pop();
        return parts.length === 0 ? loc : parts[parts.length - 1];
    } catch (e) { return "NO_CODE_SOURCE"; }
}

// `Menus.getCommands()` values look like `ij.plugin.Commands("open")`, or a bare
// class name, or `ij.plugin.Macro_Runner("jar:file:/.../Foo.ijm")` for a script.
function splitEntry(entry) {
    var s = String(entry);
    var open = s.indexOf("(");
    if (open < 0) return [s, ""];
    var arg = s.substring(open + 1, s.lastIndexOf(")"));
    // ij1 writes the argument with double quotes in IJ_Props.txt and without them
    // in Menus.java; strip either form rather than guessing which door it came in.
    arg = arg.replace(/^["']/, "").replace(/["']$/, "");
    return [s.substring(0, open), arg];
}

var classified = 0, notLoaded = 0;
function classify(entry) {
    // -> [klass, arg, origin, iface, superclass]
    if (entry === null || String(entry) === "null" || String(entry) === "")
        return ["", "", "", "", ""];
    var pair = splitEntry(entry);
    var name = pair[0], arg = path(pair[1]);
    if (name === "") return ["", arg, "", "", ""];
    var c = forName(name);
    if (c === null) {
        notLoaded++;
        return [name, arg, "NOT_LOADED", "NOT_LOADED", ""];
    }
    classified++;
    var iface = "OTHER";
    for (var k = 0; k < IFACES.length; k++) {
        if (IFACES[k][1].isAssignableFrom(c)) { iface = IFACES[k][0]; break; }
    }
    var sup = "";
    try {
        var s = c.getSuperclass();
        if (s !== null) sup = String(s.getName());
    } catch (e) {}
    return [name, arg, originOf(c), iface, sup];
}

// ---------------------------------------------------------------- the walk
try {

var ij = IJ.getInstance();
if (ij === null) throw new java.lang.RuntimeException("no ImageJ instance");

env("fiji.version", IJ.getVersion());
env("java.version", System.getProperty("java.version"));
env("macros.path", path(Menus.getMacrosPath()));

var cmds = Menus.getCommands();
env("Menus.getCommands().size()", cmds.size());

// Every label the walk has seen, so the leftovers can be reported rather than lost:
// a command in the table with no row on screen is reachable only by macro or by the
// finder, which is a different kind of thing from a button.
var seen = {};
var leaves = 0, separators = 0, submenus = 0, noCommand = 0, redacted = 0;

// A leaf whose label is a file path is not menu structure. `File ▸ Open Recent`
// holds one per recently-opened file, and `Menus.getCommands()` has no entry for
// any of them, so they contribute nothing but the personal paths of whoever ran
// this. Both tests, not one: the submenu name is the rule, and the drive-letter or
// UNC form is the backstop for a row that arrives from somewhere else.
function isRecentFile(prefix, label) {
    return / > Open Recent$/.test(prefix)
        || /^[A-Za-z]:[\\\/]/.test(label)
        || /^\\\\/.test(label);
}

function accelOf(item) {
    try {
        var sc = item.getShortcut();
        if (sc === null) return ["", ""];
        return [sc.getKey(), sc.usesShiftModifier() ? "yes" : ""];
    } catch (e) { return ["ERR", ""]; }
}

function walk(top, menu, prefix) {
    var n = menu.getItemCount();
    for (var i = 0; i < n; i++) {
        var item;
        try { item = menu.getItem(i); } catch (e) { continue; }
        var label = String(item.getLabel());
        if (item instanceof AwtMenu) {
            submenus++;
            menuRows.push(tsv([top, prefix + " > " + label, label,
                /\s$/.test(label) ? "yes" : "", "submenu",
                item.isEnabled() ? "yes" : "no", "", "", "", "", "", "", "", ""]));
            walk(top, item, prefix + " > " + label);
            continue;
        }
        if (label === "-") {
            separators++;
            continue;
        }
        leaves++;
        if (isRecentFile(prefix, label)) {
            redacted++;
            menuRows.push(tsv([top, prefix + " > <recent " + redacted + ">",
                "<recent " + redacted + ">", "", "item",
                item.isEnabled() ? "yes" : "no", "", "", "NONE",
                "", "", "", "", ""]));
            continue;
        }
        seen[label] = true;
        var entry = cmds.get(label);
        if (entry === null) noCommand++;
        var cl = classify(entry);
        var ac = accelOf(item);
        var kind = (item instanceof CheckboxMenuItem) ? "checkbox" : "item";
        if (kind === "checkbox") {
            try { kind = item.getState() ? "checkbox:on" : "checkbox:off"; } catch (e) {}
        }
        menuRows.push(tsv([top, prefix + " > " + label, label,
            /\s$/.test(label) ? "yes" : "", kind,
            item.isEnabled() ? "yes" : "no",
            ac[0], ac[1],
            entry === null ? "NONE" : path(entry),
            cl[0], cl[1], cl[2], cl[3], cl[4]]));
    }
}

var mbar = ij.getMenuBar();
env("mbar.getMenuCount()", mbar.getMenuCount());
for (var m = 0; m < mbar.getMenuCount(); m++) {
    var top = mbar.getMenu(m);
    var topLabel = String(top.getLabel());
    say("menu " + m + ": " + topLabel);
    walk(topLabel, top, topLabel);
}
// setHelpMenu() calls add(), so Help is normally inside getMenuCount() — recorded
// so that an AWT build where it is not shows up as a row rather than as a silence.
try {
    var help = mbar.getHelpMenu();
    env("mbar.getHelpMenu()", help === null ? "null" : String(help.getLabel()));
} catch (e) { env("mbar.getHelpMenu()", "THREW " + trace(e)); }

// The image right-click menu: `Menus.getPopupMenu()`, which is a menu with no bar.
try {
    var popup = Menus.getPopupMenu();
    if (popup === null) env("Menus.getPopupMenu()", "null");
    else {
        say("popup menu: " + popup.getItemCount() + " items");
        walk("<popup>", popup, "<popup>");
        env("Menus.getPopupMenu()", popup.getItemCount() + " items");
    }
} catch (e) { env("Menus.getPopupMenu()", "THREW " + trace(e)); }

env("menu leaves", leaves);
env("recent-file leaves redacted", redacted);
env("separators", separators);
env("submenus", submenus);
env("leaves with no command-table entry", noCommand);
env("classes resolved", classified);
env("classes not loadable", notLoaded);

// ---------------------------------------------------------------- orphans
var keys = cmds.keys();
var orphans = 0;
while (keys.hasMoreElements()) {
    var label = String(keys.nextElement());
    if (seen[label] === true) continue;
    orphans++;
    var cl = classify(cmds.get(label));
    orphanRows.push(tsv([label, /\s$/.test(label) ? "yes" : "",
        path(cmds.get(label)), cl[0], cl[1], cl[2], cl[3], cl[4]]));
}
env("table entries with no menu row", orphans);

// ---------------------------------------------------------------- the keyboard
// Two tables, and they are not the same mechanism. `getShortcuts()` is what
// `ImageJ.keyPressed` consults, keyed by keyCode with +200 meaning shift;
// `getMacroShortcuts()` is the macro-installed set. A row's AWT MenuShortcut (the
// `^O` drawn in the menu) is the `accel` column above, and lives in the same
// Hashtable — so `in_menubar` says which of these is also a visible accelerator.
function dumpShortcuts(name, table) {
    if (table === null) { keyRows.push(tsv([name, "", "", "", "NULL TABLE", "", ""])); return 0; }
    var n = 0;
    var e = table.keys();
    while (e.hasMoreElements()) {
        var kc = e.nextElement();
        var code = Number(kc);
        var shift = code > 200;
        var base = shift ? code - 200 : code;
        var label = String(table.get(kc));
        var text = "";
        try { text = String(KeyEvent.getKeyText(base)); } catch (ex) { text = "ERR"; }
        keyRows.push(tsv([name, code, shift ? "yes" : "", text, label,
            seen[label] === true ? "yes" : "",
            cmds.get(label) === null ? "" : "yes"]));
        n++;
    }
    return n;
}
try {
    env("Menus.getShortcuts() size", dumpShortcuts("shortcuts", Menus.getShortcuts()));
} catch (e) { env("Menus.getShortcuts()", "THREW " + trace(e)); }
try {
    env("Menus.getMacroShortcuts() size",
        dumpShortcuts("macroShortcuts", Menus.getMacroShortcuts()));
} catch (e) { env("Menus.getMacroShortcuts()", "THREW " + trace(e)); }

} catch (e) {
    say("FAILED: " + trace(e));
    env("FAILED", trace(e));
}

// ---------------------------------------------------------------- out
writeTsv("command-inventory.tsv", menuRows);
writeTsv("command-inventory-orphans.tsv", orphanRows);
writeTsv("command-inventory-keys.tsv", keyRows);
writeTsv("command-inventory-env.tsv", envRows);
say("done");
logw.close();
Runtime.getRuntime().halt(0);
