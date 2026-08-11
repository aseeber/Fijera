// Does a running ij1 command register on Fiji's task monitor?
//
// For https://github.com/aseeber/PyFiji/issues/15. #8 measured the monitor as a
// 20x20 JProgressBar and stopped; searchbar.js found the Tasks window it opens is
// a 216x304 JFrame over a 2-column JTable that was empty at rest. What neither
// answered is the one thing the ticket's "what counts as a task" turns on: whether
// ij1's own work shows up there, or only SciJava's.
//
// Method: put a long ij1 filter on its own thread, then sample all three readouts
// every 200 ms -- ij1's 120x20 ProgressBar, Fiji's 20x20 JProgressBar, and the
// Tasks table's row count. If the 20x20 bar and the table never move while ij1's
// own bar does, then an ij1 command is not a task in Fiji's sense, and PyFiji
// lighting the monitor for one would be invention rather than fidelity.
//
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/taskmonitor.js
var IJ         = Java.type("ij.IJ");
var WindowManager = Java.type("ij.WindowManager");
var Window     = Java.type("java.awt.Window");
var Container  = Java.type("java.awt.Container");
var JProgressBar = Java.type("javax.swing.JProgressBar");
var JTable     = Java.type("javax.swing.JTable");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var File       = Java.type("java.io.File");
var Thread     = Java.type("java.lang.Thread");
var Runtime    = Java.type("java.lang.Runtime");
var IjProgressBar = Java.type("ij.gui.ProgressBar");

var OUT = "F:/PyFiji/build/searchbar";
new File(OUT).mkdirs();
var w = new OutputStreamWriter(new FileOutputStream(OUT + "/taskmonitor.tsv"), "UTF-8");
function row() {
    var parts = [];
    for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
    w.write(parts.join("\t") + "\n");
}

var ij = IJ.getInstance();

// The 20x20 JProgressBar is the only Swing progress bar in the status panel;
// ij1's own is an ij.gui.ProgressBar, a different class, so they cannot be confused.
var taskBar = null, ijBar = null;
var kids = ij.getComponents();
for (var i = 0; i < kids.length; i++) {
    if (!(kids[i] instanceof Container)) continue;
    var gk = kids[i].getComponents();
    for (var j = 0; j < gk.length; j++) {
        if (gk[j] instanceof JProgressBar) taskBar = gk[j];
        if (gk[j] instanceof IjProgressBar) ijBar = gk[j];
    }
}
row("taskBar.found", taskBar !== null, taskBar === null ? "" : taskBar.getClass().getName());
row("ijBar.found", ijBar !== null, ijBar === null ? "" : ijBar.getClass().getName());

// The Tasks window's table, found by title rather than by class.
var tasksTable = null, tasksWindow = null;
function findTable(c) {
    if (c instanceof JTable) return c;
    if (c instanceof Container) {
        var ks = c.getComponents();
        for (var i = 0; i < ks.length; i++) {
            var r = findTable(ks[i]);
            if (r !== null) return r;
        }
    }
    return null;
}
var ws = Window.getWindows();
for (var i = 0; i < ws.length; i++) {
    var t = ws[i].getTitle === undefined ? "" : String(ws[i].getTitle());
    if (t === "Tasks") { tasksWindow = ws[i]; tasksTable = findTable(ws[i]); }
}
row("tasks.table.found", tasksTable !== null,
    tasksTable === null ? "" : (tasksTable.getModel().getRowCount() + " rows at rest"));

// ij1's ProgressBar keeps no public value. The painted state is three private
// fields (ProgressBar.java:20,29,30): `showBar`, and `slowX`/`fastX`, which are the
// box and the dot of its dual display. These are the CONTROL: without them, a
// monitor reading zero cannot be told apart from nothing having been running.
function priv(name) {
    if (ijBar === null) return "n/a";
    try {
        var f = IjProgressBar.class.getDeclaredField(name);
        f.setAccessible(true);
        return String(f.get(ijBar));
    } catch (e) {
        return "err:" + e;
    }
}

// A 120-slice stack, so StackProcessor reports progress per slice and the work
// lasts seconds. One 4096^2 plane finished inside 1.5 s, which sampled nothing.
var imp = IJ.createImage("probe", "16-bit ramp", 2048, 2048, 120);
imp.show();
row("");
row("image", imp.getWidth() + "x" + imp.getHeight(), imp.getBitDepth() + "-bit",
    imp.getStackSize() + " slices");

var done = [false];
var worker = new Thread(function () {
    try {
        IJ.run(imp, "Gaussian Blur...", "sigma=8 stack");
    } catch (e) {
        row("worker.error", String(e));
    }
    done[0] = true;
});

row("");
row("t_ms", "ij1.showBar", "ij1.slowX", "ij1.fastX",
    "task.value", "task.indeterminate", "task.visible", "tasks.rows");
var t0 = java.lang.System.currentTimeMillis();
worker.start();
for (var n = 0; n < 200; n++) {
    var el = java.lang.System.currentTimeMillis() - t0;
    row(el, priv("showBar"), priv("slowX"), priv("fastX"),
        taskBar === null ? "n/a" : taskBar.getValue(),
        taskBar === null ? "n/a" : taskBar.isIndeterminate(),
        taskBar === null ? "n/a" : taskBar.isVisible(),
        tasksTable === null ? "n/a" : tasksTable.getModel().getRowCount());
    if (done[0] && n > 4) break;
    Thread.sleep(100);
}
row("");
row("worker.finished", done[0]);

// And the same readouts once everything is quiet again.
Thread.sleep(500);
row("at.rest", priv("showBar"), priv("slowX"),
    taskBar === null ? "n/a" : taskBar.getValue(),
    tasksTable === null ? "n/a" : tasksTable.getModel().getRowCount());

// For contrast: a SciJava-side task, if the service is reachable. This is the
// other half of the question -- whether the monitor moves for anything at all.
try {
    var ctx = Java.type("net.imagej.legacy.IJ1Helper");
    row("");
    row("scijava.note", "TaskService not driven from here; the ij1 sample above is the question");
} catch (e) {
    row("scijava.note", "unavailable: " + e);
}

w.close();
IJ.log("taskmonitor.js done");
Runtime.getRuntime().halt(0);
