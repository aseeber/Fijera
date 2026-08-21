// Every button and menu the team's Fiji actually has, and what backs each one.
//
// Run inside Fiji (docs/agents/measuring.md technique 1):
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/command_inventory.js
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
// SEPARATORS ARE ROWS (#65). The first version did `if (label === "-") continue;`
// and wrote the count to the env table instead — so the asset carried a separator
// *total* and never a separator *position*, and two later documents asserted from
// it that `File ▸ Open Samples` has no separators when it has three. A filter in
// the walk becomes a silence in the output. Every structural item is a row now:
// `kind` is one of `item`, `checkbox:on`, `checkbox:off`, `separator`, `submenu`,
// and `idx` is its 0-based position inside its own menu, which is what makes the
// position of a separator a measurement rather than an absence.
//
// NESTING IS RECOVERABLE FROM FOUR COLUMNS, not from open/close markers: `path`
// names the containing menu, `depth` how deep it sits, `idx` where in its parent,
// and `n_items` — on a `submenu` row — how many items that submenu holds. A
// close marker would carry nothing those four do not, and `n_items` additionally
// gives every submenu a count to be asserted against.
//
// WHICH MECHANISM MADE EACH ROW is answered per row in `generator`, and
// `generator_by` says **oracle** or **rule**, because they are not the same claim:
//
//   oracle  the running instance was asked and answered. `getJarFileForMenuEntry`
//           (`Menus.java:727`) names the jar whose `plugins.config` installed the
//           row; `Prefs.props`' own keys name the `IJ_Props.txt` line that did;
//           and `getActionCommand()` differing from the label is what marks a
//           `Help ▸ Examples` row, because `addExample` sets it to a *filename*
//           (`Menus.java:406-411`).
//   rule    derived from the command-table value here, not asked of ij1: a
//           `LutLoader` argument under `luts/`, a `Macro_Runner` path, a
//           `command:`/`script:` name Fiji's legacy bridge registered, or none of
//           the above — which leaves an `addPlugInItem`/`addSubMenu` call in
//           `Menus.java` as the only remaining author.
//
// Writes five TSVs to a hardcoded path (the launcher swallows a `-D` whose value is
// an absolute Windows path), UTF-8 through an OutputStreamWriter because
// `FileWriter` writes windows-1252 and Fiji's menu labels are not all ASCII.
//
// PATHS ARE REDACTED IN THE `entry`, `arg`, `origin`, `jar`, `action` AND
// `props_value` COLUMNS ONLY. The Fiji directory becomes `<fiji>` and the user's
// home `<home>`, because script-backed commands carry their own file paths and
// these files are committed. Labels are *not* redacted: `Start Animation [\]`
// contains a backslash, and normalising slashes across every column would corrupt
// it into `[/]`.
//
// One kind of label is redacted, and finding out why is what the first run was for:
// **`File ▸ Open Recent`'s rows are the absolute paths of the last fifteen files
// this person opened**, and on this machine that included a company drive with
// project and colleague names in it. Those rows are *user state* wearing a menu
// row's clothing — nothing about them is a fidelity target — so each becomes
// `<recent 1>`..`<recent N>` and the count is written to the env table, because a
// redaction that removes rows silently reads as a menu that is shorter than it is.
//
// And no Nashorn stack trace reaches a committed column — it names this script's
// absolute path, which is a redaction leak that arrives looking like a diagnostic.
// `safe(e)` is the exception's own `toString`; the full trace goes to the log file,
// which is written under `build/` and is not committed.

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
var Prefs = Java.type("ij.Prefs");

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

var menuRows = [tsv(["menu", "path", "idx", "depth", "label", "trailing", "kind",
    "n_items", "enabled", "accel", "accel_shift", "accel_text", "action",
    "generator", "generator_by", "jar", "props_key", "props_value",
    "entry", "klass", "arg", "origin", "iface", "super"])];
var orphanRows = [tsv(["label", "trailing", "generator", "generator_by", "jar",
    "props_key", "entry", "klass", "arg", "origin", "iface", "super"])];
var keyRows = [tsv(["table", "code", "shift", "key_text", "label", "in_menubar",
    "has_command"])];
var propRows = [tsv(["key", "value"])];

// ---------------------------------------------------------------- reflection
// Two of the four provenance oracles are private statics, and one of them is a
// `Properties` with a *defaults* parent — see `props()` below, which is the one
// place a wrong enumerator would leak user state.
function staticField(cls, name) {
    try {
        var f = cls.class.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    } catch (e) {
        say("cannot read static " + name + ": " + trace(e));
        return null;
    }
}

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
// MOST-SPECIFIC-FIRST, and `classify` below depends on it: it takes the first
// `isAssignableFrom` match and stops. Two chains interleaved, not one -- measured,
// `PlugInFilter` is *not* assignable to `PlugIn`, so ij1 has two plugin contracts and
// this list orders within each.
//
// The six names are DERIVED rather than chosen, and `tools/class_census.py` is where
// that is asserted: `derive_bases` takes the jar types under either root that have a
// descendant -- exactly these six -- and `--check` fails if this list is not that set
// in a valid order. So an omission or a misordering is caught offline, in the census,
// rather than by somebody reading the list.
//
// IT READ FIVE NAMES IN THE WRONG ORDER UNTIL #170, and both halves are #152's claim
// 6. `ij.plugin.frame.PlugInDialog` was absent, so its four subclasses filed as plain
// `PlugIn` on six menu rows -- it and `PlugInFrame` declare an identical interface
// list and differ only in extending `java.awt.Dialog`, which
// `tests/test_class_census.py`'s `test_the_two_frame_base_classes_are_twins_apart_from_their_awt_base`
// measures out of the jar and `docs/wayfinder/command-inventory.md` explains. And
// `ij.plugin.tool.PlugInTool` sat *after* `ij.plugin.PlugIn`, which every tool
// implements, so the fifth entry was unreachable and no row of the 1274 ever carried
// it. That half was latent: ij1's six tool classes install on the toolbar and back no
// menu row, so fixing the order moved nothing.
var IFACE_NAMES = ["ij.plugin.filter.ExtendedPlugInFilter",
                   "ij.plugin.filter.PlugInFilter",
                   "ij.plugin.frame.PlugInFrame",
                   "ij.plugin.frame.PlugInDialog",
                   "ij.plugin.tool.PlugInTool",    // `.tool.`, not `ij.plugin.`
                   "ij.plugin.PlugIn"];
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
    // Fiji's legacy bridge registers a SciJava command or script under a name, not
    // a class: `command:net.imagej.Foo` has no class to resolve and asking for one
    // reports NOT_LOADED, which reads as a measurement failure when it is the
    // answer. Name the shape instead.
    if (/^(command|script):/.test(name)) return [name, arg, "NO_CLASS", "NO_CLASS", ""];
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
env("plugins.path", path(Menus.getPlugInsPath()));

var cmds = Menus.getCommands();
env("Menus.getCommands().size()", cmds.size());

// ------------------------------------------------ oracle 1: IJ_Props.txt's rows
// `Prefs.props = new Properties(ijPrefs)` (`Prefs.java:208`) — `IJ_Props.txt`
// loaded over `IJ_Prefs.txt` **as its defaults parent**. So `propertyNames()`
// would enumerate the user's preferences too, and this file is committed: use
// `keys()`, which is the Hashtable's own and sees only what `props.load` put
// there. Getting that wrong is a redaction leak, not a miscount.
var propsByLabel = {};
var nProps = 0;
var props = staticField(Prefs, "props");
if (props === null) {
    env("Prefs.props", "UNREADABLE - props_key columns are empty, not absent");
} else {
    var pk = props.keys();
    while (pk.hasMoreElements()) {
        var key = String(pk.nextElement());
        var val = String(props.get(key));
        nProps++;
        propRows.push(tsv([key, path(val)]));
        // `addPluginItem`'s own split: `lastIndexOf(',')` divides label from class
        // name and `substring(1, lastComma-1)` strips the quotes
        // (`Menus.java:523-526`). Then a trailing `[x]` is a shortcut ij1 removes
        // from the label, so a menu row can match either spelling — index both,
        // and let `props_value` carry the raw line so any mismatch is auditable.
        if (val.charAt(0) !== '"') continue;
        var lastComma = val.lastIndexOf(",");
        if (lastComma <= 0) continue;
        var label = val.substring(1, lastComma - 1);
        var forms = [label];
        var m = /^(.*)\[[^\[\]]*\]$/.exec(label);
        if (m !== null) forms.push(m[1]);
        for (var fi = 0; fi < forms.length; fi++) {
            var f = forms[fi];
            // A label can come from more than one props line — eleven of the
            // fifteen labels appearing at two paths are the popup repeating a
            // menu row. Keep every key rather than the last one.
            if (propsByLabel[f] === undefined) propsByLabel[f] = [key, val];
            else propsByLabel[f] = [propsByLabel[f][0] + "|" + key, propsByLabel[f][1]];
        }
    }
}
env("Prefs.props entries (IJ_Props.txt)", nProps);
env("Prefs.props labels indexed", (function () {
    var n = 0; for (var k in propsByLabel) n++; return n;
})());

// ------------------------------------------------ oracle 2: the plugin jars
// `Menus.getJarFileForMenuEntry` (`:727`) reads `instance.menuEntry2jarFile`,
// which `installJarPlugin` fills as it installs each `plugins.config` line. It
// returns null when the instance is null, so a null answer for *every* row is a
// different fact from a null answer for one — count them.
var jarHits = 0, jarProbe = "UNTESTED";
try {
    jarProbe = String(Menus.getJarFileForMenuEntry("Bio-Formats Importer"));
} catch (e) { jarProbe = "THREW " + safe(e); }
env("getJarFileForMenuEntry probe (Bio-Formats Importer)", path(jarProbe));

function jarOf(label) {
    try {
        var j = Menus.getJarFileForMenuEntry(label);
        if (j === null) return "";
        jarHits++;
        return path(j);
    } catch (e) { return "ERR"; }
}

// ------------------------------------------------ what made this row
// `generator_by` is the honest half. Two of these five ask the running instance
// and three read the command-table value the walk already has.
function generatorOf(prefix, label, action, entry, jar, propsKey) {
    if (/ > Open Recent$/.test(prefix)) return ["recent", "rule"];
    if (jar !== "" && jar !== "ERR") return ["jar", "oracle"];
    // `addExample` is the only author in the tree that sets an action command to
    // something other than the label (`Menus.java:406-411`), and it sets it to the
    // script's filename. So action != label IS the examples oracle.
    if (action !== "" && action !== label) return ["examples", "oracle"];
    if (propsKey !== "") return ["props", "oracle"];
    var e = entry === null ? "" : String(entry);
    if (/^(command|script):/.test(e)) return ["scijava", "rule"];
    if (/^ij\.plugin\.LutLoader\(/.test(e)) return ["luts", "rule"];
    if (/^ij\.plugin\.Macro_Runner\(/.test(e)) return ["macros", "rule"];
    if (e === "") return ["none", "rule"];
    return ["ij1-source", "rule"];
}

// Every label the walk has seen, so the leftovers can be reported rather than lost:
// a command in the table with no row on screen is reachable only by macro or by the
// finder, which is a different kind of thing from a button.
var seen = {};
var leaves = 0, separators = 0, submenus = 0, noCommand = 0, redacted = 0;
var genCounts = {};
function countGen(g) { genCounts[g] = (genCounts[g] === undefined ? 0 : genCounts[g]) + 1; }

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

// Three columns, because they are three different things. `accel` is the key code
// the peer is given, `accel_shift` whether `MenuShortcut` carries the shift bit,
// and `accel_text` what AWT renders from the pair — `MenuShortcut.toString()`
// resolves the menu modifier through the toolkit, which is the string #20 pinned
// `fiji_menubar.accelerator_text` against.
function accelOf(item) {
    try {
        var sc = item.getShortcut();
        if (sc === null) return ["", "", ""];
        var text = "";
        try { text = String(sc.toString()); } catch (e2) { text = "ERR"; }
        return [sc.getKey(), sc.usesShiftModifier() ? "yes" : "", text];
    } catch (e) { return ["ERR", "", ""]; }
}

// `getActionCommand()` defaults to the label when nothing set one, so it is only
// worth a column where it differs — which is exactly the examples rows.
function actionOf(item, label) {
    try {
        var a = item.getActionCommand();
        if (a === null) return "";
        var s = String(a);
        return s === label ? "" : path(s);
    } catch (e) { return "ERR"; }
}

function row(top, prefix, idx, depth, label, kind, nItems, item,
             accel, action, generator, jar, propsKey, propsValue, entry, cl) {
    menuRows.push(tsv([top, prefix, idx, depth, label,
        /\s$/.test(label) ? "yes" : "", kind, nItems,
        item === null ? "" : (item.isEnabled() ? "yes" : "no"),
        accel[0], accel[1], accel[2], action,
        generator[0], generator[1], jar, propsKey, propsValue,
        entry, cl[0], cl[1], cl[2], cl[3], cl[4]]));
}

var NO_ACCEL = ["", "", ""];
var NO_CLASS = ["", "", "", "", ""];

function walk(top, menu, prefix, depth) {
    var n = menu.getItemCount();
    for (var i = 0; i < n; i++) {
        var item;
        try { item = menu.getItem(i); } catch (e) { continue; }
        var label = String(item.getLabel());

        if (item instanceof AwtMenu) {
            submenus++;
            var count = 0;
            try { count = item.getItemCount(); } catch (e) { count = -1; }
            row(top, prefix + " > " + label, i, depth, label, "submenu", count,
                item, NO_ACCEL, "", ["submenu", ""], "", "", "", "", NO_CLASS);
            walk(top, item, prefix + " > " + label, depth + 1);
            continue;
        }

        // A separator is a row now, and its `idx` is the whole point of it.
        if (label === "-") {
            separators++;
            row(top, prefix + " > -", i, depth, "-", "separator", "",
                item, NO_ACCEL, "", ["separator", ""], "", "", "", "", NO_CLASS);
            continue;
        }

        leaves++;
        if (isRecentFile(prefix, label)) {
            redacted++;
            countGen("recent");
            row(top, prefix + " > <recent " + redacted + ">", i, depth,
                "<recent " + redacted + ">", "item", "", item, NO_ACCEL, "",
                ["recent", "rule"], "", "", "", "NONE", NO_CLASS);
            continue;
        }

        seen[label] = true;
        var entry = cmds.get(label);
        if (entry === null) noCommand++;
        var cl = classify(entry);
        var ac = accelOf(item);
        var action = actionOf(item, label);
        var jar = jarOf(label);
        var p = propsByLabel[label];
        var propsKey = p === undefined ? "" : p[0];
        var propsValue = p === undefined ? "" : path(p[1]);
        var gen = generatorOf(prefix, label, action, entry, jar, propsKey);
        countGen(gen[0]);

        var kind = (item instanceof CheckboxMenuItem) ? "checkbox" : "item";
        if (kind === "checkbox") {
            try { kind = item.getState() ? "checkbox:on" : "checkbox:off"; } catch (e) {}
        }
        row(top, prefix + " > " + label, i, depth, label, kind, "", item,
            ac, action, gen, jar, propsKey, propsValue,
            entry === null ? "NONE" : path(entry), cl);
    }
}

var mbar = ij.getMenuBar();
env("mbar.getMenuCount()", mbar.getMenuCount());
for (var m = 0; m < mbar.getMenuCount(); m++) {
    var top = mbar.getMenu(m);
    var topLabel = String(top.getLabel());
    say("menu " + m + ": " + topLabel + " (" + top.getItemCount() + " items)");
    env("top menu " + m + " " + topLabel, top.getItemCount() + " items");
    walk(topLabel, top, topLabel, 1);
}
// setHelpMenu() calls add(), so Help is normally inside getMenuCount() — recorded
// so that an AWT build where it is not shows up as a row rather than as a silence.
try {
    var help = mbar.getHelpMenu();
    env("mbar.getHelpMenu()", help === null ? "null" : String(help.getLabel()));
} catch (e) { env("mbar.getHelpMenu()", "THREW " + safe(e)); }

// The image right-click menu: `Menus.getPopupMenu()`, which is a menu with no bar.
// PyFiji has no popup surface at all, so this is the only reference for it.
try {
    var popup = Menus.getPopupMenu();
    if (popup === null) env("Menus.getPopupMenu()", "null");
    else {
        say("popup menu: " + popup.getItemCount() + " items");
        walk("<popup>", popup, "<popup>", 1);
        env("Menus.getPopupMenu()", popup.getItemCount() + " items");
    }
} catch (e) { env("Menus.getPopupMenu()", "THREW " + safe(e)); }

env("menu leaves", leaves);
env("recent-file leaves redacted", redacted);
env("separator rows", separators);
env("submenus", submenus);
env("leaves with no command-table entry", noCommand);
env("classes resolved", classified);
env("classes not loadable", notLoaded);
env("getJarFileForMenuEntry non-null", jarHits);
for (var g in genCounts) env("generator " + g, genCounts[g]);

// ------------------------------------------------ Help > Examples, counted here
// The map's accounting had ~81 rows against "86 addExample calls"; the source has
// **85** calls plus one `CheckboxMenuItem`, and `grep -c 'addExample('` counts the
// method's own declaration as the 86th. Count what is on screen so the asset
// settles it rather than a grep.
var exLeaves = 0, exSubs = 0, exSeps = 0, exActions = 0;
for (var r = 1; r < menuRows.length; r++) {
    var f = String(menuRows[r]).split("\t");
    if (!/^Help > Examples/.test(f[1])) continue;
    if (f[6] === "submenu") exSubs++;
    else if (f[6] === "separator") exSeps++;
    else {
        exLeaves++;
        if (f[13] === "examples") exActions++;
    }
}
env("Help > Examples leaves", exLeaves);
env("Help > Examples submenus", exSubs);
env("Help > Examples separators", exSeps);
env("Help > Examples rows with an addExample filename", exActions);

// ------------------------------------------------ the counters ij1 keeps itself
// `getPluginCount()`/`getMacroCount()` are instance methods over private statics,
// so Nashorn cannot call them and the fields are the readable end (measuring.md).
env("Menus.nPlugins", staticField(Menus, "nPlugins"));
env("Menus.nMacros", staticField(Menus, "nMacros"));
env("Menus.userPluginsIndex", staticField(Menus, "userPluginsIndex"));
env("Menus.setMenuBarCount", Menus.setMenuBarCount);
function sizeOf(v) { return v === null ? "UNREADABLE" : v.size(); }
env("Menus.jarFiles size", sizeOf(staticField(Menus, "jarFiles")));
env("Menus.macroFiles size", sizeOf(staticField(Menus, "macroFiles")));
env("Menus.pluginsPrefs size", sizeOf(staticField(Menus, "pluginsPrefs")));
// `menuSeparators` keys the auto separator ij1 inserts before the first user
// plugin in a Plugins submenu (`addPluginSeparatorIfNeeded`, `:701-712`), so its
// size is how many menus took one.
env("Menus.menuSeparators size", sizeOf(staticField(Menus, "menuSeparators")));

// ---------------------------------------------------------------- orphans
var keys = cmds.keys();
var orphans = 0;
while (keys.hasMoreElements()) {
    var label = String(keys.nextElement());
    if (seen[label] === true) continue;
    orphans++;
    var oEntry = cmds.get(label);
    var cl = classify(oEntry);
    var oJar = jarOf(label);
    var op = propsByLabel[label];
    var oKey = op === undefined ? "" : op[0];
    var oGen = generatorOf("", label, "", oEntry, oJar, oKey);
    orphanRows.push(tsv([label, /\s$/.test(label) ? "yes" : "",
        oGen[0], oGen[1], oJar, oKey,
        path(oEntry), cl[0], cl[1], cl[2], cl[3], cl[4]]));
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
} catch (e) { env("Menus.getShortcuts()", "THREW " + safe(e)); }
try {
    env("Menus.getMacroShortcuts() size",
        dumpShortcuts("macroShortcuts", Menus.getMacroShortcuts()));
} catch (e) { env("Menus.getMacroShortcuts()", "THREW " + safe(e)); }

} catch (e) {
    say("FAILED: " + trace(e));
    env("FAILED", safe(e));
}

// ---------------------------------------------------------------- out
writeTsv("command-inventory.tsv", menuRows);
writeTsv("command-inventory-orphans.tsv", orphanRows);
writeTsv("command-inventory-keys.tsv", keyRows);
writeTsv("command-inventory-props.tsv", propRows);
writeTsv("command-inventory-env.tsv", envRows);
say("done");
logw.close();
Runtime.getRuntime().halt(0);
