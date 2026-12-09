// Which decoder does ij1 actually reach for a JPEG, a GIF and a PNG, and what does it
// hand back — measured on Fiji's own bundled JVM with **no Fiji running**.
//
// Asset for https://github.com/aseeber/PyFiji/issues/53. Writes
// `docs/wayfinder/jdk-decoders.tsv` plus, under gitignored `build/jdk-decoders/`, the
// JDK's decoded pixels as netpbm so `tools/jdk_decoders.py` can diff them against a
// Python decoder without a second image library in the chain.
//
// Run (Bash tool, never PowerShell — it mangles native-command arguments):
//
//   JRE=C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin
//   "$JRE/jjs.exe" -J-Xmx3g -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar \
//       -scripting tools/jdk_decoders.js
//
// Three things it must keep straight, each a caution from docs/agents/measuring.md:
//
//   * A Toolkit image loads **asynchronously**. `img.getWidth(null)` is -1 until it has,
//     so every size below is read after ij1's own `waitForImage` has been reproduced
//     (`ImagePlus.java:251-273`, called from `setImage` at `:649`) — an unwaited probe
//     measures -1 and reports it as a width.
//   * `new FileWriter(p)` writes the *platform* charset. Everything here goes through
//     `OutputStreamWriter(..., "UTF-8")`, and flushes every row, so a throw leaves a
//     partial file that names what failed rather than 0 bytes.
//   * Nashorn is ES5.1: no `Math.trunc`, no `String.endsWith`, no `Array.prototype.find`.

var Toolkit = Java.type("java.awt.Toolkit");
var Canvas = Java.type("java.awt.Canvas");
var PixelGrabber = Java.type("java.awt.image.PixelGrabber");
var ImageObserver = Java.type("java.awt.image.ImageObserver");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var BufferedImage = Java.type("java.awt.image.BufferedImage");
var ImageIO = Java.type("javax.imageio.ImageIO");
var JFile = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var FileInputStream = Java.type("java.io.FileInputStream");
var BufferedOutputStream = Java.type("java.io.BufferedOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var JString = Java.type("java.lang.String");
var Integer = Java.type("java.lang.Integer");
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var ByteArray = Java.type("byte[]");
var IntArray = Java.type("int[]");

var SAMPLES = "build/samples/";
var OUTDIR = "build/jdk-decoders/";
var TSV = "docs/wayfinder/jdk-decoders.tsv";
var ENVTSV = "docs/wayfinder/jdk-decoders-env.tsv";

// The sixteen rows of `File > Open Samples` that wait on a JDK decoder, in menu order,
// with the label the effect reference records them under.
var ROWS = [
    ["AuPbSn 40",                "AuPbSn40.jpg",          "JPEG"],
    ["Blobs",                    "blobs.gif",             "GIF"],
    ["Boats",                    "boats.gif",             "GIF"],
    ["Cell Colony",              "Cell_Colony.jpg",       "JPEG"],
    ["Clown",                    "clown.jpg",             "JPEG"],
    ["Dot Blot",                 "Dot_Blot.jpg",          "JPEG"],
    ["Embryos",                  "embryos.jpg",           "JPEG"],
    ["Gel",                      "gel.gif",               "GIF"],
    ["Leaf",                     "leaf.jpg",              "JPEG"],
    ["Line Graph",               "LineGraph.jpg",         "JPEG"],
    ["Nile Bend",                "NileBend.jpg",          "JPEG"],
    ["Particles",                "particles.gif",         "GIF"],
    ["TEM Filter",               "TEM_filter_sample.jpg", "JPEG"],
    ["Tree Rings",               "Tree_Rings.jpg",        "JPEG"],
    ["Centipede Drawing (45KB)", "centipede-drawing.jpg", "JPEG"],
    ["Centipede Mivart (43KB)",  "centipede-mivart.png",  "PNG"]
];

// ------------------------------------------------------------------ digests
// Same recipe as tools/command_effects.js, so `ij.px` here is comparable, character
// for character, with `img.px` in docs/wayfinder/command-effects.tsv.
var MD = MessageDigest.getInstance("SHA-256");
function hex8(bytes) {
    var s = "";
    for (var i = 0; i < 4; i++) {
        var v = bytes[i] & 255;
        s += (v < 16 ? "0" : "") + Integer.toHexString(v);
    }
    return s;
}
function bytesOf(px) {
    var cn = String(px.getClass().getName());
    if (cn === "[B") return px;
    var n = px.length, bb;
    if (cn === "[S") { bb = ByteBuffer.allocate(n * 2); bb.asShortBuffer().put(px); return bb.array(); }
    if (cn === "[I") { bb = ByteBuffer.allocate(n * 4); bb.asIntBuffer().put(px); return bb.array(); }
    if (cn === "[F") { bb = ByteBuffer.allocate(n * 4); bb.asFloatBuffer().put(px); return bb.array(); }
    return new JString("" + px).getBytes("UTF-8");
}
function dig(px) { MD.reset(); MD.update(bytesOf(px)); return hex8(MD.digest()); }
function dfile(p) {
    try {
        MD.reset();
        var in_ = new FileInputStream(p), buf = new ByteArray(65536), n = in_.read(buf);
        while (n > 0) { MD.update(buf, 0, n); n = in_.read(buf); }
        in_.close();
        return hex8(MD.digest());
    } catch (e) { return "ERR"; }
}

// ------------------------------------------------------------------ loading
// ij1's own wait, minus the progress bar (`ImagePlus.waitForImage`, `:251-273`).
function loadToolkit(path) {
    var img = Toolkit.getDefaultToolkit().createImage(path);
    var c = new Canvas(), state = { done: false, error: false };
    var obs = new (Java.extend(ImageObserver))({
        imageUpdate: function (im, flags, x, y, w, h) {
            if ((flags & (ImageObserver.ERROR | ImageObserver.ABORT)) !== 0) { state.error = true; state.done = true; }
            else if ((flags & ImageObserver.ALLBITS) !== 0) state.done = true;
            return !state.done;
        }
    });
    if (!c.prepareImage(img, obs)) {
        var t0 = System.currentTimeMillis();
        while (!state.done && System.currentTimeMillis() - t0 < 180000) Thread.sleep(10);
    }
    if (state.error) throw new Error("Toolkit reported ERROR/ABORT loading " + path);
    if (img.getWidth(null) < 0) throw new Error("Toolkit width still -1 after wait: " + path);
    return img;
}

// `sun.awt.image.FileImageSource.getDecoder()` is protected and sniffs the magic number,
// so it names the decoder without decoding anything.
function toolkitDecoder(path) {
    try {
        var src = new (Java.type("sun.awt.image.FileImageSource"))(path);
        var m = Java.type("sun.awt.image.InputStreamImageSource").class.getDeclaredMethod("getDecoder");
        m.setAccessible(true);
        var d = m.invoke(src);
        return d === null ? "null" : String(d.getClass().getName());
    } catch (e) { return "THREW:" + e; }
}
function imageIOReaders(path) {
    try {
        var iis = ImageIO.createImageInputStream(new JFile(path));
        var it = ImageIO.getImageReaders(iis), names = [];
        while (it.hasNext()) names.push(String(it.next().getClass().getName()));
        iis.close();
        return names.length === 0 ? "none" : names.join("+");
    } catch (e) { return "THREW:" + e; }
}

// ------------------------------------------------------------------ colour models
function cmName(cm) { return String(cm.getClass().getSimpleName()); }
function lutStr(cm) {                       // tools/command_effects.js:809-819
    if (cm === null) return "none";
    if (!(cm instanceof IndexColorModel)) return "direct";
    var n = cm.getMapSize();
    var r = new ByteArray(n), g = new ByteArray(n), b = new ByteArray(n);
    cm.getReds(r); cm.getGreens(g); cm.getBlues(b);
    MD.reset(); MD.update(r); MD.update(g); MD.update(b);
    return n + ":" + hex8(MD.digest());
}
function identityRamp(cm) {                 // is the palette the r=g=b=i grayscale ramp?
    if (!(cm instanceof IndexColorModel)) return "n/a";
    var n = cm.getMapSize();
    if (n !== 256) return "no";
    var r = new ByteArray(n), g = new ByteArray(n), b = new ByteArray(n);
    cm.getReds(r); cm.getGreens(g); cm.getBlues(b);
    for (var i = 0; i < n; i++)
        if ((r[i] & 255) !== i || (g[i] & 255) !== i || (b[i] & 255) !== i) return "no";
    return "yes";
}
function paletteBytes(cm) {                 // 256 reds, then greens, then blues
    var n = cm.getMapSize();
    var r = new ByteArray(n), g = new ByteArray(n), b = new ByteArray(n);
    cm.getReds(r); cm.getGreens(g); cm.getBlues(b);
    var out = new ByteArray(n * 3);
    System.arraycopy(r, 0, out, 0, n);
    System.arraycopy(g, 0, out, n, n);
    System.arraycopy(b, 0, out, n * 2, n);
    return out;
}

// ------------------------------------------------------------------ netpbm dumps
function writePGM(path, w, h, bytes) {
    var out = new BufferedOutputStream(new FileOutputStream(path), 1 << 20);
    out.write(new JString("P5\n" + w + " " + h + "\n255\n").getBytes("US-ASCII"));
    out.write(bytes, 0, w * h);
    out.close();
}
function writePPM(path, w, h, argb) {       // argb: int[] 0xAARRGGBB, alpha discarded
    var out = new BufferedOutputStream(new FileOutputStream(path), 1 << 20);
    out.write(new JString("P6\n" + w + " " + h + "\n255\n").getBytes("US-ASCII"));
    var row = new ByteArray(w * 3);
    for (var y = 0; y < h; y++) {
        var o = y * w;
        for (var x = 0; x < w; x++) {
            var c = argb[o + x], j = x * 3;
            row[j] = (c >> 16) & 255; row[j + 1] = (c >> 8) & 255; row[j + 2] = c & 255;
        }
        out.write(row, 0, w * 3);
    }
    out.close();
}
function writePGM16(path, w, h, shorts) {    // netpbm's 16-bit samples are big-endian
    var out = new BufferedOutputStream(new FileOutputStream(path), 1 << 20);
    out.write(new JString("P5\n" + w + " " + h + "\n65535\n").getBytes("US-ASCII"));
    var bb = ByteBuffer.allocate(shorts.length * 2);
    bb.asShortBuffer().put(shorts);
    out.write(bb.array(), 0, shorts.length * 2);
    out.close();
}
function writeRaw(path, bytes) {
    var out = new FileOutputStream(path);
    out.write(bytes, 0, bytes.length);
    out.close();
}

// The array ij1 actually stores, in the representation ij1 stores it in — which is the
// only thing PyFiji has to reproduce, and therefore the right target for
// `tools/jdk_decoders.py`. Everything else in this table is about *how* the JDK got there.
function dumpImagePlus(base, imp) {
    if (imp === null) return { px: "-", pal: "-" };
    var ip = imp.getProcessor();
    var w = ip.getWidth(), h = ip.getHeight();
    var kind = String(ip.getClass().getSimpleName());
    var px = "-", pal = "-";
    if (kind === "ByteProcessor") {
        writePGM(base + ".ij.pgm", w, h, ip.getPixels());
        px = base + ".ij.pgm";
    } else if (kind === "ShortProcessor") {
        writePGM16(base + ".ij.pgm", w, h, ip.getPixels());
        px = base + ".ij.pgm";
    } else if (kind === "ColorProcessor") {
        writePPM(base + ".ij.ppm", w, h, ip.getPixels());
        px = base + ".ij.ppm";
    } else {
        return { px: "UNHANDLED:" + kind, pal: "-" };
    }
    var cm = ip.getColorModel();
    if (cm instanceof IndexColorModel) {
        writeRaw(base + ".ij.pal", paletteBytes(cm));
        pal = base + ".ij.pal";
    }
    return { px: px, pal: pal };
}

// ------------------------------------------------------------------ comparison
// Packed 24-bit RGB is the only representation both routes can be forced into, so it is
// the common denominator the two decoders are compared in. Reporting a bare count of
// differing pixels hides everything (docs/agents/measuring.md), so the delta histogram
// and the worst pixel travel with it.
//
// BUT `cmp.*` IS NOT A DECODER COMPARISON ON A ONE-BAND IMAGE, and the first run of this
// probe reported it as one. `BufferedImage.getRGB` converts *through* the ColorModel, and
// `TYPE_BYTE_GRAY`'s is a **linear** grey ColorSpace (`ColorSpace.CS_GRAY`), so getRGB
// applies the sRGB transfer function on the way out: a raw sample of 58 comes back as
// 0x838383 = 131, which is exactly round(255 * (1.055*(58/255)^(1/2.4) - 0.055)). Every
// grey JPEG therefore "differed" on 99% of its pixels by up to 73 — a whole false finding,
// and one CONTEXT.md's twenty-first caution names: the *baseline* was modelled, not the
// subject. `cmp.smp*` compares the raw one-band samples instead and is the real answer;
// `cmp.*` is kept because on a three-band image it is exact and because the artifact is
// worth being able to re-measure.
function comparePacked(a, b, w) {
    var n = a.length, diff = 0, maxd = 0, hist = {}, worst = "-", sum = 0;
    for (var i = 0; i < n; i++) {
        var p = a[i], q = b[i];
        if (p === q) continue;
        diff++;
        var d = 0;
        for (var s = 16; s >= 0; s -= 8) {
            var e = ((p >> s) & 255) - ((q >> s) & 255);
            if (e < 0) e = -e;
            if (e > d) d = e;
            sum += e;
            hist[e] = (hist[e] || 0) + 1;
        }
        if (d > maxd) {
            maxd = d;
            worst = "(" + (i % w) + "," + ((i - i % w) / w) + ") jdk=" +
                    Integer.toHexString(p & 0xffffff) + " other=" + Integer.toHexString(q & 0xffffff);
        }
    }
    var keys = [];
    for (var k in hist) if (k !== "0") keys.push(parseInt(k, 10));
    keys.sort(function (x, y) { return x - y; });
    var hs = [];
    for (var j = 0; j < keys.length; j++) hs.push(keys[j] + ":" + hist[keys[j]]);
    return { diff: diff, maxd: maxd, hist: hs.length ? hs.join(",") : "-", worst: worst, sum: sum, n: n };
}

// Raw one-band samples, 0..255 on each side. `a` is the Toolkit route's native byte[]
// (an index into a 256-entry palette, or a grey level), `b` is ImageIO's band-0 samples.
function compareSamples(a, b, w) {
    var n = b.length, diff = 0, maxd = 0, hist = {}, worst = "-";
    for (var i = 0; i < n; i++) {
        var p = a[i] & 255, q = b[i];
        if (p === q) continue;
        diff++;
        var e = p - q; if (e < 0) e = -e;
        hist[e] = (hist[e] || 0) + 1;
        if (e > maxd) { maxd = e; worst = "(" + (i % w) + "," + ((i - i % w) / w) + ") tk=" + p + " io=" + q; }
    }
    var keys = [];
    for (var k in hist) keys.push(parseInt(k, 10));
    keys.sort(function (x, y) { return x - y; });
    var hs = [];
    for (var j = 0; j < keys.length; j++) hs.push(keys[j] + ":" + hist[keys[j]]);
    return { diff: diff, maxd: maxd, hist: hs.length ? hs.join(",") : "-", worst: worst };
}

// ITU-T T.81 SOF0/1/2 — Nf, the number of components, is the one field that decides which
// AWT ColorModel a JPEG lands in, so it is read from the file rather than guessed at.
// Table B.2: SOFn marker, Lf(2), P(1), Y(2), X(2), Nf(1).
function jpegSOF(path) {
    try {
        var in_ = new FileInputStream(path);
        var buf = new ByteArray(in_.available() < (1 << 20) ? in_.available() : (1 << 20));
        var got = in_.read(buf); in_.close();
        var i = 2;                                   // past SOI
        while (i + 3 < got) {
            if ((buf[i] & 255) !== 0xFF) { i++; continue; }
            var m = buf[i + 1] & 255;
            if (m === 0xFF) { i++; continue; }
            if (m === 0xD8 || (m >= 0xD0 && m <= 0xD9)) { i += 2; continue; }
            var len = ((buf[i + 2] & 255) << 8) | (buf[i + 3] & 255);
            if (m >= 0xC0 && m <= 0xCF && m !== 0xC4 && m !== 0xC8 && m !== 0xCC) {
                var prog = (m === 0xC2 || m === 0xC6 || m === 0xCA || m === 0xCE) ? "progressive" : "baseline";
                var nf = buf[i + 9] & 255;
                // Per-component Hi/Vi (T.81 Table B.2), because 4:4:0 — H1 V2 on the
                // luma — is the ONE decompression case libjpeg-turbo documents as
                // differing from libjpeg 6b, so whether a specimen has it is a fact the
                // table must carry rather than a thing the prose can assume.
                var samp = [];
                for (var ci2 = 0; ci2 < nf; ci2++) {
                    var o = i + 10 + ci2 * 3;
                    samp.push(((buf[o + 1] & 255) >> 4) + "x" + ((buf[o + 1] & 255) & 15));
                }
                return "SOF" + (m - 0xC0) + "/" + prog + "/P" + (buf[i + 4] & 255) +
                       "/Nf" + nf + "/" + samp.join(",");
            }
            i += 2 + len;
        }
        return "noSOF";
    } catch (e) { return "THREW"; }
}

// ------------------------------------------------------------------ ij1, if on classpath
var IJ1 = null;
try {
    IJ1 = {
        ImagePlus: Java.type("ij.ImagePlus"),
        LookUpTable: Java.type("ij.LookUpTable"),
        Opener: Java.type("ij.io.Opener"),
        Prefs: Java.type("ij.Prefs")
    };
} catch (e) { IJ1 = null; }

// `Opener.openJpegOrGif(dir, name)` is package-private (`Opener.java:698`), so it is
// reached by reflection rather than transcribed. That matters: it is the method the
// eleven JPEG and four GIF rows actually reach — a cached sample goes
// `URLOpener.run` -> `ImagePlus(url)` -> `Opener.openURL` -> `openCachedImage`
// (`:526-539`), and from there a `.gif` goes straight to `openJpegOrGif` while everything
// else goes to `IJ.openImage` -> `getFileType` -> `case JPEG` -> the same method (`:353`).
// Driving it means the `convertGrayJpegTo8Bits` call at `:708-709` and the EXIF-rotation
// postlude at `:716-745` are measured rather than reconstructed.
var openJpegOrGifM = null;
if (IJ1 !== null) {
    openJpegOrGifM = Java.type("ij.io.Opener").class.getDeclaredMethod(
        "openJpegOrGif", Java.type("java.lang.String").class, Java.type("java.lang.String").class);
    openJpegOrGifM.setAccessible(true);
}

function impView(imp) {
    if (imp === null) return { type: "null", bd: "-", ip: "-", px: "-", lut: "-", gray: "-", n: "-" };
    var ip = imp.getProcessor();
    return {
        type: "" + imp.getType(),
        bd: "" + imp.getBitDepth(),
        ip: String(ip.getClass().getSimpleName()),
        px: dig(imp.getStack().getPixels(1)),
        lut: lutStr(ip.getColorModel()),
        gray: "" + ip.isGrayscale(),
        n: "" + imp.getStackSize()
    };
}

var NOVIEW = { type: "-", bd: "-", ip: "-", px: "-", lut: "-", gray: "-", n: "-" };

// Route 1 as ij1 drives it. Reports what the image looked like *before* the grey-JPEG
// collapse as well as after, because which of the two the effect reference recorded is
// the whole of side-question 1.
function ij1JpegOrGif(dir, name) {
    if (openJpegOrGifM === null)
        return { before: NOVIEW, after: NOVIEW, fired: "-", imp: null };
    // `openJpegOrGif` converts in place, so the pre-conversion state is measured on a
    // separate `ImagePlus` built the same way `setImage` builds it.
    var before = impView(new IJ1.ImagePlus(name, Toolkit.getDefaultToolkit().createImage(dir + name)));
    var imp = openJpegOrGifM.invoke(new IJ1.Opener(), dir, name);
    var after = impView(imp);
    return { before: before, after: after,
             fired: (before.bd === "24" && after.bd === "8") ? "yes" : "no", imp: imp };
}

// Route 2 as ij1 drives it — `Opener.openUsingImageIO` is public static (`Opener.java:749`)
// and is what `getFileType`'s `case PNG` reaches (`:359`). Its `hasAlpha() || custom8Bit`
// branch composites onto white before ij1 sees a pixel (`:756-766`), which is a
// transformation no decoder comparison would show.
function ij1ImageIO(path) {
    if (IJ1 === null) return { view: NOVIEW, imp: null };
    var imp = IJ1.Opener.openUsingImageIO(path);
    return { view: impView(imp), imp: imp };
}

// Which of the two ij1 takes for this format, from ij1's own dispatch:
//   JPEG  Opener.java:353   (getFileType case JPEG)      -> openJpegOrGif -> Toolkit
//   GIF   Opener.java:537   (openCachedImage's .gif arm) -> openJpegOrGif -> Toolkit
//   PNG   Opener.java:359   (getFileType case PNG)       -> openUsingImageIO -> ImageIO
function ij1Route(fmt) { return fmt === "PNG" ? "imageio" : "toolkit"; }

// Does `openJpegOrGif`'s EXIF-rotation postlude (`Opener.java:716-745`) fire? It rotates
// the processor when the EXIF block carries an `Orientation:` line naming a `Rotate`, and
// "no sample carries one" is a claim worth measuring rather than inferring from the
// dimensions coming out unswapped — a 180° rotation would not swap them.
function ij1Exif(imp) {
    if (IJ1 === null || imp === null) return "-";
    try {
        var txt = new (Java.type("ij.plugin.ImageInfo"))().getExifData(imp);   // :91
        if (txt === null) return "none";
        var lines = String(txt).split("\n");
        for (var i = 0; i < lines.length; i++)
            if (lines[i].indexOf("Orientation:") >= 0)
                return "orientation:" + lines[i].replace(/^.*Orientation:\s*/, "").replace(/\t/g, " ");
        return "exif,no-orientation";
    } catch (e) { return "THREW:" + String(e).replace(/[\t\r\n]+/g, " "); }
}

// ------------------------------------------------------------------ writers
function w8(path) { return new OutputStreamWriter(new FileOutputStream(path), "UTF-8"); }

// ------------------------------------------------------- W1: the specimens #53 refused
// `-- w1` measures the fifteen committed specimens `tools/jdk_decoders.py --synthesize`
// writes, and **exits before the sixteen-row pass**: those rows need `build/samples/`,
// and a run without that cache would overwrite `docs/wayfinder/jdk-decoders.tsv` with a
// column of throws. Three shapes, each one a refusal `src/pyfiji/ij1/awt_image.py` names:
// an Adam7 interlaced PNG, a PNG `(colour_type, bit_depth)` pair no specimen covered, and
// a GIF whose global colour table is shorter than 256 entries.
var W1MODE = false;
try { W1MODE = (typeof $ARG !== "undefined" && $ARG.length > 0 && String($ARG[0]) === "w1"); } catch (e) { }
if (W1MODE) {
    var WDIR = "docs/wayfinder/jdk-specimens/";
    var WOUT = "build/jdk-decoders/w1/";
    var WTSV = "docs/wayfinder/jdk-decoders-w1.tsv";
    new JFile(WOUT).mkdirs();

    // The same column names as the stress pane, because `tools/jdk_decoders.py`'s
    // `compare_row` reads this table with the reader it already had — one routing rule,
    // not a second one that could drift from it.
    var WCOLS = ["label", "file", "fmt", "png.ihdr", "w", "h",
                 "tk.cm", "tk.map", "tk.transparent", "tk.lut", "tk.ramp", "tk.native",
                 "io.type", "io.cm", "io.bands", "io.dt", "io.map", "io.lut", "io.alpha",
                 "ij.type", "ij.bd", "ij.ip", "ij.lut", "ij.px", "ij.isgray", "ij.grayjpeg",
                 "ij.bdafter", "ij.pxafter",
                 "ijio.type", "ijio.bd", "ijio.ip", "ijio.lut", "ijio.px", "ijio.n",
                 "ij.route", "ij.exif", "dump.ij", "dump.ijpal", "err"];
    var ww = w8(WTSV);
    ww.write(WCOLS.join("\t") + "\n"); ww.flush();

    // The IHDR bytes this run actually read, so a specimen that was not written the way
    // `_w1_png` claims is visible here rather than assumed from its name.
    function pngIHDR(path) {
        var fis = new FileInputStream(path);
        var buf = new ByteArray(29);
        fis.read(buf); fis.close();
        function u8(i) { return buf[i] & 255; }
        var w = (u8(16) << 24) | (u8(17) << 16) | (u8(18) << 8) | u8(19);
        var h = (u8(20) << 24) | (u8(21) << 16) | (u8(22) << 8) | u8(23);
        return w + "x" + h + "/depth" + u8(24) + "/colour" + u8(25) + "/interlace" + u8(28);
    }

    var wnames = new JFile(WDIR).list();
    var wcases = [];
    for (var wi = 0; wi < wnames.length; wi++) {
        var wn = String(wnames[wi]);
        if (wn.indexOf("w-") !== 0) continue;             // only this ticket's specimens
        wcases.push(wn);
    }
    wcases.sort();                 // Nashorn cannot pick a java.util.Arrays.sort overload

    for (var wj = 0; wj < wcases.length; wj++) {
        var wname = wcases[wj];
        var wpath = WDIR + wname;
        var wfmt = wname.lastIndexOf(".png") === wname.length - 4 ? "PNG" : "GIF";
        var r1 = {};
        for (var wc = 0; wc < WCOLS.length; wc++) r1[WCOLS[wc]] = "-";
        r1["label"] = wname.substring(0, wname.lastIndexOf("."));
        r1["file"] = wpath; r1["fmt"] = wfmt;
        try {
            r1["png.ihdr"] = wfmt === "PNG" ? pngIHDR(wpath) : "n/a";
            var wim = loadToolkit(wpath);
            var WW = wim.getWidth(null), WH = wim.getHeight(null);
            r1["w"] = "" + WW; r1["h"] = "" + WH;
            var wg = new PixelGrabber(wim, 0, 0, WW, WH, false); wg.grabPixels();
            var wtc = wg.getColorModel(), wna = wg.getPixels();
            r1["tk.cm"] = cmName(wtc);
            r1["tk.map"] = (wtc instanceof IndexColorModel) ? "" + wtc.getMapSize() : "0";
            r1["tk.transparent"] = (wtc instanceof IndexColorModel) ? "" + wtc.getTransparentPixel() : "n/a";
            r1["tk.lut"] = lutStr(wtc);
            r1["tk.ramp"] = identityRamp(wtc);
            r1["tk.native"] = String(wna.getClass().getName());

            var wbi = ImageIO.read(new JFile(wpath));
            var wbc = wbi.getColorModel();
            r1["io.type"] = "" + wbi.getType(); r1["io.cm"] = cmName(wbc);
            r1["io.bands"] = "" + wbi.getSampleModel().getNumBands();
            r1["io.dt"] = "" + wbi.getSampleModel().getDataType();
            r1["io.map"] = (wbc instanceof IndexColorModel) ? "" + wbc.getMapSize() : "0";
            r1["io.lut"] = lutStr(wbc);
            r1["io.alpha"] = "" + wbc.hasAlpha();

            var wv = ij1JpegOrGif(WDIR, wname);
            r1["ij.type"] = wv.before.type; r1["ij.bd"] = wv.before.bd; r1["ij.ip"] = wv.before.ip;
            r1["ij.lut"] = (wv.fired === "yes") ? wv.after.lut : wv.before.lut;
            r1["ij.px"] = wv.before.px; r1["ij.isgray"] = wv.before.gray;
            r1["ij.grayjpeg"] = wv.fired;
            r1["ij.bdafter"] = wv.after.bd; r1["ij.pxafter"] = wv.after.px;
            var wvio = ij1ImageIO(wpath);
            r1["ijio.type"] = wvio.view.type; r1["ijio.bd"] = wvio.view.bd;
            r1["ijio.ip"] = wvio.view.ip; r1["ijio.lut"] = wvio.view.lut;
            r1["ijio.px"] = wvio.view.px; r1["ijio.n"] = wvio.view.n;
            r1["ij.route"] = ij1Route(wfmt);
            r1["ij.exif"] = ij1Exif(r1["ij.route"] === "imageio" ? wvio.imp : wv.imp);
            var wbase = WOUT + r1["label"];
            var wd = dumpImagePlus(wbase, r1["ij.route"] === "imageio" ? wvio.imp : wv.imp);
            r1["dump.ij"] = wd.px; r1["dump.ijpal"] = wd.pal;
        } catch (e) {
            r1["err"] = String(e).replace(/[\t\r\n]+/g, " ");
        }
        var wln = [];
        for (var wc2 = 0; wc2 < WCOLS.length; wc2++) wln.push(r1[WCOLS[wc2]]);
        ww.write(wln.join("\t") + "\n"); ww.flush();
        print(r1["label"] + "  io.type=" + r1["io.type"] + " io.map=" + r1["io.map"] +
              " io.bands=" + r1["io.bands"] + " io.dt=" + r1["io.dt"] +
              " tk.map=" + r1["tk.map"] + " ij.bd=" + r1["ij.bd"] + "/" + r1["ij.ip"] +
              " ijio.bd=" + r1["ijio.bd"] + "/" + r1["ijio.ip"] + "  " + r1["err"]);
    }
    ww.close();
    print("wrote " + WTSV + " (" + wcases.length + " specimens)");
    System.exit(0);
}

var COLS = ["label", "file", "fmt", "bytes", "sha256", "sof",
            "tk.decoder", "io.reader",
            "w", "h",
            "tk.cm", "tk.map", "tk.transparent", "tk.alpha", "tk.lut", "tk.ramp", "tk.native", "tk.natdig", "tk.rgbdig",
            "io.type", "io.cm", "io.cs", "io.bands", "io.dt", "io.map", "io.lut", "io.rgbdig",
            "cmp.px", "cmp.diff", "cmp.maxd", "cmp.hist", "cmp.worst",
            "cmp.smpdiff", "cmp.smpmaxd", "cmp.smphist", "cmp.smpworst",
            "ij.type", "ij.bd", "ij.ip", "ij.lut", "ij.px", "ij.isgray", "ij.grayjpeg", "ij.bdafter", "ij.pxafter",
            "ijio.type", "ijio.bd", "ijio.ip", "ijio.lut", "ijio.px", "ijio.n",
            "ij.route", "ij.exif", "dump.ij", "dump.ijpal",
            "dump.tk", "dump.io", "dump.pal", "err"];

new JFile(OUTDIR).mkdirs();
var tw = w8(TSV);
tw.write(COLS.join("\t") + "\n"); tw.flush();

for (var ri = 0; ri < ROWS.length; ri++) {
    var label = ROWS[ri][0], file = ROWS[ri][1], fmt = ROWS[ri][2];
    var r = {};
    for (var ci = 0; ci < COLS.length; ci++) r[COLS[ci]] = "-";
    r["label"] = label; r["file"] = file; r["fmt"] = fmt;
    var path = SAMPLES + file;
    try {
        var f = new JFile(path);
        r["bytes"] = "" + f.length();
        r["sha256"] = dfile(path);
        r["sof"] = (fmt === "JPEG") ? jpegSOF(path) : "n/a";
        r["tk.decoder"] = toolkitDecoder(path);
        r["io.reader"] = imageIOReaders(path);

        // ---- route 1: Toolkit.createImage, which is what ij1 uses for JPEG and GIF
        var img = loadToolkit(path);
        var w = img.getWidth(null), h = img.getHeight(null);
        r["w"] = "" + w; r["h"] = "" + h;

        var pgNat = new PixelGrabber(img, 0, 0, w, h, false);   // forceRGB=false: native model
        pgNat.grabPixels();
        var tcm = pgNat.getColorModel(), nat = pgNat.getPixels();
        r["tk.cm"] = cmName(tcm);
        r["tk.map"] = (tcm instanceof IndexColorModel) ? "" + tcm.getMapSize() : "0";
        r["tk.transparent"] = (tcm instanceof IndexColorModel) ? "" + tcm.getTransparentPixel() : "n/a";
        r["tk.alpha"] = "" + tcm.hasAlpha();
        r["tk.lut"] = lutStr(tcm);
        r["tk.ramp"] = identityRamp(tcm);
        r["tk.native"] = String(nat.getClass().getName());
        r["tk.natdig"] = dig(nat);

        var tkRGB = new IntArray(w * h);                        // forceRGB: packed 0xAARRGGBB
        var pgRGB = new PixelGrabber(img, 0, 0, w, h, tkRGB, 0, w);
        pgRGB.grabPixels();
        r["tk.rgbdig"] = dig(tkRGB);

        // ---- route 2: ImageIO.read, which is what ij1 uses for PNG
        var bi = ImageIO.read(new JFile(path));
        var bcm = bi.getColorModel();
        r["io.type"] = "" + bi.getType();
        r["io.cm"] = cmName(bcm);
        r["io.cs"] = "type=" + bcm.getColorSpace().getType() +
                     " sRGB=" + bcm.getColorSpace().isCS_sRGB() +
                     " comps=" + bcm.getColorSpace().getNumComponents();
        r["io.bands"] = "" + bi.getSampleModel().getNumBands();
        r["io.dt"] = "" + bi.getSampleModel().getDataType();
        r["io.map"] = (bcm instanceof IndexColorModel) ? "" + bcm.getMapSize() : "0";
        r["io.lut"] = lutStr(bcm);
        var ioRGB = new IntArray(w * h);
        bi.getRGB(0, 0, w, h, ioRGB, 0, w);
        r["io.rgbdig"] = dig(ioRGB);

        var c = comparePacked(tkRGB, ioRGB, w);
        r["cmp.px"] = "" + c.n;
        r["cmp.diff"] = "" + c.diff;
        r["cmp.maxd"] = "" + c.maxd;
        r["cmp.hist"] = c.hist;
        r["cmp.worst"] = c.worst;

        // The real comparison on a one-band image: raw samples, no ColorModel in the way.
        // For an indexed Toolkit image these are the palette indices, which is the array
        // ij1 keeps; for a `TYPE_BYTE_GRAY` ImageIO image they are the grey levels. The two
        // are directly comparable exactly when `tk.ramp` is `yes`, and that is recorded.
        if (String(nat.getClass().getName()) === "[B" && bi.getSampleModel().getNumBands() === 1) {
            var ioNat = bi.getRaster().getSamples(0, 0, w, h, 0, new IntArray(w * h));
            var cs = compareSamples(nat, ioNat, w);
            r["cmp.smpdiff"] = "" + cs.diff;
            r["cmp.smpmaxd"] = "" + cs.maxd;
            r["cmp.smphist"] = cs.hist;
            r["cmp.smpworst"] = cs.worst;
        }

        // ---- what ij1 makes of route 1's image
        var v = ij1JpegOrGif(SAMPLES, file);
        r["ij.type"] = v.before.type; r["ij.bd"] = v.before.bd; r["ij.ip"] = v.before.ip;
        r["ij.lut"] = (v.fired === "yes") ? v.after.lut : v.before.lut;
        r["ij.px"] = v.before.px; r["ij.isgray"] = v.before.gray; r["ij.grayjpeg"] = v.fired;
        r["ij.bdafter"] = v.after.bd; r["ij.pxafter"] = v.after.px;
        var vio = ij1ImageIO(path);
        r["ijio.type"] = vio.view.type; r["ijio.bd"] = vio.view.bd; r["ijio.ip"] = vio.view.ip;
        r["ijio.lut"] = vio.view.lut; r["ijio.px"] = vio.view.px; r["ijio.n"] = vio.view.n;
        r["ij.route"] = ij1Route(fmt);
        r["ij.exif"] = ij1Exif(r["ij.route"] === "imageio" ? vio.imp : v.imp);

        // ---- dumps, for tools/jdk_decoders.py
        var base = OUTDIR + file.replace(/\.[A-Za-z0-9]+$/, "");
        var d = dumpImagePlus(base, r["ij.route"] === "imageio" ? vio.imp : v.imp);
        r["dump.ij"] = d.px; r["dump.ijpal"] = d.pal;
        if (String(nat.getClass().getName()) === "[B") {
            writePGM(base + ".tk.pgm", w, h, nat);
            r["dump.tk"] = base + ".tk.pgm";
            if (tcm instanceof IndexColorModel) {
                writeRaw(base + ".tk.pal", paletteBytes(tcm));
                r["dump.pal"] = base + ".tk.pal";
            }
        } else {
            writePPM(base + ".tk.ppm", w, h, tkRGB);
            r["dump.tk"] = base + ".tk.ppm";
        }
        if (bi.getType() === BufferedImage.TYPE_BYTE_GRAY) {
            var g1 = new ByteArray(w * h), s1 = bi.getRaster().getSamples(0, 0, w, h, 0, new IntArray(w * h));
            for (var m2 = 0; m2 < w * h; m2++) g1[m2] = s1[m2];
            writePGM(base + ".io.pgm", w, h, g1);
            r["dump.io"] = base + ".io.pgm";
        } else {
            writePPM(base + ".io.ppm", w, h, ioRGB);
            r["dump.io"] = base + ".io.ppm";
        }
    } catch (e) {
        r["err"] = String(e).replace(/[\t\r\n]+/g, " ");
    }
    var line = [];
    for (var ci2 = 0; ci2 < COLS.length; ci2++) line.push(r[COLS[ci2]]);
    tw.write(line.join("\t") + "\n"); tw.flush();
    print("done " + label + (r["err"] === "-" ? "" : "  ERR " + r["err"]));
}
tw.close();

// ------------------------------------------------------------------ environment
var ew = w8(ENVTSV);
function erow(k, v) { ew.write(k + "\t" + String(v).replace(/[\t\r\n]+/g, " ") + "\n"); ew.flush(); }
erow("what", "docs/wayfinder/jdk-decoders.tsv, written by tools/jdk_decoders.js");
erow("java.version", System.getProperty("java.version"));
erow("java.vm.name", System.getProperty("java.vm.name"));
erow("java.vendor", System.getProperty("java.vendor"));
erow("java.runtime.version", System.getProperty("java.runtime.version"));
erow("os.name", System.getProperty("os.name") + " " + System.getProperty("os.version"));
erow("os.arch", System.getProperty("os.arch"));
erow("java.awt.headless", "" + System.getProperty("java.awt.headless"));
erow("toolkit", String(Toolkit.getDefaultToolkit().getClass().getName()));
erow("awt.toolkit", System.getProperty("awt.toolkit"));
erow("ij1.on.classpath", IJ1 === null ? "no" : "yes");
if (IJ1 !== null) {
    erow("ij1.version", String(Java.type("ij.ImageJ").VERSION));
    erow("ij1.build", String(Java.type("ij.ImageJ").BUILD));
    erow("Prefs.openGrayscaleJpegsAsRGB", "" + IJ1.Prefs.openGrayscaleJpegsAsRGB);
}
erow("imageio.jpeg.readers", imageIOReaders(SAMPLES + "clown.jpg"));
erow("imageio.gif.readers", imageIOReaders(SAMPLES + "blobs.gif"));
erow("imageio.png.readers", imageIOReaders(SAMPLES + "centipede-mivart.png"));
erow("WHAT AGREED WITH THIS TABLE",
     "ij.px/ij.lut/ij.bd are joined to docs/wayfinder/command-effects.tsv's img.px/img.lut/img.bd " +
     "by tools/jdk_decoders.py --check. Those were recorded by a *running* Fiji driving the " +
     "real menu row; this table is a headless jjs probe. Two independent runs of two " +
     "different programs, so agreement is corroboration and not a tautology.");
ew.close();
print("wrote " + TSV + " and " + ENVTSV);

// ==================================================================== stress
// Sixteen photographs are not a discriminating fixture, and CONTEXT.md's sixteenth
// caution is exactly this shape: ask which inputs would make the two candidate rules
// disagree, then check whether the data contains any. Two conforming baseline JPEG
// decoders may legitimately differ in the IDCT, and a difference of ±1 shows up in
// high-frequency blocks and near quantisation boundaries — which a photograph of a clown
// mostly does not have. So build the inputs that do: uniform noise (every coefficient
// populated), a zone plate (every spatial frequency once), hard step edges (maximal
// ringing) and saturated primaries (chroma clipping), across five qualities, one and
// three components, sequential and progressive.
//
// The same argument applies to PNG and GIF from the other end: the *pixel* claim for PNG
// rests on one bilevel file and the GIF claim on four opaque ones, so the specimens here
// carry the features those cannot — 16-bit, alpha, tRNS, interlace, a transparency index.
// None of the sixteen menu rows needs them; the build ticket after this one will.

var STRESS = false;
try { STRESS = (typeof $ARG !== "undefined" && $ARG.length > 0 && String($ARG[0]) === "stress"); } catch (e) { }
if (STRESS) {
    var SDIR = "build/jdk-decoders/stress/";
    var STSV = "docs/wayfinder/jdk-decoders-stress.tsv";
    new JFile(SDIR).mkdirs();

    var Color = Java.type("java.awt.Color");
    var IIORegistry = Java.type("javax.imageio.spi.IIORegistry");
    var ImageWriteParam = Java.type("javax.imageio.ImageWriteParam");
    var JPEGImageWriteParam = Java.type("javax.imageio.plugins.jpeg.JPEGImageWriteParam");
    var IIOImage = Java.type("javax.imageio.IIOImage");
    var Math_ = Java.type("java.lang.Math");
    var Random = Java.type("java.util.Random");

    var N = 256;

    function pattern(kind, rgbMode) {
        var bi = new BufferedImage(N, N, rgbMode ? BufferedImage.TYPE_INT_RGB : BufferedImage.TYPE_BYTE_GRAY);
        var ras = bi.getRaster();
        var rnd = new Random(20260729);
        for (var y = 0; y < N; y++) {
            for (var x = 0; x < N; x++) {
                var r, g, b;
                if (kind === "noise") {
                    r = rnd.nextInt(256); g = rnd.nextInt(256); b = rnd.nextInt(256);
                } else if (kind === "zone") {
                    // A zone plate: cos(k*(x^2+y^2)) sweeps every spatial frequency, so
                    // every DCT basis function is exercised somewhere in the image.
                    var v = 127.5 * (1 + Math_.cos((x * x + y * y) * 0.0045));
                    r = g = b = Math_.round(v);
                    if (rgbMode) { g = Math_.round(127.5 * (1 + Math_.cos(x * x * 0.0045))); b = 255 - r; }
                } else if (kind === "edges") {
                    // Hard steps on both axes at block and half-block pitch: maximal
                    // ringing, and the case where two IDCTs are most likely to round apart.
                    var on = ((x >> 2) % 2) ^ ((y >> 3) % 2);
                    r = g = b = on ? 255 : 0;
                    if (rgbMode) { g = ((x >> 1) % 2) ? 255 : 0; b = (y % 2) ? 255 : 0; }
                } else {                                   // "primaries"
                    var band = (x / 32) | 0;
                    var cols = [[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 0],
                                [0, 255, 255], [255, 0, 255], [255, 255, 255], [0, 0, 0]];
                    r = cols[band][0]; g = cols[band][1]; b = cols[band][2];
                    if (!rgbMode) r = g = b = (band * 36) & 255;
                }
                if (rgbMode) bi.setRGB(x, y, (255 << 24) | (r << 16) | (g << 8) | b);
                else ras.setSample(x, y, 0, r);
            }
        }
        return bi;
    }

    function writeJPEG(path, bi, quality, progressive) {
        var it = ImageIO.getImageWritersByFormatName("jpeg");
        var wr = it.next();
        var p = wr.getDefaultWriteParam();
        p.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
        p.setCompressionQuality(quality);
        if (progressive) p.setProgressiveMode(ImageWriteParam.MODE_DEFAULT);
        var os = ImageIO.createImageOutputStream(new JFile(path));
        wr.setOutput(os);
        wr.write(null, new IIOImage(bi, null, null), p);
        os.close(); wr.dispose();
    }
    function writeFmt(path, bi, fmt) {
        var ok = ImageIO.write(bi, fmt, new JFile(path));
        if (!ok) throw new Error("no " + fmt + " writer took " + bi.getType());
    }

    // 4:4:0 — luma sampled 1x2 — is the only decompression case libjpeg-turbo's own
    // README lists as differing from libjpeg 6b ("fancy" 4:4:0 upsampling, which libjpeg
    // 6b does not have). `JPEGImageWriteParam` exposes no subsampling control, so the
    // sampling factors are set through the writer's own metadata tree
    // (`javax_imageio_jpeg_image_1.0`, the `componentSpec` nodes under `sof`).
    // Returns the sampling string actually written, so a writer that silently ignored
    // the request is visible rather than assumed.
    function writeJPEGSampling(path, bi, quality, hy, vy) {
        var wr = ImageIO.getImageWritersByFormatName("jpeg").next();
        var p = wr.getDefaultWriteParam();
        p.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
        p.setCompressionQuality(quality);
        var ts = Java.type("javax.imageio.ImageTypeSpecifier").createFromRenderedImage(bi);
        var meta = wr.getDefaultImageMetadata(ts, p);
        var fmtName = "javax_imageio_jpeg_image_1.0";
        var tree = meta.getAsTree(fmtName);
        var sofs = tree.getElementsByTagName("sof");
        if (sofs.getLength() === 0) throw new Error("no sof node in default metadata");
        var sof = sofs.item(0);
        var specs = sof.getElementsByTagName("componentSpec");
        if (specs.getLength() !== 3) throw new Error("expected 3 componentSpec, got " + specs.getLength());
        for (var k = 0; k < 3; k++) {
            specs.item(k).setAttribute("HsamplingFactor", k === 0 ? "" + hy : "1");
            specs.item(k).setAttribute("VsamplingFactor", k === 0 ? "" + vy : "1");
        }
        meta.setFromTree(fmtName, tree);
        var os = ImageIO.createImageOutputStream(new JFile(path));
        wr.setOutput(os);
        wr.write(meta, new IIOImage(bi, null, meta), p);
        os.close(); wr.dispose();
        return jpegSOF(path);
    }

    var SCOLS = ["case", "file", "fmt", "sof", "w", "h",
                 "tk.decoder", "tk.cm", "tk.map", "tk.transparent", "tk.lut", "tk.ramp", "tk.native",
                 "io.type", "io.cm", "io.bands", "io.dt", "io.map", "io.lut",
                 "cmp.diff", "cmp.maxd", "cmp.hist", "cmp.worst",
                 "cmp.smpdiff", "cmp.smpmaxd", "cmp.smphist", "cmp.smpworst",
                 "ij.type", "ij.bd", "ij.ip", "ij.lut", "ij.px", "ij.isgray", "ij.grayjpeg",
                 "ij.bdafter", "ij.pxafter",
                 "ijio.type", "ijio.bd", "ijio.ip", "ijio.lut", "ijio.px", "ijio.n",
                 "ij.route", "ij.exif", "dump.ij", "dump.ijpal", "dump.tk", "dump.pal", "err"];
    var sw = w8(STSV);
    sw.write(SCOLS.join("\t") + "\n"); sw.flush();

    // ---- build the specimens
    var cases = [];
    var kinds = ["noise", "zone", "edges", "primaries"];
    var quals = [0.25, 0.50, 0.75, 0.90, 1.00];
    for (var ki = 0; ki < kinds.length; ki++) {
        for (var ci = 0; ci < 2; ci++) {
            var rgbMode = ci === 1;
            var bi = pattern(kinds[ki], rgbMode);
            for (var qi = 0; qi < quals.length; qi++) {
                for (var pi = 0; pi < 2; pi++) {
                    var q = quals[qi], prog = pi === 1;
                    var nm = "j-" + kinds[ki] + "-" + (rgbMode ? "rgb" : "gry") + "-q" +
                             Math_.round(q * 100) + (prog ? "-prog" : "-seq");
                    var fp = SDIR + nm + ".jpg";
                    try { writeJPEG(fp, bi, q, prog); cases.push([nm, fp, "JPEG", nm + ".jpg"]); }
                    catch (e) { print("skip " + nm + ": " + e); }
                }
            }
        }
    }
    // The 4:4:0 specimens, plus 4:4:4/4:2:2/4:2:0 controls written the same way — because
    // a divergence found only on 4:4:0 is only a finding if the neighbouring sampling
    // modes, written through the same door, do NOT diverge.
    var sampCases = [["444", 1, 1], ["422", 2, 1], ["420", 2, 2], ["440", 1, 2]];
    for (var ski = 0; ski < kinds.length; ski++) {
        var sbi = pattern(kinds[ski], true);
        for (var sj = 0; sj < sampCases.length; sj++) {
            for (var sq = 0; sq < quals.length; sq++) {
                var snm = "s-" + kinds[ski] + "-" + sampCases[sj][0] + "-q" + Math_.round(quals[sq] * 100);
                var sfp = SDIR + snm + ".jpg";
                try {
                    var wrote = writeJPEGSampling(sfp, sbi, quals[sq], sampCases[sj][1], sampCases[sj][2]);
                    print("  " + snm + " -> " + wrote);
                    cases.push([snm, sfp, "JPEG", snm + ".jpg"]);
                } catch (e) { print("skip " + snm + ": " + e); }
            }
        }
    }

    // PNG: the feature set the one menu row cannot show.
    var pngs = [
        ["p-gry8",   BufferedImage.TYPE_BYTE_GRAY],
        ["p-rgb8",   BufferedImage.TYPE_INT_RGB],
        ["p-argb",   BufferedImage.TYPE_INT_ARGB],
        ["p-gry16",  BufferedImage.TYPE_USHORT_GRAY],
        ["p-bilevel", BufferedImage.TYPE_BYTE_BINARY]
    ];
    for (var pj = 0; pj < pngs.length; pj++) {
        var t = pngs[pj][1];
        var src = pattern("zone", t === BufferedImage.TYPE_INT_RGB || t === BufferedImage.TYPE_INT_ARGB);
        var dst = new BufferedImage(N, N, t);
        var gg = dst.createGraphics(); gg.drawImage(src, 0, 0, null); gg.dispose();
        if (t === BufferedImage.TYPE_INT_ARGB)                 // real alpha, not just a channel
            for (var ay = 0; ay < N; ay++) for (var ax = 0; ax < N; ax++)
                dst.setRGB(ax, ay, (dst.getRGB(ax, ay) & 0xffffff) | (((ax * 255 / (N - 1)) | 0) << 24));
        var pf = SDIR + pngs[pj][0] + ".png";
        try { writeFmt(pf, dst, "png"); cases.push([pngs[pj][0], pf, "PNG", pngs[pj][0] + ".png"]); }
        catch (e) { print("skip " + pngs[pj][0] + ": " + e); }
    }
    // Indexed PNG and GIF, with and without a transparency index — the branch
    // `ByteProcessor(Image)` rebuilds the ColorModel for (`ByteProcessor.java:74-84`).
    var r256 = new ByteArray(256), g256 = new ByteArray(256), b256 = new ByteArray(256);
    for (var q2 = 0; q2 < 256; q2++) { r256[q2] = 255 - q2; g256[q2] = q2; b256[q2] = (q2 * 7) & 255; }
    var icmOpaque = new IndexColorModel(8, 256, r256, g256, b256);
    var icmTrans = new IndexColorModel(8, 256, r256, g256, b256, 17);
    var idxCases = [["i-opaque", icmOpaque], ["i-trans", icmTrans]];
    for (var ii = 0; ii < idxCases.length; ii++) {
        var bi2 = new BufferedImage(N, N, BufferedImage.TYPE_BYTE_INDEXED, idxCases[ii][1]);
        var ras2 = bi2.getRaster();
        for (var y2 = 0; y2 < N; y2++) for (var x2 = 0; x2 < N; x2++)
            ras2.setSample(x2, y2, 0, (x2 ^ y2) & 255);
        for (var ff = 0; ff < 2; ff++) {
            var fmt2 = ff === 0 ? "png" : "gif";
            var fp2 = SDIR + idxCases[ii][0] + "." + fmt2;
            try { writeFmt(fp2, bi2, fmt2); cases.push([idxCases[ii][0] + "-" + fmt2, fp2, fmt2.toUpperCase(), idxCases[ii][0] + "." + fmt2]); }
            catch (e) { print("skip " + idxCases[ii][0] + " " + fmt2 + ": " + e); }
        }
    }

    // ---- measure them, exactly as the sixteen rows were measured
    for (var si = 0; si < cases.length; si++) {
        var cname = cases[si][0], cpath = cases[si][1], cfmt = cases[si][2], cbase = cases[si][3];
        var s = {};
        for (var sc = 0; sc < SCOLS.length; sc++) s[SCOLS[sc]] = "-";
        s["case"] = cname; s["file"] = cpath; s["fmt"] = cfmt;
        try {
            s["sof"] = (cfmt === "JPEG") ? jpegSOF(cpath) : "n/a";
            s["tk.decoder"] = toolkitDecoder(cpath);
            var im2 = loadToolkit(cpath);
            var W = im2.getWidth(null), H = im2.getHeight(null);
            s["w"] = "" + W; s["h"] = "" + H;
            var pn = new PixelGrabber(im2, 0, 0, W, H, false); pn.grabPixels();
            var tc = pn.getColorModel(), na = pn.getPixels();
            s["tk.cm"] = cmName(tc);
            s["tk.map"] = (tc instanceof IndexColorModel) ? "" + tc.getMapSize() : "0";
            s["tk.transparent"] = (tc instanceof IndexColorModel) ? "" + tc.getTransparentPixel() : "n/a";
            s["tk.lut"] = lutStr(tc);
            s["tk.ramp"] = identityRamp(tc);
            s["tk.native"] = String(na.getClass().getName());
            var tr = new IntArray(W * H);
            var pr = new PixelGrabber(im2, 0, 0, W, H, tr, 0, W); pr.grabPixels();

            var b2 = ImageIO.read(new JFile(cpath));
            var bc = b2.getColorModel();
            s["io.type"] = "" + b2.getType(); s["io.cm"] = cmName(bc);
            s["io.bands"] = "" + b2.getSampleModel().getNumBands();
            s["io.dt"] = "" + b2.getSampleModel().getDataType();
            s["io.map"] = (bc instanceof IndexColorModel) ? "" + bc.getMapSize() : "0";
            s["io.lut"] = lutStr(bc);
            var ir = new IntArray(W * H);
            b2.getRGB(0, 0, W, H, ir, 0, W);
            var cc = comparePacked(tr, ir, W);
            s["cmp.diff"] = "" + cc.diff; s["cmp.maxd"] = "" + cc.maxd;
            s["cmp.hist"] = cc.hist; s["cmp.worst"] = cc.worst;
            if (String(na.getClass().getName()) === "[B" && b2.getSampleModel().getNumBands() === 1) {
                var ins = b2.getRaster().getSamples(0, 0, W, H, 0, new IntArray(W * H));
                var cs2 = compareSamples(na, ins, W);
                s["cmp.smpdiff"] = "" + cs2.diff; s["cmp.smpmaxd"] = "" + cs2.maxd;
                s["cmp.smphist"] = cs2.hist; s["cmp.smpworst"] = cs2.worst;
            }
            var v2 = ij1JpegOrGif(SDIR, cbase);
            s["ij.type"] = v2.before.type; s["ij.bd"] = v2.before.bd; s["ij.ip"] = v2.before.ip;
            s["ij.lut"] = (v2.fired === "yes") ? v2.after.lut : v2.before.lut;
            s["ij.px"] = v2.before.px; s["ij.isgray"] = v2.before.gray; s["ij.grayjpeg"] = v2.fired;
            s["ij.bdafter"] = v2.after.bd; s["ij.pxafter"] = v2.after.px;
            var vio2 = ij1ImageIO(cpath);
            s["ijio.type"] = vio2.view.type; s["ijio.bd"] = vio2.view.bd; s["ijio.ip"] = vio2.view.ip;
            s["ijio.lut"] = vio2.view.lut; s["ijio.px"] = vio2.view.px; s["ijio.n"] = vio2.view.n;
            s["ij.route"] = ij1Route(cfmt);
            s["ij.exif"] = ij1Exif(s["ij.route"] === "imageio" ? vio2.imp : v2.imp);
            var base2 = SDIR + cname;
            if (String(na.getClass().getName()) === "[B") {
                writePGM(base2 + ".tk.pgm", W, H, na); s["dump.tk"] = base2 + ".tk.pgm";
                if (tc instanceof IndexColorModel) { writeRaw(base2 + ".tk.pal", paletteBytes(tc)); s["dump.pal"] = base2 + ".tk.pal"; }
            } else {
                writePPM(base2 + ".tk.ppm", W, H, tr); s["dump.tk"] = base2 + ".tk.ppm";
            }
            var d2 = dumpImagePlus(base2, s["ij.route"] === "imageio" ? vio2.imp : v2.imp);
            s["dump.ij"] = d2.px; s["dump.ijpal"] = d2.pal;
        } catch (e) {
            s["err"] = String(e).replace(/[\t\r\n]+/g, " ");
        }
        var ln = [];
        for (var sc2 = 0; sc2 < SCOLS.length; sc2++) ln.push(s[SCOLS[sc2]]);
        sw.write(ln.join("\t") + "\n"); sw.flush();
    }
    sw.close();
    print("wrote " + STSV + " (" + cases.length + " specimens)");
}
