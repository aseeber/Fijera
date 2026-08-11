// What the team's IJ_Prefs.txt actually DOES to a running Fiji.
//
// Run inside Fiji (docs/agents/measuring.md technique 1):
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/prefs_reference.js
//
// The output path is hardcoded rather than passed as -Dkey=value: the launcher
// swallowed a -D whose value was an absolute Windows path, and the script then
// ran to a null filename and blocked. undo_reference.js does the same.
//
// Reading the file tells you what is in it. This tells you the value in force
// after ij1 has loaded it -- which is a different thing wherever a load line is
// commented out, a default is derived from another preference, or IJ_Props.txt
// shadows a key. Every line is printed as `name: value` so the test suite can
// parse it; the committed output is docs/wayfinder/prefs-reference.txt.
//
// Writes nothing: exits through Runtime.halt(0), which bypasses ij1's quit()
// and therefore its Prefs.savePreferences(). Back the real file up anyway.

// Java.type, not importClass: Fiji's Nashorn runs without the mozilla_compat
// shim, so `importClass(ij.IJ)` dies with `"ij" is not defined`.
var System = Java.type("java.lang.System");
var FileWriter = Java.type("java.io.FileWriter");
var JFile = Java.type("java.io.File");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var Modifier = Java.type("java.lang.reflect.Modifier");
var JString = Java.type("java.lang.String");
var JInteger = Java.type("java.lang.Integer");
var IJ = Java.type("ij.IJ");
var Prefs = Java.type("ij.Prefs");
var Menus = Java.type("ij.Menus");
var Roi = Java.type("ij.gui.Roi");
var Toolbar = Java.type("ij.gui.Toolbar");
var ImageCanvas = Java.type("ij.gui.ImageCanvas");
var FileSaver = Java.type("ij.io.FileSaver");
var Animator = Java.type("ij.plugin.Animator");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var FloatBlitter = Java.type("ij.process.FloatBlitter");
var ImageConverter = Java.type("ij.process.ImageConverter");

var OUT = "F:/PyFiji/build/prefs-reference";
var out = [];

// Every value goes through the home directory's name on the way out, not just the one
// that is obviously a directory. `prefs_dir` is `~/.imagej` and a *preference value*
// can hold a path too — measuring.md's own note that a leak arrives inside a value the
// command wrote. `docs/wayfinder/prefs-reference.txt` carried the account name for four
// tickets on the strength of one line that read as a directory rather than as a person.
//
// Both slash spellings, and no normalising: `user.home` and `Prefs.getPrefsDir()` both
// come back with backslashes on Windows, and rewriting the separators would change
// every other value in the file for a cosmetic reason. `split().join()` rather than a
// regex, because a home directory holding a regex metacharacter must not silently fail
// to redact.
var HOME = String(System.getProperty("user.home"));
var HOME_FWD = HOME.replace(/\\/g, "/");

function redactHome(v) {
    var s = String(v);
    if (HOME.length > 3) s = s.split(HOME).join("<home>");
    if (HOME_FWD.length > 3) s = s.split(HOME_FWD).join("<home>");
    return s;
}

function say(k, v) { out.push(k + ": " + redactHome(v)); }

// A watchdog, in case anything below blocks on the event thread.
new Thread(function () {
    Thread.sleep(90000);
    System.err.println("WATCHDOG: 90 s elapsed, halting");
    Runtime.getRuntime().halt(3);
}).start();

try {

// ---------------------------------------------------------------------------
// 1. Which files were loaded, and does props really chain to ijPrefs?
// ---------------------------------------------------------------------------
say("prefs_dir", Prefs.getPrefsDir());
say("custom_prefs_path", "" + Prefs.getCustomPrefsPath());   // null unless cwd/ImageJ dir
say("custom_props_path", "" + Prefs.getCustomPropsPath());

// ijPrefs and props are package-private statics. Reflection reaches both, and
// their sizes separate "IJ_Prefs.txt keys" from "IJ_Props.txt keys".
function field(cls, name) {
    var f = cls.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(null);
}
var ijPrefs = field(Prefs.class, "ijPrefs");
var props = field(Prefs.class, "props");
say("ijPrefs_size", ijPrefs.size());              // the team's file
say("props_own_size", props.size());              // IJ_Props.txt only, no chain
// The chain: prefs.options exists ONLY in IJ_Prefs.txt, and getInt reads props.
// A non -1 answer proves `props = new Properties(ijPrefs)` is a live fallback.
say("chain_proof_getInt_prefs.options", Prefs.getInt("prefs.options", -1));
say("chain_proof_props_getProperty", "" + props.getProperty("prefs.options"));
// And the reverse: an IJ_Props.txt key is NOT visible through the dotted API.
say("dotted_api_sees_props_key", "" + Prefs.get("images.location", "<absent>"));

// ---------------------------------------------------------------------------
// 2. Every public static field of Prefs, with its value in force.
//    This is the bitfield's real effect: a bit whose load line is commented
//    out shows its declared value here, not the file's bit.
// ---------------------------------------------------------------------------
var fields = Prefs.class.getFields();
var names = [];
for (var i = 0; i < fields.length; i++) {
    var f = fields[i];
    if (!Modifier.isStatic(f.getModifiers())) continue;
    var t = f.getType().getName();
    if (t != "boolean" && t != "int" && t != "double") continue;
    if (Modifier.isFinal(f.getModifiers())) continue;   // constants, not settings
    names.push(f.getName());
}
names.sort();
for (var i = 0; i < names.length; i++) {
    var f = Prefs.class.getField(names[i]);
    say("Prefs." + names[i], "" + f.get(null));
}

// ---------------------------------------------------------------------------
// 3. Effective values of the behaviour keys, through each owner's own getter.
// ---------------------------------------------------------------------------
function hex(c) {
    return "#" + JString.format("%02X%02X%02X",
        new JInteger(c.getRed()), new JInteger(c.getGreen()),
        new JInteger(c.getBlue()));
}
say("Roi.getColor", hex(Roi.getColor()));
say("ImageCanvas.getShowAllColor", hex(ImageCanvas.getShowAllColor()));
say("Toolbar.getForegroundColor", hex(Toolbar.getForegroundColor()));
say("Toolbar.getBackgroundColor", hex(Toolbar.getBackgroundColor()));
say("Analyzer.getMeasurements", Analyzer.getMeasurements());
say("Analyzer.precision", Analyzer.precision);
say("Menus.getFontSize", Menus.getFontSize());
say("FileSaver.getJpegQuality", FileSaver.getJpegQuality());
say("Animator.getFrameRate", Animator.getFrameRate());
say("FloatBlitter.divideByZeroValue", FloatBlitter.divideByZeroValue);
say("Prefs.getGuiScale", Prefs.getGuiScale());
say("ImageConverter.getDoScaling", ImageConverter.getDoScaling());

// The dotted keys, read the way their owners read them.
say("dotted.zproject.method", Prefs.get("zproject.method", -1));
say("dotted.resizer.zero", Prefs.get("resizer.zero", false));
say("dotted.threshold.mode", Prefs.get("threshold.mode", -1));
say("dotted.threshold.dark", Prefs.get("threshold.dark", false));
say("dotted.threshold.no-reset", Prefs.get("threshold.no-reset", false));
say("dotted.threshold.raw", Prefs.get("threshold.raw", false));

// ---------------------------------------------------------------------------
// 4. What the four plugin00-03 keys did to the menu bar. These are the only
//    keys in the file that ADD a menu row and bind a key, so they are the only
//    ones whose effect is visible in a screenshot.
// ---------------------------------------------------------------------------
var mb = Menus.getMenuBar();
var shortcutsMenu = null;
for (var i = 0; i < mb.getMenuCount(); i++) {
    var m = mb.getMenu(i);
    if (m.getLabel() != "Plugins") continue;
    for (var j = 0; j < m.getItemCount(); j++) {
        var it = m.getItem(j);
        if (it.getLabel() == "Shortcuts") shortcutsMenu = it;
    }
}
if (shortcutsMenu == null) {
    say("shortcuts_menu", "NOT FOUND");
} else {
    say("shortcuts_item_count", shortcutsMenu.getItemCount());
    for (var j = 0; j < shortcutsMenu.getItemCount(); j++) {
        var it = shortcutsMenu.getItem(j);
        var sc = it.getShortcut();
        say("shortcuts_item" + j,
            it.getLabel() + " | shortcut=" + (sc == null ? "none" : "" + sc));
    }
}
// The command each hotkey label runs, out of the plugins table.
var table = Menus.getCommands();
var labels = ["*Z Project...", "*Tile", "*PNG...", "*recent commands"];
for (var i = 0; i < labels.length; i++)
    say("command[" + labels[i] + "]", "" + table.get(labels[i]));
say("menu_command_count", table.size());

} catch (e) {
    say("ERROR", e);
}

var text = out.join("\n");
System.out.println("=== BEGIN PREFS REFERENCE ===");
System.out.println(text);
System.out.println("=== END PREFS REFERENCE ===");
new JFile(OUT).mkdirs();
var w = new FileWriter(OUT + "/prefs-reference.txt", false);
w.write("# Fiji " + IJ.getVersion() + " -- the team's IJ_Prefs.txt, in force\n");
w.write(text + "\n");
w.close();
System.out.flush();
Runtime.getRuntime().halt(0);
