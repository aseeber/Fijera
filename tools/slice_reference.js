// What the team's own Fiji makes of the slice's own files.
//
// Run:
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//        --run tools/slice_reference.js
//
// Writes `build/slice-reference/slice-reference.tsv`, which `tools/slice_survey.py`
// reads back and compares against every importable pure-Python reader. Findings in
// `docs/wayfinder/slice-readers.md` (#28).
//
// THIS IS THE REFERENCE, NOT THE SUBJECT
// -------------------------------------
// #5 measured pure-Python readers against files *Bio-Formats itself wrote*, which
// says nothing about the team's files. This says what ij1 1.54p, in the team's own
// install with its own plugin tree, makes of the actual bytes on their disk --
// which layer opens each one, what dimensions and calibration it lands on, what
// display range the image opens with, and a digest of every plane.
//
// The digest convention matters: 16-bit pixels are hashed as **little-endian
// uint16**, two bytes per sample, in ij1's own row-major order. numpy's `<u2`
// `tobytes()` is byte-identical, so `content` is a straight MD5 comparison and
// not a tolerance. ij1 stores `short[]` and Java's short is signed, but that
// costs nothing here: the sixteen bits of `(short)-1` and of `65535` are the
// same sixteen bits, and only their *interpretation* differs. No mask is needed,
// and a mask would be a claim that one is needed.
//
// The conversion goes through `ByteBuffer.asShortBuffer().put(short[])` -- one
// bulk Java call per plane rather than a per-sample loop. Nashorn would run a
// per-sample loop 837 million times over this slice, which is the difference
// between a minute and an afternoon.
//
// WHY IT RUNS IN FIJI AND NOT UNDER jjs
// ------------------------------------
// The question is *which layer opens it*, and two of the four layers are Fiji's
// rather than ij1's -- `HandleExtraFileTypes` and Bio-Formats live on Fiji's
// classpath. A `jjs` run with `ij-1.54p.jar` alone would answer a question about
// stock ij1 and look like an answer about the team's Fiji. Nothing here shows a
// window: `Opener.openImage` returns an ImagePlus without displaying it, so the
// always-on-top capture hazards do not apply.
//
// It exits with `Runtime.getRuntime().halt(0)`, which bypasses ij1's `quit()` so
// `~/.imagej/IJ_Prefs.txt` is never rewritten. Back it up anyway before running.

var Opener = Java.type("ij.io.Opener");
var IJ = Java.type("ij.IJ");
var MessageDigest = Java.type("java.security.MessageDigest");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var Runtime = Java.type("java.lang.Runtime");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var System = Java.type("java.lang.System");
var FileInputStream = Java.type("java.io.FileInputStream");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var BufferedReader = Java.type("java.io.BufferedReader");

var REPO = "F:/PyFiji";
var OUT = REPO + "/build/slice-reference";

// ---------------------------------------------------------------- the fixture
// The slice's own folder, from `docs/wayfinder/first-milestones.md`. It is the team's
// private specimen folder, which no checkout carries and which used to be written out
// here as an absolute path under one teammate's home directory. Two doors, in the order
// `tools/fixture.py` tries them: `PYFIJI_FIXTURE_DIR` in the environment, then the
// first real line of `<repo>/fixture.local`.
//
// This file is the reason `tools/redaction_sweep.py` reads bytes in Python rather than
// shelling out to grep. It carries four raw control bytes including a NUL, in the PNM
// header specimens below, so `grep -I` calls it **binary and skips it** -- the leak was
// invisible to every grep run over this repo, and reported as "Binary file matches"
// rather than as a hit. A sweep that silently drops a file is worse than no sweep.
//
// Still absolute once resolved, because Fiji runs a script with its own install
// directory as the working directory -- a relative path here lands in `Fiji.app/build`.
var SPECIMEN = "zstack_Y65p498_bottom_fine_1000exposures-20260714T234213Z-1-001/" +
    "zstack_Y65p498_bottom_fine_1000exposures";

function firstLine(path) {
    if (!new File(path).exists()) return null;
    // UTF-8 explicitly: a `FileReader` reads this box's windows-1252.
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(path), "UTF-8"));
    try {
        var line;
        while ((line = br.readLine()) !== null) {
            var s = String(line).replace(/^\s+|\s+$/g, "");
            if (s.length > 0 && s.charAt(0) !== "#") return s;
        }
    } finally {
        br.close();
    }
    return null;
}

function fixtureRoot() {
    var v = System.getenv("PYFIJI_FIXTURE_DIR");
    if (v === null || String(v).length === 0) v = firstLine(REPO + "/fixture.local");
    if (v === null || String(v).length === 0)
        throw "no specimen folder: set PYFIJI_FIXTURE_DIR, or put its path on one " +
              "line in " + REPO + "/fixture.local -- see tools/fixture.py";
    return String(v).replace(/\\/g, "/").replace(/\/+$/, "");
}

var SLICE = fixtureRoot() + "/" + SPECIMEN;

var HEX = "0123456789abcdef";

function md5hex(bytes) {
    var d = MessageDigest.getInstance("MD5").digest(bytes);
    var s = "";
    for (var i = 0; i < d.length; i++) {
        var b = d[i] & 0xff;
        s += HEX.charAt(b >> 4) + HEX.charAt(b & 0xf);
    }
    return s;
}

// One plane -> little-endian bytes, matching numpy's `<u2` / `uint8` / `<u4` /
// `<f4` `tobytes()`. Bulk buffer puts only; see the header on why.
function planeBytes(ip, bitDepth) {
    var px = ip.getPixels();
    var n = ip.getWidth() * ip.getHeight();
    if (bitDepth === 8) return px;              // byte[], already the bytes
    var bpp = (bitDepth === 16) ? 2 : 4;
    var bb = ByteBuffer.allocate(n * bpp).order(ByteOrder.LITTLE_ENDIAN);
    if (bitDepth === 16) bb.asShortBuffer().put(px);
    else if (bitDepth === 24) bb.asIntBuffer().put(px);   // RGB, packed argb
    else bb.asFloatBuffer().put(px);                      // 32-bit float
    return bb.array();
}

function tsv(cols) {
    // A tab or newline inside a field would silently shift every later column.
    var out = [];
    for (var i = 0; i < cols.length; i++) {
        out.push(String(cols[i]).replace(/[\t\r\n]+/g, " "));
    }
    return out.join("\t");
}

new File(OUT).mkdirs();

var dir = new File(SLICE);
var names = dir.list();
java.util.Arrays.sort(names);

var rows = [tsv(["file", "bytes", "fileType", "typeName", "reader", "w", "h",
    "stackSize", "bitDepth", "nC", "nZ", "nT", "dispMin", "dispMax",
    "invertedLut", "pixelWidth", "pixelHeight", "pixelDepth", "unit",
    "calFunction", "sliceLabels", "planeMd5"])];

print("slice_reference: " + names.length + " files in " + SLICE);

for (var f = 0; f < names.length; f++) {
    var name = names[f];
    var path = SLICE + "/" + name;
    var size = new File(path).length();
    var op = new Opener();
    var ft = -1, tname = "?";
    try {
        ft = op.getFileType(path);
        tname = Opener.types[ft];
    } catch (e) {
        tname = "getFileType-threw:" + e;
    }

    var imp = null, err = null;
    try {
        imp = op.openImage(path);
    } catch (e2) {
        err = "" + e2;
    }

    if (imp === null) {
        rows.push(tsv([name, size, ft, tname, err === null ? "returned-null" : err,
            "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", "", ""]));
        print("  " + name + "  type=" + tname + "  NOT OPENED (" +
            (err === null ? "null" : err) + ")");
        continue;
    }

    var bd = imp.getBitDepth();
    var st = imp.getStack();
    var digests = [], labels = [];
    for (var s = 1; s <= imp.getStackSize(); s++) {
        digests.push(md5hex(planeBytes(st.getProcessor(s), bd)));
        var lab = st.getSliceLabel(s);
        labels.push(lab === null ? "" : lab);
    }
    var cal = imp.getCalibration();
    // The reader that actually produced it. `getFileInfo().fileFormat` is ij1's
    // own enum; the class name is what says whether a plugin was involved.
    var fi = null, fmt = "";
    try { fi = imp.getOriginalFileInfo(); } catch (e3) {}
    if (fi !== null) fmt = "FileInfo.fileFormat=" + fi.fileFormat;

    rows.push(tsv([name, size, ft, tname, fmt,
        imp.getWidth(), imp.getHeight(), imp.getStackSize(), bd,
        imp.getNChannels(), imp.getNSlices(), imp.getNFrames(),
        imp.getDisplayRangeMin(), imp.getDisplayRangeMax(),
        imp.getProcessor().isInvertedLut(),
        cal.pixelWidth, cal.pixelHeight, cal.pixelDepth, cal.getUnit(),
        cal.getFunction(), labels.join("|"), digests.join(",")]));

    print("  " + name + "  type=" + tname + "  " + imp.getWidth() + "x" +
        imp.getHeight() + "x" + imp.getStackSize() + "  " + bd + "-bit  range=" +
        imp.getDisplayRangeMin() + ".." + imp.getDisplayRangeMax());

    imp.close();
    imp.flush();
    imp = null;
    st = null;
}

var w = new java.io.OutputStreamWriter(
    new FileOutputStream(OUT + "/slice-reference.tsv"), "UTF-8");
w.write(rows.join("\n") + "\n");
w.close();
print("\nslice-reference.tsv  " + (rows.length - 1) + " rows in " + OUT);

// Show Info for the two formats that matter, verbatim, as its own file: the TSV
// row is a summary and this is the thing a teammate would actually read.
var info = [];
var samples = ["z35250_green_cam0_l12decon.tif", "z35250_green_cam0.pgm"];
for (var i2 = 0; i2 < samples.length; i2++) {
    var im2 = new Opener().openImage(SLICE + "/" + samples[i2]);
    if (im2 === null) { info.push("=== " + samples[i2] + " ===\nNOT OPENED"); continue; }
    // ImagePlus.getProperty("Info") is what Image > Show Info... prints for the
    // file's own metadata; ij1 adds the dimension block around it at display time.
    var p = im2.getProperty("Info");
    info.push("=== " + samples[i2] + " ===\n" +
        "getInfoProperty: " + (p === null ? "(none)" : p) + "\n" +
        "getOriginalFileInfo: " + im2.getOriginalFileInfo());
    im2.close();
}
var w2 = new java.io.OutputStreamWriter(
    new FileOutputStream(OUT + "/slice-showinfo.txt"), "UTF-8");
w2.write(info.join("\n\n") + "\n");
w2.close();
print("slice-showinfo.txt written");

// -------------------------------------------------------------------------
// Three ij1 behaviours the findings rest on, measured rather than reasoned
// about, so `tests/test_slice_readers.py` has something to diff against. A
// reference asset nobody diffs against is not evidence.
// -------------------------------------------------------------------------
var q = [tsv(["what", "input", "result"])];

// 1. `Opener.types` against `Opener`'s own type constants. The constants carry
//    the comment `// don't forget to also update 'types'` and somebody did.
var CONSTANTS = ["UNKNOWN", "TIFF", "DICOM", "FITS", "PGM", "JPEG", "GIF", "LUT",
    "BMP", "ZIP", "JAVA_OR_TEXT", "ROI", "TEXT", "PNG", "TIFF_AND_DICOM",
    "CUSTOM", "AVI", "OJJ", "TABLE", "RAW"];
q.push(tsv(["Opener.types.length", "", Opener.types.length]));
q.push(tsv(["Opener constant count", "", CONSTANTS.length]));
for (var c = 0; c < CONSTANTS.length; c++) {
    var got;
    try { got = Opener.types[c]; }
    catch (e4) { got = "THROWS " + e4.getClass().getSimpleName(); }
    q.push(tsv(["Opener.types[i]", c + " " + CONSTANTS[c], got]));
}

// 2. `Opener.getFileFormat` on one file per type from AVI upward, which is where
//    the misalignment starts. Written into the build dir so the probe carries its
//    own specimens and needs nothing on the machine.
var PROBES = [["probe.avi", "RIFF0000AVI LIST"], ["probe.ojj", "ojj rest"],
              ["probe.csv", "a,b\n1,2\n"], ["probe.raw", "rawdata"]];
var pdir = OUT + "/probes";
new File(pdir).mkdirs();
for (var p2 = 0; p2 < PROBES.length; p2++) {
    var pf = pdir + "/" + PROBES[p2][0];
    var os = new FileOutputStream(pf);
    os.write(PROBES[p2][1].getBytes("ISO-8859-1"));
    os.close();
    var ftype, fname;
    try { ftype = new Opener().getFileType(pf); } catch (e5) { ftype = "THREW"; }
    try { fname = Opener.getFileFormat(pf); }
    catch (e6) { fname = "THROWS " + e6.getClass().getSimpleName(); }
    q.push(tsv(["Opener.getFileFormat", PROBES[p2][0],
        "getFileType=" + ftype + " getFileFormat=" + fname]));
}

// 3. What `ResultsTable.open` makes of the slice's own index csv, whose first
//    line is a `#` provenance comment. ij1 has no comment convention.
var ResultsTable = Java.type("ij.measure.ResultsTable");
try {
    var rt = ResultsTable.open(SLICE + "/zstack_index.csv");
    q.push(tsv(["ResultsTable.open", "zstack_index.csv",
        "rows=" + rt.size() + " lastColumn=" + rt.getLastColumn()]));
    q.push(tsv(["ResultsTable headings", "zstack_index.csv",
        rt.getColumnHeadings()]));
    q.push(tsv(["ResultsTable row 0", "zstack_index.csv", rt.getRowAsString(0)]));
} catch (e7) {
    q.push(tsv(["ResultsTable.open", "zstack_index.csv", "THREW " + e7]));
}

// 4. Whether a sequence import would trip on the two sidecars. Measured on a
//    name-identical replica with 4x3 pixels: the filter and the sort are under
//    test, not the data, and 1.6 GB would prove nothing extra.
var FolderOpener = Java.type("ij.plugin.FolderOpener");
var StringSorter = Java.type("ij.util.StringSorter");
var rep = OUT + "/seqreplica";
new File(rep).mkdirs();
var zs = ["35000", "35250"], chs = ["green_cam0", "green_cam1", "red_cam0", "red_cam1"];
var os2 = new FileOutputStream(rep + "/run_args.json");
os2.write('{"tool":"25_ZStack_4Channel.py"}'.getBytes("UTF-8")); os2.close();
var os3 = new FileOutputStream(rep + "/zstack_index.csv");
os3.write("# instrument,m06066\nz_dac,file\n35000,x.pgm\n".getBytes("UTF-8")); os3.close();
for (var zi = 0; zi < zs.length; zi++) {
    for (var ci = 0; ci < chs.length; ci++) {
        var o4 = new FileOutputStream(rep + "/z" + zs[zi] + "_" + chs[ci] + ".pgm");
        o4.write("P5\n4 3\n65535\n".getBytes("ISO-8859-1"));
        var bb2 = ByteBuffer.allocate(24);              // 12 big-endian samples
        for (var v2 = 0; v2 < 12; v2++) bb2.putShort(v2);
        o4.write(bb2.array());
        o4.close();
    }
}
var rawList = new File(rep).list();
java.util.Arrays.sort(rawList);
var trimmed = new FolderOpener().trimFileList(rawList);
q.push(tsv(["FolderOpener.trimFileList", rawList.length + " names",
    "kept=" + (trimmed === null ? 0 : trimmed.length)]));
q.push(tsv(["FolderOpener.trimFileList kept", "", java.util.Arrays.toString(trimmed)]));
q.push(tsv(["StringSorter.sortNumerically[0]", "",
    StringSorter.sortNumerically(trimmed)[0]]));
for (var e8 = 0; e8 < 3; e8++) {
    var nm = ["run_args.json", "zstack_index.csv", "notes.txt"][e8];
    q.push(tsv(["FolderOpener.excludedFileType", nm,
        FolderOpener.excludedFileType(nm)]));
}
var seq = FolderOpener.open(rep, "");
q.push(tsv(["FolderOpener.open", "the replica folder",
    seq === null ? "null" : seq.getWidth() + "x" + seq.getHeight() + "x" +
        seq.getStackSize() + " " + seq.getBitDepth() + "-bit"]));

var w3 = new java.io.OutputStreamWriter(
    new FileOutputStream(OUT + "/slice-quirks.tsv"), "UTF-8");
w3.write(q.join("\n") + "\n");
w3.close();
print("slice-quirks.tsv  " + (q.length - 1) + " rows");

// halt, not quit -- see the header.
Runtime.getRuntime().halt(0);
