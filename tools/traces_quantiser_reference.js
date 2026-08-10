// The two Java facts `smFRETAnalyzer`'s `.traces` body depends on, measured rather than read.
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/traces_quantiser_reference.js
//
// Writes `docs/wayfinder/traces-quantiser.tsv` and `-env.tsv`, four columns:
// `group`, `subject`, `input`, `output`. The port's
// `plugins/smFRET/tests/test_analyzer.py` reads both back and asserts `analyzer.to_int16`
// and `analyzer.get_value` against every row; `tests/test_smfret_reference.py` asserts the
// file's own shape. Findings in `docs/wayfinder/the-bar.md` §5,
// [#136](https://github.com/aseeber/PyFiji/issues/136).
//
// WHY THESE TWO AND NOT THE WHOLE METHOD
// --------------------------------------
// `measureTimeTraces` (`smFRETAnalyzer.java:131-189`) reaches ij1 through `splitImagePlus`,
// `ImageConverter.convertToGray32` and `blurGaussian` — all three already have their own
// measured reference in this directory. What it also does, and nothing here had measured, is
//
//     timeTraces[2*j][i-1] = norm * cameraGain * (fg.getValue(x, y) - bg.getValue(x, y));
//     ...
//     tracesDos.writeShort((short) Math.round(timeTraces[i][j]));
//
// an **accessor** and a **quantiser**, and both have a boundary a transcription can get
// wrong in a way no other row of this reference would catch. 23 880 of the file's 23 886
// bytes come out of the second one.
//
// THE ACCESSOR RETURNS NaN OFF THE IMAGE, WHERE `getPixel` RETURNS 0
// -----------------------------------------------------------------
// `getValue` is declared once, on `ImageProcessor`, and is **not** overridden by any of the
// four processors — so one arm serves all of them, and off-image it is `Double.NaN` rather
// than `ImageProcessor.getPixel`'s `0`. The plugin uses both accessors, in two different
// classes, on coordinates that come from the same spots file
// (`smFRETSpotFinder.spotFilterSNR` reads `getPixel`, this method reads `getValue`), so a
// port that gave them one bounds rule would be wrong in one of the two places.
//
// On this specimen the divergence reaches **no byte**, and the reason is worth writing down
// rather than discovering twice: the signal and the background planes are the same size, so
// off-image both reads are NaN, `NaN - NaN` is NaN, and `Math.round(NaN)` is **0** — which is
// also what a 0-returning port would produce. The hazard is real, its blast radius here is
// zero, and only the measurement can say which.
//
// THE QUANTISER IS HALF-UP AND THEN 16 BITS WIDE, AND NEITHER HALF IS PYTHON'S
// ---------------------------------------------------------------------------
// `Math.round(double)` returns the closest `long` **with ties going to positive infinity**,
// so `-0.5` is `0` and `-1.5` is `-1` — where Python's `round` is half-to-even and would say
// `0` and `-2`. Java 7 fixed the old `floor(a+0.5)` implementation, so
// `0.49999999999999994` is `0` and not `1`; a port written as `floor(v + 0.5)` reproduces
// the bug Java removed.
//
// The `(short)` cast that follows is a **narrowing** conversion — the low 16 bits, wrapping,
// not a clamp. `32767.5` rounds to 32768 and is written as `-32768`. So a port that clamped
// would disagree with ij1 on any spot bright enough to overflow, silently and in the
// direction that looks more sensible.
//
// The `long` saturation at the top is measured too, for completeness: `+Infinity` rounds to
// `Long.MAX_VALUE` whose low 16 bits are `-1`, and `-Infinity` to `Long.MIN_VALUE` whose low
// 16 bits are `0`. Neither is reachable from `norm * gain * (float - float)`, and the rows
// say so rather than the docstring alone.
//
// NOTHING IS OPENED and no preference is read: every specimen is a processor built here.

var System = Java.type("java.lang.System");
var Math_ = Java.type("java.lang.Math");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var Double_ = Java.type("java.lang.Double");
var Integer_ = Java.type("java.lang.Integer");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var ImageProcessor = Java.type("ij.process.ImageProcessor");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/traces-quantiser.tsv";
var ENV = REPO + "/docs/wayfinder/traces-quantiser-env.tsv";

function step(msg) { System.out.println("[traces-quantiser] " + msg); }

// The JVM's own `long` -> `short`: the low two bytes, sign-extended. Doing it in JavaScript
// with `& 0xFFFF` silently loses the two saturated rows, because Nashorn's bitwise operators
// coerce through `ToInt32` and `Long.MAX_VALUE` does not survive the trip.
function narrowToShort(value) {
    return ByteBuffer.allocate(8).putLong(value).getShort(6);
}

// A `double` spelled so Python's `float()` reads back the same bits. `Double.toString` is
// shortest-round-trip in both languages, which is what makes the join exact rather than
// close — including for `0.49999999999999994`, the row the first group exists for.
function d2s(value) {
    if (Double_.isNaN(value)) return "nan";
    if (value === Number.POSITIVE_INFINITY) return "inf";
    if (value === Number.NEGATIVE_INFINITY) return "-inf";
    return String(Double_.toString(value));
}

var rows = [];
function row(group, subject, input, output) {
    rows.push(group + "\t" + subject + "\t" + input + "\t" + output);
}

// ------------------------------------------------------------------- the quantiser
// Ties either side of zero, the Java 7 boundary, both `(short)` edges, one wrap past
// 16 bits, one value wider than an `int`, and the three non-finite specials.
var VALUES = [
    0.0, 0.4, 0.5, 0.6, 1.5, 2.5, 3.5,
    -0.4, -0.5, -0.6, -1.5, -2.5, -3.5,
    0.49999999999999994, -0.49999999999999994,
    32766.5, 32767.4, 32767.5, 32768.0,
    -32767.5, -32768.4, -32768.5, -32769.0,
    65535.5, 65536.0, 1e10,
    Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY];

for (var i = 0; i < VALUES.length; i++) {
    var v = VALUES[i];
    var rounded = Math_.round(v);
    row("round", "Math.round", d2s(v), String(rounded));
    row("short", "(short)Math.round", d2s(v), String(narrowToShort(rounded)));
}

// -------------------------------------------------------------------- the accessor
// One pixel inside, then each of the four ways out, on all four processor types. `12`
// is exactly representable in every one of them, so the only thing that varies down the
// group is the bounds rule. The `input` cell is `<name>/<x>,<y>`.
var W = 3, H = 2, IN_X = 1, IN_Y = 1;

var bp = new ByteProcessor(W, H);   bp.set(IN_X, IN_Y, 12);
var sp = new ShortProcessor(W, H);  sp.set(IN_X, IN_Y, 12);
var fp = new FloatProcessor(W, H);  fp.setf(IN_X, IN_Y, 12.0);
var cp = new ColorProcessor(W, H);  cp.set(IN_X, IN_Y, 0x000c0c0c);

var PROCESSORS = [["byte", bp], ["short", sp], ["float", fp], ["rgb", cp]];
var COORDS = [["inside", IN_X, IN_Y],
              ["left", -1, IN_Y], ["above", IN_X, -1],
              ["right", W, IN_Y], ["below", IN_X, H]];

for (var p = 0; p < PROCESSORS.length; p++) {
    var name = PROCESSORS[p][0], proc = PROCESSORS[p][1];
    for (var c = 0; c < COORDS.length; c++) {
        var at = COORDS[c][0] + "/" + COORDS[c][1] + "," + COORDS[c][2];
        row("getvalue", name, at, d2s(proc.getValue(COORDS[c][1], COORDS[c][2])));
    }
    // The accessor the author left commented out two lines below the right one, on the same
    // pixel — so the ~10^38 gap is a cell of this file rather than a sentence, and so is the
    // `0` that makes the two bounds rules different.
    row("getpixel", name, "inside/" + IN_X + "," + IN_Y,
        String(Integer_.toString(proc.getPixel(IN_X, IN_Y))));
    row("getpixel", name, "right/" + W + "," + IN_Y,
        String(Integer_.toString(proc.getPixel(W, IN_Y))));
}

// ------------------------------------------------------------------------- write
var w = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
w.write("group\tsubject\tinput\toutput\n");
for (var r = 0; r < rows.length; r++) {
    w.write(rows[r] + "\n");
    w.flush();
}
w.close();

var INT = Java.type("int").class;
var declared = ImageProcessor.class.getDeclaredMethod("getValue", INT, INT);
var overridden = true;
try {
    FloatProcessor.class.getDeclaredMethod("getValue", INT, INT);
} catch (e) {
    overridden = false;                              // NoSuchMethodException — not overridden
}

var env = [];
function envRow(k, v) { env.push(k + "\t" + v); }
envRow("jar", "ij-1.54p.jar");
envRow("java.version", String(System.getProperty("java.version")));
envRow("getValue.declaredBy", String(declared.getDeclaringClass().getName()));
envRow("getValue.returns", String(declared.getReturnType().getName()));
envRow("getValue.overriddenByFloatProcessor", overridden);
envRow("values", VALUES.length);
envRow("processors", PROCESSORS.length);
envRow("coords", COORDS.length);
envRow("rows", rows.length);

var we = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
we.write("key\tvalue\n");
for (var e = 0; e < env.length; e++) {
    we.write(env[e] + "\n");
    we.flush();
}
we.close();

step("wrote " + rows.length + " rows to " + OUT);
step("getValue is declared by " + declared.getDeclaringClass().getName() + ", returns " +
     declared.getReturnType().getName() + ", overridden by FloatProcessor: " + overridden);
