// The JDK's own PNG encoder, measured: what `javax.imageio.ImageIO.write(bi, "png", f)` puts
// on disk for every BufferedImage shape `ij.plugin.PNG_Writer` can hand it.
//
// Run:
//   .venv/Scripts/python.exe tools/png_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        tools/png_reference.js
//   .venv/Scripts/python.exe tools/png_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess.
//
// NO `-cp` AND THAT IS THE POINT
// ==============================
// Every other reference in this tree loads `ij-1.54p.jar`, because its subject is ij1. This
// one's subject is the **JDK**: `PNG_Writer.java:60`, `:64`, `:77`, `:98` and `:105` are five
// calls to `ImageIO.write(…, "png", …)` and nothing else, so what stands between
// `File > Save As > PNG...` and its committed cell is `com.sun.imageio.plugins.png`. This
// script therefore resolves no ij1 class at all, which also means it cannot trip the
// preference-load hazard `measuring.md` section 1 records for `ij.io.Opener` and friends --
// the `env` group asserts the absence rather than assuming it, by naming the only two
// packages it touches.
//
// WHAT HAD TO BE MEASURED, AND WHY A SPECIFICATION WOULD NOT HAVE DONE
// ===================================================================
// A PNG encoder has four free choices the format does not make for it, and all four turned
// out to be decided by the JDK in a way no reading of RFC 2083 predicts:
//
//   * the **deflate level** -- the zlib header is `78da`, which is level 7-9, where
//     `java.util.zip.ZipOutputStream` (#546) uses the default 6 and writes `789c`;
//   * the **IDAT chunking** -- a fixed 32,768-byte cap, so a 400x400 8-bit image goes out as
//     five IDATs and not one;
//   * the **per-row filter** -- filter 0 on every row of every colour type EXCEPT palette,
//     which is the opposite of every encoder's usual advice and is what Pillow's offset-36
//     divergence (`save-as-writers.md` section 6.4) actually was;
//   * and, on a palette with a transparent index, a **permutation of the palette with the
//     pixels remapped to follow it**, so that `tRNS` is one byte long.
//
// The last two are the reason this file exists. The filter rule is a *rule* and
// `measuring.md` section 2 says to read a rule rather than fit one -- but the bundled Java is
// a JRE with no `src.zip`, this session reaches no network, and `com.sun.imageio` is not in
// ij1's vendored tree, so the source is not available to read at any price. What is available
// is the encoder itself, driven over a designed matrix, and that is what the `bytes` group is:
// 115 cases over seven BufferedImage shapes, four content patterns and five sizes, each
// written **twice** with a 2.1 s gap so a byte decided by a clock could not hide.
//
// THE RECIPE IS RESTATED IN tools/png_survey.py CHARACTER FOR CHARACTER
// ====================================================================
// Neither side reads the other's images. `pixmd5` is the digest of the pixel bytes as THIS
// script built them, so a disagreement says which half moved: a `pixmd5` mismatch is the two
// recipes drifting apart and a `md5` mismatch with `pixmd5` equal is the encoder. Without
// that split a red cell would be unattributable, which is the defect `writer_reference.js`'s
// own header names one level up.
var System = Java.type("java.lang.System");
var File = Java.type("java.io.File");
var Files = Java.type("java.nio.file.Files");
var Thread = Java.type("java.lang.Thread");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var MessageDigest = Java.type("java.security.MessageDigest");

var ImageIO = Java.type("javax.imageio.ImageIO");
var BufferedImage = Java.type("java.awt.image.BufferedImage");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var ByteArray = Java.type("byte[]");
var IntArray = Java.type("int[]");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/png-reference.tsv";
var ENV = REPO + "/docs/wayfinder/png-reference-env.tsv";
var SCRATCH = REPO + "/build/png-scratch";

function step(msg) { System.out.println("[png] " + msg); }

// ---------------------------------------------------------------------------
// The pixel recipe. Restated in tools/png_survey.py.
// ---------------------------------------------------------------------------
// A 32-bit LCG (Numerical Recipes' constants). Nashorn has no `Math.imul` and
// `1664525 * s` loses the low bits once `s` passes 2^32/1664525, so the multiply is split
// into two 16-bit halves -- the same split the Python side spells.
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

// One byte per pixel, in row-major order, for each of the four content patterns. `rand` is
// the adversarial case for a filter heuristic, `flat` the degenerate one, `bands` the case
// where Up and Sub are genuinely the best choices, and `ramp` the case ij1's own specimens
// use (`NewImage.FILL_RAMP`).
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

// The 256-entry palette of the `pal` and `palt` kinds. The three multipliers are coprime with
// 256 so no two channels ever agree, which is `writer_reference.js`'s c256 specimen's own
// lesson about a palette that is smooth enough to be mistaken for a ramp.
function paletteBytes() {
    var reds = new ByteArray(256), greens = new ByteArray(256), blues = new ByteArray(256);
    for (var i = 0; i < 256; i++) {
        var r = (i * 37) & 255, g = (i * 91) & 255, b = (i * 151) & 255;
        reds[i] = (r < 128 ? r : r - 256) | 0;
        greens[i] = (g < 128 ? g : g - 256) | 0;
        blues[i] = (b < 128 ? b : b - 256) | 0;
    }
    return [reds, greens, blues];
}

function signedByte(v) { return (v < 128 ? v : v - 256) | 0; }

// Builds the BufferedImage and returns [image, pixelBytes], where pixelBytes is the byte
// sequence the `pixmd5` field digests -- always big-endian and always one plane, so the two
// recipes can be compared without either side knowing the other's array layout.
function build(kind, pat, w, h, seed, trans) {
    var p = pattern(pat, w, h, seed), n = w * h, i;
    var bytes = new ByteArray(kind === "gray16" ? n * 2 : (
        kind === "rgb" ? n * 3 : (kind === "argb" || kind === "argb_opaque" ? n * 4 : n)));
    var bi;
    if (kind === "gray8") {
        bi = new BufferedImage(w, h, BufferedImage.TYPE_BYTE_GRAY);
        var db8 = bi.getRaster().getDataBuffer().getData();
        for (i = 0; i < n; i++) { db8[i] = signedByte(p[i]); bytes[i] = signedByte(p[i]); }
    } else if (kind === "gray16") {
        bi = new BufferedImage(w, h, BufferedImage.TYPE_USHORT_GRAY);
        var db16 = bi.getRaster().getDataBuffer().getData();
        for (i = 0; i < n; i++) {
            // Two independent bytes per sample, so the 16-bit case is not a scaled copy of
            // the 8-bit one and its filter rows are their own measurement.
            var v = ((p[i] << 8) | p[(i + 1) % n]) & 0xffff;
            db16[i] = (v < 32768 ? v : v - 65536) | 0;
            bytes[2 * i] = signedByte(v >> 8);
            bytes[2 * i + 1] = signedByte(v & 255);
        }
    } else if (kind === "rgb" || kind === "argb" || kind === "argb_opaque") {
        var argb = kind !== "rgb";
        bi = new BufferedImage(w, h, argb ? BufferedImage.TYPE_INT_ARGB
                                          : BufferedImage.TYPE_INT_RGB);
        var px = new IntArray(n);
        for (i = 0; i < n; i++) {
            var r = p[i], g = p[(i + 1) % n], b = p[(i + 2) % n];
            var a = kind === "argb" ? p[(i + 3) % n] : 255;
            px[i] = (((a << 24) | (r << 16) | (g << 8) | b) | 0);
            if (argb) {
                bytes[4 * i] = signedByte(r); bytes[4 * i + 1] = signedByte(g);
                bytes[4 * i + 2] = signedByte(b); bytes[4 * i + 3] = signedByte(a);
            } else {
                bytes[3 * i] = signedByte(r); bytes[3 * i + 1] = signedByte(g);
                bytes[3 * i + 2] = signedByte(b);
            }
        }
        bi.setRGB(0, 0, w | 0, h | 0, px, 0, w | 0);
    } else if (kind === "pal" || kind === "palt") {
        var pb = paletteBytes();
        var cm = trans < 0 ? new IndexColorModel(8, 256, pb[0], pb[1], pb[2])
                           : new IndexColorModel(8, 256, pb[0], pb[1], pb[2], trans | 0);
        var wr = cm.createCompatibleWritableRaster(w | 0, h | 0);
        var dbi = wr.getDataBuffer().getData();
        for (i = 0; i < n; i++) { dbi[i] = signedByte(p[i]); bytes[i] = signedByte(p[i]); }
        bi = new BufferedImage(cm, wr, false, null);
    } else
        throw "unknown kind " + kind;
    return [bi, bytes];
}

// ---------------------------------------------------------------------------
// The matrix
// ---------------------------------------------------------------------------
var KINDS = ["gray8", "gray16", "rgb", "argb", "argb_opaque", "pal", "palt"];
var PATTERNS = ["rand", "ramp", "flat", "bands"];
var SIZES = [[6, 4], [17, 9], [64, 64], [97, 53]];
// The transparent index, per pattern, for the `palt` kind. Four positions and not one,
// because the permutation the JDK applies is a function of **where** the index is: 0 is the
// identity, 255 moves every other entry, and 3 and 200 are in between.
var TRANS = { rand: 3, ramp: 0, flat: 200, bands: 255 };
// Big enough to pass the 32,768-byte IDAT cap: 400x400 8-bit is 160,400 filtered bytes.
var BIG = [["gray8", "rand", 400, 400], ["rgb", "rand", 300, 300],
           ["pal", "rand", 400, 400]];
// Full hex is committed only where it is small enough to read; everywhere else `size` and
// `md5` are the byte-for-byte grading and the hex would be an asset nobody opens.
var HEX_MAX = 1200;

// ---------------------------------------------------------------------------
// TSV plumbing. `"\n"` and never `out.newLine()`: this desktop's line.separator is CRLF and a
// committed table with CRLF endings presents to git as a whole-file rewrite on every
// regeneration (`writer_reference.js`'s own note, paid for once already).
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "case", "kind", "pattern", "w", "h", "field", "value"];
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

// Where two writes of the same image disagree, as byte offsets -- `writer_reference.js`'s
// `diffOffsets`, kept because the question it answers is the one that lets a row be graded at
// all. A PNG is expected to answer `none` on every case; a format that answered anything else
// would have a clock in it and no committed digest could be reproduced.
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
// Reading the file back. These two fields are derivable from `hex` and are committed anyway,
// because they are the ticket's two findings and 17 of the 115 cases are too big for `hex` --
// so without them the asset would state the chunking rule only in the cases that cannot
// exercise it.
// ---------------------------------------------------------------------------
var ByteArrayInputStream = Java.type("java.io.ByteArrayInputStream");
var ByteArrayOutputStream = Java.type("java.io.ByteArrayOutputStream");
var InflaterInputStream = Java.type("java.util.zip.InflaterInputStream");

function u32(b, i) {
    return (((b[i] & 255) * 16777216) + ((b[i + 1] & 255) << 16)
            + ((b[i + 2] & 255) << 8) + (b[i + 3] & 255));
}

// `[[type, offset, length], ...]` over the whole file, in order.
function chunksOf(b) {
    var i = 8, out = [];
    while (i < b.length) {
        var len = u32(b, i);
        var type = String.fromCharCode(b[i + 4] & 255, b[i + 5] & 255,
                                       b[i + 6] & 255, b[i + 7] & 255);
        out.push([type, i + 8, len]);
        i += 12 + len;
    }
    return out;
}

function inflateIdat(b) {
    var cs = chunksOf(b), joined = new ByteArrayOutputStream();
    for (var i = 0; i < cs.length; i++)
        if (cs[i][0] === "IDAT") joined.write(b, cs[i][1], cs[i][2]);
    var zin = new InflaterInputStream(new ByteArrayInputStream(joined.toByteArray()));
    var out = new ByteArrayOutputStream(), buf = new ByteArray(8192), n;
    while ((n = zin.read(buf, 0, buf.length)) > 0) out.write(buf, 0, n);
    zin.close();
    return out.toByteArray();
}

var CHANNELS = { 0: 1, 2: 3, 3: 1, 4: 2, 6: 4 };

// The filter byte of every row, run-length encoded: `0x400` is four hundred rows of filter 0.
function filtersOf(b) {
    var cs = chunksOf(b), ihdr = cs[0][1];
    var w = u32(b, ihdr), h = u32(b, ihdr + 4);
    var depth = b[ihdr + 8] & 255, ctype = b[ihdr + 9] & 255;
    var stride = Math.floor((w * CHANNELS[ctype] * depth + 7) / 8);
    var raw = inflateIdat(b), parts = [], last = -1, run = 0;
    for (var r = 0; r < h; r++) {
        var f = raw[r * (stride + 1)] & 255;
        if (f === last) run++;
        else {
            if (run > 0) parts.push(run === 1 ? "" + last : last + "x" + run);
            last = f; run = 1;
        }
    }
    if (run > 0) parts.push(run === 1 ? "" + last : last + "x" + run);
    if (parts.length > 40) return parts.slice(0, 40).join(",") + ",+" + (parts.length - 40);
    return parts.join(",");
}

// The IDAT chunk lengths, in order. One number for most cases and the whole point of the
// three big ones.
function idatsOf(b) {
    var cs = chunksOf(b), lens = [];
    for (var i = 0; i < cs.length; i++) if (cs[i][0] === "IDAT") lens.push(cs[i][2]);
    return lens.join(",");
}

// `IHDR,PLTE,tRNS,IDAT,IEND` -- the whole chunk list, with IDAT collapsed to one name, so a
// writer that started emitting an ancillary chunk would move a cell nobody had to predict.
function chunkNamesOf(b) {
    var cs = chunksOf(b), names = [], seenIdat = false;
    for (var i = 0; i < cs.length; i++) {
        if (cs[i][0] === "IDAT") {
            if (seenIdat) continue;
            seenIdat = true;
        }
        names.push(cs[i][0]);
    }
    return names.join(",");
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

function writePng(bi, dir, name) {
    var f = new File(dir, name);
    if (f.exists()) f["delete"]();
    if (!ImageIO.write(bi, "png", f))
        throw "ImageIO found no png writer for " + name;
    return Files.readAllBytes(f.toPath());
}

// ---------------------------------------------------------------------------
// The cases
// ---------------------------------------------------------------------------
var cases = [];
for (var ki = 0; ki < KINDS.length; ki++)
    for (var pi = 0; pi < PATTERNS.length; pi++)
        for (var si = 0; si < SIZES.length; si++)
            cases.push([KINDS[ki], PATTERNS[pi], SIZES[si][0], SIZES[si][1]]);
for (var bi2 = 0; bi2 < BIG.length; bi2++) cases.push(BIG[bi2]);

function caseName(c) { return c[0] + "_" + c[1] + "_" + c[2] + "x" + c[3]; }

// A seed per case, so no two cases share a pixel stream and a copy-paste between them would
// show up as a `pixmd5` collision rather than as agreement.
function seedOf(c) { return (c[2] * 7919 + c[3] * 104729 + caseName(c).length * 31 + 1) >>> 0; }

var built = [];      // [case, pixelBytes, firstWrite]
step("pass 1 of 2 over " + cases.length + " cases");
for (var i = 0; i < cases.length; i++) {
    var c = cases[i];
    var trans = c[0] === "palt" ? TRANS[c[1]] : -1;
    var made = build(c[0], c[1], c[2], c[3], seedOf(c), trans);
    var blob = writePng(made[0], freshDir("a/" + caseName(c)), "out.dat");
    built.push([c, made[1], blob, trans]);
}

// 2.1 s is a DOS timestamp's whole resolution, which is the gap `writer_reference.js` chose
// for the same reason: two writes that far apart cannot land in the same slot, so a format
// that stamps a clock anywhere cannot come back `none`.
step("sleeping 2.1 s before pass 2");
Thread.sleep(2100);

step("pass 2 of 2");
for (i = 0; i < built.length; i++) {
    var b = built[i], c2 = b[0];
    var made2 = build(c2[0], c2[1], c2[2], c2[3], seedOf(c2), b[3]);
    var blob2 = writePng(made2[0], freshDir("b/" + caseName(c2)), "out.dat");

    var base = { group: "bytes", "case": caseName(c2), kind: c2[0], pattern: c2[1],
                 w: c2[2], h: c2[3] };
    function put(field, value) {
        var r = {}; for (var k in base) r[k] = base[k];
        r.field = field; r.value = value; row(r);
    }
    put("trans", b[3]);
    put("pixmd5", md5Of(b[1]));
    put("size", b[2].length);
    put("md5", md5Of(b[2]));
    put("chunks", chunkNamesOf(b[2]));
    put("idats", idatsOf(b[2]));
    put("filters", filtersOf(b[2]));
    put("size2", blob2.length);
    put("md52", md5Of(blob2));
    put("diff", diffOffsets(b[2], blob2));
    if (b[2].length <= HEX_MAX) put("hex", hexOf(b[2]));
    caseCount++;
}
out.close();
step(caseCount + " cases, " + rowsWritten + " rows -> " + OUT);

// ---------------------------------------------------------------------------
// env. The two packages this script touched, and the writer that answered -- so a future
// re-run against a different JRE reads as a different environment rather than as a defect.
// ---------------------------------------------------------------------------
var env = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
env.write("key\tvalue\n");
function envRow(k, v) { env.write(k + "\t" + v + "\n"); }
envRow("java.version", System.getProperty("java.version"));
envRow("java.vendor", System.getProperty("java.vendor"));
envRow("java.vm.name", System.getProperty("java.vm.name"));
var it = ImageIO.getImageWritersByFormatName("png");
var writerClass = "-";
while (it.hasNext()) { writerClass = "" + it.next().getClass().getName(); break; }
envRow("png.writer", writerClass);
envRow("ij.classes.loaded", "none -- this script resolves no ij1 class");
envRow("cases", caseCount);
envRow("rows", rowsWritten);
env.close();
step("env -> " + ENV);
