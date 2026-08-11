// `IJ.setupDialog`'s every arm, measured under `jjs` with no Fiji and no dialog.
//
//     "$JRE/bin/jjs.exe" -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/macro_fork_arms.js
//
// where $JRE is the bundled Zulu 8 JRE (docs/agents/measuring.md §3). Writes
// build/macro-fork-arms.tsv; `tools/macro_fork.py --write` copies it to
// docs/wayfinder/macro-fork-arms.tsv, which is what the tests read.
//
// WHY MEASURE A FIVE-LINE METHOD
// ------------------------------
// #144 rests on a reading of `IJ.setupDialog` (IJ.java:1247-1285), and the reading found three
// things a first pass missed: the composite branch sits ABOVE the `macroOptions!=null` test and
// asks for a different token; `hideProcessStackDialog` lands on the arm the reference already
// has rather than on the missing one; and `Macro.getOptions()` appends a trailing space
// (Macro.java:93), which is what makes `indexOf("stack ")` match an options string ending in
// `stack`. Each of those is a claim about a branch, and `measuring.md` says to measure values
// and read rules — a branch taken is a value.
//
// THE ONE ARM THIS CANNOT REACH, AND WHY IT DOES NOT MATTER
// ---------------------------------------------------------
// With options null and `hideProcessStackDialog` false, `setupDialog` constructs a
// `YesNoCancelDialog`, which is modal and would block this process with nothing to close it —
// #93 lost a launch exactly that way. So the "user clicks Yes" arm is not driven here. It does
// not need to be: `setupDialog` itself records that answer as `Recorder.recordOption("stack")`
// (:1280-1281), so `stack ` in the options string IS the Yes arm, by ij1's own construction,
// and the `opt-stack` case below drives it.
//
// THREE PRECONDITIONS, EACH LEARNED SOMEWHERE ELSE
// ------------------------------------------------
// * `Macro.getOptions()` gates on the thread's NAME (Macro.java:86-95). Under `jjs` the thread
//   is `main`, so `Macro.setOptions` would write an entry nothing can read and every case would
//   silently measure the null-options arm. `setName("Run$_arms")` is the whole fix and it is a
//   precondition of driving any options-sensitive ij1 code from `jjs`.
// * `IJ` and `ImagePlus` are inert to resolve — #89 bisected six class names and these are two
//   of the five that do not load `IJ_Prefs.txt`. `ijPrefs` is sampled before and after anyway,
//   because a sample that cannot attribute a change is not a control.
// * `Java.type`, not `importClass`: Fiji's Nashorn has no `mozilla_compat` shim. And no ES6 —
//   `Math.trunc` and `String.endsWith` both cost a launch elsewhere.

var Thread = Java.type("java.lang.Thread");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var IJ = Java.type("ij.IJ");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var CompositeImage = Java.type("ij.CompositeImage");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var Macro = Java.type("ij.Macro");
var Prefs = Java.type("ij.Prefs");
var PlugInFilter = Java.type("ij.plugin.filter.PlugInFilter");

var OUT = "F:/PyFiji/build/macro-fork-arms.tsv";

// The harness's own options string, verbatim from tools/command_effects.js:245. Hardcoded and
// not derived, because if the harness changes it this probe's rows must go red rather than
// quietly follow — the whole point is to say what the COMMITTED reference measured.
var HARNESS = "path=F:/PyFiji/build/cef/w/o.tif";

// `DOES_STACKS` is 32 and `DONE` is 4096 (`PlugInFilter.java:52,68`). They are *non-static*
// interface fields in ij1 — an oddity, and it means there is no instance to read them off
// without implementing the interface, so they are written here with the line cited rather than
// reflected. `--check` in tools/macro_fork.py pins the returned integers, so a jar whose
// constants moved shows up as a red row and not as a silently re-based expectation.
var DOES_STACKS = 32;
var DONE = 4096;

Thread.currentThread().setName("Run$_arms");

function prefsSize() {
    try {
        var fld = Prefs.class.getDeclaredField("ijPrefs");
        fld.setAccessible(true);
        var p = fld.get(null);
        return p == null ? "null" : String(p.size());
    } catch (e) { return "unreadable:" + e; }
}

var PREFS_BEFORE = prefsSize();

function stack(w, h, n, chans, composite) {
    var st = new ImageStack(w, h);
    for (var i = 0; i < n; i++) {
        var bp = new ByteProcessor(w, h);
        bp.set(0, 0, (i + 1) & 255);
        st.addSlice("s" + (i + 1), bp);
    }
    var imp = new ImagePlus("probe", st);
    if (chans > 1) imp.setDimensions(chans, n / chans, 1);
    if (composite) {
        imp = new CompositeImage(imp, CompositeImage.COMPOSITE);
        imp.setMode(CompositeImage.COMPOSITE);
    }
    return imp;
}

// Each case is (name, image recipe, options, hideProcessStackDialog, what the reading predicts).
// The prediction is written down BEFORE the run and diffed after, which is what makes a row
// evidence rather than a transcript: a case whose predicted and measured columns agree only
// because both were filled in afterwards has tested nothing.
var CASES = [
    ["null-image",        null,                       HARNESS,              false, "flags"],
    ["single-slice",      [8, 8, 1, 1, false],        HARNESS,              false, "flags"],
    ["stack-harness",     [8, 8, 17, 1, false],       HARNESS,              false, "flags"],
    ["stack-opt-stack",   [8, 8, 17, 1, false],       HARNESS + " stack",   false, "flags|DOES_STACKS"],
    ["stack-opt-slice",   [8, 8, 17, 1, false],       HARNESS + " slice",   false, "flags"],
    ["stack-hide",        [8, 8, 17, 1, false],       null,                 true,  "flags"],
    ["composite-harness", [8, 8, 6, 3, true],         HARNESS,              false, "flags|DOES_STACKS"],
    ["composite-slice",   [8, 8, 6, 3, true],         HARNESS + " slice",   false, "flags"],
    ["composite-stack",   [8, 8, 6, 3, true],         HARNESS + " stack",   false, "flags|DOES_STACKS"],
    ["single-no-options", [8, 8, 1, 1, false],        null,                 false, "flags"]
];

var FLAGS_IN = 1 + 2 + 4 + 8;   // DOES_8G+DOES_16+DOES_32+DOES_RGB, an arbitrary non-zero mask
                                // so a returned `flags` is distinguishable from a returned 0.

var w = new OutputStreamWriter(new FileOutputStream(OUT), "UTF-8");
w.write("case\tstack_size\tcomposite\tmode\toptions\thide\tflags_in\treturned\t"
        + "does_stacks\tpredicted\tagrees\n");
w.flush();

var disagreements = 0;
for (var i = 0; i < CASES.length; i++) {
    var name = CASES[i][0], recipe = CASES[i][1], options = CASES[i][2];
    var hide = CASES[i][3], predicted = CASES[i][4];
    var imp = recipe == null ? null
            : stack(recipe[0], recipe[1], recipe[2], recipe[3], recipe[4]);
    Macro.setOptions(options);
    IJ.hideProcessStackDialog = hide;
    var returned, got;
    try {
        returned = IJ.setupDialog(imp, FLAGS_IN);
        got = returned == (FLAGS_IN | DOES_STACKS) ? "flags|DOES_STACKS"
            : returned == FLAGS_IN ? "flags"
            : returned == DONE ? "DONE" : "other:" + returned;
    } catch (e) {
        returned = -1;
        got = "THREW:" + e;
    }
    var agrees = got == predicted ? "yes" : "NO";
    if (agrees == "NO") disagreements++;
    w.write([name,
             imp == null ? "-" : String(imp.getStackSize()),
             imp == null ? "-" : String(imp.isComposite()),
             imp == null || !imp.isComposite() ? "-" : String(imp.getMode()),
             options == null ? "(null)" : options.replace("F:/PyFiji/build/cef/w", "<tmp>"),
             String(hide),
             String(FLAGS_IN),
             String(returned),
             String((returned & DOES_STACKS) != 0),
             predicted,
             agrees].join("\t") + "\n");
    w.flush();   // a throw after this must not lose the row: measuring.md §1
    Macro.setOptions(null);
    IJ.hideProcessStackDialog = false;
}

w.write("#\tprefs_ijPrefs_before=" + PREFS_BEFORE
        + "\tprefs_ijPrefs_after=" + prefsSize()
        + "\tthread=" + Thread.currentThread().getName()
        + "\tgetOptions_trailing_space=" + trailingSpace()
        + "\tdisagreements=" + disagreements + "\n");
w.flush();
w.close();

function trailingSpace() {
    // Macro.java:93 is `return options==null?null:options+" "`, and that trailing space is why
    // an options string ending in `stack` satisfies `indexOf("stack ")>=0`. Measured rather
    // than asserted, because it is the difference between the Yes arm being reachable through
    // this door and not.
    Macro.setOptions("stack");
    var read = Macro.getOptions();
    Macro.setOptions(null);
    return read == null ? "null" : "[" + read + "]:indexOf('stack ')=" + read.indexOf("stack ");
}

print("wrote " + OUT + "; " + CASES.length + " cases, " + disagreements + " disagreement(s)");
