# Measuring Fiji on this machine

How to get a trustworthy answer about what the team's Fiji looks like, and what
will fool you on the way. Read this before any measuring or capture work.

**There IS a Fiji install, and it runs.** `C:\Utility\Fiji.app` — **Fiji 2.14.0
wrapping `ij-1.54p.jar`**, with a bundled Zulu JDK 8.0.322 at
`java/win64/…/jre/bin/java.exe`. Two early sessions recorded "no Fiji install",
and every *"cannot be verified without a running Fiji"* caveat in the documents
rested on that. **Prefer measuring to reading** — and where a document disagrees
with a running Fiji, Fiji wins: correct the document in place.

## Seven techniques, cheapest one that answers the actual question

### 1. Run the real thing

```
.venv/Scripts/python.exe tools/fiji_locks.py --launch tools/<script>.js
```

runs a Nashorn script inside Fiji, holding the **`fiji-session` lock** and handing the script a
per-run output directory in `PYFIJI_RUN_DIR`. Use it rather than the launcher directly; see
*Two locks* below for why, and `--dry-run` on the launcher still prints the java command.
Property names must be **dotless** — the launcher mangles `-Da.b=1`.

**`IJ.run(cmd, options)` IS NOT WHAT A CLICK DOES, and the difference is one flag that 175 sites
read** ([#175](https://github.com/aseeber/PyFiji/issues/175)). `IJ.run` sets
`IJ.macroRunning = true` around the `Executer` and clears it after (`IJ.java:324-327`), so
`IJ.isMacro()` is **true** for the whole of every row any instrument here drives. A menu click
goes `ImageJ.actionPerformed` — `new Executer(cmd).start()` — `Executer.run()`
(`:54-84`), which never touches the flag, so on that path `IJ.isMacro()` is **false**.

Measured, on one row, four launches out of four: `Help ▸ Refresh Menus` parks the startup
macro set's `AutoRun` program in `MacroInstaller.autoRunPgm` when driven through `Executer` and
does not when driven through `IJ.run`, because `MacroInstaller.java:112` reads exactly that flag.
Same label, same options, two states.

`IJ.isMacro()`/`macroRunning()` are read at **175 sites over 71 files** of the pinned tree
outside `IJ.java`, and **132 of the 424 rows** of `command-effects.tsv` are backed by one of those
files — an upper bound, since a mention is not a gate. They are not obscure sites:
`NonBlockingGenericDialog:24,26`, `GUI:161`, `ImageWindow` in six places, `ImagePlus` in nine, so
this reaches dialogs, windows and positions. **Driving the second arm is one line** —
`new Executer(label).run()` on a bounded thread — so a row whose class reads the flag can
have both arms in one launch rather than a caveat.

> **CORRECTION (#160), and it corrects #149's correction as well as the line #149 corrected.**
> This section used to record
> `ImageJ-win64.exe -Dfoo=bar -- --allow-multiple --run <script.js>`  <!-- QUOTED-LAUNCH-LINE -->
> and #149 replaced it, on the reading that the `--` sent both flags to `net.imagej.Main` and the
> script therefore never ran. **Measured, that reading is wrong: the separator changes nothing.**
> `tools/launch_forms.py --parse` asks the launcher itself, through its own `--dry-run`, and the
> five forms that name a script — with the separator, without it, before or after the flag — all
> produce the **same** java command line, `net.imagej.Main --run <script>`. `--live` then launched
> the old form and the new one at the same probe: both ran it, both produced a 17-cell reading, and
> neither printed the warning. The old line worked. Use the launcher above anyway — it takes the
> lock and hands over `PYFIJI_RUN_DIR`, which a raw launch does not.
>
> **Two things the launcher does are worth knowing, and both are why #149's four launches failed.**
> `--allow-multiple` never reaches the JVM in *any* form — the launcher's help says it means *do
> not reuse existing ImageJ instance*, and the java command line has no trace of it. So
> `net.imagej.legacy.SingleInstanceArgument` runs regardless, and it is a `ConsoleArgument` whose
> `supports()` call **sends the arguments away over RMI** before deciding: with a reachable
> instance at the other end, this JVM starts an interactive Fiji that runs nothing while the other
> one gets the work. The address comes from `%TEMP%\ImageJ-<user>-<n>.stub`, which every
> `Runtime.halt(0)` leaves behind. A stub whose owner is *dead* is harmless — both #160 launches
> were taken with one present, both printed
> `[ERROR] Could not connect to existing ImageJ instance` and ran anyway — so **that sentence is
> not a launch that failed.** `fiji_locks.py --check` reports stubs and never deletes one: a stub
> holds a host and a port, not a pid.

Stock ij1 for comparison:
`java -cp jars/ij-1.54p.jar -Dplugins.dir=<empty tree> -Duser.home=<throwaway> ij.ImageJ -macro <m.ijm>`,
where the macro does `eval("script", File.openAsString(...))`. Same JVM, same
jar — so a difference is Fiji's doing and nothing else's.

- **Back up `~/.imagej/IJ_Prefs.txt` first, and exit with
  `Runtime.getRuntime().halt(0)`**, which bypasses ij1's `quit()` so prefs are
  never rewritten. Seventeen launches left it byte-identical.
- **`Java.type("ij.IJ")`, not `importClass(ij.IJ)`.** Fiji's Nashorn runs without
  the `mozilla_compat` shim, so `importClass` dies with `"ij" is not defined` —
  and it dies *after* the launcher has spent a minute starting up, which reads as
  a hang. `tools/undo_reference.js`, `tools/prefs_reference.js`,
  `tools/tiff_reference.js`, `tools/searchbar.js`, `tools/taskmonitor.js` and
  `tools/startup_line.js` all use `Java.type`.
- **Make Fiji *write* the specimen, not only read one.** The strongest reference for
  "what does an ij1 file contain" is a file ij1 has just saved: build the image in
  ij1's own classes, `FileSaver.saveAsTiff` it, reopen it and record what came back.
  `tools/tiff_reference.js` does that five times, which is how the ImageJ TIFF
  header stopped being a spec reading and became a diffable asset — and how a field
  the writer *omits* shows up as an absence rather than as a guess.
- **Write output to a hardcoded path, not `-Doutput=…`.** The launcher swallowed a
  `-D` whose value was an absolute Windows path; the script then ran to a null
  filename and blocked until the timeout. Dotless property names are necessary but
  not sufficient.
- **`new FileWriter(path)` writes the *platform* charset, not UTF-8.** On this box
  that is windows-1252, so a reference carrying one non-ASCII character is committed
  in an encoding nothing else in the repo uses and a Python `encoding="utf-8"` read
  of it raises `UnicodeDecodeError`. It stayed hidden for four tickets because every
  earlier dump was pure ASCII; Fiji's Quick Search pane, which separates menu levels
  with `›` (U+203A), is what found it. Use
  `new OutputStreamWriter(new FileOutputStream(p), "UTF-8")`.
- **A `FileWriter` only flushes on `close()`, so a throw loses the whole run.** One
  bad accessor left a five-minute launch having written **0 bytes** — the worst
  outcome available, since it is indistinguishable from a launch that never started.
  Flush after every row and guard each read, so a partial dump survives and names
  what failed.
- **Nashorn prints a Java `double` as a *JavaScript* number**, so a `1.0` written
  into a TSV comes out as `1` and a `0.5` as `0.5`. Anything parsing a reference
  back has to reproduce JS's formatting rather than Java's `Double.toString`, or
  every integral value mismatches for a formatting reason while nothing is wrong —
  the sort of failure that gets a real assertion deleted.
  `tests/test_readers.py`'s `_js` is the two-line version.
- **Sample a change with a control, or the reading says nothing.** *"Does Fiji's task
  monitor move while a command runs"* was first answered by sampling a widget at 0 —
  which is also what it reads when nothing is running, and the filter being sampled
  had already finished in 1.5 s. The answer only became evidence when ij1's own
  progress bar was sampled in the same loop and seen to climb 0→1. Make the work long
  enough to sample (a 120-slice stack, not one plane), and read the thing you expect
  to move beside the thing you expect not to.
- **A private *method* can be called, not just reconstructed.** `ImageJ.version()`
  builds the startup status line and is private; reconstructing it from the values it
  reads was wrong twice — once on which count (`getPluginCount`, not the command
  table) and once on a `(Fiji Is Just) ` prefix Fiji patches in and no readable field
  carries. `getDeclaredMethod(...).setAccessible(true).invoke(instance)` is three
  lines and ends the guessing.
- **Nashorn prints a Java `double` as a *JavaScript* number**, so a `1.0` written
  into a TSV comes out as `1` and a `0.5` as `0.5`. Anything parsing a reference
  back has to reproduce JS's formatting rather than Java's `Double.toString`, or
  every integral value mismatches for a formatting reason while nothing is wrong —
  the sort of failure that gets a real assertion deleted.
  `tests/test_readers.py`'s `_js` is the two-line version.
- **A private field lands where its class puts it, not where you reach for it.**
  `TiffDecoder.dInfo` is private (`:73`) and the debug dump is copied onto
  `info[0].debugInfo` (`:841`), so `fi.debugInfo` is the readable end of it.
- **A getter that reads a static may still be an instance method.**
  `Menus.getPluginCount()` and `getMacroCount()` sit over `private static int
  nPlugins, nMacros` (`Menus.java:65,1223,1227`), so `Menus.getPluginCount()` throws
  `TypeError: not a function` from Nashorn and the *fields* are the readable end.
  `fiji-vs-imagej1.md` recorded the macro count as unobtainable on exactly this
  stumble.
- **Reflection reaches ij1's package-private statics.** `Prefs.ijPrefs` and
  `Prefs.props` are the two `Properties` objects the whole preferences
  architecture rests on, and `getDeclaredField(...).setAccessible(true)` from
  Nashorn is how their sizes were measured. Dumping every public static field of a
  class by reflection is also how "which of these 46 bits does ij1 actually read"
  became a measurement instead of a source read.
- **A command can write a preference, and then `halt(0)` stops being hygiene.**
  `Z Project…` calls `Prefs.set("zproject.method", method)` on every run
  (`ZProjector.java:172`), so a sweep of its six methods walks the in-memory value
  0→5. The team's committed `.zproject.method=1` survived byte-for-byte only
  because the script exited through `halt(0)`, which bypasses `quit()` and so
  `Prefs.savePreferences()`. Before driving a command through `IJ.run`, check
  whether it sets a pref; where it does, the backup-and-compare is the assertion
  and not a precaution. Watch for a run that happens to *end* on the right value —
  the six-method sweep does, which makes the hazard look smaller than it is.
- **Identify a new window by diffing the open-image IDs, not by its expected
  title.** `makeTitle` ends in `WindowManager.makeUniqueName`, so a second
  projection by the same method is `AVG_<name>-1`; a lookup by the plain name
  found the *first* run's window and recorded its digest under the second case's
  key. A wrong reference that looked right, and the kind that survives review
  because every field is populated. Snapshot `getIDList()` before, take the new ID
  after, then compare the title as the measurement it is.
- **Four Nashorn edges, one launch each.** A Java array has no JS `clone()` — use
  `java.util.Arrays.copyOf`. `String.prototype.endsWith` is ES6 and Nashorn is
  ES5.1, so use a regex. **`Math.trunc` is ES6 too**, which cost a whole launch: it
  threw in three places, took steps 3 and 4 of `dialog_position_reference.js` with
  it, and left the sweep rows populated with `THREW` and their coordinates dropped —
  a file that looks full and says nothing. Java's `/` on int rounds toward zero, so
  the replacement is `q < 0 ? Math.ceil(q) : Math.floor(q)`, not `Math.floor`. And a
  JS array is not a `String[]`: `Java.to(arr, "java.lang.String[]")` is what ij1's
  helpers accept.
- **Nashorn picks a Java overload by the argument's *value*, so name the signature
  when the class has two.** `ij.gui.Overlay` has `translate(int,int)` and
  `translate(double,double)`; `ov.translate(15, 15)` silently resolves to the **int**
  one and `ov.translate(3e9, 0)` resolves to neither and throws
  `NoSuchMethodException`. [#447](https://github.com/aseeber/PyFiji/issues/447) found
  it the only way it can be found: five cases measured the wrong overload without
  complaint and the sixth failed loudly, and `--measure` refuses on any `rows.threw`.
  The fix is the bracket form, `ov["translate(double,double)"](dx, dy)` — and the
  reason to reach for it *before* the first run is that the silent five are a table
  about a method the subject does not call. **The same family as
  [#94](https://github.com/aseeber/PyFiji/issues/94)'s `ip.setRoi(null)` note further
  down this file, and one step less obvious**: there the ambiguity *throws*, which a
  `try` catches and a cell records; here it *picks*, and nothing anywhere says which.
  The rule that covers both: when the class has two overloads of the name, name the
  signature, and name it even when today's argument happens to resolve.
- **`"" + aJavaDouble` is not `Double.toString(aJavaDouble)`.** A reflected
  `private static double xOffset` of `15.0` comes back boxed, and `"" + it` converts
  through a *JavaScript* number, which prints `15`. Three env cells of #447's first
  reference said `15` where ij1 says `15.0`, which the Python side happened to parse
  numerically and a direct string assertion caught. `java.util.Objects.toString`
  dispatches to Java's own and is the one-line fix. This is the general form of the
  `double`-printing entry two bullets up, arrived at from reflection rather than
  from arithmetic.
- **Exact float32 in a language that only has float64:** write the value into a
  `Java.to([0], "float[]")` and read it back. That is how `ZProjector`'s float32
  accumulate-and-divide was reproduced rather than approximated, which matters
  wherever ij1 stores intermediates in a `float[]`.
- **Choose probe coordinates by scanning to the end, not by taking the first
  matches.** The first version of the projection probes kept the first four pixels
  that qualified and got four adjacent background pixels all reading 254–256 — a
  probe set that cannot distinguish anything. Track the extremes over the whole
  strided scan instead: the widest ray, the brightest, and the closest approach to
  the rounding boundary you are trying to pin.
- **A modal dialog can be measured from inside its own JVM.** `IJ.doCommand` runs
  the command on its own thread, so the script's thread stays free: poll
  `java.awt.Window.getWindows()` for the new `GenericDialog`, measure it, capture
  it, then cancel it by dispatching an `ActionEvent` to the dialog's own Cancel
  button — which runs ij1's `actionPerformed`, so the command exits the way a
  cancel exits. `dispose()` alone leaves the command believing it was OK'd. This
  is what let both of milestone 2's dialogs be measured *as shown* rather than
  rebuilt: `ZProjector.buildControlDialog` is `protected` and returns the dialog
  unshown, but `FolderOpener.showDialog()` builds and shows in one
  package-private method, and transcribing its eleven `add*` calls into the script
  would have measured the script. The prize is
  `((GridBagLayout)dlg.getLayout()).getConstraints(comp)` per component —
  `getConstraints` returns a clone, so reading it cannot disturb the dialog.
- **Between opening a modal dialog and cancelling it, do nothing that can throw.**
  The same `Math.trunc` fault landed *between* measuring each dialog and dispatching
  its Cancel event, so five modal dialogs were left open with nothing left to close
  them and only `halt(0)` ended the launch. Order the body measure → cancel → compute,
  and keep every derived column after the cancel. The window is the resource; treat
  the cancel as the `close()` it is.
- **A static positioning method can be swept with a window nobody shows.**
  `GUI.center(Window, Component)` reads `getSize()` and calls `setLocation()`, so one
  unshown `java.awt.Frame`, resized in a loop, measures the real method over forty
  sizes — including the arms no command can reach: both `Math.max(0, …)` clamps
  (a window bigger than the screen) and the `width == 0` early return. Park the
  subject at a **sentinel** location first, or an early return is indistinguishable
  from a legitimate clamp to the screen origin. And check the size the toolkit *kept*
  rather than the one you asked for, or a clamp inside `setSize` gets recorded as a
  property of the rule.
- **A reference row that depends on ambient state needs that state as a column, per
  row.** `GUI.center` reads the ImageJ frame's *screen*, and #36's two dialog rows
  recorded neither the frame's position nor its monitor — so they could not be
  re-derived from anything on disk. Making `ij_frame` a column of every row (not a
  header, not a note) is what let a later step move the frame deliberately without
  the rows above it silently changing meaning. Restore the state afterwards in its
  own `try`, so a throw in the sweep cannot leave the next session's reference
  describing a different desktop.
- **The Log is a column of the reference, not a diagnostic.** `FolderOpener` records a
  file it skipped for being the wrong size with `IJ.log` and nothing else — the returned
  stack simply has one slice fewer. So two imports can agree on slice count, dimensions,
  bit depth, display range, title and every label and differ **only** in whether a line
  was logged, which is exactly the difference between reproducing a rule and reproducing
  its outcome. Clear the Log window before each case (`IJ.log("\\Clear")`) and record
  `IJ.getLog()` after, with the newlines flattened so one case stays one TSV row.
  Generalise it: before writing a reference, ask what the subject reports *only* in
  passing, and give that its own column.
- **Vary a parameter the dialog cannot reach by using the plugin's static entry point —
  and record which door you used.** `FolderOpener.open(path, options)` skips `showDialog`
  outright, which is the only practical way to sweep ten `start`/`step`/`count`
  combinations in one launch; driving the click path would mean ten dialogs. The cost is
  that `setOptions` reads *its own* keys with *its own* defaults, so the two doors are not
  interchangeable: it takes `bitdepth=` where the dialog takes a `Type:` choice, and it
  leaves `sortFileNames` at the field initialiser where a macro-mode checkbox would read
  **false** unless its key is present. Sweep through the static door, keep the click path
  as the control (which is what an earlier ticket had already measured), and name the one
  row that cannot be replayed rather than dropping it — a row that vanishes is how a
  divergence becomes invisible.
- **A bare substring test in an options parser will fire on your filter.**
  `setOptions` computes `openAsVirtualStack = options.contains("virtual") ||
  options.contains("use")` over the *whole* string, so an options string whose filter
  happens to contain the letters `use` silently imports a virtual stack. Check every
  options string against the flags the parser sniffs for before sending it, and have the
  script skip and *say* rather than send a case it cannot trust.
- **Validate a capture against a widget it contains, not a signature colour.** The
  stack window's band is a native Win32 scrollbar, so only a screen capture has
  its pixels — but its left 12×17 is the play-pause icon, which Java2D paints into
  a `BufferedImage` on demand. Byte-identical means nothing occluded the window
  *and* the widget reference is what reaches the screen: two kinds of reference
  pixel, each the other's witness, and the comparison re-runs later off the
  committed files.
- **A component's preferred size is not the box the layout gives it.**
  `ScrollbarWithLabel.Icon` returns 12×14 and fills exactly that, but
  `BorderLayout.WEST` stretches the Canvas to 12×17 and the peer clears the whole
  box to the *background* first. So paint at `getBounds()` with
  `getBackground()` as the pre-fill, not at `getPreferredSize()` with a probe
  colour, or the asset is missing the rows the screen has. Pre-filling with
  magenta and counting what survives is still the right way to prove `paint`
  covered what it claims to.
- **`IJ_Props.txt` is in `Prefs.props`, not `Menus.menus`.** `Menus.menus` maps
  menu *paths* to the `java.awt.Menu` objects `getMenu` has built
  (`Menus.java:104`) — 378 property entries against 90 built menus, and a
  `getProperty("stacks01")` on the wrong one returns null for every row while
  looking like an empty column rather than a bug.
- **A window's position is preference-mediated, so resetting the class's statics is
  not enough.** `ImageWindow` cascades from `private static xbase/ybase/xloc/yloc/count`
  (`:41-45`), and clearing all four by reflection still left the same command placing
  its output 24,16 px further along on every pass. The origin is not a static:
  `setLocationAndSize` reads `Prefs.getLocation("image.loc")` (`:164`) and
  `ImageWindow.close()` **writes it back** (`:458`), so the last window to close becomes
  the next one's origin, through the preferences file. A four-pass probe showed `xbase`
  tracking it exactly — 1552 → 1576 → 1600 → 1624. Pin the *preference*, and derive the
  value you pin from ij1 rather than picking one: remove the key, open one window so
  `setLocationAndSize` takes its `loc==null` branch, and freeze whatever it computes.
  `Prefs.getLocation` rejects a point on a screen the ImageJ window is not on
  (`Prefs.java:658-667`), and this desktop has two.
- **Dismiss modal dialogs from a daemon that runs for the whole launch, not just
  around the command.** Macro options are necessary and not sufficient:
  `GenericDialog.show` does `dispose()` under them (`:1509-1512`), but
  `OpenDialog(title, dir, name)` checks only a *title*-keyed option with **no `path=`
  fallback** (`:64-77`), `DirectoryChooser` the same, and `YesNoCancelDialog` has no
  macro escape at all — `Analyzer`, `TextWindow`, `RoiManager`, `ThresholdAdjuster`,
  `Histogram` and `NextImageOpener` each reach one. The daemon matters because the
  *setup* can prompt too: closing a Results window that holds rows asks
  "Save N measurements?" (`TextWindow.java:353`), and that guard tests
  `IJ.macroRunning()`, which is false outside `IJ.run`. Prefer Cancel, then No, then OK,
  because a cancel does the least. **Trim the label before you compare it, and read it off
  a `java.awt.Button` or a `javax.swing.JButton` rather than off any component that has a
  `getText`.** ij1's OK button is `"  OK  "` — four spaces, measured, in
  `docs/wayfinder/stackwin-widgets.tsv` — so `getLabel().toLowerCase() === "ok"` never
  matches it, and a box whose only answer is OK then falls to the no-button branch and is
  *disposed* instead of clicked. #210 found three of the five sweeps in this tree spelling
  that comparison three different ways, and one of them reaching the hazard below eight
  times in its committed tables because of it. A native `java.awt.FileDialog` has no reachable
  button — `setVisible(false)` then `dispose()`, which every ij1 caller reads as a
  cancel. **Record the dialog before you dismiss it, always, and not only because the cell
  wants it**: a sweep that records first leaves its fingerprint in the very cell it parks on,
  which is the difference between a committed table you can clear offline and one that needs
  the desktop back to say anything at all. Recording each dialog turns a hang into a measurement:
  `dlg=MessageDialog["About Plugins" Submenu]` is an effect, and it is what the row does.
  **And post that hide to the EDT, never run it on the sweep thread** — see the hazard
  below, which is the same example arriving as a defect: the row above is one of the 84
  that recorded nothing because the daemon had stopped. `Window.dispose()` off the EDT is
  an `EventQueue.invokeAndWait`, so a sweep that calls it can park itself in the very
  queue it exists to unblock, and a daemon that runs for the whole launch is an invisible
  precondition of every row after the one that killed it.
- **`Executer.run` swallows every Throwable into a TextWindow titled "Exception"**
  (`:74-118`), so a plugin that throws does not throw on *your* thread — the window is
  the finding, and `getTextPanel().getText()` is the readable end of it. Two corollaries.
  A command that merely *refuses* also arrives as a throw, because `IJ.error` calls
  `Macro.abort()` and `IJ.run`'s `testAbort()` turns that into
  `RuntimeException("Macro canceled")` (`IJ.java:329`); the message itself is in the Log,
  via `IJ.redirectErrorMessages(true)`. And **never write a Nashorn stack trace into a
  committed column** — it names your script's absolute path, which is a redaction leak
  that arrives looking like a diagnostic. The exception's own `toString` is enough.
- **Check an options string against every token ij1 sniffs for, not just the one that
  bit you.** The `contains("use")` hazard below is one of **123** distinct substrings
  that `options.contains(...)`/`indexOf(...)` tests for across the tree, and they include
  `"z"`, `"1"`, `"no"`, `"row"`, `"open"` and `"save"` — so most paths trip something.
  Grep them out of the source and test your candidate against all of them; that is what
  made `path=F:/PyFiji/build/cef/w/o.tif` (which trips none) a choice rather than a hope.
- **A checkbox token at the END of an options string never matches, and a numeric or text
  field's does.** `GenericDialog.getNextBoolean` asks `isMatch(macroOptions, key + " ")`
  (`:1340-1354`, the call at `:1350`) and `isMatch` searches for `" key "` with the spaces on
  both sides (`:1356-1381`), while `Macro.getValue` appends a trailing space itself before
  looking for `key=` (`Macro.java:115-118`). `IJ.run` passes the string verbatim
  (`IJ.java:315`), so `"... rotate"` sets nothing and `"... rotate "` sets the box. It is why
  ij1's own Recorder emits a trailing space, and it costs a launch to find because the row still
  answers `OK` — it just takes the arm you were trying to leave. **End every options string
  with a space**, and assert it rather than remembering it: `tests/test_options_census.py` checks
  all six of that instrument's.
- **A macro key is the label's first word, lowercased, truncated at a colon**
  (`Macro.trimKey`, `:159-168`), and an underscore in ij1's own label is load-bearing. `Page
  Setup`'s two checkboxes are `Print title` and `Print_actual size`, which give `print` and
  `print_actual`; without the underscore they would share a key and one token would tick both.
  `addCheckbox` replaces the underscore for the *display* and saves the original for the macro
  (`:542-570`), so read the label from the source and not from the dialog.
- **`Prefs.savePreferences()` has exactly two call sites in the whole v1.54p tree** —
  `ImageJ.quit()` (`:864`) and `ij.plugin.ImageJ_Updater` (`:78`). That is what turns
  `halt(0)` from hygiene into a guarantee: with those two unreachable, no command can
  rewrite `IJ_Prefs.txt`. `Plugins ▸ Utilities ▸ Reset...` does reach
  `Prefs.resetPreferences()`, but that only sets a flag consumed *inside*
  `savePreferences()`.
- **Bound every `EventQueue.invokeAndWait`, or a per-command timeout protects nothing.**
  Draining the event queue between steps is the right way to let a command's
  `invokeLater` work land before you read the state — but `invokeAndWait` has no timeout,
  and if you call it from *setup* rather than from inside the timed section, a busy or
  blocked EDT stalls the whole run with nothing to end it. Observed exactly that: a launch
  stopped after one row, no exception, no timeout firing, because the stall was in the
  reset. `invokeLater` plus a `CountDownLatch.await(3, SECONDS)` is the same barrier when
  the EDT is free and costs three seconds when it is not — and count the timeouts, because
  a drain that keeps failing is telling you something.
- **A long sweep will eventually close the window you are measuring, and that rewrites
  your preferences.** Three launches of the 419-row effect reference ended mid-sweep with
  no exception, no final log line and no env table, and each time `IJ_Prefs.txt` had moved —
  deleted or merely rewritten 48 bytes shorter with a fresh timestamp. The chain is short:
  `ImageJ.windowClosing` (`:665-669`) → `quit()` → `savePreferences()` (`:864`), through a
  listener ij1 registers on itself at `ImageJ.java:191`. **`halt(0)` is no defence** — it
  governs the exit *your* script takes, and this is a different one. Remove the listener
  (`getWindowListeners()`, drop the one that `== IJ.getInstance()`) and put a logging
  `WindowAdapter` in its place, so the next attempt is recorded instead of vanishing. And
  note which discipline caught it: backing the file up before the launch and comparing
  after it, every time. Nothing else in a 400-row run would have noticed.
- **One command overwrites the jar you are measuring against.**
  `Help ▸ Update ImageJ...` (`ij.plugin.ImageJ_Updater` at the empty argument) picks
  `versions[0]` under macro options, then calls `Prefs.savePreferences()`, writes a
  downloaded `ij.jar` **over the running one** and `System.exit(0)`. The file keeps its
  `ij-1.54p.jar` name while holding a different build, so nothing downstream would
  notice. Never drive it. `Refresh Menus` is the same class at `arg=menus` and takes the
  `updateMenus()` early return, so it is safe.
- **A filter in the walk becomes a silence in the output, and a later reader takes it
  for a measurement.** `tools/command_inventory.js` inventoried all 1065 menu leaves and
  did `if (label === "-") { separators++; continue; }` — so its TSV carried a separator
  *total* and not a separator *row*, and a submenu's shape was unmeasured there by
  construction. Two documents later asserted `File ▸ Open Samples` has *"no separators
  anywhere"* from that file; it has three, one of them ij1's own unconditional
  `addSeparator()`. Nobody misread anything — the asset could not express the fact. So
  when a sweep skips a category, name the omission where the output is *consumed* and not
  only where the filter is written; and treat any claim that is an **absence** as needing
  an asset that could have shown the presence. The counter-evidence was already committed
  and agreeing: `fiji-vs-imagej1.md` had the submenu at 32 items against 42 measured
  leaves. **The filter is gone** — every structural item is a row and `idx` is its
  position inside its own menu — and the test that broke when it went was the one whose
  docstring said the asset *cannot* hold a separator, which is the right test to have had.
  Where a walk must still drop something, prefer a row that says what was dropped: the
  15 `File ▸ Open Recent` rows are written `<recent N>` rather than skipped, for the same
  reason.
- **A checksum table written from the bytes it certifies has agreed with nothing.** #48
  commits SHA-256 for 36 sample images because the files are 63.0 MiB, but the table came
  out of the same fetch it judges — so by itself it says only *the bytes I downloaded are
  the bytes I downloaded*, and a corrupt transfer would be pinned rather than caught. Look
  for a copy nobody made for the purpose: the team's install still held the 36 files
  Fiji's own `Cache Sample Images ` wrote the day before, and all 36 matched. If nothing
  independent has agreed, **say so in the asset** rather than letting 64 hex digits imply
  corroboration — `open-samples-digests-env.tsv` carries a row called
  `WHAT AGREED WITH THIS TABLE` for exactly that, because prose in a findings document
  travels away from the numbers it is about.
- **What you measured will change without you, and the failure will name the wrong culprit.**
  `command-inventory.tsv` is a walk of the team's Fiji and `plugins/` is not this repo's
  folder. One jar dropped in after the walk took **five tests** red, every one of them
  phrased as PyFiji inventing a row (`923 == 922`, *"a label no Fiji menu has"*) when Fiji's
  bar had a row the reference had not. The checks that fired are asymmetric on purpose — a
  row we show and Fiji does not is a bug, the reverse is a backlog item — and an asymmetric
  check has a **direction** a single reference cannot supply: it borrows the direction from
  whichever side is the reference, and gets it backwards precisely when the reference is what
  moved. So before pinning a number read off somebody's machine, ask what would make it move
  and **commit the manifest that would say it had**: here the measurement's own `jar` column
  and `luts-listing.tsv` against the install's `plugins.config` lines and `luts/`
  (`tools/install_drift.py`), two sources with the subject in neither. Count *contributing*
  items on both sides — six of this install's jars carry no row, and a raw folder listing
  would hand out six rows of allowance forever — keep the allowance **per row and named**,
  and give one test the single job of saying the measurement has expired, so it is never
  spent in silence. Re-measuring is also cheap and worth doing first: one launch here moved
  eight numbers, all of them by one, and left `-props.tsv`, `-orphans.tsv`, `-keys.tsv` and
  `IJ_Prefs.txt` byte-identical — which is what proved it the same install rather than a new
  reference.
- **`IJ.doCommand(label)` IS the click path, not a stand-in for it.** It is one line —
  `new Executer(command, null)` (`IJ.java:287-289`) — and `ImageJ.actionPerformed` ends in
  `new Executer(cmd, imp)` (`:383`). The same constructor, the same thread, the same
  `resetEscape`. A click differs in the modifier keys `actionPerformed` presses down first
  and in `imp`, which is non-null only for the image canvas's popup menu. So a question of
  the form *"which arm does a **click** take"* is answerable from inside the JVM, which is
  what let #61 settle `File ▸ Open...`'s dialog by measurement where a source reading gets
  it wrong. Watch the two flags that separate the entry points:
  `IJ.macroRunning()` is set by `IJ.run` and **not** by `doCommand`, and
  `Commands.java:24` reads it.
- **When a probe infers that code ran from a trace, ask who else writes that trace.**
  #61 needed to know whether `ImageJ.java:198`'s block ran and recorded two witnesses from
  inside it — `isResizable()` (one author in the whole file) and `getIconImage()`. They
  disagreed, because Fiji's own `IJ1Helper` and ij1-patcher's `LegacyExtensions` also set
  a window icon. Recording two is what made the contamination visible; one would have been
  decisive and wrong. `CONTEXT.md`'s thirty-seventh caution, and the general form: a
  host application that patches its guest's bytecode is not a safe sole-author assumption.
  `Class.forName(...).getDeclaredMethods().length` against the jar's own `methods_count`
  bounds the question (they agree once constructors and `<clinit>` are counted) without
  answering it — a count cannot see a rewritten body.
- **A native `FileDialog` reports `getSize()` as 0×0, and that zero is the measurement.**
  On Windows the thing on screen is a Win32 shell common dialog: AWT owns a handle and the
  shell draws everything inside it, so Java has no component tree and no geometry. Win32
  does — class `#32770` with a `SHELLDLL_DefView` descendant and a dozen child window
  classes, against `SunAwtDialog` with **zero** children for the Swing chooser. That
  contrast is technique 4's sharpest use: it distinguishes two dialogs by *who drew them*
  rather than by what they contain. `tools/native_filedialog.py --watch` runs beside a
  `--run` launch and the two processes hand off through a marker file.
  **Do not capture its pixels**: a shell file dialog draws this machine's folder listing
  and its address bar spells the default directory, so the capture is a redaction leak in
  the shape of a reference asset and the sweep cannot read a PNG.
- **Two probe processes on one output file produce a table that looks complete.** #61's
  Win32 watcher was started twice from a shell one-liner that ran and then looked like it
  had failed; both truncated the TSV at start and both appended, so the committed file
  ended up with the new header above the *previous* run's rows. Every row agreed with
  itself. Take a lock, put the holder's **pid** in it, and check whether that process is
  alive — a refusal that says *"delete this if it is stale"* is a refusal an operator waves
  away.
- **One line of the subject ends the JVM, and it exits zero.** `IJ.getImage()` with nothing
  open and no ImageJ instance is `IJ.noImage()` and then `System.exit(0)`
  (`IJ.java:1810-1811`) — not a refusal that returns, not an exception that unwinds. It ate
  #94's 564-row sweep three times: no exception, no stack trace, exit status **zero**, and a
  log that looked like a run which had simply stopped early. Any command whose first
  statement is `IJ.getImage()` has to be measured in **its own launch** with an image already
  in `WindowManager`, or probed alone (`build/probe94.js`). The corollary is about the writer,
  not the subject, and it sharpens the flush rule above: **rewrite the output table at every
  group boundary**, because two of that sweep's three stalls were not throws at all — this
  exit and an AWT deadlock — and a writer that only flushes on `close()` leaves nothing
  behind for either. Thirteen rewrites of a small file buys a *partial reference naming the
  group it died in*.
- **A modal dialog wants a JVM that has not already opened one.** #94's `listen` group
  constructs seven `GenericDialog`s and disposes each; after that the first modal
  `setVisible(true)` took tens of seconds to unblock its thread on one run and **never**
  unblocked on the next two — with the OK dispatched directly, and again on the EDT through
  the Button's own `dispatchEvent`, which is `command_effects.js`'s proven click. In a fresh
  JVM the same rows run in under a second each. So **split the launch** rather than
  diagnosing AWT: `duplicator_reference.js` runs the windowless groups and
  `duplicator_reference.js -- intr` runs the modal door, into its own table with its own
  environment file. The split is honest because each table records the instrument that
  produced it — and the general rule is that dialog work is a *different instrument* from
  windowless work even when both are technique 1.
- **`Macro.getOptions()` gates on the *thread's name*, not on the table it fills, so a dialog
  driven under macro options from `jjs` opens a real modal window on somebody's screen.**
  `Macro.java:86-95` returns null unless `Thread.currentThread().getName()` starts with `Run$_`
  or `RMI TCP`. Under `jjs` the thread is `main`, so `Macro.setOptions(…)` writes an entry
  nothing can read, `GenericDialog` latches `macro=false` in its constructor (`:120-121`) and
  `showDialog` blocks inside `setVisible(true)` until the process is killed —
  #93 lost a launch that way and had to `taskkill` a dialog off the desktop.
  `Thread.currentThread().setName("Run$_whatever")` is the whole fix, and it is a
  **precondition of driving any ij1 dialog from `jjs`**, not a quirk of one. It generalises past
  dialogs: `OpenDialog`, `DirectoryChooser` and every `Macro.getValue` caller read through the
  same gate, so a script that expects macro options to be in force has to earn them by name.
- **A harness that suppresses a prompt has answered it on the user's behalf. Ask which answer,
  and record it beside the reference** ([#144](https://github.com/aseeber/PyFiji/issues/144)).
  Macro options are the *right* way to suppress ij1's dialogs — it is ij1's own mechanism — and
  they are also a **fork in ij1's own code**, so a reference taken that way is evidence about one
  arm. Which arm is not uniform: six of `GenericDialog`'s seven readers pass the widget's own text
  as `Macro.getValue`'s default, so an absent key yields exactly what a click on OK yields, while
  `getNextBoolean` (`:1340-1354`) reads the checkbox's state and **discards it**, so every checkbox
  of every dialog in a run reads **false**. `IJ.setupDialog` (`IJ.java:1268-1285`) is the sharpest
  case and the friendliest: its `return flags` arm is reached three ways — options without
  `stack `, `IJ.hideProcessStackDialog` true, and a user clicking **No** — so the cells *are* the
  No answer rather than half a behaviour. The habit is one question asked once per suppression
  mechanism, and the answer belongs in the asset the cells live in, not in the harness's header:
  **174 of `command-effects.tsv`'s 424 rows record one arm of two** and nothing in the file said so
  for four tickets. `docs/wayfinder/the-macro-fork.md`; `tools/macro_fork.py --check` is the
  instrument.
- **A five-line method with three branches is worth a probe, and the probe should predict before
  it drives.** `IJ.setupDialog` is public, static, and needs no ij1 session, so
  `tools/macro_fork_arms.js` measures all ten of its arms under `jjs` in seconds with no Fiji and
  no dialog — including the arm nobody expected, where a **composite** image in COMPOSITE mode
  takes `DOES_STACKS` under the same options string a plain stack does not, because the composite
  test sits *above* the `macroOptions!=null` test and asks for a different token. Each case carries
  a `predicted` column filled in from the reading **before** the run and an `agrees` column
  computed after; a table whose two columns were both filled in afterwards has tested nothing.
  The one arm it cannot reach is the modal `YesNoCancelDialog`, and it does not need to: ij1
  records a Yes answer as `Recorder.recordOption("stack")` (`:1280-1281`), so `stack` in the
  options string **is** that arm by ij1's own construction.
- **A specimen built to make something *fail* has to fail on both sides of the port.**
  #93's `CHECK_AVAILABLE_MEMORY` arm needs a request that will not fit, and two shapes were
  wrong in opposite directions. 20000×20000×40 **succeeded** for 8-bit and allocated 16 GB doing
  it, because each creator allocates plane 1 *before* the check runs — so overflow by the
  **cheap** dimension (slice count), never by area. Then 10000×10000×1000, 93 GiB, overflowed
  ij1's 26.6 GB `-Xmx` heap and not PyFiji's ceiling, which is physical RAM and 128 GB here:
  same rule, different ceiling, opposite verdict, and the row would have read as a defect in the
  port. Compute the request, check it against **both** ceilings, and have the survey print
  `NO SPECIMEN` when the row has stopped being a test — `CONTEXT.md`'s sixty-third caution.
- **Launch via the Bash tool, not PowerShell**, which mangles native-command
  arguments.
- **`pack()` before believing any geometry.** An unpacked main window reports its
  toolbar as 599×21 with clipped icons and missing popup triangles; the real
  value is 609×31.

### 2. Read the source — the bundled JDK is a JRE

`java/win64/…` contains **only `jre/`**, so there is no `javap` and the jar gives
you bytecode, not semantics. When what you need is a *rule* rather than a value —
ij1's icon-string grammar, an argument-evaluation order, a loop's break condition
— measurement can only confirm a guess, and fitting a grammar to six samples is
how you get it subtly wrong.

Fetch at the pinned tag:

```
curl -sL https://raw.githubusercontent.com/imagej/ImageJ/v1.54p/ij/gui/Toolbar.java
```

Better still, fetch the **whole tree** when the question is "where else does this
happen" — `codeload.github.com/imagej/ImageJ/tar.gz/refs/tags/v1.54p`, 5.9 MB.
Grepping all of `ij/` is what turned "Java2D antialiases text in greyscale" from
a plausible claim into a list of twenty callers and five exceptions; reading one
file would have confirmed the wrong answer.

**Measure values, read rules — and read the whole tree when the rule might have
exceptions.**

**AND THE RULE IS SOMETIMES IN THE JDK, WHICH NEEDS A SECOND FETCH AND A SECOND TAG**
([#578](https://github.com/aseeber/PyFiji/issues/578)). `ij.macro.Tokenizer` owns no
character loop: `Tokenizer.java:19-26` builds a `java.io.StreamTokenizer` and changes six
things about its syntax table, so the macro language's lexical grammar is a JDK class.
The bundled JRE ships no `src.zip`, and the tree to read is the **install's own build
tag** — Zulu 8.0.322, so `jdk8u322-b06`:

```
gh api "repos/openjdk/jdk8u/contents/jdk/src/share/classes/java/io/StreamTokenizer.java?ref=jdk8u322-b06" \
   --jq .content | base64 -d > build/ij1src/ImageJ-1.54p/java/io/StreamTokenizer.java
```

**The path is not decoration.** `tools/line_citations.py` resolves a bare `:NNN` by
`rglob`-ing the anchor's filename under `build/ij1src/ImageJ-1.54p`, so a JDK source
dropped there is *graded* exactly as ij1's own is — eighteen citations in
`ij1/java_stream_tokenizer.py` are checked against it and none drifts. Put it anywhere
else and those eighteen read `UNKNOWN ANCHOR`, which is that tool saying the right thing:
a citation against a file nobody can open is unfalsifiable.

**`gh api` and not `curl`**, because the loop's permission layer refuses a bare `curl`
and `gh` is already authorised for the issue tracker. Same bytes, one less thing to ask
for.

### 3. `jjs` is in the bundled JRE

Java 8 ships the Nashorn shell in the JRE as well as the JDK, so
`jre/bin/jjs.exe script.js` runs arbitrary Java2D against the same JVM Fiji uses
**without launching Fiji**: nothing can touch `IJ_Prefs.txt`, and the
always-on-top capture problems do not apply.

Use it whenever the question is about **Java2D's own behaviour** rather than ij1's
state: which antialiasing a hint resolves to, what `FontMetrics` returns, how a
glyph rasterises. `tools/java_text_ref.js` is the worked example. It replaces
neither of the others — it knows nothing about ij1's configuration, and it cannot
tell you what ij1 *asks for*.

**And put `ij-1.54p.jar` on its classpath, because the sentence above is narrower than
the tool** ([#85](https://github.com/aseeber/PyFiji/issues/85)):

```
"$JRE/bin/jjs.exe" -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/whatever_reference.js
```

**That `-cp` carries exactly one jar, and a second one needs a different launcher**
([#84](https://github.com/aseeber/PyFiji/issues/84)). `jjs -cp "a;b"` dies with
`Illegal char <:> at index 39` — Nashorn hands the whole string to `Paths.get` rather than
splitting on `File.pathSeparator` — and repeating `-cp` silently keeps only the last, which is
worse, because the run then fails inside the measurement as a `ClassNotFoundException` that
reads like the subject. The JVM's own classpath parser is one launcher away:

```
"$JRE/bin/java.exe" -cp "<ij jar>;<plugin jar>;$JRE/lib/ext/nashorn.jar" \
    jdk.nashorn.tools.Shell tools/whatever_reference.js
```

Same Nashorn, same JVM, and it is what lets a **third-party plugin** be measured on this rung
rather than on rung 1: `tools/turboreg_reference.js` drives `IJ.runPlugIn("TurboReg_", …)` and
its reflected getters in three seconds with no Fiji running, because `IJ.getClassLoader()`
falls back to the system loader when `Menus.getPlugInsPath()` is null. A whole Fiji launch was
what that question looked like it needed.

`ij.io.Opener` reads a TIFF, `ij.plugin.filter.MaximumFinder` runs every one of its output
types including the watershed, and `tools/find_maxima_reference.js` records 1472 rows in
**five seconds** with no Fiji anywhere. So `jjs` serves not only Java2D but **any question
about ij1 code that does not touch ij1's *session***, which is a large fraction of
`ij/process` and `ij/plugin/filter`.

The test is mechanical rather than a judgement: grep the method's transitive calls for
`Prefs`, `WindowManager` and `ImageJ`, and if none appear, **no launch is owed**.
`MaximumFinder.findMaxima` passes — its only outside calls are `IJ.showStatus`,
`IJ.showProgress` and `Thread.isInterrupted`, all inert with no `ImageJ` instance, and the
one preference it might have read (`Prefs.blackBackground`) is one level up in `run()`.

What that is worth is the whole of §1's discipline, unpaid: no window, so no always-on-top
hazard, no `pack()` trap and no capture timing; and **no watchdog to lose a run to**,
because there is no session to wedge. #85 re-ran its reference four times while sharpening
its specimens. Against a live Fiji that is four launches, and each one is a chance to lose
the prefs file.

**A rung-3 dry run of a rung-1 instrument is worth its two minutes and it vouches for
nothing it could not reach** ([#175](https://github.com/aseeber/PyFiji/issues/175)). Four clean
dry runs of `tools/menu_census.js` caught three real defects before the first launch — a
double-counted menu, a term that moved for the wrong reason, a restore that missed a mutation
— and then the first real launch died on line one of a branch none of them had entered,
because under bare `jjs` there is no `Toolbar` instance, so `toolSlots()` returned null and the
whole capture was dead code. It died on `arr.clone()`, which **Nashorn does not expose on a Java
array**; `java.lang.reflect.Array.newInstance` plus `System.arraycopy` is the copy that does not
depend on how Nashorn maps a method.

The rule is not "dry-run less". It is that a dry run partitions the file into *exercised* and
*vouched for by nothing*, and the partition is knowable in advance: **anything guarded on a GUI
singleton** — `Toolbar.getInstance()`, `IJ.getInstance()`, `Menus.getPopupMenu()` —
**is on the wrong side of it and wants reading rather than running.** A launch spent on a
`TypeError` in that branch writes a table of zero rows and looks exactly like a launch spent on a
measurement.

Back up `IJ_Prefs.txt` and verify it anyway — **and this is not merely hygiene, which #89
found out the hard way.**

> **CORRECTION (#89): `jjs` DOES read `IJ_Prefs.txt`, for some classes, and one of them is
> `ij.io.Opener`.** This section used to say *"`IJ_Prefs.txt` is not backed up, it is
> unreachable — no JVM here can write it"*. The second half is still true (`savePreferences`
> has two unreachable call sites, §1). The first half is false: `Opener`'s static initialiser
> calls `Menus.getCommands()` (`Opener.java:48-51`), which at `Menus.java:1343-1344` calls
> `IJ.init()` when `pluginsTable==null` and the JVM is not headless — and `IJ.init()` is
> `Prefs.load(m, null)` (`IJ.java:424`), which runs `loadOptions()`. So merely resolving
> `Java.type("ij.io.Opener")` loads this machine's preferences. Bisected over six class
> names one at a time; `IJ`, `ImagePlus`, `ByteProcessor`, `FileSaver` and `FileInfo` do not.
>
> **The reason it matters is not the read, it is what the read changes.**
> `Prefs.intelByteOrder`'s field initialiser is `true` (`Prefs.java:94`) and `loadOptions`
> assigns it from bit 13 (`:568`), which is clear in ij1's own defaults and clear in the
> team's file — so **a running Fiji writes big-endian TIFFs** and a JVM that never loaded the
> preferences writes little-endian. #89's writer reference would have measured one or the
> other depending on the order of its `Java.type` calls, and said neither.
>
> Three rules follow. **Read any ambient value you depend on at the very top of the script**,
> before resolving anything that might load the preferences — that reading cannot be taken
> twice in one JVM. **Set what you depend on explicitly, per row, and record what you set**,
> which is what makes the sweep a measurement instead of a sample of one configuration. And
> **the mechanical test in this section is about `Prefs`, `WindowManager` and `ImageJ` in the
> *method's* transitive calls — extend it to the static initialiser of every class the
> script names**, which is where this one hides. `docs/wayfinder/tiff-writer-env.tsv` carries
> both values as a measured pair.
>
> **SHARPENED AGAIN (#426): `ijPrefs` being non-empty is NOT the same claim as *"this run
> loaded the file"*, and one class in `ij/gui` puts two keys in it without reading anything.**
> `ij.gui.PointRoi`'s static initialiser is
> `setDefaultType((int)Prefs.get(TYPE_KEY, HYBRID)); setDefaultSize((int)Prefs.get(SIZE_KEY, 1));`
> (`PointRoi.java:61-64`), and each of those two setters **ends in `Prefs.set(KEY, value)`**
> (`:540`, `:568`). So resolving the class reads two defaults out of an empty table and writes
> them straight back into it: `ijPrefs` holds `.point.size` and `.point.type` before the
> script's first measurement, and nothing was read from disk.
>
> The size test above would call that a loaded file and refuse a perfectly good reference —
> `tools/filler_reference.js` is the one it refused first, and a roi vocabulary that forks on
> `Roi.POINT` cannot avoid naming the class. **So the witness is the key set and not the
> size.** `Prefs.load` brings in ~196 entries and every one of them is a key the script cannot
> name; two keys a script *can* name are two keys the script wrote. That oracle records
> `prefs.keysBefore`, `prefs.keysAfter`, `prefs.selfWritten` and `prefs.foreign`, and
> `--measure` refuses the table when `prefs.foreign` is non-empty.
>
> Read with the two notes above it: a class can be **inert to resolve** (#89's five), a **door
> on the very next line** (#84's `ImagePlus`), or — this one — **a writer at resolve time that
> has read nothing**. Three different relations between naming a class and the preference
> table, and only the first two were about reading.

> **SHARPENED (#84): the bisection cleared `ImagePlus`, and `new ImagePlus(<path>)` loads the
> file anyway.** #89 tested six class names one at a time and reported that `IJ`, `ImagePlus`,
> `ByteProcessor`, `FileSaver` and `FileInfo` do not — which is true, and is a statement about
> **resolving** a class. `ImagePlus(String)` reaches `ij.io.Opener` at run time
> (`ImagePlus.java:154-158`), so `ijPrefs` goes 0 → 196 and `intelByteOrder` `true` → `false`
> across that one statement. Measured in `docs/wayfinder/turboreg-probe.tsv`, whose `env`
> group samples both values at every group boundary until one of them names the caller — and
> the sample that attributes it costs one line, which is #92's rule applied to a *statement*
> rather than to a `Java.type`. So the rule has two halves: **a class can be inert to resolve
> and a door on the very next line**, and a script that writes files for the subject to read
> back has to know which side of that line it is on.

**And when the instrument is this cheap, widen the reference rather than name the gap**
([#86](https://github.com/aseeber/PyFiji/issues/86)). Its reference swept 14 image pairs and
was complete against everything the ticket's research pass could think to ask. The
*transcription* pass then found three arms no pair reached — `TypeConverter.convertFloatToShort`,
`convertToShort`'s RGB branch and `ShortProcessor.copyBits`' `temporaryFloat` — all three
being a 16-bit **destination** against a source of another type, which none of the fourteen
was. Two pairs appended to `PAIRS` and one four-second re-run took the reference from 910
rows to 1040 and put all three under assertion; the alternative was three paragraphs in a
findings doc saying *"unmeasured"*. Against a live Fiji that trade is a launch and a chance
to lose the prefs file, and the gap usually wins. Here it costs less than writing the excuse.

**And where the *input* is part of what is under test, build it in both languages rather
than opening a file** ([#87](https://github.com/aseeber/PyFiji/issues/87)). `GaussianBlur`
reads one preference, `Prefs.getThreads()`, so a reference that resolved `ij.io.Opener` to
read a TIFF would have loaded the team's file and measured their thread count silently —
and a TIFF also arrives carrying a *display range*, which is one of the things that
reference is about. Both sides therefore build the specimens from the same list of
`(y0, y1, x0, x1, value)` fills, `in_md5` joins them, and the env table records `ijPrefs` as
empty **before and after** the whole sweep. That is stronger than #89's measured pair: the
run does not acquire the ambient value at all, and proves it. Its cost is a recipe written
twice, which is why it is worth it only where a file would launder the thing being measured.

Two rules go with it. **Append, never insert** — the existing rows have to come back
byte-identical or the re-run was a re-baselining, and `git diff --stat` showing only
insertions is the check. And **the reference's own shape is part of its evidence**: assert
the pair/operator/modifier counts in the suite, because a reference that has quietly lost a
column still reports *"every cell agrees"*.

**And build the specimen through the class's own writer, so `in_md5` measures the instrument
too** ([#88](https://github.com/aseeber/PyFiji/issues/88)). Its reference fills each volume
with `ImageStack.setVoxel` — the same coercion the filter's *output* comes out through —
rather than handing arrays to `addSlice`. That is what caught its own first bug: `setVoxel`'s
24-bit arm is a bare `(int)value` and a Java narrowing cast **saturates**, so an unsigned
`0xFF0A14C8` handed in as a Nashorn number (4279240904.0) came out `Integer.MAX_VALUE` and
every RGB voxel was identical. `--compare` was red at the join on the first run; a builder
that bypassed the writer would have produced a reference that agreed with a Python side making
the same mistake, or disagreed for a reason no column named. (`| 0` is JS's ToInt32 and the
signed pattern a Java caller would have written.)

**And a reflected method whose one parameter is an array needs its varargs box built by
hand** ([#90](https://github.com/aseeber/PyFiji/issues/90)). `Method.invoke` takes
`Object...`, and Nashorn **spreads** a Java array across it: `m.invoke(obj, titles)` with a
`String[4]` arrives as four arguments and Java answers
`IllegalArgumentException: wrong number of arguments`. Seventeen rows of #90's reference came
back that way on its first run, every one of them looking like a bug in the subject rather
than in the instrument — and the one-element case answers `argument type mismatch` instead,
which looks like a third thing. Allocate a real `Object[1]`, put the array in it, and pass
that. #88 never met this because both of its reflected methods take scalars, which is exactly
why a script that reaches a new *shape* of method should be suspicious of its first red row.

**And a subject that reports something only in passing may have nowhere to report it under
`jjs`** ([#91](https://github.com/aseeber/PyFiji/issues/91)). §1's rule — *the Log is a column
of the reference, not a diagnostic* — is what `Concatenator.createHypervol` needs: it reports
an image it **omitted** with `IJ.log` and nothing else (`:176-177`), so two concatenations can
agree on every dimension, digest and property and differ only in whether a line was logged.
The catch is that `IJ.log` writes **nowhere at all** when `logPanel==null && ij==null`
(`IJ.java:554-561`), and `IJ.getLog()` additionally requires `ij!=null` (`:620`) — so under
`jjs` the column would have been empty on every row and the omit rows would have looked
identical to the rows that concatenated everything. Give the private static `IJ.logPanel` a
bare `ij.text.TextPanel` by reflection (it needs no peer) and read `getText()` back directly.
Generalise it: after asking what the subject reports only in passing, ask **where that report
lands in the instrument you are using**, because the answer under `jjs` is not the answer under
a running Fiji. `IJ.getErrorMessage()` is the same shape for the other channel — it *clears*
`lastErrorMessage` as it reads (`:868-872`), so it is read once per row and drained before each
one.

**And a script's arguments are `arguments`, not `$ARG`, without `-scripting`**
([#93](https://github.com/aseeber/PyFiji/issues/93)). `jjs` defines `$ARG` only in scripting
mode, so a script that reads it dies with `ReferenceError: "$ARG" is not defined` — before any
measurement, which is the good failure. `arguments.length > 0 ? String(arguments[0]) : "main"` is
what `duplicator_reference.js` and `new_image_reference.js` both use, and it is how a reference
that needs a second launch for a *different instrument* names which one it is.

**And a numeric divergence that is small and rare needs its rate measured before it is priced**
([#93](https://github.com/aseeber/PyFiji/issues/93)). `java.util.Random.nextGaussian` ends in
`StrictMath.sqrt(-2 * StrictMath.log(s)/s)`, and against Python's `math.log` **128 of 132**
reference bit patterns agreed. Four failures look like a tolerance problem; they were not — over
20,000 uniform doubles the two logs differ on about **7%**, so 128 agreeing was a coin flip that
landed well. Two things made the fix available rather than a divergence: the reference recorded
the stream as **raw IEEE bit patterns** (`Double.doubleToRawLongBits`) rather than as printed
doubles, so the disagreement was visible at all; and `StrictMath`'s contract **names fdlibm**, so
the algorithm is a specification and `src/pyfiji/ij1/strict_math.py` transcribes it. Where a
reference's cells are floating-point and the question is exactness, dump the bits.

**And sample the ambient value a third time — after every `Java.type` and before the sweep**
([#92](https://github.com/aseeber/PyFiji/issues/92)). #89's rule says to read what you depend
on at the very top, because resolving `ij.io.Opener` loads this machine's preferences. Two
samples — before and after — say whether the file was loaded, and **not by what**: a reference
whose `ijPrefs` moved cannot tell a class resolution from a measurement, and those need
different fixes (drop the class name, or drop the case). #92's script names `ij.WindowManager`
and `ij.plugin.Converter`, which no earlier reference resolved, so it takes the reading in
three places: before any `Java.type`, immediately after all of them, and after the sweep. The
middle one costs one line and is the only one that can attribute a change.

**And a reference's *input* columns are not automatically part of its evidence.** #92 recorded
the source type, display range and calibration-table length per row and put all three on the
input side of the join, where `--compare` never looked — so a mutation that made a calibrated
16-bit specimen's table the wrong length passed while the tool reported every cell agreeing.
The line to draw is not input against output but **recipe against reading**: a value the
harness *constructs* needs no checking, and a value it *asks the subject for* is an answer
wherever it sits in the row. Ask of every column: could this disagree? If it could, diff it.

**And extend the static-initialiser check to the classes your *specimens* travel through, not
only the ones the measurement names.** #88's subject reads one preference,
`Prefs.getThreads()`, and — unlike #87's, where it only chose how many threads did identical
work — that value is the **divisor** of the chunk boundaries. Its specimens go through
`ImageStack.create`, which routes to `NewImage.createImage`, and `NewImage` has five static
field initialisers that are `Prefs.getInt` calls. None of them loads the file (measured:
`ijPrefs` stays at size 0 for all eight classes that reference names), but the reach is one
hop further out than #89's rule as written, and *checking* was three lines.

**And a JS `null` can fit two overloads, so the instrument's complaint lands in the answer
cell** ([#94](https://github.com/aseeber/PyFiji/issues/94)). `ImageProcessor` has
`setRoi(Roi)` and `setRoi(Rectangle)`; `ip.setRoi(null)` is ambiguous under Nashorn and throws
`NoSuchMethodException: Can't unambiguously select…`, which the row's `try` caught and recorded
**as if it were ij1's answer** on three rows. Name the overload —
`ip["setRoi(java.awt.Rectangle)"](rect)` — and pick it deliberately, because the two arms are
not equivalent: the Rectangle one with a null is `resetRoi()`
(`ImageProcessor.java:845-846`), which is the arm `ImagePlus.getProcessor` takes for a
non-area selection and therefore the arm worth measuring. Same family as #90's varargs spread,
one step earlier: there the reflected call reached the wrong *arity*, here the direct call
reaches no method at all — and both fail with a message that reads like a finding.

**It reaches the AWT *peers* too, which is more than Java2D.** `tools/awt_dialog_peers.js`
builds real `Label`, `Button`, `TextField`, `Choice` and `Checkbox` components in a
`Frame`, `pack()`s it and reads `getPreferredSize()` — so the numbers are **Windows'**
arithmetic, obtained with no Fiji running and no risk to `IJ_Prefs.txt`. That is the only
way to get the sizes a `GenericDialog`'s `GridBagLayout` is actually fed: they have no ij1
source to cite, and the dialog cannot be pixel-diffed because the peers are native.

Three things that make it work, each learned the hard way:

- **Sweep the input the rule might depend on, not just the one case the app shows.**
  Measuring the real dialog gives exactly one `TextField` and one `Choice`, and one
  specimen cannot separate `charWidth('0')*columns + 24` from a literal `7*columns + 24`.
  Sweeping columns 1–12 and font sizes 10–16 settles it, because `charWidth('0')` runs
  6,6,7,7,8,8,9 and the width tracks it at every size.
- **`getPreferredSize()` and `getBounds()` can disagree, and the difference is the
  peer's.** A `Choice` reports 132×**21** and occupies 132×**22** — with `setLayout(null)`
  and no layout manager in the picture, so the layout is innocent. Both numbers are real
  and have different jobs: 21 is what positions it, 22 is what covers the screen.
- **The advances a peer sizes itself from are GDI's, not `FontMetrics`'s.** They agree at
  12 px and differ by a pixel at 10, so subtract the right one — CONTEXT.md's twenty-first
  caution is this mistake.

### 4. Ask Windows, not Java

Some of what a teammate sees is laid out by the OS rather than by ij1, and there
Java has nothing to report: the menu bar is a native `java.awt.MenuBar`, so
`MenuBar` exposes no geometry and neither kind of Java reference pixel reaches
it. Win32 does. `GetMenu(hwnd)` plus `GetMenuItemRect` gave the real item
rectangles, and `GetTextExtentPoint32W`/`GetTextMetricsW` give what GDI makes of
a font with **no Fiji and no Java at all**.

`tools/native_menubar.py` is the worked example, `pyfiji.fiji_menubar` holds what
it found, and [`fiji-vs-imagej1.md`](../wayfinder/fiji-vs-imagej1.md) §3 carries
the recipe.

**Read that first sentence narrowly: it is GEOMETRY that Java has nothing to report, not the
menu** ([#175](https://github.com/aseeber/PyFiji/issues/175)). The bar's whole tree of LABELS is
ordinary Java — `getMenuCount()`, `getMenu(i)`, `getItemCount()`,
`getItem(j).getLabel()`, and `instanceof java.awt.Menu` to recurse — and AWT builds the
native `HMENU` **from** that object, so the native side cannot carry a label the Java side does
not have. A question about which rows a menu holds therefore needs no Win32, no second pass and
not the `desktop` lock: it is a read inside the harness's own launch, and
`tools/menu_census.js` is the worked example. Reaching for `MN_GETHMENU` because "the menu bar is
native" is spending a technique-4 launch on a technique-1 question.

Two things that cost a dry run to learn, and the second is the general one.

- **`MenuBar.setHelpMenu(m)` ADDS `m` to the bar.** `Menus.addMenuBar` sends `Help` through
  `setHelpMenu` and everything else through `add` (`Menus.java:859-863`), which reads exactly
  like a menu `getMenuCount()` will not count — so the defensive walk is `getMenuCount()`
  *and then* `getHelpMenu()`, and that walk counts `Help` **twice**. The plain walk is complete.
  Measured in three lines of `jjs` on a bare `MenuBar`: two `add`s plus one `setHelpMenu` gives
  `getMenuCount() == 3`.
- **A defensive read that cannot say whether it fired is not defensive.** Keep the second walk,
  guard it on object identity, and record the number of menus it *added* — 0 today, and 1 on
  a build of AWT that stopped adding. Then the assumption is a column instead of a comment.

**And a digest over the whole bar is specimen-dependent by construction**, because ij1 writes each
open image's size into its `Window`-menu label: the same specimen reads `s.tif 68K` on one rung
and `s.tif 192K` on the other. Exclude the `Window` menu's contents and record their count, the
way `File ▸ Open Recent`'s fifteen absolute paths are already excluded. A digest looks
like a digest either way, which is what makes this one quiet.

- **One ctypes binding per DLL per module, never crossed.** `WinDLL` returns a fresh
  object per call, so `argtypes` are **per instance**: `menupopup` declares `GetDC` as
  returning an `HDC` where `native_menubar` leaves it at the default `int`, and handing a
  typed handle to an untyped `SelectObject` raises
  `OverflowError: int too long to convert` for any handle above 2^31. It fails only on the
  machines whose handles happen to be large, which is the worst kind of intermittent.
- **A HITL launch's own timeout is the budget, not the operator's patience.**
  `tools/menubar_fiji.js` holds Fiji for `1800 × 500 ms` and then `halt(0)`s regardless,
  **deleting its own ready marker on the way out**. #73's driver had no liveness check, so
  after that it polled a dead desktop for popups until its own timeout, printing nothing —
  which is indistinguishable from an operator who has not clicked yet. A whole pass went
  that way, and two more went to fixes made *inside* the same fifteen minutes. Check the
  marker still exists on every iteration, and do the tool's fixing before the launch.
  **The budget does not go away when the launch goes AFK, it only stops being somebody's
  patience** — `menutree.py --drive` checks the same marker before every one of its eight
  rounds, for the same reason.
- **A reference nobody can re-take is a reference that will expire and blame the subject**
  ([#110](https://github.com/aseeber/PyFiji/issues/110)). This is the drift hazard below, met
  from the other end. `menu-geometry.tsv`'s `File ▸ Open Recent` row measured fifteen absolute
  paths, one of them 150 characters; the recent list has since become fifteen paths of 97, so
  the rules now predict 732 px against a recorded 1223 and the assertion read
  `assert (1223, 26) == (732, 26)` — *PyFiji lays this popup out 491 px too narrow*. Nothing
  about PyFiji had changed. Two things follow, and the second is the one worth having.
  **Name the expiry**: one check whose single job is to say the measurement has moved, granted
  to a named subject, unspendable while the values still agree, and carrying the remedy in its
  message. **And make the round re-takeable**, because that is what decides the cost of an
  expired reading: in a re-runnable reference it is one command, and in a HITL one it is
  somebody's afternoon and it therefore does not happen. Where a measurement depends on ambient
  state that a *person* changes — recent files, window positions, a preferences key — an AFK
  round is not a convenience, it is what keeps the asset alive.
- **A reference you already own is cheaper than a launch, and the columns nobody reads are
  where it is hiding** ([#111](https://github.com/aseeber/PyFiji/issues/111)). Both menu-geometry
  references had carried an `at_x`/`at_y` per popup since #73, and only the eight drop-down
  origins were ever compared to anything — so **210 readings of Windows' own submenu placement,
  110 of them taken twice**, sat beside a rule fitted to about six specimens. Holding the rule to
  them needed no Fiji, no Qt and no install: `menutree.py --origins` is a re-reading of committed
  files. Before booking a launch, go through the reference's columns and ask which of them any
  assertion consumes; a measured column with no reader is an unspent asset, and it stays unspent
  in silence because a green run counts the popups it *did* compare.
- **When a branch has no specimen, ask whether the subject can be MOVED into it — and solve for the
  move against the reference you already have** ([#112](https://github.com/aseeber/PyFiji/issues/112)).
  #111 named three residues in `submenu_origin` and expected a synthetic probe to be the only way at
  them; all three were facts about where Fiji's frame sat. `park_frame` moves it by whole pixels and
  a submenu's origin follows its parent exactly, so *which park puts which submenu in which arm* is
  arithmetic, and six parks in one launch closed all three. Three rules make it a method rather than
  a lucky park. **Make the model reproduce the existing reference before believing where it says the
  specimen will be** — here all 115 measured origins, or the parks are guesses wearing arithmetic.
  **Check the specimen discriminates first**, because the bullet below is the case that looks
  decisive and settles nothing. **And require the specimen's ancestors to be in already-evidenced
  branches**, or a divergence is a cascade from the parent rather than a reading of the child. Where
  the reachable box does run out, say what bounds it: *two specimens* here is a property of where
  Fiji puts its leftmost bar labels, not of how hard anybody looked. And the reference grows by the
  whole round each time — six parks is 642 more readings, not six.
- **Enumerate the candidate RULES, not the candidate numbers — then solve for the set of specimens
  whose INTERSECTION leaves one standing** ([#114](https://github.com/aseeber/PyFiji/issues/114)).
  One specimen, however decisive it looks, leaves a *set* of rules standing, because every pair of
  plausible rules agrees somewhere: a clamp and an unclamped slide are the same reading wherever the
  slide fits, and two readings of one comparison differ at exactly one pixel. So write the candidates
  as functions, tabulate what each predicts at each candidate park, and pick the parks that separate
  them — then check it offline by feeding every candidate in as the measured value, before spending
  the launch. Three parks and three clicks settled `dropdown_origin`'s last arm uniquely for all six
  candidates; the first one alone would have left four. Two rules on choosing them: make one of the
  specimens the **park a committed reference was already taken at**, since a sweep that cannot
  reproduce a reading it already has is measuring a different desktop; and expect the *answer* to
  create a boundary specimen, because a rule with a new comparison has a new edge.
- **When the subject is OUR OWN process, every technique above gets cheaper — and the thing to
  spend the saving on is asking whether the reading can witness anything at all**
  ([#115](https://github.com/aseeber/PyFiji/issues/115)). `tools/qt_origins.py` reads where Qt
  actually puts a shown `QMenu`, against the rules `submenu_origin` and `dropdown_origin` measured
  from Windows. Four costs of the Fiji rounds simply vanish: **parking is `win.move()`** rather
  than cross-process `SetWindowPos`, so #112's method costs one line; there is no `IJ_Prefs.txt`
  to lose and no launch to lose it in, so a round is seconds and `--check` is re-runnable at will;
  the always-on-top browser is irrelevant because the reading is **geometry, not pixels**
  (`GetWindowRect` answers for an occluded window); and the gesture cannot matter, because
  `QMenuBar::mousePressEvent` and `keyPressEvent` both end in the same `popupAction` — which is a
  source reading that costs nothing and would have been a launch against a native menu bar. What
  that buys is 609 shown popups over seven parks in one command. **And what to do with it is the
  ambiguity question**: 168 of those 609 landed on a pixel Qt wanted anyway, so they are
  compatible with the placement code doing nothing, and two of the three arms the ticket was
  raised about are like that. Ask of each arm *would the other toolkit have agreed here anyway*
  before treating a reading in it as coverage — CONTEXT.md's seventy-sixth caution, and the
  reason the round reports per branch with the divergence per axis beside it.
- **A hazard you have written down is not a hazard you have prevented; the fix has to be in the
  shape of the data** (#115, again #110's). `Plugins` holds two submenus both called `Utilities`,
  measuring.md and `menutree.origin_case` both say so, and a **new** instrument keyed its
  predictions on the label path anyway — pairing one `Utilities`' size with the other's item rect,
  reporting an arm no popup was in, and solving a park for it. It was caught only because the
  round then disagreed with its own solve. Give the subject an **index** key at the point it is
  enumerated, and let the label be a column nothing joins on.
- **A control that never ran is not a control that failed, and a reading of ambient state you set is
  not a reading of the state you asked for** (#114). Both cost a launch. An operator's Escape leaves
  the keyboard walk unreliable and three drop-downs simply did not open; code that counted those with
  the *diverging* controls marked two good parks bad and then crashed on a rect that was `None`.
  Separately, the frame moved 68 px between one park's controls and its click — a nudged window — and
  because every reading re-read `GetMenuItemRect` the row was honest and merely answered a question
  nobody had asked. Re-read the ambient state per reading, put it back when it drifts, name the
  drifted row rather than crediting it, and **commit rows per round before computing any verdict**, so
  a report that raises cannot cost the launch that produced them.
- **Report per branch, not per subject, and classify a branch by the rule's answer rather than by
  its condition.** *No disagreements over 107 popups* cannot tell a rule that holds everywhere
  from one whose fallbacks are never taken, so the useful output names which arm each reading
  landed in and which arms have none. Two things then matter. Derive the arm from **which formula
  produced the coordinate**, not by re-testing the branch condition — otherwise the census
  restates the code it is auditing and a `>` → `>=` mutant moves both together. And say
  **ambiguous** where two arms give the same pixel: 16 of these readings are one-item popups,
  exactly as tall as their own parent item plus the two frames, so the main rule and its mirror
  agree by construction and no such popup can ever evidence the flip. See CONTEXT.md's
  seventy-first caution.
- **A window can vanish between being found and being read, and that is a row not a
  crash.** `MonitorFromWindow` returns NULL for a handle Windows has already destroyed and
  `GetMonitorInfo` then fails with **1461**, `ERROR_INVALID_MONITOR_HANDLE`. Letting the
  exception out of a 115-popup walk lost fifteen already-measured popups and four of
  somebody's clicks. Transient windows — menus, tooltips, popups — need every read guarded
  and the failure recorded per subject.
  **And a guarded row is only half the answer, because a race deserves a retry**
  ([#110](https://github.com/aseeber/PyFiji/issues/110)). #73 recorded the vanished popup
  honestly and still lost **four** popups to it, because the three descendants of an unopened
  parent are never attempted — a parent with no items has nothing to walk. Asking again costs
  nothing when it works and only a failing subject ever pays; `menutree.open_child` retries
  three times and the four popups came back on the first attempt. So guard the read *and* retry
  the open, and keep the reasons distinct — refused, never appeared, appeared and died are three
  readings of one transient window, and a `NOT REACHED` row should name the one it gave up on
  rather than the one it started with.
- **`update()` is not "replace", and a re-runnable round has to evict.** #73 promised that
  clicking a menu again would replace its rows; `dict.update` left the previous round's
  *descendants* under their old keys, so a round that walked the wrong subtree could not be
  corrected by re-clicking. Any harness offering "do that one again" must delete the whole
  old subtree first.
- **A native menu-bar drop-down CAN be opened by message, cross-process, and four true
  facts hid that for four tickets.** `SC_KEYMENU` needs a mnemonic *when you give it one*,
  and AWT's items carry no string in the `HMENU` — so `menubar_fiji.js`, `menupopup.py` and
  `fiji_menubar.dropdown_origin` all concluded that only a finger could open one, and #73,
  #105 and #108 each spent a HITL launch on that. With **`wParam == 0`** it matches nothing
  and activates the bar exactly as F10 does; `VK_RIGHT` then walks it and `VK_DOWN` drops
  the selected item. Every reason on the old list was about *naming* an item; none was about
  *entering* the bar, and nobody checked the difference. Three things follow.
  **It needs no foreground** — `SetForegroundWindow` was refused on all 24 rows of #108's
  driven sweep and every drop-down opened anyway, because `WM_SYSCOMMAND` and `WM_KEYDOWN`
  go to a window by handle rather than through the input queue, which is exactly what
  `SendInput` cannot do on a desktop with an always-on-top browser. **Send `SC_KEYMENU`
  with `SendMessageTimeoutW`**, never `SendMessageW`: menu tracking does not return until
  the menu closes, so a blocking send parks the driver inside the other process's modal
  loop. And **`SetWindowPos` re-parks the frame between cases**, so a sweep over parked
  positions stops costing one launch each — `PYFIJI_FIJI_AT` parks once, at startup, and
  each launch is another chance to lose the prefs file.
- **`VK_RIGHT` means two different things and the wrong one produces a submenu that reads
  as a drop-down.** In bar tracking it moves along the bar; inside an *open* drop-down it
  opens the highlighted item's submenu. Pressing `VK_DOWN` before the arrows put #108's
  second pass into the second mode, and the walk to bar item 2 came back with a 263x232
  popup that is `File ▸ New` — right window class, right shape, wrong subject. So the order
  is `SC_KEYMENU`, then the arrows, then `VK_DOWN`.
- **Identify which menu is on screen from the `HMENU`, never from where it landed.**
  `MN_GETHMENU` on the popup against `GetSubMenu(GetMenu(frame), i)` names the bar item with
  no reference to geometry. That matters more than it sounds: geometry is what a placement
  sweep *measures*, so an attribution taken from the rect makes the sweep agree with itself.
  Two of #108's passes were thrown away for want of it, and neither failed loudly — both
  returned real drop-downs of Fiji's, each filed under a neighbour's name, with plausible
  sizes and a full table. A rect cannot do this job for a second reason either: the `#32768`
  window is **recycled**, so the next drop-down along arrives on the same hwnd.
- **A synthetic click DOES work — on a window you own — and refusing to click is the part
  that matters.** `SC_KEYMENU` is the only *message* that opens a menu-bar drop-down, and
  that made "the gesture" look unreachable for four tickets, so every probe case was
  keyboard-opened while every Fiji reading was somebody's finger. `SendInput` with
  `MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK` closes that gap in twenty lines (normalise
  against `SM_CXVIRTUALSCREEN`, not the primary's width — this desktop is 5120 wide), and the
  answer was that the gesture changes nothing. The discipline is the guard, not the click:
  `WindowFromPoint` first and **refuse unless the point is your own window**, because the
  always-on-top browser owns that pixel and the alternative is delivering a real click into
  somebody's real application. It fired on the first attempt. Name the window you found in the
  refusal, or "refused" reads as a bug in the probe rather than as the hazard doing its job.
- **Technique 5 reaches a *placement* rule too, and `TPMPARAMS.rcExclude` is the door.**
  `TrackPopupMenuEx` will position a real popup against a rectangle you nominate, with no menu
  bar and no gesture — which is how #108 reproduced Fiji's drop-down `x` exactly and then
  showed, with the same call and **no** exclude rect, that the exclusion was the cause. Two
  cautions, both of which a careless reading takes: it clamps `y` to the **work area** where a
  menu-bar drop-down clamps to the **monitor** (48 px apart here), and it excludes *always*
  where menu-bar tracking excludes only when out of room. So it is evidence about *what* the
  move is and not *when* Windows makes it — split the claim, as §5 says, or the half it cannot
  reach gets quoted as measured.
- **Print the shortfall as a number, not as arithmetic the reader has to do.** A round that
  reported `Help 3 popups` where the tree has ten said nothing else, and the seven missing
  popups had to be worked out afterwards from the inventory. `3 popups of 10` plus a named
  reason per unreached subject is the same information at the moment it can still be acted
  on. Same rule as the separator filter below: a walk that drops something should say what.

The finding that justified the whole detour: **GDI's grid-fitted advances for
Arial are byte-for-byte Java2D's**, so "what ij1 draws" and "what Windows lays
out" are one target. Watch `lfHeight` — negative is the em size, positive is the
cell height, and `+15` returns Java2D's *12 px* advances, which is an easy way to
measure the wrong thing convincingly.

- **A launch that needs an image is not a launch that needs a person.** The ROI popup
  (#104) hangs off an `ImageCanvas`, which is why `command_inventory.js` — whose header
  promises it *"touches no image"* — cannot reach it. It still measured AFK in one launch:
  `new ImageCanvas(imp)` reads only the image's dimensions, so a canvas needs no window, and
  the method that builds the popup is package-private with a private field behind it, both
  reachable by reflection. Show **one** image only where the measurement needs a front
  window to differ from the canvas's, and **close nothing** — `ImageWindow.close()` writes
  `image.loc` back to the preferences file, which is a different exit from the one `halt(0)`
  governs.
- **A `CommandListener` is a probe inside `Executer`, and returning null makes it a
  non-destructive one.** Registered through `Executer.addCommandListener`, it runs at the top
  of `Executer.run` on the Executer's own thread — the one `new Executer(cmd, imp)` put `imp`
  on via `setTempCurrentImage(thread, imp)` — so `WindowManager.getCurrentImage()` read from
  inside it is exactly the image the command was about to use. Return `null` and the command
  never runs: no dialog, no pixels touched, no preference written. That is how *"which image
  does a click on this row act on"* became a measurement with a control instead of a source
  deduction, and the control is the part that matters — dispatch the same canvas's *other*
  popup and check it answers differently.

### 5. Drive the listener, when the input cannot be faked

Some behaviour only fires on an event you cannot cause: a **drag** needs a real mouse
holding a real payload, and nothing a Nashorn script does inside the JVM will produce
one. That looks like a wall, and it is not — the *rule* can be driven even when the
*gesture* cannot.

`java.awt.dnd.DropTargetDragEvent` takes a public `DropTargetContext` and a `Point`.
So `tools/dragdrop_rule.js` reads ij1's own listener off the `DropTarget` by reflection
(`DropTarget.dtListener`, private), constructs an event on each of the three surfaces'
own contexts, and calls `dragOver` directly — then reads back both the private flag it
set and the status string it wrote. Walking `loc.x` upward until the answer flips turns
a source reading into a boundary: **585 on all three surfaces.**

Three things that make this evidence rather than a re-implementation:

- **Drive the *real* object, never a copy.** The listener came off the live
  `DropTarget`, so what ran is the class Fiji installed, at its own version, with its
  own state. A hand-built `new DragAndDrop()` would have measured the source you were
  trying to check.
- **Find the boundary, not a sample.** One location that agrees proves little; the two
  either side of the flip pin the comparison operator itself. That is what showed the
  test is `<=` and not `<`.
- **Read two outputs per input.** The flag *and* the status string. They agreed at every
  sample, which is what lets either one be trusted later — the same "sample a change
  with a control" rule technique 1 states, applied to one call instead of a loop.

And be exact about what stays a reading. Here it is AWT's choice of *which coordinate
space* it hands `getLocation()` — the rule's answer given a location is measured, the
provenance of the location is not. Saying which half is which is the whole value; a
write-up that called the result "measured" without splitting it would be claiming the
part this cannot reach. See [`drag-and-drop.md`](../wayfinder/drag-and-drop.md) §2, and
§7 for the residue.

**And a listener that CANCELS turns an effect into a resolution.** The variant worth
knowing separately, because it measures a different thing: ij1's `CommandListener` is
handed the command `Executer.run` is about to dispatch and **aborts the dispatch by
returning null** (`Executer.java:57-62`). So `tools/repeat_reference.js` reads what a
click resolves to — thirteen cases in one launch — and nothing runs. Three payoffs, and
the second is the one to reach for:

- **No side effects to undo.** No image opens, no window moves, no preference is
  written, so the cases need no reset between them and the run needs no fixture.
- **It reaches cases that are otherwise unmeasurable AFK.** `IJ.run("Repeat Command")`
  ends in `IJ.error(…)`, a **modal dialog** on a live instance — i.e. a hung launch with
  no operator to dismiss it. Cancelled before it opens, the answer is one row of a
  table. Any command whose failure path is a dialog is in this class.
- **A label nothing can claim becomes a control.** ij1 records `previousCommand` before
  any lookup, so a probe string can be planted through the real door and read back,
  which is a value no real command could have produced.

What it cannot see is a case that never reaches the listener at all — and say so, because
that reading is a **silence**, indistinguishable from a broken probe unless a control
fires in the same run. `A_fresh` (a repeat with nothing to repeat) returns at `:55-56`
before the listeners, so the absence of a fire *is* the measurement, and the control two
lines later is what makes it one.

**Where nothing in a probe shows a window, run it twice: Fiji and stock ij1, for free.**
Technique 1's stock comparison usually costs a second install; a listener probe costs a
second command line, because `jjs -cp <the ij jar> probe.js` is the same script in a JVM
with none of Fiji's patches or plugins. Commit both outputs and assert the difference: the
cells that differ should be nameable in advance (a row only Fiji supplies, a listener only
Fiji installs, an instance only a GUI has), and anything else is Fiji's doing and is the
finding. The stock pass is also where a probe's own bugs are cheap — two of this one's were
caught there, before the Fiji launch was spent.

### 6. Write the collaborator, when the subject is a *mechanism*

Techniques 1-3 run ij1's code and read what came out. That does not work when the thing
being measured is a **mechanism** — a class whose whole behaviour is decided by what its
collaborator declares. `ij.plugin.filter.PlugInFilterRunner` is the case
([#106](https://github.com/aseeber/PyFiji/issues/106)): everything it does turns on the
twenty capability bits `PlugInFilter.setup()` returns, and PyFiji's four transcribed filters
return five distinct words between them. Driving the runner through them leaves most of its
routing unreached and mixes two questions — *is the routing right* and *is the filter right*.

**Nashorn implements a Java interface from an object literal**, so under technique 3's `jjs`
you can hand ij1 a collaborator you wrote:

```js
var filter = new PlugInFilter() {
    setup: function (arg, imp) { steps.push(["setup", arg]); return FLAGS; },
    run:   function (ip)       { steps.push(["run", describe(ip)]); }
};
new PlugInFilterRunner(filter, "Probe", "");     // the real runner, driven
```

`FLAGS` becomes a swept parameter and the filter becomes the **recorder**. Two things follow
that no other technique gives:

* **Every branch is reachable from one specimen set.** `CONVERT_TO_FLOAT`,
  `STACK_REQUIRED`, `FINAL_PROCESSING` and `NO_UNDO_RESET` are measured even though no
  transcribed filter sets them.
* **The observable is the call sequence**, which is the only observable a mechanism has.
  Nothing on screen distinguishes *"ran once per slice"* from *"ran once"*, and no scalar
  column does either, so the reference records what was called, in order, with the roi, mask
  and snapshot that were on the processor at each call.

Then write the **same** collaborator in Python against PyFiji's mechanism, so the synthetic
one is the test double on both sides. That is what turns a branch nothing reaches into a
branch discriminated cell by cell, rather than code that exists because the source has it —
`CONTEXT.md`'s fifteenth caution, avoided rather than apologised for.

`ExtendedPlugInFilter` works the same way: add `showDialog` and `setNPasses` to the literal
and the runner calls them. Its return value **replaces** the flags, which is measurable and
would not be guessable.

Two limits. The interface's methods have to be implementable from JS — a method wanting a
Java array or an inner class is awkward — and a package-private static (`MaximumFinder`'s
`outputTypeNames`) is unreadable as a property and needs `getDeclaredField` +
`setAccessible`. Both are cheaper than the alternative.

### 7. Ask the JVM, not the source, when the question is *where did that go*

Technique 4 is *ask Windows, not Java*, for a question Java has no accessor for. This is its
sibling one layer in: a question **ij1's source cannot answer** because the answer is a runtime
value, and the JVM can, because the JVM is what performed the operation.

[#176](https://github.com/aseeber/PyFiji/issues/176) is the worked case. `tools/outside_jvm.py`
derives the rows whose effect leaves the JVM from five named APIs and declares a **fifth door out
of reach**: a write to a file outside the working directory, on the grounds that every writer in
ij1 greps alike and only the destination differs. True, and the conclusion does not follow twice
over. The *destination's expression* is greppable — `IJ.getDirectory` has fourteen literal keys
— and, more to the point, **`SecurityManager.checkWrite(String)` is handed the path**. #156 had
tried a `SecurityManager` for the *process* door, seen `checkExec(cmd=rundll32)` and generalised
that *"the JVM's only hook names the door and never the destination"*. `checkExec` gets a command
line because that is all a command line is. Ask about a file and you get a file.

The shape, and it is now `tools/command_effects.js` under `PYFIJI_CEF_WRITES=1`:

```java
public class PyFijiWriteRecorder extends SecurityManager {
    public static final java.util.Vector LOG = new java.util.Vector();
    public static volatile boolean armed = false;
    public void checkPermission(java.security.Permission p) { }          // permit everything
    public void checkPermission(java.security.Permission p, Object c) { }
    public void checkRead(String f) { }                                  // every jar entry
    public void checkWrite(String f) { if (armed) LOG.addElement(...); }
}
```

**Five things it takes, and four of them are only findable by trying.**

* **The recorder must be a real Java class, and javassist is already on Fiji's classpath.**
  `Java.extend(java.lang.SecurityManager)` installs and then dies on the first check with
  `ClassCircularityError: java/lang/invoke/MethodHandle` — an adapter dispatch needs
  MethodHandle, loading MethodHandle needs a permission check, the check needs the adapter.
  Warming every override before installing *does* fix that, measured, and it fixes the wrong
  problem: an adapter puts a **JS call on every permission check the JVM makes, from every
  thread**, which is a Nashorn re-entrancy hazard and an unbounded per-row cost. `javassist`
  compiles the class from source at run time because `ij1-patcher` uses it in every launch; `asm`
  is there too.
* **`checkPermission` must be overridden in BOTH arities.** The two-argument form's default
  implementation consults the `AccessControlContext` rather than calling the one-argument form, so
  leaving it out means the real policy decides — and with a manager installed and no
  `-Djava.security.policy`, the real policy denies almost everything.
* **Override `checkRead` too, to nothing.** It is the check the class loader makes on every jar
  entry; leaving it to the default routes thousands of calls per row through `checkPermission` for
  a result nobody reads.
* **The manager is geometrically transparent, and that has to be measured rather than assumed.**
  Under a `SecurityManager` AWT adds a warning banner to any window whose caller lacks
  `AWTPermission("showWindowWithoutWarningBanner")` — which is the *other* permission #156 saw
  — and a banner moves every geometry reference in this repo. With `checkPermission` empty,
  `checkTopLevelWindow` returns true, `getWarningString()` stays null, and a shown `Frame` measures
  the same bounds, insets and child bounds either way. The census records ij1's own main window
  either side of the install so the control is in the committed table rather than in this
  paragraph.
* **A gate is not an effect**, and this is the one that changed an answer. `checkWrite` fires
  whenever something **asks** to write: `java.io.File.canWrite()` asks, and so do
  `createTempFile`, `setWritable` and `setReadOnly`. `getClassContext()` is *protected* on
  `SecurityManager`, so the generated subclass can name its own caller and the two separate —
  a `java.io.FileOutputStream`, a `java.io.RandomAccessFile` or a `sun.nio.fs.*` frame is bytes
  going to disk, and a bare `java.io.File` frame is that class being asked a question or told to
  change a path. Measured incidentally: a `RandomAccessFile` opened `"r"` produces **no event at
  all**, which is an arm ruling arriving as a measurement.

**Attribution is by thread, and it is free.** `runCommand` names the command's thread `Run$_cef`
and blocks `main` in `th.join` for the whole command, so a write recorded on `main` inside the
armed window would be the harness's and the check says so. Anything the EDT does on the command's
behalf is inside the window and correctly the row's.

The general form is worth having beyond writes. The same manager sees `checkConnect(host, port)`,
`checkExec`, `checkDelete`, `checkPropertyAccess` and `checkExit` — so a question of the form
*which rows reach X* has a runtime oracle wherever `X` has a `SecurityManager` hook, and it does
not care what the source looks like. What it cannot see is anything that does not go through the
Java library: native code, and a child process's own writes.

## Two locks, and what may run beside what

Two agents can measure at once. What they cannot do is share a **singleton**, and there are
exactly two of those — held by different things, so they are a *set* per instrument rather than a
bucket. `python tools/fiji_locks.py --census` is the live answer; the shape is:

| lock | what it protects | who holds it |
| --- | --- | --- |
| `fiji-session` | a running Fiji's own singletons: `IJ_Prefs.txt`, the `build/` path a script hardcodes, `WindowManager`'s current image | every `--launch`: **29** instruments |
| `desktop` | the pointer and the screen. A shown `QMenu` takes a **mouse grab**; a driven Fiji menu takes the pointer; a capture reads whatever is on top | **9** instruments |
| neither | nothing shared. `jjs` references, offline surveys | the rest |

**Read the counts off `--census`, not off this table.** It grew by two the moment
[#161](https://github.com/aseeber/PyFiji/issues/161) made the population derived: the rule used to be
*every `*.js` plus the `*.py` files named in `DESKTOP`*, which left out `prefs_isolation.py` and
`launch_forms.py` — the two Python files that take `Lock("fiji-session")` and launch Fiji.

**If you already have a Fiji open, the launch is still yours.**
[#162](https://github.com/aseeber/PyFiji/issues/162) measured the case the mechanism above makes you
worry about: `SingleInstanceArgument.supports()` really does send a launch's arguments over RMI before
deciding whether it supports them, and `--allow-multiple` really does not stop it — but an
**interactive** Fiji, one started with no `--run`, never registers the stub that names an address, so
there is nothing for the send to reach. Two conditions, one with a stale stub present and one with
every stub shelved: the launch ran in its own JVM, from its own directory, with its own preferences,
both times. The stub is written by a `--run` launch, and a `--run` launch is what the pid lock already
serialises — so `--launch` **notes** a running Fiji and does not refuse. What the note is really for is
the screen: two Fiji windows will be up, so treat anything that captures as desktop work whatever
produced it.

**And the census now carries a second reading beside the declared one.** `needs_session()` is what an
instrument's header says; `measured_need()` is what happened when it was run *without* a session
(`session_witness.py --sweep`, committed to `docs/wayfinder/session-need.tsv`). `--census` prints the
measured outcome in brackets. **Three instruments book a session their committed reading did not
need** — `convert_reference.js`, `slice_reference.js`, `tiff_reference.js`, all `reproduced` — and
`fiji_locks.declared_but_not_needed()` lists them so a queue can skip them. Their headers stay:
moving one to `jjs` would re-attribute a committed table to a technique it was not taken with. Two
more are `partial`, which is the interesting shape — part of what they measure is ij1's and part is
Fiji's, in one file, and a lock is per process.

**Four instruments hold both** — `menubar_fiji.js`, `menupopup_fiji.js`, `roi_popup_reference.js`
and `menutree.py --drive` — because they open a real menu *inside* a running Fiji. That is the
whole reason the model is a set: a one-bucket census files them under `desktop` and then says a
Fiji-side sweep may run beside them, which is the collision it was written to prevent.

So, concretely: a `jjs` reference runs beside anything. A `jjs` reference and a Qt-popup round run
together. Two Qt-popup rounds do not. Two Fiji-side sweeps do not. A Fiji-side sweep and a
Qt-popup round share no lock but do share a screen, so treat a capture as desktop work whatever
produced it.

`tools/fiji_locks.py` is the implementation and it is one implementation, not twenty-seven: the
lock lives at the **launcher**, which no instrument can bypass, and `--check` fails on any raw
`ImageJ-win64.exe` command line left in the repo so the bypass cannot be re-introduced by
copy-paste. The lock is `O_CREAT|O_EXCL` carrying the holder's **pid**, and a stale one is a
message rather than a wait — #61's prescription, which until #149 existed in
`tools/native_filedialog.py` and nowhere else.

Two defences, deliberately, because they fail differently: the lock makes a second run **refuse**,
and `PYFIJI_RUN_DIR` — a per-run output directory under `build/runs/<lock>-<pid>/` — makes a second
run that somehow started **harmless**. A `-D` cannot carry that path (the launcher swallows one
whose value is absolute), so it travels in the environment, which passes through untouched.

### A working directory chooses the preferences file (#149)

`ij/Prefs.java:411-419` opens `getPrefsDir()` with `// look in current directory`: if
`cwd/IJ_Prefs.txt` exists it becomes **the** preferences file, and the ImageJ directory
(`:421-428`) and `~/.imagej` (`:431-437`) are only reached when it does not.
**Measured, under `jjs` and under a real launch, both arms:** the door holds, and the launcher
preserves the caller's working directory. `docs/wayfinder/prefs-isolation.tsv`;
`python tools/prefs_isolation.py --compare` re-takes the six `jjs` cells in four seconds.

So a Fiji-side agent gets its own preferences by **running from its own directory**:

```
mkdir build/agent-<name> && cp ~/.imagej/IJ_Prefs.txt build/agent-<name>/
.venv/Scripts/python.exe tools/fiji_locks.py --launch tools/<script>.js --cwd build/agent-<name>
```

`Prefs.getCustomPrefsPath()` is the one-call witness that it worked: it is assigned only on the
cwd and ImageJ-directory rungs (`:418`, `:427`) and stays **null** on the home rung. An instrument
that depends on preferences should read it and say which file it used.

Three cautions, all of them measured rather than reasoned:

- **The same mechanism is a footgun.** `F:\PyFiji` is the working directory of every `python
  tools/…` line in this repo, so a stray `IJ_Prefs.txt` at the repo root would silently become the
  file every instrument reads — and #89's byte-order finding would move under it with nothing to
  see. `prefs_isolation.py --check` fails if one appears there or in the Fiji directory.
- **Never plant one in the Fiji directory.** That is rung 2, and `loadPreferences()`
  (`Prefs.java:463-476`) **deletes** `<ImageJDir>/IJ_Prefs.txt` after reading it whenever the rung
  that won was a different directory. A file planted there is a file ij1 may remove.
- **This does not make the Fiji-side queue parallel by itself.** Preferences were one of the
  session's shared singletons; `PYFIJI_RUN_DIR` is another; `WindowManager` is per JVM and never
  was shared. What is left is the desktop, and that is the second lock.

**Three things a launch hands over, and every one of them was assumed rather than read back.**
[#185](https://github.com/aseeber/PyFiji/issues/185) needed to tell one launch which specimen it
was driving, which meant passing a second environment variable, which is how all three surfaced.
They are not about this instrument; they are about the handover.

- **A default that works is indistinguishable from a value that arrived.**
  `fiji_locks.launch` built the child environment, printed it, and passed no `env=` to
  `subprocess.run` — so `PYFIJI_RUN_DIR` reached **nothing** for as long as it existed, and every
  instrument launched that way silently took its own fallback path. `command_effects.js`'s
  fallback is the shared `build/cef` that #61 introduced the run directory to retire, so #61's
  *second* defence — *"the per-run directory makes a second run that somehow started
  harmless"* — was never armed, while the file's own configuration block described it in the
  present tense. The lock was doing all the work alone. The fix is two-sided and neither half is
  the code change: **the receiver echoes what it received** into its own env table
  (`PYFIJI_RUN_DIR as received`), and **the sender checks that the directory it handed over got
  written to** (`--launch` now says so when it is empty).
- **The canonical path is the least cross-checked one.** Three places in this repo launch Fiji
  with an environment. `prefs_isolation.py:145` and `launch_forms.py:160` both pass `env=`
  correctly; the one that dropped it is `fiji_locks.launch` — the wrapper every docstring, this
  document and map #140's Notes tell you to use. A convenience wrapper is where a defect hides
  longest, precisely because its callers stop looking at what it does.
- **A mode selected by the presence of a file never turns itself off.** `command_effects.js`
  takes a re-drive branch when `build/rd155/redrive.txt` exists, and that path is outside the run
  directory, so #155's plan was still sitting there three days later. The first two-launch smoke
  entered the re-drive, skipped all 92 rows as already driven, halted, and swept nothing — with
  nothing in the log that reads as wrong. One launch, and the only reason it was noticed is that
  the table it should have written was missing. A mode switch keyed on a file needs the *other*
  mode's arguments to contradict it, which is what the refusal there does now.

**And nothing inside a reset may be unbounded, because a reset is outside the per-command
timeout.** This document already says that about `EventQueue.invokeAndWait`; #185 paid two launches
to learn that the unbounded call is usually in the **callee**, not in your own code.
`closeEverything` calls each window's own `close()` so ij1 can clear its singleton — and
`ContrastAdjuster.close()` ends in a `synchronized(this) { notify(); }` handshake with the
plugin's own worker thread, `Window.dispose()` off the EDT is itself an `invokeAndWait`, and
`ColorPicker.close()` notifies whatever `IJEventListener`s this install has registered. One of
those blocks, intermittently. Twice the launch sat idle until it was killed, with no exception, no
timeout, and a log whose last line was a row that had *succeeded*.

The fix is not to understand the callee. It is to **call it on a daemon thread with a bounded
join, abandon the thread if it does not return, and record the abandonment as a number** — which
turns a dead launch into a measurement with a named flaw. `closeBounded` does that and
`command-effects-env.tsv` carries the count per launch, so a reader can see whether the two
launches stalled symmetrically. A stall costs the cleanliness of the *next* row's precondition,
which is exactly the thing two symmetric launches were supposed to remove, so the count is not a
footnote.

## Reference pixels

Three kinds — **widget** (a real ij1 component painted into a `BufferedImage`;
components yes, assembled windows no), **renderer** (Java2D driven through `jjs`)
and **platform** (what Windows itself draws). [`CONTEXT.md`](../../CONTEXT.md)
describes all three, along with the rungs *below* asking the real application —
ask a person, ask it for a bigger surface, then a probe of our own — plus one that
sits *above* them all where it exists: **the data's own record**, written by
whatever produced it (`zstack_index.csv`'s per-file `mean` and `max` settled 68
files without Fiji or Python being the judge). And the eighty-six standing cautions that
attach to them.

One of those is worth carrying into any capture work rather than being looked up: **for
every layer a harness substitutes, name what the substitution can no longer witness.**
`command_survey.precondition` installs a stand-in show listener because the suite puts no
window on anyone's screen — and that made `Cardio (RGB DICOM)`'s whole observable cell
match Fiji's for three tickets while nothing in PyFiji could draw the image at all
(the thirty-fifth caution, [#63](https://github.com/aseeber/PyFiji/issues/63)).

Two rules worth carrying in before reading it:

- **A reference asset nobody diffs against is not evidence.**
  `toolbar-fiji-609x31.png` sat in the repo unused for a whole ticket. The first
  session to compare against it found **two bugs in ten minutes**; the second,
  diffing the whole strip instead of the triangles, found **three more**.
- **Diff per region, reporting mass, centroid and ink extent** — never a
  difference count, which reports all 20 toolbar slots as different and hides
  everything.
- **Against an antialiased widget reference, assert the solid mask and pin the
  fringe.** Java2D and Qt agree on coverage-1 pixels and disagree on the partial
  ones, so whole-tile equality never passes and a numeric tolerance passes anything.
  The play-pause icon (#38) is asserted on *every* solid pixel, the ink extent and
  the non-white count — all exact — with the leftover fringe recorded as a pinned
  number (14 pixels at delta 2 for the triangle, 22 at delta 1 for the bars) that a
  regression has to move. And **when the residual is large, say so in the test's
  name**: the slider letters do not match at all, because they are glyphs, and
  `test_the_slider_letters_do_not_match_and_this_is_by_how_much` records the gap
  instead of loosening until it passes.

`tools/toolbar_diff.py`, `tools/text_diff.py`, `tools/menuband.py` and
`tools/menupopup.py` make each comparison a command rather than an act of
archaeology.

## Redaction

**Nothing committed names anybody's machine**, and
[`tools/redaction_sweep.py`](../../tools/redaction_sweep.py) is the check —
`python tools/redaction_sweep.py --check`, also run by `tests/test_redaction.py`. Its
surface is `git ls-files --cached --others --exclude-standard`: everything that would go
into a commit, which is deliberately wider than the file the current ticket wrote.

**The private specimen folder's location is a pointer, not a path.**
`PYFIJI_FIXTURE_DIR` in the environment, or one line in a gitignored `fixture.local` at
the repo root; [`tools/fixture.py`](../../tools/fixture.py) resolves both and every
caller skips through `fixture.absent()` when neither is set. The Nashorn generators read
the same two doors and throw before Fiji opens anything. `fixture.local` is the one place
in the tree a path may be written down, and it is ignored for exactly that reason.

Four things that make the sweep work, three of them learned by getting it wrong:

- **A sweep that only sees freshly generated TSVs certifies one file and gets quoted as
  having certified the repo.** Ten committed source files and five references carried an
  absolute path under one teammate's home directory for four tickets. Not one was a fresh
  TSV, so not one was ever looked at.
- **`grep -I` silently skips a file with a NUL byte, and reports
  `Binary file … matches` where a hit belongs.** `tools/slice_reference.js` holds four
  control bytes in its PNM header specimens, so its leak was invisible to every grep ever
  run here — the walk's filter became a silence in the output for the second time in one
  ticket. Read bytes in Python and **assert the unread set is empty**, or the next such
  file drops out the same way.
- **A UNC pattern over *source* is 34-for-34 false.** In source a doubled backslash is an
  escape, and this tree discusses `\\n`, `\\uXXXX`, `\\s+`, `\\Clear`, `\\Display1` and
  `C\\:\\\\Users` constantly. The distinction is drawable over a runtime *value*, which
  is where `command_effects.js` draws it and why the rule is right there and wrong in a
  source sweep. Same for case: `IJ.getDir("downloads")` is ij1's own API, so
  case-insensitivity cost eleven false hits before the pattern was measured.
- **Name the class, not the incident, and fire every pattern at a planted line.**
  `Users/<one teammate>` would have caught all fifteen and let the next teammate through,
  so the pattern is any Windows user directory. And a redaction check's real failure mode
  is being green because the regex never matches anything — so the terms are assembled
  from halves (`"And" + "rew"`), the sweep is inside its own surface, there is no
  exemption list, and each pattern has a test that plants a line for it.
- **Redact *inside* a structured value's fields, not across its whole line** (#155).
  `command_effects.js`'s `path()` collapses a `<home>` subpath, or anything still absolute
  after the known roots are named, **to the end of its line** — which is the right rule for
  a Log line and the wrong one for a value with syntax. Committing recorded ij1 macros
  turned `//setThreshold(51, 199);` into a bare `<elsewhere>`, because `//s` matches the
  UNC pattern at the start of a line: the method name and the closing `");` went with the
  path that was not there. `redactMacroLine` splits on `"`, redacts the odd parts, and falls
  back to redacting the whole line when the quotes do not balance — the same `path()` over
  the same argument text, with the collapse confined to the literal it belongs in. The
  general rule: a redaction that eats to a line boundary needs the *field* boundary instead
  as soon as the line has one, and failing towards more redaction (the unbalanced case) is
  the direction to fail in.

## Claims about PyFiji's own refusals

**No committed file may say a row waits on a mechanism PyFiji has already built**, and
[`tools/claim_audit.py`](../../tools/claim_audit.py) is the check —
`python tools/claim_audit.py --check`, also run by `tests/test_claim_audit.py`. Same
surface as the redaction sweep, and the same three habits that make that one work: the
tool is inside its own surface, its triggers are assembled from halves, and every rule is
fired at planted prose in both directions.

It exists because [#96](https://github.com/aseeber/PyFiji/issues/96)'s closing sweep found
seven files pointing a reader at an answer that had already moved, and **nothing enforced
it** — what caught two of the nine was a test that happened to assert on a refusal string.
Three things that shaped it, and the first is the one worth carrying to the next check:

- **Check the predicate, not the symptom.** *"names a closed ticket"* is 4633 sites and
  nearly all correct, because attribution is the dominant idiom here. *"waits on `X`"* is
  thirty, and the tree can evaluate it. `CONTEXT.md`'s eighty-fifth caution.
- **The live table is the owner; prose is a copy.** `executer.MECHANISM_GAPS` and
  `OPEN_SAMPLES_GAPS` are asked first and the transcription index second, so the rule needs
  no allowlist — the day a row genuinely waits on a built class, the table says so and the
  rule falls silent by itself. **The fix for a finding is usually to delete the
  restatement**, not to correct it (the eighty-sixth caution).
- **What it cannot see is printed every run.** It never consults issue state at all — the
  three shapes are argued in the tool's own docstring — and the deferrals no offline rule
  can resolve are counted against `TRIAGE_CEILING` rather than dropped, so a widening shows
  in a diff. One of the three defects the ticket named lands in that pane and in no gate,
  which the tool says out loud rather than rounding up to a pass.

### Built-versus-refused has one predicate, and progress is not an expected value (#168)

**`command_survey.is_built(factory, label)` is the only test for "does a click on this label
run something".** Exactly two tools have ever split the registry that way and the second
hand-rolled it as `COMMANDS[label][0] is not NotBuilt`, so a row refusing with
`NeedsMechanism` counted as built — [#141](https://github.com/aseeber/PyFiji/issues/141)'s
finding, fixed in the first tool and left standing in the second for two tickets. The class
is not enough and has not been since #141: `is_built` asks the class and *then* the module's
`BUILT_LABELS`, and that second rung is the one that answers for one of `File ▸ Import`'s
twelve (`URL...`, `url_opener` registering 38 labels through two doors). It agrees with the
class-level answer today by coincidence — the day an arm is registered before it is built,
the class-level half calls it built — so a hand-rolled version is not a simpler form of the
test but a different question with the same answer.

**And do not type a progress figure into an instrument.** Two of that tool's three
mismatches were `built == ["Image Sequence..."]` and `refused == 11` — correct when #41 wrote
them, falsified by rows *landing* rather than by anything breaking. The reference is a
measurement of Fiji, and Fiji has no opinion about how much of PyFiji is built, so those were
the one claim in the pane that nothing on the other side of the comparison could settle. Ask
*whose answer is this?* before an expected value goes in; print what a build ticket is
supposed to move. `CONTEXT.md`'s hundred-and-fourteenth caution, which also carries the
third mismatch — a comparison against 53 rows where 41 of them were replayed out of the file
they were compared against, so losing them looked like a regression and was not.

**The reason it stayed red for three weeks is worth its own habit: nothing enumerates the
instruments.** Measured while resolving #168 — **31** of `tools/*.py` take a `--check`; 28
answer a bare one and all 28 are green, the other three refusing for a stated reason (a
required `--ijpath`, a required `--specimens`, an `h5py` the venv has not got); and exactly
**five** of the 31 had their `--check` driven from the suite (`command_effects_join`,
`empty_cells`, `launch_forms`, `menutree`, `outside_jvm`), with a sixth test asserting that
the *string* `--check` occurs in a hook's source, which is not a run. That sweep is a scratch script and not a standing
check, so when a tool's `--check` matters to a ticket, run it — and if you add one, give it a
test that runs it, or it can only ever be green on the day somebody types its name.

### What a row sends is not what it is called, and the widget is the oracle (#169)

**Never ask a menu row's `label` what a click does; ask what the row *sends*.** ij1 builds its
`Executer` from `ActionEvent.getActionCommand()` (`ImageJ.java:358` reads it, `:383` is
`new Executer(cmd, imp)`), and AWT returns the label only when nothing set one. Exactly one
author sets one: `Menus.addExample` puts the script's *filename* there (`:406-411`). So on **85**
rows the dispatch key is not the label, `ui/main_window.py` has sent the right one since #70
(`item.action_command or item.label`, then `act.setData(command)`), and
`tools/command_survey.sends(row)` is the reference's end of it.

Three habits, and each was learnt the expensive way.

- **A `QAction`'s `data()` is the measurement, not its `text()`.** `--pane pyfiji` already reads
  `act.data()`; anything that walks the tree and reads the label is asking a different question
  and will not notice. Same rule for `ImageCanvas.addRoiPopupMenu`, where three of eight rows
  send a command their label is not.
- **Trigger the widget rather than reasoning about the wire.** `act.trigger()` against a
  patched sink is two lines and answers *"does this row do anything"* directly. Reading the
  connection logic instead is how **126** answered-but-inert rows went unnoticed:
  `executer.answers(cmd)` says yes and `_connect_command` never connected them, and no ratchet
  in the repo compared those two facts because they live on different sides of the widget.
  Offscreen (`QT_QPA_PLATFORM=offscreen`) is fine for this — it is a signal question, not a
  font question. **[#198](https://github.com/aseeber/PyFiji/issues/198) made it standing**, and
  three things about that are worth copying:
  - **The two facts became one row's two columns.** `command_survey.tree_rows` carries
    `registered` (the command layer) beside `connected` (the widget), and
    `inert_rows` is the comparison. Two facts nothing compares are two facts that will drift.
  - **The sink is derived from the wiring, not guessed.** `command_survey.TRIGGER_SINKS` names
    the two methods every `triggered.connect` in `ui/main_window.py` lands in, and a test pins
    the count of connect sites at three — because a fourth destination would make a
    correctly-wired row read as *inert*, and a false positive is how a ratchet gets turned off
    rather than fixed.
  - **A trigger has side effects, so put the widget back.** `trigger()` on a checkable action
    flips its state and emits `toggled`, which for `Autorun Examples` writes
    `Prefs.autoRunExamples`; `_reaches_a_sink` sets it back, which emits again with the original
    value. A survey that left the nine `Image ▸ Type` rows ticked differently from the user's
    tree would be an instrument reporting on itself.
- **Where a lookup's key differs from the subject's key, the lookup returns another subject's
  answer — and that reads as agreement.** `command-inventory.tsv`'s `entry` column is
  `Menus.getCommands().get(label)`, so six rows carry a target that belongs to a row they share
  a label with, and a second reference that copies the same key agrees with the first by
  committing the same defect. `CONTEXT.md`'s hundred-and-fifteenth caution, ADR 0018's #169
  addendum.

### A sweep that asserts an absence owes a count of what it *read* (#170)

**`assert cm is None or cm.group(1) not in want` is a test that passes hardest when the parse
fails.** `tests/test_bridge_rows.py` established that 49 SciJava classes appear in no annotation
index anywhere in the install, over 131 index files and 2418 entries, and every one of those
numbers was true. The claim was still false: the sweep matched `{[^{}]*}` — a brace group with no
nested brace — and a SciJava index entry is `{"class": ..., "values": {...}}`, so all 2421
matches were the inner `values` object, **0 of them carried a `class` key**, and the half of the
assertion that was the claim never once evaluated. Read with `json.JSONDecoder().raw_decode` in a
loop, the same files name all 52 classes and their menu paths.

Three habits, and the first one is nearly free.

- **Count the rows your predicate *reached*, not the rows you looped over.** `files > 100 and
  entries > 2000` looks like a coverage guard and is not one: both numbers grow with the
  population and neither touches whether the field being tested was ever found. Assert
  `with_class > 0` beside `entries > 2000` and the defect is a red exit on the first run. The
  general form: **for every field an assertion reads, assert that field was present somewhere.**
- **A regex is the wrong tool for a nested format, and the failure is silent by construction.**
  `[^{}]*` cannot express nesting, so it does not *fail* on nested input — it matches the
  innermost object and hands you something plausible. JSON, XML and Java generics all have this
  shape. Use the parser; `raw_decode` in a `while` loop handles a stream of concatenated objects,
  which is what SciJava writes.
- **An absence measured once is a claim with a date on it.** *"No second opinion exists for these
  rows"* licensed `install_drift.py` and ADR 0017 to stop looking, so when three rows arrived
  through exactly that door on 2026-08-01 nothing reported it for three weeks and the committed
  table and PyFiji's tree agreed with each other while both disagreed with the install. Where a
  sweep's answer becomes a reason not to build a check, the sweep is load-bearing: give it a
  test that fails if its own method stops working. #195 is the general case — a named absence
  that never raises is invisible to every ratchet. **Closed for this one by
  [#199](https://github.com/aseeber/PyFiji/issues/199)**, and the shape of the fix is the
  transferable part: the sweep's clause now names the count of what it read
  (`scijava_index.findings`' `blind:`), so an index key that gets renamed is a red exit rather
  than a quiet zero. A sweep asserting an absence owes a count; a sweep whose absence licensed
  somebody to stop looking owes that count *as a clause*.

## Claims about ij1's shape, and why a count in prose is not one of them

**A number written about ij1 has no oracle inside this repository**, and
[#152](https://github.com/aseeber/PyFiji/issues/152) is what that costs: *"ij1 has ~40 `Roi`
subclasses"* stood in **eight** files for a year. It has eleven. Nothing was red, because nothing
here evaluates to 11 — the same asymmetry the claim audit above hits for refusals, applied to
counts (`CONTEXT.md`'s hundred-and-thirty-first caution).

[`tools/class_census.py`](../../tools/class_census.py) closes it for the class hierarchy:

    python tools/class_census.py                          # the report
    python tools/class_census.py --check                   # offline: the pinned claims
    python tools/class_census.py --check --ijpath <inst>   # and the provenance proof
    python tools/class_census.py --write --ijpath <inst>   # regenerate the census

It parses `ij-1.54p.jar`'s class files in **pure Python** — `super_class` and `interfaces` are
two `u2` arrays behind the constant pool — and commits 469 rows. So the two questions
`Class.isAssignableFrom` answers under a running Fiji are answerable offline, and reaching for
`command_inventory.js` for a hierarchy question is now booking a session for something free.
**Prefer it to reading source, too**: five of `Roi`'s eleven subclasses reach it *indirectly*, so
a grep for `extends Roi` answers six and would have replaced one wrong number with another.

**The general check #152 asked for does not exist, and the reason is measured rather than
argued.** The tightest honest rule — a number inside the `#:` block that *owns* a module-level
sized collection, against its live `len()` — finds **710 disagreements over 132 blocks, of which
2 are real**. The 708 are colour components, pixel widths, ADR numbers and the English *"one
tuple"*. `claim_audit`'s "check the predicate, not the symptom" habit has no predicate available
here: the rule cannot tell which noun a number counts, and one of the 710 proves it cannot be
taught — `fiji_hooks.py:137`'s *"three label-to-class pairs"* is right and is the count of **two**
bindings' union.

**So the rule for anyone writing a count, in two sentences.** *Do not write a count next to a
value that can be read* — say "read it off `len()`" and stop. *Where a number must be written,
make it the output of something*, because a count in a `--check` report is re-derived every run
and a count in a docstring is re-derived never. Note that disclaiming a number does not help:
`OPEN_SAMPLES_GAPS`' comment says exactly this, in capitals, and a parenthesis above it said
*"18 now"* for 29 commits after the table emptied.

**And the one shape that does work, if you need a number checked:** pin it and check the sites you
authored for it. `class_census.CLAIMS` holds a value, the expression that answers it, and every
site quoting it; `--check` asserts both directions and each site against a pattern that requires
the number **beside the noun it counts** — a bare search for `11` passed on a file that cited a
line `:117` while its sentence still said *"~40"*. No scanning, so no false positives, and the
cost is that a ninth site is unchecked until somebody adds a line.
`docs/wayfinder/the-stale-count.md` is the working.

### The exception, and it is a class of claim rather than a smaller one (#182)

The paragraph above says there is no general check, and there is not. But
[#182](https://github.com/aseeber/PyFiji/issues/182) found the class of claim about ij1 that
**carries its own oracle**, and it is worth knowing the test for it:

    add_plug_in_item(file, "Close", 'ij.plugin.Commands("close")', VK_W, False)   # :131

That statement says two things at once, and the second decides the first: `Menus.java:131` either
contains `"Close"` or it does not. Nothing is counted, nothing is read out of prose, and the answer
is a substring test. So the test for whether a claim is checkable is not how precise it looks — it
is whether the evidence sits **inside** the claim.

    python tools/line_citations.py            # the census, per function
    python tools/line_citations.py --check    # the ratchet
    python tools/line_citations.py --shifts   # the weaker name oracle, as a histogram

Read the populations off the report. Three things about it worth carrying forward:

- **A count of wrong claims is not a count of mistakes.** `Menus.addMenuBar` held 88 disagreements
  and three slips — the head right, one line lost at the `Show Folder` loop, a second at the
  `IJ.isMacOSX()` branch — because a sequence maintained by counting forward from the previous
  comment cannot recover. Corrections buy one right file; the check is what stops the drift
  re-forming on the next inserted row, which is why #182 wrote it first.
- **Precision is the whole of the work, and it fails in both directions.** Four gates around a
  one-line rule, each of them a measured false positive first: own lines rather than the whole
  compound statement, java's char quotes and its own escaping, an implicit concatenation as one
  literal, and the anchor from the docstring's **first paragraph**. That last one *revealed* a
  disagreement rather than removing one — `url_opener.open_url_image` names `Opener.java` thirty
  lines into its docstring, so its citations were being checked against the wrong file, where the
  wrong file's answers read as agreement.
- **The weaker oracle is a report and never a gate.** Ask instead whether the cited line holds a
  *call* the statement makes, and the population is several times larger and much looser — `get(`
  and `add(` are everywhere, so one citation can land on a coincidence forty lines away. Read the
  per-function histogram, not a row: a constant shift is a function transcribed against another
  copy of the file, and 0-then-1-then-2 is somebody counting forward.

### A claim about *reachability* has an oracle, and it is the signature (#164)

The section above is about counts. A **reachability** claim — *"every row of this class reaches this
line"* — has an oracle ij1 hands you for free, and
[#164](https://github.com/aseeber/PyFiji/issues/164) is what ignoring it cost.

**Whatever the framework calls, it calls a signature and never a name.** `IJ.java:216,244` do
`((PlugIn)thePlugIn).run(arg)`; `PlugInFilterRunner:48,162` do
`((PlugInFilter)theFilter).setup(arg, imp)`; `:87,254,266,340,457` do
`((PlugInFilter)theFilter).run(ip)`; `:61-63` does
`((ExtendedPlugInFilter)theFilter).showDialog(imp, command, this)` **behind an `instanceof`**. Four
signatures, three names — and `run` alone carries **19** distinct signatures across the 155 classes
that back a reference row, only two of them the framework's. `ij.plugin.Concatenator` declares eight.

`macro_fork` matched on the name for two tickets, so a plain `PlugIn` whose `showDialog()` is a
private helper under an `arg` guard had every fork site inside it read as reached by every row of the
class. **Three rules follow, in the order they are worth having:**

- **Key the test on the parameter list, not the method name, and not the class's `implements`
  clause.** All three were measured against each other before one was chosen: the signature and the
  interface disagree on **0** of 155 classes, for `showDialog` and `setup` alike — so the pick is on
  soundness and cost. The signature is per *method*, so it needs no tree-wide `extends` closure, and
  a closure with a missing link would drop a genuine entry point — which **narrows** reach, the
  direction that lets a fork hide. The interface is a proxy for the signature anyway: a class
  implementing `ExtendedPlugInFilter` with some other `showDialog` does not compile. If you keep the
  proxy, keep a test asserting the two agree.
- **Do the same test on every name, not on the one the ticket named.** `showDialog` was the reported
  defect; `setup` has it identically on **6 classes over 13 rows** (`ij.plugin.Clipboard` implements
  `PlugIn` and declares `setup()` as a helper). A per-class `ExtendedPlugInFilter` check would have
  fixed one and left the other, and `ij.plugin.frame.ThresholdAdjuster` — which has **no** framework
  entry method at all, its `run` inherited from `PlugInFrame` and empty — had a 24-method closure
  read as structural.
- **A per-method reachability answer is uniform across a class's rows, so its residue is invisible in
  the output.** This is the part worth carrying furthest. `structural` was decided per
  `(class, method)` and did not consult the argument, so every row of a class agreed on it — meaning
  a site is *never* structural for one row and gated for another, and the overlap between the two
  bases reads **0 attributions** off the committed table both before the fix and after. A bound that
  the artefact cannot express has to be printed by something that holds the source; `--check` pins it
  only where the tree is present. Ask, of any per-method claim: *would a wrong answer look different
  in the table?* If not, the check belongs beside the scan and not beside the asset.
- **Then decide reach per statement, and the mis-read guards you were carrying become decisive.**
  [#179](https://github.com/aseeber/PyFiji/issues/179) closed the residue above by asking what the
  guard at a site's *line* admits rather than what its method does — 35 attributions gone, 8
  reclassified, two rows to a stronger verdict. The half worth carrying is what it cost to do
  safely. Four line shapes in the same tree are not branch conditions at all — a negated test, a
  test on an assignment's right-hand side, a test passed as an argument, a test in a comment — and
  every one of them was **harmless** while a site's basis came from its method, because a guard only
  ever widened a helper's reach. Read per statement, each becomes a false *exclusion*, and an
  exclusion hides a fork. So: when you sharpen a reading from per-method to per-statement, re-read
  every input the coarse reading was allowed to be wrong about. Two rules fell out and both are
  general. Make the accept rule an **allowlist** (a test may sit behind an `if`'s parenthesis, a
  `&&` or a `||`) so an unread shape reads as *no guard* and widens; and pin the population each
  decision was taken on (`macro_fork.GUARD_SHAPES`), because *"union is exact because both `&&`
  lines parenthesise their pair"* is true of two lines and expires at the third. Note what the
  measurement said about all four: **zero** committed cells moved. The population that mattered was
  the lines a site could land on, not the cells that had.

**And the thing that actually caught it was a table nobody joined.** #155 had driven all nine
`NewPlugin` rows through a real Fiji with the Recorder on and committed the answer: the one row whose
argument reaches the checkbox came back `differs=both`, the other eight came back
`nothing recorded`. It sat in the repo for two tickets beside the prediction it refutes, because the
reading lived in a source scan and the measurement in a launch and no clause in either instrument
mentioned the other. Worse, the wrong row was in `recorded_defaults.SMOKE` — the plan *chosen* so one
cheap launch exercises every branch — so the hand-picked specimen agreed with the author's model
instead of sampling the thing. Before writing a reachability claim, **check whether a launch in this
repo has already answered it**, and if it has, make the join a clause rather than a paragraph.
`CONTEXT.md`'s hundred-and-tenth caution; `docs/wayfinder/the-macro-fork.md` §12 is the working.

### A fix that measures nothing has not been priced yet (#190)

The section above ends on a fix that measured **zero** committed cells moved, and treats that as a
fact about the population. [#190](https://github.com/aseeber/PyFiji/issues/190) found the case
where the same zero means the opposite, and it is worth reading the two together.

`macro_fork` read a method **declaration** as an unguarded call to itself, because `_SELF_CALL`
sees the same shape in `showDialog();` and in `public void showDialog() {`. 537 such edges over 29
of the 155 row-backing classes, every one the name its own line declares — and the fix moved
**two** attributions and no row's verdict at all. Three things generalise from it.

- **Restate an over-wide rule at the scope it was argued at, don't drop it.** `_SELF_CALL`'s
  comment argued its own looseness was safe because an extra edge *widens* an argument's reach,
  and widening cannot hide a fork. That is sound, and it is an argument about a method **body**.
  On a signature line the same looseness runs backwards: the spurious edge is unguarded, and an
  unguarded edge is how a site a row cannot reach becomes a site charged to every row of its
  class. Before trusting a *this error is in the safe direction* comment, ask what unit it is true
  of and whether the code applies it to a smaller one.
- **Prefer a predicate over a subtraction, and make the census the licence.** The fix skips the
  whole signature line rather than removing the declared name from it, which is safe on grounds
  Java gives — a signature cannot contain a call, and the pattern demands the line *end* in
  `{` —
  and the measurement that licenses it is that all 7477 signature lines in the tree hold no second
  lowercase name. That same census is why the narrower fix is an **equivalent** mutant: a mutation
  pass names it as a survivor and it survives because the language says so. A survivor a
  measurement explains is a note, not a gap. Name the residue in the same breath: a one-line body
  (`void f() { g(); }`) is not a signature match, so it keeps its own name as an edge — 258 in the
  tree, 62 calling out, none of them reaching a site.
- **Price the deeper fix before taking the shallow one, and record that you did.** The ticket
  asked for three candidates and demanded the expensive one be priced first. Not collapsing a
  name's overloads is 544 swallowed methods and 11 814 lines of excess span, and over the whole
  table it lands on the *same* answer as skipping declarations — 459/103 either way, the same two
  cells, `guard_at` identical at 800 in all four models. It is a real defect and it is not this
  one, which is a sentence a fix can only earn by measuring.

**And the finding that matters most is about the zero itself.** Two defects then reached
`ij.plugin.Compiler.open` by different paths — the terminal `else` of an argument chain, and the
overload collapse. Neither removed alone empties the overlap; both together do. So the
one-defect-per-commit discipline this file recommends elsewhere is right about **attribution** and
cannot be used for **pricing**: a masking defect scores zero measured singly, and a programme that
discharges a defect on that basis discharges it. When a fix measures nothing, enumerate what still
reaches the site path by path before calling it harmless. `CONTEXT.md`'s hundred-and-forty-fourth
caution; `docs/wayfinder/the-macro-fork.md` §15 is the working.

[#225](https://github.com/aseeber/PyFiji/issues/225) took the pair and **corrected the figures
above in the direction that weakens its own headline**, which is worth reading before quoting a
counterfactual anybody measured with a probe rather than with the tool. The sentence *"each
removed alone moves nothing"* was true of the collapse and false of the terminal `else`, which
moves five attributions on its own: #190's probe modelled the `else` as an **edge in the call
graph**, so a region reaching a fork site directly — eight of the twelve — was invisible to it.
The caution survives on the collapse alone, and is narrower and sharper for it: **it takes only
one of a masking pair to score zero for the pair to be discharged.** A counterfactual measured by
a probe is a claim about the probe until the fix lands and reproduces it.

### Pin the road you did not take (#191)

The section above is about a fix that measured nothing. Its companion is a fix that was measured and
then **declined**, which is the commoner case and the one this repo had no instrument for.

[#191](https://github.com/aseeber/PyFiji/issues/191) asked whether a Java **constructor** should be
a framework entry point in `tools/macro_fork.py`. It should, on the argument: twelve row-backing
classes declare no entry method at all, their inherited `run(String)` is empty, and the
constructor is the only thing the framework calls. Measured, it moves `structural` 459 to 473 and
`class-level` 28 to 14 — fourteen attributions, all on one row, and every one of them a button
handler that a click on the menu row does not run. So it was declined. Three things generalise.

- **Check the premise before pricing the fix, because a wrong premise prices the wrong thing.** The
  ticket costed a regex alternative and a moved column, on the ground that `_SIGNATURE` cannot match
  a constructor. It matches 309 of them, in 138 of the tree's 352 files: the modifier group is
  optional, so `public` is read as the return type. The real change was one line in `entry_methods`
  and the column does not move at all. A ticket's own costing is a claim like any other.
- **Derive the population and the superclass falls out wrong.** The twelve are now
  `no_entry_classes()` — a class for which `entry_methods()` is empty — rather than a list, so a
  thirteenth is a red check. Reading it corrected the ticket in the same breath: there are **two**
  superclasses, not one, because three of the twelve extend `PlugInDialog`. And the claim every one
  of those twelve verdicts rests on — *the inherited `run` is empty* — is a reading now
  (`empty_inherited_runs`) rather than a sentence about one file.
- **Pin the counterfactual, or the reason expires in silence.** This is the new instrument and it is
  four lines: `ctor_seed_price()` measures what the declined change *would* move, `CTOR_SEED_PRICE`
  pins it, and `--check` fails in **both** directions. Zero is the interesting one — the signal that
  the objection has been fixed elsewhere and the change is now free — and nothing else in this repo
  would ever have said so. A rejected alternative with a measured price is cheap to hold, and what
  it holds is the reasoning rather than the conclusion. `CONTEXT.md`'s hundred-and-forty-fifth
  caution.

  **It has now paid, and the figures above are #191's rather than today's.**
  [#225](https://github.com/aseeber/PyFiji/issues/225) stopped the walk collapsing a name's
  overloads for reasons of its own, and the pin caught the consequence: `CTOR_SEED_PRICE` fell 14
  to 11, exactly the six fork-site methods #191's own comment had predicted the collapse fix would
  leave. Nobody re-costed the declined change — the ratchet did, in a commit about something else,
  which is the whole of what pinning a counterfactual buys and the first time this repo has watched
  it happen.

**And the caution above got a second specimen without being looked for.** Three candidate causes sat
on the funnel from `RoiManager`'s constructor to its button handlers, and cutting the most obvious
of them — a self-call to `add(String, Component)` that is really the inherited `Container.add` —
moves **nothing**, because a second path through `addPopupMenu` carries it instead. Cutting the
one that matters, the `runCommand` dispatcher's free edges, takes it from eight fork-site methods
to zero. That is the hundred-and-forty-fourth caution reproduced in a different class and a
different pair, one ticket after it was written on a single specimen. A caution measured on a
population of one is worth trusting a little more once the second arrives by accident.

## Claims about this repository's own numbering

**Before writing a numbered caution in `CONTEXT.md`, run
`python tools/caution_numbers.py --next`.** That one operation is what
[#142](https://github.com/aseeber/PyFiji/issues/142) got wrong by hand — it took an ordinal that
was already defined — and it is what every future caution performs. The full report is
`python tools/caution_numbers.py`; `--check` runs offline and is also run by
`tests/test_caution_numbers.py`.

Three rulings travel with it, the first two from
[#159](https://github.com/aseeber/PyFiji/issues/159) and the third from
[#183](https://github.com/aseeber/PyFiji/issues/183):

- **A gap is a dead number.** Seven ordinals inside the span are defined nowhere and none is cited.
  Nothing is ever numbered into one: doing it retargets whatever cites the gap onto something it
  does not describe, and a pointer that resolves to the wrong thing is worse than one that dangles.
  `--next` is `max + 1` for that reason, and #183 paid off five cited gaps without filling any —
  three of them were cautions whose author had numbered them in prose and never in the heading, and
  the other two took fresh ordinals while their nine citations were re-pointed by hand.
- **The pointers are the population that matters, not the definitions.** The numbering has hundreds
  of citations across a hundred and fifty files and more — most of them nowhere near `CONTEXT.md` —
  and 46 of them named an ordinal the file had never defined, one of them 24 times. Three sessions
  had counted the *definitions* and disagreed; none had asked whether a citation resolves. Generalise
  it: wherever something here is identified by a number a human assigns — an ADR, a caution, a
  `# :NNN` line citation — the check worth writing is *does every use resolve to exactly one
  definition*.
- **A number beside a caution in `CONTEXT.md` is the *ticket* it came out of, never the caution's
  own number — and since [#218](https://github.com/aseeber/PyFiji/issues/218) it says so in its own
  notation.** The two identifier spaces share the same range and, measured over the 14 numbers
  where they met as bare parenthesised tags, named a different caution at every one; no ordinal in
  the file was granted by the same-numbered ticket either. Nine citations read a tag as an ordinal
  and were caught only because those numbers happened to be undefined — the silent case is the one
  where they are not. #218 converted all 35 tags to markdown links, which is why the hazard is now
  a **check** rather than a rule to remember: a tag stated the ticket once and could only be read
  wrongly, while a link states it twice — the text and the target — so `caution_numbers --check`
  fails on a link that opens an issue other than the one it names, and on any bare tag coming back.
  So: cite a caution by the ordinal in its **heading**; name a ticket with a link; and if you write
  a caution about a notation, do not spell an example in it — the sweep counts your example.
  `CONTEXT.md`'s hundred-and-thirty-sixth caution.
- **Generalise the shape rather than the case.** Two identifier spaces over one range are only
  dangerous where they share a *shape*, and the fix that removes a defect class is usually to make
  the two shapes differ, not to write down which is which. The tell that you have the wrong repair:
  the rule you are about to add has no observation attached, so nothing can ever report it broken.

And the pinning rule this tool sharpened, which applies to any `CLAIMS`-style table:
**pin the figures whose movement is a finding, and print the rest.** Pinning the citation totals
made `--check` red the moment the tool's own test and findings doc quoted a citation as an example —
a total that moves because somebody wrote a sentence is not a finding, and a check that is red for
that reason gets switched off. `docs/wayfinder/the-numbers-and-their-readers.md` is the working.

## Comparing two arms in one JVM, and what giving each its own process does not fix

**Give each arm of a comparison its own JVM, or the comparison is partly a reading of the order.**
This cost `command-effects.tsv` ten of its measured evidence tiers: `command_effects.js` drove
specimen a then specimen b in one launch, so pass a was a row's **first** invocation there and pass
b its **second**, and a command whose first invocation opens a singleton dialog, creates a
preference key or fills a static cache differed between the passes for a reason that was not the
variable under test — which ADR 0014 then read `specimen-dependent` off and charged the row a
purpose-built reference for. [#163](https://github.com/aseeber/PyFiji/issues/163) measured the
population offline; [#185](https://github.com/aseeber/PyFiji/issues/185) **re-took the reference one
specimen per launch**, which makes every pass a first invocation by construction and needs to know
nothing about any plugin.

**It worked, and the measurement of how well is the useful part.** 398 of the 424 rows came back
byte-identical in tier, both cells and both outcomes, and **nine of the ten flagged tiers came out
licensed** — including the one #163 had priced as having no bounded fix. The tenth did not, and
could not: it corrected on one of the two sweeps and not on the other, which is why the next rule is
first.

**And the sweep was taken twice, which is the part worth copying.** Comparing a re-take to the table
it replaces moves the design *and* the run at once. Two runs of one design is the control for that,
and it is how `tools/cell_reproducibility.py` can say **406 of 424 rows reproduce their observable
across two sweeps and 18 do not** — so 11 of the 26 rows that moved between the two references were
never evidence about the change at all. Take the second run whether or not the first one failed.

**And it installed a confound in exchange, so the headline is narrower than it looks: giving each
arm its own process removes every confound the process holds and none that the machine holds.** The
two launches run in sequence on one desktop and nothing re-establishes the precondition between them
— `reset()` runs between rows, not between launches — so any channel that outlives a JVM carries
the first launch's leavings into the second, **one way only**. Measured on the OS clipboard: launch
b's `File > New > System Clipboard` opened the image launch a's `Edit > Copy to System` had just
left, so the row reads `specimen-dependent` for a reason that is neither specimen, where the old
reference read `invariant` because both passes saw the same stale image. One wrong tier traded for
another in the opposite direction. Before splitting a comparison across processes, list what the
*machine* holds: the clipboard, a download cache, a preferences file, anything a row leaves in a
shared directory.

**An inter-launch leak is worse than an intra-JVM one, and the reason is the asymmetry.** A
confound the process holds lands on both arms and partly cancels in the comparison; a confound the
machine holds does not, because launch b always sees launch a's leavings and launch a can never see
launch b's. So the direction is fixed by construction and nothing about it averages out.

**[#186](https://github.com/aseeber/PyFiji/issues/186) enumerated that list, and the predicate is
short by two clauses.** *"Survives a JVM and a row can write it"* selects three things that cannot
move a cell. Four conjuncts are what a hazard needs, and the last two are the ones nobody writes
down:

    survives   the value is still there when the next JVM starts
    named      the NEXT launch can name it -- a stable path, a singleton, a well-known key
    written    a ROW of the walk writes it, rather than the harness or the launcher
    differed   the two launches actually saw different values

`named` is why `javax.imageio`'s temp files are a disk leak and not a channel: each is a fresh
`File.createTempFile` name, so even a survivor cannot be read, because nothing in the next launch
can name it. `differed` is the one that decides a *tier* -- a channel both launches inherit
unchanged from before either started is symmetric, and a symmetric channel cancels. Six channels on
this desktop and one hazard: `python tools/interlaunch.py`, `docs/wayfinder/interlaunch.tsv`.

**The cheapest enumeration is the reference itself.** Each launch's control row records its whole
precondition *before any command ran*, so **diffing the two control rows is the measurement** and
it costs no launch: 45 witnessed fields, 13 differing, 12 of them predicted from or cited to the
specimen, and the thirteenth the clipboard. Five of the twelve are predicted from the env table's
one line about the specimen rather than asserted, and `img.h` is the control that keeps the
prediction honest -- predicted the same way, agreed on by both specimens, and therefore absent from
the diff. Do that before designing an instrument for the question.

**A witness that records a delta cannot witness the baseline it is a delta from, and one that
records a count cannot witness a value.** Both failures are in this harness and both are
structural, not unlucky: `prefs` reports what moved since the startup snapshot, so it reads `-` at
both control rows however much the two `IJ_Prefs.txt` files differed, and `props=378` is a count
two different property sets of the same size satisfy. The env table had the same shape one level
up -- `196 keys snapshotted at startup` -- and #186's whole harness change is a digest beside that
count, which `command_effects_join.join_env` then renders as `a: X | b: Y` for free, because the
joined env table is already the differ for launch-level facts. **Ask of every witness whether it
records a value or a change in one.**

**But the count has an escape the delta does not: measure what could move the thing before
building the witness that would watch it.** #219 asked which rows can change `ij.Prefs.props` and
the answer is none -- three writes in the pinned tree, all three `IJ_Props.txt` arriving through
`Properties.load`, and no call site of the one method holding them sits behind a row. So `props`
stays a count, pays a citation instead of a digest, and the emptiness is ten `props-*` clauses in
`tools/interlaunch.py` (`--props` prints the list). The derivation had to be a **list with a
ruling per member** rather than a count, because the same tree holds 49 other writes of an
identifier spelled `props` and six of them are bare `props.put` lines inside package `ij` itself
-- every one of the six `System.getProperties()`, which is what a grep tuned until it looked right
would have called the field.

**The answer to a channel you cannot reset is not a reset.** There are two ways to make one
harmless. **Closed at the writer**: nothing the walk drives can write it -- which is what
`Prefs.savePreferences()` having two call sites in the whole tree, and both of their rows being
`excluded()`, buys for the preferences file. **Recorded at the reader**: the value is in the table,
so a difference is a finding rather than a surprise -- which is what makes the two launches sharing
one `pristine/` directory harmless, since `writeSpecimens()` digests the specimen file it found and
both env tables carry the digest. #178 measured why a normalisation is neither. And **where the
record lives follows the channel's grain**: a channel a *row* can write is recorded per row, one
only a *launch* can leave is recorded once per launch. Putting a launch-level value in `reset()`
runs it 424 times to learn one fact.

**A survival test by timestamp is wrong about a channel with a fixed point.**
`File > Open Samples > Cache Sample Images ` rewrites all 36 sample files on every drive and writes
identical content every time, so the directory has a fixed point and the row's own write *is* the
normalisation. That is why its empty observable and its `invariant` tier are readings of a warm
cache rather than of a download, and it is measured rather than argued: the snapshot
`docs/wayfinder/samples-cache.tsv` takes **before the walk** already equals the one it takes at the
end. Compare content; a moved mtime is not a leak. The launch at risk is the first one on a cold
machine, and it is named rather than prevented.

Six rules came out of the pair, and none is specific to this reference:

- **A cause named is not a measurement taken, so do not state the corrected value.** #163 reported
  that nine tiers were **not licensed by the specimens** and refused to say what they should be,
  because the cell that would settle it had never been measured. #185 measured it: **three of the
  nine were specimen-dependent after all.** A screen that had done the obvious thing would have
  re-tiered a third of its own census wrongly. Report the defect, not the correction.
- **A census is corrected by driving it, not by re-reading it.** Two of the three survivors were
  attributed to the wrong mechanism — read as a singleton dialog, measured as the dismisser's
  120 ms poll. The reading was careful and it was wrong, and only the re-drive said so.

- **Read the tier's own provenance before quoting it.** `python tools/run_order_tiers.py` screens all
  424 rows offline and prints beside the tier in `command_survey.py --pane tier`. A tier in its
  census is *unlicensed*, which is not the same as wrong — and since the re-take the causes are no
  longer about invocation order at all, so the census names which of the three it is per row.
- **A control that isolates a cause does not supply the corrected reading.** #155's `again` pass
  drives the same specimen twice and proves the invocation count is the cause. It holds that count at
  *second*, which is a state a click on a fresh install never has. Naming a defect in a measurement
  is not the measurement.
- **A machine built to remove one false difference can re-admit it from a third place.** The harness
  compares the after-value of every field *either* pass touched, precisely so that "did not move" and
  "moved to the value it already held" stop reading as a difference. A field then enters that union
  because some pass moved it and its value is read on a pass that did not — so the comparison shows
  each specimen's own precondition on a field neither compared pass wrote. Ask which pass contributed
  the field before believing the difference.
- **Check whether the thing you need already has a method for it before pricing the repair as
  unbounded.** *"The precondition cannot know every plugin's statics"* was a description of a bug:
  the reset closes a window by testing `instanceof PlugInFrame` and these dialogs are `PlugInDialog`s
  (`ij/plugin/frame/PlugInDialog.java:9`), so they were disposed behind ij1's back and their own
  `close()` — the only thing that clears the singleton — never ran.

**And a reference row whose plugin keeps its decision in a private static needs that static as a
column, per pass.** This is the *"ambient state needs a column"* rule above with "ambient state"
reading a field of the class under test. `ij.plugin.ImageCalculator` decides which image it operates
on from `title1`, and `title1` is a private static rewritten at the end of every run
(`ImageCalculator.java:23-27,68-73`) — so no committed column can say what the dialog resolved
`Image1:` to on any given pass, and the row's control miss is attributable to a mechanism and not to
a pass. Reflection reaches these (see *Read the source* above); a column costs one line and ends the
argument.

**AND THE RULE ABOVE IS NOW MEASURED, WHICH REFUSED IT (#189).** The instance arrived with #185's
re-take: `Image ▸ Type ▸ 8-bit` on the 16-bit specimen records a different pixel digest in the two
references with the input digest and the display range byte-identical on both sides. The cause is
`ImageConverter.doScaling`, a `private static` initialised to `true` and written by
`Edit ▸ Options ▸ Conversions...` — and a column for it is the wrong answer. Six things came out of
proving that, and `tools/static_writers.py` is the instrument.

- **A conversion is arithmetic, so ask which flag produced which digest instead of re-running.** The
  specimen is 16 stated formulas in the harness, the precondition edits one pixel, the digest is
  sha256 over the slices' bytes, and `StackConverter.convertToGray8` reads the display range once
  and calls `TypeConverter.convertShortToByte` per slice. Rebuilding that in Python lands on
  **both** committed after-values, one per value of the flag, with **no launch**. And on the
  committed *input* digest, which is the control that licenses the other two: a model wrong in a way
  that cancels — a transposed axis — reproduces neither.
- **A cell that records the harness rather than the program is worse than an empty one.** With the
  flag false, the unscaled arm clamps every value over 255 and specimen b has none under 60000, so
  the committed cell is the digest of 98 304 bytes of `0xFF` — the specimen turned blank white. It
  arrives with evidence attached, and a transcription asked to match it is being asked to reproduce
  the sweep. `docs/wayfinder/convert-reference.tsv` is what that row is actually built against and
  always was.
- - **A resume boundary is a precondition change, and it is invisible in the table.** The obvious
  story was *fifteen rows earlier in the same sweep*, and it is wrong: the replaced reference's
  env table records **132 rows already recorded before this launch**, so the launch that measured
  `8-bit` began after the write and carried the JVM default. The write and the read were in
  **different JVMs**. A resumable sweep owes its resume points to its own env table; read them
  before believing any cell downstream of a static.
- **Read the boundary before overwriting it: it is a free natural experiment.** 292 rows were
  measured under two values of every static written before the break. Ten pixel cells moved; nine of
  the ten are already named by `cell_reproducibility`'s census of cells that do not reproduce, and
  the subtraction is a *committed table* rather than a judgement. Residue: one. That is how the
  exposure of this whole class of contamination became a measurement.
- **The write side needs no reachability, so #164 and #179 do not gate it.** The reference's own
  `klass` column names the class each row sends to, and three narrowings each cost a count: 113
  checkbox writes to a static, **85 of them the identity** because the target already defaults to
  false, 28 that change something, 13 that outlive the row. A `getNextBoolean` under macro options
  reads `false` for every box, and every other `GenericDialog` reader returns the widget's own text
  — so **checkbox-only is an argument, not an omission.**
- **Count before pricing a repair as unbounded.** *"There is no general way to reset every plugin's
  cached copy of a preference"* is true and is a claim about a larger set. The set that matters is
  the statics a **driven row** changes, `reset()` already restores one class's by reflection
  (`resetWindowCascade` over `ImageWindow`'s `xbase/count/xloc/yloc`), and the census is the size.
  It still costs a re-take -- and **not #209's**, because that drive is the controlled
  measurement of what the dismisser fix changed, and one carrying two precondition changes
  attributes neither. Bundling owed precondition changes is the obvious economy and it is
  the wrong one wherever the drive is itself a control.

**One last check on any cell before quoting it as evidence of work done.** `Image Calculator...`'s
committed cell agrees with `Put Behind [tab]`'s on all 17 shared fields, because both operands
defaulted to a 16×16 all-zero window and `Add` on zeros is a no-op — so the cell records a *front
change* and no arithmetic at all, and #155's own note described it as a full calculation for a
ticket and a half. **Diff a cell against the cheapest row that could have produced it.** If they
agree, the cell is evidence of the cheap thing.
`docs/wayfinder/the-tier-and-the-second-invocation.md` is the working.

### A cell that cannot be measured twice: rule at the term, not at the row (#188)

`tools/cell_reproducibility.py` names the 18 cells of `command-effects.tsv` that moved between two
sweeps of one specimen. `tools/sampled_cells.py` is what a build ticket reads next, and six rules
came out of building it.

**Rule at the grain the reader asserts at.** A row-level exclusion is one a build ticket cannot act
on: told *this row is a sample* it asserts nothing, told *the term `files` is a sample and the other
five are states* it asserts five sixths of the cell. Nine of the 18 have exactly one drawn term.

**Split the term before naming the mover.** Every observable term is `before>after`. Four of the 18
reproduce their **effect** and are in the census for something else — `Copy to System` puts the same
image on the clipboard both runs and moved only its precondition, and three `GelAnalyzer` rows have
a byte-identical (empty) observable and moved only their *outcome*. So ask which side moved, and if
it is the before, the row is not the problem.

**A fingerprint over a tuple cannot say which member moved — and inverts when a member's domain is
small.** The census digests `outcome + "\x00" + obs`; `obs` is committed in full for a differing row
and the outcome vocabulary has six members, so run one's outcome comes back out of the committed
digest with no re-run, uniquely for all 18. `CONTEXT.md`'s hundred-and-fortieth caution.

**The tier reads the after side, so ask what a draw could have flipped rather than which rows are
irreproducible.** `command_effects_join.join` compares the two halves' `after` cells over the union
of their changed names. Drop the drawn terms and see whether anything is left that made them
disagree: 10 of the 18 tiers are a coin, 7 survive, 1 was already withheld. The pair that settles
it is `ZIP...` against `Jpeg...` — same class, same drawn term, opposite verdicts — so a screen
keyed on the class or on the term's name is wrong about one of them. And a row's tier is also a coin
when its **outcome** crossed `TIERED`, which is four more rows and not a term question at all.

**Ask whose sample it is. The channel does not tell you.** `a channel outside the JVM` holds
`Copy to System`, whose effect reproduces, and `Home`, which never touches the clipboard — the
*harness's* probe of it threw `IllegalStateException` on one run. Same class, same term, opposite
discharges. Eight classes need five discharges, and the split is by owner.

**Before removing a non-determinism from a measurement, look for where the original removed it.**
`ImageProcessor.setRandomSeed` exists and `ij/plugin/Benchmark.java:41-43` uses it, which is why
`Benchmark` reads `invariant` and is absent from the census. ij1 does not seed the three `Noise`
rows, so seeding them would make the port diverge and the reference agree — the divergence
introduced *by* the fix. `CONTEXT.md`'s hundred-and-forty-first caution.

**A ratchet over recorded values must subtract the values that are also states, and it must exempt
nothing.** Grepping the tree for all 32 drawn values hits 957 lines, because the specimen's own
pixel digest is one of them. Subtracting every value the reference carries as a state on some other
row leaves 19 — and the two live hits are both legitimate, so the population narrows again to the
rows whose discharge is *the argument at the boundary*: 15 literals, 0 hits. It caught
`tests/test_sampled_cells.py` on the first run, which had spelled a digest to prove the population
was right; the fix was to derive the value from the census instead of typing it, and **not** to add
an exemption. `python tools/sampled_cells.py --literals` prints both halves.

## Environment

**The fixture:** `PYFIJI_FIXTURE_DIR` or `fixture.local` — see Redaction above and
`python tools/fixture.py`, which prints where this machine thinks the folder is.

Python 3.10 (`C:\Program Files\Python310`) and `uv` are present. The repo-root
`.venv` has PySide6, wxPython, Dear PyGui, numpy, Pillow, tifffile and pytest,
but **no `pip`** — it was made with `uv`, so use `uv pip install`, not
`python -m pip`. No `java`, `mvn` or `conda` **on the PATH**; Fiji's bundled JRE
is the one to use.

## Hazards

- **A bare `jjs` probe can overwrite the real `IJ_Prefs.txt`, and every reference in this repo
  rests on that file** ([#173](https://github.com/aseeber/PyFiji/issues/173)). `ij.Prefs` resolves
  its directory from `user.home` and takes no notice of the working directory or of the classpath,
  so `jjs -cp ij-1.54p.jar` loads whatever it can see — which, with no Fiji install behind it, is
  almost nothing — and **any call to `Prefs.savePreferences()` then writes that view over the
  file**. One line in a throwaway probe took this desktop's file from **196 entries to 29**, and
  the seven tests that went red were spread over five modules, only two of which mention
  preferences: a projection through the menu chose `AVG` where the reference expects `MAX`,
  `prefs_isolation.py --compare` reported sixteen mismatches on four keys, and the technique-free
  re-take stopped reproducing. **Nothing in the failure named the cause.** Three rules. Never call
  `Prefs.savePreferences`, `Prefs.set*`-then-save, or `IJ.run("Quit")` from a probe — an
  instrument uses `Runtime.getRuntime().halt(0)` for exactly this reason and a probe is not
  exempt. Read statics by reflection instead, which is what the question usually is. And if a
  reading needs the file to move, take a copy first: `build/` already holds eighteen
  `IJ_Prefs.*.bak` files from earlier tickets, and restoring the newest is what repaired this.

- **A row that writes a file writes it into the WORKING DIRECTORY under bare `jjs`, and the
  filename tells you so** ([#174](https://github.com/aseeber/PyFiji/issues/174)). Pre-flighting
  `tools/options_census.js` on rung 3 before spending four launches on rung 1 was the right move
  and it left `nullRunAtStartup.ijm` in the repo root. `ij.plugin.Startup` writes
  `IJ.getDirectory("macros") + "RunAtStartup.ijm"` (`:51`), `getDirectory` answers `null` with no
  Fiji install behind it, and **Java concatenates a null reference into the string `"null"`** —
  so the path becomes a bare relative filename and lands wherever the JVM was started. Two rules.
  A pre-flight of any row that writes is worth a `git status` afterwards, because the litter has a
  plausible-looking name and no ticket owns it. And the same arithmetic is why a stray
  `IJ_Prefs.txt` at the repo root would capture every instrument run from there: on this rung
  `null` is a directory.

- **A mutation pass can take this desktop down, and 128 GB does not save you**
  ([#93](https://github.com/aseeber/PyFiji/issues/93)). Two crashes, same cause: the
  `new-image` reference contains a deliberate 931 GiB request to make ij1's memory
  check fire, and that request is **a million one-megabyte allocations** because it
  has to be (see `CONTEXT.md`'s sixty-fourth caution). Disarm the check with a mutant
  and nothing raises — every small allocation succeeds and the loop keeps going until
  Windows dies. It is worse than it sounds in two ways: a **killed** run leaves the
  mutation live on disk, so the *next* innocent command inherits it, and the failure
  mode is a hard crash rather than a `MemoryError` you would notice in a log.
  `tools/new_image_survey.py`'s `_allocation_budget` now bounds every reference row at
  64 MiB and answers `OVER BUDGET`, which covers `--compare` and the suite both. The
  general rules: **before scoring a mutant that removes a resource guard, ask what the
  reference asks that guard to refuse**; run the bounded probe first and check it is
  bounded before starting anything long; and after any interrupted mutation run, audit
  the anchors (`build/mutate93.py`'s `old` strings) before trusting a single
  measurement, because a stale mutation reads as a finding.
- **A root given relatively is a prefix nothing absolute matches, and the same bytes then land in
  two buckets** ([#176](https://github.com/aseeber/PyFiji/issues/176)). The first launch of the
  write census went through `--run-dir build/wc176`, so the harness's `W` was the *relative* string
  `build/wc176/cef/w`. Rows that open the `path=` option matched it, because ij1 passes the option
  through unresolved; `ij.plugin.BatchMeasure`, which resolves its directory before touching it,
  reported the absolute form and was filed under `<repo>` with the working directory as its leaf.
  Nothing failed and nothing looked wrong. Two rules: **absolutise a path before comparing it with
  another path**, on both sides, and take `--run-dir` absolute. Keep the relative *form* if it
  matters — it is #174's `null`-directory shape — but keep it as a counted column beside
  the bucket rather than as the bucket.

  **And that was the mild half. The same launch then lost its last fifty rows to the same cause.**
  At row 372 of 422, `Plugins ▸ Install...` took **305 s** where the committed reference records
  2,099 ms; its `files` key read `none` where the before-snapshot had two files; and every row
  after it failed inside `reset()` with `FileNotFoundException: <pristine>/a.tif` — for a file
  on disk the whole time, 72,223 bytes, still there afterwards. The env table was never written
  either, because writing it goes to a relative `OUT` too. So **something during that row changed
  what a relative path resolves to**, and the only relative paths in play were the ones a relative
  `--run-dir` had created.

  The candidate, named as a candidate because this session did not measure it: a Win32 common
  dialog opened without `OFN_NOCHANGEDIR` changes the **process** working directory, and Java hands
  a relative name straight to the OS in `FileInputStream`/`FileOutputStream` while resolving
  `getAbsolutePath()` against the unchanged `user.dir` property. That would make every relative
  path in the harness break at once and every absolute one keep working, which is exactly the
  observed shape, and it fits `Install...` being the row: its first statement is an `OpenDialog`.
  What is *measured* is the shape and the blast radius: **one relative root cost fifty rows, and
  the failure named a file that exists.** Take `--run-dir` absolute and the question never arises.

- **A dialog-dismissing daemon is an invisible precondition of every row after it, and
  ours stopped at row 340 of 424** ([#177](https://github.com/aseeber/PyFiji/issues/177)).
  `command_effects.js` sweeps `java.awt.Window.getWindows()` every 120 ms and, for a dialog
  with no button whose label it knows, hid and disposed it **on the sweep thread**. Asked
  the JVM where that thread went:

  ```
  state=WAITING   java.lang.Object.wait(Native Method)
                < java.awt.EventQueue.invokeAndWait(EventQueue.java:1343)
                < java.awt.Window.doDispose(Window.java:1210)
                < java.awt.Dialog.doDispose(Dialog.java:1198)
  ```

  `Window.dispose()` off the EDT **is** an `invokeAndWait`, and on the walk's one Swing
  `JFileChooser` — `Process ▸ Batch ▸ Measure...`, whose three `javax.swing.JButton`s all
  answer `getText() == null`, so no label can match and the no-button branch is the right
  branch — that wait does not come back. It was still there at the end of the launch.
  Nothing said so. The rows after it record `-` and a plausible `ms`, which is ADR 0014's
  fifteenth caution one layer up: **an instrument that fails silently is measured as a
  property of its subjects.** In all five full-walk readings of that reference the last row
  carrying a `dlg=` term is row 340 itself.

  Three rules. **Post every hide to the EDT** from a sweep, exactly as a synthetic button
  click already has to be. **Give the daemon a witness** — a thread report, or a count of
  sweeps in the env table — because an always-on component has no output when it is working
  and none when it is dead. And **drive a second, unrelated instance of the thing you think
  is broken**: the row that separated *the sweep* from *the row* was a different message box
  two hundred rows earlier, timing out in the same arm. `tools/settle_and_sweep.py --check`
  and `docs/wayfinder/the-settle-and-the-sweep.md` are the measurement.

- **A settle is a condition, not a constant, and a flat sleep was short by 5x**
  ([#177](https://github.com/aseeber/PyFiji/issues/177)). A row whose work runs on a thread
  it started is *finished before its effect exists*: `SimpleCommands.showFonts` does
  `new Thread(...).start()` and returns in 0–3 ms, and its window arrives **179–298 ms**
  later, against a 60 ms sleep. Wait on a condition instead — the non-image window **count**
  (a count, so a window whose title ticks does not defeat it), the number of showing
  `Dialog`s, and the *dismisser's sighting count*, stable for N samples and bounded. That
  third term is the one nobody guesses: a dismisser destroys a window before any snapshot
  could see it, so the window count goes up and back down and reads as quiet, while a
  sighting count only ever rises. Priced on the row that pays for it and not on the row that
  needs it: a command that spawns nothing settles in 139–144 ms.

- **A state you did not set is a precondition, and a witness you own is a witness of your
  own object** ([#178](https://github.com/aseeber/PyFiji/issues/178)). Some channels outlive
  the JVM and cannot be reset; the Windows clipboard is the standing instance. Three rules,
  all measured over two committed halves and zero launches:
  - **Do not normalise a channel you do not own.** It was replaced from outside the JVM
    *inside a measured window* twice, on rows whose classes hold no clipboard door, and a
    read of it threw `IllegalStateException` once because a foreign process had it open. A
    value you establish at launch start is not one you can rely on at row 32. Record the
    channel per row instead, and let the cell say what it depended on.
  - **A read of a resource this JVM owns does not go to the resource.**
    `SunClipboard.getContents` hands back the very `Transferable` that was set, and ij1's is
    *lazy* — it renders from the `ImagePlus` that was current at copy time
    (`Clipboard.java:157-173`). Close that image, as any reset does, and the read returns
    null while the bytes on the clipboard are perfectly good: 426 of 840 readings in the
    reference, proved wrong by the next launch reading them back in another process. So a
    witness must name the object that answered it rather than assert a state.
  - **Measure the objection before you refuse on it.** The reason not to save and restore the
    operator's clipboard looked like *the restore is lossy* — measured read-only, a
    plain-text clipboard here offers 28 flavours and Java's `SystemFlavorMap` names a native
    for all 28. The refusal stands on other ground; the reason first given for it was wrong.

- **PowerShell 5.1 splits here-strings passed to native commands** whenever the
  text contains quotes. This has bitten both `gh issue comment --body` and
  `git commit -m`. Write the text to a file and use `--body-file` / `-F`.
- **This desktop is two monitors** — a 2560×1440 primary at 100% and a second
  2560×1440 at 150% beside it — so the desktop is 5120 wide and a *monitor* bound
  is never the desktop's.
- **A browser sits permanently on top**, `PrintWindow` returns black for every
  toolkit tried, and each toolkit needs its *own* always-on-top call.
  [`tools/capture.py`](../../tools/capture.py) solves this and validates every
  capture against a signature colour; [`tools/compose.py`](../../tools/compose.py)
  builds the side-by-side sheets. Reuse both rather than rediscovering them.
- **Do not force `QT_QPA_PLATFORM=offscreen` for tests.** The offscreen QPA
  plugin ships **no font database** on Windows: `MS Sans Serif` 15 pt resolves to
  family `''` at size `-1`, Qt substitutes a wider fallback, and the main window
  measures **976 px instead of 609**. Every font-dependent measurement is
  meaningless there, including the one [ADR 0002](../adr/0002-gui-toolkit.md)
  rests on — a suite forced offscreen passes while measuring nothing. Construct
  widgets without `show()` instead: nothing appears, and metrics are real.
  Anything that needs font metrics should skip loudly when the font will not
  resolve.
