// Where a one-slice stack's label comes from, and what a DICOM's Info string is.
//
// Run:
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//        --run tools/dicom_reference.js
//
// Writes `build/dicom-reference/dicom-reference.tsv`, committed as
// `docs/wayfinder/dicom-reference.tsv`. Findings in `docs/wayfinder/dicom.md` (#55).
//
// WHY THIS EXISTS
// ---------------
// #43's effect reference records `img.labels` for both `.dcm.zip` rows, and neither value
// could be derived from the files. `ImagePlus.getStack()` labels a one-slice stack from a
// `Slice_Label` prop, falling back to `getTitle()+"\n"+info` (`ImagePlus.java:1776-1780`).
// `ct.dcm.tif` **stores** a `Slice_Label` whose text begins `ct.dcm\n`, and
// `FileOpener.java:162-163` sets the prop from a length-one `fi.sliceLabels`; yet the
// recorded digest matches the fallback, whose text begins `ct.dcm.tif\n`. The two differ by
// four characters and by which arm ran, and no amount of source reading settled which.
//
// So this asks Fiji, for each of the two rows: the title, whether `getProp("Slice_Label")`
// is null, what `getStack().getSliceLabel(1)` returns, how long the `Info` property is, and
// how many `fi.sliceLabels` the decoder produced. Six columns that between them cannot be
// consistent with the wrong rule.
//
// It also dumps each row's whole `Info` string to its own file, because that string is what
// `img.prop` and `img.labels` are digests of and a transcription needs to diff against the
// text rather than against four hex digits.
//
// Disciplines, all of them from `docs/agents/measuring.md`:
//   * `Java.type`, never `importClass` — Fiji's Nashorn has no `mozilla_compat` shim.
//   * exits through `Runtime.getRuntime().halt(0)`, which bypasses ij1's `quit()` so
//     `~/.imagej/IJ_Prefs.txt` is never rewritten. Back it up anyway and compare after.
//   * output path hardcoded, not `-Doutput=` — the launcher swallows a `-D` holding an
//     absolute Windows path and the script then blocks on a null filename.
//   * `OutputStreamWriter(..., "UTF-8")`, not `FileWriter`, whose charset is windows-1252
//     here. A DICOM name can hold a non-ASCII character and this file has one.
//   * flush after every row, and guard each read, so a throw leaves a partial dump that
//     names what failed instead of a zero-byte file.

var IJ = Java.type("ij.IJ");
var Opener = Java.type("ij.io.Opener");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Runtime = Java.type("java.lang.Runtime");

var SAMPLES = "F:/PyFiji/build/samples/";
var OUT = "F:/PyFiji/build/dicom-reference";
new File(OUT).mkdirs();

var w = new OutputStreamWriter(new FileOutputStream(OUT + "/dicom-reference.tsv"), "UTF-8");

function row(cells) {
    w.write(cells.join("\t") + "\n");
    w.flush();
}

function guard(f) {
    try { var v = f(); return v === null ? "null" : String(v); }
    catch (e) { return "THREW " + e; }
}

row(["row", "field", "value"]);

var CASES = [
    ["CT (16-bit DICOM)", "ct.dcm.zip"],
    ["Cardio (RGB DICOM)", "cardio.dcm.zip"]
];

for (var i = 0; i < CASES.length; i++) {
    var label = CASES[i][0], file = CASES[i][1];
    var imp = null;
    row([label, "file", file]);
    try {
        imp = new Opener().openImage(SAMPLES + file);
    } catch (e) {
        row([label, "open", "THREW " + e]);
        continue;
    }
    if (imp === null) { row([label, "open", "null"]); continue; }

    row([label, "title", guard(function () { return imp.getTitle(); })]);
    row([label, "class", guard(function () { return imp.getClass().getName(); })]);
    row([label, "type", guard(function () { return imp.getType(); })]);
    row([label, "bitDepth", guard(function () { return imp.getBitDepth(); })]);
    row([label, "stackSize", guard(function () { return imp.getStackSize(); })]);

    // The prop, BEFORE anything calls getStack() — order matters here, because
    // getStack() caches the stack it builds and a later read would see the cached label
    // rather than the rule that produced it.
    row([label, "propSliceLabel isNull",
         guard(function () { return imp.getProp("Slice_Label") === null; })]);
    row([label, "propSliceLabel len",
         guard(function () { var s = imp.getProp("Slice_Label");
                             return s === null ? -1 : s.length(); })]);
    row([label, "propSliceLabel head40",
         guard(function () { var s = imp.getProp("Slice_Label");
                             return s === null ? "-"
                                 : s.substring(0, Math.min(40, s.length()))
                                    .replace(/[\r\n\t]/g, " "); })]);

    var fi = imp.getOriginalFileInfo();
    row([label, "fi isNull", String(fi === null)]);
    if (fi !== null) {
        row([label, "fi sliceLabels len",
             guard(function () { return fi.sliceLabels === null ? -1
                                     : fi.sliceLabels.length; })]);
        row([label, "fi sliceLabels[0] len",
             guard(function () {
                 if (fi.sliceLabels === null || fi.sliceLabels.length === 0) return -1;
                 return fi.sliceLabels[0] === null ? -2 : fi.sliceLabels[0].length();
             })]);
        row([label, "fi fileType", guard(function () { return fi.fileType; })]);
        row([label, "fi fileFormat", guard(function () { return fi.fileFormat; })]);
        row([label, "fi offset", guard(function () { return fi.offset; })]);
        row([label, "fi nImages", guard(function () { return fi.nImages; })]);
    }

    row([label, "info len",
         guard(function () { var s = imp.getProperty("Info");
                             return s === null ? -1 : s.length(); })]);

    // ...and only now the stack, which is what `labelsDigest` reads.
    row([label, "sliceLabel(1) isNull",
         guard(function () { return imp.getStack().getSliceLabel(1) === null; })]);
    row([label, "sliceLabel(1) len",
         guard(function () { var s = imp.getStack().getSliceLabel(1);
                             return s === null ? -1 : s.length(); })]);
    row([label, "sliceLabel(1) head40",
         guard(function () { var s = imp.getStack().getSliceLabel(1);
                             return s === null ? "-"
                                 : s.substring(0, Math.min(40, s.length()))
                                    .replace(/[\r\n\t]/g, " "); })]);
    row([label, "dmin", guard(function () { return imp.getDisplayRangeMin(); })]);
    row([label, "dmax", guard(function () { return imp.getDisplayRangeMax(); })]);

    // The whole Info string, to its own file, so a transcription can diff the text.
    try {
        var info = imp.getProperty("Info");
        if (info !== null) {
            var name = file.replace(/\./g, "_") + ".info.txt";
            var iw = new OutputStreamWriter(new FileOutputStream(OUT + "/" + name), "UTF-8");
            iw.write(String(info));
            iw.close();
            row([label, "info file", name]);
        }
    } catch (e) {
        row([label, "info file", "THREW " + e]);
    }
    imp.close();
}

// ---------------------------------------------------------------------------
// The same two rows again, through the MENU COMMAND rather than through Opener.
// ---------------------------------------------------------------------------
// #43's reference recorded `img.labels` by running the menu label, and the first pass of
// this script — `new Opener().openImage(path)` — disagreed with it on `CT (16-bit DICOM)`
// by exactly the four characters `.tif`. So the door is a variable and it gets its own
// rows: `IJ.run(label)` is `Executer` -> `URLOpener.run` -> `openCachedImage`, which is
// what the sweep measured and what `File > Open Samples` actually does.
var WindowManager = Java.type("ij.WindowManager");

for (var j = 0; j < CASES.length; j++) {
    var mlabel = CASES[j][0];
    var tag = mlabel + " [menu]";
    var before = WindowManager.getIDList();
    var nBefore = before === null ? 0 : before.length;
    try {
        IJ.run(mlabel);
    } catch (e) {
        row([tag, "run", "THREW " + e]);
        continue;
    }
    var after = WindowManager.getIDList();
    if (after === null || after.length <= nBefore) {
        row([tag, "run", "no new image"]);
        continue;
    }
    // Identify the new window by diffing the ID list, never by an expected title —
    // `docs/agents/measuring.md`, and the reason a whole reference was once wrong.
    var seen = {};
    for (var k = 0; k < nBefore; k++) seen[before[k]] = true;
    var fresh = null;
    for (var k2 = 0; k2 < after.length; k2++)
        if (!seen[after[k2]]) fresh = after[k2];
    var mimp = WindowManager.getImage(fresh);

    row([tag, "title", guard(function () { return mimp.getTitle(); })]);
    row([tag, "class", guard(function () { return mimp.getClass().getName(); })]);
    row([tag, "propSliceLabel isNull",
         guard(function () { return mimp.getProp("Slice_Label") === null; })]);
    row([tag, "propSliceLabel len",
         guard(function () { var s = mimp.getProp("Slice_Label");
                             return s === null ? -1 : s.length(); })]);
    row([tag, "info len",
         guard(function () { var s = mimp.getProperty("Info");
                             return s === null ? -1 : s.length(); })]);
    row([tag, "sliceLabel(1) len",
         guard(function () { var s = mimp.getStack().getSliceLabel(1);
                             return s === null ? -1 : s.length(); })]);
    row([tag, "sliceLabel(1) head40",
         guard(function () { var s = mimp.getStack().getSliceLabel(1);
                             return s === null ? "-"
                                 : s.substring(0, Math.min(40, s.length()))
                                    .replace(/[\r\n\t]/g, " "); })]);
    row([tag, "dmin", guard(function () { return mimp.getDisplayRangeMin(); })]);
    row([tag, "dmax", guard(function () { return mimp.getDisplayRangeMax(); })]);
    mimp.changes = false;
    mimp.close();
}

row(["env", "ij version", guard(function () { return IJ.getFullVersion(); })]);
w.close();
IJ.log("dicom-reference written");
Runtime.getRuntime().halt(0);
