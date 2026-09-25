// What ij1 makes of `Image > Stacks > Tools  > Combine...`, measured by ij1 itself with no
// Fiji running, no file opened and no window shown.
//
// Run:
//   .venv/Scripts/python.exe tools/stack_combiner_survey.py --write-synth
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/stack_combiner_reference.js
//   .venv/Scripts/python.exe tools/stack_combiner_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which is
// the census refusing to guess.
//
// Writes `docs/wayfinder/stack-combiner-reference.tsv` and `-env.tsv`, which
// `tools/stack_combiner_survey.py --compare` diffs PyFiji against cell by cell. Findings in
// `docs/wayfinder/stack-combiner-rows.md`
// ([#387](https://github.com/aseeber/PyFiji/issues/387)).
//
// THE TWO PUBLIC METHODS ARE DRIVEN AND `run` IS NOT, AND THE REASON IS THE DIALOG
// ===============================================================================
// `StackCombiner.showDialog:140-141` opens on `WindowManager.getIDList()` and refuses at
// `wList.length<2`. That list is fed by `WindowManager.addWindow(Window)`, which takes an
// `ImageWindow` -- a real AWT frame with a peer. There is no macro-options door round it the
// way `Projector`'s numeric dialog has one, so a headless JVM cannot put two entries in that
// list and the click itself is not measurable here. `combineHorizontally` and
// `combineVertically` are `public` and are the whole of the pixel work (`:69-137`); `run:49`
// is one ternary over them.
//
// So this reference is the two methods, and `docs/wayfinder/stack-combiner-rows.md` says what
// the seven statements above them are transcribed from -- reading, not measurement, and
// labelled as such.
//
// THE BACKGROUND COLOUR IS A TERM IN THE ANSWER AND ITS DEFAULT HIDES IT
// =====================================================================
// `Toolbar.backgroundColor` is `Prefs.getColor(Prefs.BCOLOR, Color.black)` (`Toolbar.java:103`)
// and no preferences file is loaded here, so the bare JVM's background is **black**. Both
// `combine*` methods fill the unused area with it -- and on a grey ramp black is index 0,
// which is what `ip.createProcessor` already wrote there. So on the default the fill is
// indistinguishable from doing nothing, and the case that matters most (`:86`'s guard) cannot
// be seen at all.
//
// Every pair is therefore swept twice: once on the JVM's own black and once with
// `Toolbar.backgroundColor` planted to white by reflection. The plant is the field and not
// `Toolbar.setBackgroundColor`, because that setter also calls `repaintTool` and
// `ColorPicker.update` (`Toolbar.java:964-968`) and those are two more chances for a headless
// JVM to touch a peer. `background` is a column, so a reader can see which rows the fill
// reaches.
//
// A CASE IS ALLOWED TO RAISE AND ONE PAIR DOES
// ============================================
// `combineHorizontally:80` is `stack1.getProcessor(1)` and it runs **before** the loop and
// before any test of either size, so an empty first stack raises
// `java.lang.IllegalArgumentException` out of a public method that has already been told the
// stack is empty by `getSize()` at `:70`. That is recorded as `outcome=THREW` and counted in
// `cases.threw`, which is a finding; `rows.threw` counts a row this script failed to build and
// is what `--measure` refuses on.
//
// NASHORN, ES5.1 -- no `String.endsWith`, no arrow functions, no `Math.trunc`, and a JS array
// is not a Java one (`Java.to`). `docs/agents/measuring.md` §1 has the list.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var IJ = Java.type("ij.IJ");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
var Color = Java.type("java.awt.Color");
var Toolbar = Java.type("ij.gui.Toolbar");
var StackCombiner = Java.type("ij.plugin.StackCombiner");
var Prefs = Java.type("ij.Prefs");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/stack-combiner-reference.tsv";
var ENV = REPO + "/docs/wayfinder/stack-combiner-env.tsv";

function step(msg) { System.out.println("[combine] " + msg); }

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

// `Toolbar.backgroundColor` (`Toolbar.java:103`), planted rather than set -- see the header.
var BG_FIELD = Toolbar.class.getDeclaredField("backgroundColor");
BG_FIELD.setAccessible(true);
var BG_DEFAULT = Toolbar.getBackgroundColor();

// `StackCombiner.vertical` (`:19`), the one static the class has. `showDialog:163` is its only
// writer and the dialog is not reachable here, so this is read once and never moves.
var VERTICAL_FIELD = StackCombiner.class.getDeclaredField("vertical");
VERTICAL_FIELD.setAccessible(true);

// ---------------------------------------------------------------------------
// The specimens. Both sides build from the rule -- no file is opened, so nothing here
// depends on a TIFF reader agreeing with a TIFF writer.
//
//   name -> [bits, w, h, depth, invertedLut]
var SPECIMENS = {
    a8:   [8,  5, 4, 3, false],
    b8:   [8,  5, 4, 3, false],
    t8:   [8,  5, 2, 3, false],
    one8: [8,  5, 4, 1, false],
    n8:   [8,  3, 4, 3, false],
    d8:   [8,  5, 4, 5, false],
    inv8: [8,  5, 4, 3, true],
    mt8:  [8,  5, 4, 0, false],
    a16:  [16, 5, 4, 3, false],
    t16:  [16, 5, 2, 3, false],
    o16:  [16, 5, 4, 1, false],
    f32:  [32, 5, 4, 3, false],
    t32:  [32, 5, 2, 3, false],
    rgb:  [24, 5, 4, 3, false],
    trgb: [24, 5, 2, 3, false]
};
var SPECIMEN_ORDER = ["a8", "b8", "t8", "one8", "n8", "d8", "inv8", "mt8",
                      "a16", "t16", "o16", "f32", "t32", "rgb", "trgb"];

// One pixel of one slice, `s` one-based. Mirrored character for character by
// `stack_combiner_survey.value_at`, which is the only thing that makes the two sides
// comparable at all.
function valueAt(name, s, x, y) {
    if (name === "a8")   return (s * 7 + x * 3 + y) % 256;
    if (name === "b8")   return (s * 11 + x * 5 + y * 2) % 256;
    if (name === "t8")   return (s * 13 + x * 2 + y * 9) % 256;
    if (name === "one8") return (x * 7 + y * 3) % 256;
    if (name === "n8")   return (s * 3 + x * 17 + y * 4) % 256;
    if (name === "d8")   return (s * 5 + x * 6 + y * 8) % 256;
    if (name === "inv8") return (s * 19 + x * 4 + y * 6) % 256;
    if (name === "a16")  return ((x * 313 + y * 37) % (s * 400 + 100)) + s * 50;
    if (name === "t16")  return ((x * 211 + y * 53) % (s * 300 + 80)) + s * 40;
    if (name === "o16")  return ((x * 97 + y * 23) % 5000) + 700;
    if (name === "f32")  return (s * 2.5) + (x * 0.25) + (y * 1.5);
    if (name === "t32")  return (s * 1.5) - (x * 0.75) + (y * 2.25);
    if (name === "rgb")  return (((s * 40 + x * 9) % 256) * 65536
                                 + ((s * 17 + y * 11) % 256) * 256
                                 + ((s * 5 + x * 3 + y * 7) % 256));
    return (((s * 30 + x * 13) % 256) * 65536                        // trgb
            + ((s * 21 + y * 7) % 256) * 256
            + ((s * 9 + x * 5 + y * 3) % 256));
}

// A descending grey ramp, which is what `ImagePlus.isInvertedLut` tests for
// (`getRed(0)>getRed(255)`) and what makes `getBestIndex(white)` answer **0**.
function invertingLut() {
    var r = new (Java.type("byte[]"))(256);
    for (var i = 0; i < 256; i++) r[i] = (255 - i) << 24 >> 24;
    return new IndexColorModel(8, 256, r, r, r);
}

function processorFor(name, s) {
    var spec = SPECIMENS[name];
    var bits = spec[0], w = spec[1], h = spec[2];
    var n = w * h, i;
    if (bits === 8) {
        var bp = new (Java.type("byte[]"))(n);
        for (i = 0; i < n; i++)
            bp[i] = valueAt(name, s, i % w, (i / w) | 0) << 24 >> 24;
        return new ByteProcessor(w, h, bp, spec[4] ? invertingLut() : null);
    }
    if (bits === 16) {
        var sp = new (Java.type("short[]"))(n);
        for (i = 0; i < n; i++)
            sp[i] = valueAt(name, s, i % w, (i / w) | 0) << 16 >> 16;
        return new ShortProcessor(w, h, sp, null);
    }
    if (bits === 32) {
        var fp = new (Java.type("float[]"))(n);
        for (i = 0; i < n; i++) fp[i] = valueAt(name, s, i % w, (i / w) | 0);
        return new FloatProcessor(w, h, fp, null);
    }
    var ip = new (Java.type("int[]"))(n);
    for (i = 0; i < n; i++)
        ip[i] = 0xff000000 | valueAt(name, s, i % w, (i / w) | 0);
    return new ColorProcessor(w, h, ip);
}

// `new ImageStack(w, h)` and one `addSlice(String, ImageProcessor)` per plane -- the labels
// are real so that the result's **null** labels are a reading rather than an absence.
function buildStack(name) {
    var spec = SPECIMENS[name];
    var stack = new ImageStack(spec[1], spec[2]);
    for (var s = 1; s <= spec[3]; s++)
        stack.addSlice(name + "-" + s, processorFor(name, s));
    return stack;
}

// ---------------------------------------------------------------------------
// The digests and the probes.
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

// Little-endian C-order bytes, RGB as packed int32 -- `image_calculator_reference.js`'s
// arrangement, and the Python side packs the same way.
function planeDigest(ip) {
    var px = ip.getPixels();
    var n = px.length, i, buf;
    if (ip instanceof ColorProcessor) {
        buf = ByteBuffer.allocate(n * 4).order(ByteOrder.LITTLE_ENDIAN);
        for (i = 0; i < n; i++) buf.putInt(px[i]);
    } else if (ip.getBitDepth() === 8) {
        buf = ByteBuffer.allocate(n);
        for (i = 0; i < n; i++) buf.put(px[i]);
    } else if (ip.getBitDepth() === 16) {
        buf = ByteBuffer.allocate(n * 2).order(ByteOrder.LITTLE_ENDIAN);
        for (i = 0; i < n; i++) buf.putShort(px[i]);
    } else {
        buf = ByteBuffer.allocate(n * 4).order(ByteOrder.LITTLE_ENDIAN);
        for (i = 0; i < n; i++) buf.putFloat(px[i]);
    }
    return md5OfBytes(buf.array());
}

function stackDigest(stack) {
    var n = stack.getSize();
    if (n === 0) return "-";
    var parts = "";
    for (var s = 1; s <= n; s++) parts += planeDigest(stack.getProcessor(s));
    return md5OfBytes(new java.lang.String(parts).getBytes("UTF-8"));
}

// The four corners of slice 1 and of the last slice. The last slice is the whole point: when
// the two inputs differ only in **depth**, it is the one nothing was inserted into.
function probesOf(stack) {
    var n = stack.getSize();
    if (n === 0) return "-";
    var w = stack.getWidth(), h = stack.getHeight();
    var slices = n === 1 ? [1] : [1, n];
    var corners = [[0, 0], [w - 1, 0], [0, h - 1], [w - 1, h - 1]];
    var out = [];
    for (var si = 0; si < slices.length; si++) {
        var ip = stack.getProcessor(slices[si]);
        for (var ci = 0; ci < corners.length; ci++) {
            var x = corners[ci][0], y = corners[ci][1];
            var v;
            if (ip instanceof ColorProcessor) v = ip.get(x, y) & 0xffffff;
            else if (ip.getBitDepth() === 32) v = ip.getPixelValue(x, y);
            else v = ip.get(x, y);
            out.push(slices[si] + "," + x + "," + y + "=" + v);
        }
    }
    return out.join(" ");
}

// What `stack3` carries as its colour model. The digest is over the 768 LUT bytes so that a
// palette that merely *looks* grey is told apart from the default one.
function colorModelOf(stack) {
    var cm = stack.getColorModel();
    if (cm === null) return "null";
    if (!(cm instanceof IndexColorModel)) return "direct";
    var icm = cm;
    var size = icm.getMapSize();
    var r = new (Java.type("byte[]"))(size);
    var g = new (Java.type("byte[]"))(size);
    var b = new (Java.type("byte[]"))(size);
    icm.getReds(r); icm.getGreens(g); icm.getBlues(b);
    var buf = ByteBuffer.allocate(size * 3);
    buf.put(r); buf.put(g); buf.put(b);
    var inverted = (r[0] & 0xff) > (r[size - 1] & 0xff);
    return "index:" + size + ":" + (inverted ? "inv" : "asc") + ":" + md5OfBytes(buf.array());
}

function labelsOf(stack) {
    var n = stack.getSize();
    if (n === 0) return "-";
    var out = [];
    for (var s = 1; s <= n; s++) {
        var l = stack.getSliceLabel(s);
        out.push(l === null ? "null" : "" + l);
    }
    return out.join("|");
}

// ---------------------------------------------------------------------------
// The cases. Fourteen pairs, each combined both ways under both backgrounds.
var PAIRS = [
    ["a8", "b8"],       // equal in every dimension -- the control
    ["a8", "t8"],       // h1 != h2: `:86`'s guard fires horizontally and not vertically
    ["a8", "n8"],       // w1 != w2: `:121`'s guard fires vertically and not horizontally
    ["n8", "a8"],       // the same widths the other way round, so the ragged column is
                        // stack1's rather than stack2's -- added by the mutation pass, which
                        // found `:121`'s guard worth only two cells with one pair driving it
    ["inv8", "t8"],     // an inverting LUT **and** a height mismatch, which is the only way
                        // to reach `getBestIndex(white) == 0`: `inv8/a8` below carries the
                        // palette but never fills. Also added by the mutation pass
    ["a8", "one8"],     // d1 != d2 and nothing else: the guard that is not there
    ["one8", "a8"],     // and the shallow stack first, so the empty half is on the right
    ["a8", "d8"],       // d2 > d1 by two, so two slices are half background and half not
    ["a16", "t16"],     // 16-bit: the fill is the display **max**, not 65535
    ["a16", "o16"],     // 16-bit, depth-only mismatch
    ["f32", "t32"],     // 32-bit, and t32's minimum is negative
    ["rgb", "trgb"],    // `setColor` on a ColorProcessor is `color.getRGB()`, no index
    ["inv8", "a8"],     // an inverting LUT on stack1: white's best index is 0
    ["a8", "inv8"],     // and on stack2, where nothing reads it
    ["a8", "a16"],      // mixed bit depth -- refused by `run:24-27`, accepted here
    ["mt8", "a8"]       // an empty first stack: `:80` raises before the loop
];
var SELF = "a8";        // the fifteenth case: one stack object passed as both arguments

var DIRECTIONS = ["horizontal", "vertical"];
var BACKGROUNDS = [["black", BG_DEFAULT], ["white", Color.white]];

var COLUMNS = ["case", "stack1", "stack2", "direction", "background", "in1", "in2",
               "outcome", "w", "h", "slices", "bits", "cm", "dmin", "dmax",
               "md5", "probes", "labels", "after1", "after2", "note"];

var rows = [];
var okCount = 0;
var threwCount = 0;
var caseThrewCount = 0;

function emit(row) {
    var line = [];
    for (var c = 0; c < COLUMNS.length; c++) {
        var v = row[COLUMNS[c]];
        line.push(v === undefined || v === null ? "-" : String(v));
    }
    rows.push(line.join("\t"));
}

function runCase(caseName, n1, n2, direction, bgName, bgColor, selfPair) {
    var row = {"case": caseName, stack1: n1, stack2: n2, direction: direction,
               background: bgName};
    try {
        BG_FIELD.set(null, bgColor);
        var s1 = buildStack(n1);
        var s2 = selfPair ? s1 : buildStack(n2);
        row.in1 = stackDigest(s1);
        row.in2 = selfPair ? row.in1 : stackDigest(s2);
        var combiner = new StackCombiner();
        var out = null;
        try {
            out = direction === "horizontal" ? combiner.combineHorizontally(s1, s2)
                                             : combiner.combineVertically(s1, s2);
            row.outcome = "OK";
        } catch (e) {
            row.outcome = "THREW";
            row.note = String(e);
            caseThrewCount++;
        }
        if (out !== null) {
            row.w = out.getWidth();
            row.h = out.getHeight();
            row.slices = out.getSize();
            row.bits = out.getSize() === 0 ? "-" : out.getBitDepth();
            row.cm = colorModelOf(out);
            var first = out.getSize() === 0 ? null : out.getProcessor(1);
            row.dmin = first === null ? "-" : first.getMin();
            row.dmax = first === null ? "-" : first.getMax();
            row.md5 = stackDigest(out);
            row.probes = probesOf(out);
            row.labels = labelsOf(out);
        }
        // What the call did to the objects it was handed -- both methods delete from the
        // front as they go (`:93`, `:97`), so a caller's stacks come back empty.
        row.after1 = s1.getSize();
        row.after2 = selfPair ? "same-object" : s2.getSize();
        okCount++;
    } catch (e) {
        row.outcome = "ROW-THREW";
        row.note = String(e);
        threwCount++;
    }
    emit(row);
}

for (var bi = 0; bi < BACKGROUNDS.length; bi++) {
    for (var di = 0; di < DIRECTIONS.length; di++) {
        for (var pi = 0; pi < PAIRS.length; pi++) {
            runCase(PAIRS[pi][0] + "/" + PAIRS[pi][1], PAIRS[pi][0], PAIRS[pi][1],
                    DIRECTIONS[di], BACKGROUNDS[bi][0], BACKGROUNDS[bi][1], false);
        }
        runCase("self:" + SELF, SELF, SELF, DIRECTIONS[di],
                BACKGROUNDS[bi][0], BACKGROUNDS[bi][1], true);
    }
}
BG_FIELD.set(null, BG_DEFAULT);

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

function colorText(c) {
    return c.getRed() + "," + c.getGreen() + "," + c.getBlue();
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
envRow("toolbar.background.unloaded", colorText(BG_DEFAULT));
envRow("toolbar.background.restored", colorText(Toolbar.getBackgroundColor()));
envRow("toolbar.foreground.unloaded", colorText(Toolbar.getForegroundColor()));
envRow("vertical.static", "" + VERTICAL_FIELD.get(null));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("pairs", PAIRS.length + 1);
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
