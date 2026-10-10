// ij1 1.54p reference for ij.plugin.filter.Writer's eleven `File > Save As` rows and the
// eleven FileSaver arms behind them, with no Fiji running.
//
// Run:
//   .venv/Scripts/python.exe tools/writer_survey.py --measure
//   "C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
//        -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/writer_reference.js
//   .venv/Scripts/python.exe tools/writer_survey.py --compare
//
// The middle line is what `--measure` runs, and it is spelled out here rather than only behind
// the flag because `tools/fiji_locks.py` reads this header to decide which lock the instrument
// needs -- a script whose header names no command line reads as UNMARKED, which is the census
// refusing to guess. `--measure` is the door an unattended session uses.
//
// Writes docs/wayfinder/writer-reference.tsv and writer-env.tsv, which tests/test_writer.py
// reads back. Findings in docs/wayfinder/writer-rows.md
// ([#449](https://github.com/aseeber/PyFiji/issues/449)).
//
// THE ONE THING THIS ORACLE HAS TO GET RIGHT IS NOT OPENING A FILE CHOOSER
// =======================================================================
// Every one of the eleven no-argument `saveAs*()` arms is `getPath` (`FileSaver.java:71-81`)
// and a dispatch, and `getPath` is `new SaveDialog(...)`. A modal chooser on this desktop is
// the `desktop` lock, which the unattended loop refuses -- so the measurement would be
// unrunnable if the arm had only one shape.
//
// It has two. `SaveDialog`'s constructor opens `if (isMacro()) return;` (`SaveDialog.java:28`),
// and `isMacro` (`:57-77`) reads the path out of `Macro.getOptions()` and shows nothing. So
// renaming this thread to `Run$_writer` and setting `save=[...]` before every call is what
// keeps the whole run off the screen, and it is the same trick `transformer_reference.js` uses
// against `IJ.setupDialog`. The fallback is not optional: an arm whose options string did not
// take would put a window up, so every case sets one and the census counts how many.
//
// AND THE KEY IS `save` FOR ALL ELEVEN, WHICH IS A FINDING RATHER THAN A CONVENIENCE
// ==================================================================================
// `isMacro` looks the path up under the dialog's **title** -- `"Save as "+type`, so eleven
// different strings -- and `Macro.getValue` runs its key through `Macro.trimKey`
// (`Macro.java:159-168`), which **cuts at the first space and lowercases**. Every one of the
// eleven titles begins `Save as`, so every one of them trims to `save`. The `key` group is
// that claim measured: eleven titles, one macro key, which is why an ImageJ macro writes
// `run("Gif...", "save=...")` and never names the format.
//
// It also means the title cannot be recovered from this side -- `getPath`'s `type` argument is
// consumed by a constructor that discards it before anything observable happens. The titles in
// `ij1/writer.py` and `ij1/file_saver.py` are transcribed from source and graded by
// `tests/test_writer.py` against the pinned tree, not by a cell here. Said plainly because a
// reference that quietly omits a thing it could not measure is the defect this repo calls a
// stale count one level down.
//
// THE GROUPS
// ==========
// `asks`   -- for each of the eleven arguments and each specimen: does the arm reach the
//             chooser at all? Measured by giving `save=` a path in a directory of the case's
//             own and asking whether **anything** appeared in it. A name test would have been
//             wrong: `saveAsZip(path)` appends `.zip` to the path it was handed
//             (`FileSaver.java:298-299`), so the file is not where the macro put it.
//             This is the group the ruling rests on -- every cell says `yes` except the two
//             that guard first, and those two only on the RGB specimen.
// `okfor`  -- the three `public static boolean okFor*` predicates per specimen, with the
//             message each leaves behind. `okForGif` is false for RGB and **no caller in
//             1.54p consults it**, which the `asks` group contradicts from the other side: the
//             same image saves as a GIF.
// `guard`  -- the two arms that answer before they ask, with **no macro options set at all**.
//             That is the sharp version of the claim: with nothing for `isMacro` to find, an
//             arm that reached `getPath` would hang on a window, so a row in this group is
//             evidence the guard fired and not merely that it returned false. Only the
//             specimens whose guard is known to fire are driven here.
// `jpegq`  -- `getJpegQuality()` on a JVM that read no preferences, and `setJpegQuality`'s
//             two-sided clamp. This is the only preference any of the eleven arms spends, and
//             it is spent on a dialog title.
// `key`    -- `Macro.trimKey` over the eleven titles.
// `bytes`  -- **added by [#546](https://github.com/aseeber/PyFiji/issues/546)**: the file five
//             of the arms leave behind, in full hex, written **twice 2.1 s apart** so the
//             `diff` field says which of its bytes are a function of the image and which are
//             not. `asks` already wrote these files and discarded them; this group is the
//             same drive with the output kept. It runs last, after `asks`, so it changes
//             nothing about the preference-load assertion below.
var System = Java.type("java.lang.System");
var Thread = Java.type("java.lang.Thread");
var File = Java.type("java.io.File");
var Files = Java.type("java.nio.file.Files");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var BufferedWriter = Java.type("java.io.BufferedWriter");
var MessageDigest = Java.type("java.security.MessageDigest");

var IJ = Java.type("ij.IJ");
var ImageJVersion = Java.type("ij.ImageJ");
var Macro = Java.type("ij.Macro");
var NewImage = Java.type("ij.gui.NewImage");
var ImagePlus = Java.type("ij.ImagePlus");
var FileSaver = Java.type("ij.io.FileSaver");
var Prefs = Java.type("ij.Prefs");

var REPO = System.getProperty("user.dir");
var OUT = REPO + "/docs/wayfinder/writer-reference.tsv";
var ENV = REPO + "/docs/wayfinder/writer-env.tsv";
var SCRATCH = REPO + "/build/writer-scratch";

function step(msg) { System.out.println("[writer] " + msg); }

// ---------------------------------------------------------------------------
// #89's preference guard: prove this JVM never read the desktop's IJ_Prefs.txt.
// ---------------------------------------------------------------------------
var IJPREFS_FIELD = Prefs.class.getDeclaredField("ijPrefs");
IJPREFS_FIELD.setAccessible(true);
function prefKeys() {
    var p = IJPREFS_FIELD.get(null);
    if (p === null) return [];
    var keys = [];
    var it = p.stringPropertyNames().iterator();
    while (it.hasNext()) keys.push("" + it.next());
    return keys;
}
var PREF_KEYS_BEFORE = prefKeys();

// The rename is what makes `Macro.getOptions()` visible to this thread: `Macro.getOptions`
// (`Macro.java:86-95`) returns the table entry only for a thread whose name starts with
// `Run$_`, so the name is the switch and `setOptions` alone is not enough.
Thread.currentThread().setName("Run$_writer");
function setOptions(s) { Macro.setOptions(Thread.currentThread(), s); }

// ---------------------------------------------------------------------------
// Specimens. The recipe is restated in tools/writer_survey.py character for character;
// neither side reads the other's files, which is what makes an agreement mean something.
// ---------------------------------------------------------------------------
var SPECIMEN_ORDER = ["g8", "g8stack", "g16", "g32", "c256", "rgb"];
var W = 6, H = 4;

function build(name) {
    var imp;
    if (name === "g8")
        imp = NewImage.createByteImage("g8", W, H, 1, NewImage.FILL_RAMP);
    else if (name === "g8stack")
        imp = NewImage.createByteImage("g8stack", W, H, 3, NewImage.FILL_RAMP);
    else if (name === "g16")
        imp = NewImage.createShortImage("g16", W, H, 1, NewImage.FILL_RAMP);
    else if (name === "g32")
        imp = NewImage.createFloatImage("g32", W, H, 1, NewImage.FILL_RAMP);
    else if (name === "c256") {
        // An 8-bit image carrying an indexed colour model is `ImagePlus.COLOR_256`, which is a
        // different `getType()` from `GRAY8` at the same `getBitDepth()`. It is here because
        // `saveAsLut`'s guard tests the **type** (`:612`) and `okForFits`' tests the **depth**
        // (`:472`), so this is the specimen that could separate the two spellings -- and does
        // not, which is what the `okfor` and `asks` groups say side by side.
        // **The palette has to be jagged, and finding that out was the specimen's own
        // lesson.** `setTypeToColor256` (`ImagePlus.java:1422-1430`) demands
        // `isColorLut() && !isPseudoColorLut()`, and a smooth red-to-green ramp satisfies
        // the first and fails the second (`ImageProcessor.java:351-...` measures the
        // palette's own smoothness). A first version of this specimen used a ramp, ij1
        // left the image `GRAY8`, and the `type` column said so -- which is the only
        // reason it was noticed. The three multipliers below are coprime with 256 so the
        // three channels never agree and never walk smoothly.
        var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
        var ByteArray = Java.type("byte[]");
        var reds = new ByteArray(256), greens = new ByteArray(256),
            blues = new ByteArray(256);
        for (var i = 0; i < 256; i++) {
            // Java's `byte` is signed and Nashorn will not narrow 128..255 for us.
            var r = (i * 37) & 255, g = (i * 91) & 255, b = (i * 151) & 255;
            reds[i] = r < 128 ? r : r - 256;
            greens[i] = g < 128 ? g : g - 256;
            blues[i] = b < 128 ? b : b - 256;
        }
        imp = NewImage.createByteImage("c256", W, H, 1, NewImage.FILL_RAMP);
        imp.getProcessor().setColorModel(new IndexColorModel(8, 256, reds, greens, blues));
        imp.setTypeToColor256();
        if (imp.getType() !== ImagePlus.COLOR_256)
            throw "the c256 specimen did not become COLOR_256 -- setTypeToColor256 "
                  + "refused the palette (ImagePlus.java:1422-1430)";
    } else if (name === "rgb")
        imp = NewImage.createRGBImage("rgb", W, H, 1, NewImage.FILL_RAMP);
    else
        throw "unknown specimen " + name;
    return imp;
}

var ARGUMENTS = ["tiff", "gif", "jpeg", "text", "lut", "raw", "zip", "bmp", "png",
                 "pgm", "fits"];

function call(fs, arg) {
    if (arg === "tiff") return fs.saveAsTiff();
    if (arg === "gif") return fs.saveAsGif();
    if (arg === "jpeg") return fs.saveAsJpeg();
    if (arg === "text") return fs.saveAsText();
    if (arg === "lut") return fs.saveAsLut();
    if (arg === "raw") return fs.saveAsRaw();
    if (arg === "zip") return fs.saveAsZip();
    if (arg === "bmp") return fs.saveAsBmp();
    if (arg === "png") return fs.saveAsPng();
    if (arg === "pgm") return fs.saveAsPgm();
    if (arg === "fits") return fs.saveAsFits();
    throw "unknown argument " + arg;
}

// The eleven `SaveDialog` titles `getPath` builds, transcribed from FileSaver.java for the
// `key` group alone. Nothing measured depends on them -- see the header.
var TITLES = ["Save as TIFF", "Save as GIF", "Save as JPEG (85)", "Save as Text",
              "Save as LUT", "Save as Raw", "Save as TIFF/ZIP", "Save as BMP",
              "Save as PNG", "Save as PGM", "Save as FITS"];

// ---------------------------------------------------------------------------
// TSV plumbing
// ---------------------------------------------------------------------------
var COLUMNS = ["group", "case", "specimen", "bits", "type", "field", "value", "note"];
var rowsWritten = 0, okCount = 0, threwCount = 0, optionsSet = 0;

var out = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8"));
// **`"\n"` and never `out.newLine()`.** `BufferedWriter.newLine` writes `line.separator`,
// which on this desktop is CRLF, and a committed table with CRLF endings presents to `git` as
// a whole-file rewrite on every regeneration. Every other reference in this tree writes the
// byte; this one did not until it was caught by `git diff --numstat`.
out.write(COLUMNS.join("\t") + "\n");

function cell(v) {
    if (v === null || v === undefined) return "-";
    var s = "" + v;
    if (s.length === 0) return "-";
    return s.replace(/\t/g, "\\t").replace(/\r?\n/g, "\\n");
}

function row(r) {
    var line = [];
    for (var i = 0; i < COLUMNS.length; i++) line.push(cell(r[COLUMNS[i]]));
    out.write(line.join("\t") + "\n"); out.flush();
    rowsWritten++;
}

function emit(base, fields) {
    for (var i = 0; i < fields.length; i++) {
        var r = {};
        for (var k in base) r[k] = base[k];
        r.field = fields[i][0];
        r.value = fields[i][1];
        if (i > 0) r.note = "-";
        row(r);
    }
    okCount++;
}

function emitThrew(base, e) {
    var r = {};
    for (var k in base) r[k] = base[k];
    r.field = "exception";
    r.value = ("" + e).replace(/^java\.lang\./, "");
    row(r);
    threwCount++;
}

// `IJ.getErrorMessage` clears as it reads (`IJ.java:868-872`), so a case that wants the
// message a call left has to empty the slot first. Without the drain the cell would carry
// whichever earlier case last errored, which is the shape every reference in this tree that
// reads this getter guards against.
function drain() { IJ.getErrorMessage(); }
function lastError() { var m = IJ.getErrorMessage(); return m === null ? "-" : "" + m; }

function freshDir(name) {
    var d = new File(SCRATCH + "/" + name);
    if (d.exists()) {
        var kids = d.listFiles();
        for (var i = 0; i < kids.length; i++) kids[i]["delete"]();
    } else
        d.mkdirs();
    return d;
}

function wroteAnything(dir) { return dir.listFiles().length > 0; }

// ---------------------------------------------------------------------------
// Bytes, for the `bytes` group. Nothing here is ij1's -- it is the apparatus that reads
// back what ij1 left, so it is kept together and away from the measurement.
// ---------------------------------------------------------------------------
var HEXDIGITS = "0123456789abcdef";

// Java's `byte` is signed, so `b[i]` is -128..127 and `& 255` is not decoration.
function hexOf(b) {
    var s = [];
    for (var i = 0; i < b.length; i++) {
        var v = b[i] & 255;
        s.push(HEXDIGITS.charAt(v >> 4) + HEXDIGITS.charAt(v & 15));
    }
    return s.join("");
}

function md5Of(b) { return hexOf(MessageDigest.getInstance("MD5").digest(b)); }

// Where two writes of the same image disagree, as byte offsets. This is the whole point of
// the group: a format whose two writes differ at a *named set of offsets* has those bytes
// decided by something outside the image, and the offsets say which field it is. Capped so a
// format that differs everywhere (a palette, a Huffman table) does not write a cell the width
// of the file -- the count after the `+` is the rest.
function diffOffsets(a, b) {
    if (a === null || b === null) return "-";
    if (a.length !== b.length) return "sizes " + a.length + " and " + b.length;
    var offs = [];
    for (var i = 0; i < a.length; i++) if (a[i] !== b[i]) offs.push(i);
    if (offs.length === 0) return "none";
    if (offs.length > 32)
        return offs.slice(0, 32).join(",") + ",+" + (offs.length - 32);
    return offs.join(",");
}

function listNames(dir) {
    var kids = dir.listFiles(), ns = [];
    for (var i = 0; i < kids.length; i++) ns.push("" + kids[i].getName());
    ns.sort();
    return ns;
}

// The file an arm *meant* to leave. `JpegWriter.saveAsJpeg` writes `path+".temp"` and renames
// (`JpegWriter.java:66-71`, `:127-131`), and `cell-reproducibility.tsv:72` records a sweep
// where the temp survived -- so a directory with two files is a real outcome here and the
// `name` field records the whole listing either way.
function pickFile(dir) {
    var kids = dir.listFiles();
    if (kids.length === 0) return null;
    var best = null;
    for (var i = 0; i < kids.length; i++) {
        var n = "" + kids[i].getName();
        if (n.length >= 5 && n.substring(n.length - 5) === ".temp") continue;
        if (best === null || n < ("" + best.getName())) best = kids[i];
    }
    return best === null ? kids[0] : best;
}

function readOrNull(dir) {
    var f = pickFile(dir);
    if (f === null) return null;
    return Files.readAllBytes(f.toPath());
}

function bitsOf(imp) { return "" + imp.getBitDepth(); }

// `ImagePlus.getType()` as a name, so a cell says what it means. The five constants are
// `ImagePlus.java:60-72`.
function typeOf(imp) {
    var t = imp.getType();
    if (t === ImagePlus.GRAY8) return "GRAY8";
    if (t === ImagePlus.GRAY16) return "GRAY16";
    if (t === ImagePlus.GRAY32) return "GRAY32";
    if (t === ImagePlus.COLOR_256) return "COLOR_256";
    if (t === ImagePlus.COLOR_RGB) return "COLOR_RGB";
    return "type" + t;
}

new File(SCRATCH).mkdirs();

// ---------------------------------------------------------------------------
// THE ORDER OF THE GROUPS IS AN ASSERTION, AND IT IS THIS ORACLE'S BEST ONE
// ---------------------------------------------------------------------------
// `getPath` loads this desktop's `IJ_Prefs.txt`. Measured, and it is the subject's doing
// rather than the instrument's: `SaveDialog.isMacro` (`:65`) constructs an `ij.io.Opener`
// to split the macro path, and that is the first class in the chain whose initialisation
// reaches `Prefs`. So a run that has touched any chooser has 196 keys in `Prefs.ijPrefs`
// and a run that has not has **zero** -- which makes the key count a witness for the one
// thing this ticket most needs to be sure of.
//
// The four groups that must not reach a chooser therefore run **first**, and `--measure`
// refuses the whole reference unless the count is still 0 when `asks` begins. That is a
// sharper statement of the `guard` group's claim than *"no window appeared"*: those two
// arms did not construct a `SaveDialog`, and the proof is that the preferences are still
// unread. It also makes `jpegq/initial` trustworthy -- 85 there is **ij1's** declared
// default and not this machine's file, which is #89's whole concern and the only reason
// that cell is worth a row.

// ---------------------------------------------------------------------------
// 1. `jpegq` -- the one preference any of the eleven arms spends
// ---------------------------------------------------------------------------
step("jpegq");
var JPEG_AT_START = FileSaver.getJpegQuality();
emit({group: "jpegq", "case": "initial", specimen: "-", bits: "-", type: "-",
      note: "the static block at FileSaver.java:24, read before anything loaded IJ_Prefs.txt"},
     [["returned", "" + JPEG_AT_START],
      ["default", "" + FileSaver.DEFAULT_JPEG_QUALITY]]);
var CLAMP = [-2147483648, -5, -1, 0, 1, 50, 85, 100, 101, 150, 2147483647];
for (var c = 0; c < CLAMP.length; c++) {
    FileSaver.setJpegQuality(CLAMP[c]);
    emit({group: "jpegq", "case": "" + CLAMP[c], specimen: "-", bits: "-", type: "-",
          note: "-"},
         [["returned", "" + FileSaver.getJpegQuality()]]);
}
FileSaver.setJpegQuality(JPEG_AT_START);
var KEYS_AFTER_JPEGQ = prefKeys().length;

// ---------------------------------------------------------------------------
// 2. `key` -- eleven titles, one macro key
// ---------------------------------------------------------------------------
step("key");
for (var t = 0; t < TITLES.length; t++) {
    emit({group: "key", "case": ARGUMENTS[t], specimen: "-", bits: "-", type: "-",
          note: t === 0 ? "Macro.trimKey cuts at the first space and lowercases "
                          + "(Macro.java:159-168)" : "-"},
         [["title", TITLES[t]], ["trimmed", "" + Macro.trimKey(TITLES[t])]]);
}

// ---------------------------------------------------------------------------
// 3. `okfor` -- the three statics
// ---------------------------------------------------------------------------
step("okfor");
var PREDICATES = ["okForGif", "okForJpeg", "okForFits"];
for (var s2 = 0; s2 < SPECIMEN_ORDER.length; s2++) {
    var sn = SPECIMEN_ORDER[s2];
    for (var p = 0; p < PREDICATES.length; p++) {
        var pname = PREDICATES[p];
        var imp2 = build(sn);
        var base2 = {group: "okfor", "case": pname, specimen: sn,
                     bits: bitsOf(imp2), type: typeOf(imp2), note: "-"};
        drain();
        try {
            var v;
            if (pname === "okForGif") v = FileSaver.okForGif(imp2);
            else if (pname === "okForJpeg") v = FileSaver.okForJpeg(imp2);
            else v = FileSaver.okForFits(imp2);
            emit(base2, [["returned", "" + v], ["error", lastError()]]);
        } catch (e2) { emitThrew(base2, e2); }
    }
}

// ---------------------------------------------------------------------------
// 4. `guard` -- the two arms that answer with NO macro options at all
// ---------------------------------------------------------------------------
// Driven only on `rgb`, which is the one specimen whose guard fires for both. Any other
// specimen here would reach `getPath` with nothing for `isMacro` to find and put a window on
// this desktop, so the restriction is a safety property and not a sample.
step("guard");
setOptions(null);
var GUARDED = [["fits", "saveAsFits"], ["lut", "saveAsLut"]];
for (var g = 0; g < GUARDED.length; g++) {
    var garg = GUARDED[g][0];
    var gdir = freshDir("guard_" + garg);
    var gimp = build("rgb");
    var gbase = {group: "guard", "case": GUARDED[g][1], specimen: "rgb",
                 bits: bitsOf(gimp), type: typeOf(gimp),
                 note: g === 0 ? "no Macro.setOptions: a window would open if the guard "
                                 + "did not fire" : "-"};
    drain();
    try {
        var gret = call(new FileSaver(gimp), garg);
        emit(gbase, [["returned", "" + gret],
                     ["error", lastError()],
                     ["asked", wroteAnything(gdir) ? "yes" : "no"]]);
    } catch (eg) { emitThrew(gbase, eg); }
}
var KEYS_BEFORE_ASKS = prefKeys().length;

// ---------------------------------------------------------------------------
// 5. `asks` -- does the arm reach the chooser?
// ---------------------------------------------------------------------------
// Last, because this is the group that loads the preferences. Detected by giving `save=` a
// path inside a directory of the case's own and asking whether **anything** appeared in it:
// `saveAsZip(path)` appends `.zip` to the path it was handed (`FileSaver.java:298-299`), so
// a test on the name would have read every zip cell as `no`.
step("asks");
for (var s = 0; s < SPECIMEN_ORDER.length; s++) {
    var sname = SPECIMEN_ORDER[s];
    for (var a = 0; a < ARGUMENTS.length; a++) {
        var arg = ARGUMENTS[a];
        var dir = freshDir(sname + "_" + arg);
        var target = dir.getAbsolutePath().replace(/\\/g, "/") + "/out.dat";
        setOptions("save=[" + target + "]");
        optionsSet++;
        var imp = build(sname);
        var base = {group: "asks", "case": arg, specimen: sname,
                    bits: bitsOf(imp), type: typeOf(imp), note: "-"};
        drain();
        try {
            var returned = call(new FileSaver(imp), arg);
            emit(base, [["asked", wroteAnything(dir) ? "yes" : "no"],
                        ["returned", "" + returned],
                        ["error", lastError()]]);
        } catch (e) { emitThrew(base, e); }
    }
}

// ---------------------------------------------------------------------------
// 6. `bytes` -- what the five encoders actually write, and whether two writes agree
// ---------------------------------------------------------------------------
// [#546](https://github.com/aseeber/PyFiji/issues/546) asks one question of four of the
// eleven arms: **can the port's bytes equal the JDK's?** The `asks` group above already made
// every one of these arms write a real file and then threw it away, because #449 only needed
// to know *that* something appeared. This group keeps the file.
//
// Each case writes twice, **2.1 s apart**, into two directories of its own. The gap is not
// politeness: a DOS timestamp stores seconds/2, so two writes at least two seconds apart are
// guaranteed to land in different buckets, and a format that stamps the clock cannot hide it.
// `diff` is then the complete answer for that format -- `none` means the bytes are a function
// of the image alone and a port can be graded on all of them; a list of offsets means they
// are not, and names which ones.
//
// `tiff` is in the list although nothing refuses on it, and it is the control: #89 built that
// encoder and #517 measured it byte-exact against Fiji, so a `tiff` row reading anything but
// `none` would say the apparatus is wrong rather than the format.
step("bytes");
var BYTE_ARGS = ["tiff", "zip", "gif", "jpeg", "png"];
var byteCases = 0, byteStable = 0;
for (var s3 = 0; s3 < SPECIMEN_ORDER.length; s3++) {
    var sn3 = SPECIMEN_ORDER[s3];
    var firstBytes = {}, firstNames = {}, firstThrew = {}, bases3 = {};
    for (var pass = 1; pass <= 2; pass++) {
        if (pass === 2) Thread.sleep(2100);
        for (var b3 = 0; b3 < BYTE_ARGS.length; b3++) {
            var arg3 = BYTE_ARGS[b3];
            var dir3 = freshDir("bytes" + pass + "_" + sn3 + "_" + arg3);
            var target3 = dir3.getAbsolutePath().replace(/\\/g, "/") + "/out.dat";
            setOptions("save=[" + target3 + "]");
            optionsSet++;
            var imp3 = build(sn3);
            drain();
            var threw3 = null;
            try {
                call(new FileSaver(imp3), arg3);
            } catch (e3) {
                threw3 = ("" + e3).replace(/^java\.lang\./, "");
            }
            if (pass === 1) {
                bases3[arg3] = {group: "bytes", "case": arg3, specimen: sn3,
                                bits: bitsOf(imp3), type: typeOf(imp3), note: "-"};
                firstThrew[arg3] = threw3;
                firstNames[arg3] = listNames(dir3).join(";");
                firstBytes[arg3] = threw3 === null ? readOrNull(dir3) : null;
                continue;
            }
            var base3 = bases3[arg3];
            byteCases++;
            if (firstThrew[arg3] !== null || threw3 !== null) {
                emitThrew(base3, firstThrew[arg3] !== null ? firstThrew[arg3] : threw3);
                continue;
            }
            var a3 = firstBytes[arg3], c3 = readOrNull(dir3);
            if (a3 === null) {
                emit(base3, [["name", firstNames[arg3]], ["size", "0"], ["md5", "-"],
                             ["hex", "-"], ["size2", "0"], ["md52", "-"],
                             ["diff", "-"]]);
                continue;
            }
            var d3 = diffOffsets(a3, c3);
            if (d3 === "none") byteStable++;
            emit(base3, [["name", firstNames[arg3]],
                         ["size", "" + a3.length],
                         ["md5", md5Of(a3)],
                         ["hex", hexOf(a3)],
                         ["size2", c3 === null ? "0" : "" + c3.length],
                         ["md52", c3 === null ? "-" : md5Of(c3)],
                         ["diff", d3]]);
        }
    }
}

out.close();

// ---------------------------------------------------------------------------
// env
// ---------------------------------------------------------------------------
// **Counts and booleans, never the key names.** `Prefs.ijPrefs` after the `asks` group holds
// this desktop's whole preferences file, and a list of its keys in a committed table would be
// one machine's state pretending to be a measurement of ij1 — it would churn on every
// unrelated thing Fiji remembers, and `dir.image` and `.import.sequence.dir` are in it. What
// is recorded instead is the shape of the load: zero before the chooser, non-zero after, and
// the boundary named. `--measure` refuses on the first two.
var PREF_KEYS_AFTER = prefKeys().length;

var env = new BufferedWriter(new OutputStreamWriter(new FileOutputStream(ENV), "UTF-8"));
env.write("key\tvalue\n");
function envRow(k, v) { env.write(k + "\t" + cell(v) + "\n"); env.flush(); }
envRow("jar", "ij-1.54p.jar");
envRow("ij.version", "" + ImageJVersion.VERSION);
envRow("prefs.keysBefore", "" + PREF_KEYS_BEFORE.length);
envRow("prefs.keysAfterJpegq", "" + KEYS_AFTER_JPEGQ);
envRow("prefs.keysBeforeAsks", "" + KEYS_BEFORE_ASKS);
envRow("prefs.loadedByAsks", "" + (PREF_KEYS_AFTER > KEYS_BEFORE_ASKS));
envRow("prefs.loadedAt", "SaveDialog.isMacro:65, new Opener()");
envRow("ij.instance", "" + (IJ.getInstance() !== null));
envRow("thread", "" + Thread.currentThread().getName());
envRow("headless", "" + Java.type("java.awt.GraphicsEnvironment").isHeadless());
envRow("specimens", "" + SPECIMEN_ORDER.length);
envRow("arguments", "" + ARGUMENTS.length);
envRow("predicates", "" + PREDICATES.length);
envRow("guarded", "" + GUARDED.length);
envRow("clamp.cases", "" + CLAMP.length);
envRow("jpeg.quality", "" + JPEG_AT_START);
envRow("options.set", "" + optionsSet);
envRow("rows", "" + rowsWritten);
envRow("cases.ok", "" + okCount);
envRow("cases.threw", "" + threwCount);
envRow("bytes.cases", "" + byteCases);
envRow("bytes.stable", "" + byteStable);
envRow("bytes.gapMs", "2100");
env.close();

step("wrote " + rowsWritten + " rows, " + okCount + " cases ok, " + threwCount + " threw");
System.exit(0);
