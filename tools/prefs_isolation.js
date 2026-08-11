// Which IJ_Prefs.txt does this JVM use, and can a working directory choose it? -- #149
//
// `ij/Prefs.java:411-419` opens `getPrefsDir()` with `// look in current directory`. It reads
// `System.getProperty("user.dir")` and, if `cwd/IJ_Prefs.txt` exists, sets `prefsDir` to the cwd
// -- reaching the ImageJ directory (`:421-428`) and then the home directory (`:431-437`) only if
// that file is absent. That is a **source reading**. This script is the measurement, because the
// one variable under test is the cwd and a script cannot change its own.
//
// Run through `tools/prefs_isolation.py`, which is the half that varies the cwd:
//   .venv/Scripts/python.exe tools/prefs_isolation.py --measure
//
// Or by hand, from the directory whose IJ_Prefs.txt is the question:
//   "$JRE/bin/jjs.exe" -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar \
//       F:/PyFiji/tools/prefs_isolation.js -- <arm> <out-file>
//
// TWO ARMS, BECAUSE `prefsDir` IS A ONE-SHOT STATIC CACHE
// ------------------------------------------------------
// `getPrefsDir()` assigns `Prefs.prefsDir` on its first call and returns it forever after
// (`:413`). So *reading* the answer can change it: an early call resolves rung 2 through
// `getImageJDir()` before `Menus` has a path, where a later one would not. The arm is which of
// the two primed the cache:
//
//   early -- this script calls `Prefs.getPrefsDir()` before resolving anything that loads
//            preferences. The reading is mine.
//   late  -- this script resolves `ij.io.Opener` first, whose static initialiser loads the
//            preferences through `Menus.getCommands()` -> `IJ.init()` -> `Prefs.load` (the #89
//            correction in docs/agents/measuring.md). The reading is ij1's.
//
// If the two arms disagree, the disagreement is the finding and neither number stands alone.
// One JVM answers one arm: a second call cannot see past the cache.
//
// Writes nothing but its own output file. There is no `ImageJ` instance here, so
// `Prefs.savePreferences()` has no caller -- but back the real file up anyway, which is
// measuring.md's rule and not merely hygiene.

var System = Java.type("java.lang.System");
var JFile = Java.type("java.io.File");
var FileWriter = Java.type("java.io.FileWriter");
var Runtime = Java.type("java.lang.Runtime");

// EVERY AMBIENT VALUE IS READ AT THE TOP, BEFORE ANY ij1 CLASS IS NAMED.
// measuring.md's #89 rule: `Java.type("ij.io.Opener")` loads this machine's preferences as a
// side effect of resolving the class, and that reading cannot be taken twice in one JVM.
// `arguments`, not `$ARG` -- `jjs` defines `$ARG` only in scripting mode (#93). Under a *Fiji*
// launch (`--run <script>`) there are no arguments at all, and a `-D` cannot carry a path: the
// launcher swallowed one whose value was an absolute Windows path (prefs_reference.js's own
// note). The **environment** goes through the launcher untouched, so the launch arm reads its
// own output directory from `PYFIJI_RUN_DIR` -- `tools/fiji_locks.py`'s per-run directory, which
// is what makes two of these unable to collide rather than merely loud about it.
//
// `typeof arguments`, not `arguments`, and this cost a launch. Under `jjs` the identifier exists;
// under Fiji's `--run` it goes through the SciJava script framework and there is **no**
// `arguments` binding, so `arguments.length` is a `ReferenceError` on line one -- before the
// output file is opened. What that looks like from outside is a Fiji that started and never
// exited, with an empty output directory and no error anywhere: the same silent shape as a
// measurement that ran and found nothing.
var ARGV = (typeof arguments !== "undefined") ? arguments : [];
var ARM = ARGV.length > 0 ? String(ARGV[0]) : "launch";
// An **empty** `PYFIJI_RUN_DIR` is not an unset one, and the difference cost a reading: `RUN_DIR
// !== null` was true for `""`, so `OUT` became `/prefs-isolation.tsv` -- drive-relative, and the
// table landed at `F:\prefs-isolation.tsv` where nothing was looking for it. Truthiness of the
// *length*, not of the reference.
var RUN_DIR = System.getenv("PYFIJI_RUN_DIR");
var HAVE_RUN_DIR = RUN_DIR !== null && String(RUN_DIR).length > 0;
var OUT = ARGV.length > 1 ? String(ARGV[1])
        : (HAVE_RUN_DIR ? String(RUN_DIR) + "/prefs-isolation.tsv"
                        : "F:/PyFiji/build/prefs-isolation/launch-no-run-dir.tsv");
var CWD = String(System.getProperty("user.dir"));
var HOME = String(System.getProperty("user.home"));
var PLANTED = new JFile(CWD + JFile.separator + "IJ_Prefs.txt").exists();

// Both slash spellings and no normalising -- prefs_reference.js's rule. A home directory is a
// person's name and every value goes through the redaction on the way out, not only the ones
// that read as a directory.
function redact(v) {
    var s = String(v);
    if (HOME.length > 3) {
        s = s.split(HOME).join("<home>");
        s = s.split(HOME.replace(/\\/g, "/")).join("<home>");
    }
    return s;
}

var rows = [];
function put(key, value) { rows.push(key + "\t" + redact(value)); }

put("arm", ARM);
put("cwd", CWD);
put("planted_in_cwd", PLANTED);
put("run_dir_env", HAVE_RUN_DIR);

// The rung is named by the *directory*, not by the boolean, so a reader can tell rung 1 from
// rung 2 when they happen to be the same folder -- which is exactly what happens under `jjs`,
// because `getImageJDir()` falls back to `user.dir` when `Menus.getImageJPath()` is null
// (`Prefs.java:381-392`). Two different rungs, one answer, and only the source says which.
var Prefs = Java.type("ij.Prefs");
var IJ = Java.type("ij.IJ");

// The launch arm's defining fact, and it makes the arm distinction moot there: under
// `ImageJ-win64.exe --run`, ij1's own `main` has already primed `prefsDir` before any script
// runs, so the reading is ij1's whatever this script calls first. `ij_instance` is what says
// which instrument took the row -- a table that did not record it would look like six
// comparable readings and be five plus one.
put("ij_instance", IJ.getInstance() !== null);

// EVERY READING FROM HERE ON IS INSIDE A TRY, AND A THROW IS A **ROW**.
// A Fiji launched with `--run` does not exit when its script dies; it sits there with a window
// nobody asked for and an empty output directory, and the operator learns nothing except that
// something took four minutes. So the catch writes what it got plus the message, and the finally
// writes the file whatever happened -- measuring.md's rule that a partial table naming where it
// died beats no table.
try {

if (ARM === "early") {
    put("prefs_dir_before_load", Prefs.getPrefsDir());
    put("custom_prefs_path_before_load", Prefs.getCustomPrefsPath());
} else {
    put("prefs_dir_before_load", "<not read: late arm>");
    put("custom_prefs_path_before_load", "<not read: late arm>");
}

// `getControlPanelProperties()` is the public accessor onto the package-private `ijPrefs`
// (`Prefs.java:717-719`), so no reflection is owed. Nashorn honours Java access control and
// `Prefs.ijPrefs` would not resolve.
put("ij_prefs_size_before_load", Prefs.getControlPanelProperties().size());

// THE LOAD. `Opener`'s static initialiser is the door #89 bisected to.
var Opener = Java.type("ij.io.Opener");
put("opener_resolved", Opener !== null);

put("prefs_dir", Prefs.getPrefsDir());
// null on the home rung, and that is not an omission: `preferencesPath` is assigned only on
// rungs 1 and 2 (`:418`, `:427`). So a non-null value here IS the isolation, and the accessor
// is a sharper witness than the directory.
put("custom_prefs_path", Prefs.getCustomPrefsPath());
put("ij_prefs_size", Prefs.getControlPanelProperties().size());

// Three witnesses that the file in force is the planted one rather than the real one, chosen to
// disagree in both directions so no single default can fake the reading:
//   the marker key exists only in the planted file;
//   bit 13 of `prefs.options` is CLEAR in the team's file and SET in the planted one;
//   bit 4 is SET in the team's file and CLEAR in the planted one.
put("marker", Prefs.get("pyfiji.probe149", "<absent>"));
put("options", Prefs.getControlPanelProperties().getProperty("prefs.options", "<absent>"));
put("intel_byte_order", Prefs.intelByteOrder);
put("black_background", Prefs.blackBackground);
put("error", "<none>");

} catch (e) {
    put("error", e);
} finally {
    var fw = new FileWriter(OUT);
    fw.write(rows.join("\n") + "\n");
    fw.close();
}

// halt, not exit, and it is not optional under a launch: a Fiji whose script returns keeps its
// window and its event loop, so `--run` would never come back. `halt` also bypasses ij1's
// `quit()` and therefore `Prefs.savePreferences()`, which is what keeps this measurement from
// rewriting the file it is measuring. The write above is already closed.
Runtime.getRuntime().halt(0);
