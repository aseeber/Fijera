// The right-edge rule, driven rather than read.
//
// For https://github.com/aseeber/PyFiji/issues/62. `dragOver` (`DragAndDrop.java:129-139`)
// decides whether a drop opens a virtual stack:
//
//     Point loc = e.getLocation();
//     int buttonSize = Toolbar.getButtonSize();
//     int width = IJ.getInstance().getSize().width;
//     openAsVirtualStack = width-loc.x<=(buttonSize+buttonSize/3);
//
// Two terms, and reading them off the source leaves one thing unsettled that decides
// where the boundary lands on screen: `e.getLocation()` is documented as the **drop
// target component's** coordinates, while `width` is the **frame's outer** width. The
// frame is 625 wide here and the toolbar 609 at x=8, so if that is right the toolbar's
// band is 24 px and not the 40 the arithmetic looks like it gives.
//
// A real OS drag cannot be synthesised in-process -- but the rule can be driven. A
// `DropTargetDragEvent` takes a public `DropTargetContext` and a `Point`, so ij1's own
// listener can be handed a location and asked what it decided. That measures the
// arithmetic itself, in the running Fiji, on the same instance the three surfaces
// share; what stays a reading is only AWT's choice of which coordinate space to pass.
//
// The frame's own context is driven with the same locations, which is the control: if
// the boundary comes out at the same `loc.x` for both, the width term cannot be the
// component's own.
//
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/dragdrop_rule.js
var IJ      = Java.type("ij.IJ");
var Toolbar = Java.type("ij.gui.Toolbar");
var DropTarget = Java.type("java.awt.dnd.DropTarget");
var DropTargetDragEvent = Java.type("java.awt.dnd.DropTargetDragEvent");
var DnDConstants = Java.type("java.awt.dnd.DnDConstants");
var Point   = Java.type("java.awt.Point");
var ImageJClass = Java.type("ij.ImageJ");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var File    = Java.type("java.io.File");
var Runtime = Java.type("java.lang.Runtime");

var OUT = "F:/PyFiji/build/dragdrop";
new File(OUT).mkdirs();
var w = new OutputStreamWriter(new FileOutputStream(OUT + "/rule.tsv"), "UTF-8");
function row() {
    var parts = [];
    for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
    w.write(parts.join("\t") + "\n");
    w.flush();
}

var ij = IJ.getInstance();
var toolbar = Toolbar.getInstance();
var statusbar = ij.getStatusBar();

// The shared listener, and the field it writes. `openAsVirtualStack` is a plain
// instance field (`:26`) on the one instance all three targets share, which is why a
// drag over the toolbar can decide how a drop on the status bar opens.
var listenerField = DropTarget.class.getDeclaredField("dtListener");
listenerField.setAccessible(true);
var listener = listenerField.get(ij.getDropTarget());
var flagField = listener.getClass().getDeclaredField("openAsVirtualStack");
flagField.setAccessible(true);

row("listener", listener.getClass().getName());
row("frame.width", ij.getSize().width);
row("toolbar.width", toolbar.getWidth());
row("toolbar.x", toolbar.getX());
row("buttonSize", Toolbar.getButtonSize());

// `dragEnter` sets the flag false and writes the first string (`:122-127`). Driven
// first so every sweep below starts from a known state rather than from whatever the
// previous row left.
function driveEnter(name, comp) {
    var e = new DropTargetDragEvent(comp.getDropTarget().getDropTargetContext(),
                                    new Point(1, 1),
                                    DnDConstants.ACTION_COPY, DnDConstants.ACTION_COPY);
    listener.dragEnter(e);
    row(name + ".dragEnter.flag", flagField.get(listener));
    row(name + ".dragEnter.status", "[" + ImageJClass.getStatusBarText() + "]");
}

// One `dragOver` at a given location, reporting both the flag and the status string --
// two readouts of one decision, so a wrong one cannot look right.
function driveOver(comp, x) {
    var e = new DropTargetDragEvent(comp.getDropTarget().getDropTargetContext(),
                                    new Point(x, 5),
                                    DnDConstants.ACTION_COPY, DnDConstants.ACTION_COPY);
    listener.dragOver(e);
    return [flagField.get(listener), ImageJClass.getStatusBarText()];
}

// Walk x until the answer changes, then report the two locations either side of it.
// The boundary and not a sample: an assertion at one point can agree by luck.
function findBoundary(name, comp, hi) {
    var first = -1;
    for (var x = 0; x <= hi; x++) {
        var r = driveOver(comp, x);
        if (r[0] === true || String(r[0]) === "true") { first = x; break; }
    }
    row(name + ".first_true_x", first);
    if (first > 0) {
        var below = driveOver(comp, first - 1);
        row(name + ".at_" + (first - 1) + ".flag", below[0]);
        row(name + ".at_" + (first - 1) + ".status", "[" + below[1] + "]");
        var at = driveOver(comp, first);
        row(name + ".at_" + first + ".flag", at[0]);
        row(name + ".at_" + first + ".status", "[" + at[1] + "]");
    }
    // And the far right edge of the component, which is where a user aiming for the
    // band actually drops.
    var edge = driveOver(comp, comp.getWidth() - 1);
    row(name + ".at_right_edge_" + (comp.getWidth() - 1) + ".flag", edge[0]);
}

driveEnter("frame", ij);
findBoundary("frame", ij, ij.getSize().width + 40);

driveEnter("toolbar", toolbar);
findBoundary("toolbar", toolbar, toolbar.getWidth() + 40);

driveEnter("statusbar", statusbar);
findBoundary("statusbar", statusbar, statusbar.getWidth() + 40);

// `dragExit` (`:141-143`) -- one line, `IJ.showStatus("")`. Recorded because in Fiji
// that does not blank the label; see tools/dragdrop_status.js.
listener.dragExit(null);
row("dragExit.status", "[" + ImageJClass.getStatusBarText() + "]");
row("dragExit.flag", flagField.get(listener));

w.close();
Runtime.getRuntime().halt(0);
