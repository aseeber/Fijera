// Does Fiji install ij1's DragAndDrop, and what does its right-edge rule measure
// against?
//
// For https://github.com/aseeber/PyFiji/issues/62. The ticket rests on two premises
// that source reading cannot settle:
//
//   1. **That ij1's handler is what runs.** `ImageJ.java:237` installs
//      `ij.plugin.DragAndDrop` on three components -- but so does the DICOM ticket's
//      lesson: Fiji is not stock ij1, and the launcher may take a path ij1's own
//      constructor does not. If Fiji replaces or shadows the listener, the fidelity
//      target is Fiji's class and not the one the ticket quotes.
//
//   2. **That `dragOver`'s two terms live in the same coordinate space.** `:131-134`
//      reads `e.getLocation()` -- AWT's contract is the *drop target component's*
//      coordinates -- and compares it against `IJ.getInstance().getSize().width`,
//      which is the **frame's outer** width, borders included. If the frame is wider
//      than the toolbar then the band is narrower than `buttonSize+buttonSize/3` by
//      exactly the left inset, and reproducing the rule from the source alone would
//      put the boundary in the wrong place on every one of the three surfaces.
//
// Method: read the three DropTargets by reflection (the listener is
// `DropTarget.dtListener`, private), record each listener's class and identity, then
// dump the geometry all three surfaces' arithmetic needs. Nothing is dragged: a real
// OS drag cannot be synthesised from in-process Nashorn, so what is measurable here
// is the *installation* and the *terms*, and the rule itself stays a transcription.
//
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/dragdrop_reference.js
// Back up ~/.imagej/IJ_Prefs.txt first; this exits through halt(0), which bypasses
// ij1's quit() and so never rewrites it.

var IJ      = Java.type("ij.IJ");
var Prefs   = Java.type("ij.Prefs");
var Toolbar = Java.type("ij.gui.Toolbar");
var DropTarget = Java.type("java.awt.dnd.DropTarget");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var File    = Java.type("java.io.File");
var Runtime = Java.type("java.lang.Runtime");
var System  = Java.type("java.lang.System");

var OUT = "F:/PyFiji/build/dragdrop";
new File(OUT).mkdirs();
var w = new OutputStreamWriter(new FileOutputStream(OUT + "/dragdrop.tsv"), "UTF-8");

// Flush per row: a throw halfway through must leave a partial dump that names what
// failed, not a zero-byte file indistinguishable from a launch that never started.
function row() {
    var parts = [];
    for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
    w.write(parts.join("\t") + "\n");
    w.flush();
}
function guarded(key, f) {
    try { row(key, f()); } catch (e) { row(key, "THREW: " + e); }
}

var ij = IJ.getInstance();
row("ij.class", ij === null ? "null" : ij.getClass().getName());

// -- 1. the three drop targets ------------------------------------------------
// `DropTarget.dtListener` is private, so the listener is only reachable by
// reflection -- and it is the whole question: `getDropTarget()` being non-null says
// only that *something* listens.
var listenerField = DropTarget.class.getDeclaredField("dtListener");
listenerField.setAccessible(true);

function describeTarget(name, comp) {
    if (comp === null) { row(name + ".component", "null"); return null; }
    row(name + ".component", comp.getClass().getName());
    var dt = comp.getDropTarget();
    row(name + ".dropTarget", dt === null ? "null" : dt.getClass().getName());
    if (dt === null) return null;
    row(name + ".dropTarget.active", dt.isActive());
    var l = listenerField.get(dt);
    row(name + ".listener", l === null ? "null" : l.getClass().getName());
    // The identity hash is what says whether one DragAndDrop instance serves all
    // three -- which is what makes `openAsVirtualStack` (a plain instance field,
    // `:26`) shared state across the surfaces rather than per-surface.
    row(name + ".listener.identity",
        l === null ? "" : System.identityHashCode(l));
    return l;
}

var lFrame = describeTarget("frame", ij);
var lToolbar = describeTarget("toolbar", Toolbar.getInstance());
var lStatusBar = describeTarget("statusbar", ij === null ? null : ij.getStatusBar());

row("listeners.all_same",
    lFrame !== null && lFrame === lToolbar && lToolbar === lStatusBar);

// If the listener really is ij1's, its two static fields should be the dead ones
// `:24-25` declares and nothing in the class reads.
if (lFrame !== null) {
    guarded("listener.declaredFields", function () {
        var fs = lFrame.getClass().getDeclaredFields();
        var names = [];
        for (var i = 0; i < fs.length; i++) names.push(fs[i].getName());
        return names.join(",");
    });
}

// -- 2. the terms of dragOver's arithmetic ------------------------------------
guarded("Prefs.getGuiScale", function () { return Prefs.getGuiScale(); });
guarded("Toolbar.getButtonSize", function () { return Toolbar.getButtonSize(); });

function bounds(name, comp) {
    if (comp === null) { row(name + ".bounds", "null"); return; }
    var loc = comp.getLocation();
    var size = comp.getSize();
    row(name + ".x", loc.x);
    row(name + ".y", loc.y);
    row(name + ".width", size.width);
    row(name + ".height", size.height);
}

bounds("frame", ij);
bounds("toolbar", Toolbar.getInstance());
bounds("statusbar", ij === null ? null : ij.getStatusBar());

guarded("frame.insets", function () {
    var ins = ij.getInsets();
    return ins.top + "," + ins.left + "," + ins.bottom + "," + ins.right;
});

// The boundary itself, in the frame's coordinates and then in each surface's own --
// which is the number PyFiji has to reproduce, and the two differ by the left inset
// if premise 2 above holds.
guarded("boundary.frame_x", function () {
    var b = Toolbar.getButtonSize();
    // Java's / on int truncates toward zero; b is positive here so this is exact.
    return ij.getSize().width - (b + Math.floor(b / 3));
});
guarded("boundary.band_width", function () {
    var b = Toolbar.getButtonSize();
    return b + Math.floor(b / 3);
});
guarded("boundary.toolbar_local_x", function () {
    var b = Toolbar.getButtonSize();
    // What `width-loc.x<=(buttonSize+buttonSize/3)` resolves to when `loc` is
    // toolbar-local, which is what AWT hands `dragOver`.
    return ij.getSize().width - (b + Math.floor(b / 3));
});
guarded("toolbar.local_band_width", function () {
    var b = Toolbar.getButtonSize();
    var tb = Toolbar.getInstance();
    return tb.getWidth() - (ij.getSize().width - (b + Math.floor(b / 3)));
});

// -- 3. the two status strings, verbatim through Fiji's own status bar ---------
// Not for the strings -- those are literals in the source -- but to confirm the
// `<<...>>` is plain text and nothing in the chain strips or interprets it. The `!`
// prefix is showStatus's protection marker (`IJ.java:452-462`); these two do not use
// it, so a plain round trip is the whole claim.
var ImageJClass = Java.type("ij.ImageJ");
guarded("status.dragdrop", function () {
    IJ.showStatus("<<Drag and Drop>>");
    return ImageJClass.getStatusBarText();
});
guarded("status.virtualstack", function () {
    IJ.showStatus("<<Open as virtual stack or text image>>");
    return ImageJClass.getStatusBarText();
});
guarded("status.cleared", function () {
    IJ.showStatus("");
    return "[" + ImageJClass.getStatusBarText() + "]";
});

w.close();
Runtime.getRuntime().halt(0);
