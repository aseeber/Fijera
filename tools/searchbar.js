// Measure Fiji's two injected status-bar widgets, for
// https://github.com/aseeber/PyFiji/issues/15.
//
// #8 captured their geometry and the search field's placeholder text and stopped
// there, so four things this ticket needs have never been measured: the field's
// own font and frame, the results popup it opens, the Tasks window the monitor
// button opens, and whether Fiji's `Find Commands...` still carries ij1's Ctrl+L.
//
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/searchbar.js
// Reads docs/agents/measuring.md's rules: Java.type rather than importClass,
// a hardcoded output path, pack() before believing any geometry, and halt(0) so
// ij1 never rewrites IJ_Prefs.txt.

var IJ        = Java.type("ij.IJ");
var Menus     = Java.type("ij.Menus");
var Prefs     = Java.type("ij.Prefs");
var Window    = Java.type("java.awt.Window");
var Component = Java.type("java.awt.Component");
var Container = Java.type("java.awt.Container");
var JTextComponent = Java.type("javax.swing.text.JTextComponent");
var AbstractButton = Java.type("javax.swing.AbstractButton");
var JLabel    = Java.type("javax.swing.JLabel");
var JTable    = Java.type("javax.swing.JTable");
var JList     = Java.type("javax.swing.JList");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var File      = Java.type("java.io.File");
var Thread    = Java.type("java.lang.Thread");
var Runtime   = Java.type("java.lang.Runtime");
var SwingUtilities = Java.type("javax.swing.SwingUtilities");
var MenuShortcut = Java.type("java.awt.MenuShortcut");

var OUT = "F:/PyFiji/build/searchbar";
new File(OUT).mkdirs();
var w = new OutputStreamWriter(new FileOutputStream(OUT + "/searchbar.tsv"), "UTF-8");
function row() {
    var parts = [];
    for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
    w.write(parts.join("\t") + "\n");
}
function fontOf(c) {
    var f = c.getFont();
    if (f === null) return "font\tnull";
    return "font\t" + f.getFamily() + "\t" + f.getName() + "\t" + f.getSize()
         + "\tstyle=" + f.getStyle() + "\tbold=" + f.isBold() + "\titalic=" + f.isItalic();
}
function colour(c) {
    if (c === null) return "null";
    return "rgb(" + c.getRed() + "," + c.getGreen() + "," + c.getBlue() + ")a=" + c.getAlpha();
}
function textOf(c) {
    if (c instanceof JTextComponent) return c.getText();
    if (c instanceof AbstractButton) return c.getText();
    if (c instanceof JLabel) return c.getText();
    return "";
}

// A component tree, one row per node: depth, class, bounds, text, font, colours.
function walk(tag, c, depth) {
    var b = c.getBounds();
    var f = c.getFont();
    row(tag, depth, c.getClass().getName(),
        b.x + "," + b.y, b.width + "x" + b.height,
        "visible=" + c.isVisible(),
        "text=" + textOf(c).replace(/[\t\n\r]/g, " "),
        f === null ? "font=null" : ("font=" + f.getName() + "/" + f.getSize()),
        "fg=" + colour(c.getForeground()), "bg=" + colour(c.getBackground()));
    // Table and list contents are model data, not children.
    if (c instanceof JTable) {
        var m = c.getModel();
        row(tag, depth, "  JTable model", m.getRowCount() + " rows",
            m.getColumnCount() + " cols");
        for (var r = 0; r < Math.min(m.getRowCount(), 40); r++) {
            var cells = [];
            for (var cc = 0; cc < m.getColumnCount(); cc++) {
                var v = m.getValueAt(r, cc);
                cells.push(v === null ? "" : String(v));
            }
            row(tag, depth, "  row " + r, cells.join(" | "));
        }
    }
    if (c instanceof JList) {
        var lm = c.getModel();
        row(tag, depth, "  JList model", lm.getSize() + " elements");
        for (var e = 0; e < Math.min(lm.getSize(), 40); e++)
            row(tag, depth, "  item " + e, String(lm.getElementAt(e)));
    }
    if (c instanceof Container) {
        var kids = c.getComponents();
        for (var i = 0; i < kids.length; i++) walk(tag, kids[i], depth + 1);
    }
}

function windowKey(win) {
    var b = win.getBounds();
    return win.getClass().getName() + "@" + b.x + "," + b.y + " " + b.width + "x" + b.height;
}
function windowSet() {
    var s = {};
    var ws = Window.getWindows();
    for (var i = 0; i < ws.length; i++) s[windowKey(ws[i])] = ws[i];
    return s;
}

var ij = IJ.getInstance();
row("== environment");
row("fiji.version", IJ.getVersion());
row("java.version", java.lang.System.getProperty("java.version"));
row("commands", Menus.getCommands().size());
row("macros.path", String(Menus.getMacrosPath()));
row("free.memory", IJ.freeMemory());

// -- 1. the status panel, packed, with every child ---------------------------
SwingUtilities.invokeAndWait(new java.lang.Runnable(function () { ij.pack(); }));
row("");
row("== main window");
row("frame.bounds", ij.getBounds().width + "x" + ij.getBounds().height);
var panel = null;
var kids = ij.getComponents();
for (var i = 0; i < kids.length; i++) {
    // The status row is the panel holding a component whose class names the hack.
    var name = kids[i].getClass().getName();
    row("frame.child", i, name,
        kids[i].getBounds().x + "," + kids[i].getBounds().y,
        kids[i].getBounds().width + "x" + kids[i].getBounds().height);
}
row("");
row("== status panel tree");
for (var i = 0; i < kids.length; i++) {
    if (kids[i] instanceof Container) {
        var gk = kids[i].getComponents();
        for (var j = 0; j < gk.length; j++)
            if (gk[j].getClass().getName().indexOf("SearchBar") >= 0) panel = kids[i];
    }
}
if (panel !== null) walk("status", panel, 0);
else row("status", "NO PANEL HOLDING A SearchBar CHILD FOUND");

// -- 2. the search field's own look -----------------------------------------
var field = null;
if (panel !== null) {
    var pk = panel.getComponents();
    for (var i = 0; i < pk.length; i++)
        if (pk[i].getClass().getName().indexOf("SearchBar") >= 0) field = pk[i];
}
row("");
row("== search field");
if (field === null) row("field", "NOT FOUND");
else {
    row("field.class", field.getClass().getName());
    var k = field.getClass();
    while (k !== null) { row("field.super", k.getName()); k = k.getSuperclass(); }
    row("field." + fontOf(field));
    row("field.bounds", field.getBounds().x + "," + field.getBounds().y,
        field.getBounds().width + "x" + field.getBounds().height);
    row("field.fg", colour(field.getForeground()));
    row("field.bg", colour(field.getBackground()));
    var bd = field.getBorder();
    row("field.border", bd === null ? "null" : bd.getClass().getName());
    if (bd !== null) {
        var ins = bd.getBorderInsets(field);
        row("field.border.insets", ins.top + "," + ins.left + "," + ins.bottom + "," + ins.right);
    }
    row("field.opaque", field.isOpaque());
    if (field instanceof JTextComponent) {
        row("field.text", "[" + field.getText() + "]");
        row("field.editable", field.isEditable());
        row("field.caret.colour", colour(field.getCaretColor()));
        row("field.selected.bg", colour(field.getSelectionColor()));
    }
    // Which listeners hold the behaviour: names the mechanism without reading it.
    var fl = field.getFocusListeners();
    for (var i = 0; i < fl.length; i++) row("field.focus.listener", fl[i].getClass().getName());
    var kl = field.getKeyListeners();
    for (var i = 0; i < kl.length; i++) row("field.key.listener", kl[i].getClass().getName());
    var ml = field.getMouseListeners();
    for (var i = 0; i < ml.length; i++) row("field.mouse.listener", ml[i].getClass().getName());
    if (field instanceof JTextComponent) {
        var dl = field.getDocument().getDocumentListeners !== undefined
               ? null : null;   // AbstractDocument's listener list is not public
        row("field.document", field.getDocument().getClass().getName());
    }
}

// -- 3. drive it, and diff the window list ----------------------------------
row("");
row("== windows before typing");
var before = windowSet();
for (var kk in before) row("window.before", kk, "visible=" + before[kk].isVisible());

if (field !== null) {
    SwingUtilities.invokeAndWait(new java.lang.Runnable(function () {
        field.requestFocusInWindow();
        field.setText("8-bit");
    }));
    Thread.sleep(4000);          // SciJava's search runs off the EDT
    row("");
    row("== windows after typing 8-bit");
    var after = windowSet();
    for (var kk in after) {
        var isNew = before[kk] === undefined;
        row("window.after", kk, "visible=" + after[kk].isVisible(), "new=" + isNew);
    }
    for (var kk in after) {
        if (before[kk] === undefined && after[kk].isVisible()) {
            row("");
            row("== NEW VISIBLE WINDOW: " + kk);
            walk("popup", after[kk], 0);
        }
    }
    // Whatever the popup is, the field's own text after the search is evidence too.
    row("");
    row("field.text.after", "[" + field.getText() + "]");
}

// -- 4. the Tasks window ----------------------------------------------------
row("");
row("== Tasks window");
var ws = Window.getWindows();
var found = false;
for (var i = 0; i < ws.length; i++) {
    var t = ws[i].getTitle === undefined ? "" : String(ws[i].getTitle());
    if (t === "Tasks" || ws[i].getClass().getName().toLowerCase().indexOf("task") >= 0) {
        found = true;
        row("tasks.window", ws[i].getClass().getName(), t,
            ws[i].getBounds().width + "x" + ws[i].getBounds().height,
            "visible=" + ws[i].isVisible());
        walk("tasks", ws[i], 0);
    }
}
if (!found) row("tasks.window", "NONE FOUND");

// -- 5. does Fiji's Find Commands... still carry Ctrl+L? --------------------
row("");
row("== finder menu rows");
// Wrapped, because a single missing accessor here would otherwise lose every row
// above it: the FileWriter is only flushed on close.
try {
var mb = ij.getMenuBar();
function scanMenu(menu, path) {
    for (var i = 0; i < menu.getItemCount(); i++) {
        var it = menu.getItem(i);
        var label = String(it.getLabel());
        if (it instanceof java.awt.Menu) { scanMenu(it, path + " > " + label); continue; }
        if (label.indexOf("Command") >= 0 || label.indexOf("Search") >= 0
            || label.indexOf("Find") >= 0) {
            var sc = it.getShortcut();
            row("menu.row", path + " > " + label,
                "shortcut=" + (sc === null ? "none" : String(sc)),
                "cmd=" + String(Menus.getCommands().get(label)));
        }
    }
}
for (var i = 0; i < mb.getMenuCount(); i++) scanMenu(mb.getMenu(i), String(mb.getMenu(i).getLabel()));
// And whether anything still claims the L key in the command table.
var cmds = Menus.getCommands();
row("commands.total", cmds.size());
var shortcuts = Menus.getShortcuts();
var keys = shortcuts.keys();
while (keys.hasMoreElements()) {
    var kc = keys.nextElement();
    var n = Number(kc);
    if (n === 76 || n === 276) row("shortcut", kc, String(shortcuts.get(kc)));
}
} catch (e) {
    row("finder.scan.failed", String(e));
}

w.close();
IJ.log("searchbar.js done -> " + OUT);
Runtime.getRuntime().halt(0);
