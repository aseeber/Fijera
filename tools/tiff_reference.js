// What an ImageJ TIFF *is*, written and read back by the team's own Fiji.
//
// Run:
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//        --run tools/tiff_reference.js
//
// Writes `build/tiff-reference/`: four specimens Fiji itself saved, plus
// `tiff-reference.tsv` recording what Fiji recovers from each one. Findings in
// `docs/wayfinder/reader-packages.md` (#31).
//
// WHY THIS EXISTS AT ALL
// ---------------------
// #28 measured *pixels* and said so: the slice's own TIFF was written by
// `tifffile.py` and carries no ImageJ header, so nothing there covers the
// metadata an ij1-written TIFF puts in `ImageDescription` and in the two private
// tags 50838/50839. "Which reader package" turns on exactly that, because a
// PyFiji that cannot read a TIFF a teammate saved out of Fiji is a PyFiji nobody
// can hand a file to. So the subject here is a file **Fiji wrote**, and the
// reference is **Fiji's own read of it**.
//
// The specimens are deliberately 64x64: the question is which metadata survives a
// round trip, and 4 MB of pixels would answer it no better while making the
// fixtures uncommittable. Every one is `IJ.saveAsTiff`, the same call
// `File > Save As > Tiff...` makes.
//
// FOUR SPECIMENS, EACH FOR A DIFFERENT PART OF THE WRITER
// -----------------------------------------------------
//   composite  c=2 z=3 t=2, per-channel LUTs and ranges, hyperstack, labels,
//              calibration, frame interval, Info -- the whole header
//   single     one 16-bit plane, an INVERTED LUT, an ROI and a 2-roi Overlay
//   float      GRAY32, which is SAMPLE_FORMAT=3 and a different reader path
//   rgb        24-bit, photometric=2, where "bit depth" stops being a number
//
// It exits with `Runtime.getRuntime().halt(0)`, which bypasses ij1's `quit()` so
// `~/.imagej/IJ_Prefs.txt` is never rewritten. Back it up anyway before running.
// Property names must be dotless and the output path is hardcoded: the launcher
// swallows a `-D` whose value is an absolute Windows path (docs/agents/measuring.md).

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var CompositeImage = Java.type("ij.CompositeImage");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var Overlay = Java.type("ij.gui.Overlay");
var Opener = Java.type("ij.io.Opener");
var TiffDecoder = Java.type("ij.io.TiffDecoder");
var FileSaver = Java.type("ij.io.FileSaver");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var Runtime = Java.type("java.lang.Runtime");
var MessageDigest = Java.type("java.security.MessageDigest");
var Arrays = Java.type("java.util.Arrays");

var OUT = "F:/PyFiji/build/tiff-reference";
new File(OUT).mkdirs();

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

function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++)
        out.push(String(cols[i]).replace(/[\t\r\n]+/g, "\\n"));
    return out.join("\t");
}

var rows = [tsv(["specimen", "what", "value"])];
function rec(spec, what, value) {
    rows.push(tsv([spec, what, value === null ? "(null)" : value]));
    print("  " + spec + "  " + what + " = " + value);
}

// ---------------------------------------------------------------------------
// 1. composite: c=2 z=3 t=2, the whole header at once
// ---------------------------------------------------------------------------
var W = 64, H = 64;
var st = new ImageStack(W, H);
// Plane values are a function of the index so a mismatch names its own plane.
for (var i = 0; i < 12; i++) {
    var sp = new ShortProcessor(W, H);
    for (var y = 0; y < H; y++)
        for (var x = 0; x < W; x++)
            sp.set(x, y, (x * 7 + y * 13 + i * 1000) & 0xffff);
    st.addSlice("plane-" + (i + 1) + "-label", sp);
}
var comp = new ImagePlus("composite", st);
comp.setDimensions(2, 3, 2);                 // c, z, t
comp.setOpenAsHyperStack(true);
var cal = comp.getCalibration();
cal.pixelWidth = 0.325; cal.pixelHeight = 0.325; cal.pixelDepth = 1.5;
cal.setUnit("micron");
cal.frameInterval = 0.25; cal.setTimeUnit("sec");
comp.setProperty("Info", "acquired-by: tiff_reference.js\nline2: kept?");
var ci = new CompositeImage(comp, CompositeImage.COMPOSITE);
// Per-channel LUT and range, which is the part one store per channel has to carry.
ci.setPosition(1, 1, 1); IJ.run(ci, "Red", ""); ci.setDisplayRange(10, 3000);
ci.setPosition(2, 1, 1); IJ.run(ci, "Green", ""); ci.setDisplayRange(500, 9000);
new FileSaver(ci).saveAsTiff(OUT + "/composite.tif");
print("wrote composite.tif");

// ---------------------------------------------------------------------------
// 2. single: one 16-bit plane, inverted LUT, an ROI and an Overlay
// ---------------------------------------------------------------------------
var sp2 = new ShortProcessor(W, H);
for (var y2 = 0; y2 < H; y2++)
    for (var x2 = 0; x2 < W; x2++)
        sp2.set(x2, y2, x2 * 100 + y2);
var single = new ImagePlus("single", sp2);
single.setDisplayRange(100, 900);
IJ.run(single, "Invert LUT", "");
single.setRoi(new Roi(8, 12, 20, 30));
var ov = new Overlay();
ov.add(new Roi(1, 2, 3, 4));
ov.add(new OvalRoi(20, 20, 10, 10));
single.setOverlay(ov);
single.getCalibration().setUnit("inch");
new FileSaver(single).saveAsTiff(OUT + "/single.tif");
print("wrote single.tif");

// ---------------------------------------------------------------------------
// 3. float: GRAY32, SAMPLE_FORMAT=3
// ---------------------------------------------------------------------------
var fp = new FloatProcessor(W, H);
for (var y3 = 0; y3 < H; y3++)
    for (var x3 = 0; x3 < W; x3++)
        fp.setf(x3, y3, x3 + y3 / 8.0);
var flt = new ImagePlus("float", fp);
flt.setDisplayRange(0.5, 60.25);
new FileSaver(flt).saveAsTiff(OUT + "/float.tif");
print("wrote float.tif");

// ---------------------------------------------------------------------------
// 3b. micron: the escape path, on the commonest unit in microscopy.
//
// `Calibration.sanitizeUnit` turns "um" into "µm" (`Calibration.java`), and
// `FileSaver.appendEscapedLine` then writes every character outside 0x20..0x7e as
// a `\uXXXX` escape -- so the description on disk says `unit=µm` and ij1 gets
// the character back only because `decodeDescriptionString` parses the whole
// string with `Properties.load` (`FileOpener.java:613`). A reader that splits the
// description on "=" itself recovers the seven literal characters instead. This
// specimen is what makes that a measurement rather than a reading of the source.
// ---------------------------------------------------------------------------
var st5 = new ImageStack(W, H);
for (var i5 = 0; i5 < 3; i5++) {
    var sp5 = new ShortProcessor(W, H);
    for (var y5 = 0; y5 < H; y5++)
        for (var x5 = 0; x5 < W; x5++)
            sp5.set(x5, y5, (x5 + y5 * 64 + i5 * 500) & 0xffff);
    st5.addSlice("", sp5);
}
var mic = new ImagePlus("micron", st5);
var mcal = mic.getCalibration();
mcal.pixelWidth = 0.1625; mcal.pixelHeight = 0.1625; mcal.pixelDepth = 0.5;
mcal.setUnit("um");                    // -> "µm"
mcal.setZUnit("nm");                   // a second unit, so zunit= is written too
mcal.frameInterval = 2.5;
mic.setDisplayRange(3, 1700);
new FileSaver(mic).saveAsTiff(OUT + "/micron.tif");
print("wrote micron.tif  unit=" + mcal.getUnit() +
      " (codepoint " + mcal.getUnit().charCodeAt(0) + ")");

// ---------------------------------------------------------------------------
// 4. rgb: 24-bit, photometric=2
// ---------------------------------------------------------------------------
var cp = new ColorProcessor(W, H);
for (var y4 = 0; y4 < H; y4++)
    for (var x4 = 0; x4 < W; x4++)
        cp.set(x4, y4, (x4 << 16) | (y4 << 8) | ((x4 + y4) & 0xff));
new FileSaver(new ImagePlus("rgb", cp)).saveAsTiff(OUT + "/rgb.tif");
print("wrote rgb.tif");

// ---------------------------------------------------------------------------
// Read every one back through `Opener` and record what Fiji recovers. This is
// the reference: not "what the spec says the header holds" but what ij1 itself
// gets out of a file it wrote thirty lines ago.
// ---------------------------------------------------------------------------
var SPECS = ["composite", "single", "micron", "float", "rgb"];
var descriptions = [];

for (var s = 0; s < SPECS.length; s++) {
    var name = SPECS[s];
    var path = OUT + "/" + name + ".tif";
    rec(name, "bytes", new File(path).length());

    // The tag-level view first: `TiffDecoder` with debugging on dumps every IFD
    // entry it walked, which is the only place the private tags are visible as
    // tags rather than as their effects.
    var td = new TiffDecoder(OUT, name + ".tif");
    td.enableDebugging();
    var fis = td.getTiffInfo();
    rec(name, "IFDs", fis.length);
    var fi = fis[0];
    rec(name, "fi.fileType", fi.fileType);
    rec(name, "fi.compression", fi.compression);
    rec(name, "fi.nImages", fi.nImages);
    rec(name, "fi.width x height", fi.width + "x" + fi.height);
    rec(name, "fi.intelByteOrder", fi.intelByteOrder);
    rec(name, "fi.unit", fi.unit);
    rec(name, "fi.pixelWidth", fi.pixelWidth);
    rec(name, "fi.pixelDepth", fi.pixelDepth);
    rec(name, "fi.frameInterval", fi.frameInterval);
    rec(name, "fi.displayRanges",
        fi.displayRanges === null ? "(null)" : Arrays.toString(fi.displayRanges));
    rec(name, "fi.sliceLabels",
        fi.sliceLabels === null ? "(null)" : fi.sliceLabels.length + " " +
            Arrays.toString(fi.sliceLabels));
    // Two LUT fields, and which one is populated is itself the finding: a
    // COLOR_MAP tag lands in reds/greens/blues, the private "luts" metadata in
    // channelLuts. A composite writes the second and an inverted LUT the first.
    rec(name, "fi.channelLuts", fi.channelLuts === null ? "(null)" :
        fi.channelLuts.length + " luts");
    if (fi.channelLuts !== null)
        for (var L = 0; L < fi.channelLuts.length; L++)
            rec(name, "fi.channelLuts[" + L + "] md5", md5hex(fi.channelLuts[L]));
    rec(name, "fi.lutSize", fi.lutSize);
    rec(name, "fi.reds md5", fi.reds === null ? "(null)" : md5hex(fi.reds));
    rec(name, "fi.roi", fi.roi === null ? "(null)" : fi.roi.length + " bytes");
    rec(name, "fi.overlay",
        fi.overlay === null ? "(null)" : fi.overlay.length + " rois");
    rec(name, "fi.info", fi.info === null ? "(null)" : JSON.stringify("" + fi.info));
    rec(name, "fi.properties",
        fi.properties === null ? "(null)" : Arrays.toString(fi.properties));
    rec(name, "fi.plot", fi.plot === null ? "(null)" : fi.plot.length + " bytes");
    rec(name, "fi.samplesPerPixel", fi.samplesPerPixel);
    rec(name, "fi.metaDataTypes", fi.metaDataTypes === null ? "(null)" :
        Arrays.toString(fi.metaDataTypes));
    rec(name, "fi.description length",
        fi.description === null ? "(null)" : fi.description.length);
    descriptions.push("=== " + name + ".tif ===\n" +
        (fi.description === null ? "(null)" : fi.description));
    // The debug dump, verbatim: every tag TiffDecoder saw. `dInfo` is private
    // (`TiffDecoder.java:73`) and lands on the first FileInfo (`:841`).
    descriptions.push("--- TiffDecoder debug dump ---\n" + fi.debugInfo);

    // Now the `ImagePlus` level -- the same file opened the way a user opens it.
    var imp = new Opener().openImage(path);
    if (imp === null) { rec(name, "openImage", "NULL"); continue; }
    rec(name, "imp c/z/t", imp.getNChannels() + "/" + imp.getNSlices() + "/" +
        imp.getNFrames());
    rec(name, "imp stackSize", imp.getStackSize());
    rec(name, "imp bitDepth", imp.getBitDepth());
    rec(name, "imp isComposite", imp.isComposite());
    if (imp.isComposite()) rec(name, "imp compositeMode", imp.getCompositeMode());
    rec(name, "imp isInvertedLut", imp.getProcessor().isInvertedLut());
    if (imp.isComposite()) {
        var cimp = imp;
        for (var c = 1; c <= imp.getNChannels(); c++) {
            cimp.setPosition(c, 1, 1);
            rec(name, "imp ch" + c + " range",
                cimp.getDisplayRangeMin() + ".." + cimp.getDisplayRangeMax());
            var lut = cimp.getChannelLut(c);
            // `getReds` fills a caller-supplied array rather than returning one,
            // so the 768 bytes are assembled here.
            var rgb = new (Java.type("byte[]"))(768);
            var rr = new (Java.type("byte[]"))(256);
            var gg = new (Java.type("byte[]"))(256);
            var bb = new (Java.type("byte[]"))(256);
            lut.getReds(rr); lut.getGreens(gg); lut.getBlues(bb);
            for (var k = 0; k < 256; k++) {
                rgb[k] = rr[k]; rgb[256 + k] = gg[k]; rgb[512 + k] = bb[k];
            }
            rec(name, "imp ch" + c + " lut md5", md5hex(rgb));
        }
    } else {
        rec(name, "imp range",
            imp.getDisplayRangeMin() + ".." + imp.getDisplayRangeMax());
    }
    var ical = imp.getCalibration();
    rec(name, "imp cal", ical.pixelWidth + "/" + ical.pixelHeight + "/" +
        ical.pixelDepth + " " + ical.getUnit() + " fi=" + ical.frameInterval);
    rec(name, "imp Info", imp.getProperty("Info") === null ? "(null)" :
        JSON.stringify("" + imp.getProperty("Info")));
    rec(name, "imp roi", imp.getRoi() === null ? "(null)" : "" + imp.getRoi());
    rec(name, "imp overlay", imp.getOverlay() === null ? "(null)" :
        imp.getOverlay().size() + " rois: " + imp.getOverlay().get(0));
    var labels = [];
    for (var s2 = 1; s2 <= imp.getStackSize(); s2++) {
        var lab = imp.getStack().getSliceLabel(s2);
        labels.push(lab === null ? "" : lab);
    }
    rec(name, "imp sliceLabels", labels.join("|"));
    // Pixel digests, little-endian, so the Python side can prove it read the
    // same samples and not merely the same shape.
    var digests = [];
    var ByteBuffer = Java.type("java.nio.ByteBuffer");
    var ByteOrder = Java.type("java.nio.ByteOrder");
    for (var s3 = 1; s3 <= imp.getStackSize(); s3++) {
        var ip = imp.getStack().getProcessor(s3);
        var px = ip.getPixels();
        var bd = imp.getBitDepth();
        var bytes;
        if (bd === 8) bytes = px;
        else {
            var bpp = bd === 16 ? 2 : 4;
            var bb2 = ByteBuffer.allocate(W * H * bpp).order(ByteOrder.LITTLE_ENDIAN);
            if (bd === 16) bb2.asShortBuffer().put(px);
            else if (bd === 24) bb2.asIntBuffer().put(px);
            else bb2.asFloatBuffer().put(px);
            bytes = bb2.array();
        }
        digests.push(md5hex(bytes));
    }
    rec(name, "imp planeMd5", digests.join(","));
    imp.close();
}

// ---------------------------------------------------------------------------
// Which compressions the team's own Fiji actually opens. `ImageReader.uncompress`
// dispatches on five constants and JPEG goes out to `ImageIO`, but a switch
// statement is not a measurement: these are real files, written by Pillow
// (`tools/tiff_compressed.py --write`), opened here, and digested against the
// uncompressed original so "opened" means the same pixels and not merely a
// window. It is what says whether a PyFiji that cannot decode LZW has a fidelity
// gap or a non-problem.
// ---------------------------------------------------------------------------
var CDIR = OUT + "/compr";
var CSPECS = ["none", "packbits", "lzw", "lzw_pred", "deflate", "deflate_pred",
              "jpeg"];
if (new File(CDIR).exists()) {
    for (var ci2 = 0; ci2 < CSPECS.length; ci2++) {
        var cname = CSPECS[ci2];
        var cpath = CDIR + "/" + cname + ".tif";
        if (!new File(cpath).exists()) { rec("compr", cname, "MISSING"); continue; }
        var cfi = null;
        try {
            cfi = new TiffDecoder(CDIR, cname + ".tif").getTiffInfo()[0];
        } catch (ec) { rec("compr", cname + " decode", "THREW " + ec); }
        var cimp2 = null, cerr = null;
        try { cimp2 = new Opener().openImage(cpath); }
        catch (ec2) { cerr = "" + ec2; }
        if (cimp2 === null) {
            rec("compr", cname, "NOT OPENED " + (cerr === null ? "(null)" : cerr) +
                (cfi === null ? "" : " fi.compression=" + cfi.compression));
            continue;
        }
        var cip = cimp2.getProcessor();
        var cbd = cimp2.getBitDepth();
        var cpx = cip.getPixels();
        var cbytes;
        if (cbd === 8) cbytes = cpx;
        else {
            var ByteBuffer3 = Java.type("java.nio.ByteBuffer");
            var ByteOrder3 = Java.type("java.nio.ByteOrder");
            var bb3 = ByteBuffer3.allocate(cip.getWidth() * cip.getHeight() * 2)
                .order(ByteOrder3.LITTLE_ENDIAN);
            bb3.asShortBuffer().put(cpx);
            cbytes = bb3.array();
        }
        rec("compr", cname, "fi.compression=" + (cfi === null ? "?" : cfi.compression) +
            " " + cip.getWidth() + "x" + cip.getHeight() + " " + cbd + "-bit md5=" +
            md5hex(cbytes));
        cimp2.close();
    }
} else {
    rec("compr", "specimens", "ABSENT - run tools/tiff_compressed.py --write first");
}

var w = new java.io.OutputStreamWriter(
    new FileOutputStream(OUT + "/tiff-reference.tsv"), "UTF-8");
w.write(rows.join("\n") + "\n");
w.close();
print("\ntiff-reference.tsv  " + (rows.length - 1) + " rows in " + OUT);

var w2 = new java.io.OutputStreamWriter(
    new FileOutputStream(OUT + "/tiff-descriptions.txt"), "UTF-8");
w2.write(descriptions.join("\n\n") + "\n");
w2.close();
print("tiff-descriptions.txt written");

Runtime.getRuntime().halt(0);
