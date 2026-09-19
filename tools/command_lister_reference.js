// ij1 1.54p reference for ij.plugin.CommandLister, under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/command_lister_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/command_lister_reference.js
//   .venv/Scripts/python.exe tools/command_lister_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes docs/wayfinder/command-lister-reference.tsv and command-lister-env.tsv.
//
// WHY THIS ORACLE NEVER CALLS THE TWO PUBLIC METHODS IT IS ABOUT
// ==============================================================
// `CommandLister.getShortcuts()` (:43-52) opens with `Menus.getShortcuts()`, and
// `Menus.java:80` is
//
//     private static int defaultFontSize = IJ.isWindows()?15:0;
//
// so asking that class anything initialises it. Worse, `getShortcuts` at `Menus.java:1349`
// is `return shortcuts;` with no lazy build at all — the field is declared at `:66` with no
// initialiser and filled by `addMenuBar` — so on a JVM where nothing built a menu bar the
// method behind this row returns **null** and `addShortcutsToVector`'s `shortcuts.keys()`
// throws NullPointerException. `getMacroShortcuts` (`:1355-1359`) is the lazy one of the
// pair and would have returned an empty table.
//
// So this file reaches `addShortcutsToVector` by reflection and hands it tables of its own.
// That measures `:54-76` for real — the +200 decode, KeyEvent.getKeyText, the case fold and
// the leading space are ij1's, executed — while `ij.Menus` is never touched. The env table
// records `menus.loaded`, read out of the class loader rather than asserted, so the claim is
// checkable and not a promise.
//
// WHERE THE WINDOW'S CONTENT COMES FROM
// =====================================
// `docs/wayfinder/command-inventory-keys.tsv`, which #115 measured off the team's running
// install: 57 `Menus.shortcuts` entries and one `Menus.macroShortcuts` entry, each with its
// key code and the command it names. Feeding those two tables through `addShortcutsToVector`
// in `getShortcuts`' own order, then through `listShortcuts`' `(macro)` pass (`:36-39`) and
// `showList`'s sort (`:79`), reproduces every line of the "Keyboard Shortcuts" window
// `command-effects.tsv:384` saw open — and stops one statement short of opening it.
var System = Java.type("java.lang.System");
var KeyEvent = Java.type("java.awt.event.KeyEvent");
var CommandLister = Java.type("ij.plugin.CommandLister");
var Prefs = Java.type("ij.Prefs");
var Hashtable = Java.type("java.util.Hashtable");
var Vector = Java.type("java.util.Vector");
var Arrays = Java.type("java.util.Arrays");
var JString = Java.type("java.lang.String");
var Integer = Java.type("java.lang.Integer");
var StringArray = Java.type("java.lang.String[]");
var FileInputStream = Java.type("java.io.FileInputStream");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var BufferedReader = Java.type("java.io.BufferedReader");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var KEYS = REPO + "/docs/wayfinder/command-inventory-keys.tsv";
var OUT = REPO + "/docs/wayfinder/command-lister-reference.tsv";
var ENV = REPO + "/docs/wayfinder/command-lister-env.tsv";

function step(msg) { System.out.println("[command-lister] " + msg); }

// The ambient state, read before anything else — #89's first rule. `ij.Prefs` is loaded
// here and `Prefs.load` is never called, which is what makes the `after` reading mean
// something.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
var IJPREFS_SIZE_BEFORE = IJPREFS_FIELD.get(null).size();

// `findLoadedClass` is `protected` on `ClassLoader` and answers without loading anything,
// which is the only way to ask *"did this run touch ij.Menus"* that is not itself a touch.
var LOADER = CommandLister.class.getClassLoader();
var M_FIND = Java.type("java.lang.ClassLoader").class
    .getDeclaredMethod("findLoadedClass", JString.class);
M_FIND.setAccessible(true);
function loaded(name) { return M_FIND.invoke(LOADER, name) !== null; }
var MENUS_LOADED_BEFORE = loaded("ij.Menus");

// `void addShortcutsToVector(Hashtable, Vector)` is package-private (`:54`), so this is how
// a caller outside `ij.plugin` reaches it. #432 established the precedent one member over:
// what costs ij1 a `setAccessible` costs nothing at all in the transcription.
var M_ADD = CommandLister.class.getDeclaredMethod(
    "addShortcutsToVector", Hashtable.class, Vector.class);
M_ADD.setAccessible(true);
var LISTER = new CommandLister();

var COLUMNS = ["group", "name", "input", "value", "note"];
var rows = [];
function row(r) {
    var cells = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = r[COLUMNS[i]];
        v = (v === undefined || v === null) ? "" : "" + v;
        // A tab inside a cell would split it and a newline would split the row, and this
        // table's cells carry both — every entry this class builds holds a tab, and the
        // multi-line cells are lists of them. Spelled `\t` and `\n` so the reference stays
        // one row per line and the survey can put them back.
        v = v.split("\t").join("\\t").split("\n").join("\\n");
        cells.push(v);
    }
    rows.push(cells.join("\t"));
}

// ------------------------------------------------------------------ 1. getKeyText
//
// Every key code `Menus.convertShortcutToCode` can return, plus `VK_CLOSE_BRACKET` which
// `Menus.java:236` passes directly, plus the two codes either side of the +200 window. This
// is the one line of the class Python cannot compute: `KeyEvent.getKeyText` reads
// `Toolkit.getProperty("AWT.<name>", "<default>")` out of the `sun.awt.resources.awt`
// bundle, so a localised JVM would legitimately contradict every multi-character answer
// here (`fiji_menubar.ACCEL_KEY_TEXT` carries the same caution for the same reason).
var KEYTEXT_CODES = [];
(function () {
    var c;
    for (c = 48; c <= 57; c++) KEYTEXT_CODES.push([c, "digit"]);
    for (c = 65; c <= 90; c++) KEYTEXT_CODES.push([c, "letter"]);
    KEYTEXT_CODES.push([93, "VK_CLOSE_BRACKET"]);
    for (c = 96; c <= 105; c++) KEYTEXT_CODES.push([c, "numpad digit"]);
    KEYTEXT_CODES.push([106, "VK_MULTIPLY"]);
    KEYTEXT_CODES.push([107, "VK_ADD"]);
    KEYTEXT_CODES.push([108, "VK_SEPARATER"]);
    KEYTEXT_CODES.push([109, "VK_SUBTRACT"]);
    KEYTEXT_CODES.push([110, "VK_DECIMAL"]);
    KEYTEXT_CODES.push([111, "VK_DIVIDE"]);
    for (c = 112; c <= 123; c++) KEYTEXT_CODES.push([c, "function key"]);
    // The +200 window's edges as `getKeyText` sees them *undecoded*, which is what `:59-62`
    // exists to prevent: 265 and 290 are shifted letters and this is the answer the method
    // would carry if the subtraction were not there. 264 and 291 are the codes either side,
    // where no subtraction happens and this answer is the one the entry really gets.
    KEYTEXT_CODES.push([264, "one below the +200 window: undecoded, and that is the entry"]);
    KEYTEXT_CODES.push([265, "first of the +200 window, undecoded — :59-62 prevents this"]);
    KEYTEXT_CODES.push([290, "last of the +200 window, undecoded — :59-62 prevents this"]);
    KEYTEXT_CODES.push([291, "one above the +200 window: undecoded, and that is the entry"]);
})();

for (var ki = 0; ki < KEYTEXT_CODES.length; ki++) {
    var code = KEYTEXT_CODES[ki][0];
    row({group: "keytext", name: "" + code, input: "" + code,
         value: "" + KeyEvent.getKeyText(code), note: KEYTEXT_CODES[ki][1]});
}
step("keytext: " + KEYTEXT_CODES.length + " codes");

// ------------------------------------------------------------------ 2. addShortcutsToVector
//
// One synthetic single-entry table per row, so the entry a code produces is attributable to
// that code and nothing else. A `Hashtable`'s enumeration order is unspecified (`:55`), which
// is exactly why these are one deep.
function oneEntry(code, command) {
    var t = new Hashtable();
    t.put(new Integer(code), command);
    var v = new Vector();
    M_ADD.invoke(LISTER, t, v);
    return v;
}

var ENTRY_CASES = [
    [90, "Undo", "a lower-case letter: 'Z' folded to 'z' at :64-71"],
    [290, "Channels Tool...", "the same letter shifted: +200 decoded at :59-62, case kept"],
    [265, "Select None", "first of the +200 window"],
    [290, "Channels Tool...", "last of the +200 window"],
    [264, "below the window", "one below: no decode, so getKeyText answers for 264 itself"],
    [291, "above the window", "one above: no decode"],
    [48, "*PNG...", "a digit: length 1 and outside 65-90, so :66 leaves it alone"],
    [57, "*recent commands", "a digit, and the command an install wrote"],
    [93, "Show All", "VK_CLOSE_BRACKET: two words, so :72-73 prefixes a space"],
    [112, "a function key row", "F1: multi-character, so it is prefixed too"],
    [123, "another function key", "F12"],
    [96, "a numpad row", "NumPad-0"],
    [111, "a numpad symbol", "NumPad /"],
    [74, "^Save As JPEG... [j]", "the team's one macroShortcuts entry"],
    [65, "", "an empty command: the tab is still written at :74"],
    [65, "A\tB", "a command holding a tab, which the entry format cannot distinguish"]
];

for (var ei = 0; ei < ENTRY_CASES.length; ei++) {
    var cse = ENTRY_CASES[ei];
    var v = oneEntry(cse[0], cse[1]);
    var got = [];
    for (var vi = 0; vi < v.size(); vi++) got.push("" + v.get(vi));
    row({group: "entry", name: "" + cse[0] + ":" + ei, input: cse[0] + "\t" + cse[1],
         value: got.join("\n"), note: cse[2]});
}
step("entry: " + ENTRY_CASES.length + " cases");

// ------------------------------------------------------------------ 3. the (macro) test
//
// `:37` is `shortcuts[i].contains("\t^")` on the **joined** entry, so it reads the first
// character of the *command* and not the table the entry came from — the two tables were
// merged into one Vector two methods ago and nothing carries the provenance.
var MACRO_CASES = [
    ["j\t^Save As JPEG... [j]", "a macro entry: ^ directly after the tab"],
    ["z\tUndo", "an ordinary entry"],
    [" Close Bracket\tShow All", "a spaced shortcut, ordinary command"],
    ["z\tUn^do", "a caret elsewhere in the command"],
    ["^\tUndo", "a caret as the shortcut text"],
    ["z\t^", "a command that is only a caret"]
];
for (var mi = 0; mi < MACRO_CASES.length; mi++) {
    var s = new JString(MACRO_CASES[mi][0]);
    row({group: "macrotag", name: "" + mi, input: MACRO_CASES[mi][0],
         value: "" + s.contains("\t^"), note: MACRO_CASES[mi][1]});
}
step("macrotag: " + MACRO_CASES.length + " cases");

// ------------------------------------------------------------------ 4. the sort
//
// `showList:79` is `Arrays.sort(list, String.CASE_INSENSITIVE_ORDER)` over the whole joined
// entry, tab included — so the comparator's treatment of the space `:73` prepends, of the
// tab, and of case is what decides the window's order.
var SORT_CASES = [
    [[" Close Bracket\tShow All", "a\tAlpha", "A\tBeta", "0\tZero"],
     "the leading space against a digit and a letter"],
    [["a\tAlpha", "A\tBeta"],
     "one letter, two cases: equal until the tab, so the commands decide"],
    [["z\tUndo", "Z\tChannels Tool..."],
     "the pair a shifted letter makes, in the order they are compared"],
    [["a\tb", "a\tB", "A\tb"],
     "ties the comparator calls equal keep Arrays.sort's order, which is stable"],
    [["j\t^Save As JPEG... [j] (macro)", "j\tInteractive Interpreter..."],
     "the caret against a letter, at the character after the tab"]
];
for (var si = 0; si < SORT_CASES.length; si++) {
    var src = SORT_CASES[si][0];
    var arr = Java.to(src, StringArray);
    Arrays.sort(arr, JString.CASE_INSENSITIVE_ORDER);
    var out = [];
    for (var ai = 0; ai < arr.length; ai++) out.push("" + arr[ai]);
    row({group: "sort", name: "" + si, input: src.join("\n"), value: out.join("\n"),
         note: SORT_CASES[si][1]});
}
step("sort: " + SORT_CASES.length + " cases");

// ------------------------------------------------------------------ 5. the window
//
// `listShortcuts` end to end, bar `new TextWindow`: the two tables the install measured,
// through `addShortcutsToVector` in `getShortcuts`' order (`:46`, then `:48`), through the
// `(macro)` pass, through the sort.
var shortcutsTable = new Hashtable();
var macroTable = new Hashtable();
var nShortcuts = 0, nMacro = 0;
(function () {
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(KEYS), "UTF-8"));
    var line = br.readLine();                      // the header
    while ((line = br.readLine()) !== null) {
        if (("" + line).length === 0) continue;
        // No trimming anywhere: two of these labels end in a space and `IJ_Props.txt` put
        // it there (`hotkeys.MENU_GAPS` says what a table written without it costs).
        var f = ("" + line).split("\t");
        var tbl = f[0], code = parseInt(f[1], 10), label = f[4];
        if (tbl === "shortcuts") { shortcutsTable.put(new Integer(code), label); nShortcuts++; }
        else if (tbl === "macroShortcuts") { macroTable.put(new Integer(code), label); nMacro++; }
    }
    br.close();
})();

var wv = new Vector();
M_ADD.invoke(LISTER, shortcutsTable, wv);          // getShortcuts:45-46
M_ADD.invoke(LISTER, macroTable, wv);              // getShortcuts:47-48
var window = [];
for (var wi = 0; wi < wv.size(); wi++) {
    var entry = new JString("" + wv.get(wi));
    if (entry.contains("\t^")) entry = entry + " (macro)";   // listShortcuts:37-38
    window.push("" + entry);
}
var warr = Java.to(window, StringArray);
Arrays.sort(warr, JString.CASE_INSENSITIVE_ORDER);           // showList:79
for (var li = 0; li < warr.length; li++) {
    row({group: "window", name: "" + li, input: "", value: "" + warr[li],
         note: li === 0 ? "the first line the window draws" : ""});
}
step("window: " + warr.length + " lines from " + nShortcuts + " shortcuts and " +
     nMacro + " macroShortcuts");

// ------------------------------------------------------------------ 6. the headings
//
// Not derived — the two literal arguments `listShortcuts` and `listCommands` pass to
// `showList`, and the window geometry. Recorded so the transcription's constants have an
// oracle rather than a reading.
row({group: "literal", name: "shortcuts.title", input: ":40", value: "Keyboard Shortcuts",
     note: "listShortcuts' showList title"});
row({group: "literal", name: "shortcuts.headings", input: ":40", value: "Shortcut\tCommand",
     note: "listShortcuts' showList headings"});
row({group: "literal", name: "commands.title", input: ":31", value: "Commands",
     note: "listCommands' showList title — and no menu row reaches it"});
row({group: "literal", name: "commands.headings", input: ":31", value: " \tCommand\tPlugin",
     note: "listCommands' headings: the first column is one space"});
row({group: "literal", name: "macro.suffix", input: ":38", value: " (macro)",
     note: "appended, leading space included"});
row({group: "literal", name: "window.width", input: ":83", value: "600", note: ""});
row({group: "literal", name: "window.height", input: ":83", value: "500", note: ""});

// ------------------------------------------------------------------ write
var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write(COLUMNS.join("\t") + "\n");
for (var ri = 0; ri < rows.length; ri++) {
    w.write(rows[ri] + "\n");
    w.flush();
}
w.close();

var IJPREFS_SIZE_AFTER = IJPREFS_FIELD.get(null).size();
var MENUS_LOADED_AFTER = loaded("ij.Menus");

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("prefs.ijPrefsSizeBefore", IJPREFS_SIZE_BEFORE);
envRow("prefs.ijPrefsSizeAfter", IJPREFS_SIZE_AFTER);
envRow("prefs.loaded", IJPREFS_SIZE_AFTER > 0);
envRow("menus.loadedBefore", MENUS_LOADED_BEFORE);
envRow("menus.loaded", MENUS_LOADED_AFTER);
envRow("keys.shortcuts", nShortcuts);
envRow("keys.macroShortcuts", nMacro);
envRow("window.lines", warr.length);
envRow("rows", rows.length);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var envi = 0; envi < env.length; envi++) {
    we.write(env[envi] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("prefs: ijPrefs " + IJPREFS_SIZE_BEFORE + " -> " + IJPREFS_SIZE_AFTER +
     " entries, so the run " + (IJPREFS_SIZE_AFTER > 0 ? "DID" : "did NOT") +
     " load this machine's preferences");
step("ij.Menus " + (MENUS_LOADED_AFTER ? "WAS" : "was NOT") + " loaded");

System.exit(0);
