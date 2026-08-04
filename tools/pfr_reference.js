// What ij1 1.54p's `PlugInFilterRunner` does with a filter, measured by writing the
// filter.
//
// Run:
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/pfr_reference.js
//
// Writes `docs/wayfinder/pfr-reference.tsv`, `-trace.tsv` and `-env.tsv`, which
// `tools/pfr_survey.py` and `tests/test_plugin_filter_runner.py` read back and compare
// against PyFiji's own `plugin_filter_runner`. Findings in
// `docs/wayfinder/plugin-filter-runner.md` (#106).
//
// THE INSTRUMENT IS A FILTER WRITTEN IN JAVASCRIPT
// ===============================================
// Every earlier reference here measured a *transcribed class* against ij1's answer for
// the same input. That does not work for a runner: what a runner does is decided by the
// twenty capability bits `setup()` returns, and PyFiji has four transcribed filters
// between them returning **five** distinct flag words. Measuring the runner through
// them would leave most of its routing unreached and would confuse two questions — is
// the routing right, and is the filter right.
//
// Nashorn implements a Java interface from an object literal, so
//
//     new PlugInFilter() { setup: function (arg, imp) { return FLAGS; },
//                          run:   function (ip)      { trace.push(...); } }
//
// is a real `ij.plugin.filter.PlugInFilter` that the real `PlugInFilterRunner`
// constructor drives. **The flag word becomes a swept parameter and the filter becomes
// the recorder**, so every branch of the runner is reachable from one specimen set, and
// what is recorded is the runner's own behaviour with nothing of a filter's arithmetic
// mixed into it.
//
// `tools/pfr_survey.py` builds the same filter in Python against PyFiji's runner. The
// synthetic filter is therefore the test double on *both* sides — which is what makes a
// branch no transcribed filter reaches still discriminated cell by cell, rather than
// being inert code that looks like coverage (`CONTEXT.md`'s fifteenth caution).
//
// SIX GROUPS
// ==========
//   flags   the routing sweep: one flag word x one specimen -> what the runner called,
//           in order, and what it left behind. `NO_CHANGES` throughout, so the question
//           is only *whether and how* `run` is reached.
//   write   the same runner with a filter that **writes pixels**, which is the only way
//           to reach the write-back, the mask reset, `imp.changes` and the undo slot.
//           One reproducible line of arithmetic per pixel; see `writeValue`.
//   ext     an `ExtendedPlugInFilter`: the `showDialog` call and its position in the
//           order, the `DONE` early return, and every `setNPasses` argument.
//   refuse  the four refusals and the **exact strings**, read back through
//           `IJ.getErrorMessage()`.
//   maxima  the real `MaximumFinder` through the real runner, under macro options so no
//           dialog is shown: the output image the click produces.
//   dialog  Find Maxima's own dialog, rebuilt the way `showDialog` builds it and packed
//           rather than shown, so its widgets are measured with no window open. The
//           same technique as `tools/file_field_reference.js` (#103).
//
// `Prefs.blackBackground` IS SWEPT AND NOT READ, AND THIS JVM IS WHY
// =================================================================
// `blackBackground` is **false** here and **true** on the team's install. It is loaded
// from bit 4 of `prefs.options` (`Prefs.java:560`) and that bit is in ij1's own
// `defaultOptions` (`:553`) — but `loadOptions` runs only inside `Prefs.load`, and no
// JVM that has not launched ImageJ has called it. So the field holds its *declaration*,
// which is `false`, and a reference that read it here would have recorded the arm the
// team never sees. That is `ij1/prefs.py`'s `INTEL_BYTE_ORDER` hazard exactly, one
// preference over, and it decides an observable a user looks at: whether the maxima mask
// comes back with an inverting LUT. Both values are swept in the `maxima` group and the
// field is restored after each row.
//
// `Prefs.disableUndo` is *not* swept, because it is not a preference: it has no load
// line and no bit at all (`Prefs.java:100`), and the only thing in ij1 that writes it is
// the macro function `setOption("DisableUndo", …)` (`Functions.java:4731`). So `false`
// is what every session starts with and the `||` at `:108` is decided by `NO_UNDO`
// alone. Recorded in `-env.tsv` as the fact it is.
//
//
// `DOES_8C` IS UNREACHABLE, AND FINDING THAT OUT RENAMED A SPECIMEN
// ================================================================
// The type gate has five cases and this reference sweeps all six declarations against all
// five pixel types, so the 6x5 table is complete. **`DOES_8C` passes in none of the thirty
// cells**, and that is a fact about `ImagePlus` rather than a hole in the sweep:
// `imageType` starts at `GRAY8` and `setProcessor`'s `ByteProcessor` arm leaves it there,
// so a `ByteProcessor` carrying a colour LUT — `isColorLut()` true, verified — still
// answers `getType() == GRAY8`. `COLOR_256` is only ever *assigned*, by `ImageConverter`,
// `FileOpener` and `Opener` reading an indexed file.
//
// So the specimen is `lut8` and not `c256`: an 8-bit image with a colour palette, which is
// what it is. It was called `c256` for one run of this reference, and PyFiji reproduced
// `COLOR_256` faithfully enough to disagree with ij1 in **both** directions at once —
// `DOES_8G` passing where ij1 refused and `DOES_8C` refusing where ij1 passed. A cell wrong
// in both directions is the one a spot check cannot see; the sweep found it because it runs
// every row.
//
// NOTHING IS SHOWN AND NOTHING IS WRITTEN
// =======================================
// `Interpreter.batchMode = true`, so `ImagePlus.show()` returns at `:496-503` after
// `setTempCurrentImage(this)` instead of building a window — the technique
// `tools/duplicator_reference.js` established. `IJ.getInstance()` is null, so
// `IJ.error` prints to stdout rather than opening a `MessageDialog` (`IJ.java:816-817`)
// and `IJ.showTime` is a no-op in batch mode (`:964-965`). `IJ_Prefs.txt` is never
// opened: nothing here calls `Prefs.load`, and `-env.tsv` records the two fields that
// proves it by their unloaded values.
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var FloatProcessor = Java.type("ij.process.FloatProcessor");
var ColorProcessor = Java.type("ij.process.ColorProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var WindowManager = Java.type("ij.WindowManager");
var Interpreter = Java.type("ij.macro.Interpreter");
var PlugInFilter = Java.type("ij.plugin.filter.PlugInFilter");
var ExtendedPlugInFilter = Java.type("ij.plugin.filter.ExtendedPlugInFilter");
var PlugInFilterRunner = Java.type("ij.plugin.filter.PlugInFilterRunner");
var MaximumFinder = Java.type("ij.plugin.filter.MaximumFinder");
var GenericDialog = Java.type("ij.gui.GenericDialog");
var Undo = Java.type("ij.Undo");
var Prefs = Java.type("ij.Prefs");
var Macro = Java.type("ij.Macro");
var Roi = Java.type("ij.gui.Roi");
var OvalRoi = Java.type("ij.gui.OvalRoi");
var Line = Java.type("ij.gui.Line");
var LUT = Java.type("ij.process.LUT");
var Font = Java.type("java.awt.Font");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");

// **This line, and then the check at the bottom that it is still true.** The header
// above said batch mode was on for eight groups of measurement before the assignment was
// actually written, and seventeen real `ImageWindow`s opened on the desktop every run:
// `ImagePlus.show()`'s batch arm was never taken, so every output image got a window and
// `WindowManager.imageList` accumulated across rows — which is what made the recorded
// titles run `g8 Maxima-1` .. `g8 Maxima-10` instead of `g8 Maxima` every time.
//
// `-env.tsv` records the field, and recording was not enough: it is read at the *end*,
// so it would have published `false` beside 102 rows measured under the wrong regime and
// been believed. So the invariant is **asserted** where it is established and again
// before the files are written. `CONTEXT.md`'s fifteenth caution wants a control beside
// an inert measurement; this is the other half — a control beside an *active* one.
Interpreter.batchMode = true;
if (!Interpreter.isBatchMode())
    throw "batch mode did not take; every show() would open a window";

// ---------------------------------------------------------------- the two output files
var scalars = [];
var traces = [];
var SCALAR_COLUMNS = ["group", "case", "specimen", "bits", "flags", "roi", "black_bg",
                      "outcome", "calls", "locked", "changes", "undo", "out_md5",
                      "in_md5", "title", "error", "note"];
var TRACE_COLUMNS = ["group", "case", "step", "method", "detail"];

function cell(v) {
    if (v === undefined || v === null) return "-";
    var s = String(v);
    if (s.length === 0) return "<empty>";
    return s.replace(/\t/g, "\\t").replace(/\r?\n/g, "\\n");
}

function row(table, columns, values) {
    var line = [];
    for (var i = 0; i < columns.length; i++) line.push(cell(values[columns[i]]));
    table.push(line.join("\t"));
}

function scalar(values) { row(scalars, SCALAR_COLUMNS, values); }

function traceRows(group, name, steps) {
    for (var i = 0; i < steps.length; i++)
        row(traces, TRACE_COLUMNS, {group: group, case: name, step: i,
                                    method: steps[i][0], detail: steps[i][1]});
}

function md5(bytes) {
    var digest = java.security.MessageDigest.getInstance("MD5").digest(bytes);
    var s = "";
    for (var i = 0; i < digest.length; i++)
        s += java.lang.String.format("%02x", digest[i]);
    return s;
}

// Every plane of an image, in stack order, as one digest. `ip.getPixels()` is typed per
// processor, so the bytes are made the same way for all four rather than per type:
// `getPixelValue` is the one accessor every processor answers in the same units, and for
// RGB it answers the *grey* value, so RGB planes are digested through `get(x, y)`'s
// packed int instead — **masked to 24 bits**, because a `ColorProcessor`'s alpha byte is
// 0 on a processor filled by `set()` and 0xff on one built from an image, and neither is
// a fact about the pixels. Both are written big-endian, which is the only convention the
// Python side has to share.
function planesMd5(imp) {
    var out = new java.io.ByteArrayOutputStream();
    var data = new java.io.DataOutputStream(out);
    var stack = imp.getStack();
    var rgb = imp.getBitDepth() === 24;
    for (var n = 1; n <= imp.getStackSize(); n++) {
        var ip = stack.getProcessor(n);
        for (var y = 0; y < ip.getHeight(); y++)
            for (var x = 0; x < ip.getWidth(); x++) {
                if (rgb) data.writeInt(ip.get(x, y) & 0xffffff);
                else data.writeFloat(ip.getPixelValue(x, y));
            }
    }
    data.flush();
    return md5(out.toByteArray());
}

var undoField = Undo.class.getDeclaredField("whatToUndo");
undoField.setAccessible(true);
function undoType() { return undoField.getInt(null); }

// `Interpreter.imageTable` and `imageActivations` are the two package-private static
// Vectors `ImagePlus.show()`'s batch-mode arm appends to (`:2192-2197`), and
// `WindowManager.getImage(String)` searches them through `getIDList`. So a run that
// leaves them filled makes every later title depend on every earlier row: the first
// version of this reference recorded `g8 Maxima-1` through `g8 Maxima-10`, a sequence
// that says nothing about the row it is on. Cleared before each row that shows an image,
// with **one pair of rows** left to measure the collision deliberately.
var imageTableFields = (function () {
    var names = ["imageTable", "imageActivations"], out = [];
    for (var i = 0; i < names.length; i++) {
        var f = Interpreter.class.getDeclaredField(names[i]);
        f.setAccessible(true);
        out.push(f);
    }
    return out;
})();
function clearBatchImages() {
    for (var i = 0; i < imageTableFields.length; i++) imageTableFields[i].set(null, null);
}

// **`WindowManager.getImageCount()` cannot answer "did a window open".** It is
// `imageList.size() + Interpreter.getBatchModeImageCount()`, plus a `1` for a temp
// current image with neither (`WindowManager.java:133-139`), so under batch mode it
// counts the images that were deliberately *not* given windows. The first version of the
// guard below used it and reported two windows where there were none — a check that fires
// on the wrong thing is worse than no check, because its message names a cause.
// `imageList` is the window list and nothing else, so that is what is read.
var windowListField = (function () {
    var f = WindowManager.class.getDeclaredField("imageList");
    f.setAccessible(true);
    return f;
})();
function openWindows() { return windowListField.get(null).size(); }

// ------------------------------------------------------------------------- specimens
// 12x9, small enough to digest quickly and wide enough that a 3-slice stack, an oval
// roi and a maxima mask all have somewhere to show. Deterministic arithmetic, never a
// file: nothing here needs a specimen anyone can look at, because every assertion is
// against a digest of what the runner did rather than against pixels a reader judges.
var W = 12, H = 9;

function fill(ip, slice) {
    for (var y = 0; y < H; y++)
        for (var x = 0; x < W; x++) {
            var v = (x * 31 + y * 17 + slice * 53) % 241;
            if (ip instanceof FloatProcessor) ip.putPixelValue(x, y, v + 0.25);
            else if (ip instanceof ColorProcessor)
                ip.set(x, y, (v << 16) | ((v * 3 % 256) << 8) | (v * 7 % 256));
            else ip.set(x, y, v * (ip instanceof ShortProcessor ? 137 : 1));
        }
}

// A 256-entry ramp that is not the grey one. It was added to make `getType()` answer
// COLOR_256 and it does not — see the header. What it does give is a `ByteProcessor` whose
// `isColorLut()` is true, which is the nearest thing to an indexed image this reference can
// build without a file, and it proves the gate ignores the LUT.
function colourModel() {
    var bytes = Java.type("byte[]");
    var r = new bytes(256), g = new bytes(256), b = new bytes(256);
    for (var i = 0; i < 256; i++) { r[i] = i; g[i] = 255 - i; b[i] = (i * 5) % 256; }
    return new IndexColorModel(8, 256, r, g, b);
}

function specimen(kind) {
    var imp;
    if (kind === "g8") imp = new ImagePlus("g8", makeProcessor("g8", 1));
    else if (kind === "g16") imp = new ImagePlus("g16", makeProcessor("g16", 1));
    else if (kind === "f32") imp = new ImagePlus("f32", makeProcessor("f32", 1));
    else if (kind === "rgb") imp = new ImagePlus("rgb", makeProcessor("rgb", 1));
    else if (kind === "lut8") {
        var bp = makeProcessor("g8", 1);
        bp.setColorModel(colourModel());
        imp = new ImagePlus("lut8", bp);
    } else if (kind === "st8") {
        var st = new ImageStack(W, H);
        for (var n = 1; n <= 3; n++) st.addSlice("s" + n, makeProcessor("g8", n));
        imp = new ImagePlus("st8", st);
    } else throw "unknown specimen " + kind;
    return imp;
}

function makeProcessor(kind, slice) {
    var ip;
    if (kind === "g16") ip = new ShortProcessor(W, H);
    else if (kind === "f32") ip = new FloatProcessor(W, H);
    else if (kind === "rgb") ip = new ColorProcessor(W, H);
    else ip = new ByteProcessor(W, H);
    fill(ip, slice);
    return ip;
}

var SPECIMEN_BITS = {g8: 8, lut8: 8, g16: 16, f32: 32, rgb: 24, st8: 8};

// -------------------------------------------------------------- the synthetic filter
// What `run(ip)` writes in the `write` group, at every pixel of `ip.getRoi()`. One
// expression, no dependence on the incoming value, so the Python side reproduces it
// without reproducing any processor arithmetic — the point being to measure the
// **runner**, not a filter.
function writeValue(x, y) { return (x * 29 + y * 11 + 200) % 256; }

// `ip.getRoi()` is a Rectangle and is never null: an unset roi is the full image.
function roiText(ip) {
    var r = ip.getRoi();
    return r.x + "," + r.y + "," + r.width + "," + r.height;
}

function maskText(ip) {
    var m = ip.getMask();
    if (m === null) return "null";
    var px = m.getPixels();
    var s = "";
    for (var i = 0; i < px.length; i++) s += (px[i] & 255) ? "1" : "0";
    return m.getWidth() + "x" + m.getHeight() + ":" + s;
}

function snapText(ip) {
    var s = ip.getSnapshotPixels();
    return s === null ? "null" : "len" + java.lang.reflect.Array.getLength(s);
}

// The recorder. `steps` is the call sequence; `writes` asks `run` to change pixels.
function recorder(flags, steps, writes, dialogAnswer) {
    var body = {
        setup: function (arg, imp) {
            steps.push(["setup", "arg=" + arg + " imp="
                        + (imp === null ? "null" : imp.getTitle())]);
            return flags;
        },
        run: function (ip) {
            // `NO_IMAGE_REQUIRED` reaches `run(null)` at `:87`, so the recorder has to
            // survive a null processor. Recorded as its own detail rather than crashed
            // on: that call is the whole of what the flag does.
            if (ip === null) { steps.push(["run", "ip=null"]); return; }
            steps.push(["run", "cls=" + ip.getClass().getSimpleName()
                        + " slice=" + ip.getSliceNumber()
                        + " roi=" + roiText(ip)
                        + " mask=" + maskText(ip)
                        + " snap=" + snapText(ip)]);
            if (!writes) return;
            var r = ip.getRoi();
            for (var y = r.y; y < r.y + r.height; y++)
                for (var x = r.x; x < r.x + r.width; x++)
                    ip.set(x, y, writeValue(x, y));
        }
    };
    if (dialogAnswer === undefined) return new PlugInFilter(body);
    body.showDialog = function (imp, command, pfr) {
        steps.push(["showDialog", "command=" + command + " pfr=" + (pfr !== null)]);
        return dialogAnswer;
    };
    body.setNPasses = function (n) { steps.push(["setNPasses", "n=" + n]); };
    return new ExtendedPlugInFilter(body);
}

// ------------------------------------------------------------------------ one driven row
// `command` is the runner's second argument and reaches nothing but the status line and
// the refusal strings; `arg` is the third and goes straight to `setup`.
function drive(group, name, opts) {
    var imp = opts.imp === undefined ? specimen(opts.specimen) : opts.imp;
    var steps = [];
    if (opts.roi === "oval") imp.setRoi(new OvalRoi(2, 1, 7, 6));
    else if (opts.roi === "rect") imp.setRoi(new Roi(2, 1, 7, 6));
    else if (opts.roi === "line") imp.setRoi(new Line(1, 1, 8, 6));
    var before = planesMd5(imp);
    Undo.reset();
    // `priorUndo` loads the slot before the row runs, which is the only way three of the
    // runner's undo lines discriminate at all: `NO_UNDO_RESET` (`:125-126`) and the
    // `Undo.reset()` at `:120` both *clear* a slot, so a row starting empty records 0
    // either way and freezes nothing. `CONTEXT.md`'s fifteenth caution — an inert
    // measurement that reads like a finding.
    if (opts.priorUndo) Undo.setup(Undo.FILTER, imp);
    IJ.showStatus("");
    var filter = recorder(opts.flags, steps, !!opts.writes, opts.dialogAnswer);
    WindowManager.setTempCurrentImage(opts.noImage ? null : imp);
    var outcome = "OK";
    try {
        new PlugInFilterRunner(filter, opts.command || name, opts.arg || "");
    } catch (e) {
        outcome = "THREW " + e;
    }
    var produced = WindowManager.getCurrentImage();
    WindowManager.setTempCurrentImage(null);
    traceRows(group, name, steps);
    var methods = [];
    for (var i = 0; i < steps.length; i++) methods.push(steps[i][0]);
    scalar({group: group, case: name,
            specimen: opts.specimen || "-", bits: SPECIMEN_BITS[opts.specimen],
            flags: opts.flags, roi: opts.roi || "none",
            black_bg: opts.black_bg, outcome: outcome,
            calls: methods.join(">") || "<empty>",
            locked: imp.isLocked(), changes: imp.changes, undo: undoType(),
            out_md5: planesMd5(imp), in_md5: before,
            title: produced === null ? "null" : produced.getTitle(),
            error: IJ.getErrorMessage(), note: opts.note});
    return imp;
}

// =============================================================== group `flags`
// One flag word per row, `NO_CHANGES` throughout. What varies is whether `run` is
// reached, how many times, and with what roi, mask and snapshot on the processor.
var NO_CHANGES = PlugInFilter.NO_CHANGES;
var DOES_ALL = PlugInFilter.DOES_ALL;

var TYPE_GATE = [
    ["DOES_8G", PlugInFilter.DOES_8G], ["DOES_8C", PlugInFilter.DOES_8C],
    ["DOES_16", PlugInFilter.DOES_16], ["DOES_32", PlugInFilter.DOES_32],
    ["DOES_RGB", PlugInFilter.DOES_RGB], ["DOES_ALL", DOES_ALL]];
var TYPES = ["g8", "lut8", "g16", "f32", "rgb"];

// The gate is a `switch` on `imp.getType()` with one `if` per case (`:387-408`), so the
// truth table is 6x5 and every cell is measured rather than one per branch — ADR 0014's
// "every row, not one per code path", applied to a mechanism instead of a menu.
for (var g = 0; g < TYPE_GATE.length; g++)
    for (var s = 0; s < TYPES.length; s++)
        drive("flags", "gate " + TYPE_GATE[g][0] + " " + TYPES[s],
              {specimen: TYPES[s], flags: TYPE_GATE[g][1] | NO_CHANGES,
               note: "checkImagePlus:387-408"});

// The bits that decide the shape of the call rather than the pixel type.
var ROUTES = [
    ["plain", DOES_ALL | NO_CHANGES, "g8", null],
    ["rect", DOES_ALL | NO_CHANGES, "g8", "rect"],
    ["oval", DOES_ALL | NO_CHANGES, "g8", "oval"],
    ["line", DOES_ALL | NO_CHANGES, "g8", "line"],
    ["masking oval", DOES_ALL | NO_CHANGES | PlugInFilter.SUPPORTS_MASKING, "g8", "oval"],
    ["masking rect", DOES_ALL | NO_CHANGES | PlugInFilter.SUPPORTS_MASKING, "g8", "rect"],
    ["snapshot", DOES_ALL | NO_CHANGES | PlugInFilter.SNAPSHOT, "g8", null],
    ["snapshot roi", DOES_ALL | NO_CHANGES | PlugInFilter.SNAPSHOT, "g8", "rect"],
    ["done", DOES_ALL | NO_CHANGES | PlugInFilter.DONE, "g8", null],
    ["no image required", DOES_ALL | NO_CHANGES | PlugInFilter.NO_IMAGE_REQUIRED, "g8", null],
    ["roi required", DOES_ALL | NO_CHANGES | PlugInFilter.ROI_REQUIRED, "g8", "rect"],
    ["stack required single", DOES_ALL | NO_CHANGES | PlugInFilter.STACK_REQUIRED, "g8", null],
    ["stack required stack", DOES_ALL | NO_CHANGES | PlugInFilter.STACK_REQUIRED, "st8", null],
    ["stack no does_stacks", DOES_ALL | NO_CHANGES, "st8", null],
    // **A single-plane image with `DOES_STACKS` set.** Without it nothing separates
    // `doStack = slices>1 && DOES_STACKS` from `doStack = DOES_STACKS` — every row that
    // sets the flag also has three slices, so the `slices>1` term is never the deciding
    // one and a mutation dropping it survives. Found by the mutation pass, not by reading.
    ["single does_stacks", DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS, "g8", null],
    ["stack does_stacks", DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS, "st8", null],
    ["stack does_stacks roi", DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS, "st8", "rect"],
    ["stack parallel", DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS
                       | PlugInFilter.PARALLELIZE_STACKS, "st8", null],
    ["stack parallel images", DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS
                              | PlugInFilter.PARALLELIZE_STACKS
                              | PlugInFilter.PARALLELIZE_IMAGES, "st8", null],
    ["convert to float", DOES_ALL | NO_CHANGES | PlugInFilter.CONVERT_TO_FLOAT, "g8", null],
    ["convert to float rgb", DOES_ALL | NO_CHANGES | PlugInFilter.CONVERT_TO_FLOAT, "rgb", null],
    // `convertToFloat` is `CONVERT_TO_FLOAT && !(ip instanceof FloatProcessor)` (`:241`),
    // and the second term needs a 32-bit specimen to be the deciding one.
    ["convert to float f32", DOES_ALL | NO_CHANGES | PlugInFilter.CONVERT_TO_FLOAT,
     "f32", null],
    ["final processing", DOES_ALL | NO_CHANGES | PlugInFilter.FINAL_PROCESSING, "g8", null],
    ["no image no required", DOES_ALL | NO_CHANGES, "g8", null]];
for (var i = 0; i < ROUTES.length; i++)
    drive("flags", ROUTES[i][0],
          {specimen: ROUTES[i][2], flags: ROUTES[i][1], roi: ROUTES[i][3]});
drive("flags", "no image at all", {specimen: "g8", flags: DOES_ALL | NO_CHANGES,
                                   noImage: true, note: "IJ.noImage at :382"});

// A locked image. **The lock has to be taken on another thread**, and finding that out
// is a measurement: `ImagePlus.lock()` is re-entrant per thread
// (`ImagePlus.java:197-202`, `lockedCount++`), so a lock taken here and a runner driven
// here both succeed and the row would have recorded the *success* path while reading
// like the refusal. Two rows, so the pair is what says which is which.
var sameThreadLock = specimen("g8");
sameThreadLock.lock();
drive("flags", "locked same thread", {imp: sameThreadLock, specimen: "g8",
                                      flags: DOES_ALL | NO_CHANGES,
                                      note: "lock() is re-entrant per thread, :197-202"});
sameThreadLock.unlock();

var otherThreadLock = specimen("g8");
(function () {
    var holder = new java.lang.Thread(function () { otherThreadLock.lock(); });
    holder.start();
    holder.join();
})();
drive("flags", "locked other thread", {imp: otherThreadLock, specimen: "g8",
                                       flags: DOES_ALL | NO_CHANGES,
                                       note: "imp.lock() fails at :57-58"});
otherThreadLock.unlock();

// =============================================================== group `write`
// The same runner with a filter that writes. `NO_CHANGES` is *absent* from every flag
// word here, which is what puts the snapshot, the undo slot, `imp.changes` and the
// write-back in reach.
var WRITES = [
    ["write plain", DOES_ALL, "g8", null],
    ["write no undo", DOES_ALL | PlugInFilter.NO_UNDO, "g8", null],
    ["write roi", DOES_ALL, "g8", "rect"],
    ["write masking", DOES_ALL | PlugInFilter.SUPPORTS_MASKING, "g8", "oval"],
    ["write masking no snapshot flag", DOES_ALL | PlugInFilter.SUPPORTS_MASKING
                                       | PlugInFilter.NO_UNDO, "g8", "oval"],
    ["write snapshot", DOES_ALL | PlugInFilter.SNAPSHOT, "g8", "rect"],
    ["write keep threshold", DOES_ALL | PlugInFilter.KEEP_THRESHOLD, "g8", null],
    ["write 16", DOES_ALL, "g16", null],
    ["write stack", DOES_ALL | PlugInFilter.DOES_STACKS, "st8", null],
    ["write stack parallel", DOES_ALL | PlugInFilter.DOES_STACKS
                              | PlugInFilter.PARALLELIZE_STACKS, "st8", null]];
for (var i = 0; i < WRITES.length; i++)
    drive("write", WRITES[i][0], {specimen: WRITES[i][2], flags: WRITES[i][1],
                                  roi: WRITES[i][3], writes: true});

// The two stack rows whose whole subject is what happens to a slot that already holds
// something. Run with `priorUndo`, and paired: `NO_UNDO_RESET` is the difference.
drive("write", "write stack clears undo",
      {specimen: "st8", flags: DOES_ALL | PlugInFilter.DOES_STACKS, writes: true,
       priorUndo: true, note: "Undo.reset() at :125-126"});
drive("write", "write stack keeps undo",
      {specimen: "st8", flags: DOES_ALL | PlugInFilter.DOES_STACKS
                               | PlugInFilter.NO_UNDO_RESET, writes: true,
       priorUndo: true, note: "NO_UNDO_RESET skips :126"});

// An undo slot that already holds something, to reach the `Undo.reset()` at `:120` —
// the arm taken when a `NO_CHANGES`-clear filter ran without a snapshot being taken,
// which is `NO_UNDO` with no `SUPPORTS_MASKING` and no `SNAPSHOT` to force one.
//
// Written through `drive` like every other row. The first version built its own `scalar`
// call by hand and got two columns wrong — `in_md5` held the *undo type* and `title` was
// omitted — which is the argument for one row-builder rather than a special case: a
// hand-made row cannot disagree with the reference's own format, it can only be believed.
drive("write", "prior undo slot",
      {specimen: "g8", flags: DOES_ALL | PlugInFilter.NO_UNDO, writes: true,
       priorUndo: true,
       note: "undo held FILTER=" + Undo.FILTER + " before; :115-121"});

// =============================================================== group `ext`
// `showDialog` is called between `setup` and `run` (`:61-63`), and `setNPasses` after
// `prepareProcessor` (`:105-106`). Its return value **replaces** the flags, so a
// `showDialog` returning `DONE` stops the run and a `showDialog` returning a different
// word changes what the rest of the constructor does.
var EXT = [
    ["ext plain", DOES_ALL | NO_CHANGES, DOES_ALL | NO_CHANGES, "g8", null],
    ["ext cancel", DOES_ALL | NO_CHANGES, PlugInFilter.DONE, "g8", null],
    ["ext dialog widens", NO_CHANGES | PlugInFilter.DOES_8G,
     DOES_ALL | NO_CHANGES | PlugInFilter.SNAPSHOT, "g8", null],
    ["ext stack", DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS,
     DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS, "st8", null],
    ["ext convert to float", DOES_ALL | NO_CHANGES | PlugInFilter.CONVERT_TO_FLOAT,
     DOES_ALL | NO_CHANGES | PlugInFilter.CONVERT_TO_FLOAT, "rgb", null],
    ["ext stack convert to float", DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS
      | PlugInFilter.CONVERT_TO_FLOAT,
     DOES_ALL | NO_CHANGES | PlugInFilter.DOES_STACKS | PlugInFilter.CONVERT_TO_FLOAT,
     "rgb", null],
    ["ext no image required", DOES_ALL | NO_CHANGES | PlugInFilter.NO_IMAGE_REQUIRED,
     DOES_ALL | NO_CHANGES | PlugInFilter.NO_IMAGE_REQUIRED, "g8", null],
    // **`setup` returning `DONE` on an *extended* filter**, which is the only input that
    // makes the `DONE` check at `:49` matter: for a plain `PlugInFilter` the second check
    // at `:82` catches it and the first is redundant. Here it decides whether `showDialog`
    // is called at all. Found by the mutation pass — a mutant deleting `:49` survived every
    // row until this one existed.
    ["ext setup done", DOES_ALL | NO_CHANGES | PlugInFilter.DONE,
     DOES_ALL | NO_CHANGES, "g8", null]];
for (var i = 0; i < EXT.length; i++)
    drive("ext", EXT[i][0], {specimen: EXT[i][3], flags: EXT[i][1],
                             dialogAnswer: EXT[i][2], roi: EXT[i][4]});

// =============================================================== group `refuse`
// The four strings, verbatim. `IJ.error` with no `ImageJ` instance prints to stdout and
// stores the message in `IJ.lastErrorMessage`, which `getErrorMessage()` returns — so
// the words are measurable without a dialog. `wrongType` builds its list from the flags
// (`:419-427`), so a filter declaring two types produces a two-line message and the
// **order of the lines is the order of the bits**, not of anything a caller said.
var REFUSALS = [
    ["refuse no image", DOES_ALL | NO_CHANGES, "g8", true, null],
    ["refuse wrong type one", PlugInFilter.DOES_16 | NO_CHANGES, "g8", false, null],
    ["refuse wrong type two", PlugInFilter.DOES_16 | PlugInFilter.DOES_32 | NO_CHANGES,
     "g8", false, null],
    // Four lines and not five: `wrongType` lists the types the filter **accepts**
    // (`:421-425`), and the gate only calls it when the image's own type is not among
    // them — so a five-line message needs a sixth pixel type, which the `switch` at
    // `:387-408` does not have. The longest reachable message is four.
    ["refuse wrong type four", PlugInFilter.DOES_8C | PlugInFilter.DOES_16
      | PlugInFilter.DOES_32 | PlugInFilter.DOES_RGB | NO_CHANGES, "g8", false, null],
    ["refuse roi required", DOES_ALL | NO_CHANGES | PlugInFilter.ROI_REQUIRED, "g8",
     false, null],
    ["refuse stack required", DOES_ALL | NO_CHANGES | PlugInFilter.STACK_REQUIRED, "g8",
     false, null],
    // **Both 8-bit lines in one message**, which needs a 16-bit image: on an 8-bit one
    // `DOES_8G` accepts and there is no message at all. This is the only row that can
    // separate `wrongType`'s bit order from any other order, since a flag word has none.
    ["refuse wrong type both 8 bit", PlugInFilter.DOES_8G | PlugInFilter.DOES_8C
      | NO_CHANGES, "g16", false, null]];
for (var i = 0; i < REFUSALS.length; i++) {
    IJ.error(null, "");                                 // clear lastErrorMessage
    drive("refuse", REFUSALS[i][0], {specimen: REFUSALS[i][2], flags: REFUSALS[i][1],
                                     noImage: REFUSALS[i][3], roi: REFUSALS[i][4],
                                     command: "Cmd"});
}

// =============================================================== group `maxima`
// The real class through the real runner, under macro options so `showDialog` reads the
// options string and shows nothing. `Macro.getOptions` gates on the thread name
// (`Macro.java:89`), so these rows run on a thread called `Run$_106`.
//
// `Prefs.blackBackground` is set explicitly per row and restored, for the reason the
// header gives: the value this JVM holds is not the value the team's install holds.
var MAXIMA = [
    ["maxima single points", "prominence=10 output=[Single Points]", "g8", null, true],
    ["maxima single points white", "prominence=10 output=[Single Points]", "g8", null, false],
    ["maxima in tolerance", "prominence=10 output=[Maxima Within Tolerance]", "g8", null, true],
    ["maxima in tolerance white", "prominence=10 output=[Maxima Within Tolerance]", "g8",
     null, false],
    ["maxima prominence 50", "prominence=50 output=[Single Points]", "g8", null, true],
    ["maxima strict", "prominence=10 strict output=[Single Points]", "g8", null, true],
    ["maxima exclude", "prominence=10 exclude output=[Single Points]", "g8", null, true],
    ["maxima light", "prominence=10 light output=[Single Points]", "g8", null, true],
    ["maxima roi", "prominence=10 output=[Single Points]", "g8", "rect", true],
    ["maxima 16", "prominence=10 output=[Single Points]", "g16", null, true],
    ["maxima 32", "prominence=10 output=[Single Points]", "f32", null, true],
    ["maxima rgb", "prominence=10 output=[Single Points]", "rgb", null, true],
    ["maxima stack", "prominence=10 output=[Single Points]", "st8", null, true],
    ["maxima segmented", "prominence=10 output=[Segmented Particles]", "g8", null, true],
    ["maxima point selection", "prominence=10 output=[Point Selection]", "g8", null, true],
    ["maxima count", "prominence=10 output=Count", "g8", null, true]];

function maximaRow(spec) {
    var name = spec[0], options = spec[1], kind = spec[2], roi = spec[3], black = spec[4];
    var imp = specimen(kind);
    if (roi === "rect") imp.setRoi(new Roi(2, 1, 7, 6));
    var before = planesMd5(imp);
    var wasBlack = Prefs.blackBackground;
    var result = {};
    var thread = new java.lang.Thread(function () {
        Prefs.blackBackground = black;
        clearBatchImages();
        Undo.reset();
        Macro.setOptions(options);
        WindowManager.setTempCurrentImage(imp);
        try {
            new PlugInFilterRunner(new MaximumFinder(), "Find Maxima...", "");
            var produced = WindowManager.getCurrentImage();
            result.outcome = "OK";
            if (produced !== null && produced !== imp) {
                result.title = produced.getTitle();
                result.bits = produced.getBitDepth();
                result.inverted = produced.isInvertedLut();
                result.out_md5 = planesMd5(produced);
                var cal = produced.getCalibration();
                result.cal = cal.pixelWidth + "," + cal.pixelHeight + ","
                             + cal.getUnit() + ",fn=" + cal.getFunction();
            } else {
                result.title = "null";
            }
        } catch (e) {
            result.outcome = "THREW " + e;
        }
        Macro.setOptions(null);
        WindowManager.setTempCurrentImage(null);
        Prefs.blackBackground = wasBlack;
    });
    thread.setName("Run$_106");
    thread.start();
    thread.join();
    scalar({group: "maxima", case: name, specimen: kind, bits: SPECIMEN_BITS[kind],
            roi: roi || "none", black_bg: black, outcome: result.outcome,
            calls: options, locked: imp.isLocked(), changes: imp.changes,
            undo: undoType(),
            out_md5: result.out_md5, in_md5: before,
            title: result.title
                   + (result.bits === undefined ? "" : " " + result.bits + "-bit")
                   + (result.inverted === undefined ? ""
                      : (result.inverted ? " inverted" : " normal")),
            error: IJ.getErrorMessage(),
            note: result.cal === undefined ? "-" : "cal=" + result.cal});
    return imp;
}
for (var i = 0; i < MAXIMA.length; i++) maximaRow(MAXIMA[i]);

// Two clicks on the same image, to reach `WindowManager.getUniqueName` at `:240-241`.
// The batch-mode table is cleared **once**, before the pair, so the second click can see
// what the first produced — which is the whole subject of the row.
(function () {
    var imp = specimen("g8");
    var first, second;
    var thread = new java.lang.Thread(function () {
        Prefs.blackBackground = true;
        clearBatchImages();
        Macro.setOptions("prominence=10 output=[Single Points]");
        WindowManager.setTempCurrentImage(imp);
        new PlugInFilterRunner(new MaximumFinder(), "Find Maxima...", "");
        first = WindowManager.getCurrentImage();
        WindowManager.setTempCurrentImage(imp);
        new PlugInFilterRunner(new MaximumFinder(), "Find Maxima...", "");
        second = WindowManager.getCurrentImage();
        Macro.setOptions(null);
        WindowManager.setTempCurrentImage(null);
    });
    thread.setName("Run$_106");
    thread.start();
    thread.join();
    scalar({group: "maxima", case: "maxima twice", specimen: "g8", bits: 8, roi: "none",
            black_bg: true, outcome: "OK", calls: "twice",
            title: (first === null ? "null" : first.getTitle()) + " | "
                   + (second === null ? "null" : second.getTitle()),
            note: "the second click collides and goes through "
                  + "WindowManager.getUniqueName at :240-241"});
})();

// =============================================================== group `dialog`
// Find Maxima's dialog, built the way `showDialog` (`:120-147`) builds it and **packed
// rather than shown**, so the widget list and the geometry are measured with no window
// open. `IJ.getInstance()` is null so the font is set explicitly, exactly as
// `tools/file_field_reference.js` does.
var FONT = new Font("Dialog", Font.PLAIN, 12);

// `outputTypeNames` is `final static` with **no access modifier** (`:67`), so it is
// package-private and Nashorn cannot read it as a property. Reflection rather than a
// hand-copied literal: the six strings are the dialog's Choice and PyFiji has them in
// `maximum_finder.OUTPUT_TYPE_NAMES`, so this reference has to be able to disagree.
var OUTPUT_TYPE_NAMES = (function () {
    var f = MaximumFinder.class.getDeclaredField("outputTypeNames");
    f.setAccessible(true);
    return f.get(null);
})();

// `:130-133` in ij1's own order, which is the point: `:131` reads `unit` and `:132` then
// **nulls it**, so the digit count is decided by a value that is about to be discarded.
// `Calibration.getValueUnit()` defaults to `"Gray Value"` and `imp.getCalibration()` is
// never null, so `unit != null` at `:131` is **always true** — the Prominence field shows
// two decimals on every image, 8-bit included, and the `digits = 0` arm is unreachable.
//
// The first version of this function took `digits` as a swept parameter and applied `:132`
// nowhere, so it recorded two dialogs ij1 cannot build: a 0-digit field, and a `Gray Value`
// unit label beside it.
function findMaximaDialog(thresholded, valueUnit, floatImage) {
    var gd = new GenericDialog("Find Maxima...");
    gd.setFont(FONT);
    var unit = valueUnit;                                          // :130
    var digits = (floatImage || unit !== null) ? 2 : 0;             // :131
    if (unit !== null && unit.equals("Gray Value")) unit = null;     // :132
    gd.addNumericField("Prominence >", 10, digits, 6, unit);      // :133
    gd.addCheckbox("Strict", false);                              // :134
    gd.addCheckbox("Exclude edge maxima", false);                  // :135
    if (thresholded) gd.addCheckbox("Above lower threshold", false);  // :136-137
    gd.addCheckbox("Light background", false);                     // :138
    gd.addChoice("Output type:", OUTPUT_TYPE_NAMES,
                 OUTPUT_TYPE_NAMES[3]);               // :139
    gd.addPreviewCheckbox(null, "Preview point selection");        // :140
    gd.addMessage("    ");                                        // :141
    gd.addHelp(IJ.URL2 + "/docs/menus/process.html#find-maxima");  // :146
    return gd;
}

function walk(container, prefix, into) {
    var kids = container.getComponents();
    for (var i = 0; i < kids.length; i++) {
        var c = kids[i];
        var kind = c.getClass().getSimpleName();
        var text = "-";
        // `java.awt.Label` answers `getText`, not `getLabel` — the mistake that reads as
        // a missing component rather than as a wrong accessor (#103's own note).
        if (kind === "Label") { text = c.getText(); ADVANCE_WANTED[text] = true; }
        else if (kind === "Button" || kind === "Checkbox") {
            text = c.getLabel();
            ADVANCE_WANTED[text] = true;
        }
        else if (kind === "TextField") text = c.getText() + " cols=" + c.getColumns();
        else if (kind === "Choice") {
            var items = [];
            for (var k = 0; k < c.getItemCount(); k++) {
                items.push(c.getItem(k));
                ADVANCE_WANTED[c.getItem(k)] = true;
            }
            text = items.join("|") + " sel=" + c.getSelectedIndex();
        }
        var b = c.getBounds();
        into.push([prefix + kind,
                   "text=" + text + " bounds=" + b.x + "," + b.y + "," + b.width + ","
                   + b.height
                   + (kind === "Checkbox" ? " state=" + c.getState() : "")]);
        if (kind === "Panel") walk(c, prefix + kind + "/", into);
    }
}

// The advances the survey needs to lay the same dialog out with no toolkit installed.
// `tools/file_field_survey.py` established this: the reference publishes the one number
// `ij1/generic_dialog.py`'s seam asks for — `measure(text) -> px` — so PyFiji's *layout*
// is what the geometry rows compare rather than two font stacks. Every string this dialog
// puts on screen, plus the two the button row adds.
var metrics = (function () {
    var probe = new java.awt.Label("");
    probe.setFont(FONT);
    var frame = new java.awt.Frame();
    frame.add(probe);
    frame.pack();
    return probe.getFontMetrics(FONT);
})();

// Every string the four dialogs put on screen, gathered by the walk rather than typed.
// A hand-written list got `" micron"` wrong twice — `addNumericField`'s unit label carries
// a **leading space** (`GenericDialog.java:461`) — and a measurer with a hole in it fails
// loudly, which is the right failure but a slow way to find fifteen strings.
var ADVANCE_WANTED = {"0": true};

var DIALOGS = [["dialog plain", false, "Gray Value", false],
               ["dialog thresholded", true, "Gray Value", false],
               ["dialog float", false, "Gray Value", true],
               ["dialog unit", false, "micron", false]];
for (var i = 0; i < DIALOGS.length; i++) {
    var d = DIALOGS[i];
    var gd = findMaximaDialog(d[1], d[2], d[3]);
    gd.pack();
    var widgets = [];
    walk(gd, "", widgets);
    traceRows("dialog", d[0], widgets);
    var size = gd.getSize();
    var client = size.width - gd.getInsets().left - gd.getInsets().right;
    scalar({group: "dialog", case: d[0],
            calls: "checkboxes=" + gd.getCheckboxes().size()
                   + " preview=" + (gd.getPreviewCheckbox() === null ? "null"
                                    : gd.getPreviewCheckbox().getLabel())
                   + " previewActive=" + gd.isPreviewActive()
                   + " message=" + (gd.getMessage() === null ? "null"
                                    : gd.getMessage().getText()),
            title: size.width + "x" + size.height,
            note: "client=" + client + " components=" + widgets.length
                  + " digits=" + ((d[3] || d[2] !== null) ? 2 : 0)});
    gd.dispose();
}

for (var text in ADVANCE_WANTED)
    scalar({group: "advance", case: text === "" ? "<empty>" : text,
            calls: metrics.stringWidth(text),
            note: "FontMetrics.stringWidth in Dialog PLAIN 12"});

// ==================================================================== the files
function write(path, columns, rows) {
    var text = columns.join("\t") + "\n" + rows.join("\n") + "\n";
    var f = new java.io.File(path);
    var w = new java.io.PrintWriter(f, "UTF-8");
    w.print(text);
    w.close();
    java.lang.System.out.println(path + ": " + rows.length + " rows");
}

// Nothing may have been shown, and nothing may have been left in the two tables that
// would make one row's title depend on another's. Both are checked rather than recorded.
if (!Interpreter.isBatchMode())
    throw "batch mode was turned off part way through: rows before and after are not "
          + "comparable";
if (openWindows() !== 0)
    throw "an ImageWindow was opened: " + openWindows()
          + " are in WindowManager.imageList, so show() took its non-batch arm somewhere";

write("docs/wayfinder/pfr-reference.tsv", SCALAR_COLUMNS, scalars);
write("docs/wayfinder/pfr-trace.tsv", TRACE_COLUMNS, traces);

var env = [];
function envRow(name, value, note) {
    env.push([name, cell(value), note].join("\t"));
}
envRow("ij.version", IJ.getVersion(), "ij.IJ.getVersion()");
envRow("java.version", java.lang.System.getProperty("java.version"), "the bundled JRE");
envRow("Prefs.blackBackground", Prefs.blackBackground,
       "the DECLARATION (Prefs.java:76). Loaded from options bit 4 at :560, which only "
       + "Prefs.load reaches, and nothing here calls it. The team's install reads TRUE "
       + "because bit 4 is in ij1's own defaultOptions (:553). SWEPT in the maxima group.");
envRow("Prefs.disableUndo", Prefs.disableUndo,
       "Prefs.java:100 — no load line and no bit. The only writer in ij1 is the macro "
       + "function setOption(\"DisableUndo\") (Functions.java:4731), so false is what "
       + "every session starts with and PlugInFilterRunner:108's || is decided by "
       + "NO_UNDO alone.");
envRow("Prefs.getThreads", Prefs.getThreads(),
       "Prefs.java:691 — the processor count on the measuring machine, so a "
       + "PARALLELIZE_STACKS row's thread count is NOT portable. What is asserted is "
       + "that the answer does not depend on it; see the findings.");
envRow("Interpreter.batchMode", Interpreter.batchMode,
       "true throughout, so ImagePlus.show() returns at :496-503 without a window");
envRow("IJ.getInstance", IJ.getInstance(),
       "null, so IJ.error prints to stdout (IJ.java:816-817) and IJ.showTime is a "
       + "no-op in batch mode (:964-965)");
envRow("PlugInFilter.DOES_ALL", DOES_ALL, "the sum of the five type bits");
envRow("MaximumFinder.outputTypeNames", java.util.Arrays.asList(OUTPUT_TYPE_NAMES).toString(),
       "MaximumFinder.java:67-68, the dialog's Choice in its order");
envRow("IJ.URL2", IJ.URL2, "the help URL's stem, addHelp at MaximumFinder.java:146");
write("docs/wayfinder/pfr-env.tsv", ["name", "value", "note"], env);

java.lang.Runtime.getRuntime().halt(0);
