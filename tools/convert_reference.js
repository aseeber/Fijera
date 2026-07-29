// What the team's own Fiji makes of `Image > Type > 8-bit` on the milestone-1 fixture.
//
// Run:
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//        --run tools/convert_reference.js
//
// Writes `build/convert-reference/convert-reference.tsv`, which
// `tests/test_convert.py` reads back and compares element-for-element against
// PyFiji's own conversion. Findings in `docs/wayfinder/eight-bit-conversion.md`
// (#29).
//
// THE WHOLE COMMAND, NOT THE ARITHMETIC
// ------------------------------------
// This drives `IJ.run(imp, "8-bit", "")`, which enters `ij.plugin.Converter`
// through the same door a menu click does -- so the reference covers the lock,
// the ROI delete, the `changes` flag and the post-conversion display range as
// well as the pixels. Transcribing `TypeConverter.convertShortToByte` and
// asserting only its output would leave every one of those unmeasured, and they
// are the part of `Converter` a reimplementation is most likely to skip.
//
// TWO BRANCHES, AND THE FIXTURE ONLY REACHES ONE
// ---------------------------------------------
// `Converter.convert` splits on `imp.getStackSize()>1` (`Converter.java:44-45`).
// The fixture is a **two-slice stack** (#28), so a click on it lands in
// `StackConverter.convertToGray8` and never in `ImageConverter`'s single-image
// body -- and `ImageConverter.convertToGray8` returns at `:27` before its
// `Prefs.useInvertingLut` postlude (`:51-54`), so a stack does not get that
// postlude at all. Cases named `plane*` build a genuine single-image `ImagePlus`
// out of one plane so the other branch has a reference too.
//
// WHY THE RANGE CASES ARE NOT DECORATION
// -------------------------------------
// The scale factor is `256.0/(max-min+1)` over the **display range**
// (`TypeConverter.java:54-55`), so where Brightness/Contrast was left changes the
// exported pixels. Four range setups per branch, each reaching a different line:
//
//   open      whatever `Opener` left -- the path a user actually takes
//   set_int   500..3000, so pixels below `min` exercise the pre-scale clamp
//   set_frac  10.4..200.6, which `ShortProcessor.setMinAndMax` **rounds** to
//             10..201 (`:272-273`) before `TypeConverter` truncates it. A float
//             display range that skipped the round would scale by 256/191.
//   set_nar   0..100, narrow enough that most of the image saturates, which
//             exercises the post-scale clamp to 255
//
// A digest over pixels alone cannot tell a clamp that fires from one that does
// not, so each row also carries probe pixels: `x,y:in->out` at fixed
// coordinates, checkable by hand.
//
// It exits with `Runtime.getRuntime().halt(0)`, which bypasses ij1's `quit()` so
// `~/.imagej/IJ_Prefs.txt` is never rewritten. Back it up anyway before running.

// A STEP LOG AND A WATCHDOG, BECAUSE A HANG HERE IS SILENT
// -------------------------------------------------------
// `IJ.log` writes to Fiji's own Log *window*, which a scripted run never shows
// anyone -- so a script that stalls or throws leaves an empty output directory
// and a 1.2 GB Java process, which is exactly what the first attempt at this did.
// Every step therefore appends to `convert-log.txt` and flushes, and a daemon
// watchdog halts the JVM if the whole run overruns, writing where it had got to.
// Both stay in for the next session: the diagnosis cost a 7-minute timeout and
// the fix is eight lines.

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var Opener = Java.type("ij.io.Opener");
var WindowManager = Java.type("ij.WindowManager");
var MessageDigest = Java.type("java.security.MessageDigest");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var FileWriter = Java.type("java.io.FileWriter");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var System = Java.type("java.lang.System");
var FileInputStream = Java.type("java.io.FileInputStream");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var BufferedReader = Java.type("java.io.BufferedReader");

var REPO = "F:/PyFiji";
var OUT = REPO + "/build/convert-reference";
// ---------------------------------------------------------------- the fixture
// The team's private specimen folder, which no checkout carries and which used to be
// written out here as an absolute path under one teammate's home directory. Two doors,
// in the order `tools/fixture.py` tries them: `PYFIJI_FIXTURE_DIR` in the environment,
// then the first real line of `<repo>/fixture.local`. Inline rather than `load()`ed
// because every generator here is deliberately standalone, and it throws before Fiji
// opens anything -- a run against a null path writes a file that looks full.
//
// Still absolute once resolved, because Fiji runs a script with its own install
// directory as the working directory -- a relative path here lands in `Fiji.app/build`.
var SPECIMEN = "zstack_Y65p498_bottom_fine_1000exposures-20260714T234213Z-1-001/" +
    "zstack_Y65p498_bottom_fine_1000exposures";

function firstLine(path) {
    if (!new File(path).exists()) return null;
    // UTF-8 explicitly: a `FileReader` reads this box's windows-1252.
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(path), "UTF-8"));
    try {
        var line;
        while ((line = br.readLine()) !== null) {
            var s = String(line).replace(/^\s+|\s+$/g, "");
            if (s.length > 0 && s.charAt(0) !== "#") return s;
        }
    } finally {
        br.close();
    }
    return null;
}

function fixtureRoot() {
    var v = System.getenv("PYFIJI_FIXTURE_DIR");
    if (v === null || String(v).length === 0) v = firstLine(REPO + "/fixture.local");
    if (v === null || String(v).length === 0)
        throw "no specimen folder: set PYFIJI_FIXTURE_DIR, or put its path on one " +
              "line in " + REPO + "/fixture.local -- see tools/fixture.py";
    return String(v).replace(/\\/g, "/").replace(/\/+$/, "");
}

var FIXTURE = fixtureRoot() + "/" + SPECIMEN + "/z35250_green_cam0_l12decon.tif";


var WATCHDOG_SEC = 300;

// Deterministic probe coordinates, spread over the frame rather than clustered,
// and including both corners so a transposed read shows up as a mismatch on the
// probes and not only in the digest.
//
// **Every one of these lands on background in plane 1**, whose mean is 3.03 --
// so they pin orientation and nothing else. The arithmetic probes below are the
// ones that exercise the formula, and both columns are kept because they answer
// different questions.
var PROBES = [[0, 0], [1, 0], [0, 1], [511, 511], [1023, 1023],
              [2047, 2047], [2047, 0], [0, 2047], [1024, 512], [512, 1024],
              [100, 1900], [1900, 100]];

// Arithmetic probes: the first sampled pixel whose value falls in each decade
// band, so each row carries a hand-checkable `in->out` at a genuinely different
// magnitude. Found by a **strided** scan (a prime stride over the flat index,
// ~4160 samples of 4.2M) rather than a full one -- an interpreted per-pixel loop
// in Nashorn is the same trap `tools/slice_reference.js` documents, and a digest
// already covers every pixel. These make the digest legible; they do not
// replace it.
var BANDS = [1, 10, 100, 1000, 5000];
var STRIDE = 1009;

function valueProbes(ip) {
    var w = ip.getWidth(), h = ip.getHeight(), n = w * h;
    var hits = [], found = {};
    for (var i = 0; i < n; i += STRIDE) {
        var x = i % w, y = Math.floor(i / w);
        var v = ip.getPixel(x, y);
        for (var b = 0; b < BANDS.length; b++) {
            if (found[b]) continue;
            var lo = BANDS[b];
            var hi = (b + 1 < BANDS.length) ? BANDS[b + 1] : 65536;
            if (v >= lo && v < hi) {
                found[b] = true;
                hits.push([x, y, v]);
            }
        }
    }
    return hits;
}

new File(OUT).mkdirs();
var LOG = OUT + "/convert-log.txt";
var lastStep = "start";

function step(s) {
    lastStep = s;
    var w = new FileWriter(LOG, true);
    w.write(s + "\n");
    w.close();
}

// Nothing here is worth a hung desktop. The watchdog is a daemon so it cannot
// itself keep the JVM alive, and it halts rather than interrupting because the
// thing most likely to stall is a modal AWT dialog no interrupt would reach.
var dog = new Thread(function () {
    Thread.sleep(WATCHDOG_SEC * 1000);
    step("WATCHDOG fired, last step was: " + lastStep);
    Runtime.getRuntime().halt(3);
});
dog.setDaemon(true);
dog.start();
step("=== run begins, watchdog " + WATCHDOG_SEC + "s ===");

function hex(bytes) {
    var s = "";
    for (var i = 0; i < bytes.length; i++) {
        var b = bytes[i] & 0xff;
        s += (b < 16 ? "0" : "") + b.toString(16);
    }
    return s;
}

// Digest a plane the way `tools/slice_reference.js` does: little-endian,
// row-major, no padding, so an MD5 here is directly comparable to numpy's
// `tobytes()` on `<u2` or `|u1`. See that file's header on why no `&0xffff`
// mask is needed for the 16-bit case.
function planeMd5(ip) {
    var px = ip.getPixels();
    var bytes;
    if (ip.getBitDepth() === 8) {
        bytes = px;                       // byte[], already the bytes
    } else if (ip.getBitDepth() === 16) {
        var n = ip.getWidth() * ip.getHeight();
        var bb = ByteBuffer.allocate(n * 2).order(ByteOrder.LITTLE_ENDIAN);
        bb.asShortBuffer().put(px);
        bytes = bb.array();
    } else {
        throw new Error("unexpected bit depth " + ip.getBitDepth());
    }
    return hex(MessageDigest.getInstance("MD5").digest(bytes));
}

function mean(ip) {
    var st = ip.getStatistics();
    return IJ.d2s(st.mean, 6);
}

// -------------------------------------------------------------------------
// The cases
// -------------------------------------------------------------------------
// `source` is how the input ImagePlus is built; `setup` is what happens to the
// display range before the command runs. Nothing is reused between cases -- each
// re-opens the file -- because `Converter` mutates the ImagePlus in place and a
// carried-over range would silently make the next case measure something else.

var CASES = [
    ["stack_open",      "stack",  null],
    ["stack_reset",     "stack",  "reset"],
    ["stack_set_int",   "stack",  [500, 3000]],
    ["stack_set_frac",  "stack",  [10.4, 200.6]],
    ["stack_set_nar",   "stack",  [0, 100]],
    ["plane1_open",     "plane1", null],
    ["plane1_reset",    "plane1", "reset"],
    ["plane1_set_int",  "plane1", [500, 3000]],
    ["plane1_set_nar",  "plane1", [0, 100]],
    ["plane2_open",     "plane2", null],
    ["plane2_reset",    "plane2", "reset"],
    ["plane2_set_frac", "plane2", [10.4, 200.6]]
];

// The discriminating specimens `tools/convert_survey.py --write-synth` leaves
// here, each opened through the same `Opener` path as the fixture. They exist
// because the fixture cannot distinguish `FileOpener`'s two display-range rules --
// slice 1's extent versus the whole stack's -- since plane 1 holds both the global
// min and the global max. That tool's docstring has the full argument. Absent, this
// section is skipped and the fixture rows still stand on their own.
var SYNTH = "F:/PyFiji/build/convert-synth";

function synthCases() {
    var dir = new File(SYNTH);
    if (!dir.isDirectory()) return [];
    var names = dir.list(), out = [];
    if (names === null) return out;
    names = java.util.Arrays.asList(names).toArray();
    java.util.Arrays.sort(names);
    for (var i = 0; i < names.length; i++) {
        var n = String(names[i]);
        if (n.length > 4 && n.substring(n.length - 4) === ".tif") {
            // `synth_p2max.tif` -> case `synth_p2max_open`, which is what
            // `convert_survey.py`'s `load_case_planes` splits back apart. The
            // path rides in a fourth field rather than in `source`, so the
            // committed TSV carries no absolute path from this machine.
            out.push([n.substring(0, n.length - 4) + "_open", "stack", null,
                      SYNTH + "/" + n]);
        }
    }
    return out;
}

function build(source, path) {
    if (path) return new Opener().openImage(path);   // a synth specimen
    var full = new Opener().openImage(FIXTURE);
    if (source === "stack") return full;
    // A genuine single-image ImagePlus, so `Converter` takes the other branch.
    //
    // Note what `getProcessor(n)` does NOT do: hand back an unscaled plane.
    // `ImageStack.getProcessor` copies the *stack's* min and max onto the
    // processor it builds, so an extracted plane arrives carrying the range the
    // whole stack was showing -- plane 1's 0..10870 -- and not its own. That is
    // why there is a `*_reset` case for each plane: `resetDisplayRange()` is what
    // makes plane 2 autoscale to its own 0..992, and without it the `plane2_open`
    // row measures inheritance rather than autoscale.
    var n = (source === "plane1") ? 1 : 2;
    return new ImagePlus(full.getTitle() + "#" + n,
                         full.getStack().getProcessor(n));
}

var rows = [];
rows.push(["case", "source", "stack_in", "plane", "scale_min", "scale_max",
           "in_md5", "in_min", "in_max", "out_md5", "out_mean",
           "bitdepth_after", "type_after", "stack_after", "changes_after",
           "dispmin_after", "dispmax_after", "probes", "vprobes"].join("\t"));

var ALL_CASES = CASES.concat(synthCases());
step("cases: " + CASES.length + " fixture + " +
     (ALL_CASES.length - CASES.length) + " synthetic");

try {
    for (var ci = 0; ci < ALL_CASES.length; ci++) {
        var name = ALL_CASES[ci][0], source = ALL_CASES[ci][1],
            setup = ALL_CASES[ci][2], path = ALL_CASES[ci][3];
        step(name + ": build " + source + (path ? " from " + path : ""));
        var imp = build(source, path);
        var nIn = imp.getStackSize();

        step(name + ": range setup, stackSize=" + nIn);
        if (setup === "reset") {
            imp.resetDisplayRange();
        } else if (setup !== null) {
            // `imp.setDisplayRange(min, max)` and not `IJ.setMinAndMax(imp, ...)`:
            // Nashorn cannot choose between the latter's
            // `(ImagePlus, double, double)` and `(double, double, int)` given two
            // integral arguments and throws `NoSuchMethodException`. Both reach
            // the same `ip.setMinAndMax` for a non-composite 16-bit image, and
            // this one has a single two-argument overload.
            imp.setDisplayRange(setup[0], setup[1]);
        }

        // The numbers `TypeConverter` will actually scale by, read the same way
        // it reads them (`TypeConverter.java:54`) -- and read *before* the
        // command, because converting replaces the processor.
        var ipIn = imp.getProcessor();
        var scaleMin = ipIn.getMin(), scaleMax = ipIn.getMax();
        step(name + ": scale range " + scaleMin + ".." + scaleMax);

        // Input digests, statistics and probe values, per plane, before anything
        // is converted -- the command replaces the processor, so none of this can
        // be recovered afterwards.
        var inMd5 = [], probeIn = [], vprobeIn = [], inMin = [], inMax = [];
        for (var p = 1; p <= nIn; p++) {
            var sp = imp.getStack().getProcessor(p);
            inMd5.push(planeMd5(sp));
            var st = sp.getStatistics();
            inMin.push(st.min);
            inMax.push(st.max);
            var vals = [];
            for (var k = 0; k < PROBES.length; k++)
                vals.push(sp.getPixel(PROBES[k][0], PROBES[k][1]));
            probeIn.push(vals);
            vprobeIn.push(valueProbes(sp));
        }
        step(name + ": input digested");

        IJ.run(imp, "8-bit", "");
        step(name + ": converted, bitDepth=" + imp.getBitDepth());

        for (var p2 = 1; p2 <= imp.getStackSize(); p2++) {
            var op = imp.getStack().getProcessor(p2);
            var probes = [];
            for (var k2 = 0; k2 < PROBES.length; k2++) {
                probes.push(PROBES[k2][0] + "," + PROBES[k2][1] + ":" +
                            probeIn[p2 - 1][k2] + "->" +
                            op.getPixel(PROBES[k2][0], PROBES[k2][1]));
            }
            var vp = vprobeIn[p2 - 1], vprobes = [];
            for (var k3 = 0; k3 < vp.length; k3++) {
                vprobes.push(vp[k3][0] + "," + vp[k3][1] + ":" + vp[k3][2] +
                             "->" + op.getPixel(vp[k3][0], vp[k3][1]));
            }
            rows.push([name, source, nIn, p2,
                       IJ.d2s(scaleMin, 4), IJ.d2s(scaleMax, 4),
                       inMd5[p2 - 1], inMin[p2 - 1], inMax[p2 - 1],
                       planeMd5(op), mean(op),
                       imp.getBitDepth(), imp.getType(), imp.getStackSize(),
                       imp.changes,
                       IJ.d2s(op.getMin(), 4), IJ.d2s(op.getMax(), 4),
                       probes.join(";"), vprobes.join(";")].join("\t"));
        }
        imp.close();
        WindowManager.setTempCurrentImage(null);
        step(name + ": DONE (" + (rows.length - 1) + " rows so far)");
    }

    // An explicit UTF-8 writer, because `java.lang.String(x)` without `new` is
    // not a Nashorn conversion -- it throws, and it threw *after* all ten cases
    // had run, which is the most expensive place to put a typo.
    var w = new OutputStreamWriter(
        new FileOutputStream(OUT + "/convert-reference.tsv"), "UTF-8");
    w.write(rows.join("\n") + "\n");
    w.close();
    step("wrote " + (rows.length - 1) + " data rows");
} catch (e) {
    var sw = new StringWriter();
    sw.write(String(e) + "\n");
    if (e.printStackTrace) e.printStackTrace(new PrintWriter(sw));
    else if (e.stack) sw.write(e.stack);
    step("THREW at step [" + lastStep + "]\n" + sw.toString());
    Runtime.getRuntime().halt(2);
}
Runtime.getRuntime().halt(0);
