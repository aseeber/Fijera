// What ij1 1.54p itself makes of `ImageCalculator`, over 14 pairs and 13 operators.
//
// Run:
//   python tools/image_calculator_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/image_calculator_reference.js
//
// Writes `docs/wayfinder/image-calculator-reference.tsv`, which
// `tests/test_image_calculator.py` reads back and compares cell for cell. Findings in
// `docs/wayfinder/image-calculator.md` (#86).
//
// NO FIJI, FOR THE REASON #85 ESTABLISHED
// --------------------------------------
// `docs/agents/measuring.md`'s rule: `jjs` with `ij-1.54p.jar` on the classpath serves any
// question about ij1 code that does not touch ij1's *session*. `ImageCalculator` passes
// the mechanical test -- the static `run(img1, img2, options)` (`:95-98`) reaches
// `calculate(.., apiCall=true)`, which returns before the recorder block and never calls
// `show()`; `WindowManager` is touched only through `img1.getWindow()`, null for an image
// that was never displayed; and `Interpreter.isBatchMode()` is a static read.
//
// One preference *does* reach the pixels, and it is measured rather than assumed:
// `FloatBlitter.divideByZeroValue` is `Prefs.getDouble(Prefs.DIV_BY_ZERO_VALUE,
// POSITIVE_INFINITY)` (`FloatBlitter.java:15`). Under `jjs` no preferences file is loaded,
// so it holds the default -- and the team's own `IJ_Prefs.txt` has `div-by-zero=Infinity`,
// the same value, so this reference describes the team's install as well as a bare one.
// The value is recorded in a column so that claim is checkable rather than asserted.
//
// WHAT EACH ROW RECORDS, AND WHY `after1_md5` IS THE INTERESTING ONE
// -----------------------------------------------------------------
// Without `create` in the option string, `ImageCalculator` writes the result **into
// img1** and returns null -- except that `calculate:157-158` then hands back `img1`
// itself when img1 has no window and the call was not the deprecated macro entry point.
// So the return value alone cannot distinguish "operated in place" from "did nothing":
// `after1_md5` is img1's own pixels after the call, and `returned` says which object came
// back. A transcription that created a new image every time would match `out_md5`
// everywhere and fail `after1_md5` on 6 of every 13 rows.

var Opener = Java.type("ij.io.Opener");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageCalculator = Java.type("ij.plugin.ImageCalculator");
var FloatBlitter = Java.type("ij.process.FloatBlitter");
var Calibration = Java.type("ij.measure.Calibration");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");

var REPO = System.getProperty("user.dir");
var SYNTH = REPO + "/build/image-calculator-synth";
var OUT = REPO + "/docs/wayfinder/image-calculator-reference.tsv";

// `ImageCalculator.java:21`, in its own order -- the index *is* the operator, and
// `getBlitterMode` (`:290-308`) maps it to a `Blitter` constant that is a different number.
var OPERATORS = ["Add", "Subtract", "Multiply", "Divide", "AND", "OR", "XOR", "Min",
                 "Max", "Average", "Difference", "Copy", "Transparent-zero"];

// The five modifier combinations. `create` and `32-bit` are read by substring
// (`:105-106`), and `32-bit` alone still forces a new window at `:148-149` whenever the
// two inputs are not both already 32-bit -- so "32-bit" without "create" is not the
// in-place case it looks like, and that is why it is swept separately.
var MODIFIERS = ["", "create", "32-bit", "create 32-bit", "stack"];

// Pairs chosen so the four blitters, both conversion paths and both size rules appear.
// `\u007b` names are specimen files; see `image_calculator_survey.py` for what each holds.
var PAIRS = [
    ["a8", "b8"],           // ByteBlitter, both clamps, zeros in img2
    ["a16", "b16"],         // ShortBlitter, and MULTIPLY's int32 overflow
    ["a32", "b32"],         // FloatBlitter, no clamping, divide by zero
    ["a8", "a16"],          // 16-bit source into 8-bit: `convertToByte(true)` **scales**
    ["a16", "a8"],          // and the other direction, which does not
    ["a32", "a8"],          // 8-bit source into float: raw values, no scaling
    ["a8", "a32"],          // float source into 8-bit: scaled by the display range
    ["rgb", "a8"],          // ColorBlitter as the destination
    ["a8", "rgb"],          // an RGB *source* into 8-bit takes only the blue channel
    ["a8", "small8"],       // img2 smaller: the result is min(w) x min(h)
    ["small8", "a8"],       // img1 smaller
    ["stack8", "a8"],       // a stack against a single image
    ["stack8", "stack8"],   // two stacks of equal depth
    ["signed16", "b16"],    // a signed calibration forces floatResult at :146-147
    // Appended by the transcription pass, and **appended rather than inserted** so the
    // 910 rows above come back byte-identical: a reference whose existing rows move is
    // a reference that has been re-baselined. Both are a 16-bit *destination*, which
    // the first fourteen pairs never had against a source of another type -- so
    // `TypeConverter.convertFloatToShort` (:168-189) and `convertToShort`'s RGB arm
    // (:151-152) had no row, and neither did `ShortProcessor.copyBits`'s
    // `temporaryFloat` branch (`ShortProcessor.java:452-457`).
    ["a16", "a32"],         // 32-bit source into 16-bit: convertToShort(false) TRUNCATES
    ["a16", "rgb"],         // and an RGB source goes via the weighted 8-bit mean first
    // Appended by the mutation pass, which is the only thing that could have asked for
    // them -- each closes an arm 16 pairs of digests could not see.
    //
    // `rgb / rgb` is the ONLY pair with a **non-grey RGB source**. `ColorProcessor.copyBits`
    // converts its source with `convertToRGB`, and for any non-RGB source that ends in
    // `new ColorProcessor(byteImage)` through the grey ramp -- so r==g==b, and swapping the
    // red and blue extractions in `ColorBlitter`'s per-sample loop changes nothing. With
    // both sides RGB the three samples are genuinely independent.
    ["rgb", "rgb"],
    // `a8 / stack8` is a **single image against a stack**, which the `stack` modifier reads
    // through `(size1>1||size2>1)` (`:153`) -- the second disjunct, and `stack8 / a8` and
    // `stack8 / stack8` both satisfy the first. So `doStackOperation` with `size1==1` had
    // no row: one destination slice, `StackProcessor` looping once, img2's slice 1.
    ["a8", "stack8"]
];

var COLUMNS = ["img1", "img2", "in1_md5", "in2_md5", "operator", "options", "dbz",
               "outcome", "returned", "title", "bits", "w", "h", "slices",
               "out_md5", "after1_md5", "probes", "note"];

function hex(b) {
    var s = "";
    for (var i = 0; i < b.length; i++) {
        var v = b[i] & 0xff;
        s += (v < 16 ? "0" : "") + java.lang.Integer.toHexString(v);
    }
    return s;
}

function md5OfBytes(bytes) {
    var d = MessageDigest.getInstance("MD5");
    d.update(bytes);
    return hex(d.digest());
}

// The pixel digest, over little-endian C-order bytes. **RGB is digested as packed
// int32**, which is what `ColorProcessor.getPixels()` is, and the Python side packs its
// (h,w,3) array the same way -- stated here because an (h,w,3) byte digest would differ
// and the mismatch would look like an arithmetic error.
function planeDigest(ip) {
    var px = ip.getPixels();
    var n = px.length;
    var buf;
    if (ip instanceof ColorProcessor) {
        buf = ByteBuffer.allocate(n * 4).order(ByteOrder.LITTLE_ENDIAN);
        for (var i = 0; i < n; i++) buf.putInt(px[i]);
    } else if (ip.getBitDepth() == 8) {
        buf = ByteBuffer.allocate(n);
        for (var i = 0; i < n; i++) buf.put(px[i]);
    } else if (ip.getBitDepth() == 16) {
        buf = ByteBuffer.allocate(n * 2).order(ByteOrder.LITTLE_ENDIAN);
        for (var i = 0; i < n; i++) buf.putShort(px[i]);
    } else {
        buf = ByteBuffer.allocate(n * 4).order(ByteOrder.LITTLE_ENDIAN);
        for (var i = 0; i < n; i++) buf.putFloat(px[i]);
    }
    return md5OfBytes(buf.array());
}

// Every slice, so a stack operation cannot pass on slice 1 alone.
function stackDigest(imp) {
    var n = imp.getStackSize();
    if (n == 1) return planeDigest(imp.getProcessor());
    var parts = "";
    for (var s = 1; s <= n; s++) parts += planeDigest(imp.getStack().getProcessor(s));
    return md5OfBytes(new java.lang.String(parts).getBytes("UTF-8"));
}

// Four fixed coordinates, readable by hand, so a failure can be diagnosed without
// re-running anything -- the same reason `convert_reference.js` carries probe pixels.
// (6,0) is where `a16` and `b16` are **both** 65535, so `ShortBlitter`'s MULTIPLY
// overflow -- 4,294,836,225 wrapping negative in an int, then caught by `if (dst<0)
// dst = 0` -- is readable in this column rather than only inside a digest.
var PROBES = [[0, 0], [1, 0], [3, 0], [6, 0], [0, 1]];

function probesOf(imp) {
    var ip = imp.getProcessor();
    var out = [];
    for (var i = 0; i < PROBES.length; i++) {
        var x = PROBES[i][0], y = PROBES[i][1];
        if (x >= ip.getWidth() || y >= ip.getHeight()) { out.push("-"); continue; }
        if (ip instanceof ColorProcessor)
            out.push(x + "," + y + ":" + (ip.get(x, y) & 0xffffff));
        else if (ip.getBitDepth() == 32)
            out.push(x + "," + y + ":" + ip.getPixelValue(x, y));
        else
            out.push(x + "," + y + ":" + ip.get(x, y));
    }
    return out.join(" ");
}

// A fresh pair per row: an in-place operation mutates img1, so a reused instance would
// feed the next row the previous row's answer.
function load(name) {
    var imp = new Opener().openImage(SYNTH + "/" + name + ".tif");
    if (imp == null) throw "no specimen " + name + " -- run --write-synth first";
    if (name == "signed16") {
        var cal = imp.getCalibration();
        cal.setSigned16BitCalibration();
        imp.setCalibration(cal);
    }
    return imp;
}

var rows = [];

for (var pi = 0; pi < PAIRS.length; pi++) {
    var n1 = PAIRS[pi][0], n2 = PAIRS[pi][1];
    var probe1 = load(n1), probe2 = load(n2);
    var in1 = stackDigest(probe1), in2 = stackDigest(probe2);
    print(n1 + " / " + n2 + "  " + probe1.getBitDepth() + "-bit " + probe1.getWidth()
          + "x" + probe1.getHeight() + "x" + probe1.getStackSize() + "  vs  "
          + probe2.getBitDepth() + "-bit " + probe2.getWidth() + "x"
          + probe2.getHeight() + "x" + probe2.getStackSize());

    for (var oi = 0; oi < OPERATORS.length; oi++) {
        for (var mi = 0; mi < MODIFIERS.length; mi++) {
            var options = OPERATORS[oi] + (MODIFIERS[mi] ? " " + MODIFIERS[mi] : "");
            var img1 = load(n1), img2 = load(n2);
            var row = {img1: n1, img2: n2, in1_md5: in1, in2_md5: in2,
                       operator: OPERATORS[oi], options: options,
                       dbz: String(FloatBlitter.divideByZeroValue)};
            var res = null;
            try {
                res = ImageCalculator.run(img1, img2, options);
                row.outcome = "OK";
            } catch (e) {
                row.outcome = "THREW";
                row.note = String(e);
            }
            if (row.outcome == "OK") {
                row.returned = res == null ? "null"
                             : (res === img1 ? "same-as-img1" : "new");
                if (res != null) {
                    row.title = res.getTitle();
                    row.bits = res.getBitDepth();
                    row.w = res.getWidth();
                    row.h = res.getHeight();
                    row.slices = res.getStackSize();
                    row.out_md5 = stackDigest(res);
                    row.probes = probesOf(res);
                }
                row.after1_md5 = stackDigest(img1);
            }
            var line = [];
            for (var c = 0; c < COLUMNS.length; c++) {
                var v = row[COLUMNS[c]];
                line.push(v === undefined || v === null ? "-" : String(v));
            }
            rows.push(line.join("\t"));
        }
    }
}

var tsv = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
tsv.write(COLUMNS.join("\t"));
tsv.write("\n");
for (var i = 0; i < rows.length; i++) {
    tsv.write(rows[i]);
    tsv.write("\n");
}
tsv.close();
print(rows.length + " rows -> " + OUT);
Runtime.getRuntime().halt(0);
