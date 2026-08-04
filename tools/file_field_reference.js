// What ij1's GenericDialog.addFileField actually builds -- #103's reference.
//
//   $JRE/bin/jjs.exe -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar \
//       tools/file_field_reference.js
//
// Technique 3 in docs/agents/measuring.md, with the ij jar on the classpath:
// ij.gui.GenericDialog is a real AWT Dialog, so it can be constructed and packed
// with no Fiji started, nothing shown, and IJ_Prefs.txt never opened. That is
// enough for everything this ticket asks, because addFileField's whole effect is on
// the container: one TextField, one TrimmedButton, one Panel, and the constraints
// copied off the field.
//
// WHY NOTHING IS SHOWN, AND WHAT THAT COSTS
// =========================================
// ij1 adds OK/Cancel/Help inside showDialog (:1515-1553), which also puts the
// window on screen -- so a packed dialog here has NO button row and its frame is
// one row shorter than a real one's. That is deliberate rather than a shortfall:
// the button row is already measured as shown, on the Import Image Sequence dialog
// (docs/wayfinder/stackwin-widgets.tsv, #36) and asserted by
// tests/test_generic_dialog.py. What is new here is the *file row*, and packing
// measures it exactly. Replicating showDialog's panel in this script would have
// measured the script -- measuring.md's own warning about transcribing add* calls
// into a probe.
//
// THE FONT HAS TO BE SET HERE, BECAUSE THERE IS NO ImageJ FRAME
// ============================================================
// GenericDialog takes the ImageJ frame's font at :107-108 and only when
// IJ.getInstance() is non-null. With no Fiji that is null, so an unset dialog gets
// AWT's default rather than `Dialog 12` -- and every width below would be a
// different font's. setFont(Dialog 12) restores the one reachable size (ADR 0001
// pins gui.scale at 1.0; docs/wayfinder/font-faces.md:143 resolves it to Arial 12).
// Recorded in the env file rather than assumed, along with IJ.getInstance()==null.

var GenericDialog = Java.type("ij.gui.GenericDialog");
var IJ = Java.type("ij.IJ");
var Prefs = Java.type("ij.Prefs");
var Macro = Java.type("ij.Macro");
var Font = Java.type("java.awt.Font");
var Panel = Java.type("java.awt.Panel");
var TextField = Java.type("java.awt.TextField");
var GridBagLayout = Java.type("java.awt.GridBagLayout");
var GraphicsEnvironment = Java.type("java.awt.GraphicsEnvironment");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var System = Java.type("java.lang.System");

var OUT = "F:/PyFiji/docs/wayfinder/file-field-reference.tsv";
var WIDGETS = "F:/PyFiji/docs/wayfinder/file-field-widgets.tsv";
var ENV = "F:/PyFiji/docs/wayfinder/file-field-env.tsv";

// UTF-8 explicitly: a bare FileWriter writes the platform charset, which on this
// box is windows-1252 (docs/agents/measuring.md).
function writer(path) {
    return new OutputStreamWriter(new FileOutputStream(path), "UTF-8");
}
var w = writer(OUT);
var ww = writer(WIDGETS);
var we = writer(ENV);

function emit(sink, cells) {
    var out = [];
    for (var i = 0; i < cells.length; i++) out.push(String(cells[i]));
    sink.write(out.join("\t") + "\n");
    sink.flush();          // per row: a throw must not lose the whole run
}

// `<null>` and `<empty>` rather than an empty cell, because those are three
// different answers here and a TSV cannot tell a null from a blank. The clamp
// arm keys on null (`defaultPath!=null?...:25`, :362) and the text arm keys on
// length (`path.length()>0`, IJ.java:1918), so both have to survive the file.
function show(s) {
    if (s === null) return "<null>";
    if (String(s).length === 0) return "<empty>";
    return String(s);
}

var FONT = new Font("Dialog", Font.PLAIN, 12);

function dialog(title) {
    var gd = new GenericDialog(title);
    gd.setFont(FONT);
    return gd;
}

// -- the environment, first, and the preference sizes around the class ---------
// #89's hazard: resolving a class can consult a preference, and ImageMath's static
// initialiser does exactly that (ImageMath.java:27). GenericDialog's constructor
// reads Prefs.blackCanvas (:111), which is a static field rather than a
// Prefs.get -- so the expectation is that both Properties stay the size they were.
// Measured rather than assumed, three times, because "it is only a field" is the
// shape of reading that this project's cautions are mostly made of.
function propsSizes(when) {
    var f1 = Prefs.class.getDeclaredField("ijPrefs");
    f1.setAccessible(true);
    var f2 = Prefs.class.getDeclaredField("props");
    f2.setAccessible(true);
    emit(we, ["prefs." + when, "ijPrefs=" + f1.get(null).size()
              + " props=" + f2.get(null).size()]);
}

emit(we, ["key", "value"]);
emit(we, ["java.version", System.getProperty("java.version")]);
emit(we, ["java.vendor", System.getProperty("java.vendor")]);
emit(we, ["ij.version", IJ.getFullVersion()]);
emit(we, ["file.separator", File.separator]);
propsSizes("before");
emit(we, ["IJ.getInstance", String(IJ.getInstance())]);
emit(we, ["GraphicsEnvironment.isHeadless", String(GraphicsEnvironment.isHeadless())]);
emit(we, ["Prefs.blackCanvas", String(Prefs.blackCanvas)]);
propsSizes("after-Prefs-read");

var probe = dialog("probe");
probe.addFileField("File:", "C:/x/y.tif");
probe.pack();
emit(we, ["font.family", probe.getFont().getFamily()
          + " name=" + probe.getFont().getName()
          + " size=" + probe.getFont().getSize()]);
var fm = probe.getFontMetrics(FONT);
emit(we, ["font.charWidth0", String(fm.charWidth("0".charCodeAt(0)))]);
emit(we, ["font.advance.Browse", String(fm.stringWidth("Browse"))]);
probe.dispose();
propsSizes("after-a-file-field");

// -- the scalar table ---------------------------------------------------------
emit(w, ["group", "case", "door", "arg", "columns", "gridwidth", "text",
         "frame_w", "frame_h", "in_top", "in_left", "in_bottom", "in_right",
         "extra"]);

function scalar(group, kase, door, arg, columns, gridwidth, text, extra) {
    emit(w, [group, kase, door, show(arg), columns, gridwidth, show(text),
             "-", "-", "-", "-", "-", "-", extra]);
}

// **The column clamp, and the one line that separates the two doors.**
// addFileField's one-argument overload (:361-365) and addDirectoryField's
// (:328-332) are character-for-character the same clamp; the difference is that
// addDirectoryField runs IJ.addSeparator over the path first (:335) and
// addFileField does not. So the `columns` column should agree on every row and the
// `text` column should differ on exactly the paths addSeparator touches -- which
// is the pair check the ticket asks for, done as a sweep rather than on one path.
var PATHS = [null, "", "a", "x", rep("x", 24), rep("x", 25), rep("x", 26),
             rep("x", 40), rep("x", 59), rep("x", 60), rep("x", 61), rep("x", 200),
             "C:\\a\\b.tif", "C:/a/b.tif", "C:\\a\\b\\", "C:/a/b/", "C:\\a\\b",
             "relative.tif", "no-separator-at-all"];

function rep(s, n) {
    var out = "";
    for (var i = 0; i < n; i++) out += s;
    return out;
}

var DOORS = ["file", "dir"];

for (var di = 0; di < DOORS.length; di++) {
    for (var pi = 0; pi < PATHS.length; pi++) {
        var door = DOORS[di];
        var path = PATHS[pi];
        var gd = dialog("clamp");
        if (door === "file") gd.addFileField("Path:", path);
        else gd.addDirectoryField("Path:", path);
        var tf = fieldOf(gd);
        scalar("clamp", "p" + pi, door, path, tf.getColumns(), "-",
               tf.getText(), "-");
        gd.dispose();
    }
}

// **The three-argument overload, where `columns` is the caller's and gridwidth is
// derived from it.** `c.gridwidth = columns <= 8 ? 1 : REMAINDER` lives in
// addStringField (:300), so a file field inherits it -- and REMAINDER is ij1's own
// javadoc warning that such a field "must be the last item of a row". 8 and 9 are
// the pair that separates the two arms; 1 and 100 are the ends.
var EXPLICIT = [1, 4, 8, 9, 25, 40, 100];
for (di = 0; di < DOORS.length; di++) {
    for (var ci = 0; ci < EXPLICIT.length; ci++) {
        var cols = EXPLICIT[ci];
        var gd2 = dialog("explicit");
        if (DOORS[di] === "file") gd2.addFileField("Path:", "C:/a/b.tif", cols);
        else gd2.addDirectoryField("Path:", "C:/a/b.tif", cols);
        var tf2 = fieldOf(gd2);
        var gbc = constraintsOf(gd2, gd2.getComponent(1));
        scalar("explicit", "c" + cols, DOORS[di], cols, tf2.getColumns(),
               gbc.gridwidth, tf2.getText(), "-");
        gd2.dispose();
    }
}

// **The listener, by reflection -- which is what says `"file"` rather than a
// reading of it.** BrowseButtonListener is a private inner class with three
// private fields (:2019-2022); `mode` is the one that picks the arm at :2038 and
// :2050, and `textField` is what the chosen path is written back to (:2057).
// Recorded together with whether that field IS the panel's TextField, because the
// alternative -- a listener holding some other field -- is exactly the bug a
// reparenting method can have and no geometry would show it.
for (di = 0; di < DOORS.length; di++) {
    var gd3 = dialog("listener");
    if (DOORS[di] === "file") gd3.addFileField("Mapping JSON file:", "C:/a/b.tif");
    else gd3.addDirectoryField("Mapping JSON file:", "C:/a/b.tif");
    gd3.pack();
    var panel = gd3.getComponent(1);
    var button = panel.getComponent(1);
    var listeners = button.getActionListeners();
    var lis = listeners[0];
    var mode = privateField(lis, "mode");
    var label = privateField(lis, "label");
    var held = privateField(lis, "textField");
    scalar("listener", "one", DOORS[di], "-", "-", "-", "-",
           "class=" + lis.getClass().getName()
           + " mode=" + mode + " label=" + label
           + " holdsPanelField=" + (held === panel.getComponent(0))
           + " button=" + button.getClass().getName()
           + " buttonLabel=" + button.getLabel()
           + " listeners=" + listeners.length);
    gd3.dispose();
}

// **The macro arm, which is the one place a file field is read rather than shown.**
// Under macro options showDialog calls dispose() and shows nothing (:1509-1512), so
// this runs a whole dialog end to end with no window -- and getNextString reads the
// options string by the field's saved label. Two things are recorded: the value that
// comes back, and the label table itself, because addFileField saves a label for the
// **panel** (:384) after addStringField has already saved one for the field (:310) --
// so `saveLabel`'s uniquifier fires and the two keys are `path` and `path_0`.
//
// **And it has to run on a thread called `Run$_something`**, which cost one launch to
// find out. `Macro.setOptions` stores against the current thread unconditionally
// (:97-103), but `getOptions` returns them only when the thread's name starts with
// `Run$_` or `RMI TCP` (:89) — so on the main thread every one of these rows came back
// holding the *default* and `labels` came back `<null>`, which reads exactly like
// "ij1 does not do this" rather than "the gate was not satisfied". PyFiji drops that
// gate deliberately (`ij1/macro.py`'s docstring: no PyFiji thread could ever match,
// so transcribing it would make the whole mechanism dead code), and this is the
// measurement that decision is against.
//
// **The last two rows are why `defaultPath = null` is not the same as `""`.** ij1 hands
// the null straight to `new TextField(null, columns)`, and `java.awt.TextComponent`'s
// constructor normalises it to `""` — so the *field* holds the empty string while
// `defaultStrings` holds the null, and `getNextString` reads the field. A SciJava `File`
// parameter has no default, so null is the spelling a ported plugin will actually pass.
var MACRO = [["file", "C:/default.tif", "path=C:/from/macro.tif", "the key is present"],
             ["file", "C:/default.tif", "other=1", "the key is absent"],
             ["file", "C:/default.tif", "path=[C:/with spaces/x.tif]",
              "a bracketed value"],
             ["file", "C:/default.tif", "Path=C:/capitalised.tif",
              "the key as written, capitalised"],
             ["dir", "C:/default.tif", "path=C:/from/macro",
              "the pair, same options"],
             ["file", null, "other=1", "a null default, and the key is absent"],
             ["dir", null, "other=1", "the pair, null default"]];
var macroThread = new java.lang.Thread(function () {
    for (var mi = 0; mi < MACRO.length; mi++) {
        var kase = MACRO[mi];
        Macro.setOptions(kase[2]);
        var gd4 = dialog("macro");
        if (kase[0] === "file") gd4.addFileField("Path:", kase[1]);
        else gd4.addDirectoryField("Path:", kase[1]);
        gd4.showDialog();                   // macro branch: dispose(), no window
        var got = gd4.getNextString();
        scalar("macro", "m" + mi, kase[0], kase[2], "-", "-", got,
               "default=" + show(kase[1])
               + " labels=" + labelTable(gd4) + " canceled=" + gd4.wasCanceled()
               + " note=" + kase[3]);
        gd4.dispose();
        Macro.setOptions(null);
    }
});
macroThread.setName("Run$_103");
macroThread.start();
macroThread.join();

// And the same dialog with no macro running, which is where ij1's label table is
// **null**: saveLabel is called only `if (IJ.recording() || macro)` (:310, :383).
// PyFiji fills it unconditionally and says so as a declared divergence
// (`_save_label`'s docstring); this row is the measurement that divergence is
// against, rather than a claim about ij1 nobody checked.
var gd5 = dialog("nomacro");
gd5.addFileField("Path:", "C:/default.tif");
scalar("macro", "nomacro", "file", "-", "-", "-", "-",
       "labels=" + labelTable(gd5));
gd5.dispose();

// -- the measurer's input, so the survey needs no toolkit ---------------------
// **The seam is `measure(text) -> px` and this is its input, not its output.** PyFiji's
// layout begins after an advance is known, so handing the survey AWT's own advances
// compares the *layout* rather than comparing two font stacks — the same reason
// `tests/test_generic_dialog.py` lays out against a table of GDI advances and can run
// with no Qt at all. The advances are checkable from two other directions and both are
// already done: Qt's `horizontalAdvance` is measured equal to GDI's at 12 px (twelve
// strings of twelve, `ui/generic_dialog.measurer`), and GDI's are what the AWT peers
// size themselves from. So a wrong number here would have to be wrong in three places
// at once.
//
// Nothing here has a leading or trailing space, deliberately: a TSV cell cannot carry
// one safely, and the two strings in this dialog family that do — `"  OK  "`, whose four
// spaces are what make it 43 px, and `addNumericField`'s `" "+units` — belong to rows
// this reference does not build. `tests/test_generic_dialog.py`'s table already holds
// them.
var STRINGS = ["", "0", "Browse",
               "File:", "Dir:", "Path:", "Count:", "Filter:", "Method:", "Step:",
               "Use virtual stack", "One", "Two",
               "Image:", "Mapping JSON file:", "Start slice:", "End slice:",
               "Spot threshold:", "Spot tolerance:", "Spot prominence:",
               "Spot sigma:", "Camera black level:", "Camera gain:",
               "Spot spacing:", "Spot margin:", "Edge margin:"];
for (var si = 0; si < STRINGS.length; si++) {
    scalar("advance", "s" + si, "Dialog12", STRINGS[si],
           fm.stringWidth(STRINGS[si]), "-", "-", "-");
}

// -- the component trees ------------------------------------------------------
emit(ww, ["case", "idx", "depth", "class", "x", "y", "w", "h", "text",
          "columns", "gbc"]);

function walk(kase, container, depth, counter) {
    var kids = container.getComponents();
    for (var i = 0; i < kids.length; i++) {
        var c = kids[i];
        var b = c.getBounds();
        var text = "-";
        var columns = "-";
        if (c instanceof TextField) {
            text = show(c.getText());
            columns = c.getColumns();
        } else if (c.getClass().getName() === "java.awt.Label") {
            // `getText`, not `getLabel` -- java.awt.Label is the one of these three
            // that spells it the other way, and it is worth one line of comment
            // because the mistake reads as a missing component rather than a wrong
            // accessor.
            text = show(c.getText());
        } else if (c.getClass().getName() === "java.awt.Button"
                   || c.getClass().getName() === "ij.gui.TrimmedButton"
                   || c.getClass().getName() === "java.awt.Checkbox") {
            text = show(c.getLabel());
        } else if (c.getClass().getName() === "java.awt.Choice") {
            var items = [];
            for (var k = 0; k < c.getItemCount(); k++) items.push(c.getItem(k));
            text = items.join("|") + " selected=" + c.getSelectedIndex();
        }
        var gbc = depth === 0 ? gbcString(container, c) : "-";
        emit(ww, [kase, counter.n++, depth, c.getClass().getName(),
                  b.x, b.y, b.width, b.height, text, columns, gbc]);
        if (c instanceof Panel) walk(kase, c, depth + 1, counter);
    }
}

function gbcString(container, comp) {
    var layout = container.getLayout();
    if (!(layout instanceof GridBagLayout)) return "-";
    var g = layout.getConstraints(comp);   // returns a clone; reading is safe
    return "gridx=" + g.gridx + " gridy=" + g.gridy
        + " gridwidth=" + g.gridwidth + " anchor=" + g.anchor
        + " fill=" + g.fill
        + " insets=" + g.insets.top + "," + g.insets.left + ","
        + g.insets.bottom + "," + g.insets.right;
}

function tree(kase, gd) {
    gd.pack();
    walk(kase, gd, 0, {n: 0});
    var size = gd.getSize();
    var ins = gd.getInsets();
    emit(w, ["frame", kase, "pack", "-", "-", "-", "-",
             size.width, size.height, ins.top, ins.left, ins.bottom, ins.right,
             "client=" + (size.width - ins.left - ins.right) + "x"
             + (size.height - ins.top - ins.bottom)]);
    gd.dispose();
}

// One file field, one directory field, and both together at the same path -- the
// pair check as geometry. Same columns, same panel, same button; the only cell that
// differs anywhere is the field's text.
var one = dialog("file25");
one.addFileField("File:", "C:\\a\\b.tif");
tree("file25", one);

var two = dialog("dir25");
two.addDirectoryField("Dir:", "C:\\a\\b.tif");
tree("dir25", two);

var both = dialog("pair");
both.addFileField("File:", "C:\\a\\b.tif");
both.addDirectoryField("Dir:", "C:\\a\\b.tif");
tree("pair", both);

// A 70-character path, so the upper clamp is in the geometry and not only in the
// clamp table: 60 columns, which is the widest field a one-argument call can make.
var wide = dialog("wide");
wide.addFileField("File:", rep("y", 70));
tree("wide", wide);

// A file field among the other kinds, because every add* keys its insets off
// whether one of its own has been added yet -- addStringField on `stringField`,
// addNumericField on `firstNumericField`, addChoice on `choice`, addCheckbox on
// `checkbox`. A file field is a string field for that purpose, so it primes the
// string rule for whatever follows and nothing else. Ordered so both arms of every
// rule appear.
var mixed = dialog("mixed");
mixed.addNumericField("Count:", 5, 0, 6, "");
mixed.addFileField("File:", "C:\\a\\b.tif");
mixed.addStringField("Filter:", "*.tif", 10);
mixed.addChoice("Method:", Java.to(["One", "Two"], "java.lang.String[]"), "One");
mixed.addCheckbox("Use virtual stack", false);
mixed.addNumericField("Step:", 1, 0, 6, "");
mixed.addDirectoryField("Dir:", "C:\\a\\b");
tree("mixed", mixed);

// smFRET Spot Finder's thirteen parameters, with the two `File` ones as real file
// fields. docs/wayfinder/plugin-dialog.md's prototype fell back to
// addStringField(label, "", 40) for those two and got a 782 px frame; this is the
// same thirteen with the method that was missing, so the number that replaces it is
// AWT's own rather than PyFiji's arithmetic. Labels and defaults are
// reference-run.md's committed table, in declaration order.
var sf = dialog("spotfinder");
sf.addFileField("Image:", "");
sf.addFileField("Mapping JSON file:", "");
sf.addNumericField("Start slice:", 1);
sf.addNumericField("End slice:", 30);
sf.addNumericField("Spot threshold:", 6.0);
sf.addNumericField("Spot tolerance:", 10.0);
sf.addNumericField("Spot prominence:", 1.8);
sf.addNumericField("Spot sigma:", 2.0);
sf.addNumericField("Camera black level:", 0);
sf.addNumericField("Camera gain:", 1.0);
sf.addNumericField("Spot spacing:", 3);
sf.addNumericField("Spot margin:", 4);
sf.addNumericField("Edge margin:", 5);
tree("spotfinder", sf);

// -- helpers ------------------------------------------------------------------
function fieldOf(gd) {
    // The dialog's second child is the Panel addFileField reparented the field
    // into; the field is the panel's first child (:379-380).
    var second = gd.getComponent(1);
    if (second instanceof Panel) return second.getComponent(0);
    return second;              // the headless arm, which this JVM never takes
}

function constraintsOf(gd, comp) {
    return gd.getLayout().getConstraints(comp);
}

function privateField(obj, name) {
    var f = obj.getClass().getDeclaredField(name);
    f.setAccessible(true);
    return f.get(obj);
}

function labelTable(gd) {
    var f = GenericDialog.class.getDeclaredField("labels");
    f.setAccessible(true);
    var table = f.get(gd);
    if (table === null) return "<null>";
    var values = [];
    var it = table.values().iterator();
    while (it.hasNext()) values.push(String(it.next()));
    values.sort();
    return values.join(",");
}

w.close();
ww.close();
we.close();
print("wrote " + OUT);
print("wrote " + WIDGETS);
print("wrote " + ENV);
// Every Dialog above was disposed, but AWT's event thread has been started and
// keeps a non-daemon thread alive -- so without this the script prints and hangs.
System.exit(0);
