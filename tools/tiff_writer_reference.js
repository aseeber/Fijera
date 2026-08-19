// What ij1 1.54p's own TIFF writer puts on disk, byte for byte, on 25 specimens.
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/tiff_writer_reference.js
//
// Writes `docs/wayfinder/tiff-writer-reference.tsv` and
// `docs/wayfinder/tiff-writer-env.tsv`. `tools/tiff_writer_survey.py --compare`
// replays every row through PyFiji and `tests/test_file_saver.py` runs that
// comparison. Findings in `docs/wayfinder/tiff-writer.md` (#89).
//
// THE WHOLE FILE IS A COLUMN, WHICH IS WHY THE SPECIMENS ARE 7x5
// --------------------------------------------------------------
// A writer has one observable and it is the bytes. So every row carries the
// **entire file** as hex beside its MD5, and the comparison is equality — no
// tolerance, no "the fields we thought to check", and no chance that a header
// field nobody listed is silently different. That only works if the files are
// small, so every specimen is a handful of pixels chosen to reach an arm rather
// than to look like an image. The largest file here is under 900 bytes.
//
// `measuring.md`'s "make Fiji *write* the specimen, not only read one" is the rule
// this follows; `tools/tiff_reference.js` (#31) did it for five files to learn what
// an ImageJ TIFF *contains*, and this does it for the writer's own arms.
//
// jjs IS NOT PREFS-FREE HERE, AND THE PREFERENCE IT LOADS DECIDES EVERY BYTE
// -------------------------------------------------------------------------
// `measuring.md` §3 says a `jjs` run cannot reach `IJ_Prefs.txt`. That is true of
// `ij.process` and `ij.plugin.filter`, and **false of `ij.io.Opener`**: its static
// initialiser calls `Menus.getCommands()` (`Opener.java:48-51`), which at
// `Menus.java:1343-1344` calls `IJ.init()` when `pluginsTable==null` and the JVM is
// not headless — and `IJ.init()` is `Prefs.load(m, null)` (`IJ.java:424`), which
// runs `loadOptions()`. Merely resolving `Java.type("ij.io.Opener")` therefore reads
// this machine's preferences file.
//
// What that moves is not incidental. `Prefs.intelByteOrder`'s **field initialiser is
// `true`** (`Prefs.java:94`) and `loadOptions` assigns it from bit 13 of
// `prefs.options` (`:568`), which is clear in ij1's own `defaultOptions` and clear in
// the team's file — so the value is `true` before `Opener` loads and `false` after,
// and it is what picks "II" or "MM" in the header of every file below. A script that
// saved before it opened would have measured little-endian; a script that opened
// first would have measured big-endian; neither would have said which.
//
// So: the ambient value is recorded **before** anything touches `Opener` (that is the
// `env` table's `intel.fieldInit`), and then every sweep row sets the field
// explicitly and records what it set. Both settings are swept, because the writer has
// no other byte-order input and a teammate can tick the box in
// `Edit ▸ Options ▸ Input/Output...`.
//
// SPECIMENS ARE BUILT FROM A RECIPE, NOT OPENED
// ---------------------------------------------
// A writer reference cannot start from a file PyFiji reads, because the metadata
// under test (LUT, calibration, slice labels, composite channel LUTs) is exactly what
// a read-and-rewrite would launder. So both sides build each specimen from the same
// arithmetic recipe — the formulas in `pixels()` below — and every row carries
// `in_md5`, a digest of the input pixels in numpy's own byte order. If the two
// recipes ever drift, that column fails before any writer column does.

var Prefs = Java.type("ij.Prefs");
var PREFS_FIELD = Prefs.class.getDeclaredField("intelByteOrder");

// READ FIRST, BEFORE ANY CLASS THAT LOADS THE PREFERENCES FILE. See the header.
var INTEL_FIELD_INIT = PREFS_FIELD.getBoolean(null);

var ImageJ = Java.type("ij.ImageJ");
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var CompositeImage = Java.type("ij.CompositeImage");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var LUT = Java.type("ij.process.LUT");
var Roi = Java.type("ij.gui.Roi");
var Calibration = Java.type("ij.measure.Calibration");
var Float = Java.type("java.lang.Float");
var FileSaver = Java.type("ij.io.FileSaver");
var FileInfo = Java.type("ij.io.FileInfo");

var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var Integer = Java.type("java.lang.Integer");
var File = Java.type("java.io.File");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");
var ByteArray = Java.type("byte[]");
var ShortArray = Java.type("short[]");
var IntArray = Java.type("int[]");
var FloatArray = Java.type("float[]");
var StringArray = Java.type("java.lang.String[]");
var DoubleArray = Java.type("double[]");

var REPO = System.getProperty("user.dir");
var WORK = REPO + "/build/tiff-writer";
var OUT = REPO + "/docs/wayfinder/tiff-writer-reference.tsv";
var ENV = REPO + "/docs/wayfinder/tiff-writer-env.tsv";

// The FileSaver's own FileInfo. `new FileSaver(imp)` calls `imp.getFileInfo()` in its
// constructor (`FileSaver.java:36`), so a second `imp.getFileInfo()` from here would
// be a *different* object and would show none of the writer's work — no description,
// no offset, and `nImages` undivided on an RGB48 image. Reading the private field is
// how the row records what the encoder was actually handed.
var FI_FIELD = FileSaver.class.getDeclaredField("fi");
FI_FIELD.setAccessible(true);
PREFS_FIELD.setAccessible(true);

new File(WORK).mkdirs();

// ---------------------------------------------------------------------------
// digests and formatting
// ---------------------------------------------------------------------------

// Mask **before** the width test, not after. A Java `byte` is signed, so `v < 16` is
// true for every negative one and an unmasked test pads `0xff` to `0ff` — three
// characters where two belong, which shifts every byte after the first high one and
// still looks like a hex dump.
function hex2(v) {
    var b = v & 255;
    return (b < 16 ? "0" : "") + Integer.toHexString(b);
}

function md5(bytes) {
    var d = MessageDigest.getInstance("MD5");
    d.update(bytes);
    var b = d.digest();
    var s = "";
    for (var i = 0; i < b.length; i++) s += hex2(b[i]);
    return s;
}

function hexOf(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) s += hex2(bytes[i]);
    return s;
}

// The input-pixel digest, over the little-endian C-order bytes numpy's `tobytes()`
// produces — the same convention `find_maxima_reference.js` uses, so the two
// languages' recipes can be compared without either being the judge.
// **`imp.getStack()` is not a read**, and calling it here cost a wrong reference row.
// It lazily *creates* the stack for a single-image `ImagePlus`, caches it, and derives
// slice 1's label from `getTitle()+"\n"+Info` (`ImagePlus.java:1769-1786`) — after
// which `hasImageStack()` is true and `FileSaver.java:104-108` copies that label into
// `fi.sliceLabels`. The first version of this function called `getStack()`
// unconditionally, so the `singlemeta` row came back 369 bytes with a `labl` metadata
// entry that a save of that image does not produce. The digest now dispatches the same
// way `getFileInfo` does (`ImagePlus.java:2389-2392`), and the arm the mistake found is
// measured on purpose by the `derivedlbl` specimen.
function pixelDigest(imp) {
    var n = imp.getStackSize();
    var stack = n > 1 || imp.hasImageStack() ? imp.getStack() : null;
    var bits = imp.getBitDepth();
    var per = bits == 24 ? 3 : bits / 8;
    var area = imp.getWidth() * imp.getHeight();
    var buf = ByteBuffer.allocate(area * per * n).order(ByteOrder.LITTLE_ENDIAN);
    for (var s = 1; s <= n; s++) {
        var px = stack == null ? imp.getProcessor().getPixels() : stack.getPixels(s);
        for (var i = 0; i < area; i++) {
            if (bits == 8) buf.put(px[i]);
            else if (bits == 16) buf.putShort(px[i]);
            else if (bits == 32) buf.putFloat(px[i]);
            else {
                buf.put((px[i] >> 16) & 255);
                buf.put((px[i] >> 8) & 255);
                buf.put(px[i] & 255);
            }
        }
    }
    return md5(buf.array());
}

// A description string is one TSV cell. `\n` separates its lines and its last
// character is a NUL, both of which have to survive the round trip into Python.
//
// `String(s)` first, deliberately: a `java.lang.String`'s `charAt` returns a Java
// `char` and its `length` is a method, so the JS idioms below silently measure the
// wrong thing on one and the right thing on the other.
function escapeText(s) {
    if (s == null) return "-";
    var js = String(s);
    var out = "";
    for (var i = 0; i < js.length; i++) {
        var code = js.charCodeAt(i);
        if (code == 10) out += "\\n";
        else if (code == 9) out += "\\t";
        else if (code == 92) out += "\\\\";
        else if (code < 0x20 || code > 0x7e)
            out += "\\u" + ("000" + Integer.toHexString(code)).slice(-4);
        else out += js.charAt(i);
    }
    return out;
}

function joinDoubles(arr) {
    if (arr == null) return "-";
    var parts = [];
    for (var i = 0; i < arr.length; i++) parts.push(String(arr[i]));
    return parts.join(",");
}

// ---------------------------------------------------------------------------
// palettes
// ---------------------------------------------------------------------------

function grayPalette() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) { r[i] = sbyte(i); g[i] = sbyte(i); b[i] = sbyte(i); }
    return new LUT(r, g, b);
}

// Deliberately not a ramp and not symmetric, so a transcription that mixed up the
// red and blue planes of the 768-entry colour map would fail. `writeColorMap` packs
// reds at 0, greens at 512 and blues at 1024 (`TiffEncoder.java:359-363`).
function colourPalette() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) {
        r[i] = sbyte(i);
        g[i] = sbyte((i * 3) & 255);
        b[i] = sbyte(255 - i);
    }
    return new LUT(r, g, b);
}

// White to black: `isGrayscale()` is true (r==g==b) and `isDefaultLut()` is false, so
// `getFileInfo` calls it COLOR8 — and `isInvertedLut()` makes `whiteIsZero` true,
// which is the only thing that moves PhotometricInterpretation off 1.
function invertingPalette() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) {
        var v = sbyte(255 - i);
        r[i] = v; g[i] = v; b[i] = v;
    }
    return new LUT(r, g, b);
}

// For `c256`, which needs `setTypeToColor256` to *accept* the image. That method
// refuses a "pseudo colour" LUT (`ImagePlus.java:1425` -> `isPseudoColorLut`), whose
// test is a standard deviation of the step-to-step differences under 20 — and
// `colourPalette` above scores about 16, so it would be refused. Three coprime strides
// put the deviation well clear of both that floor and the `(int)stdDev==67` special
// case ij1 carves out for its own "3-3-2 RGB" LUT.
function scramblePalette() {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) {
        r[i] = sbyte(i * 97 + 13);
        g[i] = sbyte(i * 53 + 71);
        b[i] = sbyte(i * 29 + 197);
    }
    return new LUT(r, g, b);
}

function channelPalette(which) {
    var r = new ByteArray(256), g = new ByteArray(256), b = new ByteArray(256);
    for (var i = 0; i < 256; i++) {
        r[i] = sbyte(which == 0 ? i : 0);
        g[i] = sbyte(which == 1 ? i : 0);
        b[i] = sbyte(which == 2 ? i : 0);
    }
    return new LUT(r, g, b);
}

function sbyte(v) { return ((v & 255) << 24) >> 24; }
function sshort(v) { return ((v & 0xffff) << 16) >> 16; }

// ---------------------------------------------------------------------------
// the pixel recipes — reproduced verbatim in tools/tiff_writer_survey.py
// ---------------------------------------------------------------------------

function bytePixels(w, h, s) {
    var px = new ByteArray(w * h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            px[y * w + x] = sbyte(x * 7 + y * 29 + s * 3);
    return px;
}

function shortPixels(w, h, s) {
    var px = new ShortArray(w * h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            px[y * w + x] = sshort(x * 1103 + y * 7919 + s * 37);
    return px;
}

// `specials` puts NaN, +Inf, -Inf and -0.0 at pixels 0..3, because a float writer is
// `Float.floatToRawIntBits` and those four are where a shortcut through a Python
// float would show. `-0.0` and `NaN` in particular have bit patterns no arithmetic
// comparison can see.
//
// They also drag the display range to +-Infinity, which is why `scale` exists: the
// description's `min=`/`max=` come from `Double.toString`, and the plain range and the
// two E-notation ranges are three different formatting arms of it.
function floatPixels(w, h, s, scale, specials) {
    var px = new FloatArray(w * h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++)
            px[y * w + x] = (x + y / 8.0 - s * 0.5) * scale;
    if (specials) {
        // **An explicit bit pattern, not `0.0/0.0`.** The first version of this used the
        // division and produced `0xffc00000` — x86's default NaN, *sign bit set*, which
        // Java's spec permits and which makes the specimen a property of the CPU rather
        // than of the writer. `0x7fc0dead` is canonical-quiet with a payload, so the row
        // asserts the claim it is for: `Float.floatToRawIntBits` copies the payload
        // through untouched (`ImageWriter.java:166`).
        px[0] = Float.intBitsToFloat(0x7fc0dead);
        px[1] = 1.0 / 0.0;                      // +Infinity
        px[2] = -1.0 / 0.0;                     // -Infinity
        px[3] = -0.0;
    }
    return px;
}

function rgbPixels(w, h, s) {
    var px = new IntArray(w * h);
    for (var y = 0; y < h; y++)
        for (var x = 0; x < w; x++) {
            var r = (x * 13 + s) & 255, g = (y * 31) & 255, b = (x * y + s * 5) & 255;
            px[y * w + x] = (r << 16) | (g << 8) | b;
        }
    return px;
}

function processorFor(spec, w, h, s, lut) {
    var kind = spec.kind;
    if (kind == "8") return new ByteProcessor(w, h, bytePixels(w, h, s), lut);
    if (kind == "16") return new ShortProcessor(w, h, shortPixels(w, h, s), lut);
    if (kind == "32")
        return new FloatProcessor(w, h,
            floatPixels(w, h, s, spec.fscale === undefined ? 1.0 : spec.fscale,
                        spec.fspecials !== false), lut);
    return new ColorProcessor(w, h, rgbPixels(w, h, s));
}

function build(spec) {
    var w = spec.w, h = spec.h, n = spec.n || 1;
    var lut = spec.lut === undefined ? null : spec.lut;
    var imp;
    // `stackOfOne` is a one-slice `ImageStack` rather than a bare processor, which is
    // the only way `imp.hasImageStack()` is true with `fi.nImages==1` — the condition
    // at `FileSaver.java:104-108` that copies slice 1's label into `fi.sliceLabels`.
    if (n == 1 && !spec.stackOfOne) {
        imp = new ImagePlus(spec.title || (spec.name + ".tif"),
                            processorFor(spec, w, h, 0, lut));
    } else {
        var st = new ImageStack(w, h, lut);
        for (var s = 0; s < n; s++)
            st.addSlice(spec.labels ? spec.labels[s] : null,
                        processorFor(spec, w, h, s, lut));
        imp = new ImagePlus(spec.title || (spec.name + ".tif"), st);
    }
    if (spec.dims) imp.setDimensions(spec.dims[0], spec.dims[1], spec.dims[2]);
    if (spec.cal) spec.cal(imp.getCalibration(), imp);
    if (spec.range) imp.setDisplayRange(spec.range[0], spec.range[1]);
    if (spec.info) imp.setProperty("Info", spec.info);
    if (spec.props) for (var i = 0; i < spec.props.length; i += 2)
        imp.setProp(spec.props[i], spec.props[i + 1]);
    // `setType` is protected; `setTypeToColor256` (`ImagePlus.java:1421-1430`) is the
    // public door and it applies ij1's own three conditions, so a specimen that fails
    // them stays GRAY8 and the row's `type` column says so rather than the script
    // asserting a type ij1 would not have given it.
    if (spec.color256) imp.setTypeToColor256();
    // `CompositeImage`'s constructor reads `channelLuts` and `displayRanges` off
    // `imp.getOriginalFileInfo()` (`CompositeImage.java:76-80`), so attaching a
    // `FileInfo` first is how a specimen gets a file's channel LUTs without a file.
    if (spec.fileChannelLuts || spec.fileRanges) {
        var ofi = new FileInfo();
        if (spec.fileChannelLuts) {
            // `Java.to` with an explicit `byte[][]` target, because
            // `Array.newInstance` takes a `java.lang.Class` and Nashorn's `ByteArray`
            // is a `StaticClass` — a mismatch that only shows at the call.
            var rows2 = [];
            for (var li = 0; li < spec.fileChannelLuts.length; li++)
                rows2.push(spec.fileChannelLuts[li].getBytes());
            ofi.channelLuts = Java.to(rows2, "byte[][]");
        }
        if (spec.fileRanges) ofi.displayRanges = Java.to(spec.fileRanges, "double[]");
        imp.setFileInfo(ofi);
    }
    if (spec.composite) {
        imp = new CompositeImage(imp, spec.composite);
        if (spec.info) imp.setProperty("Info", spec.info);
    }
    if (spec.roi) imp.setRoi(new Roi(spec.roi[0], spec.roi[1], spec.roi[2], spec.roi[3]));
    // The description's `min=`/`max=` come from `imp.getProcessor()`, which on a
    // composite is the *current channel's* processor — so where the position is left
    // is part of the specimen and not an accident of how it was built.
    if (spec.position) imp.setPosition(spec.position[0], spec.position[1], spec.position[2]);
    if (spec.touchStack) imp.getStack();
    return imp;
}

// ---------------------------------------------------------------------------
// the specimens
// ---------------------------------------------------------------------------

var W = 7, H = 5;

var SPECIMENS = [
    // ---- the four bit depths, plain ------------------------------------
    {name: "g8", kind: "8", w: W, h: H,
     why: "GRAY8, ten IFD entries plus ImageDescription; lutSize is 256 and no ColorMap tag is written"},
    {name: "g16", kind: "16", w: W, h: H,
     why: "GRAY16_UNSIGNED, BitsPerSample 16, and min=/max= in the description"},
    {name: "g32", kind: "32", w: W, h: H,
     why: "GRAY32_FLOAT: the SampleFormat tag, and NaN/+Inf/-Inf/-0.0 at pixels 0..3 — whose display range is +-Infinity, so Double.toString's two named forms are what the description carries"},
    {name: "g32plain", kind: "32", w: W, h: H, fspecials: false,
     why: "the same file with no specials, so min=/max= take Double.toString's ordinary decimal form"},
    {name: "g32small", kind: "32", w: W, h: H, fspecials: false, fscale: 1e-6,
     why: "a range under 1e-3, which is where Double.toString switches to E notation — the one arm dicom.py's _java_number refuses"},
    {name: "g32huge", kind: "32", w: W, h: H, fspecials: false, fscale: 1e9,
     why: "a range over 1e7, E notation from the other end"},
    {name: "rgb", kind: "rgb", w: W, h: H,
     why: "RGB: BitsPerSample is an offset to six bytes, samplesPerPixel 3, photoInterp 2"},

    // ---- palettes ------------------------------------------------------
    {name: "g8lut", kind: "8", w: W, h: H, lut: colourPalette(),
     why: "a non-grey palette makes an 8-bit image COLOR8: photoInterp 3, ColorMap of 768 shorts"},
    {name: "g8inv", kind: "8", w: W, h: H, lut: invertingPalette(),
     why: "grey but not the default ramp -> COLOR8, and isInvertedLut makes whiteIsZero true, the only thing that moves photoInterp to 0"},
    {name: "g16lut", kind: "16", w: W, h: H, lut: colourPalette(),
     why: "TiffEncoder's GRAY16 arm checks fi.lutSize>0 and adds a ColorMap to a 16-bit file"},
    {name: "g16inv", kind: "16", w: W, h: H, lut: invertingPalette(),
     why: "whiteIsZero on a 16-bit image: photoInterp 0 with bitsPerSample 16, which the 8-bit inverted case cannot show"},
    {name: "g32lut", kind: "32", w: W, h: H, lut: colourPalette(),
     why: "the same arm on GRAY32_FLOAT, which also carries SampleFormat — twelve entries"},
    {name: "c256", kind: "8", w: W, h: H, lut: scramblePalette(), color256: true,
     why: "COLOR_256 is COLOR8 by type rather than by palette, and adds 8bitcolor=true"},

    // ---- display range -------------------------------------------------
    {name: "g8range", kind: "8", w: W, h: H, range: [10, 200],
     why: "enhancedLut: an 8-bit image whose range is not 0..255 gets min=/max= that a plain one does not"},

    // ---- spatial calibration -------------------------------------------
    {name: "micron", kind: "8", w: W, h: H,
     cal: function (c) { c.pixelWidth = 0.25; c.pixelHeight = 0.5; c.setUnit("micron"); },
     why: "XResolution/YResolution/ResolutionUnit, sixteen bytes of scale, and unit=micron; ResolutionUnit 1 for anything but inch or cm"},
    {name: "inch", kind: "8", w: W, h: H,
     cal: function (c) { c.pixelWidth = 0.01; c.pixelHeight = 0.01; c.setUnit("inch"); },
     why: "ResolutionUnit 2"},
    {name: "cmscale", kind: "8", w: W, h: H,
     cal: function (c) { c.pixelWidth = 2.0; c.pixelHeight = 4.0; c.setUnit("cm"); },
     why: "ResolutionUnit 3, and a pixel bigger than 1 so the scale is not a reciprocal of an integer"},
    {name: "bigscale", kind: "8", w: W, h: H,
     cal: function (c) { c.pixelWidth = 1e-7; c.pixelHeight = 5e-7; c.setUnit("nm"); },
     why: "writeScale's clamp: 1/1e-7 * 1e6 overflows int, so scale becomes (int)(Integer.MAX_VALUE/max(xscale,yscale))"},
    {name: "escape", kind: "8", w: W, h: H,
     cal: function (c) { c.pixelWidth = 0.5; c.pixelHeight = 0.5; c.setUnit("\u00b5m\\x"); },
     why: "appendEscapedLine: a non-ASCII unit and a backslash both become \\uXXXX, which is why the description is a Properties document and not a string"},

    // ---- density calibration -------------------------------------------
    {name: "calib8", kind: "8", w: W, h: H,
     cal: function (c) {
         c.setFunction(Calibration.STRAIGHT_LINE,
                       Java.to([3.5, 0.25], "double[]"), "OD", true);
     },
     why: "an 8-bit density calibration: cf=, c0=, c1=, vunit= and zeroclip=true"},
    {name: "g16signed", kind: "16", w: W, h: H,
     cal: function (c) { c.setSigned16BitCalibration(); },
     why: "the signed 16-bit shape every ij1 reader produces: cf=0 with coefficients -32768,1"},
    {name: "g32vunit", kind: "32", w: W, h: H,
     cal: function (c) {
         c.setFunction(Calibration.STRAIGHT_LINE,
                       Java.to([1.0, 2.0], "double[]"), "counts", false);
     },
     why: "bitDepth==32 skips the cf/c0/c1 block and writes vunit alone — the one place getDescriptionString asks the bit depth"},

    // ---- origins, units, the odds and ends -----------------------------
    {name: "origins", kind: "8", w: W, h: H,
     cal: function (c) {
         c.xOrigin = 1.5; c.yOrigin = 2.0; c.zOrigin = -3.25;
         c.setUnit("mm"); c.setYUnit("um"); c.setZUnit("nm");
         c.setTimeUnit("min"); c.frameInterval = 0.125; c.setInvertY(true);
         c.info = "a short note";
     },
     why: "xorigin/yorigin/zorigin, yunit/zunit written only when they differ from unit, tunit, a non-integral finterval, inverty and cal.info"},
    {name: "calinfo", kind: "8", w: W, h: H,
     cal: function (c) { c.info = "has=an equals sign"; },
     why: "cal.info is dropped when it contains '=' — the guard at FileSaver.java:793, which is three tests joined by &&"},

    // ---- the pixel-count edges -----------------------------------------
    {name: "tiny", kind: "8", w: 1, h: 1,
     why: "ImageWriter.getCount's imageSize<4 arm, where the chunk is the whole image"},
    {name: "three", kind: "8", w: 3, h: 1,
     why: "three bytes: still under getCount's floor, and an odd count so a 4-byte rounding would show"},

    // ---- stacks --------------------------------------------------------
    {name: "stack8", kind: "8", w: W, h: H, n: 3,
     why: "images=3 in the description and two more IFDs chained after the pixels"},
    {name: "stack8lbl", kind: "8", w: W, h: H, n: 3,
     labels: ["first", "", "third\u00b5"],
     info: "an Info property\nover two lines",
     props: ["alpha", "one", "beta", "two"],
     why: "three metadata types at once — info, labl and prop — which pins the order the byte counts and the type header are written in; the empty middle label is written as a zero count and not skipped"},
    {name: "stack32", kind: "32", w: W, h: H, n: 3,
     why: "ImageWriter.writeFloatStack, and the specials repeat in every slice"},
    {name: "stackrgb", kind: "rgb", w: W, h: H, n: 3,
     why: "ImageWriter.writeRGBStack — three interleaved planes, one IFD each"},
    {name: "onestacklbl", kind: "8", w: W, h: H, stackOfOne: true, labels: ["only slice"],
     why: "hasImageStack() with nImages==1: FileSaver.java:104-108 copies slice 1's label into a one-element fi.sliceLabels, which the plain single-image path never does"},
    {name: "singlemeta", kind: "8", w: W, h: H,
     info: "single-image Info", props: ["k", "v"],
     why: "info and prop metadata with no labl, on a single image — the byte-count and type-header order with two of the eight types present"},
    {name: "derivedlbl", kind: "8", w: W, h: H, info: "single-image Info",
     touchStack: true,
     why: "the same image after something has called getStack(): the label FileSaver copies at :104-108 is one ij1 derived from the title and the Info property, so whether a labl entry exists depends on what touched the image earlier"},
    {name: "stack16sp", kind: "16", w: W, h: H, n: 3,
     cal: function (c) {
         c.pixelWidth = 0.25; c.pixelHeight = 0.25; c.pixelDepth = 2.5;
         c.setUnit("micron"); c.fps = 8.0; c.frameInterval = 2.0; c.loop = true;
     },
     why: "spacing=, an integral fps= and finterval= through their (int)==double arms, and loop=true"},

    // ---- composites ----------------------------------------------------
    {name: "hyper", kind: "8", w: W, h: H, n: 8, dims: [2, 2, 2],
     composite: 1, lut: channelPalette(0),
     why: "channels=/slices=/frames=/hyperstack=true/mode=composite, and the rang metadata every composite gets. The palette is the STACK's, which is where a reader installs one — so the processor is COLOR8 and no channel LUT was ever assigned, leaving hasCustomLuts false and no luts block"},
    {name: "hyperluts", kind: "8", w: W, h: H, n: 4, dims: [2, 2, 1],
     composite: 1, fileChannelLuts: [channelPalette(0), channelPalette(1)],
     fileRanges: [0, 255, 3, 250],
     why: "the same shape with its channel LUTs and ranges arriving the way a FILE's do — through getOriginalFileInfo (CompositeImage.java:76-80), which is setupLuts' customLuts=true arm at :158-160. So this one writes both rang and luts, and its processor keeps the grey ramp: #52's composite.tif measured exactly that"},
    {name: "rgb48", kind: "16", w: W, h: H, n: 3,
     labels: ["Red", "Green", "Blue"], composite: 1,
     why: "a 3-channel 16-bit composite labelled Red/Green/Blue is RGB48, whose interleaved writer takes its three planes from the stack — and TiffEncoder divides fi.nImages by 3 in its constructor"}
];

// The specimen that was expected to REFUSE, kept in its own group so a gap could never be
// mistaken for a pass. `fi.roi = RoiEncoder.saveAsByteArray(imp.getRoi())`
// (`FileSaver.java:117`) wanted `ij.io.RoiEncoder`, which this repo had only the reading
// half of (`ij1/roi_decoder.py`, #60). Recorded rather than skipped so the gap had bytes,
// a size and a metadata layout the day somebody closed it — and #123 did.
//
// **The gap is closed and the group name is not renamed**, which `tools/tiff_writer_survey.py`
// explains where it matters: these two rows are `tools/roi_encoder_survey.py`'s independent
// witness, looked up by this group name, and they are compared like every other row now.
// (~~"the one specimen PyFiji is expected to REFUSE ... has only the reading half"~~ until
// #153, which found it in the generator while the survey that reads it had said so since
// #123. The `note` column of the committed reference still carries the old sentence twice;
// it is a record of what was measured and is deliberately not retyped — `claim_audit`
// reads no `.tsv` for exactly that reason, and that exclusion is measured, not assumed.)
var GAP_SPECIMENS = [
    {name: "withroi", kind: "8", w: W, h: H, roi: [1, 1, 3, 2],
     why: "a rectangular ROI becomes the roi metadata type, through ij.io.RoiEncoder — refused until #123 built ij1/roi_encoder.py, compared like any other row since"}
];

// ---------------------------------------------------------------------------
// the sweep
// ---------------------------------------------------------------------------

var COLUMNS = ["group", "case", "door", "intel", "kind", "w", "h", "n", "type", "bits",
               "in_md5", "returned", "size", "md5", "fi_type", "fi_n", "fi_off",
               "fi_lut", "fi_wiz", "fi_unit", "fi_pw", "fi_ph", "fi_pd", "fi_cf",
               "fi_coef", "fi_vunit", "fi_finterval", "fi_labels", "fi_ranges",
               "fi_nluts", "fi_props", "fi_roi", "fi_str", "desc", "hex", "note", "why"];

var rows = [];
var counts = {ok: 0, threw: 0};

function step(msg) {
    System.out.println("[" + (rows.length) + "] " + msg);
    System.out.flush();
}

function row(o) {
    var line = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = o[COLUMNS[i]];
        line.push(v === undefined || v === null ? "-" : String(v));
    }
    rows.push(line.join("\t"));
}

// One save. `door` picks which of the two path arms is called, so the dispatch is
// measured rather than assumed: `saveAsTiff(path)` on a stack must delegate, and
// `saveAsTiffStack(path)` on a single image must refuse.
// `fi.sliceLabels` is `ImageStack.getSliceLabels()`, which returns the stack's
// **internal** array — sized by its allocation chunk (25 for a small stack), not by
// its slice count. So the array's length says nothing, and `getMetaDataSize` reads
// only `min(length, nImages)` (`TiffEncoder.java:164`). Record that prefix.
function labelPrefix(fi) {
    if (fi.sliceLabels == null) return "-";
    var n = Math.min(fi.sliceLabels.length, fi.nImages);
    var parts = [];
    for (var i = 0; i < n; i++)
        parts.push(fi.sliceLabels[i] == null ? "<null>" : escapeText(fi.sliceLabels[i]));
    return parts.join("|");
}

function stringPrefix(arr) {
    if (arr == null) return "-";
    var parts = [];
    for (var i = 0; i < arr.length; i++)
        parts.push(arr[i] == null ? "<null>" : escapeText(arr[i]));
    return parts.join("|");
}

function measure(spec, intel, door, note, group) {
    var name = spec.name + "-" + (intel ? "le" : "be") + "-" + door;
    var base = {group: group, "case": spec.name, door: door, intel: intel,
                kind: spec.kind, note: note, why: spec.why};
    var imp;
    try {
        imp = build(spec);
        base.w = imp.getWidth();
        base.h = imp.getHeight();
        base.n = imp.getStackSize();
        base.type = imp.getType();
        base.bits = imp.getBitDepth();
        base.in_md5 = pixelDigest(imp);
    } catch (e) {
        base.returned = "THREW-BUILD";
        base.note = String(e);
        counts.threw++;
        row(base);
        return;
    }
    var path = WORK + "/" + name + ".tif";
    new File(path)["delete"]();
    try {
        PREFS_FIELD.setBoolean(null, intel);
        var saver = new FileSaver(imp);
        var ok = door == "stack" ? saver.saveAsTiffStack(path) : saver.saveAsTiff(path);
        base.returned = ok;
        var fi = FI_FIELD.get(saver);
        base.fi_type = fi.fileType;
        base.fi_n = fi.nImages;
        base.fi_off = fi.offset;
        base.fi_lut = fi.lutSize;
        base.fi_wiz = fi.whiteIsZero;
        base.fi_unit = escapeText(fi.unit);
        base.fi_pw = fi.pixelWidth;
        base.fi_ph = fi.pixelHeight;
        base.fi_pd = fi.pixelDepth;
        base.fi_cf = fi.calibrationFunction;
        base.fi_coef = joinDoubles(fi.coefficients);
        base.fi_vunit = escapeText(fi.valueUnit);
        base.fi_finterval = fi.frameInterval;
        base.fi_labels = labelPrefix(fi);
        base.fi_ranges = joinDoubles(fi.displayRanges);
        base.fi_nluts = fi.channelLuts == null ? "-" : fi.channelLuts.length;
        base.fi_props = stringPrefix(fi.properties);
        base.fi_roi = fi.roi == null ? "-" : fi.roi.length;
        base.fi_str = fi.toString();
        base.desc = escapeText(fi.description);
        var f = new File(path);
        if (f.exists()) {
            var bytes = Files.readAllBytes(Paths.get(path));
            base.size = bytes.length;
            base.md5 = md5(bytes);
            base.hex = hexOf(bytes);
        } else {
            base.size = "-";
            base.md5 = "-";
            base.hex = "-";
        }
        counts.ok++;
    } catch (e2) {
        base.returned = "THREW";
        base.note = String(e2);
        counts.threw++;
    }
    row(base);
    step(name + " -> " + base.returned + " " + base.size + "B " + base.md5);
}

for (var si = 0; si < SPECIMENS.length; si++) {
    var spec = SPECIMENS[si];
    var door = (spec.n && spec.n > 1) ? "stack" : "single";
    for (var bi = 0; bi < 2; bi++)
        measure(spec, bi == 1, door,
                "the arm FileSaver.saveAsTiff(path) would dispatch to", "sweep");
}

step("gap group");
for (var gi = 0; gi < GAP_SPECIMENS.length; gi++)
    for (var gb = 0; gb < 2; gb++)
        measure(GAP_SPECIMENS[gi], gb == 1, "single",
                "PyFiji is expected to refuse this row by name", "gap");

// The dispatch itself, once per direction. `saveAsTiff(path)` opens with
// `if (fi.nImages>1) return saveAsTiffStack(path)` (`:99-100`), so a stack through
// the single-image door must produce the stack file byte for byte; and
// `saveAsTiffStack` opens with `if (fi.nImages==1) {error(...); return false;}`
// (`:182-185`), so a single image through the stack door must write nothing at all.
step("dispatch group");
(function () {
    var stack = null, single = null;
    for (var i = 0; i < SPECIMENS.length; i++) {
        if (SPECIMENS[i].name == "stack8") stack = SPECIMENS[i];
        if (SPECIMENS[i].name == "g8") single = SPECIMENS[i];
    }
    measure(stack, false, "single", "a stack through saveAsTiff(path): :99-100 delegates", "dispatch");
    measure(stack, true, "single", "a stack through saveAsTiff(path): :99-100 delegates", "dispatch");
    measure(single, false, "stack", "a single image through saveAsTiffStack: :182-185 refuses", "dispatch");
    measure(single, true, "stack", "a single image through saveAsTiffStack: :182-185 refuses", "dispatch");
})();

// ---------------------------------------------------------------------------
// write
// ---------------------------------------------------------------------------

function writeLines(path, lines) {
    var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(path),
                                                     "UTF-8"));
    for (var i = 0; i < lines.length; i++) {
        w.write(lines[i]);
        w.write("\n");
        w.flush();
    }
    w.close();
}

writeLines(OUT, [COLUMNS.join("\t")].concat(rows));

// The `env` table is what says this reference has not expired, and two of its rows
// are a measurement rather than a note. `intel.fieldInit` was read at the top of this
// script, before any class that can load `IJ_Prefs.txt`; `intel.afterOpenerLoad` is
// read *after* deliberately resolving `ij.io.Opener`, whose static initialiser runs
// `Menus.getCommands()` -> `IJ.init()` -> `Prefs.load`. The pair is the hazard the
// header describes, taken as a reading in the same JVM.
//
// Ordered last on purpose: nothing above it may load `Opener`, and once it has run the
// sweep's explicit `setBoolean` calls are the only thing standing between the writer
// and this machine's preference.
var beforeSweepValue = PREFS_FIELD.getBoolean(null);
Java.type("ij.io.Opener");
var afterOpener = PREFS_FIELD.getBoolean(null);
var env = [
    ["key", "value"].join("\t"),
    ["ij.version", ImageJ.VERSION].join("\t"),
    ["java.version", System.getProperty("java.version")].join("\t"),
    ["java.vendor", System.getProperty("java.vendor")].join("\t"),
    ["intel.fieldInit", INTEL_FIELD_INIT].join("\t"),
    ["intel.lastSweepValue", beforeSweepValue].join("\t"),
    ["intel.afterOpenerLoad", afterOpener].join("\t"),
    ["prefs.options", Prefs.getInt("prefs.options", -1)].join("\t"),
    ["prefs.optionsBit13", (Prefs.getInt("prefs.options", -1) & (1 << 13)) != 0].join("\t"),
    ["ij.instance", IJ.getInstance() == null ? "null" : "present"].join("\t"),
    ["specimens", SPECIMENS.length].join("\t"),
    ["specimens.gap", GAP_SPECIMENS.length].join("\t"),
    ["rows", rows.length].join("\t"),
    ["rows.ok", counts.ok].join("\t"),
    ["rows.threw", counts.threw].join("\t")
];
writeLines(ENV, env);

System.out.println("wrote " + rows.length + " rows (" + counts.ok + " ok, "
                   + counts.threw + " threw) to " + OUT);
System.out.flush();
Runtime.getRuntime().halt(0);
