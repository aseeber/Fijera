// What ij1 makes of `ij.plugin.filter.AVI_Writer.writeImage`, measured by ij1 itself with no
// Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/avi_writer_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/avi_writer_reference.js
//   .venv/Scripts/python.exe tools/avi_writer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess.
//
// Writes `docs/wayfinder/avi-writer-reference.tsv` and `-env.tsv`, which
// `tools/avi_writer_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/avi-writer-rows.md`
// ([#410](https://github.com/aseeber/PyFiji/issues/410)).
//
// `writeImage` IS DRIVEN AND `run` IS NOT, AND THE REASON IS THE CHOOSER
// =====================================================================
// `AVI_Writer.run:94-113` is `showDialog` -- a `GenericDialog` with one Choice and one
// numeric field -- and then `new SaveDialog("Save as AVI...", ...)`, whose `getFileName()`
// is an AWT `FileDialog` on this platform. `writeImage(imp, path, compression, quality)` at
// `:138` is `public`, takes the path the chooser would have produced, and is the whole of
// the file format. So the click is `ij.io.SaveDialog`'s to answer -- the same gap
// `ij.plugin.filter.Writer`'s eleven rows name since
// [#449](https://github.com/aseeber/PyFiji/issues/449) -- and the bytes are measurable here.
//
// EVERY BYTE IS RECORDED, IN FOUR COLUMNS THAT TILE THE FILE
// ==========================================================
// `endHeadPointer` is `4096+((nAvixChunksEstimate*16+1000)/1024)*1024` (`:196`) and
// `nAvixChunksEstimate` is 0 for every specimen here, so the reserved header region is
// **exactly 4096 bytes** on all of them. Inside it the palette, when written, is a fixed
// 1024 bytes at offset 220. So
//
//     hdr      [0, 212)          RIFF, avih, strh and the 40-byte BITMAPINFOHEADER
//     lut      [212, 1236)       `writeLUT`'s 4*256 bytes, or `-` when bytesPerPixel==3
//     trailer  [212+lutLen, 4096)  'strn', the 'indx'-overwritten-by-'JUNK' region, padding
//     body     [4096, EOF)       LIST 'movi', the frames, and 'idx1'
//
// and `md5` over the whole file is the cell that cannot be satisfied by getting three of the
// four right. `hdr`, `trailer` and `body` are run-length hex (`xx` or `xx*n` for runs of four
// or more), which is what makes a 4 KiB file with a 2.8 KiB zero pad fit in a table cell.
//
// THE 'indx' CHUNK IS WRITTEN AND THEN UNWRITTEN, AND THE UNWRITING IS NOT A TRUNCATION
// ====================================================================================
// `:150-155` always writes an `indx` index-of-indices and a `JUNK` pad out to
// `endHeadPointer`. `:426-432` then overwrites the four signature bytes with `JUNK` and
// rewrites the size -- and **leaves the old `indx` payload in place**, because nothing
// zeroes it. So `wLongsPerEntry=4`, `bIndexType=0` and the `00db`/`00dc` fourcc are still
// on disk inside what is now a padding chunk. That is in the `trailer` cell, it is not a
// bug, and a transcription that wrote zeros there would differ from ij1 in 24 bytes nobody
// would think to look at.
//
// THE COMPRESSED ARMS ARE MEASURED AND MARKED `gated`
// ===================================================
// `writeCompressedFrame:527-535` is `ImageIO.write(bi, "jpeg"|"png", raOutputStream)`, so the
// frame bytes are `javax.imageio`'s encoder output and not ij1's. They are recorded -- length
// and digest -- so the refusal PyFiji raises is a measured one rather than an assertion, and
// `--compare` checks that PyFiji **raises** on those rows rather than skipping them.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
// is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var AVI_Writer = Java.type("ij.plugin.filter.AVI_Writer");
var Animator = Java.type("ij.plugin.Animator");
var Prefs = Java.type("ij.Prefs");
var MessageDigest = Java.type("java.security.MessageDigest");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var JByteArray = Java.type("byte[]");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/avi-writer-reference.tsv";
var ENV = REPO + "/docs/wayfinder/avi-writer-env.tsv";
var WORK = REPO + "/build/avi-writer-out";

function step(msg) { System.out.println("[avi] " + msg); }

// The ambient state, read before anything else -- #89's rule: the witness is the key set.
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeys() {
    var t = IJPREFS_FIELD.get(null);
    var keys = [];
    var e = t.keys();
    while (e.hasMoreElements()) keys.push("" + e.nextElement());
    keys.sort();
    return keys;
}
var PREF_KEYS_BEFORE = prefKeys();

// `AVI_Writer.jpegQuality` (`:62`) is the class's one mutable static. `writeImage:145-147`
// clamps its argument into it, so the field is read here before and after the sweep.
var QUALITY_FIELD = AVI_Writer.class.getDeclaredField("jpegQuality");
QUALITY_FIELD.setAccessible(true);
var QUALITY_BEFORE = QUALITY_FIELD.get(null);

// ---------------------------------------------------------------------------
// The specimens. Both sides build from the rule -- no file is opened, so nothing here
// depends on a TIFF reader agreeing with a TIFF writer.
//
//   name -> [bits, w, h, depth, lut, fps]
//
// `lut` is "ramp" (no colour model set, so `makeDefaultColorModel`'s grey ramp),
// "inv" (a descending ramp), "short" (a 16-entry map, which is the only way to reach
// `writeLUT:557`'s `i<mapSize` false arm) or "-" for RGB.
//
// The widths are chosen for `linePad` (`:186-188`): 8-bit 5 wide pads 3, 8-bit 4 wide pads
// 0, RGB 5 wide pads 1 and RGB 4 wide pads 0. `one8` is the `zDim==1` arm of `:341`, which
// reads `imp.getProcessor()` instead of `imp.getStack().getProcessor(1)`.
var SPECIMENS = {
    g8:    [8,  5, 4, 3, "ramp",  0.0],
    q8:    [8,  4, 3, 2, "ramp",  7.5],
    inv8:  [8,  5, 4, 2, "inv",   0.0],
    map8:  [8,  5, 4, 2, "short", 0.0],
    one8:  [8,  5, 4, 1, "ramp",  0.0],
    s16:   [16, 5, 4, 3, "ramp",  0.0],
    f32:   [32, 5, 4, 2, "ramp",  0.0],
    rgb:   [24, 5, 4, 2, "-",     0.0],
    qrgb:  [24, 4, 3, 2, "-",     3.0],
    slow8: [8,  4, 4, 2, "ramp",  0.2],
    fast8: [8,  4, 4, 2, "ramp",  100.0]
};
var SPECIMEN_ORDER = ["g8", "q8", "inv8", "map8", "one8", "s16", "f32",
                      "rgb", "qrgb", "slow8", "fast8"];

// One pixel of one slice, `s` one-based. Mirrored character for character by
// `avi_writer_survey.value_at`, which is the only thing that makes the two sides comparable.
function valueAt(name, s, x, y) {
    if (name === "g8")    return (s * 7 + x * 3 + y * 13) % 256;
    if (name === "q8")    return (s * 31 + x * 11 + y * 5) % 256;
    if (name === "inv8")  return (s * 19 + x * 4 + y * 6) % 256;
    if (name === "map8")  return (s * 3 + x * 2 + y) % 256;
    if (name === "one8")  return (x * 7 + y * 3) % 256;
    if (name === "s16")   return ((x * 313 + y * 37 + s * 1000) % 4000) + 50;
    if (name === "f32")   return (s * 2.5) + (x * 0.25) - (y * 1.5);
    if (name === "rgb")   return (((s * 40 + x * 9) % 256) * 65536 +
                                 ((s * 17 + y * 11) % 256) * 256 +
                                 ((s * 5 + x * 3 + y * 7) % 256));
    if (name === "qrgb")  return (((s * 30 + x * 13) % 256) * 65536 +
                                 ((s * 21 + y * 7) % 256) * 256 +
                                 ((s * 9 + x * 5 + y * 3) % 256));
    if (name === "slow8") return (s * 23 + x * 15 + y * 9) % 256;
    return (s * 5 + x * 21 + y * 3) % 256;                       // fast8
}

function lutFor(kind) {
    if (kind === "inv") {
        var r = new JByteArray(256), g = new JByteArray(256), b = new JByteArray(256);
        for (var i = 0; i < 256; i++) {
            r[i] = (255 - i) << 24 >> 24;
            g[i] = (255 - i) << 24 >> 24;
            b[i] = (255 - i) << 24 >> 24;
        }
        return new IndexColorModel(8, 256, r, g, b);
    }
    if (kind === "short") {
        var r2 = new JByteArray(16), g2 = new JByteArray(16), b2 = new JByteArray(16);
        for (var j = 0; j < 16; j++) {
            r2[j] = (j * 17) << 24 >> 24;
            g2[j] = (255 - j * 17) << 24 >> 24;
            b2[j] = (j * 3) << 24 >> 24;
        }
        return new IndexColorModel(8, 16, r2, g2, b2);
    }
    return null;
}

function processorFor(name, s) {
    var spec = SPECIMENS[name];
    var bits = spec[0], w = spec[1], h = spec[2];
    var ip;
    if (bits === 8) {
        ip = new ByteProcessor(w, h);
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++) ip.set(x, y, valueAt(name, s, x, y));
        var cm = lutFor(spec[4]);
        if (cm !== null) ip.setColorModel(cm);
    } else if (bits === 16) {
        ip = new ShortProcessor(w, h);
        for (var y2 = 0; y2 < h; y2++)
            for (var x2 = 0; x2 < w; x2++) ip.set(x2, y2, valueAt(name, s, x2, y2));
    } else if (bits === 32) {
        ip = new FloatProcessor(w, h);
        for (var y3 = 0; y3 < h; y3++)
            for (var x3 = 0; x3 < w; x3++) ip.setf(x3, y3, valueAt(name, s, x3, y3));
    } else {
        ip = new ColorProcessor(w, h);
        for (var y4 = 0; y4 < h; y4++)
            for (var x4 = 0; x4 < w; x4++)
                ip.set(x4, y4, valueAt(name, s, x4, y4) | 0xff000000);
    }
    return ip;
}

function imageFor(name) {
    var spec = SPECIMENS[name];
    var w = spec[1], h = spec[2], depth = spec[3], fps = spec[5];
    var stack = new ImageStack(w, h);
    for (var s = 1; s <= depth; s++)
        stack.addSlice(name + "-" + s, processorFor(name, s));
    var imp = new ImagePlus(name, stack);
    imp.getCalibration().fps = fps;
    return imp;
}

// ---------------------------------------------------------------------------
// Byte readers
var HEX = "0123456789abcdef";
function hex2(v) {
    var b = v & 0xff;
    return HEX.charAt(b >> 4) + HEX.charAt(b & 15);
}

/** Run-length hex over `bytes[from, to)`: `xx` per byte, `xx*n` for a run of four or more.
 *  Mirrored by `avi_writer_survey.rle_hex`. */
function rleHex(bytes, from, to) {
    if (from >= to) return "-";
    var out = [];
    var i = from;
    while (i < to) {
        var v = bytes[i] & 0xff;
        var j = i + 1;
        while (j < to && (bytes[j] & 0xff) === v) j++;
        var n = j - i;
        if (n >= 4) out.push(hex2(v) + "*" + n);
        else for (var k = 0; k < n; k++) out.push(hex2(v));
        i = j;
    }
    return out.join(",");
}

function md5Of(bytes, from, to) {
    var md = MessageDigest.getInstance("MD5");
    md.update(bytes, from, to - from);
    var d = md.digest();
    var s = "";
    for (var i = 0; i < d.length; i++) s += hex2(d[i]);
    return s;
}

// ---------------------------------------------------------------------------
var COLUMNS = ["specimen", "compression", "fps", "quality", "gated",
               "outcome", "bytes", "bpp", "md5", "hdr", "lut", "trailer", "body", "note"];
var rows = [];
var okCount = 0, threwCount = 0, caseThrewCount = 0;

//: `writeImage`'s reserved header region, `:196` with `nAvixChunksEstimate==0`.
var END_HEAD = 4096;
//: `writeLUT` writes `4*256` bytes and the BITMAPINFOHEADER ends at 212 -- `strf`'s payload
//: starts at 172 and `biSize` says 40.
var LUT_AT = 212;
var LUT_LEN = 1024;

var COMPRESSIONS = [["none", AVI_Writer.NO_COMPRESSION, "-"],
                    ["png",  AVI_Writer.PNG_COMPRESSION, "javax.imageio"],
                    ["jpeg", AVI_Writer.JPEG_COMPRESSION, "javax.imageio"]];

new File(WORK).mkdirs();

function runCase(name, compName, compValue, gated) {
    var spec = SPECIMENS[name];
    var cells = {specimen: name, compression: compName, fps: "" + spec[5],
                 quality: "90", gated: gated, outcome: "-", bytes: "-", bpp: "-",
                 md5: "-", hdr: "-", lut: "-", trailer: "-", body: "-", note: "-"};
    try {
        var imp = imageFor(name);
        var path = WORK + "/" + name + "-" + compName + ".avi";
        new AVI_Writer().writeImage(imp, path, compValue, 90);
        var bytes = Files.readAllBytes(Paths.get(path));
        var n = bytes.length;
        cells.outcome = "OK";
        cells.bytes = "" + n;
        cells.md5 = md5Of(bytes, 0, n);
        // biBitCount is the 2-byte field at offset 186 -- `strf`'s payload starts at 172 and
        // `biBitCount` is 14 bytes into the BITMAPINFOHEADER. Read back rather than guessed,
        // so `bpp` is a measurement of the file and not a restatement of `:180-183`.
        var bitCount = (bytes[186] & 0xff) | ((bytes[187] & 0xff) << 8);
        var bpp = bitCount / 8;
        cells.bpp = "" + bpp;
        cells.hdr = rleHex(bytes, 0, LUT_AT);
        var after = LUT_AT;
        if (bpp === 1) {
            cells.lut = md5Of(bytes, LUT_AT, LUT_AT + LUT_LEN);
            after = LUT_AT + LUT_LEN;
        }
        cells.trailer = rleHex(bytes, after, END_HEAD);
        cells.body = gated === "-" ? rleHex(bytes, END_HEAD, n) : "-";
        okCount++;
    } catch (e) {
        cells.outcome = "THREW";
        cells.note = "" + e;
        caseThrewCount++;
        okCount++;
    }
    var line = [];
    for (var c = 0; c < COLUMNS.length; c++) line.push(cells[COLUMNS[c]]);
    rows.push(line.join("\t"));
}

for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    for (var ci = 0; ci < COMPRESSIONS.length; ci++) {
        runCase(SPECIMEN_ORDER[si], COMPRESSIONS[ci][0], COMPRESSIONS[ci][1],
                COMPRESSIONS[ci][2]);
    }
}

// The one argument-validation arm, `:141-142`. Recorded as a case of its own because it is
// the only statement of `writeImage` above the file that can refuse.
(function () {
    var cells = {specimen: "g8", compression: "bogus", fps: "0.0", quality: "90",
                 gated: "-", outcome: "-", bytes: "-", bpp: "-", md5: "-", hdr: "-",
                 lut: "-", trailer: "-", body: "-", note: "-"};
    try {
        new AVI_Writer().writeImage(imageFor("g8"), WORK + "/bogus.avi", 7, 90);
        cells.outcome = "OK";
    } catch (e2) {
        cells.outcome = "THREW";
        cells.note = "" + e2;
        caseThrewCount++;
    }
    okCount++;
    var line2 = [];
    for (var c2 = 0; c2 < COLUMNS.length; c2++) line2.push(cells[COLUMNS[c2]]);
    rows.push(line2.join("\t"));
})();

var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var wi = 0; wi < rows.length; wi++) {
    w0.write(rows[wi] + "\n");
    w0.flush();
}
w0.close();

var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var pk = 0; pk < PREF_KEYS_AFTER.length; pk++) {
    var k0 = PREF_KEYS_AFTER[pk];
    var seen = false;
    for (var pj = 0; pj < PREF_KEYS_BEFORE.length; pj++) {
        if (PREF_KEYS_BEFORE[pj] === k0) { seen = true; break; }
    }
    if (!seen) foreign.push(k0);
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("instrument", "jjs (bundled Zulu 8 JRE), no Fiji running");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("prefs.written", foreign.length === 0 ? "-" : foreign.join(","));
envRow("ij.instance", IJ.getInstance() !== null);
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("animator.frameRate", "" + Animator.getFrameRate());
envRow("jpegQuality.before", "" + QUALITY_BEFORE);
envRow("jpegQuality.after", "" + QUALITY_FIELD.get(null));
envRow("endHeadPointer", "" + END_HEAD);
envRow("no.compression", "" + AVI_Writer.NO_COMPRESSION);
envRow("png.compression", "" + AVI_Writer.PNG_COMPRESSION);
envRow("jpeg.compression", "" + AVI_Writer.JPEG_COMPRESSION);
envRow("specimens", SPECIMEN_ORDER.length);
envRow("rows", rows.length);
envRow("rows.ok", okCount);
envRow("rows.threw", threwCount);
envRow("cases.threw", caseThrewCount);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei = 0; ei < env.length; ei++) {
    we.write(env[ei] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("prefs: " + PREF_KEYS_BEFORE.length + " -> " + PREF_KEYS_AFTER.length +
     " keys, foreign=" + (foreign.length === 0 ? "none" : foreign.join(",")));
step("cases: " + okCount + " built, " + threwCount + " failed, " + caseThrewCount +
     " calls raised");

System.exit(0);
