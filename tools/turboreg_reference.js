// What TurboReg actually computes, measured rather than read -- #84.
//
//     python tools/affine_fit_survey.py --measure
//
// is the driver; it builds the classpath and invokes this file. The raw command is
//
//     java -cp "<ij jar>;<TurboReg jar>" jdk.nashorn.tools.Shell tools/turboreg_reference.js
//
// THE INSTRUMENT IS `jjs`, AND THE `-cp` FORM IN measuring.md WILL NOT CARRY TWO JARS.
// `jjs -cp a;b` fails with `Illegal char <:> at index 39` because Nashorn hands the whole
// string to `Paths.get` rather than splitting on `File.pathSeparator`, and repeating `-cp`
// keeps only the last. `java ... jdk.nashorn.tools.Shell` is the same Nashorn with the
// JVM's own classpath parser in front of it, and it is what a measurement needing ij1 AND
// a plugin jar has to use. measuring.md technique 3 gains this.
//
// WHY THIS IS NOT A FIJI LAUNCH
// =============================
// measuring.md's mechanical test -- grep the method's transitive calls, and the static
// initialiser of every class the script names, for `Prefs`, `WindowManager` and `ImageJ`.
// None of `ij.ImagePlus`, `ij.io.FileSaver`, `ij.plugin.ZProjector`,
// `ij.plugin.ImageCalculator`, `ij.process.ImageConverter` or `TurboReg_` loads the
// preferences on RESOLUTION -- `ijPrefs` is 0 after every `Java.type`, which is exactly
// what #89's bisection found. So there is no session to wedge, no window, and
// `Prefs.savePreferences` has no reachable call site: re-running this is free.
//
// IT STILL LOADS `IJ_Prefs.txt`, AND THE SAMPLING SAYS WHICH LINE DID IT
// =====================================================================
// `new ImagePlus(<path>)` -- `ijPrefs` 0 -> 196 and `Prefs.intelByteOrder` true -> FALSE
// across that one statement. #89's correction bisected six class names one at a time and
// cleared `ImagePlus`; that answered *resolving the class*, and the one-argument
// constructor is a different question, because it reaches `ij.io.Opener` at RUN time
// (`ImagePlus.java:154-158`). So the rule wants both halves: a class can be inert to
// resolve and a door on the very next line.
//
// It changes a byte here, which is why it is sampled rather than noted. Every temp TIFF
// below is written by `FileSaver` AFTER that constructor, so they are big-endian; a JVM
// that never opened an image would write them little-endian. Both mask arms sit on the
// same side of the load, so they stay comparable -- and the `fit` group reproducing #79's
// landmarks exactly is what says the byte order did not reach the answer.
//
// WHAT IT MEASURES, AND WHY THE FIRST GROUP IS ITS OWN CONTROL
// ===========================================================
// `fit` reproduces smFRETChannelMapper's stage 1 -- average, split, two temp TIFFs, one
// `-align ... -affine` call -- and dumps the refined landmarks. It is not asserted against
// a rule; it is asserted against `smfret-reference/hel1_mapping.json`, which is the SAME
// plugin's answer taken through Fiji by #79. Agreement there is what says this script's
// reproduction of the option string is faithful, and everything below it inherits that.
//
// `warp` and `mask` are the three ij1 details #84 lists as *not TurboReg's*: what
// `convertToShort(false)` does to TurboReg's float32, and where `createOverlapMask`'s
// "8 bit images do get auto-scaled, why IDK" actually happens.
//
// measuring.md's rules, each load-bearing here:
//   * `Java.type`, never `importClass`.
//   * A HARDCODED output path; UTF-8 `OutputStreamWriter`; flushed after every row, so a
//     throw leaves a partial reference naming the group it died in rather than 0 bytes.
//   * Ambient `ijPrefs` read at the top, after every `Java.type`, and after the sweep.
//   * `Prefs.intelByteOrder` recorded: this script makes ij1 WRITE the TIFFs TurboReg then
//     reads, and #89's finding is that the field initialiser and the loaded value differ.
//   * Doubles dumped as raw IEEE bits as well as decimals -- #93's rule, and the landmarks
//     are the one place in this map where exactness is the question.
//   * Overloads named: `ip["setColor(double)"]` -- #94's rule, and `setColor` here has a
//     `Color` sibling a JS number can also reach.
//   * Never an absolute path in a committed column: the temp directory and the repo root
//     are both redacted, and the TurboReg option strings carry both.

var System = Java.type("java.lang.System");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteOrder = Java.type("java.nio.ByteOrder");
var Files = Java.type("java.nio.file.Files");
var Paths = Java.type("java.nio.file.Paths");
var Double_ = Java.type("java.lang.Double");
var UUID = Java.type("java.util.UUID");

// Absolute and hardcoded: the launcher swallows a `-D` holding a Windows path, and this
// script may be run from any working directory.
var REPO = "F:/PyFiji";
var SPECIMEN = REPO + "/hel1.tif";
var OUT = REPO + "/docs/wayfinder";
var DUMP = REPO + "/build/turboreg-probe";
var COMMITTED_MAPPING = OUT + "/smfret-reference/hel1_mapping.json";

// -- the ambient reading, before anything that could load the preferences ---------------
function prefsSize() {
    try {
        var f = Java.type("ij.Prefs").class.getDeclaredField("ijPrefs");
        f.setAccessible(true);
        var p = f.get(null);
        return p === null ? "null" : String(p.size());
    } catch (e) { return "UNREADABLE"; }
}
var PREFS_AT_TOP = prefsSize();

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var Prefs = Java.type("ij.Prefs");
var FileSaver = Java.type("ij.io.FileSaver");
var ZProjector = Java.type("ij.plugin.ZProjector");
var ImageCalculator = Java.type("ij.plugin.ImageCalculator");
var ImageConverter = Java.type("ij.process.ImageConverter");
var PREFS_AFTER_TYPES = prefsSize();

var TMP = System.getProperty("java.io.tmpdir");

// ---------------------------------------------------------------------------------------
// Output
// ---------------------------------------------------------------------------------------
var rows = null;

function redact(text) {
    var s = String(text).split("\\").join("/");
    var t = String(TMP).split("\\").join("/");
    while (t.length > 1 && t.charAt(t.length - 1) === "/") { t = t.substring(0, t.length - 1); }
    s = s.split(t).join("<tmp>");
    s = s.split(REPO).join("<repo>");
    // A UUID is not a path, but it is per-run noise that would make every re-measurement
    // diff. The scratch file names are the only place one appears.
    s = s.replace(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/g, "<uuid>");
    return s;
}

/**
 * The two ambient values, sampled at a named point.
 *
 * #92's rule: two samples say the file was loaded and NOT BY WHAT, and those need
 * different fixes. `ijPrefs` moves from 0 to 196 during this run, so the sample is taken
 * at every group boundary until one of them names the caller. `intelByteOrder` rides
 * along because #89 makes it a function of whether the file loaded, and this script makes
 * ij1 WRITE the TIFFs TurboReg reads -- so a flip mid-run would make two arms of the mask
 * group incomparable for a reason no other column mentions.
 */
function ambient(where) {
    row("env", "ambient", where + ".ijPrefs", prefsSize());
    row("env", "ambient", where + ".intelByteOrder", Prefs.intelByteOrder);
}

function row(group, subject, key, value) {
    rows.write(redact(group) + "\t" + redact(subject) + "\t" + redact(key) + "\t"
               + redact(value) + "\n");
    rows.flush();                                   // a throw must not cost the whole run
}

// ---------------------------------------------------------------------------------------
// Reading an image the same way whatever its type is
// ---------------------------------------------------------------------------------------

/** The processor's pixels as canonical little-endian bytes, for digesting. */
function pixelBytes(ip) {
    var px = ip.getPixels();
    var bd = ip.getBitDepth();
    if (bd === 8) { return px; }
    var n = px.length;
    var bb = ByteBuffer.allocate(n * (bd === 16 ? 2 : 4)).order(ByteOrder.LITTLE_ENDIAN);
    if (bd === 16) { bb.asShortBuffer().put(px); }
    else if (bd === 32) { bb.asFloatBuffer().put(px); }
    else { bb.asIntBuffer().put(px); }              // 24-bit RGB, packed ints
    return bb.array();
}

function sha256(bytes) {
    var md = MessageDigest.getInstance("SHA-256");
    md.update(bytes);
    var d = md.digest(), s = "";
    for (var i = 0; i < d.length; i++) {
        var h = java.lang.Integer.toHexString(d[i] & 0xff);
        s += (h.length === 1 ? "0" : "") + h;
    }
    return s;
}

function fileDigest(path) {
    return sha256(Files.readAllBytes(Paths.get(path)));
}

/**
 * min, max, mean and the distinct values of one processor.
 *
 * The distinct-value list is what the mask groups turn on: `createOverlapMask`'s whole
 * question is *which integers survive each step*, and a min/max pair cannot say whether
 * the plane holds {0,100,200} or everything between. Capped, and the cap is reported, so
 * a truncated list can never be read as a short one.
 */
function stats(ip) {
    var px = ip.getPixels();
    var bd = ip.getBitDepth();
    var n = px.length;
    var min = Number.POSITIVE_INFINITY, max = Number.NEGATIVE_INFINITY, sum = 0;
    var seen = {}, distinct = 0, CAP = 24, capped = false;
    for (var i = 0; i < n; i++) {
        var v = bd === 8 ? (px[i] & 0xff) : bd === 16 ? (px[i] & 0xffff) : px[i];
        if (v < min) { min = v; }
        if (v > max) { max = v; }
        sum += v;
        if (!capped) {
            var k = String(v);
            if (!seen.hasOwnProperty(k)) {
                seen[k] = 0;
                if (++distinct > CAP) { capped = true; }
            }
            if (!capped) { seen[k] = seen[k] + 1; }
        }
    }
    var values = [];
    if (!capped) {
        var keys = Object.keys(seen).sort(function (a, b) { return Number(a) - Number(b); });
        for (var j = 0; j < keys.length; j++) { values.push(keys[j] + "x" + seen[keys[j]]); }
    }
    return { min: min, max: max, mean: sum / n, n: n,
             distinct: capped ? (">" + CAP) : String(distinct),
             values: capped ? "CAPPED" : values.join(" ") };
}

function describe(group, subject, imp) {
    var ip = imp.getProcessor();
    var st = stats(ip);
    row(group, subject, "width", imp.getWidth());
    row(group, subject, "height", imp.getHeight());
    row(group, subject, "bit_depth", imp.getBitDepth());
    row(group, subject, "n_slices", imp.getStackSize());
    row(group, subject, "sha256", sha256(pixelBytes(ip)));
    row(group, subject, "min", st.min);
    row(group, subject, "max", st.max);
    row(group, subject, "mean", st.mean);
    row(group, subject, "distinct", st.distinct);
    row(group, subject, "values", st.values);
    return st;
}

/** Write a plane's canonical bytes where the Python side can read them. */
function dump(name, ip) {
    new File(DUMP).mkdirs();
    var fos = new FileOutputStream(DUMP + "/" + name);
    try { fos.write(pixelBytes(ip)); } finally { fos.close(); }
}

// ---------------------------------------------------------------------------------------
// TurboReg, through the documented plugin-to-plugin door
// ---------------------------------------------------------------------------------------

// #90's varargs rule, and it bites TWICE on this one line of the published recipe.
// `getMethod(name, null)` is `Class<?>...` and Nashorn passes the `null` through as a
// single argument, so ij1 answers `NoSuchMethodException: TurboReg_.getSourcePoints(null)`
// -- a message that reads as TurboReg having renamed the method. `invoke(obj, null)` is
// `Object...` and has the same shape. Java's own `null` means *no arguments* in both
// positions; Nashorn's does not, so both boxes are built empty and by hand.
var NO_ARGS = Java.to([], "java.lang.Object[]");
var NO_CLASSES = Java.to([], "java.lang.Class[]");

/**
 * Give `IJ.log` somewhere to land, so the Log can be a column -- #91's rule for `jjs`.
 *
 * measuring.md §1: *"The Log is a column of the reference, not a diagnostic"*, and §3's
 * correction is that under `jjs` it lands **nowhere at all** -- `IJ.log` writes to no
 * destination when `logPanel == null && ij == null` (`IJ.java:554-561`) and `IJ.getLog()`
 * additionally requires `ij != null` (`:620`). A bare `ij.text.TextPanel` needs no peer, so
 * one goes into the private static by reflection and `getText()` is read directly.
 *
 * It matters here because TurboReg is a **third party's** plugin: what it reports in passing
 * is not knowable from its source, which this ticket may not read. An empty column is then a
 * measurement — it says the plugin said nothing — where no column at all says only that
 * nobody looked.
 */
var logPanel = null;

function installLogPanel() {
    try {
        var f = IJ.class.getDeclaredField("logPanel");
        f.setAccessible(true);
        logPanel = new (Java.type("ij.text.TextPanel"))();
        f.set(null, logPanel);
    } catch (e) {
        logPanel = null;
        row("env", "-", "logPanel.installed", "UNAVAILABLE " + e);
        return;
    }
    // THE CONTROL, and without it every empty `log` cell below is worthless.
    // measuring.md: *"sample a change with a control, or the reading says nothing."* An
    // instrument that cannot see anything reports exactly what a plugin that says nothing
    // reports, and the two readings are the same characters. So write one line through the
    // real `IJ.log` and check it comes back before believing any silence.
    IJ.log("probe-control");
    var seen = String(logPanel.getText() || "").indexOf("probe-control") >= 0;
    logPanel.clear();
    row("env", "-", "logPanel.installed", seen);
    if (!seen) {
        row("env", "-", "logPanel.warning",
            "IJ.log does not reach the installed panel — every `log` cell below is "
            + "uninstrumented rather than empty");
    }
}

/** Both of ij1's report channels, drained. `getErrorMessage` CLEARS as it reads (`:868`). */
function drain(group, subject) {
    var log = "";
    if (logPanel !== null) {
        log = String(logPanel.getText() || "");
        logPanel.clear();
    }
    row(group, subject, "log", log.split("\n").join(" | ").trim());
    row(group, subject, "error", String(IJ.getErrorMessage() || ""));
}

/**
 * `IJ.runPlugIn("TurboReg_", options)` and one reflected getter.
 *
 * The reflection is not ours: it is what bigwww.epfl.ch/thevenaz/turboreg/ SVI
 * ("Plugin-to-Plugin") tells a caller to write, and it is what smFRETChannelMapper writes.
 * `NO_ARGS` rather than `null` per #90 -- Nashorn spreads a Java array across `Object...`,
 * so an empty box is the only spelling that reliably means *no arguments*.
 */
function turboreg(options) {
    var obj = IJ.runPlugIn("TurboReg_", options);
    if (obj === null) { throw new Error("IJ.runPlugIn returned null for TurboReg_"); }
    return obj;
}

function reflect(obj, name) {
    var m = obj.getClass().getMethod(name, NO_CLASSES);
    return m.invoke(obj, NO_ARGS);
}

/** smFRETChannelMapper.saveTempImageFile, :151-156 -- minus the licence, which is #80's. */
function saveTempImageFile(imp) {
    var path = TMP + "-" + UUID.randomUUID() + "-" + imp.getTitle();
    new FileSaver(imp).saveAsTiff(path);
    return path;
}

// ---------------------------------------------------------------------------------------
// The run
// ---------------------------------------------------------------------------------------

function landmarks(group, subject, pts) {
    // Raw IEEE bits beside the decimal, per #93: these four coordinates are the only
    // numbers in this map whose EXACTNESS is the question, and a printed double under
    // Nashorn is a JavaScript number rather than Java's `Double.toString`.
    for (var i = 0; i < pts.length; i++) {
        for (var j = 0; j < pts[i].length; j++) {
            row(group, subject, "p" + i + (j === 0 ? "x" : "y"), pts[i][j]);
            row(group, subject, "p" + i + (j === 0 ? "x" : "y") + "_bits",
                java.lang.Long.toHexString(Double_.doubleToRawLongBits(pts[i][j])));
        }
    }
}

/** The 12 numbers `loadMappingJSON` builds, :89-94 -- src0 tgt0 src1 tgt1 src2 tgt2. */
function transformString(src, tgt) {
    var parts = [];
    for (var i = 0; i < 3; i++) {
        parts.push(src[i][0], src[i][1], tgt[i][0], tgt[i][1]);
    }
    return parts.join(" ");
}

/** smFRETChannelMapper.transformImagePlus, :161-191, with each step observable. */
function warp(group, subject, imp, ts) {
    var scratch = TMP + "-" + UUID.randomUUID() + "-scratch.tif";
    new FileSaver(imp).saveAsTiff(scratch);
    var options = " -transform"
        + " -file " + scratch
        + " " + imp.getWidth() + " " + imp.getHeight()
        + " -affine " + ts
        + " -hideOutput";
    row(group, subject, "transform_options", options);
    var t0 = System.nanoTime();
    var obj = turboreg(options);
    var out = reflect(obj, "getTransformedImage");
    row(group, subject, "transform_ms", Math.round((System.nanoTime() - t0) / 1e6));
    drain(group, subject);

    // The published description says the output is a STACK -- slice 1 the warped source,
    // slice 2 the warped source mask (nearest-neighbour), float 32-bit. The plugin's
    // `getProcessor()` takes slice 1 and the mask slice is discarded unread.
    row(group, subject, "returned_stack_size", out.getStackSize());
    row(group, subject, "returned_bit_depth", out.getBitDepth());
    var stack = out.getStack();
    for (var s = 1; s <= out.getStackSize(); s++) {
        var sp = stack.getProcessor(s);
        var st = stats(sp);
        row(group, subject, "slice" + s + "_sha256", sha256(pixelBytes(sp)));
        row(group, subject, "slice" + s + "_min", st.min);
        row(group, subject, "slice" + s + "_max", st.max);
        row(group, subject, "slice" + s + "_mean", st.mean);
        row(group, subject, "slice" + s + "_distinct", st.distinct);
    }

    var ip = out.getProcessor();                                  // :183 -- slice 1 only
    var shortFalse = new ImagePlus("transformed image", ip.convertToShort(false));   // :184
    describe(group, subject + "/convertToShort(false)", shortFalse);
    // The counterfactual, because `false` is what #84 calls "ADR 0016's neighbourhood,
    // where a flag decides whether pixels move". One word apart, measured side by side.
    var shortTrue = new ImagePlus("scaled", ip.convertToShort(true));
    describe(group, subject + "/convertToShort(true)", shortTrue);

    return { transformed: out, floatIp: ip, short16: shortFalse };
}

function main() {
    // EVERYTHING THAT CAN FAIL FOR A REASON THAT IS NOT A MEASUREMENT HAPPENS BEFORE THE
    // WRITER IS OPENED. Truncating the committed reference costs nothing when the run then
    // succeeds and costs the whole asset when it does not -- and this script deliberately
    // exits **0** after a throw (a partial reference naming the group it died in beats 0
    // bytes), so a missing specimen would have left a one-line TSV behind a green exit.
    // The specimen is the one input that is absent on most checkouts, so it is the one
    // checked; the digest is taken here and reported below.
    if (!new File(SPECIMEN).exists()) {
        System.out.println("SKIP: " + redact(SPECIMEN) + " is not in this checkout — it is "
            + "the plugin author's own test file, shared under a personal grant and "
            + "deliberately not committed. Nothing written.");
        return;
    }
    var specimenDigest = fileDigest(SPECIMEN);

    new File(OUT).mkdirs();
    new File(DUMP).mkdirs();
    rows = new OutputStreamWriter(
        new FileOutputStream(OUT + "/turboreg-probe.tsv"), "UTF-8");
    rows.write("group\tsubject\tkey\tvalue\n");

    // -- env ----------------------------------------------------------------------------
    row("env", "-", "java.version", System.getProperty("java.version"));
    row("env", "-", "ij.version", IJ.getVersion());
    row("env", "-", "ijPrefs.at_top", PREFS_AT_TOP);
    row("env", "-", "ijPrefs.after_types", PREFS_AFTER_TYPES);
    // #89: this script makes ij1 WRITE the TIFFs TurboReg reads back, and the field
    // initialiser is `true` where a Fiji that loaded the file has `false`.
    row("env", "-", "Prefs.intelByteOrder", Prefs.intelByteOrder);
    row("env", "-", "ImageConverter.getDoScaling", ImageConverter.getDoScaling());
    row("env", "-", "specimen.sha256", specimenDigest);
    installLogPanel();
    ambient("before_fit");

    // -- fit: smFRETChannelMapper stage 1, :213-287 -------------------------------------
    var input = new ImagePlus(SPECIMEN);                                        // :213
    row("fit", "input", "n_slices", input.getStackSize());
    row("fit", "input", "bit_depth", input.getBitDepth());
    row("fit", "input", "width", input.getWidth());
    row("fit", "input", "height", input.getHeight());

    ambient("after_new_ImagePlus");
    var average = ZProjector.run(input, "ave", 1, 30);                          // :73
    ambient("after_ZProjector");
    describe("fit", "average", average);
    dump("average_image.raw", average.getProcessor());

    var hw = average.getWidth() / 2;                                            // :124
    average.setRoi(0, 0, hw, average.getHeight());                              // :127
    var target = average.crop().duplicate();                                    // :128
    average.setRoi(hw, 0, hw, average.getHeight());                             // :131
    var source = average.crop().duplicate();                                    // :132
    target.setTitle("average_image_target");                                    // :239
    source.setTitle("average_image_source");                                    // :250
    describe("fit", "average_target", target);
    describe("fit", "average_source", source);
    dump("average_target.raw", target.getProcessor());
    dump("average_source.raw", source.getProcessor());

    var targetFile = saveTempImageFile(target);                                 // :240
    var sourceFile = saveTempImageFile(source);                                 // :251
    ambient("after_FileSaver");

    var crop = " 0 0 " + (source.getWidth() - 1) + " " + (source.getHeight() - 1);  // :263
    var iw = Math.floor(source.getWidth() / 4);                                 // :264
    var ih = Math.floor(source.getHeight() / 4);                                // :265
    var coords0 = " " + 2 * iw + " " + ih + " " + 2 * iw + " " + ih;            // :266
    var coords1 = " " + iw + " " + 3 * ih + " " + iw + " " + 3 * ih;            // :267
    var coords2 = " " + 3 * iw + " " + 3 * ih + " " + 3 * iw + " " + 3 * ih;    // :268
    row("fit", "landmarks", "iw", iw);
    row("fit", "landmarks", "ih", ih);
    row("fit", "landmarks", "initial", (coords0 + coords1 + coords2).trim());

    var alignOptions = "-align"
        + " -file " + sourceFile + crop
        + " -file " + targetFile + crop
        + " -affine" + coords0 + coords1 + coords2
        + " -hideOutput";                                                       // :271-277
    row("fit", "align", "options", alignOptions);

    // Twice, because a reference that cannot say whether its subject is deterministic
    // cannot tell a port's divergence from a re-run's.
    for (var pass = 1; pass <= 2; pass++) {
        var t0 = System.nanoTime();
        var obj = turboreg(alignOptions);
        var sp = reflect(obj, "getSourcePoints");                               // :283-284
        var tp = reflect(obj, "getTargetPoints");                               // :285-286
        row("fit", "align/pass" + pass, "wall_ms",
            Math.round((System.nanoTime() - t0) / 1e6));
        drain("fit", "align/pass" + pass);
        row("fit", "align/pass" + pass, "source_points_rows", sp.length);
        row("fit", "align/pass" + pass, "source_points_cols", sp[0].length);
        landmarks("fit", "align/pass" + pass + "/source", sp);
        landmarks("fit", "align/pass" + pass + "/target", tp);
    }

    ambient("after_align");

    // -- warp: the affine the COMMITTED reference's JSON spells --------------------------
    //
    // Built from `smfret-reference/hel1_mapping.json` rather than from the fit above, so
    // this group measures the transform the reference itself carries whether or not the
    // fit reproduced it. `loadMappingJSON` reaches the same 12 numbers through Jackson.
    var json = new java.lang.String(Files.readAllBytes(Paths.get(COMMITTED_MAPPING)),
                                    "UTF-8");
    var committed = parseMapping(String(json));
    row("warp", "committed", "source_points", flat(committed.source));
    row("warp", "committed", "target_points", flat(committed.target));
    var ts = transformString(committed.source, committed.target);
    row("warp", "committed", "transform_string", ts);
    row("warp", "committed", "image_width", committed.width);
    row("warp", "committed", "image_height", committed.height);

    var warped = warp("warp", "average_source", source, ts);
    dump("warped_source_f32.raw", warped.floatIp);
    dump("warped_source_mask_f32.raw", warped.transformed.getStack().getProcessor(2));
    dump("warped_source_16.raw", warped.short16.getProcessor());

    // The QC image's blue channel, :325-326 -- `convertToGray8` on the 16-bit warp.
    var gray8 = new ImagePlus("qc blue", warped.short16.getProcessor().duplicate());
    new ImageConverter(gray8).convertToGray8();
    describe("warp", "qc_blue_convertToGray8", gray8);
    dump("qc_blue.raw", gray8.getProcessor());
    // ...and its red channel, :328-329, which is the untransformed target.
    var gray8t = new ImagePlus("qc red", target.getProcessor().duplicate());
    new ImageConverter(gray8t).convertToGray8();
    describe("warp", "qc_red_convertToGray8", gray8t);

    // -- mask: smFRETSpotFinder.createOverlapMask, :140-166 ------------------------------
    //
    // The author's comment blames the float32 round trip and says he does not know why.
    // Run it on both types and watch every step: whichever step moves a value on the
    // 8-bit arm and not on the 16-bit one is the answer.
    ambient("before_mask");
    var mask8 = maskCase("8-bit black", ts, committed);
    ambient("after_first_createImage");
    var mask16 = maskCase("16-bit black", ts, committed);

    // The number that prices the divergence: not two counts, but the pixels on which the
    // two arms DISAGREE. A count difference of 1998 is compatible with 1998 disagreements
    // and with 4000 in both directions, and only one of those is what the arm costs.
    row("mask", "8-bit vs 16-bit", "disagreeing_pixels", disagree(mask8, mask16));

    row("env", "-", "ijPrefs.after_sweep", prefsSize());
    row("env", "-", "DONE", 1);
}

/** One arm of `createOverlapMask`, with `edgeMargin` at its declared default of 5. */
function maskCase(type, ts, committed) {
    var g = "mask";
    var subject = type;
    var edgeMargin = 5;                                    // smFRETSpotFinder's default
    var w = committed.width, h = committed.height;

    var mask = IJ.createImage("overlap_mask", type, w, h, 1);                   // :144
    var ip = mask.getProcessor();                                              // :147
    var hw = Math.floor(mask.getWidth() / 2);                                   // :148
    // #94: `setColor` has a `Color` overload a JS number can also select. Named.
    ip["setColor(double)"](100);                                               // :149
    ip.setLineWidth(0);                                                        // :150
    ip.fillRect(edgeMargin, edgeMargin, hw - 2 * edgeMargin,
                mask.getHeight() - 2 * edgeMargin);                            // :151
    ip.fillRect(hw + edgeMargin, edgeMargin, hw - 2 * edgeMargin,
                mask.getHeight() - 2 * edgeMargin);                            // :152
    describe(g, subject + "/mask", mask);

    // splitImagePlus(mask, true) -- the left half untransformed, the right half warped.
    mask.setRoi(0, 0, hw, mask.getHeight());
    var mt = mask.crop().duplicate();
    mask.setRoi(hw, 0, hw, mask.getHeight());
    var ms = mask.crop().duplicate();
    describe(g, subject + "/split_target", mt);
    describe(g, subject + "/split_source", ms);

    var warped = warp(g, subject + "/warp", ms, ts);
    var msT = warped.short16;

    // :157 -- and this is the line the answer turns out to be about.
    var sum = ImageCalculator.run(mt, msT, "add create");
    row(g, subject + "/add", "target_bit_depth", mt.getBitDepth());
    row(g, subject + "/add", "source_bit_depth", msT.getBitDepth());
    describe(g, subject + "/add", sum);

    var sip = sum.getProcessor();
    sip.threshold(190);                                                        // :161
    describe(g, subject + "/threshold(190)", sum);
    sip.multiply(1.0 / 255.0);                                                 // :162
    describe(g, subject + "/multiply(1/255)", sum);
    dump("overlap_mask_" + sip.getBitDepth() + ".raw", sip);
    return sip;
}

/** Pixels where two final masks differ, whichever way. */
function disagree(a, b) {
    var pa = a.getPixels(), pb = b.getPixels(), n = 0;
    var ma = a.getBitDepth() === 8 ? 0xff : 0xffff, mb = b.getBitDepth() === 8 ? 0xff : 0xffff;
    for (var i = 0; i < pa.length; i++) {
        if ((pa[i] & ma) !== (pb[i] & mb)) { n++; }
    }
    return n;
}

/** The four `[x, y]` pairs and the two sizes out of `_mapping.json`, without Jackson. */
function parseMapping(text) {
    function pts(key) {
        var i = text.indexOf('"' + key + '"');
        if (i < 0) { throw new Error("no " + key + " in the mapping json"); }
        var open = text.indexOf("[", i);
        var depth = 0, end = open;
        for (var k = open; k < text.length; k++) {
            if (text.charAt(k) === "[") { depth++; }
            else if (text.charAt(k) === "]") { depth--; if (depth === 0) { end = k; break; } }
        }
        var body = text.substring(open + 1, end);
        var out = [], m, re = /\[([^\]]*)\]/g;
        while ((m = re.exec(body)) !== null) {
            var nums = m[1].split(",");
            out.push([parseFloat(nums[0]), parseFloat(nums[1])]);
        }
        return out;
    }
    function num(key) {
        var m = new RegExp('"' + key + '"\\s*:\\s*(-?[0-9.eE+]+)').exec(text);
        return parseInt(m[1], 10);
    }
    return { source: pts("source points"), target: pts("target points"),
             width: num("image width"), height: num("image height") };
}

function flat(pts) {
    var out = [];
    for (var i = 0; i < pts.length; i++) { out.push(pts[i][0] + "," + pts[i][1]); }
    return out.join(" ");
}

try {
    main();
} catch (e) {
    // The exception's own toString, never a Nashorn stack trace: it names this file's
    // absolute path, which is a redaction leak arriving in the shape of a diagnostic.
    // The exit stays 0 on purpose -- a partial reference naming the group it died in is
    // worth more than a status nobody reads -- so the `THREW` row is what the driver
    // checks, and `affine_fit_survey.measure()` does.
    if (rows !== null) { row("env", "-", "THREW", String(e)); }
    System.out.println("THREW " + e);
} finally {
    if (rows !== null) { rows.close(); }
}
if (rows === null) {
    // Nothing was opened, so nothing was written and the committed reference is whatever it
    // already was. Say the true thing and exit non-zero, because the alternative reads
    // exactly like a successful re-measurement: an untouched TSV still carries its `DONE`
    // row, so the driver's own completeness check cannot tell this from a real run.
    System.out.println("SKIPPED — " + redact(OUT) + "/turboreg-probe.tsv is unchanged");
    System.exit(2);
}
System.out.println("wrote " + OUT + "/turboreg-probe.tsv");
