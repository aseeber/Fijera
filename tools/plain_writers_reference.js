// What ij1 makes of the six `File > Save As` rows whose output is plain bytes, measured by
// ij1 itself with no Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/plain_writers_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/plain_writers_reference.js
//   .venv/Scripts/python.exe tools/plain_writers_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs — a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess. No Fiji, no window, no file opened: the *neither* bucket.
//
// Writes `docs/wayfinder/plain-writers-reference.tsv` and `-env.tsv`, which
// `tools/plain_writers_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/plain-writers-rows.md`
// ([#494](https://github.com/aseeber/PyFiji/issues/494)).
//
// THE PATH ARM IS DRIVEN AND THE CHOOSER IS NOT
// =============================================
// Every one of the six rows is `ij.plugin.filter.Writer` -> `FileSaver.saveAsXxx()` -> a
// `SaveDialog` -> `FileSaver.saveAsXxx(path)`. [#482](https://github.com/aseeber/PyFiji/issues/482)
// built the chooser and `docs/wayfinder/writer-reference.tsv`'s `asks` group already measured
// which of the eleven reach it, so what is left unmeasured is the **statement past it**, and
// that is what this reference drives: the `String`-taking arm, directly, on a path this script
// chose. Nothing here opens a dialog, which is why the run needs neither lock.
//
// Two of the eight formats answer before they ask and both are graded here as `group=guard`
// rows rather than skipped: `saveAsFits` on a 24-bit image is `okForFits` (`FileSaver.java:465`,
// `IJ.error("FITS Writer", "Grayscale image required")`) and `saveAsLut` on an RGB image is
// `getMapSize()==0` (`:626-629`, `error("RGB Images do not have a LUT.")`). Both return false
// and write no file, and the message each prints is a graded cell — headless, `IJ.error` is
// `System.out.println` (`IJ.java:816-817`), so the console is where the answer is.
//
// EVERY CASE RUNS ON ITS OWN THREAD, AND THE THREAD'S NAME MATTERS
// ===============================================================
// `IJ.error(String)` — the one-argument form `FITS_Writer:33` uses — ends with
//
//     if (Thread.currentThread().getName().endsWith("JavaScript"))
//         throw new RuntimeException(Macro.MACRO_CANCELED);
//     else
//         Macro.abort();
//
// (`IJ.java:823-829`), so what a refusing case *does* is a property of the thread it was
// driven on. Driving on jjs' own thread would leave `Macro.abort()`'s state on the thread that
// runs every later case; a fresh `Run$_pw_<case>` per case keeps each answer its own, and none
// of the names ends in `JavaScript`.
//
// THE SPECIMEN IS PIXELS AND A CALIBRATION, AND BOTH HALVES ARE MIRRORED
// =====================================================================
// `tools/plain_writers_survey.py` spells the same eleven recipes and builds its own images;
// `env.spec.<name>`, `env.pixels.<name>` and `env.lut.<name>` are the assertion that the two
// agree, diffed by `mirror_check` before a single graded cell. `env.pixels.<name>` is a digest
// of the samples **big-endian whatever the row writes**, so it grades the specimen and never
// the byte order under test.
//
// The set is chosen around what the six classes branch on: bit depth (all six), an inverting
// LUT (`PNM_Writer:30-33`), a colour LUT (`BMP_Writer:68-70`'s palette and
// `FileSaver.saveAsLut`'s 768 bytes), `Calibration.isSigned16Bit` (`saveAsRaw:500-506`), a
// straight-line calibration (`TextEncoder:25-29` and `FITS_Writer:67-68`), an `Info` property
// holding a FITS header (`FITS_Writer.getHeader:221-269`) and a stack (`saveAsRawStack`).
//
// WHAT IS RECORDED IS THE WHOLE FILE
// ==================================
// `size`, `md5` and every byte as `hex`. A writer that agreed on length and digest and differed
// in one sample would be a writer this reference could not name the defect in, and the two
// formats most likely to do that — FITS, whose 2880-byte header is ASCII and whose padding is
// *not* the same filler as its header's, and BMP, whose rows are bottom-up and 4-byte padded —
// are exactly the two where the hex column is doing the work.

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var Calibration = Java.type("ij.measure.Calibration");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var Measurements = Java.type("ij.measure.Measurements");
var FileSaver = Java.type("ij.io.FileSaver");
var Prefs = Java.type("ij.Prefs");

var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var JThread = Java.type("java.lang.Thread");
var JRunnable = Java.type("java.lang.Runnable");
var JFile = Java.type("java.io.File");
var JSystem = Java.type("java.lang.System");
var JString = Java.type("java.lang.String");
var PrintStream = Java.type("java.io.PrintStream");
var ByteArrayOutputStream = Java.type("java.io.ByteArrayOutputStream");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Files = Java.type("java.nio.file.Files");
var MessageDigest = Java.type("java.security.MessageDigest");
var Objects = Java.type("java.util.Objects");
var ByteArray = Java.type("byte[]");

var REPO = new JFile(".").getAbsoluteFile().getParentFile();
var OUT_DIR = new JFile(REPO, "build/plain-writers-out");
var WAYFINDER = new JFile(REPO, "docs/wayfinder");
var TIMEOUT_MS = 20000;

//: 7 wide is chosen for BMP and nothing else: `7*3 % 4` is 1 and `7 % 4` is 3, so the 24-bit
//: rows pad by 3 bytes and the 8-bit rows by 1 — two different non-zero pads out of one width,
//: where an even width would have hidden `BMP_Writer:158-162` entirely.
var WIDTH = 7;
var HEIGHT = 5;
var SLICES = 3;

// ---------------------------------------------------------------- small helpers

function md5(bytes) {
    var digest = MessageDigest.getInstance("MD5").digest(bytes);
    var hex = "";
    for (var i = 0; i < digest.length; i++)
        hex += (0x100 + (digest[i] & 0xff)).toString(16).substring(1);
    return hex;
}

function hex(bytes) {
    var out = "";
    for (var i = 0; i < bytes.length; i++)
        out += (0x100 + (bytes[i] & 0xff)).toString(16).substring(1);
    return out;
}

/** One TSV cell: tabs, CR and LF spelled, so a case is always one row. */
function cell(value) {
    if (value === null || value === undefined) return "<null>";
    var s = Objects.toString(value);
    if (s.length() === 0) return "<empty>";
    return s.replace(/\t/g, "\\t").replace(/\r/g, "\\r").replace(/\n/g, "\\n");
}

/** `Double.toString`, and never `"" + d` — the second converts through a *JavaScript*
 *  number and prints `1` where Java prints `1.0`. `docs/agents/measuring.md` §3 paid for
 *  that once already, and here it is not a nicety: `FITS_Writer:320` writes its `BZERO`
 *  card as `""+bZero` in Java, so `32768.0` is literally what lands in the file. */
function doubleString(d) {
    return Objects.toString(java.lang.Double.valueOf(d));
}

// ---------------------------------------------------------------- the specimens
//
// Mirrored, not shared — see the header. Every recipe is arithmetic on the flat index so the
// Python side can spell the same one without a table of numbers travelling between them.

/** `(i*7) & 255` over 35 pixels: 0, 7, 14 ... 238, and no value repeats. */
function bytePixels(n, slice) {
    var pixels = new ByteArray(n);
    for (var i = 0; i < n; i++)
        pixels[i] = (((i + slice * 11) * 7) & 255);
    return pixels;
}

/** `i*1800`, so the top sample is 61200 — above 32767, which is the whole reason for the
 *  number: a 16-bit writer that treated its samples as signed shows up in the top row. */
function shortPixels(n, slice) {
    var pixels = Java.to([], "short[]");
    pixels = new (Java.type("short[]"))(n);
    for (var i = 0; i < n; i++)
        pixels[i] = ((i + slice * 4) * 1800) & 0xffff;
    return pixels;
}

/** NaN, +Inf, -Inf and -0.0 at 0..3 — four values no arithmetic comparison can tell apart
 *  and four bit patterns the hex column can. Then `i*0.5 - 3`. */
function floatPixels(n) {
    var pixels = new (Java.type("float[]"))(n);
    for (var i = 0; i < n; i++)
        pixels[i] = i * 0.5 - 3.0;
    pixels[0] = java.lang.Float.NaN;
    pixels[1] = java.lang.Float.POSITIVE_INFINITY;
    pixels[2] = java.lang.Float.NEGATIVE_INFINITY;
    pixels[3] = -0.0;
    return pixels;
}

/** `0xAARRGGBB` with alpha 0xff, r `(i*7)&255`, g `255-((i*7)&255)`, b `(i*3)&255`. */
function colorPixels(n) {
    var pixels = new (Java.type("int[]"))(n);
    for (var i = 0; i < n; i++) {
        var r = (i * 7) & 255;
        var g = 255 - r;
        var b = (i * 3) & 255;
        pixels[i] = (0xff << 24) | (r << 16) | (g << 8) | b;
    }
    return pixels;
}

/** r=i, g=255-i, b=(i*3)&255 — a LUT that is neither grayscale nor inverted, so
 *  `LookUpTable.isGrayscale` is false and `ImagePlus.getFileInfo` files it as COLOR8. */
function colourModel() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) {
        r[i] = i;
        g[i] = 255 - i;
        b[i] = (i * 3) & 255;
    }
    return new IndexColorModel(8, 256, r, g, b);
}

//: The `Info` property `fits_info` carries, verbatim. `FITS_Writer.getHeader:252-262` finds
//: `SIMPLE`, then the first line that is `END` or starts with `END `, and `createHeader:330-336`
//: re-writes every card between them **except** the six keyword prefixes it owns — so `OBSERVER`
//: and `COMMENT` survive into the file and `BITPIX` does not, whatever this string says.
var FITS_INFO = ["SIMPLE  =                    T / conforming",
                 "BITPIX  =                  -64 / a lie this writer overwrites",
                 "NAXIS   =                    2",
                 "OBSERVER= 'a name that survives'",
                 "COMMENT   one comment card",
                 "X       = 1",
                 "END"].join("\n");

function makeImage(name) {
    var n = WIDTH * HEIGHT;
    var imp;
    if (name === "g8" || name === "g8inv" || name === "g8fire") {
        var bp = new ByteProcessor(WIDTH, HEIGHT, bytePixels(n, 0), null);
        if (name === "g8fire") bp.setColorModel(colourModel());
        imp = new ImagePlus(name, bp);
        if (name === "g8inv") imp.getProcessor().invertLut();
        return imp;
    }
    if (name === "g16" || name === "g16sig" || name === "g16lin" || name === "g16info"
            || name === "g16disp") {
        var sp = new ShortProcessor(WIDTH, HEIGHT, shortPixels(n, 0), null);
        imp = new ImagePlus(name, sp);
        // The one specimen whose display range is **not** its data range, so that
        // `PNM_Writer.save16BitImage:92`'s `resetMinAndMax` has something to undo and
        // `BMP_Writer.convertImage:132`'s `convertToByte(true)` has something to scale by.
        if (name === "g16disp") imp.setDisplayRange(1000, 2000);
        if (name === "g16sig") {
            var cal = imp.getCalibration();
            cal.setSigned16BitCalibration();
            imp.setCalibration(cal);
        } else if (name === "g16lin") {
            var cal2 = imp.getCalibration();
            cal2.setFunction(Calibration.STRAIGHT_LINE,
                             Java.to([100.0, 2.0], "double[]"), "gray");
            imp.setCalibration(cal2);
        } else if (name === "g16info") {
            imp.setProperty("Info", FITS_INFO);
        }
        return imp;
    }
    if (name === "g32") {
        var fp = new FloatProcessor(WIDTH, HEIGHT, floatPixels(n), null);
        return new ImagePlus(name, fp);
    }
    if (name === "rgb") {
        var cp = new ColorProcessor(WIDTH, HEIGHT, colorPixels(n));
        return new ImagePlus(name, cp);
    }
    if (name === "st8" || name === "st16") {
        var stack = new ImageStack(WIDTH, HEIGHT);
        for (var s = 0; s < SLICES; s++) {
            if (name === "st8")
                stack.addSlice("s" + s, new ByteProcessor(WIDTH, HEIGHT, bytePixels(n, s), null));
            else
                stack.addSlice("s" + s, new ShortProcessor(WIDTH, HEIGHT, shortPixels(n, s), null));
        }
        return new ImagePlus(name, stack);
    }
    throw new java.lang.RuntimeException("unknown specimen " + name);
}

var SPECIMENS = ["g8", "g8inv", "g8fire", "g16", "g16sig", "g16lin", "g16info", "g16disp",
                 "g32", "rgb", "st8", "st16"];

/** What the image *is*, as one string — the half of the mirror that is not pixels. */
function specDescription(imp) {
    var cal = imp.getCalibration();
    var coef = cal.getCoefficients();
    var coefStr = "-";
    if (coef !== null) {
        var parts = [];
        for (var i = 0; i < coef.length; i++) parts.push(doubleString(coef[i]));
        coefStr = parts.join(",");
    }
    var ip = imp.getProcessor();
    var info = imp.getProperty("Info");
    return [imp.getWidth(), imp.getHeight(), imp.getStackSize(), imp.getBitDepth(),
            imp.getType(), ip.isInvertedLut(), imp.createLut().getMapSize(),
            cal.getFunction(), coefStr, cal.isSigned16Bit(), cal.calibrated(),
            info === null ? "-" : md5(new JString(info).getBytes("UTF-8"))].join(";");
}

/** Every sample, **big-endian whatever the row under test writes** — so this digest grades
 *  the specimen and never the byte order. One pass per slice, in slice order. */
function pixelDigest(imp) {
    var out = new ByteArrayOutputStream();
    var stack = imp.getStack();
    for (var s = 1; s <= imp.getStackSize(); s++) {
        var ip = stack.getProcessor(s);
        var n = ip.getWidth() * ip.getHeight();
        var pixels = ip.getPixels();
        for (var i = 0; i < n; i++) {
            if (imp.getBitDepth() === 8) {
                out.write(pixels[i] & 0xff);
            } else if (imp.getBitDepth() === 16) {
                var v = pixels[i] & 0xffff;
                out.write((v >> 8) & 0xff);
                out.write(v & 0xff);
            } else if (imp.getBitDepth() === 32) {
                var bits = java.lang.Float.floatToRawIntBits(pixels[i]);
                out.write((bits >> 24) & 0xff);
                out.write((bits >> 16) & 0xff);
                out.write((bits >> 8) & 0xff);
                out.write(bits & 0xff);
            } else {
                var c = pixels[i];
                out.write((c >> 24) & 0xff);
                out.write((c >> 16) & 0xff);
                out.write((c >> 8) & 0xff);
                out.write(c & 0xff);
            }
        }
    }
    return md5(out.toByteArray());
}

/** `imp.createLut()`'s 768 bytes as a digest, or `-` for a map ij1 will not write. */
function lutDigest(imp) {
    var lut = imp.createLut();
    if (lut.getMapSize() !== 256) return "-";
    var out = new ByteArrayOutputStream();
    var reds = lut.getReds(), greens = lut.getGreens(), blues = lut.getBlues();
    for (var i = 0; i < 256; i++) out.write(reds[i] & 0xff);
    for (var i = 0; i < 256; i++) out.write(greens[i] & 0xff);
    for (var i = 0; i < 256; i++) out.write(blues[i] & 0xff);
    return md5(out.toByteArray());
}

// ---------------------------------------------------------------- the cases
//
// `[case, specimen, format, intel, precision, scientific]`. `intel` is `Prefs.intelByteOrder`
// and only `raw`/`rawstack` read it; the other six formats fix their own order in the format
// and the reference drives them at the default so that a cell which *did* move would be a
// finding. `precision`/`scientific` are `Analyzer`'s two statics and only `text` reads them.

var CASES = [
    // raw, both byte orders, every pixel format
    ["raw_g8_le",      "g8",      "raw",      true,  3, false],
    ["raw_g8_be",      "g8",      "raw",      false, 3, false],
    ["raw_g8fire_le",  "g8fire",  "raw",      true,  3, false],
    ["raw_g16_le",     "g16",     "raw",      true,  3, false],
    ["raw_g16_be",     "g16",     "raw",      false, 3, false],
    ["raw_g16disp_le", "g16disp", "raw",      true,  3, false],
    ["raw_g16sig_le",  "g16sig",  "raw",      true,  3, false],
    ["raw_g16sig_be",  "g16sig",  "raw",      false, 3, false],
    ["raw_g32_le",     "g32",     "raw",      true,  3, false],
    ["raw_g32_be",     "g32",     "raw",      false, 3, false],
    ["raw_rgb_le",     "rgb",     "raw",      true,  3, false],
    ["raw_rgb_be",     "rgb",     "raw",      false, 3, false],
    // the single-image arm handed a stack: `fi.nImages = 1` at `:493` and `fi.pixels` is an
    // `Object[]`, so `write8BitImage`'s cast is what answers.
    ["raw_st8_le",     "st8",     "raw",      true,  3, false],
    // the stack arm, and the stack arm handed a single image (`IJ.log("This is not a stack")`)
    ["rawst_st8_le",   "st8",     "rawstack", true,  3, false],
    ["rawst_st8_be",   "st8",     "rawstack", false, 3, false],
    ["rawst_st16_le",  "st16",    "rawstack", true,  3, false],
    ["rawst_st16_be",  "st16",    "rawstack", false, 3, false],
    ["rawst_g8_le",    "g8",      "rawstack", true,  3, false],
    // the 768-byte palette
    ["lut_g8",         "g8",      "lut",      true,  3, false],
    ["lut_g8inv",      "g8inv",   "lut",      true,  3, false],
    ["lut_g8fire",     "g8fire",  "lut",      true,  3, false],
    ["lut_g16",        "g16",     "lut",      true,  3, false],
    ["lut_g32",        "g32",     "lut",      true,  3, false],
    ["lut_rgb",        "rgb",     "lut",      true,  3, false],
    // TextEncoder, both delimiters, and both of Analyzer's two statics
    ["txtcsv_g8",      "g8",      "textcsv",  true,  3, false],
    ["txtcsv_g8inv",   "g8inv",   "textcsv",  true,  3, false],
    ["txtcsv_g16",     "g16",     "textcsv",  true,  3, false],
    ["txtcsv_g16lin",  "g16lin",  "textcsv",  true,  3, false],
    ["txtcsv_g32",     "g32",     "textcsv",  true,  3, false],
    ["txtcsv_rgb",     "rgb",     "textcsv",  true,  3, false],
    ["txtcsv_st8",     "st8",     "textcsv",  true,  3, false],
    ["txttab_g8",      "g8",      "texttxt",  true,  3, false],
    ["txttab_g16",     "g16",     "texttxt",  true,  3, false],
    ["txttab_g16lin",  "g16lin",  "texttxt",  true,  3, false],
    ["txttab_g32",     "g32",     "texttxt",  true,  3, false],
    ["txttab_rgb",     "rgb",     "texttxt",  true,  3, false],
    ["txtcsv_g32_p6",  "g32",     "textcsv",  true,  6, false],
    ["txtcsv_g32_sci", "g32",     "textcsv",  true,  3, true],
    ["txtcsv_g16_p0",  "g16",     "textcsv",  true,  0, false],
    // PNM_Writer: P5 and P6, the inverted-LUT duplicate, the 16-bit `save16BitImage` arm
    ["pgm_g8",         "g8",      "pgm",      true,  3, false],
    ["pgm_g8inv",      "g8inv",   "pgm",      true,  3, false],
    ["pgm_g8fire",     "g8fire",  "pgm",      true,  3, false],
    ["pgm_g16",        "g16",     "pgm",      true,  3, false],
    ["pgm_g32",        "g32",     "pgm",      true,  3, false],
    ["pgm_rgb",        "rgb",     "pgm",      true,  3, false],
    ["pgm_st8",        "st8",     "pgm",      true,  3, false],
    ["pgm_g16disp",    "g16disp", "pgm",      true,  3, false],
    // BMP_Writer: 24-bit and 8-bit-with-palette, both pads
    ["bmp_g8",         "g8",      "bmp",      true,  3, false],
    ["bmp_g8inv",      "g8inv",   "bmp",      true,  3, false],
    ["bmp_g8fire",     "g8fire",  "bmp",      true,  3, false],
    ["bmp_g16",        "g16",     "bmp",      true,  3, false],
    ["bmp_g32",        "g32",     "bmp",      true,  3, false],
    ["bmp_rgb",        "rgb",     "bmp",      true,  3, false],
    ["bmp_g16disp",    "g16disp", "bmp",      true,  3, false],
    // FITS_Writer: three BITPIX values, BZERO/BSCALE both ways, and the copied header
    ["fits_g8",        "g8",      "fits",     true,  3, false],
    ["fits_g16",       "g16",     "fits",     true,  3, false],
    ["fits_g16sig",    "g16sig",  "fits",     true,  3, false],
    ["fits_g16lin",    "g16lin",  "fits",     true,  3, false],
    ["fits_g16info",   "g16info", "fits",     true,  3, false],
    ["fits_g32",       "g32",     "fits",     true,  3, false],
    ["fits_rgb",       "rgb",     "fits",     true,  3, false],
    ["fits_st16",      "st16",    "fits",     true,  3, false]
];

//: The two rows that answer before they write, by `case`. Kept as a set rather than read off
//: the outcome, because *which* cells a guard row has is a claim: no file, `returned=false`,
//: and a console line that is the whole of ij1's answer.
var GUARDS = {"fits_rgb": true, "lut_rgb": true};

var EXTENSIONS = {"raw": ".raw", "rawstack": ".raw", "lut": ".lut", "textcsv": ".csv",
                  "texttxt": ".txt", "pgm": ".pgm", "bmp": ".bmp", "fits": ".fits"};

// ---------------------------------------------------------------- the driver

var envRows = [];
function env(key, value) {
    envRows.push([key, cell(value)]);
}

/** One case, on its own thread, with `System.out` captured. */
function driveOnce(caseName, specimen, format, intel, precision, scientific, path) {
    var answer = {returned: "<null>", threw: "<null>", message: "<null>",
                  title: "<null>", changes: "<null>", disp: "<null>", log: ""};
    var body = new JRunnable(function () {
        var imp = makeImage(specimen);
        // `updateImp:677` is `imp.changes = false` **before** its `name!=null` guard, and on a
        // path arm `name` is null — so that one assignment is the whole of what the six write
        // back to the image, and it is only visible against a `true`.
        imp.changes = true;
        var saver = new FileSaver(imp);
        var ok;
        if (format === "raw") ok = saver.saveAsRaw(path);
        else if (format === "rawstack") ok = saver.saveAsRawStack(path);
        else if (format === "lut") ok = saver.saveAsLut(path);
        else if (format === "textcsv" || format === "texttxt") ok = saver.saveAsText(path);
        else if (format === "pgm") ok = saver.saveAsPgm(path);
        else if (format === "bmp") ok = saver.saveAsBmp(path);
        else if (format === "fits") ok = saver.saveAsFits(path);
        else throw new java.lang.RuntimeException("unknown format " + format);
        answer.returned = ok;
        answer.title = imp.getTitle();
        answer.changes = imp.changes;
        // `PNM_Writer.save16BitImage:92` is `ip.resetMinAndMax()` on the **image's own**
        // processor, so one of the six moves the display range of the image it saved.
        answer.disp = doubleString(imp.getDisplayRangeMin()) + ".."
            + doubleString(imp.getDisplayRangeMax());
    });

    var captured = new ByteArrayOutputStream();
    var previousOut = JSystem.out;
    var previousIntel = Prefs.intelByteOrder;
    var previousPrecision = Analyzer.getPrecision();
    var previousMeasurements = Analyzer.getMeasurements();
    Prefs.intelByteOrder = intel;
    Analyzer.setPrecision(precision);
    Analyzer.setMeasurements(scientific
        ? (previousMeasurements | Measurements.SCIENTIFIC_NOTATION)
        : (previousMeasurements & ~Measurements.SCIENTIFIC_NOTATION));
    JSystem.setOut(new PrintStream(captured, true, "UTF-8"));
    var timedOut = false;
    try {
        var thread = new JThread(body, "Run$_pw_" + caseName);
        // The thread's own uncaught handler: a `FileSaver` arm that throws does so **inside**
        // the thread, where `thread.join` would otherwise swallow it and the row would read
        // as a silent success with no file.
        thread.setUncaughtExceptionHandler(new (Java.type(
            "java.lang.Thread.UncaughtExceptionHandler"))(function (t, e) {
            answer.threw = e.getClass().getName();
            answer.message = e.getMessage();
        }));
        thread.start();
        thread.join(TIMEOUT_MS);
        timedOut = thread.isAlive();
    } finally {
        JSystem.setOut(previousOut);
        Prefs.intelByteOrder = previousIntel;
        Analyzer.setPrecision(previousPrecision);
        Analyzer.setMeasurements(previousMeasurements);
    }
    answer.log = new JString(captured.toByteArray(), "UTF-8");
    answer.timedOut = timedOut;
    return answer;
}

function runOneCase(spec) {
    var caseName = spec[0], specimen = spec[1], format = spec[2];
    var intel = spec[3], precision = spec[4], scientific = spec[5];
    var file = new JFile(OUT_DIR, caseName + EXTENSIONS[format]);
    if (file.exists()) file["delete"]();
    var answer = driveOnce(caseName, specimen, format, intel, precision, scientific,
                           file.getAbsolutePath());
    var size = -1, digest = "<null>", bytes = "<null>";
    if (file.exists()) {
        var raw = Files.readAllBytes(file.toPath());
        size = raw.length;
        digest = md5(raw);
        bytes = hex(raw);
    }
    return {
        row: {
            group: GUARDS[caseName] ? "guard" : "bytes",
            "case": caseName,
            specimen: specimen,
            format: format,
            intel: intel,
            precision: precision,
            scientific: scientific,
            returned: answer.returned,
            threw: answer.threw,
            message: answer.message,
            size: size,
            md5: digest,
            hex: bytes,
            title: answer.title,
            changes: answer.changes,
            disp: answer.disp,
            disp0: DISPLAY_BEFORE[specimen],
            log: answer.log
        },
        timedOut: answer.timedOut
    };
}

// ---------------------------------------------------------------- run

OUT_DIR.mkdirs();

env("ij.version", IJ.getVersion());
env("ij.instance", IJ.getInstance());
env("ij.headless", java.awt.GraphicsEnvironment.isHeadless());
env("file.encoding", JSystem.getProperty("file.encoding"));
//: `TextEncoder:47`'s `pw.println()` and nothing else in the six reads it. Recorded because a
//: reference taken on a machine whose separator was `\n` would grade a different file.
env("line.separator", JSystem.getProperty("line.separator"));
env("prefs.intel.byte.order", Prefs.intelByteOrder);
env("analyzer.precision", Analyzer.getPrecision());
env("analyzer.measurements", Analyzer.getMeasurements());
env("scientific.notation.bit", Measurements.SCIENTIFIC_NOTATION);
env("width", WIDTH);
env("height", HEIGHT);
env("slices", SLICES);

for (var k = 0; k < SPECIMENS.length; k++) {
    var probe = makeImage(SPECIMENS[k]);
    env("spec." + SPECIMENS[k], specDescription(probe));
    env("pixels." + SPECIMENS[k], pixelDigest(probe));
    env("lut." + SPECIMENS[k], lutDigest(probe));
}

//: `imp.getDisplayRange{Min,Max}()` on a freshly built specimen, so the `disp` column has
//: something to be a change *from*. Built once, before any case has run.
var DISPLAY_BEFORE = {};
for (var d = 0; d < SPECIMENS.length; d++) {
    var fresh = makeImage(SPECIMENS[d]);
    DISPLAY_BEFORE[SPECIMENS[d]] = doubleString(fresh.getDisplayRangeMin()) + ".."
        + doubleString(fresh.getDisplayRangeMax());
    env("disp." + SPECIMENS[d], DISPLAY_BEFORE[SPECIMENS[d]]);
}

var COLUMNS = ["group", "case", "specimen", "format", "intel", "precision", "scientific",
               "returned", "threw", "message", "size", "md5", "hex", "title", "changes",
               "disp0", "disp", "log"];

var rows = [];
var timedOut = 0;
for (var i = 0; i < CASES.length; i++) {
    var outcome = runOneCase(CASES[i]);
    rows.push(outcome.row);
    if (outcome.timedOut) {
        timedOut++;
        break;
    }
}

env("threads.timed.out", timedOut);
//: Nothing in the six constructs a `java.awt.Window` — the chooser is not on the path arm and
//: `IJ.error` headless is `System.out.println` (`IJ.java:816-817`). A non-zero here is
//: `--measure` refusing the run, not a cell.
var showing = 0;
var allWindows = java.awt.Window.getWindows();
for (var w = 0; w < allWindows.length; w++)
    if (allWindows[w].isShowing()) showing++;
env("windows.open", showing);
env("frames.up", java.awt.Frame.getFrames().length);
env("cases", CASES.length);
env("rows", rows.length);

function write(file, text) {
    var writer = new OutputStreamWriter(new FileOutputStream(file), "UTF-8");
    writer.write(text);
    writer.flush();
    writer.close();
}

var lines = [COLUMNS.join("\t")];
for (var r = 0; r < rows.length; r++) {
    var out = [];
    for (var j = 0; j < COLUMNS.length; j++)
        out.push(cell(rows[r][COLUMNS[j]]));
    lines.push(out.join("\t"));
}
write(new JFile(WAYFINDER, "plain-writers-reference.tsv"), lines.join("\n") + "\n");

var envLines = ["key\tvalue"];
for (var e = 0; e < envRows.length; e++)
    envLines.push(envRows[e][0] + "\t" + envRows[e][1]);
write(new JFile(WAYFINDER, "plain-writers-env.tsv"), envLines.join("\n") + "\n");

JSystem.out.println("plain_writers_reference: " + rows.length + " row(s), "
    + timedOut + " timed out, " + showing + " window(s) showing");
if (timedOut > 0) {
    JSystem.out.flush();
    java.lang.Runtime.getRuntime().halt(1);
}
