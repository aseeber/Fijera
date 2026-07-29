// What the team's own Fiji makes of `File > Import > Image Sequence...` — the
// *sequence*, not the format, and the submenu the row lives in.
//
// Run:
//   "C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple \
//        --run tools/import_reference.js
//
// Writes five files into `build/import-reference/`, which
// `tools/import_survey.py` reads back. Findings in
// `docs/wayfinder/import-sequence.md` (#41).
//
//   import-menu.tsv       the live File > Import rows against ij1's own props
//   import-filter.tsv     getFilteredList's three arms, one row per case
//   import-sequence.tsv   one row per (start, step, count, filter) import
//   import-labels.tsv     the slice-label chain, link by link
//   import-quirks.tsv     what/input/result facts the findings rest on
//
// WHY THIS RUN EXISTS WHEN #35 ALREADY MEASURED THE IMPORT
// ------------------------------------------------------
// #35 measured the *milestone's* import: one filter, start 1, step 1, and it
// recorded the outcome — 18 names matched, 17 slices, one `wrong size` log line.
// Everything here is a case where two plausible transcriptions of that outcome
// disagree, so the outcome alone cannot choose between them.
//
// Four of them, each with a prediction from source this run either confirms or
// kills:
//
//  1. **The dimension-establishing loop does not establish the dimensions.**
//     `:196-215` scans to the first file that opens and sets `width`/`height`
//     from it — and then `:257-258`, on the first file the *main* loop opens,
//     assigns both again. The main loop starts at `start-1`, so with `start=3`
//     the reference size becomes the deconvolved TIFF's 2048x2048 and the
//     prediction is that the sixteen PGMs after it are all skipped and the stack
//     is one slice. If that holds, the loop's real jobs are the `width==0` error,
//     `bitDepth`/`defaultBitDepth` and the DICOM sniff, and a PyFiji that takes
//     its reference size from the loop passes #35's case and inverts this one.
//  2. **The slice labels.** #35 recorded `getSliceLabel(1)` as the **empty
//     string** where the source chain reads as the file's own name:
//     `label = imp.getTitle()` (`:304`) reaches `stack.addSlice(label2, ip)`
//     (`:368`) unless `useInfo(sliceLabel)` overwrites it, and `useInfo(null)` is
//     false. So either a link in that chain returns `""` where it reads as null,
//     or #35's blank column is an artefact of the dump. Every link is recorded
//     here with its length and quoted, because a `""` and a `null` and a dropped
//     column are three different facts that print identically.
//  3. **The filter's grammar.** The plain arm is `String.contains`. The regex arm
//     is `name.replaceAll(regex,"").length()!=name.length()` (`:706`) — a *find*
//     dressed up as a substitution — and the legacy arm is `matches()`, a whole
//     -string match, reached only when the plugin name contains `(legacy)`. Three
//     different answers for one parenthesised filter.
//  4. **`step` and `count`.** `(counter++ % step)!=0` counts loop *iterations*
//     including the ones that later skip for wrong size, while `count` counts
//     slices actually added. With 18 names and one skip at index 2, step=2
//     predicts 8 slices and not 9.
//
// TWO STATIC ENTRY POINTS, AND WHY BOTH ARE HERE
// ---------------------------------------------
// #35 drove `IJ.run("Image Sequence...", opts)` on purpose — the click path,
// where the options string is rewritten and the dialog's defaults apply. That
// path is already measured and is not re-measured here. The sweep uses
// `FolderOpener.open(path, options)` (`:65-71`) instead, because it is the only
// way to vary `start`/`step`/`count` without a dialog per case: a non-null `path`
// makes `run` skip `showDialog` outright (`:122-123,137-138`).
//
// The difference matters in one place and it is recorded rather than smoothed
// over: `setOptions` (`:87-105`) reads its own keys and its own defaults, so
// `sortFileNames` is the field initialiser's `true` (`:25`) rather than a
// checkbox, and — the trap — `openAsVirtualStack = options.contains("virtual") ||
// options.contains("use")` (`:89`). A bare substring test over the whole options
// string, so a filter containing the letters `use` silently turns on a virtual
// stack. Every options string below is checked against that before it is sent.
//
// NOTHING HERE WRITES A PREFERENCE, AND IT IS STILL VERIFIED
// --------------------------------------------------------
// `FolderOpener` writes `Prefs.set("import.sequence.dir", directory)` at `:162`,
// guarded by `arg==null && !isMacro`. Both doors used here fail that guard —
// `open(path, options)` has a non-null `arg`, and #35's `IJ.run` sets macro
// options — so neither should touch it. That is a prediction about a *write*, so
// the value is read at entry and at exit and the exit is `halt(0)` regardless.
// See `docs/agents/measuring.md`: a command that writes a pref makes the
// backup-and-compare the assertion rather than the precaution.

var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var Menu = Java.type("java.awt.Menu");
var Prefs = Java.type("ij.Prefs");
var Opener = Java.type("ij.io.Opener");
var FolderOpener = Java.type("ij.plugin.FolderOpener");
var StringSorter = Java.type("ij.util.StringSorter");
var WindowManager = Java.type("ij.WindowManager");
var File = Java.type("java.io.File");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var Arrays = Java.type("java.util.Arrays");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var System = Java.type("java.lang.System");
var FileInputStream = Java.type("java.io.FileInputStream");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var BufferedReader = Java.type("java.io.BufferedReader");

var REPO = "F:/PyFiji";
var FILTER = "green_cam0";
var OUT = REPO + "/build/import-reference";
var WATCHDOG_MS = 900000;

// ---------------------------------------------------------------- the fixture
// The team's private specimen folder, which no checkout carries and which used to be
// written out here as an absolute path under one teammate's home directory. Two doors,
// in the order `tools/fixture.py` tries them: `PYFIJI_FIXTURE_DIR` in the environment,
// then the first real line of `<repo>/fixture.local`. Inline rather than `load()`ed
// because every generator here is deliberately standalone, and it throws before Fiji
// opens anything -- a run against a null path writes a file that looks full.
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

var FIXTURE_ROOT = fixtureRoot();
var FOLDER = FIXTURE_ROOT + "/" + SPECIMEN;

// Only the **root** is replaced in a committed cell. The specimen's own folder name is
// exactly what `trimTitle` returns, so redacting it would hide the measurement.
function redact(s) {
    return String(s).replace(/\\/g, "/").split(FIXTURE_ROOT).join("<fixture>");
}

new File(OUT).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/import-log.txt"), "UTF-8");
var step = 0;
function say(msg) {
    step++;
    logw.write("[" + step + "] " + msg + "\n");
    logw.flush();
    print("[" + step + "] " + msg);
}
function trace(e) {
    var sw = new StringWriter();
    var pw = new PrintWriter(sw, true);
    pw.println("" + e);
    try { e.printStackTrace(pw); } catch (ignored) {}
    pw.flush();
    return String(sw).replace(/[\r\n]+/g, " | ");
}

var watchdog = new Thread(function () {
    Thread.sleep(WATCHDOG_MS);
    try {
        logw.write("WATCHDOG: overran " + WATCHDOG_MS + " ms at step " + step + "\n");
        logw.flush();
    } catch (e) {}
    Runtime.getRuntime().halt(3);
});
watchdog.setDaemon(true);
watchdog.start();

function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++) {
        out.push(String(cols[i]).replace(/[\t\r\n]+/g, " "));
    }
    return out.join("\t");
}

var quirks = [tsv(["what", "input", "result"])];
function quirk(what, input, result) { quirks.push(tsv([what, input, result])); }

function writeTsv(name, rows) {
    var w = new OutputStreamWriter(new FileOutputStream(OUT + "/" + name), "UTF-8");
    w.write(rows.join("\n") + "\n");
    w.close();
    say("wrote " + name + "  (" + (rows.length - 1) + " rows)");
}

function staticFieldOf(type, name) {
    var f = type.class.getDeclaredField(name);
    f.setAccessible(true);
    return f.get(null);
}

// A value that may be null, may be empty, and may be a string that looks like
// either. Three facts that print identically unless the quoting and the length
// travel with them — see the header's point 2.
function show(v) {
    if (v === null || v === undefined) return "<null>";
    var s = String(v);
    return "[" + s.replace(/\n/g, "\\n").replace(/\r/g, "\\r") + "] len=" + s.length;
}

function jsArray(javaArray) {
    var out = [];
    if (javaArray === null) return out;
    for (var i = 0; i < javaArray.length; i++) out.push(String(javaArray[i]));
    return out;
}

// `Prefs.get` is overloaded on `(String,String)`, `(String,double)` and
// `(String,boolean)`, and Nashorn picks the overload from the *argument*, so a JS
// null is ambiguous. A sentinel string names the overload and keeps "unset"
// distinguishable from "set to empty".
quirk("import.sequence.dir at entry", "Prefs.get",
    show(redact(Prefs.get("import.sequence.dir", "<unset>"))));

// ============================================================== step 1
// The one list no source can give: what is actually in `File > Import`.
//
// `IJ_Props.txt` has `import01`-`import12` and `Menus.java:118` builds the
// submenu with `getMenu("File>Import", true)`, which routes to `addSubMenu` and
// so reads those twelve keys. ADR 0005 makes *Fiji's* window the target, and
// Fiji adds rows to ij1's menus — eight of them to `Image > Stacks`, measured by
// `tools/stackwindow_reference.js`. So the live `java.awt.Menu` is the
// measurement and `Prefs.props` is the control, both read in one run: that is
// what makes "Fiji injected this row" a subtraction rather than a claim.
say("step 1: the live File > Import menu");
var menuRows = [tsv(["idx", "kind", "label", "shortcut", "props_key", "props_value"])];
try {
    var props = staticFieldOf(Prefs, "props");
    quirk("Prefs.props size", "IJ_Props.txt, with IJ_Prefs.txt behind it as defaults",
        props === null ? "null" : props.size());
    var mb = Menus.getMenuBar();
    var fileMenu = null;
    for (var m = 0; m < mb.getMenuCount(); m++) {
        if (String(mb.getMenu(m).getLabel()) === "File") { fileMenu = mb.getMenu(m); break; }
    }
    if (fileMenu === null) throw new Error("no File menu");
    quirk("File item count", "", fileMenu.getItemCount());
    var importMenu = null;
    for (var n = 0; n < fileMenu.getItemCount(); n++) {
        var it = fileMenu.getItem(n);
        if (String(it.getLabel()) === "Import") { importMenu = it; break; }
    }
    if (importMenu === null) throw new Error("no Import submenu");
    quirk("Import class", "", importMenu.getClass().getName());
    quirk("Import item count", "", importMenu.getItemCount());
    // Where `Import` sits among `File`'s own rows. `Image > Stacks` is at a
    // known index and this one is not, and the row order of the parent is what a
    // PyFiji menu has to reproduce.
    for (var p = 0; p < fileMenu.getItemCount(); p++) {
        if (String(fileMenu.getItem(p).getLabel()) === "Import") {
            quirk("Import index within File", "0-based", p);
        }
    }
    for (var q = 0; q < importMenu.getItemCount(); q++) {
        var item = importMenu.getItem(q);
        var label = String(item.getLabel());
        var kind = (item instanceof Menu) ? "submenu" :
            (label === "-" ? "separator" : "item");
        var sc = item.getShortcut();
        var key = "import" + (q + 1 < 10 ? "0" : "") + (q + 1);
        var val = props === null ? null : props.getProperty(key);
        menuRows.push(tsv([q + 1, kind, label, sc === null ? "" : "" + sc,
            key, val === null ? "" : val]));
    }
    // ij1's own rows in their own order, so a row Fiji *moved* is visible and
    // not only a row Fiji added.
    if (props !== null) {
        for (var r = 1; r <= 30; r++) {
            var k = "import" + (r < 10 ? "0" : "") + r;
            var v = props.getProperty(k);
            if (v !== null) quirk("IJ_Props " + k, "", v);
        }
    }
    say("  Import has " + importMenu.getItemCount() + " rows on screen");
} catch (e1) {
    say("step 1 FAILED: " + trace(e1));
    quirk("step 1", "the Import menu", "THREW " + e1);
}

// ============================================================== step 2
// The slice-label chain, link by link.
//
// See the header's point 2. `FolderOpener` builds each slice's label at
// `:304-314`:
//
//     String label = imp.getTitle();
//     if (stackSize==1) {
//         String info = (String)imp.getProperty("Info");
//         if (info!=null) { if (useInfo(info)) label += "\n" + info; }
//         else if (imp.getStackSize()>0) {
//             String sliceLabel = imp.getStack().getSliceLabel(1);
//             if (useInfo(sliceLabel)) label = sliceLabel;
//         }
//     }
//
// and `useInfo` (`:751`) is `info!=null && !(startsWith("Software") ||
// startsWith("ImageDescription"))` — so it is **true for the empty string**. That
// is the only way the finished label can be `""`: if `getSliceLabel(1)` on the
// freshly opened single-image `ImagePlus` returns `""` rather than null, the
// filename is thrown away for it. Whether it does is what this step measures.
say("step 2: the slice-label chain on one PGM");
var labelRows = [tsv(["link", "value"])];
function link(name, value) { labelRows.push(tsv([name, show(value)])); }
try {
    var one = new Opener().openTempImage(FOLDER + "/", "z35000_green_cam0.pgm");
    if (one === null) throw new Error("openTempImage returned null");
    link("openTempImage getTitle()", one.getTitle());
    link("getStackSize()", one.getStackSize());
    link("getProperty(Info)", one.getProperty("Info"));
    link("getProp(Slice_Label)", one.getProp("Slice_Label"));
    var oneStack = one.getStack();
    link("getStack() class", oneStack.getClass().getName());
    link("getStack().getSliceLabel(1)", oneStack.getSliceLabel(1));
    link("getStack().getShortSliceLabel(1)", oneStack.getShortSliceLabel(1));
    // `useInfo` is public static, so the branch can be evaluated rather than
    // predicted — including on the empty string, which is the whole question.
    link("useInfo(getSliceLabel(1))", FolderOpener.useInfo(oneStack.getSliceLabel(1)));
    link("useInfo(null)", FolderOpener.useInfo(null));
    link("useInfo(\"\")", FolderOpener.useInfo(""));
    link("useInfo(\"Software x\")", FolderOpener.useInfo("Software x"));
} catch (e2) {
    say("step 2 FAILED: " + trace(e2));
    quirk("step 2", "the label chain", "THREW " + e2);
}

// ============================================================== step 3
// getFilteredList's three arms.
//
// `getFilteredList` **nulls entries of the array it is given** and then compacts
// (`:664-687`), so every call gets its own copy — passing the live list twice
// returns a shorter answer the second time for reasons that look like a filter
// bug. It also clones internally when `title==null` (`:653-658`), which is the
// difference between the dialog's live count and the import: the import passes a
// plugin name and so mutates the caller's array.
say("step 3: getFilteredList's three arms");
var filterRows = [tsv(["case", "filter", "title", "kept", "names"])];
try {
    var raw = new File(FOLDER).list();
    var trimmed = new FolderOpener().trimFileList(Arrays.copyOf(raw, raw.length));
    quirk("File.list", redact(FOLDER), raw.length + " entries");
    quirk("trimFileList", raw.length + " entries",
        (trimmed === null ? "null" : trimmed.length + " kept"));

    function filterCase(name, filter, title) {
        var copy = Arrays.copyOf(trimmed, trimmed.length);
        var got = null;
        var err = null;
        try {
            got = FolderOpener.getFilteredList(copy, filter, title);
        } catch (e) { err = "" + e; }
        var names = got === null ? (err === null ? "null" : err) : jsArray(got).join(",");
        filterRows.push(tsv([name, show(filter), title === null ? "<null>" : title,
            got === null ? "null" : got.length, names]));
    }

    filterCase("plain substring", FILTER, "Sequence Reader");
    filterCase("empty filter", "", "Sequence Reader");
    filterCase("star filter", "*", "Sequence Reader");
    filterCase("null filter", null, "Sequence Reader");
    // The regex arm: parenthesised, and the parens are stripped before the regex
    // is compiled (`:659-662`). `\.pgm$` is the discriminating case — it keeps
    // the seventeen PGMs and drops the deconvolved TIFF, which is the *other*
    // way to reach 17 slices and the one that would hide the size skip.
    filterCase("regex anchored suffix", "(green_cam0\\.pgm$)", "Sequence Reader");
    filterCase("regex bare", "(green_cam0)", "Sequence Reader");
    // A regex that matches only the *whole* name, to separate `replaceAll`'s
    // find from `matches`'s whole-string match. Non-legacy should keep nothing
    // extra; legacy should keep exactly the names it fully matches.
    filterCase("regex whole-name, non-legacy", "(z35000_green_cam0\\.pgm)",
        "Sequence Reader");
    filterCase("regex whole-name, legacy", "(z35000_green_cam0\\.pgm)",
        "Sequence Reader(legacy)");
    filterCase("regex bare, legacy", "(green_cam0)", "Sequence Reader(legacy)");
    // A filter that matches nothing: `getFilteredList` returns null *and* pops an
    // error dialog when `title!=null` (`:678-686`), which is a modal box in a
    // scripted run. `IJ.redirectErrorMessages` is what the import wraps its opens
    // in; the error here is the filter's own, so it is measured with the message
    // suppressed via a null title in the second form.
    filterCase("no match, title null", "no_such_name", null);
    // A malformed regex: `containsRegex` catches and returns **true**, so every
    // name is kept (`:695-704`). The status line carries the message and nothing
    // else records it.
    filterCase("malformed regex", "([)", "Sequence Reader");
    // Two probes of the padding rule, since the fixture's five-digit z values
    // make numeric and lexical order agree and so cannot catch a wrong sort.
    // `getPaddedNames` pads the *n*-th number of every name to the widest *n*-th
    // number in the set, so names whose digit groups line up differently are the
    // case that separates it from a plain zero-pad.
    var padA = Java.to(["a1b22.pgm", "a11b2.pgm", "a2b111.pgm"], "java.lang.String[]");
    quirk("sortNumerically per-ordinal padding", Arrays.toString(padA),
        Arrays.toString(StringSorter.sortNumerically(padA)));
    var padB = Java.to(["nodigits.pgm", "z9.pgm", "z10.pgm"], "java.lang.String[]");
    quirk("sortNumerically with a digitless name", Arrays.toString(padB),
        Arrays.toString(StringSorter.sortNumerically(padB)));
    var padC = Java.to(["1.pgm", "10.pgm", "2.pgm"], "java.lang.String[]");
    quirk("sortNumerically leading digits", Arrays.toString(padC),
        Arrays.toString(StringSorter.sortNumerically(padC)));
    // trimTitle, which names the window. `public static`, so it can be called on
    // the shapes a path can actually have rather than reasoned about.
    quirk("trimTitle", redact(FOLDER), FolderOpener.trimTitle(FOLDER));
    quirk("trimTitle trailing slash", redact(FOLDER) + "/",
        FolderOpener.trimTitle(FOLDER + "/"));
    quirk("trimTitle backslashes", "C:\\a\\b\\", FolderOpener.trimTitle("C:\\a\\b\\"));
    quirk("trimTitle drive only", "C:\\", FolderOpener.trimTitle("C:\\"));
    quirk("trimTitle no separator", "plain", FolderOpener.trimTitle("plain"));
} catch (e3) {
    say("step 3 FAILED: " + trace(e3));
    quirk("step 3", "getFilteredList", "THREW " + e3);
}

// ============================================================== step 4
// The sweep: what start / step / count / no-filter actually import.
//
// See the header's points 1 and 4. Each case is one `FolderOpener.open(path,
// options)`, with the Log window cleared first and read after — `FolderOpener`
// reports a size mismatch with `IJ.log` (`:300`) and there is no other record of
// it, since the returned stack simply has fewer slices than the filter matched.
//
// The `virtual`/`use` trap from the header is checked per case rather than
// trusted: an options string containing either substring turns on a virtual
// stack (`:89`) whatever the keys say.
say("step 4: the start/step/count sweep");
var seqRows = [tsv(["case", "options", "slices", "w", "h", "bitDepth",
                    "dispMin", "dispMax", "title", "label1", "labelLast", "log"])];
try {
    function seqCase(name, options) {
        if (/virtual|use/.test(options)) {
            seqRows.push(tsv([name, options, "SKIPPED", "", "", "", "", "", "",
                "", "", "options contain 'virtual' or 'use' -- would force a "
                + "VirtualStack (FolderOpener.java:89)"]));
            return;
        }
        IJ.log("\\Clear");
        var imp = null;
        var err = null;
        try {
            imp = FolderOpener.open(FOLDER, options);
        } catch (e) { err = "" + e; }
        var logText = IJ.getLog();
        var logStr = logText === null ? "(empty)"
            : String(logText).replace(/[\r\n]+/g, " | ");
        if (imp === null) {
            seqRows.push(tsv([name, options, "null", "", "", "", "", "", "",
                "", "", (err === null ? logStr : err + " || " + logStr)]));
            return;
        }
        var st = imp.getStack();
        var n = imp.getStackSize();
        seqRows.push(tsv([name, options, n, imp.getWidth(), imp.getHeight(),
            imp.getBitDepth(), imp.getDisplayRangeMin(), imp.getDisplayRangeMax(),
            imp.getTitle(), show(st.getSliceLabel(1)), show(st.getSliceLabel(n)),
            logStr]));
        say("  " + name + ": " + n + " slices, " + imp.getWidth() + "x" + imp.getHeight());
    }

    // The control: #35's own case through the static door, so the sweep's other
    // rows are comparable with a number already committed.
    seqCase("filter only", "filter=" + FILTER);
    // The prediction that decides whether the size skip is transcribed or only
    // its outcome. `start=3` puts the deconvolved TIFF first in the main loop.
    seqCase("start=3", "filter=" + FILTER + " start=3");
    // `start=2` skips the first PGM but keeps a PGM first, so the reference size
    // is unchanged and the TIFF is still the one skipped: 16 slices.
    seqCase("start=2", "filter=" + FILTER + " start=2");
    // `step=2` takes indices 0,2,4,... — index 2 *is* the TIFF, and the stride
    // counter advances before the wrong-size skip, so 9 taken minus 1 skipped.
    seqCase("step=2", "filter=" + FILTER + " step=2");
    // `count` bounds slices *added*, not iterations.
    seqCase("count=5", "filter=" + FILTER + " count=5");
    seqCase("start=2 count=3 step=2", "filter=" + FILTER + " start=2 count=3 step=2");
    // start past the end: `:222-223` resets it to 1 rather than erroring.
    seqCase("start=999", "filter=" + FILTER + " start=999");
    // The whole folder, no filter: the two sidecars fail to open and are skipped
    // by `imp==null`, the TIFF by wrong size. A different skip reason from the
    // same loop, and the case that shows whether the result is a hyperstack —
    // `FolderOpener` never calls `setDimensions`, so the prediction is a plain
    // stack whatever the four channel/camera combos suggest.
    seqCase("no filter", "");
    // The regex arm end to end, reaching 17 the *other* way. If this and the
    // plain filter both give 17 but with different logs, the log is the only
    // thing separating them — which is the ticket's sharp question.
    // No brackets: the filter has no space, so `Macro.getValue` reads to the next
    // one and bracket-stripping never enters into it.
    seqCase("regex .pgm suffix", "filter=(green_cam0\\.pgm$)");
    // bitdepth: `setOptions` reads `bitdepth=` (`:93`) and a non-zero value skips
    // the dimension loop's `bitDepth==0` assignment, so `defaultBitDepth` stays 0
    // and the Recorder's `bitDepth!=defaultBitDepth` test fires. Measured because
    // it is the one option that changes what the *dimension* loop does.
    seqCase("bitdepth=32", "filter=" + FILTER + " bitdepth=32");
} catch (e4) {
    say("step 4 FAILED: " + trace(e4));
    quirk("step 4", "the sweep", "THREW " + e4);
}

// ============================================================== step 5
say("step 5: writing the reference");
try {
    quirk("import.sequence.dir at exit", "Prefs.get",
        show(redact(Prefs.get("import.sequence.dir", "<unset>"))));
    quirk("exit", "", "halt(0) -- prefs never written to disk");
    writeTsv("import-menu.tsv", menuRows);
    writeTsv("import-filter.tsv", filterRows);
    writeTsv("import-sequence.tsv", seqRows);
    writeTsv("import-labels.tsv", labelRows);
    writeTsv("import-quirks.tsv", quirks);
} catch (e5) {
    say("step 5 FAILED: " + trace(e5));
}

say("done");
logw.close();

Runtime.getRuntime().halt(0);
