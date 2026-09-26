// ij1 1.54p reference for ij.plugin.StackPlotter, the class behind
// `Image > Stacks > Tools  > Plot XY Profile`, under jjs, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/stack_plotter_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/stack_plotter_reference.js
//   .venv/Scripts/python.exe tools/stack_plotter_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only
// behind the flag because `tools/fiji_locks.py` reads this header to decide which lock the
// instrument needs -- a script whose header names no command line reads as UNMARKED, which
// is the census refusing to guess. `--measure` is the door an unattended session uses.
// **Neither lock**: no Fiji is launched, no window is shown and nothing touches the pointer.
//
// Writes docs/wayfinder/stack-plotter-reference.tsv and stack-plotter-env.tsv, which
// tests/test_stack_plotter.py reads back. Findings in
// docs/wayfinder/stack-plotter-rows.md ([#389](https://github.com/aseeber/PyFiji/issues/389)).
//
// THE WHOLE ROW DRIVES HERE AND THE PORT STOPS ELEVEN STATEMENTS IN
// =================================================================
// `StackPlotter.run` is 93 lines with no dialog in it, so unlike every dialog row this
// tree has measured there is nothing here that has to be avoided: the oracle drives
// `run("")` end to end and reads the output image back. What it costs is one static --
// `Interpreter.setBatchMode(true)`, reflected because the method is package-private
// (`Interpreter.java:2182`) -- which sends `ImagePlus.show()` down its `:496-503` arm into
// the batch image table instead of building a `StackWindow`. `windows.open` at the foot of
// the env table is the assertion that it worked.
//
// PyFiji stops at `:65`'s `new ProfilePlot(imp)`, which `command_survey.MECHANISM_NAMES`
// has declared since [#290](https://github.com/aseeber/PyFiji/issues/290). So the `run` and
// `ylimits` groups below are the reference for whoever pays that mechanism, and are gated
// in `--compare`; `statics`, `dims`, `extent`, `guard` and `walk` are the row above it and
// are graded.
//
// THE TWO ERROR ARMS SHOW NO DIALOG HERE AND THAT IS NOT A CONTRIVANCE
// ===================================================================
// `IJ.error(title, msg)` ends in `showMessage(title2, msg)` (`IJ.java:850`), and
// `showMessage`'s `ij!=null` test at `:805` is what decides between a modal `MessageDialog`
// and `System.out.println(msg)` at `:817`. With no ImageJ instance the second arm is the
// only one reachable, so the guard cases below print one line each and open nothing. The
// observable this reference records is not the dialog: it is `IJ.getErrorMessage()`
// (`IJ.java:868-872`, which clears as it reads) and `Macro.abort`, the package-private
// static `:843`'s `abortMacro` sets through `Macro.abort()` because this row passes a title.
//
// WHAT COULD NOT BE READ BACK
// ===========================
// **`length` and `plotFrames` are locals of `run` and no reflection reaches a local.** The
// `extent` group restates `:29-50` here rather than reading it off the class, which is the
// one group whose Java is retyped instead of driven -- and it is why `ij1/stack_plotter.py`
// gives the same five statements a name (`plot_extent`) instead of leaving them inside
// `run`: a local nothing can name is a local nothing can grade. The restatement is checked
// against the drive by the `run` group beside it, whose output stack size is `length` and
// whose slice contents are `plotFrames`' consequence.
//
// **The window is not measured, because there is not one.** `output.show()` under batch
// mode never builds a `PlotWindow`, so the 1576,153,722,487 geometry
// `docs/wayfinder/command-effects.tsv:203` recorded for this row is a running Fiji's and
// stays that row's; what is here is the image inside it.
//
// Nashorn is ES5.1: no arrow functions, no `String.endsWith`, no `let`. `"" + aJavaDouble`
// prints `16` for `16.0`, so every number goes through `d2s`. `docs/agents/measuring.md` §1.

var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var Roi = Java.type("ij.gui.Roi");
var ProfilePlot = Java.type("ij.gui.ProfilePlot");
var StackPlotter = Java.type("ij.plugin.StackPlotter");
var WindowManager = Java.type("ij.WindowManager");
var Interpreter = Java.type("ij.macro.Interpreter");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var Thread = Java.type("java.lang.Thread");
var Boolean_TYPE = Java.type("java.lang.Boolean").TYPE;
var MessageDigest = Java.type("java.security.MessageDigest");
var System = Java.type("java.lang.System");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var Objects = Java.type("java.util.Objects");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/stack-plotter-reference.tsv";
var ENV = REPO + "/docs/wayfinder/stack-plotter-env.tsv";

function step(msg) { System.out.println("[stack-plotter] " + msg); }

// `Prefs.ijPrefs` is #89's witness in #426's form: the key **set** before anything else
// runs, so a load this script provoked is a diff rather than a count. Nothing in
// `StackPlotter` writes a preference, so `prefs.keysAfter` is expected to equal it.
var prefsField = Prefs.class.getDeclaredField("ijPrefs");
prefsField.setAccessible(true);
function prefKeys() {
    var props = prefsField.get(null);
    if (props === null) return [];
    var names = [];
    var e = props.propertyNames();
    while (e.hasMoreElements()) names.push("" + e.nextElement());
    names.sort();
    return names;
}
var PREF_KEYS_BEFORE = prefKeys();

Thread.currentThread().setName("Run$_stack_plotter");

// `setBatchMode` is package-private (`Interpreter.java:2182-2187`) and there is no public
// door to it outside the macro interpreter. Reflected rather than worked around, because
// the alternative -- letting `ImagePlus.show()` reach `:511`'s `new StackWindow(this)` --
// is a window on somebody's desktop, which is the one thing this instrument promises not
// to do.
var setBatch = Interpreter.class.getDeclaredMethod("setBatchMode", Boolean_TYPE);
setBatch.setAccessible(true);

// `Macro.abort` is `static boolean` with no accessor (`Macro.java:22`), and it is the cell
// that says an error arm aborted the macro that called it.
var abortField = Macro.class.getDeclaredField("abort");
abortField.setAccessible(true);

// `oneSliceStack` (`ImagePlus.java`) is the one field that separates `getStackSize` from
// `getImageStackSize`, and `dims` records it so the claim that this row cannot tell them
// apart is a measurement rather than a reading of the source.
var oneSliceField = ImagePlus.class.getDeclaredField("oneSliceStack");
oneSliceField.setAccessible(true);

// `StackPlotter`'s whole state: four `private int`s (`StackPlotter.java:16-19`), all of
// them written by `run` and none of them read by anything else. `setAccessible(true)` is
// what turns "read the source" into "measure the field".
var PLOTTER_FIELDS = ["channel", "slice", "frame", "frames"];
var plotterFields = {};
for (var pf = 0; pf < PLOTTER_FIELDS.length; pf++) {
    var fld = StackPlotter.class.getDeclaredField(PLOTTER_FIELDS[pf]);
    fld.setAccessible(true);
    plotterFields[PLOTTER_FIELDS[pf]] = fld;
}

// ---------------------------------------------------------------- the specimens
// `[w, h, nC, nZ, nT, bitDepth, fill, roi, entry]`, mirrored literally in
// `tools/stack_plotter_survey.py`. `roi` is `null` or `[x, y, w, h]`; `entry` is the
// `(c, z, t)` this image is positioned at before the drive, because `:41-43` and `:50`
// read the position and `:86-88` put it back.
//
//   st8    `docs/wayfinder/command-effects.tsv:203`'s first specimen -- 64x64x17 8-bit,
//          the 16x16 rectangle at 32,32 a running Fiji drove this row with.
//   st16   the same row's second -- 96x64x16 16-bit, where the plot's y-axis is 60000-odd
//          and the output is still 8-bit.
//   high   the only specimen whose profile never comes near zero, which is the whole of
//          the `ylimits` finding: `ymin` starts at 0 and `:67` can only lower it.
//   plane  a single plane, so `getNDimensions()` is 2 and `:30-33` is the exit.
//   noroi  a stack with no selection, so `:24-27` is the exit -- the only specimen that
//          never reaches `getNDimensions()`.
//   mid    dim 3 with the current slice away from 1, which is the only arm that reads
//          `getCurrentSlice()` (`:50`) and the only one `:87` restores with one argument.
//   zt     dim 4 by z and t, so `plotFrames` stays true and `length` is `getNFrames()`.
//   cz     dim 4 by c and z with one frame, which is `:45-48`'s special case and the only
//          way `plotFrames` goes false.
//   czt    dim 5, every axis in play.
//   deep   nine slices and two frames, so the output stack has 2 and `:86`'s
//          `output.setSlice(slice)` is handed 7. That is the cross-axis index.
var SPECIMENS = {
    "st8":   [64, 64, 1, 17, 1, 8,  "ramp", [32, 32, 16, 16], [1, 1, 1]],
    "st16":  [96, 64, 1, 16, 1, 16, "ramp", [32, 32, 16, 16], [1, 1, 1]],
    "high":  [32, 32, 1, 5,  1, 8,  "high", [8, 8, 16, 16],   [1, 1, 1]],
    "plane": [32, 32, 1, 1,  1, 8,  "ramp", [8, 8, 16, 16],   [1, 1, 1]],
    "noroi": [32, 32, 1, 5,  1, 8,  "ramp", null,             [1, 1, 1]],
    "mid":   [32, 32, 1, 6,  1, 8,  "ramp", [8, 8, 16, 16],   [1, 4, 1]],
    "zt":    [32, 32, 1, 3,  4, 8,  "ramp", [8, 8, 16, 16],   [1, 2, 3]],
    "cz":    [32, 32, 3, 4,  1, 8,  "ramp", [8, 8, 16, 16],   [2, 3, 1]],
    "czt":   [32, 32, 2, 3,  4, 8,  "ramp", [8, 8, 16, 16],   [2, 2, 2]],
    "deep":  [32, 32, 1, 9,  2, 8,  "ramp", [8, 8, 16, 16],   [1, 7, 2]]
};
var SPECIMEN_ORDER = ["st8", "st16", "high", "plane", "noroi", "mid", "zt", "cz", "czt",
                      "deep"];

// The pixel recipe, mirrored in the survey. `n` is the one-based flat stack index, which
// is what makes every plane different and the profile of a frame depend on which frame it
// is -- without that the `ylimits` group would be ten copies of one number.
function pixelValue(fill, depth, x, y, n) {
    if (fill === "high") return 120 + ((x + y + n) % 40);
    if (depth === 16) return 60000 + ((x * 7 + y * 13 + n * 29) % 4001);
    return (x * 7 + y * 13 + n * 29) % 251;
}

function build(name) {
    var s = SPECIMENS[name];
    var w = s[0], h = s[1], nc = s[2], nz = s[3], nt = s[4], depth = s[5], fill = s[6];
    var stack = new ImageStack(w, h);
    var n = nc * nz * nt;
    for (var i = 1; i <= n; i++) {
        var ip = depth === 16 ? new ShortProcessor(w, h) : new ByteProcessor(w, h);
        for (var y = 0; y < h; y++)
            for (var x = 0; x < w; x++)
                ip.set(x, y, pixelValue(fill, depth, x, y, i));
        stack.addSlice("s" + i, ip);
    }
    var imp = new ImagePlus(name, stack);
    imp.setDimensions(nc, nz, nt);
    if (s[7] !== null) imp.setRoi(new Roi(s[7][0], s[7][1], s[7][2], s[7][3]));
    imp.setPosition(s[8][0], s[8][1], s[8][2]);
    return imp;
}

// ---------------------------------------------------------------- emission
var COLUMNS = ["group", "specimen", "w", "h", "nc", "nz", "nt", "depth", "door", "state",
               "outcome", "field", "value", "note"];

var okCount = 0, threwCount = 0, raisedCount = 0, rowCount = 0;
var writer = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
writer.write(COLUMNS.join("\t"));
writer.newLine();

function esc(v) {
    var s = "" + v;
    s = s.replace(/\t/g, "\\t").replace(/\n/g, "\\n");
    return s.length === 0 ? "-" : s;
}

function row(r) {
    var cells = [];
    for (var i = 0; i < COLUMNS.length; i++) {
        var v = r[COLUMNS[i]];
        cells.push(v === undefined || v === null ? "-" : esc(v));
    }
    writer.write(cells.join("\t"));
    writer.newLine();
    writer.flush();
    rowCount++;
}

// `Double.toString`, which is the shortest decimal that round-trips -- and the reason
// nothing here uses `"" + v`: Nashorn takes a Java double through a JS number and prints
// `16` for `16.0`, which would make an integer of every whole-valued measurement.
function d2s(v) { return "" + java.lang.Double.toString(v); }
function jstr(v) { return "" + Objects.toString(v); }

function baseFor(group, name, door, state) {
    var s = name === null ? null : SPECIMENS[name];
    return {group: group, specimen: name === null ? "-" : name,
            w: s === null ? null : "" + s[0], h: s === null ? null : "" + s[1],
            nc: s === null ? null : "" + s[2], nz: s === null ? null : "" + s[3],
            nt: s === null ? null : "" + s[4], depth: s === null ? null : "" + s[5],
            door: door, state: state};
}

// One row per field, `outcome` OK, and the note on the first field only -- which is what
// makes `note` a cite for the case rather than a repeated string in every cell.
function emit(base, fields, note) {
    for (var i = 0; i < fields.length; i++) {
        var r = {};
        for (var k in base) r[k] = base[k];
        r.outcome = "OK";
        r.field = fields[i][0];
        r.value = fields[i][1];
        r.note = i === 0 ? (note === undefined ? null : note) : null;
        row(r);
    }
    okCount++;
}

// A throw this table **asked for** is `RAISED`; one nobody predicted is `THREW`, and
// `--measure` refuses the reference when `rows.threw` is not zero.
function emitThrew(base, e, expected, note) {
    var r = {};
    for (var k in base) r[k] = base[k];
    r.outcome = expected ? "RAISED" : "THREW";
    r.field = "exception";
    r.value = jstr(e);
    r.note = note === undefined ? null : note;
    row(r);
    if (expected) raisedCount++; else threwCount++;
}

function digest(ip) {
    var md = MessageDigest.getInstance("MD5");
    for (var y = 0; y < ip.getHeight(); y++)
        for (var x = 0; x < ip.getWidth(); x++) {
            var v = ip.get(x, y) | 0;
            md.update((v >> 24) & 255);
            md.update((v >> 16) & 255);
            md.update((v >> 8) & 255);
            md.update(v & 255);
        }
    var bytes = md.digest();
    var s = "";
    for (var i = 0; i < 8; i++) {
        var b = bytes[i] & 255;
        s += (b < 16 ? "0" : "") + java.lang.Integer.toHexString(b);
    }
    return s.substring(0, 8);
}

function roiBox(imp) {
    var r = imp.getRoi();
    if (r === null) return "null";
    var b = r.getBounds();
    return b.x + "," + b.y + "," + b.width + "," + b.height;
}

// ---------------------------------------------------------------- 1. statics
// A fresh instance and the two `ProfilePlot` statics it will later save and restore.
// Four `private int`s all initialised to 1 (`StackPlotter.java:16-19`) and **no static of
// its own**: this class is the rare plugin that keeps nothing between clicks, so the only
// state a second click inherits is the pair below, which belongs to another class.
step("statics");
(function () {
    var base = baseFor("statics", null, "fields", "fresh");
    var fresh = new StackPlotter();
    var fields = [];
    for (var i = 0; i < PLOTTER_FIELDS.length; i++)
        fields.push([PLOTTER_FIELDS[i] + ".initial",
                     "" + plotterFields[PLOTTER_FIELDS[i]].getInt(fresh)]);
    fields.push(["profilePlot.fixedMin", d2s(ProfilePlot.getFixedMin())]);
    fields.push(["profilePlot.fixedMax", d2s(ProfilePlot.getFixedMax())]);
    emit(base, fields, "StackPlotter.java:16-19 -- the class's whole state");
})();

// ---------------------------------------------------------------- 2. dims
// Every `ImagePlus` answer `run` reads, at the entry position, before anything is driven.
// `oneSliceStack` is here for one claim: `:37` calls `getImageStackSize()` and `:50` calls
// `getCurrentSlice()`, which goes through `getStackSize()`, and those two methods differ
// only by this field (`ImagePlus.java:1238-1256`). It is false on every specimen that
// reaches `:37`, and the one image where it is true answers 2 to `getNDimensions()` and
// leaves at `:32`.
step("dims");
for (var di = 0; di < SPECIMEN_ORDER.length; di++) {
    (function (name) {
        var s = SPECIMENS[name];
        var base = baseFor("dims", name, "read", "entry=" + s[8].join(","));
        try {
            var imp = build(name);
            emit(base, [["nDimensions", "" + imp.getNDimensions()],
                        ["stackSize", "" + imp.getStackSize()],
                        ["imageStackSize", "" + imp.getImageStackSize()],
                        ["oneSliceStack", "" + oneSliceField.getBoolean(imp)],
                        ["nChannels", "" + imp.getNChannels()],
                        ["nSlices", "" + imp.getNSlices()],
                        ["nFrames", "" + imp.getNFrames()],
                        ["channel", "" + imp.getChannel()],
                        ["slice", "" + imp.getSlice()],
                        ["frame", "" + imp.getFrame()],
                        ["currentSlice", "" + imp.getCurrentSlice()],
                        ["roi.box", roiBox(imp)]],
                 "ImagePlus.java:1301-1308, 1238-1256, 1816-1841");
        } catch (e) {
            emitThrew(base, e, false);
        }
    })(SPECIMEN_ORDER[di]);
}

// ---------------------------------------------------------------- 3. extent
// `run:29-50` restated -- the one group whose Java is retyped rather than driven, because
// `dim`, `length` and `plotFrames` are locals and no reflection reaches a local. The
// statements are copied in order and nothing is simplified; `guard` names which of the
// three exits this specimen takes, which is the cell that says why `noroi` and `plane`
// have no `run` case below.
step("extent");
for (var ei = 0; ei < SPECIMEN_ORDER.length; ei++) {
    (function (name) {
        var s = SPECIMENS[name];
        var base = baseFor("extent", name, "derive", "entry=" + s[8].join(","));
        try {
            var imp = build(name);
            var guard = "plot";
            var dim = -1, length = 0, plotFrames = true;
            var channel = 1, slice = 1, frame = 1, frames = 1;
            if (imp.getRoi() === null) {                                     // :24
                guard = "noRoi";                                             // :25-26
            } else {
                dim = imp.getNDimensions();                                  // :29
                if (dim < 3) {                                               // :30
                    guard = "notStack";                                      // :31-32
                } else {
                    if (dim === 3) length = imp.getImageStackSize();         // :36-37
                    plotFrames = true;                                       // :39
                    if (dim > 3) {                                           // :40
                        channel = imp.getChannel();                          // :41
                        slice = imp.getSlice();                              // :42
                        frame = imp.getFrame();                              // :43
                        length = frames = imp.getNFrames();                  // :44
                        if (dim === 4 && length === 1) {                     // :45
                            plotFrames = false;                              // :46
                            length = imp.getNSlices();                       // :47
                        }
                    } else {
                        slice = imp.getCurrentSlice();                       // :50
                    }
                }
            }
            emit(base, [["guard", guard],
                        ["dim", "" + dim],
                        ["length", "" + length],
                        ["plotFrames", "" + plotFrames],
                        ["channel", "" + channel],
                        ["slice", "" + slice],
                        ["frame", "" + frame],
                        ["frames", "" + frames]],
                 "StackPlotter.java:24-50, restated");
        } catch (e) {
            emitThrew(base, e, false);
        }
    })(SPECIMEN_ORDER[ei]);
}

// ---------------------------------------------------------------- 4. guard
// The two `IJ.error` exits, driven through `run("")` itself. Both pass a title, so
// `IJ.java:843`'s `abortMacro` is true and `:852` calls `Macro.abort()` -- which is the
// finding this group exists for: a macro that asks this row for a plot of a single plane
// does not get an error and carry on, it stops. The four `private int`s are read
// afterwards to say that neither arm wrote one.
step("guard");
var GUARD_SPECIMENS = ["noroi", "plane"];
for (var gi = 0; gi < GUARD_SPECIMENS.length; gi++) {
    (function (name) {
        var s = SPECIMENS[name];
        var base = baseFor("guard", name, "run", "entry=" + s[8].join(","));
        var imp = build(name);
        IJ.getErrorMessage();
        abortField.setBoolean(null, false);
        WindowManager.setTempCurrentImage(imp);
        try {
            var plugin = new StackPlotter();
            plugin.run("");
            var fields = [["error.message", jstr(IJ.getErrorMessage())],
                          ["macro.abort", "" + abortField.getBoolean(null)],
                          ["imp.position", imp.getChannel() + "," + imp.getSlice() + "," +
                                           imp.getFrame()],
                          ["imp.currentSlice", "" + imp.getCurrentSlice()],
                          ["roi.box", roiBox(imp)],
                          ["profilePlot.fixedMin", d2s(ProfilePlot.getFixedMin())],
                          ["profilePlot.fixedMax", d2s(ProfilePlot.getFixedMax())],
                          ["windows.open", "" + WindowManager.getWindowCount()]];
            for (var i = 0; i < PLOTTER_FIELDS.length; i++)
                fields.push([PLOTTER_FIELDS[i],
                             "" + plotterFields[PLOTTER_FIELDS[i]].getInt(plugin)]);
            emit(base, fields, "StackPlotter.java:24-33 -- IJ.error and the return");
        } catch (e) {
            emitThrew(base, e, false);
        } finally {
            abortField.setBoolean(null, false);
            WindowManager.setTempCurrentImage(null);
        }
    })(GUARD_SPECIMENS[gi]);
}

// ---------------------------------------------------------------- 5. walk
// `:57-64`'s position sequence, one cell per iteration. This is the arithmetic PyFiji can
// reach and the reason the group is separate from `run`: the `setPosition` calls are above
// the refusal and the `ProfilePlot` constructor one statement below it, so the walk is
// gradable and the plot is not. `pos.<i>` is the triple after the i-th call and
// `slice.<i>` is the flat index `setPosition` derived from it.
step("walk");
var WALK_SPECIMENS = ["st8", "high", "mid", "zt", "cz", "czt", "deep"];
for (var wi = 0; wi < WALK_SPECIMENS.length; wi++) {
    (function (name) {
        var s = SPECIMENS[name];
        var base = baseFor("walk", name, "setPosition", "entry=" + s[8].join(","));
        try {
            var imp = build(name);
            var dim = imp.getNDimensions();
            var length, plotFrames = true, channel = 1, slice = 1, frame = 1;
            if (dim === 3) {
                length = imp.getImageStackSize();
                slice = imp.getCurrentSlice();
            } else {
                channel = imp.getChannel();
                slice = imp.getSlice();
                frame = imp.getFrame();
                length = imp.getNFrames();
                if (dim === 4 && length === 1) { plotFrames = false; length = imp.getNSlices(); }
            }
            var fields = [];
            for (var i = 0; i < length; i++) {
                if (dim === 3) imp.setPosition(i + 1);                       // :58
                if (dim > 3) {                                               // :59
                    if (plotFrames) imp.setPosition(channel, slice, i + 1);  // :61
                    else imp.setPosition(channel, i + 1, frame);             // :63
                }
                fields.push(["pos." + i, imp.getChannel() + "," + imp.getSlice() + "," +
                                         imp.getFrame()]);
                fields.push(["slice." + i, "" + imp.getCurrentSlice()]);
            }
            fields.push(["length", "" + length]);
            emit(base, fields, "StackPlotter.java:57-64 -- the walk, above the refusal");
        } catch (e) {
            emitThrew(base, e, false);
        }
    })(WALK_SPECIMENS[wi]);
}

// ---------------------------------------------------------------- 6. ylimits
// `:56-68`'s accumulator, restated beside the answer it would give if it were seeded from
// the data. `ymin` and `ymax` are declared `0` and moved only by `<` and `>`, so the y-axis
// of every plot this row draws **contains zero whether the data does or not** -- which is
// the `high` specimen, whose five profiles never come below 120 and whose `ymin` is 0.
// `pp.min.<i>`/`pp.max.<i>` are each frame's own answer, `dataMin`/`dataMax` are the
// extremes of those, and `ymin`/`ymax` are what StackPlotter hands
// `ProfilePlot.setMinAndMax` at `:74`.
step("ylimits");
var PLOT_SPECIMENS = ["st8", "st16", "high", "mid", "zt", "cz", "czt", "deep"];
for (var yi = 0; yi < PLOT_SPECIMENS.length; yi++) {
    (function (name) {
        var s = SPECIMENS[name];
        var base = baseFor("ylimits", name, "profile", "entry=" + s[8].join(","));
        var savedMin = ProfilePlot.getFixedMin(), savedMax = ProfilePlot.getFixedMax();
        try {
            var imp = build(name);
            var dim = imp.getNDimensions();
            var length, plotFrames = true, channel = 1, slice = 1, frame = 1;
            if (dim === 3) {
                length = imp.getImageStackSize();
                slice = imp.getCurrentSlice();
            } else {
                channel = imp.getChannel();
                slice = imp.getSlice();
                frame = imp.getFrame();
                length = imp.getNFrames();
                if (dim === 4 && length === 1) { plotFrames = false; length = imp.getNSlices(); }
            }
            var ymin = 0, ymax = 0, dataMin = null, dataMax = null;
            var fields = [];
            for (var i = 0; i < length; i++) {
                if (dim === 3) imp.setPosition(i + 1);
                if (dim > 3) {
                    if (plotFrames) imp.setPosition(channel, slice, i + 1);
                    else imp.setPosition(channel, i + 1, frame);
                }
                var pp = new ProfilePlot(imp);                               // :65
                var lo = pp.getMin(), hi = pp.getMax();
                if (lo < ymin) ymin = lo;                                    // :67
                if (hi > ymax) ymax = hi;                                    // :68
                if (dataMin === null || lo < dataMin) dataMin = lo;
                if (dataMax === null || hi > dataMax) dataMax = hi;
                fields.push(["pp.min." + i, d2s(lo)]);
                fields.push(["pp.max." + i, d2s(hi)]);
            }
            fields.push(["ymin", d2s(ymin)]);
            fields.push(["ymax", d2s(ymax)]);
            fields.push(["dataMin", d2s(dataMin)]);
            fields.push(["dataMax", d2s(dataMax)]);
            fields.push(["zeroAnchored", "" + (ymin !== dataMin || ymax !== dataMax)]);
            emit(base, fields, "StackPlotter.java:56-68 -- the accumulator seeded at zero");
        } catch (e) {
            emitThrew(base, e, false);
        } finally {
            ProfilePlot.setMinAndMax(savedMin, savedMax);
        }
    })(PLOT_SPECIMENS[yi]);
}

// ---------------------------------------------------------------- 7. run
// The whole row, `run("")` to `output.show()`, under batch mode. Every cell here is below
// `:65` and every one of them is gated in `--compare`.
//
// **`out.currentSlice` is the finding.** `:86` is `output.setSlice(slice)`, and on the
// `dim>3` arm `slice` is `imp.getSlice()` -- a **z** index -- while `output`'s stack is one
// plot per **frame**. `deep` is nine slices and two frames, so `setSlice(7)` is handed an
// index its own guard (`ImagePlus.java:1971`) rejects, and the output opens on 1.
//
// `fixedMin.after`/`fixedMax.after` say the save-and-restore at `:71-74` and `:90` closed:
// the statics are another row's setting (`Edit > Options > Plots...`) and this row borrows
// them for the length of one drive.
step("run");
setBatch.invoke(null, true);
for (var ri = 0; ri < PLOT_SPECIMENS.length; ri++) {
    (function (name) {
        var s = SPECIMENS[name];
        var base = baseFor("run", name, "run", "entry=" + s[8].join(","));
        var imp = build(name);
        IJ.getErrorMessage();
        abortField.setBoolean(null, false);
        WindowManager.setTempCurrentImage(imp);
        try {
            var plugin = new StackPlotter();
            plugin.run("");                                                  // :21-91
            var out = WindowManager.getCurrentImage();
            var fields = [["out.title", jstr(out.getTitle())],
                          ["out.w", "" + out.getWidth()],
                          ["out.h", "" + out.getHeight()],
                          ["out.bitDepth", "" + out.getBitDepth()],
                          ["out.stackSize", "" + out.getStackSize()],
                          ["out.currentSlice", "" + out.getCurrentSlice()],
                          ["imp.position", imp.getChannel() + "," + imp.getSlice() + "," +
                                           imp.getFrame()],
                          ["imp.currentSlice", "" + imp.getCurrentSlice()],
                          ["profilePlot.fixedMin", d2s(ProfilePlot.getFixedMin())],
                          ["profilePlot.fixedMax", d2s(ProfilePlot.getFixedMax())],
                          ["error.message", jstr(IJ.getErrorMessage())],
                          ["macro.abort", "" + abortField.getBoolean(null)],
                          ["windows.open", "" + WindowManager.getWindowCount()]];
            for (var i = 0; i < PLOTTER_FIELDS.length; i++)
                fields.push([PLOTTER_FIELDS[i],
                             "" + plotterFields[PLOTTER_FIELDS[i]].getInt(plugin)]);
            var ostack = out.getStack();
            for (var j = 1; j <= ostack.getSize(); j++)
                fields.push(["out.px." + (j - 1), digest(ostack.getProcessor(j))]);
            emit(base, fields, "StackPlotter.java:21-91 -- the whole row, batch mode");
        } catch (e) {
            emitThrew(base, e, false);
        } finally {
            abortField.setBoolean(null, false);
            WindowManager.setTempCurrentImage(null);
        }
    })(PLOT_SPECIMENS[ri]);
}
setBatch.invoke(null, false);
WindowManager.setTempCurrentImage(null);

writer.close();

// ---------------------------------------------------------------- the env table
var PREF_KEYS_AFTER = prefKeys();
var foreign = [];
for (var fi2 = 0; fi2 < PREF_KEYS_AFTER.length; fi2++)
    if (PREF_KEYS_BEFORE.indexOf(PREF_KEYS_AFTER[fi2]) < 0)
        foreign.push(PREF_KEYS_AFTER[fi2]);

var envWriter = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
envWriter.write("key\tvalue");
envWriter.newLine();
function envRow(k, v) {
    envWriter.write(k + "\t" + (("" + v).length === 0 ? "-" : "" + v));
    envWriter.newLine();
}
envRow("jar", "ij-1.54p.jar");
envRow("prefs.keysBefore", PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfter", PREF_KEYS_AFTER.length);
envRow("prefs.foreign", foreign.length === 0 ? "-" : foreign.join(","));
envRow("prefs.loaded", PREF_KEYS_BEFORE.length > 0);
envRow("ij.instance", IJ.getInstance() !== null);
envRow("thread", Thread.currentThread().getName());
envRow("headless", java.awt.GraphicsEnvironment.isHeadless());
envRow("windows.open", WindowManager.getWindowCount());
envRow("batch.mode", Interpreter.isBatchMode());
envRow("batch.images", Interpreter.getBatchModeImageCount());
envRow("macro.abort", abortField.getBoolean(null));
envRow("profilePlot.fixedMin", d2s(ProfilePlot.getFixedMin()));
envRow("profilePlot.fixedMax", d2s(ProfilePlot.getFixedMax()));
envRow("specimens", SPECIMEN_ORDER.length);
envRow("guardSpecimens", GUARD_SPECIMENS.length);
envRow("walkSpecimens", WALK_SPECIMENS.length);
envRow("plotSpecimens", PLOT_SPECIMENS.length);
envRow("rows", rowCount);
envRow("rows.ok", okCount);
envRow("rows.raised", raisedCount);
envRow("rows.threw", threwCount);
envWriter.close();

step(rowCount + " cells over " + okCount + " cases");
step(raisedCount + " raised, " + threwCount + " threw");
step("windows " + WindowManager.getWindowCount() + ", instance " +
     (IJ.getInstance() !== null) + ", prefs loaded " + (PREF_KEYS_BEFORE.length > 0));
System.exit(0);
