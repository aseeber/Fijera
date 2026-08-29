// What every one of Fiji's ij1-backed menu rows actually changes, against two
// specimens chosen to disagree. The effect reference of ADR 0014.
//
// Run inside Fiji (docs/agents/measuring.md technique 1), through the launcher that holds the
// `fiji-session` lock -- two of these on one output file produce a table that looks complete
// (#61), and the lock is what makes the second one refuse instead. **Twice, once per specimen,
// and then join** (#185):
//   python tools/fiji_locks.py --launch tools/command_effects.js --env PYFIJI_CEF_SPECIMEN=a
//   python tools/fiji_locks.py --launch tools/command_effects.js --env PYFIJI_CEF_SPECIMEN=b
//   python tools/command_effects_join.py --write
//
// Sibling of `command_inventory.js`, which it extends: the inventory says what the
// rows *are*, this says what they *do*. Every row runs against an 8-bit odd-count
// square stack and a 16-bit even-count non-square one, and an observable identical
// on both is **invariant** — its evidence is this file. One that differs is
// specimen-dependent and owes a purpose-built reference. That is the whole decision
// of ADR 0014, and this script is the instrument.
//
// ONE SPECIMEN PER LAUNCH, BECAUSE THE COMPARISON MOVED TWO VARIABLES AT ONCE
// ---------------------------------------------------------------------------
// Until #185 this script drove specimen a and then specimen b for each row **in one JVM**. So
// pass a was that row's first invocation there and pass b its second, and a row with any
// first-invocation-only effect -- a singleton dialog already open, a preference key already
// created, a static cache already filled -- was tiered on the invocation count rather than on
// the specimens. #163 screened the committed table and found **nine such tiers plus one
// contaminated cell**; eight of the nine were one missing branch in `closeEverything`, which is
// now there. ADR 0014's #163 section carries the ruling and `tools/run_order_tiers.py` is the
// standing screen.
//
// The fix is structural rather than a longer reset, and that is the part worth keeping: with one
// specimen per launch and an identical row order, **every pass is its row's first invocation by
// construction**, so no branch and no list of plugin statics is needed for the general case, and
// whatever contamination an earlier row leaves lands the same way on both launches and cancels
// in the comparison. It also reaches the two rows no bounded reset could -- `Point Tool...`'s
// static preference cache and `Image Calculator...`'s four private statics.
//
// What it does NOT fix is said out loud in `run_order_tiers.py`'s closing paragraph: a row whose
// first-invocation effect an *earlier* row had already spent shows nothing on either launch, so
// its tier is honest and its cell still understates what a click does.
//
// So this launch records ONE HALF of every row and derives nothing across the two. The tier, the
// union and the `after_*` columns are `tools/command_effects_join.py`'s, and the committed
// `docs/wayfinder/command-effects.tsv` is what it writes -- same 17 columns, same encoding, so
// every reader in this repo is untouched and the re-take's diff is a diff of measurements.
//
// TWO OF THE TICKET'S PREMISES WERE WRONG, AND BOTH MOVE A NUMBER
// ---------------------------------------------------------------
// **422 labels, not 436 rows.** `Menus.getCommands()` is keyed by *label*, and
// `Executer.runCommand` looks the label up in it — so two menu paths sharing a label
// are one command, and running it twice measures the same thing twice. 14 labels sit
// at two paths: 12 of them are the image right-click menu repeating a `Plugins`,
// `Image` or `Edit` row, and `Plugin`/`Plugin Filter`/`Plugin Frame`/`Plugin Tool`
// appear in both `Plugins > New` and `Help > Examples > Java`. The `paths` column
// carries every path a label was found at, so nothing is lost.
//
// **`Help > Update ImageJ...` is a second irreducible row.** Under macro options
// `ImageJ_Updater.showDialog` is not shown, `wasCanceled()` is false and
// `getNextChoice()` returns `versions[0]` — so the row downloads a jar,
// **`Prefs.savePreferences()`** (ImageJ_Updater.java:78), **overwrites the running
// `ij-1.54p.jar` in the team's Fiji** (`saveJar`, :80) and then `System.exit(0)`
// (:87). That is three of this repo's standing disciplines in one click: the
// byte-for-byte preferences check every reference here rests on, the fidelity target
// itself, and the run. It keeps its jar's *filename* while changing its contents,
// which is the kind of damage nothing downstream would notice. Excluded beside
// `Quit`, so **420 rows run**. `Refresh Menus` is the same class at `arg=menus` and
// takes the `updateMenus()` early return, so it stays.
//
// A corollary that looked like a guarantee and was not, which is worth keeping as a
// worked example of a reading that measurement overturned.
// `Prefs.savePreferences()` has exactly **two** call sites in the whole v1.54p tree —
// `ImageJ.quit()` (`:864`) and `ImageJ_Updater` (`:78`) — so with `Quit` and
// `Update ImageJ...` excluded and the exit through `Runtime.getRuntime().halt(0)`, a
// rewrite of `IJ_Prefs.txt` looked unreachable. **`Edit > Options > Reset... ` breaks
// it**, not by writing the file but by *arming* a flag that any other exit path fires;
// see `excluded()`. `halt(0)` protects the path this script controls and no other. So
// the backup-and-verify around every launch is the assertion, not the precaution — it
// is what caught this.
//
// THE DOOR: `IJ.run(label, options)`, AND WHY IT IS SAFE HERE
// -----------------------------------------------------------
// `IJ.run` is the macro layer's own entry point, and the macro layer is the thing
// that legitimately suppresses dialogs: it sets `Macro.setOptions` for the calling
// thread, renames the thread `Run$_*` (which is what `Macro.getOptions()` tests,
// Macro.java:89), sets `macroRunning` — which is what stops `ImageWindow.close()`
// prompting to save (ImageWindow.java:426) — and then runs `Executer` on *this*
// thread rather than a new one (IJ.java:325-326). So the command is joinable and can
// be timed out.
//
// Its one hazard is `convert()` (IJ.java:343), a 53-entry rename table that would
// silently redirect a row to a different command. **It rewrites none of the 422**:
// every key is an old name and 52 of the 53 targets are current menu labels. So one
// door serves every row, with no per-row branching and no reflection.
//
// FOUR HAZARDS, EACH ANSWERED
// ---------------------------
// **Dialogs.** Macro options are necessary and not sufficient. `GenericDialog.show`
// does `dispose()` under them and every `getNext*` reads the options string
// (GenericDialog.java:1509-1512), so ~200 dialogs never appear. But
// `OpenDialog(title, defaultDir, defaultName)` checks only a *title*-keyed option and
// has **no `path=` fallback** (OpenDialog.java:64-77), `DirectoryChooser` the same,
// and `YesNoCancelDialog` has no macro escape at all — `Analyzer`, `TextWindow`,
// `RoiManager`, `ThresholdAdjuster`, `Histogram` and `NextImageOpener` all reach one.
// So an always-on daemon **dismisser** polls `java.awt.Window.getWindows()`, records
// each showing `Dialog` and cancels it through its own Cancel button, per
// measuring.md's modal-dialog recipe: `dispose()` alone leaves the command believing
// it was OK'd. It runs for the whole launch, not just during a command, because the
// *precondition reset* closes a Results window and that alone prompts.
//
// This turns a hang into a measurement, which is a better outcome than ADR 0014
// expected: a row whose only effect is a message dialog now records
// `dlg=MessageDialog"About ImageJ"` instead of timing out.
//
// **AND AN ALWAYS-ON DAEMON IS AN INVISIBLE PRECONDITION OF EVERY ROW AFTER IT** (#177).
// `Window.dispose()` off the EDT is an `invokeAndWait`, so until #177 the sweep thread
// parked itself in the walk's one Swing `JFileChooser` at corpus row 340 and never swept
// again — for the remaining **84 rows** of every launch. Nothing said so: the rows after it
// record `-` and a plausible `ms`, which is ADR 0014's fifteenth caution one layer up, about
// the instrument rather than about a command. See `hideDialog`, and `tools/settle_and_sweep.py`
// for the witness. **The committed halves of `command-effects.tsv` were all taken with the
// defect live, so this file is now AHEAD OF ITS TABLE**; the two fixes are measured on their own
// rows and the re-take of both halves is its own ticket, the way #163 ruled a cause and left the
// re-take to #185.
//
// **A hang looks exactly like a slow run.** Per-command timeout, flush per row, and
// **resume**: a launch reads back the rows already in the TSV and skips them, so a
// watchdog halt costs one row rather than the run. That is what makes the 600 s
// daemon watchdog survivable.
//
// **Sequencing.** The precondition is re-established from scratch before every row,
// including wiping and rewriting the working directory, so `Close All`, `Revert` and
// `Save` disturb nothing but themselves.
//
// **Redaction.** This runs commands that touch the filesystem, so titles, the Log,
// image properties, `FileInfo`, preference values and dialog messages can all carry
// paths. Redaction is in the generator, per column: the working directory becomes
// `<tmp>`, the repo `<repo>`, the Fiji install `<fiji>` and the user's home `<home>` —
// and **naming the root is not enough**, which the first sweep of the output proved
// twice. See `path()`.
//
// THE OBSERVABLE, THE EFFECT, AND WHY THEY ARE NOT THE SAME COLUMN
// -----------------------------------------------------------------
// A first pass over twelve rows classified **every one of them** specimen-dependent,
// including `Edit > Undo` and `File > Open...`, which cannot be. Three of the causes
// were the instrument and one was a real distinction the ticket had not drawn.
//
// **A before-value belongs to the precondition, not to the effect.** `Open...` changes
// the front image from the specimen to `o.tif`, so every front-image field reads
// `64>8` on one pass and `96>8` on the other — the *after* values agree exactly and
// only the *before* values differ, because the precondition differs by construction.
// Comparing full diffs therefore reports "specimen-dependent" for every row that
// touches the front image at all, which is nearly all of them, and the tier
// discriminates nothing. So there are two columns per pass and they have different
// jobs: **`obs`** is the observable, the readable diff `field=before>after`, and it is
// what PyFiji is asserted against; **`after`** is the observable's *after-side* alone,
// `field=after`, and it is what the tier compares. `Edit > Selection > Select None` then
// reads `img.roi=none` on both and is invariant, while `Edit > Invert` reads two
// different pixel digests and is not.
//
// The column is `after`, not `eff`: in CONTEXT.md's glossary an **effect** is
// *everything* a command changes and an **observable** is the part of it this reference
// can see, so a column called `eff` would name the broadest thing in the vocabulary
// while holding the narrowest projection of it.
//
// **`.recent.command*` is the harness watching itself.** Fiji installs a
// `CommandListener` that writes the command just run into the preferences, so every
// single row shows a `prefs` diff whose *value* is the previous row's label — that is,
// a function of run order, and different between the two passes by definition. Those
// keys are dropped from the preferences dump and counted in the env table. Nothing else
// is dropped: the 12 rows that write a real preference still show it, named.
//
// **A window's location is preference-mediated, and resetting the class's statics does
// not fix it.** `ImageWindow` cascades from `xbase`/`count`/`xloc`/`yloc`
// (ImageWindow.java:41-45, :212), so the four statics are reset by reflection before
// every row. That was not enough, and measuring is what said so: the same command still
// landed its output 24,32 px further on every pass. The base is not a static —
// `setLocationAndSize` reads `Prefs.getLocation("image.loc")` (:164) and
// `ImageWindow.close()` **writes it back** (:458), so the position of the last window to
// close becomes the origin of the next one, through the preferences. A four-pass probe
// showed `xbase` tracking it exactly: 1552 → 1576 → 1600 → 1624.
//
// So `image.loc` is pinned to a fixed point before every row. The point is not invented:
// one calibration window is opened with the key *removed*, which sends
// `setLocationAndSize` down its `loc==null` branch to derive a base from the ImageJ
// frame, and whatever ij1 puts there is frozen and reused. That is what lets
// `Window > Cascade` show up as an effect rather than drown in drift.
//
// TWO CONTROLS, ANSWERING DIFFERENT QUESTIONS
// --------------------------------------------
// `<no command>` runs the precondition and nothing else: whatever it moves is drift in
// the reset, and every other row's observable is contaminated by exactly that much.
// `<unrecognised command>` sends a label no command table has through the whole harness
// — the `Run$_` thread, the options string, `macroRunning`, `Executer`'s dispatch chain
// and its error path — so what *it* records is the harness's own footprint, made
// visible instead of assumed absent. measuring.md: sample a change with a control, or
// the reading says nothing.
//
// ONE DESIGN CHOICE THAT REMOVES A WHOLE CLASS OF FALSE DIVERGENCE
// ----------------------------------------------------------------
// Both specimens are opened from a file named `s.tif` in the *same* directory, one
// pass after the other. If they were `a.tif` and `b.tif`, every observable carrying a
// title — a new window's name, a Log line, a dialog message — would differ between
// the passes for a naming reason, and `Image > Duplicate...` would read as
// specimen-dependent because its output is called `a-1.tif` on one pass and `b-1.tif`
// on the other. Identical names and one redacted directory make the two passes
// differ in exactly what the specimens differ in.
//
// PATHS, AND WHAT IS NOT REDACTED
// -------------------------------
// Labels are never redacted: `Start Animation [\]` contains a backslash and
// normalising slashes across every column would corrupt it into `[/]`. Nothing is
// trimmed either — ij1 disambiguates duplicate labels with a *trailing space*.
//
// A SECOND ENTRY, FOR THE OTHER ARM OF THE FORK (#155)
// ----------------------------------------------------
// This file has two entries and takes whichever one the run directory asks for. Without
// `redrive.txt` it is the reference generator it has always been: 424 rows, two controls,
// `command-effects.tsv`. **With `redrive.txt` present it re-drives a named row list into
// `recorded-defaults.tsv` and then `halt`s**, so not one statement of the reference walk runs
// and `command-effects.tsv` — opened in append mode above — never gains a row.
//
// The reason for a second entry here rather than a second script is that the two tables have to
// be **diffable**. What #155 asks is whether a row's committed cell also describes a click, and
// the answer is a comparison between two observables; a copy of `snapshot`, `compare` and
// `reset` in another file would make that comparison a diff between two implementations of the
// observable rather than between two measurements. `tools/command_survey.py` reimplements
// `snapshot()` in Python for its `--compare` and is explicit about paying that price; here it
// need not be paid at all.
//
// What the second entry adds is two passes per row. `recordPass` runs the row with a real
// `Recorder` and reads back the macro ij1 wrote, which *is* the arguments a default-accepting
// click supplies — see that function for the three things it takes to get the answer out and for
// the one clause of #155's premise that turns out to be wrong. `measure` then re-drives with
// `OPTIONS` plus those arguments, so exactly one variable moves against the committed cell.
//
// `tools/recorded_defaults.py` is the other half: it writes the plan (a query, never a hand-typed
// list), reads the table back, rules per row, and re-derives every recorded options string
// offline so the extraction has two implementations rather than one.

var System = Java.type("java.lang.System");
var Runtime = Java.type("java.lang.Runtime");
var Thread = Java.type("java.lang.Thread");
var JString = Java.type("java.lang.String");
var Integer = Java.type("java.lang.Integer");
var File = Java.type("java.io.File");
var FileInputStream = Java.type("java.io.FileInputStream");
var FileOutputStream = Java.type("java.io.FileOutputStream");
var OutputStreamWriter = Java.type("java.io.OutputStreamWriter");
var StringWriter = Java.type("java.io.StringWriter");
var PrintWriter = Java.type("java.io.PrintWriter");
var BufferedReader = Java.type("java.io.BufferedReader");
var InputStreamReader = Java.type("java.io.InputStreamReader");
var MessageDigest = Java.type("java.security.MessageDigest");
var ByteBuffer = Java.type("java.nio.ByteBuffer");
var ByteArray = Java.type("byte[]");
var CowList = Java.type("java.util.concurrent.CopyOnWriteArrayList");
var AwtMenu = Java.type("java.awt.Menu");
var Dialog = Java.type("java.awt.Dialog");
var Container = Java.type("java.awt.Container");
var AwtWindow = Java.type("java.awt.Window");
var AwtButton = Java.type("java.awt.Button");
var FileDialog = Java.type("java.awt.FileDialog");
var EventQueue = Java.type("java.awt.EventQueue");
var ActionEvent = Java.type("java.awt.event.ActionEvent");
var Color = Java.type("java.awt.Color");
var IndexColorModel = Java.type("java.awt.image.IndexColorModel");
// #156's `sysclip` key. Read-only: the OS clipboard is never written, because setting a known
// value here would clobber whatever the operator had copied, every run.
var Toolkit = Java.type("java.awt.Toolkit");
var BufferedImage = Java.type("java.awt.image.BufferedImage");

var IJ = Java.type("ij.IJ");
var Menus = Java.type("ij.Menus");
var Prefs = Java.type("ij.Prefs");
var Undo = Java.type("ij.Undo");
var WindowManager = Java.type("ij.WindowManager");
var ImagePlus = Java.type("ij.ImagePlus");
var ImageStack = Java.type("ij.ImageStack");
var Macro = Java.type("ij.Macro");
var ByteProcessor = Java.type("ij.process.ByteProcessor");
var ShortProcessor = Java.type("ij.process.ShortProcessor");
var ImageProcessor = Java.type("ij.process.ImageProcessor");
var Roi = Java.type("ij.gui.Roi");
var Overlay = Java.type("ij.gui.Overlay");
var Toolbar = Java.type("ij.gui.Toolbar");
var PlugInFrame = Java.type("ij.plugin.frame.PlugInFrame");
var PlugInDialog = Java.type("ij.plugin.frame.PlugInDialog");
var TextWindow = Java.type("ij.text.TextWindow");
var ResultsTable = Java.type("ij.measure.ResultsTable");
var Analyzer = Java.type("ij.plugin.filter.Analyzer");
var FileSaver = Java.type("ij.io.FileSaver");
// #155's instrument. A `PlugInFrame`, which is the whole reason that ticket is a launch and
// not a `jjs` round -- and it has to be a real instance rather than the two public statics,
// because `Recorder.saveCommand` nulls `commandOptions` on its way out (`Recorder.java:684`,
// outside the `recordingEnabled()` guard) and the *textArea* is the only place the answer
// survives the call. See `recordPass`.
var Recorder = Java.type("ij.plugin.frame.Recorder");

// ---------------------------------------------------------------- configuration
var REPO = "F:/PyFiji";

// THE OUTPUT DIRECTORY IS PER RUN, AND THAT IS #61's FIX RATHER THAN A TIDINESS CHANGE.
// `OUT` used to be the constant `REPO + "/build/cef"`, so two runs shared one TSV, one working
// directory and one pristine copy -- and #61 measured what that costs: both truncate at start,
// both append, and the committed file ends up with the new header above the *previous* run's
// rows. Every row agreed with itself.
//
// `PYFIJI_RUN_DIR` comes from `tools/fiji_locks.py --launch`, which also holds the `fiji-session`
// lock. Two defences, deliberately, because they fail differently: the lock makes a second run
// **refuse**, and the per-run directory makes a second run that somehow started **harmless**.
// A `-D` cannot carry this path (the launcher swallowed one whose value was absolute, see
// `prefs_reference.js`); the environment goes through untouched.
//
// The fallback is the old constant, so a hand-run still works -- and it is the only path two runs
// can collide on, which is why the launcher is now what every docstring here names.
var RUN_DIR = System.getenv("PYFIJI_RUN_DIR");
var OUT = (RUN_DIR !== null && String(RUN_DIR).length > 0)
        ? String(RUN_DIR) + "/cef"      // per run: build/runs/fiji-session-<pid>/cef
        : REPO + "/build/cef";          // deliberately dull: see OPTIONS below
var W = OUT + "/w";                     // the working directory, redacted to <tmp>
var PRIS = OUT + "/pristine";           // written once, never touched by a command

// ONE SPECIMEN PER LAUNCH, AND THAT IS #185's WHOLE CHANGE.
// This sweep used to drive specimen a and then specimen b for each row, in one JVM. So pass a
// was the row's FIRST invocation there and pass b its SECOND, and the two passes differed in
// the specimen *and* in the invocation count -- a comparison of two things at once. #163
// screened the committed table for what that cost and found nine tiers that are not readings
// of the specimens at all, plus one contaminated cell; ADR 0014's #163 section carries the
// ruling. Each specimen now gets its own launch with an identical row order, so **every pass
// is its row's first invocation by construction**, and cross-row contamination lands the same
// way on both launches and cancels in the comparison.
//
// The variable is required rather than defaulted: a launch that does not say which specimen it
// drives would write a table nothing can attribute, which is worse than refusing.
var SPECIMEN = System.getenv("PYFIJI_CEF_SPECIMEN");
SPECIMEN = (SPECIMEN === null || String(SPECIMEN).length === 0) ? null : String(SPECIMEN);
if (SPECIMEN !== null && SPECIMEN !== "a" && SPECIMEN !== "b")
    throw new java.lang.RuntimeException("PYFIJI_CEF_SPECIMEN is '" + SPECIMEN +
        "'; it must be 'a' or 'b'. A typo must not name a table.");

// One table per specimen, and the join is a Python reader (`tools/command_effects_join.py`).
// The name carries the specimen because the resume block below keys on the file: two launches
// sharing one path is #61's failure, and here it would also merge two specimens' rows under
// one label.
//
// SPELLED OUT, NOT COMPOSED, and the census is why. `tools/session_witness.py` attributes a
// committed table to an instrument by scanning the instrument's source for the table's *name*,
// so `OUT + "/command-effects." + SPECIMEN + ".tsv"` is invisible to it -- and a committed table
// no instrument names is one that census cannot classify. It reported exactly that: it found the
// two env tables, whose names are literals a few hundred lines down, and not these two. The
// re-drive block spells both of its names for the same reason.
var TSV = OUT + "/" + (SPECIMEN === "a" ? "command-effects.a.tsv"
                     : SPECIMEN === "b" ? "command-effects.b.tsv"
                     : "command-effects.unset.tsv");
// Optional: one label per line, a smoke subset. `PYFIJI_CEF_ONLY` exists because the run
// directory is keyed on the launching pid, so there is no path a caller can plant a file at
// *before* the launch that creates it -- and a subset that cannot be chosen in advance cannot
// be used to check the harness before spending an hour on a full sweep. #185 used it to prove
// the two-launch join reproduces the committed table on ten rows first.
var ONLY_ENV = System.getenv("PYFIJI_CEF_ONLY");
var ONLY = (ONLY_ENV !== null && String(ONLY_ENV).length > 0)
         ? String(ONLY_ENV)
         : OUT + "/only.txt";

// THE FIFTH DOOR, AND IT WAS GREPPABLE ALL ALONG (#176)
// ----------------------------------------------------
// `tools/outside_jvm.py` derives the population of rows whose effect leaves the JVM from five
// named APIs -- process, desktop, clipboard, printer, network -- and declares a **fifth door out
// of reach**: a write to a file outside `W`, on the grounds that *"every writer in ij1 looks like
// every other writer; what differs is the destination, which is a runtime value"*. That sentence
// is true about the *writer* and it is what made the whole door look unqueryable. Two answers
// followed from asking the same question about the *destination* instead, and this block is the
// second of them.
//
// The first is static and costs no launch: a destination is a runtime value, but the **expression
// that produces it** is not. `IJ.getDirectory(key)` (`IJ.java:1865-1913`) has fourteen literal
// keys and every one of them names a fixed place; `Prefs.getImageJDir`, `Prefs.getPrefsDir`,
// `Prefs.getHomeDir`, `Menus.getPlugInsPath` and `Menus.getMacrosPath` are the same thing spelled
// shorter. So the query is a **conjunction** -- a class that contains a writer *and* one of those
// accessors -- and over the pinned 1.54p tree it is eight classes. `tools/write_census.py --scan`
// re-derives it. What makes that worth having rather than clever is where it lands: it finds
// `ij.plugin.URLOpener`, which is `Cache Sample Images `, which is the standing instance
// `outside_jvm.py` says no query can see.
//
// The second is this: an oracle that does not have to be right about ij1 at all, because it asks
// the **JVM** what got written. `SecurityManager.checkWrite(String)` is handed the destination,
// which is the fact #156 measured its way past -- it tried `checkExec`, saw `cmd=rundll32`, and
// generalised *"the JVM's only hook names the door and never the destination"*. That
// generalisation is right for the process door and **wrong for this one**: `checkExec` gets a
// command line because that is all a command line is, and `checkWrite` gets a path.
//
// WHAT IT TOOK TO INSTALL ONE, AND BOTH FAILURES ARE THE INTERESTING PART
// ----------------------------------------------------------------------
// **A Nashorn adapter cannot be a SecurityManager.** `Java.extend(java.lang.SecurityManager)` with
// a no-op `checkPermission` installs cleanly and then dies on the first check with
// `ClassCircularityError: java/lang/invoke/MethodHandle`: an adapter dispatch needs MethodHandle,
// loading MethodHandle needs a permission check, and the check needs the adapter. Warming every
// override before installing does fix it -- measured -- but it fixes the wrong problem, because
// **an adapter puts a JS call on every permission check the JVM makes, from every thread.** Every
// `System.getProperty`, every `setAccessible`, every class load, concurrently on the EDT and the
// command thread. That is a re-entrancy hazard in Nashorn and a per-row cost nobody can bound.
//
// So the recorder is a **real Java class, compiled at run time by javassist**, which is on Fiji's
// own classpath because `ij1-patcher` uses it in every launch. `checkPermission` is an empty
// method, so no policy is consulted and nothing is denied; `checkWrite` and `checkDelete` append
// one line to a static `Vector`. Nothing on the hot path is JS.
//
// FOUR THINGS MEASURED ON RUNG 3 BEFORE THIS COST A LAUNCH
// -------------------------------------------------------
//   * `checkWrite` reports the destination for a stream, and `mkdir`, `renameTo` and `delete` all
//     surface too -- a rename as a write on **both** paths plus a delete on the old one.
//   * `Thread.currentThread().getName()` inside the check is the attribution. `runCommand` names
//     the command's thread `Run$_cef` and `main` is blocked in `th.join` for the whole of it, so a
//     write on `main` during the armed window would be a finding about the harness.
//   * **The manager is geometrically transparent.** Under a SecurityManager AWT adds a warning
//     banner to any window whose caller lacks `AWTPermission("showWindowWithoutWarningBanner")`,
//     and a banner would move every geometry cell in this repo. With `checkPermission` empty,
//     `checkTopLevelWindow` returns true, `getWarningString()` stays null, and a shown `Frame`
//     measured the same bounds, the same insets and the same child bounds either way. The control
//     is repeated here against ij1's own main window, in the env table.
//   * **A relative path arrives unresolved.** `new FileOutputStream("x.txt")` reports `x.txt`, not
//     `<cwd>/x.txt` -- which is exactly the shape #174's `null` directory produces, so
//     `<relative>` was its own bucket in the first draft. It is now a counted COLUMN and the
//     path is resolved before it is bucketed, because a relative root turned out to break the
//     bucketing outright -- see `absolutise` below and measuring.md's hazard.
//
// AND THE REDACTION IS TIGHTER HERE THAN ANYWHERE ELSE IN THIS FILE, ON PURPOSE
// ----------------------------------------------------------------------------
// `path()` collapses a `<home>` subpath to its root because a leaf under a person's home says
// everything (see its own header). A write census cannot use `path()` and then classify, because
// the classification is exactly what the collapse destroys -- so it classifies **first**, against
// the roots ij1 itself names, and only then decides whether the leaf may be spelled. Under
// `<fiji>`, `<samples>`, `<plugins>`, `<macros>`, `<luts>`, `<prefs>`, `<temp>`, `<repo>`,
// `<tmp>` and `<harness>` it may; under `<home>`, `<downloads>`, `<image>`, `<file>`
// and `<elsewhere>` the row gets a count and no name. `<image>` and `<file>` are
// `OpenDialog`'s remembered directories, which is the last thing this person opened.
var WRITES_ENV = System.getenv("PYFIJI_CEF_WRITES");
if (WRITES_ENV !== null && String(WRITES_ENV).length > 0
        && String(WRITES_ENV) !== "0" && String(WRITES_ENV) !== "1")
    throw new java.lang.RuntimeException("PYFIJI_CEF_WRITES is '" + WRITES_ENV +
        "'; it must be '0' or '1'. An unrecognised value must not read as off, because the " +
        "census it silences is the only thing that would have said so.");
var WRITES = (WRITES_ENV !== null && String(WRITES_ENV) === "1");
// Spelled out, not composed: `tools/session_witness.py` attributes a committed table to an
// instrument by scanning for the table's name, and a composed one is invisible to it.
var WRITES_TSV = OUT + "/write-census.tsv";
var SAMPLES_TSV = OUT + "/samples-cache.tsv";

var WATCHDOG_MS = 3300000;              // 55 min; a halt here is survivable, see resume
var CMD_TIMEOUT_MS = 300000;            // 5 min per command: `Cache Sample Images ` downloads
                                       // all 36 samples, so a generous ceiling is cheaper
                                       // than a halt-and-resume on a row that is merely slow
// THE SETTLE IS A CONDITION NOW, NOT A CONSTANT, AND 60 ms WAS SHORT BY A FACTOR OF FIVE (#177).
// It used to be `drainEdt(); sleep(SETTLE_MS); drainEdt()` with `SETTLE_MS = 60`. A row whose work
// runs on a thread it started is finished before its effect exists: `SimpleCommands.showFonts`
// (`:64-69`) does `new Thread(...).start()` and returns in 1-3 ms, and the window arrives
// **264, 270 and 298 ms later** on three measured drives (`tools/dismiss_probe.js`). So the
// reference recorded `-` for `Edit > Options > Fonts...` in four of six runs and its box in two --
// a coin flip, not a reading.
//
// The rule, stated once for the whole harness rather than per row: wait until the three things
// that can still move have stopped moving -- the non-image window COUNT (a count, so a window
// whose title ticks does not defeat it), the number of showing `Dialog`s, and the dismisser's
// sighting count -- for SETTLE_STABLE consecutive samples, bounded by SETTLE_DEADLINE_MS.
// `drainEdt` is the fourth term and runs every sample, which is what makes this the shape
// `drainEdt`'s own latch already had.
//
// Priced, because it runs on all 424 rows: a quiet row settles in 135-140 ms over 4 samples
// (measured, `Select None` twice), against 60 ms before -- about +33 s per launch. `Fonts...`
// settles in 492-510 ms over 6-7 samples and records `dlg=NonBlockingGenericDialog[Fonts]` three
// times out of three.
var SETTLE_DEADLINE_MS = 3000;          // ceiling: a row that never quiets costs 3 s, not the run
var SETTLE_STABLE = 3;                  // consecutive identical samples that count as quiet
var SETTLE_INTERVAL_MS = 40;            // between samples; 3 x 40 is the floor, plus drainEdt
var CLOSE_MS = 4000;                    // per window in the reset; see closeBounded
var SYSCLIP_TRIES = 3;                  // reads of the OS clipboard before giving up (#178)
var SYSCLIP_RETRY_MS = 30;              // between them; a foreign process holds it for ms
// A read of the OS clipboard that lost a race to a foreign process, and one that lost all
// SYSCLIP_TRIES of them. Counted rather than spelled into the cell, because a cell is a state
// and a retry is instrument health -- #177's rule, and #178 found the cell that broke it.
var sysclipRetries = 0, sysclipGaveUp = 0;

// The one options string every row gets. It must be non-empty, or `Macro.setOptions`
// removes the thread's entry and `getOptions()` returns null — which is the whole
// dialog suppression. `path=` is what `OpenDialog`'s two-argument constructor and
// `SaveDialog.isMacro()` fall back to (OpenDialog.java:38, SaveDialog.java:63).
//
// The value is chosen, not convenient. measuring.md: "A bare substring test in an
// options parser will fire on your filter" — `FolderOpener.setOptions` computes
// `openAsVirtualStack` from `options.contains("virtual") || options.contains("use")`
// over the *whole* string. There are **123** such sniffed tokens across ij1, and they
// include `"z"`, `"1"`, `"no"`, `"row"`, `"open"` and `"save"`, so most paths trip
// something. `F:/PyFiji/build/cef/w/o.tif` trips **none of the 123**. Do not make
// this directory more readable without re-running that check.
//
// AND IT IS A FORK, NOT ONLY A SUPPRESSION (#144)
// ----------------------------------------------
// Non-empty options is what makes `Macro.getOptions()` answer, and a **click** gets null there
// (`Executer.java:47` names its thread after the command; `Macro.java:86-95` gates on that name).
// So every cell in `command-effects.tsv` is evidence about **one arm**, and `docs/wayfinder/
// macro-fork.tsv` says which arm per row: **174 of the 424 rows record one arm of two.**
//
// The arm is a real click's, which is why this door is still the right one. Six of
// `GenericDialog`'s seven readers pass the widget's own text as `Macro.getValue`'s default, so an
// absent key *is* a click on OK. Two things it is not free for, and both are named here rather
// than only in the findings doc, because this is the line a reader arrives at:
//
//   * `getNextBoolean` (`GenericDialog.java:1340-1354`) reads `cb.getState()` and **discards it**,
//     answering `isMatch(options, key+" ")`. `isMatch` skips a position preceded by `=`, so no key
//     of this string can match: **every checkbox of every dialog in this run read false.**
//   * `IJ.setupDialog` (`IJ.java:1268-1285`) returns `flags` without `DOES_STACKS`, so all 78 rows
//     that reach it were measured processing **one plane of a stack**. That is the "No" answer
//     exactly — the same `return flags` a user clicking No reaches — and adding `stack` to this
//     string is the "Yes" answer, because ij1 records a Yes as `Recorder.recordOption("stack")`.
//
// Anything measuring the other arms re-drives a **named row list** and appends; it does not re-run
// these 424. That is #155.
var OPTIONS = "path=" + W + "/o.tif";

// Keyed on class and argument rather than on label, because the labels are generic:
// `Image`, `Plugins`, `Macros`, `LUTs`, `ImageJ`, `temp`, `Home` and `Help` would all
// be ambiguous, and a NO INSTRUMENT set matched by label is a set that silently
// grows. `SimpleCommands`' seven `showdir*` rows spawn a Windows file browser and
// `BrowserLauncher`'s five spawn a browser: the effect is outside what this can see,
// and returning "nothing moved" with a full precondition is indistinguishable from a
// row that genuinely does nothing. Their observable is still recorded — the outcome
// names the gap, it does not remove the row.
function noInstrument(klass, arg) {
    if (klass === "ij.plugin.BrowserLauncher") return true;
    if (klass === "ij.plugin.SimpleCommands" && arg.indexOf("showdir") === 0) return true;
    return false;
}

// Four rows are irreducible. Two were found by reading and two by running.
//
// `Quit` ends the JVM. `Update ImageJ...` is `ImageJ_Updater` at the empty argument
// (`Refresh Menus` is the same class at `arg=menus` and is not excluded).
//
// **`Print...` is excluded on a fidelity argument, not only a safety one.**
// `Printer.print()` reads `if (IJ.macroRunning() || pj.printDialog())`
// (Printer.java:73) — so the very door that suppresses dialogs *removes the
// confirmation a click gets*, and `pj.print()` then submits a job to whatever printer
// is configured. Measuring it would measure something no user of the menu can
// experience, on shared hardware. Observed: it did not return, because the native
// "Save Print Output As" dialog a print-to-PDF driver puts up is not a
// `java.awt.Window` and so is invisible to the dismisser — the one modal surface in
// the tree that this instrument cannot reach.
function excluded(klass, arg) {
    if (klass === "ij.plugin.Commands" && arg === "quit")
        return "ends the JVM";
    if (klass === "ij.plugin.ImageJ_Updater" && arg === "")
        return "rewrites IJ_Prefs.txt, overwrites the running ij-1.54p.jar, then System.exit(0)";
    // Found by running it, and it contradicts what this file said before. The header
    // used to argue `Reset...` was harmless because `Prefs.resetPreferences()` only sets
    // a flag consumed *inside* `savePreferences()`, which `halt(0)` bypasses. That is
    // true and it is not enough: the flag survives, and **any other exit path detonates
    // it**. `ImageJ.windowClosing` calls `quit()` (`:665-669`) and `quit()` calls
    // `savePreferences()` (`:864`), which with the flag set does `f.delete()`
    // (Prefs.java:527-531). A later row killed the JVM through that path and
    // `~/.imagej/IJ_Prefs.txt` was gone — the file every reference in this repo rests on.
    //
    // Its recorded observable was `-`. **Nothing moved.** That is ADR 0014's fifteenth
    // caution in its purest form: an effect with no observable reads as a no-op, and
    // this one arms the destruction of the measurement's own foundation. It is the best
    // argument in the run for why `NO INSTRUMENT` has to be a published outcome, and for
    // why the backup-and-verify is the assertion rather than the precaution.
    if (klass === "ij.plugin.Options" && arg === "reset")
        return "sets Prefs.resetPreferences(), and any exit path other than halt(0) then " +
               "deletes ~/.imagej/IJ_Prefs.txt; its observable is empty, so it reads as a no-op";
    if (klass === "ij.plugin.filter.Printer" && arg === "print")
        return "IJ.macroRunning() bypasses the print dialog (Printer.java:73), so this " +
               "door submits a job a click would let you cancel; and its native save " +
               "dialog is not a java.awt.Window, so the dismisser cannot see it";
    return null;
}

new File(OUT).mkdirs();
new File(W).mkdirs();
new File(PRIS).mkdirs();

// ---------------------------------------------------------------- step log
var logw = new OutputStreamWriter(new FileOutputStream(OUT + "/command-effects-log.txt", true), "UTF-8");
var step = 0;
var stepLabel = "(startup)";
function say(msg) {
    step++;
    logw.write("[" + step + "] " + msg + "\n");
    logw.flush();           // a throw after this must not lose the line
    print("[" + step + "] " + msg);
}
function excMsg(e) {
    try {
        if (e !== null && e.getClass !== undefined)
            return String(e.getClass().getName()) + ": " + e.getMessage();
    } catch (ignored) {}
    return String(e);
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
        logw.write("WATCHDOG: overran " + WATCHDOG_MS + " ms at step " + step +
                   ", row " + stepLabel + "\n");
        logw.flush();
    } catch (e) {}
    Runtime.getRuntime().halt(3);
});
watchdog.setDaemon(true);
watchdog.start();

// ---------------------------------------------------------------- redaction
var FIJI_DIR = "";
var HOME = "";
try { FIJI_DIR = String(IJ.getDirectory("imagej")).replace(/\\/g, "/").replace(/\/$/, ""); } catch (e) {}
try { HOME = String(System.getProperty("user.home")).replace(/\\/g, "/"); } catch (e) {}

// Longest first: `W` is inside `OUT` is inside `REPO`. `split().join()` rather than a
// regex, so a directory name holding a regex metacharacter cannot silently fail to
// redact. Applied only to columns that can hold a path, never to a label.
//
// NAMING THE ROOT IS NOT ENOUGH, AND THE FIRST SWEEP PROVED IT
// -----------------------------------------------------------
// Prefix substitution alone let a project name and a compound name through, twice:
//
//   File ▸ Import ▸ AVI...      the Log carried `java.io.FileNotFoundException:` and
//                               `OpenDialog`'s remembered directory, which is the last
//                               file this person opened
//   File ▸ Save As ▸ Image Sequence...   the same directory, this time inside a
//                               *preference value* the command wrote
//
// Both read `<home>/<a user folder>/<project> <dose> <compound> - vid1...`: the root was
// named and the leaf still said everything. And no punctuation terminator is safe,
// because those names contain `(`, `)`, `[` and spaces. So **the home subpath is
// collapsed to the end of its line**, and any path still absolute after the known roots
// have been named — a company drive, a UNC share — becomes `<elsewhere>` the same way.
// Losing the tail of a stack trace is the right direction to fail in.
//
// A URL is deliberately left alone: `http://imagej.net/images/blobs.gif` is what
// `URLOpener` fetches and is the row's whole behaviour. That is why the drive-letter
// pattern requires a *single* letter not preceded by another one — in `http:/` the
// candidate `p` is preceded by `t` — and why the UNC pattern refuses a `//` preceded
// by a colon.
var collapsed = 0;

function path(s) {
    var t = String(s).replace(/\\/g, "/");
    t = t.split(W).join("<tmp>");
    t = t.split(PRIS).join("<pristine>");
    t = t.split(OUT).join("<tmp>");
    t = t.split(REPO).join("<repo>");
    if (FIJI_DIR.length > 3) t = t.split(FIJI_DIR).join("<fiji>");
    if (HOME.length > 3) t = t.split(HOME).join("<home>");
    var before = t;
    t = t.replace(/<home>\/[^\r\n]*/g, "<home>/...");
    t = t.replace(/(^|[^A-Za-z0-9])([A-Za-z]:\/)[^\r\n]*/g, "$1<elsewhere>");
    t = t.replace(/(^|[^A-Za-z0-9:])\/\/[A-Za-z0-9][^\r\n]*/g, "$1<elsewhere>");
    if (t !== before) collapsed++;
    return t;
}

// ---------------------------------------------------------------- digests
var MD = MessageDigest.getInstance("SHA-256");
function hex8(bytes) {
    var s = "";
    for (var i = 0; i < 4; i++) {
        var v = bytes[i] & 255;
        s += (v < 16 ? "0" : "") + Integer.toHexString(v);
    }
    return s;
}
function dstr(s) {
    MD.reset();
    MD.update(new JString(String(s)).getBytes("UTF-8"));
    return hex8(MD.digest());
}
// A Java primitive array to bytes. Nashorn has no way to hash a `short[]` directly,
// and `String(px)` on a 6 000-element array is both enormous and lossy for float.
function bytesOf(px) {
    var cn = String(px.getClass().getName());
    if (cn === "[B") return px;
    var n = px.length;
    var bb;
    if (cn === "[S") { bb = ByteBuffer.allocate(n * 2); bb.asShortBuffer().put(px); return bb.array(); }
    if (cn === "[I") { bb = ByteBuffer.allocate(n * 4); bb.asIntBuffer().put(px); return bb.array(); }
    if (cn === "[F") { bb = ByteBuffer.allocate(n * 4); bb.asFloatBuffer().put(px); return bb.array(); }
    return new JString("" + px).getBytes("UTF-8");
}
function dfile(f) {
    try {
        MD.reset();
        var in_ = new FileInputStream(f);
        var buf = new ByteArray(8192);
        var n = in_.read(buf);
        while (n > 0) { MD.update(buf, 0, n); n = in_.read(buf); }
        in_.close();
        return hex8(MD.digest());
    } catch (e) { return "ERR"; }
}

// ---------------------------------------------------------------- writers
// Every C0 control and DEL, not just tab/CR/LF — because two rows read a *binary* file
// as text and echoed it. `File ▸ Import ▸ Results... ` and
// `File ▸ Import ▸ Stack From List...` are handed the `path=` option like everything
// else, and it points at a TIFF, so `MM\0*` and the rest of the header arrived in a
// ResultsTable heading and a Log line — including a **vertical tab**, which
// `[\t\r\n]` does not catch and which Python's `str.splitlines()` *does* treat as a
// line break. Eight of them turned 168 rows into 176 for one reader and not another,
// which is the quiet kind of corruption: every line still had 17 columns.
//
// Not `.trim()` and nothing else: ij1 disambiguates duplicate labels with a *trailing
// space* (`Text Image... ` in Import against `Text Image...` in Save As), so trimming
// would silently merge nine distinct commands. The `paths` column names each one.
function tsv(cols) {
    var out = [];
    for (var i = 0; i < cols.length; i++)
        out.push(String(cols[i]).replace(/[\x00-\x1F\x7F]+/g, " "));
    return out.join("\t");
}
// ONE LAUNCH'S HALF OF A ROW, AND NOTHING DERIVED FROM THE OTHER HALF.
// The old header carried `tier`, `after_a` and `after_b`, all three of which are functions of
// *both* specimens -- and no JVM sees both any more. So this launch records and derives
// nothing: `tools/command_effects_join.py` reads the two tables and writes the 17-column
// `docs/wayfinder/command-effects.tsv` that every reader in this repo already knows.
//
// THREE WITNESSES TO ONE MEASUREMENT, WHICH IS WHAT REPLACES THE SECOND IMPLEMENTATION.
// #185 asked whether the JS should keep a copy of the tier logic as a cross-check on the
// Python port. It should not, because the two would compute different strings -- but the join
// still gets a check, and a better one, because these three columns are three independent
// readings of one snapshot pair:
//
//   obs        what moved, as `field=before>after` -- the human-readable diff, unchanged
//   changed    the field names, comma-joined -- `compare`'s own list, not parsed from `obs`
//   after_all  the after-value of EVERY field, in `afterSide`'s encoding
//
// The joiner asserts they agree per row per pass, so a bug in the Python parser or in this
// writer shows as a refusal rather than as a tier. `changed` is spelled out rather than left
// to be recovered from `obs` because a `prefs` delta contains both `=` and `,` and #163 was
// bitten by exactly that: `obs` is prose and must not be load-bearing for a parser.
var HEADER = ["label", "paths", "klass", "arg", "outcome",
              "pre", "ms", "obs", "changed", "after_all", "note"];

var envRows = [];
function env(what, value) { envRows.push(tsv([what, value])); }

// ---------------------------------------------------------------- resume
// A row is appended the moment both passes are done, so a halt loses at most the row
// it was on. Reading the file back is what makes a watchdog halt survivable, and it
// doubles as the mechanism for a smoke subset.
var done = {};
var doneCount = 0;
(function () {
    var f = new File(TSV);
    if (!f.exists()) return;
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(f), "UTF-8"));
    var line = br.readLine();                      // header
    line = br.readLine();
    while (line !== null) {
        var s = String(line);
        if (s.length > 0) {
            var tab = s.indexOf("\t");
            done[tab < 0 ? s : s.substring(0, tab)] = true;
            doneCount++;
        }
        line = br.readLine();
    }
    br.close();
})();
say("resuming: " + doneCount + " row(s) already recorded");

var only = null;
(function () {
    var f = new File(ONLY);
    if (!f.exists()) return;
    only = {};
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(f), "UTF-8"));
    var line = br.readLine();
    while (line !== null) {
        if (String(line).length > 0) only[String(line)] = true;
        line = br.readLine();
    }
    br.close();
    say("only.txt present: restricting the sweep");
})();

var tsvw = new OutputStreamWriter(new FileOutputStream(TSV, true), "UTF-8");
if (doneCount === 0) { tsvw.write(tsv(HEADER) + "\n"); tsvw.flush(); }
function writeRow(cols) { tsvw.write(tsv(cols) + "\n"); tsvw.flush(); }

// ---------------------------------------------------------------- the dismisser
// measuring.md's modal-dialog recipe, run as a daemon for the whole launch: poll for
// a showing `Dialog`, record it, then cancel it through its own button so ij1's
// `actionPerformed` runs. Cancel before No before OK before Yes, because a cancel
// does the least — `Plugins > Utilities > Reset...`'s dialog is the reason that order
// is not arbitrary.
// A CopyOnWriteArrayList, not a JS array: the dismisser thread writes it while the
// main thread reads and clears it, and a JS array is not thread-safe.
var dialogs = new CowList();
var watchOn = true;

var CANCEL_ORDER = ["cancel", "don't save", "no", "ok", "yes", "close"];

function findButton(c, want) {
    var kids;
    try { kids = c.getComponents(); } catch (e) { return null; }
    for (var i = 0; i < kids.length; i++) {
        var k = kids[i];
        var text = null;
        try {
            if (k instanceof AwtButton) text = String(k.getLabel());
            else if (String(k.getClass().getName()).indexOf("javax.swing.JButton") === 0)
                text = String(k.getText());
        } catch (e) {}
        if (text !== null && String(text).toLowerCase().replace(/^\s+|\s+$/g, "") === want)
            return k;
        if (k instanceof Container) {
            var found = findButton(k, want);
            if (found !== null) return found;
        }
    }
    return null;
}

function click(b) {
    var isSwing = String(b.getClass().getName()).indexOf("javax.swing.") === 0;
    // On the EDT: the command's thread is blocked inside the modal dialog's own event
    // pump, and that pump still dispatches invokeLater runnables.
    EventQueue.invokeLater(function () {
        try {
            if (isSwing) b.doClick();
            else b.dispatchEvent(new ActionEvent(b, ActionEvent.ACTION_PERFORMED,
                                                 b.getLabel()));
        } catch (e) {}
    });
}

function describe(w) {
    var cls = String(w.getClass().getSimpleName());
    var title = "";
    try { title = path(String(w.getTitle())); } catch (e) {}
    return cls + "[" + title + "]";
}

// A SWEEP THREAD MAY NOT CALL `Window.dispose()`, AND THAT COST THE REFERENCE 84 ROWS (#177).
// `Window.dispose()` off the EDT is an `EventQueue.invokeAndWait` (`Window.doDispose`,
// `Window.java:1210`) -- so this branch, which exists for a dialog with no button to press,
// hands the sweep thread to the EDT. Measured: on `Process > Batch > Measure...`'s Swing
// `JFileChooser` that wait never returns. `tools/dismiss_probe.js` asked the JVM where the
// thread went and got
//
//     state=WAITING  java.lang.Object.wait < java.awt.EventQueue.invokeAndWait(EventQueue:1343)
//                    < java.awt.Window.doDispose(Window:1210) < java.awt.Dialog.doDispose(:1198)
//
// and the thread was still there at the end of the launch. The dismisser is an always-on
// PRECONDITION of every row after it, so its death is silent and cumulative: the corpus's row
// 340 is the LAST row that records a `dlg=` sighting in all five full-walk readings of this
// table, `Select Next Lane` (357) then times out, `Plot Lanes` (360) takes 73 s and 99.5 s, and
// `About This Submenu...` (421) reads `-` where two 19-row smoke runs record its box four times
// out of four. So `click` already went through `invokeLater` for exactly the reason this does now.
//
// It is not the same fix as finding the button. The chooser's three `javax.swing.JButton`s all
// answer `getText() == null`, so no label in `CANCEL_ORDER` can match and the no-button branch is
// the right branch; what was wrong was running it here.
// The defect is KEPT, reachable from the sweep-check mode alone, because a fix whose before-state
// cannot be re-run is a fix nobody can re-measure. The reference walk never sets this.
var HIDE_ON_SWEEP_THREAD = false;
function hideDialog(w) {
    if (HIDE_ON_SWEEP_THREAD) {
        try { w.setVisible(false); } catch (e) {}
        try { w.dispose(); } catch (e) {}
        return;
    }
    EventQueue.invokeLater(function () {
        try { w.setVisible(false); } catch (e) {}
        try { w.dispose(); } catch (e) {}
    });
}
function sweepDialogs() {
    var ws = AwtWindow.getWindows();
    for (var i = 0; i < ws.length; i++) {
        var w = ws[i];
        var showing = false;
        try { showing = w.isShowing(); } catch (e) {}
        if (!showing) continue;
        if (!(w instanceof Dialog)) continue;
        var desc = describe(w);
        if (!dialogs.contains(desc)) dialogs.add(desc);
        // A native FileDialog has no reachable button; hiding it makes getFile()
        // null, which every ij1 caller treats as a cancel.
        if (w instanceof FileDialog) { hideDialog(w); continue; }
        var b = null;
        for (var j = 0; j < CANCEL_ORDER.length && b === null; j++)
            b = findButton(w, CANCEL_ORDER[j]);
        if (b !== null) click(b);
        else hideDialog(w);
    }
}

// ---------------------------------------------------------------- the quit guard
// Two launches ended mid-sweep with no exception, no final log line and no env table —
// once at row 167 and once at row 130, so not a row — and each time
// `~/.imagej/IJ_Prefs.txt` had been rewritten (or, while `Reset... ` was still in the
// sweep, deleted). Only `ImageJ.quit()` does that (`:864`), and its reachable caller is
// `ImageJ.windowClosing` (`:665-669`), which ij1 registers on itself at
// `ImageJ.java:191`.
//
// So the listener is **removed**. This reference must not be able to quit ImageJ, because
// quitting rewrites the preferences file that every measurement in this repo is verified
// against — and a sweep that closes the application it is measuring has failed whatever
// else it recorded. A listener of our own goes on in its place, so the *next* attempt is
// logged with the stack of whoever made it rather than vanishing again.
function guardAgainstQuit() {
    var ij = IJ.getInstance();
    if (ij === null) return "no ImageJ instance";
    var removed = 0;
    var ls = ij.getWindowListeners();
    for (var i = 0; i < ls.length; i++) {
        // ij1's own: `ImageJ implements WindowListener` and `addWindowListener(this)`.
        if (ls[i] === ij) { ij.removeWindowListener(ls[i]); removed++; }
    }
    ij.addWindowListener(new (Java.type("java.awt.event.WindowAdapter"))({
        windowClosing: function (e) {
            var t = new java.lang.Throwable("a close was attempted on the ImageJ window");
            say("QUIT ATTEMPT REFUSED at row " + stepLabel + ": " + trace(t));
        }
    }));
    return removed + " ij1 listener(s) removed, one logging listener added";
}

var dismisser = new Thread(function () {
    while (watchOn) {
        try { sweepDialogs(); } catch (e) {}
        try { Thread.sleep(120); } catch (e) { return; }
    }
});
dismisser.setDaemon(true);
dismisser.start();

// ---------------------------------------------------------------- reflection
// measuring.md: reflection reaches ij1's package-private and private statics, and
// these three are the readable end of state no public getter exposes.
function staticField(cls, name) {
    try {
        var f = Java.type(cls).class.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(null);
    } catch (e) { return null; }
}
function setStaticInt(cls, name, value) {
    try {
        var f = Java.type(cls).class.getDeclaredField(name);
        f.setAccessible(true);
        f.setInt(null, value);
        return true;
    } catch (e) { return false; }
}
// `xbase = -1` is ij1's own sentinel for "start the cascade over"
// (ImageWindow.java:181), so this is the reset ij1 already has, called deliberately
// rather than waited for. Necessary and NOT sufficient — see WIN_LOC below.
function resetWindowCascade() {
    var ok = setStaticInt("ij.gui.ImageWindow", "xbase", -1);
    ok = setStaticInt("ij.gui.ImageWindow", "count", 0) && ok;
    ok = setStaticInt("ij.gui.ImageWindow", "xloc", 0) && ok;
    ok = setStaticInt("ij.gui.ImageWindow", "yloc", 0) && ok;
    return ok;
}

// PREFERENCES ARE PART OF THE PRECONDITION
// ----------------------------------------
// Found by reading the finished run: **14 of 174 specimen-dependent rows differed only in
// the `prefs` term**, and every one of them read `(+some.key=...)` on pass A and `-` on
// pass B. The reason is one-directional: pass A always runs first, so a key it *creates*
// already exists by the time pass B writes the same value, and a created key is a delta
// while an unchanged one is not. `Edit ▸ Options ▸ Input/Output...`,
// `Plugins ▸ Utilities ▸ Monitor Memory...` and `Image ▸ Adjust ▸ Canvas Size...` are
// three of the fourteen. Nothing about the *specimen* is involved.
//
// So `Prefs.ijPrefs` is snapshotted once and restored before every pass, the same move as
// fixing the ROI and the window cascade. Mutated in place, never replaced:
// `Prefs.props` is `new Properties(ijPrefs)` (Prefs.java:208), so `ijPrefs` is its
// defaults table and swapping the object would sever that link.
//
// The gap this leaves, stated rather than hidden: ij1 caches many preference values in
// **statics** that are read instead of the table — `Prefs.blackBackground`,
// `IJ.debugMode` and their kind. Restoring the table does not restore those, and a row
// that sets one (`Edit ▸ Options ▸ Fresh Start` sets `blackBackground`) still leaks into
// the pass after it. Doing better would mean reflecting over every public static on
// `Prefs`, which is a different measurement.
//
// TWO CORRECTIONS TO THE PARAGRAPH ABOVE, BOTH FROM #173, AND THE FIRST IS A WIDENING
// -----------------------------------------------------------------------------------
// **The class is not confined to `Prefs`.** `ij.plugin.filter.Analyzer.drawLabels` is a private
// static, `true` at class init, and `Image ▸ Overlay ▸ Overlay Options...` sets it false at
// `RoiProperties.java:245`. Nothing here restores it: this table is `Prefs.ijPrefs` and the rest
// of `reset` is files, windows and window positions. Measured in all four launches of
// `docs/wayfinder/image-census.*.tsv` — a control row before the walk reads `1`, a `<reset only>`
// sentinel after it reads `0`. So "every public static on `Prefs`" is the wrong bound on the
// repair; the bound is every static any row writes, which is not enumerable from `Prefs` at all.
//
// **And "the pass after it" went stale at #185.** That sentence was written when one launch drove
// specimen a then specimen b, so a static leak crossed one pass. A launch now drives ONE
// specimen, so the leak crosses every remaining ROW of the walk: `Overlay Options...` is row 245
// of 424 and row 0 is this harness's own control, so 178 rows inherit it. That is a bound worth
// having, because it is what makes the leak a *cost*: any of these statics added to `KEYS` would
// publish a column that steps once, mid-table, for a reason that is not the row's, and the price
// is paid in the rows downstream rather than in the key.
//
// AND #174 SUPPLIES THE REPAIR THIS PARAGRAPH CALLED "A DIFFERENT MEASUREMENT"
// ---------------------------------------------------------------------------
// Seven more rows write a static or a preference key nothing here watches, and five of the ten
// terms they need leak past `reset()` in the reference's own arm -- 1,034 cells against #173's
// 178. `tools/options_census.js`'s `restoreStatics()` is the repair as code and its
// `<reset+restore>` row is the proof: every term back at the control's reading, four launches
// out of four. Three things a re-take needs from it.
//
//   * **`restorePrefs()` above is already half of it.** `Prefs.loadOptions()` is a
//     package-private no-arg static (`Prefs.java:551`) that re-derives all 41 booleans
//     `Prefs.saveOptions` packs -- from `ijPrefs`, which is exactly the table this function
//     restores. So the repair for those 41 is ONE reflective call placed immediately after
//     `restorePrefs()`, and it cannot drift from the saver because it is the same class's other
//     half. Call it AFTER, and only after: it reads the restored table.
//   * **The remainder is thirteen writes and there is no way to shorten it.**
//     `Prefs.calibrateConversions`, `fullRange16bitInversions` and `openDicomsAsFloat` (three
//     public statics on `Prefs` that `saveOptions` does not pack), `ImageConverter.doScaling`,
//     `ColorProcessor`'s three weights, `IJ.debugMode`, `IJ.hideProcessStackDialog`,
//     `FloatBlitter.divideByZeroValue`, `Analyzer`'s measurements/precision/redirect trio and
//     `drawLabels`, `Printer`'s seven, `Menus.pluginsPrefs` and `<fiji>/macros/RunAtStartup.ijm`.
//     Two of them are not field writes: `IJ.setDebugMode` also reverts
//     `LogStream.redirectSystem`, and the shortcut Vector must be refilled in place because
//     `Menus.savePreferences` closes over that object -- the same reason `ijPrefs` is mutated
//     rather than replaced.
//   * **ij1's own `Functions.restoreSettings()` is NOT the answer, and it is worth knowing why
//     not.** It is the macro language's `restoreSettings()`, the closest thing to an
//     authoritative list, and it reaches 7 of the 15 products and 9 of the 41 booleans. It also
//     never puts back two fields its own `saveSettings()` captures.
var PREFS_BASE = null;
var Properties = Java.type("java.util.Properties");

function snapshotPrefs() {
    var p = staticField("ij.Prefs", "ijPrefs");
    if (p === null) return null;
    var copy = new Properties();
    copy.putAll(p);
    return copy;
}
function restorePrefs() {
    if (PREFS_BASE === null) return;
    var p = staticField("ij.Prefs", "ijPrefs");
    if (p === null) return;
    var names = [];
    var e = p.propertyNames();
    while (e.hasMoreElements()) names.push(String(e.nextElement()));
    for (var i = 0; i < names.length; i++)
        if (!PREFS_BASE.containsKey(names[i])) p.remove(names[i]);
    var e2 = PREFS_BASE.propertyNames();
    while (e2.hasMoreElements()) {
        var k = String(e2.nextElement());
        p.setProperty(k, PREFS_BASE.getProperty(k));
    }
}

// THE BASELINE'S VALUE AND NOT ONLY ITS SIZE -- #186.
// `IJ_Prefs.txt` outlives a JVM, has a stable name, and is the file this launch's whole
// precondition is a delta from: `restorePrefs()` puts the snapshot back before every row,
// and the `prefs` column reports the DELTA (see the writer at the `pdelta` branch). A delta
// cannot witness the baseline it is a delta from, so two launches whose files differed by a
// value would both read `prefs=-` at their control row and agree. The env row recorded
// `196 keys snapshotted at startup` -- a COUNT, which two different files of the same size
// satisfy equally.
//
// One digest fixes that for free, because `command_effects_join.join_env` already renders a
// disagreement between the halves as `a: X | b: Y`: the joined env table becomes the differ
// for this channel without anything new having to read it. Nothing normalises the file and
// nothing needs to -- `Prefs.savePreferences()` has two call sites in the whole 1.54p tree
// and `excluded()` already refuses both rows -- but a guarantee that rests on an exclusion
// list should be a measurement rather than an argument. `tools/interlaunch.py` is the reader.
function prefsDigest(p) {
    if (p === null) return "none";
    var names = [];
    var e = p.propertyNames();
    while (e.hasMoreElements()) names.push(String(e.nextElement()));
    names.sort();
    var parts = [];
    for (var i = 0; i < names.length; i++)
        parts.push(names[i] + "=" + p.getProperty(names[i]));
    return dstr(parts.join("\n"));
}

// The other half: the cascade's *origin* is `Prefs.getLocation(ImageWindow.LOC_KEY)`,
// which every closing window overwrites. Calibrated once from ij1's own arithmetic
// rather than picked, because `Prefs.getLocation` rejects a point on a screen the
// ImageJ window is not on (Prefs.java:658-667) and this desktop has two.
var WIN_LOC = null;
function calibrateWindowLoc() {
    var Point = Java.type("java.awt.Point");
    var ImageWindow = Java.type("ij.gui.ImageWindow");
    Prefs.saveLocation(ImageWindow.LOC_KEY, null);      // -> the loc==null branch
    resetWindowCascade();
    var imp = new ImagePlus("calibrate", new ByteProcessor(64, 64));
    imp.show();
    drainEdt();
    var b = imp.getWindow().getBounds();
    WIN_LOC = new Point(b.x, b.y);
    imp.changes = false;
    imp.close();
    drainEdt();
    Prefs.saveLocation(ImageWindow.LOC_KEY, WIN_LOC);
    return WIN_LOC.x + "," + WIN_LOC.y;
}
function pinWindowLoc() {
    if (WIN_LOC === null) return;
    try { Prefs.saveLocation(Java.type("ij.gui.ImageWindow").LOC_KEY, WIN_LOC); } catch (e) {}
}
function undoSlot() {
    var v = staticField("ij.Undo", "whatToUndo");
    return v === null ? "ERR" : String(v);
}
// Fiji's Recent Commands installs an `Executer.CommandListener` that writes the label
// just run into the preferences, so every row would show a `prefs` diff whose value is
// the *previous* row's label — the harness watching itself, and different between the
// two passes by definition since pass A always runs first. Dropped and counted, never
// silently: a redaction that removes rows reads as a shorter menu.
var PREFS_SKIP = ".recent.command";
var prefsSkipped = 0;

function prefsDump() {
    // `Prefs.ijPrefs` is the Properties object the whole preferences architecture
    // rests on (Prefs.java:207). Dumped rather than digested, so the diff can name
    // *which* key a command wrote — 12 rows write one.
    var out = {};
    var p = staticField("ij.Prefs", "ijPrefs");
    if (p === null) return null;
    try {
        var e = p.propertyNames();
        while (e.hasMoreElements()) {
            var k = String(e.nextElement());
            if (k.indexOf(PREFS_SKIP) === 0) { prefsSkipped++; continue; }
            out[k] = path(String(p.getProperty(k)));
        }
    } catch (ex) {}
    return out;
}

// ---------------------------------------------------------------- the snapshot
// Fixed key order, so the diff string is canonical. Every read is guarded: one bad
// accessor must cost a cell, not the row (measuring.md — a FileWriter that only
// flushes on close() once left a five-minute launch having written 0 bytes).
var KEYS = ["nimg", "titles", "front", "nwin", "wins", "log", "rtn", "rthead", "rt",
            "clip", "sysclip", "fg", "bg", "tool", "undo", "roiman", "prefs", "props", "files",
            "img.w", "img.h", "img.bd", "img.n", "img.dims", "img.slice", "img.pos",
            "img.title", "img.chg", "img.lock", "img.dmin", "img.dmax", "img.lut",
            "img.px", "img.labels", "img.roi", "img.ovl", "img.thr", "img.cal",
            "img.prop", "img.fi", "img.mag", "img.win"];

function g(fn) {
    try {
        var v = fn();
        return v === null || v === undefined ? "none" : String(v);
    } catch (e) {
        return "ERR:" + String(e.getClass ? e.getClass().getSimpleName() : e);
    }
}

function roiStr(roi) {
    if (roi === null) return "none";
    var b = roi.getBounds();
    var s = roi.getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;
    if (roi.getType() !== Roi.RECTANGLE) {
        try {
            var m = roi.getMask();
            if (m !== null) s += ":" + hexOfPixels(m);
        } catch (e) {}
    }
    return s;
}
function hexOfPixels(ip) {
    MD.reset();
    MD.update(bytesOf(ip.getPixels()));
    return hex8(MD.digest());
}

// WHAT `roiStr` AND `ovlStr` DO NOT RECORD, AND WHERE THE WIDENED BODIES LIVE
// --------------------------------------------------------------------------
// Between them these two miss a roi's name, position, group, stroke colour, fill colour, stroke
// width, corner diameter and **class**, and an Overlay's label flags, colour and font. Nine rows
// of `docs/wayfinder/empty-cells.tsv` write exactly those fields and record `-`. #173 measured
// the widened bodies rather than landing them: `tools/image_census.js`'s `roiWideStr`,
// `ovlWideStr` and `ovlLabelStr` are the definitions, and
// `docs/wayfinder/image-census.pristine.a.tsv` is what they read on all nine rows. Three
// things a re-take needs from that work.
//
//   * **The widening is NOT gated on the three-launch re-take that a new key is.** `KEYS` is
//     unchanged, so `command_effects_join.py`'s anchored parse of `after_all` still holds. What it
//     does restate is the VALUE of `img.roi` in 114 committed cells and `img.ovl` in 90 --
//     and none of those 204 is one of the nine rows the widening is for.
//   * **The value must never spell the next key's marker.** `parse_terms` cuts each value at the
//     next key's marker and refuses a cell whose earliest and latest cut disagree; `img.roi` is
//     followed by `img.ovl` and `img.ovl` by `img.thr`. A roi's NAME is user text, so this is not
//     hypothetical. The census uses `/` between terms and strips `=`, `;` and `/` out of every
//     free-text term; a re-take that widens these bodies owes the same.
//   * **Dropping the `type !== Roi.RECTANGLE` guard below buys nothing.** It looks like the cheap
//     way to give `Image ▸ Selection ▸ Image to Selection...` a cell, and both roi classes in
//     that row return a null mask, so the digest would gain no term on either side. The roi's
//     class is what buys it. Refuted in the other direction too: with an `OvalRoi` precondition
//     the guard does fire and the old digest moves, which is why the census carries `roi0`.
function stackDigest(imp) {
    var st = imp.getStack();
    MD.reset();
    for (var i = 1; i <= st.getSize(); i++)
        MD.update(bytesOf(st.getPixels(i)));
    return hex8(MD.digest());
}
function labelsDigest(imp) {
    var st = imp.getStack();
    var s = "";
    for (var i = 1; i <= st.getSize(); i++)
        s += "|" + st.getSliceLabel(i);
    return dstr(path(s));
}
function lutStr(ip) {
    var cm = ip.getColorModel();
    if (cm === null) return "none";
    if (!(cm instanceof IndexColorModel)) return "direct";
    var icm = cm;
    var n = icm.getMapSize();
    var r = new ByteArray(n), gg = new ByteArray(n), b = new ByteArray(n);
    icm.getReds(r); icm.getGreens(gg); icm.getBlues(b);
    MD.reset(); MD.update(r); MD.update(gg); MD.update(b);
    return n + ":" + hex8(MD.digest());
}
function ovlStr(imp) {
    var ov = imp.getOverlay();
    if (ov === null) return "none";
    var s = "" + ov.size();
    for (var i = 0; i < ov.size(); i++) {
        var b = ov.get(i).getBounds();
        s += ";" + ov.get(i).getType() + ":" + b.x + "," + b.y + "," + b.width + "," + b.height;
    }
    return s;
}
function filesStr() {
    var fs = new File(W).listFiles();
    if (fs === null) return "none";
    var names = [];
    for (var i = 0; i < fs.length; i++) names.push(String(fs[i].getName()));
    names.sort();
    var out = [];
    for (var j = 0; j < names.length; j++) {
        var f = new File(W, names[j]);
        out.push(path(names[j]) + ":" + f.length() + ":" + dfile(f));
    }
    return out.join(";");
}
// ---------------------------------------------------------------- #176: the write recorder
// ij1's own answer to "where can a file go", which is what makes the root set a reading of
// `IJ.java:1865-1913` rather than a list somebody thought of. Four of the keys can answer null
// (`current`, `default`, `image`, `file` all come from an `OpenDialog` static or the current
// image's `FileInfo`), and a null root is recorded as such rather than skipped: an absent root is
// a place a write could not have been classified into.
var DIR_KEYS = ["imagej", "startup", "plugins", "macros", "luts", "preferences", "home",
                "downloads", "temp", "cwd", "current", "default", "image", "file"];
var REC = null;                 // the generated java.lang.SecurityManager subclass
var RECLOG = null;              // its static Vector
var RECARMED = null;            // its static `armed` field
var ROOTS = [];                 // [label, prefix, namesMayBeSpelled], longest prefix first
var recEvents = 0;              // events over the whole launch, armed windows only
var recRows = 0;
var writesw = null;
var samplesw = null;

function slash(s) {
    return String(s).replace(/\\/g, "/");
}

// A ROOT GIVEN RELATIVELY IS A PREFIX NOTHING ABSOLUTE MATCHES, and the first launch of this
// census proved it: `--run-dir build/wc176` made `W` the relative string `build/wc176/cef/w`, so
// the rows that open the `path=` option matched it and `ij.plugin.BatchMeasure` -- which resolves
// its directory before touching it -- landed in `<repo>` with the working directory as its leaf.
// Same bytes, two buckets. So every root is absolutised here and every recorded path is resolved
// before it is bucketed. The relative *form* is not thrown away: it is counted in its own column,
// because a bare filename with no directory is #174's `null`-directory shape and the only place it
// shows up is in how the JVM reported it.
function absolutise(p) {
    try { return slash(new File(String(p)).getAbsolutePath()); } catch (e) { return slash(p); }
}

function isRelative(p) {
    return !/^([A-Za-z]:|\/\/|\/)/.test(slash(p));
}

// Longest prefix first, so `<fiji>/samples` beats `<fiji>` and `<prefs>` beats `<home>`. The three
// harness roots go in front of the derived ones because `W` is inside `OUT` is inside `REPO`, and
// all three are inside nothing ij1 names.
function derivedRoots() {
    var out = [];
    function add(label, dir, namesOk) {
        if (dir === null || dir === undefined) return;
        var d = absolutise(dir).replace(/\/+$/, "");
        if (d.length < 3) return;
        for (var i = 0; i < out.length; i++) if (out[i][1] === d) return;
        out.push([label, d, namesOk]);
    }
    add("<tmp>", W, true);
    add("<harness>", OUT, true);
    add("<repo>", REPO, true);
    var ij1 = {};
    for (var k = 0; k < DIR_KEYS.length; k++) {
        var got = null;
        try { got = IJ.getDirectory(DIR_KEYS[k]); } catch (e) { got = null; }
        ij1[DIR_KEYS[k]] = (got === null) ? null : slash(got).replace(/\/+$/, "");
    }
    if (ij1["imagej"] !== null) add("<samples>", ij1["imagej"] + "/samples", true);
    add("<plugins>", ij1["plugins"], true);
    add("<macros>", ij1["macros"], true);
    add("<luts>", ij1["luts"], true);
    add("<prefs>", ij1["preferences"], true);
    add("<downloads>", ij1["downloads"], false);
    add("<image>", ij1["image"], false);
    add("<file>", ij1["file"], false);
    add("<current>", ij1["current"], false);
    add("<default>", ij1["default"], false);
    add("<fiji>", ij1["imagej"], true);
    add("<fiji>", ij1["startup"], true);
    add("<temp>", ij1["temp"], true);
    add("<cwd>", ij1["cwd"], true);
    add("<home>", ij1["home"], false);
    out.sort(function (x, y) { return y[1].length - x[1].length; });
    ROOTS = out;
    return out;
}

// The class is built from source rather than assembled, so what it does is legible in this file.
// `checkRead` is overridden to an empty method as well as `checkPermission`: it is the check the
// class loader makes on every jar entry, and leaving it to the default would route thousands of
// calls per row through `checkPermission` for nothing.
function installWriteRecorder() {
    var ClassPool = Java.type("javassist.ClassPool");
    var CtField = Java.type("javassist.CtField");
    var CtNewMethod = Java.type("javassist.CtNewMethod");
    var pool = ClassPool.getDefault();
    var cc = pool.makeClass("PyFijiWriteRecorder", pool.get("java.lang.SecurityManager"));
    cc.addField(CtField.make("public static final java.util.Vector LOG = new java.util.Vector();",
                             cc));
    cc.addField(CtField.make("public static volatile boolean armed = false;", cc));
    var METHODS = [
        "public void checkPermission(java.security.Permission p) { }",
        "public void checkPermission(java.security.Permission p, Object c) { }",
        "public void checkRead(String f) { }",
        "public void checkRead(String f, Object c) { }",
        // `checkWrite` is the permission gate, not the write: `java.io.File.canWrite()` goes
        // through it and so do `createTempFile`, `setWritable` and `setReadOnly`. So the caller is
        // recorded beside the path, because it is what separates a stream opened for writing from
        // java.io.File being asked a question. Measured on rung 3: a `FileOutputStream` names
        // itself, `Files.write` names `sun.nio.fs.WindowsChannelFactory`, a `RandomAccessFile`
        // opened `"rw"` names itself and one opened `"r"` **produces no event at all** -- which
        // is `AVI_Reader`'s arm ruling arriving as a measurement instead of a reading.
        "public String via() { Class[] cx = getClassContext();" +
        " for (int i = 0; i < cx.length; i++) {" +
        "   String n = cx[i].getName();" +
        '   if (!n.equals("PyFijiWriteRecorder")) return n; }' +
        ' return "?"; }',
        'public void checkWrite(String f) { if (armed) LOG.addElement("w\\t" + ' +
        'Thread.currentThread().getName() + "\\t" + via() + "\\t" + f); }',
        'public void checkDelete(String f) { if (armed) LOG.addElement("d\\t" + ' +
        'Thread.currentThread().getName() + "\\t" + via() + "\\t" + f); }'
    ];
    for (var i = 0; i < METHODS.length; i++) cc.addMethod(CtNewMethod.make(METHODS[i], cc));
    var K = cc.toClass();
    RECLOG = K.getField("LOG").get(null);
    RECARMED = K.getField("armed");
    REC = K.newInstance();
    System.setSecurityManager(REC);
    return String(K.getName()) + " extends " + String(K.getSuperclass().getName()) +
           ", " + METHODS.length + " methods, javassist " +
           String(Java.type("javassist.CtClass").version);
}

// The same control as rung 3's, run against ij1's own main window so it costs no new window: if
// AWT had decided a banner were owed, `getWarningString()` would answer and the bounds would move.
function windowControl() {
    try {
        var ij = IJ.getInstance();
        if (ij === null) return "no ImageJ instance";
        var b = ij.getBounds(), i = ij.getInsets();
        var warn = ij.getWarningString();
        return b.x + "," + b.y + "," + b.width + "x" + b.height + " insets " +
               i.top + "," + i.left + "," + i.bottom + "," + i.right +
               " warningString=" + (warn === null ? "null" : String(warn));
    } catch (e) { return "ERR:" + excMsg(e); }
}

function armWrites() {
    if (!WRITES || RECARMED === null) return;
    RECLOG.clear();
    RECARMED.setBoolean(null, true);
}

// A basename may be spelled only where the bucket allows it, and only after the characters this
// table uses as separators are gone. Not `path()`: see the block at the top of the file.
function safeName(name) {
    return String(name).replace(/[^A-Za-z0-9._+-]+/g, "_");
}

function bucketOf(p) {
    var rel = isRelative(p);
    var t = rel ? absolutise(p) : slash(p);
    for (var i = 0; i < ROOTS.length; i++) {
        var pre = ROOTS[i][1];
        if (t === pre || t.indexOf(pre + "/") === 0)
            return { bucket: ROOTS[i][0], namesOk: ROOTS[i][2], rel: rel,
                     leaf: t.substring(Math.min(t.length, pre.length + 1)) };
    }
    return { bucket: "<elsewhere>", namesOk: false, rel: rel, leaf: "" };
}

// One row's writes, bucketed. `<tmp>` is the watched directory, so it is counted and then dropped
// from the destinations string: what this census is for is everything that is NOT `files`.
function tally(map, key) { map[key] = (map[key] === undefined ? 0 : map[key]) + 1; }

function tallied(map) {
    var keys = Object.keys(map).sort();
    if (keys.length === 0) return "-";
    var out = [];
    for (var i = 0; i < keys.length; i++) out.push(keys[i] + "=" + map[keys[i]]);
    return out.join(";");
}

function drainWrites() {
    if (!WRITES || RECARMED === null)
        return { events: 0, inside: 0, outside: 0, rel: 0, threads: "-", via: "-", dest: "-" };
    RECARMED.setBoolean(null, false);
    var n = RECLOG.size();
    var inside = 0, outside = 0, rel = 0;
    var threads = {}, vias = {}, byBucket = {};
    for (var i = 0; i < n; i++) {
        var parts = String(RECLOG.get(i)).split("\t");
        if (parts.length < 4) continue;
        threads[parts[1]] = true;
        var b = bucketOf(parts[3]);
        if (b.rel) rel++;
        if (b.bucket === "<tmp>") { inside++; continue; }
        outside++;
        tally(vias, parts[2]);
        if (byBucket[b.bucket] === undefined) byBucket[b.bucket] = { n: 0, names: {} };
        byBucket[b.bucket].n++;
        if (b.namesOk && b.leaf.length > 0) byBucket[b.bucket].names[safeName(b.leaf)] = true;
    }
    RECLOG.clear();
    recEvents += n;
    var keys = Object.keys(byBucket).sort();
    var out = [];
    for (var k = 0; k < keys.length; k++) {
        var names = Object.keys(byBucket[keys[k]].names).sort();
        var shown = names.length > 6
            ? names.slice(0, 6).join(",") + ",+" + (names.length - 6)
            : names.join(",");
        out.push(keys[k] + "=" + byBucket[keys[k]].n + (shown.length > 0 ? ":" + shown : ""));
    }
    var tn = Object.keys(threads).sort();
    return { events: n, inside: inside, outside: outside, rel: rel,
             threads: tn.length === 0 ? "-" : tn.join(","),
             via: tallied(vias),
             dest: out.length === 0 ? "-" : out.join(";") };
}

// The instrument #176 asks for by name: per-file name, length and digest of the sample cache, plus
// the list `cacheSampleImages` iterates. Three snapshots -- before the walk, straight after the
// row, and at the end -- so an unchanged pair either side of the row would say the write is
// idempotent and a changed pair says exactly which file moved.
function samplesRow(when) {
    if (!WRITES || samplesw === null) return;
    var dir = null;
    try { dir = String(IJ.getDirectory("imagej")) + "samples"; } catch (e) { dir = null; }
    var names = "-", listed = "-", total = 0, count = 0;
    if (dir !== null) {
        var fs = new File(dir).listFiles();
        if (fs !== null) {
            var got = [];
            for (var i = 0; i < fs.length; i++) got.push(String(fs[i].getName()));
            got.sort();
            var out = [];
            for (var j = 0; j < got.length; j++) {
                var f = new File(dir, got[j]);
                total += f.length();
                count++;
                out.push(safeName(got[j]) + ":" + f.length() + ":" + dfile(f));
            }
            names = out.length === 0 ? "-" : out.join(";");
        }
    }
    try {
        var got2 = Java.type("ij.plugin.URLOpener").getSampleImageNames();
        var l = [];
        for (var q = 0; q < got2.length; q++) l.push(safeName(String(got2[q])));
        listed = l.length === 0 ? "-" : l.join(";");
    } catch (e) { listed = "ERR:" + excMsg(e); }
    samplesw.write(tsv([when, count, total, listed, names]) + "\n");
    samplesw.flush();
}

function titlesStr() {
    var ids = WindowManager.getIDList();
    if (ids === null) return "none";
    var out = [];
    for (var i = 0; i < ids.length; i++) {
        var im = WindowManager.getImage(ids[i]);
        out.push(im === null ? "?" : path(String(im.getTitle())));
    }
    return out.join("|");
}
function winsStr() {
    var t = WindowManager.getNonImageTitles();
    if (t === null || t.length === 0) return "none";
    var out = [];
    for (var i = 0; i < t.length; i++) out.push(path(String(t[i])));
    return out.join("|");
}

// #172: `wins` IS THE REGISTRY, AND THIS SNAPSHOT HAS NO TERM FOR A WINDOW THAT NEVER JOINS IT.
// `getNonImageTitles()` is `nonImageList` (`WindowManager.java:221-231`, filled at `:294-301`).
// Fiji replaces ij1's editor with a Script Editor that never registers, and `ControlPanel`'s only
// `WindowManager` call is `setWindow` (`:953`), which writes no list -- so four rows of this table
// open a real window and record `-`, and a port implementing them as a no-op passes.
//
// The term that sees them is `tools/window_census.js`'s `unregStr`: `java.awt.Window.getWindows()`
// filtered on `isShowing()`, with `WindowManager` used only to take windows *out*, so failing to
// register is what puts a window IN it. It is measured and committed --
// `docs/wayfinder/window-census.order.tsv`, `.reset.tsv`, `docs/wayfinder/the-window-census.md` --
// and it is deliberately NOT a key here, because `KEYS` is the anchor
// `command_effects_join.py`'s `_decompose` parses every committed `after_all` with and
// `cell_reproducibility.py`'s census digests this half's `obs`: a 43rd key costs three launches
// and a re-derived reproducibility census. #202 owns that, and it has the body to paste.
//
// #175 ADDS TWO MENU SURFACES AND ONE FACT ABOUT THIS FILE'S OWN DRIVE DOOR.
//
// `Help > Refresh Menus` (index 421) and `Image > Stacks > Tools  > Magic Montage Tools` (198)
// rebuild the menu bar, the toolbar's macro-tool slots, `Plugins > Macros`, the image popup and
// each menu tool's own popup. `tools/menu_census.js` measures all of it over four launches and
// `docs/wayfinder/the-menu-census.md` is the record; three things a re-take needs from it.
//
//   * **The label read is JAVA, not Win32.** AWT builds the native HMENU from the
//     `java.awt.MenuBar`, so the whole tree of labels is a walk over
//     `getMenuCount()`/`getMenu(i)`/`getItem(j).getLabel()` in this very launch -- no second
//     pass, no desktop lock. Two traps: `setHelpMenu` ADDS, so walking `getHelpMenu()` after the
//     loop double-counts `Help`; and a whole-bar digest is specimen-dependent, because ij1 writes
//     each open image's SIZE into its `Window`-menu label. Exclude the `Window` menu's contents
//     and record their count, exactly as `File > Open Recent`'s fifteen absolute paths already
//     have to be.
//   * **`reset()` must put back the CONTENTS and not only the references.** `restoreStatics()` in
//     the census enumerates every non-final static of `ij.Menus` and `ij.plugin.MacroInstaller`
//     by reflection and then refills every Map, Collection, `Toolbar` array and menu-tool
//     `PopupMenu` in place. Both halves are load-bearing and the second was found twice by
//     residue: `MacroInstaller.addShortcut` mutates the live shortcut table, and
//     `Toolbar.resetTools` empties `menus[i]` without nulling it. Eight terms leak from index 198
//     -- 225 downstream cells each, 1,806 in total -- and `Refresh Menus` at 421 would repair
//     four of them 222 rows too late.
//   * **`Refresh Menus` is destructive and answers OK.** `Menus.getCommands()` goes 917 to 812
//     and the bar loses 126 leaves, because ij1-patcher's `runAfterRefreshMenus()` hook has no
//     implementor in this install. A row that removes 105 commands from the session it is
//     measuring in is the strongest argument this file has for the key.
//
// AND THE ONE THAT IS ABOUT THIS FILE RATHER THAN ABOUT THOSE TWO ROWS. `runBounded` drives every
// row through `IJ.run`, which sets `IJ.macroRunning` for the duration (`IJ.java:324-327`). A menu
// click does not: `Executer.run()` (`:54-84`) never touches the flag. `IJ.isMacro()` is read at
// 175 sites over 71 files of the pinned tree outside `IJ.java`, and 132 of the 424 rows here are
// backed by one of those files -- an upper bound, since a mention is not a gate (#150), and NOT a
// claim that 132 cells are wrong. What is measured is one row, both ways, four launches out of
// four: `Refresh Menus` parks `MacroInstaller.autoRunPgm` through `Executer` and not through
// `IJ.run`. Driving the second arm is one line, `new Executer(label).run()` on a bounded thread.
//
// Two things #172 measured that a re-take should not have to learn again. `getWindows()` NEVER
// FORGETS a disposed window, so the filter must be `isShowing()` rather than a carried
// `isVisible`. And `closeEverything` below cannot reach any of these windows -- it walks
// `getAllNonImageWindows()` -- which is why `Macro` and `Macro Tool` read another row's editor;
// extending it is refused, because a disposed Script Editor makes `Startup Macros...` stop
// opening its file.

function snapshot() {
    var s = {};
    var imp = null;
    try { imp = WindowManager.getCurrentImage(); } catch (e) {}

    s["nimg"] = g(function () { return WindowManager.getImageCount(); });
    s["titles"] = g(titlesStr);
    s["front"] = g(function () { return imp === null ? "none" : path(String(imp.getTitle())); });
    s["nwin"] = g(function () { return WindowManager.getWindowCount(); });
    s["wins"] = g(winsStr);
    // measuring.md: the Log is a column of the reference, not a diagnostic —
    // `FolderOpener` records a skipped file with IJ.log and nothing else. Kept as
    // text rather than a digest, capped, because the text is the finding.
    s["log"] = g(function () {
        var t = IJ.getLog();
        if (t === null) return "none";
        var f = path(String(t)).replace(/[\r\n]+/g, " \\n ");
        return f.length > 240 ? f.substring(0, 240) + "..." : f;
    });
    s["rtn"] = g(function () {
        var rt = Analyzer.getResultsTable();
        return rt === null ? "none" : rt.size();
    });
    s["rthead"] = g(function () {
        var rt = Analyzer.getResultsTable();
        return rt === null ? "none" : String(rt.getColumnHeadings()).replace(/\t/g, ",");
    });
    s["rt"] = g(function () {
        var rt = Analyzer.getResultsTable();
        if (rt === null) return "none";
        var b = "";
        for (var i = 0; i < rt.size(); i++) b += rt.getRowAsString(i) + "|";
        return dstr(path(b));
    });
    s["clip"] = g(function () {
        var c = ImagePlus.getClipboard();
        if (c === null) return "none";
        return c.getWidth() + "x" + c.getHeight() + ":" + c.getBitDepth() + ":" + stackDigest(c);
    });
    // `clip` above is ij1's INTERNAL clipboard, and `reset()` clears it. `sysclip` is the
    // operating system's, which `reset()` cannot clear -- and #156 measured what that costs:
    // `Edit > Copy to System` writes it (Clipboard.java:106) and `File > New > System
    // Clipboard` reads it back (:116), so one row of the run feeds another through a channel
    // outside the JVM. This key does not make the row reproducible; it makes the leak VISIBLE,
    // which is what let it survive inside a cell that was full rather than empty.
    // **It is read-only on purpose**: setting a known image here would clobber whatever the
    // operator had copied, on every run, on the one Windows desktop. ADR 0014's #156 addendum;
    // `tools/outside_jvm.py` is the population.
    //
    // THE SENTENCE THAT USED TO END THAT PARAGRAPH IS RETIRED RATHER THAN DELETED, BECAUSE IT
    // WAS A PREDICTION AND IT CAME OUT HALF RIGHT. It read: *both of that row's cells recorded
    // `img.px=...>ef51ed10` and specimen A's is specimen B's crop, so its `invariant` tier is
    // the contamination and not the row*. #185's re-take carried the two digests #156 had
    // derived from source, and put them on the row NEXT DOOR: they belong to `Copy to System`,
    // whose old cell was empty because the clipboard already held what it was about to write.
    // The reader row never had a cell of its own to correct -- it reads whatever is there.
    //
    // AND THE CLAUSE PROMISING THIS KEY WAS UNEXERCISED IS WRONG TWICE OVER (#178). Four
    // committed rows carry it, and the key was in `after_all` on every snapshotting row of both
    // halves the whole time -- measured, unread, and enough on its own to settle what the
    // harness owes a channel it cannot reset. `tools/unreset_channel.py` is the reader;
    // `docs/wayfinder/unreset-channel.tsv` is the trajectory. Two corrections come from it, and
    // a third thing is REFUSED with a measurement rather than a preference: the harness must not
    // normalise this channel, because it was replaced from outside this JVM twice inside a
    // measured window, so a value established at launch start does not survive to the row.
    //
    //   1. A read of a clipboard THIS JVM OWNS never goes near the native one -- SunClipboard
    //      hands back the very `Transferable` that was set. `ij.plugin.Clipboard` IS that
    //      transferable, and it renders lazily from the `ImagePlus` that was current when
    //      `copyToSystem` ran (Clipboard.java:157-173, :103). So one row after the door row,
    //      `reset()` closes that image, `ImagePlus.flush()` nulls its processor, and the render
    //      returns null -- for 329 of one committed half's 420 rows. It is not a state of the
    //      channel: the NEXT launch, a different process, read the published bytes back at its
    //      control row, digest for digest. So name the object that returned null instead of
    //      asserting a state.
    //   2. `getContents` throws `IllegalStateException` while a foreign process has the native
    //      clipboard open, and that cost one committed cell its value. Retry, bounded, and count
    //      it in the env table rather than spelling it into the cell.
    s["sysclip"] = g(function () {
        var cb = Toolkit.getDefaultToolkit().getSystemClipboard();
        var t = null;
        for (var attempt = 1; attempt <= SYSCLIP_TRIES; attempt++) {
            try { t = cb.getContents(null); break; } catch (e) {
                sysclipRetries++;
                if (attempt === SYSCLIP_TRIES) { sysclipGaveUp++; throw e; }
                try { Thread.sleep(SYSCLIP_RETRY_MS); } catch (e2) {}
            }
        }
        if (t === null) return "none";
        var DataFlavor = Java.type("java.awt.datatransfer.DataFlavor");
        if (t.isDataFlavorSupported(DataFlavor.imageFlavor)) {
            var img = t.getTransferData(DataFlavor.imageFlavor);
            // The class, not a bare `null`: see 1. above. `ij.plugin.Clipboard` here means this
            // JVM owns the clipboard and the image it renders from has been closed.
            if (img === null) return "image:null@" + t.getClass().getName();
            var w = img.getWidth(null), h = img.getHeight(null);
            var bi = new BufferedImage(w, h, BufferedImage.TYPE_INT_RGB);
            var gr = bi.createGraphics();
            gr.drawImage(img, 0, 0, null);
            gr.dispose();
            return "image:" + w + "x" + h + ":" + stackDigest(new ImagePlus("sysclip", bi));
        }
        if (t.isDataFlavorSupported(DataFlavor.stringFlavor))
            return "text:" + dstr(path(String(t.getTransferData(DataFlavor.stringFlavor))));
        return "other";
    });
    s["fg"] = g(function () { return Toolbar.getForegroundColor().getRGB(); });
    s["bg"] = g(function () { return Toolbar.getBackgroundColor().getRGB(); });
    s["tool"] = g(function () { return Toolbar.getToolId(); });
    s["undo"] = g(undoSlot);
    s["roiman"] = g(function () {
        var rm = Java.type("ij.plugin.frame.RoiManager").getInstance();
        return rm === null ? "none" : rm.getCount();
    });
    var pd = prefsDump();
    s["_prefs"] = pd;                                   // not a column; see compare()
    s["prefs"] = g(function () {
        if (pd === null) return "ERR";
        var ks = [];
        for (var k in pd) ks.push(k);
        ks.sort();
        var b = "";
        for (var i = 0; i < ks.length; i++) b += ks[i] + "=" + pd[ks[i]] + "\n";
        return ks.length + ":" + dstr(b);
    });
    s["props"] = g(function () {
        // `IJ_Props.txt` is in `Prefs.props`, not `Menus.menus` — measuring.md.
        //
        // A SIZE, ON PURPOSE, AND THE DERIVATION IS THE REASON -- #219. A size cannot see a
        // replacement, so this cell would be the weak shape of the caution #186 wrote if any
        // row could reach the table. None can, and that is measured rather than assumed:
        // `ij.Prefs.props` is written at three sites in the whole 1.54p tree, all three are
        // `IJ_Props.txt` arriving, and the only method holding them -- `Prefs.load` -- has no
        // call site behind a row. `IJ.init()` is the one that gets close, since `IJ.run` is the
        // driver below, and its guard's second conjunct is falsified by the env table's own
        // `Menus.getCommands().size()`. `tools/interlaunch.py --props` is the reader; the 49
        // other `props` writes in the tree are somebody else's table and it names each one.
        var p = staticField("ij.Prefs", "props");
        return p === null ? "ERR" : p.size();
    });
    s["files"] = g(filesStr);

    if (imp === null) {
        for (var i = 0; i < KEYS.length; i++)
            if (KEYS[i].indexOf("img.") === 0) s[KEYS[i]] = "noimage";
        return s;
    }
    var ip = null;
    try { ip = imp.getProcessor(); } catch (e) {}

    s["img.w"] = g(function () { return imp.getWidth(); });
    s["img.h"] = g(function () { return imp.getHeight(); });
    s["img.bd"] = g(function () { return imp.getBitDepth(); });
    s["img.n"] = g(function () { return imp.getStackSize(); });
    s["img.dims"] = g(function () {
        return imp.getNChannels() + "," + imp.getNSlices() + "," + imp.getNFrames();
    });
    s["img.slice"] = g(function () { return imp.getCurrentSlice(); });
    s["img.pos"] = g(function () { return imp.getC() + "," + imp.getZ() + "," + imp.getT(); });
    s["img.title"] = g(function () { return path(String(imp.getTitle())); });
    s["img.chg"] = g(function () { return imp.changes ? 1 : 0; });
    s["img.lock"] = g(function () { return imp.isLocked() ? 1 : 0; });
    s["img.dmin"] = g(function () { return imp.getDisplayRangeMin(); });
    s["img.dmax"] = g(function () { return imp.getDisplayRangeMax(); });
    s["img.lut"] = g(function () { return ip === null ? "none" : lutStr(ip); });
    s["img.px"] = g(function () { return stackDigest(imp); });
    s["img.labels"] = g(function () { return labelsDigest(imp); });
    s["img.roi"] = g(function () { return roiStr(imp.getRoi()); });
    s["img.ovl"] = g(function () { return ovlStr(imp); });
    s["img.thr"] = g(function () {
        if (ip === null) return "none";
        var lo = ip.getMinThreshold();
        return lo === ImageProcessor.NO_THRESHOLD ? "none" : lo + "-" + ip.getMaxThreshold();
    });
    s["img.cal"] = g(function () {
        var c = imp.getCalibration();
        return c.pixelWidth + "," + c.pixelHeight + "," + c.pixelDepth + "," +
               c.getUnit() + "," + c.fps + "," + c.frameInterval + "," + c.getFunction();
    });
    s["img.prop"] = g(function () {
        var p = imp.getProperties();
        if (p === null) return "none";
        var ks = [];
        var e = p.propertyNames();
        while (e.hasMoreElements()) ks.push(String(e.nextElement()));
        ks.sort();
        var b = "";
        for (var i = 0; i < ks.length; i++) b += ks[i] + "=" + p.getProperty(ks[i]) + "\n";
        return ks.length + ":" + dstr(path(b));
    });
    s["img.fi"] = g(function () {
        var fi = imp.getOriginalFileInfo();
        if (fi === null) return "none";
        var d = fi.directory === null ? "" : path(String(fi.directory));
        var n = fi.fileName === null ? "" : path(String(fi.fileName));
        var u = fi.url === null || String(fi.url).length === 0 ? "" : path(String(fi.url));
        return (d + n === "" ? "-" : d + n) + "|" + (u === "" ? "-" : u);
    });
    s["img.mag"] = g(function () {
        var c = imp.getCanvas();
        return c === null ? "none" : c.getMagnification();
    });
    s["img.win"] = g(function () {
        var w = imp.getWindow();
        if (w === null) return "none";
        var b = w.getBounds();
        return b.x + "," + b.y + "," + b.width + "," + b.height;
    });
    return s;
}

// Two pseudo-fields, appended after the state ones. `Executer.run` catches every
// Throwable and opens a TextWindow titled "Exception" (Executer.java:74-118) — a throw
// is a window, not a stack trace on our thread — and a dialog the dismisser cancelled is
// an effect too. Both are after-side facts, so both take part in the tier.
var EXTRA_KEYS = ["threw", "dlg", "stopped"];

// `obs` is the readable diff, `field=before>after`: what a person reads and what PyFiji
// is asserted against. `prefs` gets its changed keys named inside it, because a digest
// that moved tells a reader nothing about which of the 12 preference writers wrote what.
function compare(before, after, extras) {
    var moved = [];
    var changed = [];
    var pdelta = "";
    for (var i = 0; i < KEYS.length; i++) {
        var k = KEYS[i];
        var b = before[k], a = after[k];
        if (b === a) continue;
        changed.push(k);
        if (k === "prefs") {
            pdelta = prefsDelta(before["_prefs"], after["_prefs"]);
            moved.push(k + "=" + b + ">" + a + pdelta);
        } else {
            moved.push(k + "=" + b + ">" + a);
        }
    }
    for (var j = 0; j < EXTRA_KEYS.length; j++) {
        var ek = EXTRA_KEYS[j];
        if (extras[ek] === undefined) continue;
        changed.push(ek);
        moved.push(ek + "=" + extras[ek]);
    }
    return { obs: moved.length === 0 ? "-" : moved.join("; "), changed: changed,
             after: after, extras: extras, pdelta: pdelta };
}

// The observable's after-side: the after-value of every field *either* pass touched.
//
// The union is the whole point, and the smoke pass is what found it. "Did not move" and
// "moved to the value it already held" are the same outcome and not the same diff:
// `File > Open...` fronts an 8-bit image, so `img.bd` moves on the 16-bit specimen and
// stays put on the 8-bit one while both end at 8. Comparing changed-field sets calls
// that specimen-dependent; comparing after-values over the union calls it invariant,
// which is what it is.
//
// `prefs` contributes its *delta* rather than its digest, because the digest is a
// function of every other key and so differs across passes whenever anything else does.
function afterSide(m, union) {
    if (m.after === undefined) return m.obs;            // a pass that never ran
    var out = [];
    for (var i = 0; i < union.length; i++) {
        var k = union[i];
        if (k === "prefs")
            out.push("prefs=" + (m.pdelta === "" ? "-" : m.pdelta));
        else if (k === "threw" || k === "dlg" || k === "stopped")
            out.push(k + "=" + (m.extras[k] === undefined ? "-" : m.extras[k]));
        else
            out.push(k + "=" + m.after[k]);
    }
    return out.length === 0 ? "-" : out.join("; ");
}

// The after-side over EVERY field, which is what makes a one-specimen launch sufficient.
//
// `afterSide`'s union is (what pass a moved) OR (what pass b moved), and since #185 no launch
// knows the other's half. The fix is not to guess it: each launch writes all 44 fields and the
// joiner restricts to the union it can now compute from the two `changed` columns. The
// alternative -- write only the changed fields, and take an unchanged field's after-value to be
// the precondition -- is unsound in exactly the interesting direction, because the precondition
// is what a first-invocation-only effect drifts. #163's harvest found two fields on which it
// already disagrees with itself.
//
// `afterSide` and not a second encoder, so the joined table's `after_a` is the same string this
// instrument has always written, character for character, and the diff #185 asks for is a diff
// of measurements rather than of formats.
// A pass that never took a snapshot has no after-side at all, and `afterSide` answers that
// case by returning `obs` -- which is a sentence, not a field map, and a joiner that parsed it
// as one would invent fields. So say so in a token the joiner tests for, and let the joiner
// reproduce `afterSide`'s own answer. No row of the reference this replaces ever hit it; the
// path exists because `reset` can throw and one such pass must cost a cell rather than a run.
var NO_SNAPSHOT = "<no snapshot>";
var ALL_KEYS = KEYS.concat(EXTRA_KEYS);
function afterAll(m) {
    if (m.after === undefined) return NO_SNAPSHOT;
    return afterSide(m, ALL_KEYS);
}

function inList(arr, v) {
    for (var i = 0; i < arr.length; i++) if (arr[i] === v) return true;
    return false;
}
function unionOf(a, b) {
    var out = [];
    var i;
    for (i = 0; i < KEYS.length; i++)
        if (inList(a, KEYS[i]) || inList(b, KEYS[i])) out.push(KEYS[i]);
    for (i = 0; i < EXTRA_KEYS.length; i++)
        if (inList(a, EXTRA_KEYS[i]) || inList(b, EXTRA_KEYS[i])) out.push(EXTRA_KEYS[i]);
    return out;
}
function prefsDelta(b, a) {
    if (b === null || a === null) return "";
    var out = [];
    var k;
    for (k in a) {
        if (b[k] === undefined) out.push("+" + k + "=" + a[k]);
        else if (b[k] !== a[k]) out.push("~" + k + "=" + b[k] + ">" + a[k]);
    }
    for (k in b) if (a[k] === undefined) out.push("-" + k);
    out.sort();
    return out.length === 0 ? "" : "(" + out.join(",") + ")";
}

// ---------------------------------------------------------------- specimens
// measuring.md: make Fiji *write* the specimen, not only read one. Both are saved
// with ij1's own FileSaver and reopened through ij1's own Opener, so the reference's
// input is a file ij1 authored.
//
// Four rules with somewhere to show, and the two specimens disagree on each:
//   a rounding rule        A is 8-bit and holds 127 and 128; B is 16-bit
//   a display-range fallback  A's slice 1 holds the global extremes, B's holds neither
//   an overflow            B's values sit against the 16-bit ceiling
//   an axis transposition  A is square, B is 96x64 and asymmetric in x and y
var SPEC = {
    a: { file: PRIS + "/a.tif", w: 64, h: 64, n: 17, bd: 8 },
    b: { file: PRIS + "/b.tif", w: 96, h: 64, n: 16, bd: 16 }
};

function buildSpecimenA(p) {
    var st = new ImageStack(p.w, p.h);
    for (var z = 1; z <= p.n; z++) {
        var ip = new ByteProcessor(p.w, p.h);
        for (var y = 0; y < p.h; y++)
            for (var x = 0; x < p.w; x++)
                ip.set(x, y, (x * 4 + y * 7 + z * 11) % 256);
        if (z === 1) { ip.set(0, 0, 0); ip.set(1, 0, 255); ip.set(2, 0, 127); ip.set(3, 0, 128); }
        st.addSlice("A" + z, ip);
    }
    return new ImagePlus("s", st);
}
function buildSpecimenB(p) {
    var st = new ImageStack(p.w, p.h);
    for (var z = 1; z <= p.n; z++) {
        var ip = new ShortProcessor(p.w, p.h);
        for (var y = 0; y < p.h; y++)
            for (var x = 0; x < p.w; x++) {
                // Slice 1 is confined to 61000..62999, so it holds neither the global
                // minimum nor the global maximum: a display range taken from slice 1
                // and one taken from the stack are different numbers, which is the
                // only way that rule has anywhere to show.
                var v = (z === 1)
                    ? 61000 + ((x * 5 + y * 13) % 2000)
                    : 60000 + ((x * 5 + y * 13 + z * 29) % 5536);
                ip.set(x, y, v);
            }
        if (z === 2) { ip.set(0, 0, 65535); ip.set(1, 0, 60000); }
        st.addSlice("B" + z, ip);
    }
    var imp = new ImagePlus("s", st);
    imp.setDisplayRange(60000, 65535);
    return imp;
}

function writeSpecimens() {
    var k, p, imp;
    for (k in SPEC) {
        p = SPEC[k];
        if (new File(p.file).exists()) { p.digest = dfile(new File(p.file)); continue; }
        imp = (k === "a") ? buildSpecimenA(p) : buildSpecimenB(p);
        if (!new FileSaver(imp).saveAsTiffStack(p.file))
            throw new java.lang.RuntimeException("could not save specimen " + k);
        imp.close();
        p.digest = dfile(new File(p.file));
        say("wrote specimen " + k + " " + p.w + "x" + p.h + "x" + p.n +
            " " + p.bd + "-bit  " + p.digest);
    }
    // The fixed third image every row's `path=` option points at. Deliberately
    // specimen-independent: `File > Open...` opening this must be the same operation
    // on both passes, or it reads as specimen-dependent for no reason.
    var of = PRIS + "/o.tif";
    if (!new File(of).exists()) {
        var oi = new ByteProcessor(8, 8);
        for (var y = 0; y < 8; y++) for (var x = 0; x < 8; x++) oi.set(x, y, x * 8 + y);
        new FileSaver(new ImagePlus("o", oi)).saveAsTiff(of);
        say("wrote o.tif  " + dfile(new File(of)));
    }
}

function copyFile(src, dst) {
    var in_ = new FileInputStream(src);
    var out = new FileOutputStream(dst);
    var buf = new ByteArray(65536);
    var n = in_.read(buf);
    while (n > 0) { out.write(buf, 0, n); n = in_.read(buf); }
    in_.close();
    out.close();
}

// ---------------------------------------------------------------- precondition
// ADR 0014's fixed rich precondition, re-established before every row and printed as
// its own column. `Edit > Selection > Select None` on a freshly-opened image is
// null -> null, and "nothing moved" then reads as *this row does nothing* — false,
// and worse than a missing measurement because it arrives with evidence attached.
// 46 rows in four classes have nothing to move without a ROI or a clipboard.
//
// Two terms are specimen-relative and cannot be otherwise: a threshold in raw values
// means nothing across an 8-bit and a 16-bit image, and neither does a pixel edit. So
// the *rule* is fixed (20% and 78% of the specimen's own range) and the resolved
// numbers go in the per-pass column, where a reader can see them.
var ROI_X = 32, ROI_Y = 32, ROI_W = 16, ROI_H = 16;

function closeEverything() {
    var ids = WindowManager.getIDList();
    if (ids !== null) {
        for (var i = 0; i < ids.length; i++) {
            var im = WindowManager.getImage(ids[i]);
            if (im === null) continue;
            try { im.changes = false; } catch (e) {}
            try { im.unlock(); } catch (e) {}
            try { im.close(); } catch (e) {}
        }
    }
    var ws = WindowManager.getAllNonImageWindows();
    if (ws !== null) {
        for (var j = 0; j < ws.length; j++) {
            // Which branch each window takes, and why the close is bounded at all, is
            // `closeBounded`'s own header. Nothing here may be unbounded: this runs inside
            // `reset`, outside the per-command timeout.
            closeBounded(ws[j]);
        }
    }
    try { Undo.reset(); } catch (e) {}
    try { ImagePlus.resetClipboard(); } catch (e) {}
    try { Analyzer.setResultsTable(null); } catch (e) {}
    try { IJ.resetEscape(); } catch (e) {}
    drainEdt();
}

// Bounded, and that is the whole point. `EventQueue.invokeAndWait` has no timeout, and
// this is called from `reset()` — *outside* the per-command timeout — so a busy or blocked
// EDT stalls the sweep with nothing to end it. That is what happened: a launch stopped
// after one row with no timeout firing and no exception, because the stall was in the
// reset rather than in a command. `invokeLater` plus a latch gives the same barrier when
// the EDT is free and costs three seconds when it is not.
var CountDownLatch = Java.type("java.util.concurrent.CountDownLatch");
var TimeUnit = Java.type("java.util.concurrent.TimeUnit");
var edtStalls = 0;
var closeStalls = 0;
//: Which row's reset each stalled close happened on, and on which window. Named rather than
//: counted because the two launches must stall the *same way* or the contamination they leave is
//: asymmetric -- and asymmetric contamination is precisely what one specimen per launch was
//: supposed to remove. The joiner's env merge prints the two lists side by side when they differ.
var closeStallList = [];

// CLOSING A WINDOW IS BOUNDED FOR THE SAME REASON `drainEdt` IS, AND #185 PAID TWO LAUNCHES
// TO LEARN IT. `closeEverything` runs inside `reset`, which is OUTSIDE the per-command timeout,
// so anything unbounded here stalls the sweep with nothing to end it -- no exception, no
// timeout, and a log whose last line is a row that succeeded. It happened twice, both times on
// the reset that had to close a `Channels` dialog left by the row before, and both times the
// launch sat idle until it was killed.
//
// Three things in this call can block indefinitely and none of them is ours: `Window.dispose()`
// off the EDT is itself an `EventQueue.invokeAndWait`; two of the four `PlugInDialog.close()`
// overrides do a `synchronized(this) { notify(); }` handshake with the plugin's own thread; and
// `ColorPicker.close()` notifies every registered `IJEventListener`, which on this install is
// whatever Fiji has added.
//
// It is also **intermittent**, which is why no amount of reading found it: the two unbounded
// launches both died on the reset that follows `Channels Tool...`, and the first launch with the
// bound in place sailed past that row and caught `ContrastAdjuster[B&C]` three rows earlier
// instead. Same class of window, different instance, so the diagnosis is the class.
//
// So the close runs on a daemon thread with a bounded join. If it does not return we abandon
// the thread -- it is a daemon, so it cannot hold the JVM -- take the window out of the
// manager's list ourselves so the next snapshot does not count it, and **record the stall,
// with the row and the window, in its own env row**. A stall is then a line in the table
// instead of a dead launch, which is the difference between a measurement with a named flaw and
// no measurement at all. And it must be *named* rather than counted, because the window it
// abandons is left with its singleton uncleared -- so the row after it starts from a dirtier
// precondition, and if the two launches stall in different places that dirt is asymmetric.
function closeBounded(w) {
    var latch = new CountDownLatch(1);
    var th = new Thread(function () {
        try {
            // TextWindow.close(false) rather than close(): a Results window holding rows
            // prompts "Save N measurements?" (TextWindow.java:353) and our reset runs outside
            // IJ.run, so IJ.macroRunning() is false and the guard does not fire. The dismisser
            // is the backstop; this is the belt.
            if (w instanceof TextWindow) w.close(false);
            // `PlugInDialog` is the branch this reset did not have, and #163 measured what it
            // cost: eight of the nine unlicensed tiers. `ContrastAdjuster`, `ThresholdAdjuster`,
            // `Channels` and `ColorPicker` all extend `PlugInDialog extends java.awt.Dialog`
            // (PlugInDialog.java:9), not `PlugInFrame`, so they fell through to the `else` and
            // were `dispose()`d *without* ij1's own `close()` -- the only writer of
            // `instance = null` (ContrastAdjuster.java:1160-1162, ThresholdAdjuster.java:933-935,
            // Channels.java:303-305, ColorPicker.java:60-62). The next invocation then took
            // `instance.toFront(); return;` and the row's second pass measured nothing.
            //
            // The base `PlugInDialog.close()` (`:41-45`) does what the `else` already did, so
            // the win is entirely in those four overrides; and two of them write preferences on
            // the way out, which is harmless only because `closeEverything` is the first line of
            // `reset` and `restorePrefs` the third. Reorder those two and this branch starts
            // writing the precondition it measures.
            else if (w instanceof PlugInFrame) w.close();
            else if (w instanceof PlugInDialog) w.close();
            else { WindowManager.removeWindow(w); w.dispose(); }
        } catch (e) {
            try { WindowManager.removeWindow(w); } catch (e2) {}
            try { w.dispose(); } catch (e2) {}
        }
        latch.countDown();
    }, "cef-close");
    th.setDaemon(true);
    th.start();
    try {
        if (latch.await(CLOSE_MS, TimeUnit.MILLISECONDS)) return true;
    } catch (e) {}
    closeStalls++;
    var what = "?";
    try { what = describe(w); } catch (e) {}
    closeStallList.push(stepLabel + " -> " + what);
    say("close STALLED after " + CLOSE_MS + " ms on " + what +
        "; abandoning the thread and dropping the window from WindowManager");
    try { WindowManager.removeWindow(w); } catch (e) {}
    return false;
}

function drainEdt() {
    try {
        var latch = new CountDownLatch(1);
        EventQueue.invokeLater(function () { latch.countDown(); });
        if (!latch.await(3, TimeUnit.SECONDS)) edtStalls++;
    } catch (e) {}
}

// The settle: see SETTLE_DEADLINE_MS above for what it replaced and what it costs. The sample is
// three counts and never a title, so `Monitor Memory...`'s ticking window is quiet and a window
// that appears is not.
var settleMs = 0, settleSamples = 0, settleDeadlines = 0, settleMaxMs = 0;

function showingDialogCount() {
    var n = 0;
    try {
        var ws = AwtWindow.getWindows();
        for (var i = 0; i < ws.length; i++) {
            var s = false;
            try { s = ws[i].isShowing(); } catch (e) {}
            if (s && ws[i] instanceof Dialog) n++;
        }
    } catch (e) {}
    return n;
}
function settle() {
    var t0 = System.currentTimeMillis(), last = null, same = 0, samples = 0, why = "stable";
    while (true) {
        drainEdt();
        var s;
        try {
            var t = WindowManager.getNonImageTitles();
            s = (t === null ? 0 : t.length) + "/" + showingDialogCount() + "/" + dialogs.size();
        } catch (e) { s = "?/" + showingDialogCount() + "/" + dialogs.size(); }
        samples++;
        if (s === last) same++; else { same = 0; last = s; }
        var el = System.currentTimeMillis() - t0;
        if (same >= SETTLE_STABLE) break;
        if (el > SETTLE_DEADLINE_MS) { why = "deadline"; settleDeadlines++; break; }
        try { Thread.sleep(SETTLE_INTERVAL_MS); } catch (e) {}
    }
    var took = System.currentTimeMillis() - t0;
    settleMs += took;
    settleSamples += samples;
    if (took > settleMaxMs) settleMaxMs = took;
    return { ms: took, samples: samples, why: why };
}

function reset(which) {
    closeEverything();

    // Wipe and repopulate the working directory, so a file a previous row wrote is
    // never a later row's input and `Save` has a file of its own to overwrite.
    var fs = new File(W).listFiles();
    if (fs !== null) for (var i = 0; i < fs.length; i++) { try { fs[i]["delete"](); } catch (e) {} }
    copyFile(SPEC[which].file, W + "/s.tif");
    copyFile(PRIS + "/o.tif", W + "/o.tif");

    // Preferences first, then the window pin, because the restore would undo the pin.
    restorePrefs();

    // Before any window opens, so the cascade starts from the same place every row and
    // `img.win` measures what a command did rather than how many windows preceded it.
    // Both halves: the statics, and the preference the statics are derived from.
    resetWindowCascade();
    pinWindowLoc();

    // A static that pass A can move and pass B would inherit, and it holds the last
    // directory a *person* opened a file from — so pinning it is a redaction measure as
    // much as a determinism one.
    try { Java.type("ij.io.OpenDialog").setDefaultDirectory(W); } catch (e) {}

    try { Toolbar.getInstance().setTool(Toolbar.RECTANGLE); } catch (e) {}
    try { Toolbar.setForegroundColor(Color.white); } catch (e) {}
    try { Toolbar.setBackgroundColor(Color.black); } catch (e) {}

    // The second window first, so the specimen ends up frontmost and current.
    var second = new ImagePlus("second", new ByteProcessor(16, 16));
    second.show();

    var imp = IJ.openImage(W + "/s.tif");
    if (imp === null) throw new java.lang.RuntimeException("could not reopen specimen " + which);
    imp.show();
    drainEdt();
    try { WindowManager.setCurrentWindow(imp.getWindow()); } catch (e) {}

    imp.setSlice(1);                 // slice 1 is the slice both specimens shape
    var ip = imp.getProcessor();

    // The specimen's own range, so the threshold selects a comparable fraction of
    // both. `ImageStatistics` over the current slice, which is what a thresholding
    // command would see.
    var st = imp.getStatistics();
    var lo = Math.round(st.min + 0.20 * (st.max - st.min));
    var hi = Math.round(st.min + 0.78 * (st.max - st.min));

    imp.setRoi(new Roi(ROI_X, ROI_Y, ROI_W, ROI_H));
    var ov = new Overlay();
    ov.add(new Roi(4, 4, 8, 8));
    imp.setOverlay(ov);
    ip.setThreshold(lo, hi, ImageProcessor.NO_LUT_UPDATE);

    // An undoable edit just performed: the slot set the way a filter sets it, then a
    // pixel actually changed, so `Undo` has something to restore and `Revert` has a
    // difference from the file on disk to undo.
    Undo.setup(Undo.FILTER, imp);
    var was = ip.get(0, 1);
    var now = (was + 1) % (imp.getBitDepth() === 8 ? 256 : 65536);
    ip.set(0, 1, now);
    imp.changes = true;

    imp.copy(false);                 // a clipboard, for Edit > Paste and Clipboard's 6

    var rt = new ResultsTable();
    rt.incrementCounter(); rt.addValue("X", 1); rt.addValue("Y", 2);
    rt.incrementCounter(); rt.addValue("X", 3); rt.addValue("Y", 4);
    Analyzer.setResultsTable(rt);
    rt.show("Results");
    drainEdt();
    try { WindowManager.setCurrentWindow(imp.getWindow()); } catch (e) {}
    try { imp.getWindow().toFront(); } catch (e) {}
    drainEdt();

    var mag = "none";
    try { mag = imp.getCanvas().getMagnification(); } catch (e) {}
    var pre = "img=" + imp.getWidth() + "x" + imp.getHeight() + "x" + imp.getStackSize() +
        ":" + imp.getBitDepth() + "bit slice=1 mag=" + mag +
        " roi=" + ROI_X + "," + ROI_Y + "," + ROI_W + "," + ROI_H +
        " ovl=1:4,4,8,8 thr=" + lo + "-" + hi +
        " undo=FILTER edit=0,1:" + was + ">" + now + " chg=1" +
        " clip=" + ROI_W + "x" + ROI_H + " rt=2 wins=2 file=<tmp>/s.tif wpos=reset";
    return pre;
}

// ---------------------------------------------------------------- one command
function exceptionWindow() {
    // Executer.run swallows every Throwable and opens a TextWindow titled
    // "Exception" (Executer.java:113-117). That window *is* the THREW outcome.
    var ws = WindowManager.getNonImageWindows();
    if (ws === null) return null;
    for (var i = 0; i < ws.length; i++) {
        var w = ws[i];
        var t = "";
        try { t = String(w.getTitle()); } catch (e) {}
        if (t !== "Exception") continue;
        var text = "";
        try { text = String(w.getTextPanel().getText()); } catch (e) {}
        try { w.close(false); } catch (e) { try { w.dispose(); } catch (e2) {} }
        var f = path(text).replace(/[\r\n]+/g, " | ");
        return f.length > 300 ? f.substring(0, 300) + "..." : f;
    }
    return null;
}

// Some rows do not return **by design**, and a timeout alone turns each of them into a
// halt-and-relaunch. `Image ▸ Stacks ▸ Animation ▸ Start Animation [\]` is the clear
// case: `Animator.startAnimation` spins in `while (swin.getAnimate())` on the *calling*
// thread (`:112`), so it runs until something else stops it. That something is ij1's own
// `Stop Animation`, and this is the same switch it throws.
//
// Called only after the timeout has already fired, so it never touches a row that
// returned. What it stopped is recorded as a `stopped=` pseudo-field rather than left to
// be inferred from a bare `TIMED OUT` — the row's effect is that an animation is now
// running, and that is the legible form of it.
function quiesce() {
    var stopped = [];
    var ids = WindowManager.getIDList();
    if (ids === null) return null;
    for (var i = 0; i < ids.length; i++) {
        var im = WindowManager.getImage(ids[i]);
        if (im === null) continue;
        var w = null;
        try { w = im.getWindow(); } catch (e) {}
        if (w === null) continue;
        try {
            if (w.getAnimate !== undefined && w.getAnimate()) {
                w.setAnimate(false);
                stopped.push("animation");
            }
        } catch (e) {}
        try {
            if (w.running || w.running2) { w.running = false; w.running2 = false;
                                          stopped.push("window loop"); }
        } catch (e) {}
    }
    return stopped.length === 0 ? null : stopped.join(",");
}

// `options` is a parameter and not the constant `OPTIONS` because of #155: the same door has
// to be driveable with the string the `Recorder` says a click supplies. Every caller on the
// reference path passes nothing and gets `OPTIONS`, so the 424 rows are driven by the same
// statement they always were. `|| OPTIONS` and not a `=== undefined` test would be wrong if a
// caller ever passed `""` -- which no caller may, because an empty string makes
// `Macro.setOptions` remove the thread's entry (`Macro.java:99-100`) and every dialog show.
// `boundMs` is a third parameter for the same reason `options` is a second one: the sweep check
// (#177) drives rows it EXPECTS to hang, where a hang is the measurement and five minutes of it is
// only a cost. Every caller on the reference path passes nothing and gets `CMD_TIMEOUT_MS`, so the
// 424 rows are driven by the same statement they always were.
function runCommand(label, options, boundMs) {
    if (options === undefined || options === null) options = OPTIONS;
    if (boundMs === undefined || boundMs === null) boundMs = CMD_TIMEOUT_MS;
    if (options === "")
        throw new java.lang.RuntimeException("empty options would un-suppress every dialog");
    var res = { outcome: "OK", ms: 0, err: null, stopped: null };
    var body = new java.lang.Runnable(function () {
        try {
            // Best effort: makes IJ.error log instead of opening a modal
            // MessageDialog. runPlugIn clears the flag when it returns
            // (IJ.java:229), so it is set per command and the dismisser covers the
            // rest. IJ.error also calls Macro.abort(), which IJ.run turns into a
            // RuntimeException("Macro canceled") out of testAbort() — so a command
            // that *refuses* arrives here as a throw, with its message in the Log.
            IJ.redirectErrorMessages(true);
            IJ.run(label, options);
        } catch (e) {
            res.outcome = "THREW";
            // The exception's own string, not the stack: a Nashorn stack trace names
            // this script's absolute path, which would put `F:\PyFiji\tools\...` into a
            // committed column. The Log already carries what a refusal said.
            res.err = path(excMsg(e));
        }
    });
    // Named Run$_ so Macro.getOptions() answers on this thread (Macro.java:89) —
    // IJ.run would rename it anyway, but naming it here keeps the log readable.
    var th = new Thread(body, "Run$_cef");
    th.setDaemon(true);
    var t0 = System.currentTimeMillis();
    th.start();
    th.join(boundMs);
    if (th.isAlive()) {
        res.outcome = "TIMED OUT";
        res.stopped = quiesce();        // a loop ij1 has its own switch for
        th.join(5000);
        if (th.isAlive()) {
            try { th.interrupt(); } catch (e) {}
            th.join(3000);
        }
    }
    res.ms = System.currentTimeMillis() - t0;
    res.alive = th.isAlive();           // still alive => the run cannot continue safely
    return res;
}

function dialogsSeen() {
    var out = [];
    for (var i = 0; i < dialogs.size(); i++) out.push(String(dialogs.get(i)));
    return out.join(";");
}

function measure(label, which, options) {
    var pre = reset(which);
    dialogs.clear();
    var before = snapshot();
    // The armed window is the command plus its settle, so a write the EDT makes on the command's
    // behalf is inside it and one the reset makes is not. `main` is blocked in `th.join` for the
    // whole of it, which is what makes the thread column an attribution rather than a decoration.
    armWrites();
    var res = runCommand(label, options);
    settle();
    var wr = drainWrites();

    var extras = {};
    var exc = exceptionWindow();
    if (exc !== null) {
        if (res.outcome === "OK") res.outcome = "THREW";
        extras["threw"] = exc;
    } else if (res.err !== null) {
        extras["threw"] = res.err.length > 200 ? res.err.substring(0, 200) + "..." : res.err;
    }
    var dlg = dialogsSeen();
    if (dlg.length > 0) extras["dlg"] = dlg;
    if (res.stopped !== null && res.stopped !== undefined) extras["stopped"] = res.stopped;

    var m = compare(before, snapshot(), extras);
    m.pre = pre;
    m.outcome = res.outcome;
    m.ms = res.ms;
    m.alive = res.alive;
    m.writes = wr;
    return m;
}

// ------------------------------------------------- #155: what a click's dialogs would answer
// `GenericDialog.getNextBoolean` (`:1343-1345`) records the checkbox's **current state** and
// only then throws it away for the macro answer:
//
//     Checkbox cb = (Checkbox)(checkbox.elementAt(cbIndex));
//     if (recorderOn) recordCheckboxOption(cb);      // cb.getState(): the click's answer
//     boolean state = cb.getState();
//     if (macro) state = isMatch(macroOptions, key+" ");   // false unless the key is present
//
// So with the Recorder on, one run of a row under the *harness's* options string writes down
// the arguments a **default-accepting click** would have supplied — measured, per row, rather
// than read off 226 `Prefs.*` and field expressions the scan cannot evaluate. That is #155's
// whole instrument and it costs one command per row.
//
// THREE THINGS IT TAKES TO GET THE ANSWER OUT, EACH FOUND BY READING RATHER THAN BY RUNNING
// ------------------------------------------------------------------------------------------
// **`recordInMacros` is the gate, not `record`.** `showDialog()` under macro options sets
// `recorderOn = Recorder.record && Recorder.recordInMacros` (`GenericDialog.java:1511`), and
// the `Recorder` constructor sets `recordInMacros = false` (`Recorder.java:59`). Both statics
// have to be true or every `getNext*` records nothing and the pass is silently empty.
//
// **The instance is required even though `recordOption` does not check for one.**
// `Recorder.recordOption` appends to a static (`:472-482, :521-534`) with no `recordingEnabled()`
// test, so the options *accumulate* without a window -- but `Executer.run:66-68` wraps the
// command in `setCommand`/`saveCommand` whenever `IJ.recording()`, and `saveCommand` ends with
// `commandName = null; commandOptions = null;` **outside** its `recordingEnabled()` guard
// (`Recorder.java:683-684`). So by the time the command returns the static is already cleared,
// and the textArea -- which needs the instance -- is the only surviving copy.
//
// **The window is created after the before-snapshot and closed before the command's effect is
// read, because it is not measured here at all.** This pass takes no snapshots: its output is a
// string, and mixing the two would put `wins=Recorder` in an observable that has to be diffable
// against a committed cell. The measuring pass is `measure()` with a different options string.
//
// AND ONE THING THE TICKET'S OWN PREMISE GOT WRONG, WHICH THIS CANNOT FIX
// -----------------------------------------------------------------------
// #155 and `the-macro-fork.md` §9 both say `IJ.setupDialog` records `stack` or `slice`
// (`IJ.java:1287,1291`) and that the recorded string therefore answers *Process Stack?* too.
// **Both recording sites sit below the `macroOptions!=null` early return** (`:1263-1268`), so
// under this door -- the only door the reference has -- `setupDialog` returns before it can
// record anything. The Recorder cannot say which arm a click takes there, and nothing can,
// because that dialog has no default to accept: it has three buttons and the user picks one.
// What it *does* have is a focused button, and it is **Yes** (`YesNoCancelDialog.java:63,124`),
// which is the arm the reference does not hold. Hence `STACK_PASS` below.
function recorderText() {
    var r = Recorder.getInstance();
    if (r === null) return null;
    var t = null;
    try { t = String(r.getText()); } catch (e) {}
    return t;
}

// ij1's own four renames, transcribed from `Recorder.saveCommand` (`:565-583`) so a recorded
// line can be matched back to the label that produced it. `Make Binary` only becomes
// `Convert to Mask` for a single-slice image and both specimens are stacks, so that arm is
// unreachable here -- transcribed anyway, because a reader matching by label needs to know the
// set is four rather than three.
function recordedAs(label) {
    if (label === "Duplicate Image...") return "Duplicate...";
    if (label === "Add Shortcut by Name... ") return "Add Shortcut... ";
    return label;
}

var RUN_LINE = /^run\("((?:[^"\\]|\\.)*)"(?:,\s*"((?:[^"\\]|\\.)*)")?\);$/;

// The options out of a recorded macro, or `null` when the row recorded no `run(...)` line.
// `null` is a *finding* rather than a failure: `saveCommand` rewrites four families into
// something other than a `run` call -- `open(path)` for `Open...`/`URL...`, `saveAs(fmt, path)`
// for every Save As row (`isSaveAs()`), `newImage(...)` for `Image...`, and a bare
// `//run("...")` comment for the four window-toggling rows -- and a row whose own code calls
// `IJ.run` loses its line altogether, because the nested `setCommand` overwrites `commandName`
// and the nested `saveCommand` nulls it before the outer one looks.
//
// Last match wins: `Executer.run` calls `saveCommand` after `runCommand` returns (`:66-68`), so
// the outer row's own line is the last one a nested command could not have written.
// `tools/recorded_defaults.py` holds the second implementation of this function and `--check`
// re-derives every committed `rec_*` from the committed macro lines, which is the assertion that
// the extraction is not doing something only one reader believes.
function recordedOptions(lines, label) {
    if (lines === null) return null;
    var want = recordedAs(label);
    for (var i = lines.length - 1; i >= 0; i--) {
        var m = RUN_LINE.exec(String(lines[i]).replace(/^\s+|\s+$/g, ""));
        if (m === null) continue;
        if (String(m[1]) !== want) continue;
        return m[2] === undefined ? "" : String(m[2]);
    }
    return null;
}

// **Redaction inside the string literals only**, which is where a path in a recorded macro can
// be. `path()` collapses a `<home>` subpath or a still-absolute path *to the end of its line*, and
// that rule is right for a Log line and wrong for a macro line: the first smoke launch collapsed
// one of `Make Binary`'s two recorded lines to a bare `<elsewhere>`, taking the method name and
// the closing `");` with it. Confining the collapse to the literal it belongs in loses nothing a
// reader is entitled to -- the same `path()` runs over the same argument text -- and it keeps the
// redacted line parseable, so the parse committed and the parse driven cannot disagree.
//
// The balance check is not decoration. Splitting on `"` assigns literals to the odd indices only
// while the quotes are balanced; an escaped `\"` would flip that assignment and send a path
// through unredacted, so an even part count falls back to redacting the whole line. Failing
// towards *more* redaction is the direction `path()`'s own docstring argues for.
function redactMacroLine(line) {
    var parts = String(line).split("\"");
    if (parts.length % 2 === 0) return path(line);
    for (var i = 1; i < parts.length; i += 2) parts[i] = path(parts[i]);
    return parts.join("\"");
}

// Extraction runs twice, once over the raw lines and once over the redacted ones: the raw parse is
// what gets driven, the redacted parse is what gets committed, and `--check` re-derives the second
// offline. With `redactMacroLine` above they agree by construction; `redactionMoved` is kept as
// the assertion of that rather than as a hedge against it.
function recordPass(label, which) {
    var out = { pre: "-", outcome: "OK", ms: 0, lines: [], shown: [],
                rec: null, recShown: null, err: null };
    out.pre = reset(which);
    dialogs.clear();
    var rec = null;
    try {
        rec = new Recorder(false);           // :48 -- no `show()`, so no window on screen
        Recorder.record = true;              // :56 sets it, restated because `close()` clears it
        Recorder.recordInMacros = true;      // :59 sets it FALSE; this is the gate
        var res = runCommand(label);
        out.outcome = res.outcome;
        out.ms = res.ms;
        if (res.err !== null) out.err = res.err;
        var text = recorderText();
        if (text !== null && text.length > 0) {
            var raw = text.split("\n");
            for (var i = 0; i < raw.length; i++) {
                if (String(raw[i]).replace(/^\s+|\s+$/g, "").length === 0) continue;
                out.lines.push(String(raw[i]));
                out.shown.push(redactMacroLine(raw[i]));
            }
        }
        out.rec = recordedOptions(out.lines, label);
        out.recShown = recordedOptions(out.shown, label);
    } catch (e) {
        out.outcome = "THREW";
        out.err = path(excMsg(e));
    } finally {
        try { if (rec !== null) rec.close(); } catch (e2) {}
        Recorder.record = false;
        Recorder.recordInMacros = false;
    }
    var dlg = dialogsSeen();
    if (dlg.length > 0) out.dlg = dlg;
    return out;
}

// The string the drive pass gets: the reference's own options with the click's answers added,
// which changes **one** variable. Driving `rec` alone would change two -- it would also drop
// the `path=` stand-in the reference gives every row for the file a user would have chosen --
// and a cell that differed then would not say which change moved it.
//
// A duplicate `path=` is harmless and is left in rather than filtered: `Macro.getValue` takes
// the first match (`Macro.java:120-124`), and a row that recorded its own path recorded the
// same file this string already names.
function driveString(rec) {
    if (rec === null) return OPTIONS;
    var extra = String(rec).replace(/^\s+|\s+$/g, "");
    return extra.length === 0 ? OPTIONS : OPTIONS + " " + extra;
}

// The same string for the `drive_*` column, built from the **already redacted** parts rather than
// by redacting the joined one. `path()` on the join would collapse at the first absolute path and
// eat the recorded half, and `tools/recorded_defaults.py:drive_string` -- which `--check` runs over
// the committed `rec_*` -- composes the redacted parts in exactly this order.
function driveShown(recShown) {
    if (recShown === null) return path(OPTIONS);
    var extra = String(recShown).replace(/^\s+|\s+$/g, "");
    return extra.length === 0 ? path(OPTIONS) : path(OPTIONS) + " " + extra;
}

// **`""` and `" "` are different measurements and the column has to say so.** A row whose dialog
// was read with every box clear records `" "` (`recordCheckboxOption`'s else arm, which sets
// `commandOptions` to a single space); a row where *nothing at all* was recorded leaves
// `commandOptions` null and `saveCommand` writes `run("Label");`. The first is an answer -- the
// click ticks nothing -- and the second is the absence of one.
//
// The absence has a cause worth naming, because it is a whole family of this scope. An
// `ExtendedPlugInFilter` that reads its dialog only through `dialogItemChanged` records nothing
// under this door: `showDialog()` calls `dispose()` **before** it assigns `recorderOn`
// (`GenericDialog.java:1509-1512`), `dispose()` calls `finalizeRecording()`
// (`:1943-1951, :1573-1590`), and that is where the listener runs -- with `recorderOn` still
// false. Under a click the order is the other way round, which is why a click *does* record one.
// The first smoke launch found it on `Remove Outliers...`, whose radius and threshold fields are
// read only in `dialogItemChanged`.
function differsOf(ra, rb, driveA, driveB) {
    if (ra.rec === null && rb.rec === null) return "no run line";
    if (isBlank(ra.rec) && isBlank(rb.rec)) return "nothing recorded";
    var addedA = driveA !== OPTIONS, addedB = driveB !== OPTIONS;
    if (addedA && addedB) return "both";
    if (addedA) return "a only";
    if (addedB) return "b only";
    return "neither";
}

// `""` -- nothing recorded -- as against `" "`, which is a dialog read with every box clear.
function isBlank(rec) { return rec !== null && String(rec).length === 0; }

// ---------------------------------------------------------------- the walk
// Same walk and the same classification as command_inventory.js, so the two files
// agree on what "an ij1-backed row" is. `splitEntry` is copied verbatim rather than
// paraphrased: the argument is what distinguishes eleven `Commands` rows from each
// other, and it is what the NO INSTRUMENT and excluded sets are keyed on.
function splitEntry(entry) {
    var s = String(entry);
    var open = s.indexOf("(");
    if (open < 0) return [s, ""];
    var arg = s.substring(open + 1, s.lastIndexOf(")"));
    arg = arg.replace(/^["']/, "").replace(/["']$/, "");
    return [s.substring(0, open), arg];
}

function isRecentFile(prefix, label) {
    return / > Open Recent$/.test(prefix)
        || /^[A-Za-z]:[\\\/]/.test(label)
        || /^\\\\/.test(label);
}

var rowsByLabel = {};
var order = [];
var leaves = 0, ij1Rows = 0;

function walkMenu(menu, prefix, cmds) {
    var n = menu.getItemCount();
    for (var i = 0; i < n; i++) {
        var item;
        try { item = menu.getItem(i); } catch (e) { continue; }
        var label = String(item.getLabel());
        if (item instanceof AwtMenu) { walkMenu(item, prefix + " > " + label, cmds); continue; }
        if (label === "-") continue;
        leaves++;
        if (isRecentFile(prefix, label)) continue;
        var entry = cmds.get(label);
        if (entry === null) continue;
        var pair = splitEntry(entry);
        var klass = pair[0];
        if (klass.indexOf("ij.") !== 0) continue;      // the survey's own rule
        ij1Rows++;
        var full = prefix + " > " + label;
        if (rowsByLabel[label] === undefined) {
            rowsByLabel[label] = { label: label, klass: klass, arg: pair[1], paths: [full] };
            order.push(label);
        } else {
            rowsByLabel[label].paths.push(full);
        }
    }
}

// ---------------------------------------------------------------- run
var halted = false;
try {

var ij = IJ.getInstance();
if (ij === null) throw new java.lang.RuntimeException("no ImageJ instance");

env("fiji.version", IJ.getVersion());
env("java.version", System.getProperty("java.version"));

var cmds = Menus.getCommands();
env("Menus.getCommands().size()", cmds.size());

var mbar = ij.getMenuBar();
for (var m = 0; m < mbar.getMenuCount(); m++) {
    var top = mbar.getMenu(m);
    walkMenu(top, String(top.getLabel()), cmds);
}
try {
    var popup = Menus.getPopupMenu();
    if (popup !== null) walkMenu(popup, "<popup>", cmds);
} catch (e) { say("popup walk failed: " + trace(e)); }

env("menu leaves walked", leaves);
env("ij1-backed rows", ij1Rows);
env("distinct labels", order.length);
say("walk: " + ij1Rows + " ij1-backed rows on " + order.length + " distinct labels");

env("quit guard", guardAgainstQuit());

writeSpecimens();
PREFS_BASE = snapshotPrefs();
env("preferences restored before every pass",
    (PREFS_BASE === null ? "NO - reflection failed"
                         : PREFS_BASE.size() + " keys snapshotted at startup, sha256/8=" +
                           prefsDigest(PREFS_BASE)) +
    "; ij1's *static* caches of preference values are NOT restored, so a row that sets " +
    "one (Fresh Start sets Prefs.blackBackground) still reaches the pass after it");
env("window location pinned at", calibrateWindowLoc() +
    " (derived by ij1 itself with `" + Java.type("ij.gui.ImageWindow").LOC_KEY +
    "` removed, then frozen)");
env("specimen a", SPEC.a.w + "x" + SPEC.a.h + "x" + SPEC.a.n + " " + SPEC.a.bd + "-bit  sha256/8=" + SPEC.a.digest);
env("specimen b", SPEC.b.w + "x" + SPEC.b.h + "x" + SPEC.b.n + " " + SPEC.b.bd + "-bit  sha256/8=" + SPEC.b.digest);
env("options string", OPTIONS.split(W).join("<tmp>"));

// ---------------------------------------------------------------- #177: the sweep check
// A THIRD ENTRY, AND IT MEASURES THE INSTRUMENT RATHER THAN A ROW.
// `PYFIJI_CEF_SWEEPCHECK=1` drives a dozen named rows twice -- once with the sweep thread's hide
// path as it was (`HIDE_ON_SWEEP_THREAD`) and once as it is -- writes
// `settle-and-sweep.tsv` plus `settle-and-sweep-env.tsv`, and halts. Not one statement of the
// reference walk runs, so `command-effects.tsv` gains nothing.
//
// It is here rather than in a probe of its own for the reason the re-drive is here: **a probe that
// copies the dismisser measures a copy.** The scratch probe that found this did copy it, and the
// copy is exactly what a reader would then have to be asked to trust. These arms call the harness's
// own `sweepDialogs`, `hideDialog`, `runCommand`, `settle` and `winsStr`.
//
// Bounds are short (8-40 s, not 300) because a row that hangs here is the measurement rather than a
// loss, and every hung row is force-disposed afterwards so the next one starts clean.
var SWEEPCHECK = System.getenv("PYFIJI_CEF_SWEEPCHECK");
if (SWEEPCHECK !== null && String(SWEEPCHECK) !== "0" && String(SWEEPCHECK) !== "1")
    throw new java.lang.RuntimeException(
        "PYFIJI_CEF_SWEEPCHECK=" + SWEEPCHECK + " is neither 0 nor 1. An unrecognised value must " +
        "not read as off, because the arm it silences is the one that shows the defect.");
if (SWEEPCHECK !== null && String(SWEEPCHECK) === "1" && SPECIMEN !== null)
    throw new java.lang.RuntimeException(
        "PYFIJI_CEF_SPECIMEN=" + SPECIMEN + " asks for a sweep and PYFIJI_CEF_SWEEPCHECK=1 asks " +
        "for the sweep check; these are different instruments writing different tables.");
// The same refusal #185 paid a launch to learn, in the one direction it does not yet cover: this
// entry sits ABOVE the re-drive's, so a stale plan would be silently ignored rather than obeyed.
// The path is spelled twice on purpose -- `REDRIVE_PLAN` is declared below this block, and a
// forward reference would read as deliberate when it was an accident.
if (SWEEPCHECK !== null && String(SWEEPCHECK) === "1" &&
    new File(REPO + "/build/rd155/redrive.txt").exists())
    throw new java.lang.RuntimeException(
        "PYFIJI_CEF_SWEEPCHECK=1 asks for the sweep check and build/rd155/redrive.txt asks for a " +
        "re-drive; these are different instruments writing different tables. Rename the plan.");
if (SWEEPCHECK !== null && String(SWEEPCHECK) === "1") {
    var SC_TSV = OUT + "/settle-and-sweep.tsv";
    var SC_ENV = OUT + "/settle-and-sweep-env.tsv";
    var scw = new OutputStreamWriter(new FileOutputStream(SC_TSV), "UTF-8");
    var scew = new OutputStreamWriter(new FileOutputStream(SC_ENV), "UTF-8");
    var SC_HEADER = ["arm", "round", "label", "outcome", "ms", "dlg", "settle_ms",
                     "settle_samples", "settle_why", "state", "wins_before", "wins_after",
                     "latency_ms", "note"];
    scw.write(tsv(SC_HEADER) + "\n");
    scw.flush();
    scew.write(tsv(["key", "value"]) + "\n");
    scew.flush();
    function senv(k, v) { scew.write(tsv([k, v]) + "\n"); scew.flush(); say("[sc] " + k + ": " + v); }

    // The state triple the settle samples, read once more for the row: it is what makes
    // "one showing dialog and no sighting" a readable cell rather than an absence.
    function scState() {
        var n = 0;
        try {
            var t = WindowManager.getNonImageTitles();
            n = (t === null ? 0 : t.length);
        } catch (e) {}
        return n + "/" + showingDialogCount() + "/" + dialogs.size();
    }
    function scThread(th, tag) {
        var st = "?";
        try { st = String(th.getState()); } catch (e) {}
        var frames = [];
        try {
            var tr = th.getStackTrace();
            for (var fi = 0; fi < tr.length && frames.length < 6; fi++) {
                var s = String(tr[fi]);
                if (s.indexOf("jdk.nashorn") === 0 || s.indexOf("java.lang.invoke") === 0) continue;
                frames.push(s);
            }
        } catch (e) {}
        senv("thread: " + tag, "state=" + st + "  " + frames.join(" < "));
    }
    function scForceDispose() {
        var ws = AwtWindow.getWindows();
        for (var fd = 0; fd < ws.length; fd++) {
            var fw = ws[fd], fs = false;
            try { fs = fw.isShowing(); } catch (e) {}
            if (!fs || !(fw instanceof Dialog)) continue;
            // Always through the EDT here: this runs on the main thread, which is the one thread
            // that must not be parked, and it is the same argument `hideDialog` now makes.
            EventQueue.invokeLater((function (ww) {
                return function () {
                    try { ww.setVisible(false); } catch (e) {}
                    try { ww.dispose(); } catch (e) {}
                };
            })(fw));
        }
        drainEdt();
    }
    var scArm = "verbatim", scRound = 0;
    function scRow(label, boundMs, note, fontsLatency) {
        scRound++;
        dialogs.clear();
        stepLabel = label;
        var wb = winsStr();
        var res = runCommand(label, OPTIONS, boundMs);
        var lat = -1;
        if (fontsLatency === true) {
            // `SimpleCommands.showFonts` starts a Thread and returns, so the question this row
            // asks is not what changed but WHEN: poll at 5 ms until a non-image window appears.
            var t0l = System.currentTimeMillis(), n0 = 0;
            try {
                var t0t = WindowManager.getNonImageTitles();
                n0 = (t0t === null ? 0 : t0t.length);
            } catch (e) {}
            while (System.currentTimeMillis() - t0l < 4000) {
                var nn = 0;
                try {
                    var tt = WindowManager.getNonImageTitles();
                    nn = (tt === null ? 0 : tt.length);
                } catch (e) {}
                if (nn > n0) { lat = System.currentTimeMillis() - t0l; break; }
                if (dialogs.size() > 0) { lat = System.currentTimeMillis() - t0l; break; }
                try { Thread.sleep(5); } catch (e) {}
            }
        }
        var st = settle();
        var dlg = dialogsSeen();
        scw.write(tsv([scArm, scRound, label, res.outcome, res.ms, dlg.length === 0 ? "-" : dlg,
                       st.ms, st.samples, st.why, scState(), wb, winsStr(),
                       lat < 0 ? "-" : lat, note]) + "\n");
        scw.flush();
        say("[sc] " + scArm + " " + scRound + " " + label + "  " + res.outcome + "  " + res.ms +
            " ms  dlg=" + (dlg.length === 0 ? "-" : dlg) + "  settle=" + st.ms + "/" + st.samples);
        if (res.alive || res.outcome === "TIMED OUT") scForceDispose();
        return res;
    }

    senv("mode", "sweep check (#177) -- command-effects.tsv is not written");
    senv("what the two arms differ in",
         "hideDialog's no-button branch: arm `verbatim` runs setVisible(false) and dispose() on " +
         "the sweep thread, which is what every committed half of command-effects.tsv was taken " +
         "with; arm `fixed` posts both to the EDT. Nothing else changes, and both arms call the " +
         "harness's own sweepDialogs rather than a copy of it.");
    senv("settle rule", "stable for " + SETTLE_STABLE + " samples at " + SETTLE_INTERVAL_MS +
         " ms on non-image window count / showing dialogs / sightings, ceiling " +
         SETTLE_DEADLINE_MS + " ms; it replaced a flat 60 ms sleep");
    senv("state triple", "non-image window count / showing java.awt.Dialogs / dismisser sightings, " +
         "sampled after the settle. `0/1/0` is the defect in one cell: a modal box on screen that " +
         "nothing has seen.");
    senv("main window before", String(IJ.getInstance().getBounds()) + " insets " +
         String(IJ.getInstance().getInsets()) + " warningString=" +
         String(IJ.getInstance().getWarningString()));

    // ---- arm A: the hide path as every committed half was taken with
    HIDE_ON_SWEEP_THREAD = true;
    scThread(dismisser, "verbatim, before the chooser");
    scRow("About This Submenu...", 8000, "control: the box, before the chooser");
    scRow("Measure...", 20000, "the walk's one Swing JFileChooser (corpus row 340)");
    scThread(dismisser, "verbatim, after the chooser -- the parked frame");
    scRow("About This Submenu...", 8000, "the same box, after the chooser");
    scRow("Insert...", 8000, "a second box, to show it is the sweep and not the row");
    scThread(dismisser, "verbatim, at the end of the arm");
    senv("sweeps under the verbatim arm", "the sweep thread is not coming back, so the fixed arm " +
         "runs on a second one; a launch has exactly one dismisser and this mode is the only " +
         "place two exist");

    // ---- arm B: the fix
    HIDE_ON_SWEEP_THREAD = false;
    var dismisser2 = new Thread(function () {
        while (watchOn) {
            try { sweepDialogs(); } catch (e) {}
            try { Thread.sleep(120); } catch (e) { return; }
        }
    }, "cef-dismisser-2");
    dismisser2.setDaemon(true);
    dismisser2.start();
    scArm = "fixed";
    scRow("About This Submenu...", 8000, "control: the box, before the chooser");
    scRow("Measure...", 20000, "the same chooser");
    scThread(dismisser2, "fixed, after the chooser");
    scRow("About This Submenu...", 8000, "the same box, after the chooser");
    scRow("About This Submenu...", 8000, "and again");
    scRow("Refresh Menus", 40000, "#187's sixth row: #175 measured a box titled Message here");
    scRow("Select Next Lane", 20000, "#187's four GelAnalyzer rows, with no image open");
    scRow("Plot Lanes", 20000, "#187, no image open");
    scRow("Re-plot Lanes", 20000, "#187, no image open");
    scRow("Label Peaks", 20000, "#187, no image open");
    closeEverything();
    scRow("Select None", 8000, "quiet row: what the settle costs a row that spawns nothing");
    scRow("Select None", 8000, "quiet row again");
    // The other empty cell. The static is nulled between rounds because two launches make every
    // row a first invocation and one launch driving it three times does not.
    for (var fq = 0; fq < 3; fq++) {
        scRow("Fonts...", 8000, "the row whose window arrives after the command returns", true);
        scForceDispose();
        try {
            var fld = Java.type("ij.plugin.Text").class.getDeclaredField("gd");
            fld.setAccessible(true);
            fld.set(null, null);
        } catch (e) {}
    }
    scRow("Insert...", 8000, "regression: a box the verbatim arm caught, still caught");
    scRow("Brightness/Contrast...", 8000,
          "regression: a non-modal tool window the verbatim arm caught, still caught");
    scThread(dismisser2, "fixed, at the end of the arm");
    senv("main window after", String(IJ.getInstance().getBounds()) + " insets " +
         String(IJ.getInstance().getInsets()) + " warningString=" +
         String(IJ.getInstance().getWarningString()));
    senv("rows driven", scRound + " over 2 arms");

    watchOn = false;
    try { Thread.sleep(300); } catch (e) {}
    scw.flush();
    scw.close();
    scew.flush();
    scew.close();
    // `say` writes to `logw`, so the last line goes out BEFORE the log is closed. The first run of
    // this mode closed the log and then said so, which threw past the halt and left the JVM up
    // with 20 good rows on disk -- a tail that loses the process, not the data.
    say("sweep check written: " + SC_TSV);
    try { tsvw.flush(); tsvw.close(); } catch (e) {}
    try { logw.flush(); logw.close(); } catch (e) {}
    Runtime.getRuntime().halt(0);
}

// ---------------------------------------------------------------- #155: the re-drive
// **A branch that never returns**, which is the point: if `redrive.txt` is present this launch
// re-drives a named row list and halts, so not one statement of the reference path below can run.
// #155's fourth criterion is that `command-effects.tsv` comes back byte-identical, and the cheapest
// way to be sure of that is for the file never to be written -- `tsvw` is opened above in append
// mode, so the halt is what keeps it empty of new rows rather than an argument about which loop was
// skipped.
//
// TWO PHASES, IN TWO JVMs, AND THE CONTROL IS WHAT SAID SO
// --------------------------------------------------------
// The obvious shape is one loop that records a row's click arguments and then immediately drives
// them. It was the first shape, it ran 33 rows, and **its own control refused it**: four rows whose
// drive string was the reference's own options did not reproduce the reference's cell, and all four
// came back with an *empty* observable where the reference had a real one.
//
// The cause is the row count, not the row. `reset()` restores the preferences map, the window
// cascade and the specimen -- but a row's **first invocation in a JVM** can do things a later one
// cannot: create a preference key that was absent, open a singleton window that is now already
// open, populate a static cache. `Point Tool...` reads `prefs=(+.point.size=1,+.point.type=0)` in
// the reference and nothing at all on a second run; the three `ContrastAdjuster` rows read
// `wins=…|B&C` and then nothing. So a drive pass that follows two record passes of the same row is
// that row's **third** invocation, and the committed cell it is being diffed against is a **first**.
//
// **The reference has the same asymmetry inside itself, which is the finding worth carrying.** Its
// pass a is a row's first invocation and its pass b is the second, so for a row whose observable
// includes a first-time-only effect the two passes differ *for that reason* -- and the row is then
// tiered `specimen-dependent` on an artefact of run order rather than on the specimens. All four
// rows above are tiered that way. See `docs/wayfinder/recorded-defaults.md`.
//
// Hence: **phase `record` writes strings and takes no snapshots; phase `drive` runs in a fresh JVM
// and is each row's first invocation there.** The plan file names the phase. The strings cross the
// gap through `build/rd155/recorded-strings.tsv`, which is a working file under a gitignored
// directory and holds the **raw** options -- the committed columns are the redacted ones, and they
// are redacted by the launch that recorded them so the drive launch never has to re-derive them.
//
// The plan is `label \t passes`, written by `tools/recorded_defaults.py --plan`: `record,drive` for
// every row, plus `stack` for the seven that reach `IJ.setupDialog`. The row list lives on the
// Python side because it is a *query* over `macro-fork.tsv` and `command-effects.tsv` -- #142's rule
// that a scope is derived and never hand-typed.
//
// **The re-drive's plan, strings and tables live in a stable directory, and `OUT` stays per run.**
// The two halves of #61's fix do different jobs and only one applies here. A per-run *working
// directory* is what stops two launches sharing a specimen and a pristine copy, and that is still
// `OUT`. A per-run *table* would make resume impossible -- `PYFIJI_RUN_DIR` is keyed on the
// launching process's pid (`fiji_locks.run_dir`) -- and resume across launches is now structural
// rather than a convenience, because the two phases are two launches by design. What keeps a second
// run off these tables is the `fiji-session` lock plus append-with-resume-by-label.
//
// `tools/recorded_defaults.py:PLAN_DIR` is the same path on the Python side, and
// `tests/test_recorded_defaults.py` asserts the two agree -- a contract between two files spelt
// twice is a contract that drifts.
var RD_DIR = REPO + "/build/rd155";
var REDRIVE_PLAN = RD_DIR + "/redrive.txt";
var RD_STRINGS = RD_DIR + "/recorded-strings.tsv";
var RD_TSV = RD_DIR + "/recorded-defaults.tsv";
var RD_MACROS = RD_DIR + "/recorded-macros.tsv";
// A single space, **built rather than typed.** A whitespace-only string literal here was silently
// written into this file as a NUL byte, and `tsv()`'s C0 collapse then hid it by mapping the NUL
// back to a space on disk -- so the data was right, the source was not, and `grep -I` stopped
// reading this file at all (which `docs/agents/measuring.md` already names as the hazard that
// blinded a redaction sweep). `tests/test_recorded_defaults.py` asserts no instrument holds a NUL.
//
// It is the on-disk spelling of `null` for a recorded options string, because a *blank* recorded
// string is a different measurement from no recorded line at all and TSV cannot tell an empty field
// from an absent one.
var NO_LINE = String.fromCharCode(32);
var RD_STRINGS_HEADER = ["label", "outcome_a", "ms_a", "raw_a", "rec_a",
                         "outcome_b", "ms_b", "raw_b", "rec_b", "differs", "note"];
var RD_HEADER = ["label", "paths", "klass", "arg", "outcome", "tier", "differs",
                 "rec_a", "drive_a", "pre_a", "outcome_a", "ms_a", "after_a", "obs_a",
                 "rec_b", "drive_b", "pre_b", "outcome_b", "ms_b", "after_b", "obs_b",
                 "stack_outcome_a", "stack_after_a", "stack_obs_a",
                 "stack_outcome_b", "stack_after_b", "stack_obs_b",
                 "again_outcome", "again_after", "again_obs", "note"];

// `{phase: "record"|"drive", rows: [{label, passes}]}`, or null when there is no plan.
function readPlan() {
    var f = new File(REDRIVE_PLAN);
    if (!f.exists()) return null;
    try { new File(RD_DIR).mkdirs(); } catch (e) {}
    var rows = [], seen = {}, phase = null;
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(f), "UTF-8"));
    var line = br.readLine();
    while (line !== null) {
        var s = String(line);
        if (s.indexOf("#phase ") === 0) phase = s.substring(7).replace(/\s+$/, "");
        else if (s.length > 0 && s.charAt(0) !== "#") {
            var tab = s.indexOf("\t");
            var label = tab < 0 ? s : s.substring(0, tab);
            // A label twice in the plan would be measured twice and appear twice, which is #61's
            // failure in a new file. Refuse rather than de-duplicate: a duplicated label means the
            // query that produced the plan is wrong, and collapsing it silently hides that.
            if (seen[label] === true)
                throw new java.lang.RuntimeException("redrive.txt names " + label + " twice");
            seen[label] = true;
            rows.push({ label: label, passes: tab < 0 ? "record,drive" : s.substring(tab + 1) });
        }
        line = br.readLine();
    }
    br.close();
    if (phase !== "record" && phase !== "drive")
        throw new java.lang.RuntimeException("redrive.txt has no `#phase record` or `#phase drive`");
    return { phase: phase, rows: rows };
}

// The labels already in a table, so a halt costs one row rather than the launch.
function doneLabels(path) {
    var out = {}, n = 0;
    var f = new File(path);
    if (!f.exists()) return { done: out, count: 0 };
    var br = new BufferedReader(new InputStreamReader(new FileInputStream(f), "UTF-8"));
    var line = br.readLine();                      // header
    line = br.readLine();
    while (line !== null) {
        var s = String(line);
        if (s.length > 0) {
            var tab = s.indexOf("\t");
            out[tab < 0 ? s : s.substring(0, tab)] = true;
            n++;
        }
        line = br.readLine();
    }
    br.close();
    return { done: out, count: n };
}

var plan = readPlan();
// A LEFTOVER PLAN USED TO HIJACK THE LAUNCH SILENTLY, AND #185 SPENT ONE ON IT.
// `redrive.txt` sits at a fixed path outside the per-run directory, so #155's plan was still
// there three days later and the first two-launch smoke entered the re-drive branch, skipped all
// 92 rows as already driven, and halted -- having swept nothing, with nothing in the log that
// read as wrong. Before the specimen existed the two modes were indistinguishable; now they are
// not, so say so. Delete or rename the plan when its ticket closes.
if (plan !== null && SPECIMEN !== null)
    throw new java.lang.RuntimeException(
        "PYFIJI_CEF_SPECIMEN=" + SPECIMEN + " asks for a sweep and " + REDRIVE_PLAN +
        " asks for a re-drive; these are different instruments writing different tables. " +
        "Rename the plan, or drop the specimen.");
if (plan !== null) {
    say("re-drive mode, phase " + plan.phase + ": " + plan.rows.length +
        " row(s) planned; the reference walk will not run");
    env("mode", "re-drive (#155), phase " + plan.phase +
        " -- command-effects.tsv is not written in either phase");
    env("rows planned", plan.rows.length);

    var rdHalted = false, rdRan = 0, rdSkipped = 0;

    if (plan.phase === "record") {
        // ---------------------------------------------------------------- phase: record
        // No snapshots at all. The output is a string per row per specimen, and mixing the
        // measurement in would put `wins=Recorder` into an observable that has to be diffable
        // against a committed cell.
        var seen0 = doneLabels(RD_STRINGS);
        say("record resuming: " + seen0.count + " row(s) already recorded");
        var strw = new OutputStreamWriter(new FileOutputStream(RD_STRINGS, true), "UTF-8");
        if (seen0.count === 0) { strw.write(tsv(RD_STRINGS_HEADER) + "\n"); strw.flush(); }
        var macw = new OutputStreamWriter(new FileOutputStream(RD_MACROS, true), "UTF-8");
        if (seen0.count === 0) {
            macw.write(tsv(["label", "which", "n", "line"]) + "\n");
            macw.flush();
        }
        // One row per recorded macro *line*, not one joined cell: a bracketed option value can hold
        // any separator a join would use, and the offline re-derivation of `rec_*` has to see the
        // lines exactly as the Recorder wrote them. A pass that recorded nothing gets a single row
        // at `n=0` with an empty line, so "recorded nothing" and "the rows went missing" are
        // different readings rather than the same absence.
        for (var ri = 0; ri < plan.rows.length; ri++) {
            var rlabel = plan.rows[ri].label;
            if (seen0.done[rlabel] === true) { rdSkipped++; continue; }
            stepLabel = rlabel;
            var ra, rb;
            say("  " + (ri + 1) + "/" + plan.rows.length + " " + rlabel + ": record a");
            try { ra = recordPass(rlabel, "a"); } catch (e) { ra = recordFailed(e); }
            say("  " + (ri + 1) + "/" + plan.rows.length + " " + rlabel + ": record b");
            try { rb = recordPass(rlabel, "b"); } catch (e) { rb = recordFailed(e); }
            for (var w = 0; w < 2; w++) {
                var pass = w === 0 ? ra : rb, which = w === 0 ? "a" : "b";
                if (pass.shown.length === 0) macw.write(tsv([rlabel, which, 0, ""]) + "\n");
                else for (var li = 0; li < pass.shown.length; li++)
                    macw.write(tsv([rlabel, which, li + 1, pass.shown[li]]) + "\n");
            }
            macw.flush();

            var notes = [];
            if (ra.err !== null) notes.push("record a: " + ra.err);
            if (rb.err !== null) notes.push("record b: " + rb.err);
            if (ra.rec === null) notes.push("a recorded no run(...) line");
            if (rb.rec === null) notes.push("b recorded no run(...) line");
            // The one case where the committed `rec_*` is not what will be driven. Named per row
            // rather than argued once in a docstring, because a reader diffing the columns needs it.
            if (redactionMoved(ra)) notes.push("a: redaction changed the recorded parse");
            if (redactionMoved(rb)) notes.push("b: redaction changed the recorded parse");

            strw.write(tsv([rlabel,
                            ra.outcome, ra.ms, ra.rec === null ? NO_LINE : ra.rec,
                            ra.recShown === null ? "-" : ra.recShown,
                            rb.outcome, rb.ms, rb.rec === null ? NO_LINE : rb.rec,
                            rb.recShown === null ? "-" : rb.recShown,
                            differsOf(ra, rb, driveString(ra.rec), driveString(rb.rec)),
                            notes.join("; ")]) + "\n");
            strw.flush();
            rdRan++;
            say((ri + 1) + "/" + plan.rows.length + "  " + rlabel + "  recorded  a=" +
                (ra.rec === null ? "<no run line>" : "[" + ra.recShown + "]") + "  b=" +
                (rb.rec === null ? "<no run line>" : "[" + rb.recShown + "]"));
        }
        env("phase record: rows written this launch", rdRan);
        env("phase record: rows skipped (already recorded)", rdSkipped);
        env("next", "python tools/recorded_defaults.py --plan --phase drive, then relaunch: the " +
            "drive pass must be each row's FIRST invocation in its JVM, which is what the " +
            "reference's own pass a is");
        strw.close();
        macw.close();
    } else {
        // ---------------------------------------------------------------- phase: drive
        var strings = {};
        (function () {
            var f = new File(RD_STRINGS);
            if (!f.exists())
                throw new java.lang.RuntimeException(
                    "phase drive needs " + RD_STRINGS + "; run phase record first");
            var br = new BufferedReader(new InputStreamReader(new FileInputStream(f), "UTF-8"));
            var line = br.readLine();              // header
            line = br.readLine();
            while (line !== null) {
                var c = String(line).split("\t");
                if (c.length >= 10)
                    // ` ` is the on-disk spelling of `null`, because a *blank* recorded string
                    // is a different measurement from no recorded line at all and TSV cannot tell
                    // an empty field from an absent one. `tsv()` strips C0 controls on write, so
                    // this sentinel can only have come from the writer below.
                    strings[c[0]] = { rawA: c[3] === NO_LINE ? null : c[3], recA: c[4],
                                      rawB: c[7] === NO_LINE ? null : c[7], recB: c[8],
                                      differs: c[9], note: c[10] === undefined ? "" : c[10] };
                line = br.readLine();
            }
            br.close();
        })();
        say("phase drive: " + Object.keys(strings).length + " recorded row(s) read back");

        var seen1 = doneLabels(RD_TSV);
        say("drive resuming: " + seen1.count + " row(s) already driven");
        var rdw = new OutputStreamWriter(new FileOutputStream(RD_TSV, true), "UTF-8");
        if (seen1.count === 0) { rdw.write(tsv(RD_HEADER) + "\n"); rdw.flush(); }

        for (var pi = 0; pi < plan.rows.length; pi++) {
            var label = plan.rows[pi].label;
            var passes = plan.rows[pi].passes;
            if (seen1.done[label] === true) { rdSkipped++; continue; }
            stepLabel = label;
            var row = rowsByLabel[label];
            var got = strings[label];
            if (row === undefined || got === undefined) {
                // The plan named a label this menu bar does not back with an `ij.` class, or one the
                // record phase never reached. A row rather than a throw, because one stale label
                // must not cost the other 91 -- and `recorded_defaults.py --check` fails on this
                // outcome, so it cannot pass unread.
                rdw.write(tsv([label, "-", "-", "-",
                               row === undefined ? "NOT A ROW" : "NOT RECORDED", "", "",
                               "-", "-", "-", "NOT RUN", 0, "-", "-",
                               "-", "-", "-", "NOT RUN", 0, "-", "-",
                               "-", "-", "-", "-", "-", "-", "-", "-", "-",
                               row === undefined
                                 ? "the plan names a label Menus.getCommands() has no ij1 class for"
                                 : "phase record has no strings for this label"]) + "\n");
                rdw.flush();
                say("  " + label + (row === undefined ? "  NOT A ROW" : "  NOT RECORDED"));
                rdRan++;
                continue;
            }

            // **A line per pass, not a line per row.** A row here costs two or four passes, so a
            // row that never returns looks exactly like a row that is merely slow -- the hazard
            // this script's own header names -- and with only a per-row line the log cannot say
            // which pass stopped. `Animation Options...` is why: its click arguments carry `start`,
            // so each of its drive passes spends the full per-command timeout before `quiesce`
            // stops the animation, and the previous log shape could not tell that from a hang.
            var driveA = driveString(got.rawA), driveB = driveString(got.rawB);
            var da, db, sa, sb;
            say("  " + (pi + 1) + "/" + plan.rows.length + " " + label + ": drive a  " + path(driveA));
            try { da = measure(label, "a", driveA); } catch (e) { da = resetFailed(e); }
            say("  " + (pi + 1) + "/" + plan.rows.length + " " + label + ": drive b  " + path(driveB));
            try { db = measure(label, "b", driveB); } catch (e) { db = resetFailed(e); }

            var union = unionOf(da.changed, db.changed);
            var ea = afterSide(da, union), eb = afterSide(db, union);
            var tier = "";
            if (measured(da.outcome) && measured(db.outcome))
                tier = (ea === eb) ? "invariant" : "specimen-dependent";

            // The seven of `the-macro-fork.md` §6, and the *only* arm the Recorder cannot supply:
            // `IJ.setupDialog`'s two recording sites are below its `macroOptions!=null` return, and
            // its dialog has no default to accept. `stack ` is the Yes answer by ij1's own
            // construction (`IJ.java:1287`), so this pass is the cell the reference does not hold.
            sa = null; sb = null;
            if (passes.indexOf("stack") >= 0) {
                say("  " + (pi + 1) + "/" + plan.rows.length + " " + label + ": stack a/b");
                try { sa = measure(label, "a", OPTIONS + " stack"); } catch (e) { sa = resetFailed(e); }
                try { sb = measure(label, "b", OPTIONS + " stack"); } catch (e) { sb = resetFailed(e); }
            }
            var su = sa === null ? [] : unionOf(sa.changed, sb.changed);
            var sea = sa === null ? "-" : afterSide(sa, su);
            var seb = sb === null ? "-" : afterSide(sb, su);

            // **The control that isolates invocation order from the specimens**, for the four rows
            // whose committed cells look like a first-invocation/second-invocation pair. Everything
            // else here varies the specimen between passes, so a difference has two candidate
            // causes; this drives specimen **a** a second time with the same string, so the only
            // thing that has changed is that the row has run before. If `again_after` differs from
            // `after_a`, invocation order changes the observable and the reference's own a/b
            // asymmetry has its cause -- and if it does not, the asymmetry is the specimens after
            // all and this ticket's reading of it is wrong. Either answer is worth one pass.
            var ag = null;
            if (passes.indexOf("again") >= 0) {
                say("  " + (pi + 1) + "/" + plan.rows.length + " " + label + ": again a");
                try { ag = measure(label, "a", driveA); } catch (e) { ag = resetFailed(e); }
            }
            var agAfter = ag === null ? "-" : afterSide(ag, unionOf(da.changed, ag.changed));

            rdw.write(tsv([label, row.paths.join(" | "), row.klass, row.arg,
                           worst(da.outcome, db.outcome), tier, got.differs,
                           got.recA, driveShown(got.recA === "-" ? null : got.recA),
                           da.pre, da.outcome, da.ms, ea, da.obs,
                           got.recB, driveShown(got.recB === "-" ? null : got.recB),
                           db.pre, db.outcome, db.ms, eb, db.obs,
                           sa === null ? "-" : sa.outcome, sea, sa === null ? "-" : sa.obs,
                           sb === null ? "-" : sb.outcome, seb, sb === null ? "-" : sb.obs,
                           ag === null ? "-" : ag.outcome, agAfter, ag === null ? "-" : ag.obs,
                           got.note]) + "\n");
            rdw.flush();
            rdRan++;
            say((pi + 1) + "/" + plan.rows.length + "  " + label + "  differs=" + got.differs +
                "  " + da.outcome + "/" + db.outcome + (tier === "" ? "" : "  " + tier) +
                (ag === null ? "" : "  again " + (agAfter === ea ? "SAME" : "DIFFERS")));

            if (da.alive || db.alive || (sa !== null && sa.alive) || (sb !== null && sb.alive)
                    || (ag !== null && ag.alive)) {
                say("HALTING: " + label + " did not return");
                env("halted on", label);
                rdHalted = true;
                break;
            }
        }
        env("phase drive: rows written this launch", rdRan);
        env("phase drive: rows skipped (already driven)", rdSkipped);
        env("phase drive: rows in the table", (seen1.count + rdRan) + " of " + plan.rows.length);
        env("the drive string", "OPTIONS + the Recorder's own options, so exactly one variable " +
            "moves against the committed cell; `rec_*` is what ij1 recorded and `drive_*` is what " +
            "was run");
        env("each drive pass is its row's first invocation in this JVM", "which is what the " +
            "reference's own pass a is -- see this block's header for the control that forced it");
        rdw.close();
    }

    env("EDT drains that timed out", edtStalls);
    watchOn = false;
    try { closeEverything(); } catch (e) { say("final close failed: " + trace(e)); }
    // The two names are **literals**, not `"…env." + plan.phase + ".tsv"`. `tools/session_witness.py`
    // finds a table by scanning an instrument for the string it writes, so a composed filename is
    // invisible to that census -- and a committed table no instrument names is a table the witness
    // classification cannot reach. Spelling both costs one line and keeps the census total.
    var rdenv = new OutputStreamWriter(new FileOutputStream(plan.phase === "record"
        ? RD_DIR + "/recorded-defaults-env.record.tsv"
        : RD_DIR + "/recorded-defaults-env.drive.tsv"), "UTF-8");
    rdenv.write(tsv(["what", "value"]) + "\n");
    if (envRows.length > 0) rdenv.write(envRows.join("\n") + "\n");
    rdenv.close();
    logw.close();
    Runtime.getRuntime().halt(rdHalted ? 4 : 0);
}

if (SPECIMEN === null)
    throw new java.lang.RuntimeException(
        "the sweep needs PYFIJI_CEF_SPECIMEN=a or =b -- one specimen per launch is what makes " +
        "every pass its row's first invocation (#185). Take the launch through " +
        "`python tools/fiji_locks.py --launch tools/command_effects.js " +
        "--env PYFIJI_CEF_SPECIMEN=a`.");
// THE RECEIVER ECHOES WHAT IT RECEIVED, BECAUSE A DEFAULT THAT WORKS LOOKS EXACTLY LIKE A
// VALUE THAT ARRIVED. `PYFIJI_RUN_DIR` never reached this script for as long as it existed --
// `fiji_locks.launch` built the environment and passed no `env=` to `subprocess.run` -- and the
// reason nobody noticed is directly above: the fallback to `build/cef` is deliberate, dull and
// works. #61's second defence, the per-run directory that was supposed to make a lost lock
// harmless, was never armed. So the table now says which of the two it used.
env("PYFIJI_RUN_DIR as received",
    (RUN_DIR === null || String(RUN_DIR).length === 0)
        ? "ABSENT -- writing to the shared fallback " + OUT + ", which two runs can collide on"
        : String(RUN_DIR) + " -- output in " + OUT);
env("this launch's specimen", SPECIMEN + " (" + SPEC[SPECIMEN].w + "x" + SPEC[SPECIMEN].h +
    "x" + SPEC[SPECIMEN].n + " " + SPEC[SPECIMEN].bd + "-bit, sha256/8=" +
    SPEC[SPECIMEN].digest + ") -- the other specimen is a second launch, and the tier is the " +
    "join of the two: tools/command_effects_join.py");
// Where the other half goes, said in the table rather than only in this header, because the env
// table is what a reader of the reference opens. It is NOT what keeps the census honest: making
// `TSV` a per-specimen literal took `command-effects.tsv` out of this instrument's attribution
// and `session_witness` dropped the row silently, and the fix is that module's own `RENAMED`
// hook, where the derivation is recorded as one.
env("the joined table", "docs/wayfinder/command-effects.tsv, written by " +
    "tools/command_effects_join.py from this half and the other specimen's");
env("every pass in this table is its row's first invocation in this JVM",
    "which is the whole of #185: the reference this replaces drove a then b in one JVM, so " +
    "pass b was always a second invocation and nine tiers were readings of the invocation " +
    "count rather than of the specimens");
say("sweep: specimen " + SPECIMEN + ", one pass per row, writing " + TSV);

// ---------------------------------------------------------------- #176: arm the census
// After the sweep's own env rows and before the controls, so the `<no command>` control is the
// first thing the recorder sees: whatever the *precondition* writes is then a measured baseline
// rather than something to subtract by argument.
//
// NOT RESUMABLE, and that is stated rather than worked around. The census table is opened in
// truncate mode while `TSV` is opened in append, so a halted launch that resumes gets its
// remaining rows' writes and not the earlier ones. A partial census whose header says nothing
// about being partial is the failure this whole map keeps finding, so `--check` holds this table
// to covering every row of the reference and a resumed launch has to be re-run from clean.
var WRITES_HEADER = ["label", "paths", "klass", "arg", "outcome", "events", "inside_w",
                     "outside_w", "relative", "threads", "via", "destinations"];
if (WRITES) {
    env("PYFIJI_CEF_WRITES", "1 -- a javassist-compiled SecurityManager records every " +
        "checkWrite and checkDelete of the armed window, per row, bucketed by the roots " +
        "IJ.getDirectory names. This launch's command-effects table is therefore a THIRD run " +
        "of #185's design and is the transparency control: compare it against the committed " +
        "half with tools/cell_reproducibility.py, whose census says 18 of 424 rows do not " +
        "reproduce without any manager at all.");
    env("the manager, before installing", windowControl());
    try {
        env("the recorder", installWriteRecorder());
    } catch (e) {
        env("the recorder", "FAILED: " + trace(e));
        throw e;                        // a census that silently did not install is the one
    }                                   // thing worse than no census
    env("the manager, after installing", windowControl() +
        "  -- identical to the line above, or AWT has added a warning banner and every " +
        "geometry reference in this repo is measuring a different window");
    var rts = derivedRoots();
    var shown = [];
    for (var ri = 0; ri < rts.length; ri++)
        shown.push(rts[ri][0] + (rts[ri][2] ? "" : "*") + "=" + path(rts[ri][1]));
    env("the roots, derived from IJ.getDirectory's fourteen keys", shown.join(" ") +
        "  -- longest prefix first; a `*` marks a root whose leaf names are NOT spelled in the " +
        "table, because they are this person's rather than ij1's");
    var missing = [];
    for (var mk = 0; mk < DIR_KEYS.length; mk++) {
        var probe = null;
        try { probe = IJ.getDirectory(DIR_KEYS[mk]); } catch (e) { probe = null; }
        if (probe === null) missing.push(DIR_KEYS[mk]);
    }
    env("IJ.getDirectory keys that answered null", missing.length === 0 ? "none" :
        missing.join(",") + " (" + missing.length + " of " + DIR_KEYS.length + ") -- a write " +
        "into one of these is classified by the next root that contains it. The count is " +
        "computed rather than spelled: #176's first launch expected four and got one, and the " +
        "draft's `all four` reached a committed table before it was noticed.");
    writesw = new OutputStreamWriter(new FileOutputStream(WRITES_TSV), "UTF-8");
    writesw.write(tsv(WRITES_HEADER) + "\n");
    writesw.flush();
    samplesw = new OutputStreamWriter(new FileOutputStream(SAMPLES_TSV), "UTF-8");
    samplesw.write(tsv(["when", "files", "bytes", "listed", "cache"]) + "\n");
    samplesw.flush();
    samplesRow("before");
    say("write census armed: " + rts.length + " roots");
}

function writeCensusRow(label, row, outcome, wr) {
    if (!WRITES || writesw === null) return;
    var w = (wr === undefined || wr === null)
          ? { events: 0, inside: 0, outside: 0, rel: 0, threads: "-", via: "-", dest: "-" } : wr;
    writesw.write(tsv([label,
                       row === null ? "-" : row.paths.join(" | "),
                       row === null ? "-" : row.klass,
                       row === null ? "-" : row.arg,
                       outcome, w.events, w.inside, w.outside, w.rel,
                       w.threads, w.via, w.dest]) + "\n");
    writesw.flush();
    recRows++;
}

// Two controls, and each launch runs each of them ONCE -- so the joined row is still one
// control measured on two specimens, and its two halves now come from two JVMs. That makes it
// the cheapest check in the reference that the two launches agree about the precondition,
// which is a stronger claim than the same row made when both halves shared a JVM.
// measuring.md: sample a change with a control, or the reading says nothing — and read the
// thing you expect to move beside the thing you expect not to.
var CONTROLS = [
    ["<no command>", null,
     "the precondition and nothing else; anything here is drift in the reset"],
    ["<unrecognised command>", "<pyfiji-no-such-command>",
     "a label no command table has, driven through the whole harness; anything here " +
     "is the harness's own footprint"]
];
for (var c = 0; c < CONTROLS.length; c++) {
    var name = CONTROLS[c][0];
    if (done[name] === true) continue;
    if (only !== null && only[name] !== true) continue;
    stepLabel = name;
    var cm = measureControl(SPECIMEN, CONTROLS[c][1]);
    writeRow([name, "-", "-", "-", "CONTROL",
              cm.pre, cm.ms, cm.obs, cm.changed.join(","), afterAll(cm), CONTROLS[c][2]]);
    writeCensusRow(name, null, "CONTROL", cm.writes);
    say("control " + name + ": " + SPECIMEN + "=" + cm.obs);
}

var ran = 0, skipped = 0;
for (var r = 0; r < order.length; r++) {
    var label = order[r];
    var row = rowsByLabel[label];
    if (done[label] === true) { skipped++; continue; }
    if (only !== null && only[label] !== true) { skipped++; continue; }

    stepLabel = label;
    var why = excluded(row.klass, row.arg);
    if (why !== null) {
        // Both launches write this row identically, from `excluded()` alone and without
        // running anything, and the joiner asserts they agree. `NO_SNAPSHOT` rather than `-`
        // because that is what it is -- nothing ran, so there is no after-side -- and it gives
        // the joiner ONE marker for the two shapes that have none instead of two. The joined
        // `after_a`/`after_b` then come out `-` the way they always did, from `obs`.
        writeRow([label, row.paths.join(" | "), row.klass, row.arg, "NOT RUN",
                  "-", 0, "-", "", NO_SNAPSHOT, "excluded: " + why]);
        writeCensusRow(label, row, "NOT RUN", null);
        say((r + 1) + "/" + order.length + "  " + label + "  NOT RUN (" + why + ")");
        ran++;
        continue;
    }

    var ni = noInstrument(row.klass, row.arg);
    // Per row, not per run: `reset` can throw (a specimen that will not reopen because
    // the previous row left the file locked, say), and one such row must cost a cell
    // rather than the 400 rows after it.
    var m1;
    try {
        m1 = measure(label, SPECIMEN);
    } catch (e) {
        m1 = resetFailed(e);
    }

    var oc = ni && m1.outcome === "OK" ? "NO INSTRUMENT" : m1.outcome;

    writeRow([label, row.paths.join(" | "), row.klass, row.arg, oc,
              m1.pre, m1.ms, m1.obs, m1.changed.join(","), afterAll(m1),
              ni ? "effect outside the JVM: recorded, but the instrument cannot see all of it" : ""]);
    writeCensusRow(label, row, oc, m1.writes);
    // Keyed on class and argument rather than on the label, for `noInstrument`'s reason: the
    // labels are generic and a set matched by label is a set that silently grows. This is the
    // one row #176 exists for, so its cache is read straight after it rather than at the end,
    // where 380 more rows would sit between the write and the reading of it.
    if (WRITES && row.klass === "ij.plugin.URLOpener" && row.arg === "cache") samplesRow("after");
    ran++;
    say((r + 1) + "/" + order.length + "  " + label + "  " + oc + "  " + m1.ms + " ms");

    if (m1.alive) {
        // The command's thread is still running and owns state nothing can take back.
        // The row is on disk, so the next launch resumes past it.
        say("HALTING: " + label + " did not return within " + CMD_TIMEOUT_MS + " ms");
        env("halted on", label);
        halted = true;
        break;
    }
}

if (WRITES) {
    samplesRow("end");
    env("write census rows", recRows + " of " + (order.length + CONTROLS.length) +
        " (" + order.length + " labels plus " + CONTROLS.length + " controls)");
    env("write and delete events recorded", recEvents +
        " over the armed windows only -- the reset's own preference writes are outside them");
    env("checkWrite is the permission gate and not the write",
        "java.io.File.canWrite() goes through it, and so do createTempFile, setWritable and " +
        "setReadOnly -- so the `via` column carries the first stack frame outside the recorder. " +
        "A java.io.FileOutputStream, a java.io.RandomAccessFile opened `rw` or a sun.nio.fs.* " +
        "frame is bytes going to disk; a bare java.io.File frame is that class being asked a " +
        "question OR told to mkdir/delete/rename, and nothing here separates those two.");
    env("what the census cannot see", "a write by native code or by a child process, because " +
        "neither goes through java.io; a write whose destination this launch's roots do not " +
        "contain lands in <elsewhere> with a count and no name; and a row that writes only " +
        "SOMETIMES reads here as a row that does not, exactly as tools/cell_reproducibility.py " +
        "says about every other cell of this table.");
}
env("window-cascade statics reset per row",
    resetWindowCascade() ? "yes (ImageWindow xbase/count/xloc/yloc)" : "NO - reflection failed");
env("preference keys dropped from the dump",
    "keys under `" + PREFS_SKIP + "*`, which Fiji's Recent Commands CommandListener " +
    "writes on every command: " + Math.round(prefsSkipped / Math.max(1, 2 * (ran + 1))) +
    " per snapshot -- the divisor is 2 snapshots per row and no longer 2 passes times " +
    "2 snapshots, because this launch drives one specimen (#185)");
env("field reads collapsed by redaction", collapsed +
    " -- counted per read, not per row, and dominated by preference values: `path()` runs " +
    "over every one of ~200 keys in every snapshot. A `<home>` subpath or a path still " +
    "absolute after the roots were named loses its tail, because the private names hold " +
    "`(`, `)`, `[` and spaces and so no punctuation terminator is safe.");
// The env table is rewritten by whichever launch finishes, and a sweep this size takes
// several. So the cumulative figure is stated outright rather than left to be added up
// from the two per-launch ones.
env("settle: what waiting for quiet cost this launch",
    settleMs + " ms over " + settleSamples + " samples, " +
    Math.round(settleMs / Math.max(1, ran + doneCount)) + " ms per row on average, worst " +
    settleMaxMs + " ms, " + settleDeadlines + " row(s) hit the " + SETTLE_DEADLINE_MS +
    " ms ceiling. The rule is `stable for " + SETTLE_STABLE + " samples at " +
    SETTLE_INTERVAL_MS + " ms` on three counts -- non-image windows, showing dialogs, sightings " +
    "-- and it replaced a flat 60 ms sleep, which was short by a factor of five for a row whose " +
    "work runs on a thread it started (#177).");
env("OS clipboard reads that lost a race",
    sysclipRetries + " retried, " + sysclipGaveUp + " gave up after " + SYSCLIP_TRIES +
    " tries " + SYSCLIP_RETRY_MS + " ms apart. A read throws IllegalStateException only when a " +
    "FOREIGN process has the native clipboard open, so a non-zero count here is the desktop " +
    "and not the walk -- and before the retry existed, one such read became a committed cell " +
    "(#178). A read of a clipboard this JVM already owns never opens the native one, so it " +
    "cannot contribute.");
env("EDT drains that timed out", edtStalls +
    " (each cost 3 s rather than the run; an unbounded invokeAndWait in the reset is " +
    "outside the per-command timeout and stalled a launch after one row)");
env("window closes that stalled in the reset", closeStalls +
    " of " + (ran + doneCount) + " rows, each costing " + CLOSE_MS + " ms and leaving one " +
    "window dropped from WindowManager rather than closed through ij1, so the row after it " +
    "starts from a dirtier precondition. Two launches were lost to this before it was bounded; " +
    "it is intermittent, and every instance so far is a `PlugInDialog`. See closeBounded. " +
    (closeStallList.length === 0
        ? "None this launch."
        : "This launch: " + closeStallList.join(" ; ") +
          " -- compare against the other specimen's list, because a stall in a different place " +
          "is asymmetric contamination and that is what two launches were meant to remove."));
env("rows in this specimen's half of the reference", (doneCount + ran) + " of " +
    (order.length + 2) + " (" + order.length + " labels plus 2 controls), all on specimen " +
    SPECIMEN + " -- the other half is the other launch, and `command_effects_join.py --check` " +
    "is what asserts the two halves cover the same labels");
env("rows recorded this launch", ran);
env("rows skipped (already done or not in only.txt)", skipped);
env("rows already recorded before this launch", doneCount);
env("excluded rows", "4 of " + order.length + ": Quit (ends the JVM); " +
    "Update ImageJ... (rewrites IJ_Prefs.txt, overwrites ij-1.54p.jar, System.exit(0)); " +
    "Print... (macroRunning bypasses the print dialog, so this door prints without the " +
    "confirmation a click gets, and its native save dialog is not a java.awt.Window); " +
    "Reset...  (arms Prefs.resetPreferences, which any exit other than halt(0) turns " +
    "into deleting ~/.imagej/IJ_Prefs.txt -- and its observable is empty)");

} catch (e) {
    say("FAILED: " + trace(e));
    env("FAILED", trace(e));
}

// `reset` can throw — a specimen that will not reopen because the previous row left the
// file locked, say — and one such pass must cost a cell, not the 400 rows after it.
function resetFailed(e) {
    return { pre: "-", outcome: "THREW", ms: 0, obs: "reset=" + path(excMsg(e)),
             changed: [], extras: {}, pdelta: "", alive: false };
}

// #155's counterpart to `resetFailed`, for the recording pass -- which takes no snapshots, so
// it has a different shape and cannot borrow that one's fields.
function recordFailed(e) {
    return { pre: "-", outcome: "THREW", ms: 0, lines: [], shown: [],
             rec: null, recShown: null, err: path(excMsg(e)) };
}

// Whether `path()` changed what the recorded macro parses as. `recordPass` extracts twice on
// purpose: the raw parse is what gets driven and the redacted parse is what gets committed, and
// they agree unless a recorded line held a path outside every named root, in which case the
// redaction collapsed the line to its end and the closing `");` went with it.
function redactionMoved(pass) {
    if (pass.rec === null && pass.recShown === null) return false;
    if (pass.rec === null || pass.recShown === null) return true;
    return path(pass.rec) !== pass.recShown;
}

function worst(x, y) {
    var RANK = { "TIMED OUT": 5, "NOT RUN": 4, "THREW": 3, "NO INSTRUMENT": 2, "OK": 1 };
    return (RANK[x] || 0) >= (RANK[y] || 0) ? x : y;
}
function measured(o) { return o === "OK" || o === "THREW" || o === "NO INSTRUMENT"; }

// `label === null` is the first control: the precondition and nothing else. A non-null
// label is the second: it goes through `measure`'s own path, so what it records is the
// harness rather than a special case of it.
function measureControl(which, label) {
    if (label !== null) {
        var m = measure(label, which);
        m.outcome = "CONTROL";
        return m;
    }
    var pre = reset(which);
    dialogs.clear();
    var before = snapshot();
    armWrites();
    settle();
    var wr = drainWrites();
    var extras = {};
    var dlg = dialogsSeen();
    if (dlg.length > 0) extras["dlg"] = dlg;
    var m = compare(before, snapshot(), extras);
    m.pre = pre;
    m.outcome = "CONTROL";
    m.ms = 0;
    m.alive = false;
    m.writes = wr;
    return m;
}

// ---------------------------------------------------------------- out
watchOn = false;
try {
    closeEverything();
} catch (e) { say("final close failed: " + trace(e)); }

// Two LITERAL names, not `"command-effects-env." + SPECIMEN + ".tsv"`. `tools/session_witness.py`
// finds a table by scanning an instrument for the string it writes, so a composed filename is
// invisible to that census -- and a committed table no instrument names is a table the witness
// classification cannot reach. The re-drive block below spells both of its names for the same
// reason. The committed `command-effects-env.tsv` is the *merge* of these two, written by
// `tools/command_effects_join.py`, which is also what keeps `command_survey`'s tier pane reading
// one env table rather than two.
//
// Nothing is written when the specimen is unset, because the alternative is a failed launch
// overwriting a good launch's env table with a table of its own failure.
if (SPECIMEN !== null) {
    var envw = new OutputStreamWriter(new FileOutputStream(SPECIMEN === "b"
        ? OUT + "/command-effects-env.b.tsv"
        : OUT + "/command-effects-env.a.tsv"), "UTF-8");
    envw.write(tsv(["what", "value"]) + "\n");
    if (envRows.length > 0) envw.write(envRows.join("\n") + "\n");
    envw.close();
    say("wrote command-effects-env." + SPECIMEN + ".tsv");
} else {
    say("no specimen: no env table written");
}

tsvw.close();
if (writesw !== null) { try { writesw.close(); } catch (e) {} }
if (samplesw !== null) { try { samplesw.close(); } catch (e) {} }
// Removed before the halt rather than left to the process exit, so that anything the shutdown
// path does -- a Fiji shutdown hook, a jar the updater holds open -- runs the way it does on
// every other launch. `halt(0)` would be permitted either way; that is not the reason.
if (REC !== null) { try { System.setSecurityManager(null); } catch (e) {} }
logw.close();
Runtime.getRuntime().halt(halted ? 4 : 0);
