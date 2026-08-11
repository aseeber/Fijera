// Does `IJ.showStatus("")` actually clear Fiji's status bar?
//
// For https://github.com/aseeber/PyFiji/issues/62. `dragExit` (`DragAndDrop.java:141-143`)
// is one line -- `IJ.showStatus("")` -- and #62's acceptance criterion says both drag
// strings must "clear on drag-exit". `dragdrop_reference.js` measured the opposite:
// straight after `showStatus("")`, `ImageJ.getStatusBarText()` returned
// `(Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; ` -- the startup line.
//
// ij1 cannot do that. `ImageJ.showStatus` is `statusLine.setText(s)` and nothing else
// (`ImageJ.java:312-314`), so an empty string blanks the label. Two candidates remain
// and they call for different code in PyFiji:
//
//   A. **an empty-string rule** -- something restores a default when handed "" --
//      in which case PyFiji's drag-exit should write the version line, not "".
//   B. **a timer** -- something rewrites the label on an interval regardless of what
//      was last written -- in which case drag-exit really does clear, and the version
//      line seen in the first probe was a sample taken after a tick.
//
// The experiment separates them: write a NON-empty string and re-read it after a
// delay. Under A it survives; under B it is overwritten too.
//
//   .venv/Scripts/python.exe tools/fiji_locks.py --launch tools/dragdrop_status.js
var IJ      = Java.type("ij.IJ");
var ImageJClass = Java.type("ij.ImageJ");
var Thread  = Java.type("java.lang.Thread");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var File    = Java.type("java.io.File");
var Runtime = Java.type("java.lang.Runtime");

var OUT = "F:/PyFiji/build/dragdrop";
new File(OUT).mkdirs();
var w = new OutputStreamWriter(new FileOutputStream(OUT + "/status.tsv"), "UTF-8");
function row() {
    var parts = [];
    for (var i = 0; i < arguments.length; i++) parts.push(String(arguments[i]));
    w.write(parts.join("\t") + "\n");
    w.flush();
}

// The non-empty control first -- sampled at 0, 1.5 s and 4 s. Under hypothesis B this
// decays to the version line; under A it stays put, and the caveat in measuring.md
// applies: a reading with no control says nothing.
IJ.showStatus("<<Drag and Drop>>");
row("nonempty.t0", "[" + ImageJClass.getStatusBarText() + "]");
Thread.sleep(1500);
row("nonempty.t1500", "[" + ImageJClass.getStatusBarText() + "]");
Thread.sleep(2500);
row("nonempty.t4000", "[" + ImageJClass.getStatusBarText() + "]");

// Then the empty one, sampled the same way.
IJ.showStatus("");
row("empty.t0", "[" + ImageJClass.getStatusBarText() + "]");
Thread.sleep(1500);
row("empty.t1500", "[" + ImageJClass.getStatusBarText() + "]");
Thread.sleep(2500);
row("empty.t4000", "[" + ImageJClass.getStatusBarText() + "]");

// And once more with the string that follows it in a real drag, to check the pair
// round-trips in the order `dragOver` writes them.
IJ.showStatus("<<Open as virtual stack or text image>>");
row("virtual.t0", "[" + ImageJClass.getStatusBarText() + "]");
IJ.showStatus("");
row("cleared_again.t0", "[" + ImageJClass.getStatusBarText() + "]");

// Whether the label ij1 writes to is the label Fiji shows. If Fiji swapped the
// widget, `getStatusBarText` could be reading a component nobody looks at.
var statusLineField = ImageJClass.class.getDeclaredField("statusLine");
statusLineField.setAccessible(true);
var ij = IJ.getInstance();
var label = statusLineField.get(ij);
row("statusLine.class", label.getClass().getName());
row("statusLine.parent", label.getParent() === null
    ? "null" : label.getParent().getClass().getName());
row("statusLine.visible", label.isVisible());
row("statusLine.bounds", label.getX() + "," + label.getY()
    + "," + label.getWidth() + "," + label.getHeight());

w.close();
Runtime.getRuntime().halt(0);
