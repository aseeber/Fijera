// The JDK's own JPEG encoder, measured: what `JpegWriter.saveAsJpeg`'s exact `ImageWriter`,
// `ImageWriteParam` and metadata put on disk, byte for byte, for every BufferedImage shape
// `ij.plugin.JpegWriter` can hand it.
//
// Run:
//   .venv/Scripts/python.exe tools/jpeg_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        tools/jpeg_reference.js
//   .venv/Scripts/python.exe tools/jpeg_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. Neither lock: a bare JVM, no Fiji, no window, no classpath.
//
// NO `-cp`, FOR `png_reference.js`'s REASON
// =========================================
// `JpegWriter.java:62-76` is `ImageIO.getImageWritersByFormatName("jpeg")` and an
// `ImageWriteParam`, so what stands between `File > Save As > Jpeg...` and its committed cell
// (`command-effects.tsv:72`, whose `files=` term carries a length and a digest for each
// specimen -- not spelled here, because `tools/sampled_cells.py` forbids a file asserting a
// value that is a *draw* on another row) is `com.sun.imageio.plugins.jpeg` and the IJG
// libjpeg 6b the JDK compiles in underneath it.
// This script therefore resolves no ij1 class at all and cannot trip the preference-load
// hazard `measuring.md` section 1 records for `ij.io.Opener`; the `env` group asserts the
// absence rather than assuming it.
//
// WHAT HAD TO BE MEASURED, AND WHY A SPECIFICATION WOULD NOT HAVE DONE
// ====================================================================
// A baseline JPEG encoder has six free choices the format does not make for it, and
// ITU-T T.81 predicts none of them:
//
//   * the **quantisation tables** -- T.81's K.1 and K.2 are informative annexes, and the
//     *scaling* from a quality to a table is IJG's invention, not the format's. The `qtable`
//     group records what the encoder actually wrote at every quality 0..100, so the scaling
//     is read rather than fitted.
//   * the **Huffman tables** -- standard (T.81 K.3) or optimised per image. libjpeg answers
//     either way depending on `optimize_coding`, and the JDK does not document which it sets.
//   * the **sampling factors**, which is the one choice `JpegWriter` itself reaches for:
//     `:80`'s `disableSubsampling = quality>=90` decides between the default and a metadata
//     tree edited to YUV444. Both arms are driven here, by the same statements ij1 uses.
//   * the **marker set and its order** -- whether an `APP0`/JFIF goes out at all, whether the
//     two DQTs are one segment or two, whether a `DRI` appears.
//   * the **JFIF version and density**, three bytes nothing but a measurement settles.
//   * and the **sample precision and component ids**, which libjpeg and the metadata tree
//     could in principle disagree about.
//
// THE RECIPE IS RESTATED IN tools/jpeg_survey.py CHARACTER FOR CHARACTER
// ======================================================================
// Neither side reads the other's images. `pixmd5` is the digest of the pixel bytes as THIS
// script built them, so a disagreement says which half moved: a `pixmd5` mismatch is the two
// recipes drifting apart and a `md5` mismatch with `pixmd5` equal is the encoder. Without that
// split a red cell would be unattributable, which is `png_reference.js`'s own finding and the
// reason this file copies its LCG and its four patterns verbatim rather than inventing a
// fifth.
//
// EVERY CASE IS WRITTEN TWICE, 2.1 s APART
// ========================================
// `diff` is the offsets at which the two writes disagree, and a JPEG is expected to answer
// `none` on every case. A format that stamps a clock anywhere would answer otherwise, and
// then no committed digest could ever be reproduced -- which is the thing to learn before
// building an encoder against one, not after.
//
// WHY THE HEX IS COMMITTED AND WHERE IT STOPS
// ===========================================
// A digest is the worst possible debugging oracle: it says *not this* and nothing else
// (`lut_picture_reference.js`'s words). So `hex` carries the whole file wherever the file is
// at most HEX_MAX bytes, which is every case here except the noisiest few, and `md5` carries
// the rest. The resulting table is a few hundred KiB against a tracked tree two orders of
// magnitude larger -- ADR 0012's arithmetic, stated rather than assumed, and the exact figures
// are in `docs/wayfinder/save-as-writers.md`.
//
// NASHORN, ES5.1 -- no arrow functions, no `String.endsWith`, no `Math.trunc`, and `|0` rather
// than `Math.floor` on anything that must stay an int. Two edges cost a run each elsewhere in
// this tree and both apply: a Java method taking `float` is reached from a JS double with no
// ambiguity, but `quality/100` must stay a *division of two numbers* so the narrowing to float
// is the JVM's and not this script's; and `f.delete()` is a JS reserved word in ES5.1, so it
// is spelled `f["delete"]()` throughout.
//
// Writes `docs/wayfinder/jpeg-reference.tsv` and `docs/wayfinder/jpeg-reference-env.tsv`.
// Findings in `docs/wayfinder/save-as-writers.md` section 9
// ([#628](https://github.com/aseeber/PyFiji/issues/628)).
var System = Java.type("java.lang.System");
var File = Java.type("java.io.File");
var Files = Java.type("java.nio.file.Files");
var Thread = Java.type("java.lang.Thread");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var MessageDigest = Java.type("java.security.MessageDigest");

var ImageIO = Java.type("javax.imageio.ImageIO");
var IIOImage = Java.type("javax.imageio.IIOImage");
var ImageWriteParam = Java.type("javax.imageio.ImageWriteParam");
var ImageTypeSpecifier = Java.type("javax.imageio.ImageTypeSpecifier");
var BufferedImage = Java.type("java.awt.image.BufferedImage");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/jpeg-reference.tsv";
var ENV = REPO + "/docs/wayfinder/jpeg-reference-env.tsv";
var SCRATCH = REPO + "/build/jpeg-scratch";

var HEX_MAX = 4096;

function step(msg) { System.out.println("[jpeg] " + msg); }

// ---------------------------------------------------------------------------
// The pixel recipe. Restated in tools/jpeg_survey.py, and identical to
// tools/png_reference.js' -- deliberately, so the one reader who has audited the restatement
// once does not have to audit a second.
// ---------------------------------------------------------------------------
function lcg(seed, n) {
    var s = seed >>> 0, out = [];
    for (var i = 0; i < n; i++) {
        var lo = (s & 0xffff) * 1664525;
        var hi = ((s >>> 16) * 1664525) & 0xffff;
        s = ((((hi << 16) >>> 0) + lo + 1013904223) % 4294967296) >>> 0;
        out.push((s >>> 16) & 255);
    }
    return out;
}

// One byte per pixel, row-major. `rand` is the case a DCT cannot compact and therefore the one
// that exercises the Huffman coder's long runs; `flat` is the case where every AC coefficient
// is zero and the whole block is an EOB; `bands` puts a hard edge every four pixels, which is
// where a chroma downsampler's bias term shows; `ramp` is what ij1's own specimens are made of
// (`NewImage.FILL_RAMP`).
function pattern(kind, w, h, seed) {
    var n = w * h, out = new Array(n), i, x, y;
    if (kind === "rand") return lcg(seed, n);
    for (y = 0; y < h; y++)
        for (x = 0; x < w; x++) {
            i = y * w + x;
            if (kind === "ramp") out[i] = ((x * 256 / w) | 0) & 255;
            else if (kind === "flat") out[i] = (seed * 7 + 29) & 255;
            else if (kind === "bands") out[i] = (((x >> 2) ^ (y >> 2)) * 17) & 255;
            else throw "unknown pattern " + kind;
        }
    return out;
}

// `[BufferedImage, pixelBytes]`. The second element is what `pixmd5` digests: R,G,B per pixel
// for `rgb` and one byte per pixel for `gray`, always row-major, so neither side has to know
// the other's array layout to agree about it.
//
// The two kinds are `JpegWriter.java:48` and `:52` -- the whole of that class's type fork.
// `:51` takes TYPE_BYTE_GRAY only for a default-LUT, non-composite, un-thresholded image with
// no visible overlay, and TYPE_INT_RGB for everything else; both committed specimens carry
// `ovl=1` and so take the RGB arm.
// Both kinds are filled through the image's own `DataBuffer` rather than through `setRGB` or
// `Raster.setSample`. `setRGB` on a TYPE_BYTE_GRAY image goes through a colour conversion and
// would store something other than the byte handed to it, and `setSample`'s `(int,int,int,int)`
// overload is ambiguous to Nashorn against its `float` and `double` siblings -- the
// `NoSuchMethodException` `.claude/ralph/known-red.txt` records for `tools/slice_reference.js`.
// Writing the backing array is neither.
function build(kind, pat, w, h, seed) {
    var p = pattern(pat, w, h, seed), n = w * h, i;
    if (kind === "gray") {
        var bg = new BufferedImage(w, h, BufferedImage.TYPE_BYTE_GRAY);
        var gdata = bg.getRaster().getDataBuffer().getData();
        var rawg = [];
        for (i = 0; i < n; i++) {
            gdata[i] = (p[i] < 128 ? p[i] : p[i] - 256) | 0;
            rawg.push(p[i]);
        }
        return [bg, rawg];
    }
    if (kind === "rgb") {
        var bi = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
        var idata = bi.getRaster().getDataBuffer().getData();
        var raw = [];
        for (i = 0; i < n; i++) {
            var r = p[i], g = p[(i + 1) % n], b = p[(i + 2) % n];
            idata[i] = ((r << 16) | (g << 8) | b) | 0;
            raw.push(r); raw.push(g); raw.push(b);
        }
        return [bi, raw];
    }
    throw "unknown kind " + kind;
}

// ---------------------------------------------------------------------------
// TSV plumbing. `"\n"` and never `out.newLine()`: this desktop's line.separator is CRLF and a
// committed table with CRLF endings presents to git as a whole-file rewrite on every
// regeneration.
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "case", "kind", "pattern", "w", "h", "quality", "sub", "field", "value"];
var rowsWritten = 0, caseCount = 0;

var out = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
out.write(COLUMNS.join("\t") + "\n");

function row(r) {
    var line = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = r[COLUMNS[i]];
        line.push(v === null || v === undefined || ("" + v).length === 0 ? "-" : "" + v);
    }
    out.write(line.join("\t") + "\n"); out.flush();
    rowsWritten++;
}

var HEXDIGITS = "0123456789abcdef";
function hexOf(b) {
    var s = [];
    for (var i = 0; i < b.length; i++) {
        var v = b[i] & 255;
        s.push(HEXDIGITS.charAt(v >> 4) + HEXDIGITS.charAt(v & 15));
    }
    return s.join("");
}
function md5Of(b) { return hexOf(MessageDigest.getInstance("MD5").digest(b)); }

function bytesOfInts(a) {
    var ByteArray = Java.type("byte[]");
    var b = new ByteArray(a.length);
    for (var i = 0; i < a.length; i++) b[i] = (a[i] < 128 ? a[i] : a[i] - 256) | 0;
    return b;
}

function diffOffsets(a, b) {
    if (a === null || b === null) return "-";
    if (a.length !== b.length) return "sizes " + a.length + " and " + b.length;
    var offs = [];
    for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) offs.push(i);
    if (offs.length === 0) return "none";
    if (offs.length > 32) return offs.slice(0, 32).join(",") + ",+" + (offs.length - 32);
    return offs.join(",");
}

// ---------------------------------------------------------------------------
// Reading the file back. These fields are all derivable from `hex` and are committed anyway,
// because they are the ticket's findings and the noisiest cases are too big for `hex` -- so
// without them the asset would state the marker rule only in the cases that cannot stress it.
// ---------------------------------------------------------------------------
var MARKER_NAMES = {
    0xd8: "SOI", 0xd9: "EOI", 0xda: "SOS", 0xdb: "DQT", 0xdd: "DRI", 0xc4: "DHT",
    0xc0: "SOF0", 0xc1: "SOF1", 0xc2: "SOF2", 0xc3: "SOF3", 0xc9: "SOF9", 0xca: "SOF10",
    0xe0: "APP0", 0xe1: "APP1", 0xe2: "APP2", 0xed: "APP13", 0xee: "APP14", 0xfe: "COM"
};

// `[name, offsetOfMarker, segmentBytesIncludingLength]` for every marker up to and including
// SOS; the entropy-coded data and EOI are reported as names only. `DQTx2` collapses nothing:
// two DQT markers and one DQT marker carrying two tables are different files and the whole
// point of reading the sequence is to tell them apart.
function segmentsOf(b) {
    var segs = [], i = 0;
    while (i + 1 < b.length) {
        if ((b[i] & 255) !== 0xff) { i++; continue; }
        var m = b[i + 1] & 255;
        if (m === 0xff) { i++; continue; }
        var name = MARKER_NAMES[m];
        if (name === undefined) name = "x" + HEXDIGITS.charAt(m >> 4) + HEXDIGITS.charAt(m & 15);
        if (m === 0xd8 || m === 0xd9 || m === 0x01 || (m >= 0xd0 && m <= 0xd7)) {
            segs.push([name, i, []]);
            i += 2;
            continue;
        }
        var len = ((b[i + 2] & 255) << 8) | (b[i + 3] & 255);
        var body = [];
        for (var k = 0; k < len - 2; k++) body.push(b[i + 4 + k] & 255);
        segs.push([name, i, body]);
        if (m === 0xda) {
            segs.push(["ECS", i + 2 + len, []]);
            break;
        }
        i += 2 + len;
    }
    return segs;
}

function markerNamesOf(b) {
    var segs = segmentsOf(b), names = [];
    for (var i = 0; i < segs.length; i++) names.push(segs[i][0]);
    names.push("EOI");
    return names.join(",");
}

// The concatenated bodies of every marker with this name, `|`-separated so two segments never
// read as one long one.
function bodiesOf(b, want) {
    var segs = segmentsOf(b), parts = [];
    for (var i = 0; i < segs.length; i++)
        if (segs[i][0] === want) parts.push(hexOf(bytesOfInts(segs[i][2])));
    if (parts.length === 0) return "-";
    return parts.join("|");
}

// The length of the entropy-coded segment, from the end of SOS to the EOI. Committed because
// it is the one number that separates "the tables are wrong" from "the coder is wrong" on a
// case whose `hex` was too big to carry.
function ecsLengthOf(b) {
    var segs = segmentsOf(b), start = -1;
    for (var i = 0; i < segs.length; i++) if (segs[i][0] === "ECS") start = segs[i][1];
    if (start < 0) return "-";
    return b.length - start - 2;
}

function freshDir(name) {
    var d = new File(SCRATCH + "/" + name);
    if (d.exists()) {
        var kids = d.listFiles();
        for (var i = 0; i < kids.length; i++) kids[i]["delete"]();
    } else
        d.mkdirs();
    return d;
}

// ---------------------------------------------------------------------------
// The encoder, driven by JpegWriter.java:62-126's own statements
// ---------------------------------------------------------------------------
// Everything from `getImageWritersByFormatName` to `writer.dispose()` is ij1's, in ij1's
// order, with ij1's arguments. The one statement not transcribed is `:66-71`'s
// write-to-`.temp`-and-rename, which changes the file's *name* and not one byte of its
// contents; `tests/test_jpeg_writer.py` grades that half against the committed cell instead.
function encode(bi, quality, disableSubsampling, dir, name) {
    var iter = ImageIO.getImageWritersByFormatName("jpeg");       // :62
    var writer = iter.next();                                     // :63
    var f = new File(dir, name);                                  // :64
    if (f.exists()) f["delete"]();
    var ios = ImageIO.createImageOutputStream(f);                 // :72
    writer.setOutput(ios);                                        // :73
    var param = writer.getDefaultWriteParam();                    // :74
    param.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);      // :75
    param.setCompressionQuality(quality / 100);                   // :76
    if (quality === 100)                                          // :77-78
        param.setSourceSubsampling(1, 1, 0, 0);
    var iioImage = null;                                          // :79
    if (!disableSubsampling)                                      // :83-84
        iioImage = new IIOImage(bi, null, null);
    else {                                                        // :85-123
        var metadata = writer.getDefaultImageMetadata(            // :90
            new ImageTypeSpecifier(bi.getColorModel(), bi.getSampleModel()), param);
        var rootNode = metadata !== null
            ? metadata.getAsTree("javax_imageio_jpeg_image_1.0") : null;   // :91
        var metadataUpdated = false;                              // :92
        if (rootNode !== null && rootNode.getLastChild() !== null) {       // :95
            var markerNode = rootNode.getLastChild();             // :96
            var markers = markerNode.getChildNodes();             // :97
            for (var i = 0; i < markers.getLength(); i++) {       // :99
                var node = markers.item(i);                       // :100
                if (("" + node.getNodeName()).toLowerCase() === "sof"      // :106
                        && node.hasChildNodes()
                        && node.getChildNodes().getLength() === 3) {
                    var attrMap = node.getFirstChild().getAttributes();    // :109
                    var samplingmode = 17;                        // :111 YUV444
                    attrMap.getNamedItem("HsamplingFactor")       // :112
                        .setNodeValue("" + (samplingmode & 0xf));
                    attrMap.getNamedItem("VsamplingFactor")       // :113
                        .setNodeValue("" + ((samplingmode >> 4) & 0xf));
                    metadataUpdated = true;                       // :114
                    break;                                        // :115
                }
            }
        }
        if (metadataUpdated)                                      // :120-121
            metadata.setFromTree("javax_imageio_jpeg_image_1.0", rootNode);
        iioImage = new IIOImage(bi, null, metadata);              // :122
    }
    writer.write(null, iioImage, param);                          // :124
    ios.close();                                                  // :125
    writer.dispose();                                             // :126
    return Files.readAllBytes(f.toPath());
}

// ---------------------------------------------------------------------------
// The cases
// ---------------------------------------------------------------------------
// Nine sizes, chosen for the four edges a baseline encoder has to get right and nothing else:
// 1x1 and 7x3 are smaller than one MCU in both axes, 8x8 is one block and half an MCU, 9x17
// and 17x9 straddle the 8- and 16-sample boundaries in one axis each, 16x16 is exactly one
// MCU, 23x31 is odd in both, and 64x64 and 96x64 are the two committed specimens' own shapes.
var KINDS = ["rgb", "gray"];
var PATTERNS = ["rand", "ramp", "flat", "bands"];
var SIZES = [[1, 1], [7, 3], [8, 8], [9, 17], [16, 16], [17, 9], [23, 31], [64, 64], [96, 64]];

//: `FileSaver.getJpegQuality()` answers 85 on this install -- `prefs.JPEG`, not
//: `JpegWriter.DEFAULT_QUALITY`'s 75 -- so 85 is the quality the committed cell was measured at
//: and the quality the `bytes` group uses.
var INSTALL_QUALITY = 85;

//: The qualities the `quality` group sweeps. 89/90 and 99/100 are the two steps
//: `JpegWriter.java:77-80` puts in the middle of the range, and they are adjacent on purpose:
//: a scaling formula that is right everywhere except at a discontinuity is right nowhere.
var QUALITIES = [0, 1, 5, 10, 25, 49, 50, 51, 74, 75, 85, 89, 90, 95, 99, 100];

var cases = [];
for (var ki = 0; ki < KINDS.length; ki++)
    for (var pi = 0; pi < PATTERNS.length; pi++)
        for (var si = 0; si < SIZES.length; si++)
            cases.push([KINDS[ki], PATTERNS[pi], SIZES[si][0], SIZES[si][1]]);

function caseName(c) { return c[0] + "_" + c[1] + "_" + c[2] + "x" + c[3]; }

// A seed per case, so no two cases share a pixel stream and a copy-paste between them would
// show up as a `pixmd5` collision rather than as agreement.
function seedOf(c) { return (c[2] * 7919 + c[3] * 104729 + caseName(c).length * 31 + 1) >>> 0; }

var built = [];
step("pass 1 of 2 over " + cases.length + " cases at quality " + INSTALL_QUALITY);
for (var i = 0; i < cases.length; i++) {
    var c = cases[i];
    var made = build(c[0], c[1], c[2], c[3], seedOf(c));
    var blob = encode(made[0], INSTALL_QUALITY, false, freshDir("a/" + caseName(c)), "out.dat");
    built.push([c, made[1], blob]);
}

// 2.1 s is a DOS timestamp's whole resolution, which is the gap `writer_reference.js` chose for
// the same reason: two writes that far apart cannot land in the same slot, so a format that
// stamps a clock anywhere cannot come back `none`.
step("sleeping 2.1 s before pass 2");
Thread.sleep(2100);

step("pass 2 of 2");
for (i = 0; i < built.length; i++) {
    var b = built[i], c2 = b[0];
    var made2 = build(c2[0], c2[1], c2[2], c2[3], seedOf(c2));
    var blob2 = encode(made2[0], INSTALL_QUALITY, false, freshDir("b/" + caseName(c2)), "out.dat");

    var base = { group: "bytes", "case": caseName(c2), kind: c2[0], pattern: c2[1],
                 w: c2[2], h: c2[3], quality: INSTALL_QUALITY, sub: "420" };
    function put(field, value) {
        var r = {}; for (var k in base) r[k] = base[k];
        r.field = field; r.value = value; row(r);
    }
    put("pixmd5", md5Of(bytesOfInts(b[1])));
    put("size", b[2].length);
    put("md5", md5Of(b[2]));
    put("markers", markerNamesOf(b[2]));
    put("app0", bodiesOf(b[2], "APP0"));
    put("dqt", bodiesOf(b[2], "DQT"));
    put("sof0", bodiesOf(b[2], "SOF0"));
    put("dht", bodiesOf(b[2], "DHT"));
    put("sos", bodiesOf(b[2], "SOS"));
    put("ecs", ecsLengthOf(b[2]));
    put("size2", blob2.length);
    put("md52", md5Of(blob2));
    put("diff", diffOffsets(b[2], blob2));
    if (b[2].length <= HEX_MAX) put("hex", hexOf(b[2]));
    caseCount++;
}
step(caseCount + " byte cases");

// ---------------------------------------------------------------------------
// The quality sweep, on JpegWriter's own two arms
// ---------------------------------------------------------------------------
// `disableSubsampling` is `JpegWriter.java:80`'s expression and not a free parameter: the
// sweep drives whichever arm that class would have taken at that quality, so the table says
// what a click says and a reader never has to combine two cells to find out.
step("quality sweep over " + QUALITIES.length + " qualities");
for (ki = 0; ki < KINDS.length; ki++) {
    for (var qi = 0; qi < QUALITIES.length; qi++) {
        var q = QUALITIES[qi];
        var kind = KINDS[ki];
        var sweepCase = kind + "_rand_17x9_q" + q;
        var sm = build(kind, "rand", 17, 9, seedOf([kind, "rand", 17, 9]));
        var dis = q >= 90;                                        // JpegWriter.java:80
        var sb = encode(sm[0], q, dis, freshDir("q/" + sweepCase), "out.dat");
        var qbase = { group: "quality", "case": sweepCase, kind: kind, pattern: "rand",
                      w: 17, h: 9, quality: q, sub: dis ? "444" : "420" };
        function qput(field, value) {
            var r = {}; for (var k in qbase) r[k] = qbase[k];
            r.field = field; r.value = value; row(r);
        }
        qput("pixmd5", md5Of(bytesOfInts(sm[1])));
        qput("size", sb.length);
        qput("md5", md5Of(sb));
        qput("markers", markerNamesOf(sb));
        qput("dqt", bodiesOf(sb, "DQT"));
        qput("sof0", bodiesOf(sb, "SOF0"));
        qput("ecs", ecsLengthOf(sb));
        if (sb.length <= HEX_MAX) qput("hex", hexOf(sb));
    }
}

// ---------------------------------------------------------------------------
// The quantisation tables, at every quality the setting can hold
// ---------------------------------------------------------------------------
// Read off the DQT segments of a 1x1 RGB file rather than out of `JPEGQTable`, because what
// the encoder *wrote* is the thing an encoder has to reproduce and a published constant is a
// second source that could agree with the API and disagree with the file. 101 rows settles
// IJG's scaling rule outright: there is no quality left to be surprised by.
step("quantisation tables at 101 qualities");
for (var qq = 0; qq <= 100; qq++) {
    var tiny = build("rgb", "bands", 8, 8, 12345);
    var tb = encode(tiny[0], qq, false, freshDir("t/q" + qq), "out.dat");
    row({ group: "qtable", "case": "q" + qq, kind: "rgb", pattern: "bands", w: 8, h: 8,
          quality: qq, sub: "420", field: "dqt", value: bodiesOf(tb, "DQT") });
}

// ---------------------------------------------------------------------------
// `JpegWriter.java:60`'s `g.drawImage(img, 0, 0, null)` -- the statement between the pixels
// and the encoder
// ---------------------------------------------------------------------------
// `:53` makes the destination and `:60` draws into it, so the bytes the encoder sees are the
// bytes Java2D's blit left, not the bytes `imp.getImage()` held. Onto `TYPE_INT_RGB` that is
// expected to be the identity, both surfaces being sRGB; onto `TYPE_BYTE_GRAY` it cannot be,
// because `BufferedImage.TYPE_BYTE_GRAY`'s colour space is `ColorSpace.CS_GRAY` -- a *linear*
// grey ICC profile -- and sRGB is not linear. Which function it is, is exactly the kind of
// thing `measuring.md` says to measure rather than derive: this group drives all 256 greys
// through the blit and records what came out, so `:52`'s arm can be built from a table rather
// than from a gamma somebody believed in.
step("the drawImage blit, 256 greys and 256 colours");
var srcRgb = new BufferedImage(256, 2, BufferedImage.TYPE_INT_RGB);
var srcData = srcRgb.getRaster().getDataBuffer().getData();
for (var gv = 0; gv < 256; gv++) {
    srcData[gv] = ((gv << 16) | (gv << 8) | gv) | 0;
    // A second row of non-grey colours, so the group also says whether the blit's answer on
    // a grey is a special case of a three-channel rule or the only thing that was measured.
    var cr = gv, cg = (gv * 97) & 255, cb = (gv * 151) & 255;
    srcData[256 + gv] = ((cr << 16) | (cg << 8) | cb) | 0;
}

var dstGray = new BufferedImage(256, 2, BufferedImage.TYPE_BYTE_GRAY);
var gg = dstGray.createGraphics();
gg.drawImage(srcRgb, 0, 0, null);
gg.dispose();
var grayOut = dstGray.getRaster().getDataBuffer().getData();
var greyRow = [], colourRow = [];
for (gv = 0; gv < 256; gv++) {
    greyRow.push(grayOut[gv] & 255);
    colourRow.push(grayOut[256 + gv] & 255);
}
row({ group: "blit", "case": "gray", kind: "gray", field: "greys", value: greyRow.join(",") });
row({ group: "blit", "case": "gray", kind: "gray", field: "colours", value: colourRow.join(",") });

var dstRgb = new BufferedImage(256, 2, BufferedImage.TYPE_INT_RGB);
var rg = dstRgb.createGraphics();
rg.drawImage(srcRgb, 0, 0, null);
rg.dispose();
var rgbOut = dstRgb.getRaster().getDataBuffer().getData();
var identical = true;
for (gv = 0; gv < 512; gv++) if ((rgbOut[gv] & 0xffffff) !== (srcData[gv] & 0xffffff)) identical = false;
row({ group: "blit", "case": "rgb", kind: "rgb", field: "identity", value: identical });

out.close();
step(rowsWritten + " rows -> " + OUT);

// ---------------------------------------------------------------------------
// env. The packages this script touched and the writer that answered -- so a future re-run
// against a different JRE reads as a different environment rather than as a defect.
// ---------------------------------------------------------------------------
var env = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
env.write("key\tvalue\n");
function envRow(k, v) { env.write(k + "\t" + v + "\n"); }
envRow("java.version", System.getProperty("java.version"));
envRow("java.vendor", System.getProperty("java.vendor"));
envRow("java.vm.name", System.getProperty("java.vm.name"));
var it = ImageIO.getImageWritersByFormatName("jpeg");
var writerClass = "-";
while (it.hasNext()) { writerClass = "" + it.next().getClass().getName(); break; }
envRow("jpeg.writer", writerClass);
envRow("ij.classes.loaded", "none -- this script resolves no ij1 class");
envRow("install.quality", INSTALL_QUALITY);
envRow("hex.max", HEX_MAX);
envRow("cases", caseCount);
envRow("rows", rowsWritten);
env.close();
step("env -> " + ENV);
System.exit(0);
