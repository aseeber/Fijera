// What ij1 makes of `ij.plugin.AVI_Reader`, measured by ij1 itself with no Fiji running, no
// window shown and no file dialog.
//
// Run:
//   .venv/Scripts/python.exe tools/avi_reader_survey.py --measure
//   .venv/Scripts/python.exe tools/avi_reader_survey.py --compare
//
// which is
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/avi_reader_reference.js
//
// spelled out here rather than only behind the flag because `tools/fiji_locks.py` reads this
// header to decide which lock the instrument needs -- a script whose header names no command
// line reads as UNMARKED, which is the census refusing to guess.
//
// Writes `docs/wayfinder/avi-reader-reference.tsv` and `-env.tsv`, and the AVI files
// themselves into `docs/wayfinder/avi-reader-specimens/`, which
// `tools/avi_reader_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/avi-reader-rows.md`
// ([#637](https://github.com/aseeber/PyFiji/issues/637)).
//
// `makeStack` IS DRIVEN AND `run` IS NOT, AND THE REASON IS `IJ.error`
// ====================================================================
// `AVI_Reader.run:299-346` is the menu door, and its failure arm is `error(exceptionMessage(e))`
// at `:309`, which is `IJ.error("AVI Reader", msg)` -- an AWT dialog on a JVM that is not
// headless, and this one is not (`env` records it). Driving `run` would therefore put a modal
// window on somebody's desktop, which is the thing `docs/agents/measuring.md` and
// `tools/fiji_locks.py` exist to prevent. `makeStack(path, first, last, virtual, gray, flip)`
// at `:397` is `public`, is what `run:315` calls, and routes every exception into `errorText`
// (`:411`) through the **same** `exceptionMessage` the dialog arm uses -- so the error strings
// measured here are the strings the menu row would have shown, and nothing is drawn.
//
// `openAndReadHeader` is reached from inside it: `readAVI:559-560` calls it when `headerOK` is
// false, which it always is on a fresh reader. So the committed cell's arm --
// `new RandomAccessFile` throwing `FileNotFoundException` at `:633` -- is the `missing` case of
// the `error` group below, and its two `StackTraceElement`s are frames of `java.io`'s own
// native open, identical whichever caller is on the stack beneath them.
//
// THE DEMUXER'S OWN STATE IS RECORDED, NOT ONLY ITS PIXELS
// ========================================================
// Twelve of the columns are private fields read back by reflection after the stack is built:
// `biBitCount`, `biCompression`, `biWidth`, `biHeight`, `biClrUsed`, `scanLineSize`,
// `dataCompression`, `dataTopDown`, `variableLength`, `isPlanarFormat`, `dwTotalFrames` and
// `dwMicroSecPerFrame`. A transcription that got the pixels right by a compensating pair of
// errors -- a wrong `scanLineSize` against a wrong row order, say -- would pass a pixel digest
// and fail here, and those two are exactly the quantities `readBitMapInfo:1080-1081` and
// `readFixedLengthFrame:1223-1235` compute from each other.
//
// `setFramesPerSecond:1433-1438` is private and `makeStack` does not call it -- only `run:338`
// does. It is invoked here by reflection on the ImagePlus `makeStack` produced, because
// `fps` is the one observable of this row that comes from the stream header rather than from
// the frames, and `dwMicroSecPerFrame<1000` has an arm that reaches for `dwStreamRate`.
//
// TWO SOURCES OF SPECIMEN, AND THE SECOND EXISTS BECAUSE THE FIRST CANNOT REACH
// =============================================================================
// `written`:  ij1's own `AVI_Writer.writeImage` over the eleven specimens
//             `tools/avi_writer_reference.js` already fixes, times its three compressions.
//             Those files are the one AVI shape this repository can produce from both sides,
//             and `src/pyfiji/ij1/avi_writer.py` reproduces every byte of the uncompressed
//             third of them (#410).
// `synth`:    AVIs assembled byte by byte below, for the layouts `AVI_Writer` never emits --
//             'Y800'/'Y8  '/'GREY' top-down 8-bit, 'Y16 ' 16-bit, 32 bits/pixel with an alpha
//             byte, a negative `biHeight`, a scan line that needs padding, a 'JUNK' chunk in
//             the header list, an audio stream in front of the video one, and a file with no
//             index at all. ij1's reader is still the oracle: nothing here asserts what these
//             files mean, only what `AVI_Reader` returns when it is handed one.
// `error`:    six refusals, including the one the committed cell records.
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
var AVI_Reader = Java.type("ij.plugin.AVI_Reader");
var Prefs = Java.type("ij.Prefs");
var MessageDigest = Java.type("java.security.MessageDigest");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var JByteArray = Java.type("byte[]");
var JString = Java.type("java.lang.String");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/avi-reader-reference.tsv";
var ENV = REPO + "/docs/wayfinder/avi-reader-env.tsv";
var SPECIMENS_DIR = REPO + "/docs/wayfinder/avi-reader-specimens";

function step(msg) { System.out.println("[avir] " + msg); }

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

// ---------------------------------------------------------------------------
// Reflection handles. Every one of these is a `private` member of AVI_Reader; the reference
// reads them rather than inferring them, because a transcription can agree on the pixels of a
// 5x4 image while disagreeing about how it got them.
var READER_FIELDS = ["biBitCount", "biCompression", "biWidth", "biHeight", "biClrUsed",
                     "scanLineSize", "dataCompression", "dataTopDown", "variableLength",
                     "isPlanarFormat", "dwTotalFrames", "dwMicroSecPerFrame",
                     "dwStreamRate", "dwStreamScale", "dwFlags", "streamNumber"];
var FIELD_OF = {};
for (var fi = 0; fi < READER_FIELDS.length; fi++) {
    var fld = AVI_Reader.class.getDeclaredField(READER_FIELDS[fi]);
    fld.setAccessible(true);
    FIELD_OF[READER_FIELDS[fi]] = fld;
}
var SET_FPS = AVI_Reader.class.getDeclaredMethod("setFramesPerSecond", ImagePlus.class);
SET_FPS.setAccessible(true);
var FRAME_INFOS = AVI_Reader.class.getDeclaredField("frameInfos");
FRAME_INFOS.setAccessible(true);

// ---------------------------------------------------------------------------
// The `written` group's specimens. Copied from `tools/avi_writer_reference.js` deliberately
// rather than imported -- Nashorn has no module system, and the two tables are pinned equal by
// `tests/test_avi_reader.py` against `tools/avi_writer_survey.SPECIMENS`, which is the one
// place a drift between them can be caught.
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
// Digests and escaping
var HEX = "0123456789abcdef";
function hex2(v) {
    var b = v & 0xff;
    return HEX.charAt(b >> 4) + HEX.charAt(b & 15);
}

function md5OfString(s) {
    var md = MessageDigest.getInstance("MD5");
    md.update(new JString(s).getBytes("UTF-8"));
    var d = md.digest();
    var out = "";
    for (var i = 0; i < d.length; i++) out += hex2(d[i]);
    return out;
}

function md5OfFile(path) {
    var bytes = Files.readAllBytes(Paths.get(path));
    var md = MessageDigest.getInstance("MD5");
    md.update(bytes, 0, bytes.length);
    var d = md.digest();
    var out = "";
    for (var i = 0; i < d.length; i++) out += hex2(d[i]);
    return out;
}

/** A TSV cell: tabs, newlines and carriage returns spelled, and the repository root taken out
 *  so that nothing in this table is a fact about which drive it was measured on.
 *
 *  **Every other control character is spelled too, and that is not decoration**:
 *  `fourccString:1457-1465` builds a four-character string out of a four-byte int whatever the
 *  bytes are, so `readBitMapInfo:1071`'s *"Unsupported: 4 bits/pixel for compression"* names
 *  `fourccString(0)` -- four NUL characters -- and a first draft of this table carried four raw
 *  NULs into a `.tsv`. `avi_reader_survey.unescape` is the inverse, so the measured string
 *  survives the round trip character for character. */
function cell(s) {
    if (s === null || s === undefined) return "-";
    var t = "" + s;
    t = t.split(REPO.split("/").join("\\")).join("<repo>");
    t = t.split(REPO).join("<repo>");
    t = t.split("\\").join("\\\\");
    t = t.split("\t").join("\\t");
    t = t.split("\r").join("\\r");
    t = t.split("\n").join("\\n");
    var out = "";
    for (var i = 0; i < t.length; i++) {
        var c = t.charCodeAt(i);
        if (c < 0x20 || c === 0x7f) out += "\\x" + hex2(c);
        else out += t.charAt(i);
    }
    if (out.length === 0) return "<empty>";
    return out;
}

// ---------------------------------------------------------------------------
// The `synth` AVI builder. A growable byte list with the five writers `readInt`,
// `readShort` and `readType` are the inverse of (`AVI_Reader.java:1389-1411`).
function Buf() { this.b = []; }
Buf.prototype.u8 = function (v) { this.b.push(v & 0xff); return this; };
Buf.prototype.u16 = function (v) { this.u8(v); this.u8(v >> 8); return this; };
Buf.prototype.u32 = function (v) {
    this.u8(v); this.u8(v >> 8); this.u8(v >> 16); this.u8(v >> 24); return this;
};
Buf.prototype.fourcc = function (s) {
    for (var i = 0; i < 4; i++) this.u8(s.charCodeAt(i));
    return this;
};
Buf.prototype.bytes = function (arr) {
    for (var i = 0; i < arr.length; i++) this.u8(arr[i]);
    return this;
};
Buf.prototype.at = function (pos) { return this.b[pos]; };
Buf.prototype.putU32 = function (pos, v) {
    this.b[pos] = v & 0xff; this.b[pos + 1] = (v >> 8) & 0xff;
    this.b[pos + 2] = (v >> 16) & 0xff; this.b[pos + 3] = (v >> 24) & 0xff;
};
Buf.prototype.size = function () { return this.b.length; };
Buf.prototype.toJava = function () {
    var out = new JByteArray(this.b.length);
    for (var i = 0; i < this.b.length; i++) out[i] = this.b[i] << 24 >> 24;
    return out;
};

var AVIF_HASINDEX = 0x00000010;

/** Assemble one AVI. `o` carries:
 *    w, h, bitCount, compression (a 4-char string or an int), frames (array of byte arrays),
 *    palette (array of [b,g,r] or null), negHeight, usPerFrame, rate, scale, totalFrames,
 *    hasIndex, junkInHdrl, audioStream, riffType, chunkId, omitIdx1, sampleSize.
 *
 *  Everything a field can be wrong about is a parameter, because the point of this group is to
 *  drive arms `AVI_Writer` has no way to emit. */
function buildAvi(o) {
    var w = o.w, h = o.h;
    var bitCount = o.bitCount;
    var comp = o.compression;
    var compInt = (typeof comp === "string")
        ? (comp.charCodeAt(0) | (comp.charCodeAt(1) << 8) |
           (comp.charCodeAt(2) << 16) | (comp.charCodeAt(3) << 24))
        : comp;
    var chunkId = o.chunkId || "00db";
    var usPerFrame = (o.usPerFrame === undefined) ? 100000 : o.usPerFrame;
    var scale = (o.scale === undefined) ? 1 : o.scale;
    var rate = (o.rate === undefined) ? 10 : o.rate;
    var palette = o.palette || null;
    var nFrames = o.frames.length;

    var buf = new Buf();
    buf.fourcc("RIFF");
    var riffSizePos = buf.size();
    buf.u32(0);
    buf.fourcc(o.riffType || "AVI ");

    // LIST hdrl
    buf.fourcc("LIST");
    var hdrlSizePos = buf.size();
    buf.u32(0);
    var hdrlStart = buf.size();
    buf.fourcc("hdrl");

    // avih, 56 bytes
    buf.fourcc("avih").u32(56);
    buf.u32(usPerFrame).u32(0).u32(0)
       .u32(o.hasIndex === false ? 0 : AVIF_HASINDEX)
       .u32(o.totalFrames === undefined ? nFrames : o.totalFrames)
       .u32(0).u32(o.audioStream ? 2 : 1).u32(0)
       .u32(w).u32(h)
       .u32(0).u32(0).u32(0).u32(0);

    if (o.junkInHdrl) {
        buf.fourcc("JUNK").u32(8).u32(0).u32(0);
    }

    // An audio stream in front of the video one, so that `readContents`' FOURCC_strh arm takes
    // its `streamType != FOURCC_vids` branch (`:753-758`) and `streamNumber` reaches 1 -- which
    // is what makes `type0xdb` '01db' at `:839`.
    if (o.audioStream) {
        buf.fourcc("LIST");
        var aSizePos = buf.size();
        buf.u32(0);
        var aStart = buf.size();
        buf.fourcc("strl");
        // 56 bytes: fccType, then eleven dwords and the eight-byte rcFrame. The first draft
        // wrote twelve dwords for a declared 56 and ij1 logged
        // `AVI File Error: '...' @ 0xa4 has invalid length` -- the oracle's own bug, found by
        // the oracle, four bytes from the end of a chunk nothing else in this file reads.
        buf.fourcc("strh").u32(56);
        buf.fourcc("auds").u32(1).u32(0).u32(0).u32(1).u32(44100).u32(0).u32(0)
           .u32(0).u32(0).u32(1).u32(0).u32(0).u32(0);
        buf.fourcc("strf").u32(16);
        buf.u16(1).u16(1).u32(44100).u32(88200).u16(2).u16(16);
        buf.putU32(aSizePos, buf.size() - aStart);
    }

    // LIST strl for the video stream
    buf.fourcc("LIST");
    var strlSizePos = buf.size();
    buf.u32(0);
    var strlStart = buf.size();
    buf.fourcc("strl");

    buf.fourcc("strh").u32(56);
    buf.fourcc("vids").u32(compInt).u32(0).u32(0).u32(0)
       .u32(scale).u32(rate).u32(0).u32(nFrames).u32(0).u32(0)
       .u32(o.sampleSize === undefined ? 0 : o.sampleSize)
       .u32(0).u32(0);

    var strfLen = 40 + (palette === null ? 0 : palette.length * 4);
    buf.fourcc("strf").u32(strfLen);
    buf.u32(40).u32(w).u32(o.negHeight ? (-h) : h).u16(1).u16(bitCount)
       .u32(compInt).u32(0).u32(0).u32(0)
       .u32(o.clrUsed === undefined ? (palette === null ? 0 : palette.length) : o.clrUsed)
       .u32(0);
    if (palette !== null) {
        for (var pi = 0; pi < palette.length; pi++) {
            buf.u8(palette[pi][2]).u8(palette[pi][1]).u8(palette[pi][0]).u8(0);
        }
    }
    buf.putU32(strlSizePos, buf.size() - strlStart);
    buf.putU32(hdrlSizePos, buf.size() - hdrlStart);

    // LIST movi
    buf.fourcc("LIST");
    var moviSizePos = buf.size();
    buf.u32(0);
    var moviStart = buf.size();
    buf.fourcc("movi");
    var moviFourccPos = moviStart;             // what idx1's dwOffset is measured against
    var entries = [];
    for (var f = 0; f < nFrames; f++) {
        var chunkPos = buf.size();
        buf.fourcc(chunkId).u32(o.frames[f].length);
        buf.bytes(o.frames[f]);
        if (o.frames[f].length % 2 !== 0) buf.u8(0);   //'movi' chunks start at even addresses
        entries.push([chunkPos, o.frames[f].length]);
    }
    buf.putU32(moviSizePos, buf.size() - moviStart);

    if (!o.omitIdx1) {
        buf.fourcc("idx1").u32(entries.length * 16);
        for (var e = 0; e < entries.length; e++) {
            buf.fourcc(chunkId).u32(0x10)
               .u32(o.absoluteOffsets ? entries[e][0] : (entries[e][0] - moviFourccPos))
               .u32(entries[e][1]);
        }
    }
    buf.putU32(riffSizePos, buf.size() - 8);
    return buf;
}

/** One uncompressed frame, bottom-up unless `topDown`, with ij1's own padding rule
 *  (`:1080-1081`): a scan line is rounded up to a multiple of four bytes. */
function rawFrame(w, h, bytesPerPixel, topDown, fill) {
    var scanLine = (((w * bytesPerPixel * 8) + 31) / 32 | 0) * 4;
    var out = [];
    for (var row = 0; row < h; row++) {
        var y = topDown ? row : (h - 1 - row);
        var n = 0;
        for (var x = 0; x < w; x++) {
            var px = fill(x, y);
            for (var c = 0; c < bytesPerPixel; c++) { out.push(px[c]); n++; }
        }
        while (n < scanLine) { out.push(0); n++; }
    }
    return out;
}

// ---------------------------------------------------------------------------
var COLUMNS = ["group", "case", "options", "gated", "outcome", "error", "file", "filemd5",
               "w", "h", "bits", "slices", "fps", "labels", "px", "cm",
               "biBitCount", "biCompression", "biWidth", "biHeight", "biClrUsed",
               "scanLineSize", "dataCompression", "dataTopDown", "variableLength",
               "isPlanarFormat", "dwTotalFrames", "dwMicroSecPerFrame", "dwFlags",
               "streamNumber", "frameInfos"];
var rows = [];
var casesThrew = 0;

/** The pixel digest, and the serialisation both sides spell: one `,`-joined decimal row per
 *  slice, slices joined by `;`. `ip.get` is unsigned for 8- and 16-bit and the packed int for
 *  RGB, whose top byte `unpack:1290` always sets -- so it is masked off and the alpha is a
 *  claim this table does not make. */
function pixelDigest(imp) {
    var stack = imp.getStack();
    var bits = imp.getBitDepth();
    var w = imp.getWidth(), h = imp.getHeight();
    var parts = [];
    for (var s = 1; s <= stack.getSize(); s++) {
        var ip = stack.getProcessor(s);
        var vals = [];
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++) {
                if (bits === 32) vals.push("" + ip.getf(x, y));
                else if (bits === 24) vals.push("" + (ip.get(x, y) & 0xffffff));
                else vals.push("" + ip.get(x, y));
            }
        parts.push(vals.join(","));
    }
    return md5OfString(parts.join(";"));
}

/** The palette ij1 built from the file's own, as `r,g,b` triples. `-` when the reader set no
 *  colour model, which is every arm of `readBitMapInfo` where `readPalette` stayed false. */
function colorModelDigest(stack) {
    var cm = stack.getColorModel();
    if (cm === null || !(cm instanceof IndexColorModel)) return "-";
    var n = cm.getMapSize();
    var vals = [];
    for (var i = 0; i < n; i++)
        vals.push(cm.getRed(i) + "," + cm.getGreen(i) + "," + cm.getBlue(i));
    return n + ":" + md5OfString(vals.join(";"));
}

function readerState(reader, cells) {
    for (var i = 0; i < READER_FIELDS.length; i++) {
        var name = READER_FIELDS[i];
        if (cells[name] === undefined) continue;
        cells[name] = "" + FIELD_OF[name].get(reader);
    }
    cells.biCompression = "0x" + java.lang.Integer.toHexString(
        FIELD_OF.biCompression.get(reader));
    cells.dataCompression = "0x" + java.lang.Integer.toHexString(
        FIELD_OF.dataCompression.get(reader));
    var infos = FRAME_INFOS.get(reader);
    if (infos === null) {
        cells.frameInfos = "-";
    } else {
        var parts = [];
        for (var k = 0; k < infos.size(); k++) {
            var e = infos.get(k);
            parts.push(e[0] + "/" + e[1] + "/" + e[2]);
        }
        cells.frameInfos = parts.length === 0 ? "<empty>" : parts.join(" ");
    }
}

//: Filled by `yuvCase` below. Declared here because `gatedFor` reads it while the `written`
//: group runs, which is before that block -- `var` hoists the name and not the value, and a
//: first draft read `undefined` on row one.
var YUV_CASES = {};

/** Which of PyFiji's named arms this case reaches, or `-` if none.
 *
 *  Derived from the case rather than listed beside it, and it is the whole of what
 *  `tools/avi_reader_survey.py --compare` uses to decide whether a row must come back as
 *  pixels or as a refusal. A compression this file adds a specimen for joins the right side
 *  by being named here once. */
function gatedFor(name, compression) {
    if (compression === "png" || compression === "jpeg") return "javax.imageio";
    if (YUV_CASES[name.split("/")[0]] === true) return "yuv";
    return "-";
}

function blankCells(group, name, options, gated) {
    var cells = {group: group, "case": name, options: options, gated: gated};
    for (var c = 4; c < COLUMNS.length; c++) cells[COLUMNS[c]] = "-";
    return cells;
}

/** Hand one file to `AVI_Reader.makeStack` and write down everything it answers.
 *
 *  `makeStack` is the arm `run:315` takes and the arm that routes every exception into
 *  `errorText` rather than into `IJ.error` -- see this file's header for why that matters on a
 *  JVM that is not headless. */
function readCase(group, name, path, options) {
    var compression = name.indexOf("-") >= 0 ? name.split("/")[0].split("-").pop() : "-";
    var cells = blankCells(group, name, options, gatedFor(name, compression));
    var virtual = options.indexOf("virtual") >= 0;
    var gray = options.indexOf("convert") >= 0;
    var flip = options.indexOf("flip") >= 0;
    if (new File(path).exists()) {
        cells.file = new File(path).getName();
        cells.filemd5 = md5OfFile(path);
    } else {
        cells.file = new File(path).getName();
        cells.filemd5 = "<absent>";
    }
    var reader = new AVI_Reader();
    try {
        var stack = reader.makeStack(path, 1, 0, virtual, gray, flip);
        var err = reader.getErrorText();
        cells.error = err === null ? "-" : cell(err);
        if (stack === null) {
            cells.outcome = "NULL";
        } else {
            cells.outcome = "OK";
            cells.slices = "" + stack.getSize();
            cells.w = "" + stack.getWidth();
            cells.h = "" + stack.getHeight();
            cells.cm = colorModelDigest(stack);
            if (stack.getSize() > 0) {
                var imp = new ImagePlus(name, stack);
                SET_FPS.invoke(reader, imp);
                cells.bits = "" + imp.getBitDepth();
                cells.fps = "" + imp.getCalibration().fps;
                var labels = [];
                for (var s = 1; s <= stack.getSize(); s++)
                    labels.push("" + stack.getSliceLabel(s));
                cells.labels = cell(labels.join("|"));
                cells.px = pixelDigest(imp);
            }
        }
        readerState(reader, cells);
    } catch (e) {
        cells.outcome = "THREW";
        cells.error = cell("" + e);
        casesThrew++;
    }
    var line = [];
    for (var ci = 0; ci < COLUMNS.length; ci++) line.push(cells[COLUMNS[ci]]);
    rows.push(line.join("\t"));
}

// ---------------------------------------------------------------------------
new File(SPECIMENS_DIR).mkdirs();

// -- group `written` ---------------------------------------------------------
var COMPRESSIONS = [["none", AVI_Writer.NO_COMPRESSION],
                    ["png",  AVI_Writer.PNG_COMPRESSION],
                    ["jpeg", AVI_Writer.JPEG_COMPRESSION]];
var writtenPaths = [];
for (var si = 0; si < SPECIMEN_ORDER.length; si++) {
    for (var ci2 = 0; ci2 < COMPRESSIONS.length; ci2++) {
        var sname = SPECIMEN_ORDER[si];
        var cname = COMPRESSIONS[ci2][0];
        var p = SPECIMENS_DIR + "/w-" + sname + "-" + cname + ".avi";
        new AVI_Writer().writeImage(imageFor(sname), p, COMPRESSIONS[ci2][1], 90);
        writtenPaths.push([sname + "-" + cname, p]);
    }
}
step("wrote " + writtenPaths.length + " AVIs with ij1's own AVI_Writer");
for (var wi = 0; wi < writtenPaths.length; wi++)
    readCase("written", writtenPaths[wi][0], writtenPaths[wi][1], "");

// The three dialog checkboxes, on the one specimen that can show all three apart: `rgb` is
// 24-bit (so `convert` reaches `unpackGray:1248`), four rows tall (so `flip` is visible) and
// has an index (so `virtual` has something to read).
readCase("written", "rgb-none/convert", SPECIMENS_DIR + "/w-rgb-none.avi", "convert");
readCase("written", "rgb-none/flip", SPECIMENS_DIR + "/w-rgb-none.avi", "flip");
readCase("written", "rgb-none/virtual", SPECIMENS_DIR + "/w-rgb-none.avi", "virtual");
readCase("written", "g8-none/convert", SPECIMENS_DIR + "/w-g8-none.avi", "convert");
readCase("written", "g8-none/flip", SPECIMENS_DIR + "/w-g8-none.avi", "flip");
readCase("written", "g8-none/virtual", SPECIMENS_DIR + "/w-g8-none.avi", "virtual");

// -- group `synth` -----------------------------------------------------------
function greyPalette() {
    var p = [];
    for (var i = 0; i < 256; i++) p.push([i, i, i]);
    return p;
}

var SYNTH = [];

/** 8-bit, bottom-up, with a 256-entry grey palette -- the `NO_COMPRESSION` + `readPalette`
 *  arm that `AVI_Writer` also takes, built here so that the `synth` group has a control the
 *  `written` group can be compared against. */
SYNTH.push(["pal8", buildAvi({
    w: 5, h: 4, bitCount: 8, compression: 0, palette: greyPalette(),
    usPerFrame: 100000,
    frames: [rawFrame(5, 4, 1, false, function (x, y) { return [(x * 7 + y * 13) % 256]; }),
             rawFrame(5, 4, 1, false, function (x, y) { return [(x * 3 + y * 29 + 5) % 256]; })]
})]);

/** 'Y800': `readBitMapInfo:1004-1010` sets `dataTopDown = true` with no palette read at all,
 *  so the same bytes come out upside down against `pal8` and the stack has no colour model. */
SYNTH.push(["y800", buildAvi({
    w: 5, h: 4, bitCount: 8, compression: "Y800",
    frames: [rawFrame(5, 4, 1, true, function (x, y) { return [(x * 7 + y * 13) % 256]; }),
             rawFrame(5, 4, 1, true, function (x, y) { return [(x * 3 + y * 29 + 5) % 256]; })]
})]);

/** 'Y8  ' and 'GREY' are the same arm under two other names (`:1004-1006`). */
SYNTH.push(["y8", buildAvi({
    w: 4, h: 3, bitCount: 8, compression: "Y8  ",
    frames: [rawFrame(4, 3, 1, true, function (x, y) { return [(x * 11 + y * 5) % 256]; })]
})]);
SYNTH.push(["grey", buildAvi({
    w: 4, h: 3, bitCount: 8, compression: "GREY",
    frames: [rawFrame(4, 3, 1, true, function (x, y) { return [(x * 19 + y * 7) % 256]; })]
})]);

/** 'Y16 ': the only 16-bit arm (`:1011-1015`), and the one `unpackShort:1271` exists for.
 *  Note it does NOT set `dataTopDown`, so the rows are read bottom-up. */
SYNTH.push(["y16", buildAvi({
    w: 5, h: 4, bitCount: 16, compression: "Y16 ",
    frames: [rawFrame(5, 4, 2, false, function (x, y) {
        var v = (x * 313 + y * 37) % 4000 + 50;
        return [v & 0xff, (v >> 8) & 0xff];
    })]
})]);

/** 'MIL ' is `Y16 `'s other name, the same two lines of the switch. */
SYNTH.push(["mil", buildAvi({
    w: 4, h: 2, bitCount: 16, compression: "MIL ",
    frames: [rawFrame(4, 2, 2, false, function (x, y) {
        var v = (x * 1000 + y * 77) % 65536;
        return [v & 0xff, (v >> 8) & 0xff];
    })]
})]);

/** 24-bit uncompressed, bottom-up -- `AVI_Writer`'s own RGB shape, as a `synth` control. */
SYNTH.push(["rgb24", buildAvi({
    w: 5, h: 4, bitCount: 24, compression: 0,
    frames: [rawFrame(5, 4, 3, false, function (x, y) {
        return [(x * 9) % 256, (y * 11) % 256, (x * 3 + y * 7) % 256];
    })]
})]);

/** A negative `biHeight`: `:1000` reads it as top-down and `:1074-1075` flips the sign back,
 *  so the pixels come out the other way up from `rgb24` for identical frame bytes. */
SYNTH.push(["rgb24top", buildAvi({
    w: 5, h: 4, bitCount: 24, compression: 0, negHeight: true,
    frames: [rawFrame(5, 4, 3, false, function (x, y) {
        return [(x * 9) % 256, (y * 11) % 256, (x * 3 + y * 7) % 256];
    })]
})]);

/** 32 bits per pixel, which `:1001`'s `allowedBitCount` admits and `unpack:1289` reads as
 *  three bytes and an ignored fourth. The alpha byte here is 0x7f, so a transcription that
 *  passed it through instead of forcing 0xff would differ. */
SYNTH.push(["rgb32", buildAvi({
    w: 4, h: 3, bitCount: 32, compression: 0,
    frames: [rawFrame(4, 3, 4, false, function (x, y) {
        return [(x * 21) % 256, (y * 13) % 256, (x * 5 + y * 3) % 256, 0x7f];
    })]
})]);

/** Width 3 at 24 bits: a scan line of 9 bytes padded to 12 (`:1081`). The padding bytes are
 *  0xee rather than zero, so a reader that forgot the padding would read them as pixels. */
SYNTH.push(["pad24", (function () {
    var frame = [];
    for (var row = 0; row < 2; row++) {
        var y = 1 - row;
        for (var x = 0; x < 3; x++) {
            frame.push((x * 40) % 256); frame.push((y * 60) % 256); frame.push((x + y) % 256);
        }
        frame.push(0xee); frame.push(0xee); frame.push(0xee);
    }
    return buildAvi({w: 3, h: 2, bitCount: 24, compression: 0, frames: [frame]});
})()]);

/** No index and no `AVIF_HASINDEX`: `readMovieData` scans the 'movi' list chunk by chunk,
 *  which is the only path a non-virtual read of an index-less file can take. */
SYNTH.push(["noindex", buildAvi({
    w: 4, h: 3, bitCount: 8, compression: "Y800", hasIndex: false, omitIdx1: true,
    frames: [rawFrame(4, 3, 1, true, function (x, y) { return [(x * 17 + y * 23) % 256]; }),
             rawFrame(4, 3, 1, true, function (x, y) { return [(x * 2 + y * 51) % 256]; })]
})]);

/** A 'JUNK' chunk inside 'hdrl', which `readType:1424-1429` must skip without counting. */
SYNTH.push(["junk", buildAvi({
    w: 4, h: 3, bitCount: 8, compression: "Y800", junkInHdrl: true,
    frames: [rawFrame(4, 3, 1, true, function (x, y) { return [(x * 31 + y * 3) % 256]; })]
})]);

/** An audio stream in front of the video one. `readContents:753-758` returns false, bumps
 *  `streamNumber` to 1, and `findFourccAndRead` keeps looking -- so the frame chunks are
 *  '01db' and not '00db' (`:839`). */
SYNTH.push(["audiofirst", buildAvi({
    w: 4, h: 3, bitCount: 8, compression: "Y800", audioStream: true, chunkId: "01db",
    frames: [rawFrame(4, 3, 1, true, function (x, y) { return [(x * 13 + y * 41) % 256]; })]
})]);

/** '00dc' rather than '00db': `type0xdc` at `:840`, the other of the two chunk ids
 *  `readMovieData:1134` admits. */
SYNTH.push(["dcchunks", buildAvi({
    w: 4, h: 3, bitCount: 8, compression: "Y800", chunkId: "00dc",
    frames: [rawFrame(4, 3, 1, true, function (x, y) { return [(x * 5 + y * 9) % 256]; })]
})]);

/** `dwMicroSecPerFrame` under a thousand, so `setFramesPerSecond:1434-1435` recomputes it
 *  from `dwStreamScale` and `dwStreamRate` instead of trusting the AVI header. */
SYNTH.push(["ratefps", buildAvi({
    w: 4, h: 3, bitCount: 8, compression: "Y800", usPerFrame: 0, scale: 1, rate: 25,
    frames: [rawFrame(4, 3, 1, true, function (x, y) { return [(x + y) % 256]; }),
             rawFrame(4, 3, 1, true, function (x, y) { return [(x * 2 + y) % 256]; })]
})]);

/** A short palette: `biClrUsed` of 4 with four entries, which is the `biClrUsed>0` arm of
 *  `:1096` with an `IndexColorModel` of four colours over 8-bit data. */
SYNTH.push(["pal4", buildAvi({
    w: 4, h: 2, bitCount: 8, compression: 0,
    palette: [[0, 0, 0], [255, 0, 0], [0, 255, 0], [0, 0, 255]],
    frames: [rawFrame(4, 2, 1, false, function (x, y) { return [(x + y * 2) % 4]; })]
})]);

// -- the YUV layouts, which `ij1/avi_reader.py` refuses by name -----------------------
// Seven specimens so that the refusal has a measured price rather than an assumed one:
// `ARM_GAPS["yuv"]` says ij1 decodes these and PyFiji does not, and these rows are what
// makes that sentence checkable in both directions. Every one of them is 4x2 so that the
// 4:2:0 planar arm's even-size requirement (`:1077`) is met by the same geometry.
//
// **AND THE SET IS WHERE ij1's OWN CONSTANT TABLE GIVES ITSELF AWAY.** `:165` declares
// `Y422_COMPRESSION = 0x564E5955 //'Y422'` and `:166` declares
// `UYNV_COMPRESSION = 0x32323459 //'UYNV'` -- and 0x564E5955 spells **UYNV** while
// 0x32323459 spells **Y422**. The two values are swapped against their names and their
// comments. Only `UYNV_COMPRESSION` appears in a `case` label (`:1021`), so the behaviour is
// the opposite of what the table reads as: a file tagged 'Y422' is decoded and a file tagged
// 'UYNV' is refused as an unsupported compression. The `y422` case below is in this group
// and the `uynv` one is in the `error` group, and between them they measure it.
var YUV = [];
function yuvCase(name, fourcc, bitCount, bytesPerPixel) {
    YUV_CASES[name] = true;
    YUV.push([name, buildAvi({
        w: 4, h: 2, bitCount: bitCount, compression: fourcc,
        frames: [rawFrame(4, 2, bytesPerPixel, false, function (x, y) {
            var out = [];
            for (var c = 0; c < bytesPerPixel; c++)
                out.push((x * 37 + y * 61 + c * 23 + 16) % 256);
            return out;
        })]
    })]);
}
yuvCase("uyvy", "UYVY", 16, 2);
yuvCase("y422", "Y422", 16, 2);      // the fourcc UYNV_COMPRESSION actually holds
yuvCase("cyuv", "cyuv", 16, 2);
yuvCase("v422", "V422", 16, 2);
yuvCase("yuy2", "YUY2", 16, 2);
yuvCase("yvyu", "YVYU", 16, 2);
yuvCase("ayuv", "AYUV", 32, 4);

// The 4:2:0 planar arm: a y plane of w*h bytes then two quarter-size chroma planes, which is
// 12 bits a pixel and `readFixedLengthFrame:1220`'s `unpackPlanarImage` rather than a line
// loop. Built by hand because `rawFrame`'s scan-line padding is exactly what a planar format
// does not have (`:1080`).
(function () {
    var frame = [];
    for (var i = 0; i < 4 * 2; i++) frame.push((i * 29 + 40) % 256);     // Y
    for (var j = 0; j < 2 * 1; j++) frame.push((j * 53 + 90) % 256);     // U
    for (var k = 0; k < 2 * 1; k++) frame.push((k * 71 + 150) % 256);    // V
    YUV_CASES["i420"] = true;
    YUV.push(["i420", buildAvi({w: 4, h: 2, bitCount: 12, compression: "I420",
                                frames: [frame]})]);
})();

for (var yi = 0; yi < SYNTH.length; yi++) {
    var sp = SPECIMENS_DIR + "/s-" + SYNTH[yi][0] + ".avi";
    var fos = new FileOutputStream(sp);
    fos.write(SYNTH[yi][1].toJava());
    fos.close();
}
step("assembled " + SYNTH.length + " synthetic AVIs");
for (var yj = 0; yj < SYNTH.length; yj++)
    readCase("synth", SYNTH[yj][0], SPECIMENS_DIR + "/s-" + SYNTH[yj][0] + ".avi", "");

for (var vi = 0; vi < YUV.length; vi++) {
    var vp = SPECIMENS_DIR + "/y-" + YUV[vi][0] + ".avi";
    var vfos = new FileOutputStream(vp);
    vfos.write(YUV[vi][1].toJava());
    vfos.close();
}
step("assembled " + YUV.length + " YUV AVIs");
for (var vj = 0; vj < YUV.length; vj++)
    readCase("yuv", YUV[vj][0], SPECIMENS_DIR + "/y-" + YUV[vj][0] + ".avi", "");

readCase("synth", "pal8/virtual", SPECIMENS_DIR + "/s-pal8.avi", "virtual");
readCase("synth", "noindex/virtual", SPECIMENS_DIR + "/s-noindex.avi", "virtual");
readCase("synth", "y16/convert", SPECIMENS_DIR + "/s-y16.avi", "convert");
readCase("synth", "rgb32/convert", SPECIMENS_DIR + "/s-rgb32.avi", "convert");
readCase("synth", "y800/flip", SPECIMENS_DIR + "/s-y800.avi", "flip");

// -- group `error` -----------------------------------------------------------
// The first of these is the arm `docs/wayfinder/command-effects.tsv:58` recorded: a path that
// does not exist, `new RandomAccessFile` at `:633` throwing `FileNotFoundException`, and
// `exceptionMessage:1484` spelling `Throwable.toString()` and two `StackTraceElement`s.
var ERRORS = [];
function errorFile(name, bytes) {
    var p = SPECIMENS_DIR + "/e-" + name + ".avi";
    var fos2 = new FileOutputStream(p);
    fos2.write(bytes.toJava());
    fos2.close();
    ERRORS.push([name, p]);
}

errorFile("notriff", (function () {
    var b = new Buf();
    for (var i = 0; i < 64; i++) b.u8(0x58);                  // 'XXXX...'
    return b;
})());

errorFile("notavi", (function () {
    var b = new Buf();
    b.fourcc("RIFF").u32(56).fourcc("WAVE");
    for (var i = 0; i < 48; i++) b.u8(0);
    return b;
})());

errorFile("nohdrl", (function () {
    var b = new Buf();
    b.fourcc("RIFF").u32(20).fourcc("AVI ").fourcc("JUNK").u32(8).u32(0).u32(0);
    return b;
})());

errorFile("badcomp", buildAvi({
    w: 4, h: 3, bitCount: 24, compression: "XVID",
    frames: [rawFrame(4, 3, 3, false, function () { return [1, 2, 3]; })]
}));

errorFile("badbits", buildAvi({
    w: 8, h: 2, bitCount: 4, compression: 0,
    frames: [rawFrame(8, 2, 1, false, function () { return [0]; })]
}));

// The other half of the swapped-constant finding: 0x564E5955 is the fourcc 'UYNV' and the
// only constant holding it is `Y422_COMPRESSION`, which appears in no `case` label. So the
// format ij1's comment calls *another name for UYVY* is the one it cannot read.
errorFile("uynv", buildAvi({
    w: 4, h: 2, bitCount: 16, compression: "UYNV",
    frames: [rawFrame(4, 2, 2, false, function (x, y) { return [(x * 9) % 256, y]; })]
}));

errorFile("samplesize", buildAvi({
    w: 4, h: 3, bitCount: 8, compression: "Y800", sampleSize: 2,
    frames: [rawFrame(4, 3, 1, true, function () { return [7]; })]
}));

for (var ei = 0; ei < ERRORS.length; ei++)
    readCase("error", ERRORS[ei][0], ERRORS[ei][1], "");

readCase("error", "missing", SPECIMENS_DIR + "/e-does-not-exist.avi", "");

// ---------------------------------------------------------------------------
var w0 = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w0.write(COLUMNS.join("\t") + "\n");
for (var ri = 0; ri < rows.length; ri++) {
    w0.write(rows[ri] + "\n");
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
envRow("written", writtenPaths.length);
envRow("synth", SYNTH.length);
envRow("errors", ERRORS.length + 1);
envRow("rows", rows.length);
envRow("cases.threw", casesThrew);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var ei2 = 0; ei2 < env.length; ei2++) {
    we.write(env[ei2] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("prefs: " + PREF_KEYS_BEFORE.length + " -> " + PREF_KEYS_AFTER.length +
     " keys, foreign=" + (foreign.length === 0 ? "none" : foreign.join(",")));
step("cases: " + casesThrew + " raised out of " + rows.length);

System.exit(0);
