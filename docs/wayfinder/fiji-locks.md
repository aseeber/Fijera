# Two agents, two Fiji launches: the isolation door, measured — #149

**[Two agents, two Fiji launches: the isolation door, measured](https://github.com/aseeber/PyFiji/issues/149)**
asked one question — *is the running Fiji a queue of one, or can it fan out?* — and pointed at an
undocumented door in `ij/Prefs.java` that would remove the biggest shared file if it held.

Read `tools/fiji_locks.py`, `tools/prefs_isolation.py` and `tools/prefs_isolation.js`; the census
lives in the first and the reading in `docs/wayfinder/prefs-isolation.tsv`. This is the part that
belongs in none of them.

## 1. The door holds, under `jjs` and under a real Fiji

`ij/Prefs.java:411-419` reads `System.getProperty("user.dir")` and, if `cwd/IJ_Prefs.txt` exists,
makes that **the** preferences file — reaching the ImageJ directory (`:421-428`) and then
`~/.imagej` (`:431-437`) only when it does not. That was a source reading. Measured, three
conditions × three arms:

| condition | arm | `prefs_dir` | keys | marker |
| --- | --- | --- | --: | --- |
| planted | `jjs` early / late | the planted cwd | 2 | `isolated` |
| planted | **launch** | the planted cwd | 5 | `isolated` |
| bare | `jjs` early / late | `<home>\.imagej` | 196 | absent |
| repo | `jjs` early / late, **launch** | `<home>\.imagej` | 196 | absent |

**The launch arm is the one that decides whether any of this is useful.** `jjs` answering *"the cwd
rung works"* is worth little on its own: every Fiji-side instrument goes through
`ImageJ-win64.exe`, and nothing in ij1's source says whether that launcher preserves the caller's
working directory. It does.

So **a Fiji-side agent gets its own preferences by running from its own directory** — three lines,
no new mechanism, and `~/.imagej/IJ_Prefs.txt` was verified byte-identical (md5) across all eight
launches this ticket took.

Two design choices worth keeping:

* **The instrument is a launcher, not a script.** Every other `jjs` tool records its command line
  in a comment and is run by hand. This one cannot: `cwd` *is* the subject, so a hand-run from the
  wrong directory measures a different condition while looking identical.
* **Three witnesses, disagreeing in both directions.** The planted specimen sets bit 13 of
  `prefs.options`, which this desktop's file leaves clear, and *clears* bit 4, which it sets — so
  `intel_byte_order` and `black_background` move in opposite directions and a marker key appears.
  One witness could be a default; three cannot. ADR 0014's deliberately-disagreeing specimens,
  applied to a preferences file rather than to an image.

**`Prefs.getCustomPrefsPath()` is the one-call witness.** `preferencesPath` is assigned only on
rungs 1 and 2 (`:418`, `:427`), so `null` is not an omission — it *is* "the home directory won".
An instrument that depends on preferences can say which file it used in one call.

## 2. ~~The launch line 26 instrument headers recorded does not run the script~~ — WRONG, see #160

> **CORRECTION.** [Twenty-five launch-produced references, and a launch line that ran
> nothing](https://github.com/aseeber/PyFiji/issues/160) went to measure this section's
> consequence and found the section itself is wrong. **The separator changes nothing**: the
> launcher's own `--dry-run` gives the *same* java command line for five spellings of the form, and
> both the old line and the new one launch the probe and produce its reading. The four launches
> below were spent on three real bugs that were fixed in the same sequence — a `ReferenceError` on
> line one, an empty `PYFIJI_RUN_DIR`, and a live-looking single-instance stub — and removing the
> `--` got the credit. `docs/wayfinder/launch-provenance.md` is the measurement; the rest of this
> section is left as written, because what it got wrong is instructive and the ratchet it built
> survives on a better reason.

This is the ticket's most consequential finding and it was not on its list. Four launches were
spent on it.

```
ImageJ-win64.exe -- --allow-multiple --run <script.js>      # does nothing
```

Both `--allow-multiple` and `--run` are the **launcher's** options. After a `--` they go to
`net.imagej.Main`, which ignores the first silently and answers
`[WARNING] Ignoring invalid argument: --run`. What you get is an ordinary interactive Fiji that
runs nothing and never exits — from outside, **a launch that took four minutes and left an empty
output directory**, which is the same shape as a measurement that ran and found nothing.

`docs/agents/measuring.md:17` recorded that form, and so did 26 instrument headers. All are now the
launcher form, and `tools/fiji_locks.py --check` fails on any copyable `ImageJ-win64` command line
left in the repo — because a form that does not work is worse than no form, and the only way to
keep the correct one is to make the wrong one fail.

**Silently ignoring `--allow-multiple` has a second consequence, and it is a third serialisation
nothing here knew about.** `net.imagej.legacy.SingleInstance` writes
`%TEMP%\ImageJ-<user>-<n>.stub` holding a serialised RMI proxy, and a launch without the flag tries
to hand its arguments to whatever that proxy points at. The first failure said so:

```
[ERROR] Could not connect to existing ImageJ instance... please delete file: ...ImageJ-<user>-7.stub
```

— against a stub dated **29 July**. And the stub is written *even when the flag is passed*, while
every instrument here exits through `Runtime.halt(0)`, which skips the shutdown that would remove
it. So the two hazards compose: each Fiji-side run leaves a landmine for the next launch that
forgets the flag. `--check` reports stubs and never deletes one — a stub holds a host and a port,
not a pid, so nothing can tell whether its owner is alive, and deleting a live one is the mistake
the pid lock exists because somebody made.

## 3. The locks are two, and they are a set rather than a partition

| lock | protects | instruments |
| --- | --- | --: |
| `fiji-session` | a running Fiji's singletons: `IJ_Prefs.txt`, the hardcoded `build/` path, `WindowManager`'s current image | 33 |
| `desktop` | the pointer and the screen — a shown `QMenu` takes a mouse grab | 11 |
| both | it opens a real menu inside a running Fiji, or puts two of them on the screen | 5 |
| neither | nothing shared | 84 |

**These four cells are read back by `--check`.** They said 27, 9 and 27 with *"four instruments hold
both"* beside them, against a live 33, 11 and 5 — a findings doc restating a table is a second copy
of it, and this one had gone stale exactly the way `session-need.tsv`'s row did
([#203](https://github.com/aseeber/PyFiji/issues/203)). `findings()` joins them to `census()` now
rather than asking anybody to proof-read them. The rows overlap on purpose: an instrument holding
both is counted in the first two and again in the third, which is what a set model means.

*29 → 30 with [#328](https://github.com/aseeber/PyFiji/issues/328)*, which is the join doing its
job twice in one iteration: `tools/rank_filters_reference.js` first read as **UNMARKED**, because a
`--measure` flag had moved its `jjs` command line out of the header and `JJS_MARK` had nothing to
match, and then as a stale cell here once the header was restored. Neither would have been noticed
by reading. **An oracle for a class that can open a window is exactly the one this census must
classify**: two of `RankFilters`' arms put a window on the screen and the script deliberately calls
neither, so *"neither lock"* is a claim about what was left out and not only about what was run.

*30 → 31 with [#358](https://github.com/aseeber/PyFiji/issues/358)*, and it is the paragraph above
arriving a second time with the arm named rather than counted.
`tools/contrast_enhancer_reference.js` classifies as **neither** on its first run, because #328's
lesson was already written down and its header carries the `jjs` command line `JJS_MARK` needs. The
arm it leaves out is one: `ContrastEnhancer.equalize(imp)` on a 32-bit image is
`IJ.showMessage("Contrast Enhancer", ...)` and then a `return`
(`ContrastEnhancer.java:253-256`), which with no macro running is a raw modal
`java.awt.Dialog`. So one row of one class had a `desktop` claim in it, the oracle drives the other
eleven groups and not that one, and `docs/wayfinder/contrast-enhancer-rows.md` §6 is the sentence
this cell would otherwise be the only record of.

*31 → 32 with [#433](https://github.com/aseeber/PyFiji/issues/433)*, and it is the third
consecutive **neither** whose classification is a claim about arms left out — except that this
time there were two available and the oracle takes **one of them**.
`tools/shadows_reference.js` drives `Shadows.setup`'s `demo`-on-a-stack guard, which is
`IJ.error` and therefore `IJ.showMessage`, and with `IJ.getInstance()` null that is
`System.out.println` (`IJ.java:805`, `:816-817`) rather than the modal dialog #358's arm would
have been. So the window that made `ContrastEnhancer`'s arm undrivable is **absent by the same
condition that makes this one measurable**, and the census counts a script that reaches a
refusal it would have had to skip in a live Fiji. The arm it does leave out is
`IJ.setupDialog`'s `YesNoCancelDialog` (`IJ.java:1271`), and the header says so: the thread is
renamed and macro options installed, which is ij1's own suppression and the arm
`docs/wayfinder/the-macro-fork.md` is about.

*32 → 33 with [#427](https://github.com/aseeber/PyFiji/issues/427)*, a fourth consecutive
**neither**, and the first where the suppression the paragraph above calls an *arm left out*
is instead the **precondition of the whole table**. `tools/filters_reference.js` renames the
thread and installs macro options before its first row rather than around one group, because
`ij.plugin.filter.Filters` builds a `GenericDialog` inside `run` (`Filters.java:74-76`) and
not in a `showDialog` the runner could decline to call — so a run without the string would
have put a numeric-field dialog on somebody's screen on the first `Add Specified Noise...`
row and 105 rows later still been waiting for it.

*33 → 34 with [#426](https://github.com/aseeber/PyFiji/issues/426)*, a **fifth**
consecutive **neither**, and the first whose classification turns on an arm nothing on this
rung could reach whatever the oracle chose. `tools/filler_reference.js` suppresses
`IJ.setupDialog`'s `YesNoCancelDialog` the way the three entries above do, and its five
`IJ.error` calls need no suppression at all — `IJ.showMessage`'s first statement is
`if (ij!=null)` (`IJ.java:805-806`), so with no instance they print to `System.out` and the
refusals are **measured** rather than skipped, which is #433's arm a second time.

What is left out is different in kind: `Filler.label:124` and `Filler.fill:98` gate on
`IJ.isMacro()`, whose two disjuncts are a private static with no setter and a package-private
`Interpreter.setInstance` (`Interpreter.java:2178`). Those are not arms an author declined to
drive — they are arms **no script on this classpath can reach without an ImageJ instance**,
which is the launch this rung exists to avoid. Four entries in a row have recorded a choice;
this one records a wall, and the difference matters because a choice can be revisited by a
better oracle and a wall cannot.

That has a cost the three entries above did not pay, and it is recorded rather than tidied:
`gd.wasCanceled()` is written only by the Cancel button's action listener, so with the
string in force **no row of that table can carry the cancelled arm**
(`Filters.java:77-80`). Three consecutive entries here have been about an arm an oracle
*chose* not to drive; this is the first about an arm the suppression itself makes
undrivable. `tools/filters_survey.py`'s module docstring is where that is said in the
instrument, and `tests/test_filters.py` drives the arm against PyFiji alone and says in as
many words that it is not a reading of ij1.

[#426](https://github.com/aseeber/PyFiji/issues/426) adds `filler_reference.js` to the
*neither* bucket and its cost is a **gate** rather than a suppression, which is the fourth
distinct shape this section has recorded. `Filler.label:124` and `Filler.fill:98` both open
on `IJ.isMacro()`, and neither disjunct of it can be made true from a script on this
classpath: `macroRunning` is private with no setter and `Interpreter.setInstance` is
package-private (`Interpreter.java:2178`), so reaching either needs an ImageJ instance and
therefore the launch this rung exists to avoid. What is behind the gate is `label`'s counter
and particle arms and `fill`'s `fillValueSet` arm; all three are transcribed from source and
graded by no cell.

**It is not a narrowing of the subject, and that is the part worth keeping.** PyFiji sets
`macroRunning` in `executer.run` — which is `IJ.run` — and never on the click path, so a
menu click and this oracle are on the *same* arm of ij1's own fork. Where the entry above
records an arm a suppression made unreachable, this one records three arms that are
unreachable **from a click in either program**, which is a different thing: the oracle is not
failing to measure what a user does, it is failing to measure what a macro does.

The same oracle found a hazard that belongs beside #89's rather than here, and it is in
`docs/agents/measuring.md` §3: resolving `ij.gui.PointRoi` writes two preference keys of its
own before anything is measured, so `ijPrefs` is non-empty on a run that never opened a file.
The witness for *"this measured ij1 and not this machine"* had to become the key set.

*34 → 35 with [#413](https://github.com/aseeber/PyFiji/issues/413)*, a **sixth** consecutive
**neither**, and the first that **builds a real `java.awt.Dialog` and is still in this
bucket**. `tools/convolver_reference.js`'s `decode` group drives
`Convolver.showDialog(imp, "Convolve...", null)` twelve times, and each call constructs a
`GenericDialog` — which constructs a `Frame` for a parent, a `TextArea`, two `Button`s and
two `Checkbox`es — before `showDialog()` disposes it. Nothing is ever shown, so nothing takes
the pointer or the screen, and the five entries above were all careful to suppress a dialog
rather than to build one.

**The distinction that keeps it here is `setVisible`, not `new`.** A peer is allocated and
`pack()` is never reached, because `GenericDialog.showDialog:1508-1511`'s macro arm is
`dispose()` and nothing else. So the whole of the AWT cost is a window that is created and
destroyed without being mapped, which is the same thing every `java.awt` sizing measurement
in `docs/wayfinder/awt-peer-metrics.tsv` does — and that file is where this rung already
accepted the practice. What would have moved the instrument to `desktop` is the arm the macro
fork removes.

It is also the first entry whose **suppression is load-bearing in the opposite direction**.
The four entries above record arms a suppression made unreachable; here the suppression is
what makes the measured arm reachable at all. `dialogItemChanged` — the method that decodes
the kernel — is called by `GenericDialog.dispose:1948` through `finalizeRecording:1573`, and
`dispose` is what the macro arm does. Without the options string the dialog would block on a
screen nobody is watching; with it, the dialog closes and the closing is the measurement.
`tools/convolver_survey.py`'s module docstring is where that is said in the instrument.

What is left out is `showDialog:88-89`'s `gd.wasCanceled()` arm, for the reason two entries
above give in full, and `save`/`open`/`actionPerformed`, which are behind a pointer on a
`Button` and are named absences in `ij1/convolver.py` rather than arms this oracle declined.

*35 → 36 with [#432](https://github.com/aseeber/PyFiji/issues/432)*, a **seventh** consecutive
**neither**, and the first whose claim about what it left out is that it left out **nothing**.
`tools/salt_and_pepper_reference.js` drives all four methods of
`ij.plugin.filter.SaltAndPepper` at every argument they take, including the two that throw, and
the class has no dialog, no window, no `IJ.error` and no `IJ.isMacro()` gate to be on either
side of. Six consecutive entries have each named an arm — a choice, a wall, a suppression that
closes a door and a suppression that opens one — and the honest entry for this one is that a
forty-four-line class with four methods has nowhere for such an arm to be.

The suppression is still installed and it is still not decoration: `setup:13` is
`IJ.setupDialog`, whose stack arm is the same `YesNoCancelDialog` four entries above suppress,
and the `setup` group drives a seventeen-slice image straight at it. So this instrument
belongs in the bucket for the ordinary reason rather than for an interesting one — which is
worth recording exactly once, because six entries of increasingly subtle arms make the
ordinary case look like an omission.

What it adds to this section is on a different axis: it is the first oracle here to reach a
**package-private instance field** by reflection (`SaltAndPepper.r`, a `java.util.Random`
assigned in a field initialiser), where §1's note in `docs/agents/measuring.md` had only
recorded reflection reaching ij1's package-private *statics*. That reaches no window and takes
no lock; it changes a seed and nothing else, and it is the whole reason a row whose cell
`cell-reproducibility.tsv` records as a **draw** can be graded pixel for pixel here.

*36 → 37 with [#338](https://github.com/aseeber/PyFiji/issues/338)*, an **eighth** consecutive
**neither**, and the first whose claim about what it left out is that it left out **every
public method of the class under measurement**. `tools/command_lister_reference.js` measures
`ij.plugin.CommandLister` and calls neither `run`, nor `listShortcuts`, nor `listCommands`,
nor `getShortcuts`. The reason is one line of a different class: `Menus.java:80` is
`private static int defaultFontSize = IJ.isWindows()?15:0;`, so asking `Menus` anything
initialises it, and all four of those methods do — `Menus.getShortcuts()` first of all, which
at `:1349` is `return shortcuts;` with no lazy build, so on a JVM where nothing made a menu
bar the class behind this row returns null and throws.

What it reaches instead is `addShortcutsToVector`, a **package-private instance method**, by
`Method.setAccessible(true)`, with two `java.util.Hashtable`s of its own. That is the axis the
entry above opened continued by one step: #432 reached a package-private instance *field*
where §1 of `docs/agents/measuring.md` had recorded only statics, and this reaches a
package-private instance *method*. Neither needs a window, a display or a lock.

It is also the first instrument here whose env table carries a **second** negative about
ambient state. Every reference in this bucket records `prefs.loaded` — #89's rule, that a JVM
which read this machine's `IJ_Prefs.txt` measured this machine. This one adds `menus.loaded`,
read out of `ClassLoader.findLoadedClass` because that is the only way to ask *"did this run
touch `ij.Menus`"* which is not itself a touch. `--measure` refuses the reference on either,
which matters here more than usual: a run that had initialised `Menus` would have measured
this install's own accelerators and reported them as ij1's.

*37 → 38 with [#379](https://github.com/aseeber/PyFiji/issues/379)*, a **ninth** consecutive
**neither**, and the second oracle in this bucket to build a real `java.awt.Dialog` — sixteen
of them, on #413's finding three entries above that the line which puts a window on the desktop
is `setVisible` and not `new`. What it adds is that it drives them **through the plugin's own
package-private `showDialog(ImageProcessor)`** rather than through the class's public entry
point: `ij.plugin.Scaler.run` would have gone on to change an image and open a window, and
`showDialog` alone settles the twenty fields the dialog is for and stops. So a reference that
needed the dialog's *arithmetic* — which width, which scale factor, which interpolation — took
it without ever reaching the command.

It is also the first entry here that had to **reset the class between cases**. `Scaler` keeps
nine `private static` fields (`:15-27`) and `showDialog` both reads and writes them, so case N
would otherwise have measured cases 1..N-1 as much as itself; `resetStatics()` puts all nine
back by reflection and the `statics` group records what the field initialisers were. That is a
third use of reflection on this rung after #432's package-private instance field and #338's
package-private instance method, and it is a *write* where both of those were reads — which is
the sentence worth having, because a lock census is about what an instrument disturbs. What it
disturbs is a class's own statics inside a JVM that exits immediately, and nothing else: the
env table's `prefs.keysBefore`/`keysAfter` are both 0 and `prefs.foreign` is empty.

The suppression is load-bearing in #413's direction rather than in the four earlier entries':
the thread is renamed `Run$_scaler` and an options string installed, and without that
`GenericDialog.showDialog` would take `setVisible(true)` instead of `dispose()` and block on a
modal window nobody is watching. The env table carries `thread.name` for exactly that reason —
it is a lock claim in the shape of a provenance cell, and `tools/join_keys.py`'s entry for
`scaler_survey.read_env` is where that is said on the other side.

What it leaves out is the one arm this class has that needs the pointer: `fillWithBackground`
reaches `Toolbar.getBackgroundColor()`, which is a *colour a user picked in the toolbar*. The
oracle does reach it — one of sixteen dialog cases sends the `fill` token — and records ij1
answering; PyFiji refuses by name. That is the reverse of the four entries above, where the
suppression made an arm unreachable: here the arm is reachable, measured, and refused on the
port's side rather than on the instrument's.

*38 → 39 with [#392](https://github.com/aseeber/PyFiji/issues/392)*, a **tenth** consecutive
**neither**, and the first in this bucket to drive a plugin's **whole `run`** end to end rather
than a method underneath it. The nine before it all stopped short of the command on purpose —
#338 called no public method of its subject at all, #379 reached `showDialog` and not `run` —
because `run` is where a class opens a window. `ij.plugin.Stack_Statistics.run` is the one that
does not: it ends at `ResultsTable.show("Results")`, and `ResultsTable.java:1083-1084` is
`tp = IJ.getTextPanel(); if (tp==null) return;` with `IJ.java:730-734` answering null whenever
there is no `ImageJ` instance. So the last statement of the row is a no-op on this rung, and
everything before it — the statistics, the second pass, the table — is real.

The other door it needed is `WindowManager`, which §3's own mechanical test names as a reason to
owe a launch. It does not here, and the reason is worth writing down rather than waving at:
`WindowManager.java:69-76` reads `tempImageTable` keyed by the **calling thread** before it
looks at any window list, so `setTempCurrentImage(imp)` hands `IJ.getImage()` an image without a
window, a display or a session existing. A `WindowManager` touch is a launch claim when it
reaches `getActiveImage()`; through the temp table it reaches a `Hashtable` this script owns.

What it leaves out is nothing on the port's side and one thing on ij1's: the Results **window**.
That is not this reference's absence — `results_table.show` had already ruled where the model
stops, for `ij.plugin.filter.Analyzer`'s *Summarize* row — and it is the one statement ij1
itself declines to execute here. `prefs.keysBefore`/`keysAfter` are both 0 and `prefs.foreign`
is empty, so the run read nothing of this desktop's.

*39 → 40 with [#366](https://github.com/aseeber/PyFiji/issues/366)*, an **eleventh**
consecutive **neither**, and the first in this bucket whose subject is not the class the
oracle spends most of its rows on. `tools/gaussian_blur_3d_reference.js` measures
`ij.plugin.GaussianBlur3D`, and 530 of its 1,455 cells are `ij.ImageStack.getVoxels` and
`setVoxels` — because the z half of a 3D blur never asks the stack for a processor, it moves
a slab of floats through those two methods. A lock census cares about that for one reason: an
`ImageStack` with no `ImagePlus` in front of it has no window to open, so the group that costs
the most rows here is the one that could not have needed a session even in principle.

It reaches `run("")` end to end, as the entry above does, and through the same door —
`WindowManager.setTempCurrentImage`, whose thread-keyed table hands `IJ.getImage()` an image
with no window. What it adds to #392's account of that door is the **other** end of the same
row: `run` opens with a refusal (`:13-16`) whose spelling is `IJ.error`, and
`IJ.java:816-817`'s `ij==null` arm is `System.out.println` rather than a `MessageDialog`. So
the one statement in this class that would put a window on a desktop is the one ij1 itself
declines to make a window of when there is no `ImageJ` instance, and the `composite` group
drives it twice on purpose — once refusing and once not.

The suppression is #379's, for #379's reason: the thread is renamed `Run$_gb3d` and an options
string installed before the `dialog`, `row` and `composite` groups run, because
`Macro.getOptions` gates on the thread's name and without it `GenericDialog.showDialog` takes
`setVisible(true)` and blocks on a modal window nobody is watching. `thread` is in the env
table as the claim that it did.

What it leaves out is **one arm and it is a hyperstack's**: `blurHyperStackZ`'s
`getVolume` is reached, and `Filters3D`'s `filterHyperstack` neighbour is not — that arm needs
`ImagePlus.setImage(ImagePlus)` and is a named absence in `ij1/filters3d.py` rather than
something this oracle declined. `prefs.keysBefore`/`keysAfter` are both 0 and `prefs.foreign`
is empty, so the run read nothing of this desktop's.

*40 → 41 with [#431](https://github.com/aseeber/PyFiji/issues/431)*, a **twelfth**
consecutive **neither**, and the first whose subject is a row that stays in the backlog.
`tools/rotator_reference.js` measures `ij.plugin.filter.Rotator`, whose click stops at
`GenericDialog.addSlider` — so 304 of its 1,516 cells are recorded and **not** compared,
because PyFiji has no `java.awt.Scrollbar` peer metric to draw the widget with. A lock census
cares about that for a reason the eleven entries above have not had to state: an oracle can be
worth building for a row nobody can click yet, and this one is, because the 1,212 cells it
*can* grade are `ImageProcessor.rotate` — four overrides, three interpolation methods and
the bicubic gather `resize` has named as an absence since #94.

It is the **third** oracle in this bucket to build a real `java.awt.Dialog` (after #413's and
#379's), and the first to build one it never intends to drive: the `slider` group calls
`addSlider` on twelve fresh dialogs and reads `defaultText`, `sliderScales` and `sliderDigits`
straight off the instance by reflection, then disposes. `setVisible` is never reached on any of
the twelve, which is #413's finding applied on purpose rather than met by accident — the
line that puts a window on a desktop is `setVisible` and not `new`.

The suppression is #379's and #366's, for their reason: the thread is renamed `Run$_rotator`
and an options string installed before the `slider`, `row` and `setup` groups run. What this
one adds to that account is that the options string is the **subject** rather than the
setting: `Rotator.showDialog:140-147` rewrites the string a macro handed it, appending
` interpolation=None` when it names no interpolation, so the `row` group's eight strings are
measured *after* the class has edited them.

What it leaves out is one arm and it is a click's: `run:56`'s `enlargeCanvas`, which is four
`IJ.run` calls into three other menu rows, two of them unbuilt. It is behind *Enlarge image*,
a checkbox whose static default is `false`, and it is a named absence in `ij1/rotator.py`
rather than an arm this oracle declined. `prefs.keysBefore`/`keysAfter` are both 0 and
`prefs.foreign` is empty, so the run read nothing of this desktop's — and `headless` is in
the env table as a **positive** claim for the first time in this bucket, because a headless run
would have taken `addSlider`'s other branch and measured a dialog this machine does not draw.

*41 → 42 with [#411](https://github.com/aseeber/PyFiji/issues/411)*, a **thirteenth**
consecutive **neither**, and the first whose hardest evidence problem is a class ij1 did not
write. `tools/background_subtracter_reference.js` measures
`ij.plugin.filter.BackgroundSubtracter`, whose default RGB arm goes through
`ColorProcessor.getHSB` and `setHSB` — and those are a loop around `java.awt.Color.RGBtoHSB`
and `HSBtoRGB`, for which the JRE this census names ships **no source at all**: the JDK
directory beside it holds `jre` and nothing else. So 72 of the reference's 3,105 cells are a
6,856-colour sweep and six hue probes, and they are the *citation* rather than a check on one
— ADR 0015's shape, applied to the two statics a row needed.

It is the **fourth** oracle in this bucket to build a real `java.awt.Dialog` (after #413's,
#379's and #431's) and the first to build **seventy-seven** of them: the `row` group drives
`setup`, `showDialog` and `run` end to end on seven specimens under eleven macro option
strings. `setVisible` is reached on none of the seventy-seven, for the same reason as
#431's twelve — the thread is renamed `Run$_bgsub` and an options string installed, so
`GenericDialog.showDialog:1509-1512` disposes instead of showing.

What it leaves out is **one arm, and this is the first entry in this bucket where the
suppression and the arm are the same statement**. `showDialog:112-120` runs only when
`Macro.getOptions()` is null — the six statics written back and
`Prefs.set("bs.background", lightBackground)` — and that is precisely the arm on which the
dialog shows a window. Every entry above could rename the thread and still measure everything
it wanted; here the rename *is* what makes the arm unreachable, so the click's own write is
graded in `tests/test_background_subtracter.py` against the source instead of by a cell. The
env table's `prefs.keysAfter` is 0 and `prefs.foreign` is empty, and on this oracle that is
not only a claim that nothing of this desktop was read — it is the witness that no case
slipped its options string, because the one that did would have written `.bs.background`.

*42 → 43 with [#446](https://github.com/aseeber/PyFiji/issues/446)*, a **fourteenth**
consecutive **neither**, and the first in this bucket that builds **no dialog object at all**
while still having to rename its thread. `tools/transformer_reference.js` measures
`ij.plugin.filter.Transformer`, which has no `GenericDialog` anywhere in its ninety-two lines —
the only thing it asks a user is `IJ.setupDialog`'s *"Process all N images?"*, and that box
belongs to `ij.IJ`. So where #411's oracle constructed seventy-seven dialogs and reached
`setVisible` on none, this one constructs zero.

The rename is still load-bearing, and the reason is the sharper half of the entry.
`IJ.setupDialog:1256-1272` puts up a raw `YesNoCancelDialog` — not a `GenericDialog`, so
`showDialog`'s `Macro.getOptions()!=null` disposal does not apply to it — for any click on a
stack. The arm *before* it (`:1262-1267`) decides the same question from the options string, so
`Run$_transformer` plus `"stack "` is what keeps three of the eight groups off the screen. That
makes this the first entry where the suppressed window is a `java.awt.Dialog` subclass ij1
constructs directly rather than one of its own dialog class's, and the `setup` group grades
**both** arms of the fork it turns on rather than only the one it takes.

What it leaves out is `rotateOverlay:79-90`, and not because of a window: it needs
`ij.plugin.RoiRotator`, which PyFiji has no spelling for, so a cell measuring it would be a
number with nothing on the other side of the comparison. Every specimen is built with no
overlay and `:80`'s `overlay!=null` is false, which is a named absence rather than a skipped
arm — `docs/wayfinder/transformer-rows.md` §8.

*43 → 44 with [#449](https://github.com/aseeber/PyFiji/issues/449)*, a **fifteenth**
consecutive **neither**, and the first whose subject is a **file chooser**.
`tools/writer_reference.js` measures `ij.plugin.filter.Writer`'s eleven `File ▸ Save As` rows,
and every one of the eleven `FileSaver` arms behind them opens with
`getPath` → `new SaveDialog(...)`. So where the fourteen entries above suppress a dialog they
happen to pass on the way, this one suppresses **the thing being measured**: without the
rename there is no reference at all, only eleven modal windows on somebody's desktop.

`SaveDialog`'s own escape is at `:28`, `if (isMacro()) return;`, and it is the earliest of any
dialog in this document — before the default directory is read, before `IJ.showStatus`, before
the `Prefs.useJFileChooser` fork. `Run$_writer` plus `save=[...]` is the whole of it, and the
env table's `options.set` counts the cases that installed one so a case that slipped its string
would be visible as a number rather than as a window.

**And this is the first entry whose oracle cannot claim it read no preferences.**
`SaveDialog.isMacro:65` constructs an `ij.io.Opener` to split the macro path, and that is what
loads this desktop's `IJ_Prefs.txt` — measured, 0 keys before the first chooser and 196 after.
#89's assertion is therefore unreachable here, and what replaced it is stronger for this
subject: the groups that must not touch a chooser run **first**, and `--measure` refuses unless
`prefs.keysBeforeAsks` is still 0. That number is the witness that the two guarded arms —
`saveAsFits()` and `saveAsLut()` on an RGB image — never constructed a `SaveDialog` at all,
which is a sharper claim than *no window appeared* and is the one the ticket's ruling rests on.
`docs/wayfinder/writer-rows.md` §3.

*44 → 45 with [#448](https://github.com/aseeber/PyFiji/issues/448)*, a **sixteenth**
consecutive **neither**, and the first in this bucket that suppresses a dialog by **not
reaching it**. `tools/unsharp_mask_reference.js` measures `ij.plugin.filter.UnsharpMask`, whose
`showDialog:69` is a plain `GenericDialog` — so every entry above it would have renamed the
thread, installed an options string and driven the method. This one does not drive
`showDialog` at all, and says so in its header rather than leaving the omission to be inferred.

The reason is that the two things behind that dialog are reachable without it and the third
is not. The remembered defaults are `private static double sigma` and `weight`, read off the
fields by reflection; the pre-1.38u `gaussian=`→`radius=` rewrite and the `sigma/2.5` that
pairs with it are `String` and `double` work either side of the dialog rather than through
it. What is left is `dialogItemChanged`'s veto predicate, which needs a live dialog to read
numbers from — so it is **not measured here at all** and `tests/test_unsharp_mask.py` pins it
against the source text, saying in as many words that it is a reading. That is the first time
this bucket has answered *"what about the window"* with a named gap instead of a suppression,
and it is the honest answer for a class whose dialog holds two numeric fields and nothing else.

*45 → 46 with [#447](https://github.com/aseeber/PyFiji/issues/447)*, a **seventeenth**
consecutive **neither**, and the first in this bucket that had to be told which *overload* to
call. `tools/translator_reference.js` measures `ij.plugin.filter.Translator`,
`ImageProcessor.translate` and `getPixelInterpolated`; its `row` group renames the thread
`Run$_translator` and installs an options string the way fifteen of the sixteen above it do,
and it adds one thing none of them needed — it forces `IJ.macroRunning` by reflection, because
`Translator.showDialog:46-47` branches on `IJ.isMacro()` and `Macro.setOptions` does not make
that true (`IJ.java:440-442`). An oracle that only set options would have measured one arm of
that `if` and reported the other as unreachable.

**The overload is the hazard this entry adds to the list, and it cost a `THREW` row to find.**
`ij.gui.Overlay` has both `translate(int,int)` and `translate(double,double)`, and Nashorn
picks between them by the *value*: `ov.translate(15, 15)` resolves to the int one and
`ov.translate(3e9, 0)` resolves to neither and throws `NoSuchMethodException`. So the first run
of the `overlay` group measured the wrong overload on five cases and failed loudly on the
sixth — which is the good outcome, because `--measure` refuses on any `rows.threw` and the
silent five would otherwise have been a table about a method the row does not call.
`ov["translate(double,double)"](dx, dy)` is the fix, and it is now a bullet of
`docs/agents/measuring.md` §1's Nashorn list — beside the `"" + aJavaDouble` entry the
same run produced, where a reflected `15.0` printed as `15` because Nashorn converts a
boxed `Double` through a JavaScript number.

`prefs.loaded` is `false`, `ij.instance` is `null`, and `prefs.keysBefore`/`keysAfter` are both
**0** — nothing on this desktop was read, before or after. Findings in
`docs/wayfinder/translator-rows.md`.

*46 → 47 with [#428](https://github.com/aseeber/PyFiji/issues/428)*, an **eighteenth**
consecutive **neither**, and the first in this bucket that had to name a call it **refuses to
make because making it would not return**. `tools/fractal_box_counter_reference.js` measures
`ij.plugin.filter.FractalBoxCounter` and `ij.measure.CurveFitter`'s one minimizer-free fit, and
its header says in as many words that a box size of `0` hangs ij1: `:166` is `x+=size`, `:167`
tests `x+size>=right`, and neither moves for a zero size over a roi of positive width, so the
`do/while` at `:162-178` never ends. Every entry above this one names an arm the oracle
*chose* not to drive — a dialog, a suppression, a gate, an overload. This one names an arm that
would have taken the instrument with it, and the finding is recorded in
`tests/test_fractal_box_counter.py` as the two expressions that cause it rather than as a call.

**Three things are left out and the third is the row's own answer.** `run` is never called
(`:50` is a `java.awt.Dialog` and `:54` shows it), `plot()` is never called (`:216` is
`ij.gui.Plot`), and `rt.show("Results")` is never called (`:237` is a `TextPanel`). So the
instrument reaches `FindMargins` and `count` — both **package-private instance methods**, by
`Method.setAccessible(true)`, which is #338's axis one class along — and spells `doBoxCounts`'
and `plot`'s statements out around them. That is the third distinct reflection shape on this
rung after #432's package-private instance field and #379's static reset, and it reaches no
window and takes no lock.

`prefs.loaded` is `false` and `ij.instance` is `null`, and the first is load-bearing for a
subtler reason than usual here: **no statement of this row reads a preference**, but
`ij.measure.ResultsTable`'s class load reaches `Analyzer.getPrecision()`, so a run that had
loaded this desktop's file would have written this team's decimal places into the `rt` group's
cells and nothing would have said so. The env table adds one negative none of the seventeen
above it has — `statics.unmoved`, which says `FractalBoxCounter.sizes` and `.blackBackground`
were the same at the end of the run as at the start, so the table's later groups measured the
same remembered defaults its first group read. Findings in
`docs/wayfinder/fractal-box-count-rows.md`.

*47 → 48 with [#414](https://github.com/aseeber/PyFiji/issues/414)*, a **nineteenth**
consecutive **neither**, and the second in a row whose classification turns on a call it
declines to make — with the reason the other way round. #428's refusal is a call that *would
not return*; this one is a call that **would be seen**.
`tools/fft_filter_reference.js` measures `ij.plugin.filter.FFTFilter`, and
`filterLargeSmall:400-404` ends `new ImagePlus("Filter", f).show()` whenever the private static
`displayFilter` is true. Setting it would put a window on this desktop and take this instrument
out of this bucket, so it is pinned false and the env table carries `displayFilter.set` — the
first cell in this census that is a **gate on the instrument's own classification** rather than
a record of what ij1 did. `fft_filter_survey.measure` refuses a table whose value is anything
but `false`, so the claim in this row of the census is enforced by the tool that writes it.

The branch is not left unanswered: `tests/test_fft_filter.py` drives it with `ImagePlus.show`
recorded rather than performed, which is the division this bucket exists to make — a reference
may not open a window, and a test in a headless process may stub the method that would.

Four things are left out and only the first is a dialog. `setup` is never called (`:50` reaches
`showBandpassDialog`, whose `:410` is a `java.awt.Dialog`); `run` is never called, because it is
one statement over `filter`; `displayFilter`'s branch is refused above; and `IJ.error`'s message
box is reached only under `IJ.redirectErrorMessages()`, which sends it to `System.out` with no
`ij.ImageJ` instance to draw one. So the instrument reaches `filter` and `filterLargeSmall` —
both **package-private instance methods**, by `Method.setAccessible(true)` — and sets the ten
private statics the dialog would have written, which is #428's reflection shape applied to a
class whose whole parameter surface is static.

`prefs.loaded` is `false`, `ij.instance` is `null`, and the run put 208 whole-pipeline rows
through `ij.process.FHT` — the first at **float** precision and the first through
`inverseTransform` at all. The engine has had one measured cell since #352 and it is
`Process ▸ FFT ▸ FFT`'s 16×16 **8-bit** power spectrum, so everything below the log scale was
quantised away. Findings in
`docs/wayfinder/fft-filter-rows.md`.

`prefs.loaded` is `false` and `ij.instance` is `null`, and on this oracle the first of those is
load-bearing twice over: everything below the row reaches `GaussianBlur.blur1Direction`, which
reads `Prefs.getThreads()` at `GaussianBlur.java:277`, so a run that had loaded this desktop's
file would have measured the team's thread count in every one of its 126 rows. The env table
records the count it did use (24) beside the claim that it came from ij1's default rather than
from here. `docs/wayfinder/unsharp-mask-rows.md` §2.

*48 → 49 with [#368](https://github.com/aseeber/PyFiji/issues/368)*, a **twentieth** consecutive
**neither**, and the first whose classification turns on an arm that **writes** to the state the
bucket is defined by. Every entry here records `prefs.loaded` — #89's rule, that a JVM which read
this machine's `IJ_Prefs.txt` measured this machine — and every one of them could read that cell
as `keysAfter > 0`, because no oracle in this bucket had ever *set* a preference.
`tools/grouped_z_project_reference.js` does: `GroupedZProjector.java:20-22` hands a hyperstack to
`ZProjector.run2`, whose `:174` is `Prefs.set("zproject.method", method)`, and the `run` group
drives that arm on purpose. So the one cell becomes two — `prefs.loaded` is `keysBefore > 0`, *did
this JVM read the file*, and `prefs.written` is *did a case leave a key behind for the next one* —
and `clearForeignPrefs()` puts the table back between cases. Both are `false` and `-`.

It shares the shape of #379's entry above in one more way and inverts it in another: it drives a
package-private method by `setAccessible(true)` (`showDialog(ImagePlus)`), and it reads a real
`java.awt.Dialog` back out of **`java.awt.Window.getWindows()`** — AWT's own register — because
`showDialog` builds its dialog as a local and disposes it. Constructed, never shown: under macro
options `GenericDialog.showDialog` is `dispose(); return;` (`:1509-1512`) and no peer is realised,
which is #413's finding that the line putting a window on this desktop is `setVisible` and not
`new`, used here to *read* a widget rather than to settle one.

What it leaves out is nothing of this class — all four of `GroupedZProjector`'s methods run, both
arms of `run`'s hyperstack test included. `ImagePlus.show()` is reached and does not build a
window, because `macroRunning` is set by reflection and there is no `ij.ImageJ`, which sends it
down `setTempCurrentImage` (`ImagePlus.java:1123-1131`). Findings in
`docs/wayfinder/grouped-z-project-rows.md`.

*49 → 50 with [#374](https://github.com/aseeber/PyFiji/issues/374)*, a **twenty-first** consecutive
**neither**, and the first whose `prefs.loaded` cell decides **pixels**. Every entry above it reads
that cell as hygiene: the oracle opened no file, so nothing of this machine got in. Here
`Toolbar.foregroundColor` and `backgroundColor` are `Prefs.getColor(Prefs.FCOLOR, Color.white)` and
`getColor(Prefs.BCOLOR, Color.black)` at their *declarations* (`Toolbar.java:102-103`), and
`MontageMaker.makeMontage2:171-199` fills the whole montage with one of them and the border bars
with the other — so a JVM that had loaded `IJ_Prefs.txt` would have written the team's toolbar into
1,080 committed pixel digests and every one of them would have looked like ij1's. `toolbar.
foreground` and `toolbar.background` are in the env table for that reason, white and black, beside
the `keysBefore` of 0 that says why.

It is #368's entry from the other side in a second way. That one needed `prefs.written` because one
arm of its row *writes* a key; this one writes none, and the pair is what makes the split of that
cell a general shape rather than one oracle's quirk: `loaded` is about the reference's honesty and
`written` about its cases' independence, and a given row needs one, the other, or both.

Three things are left out and the third is somebody else's absence. `drawLabel` (`:267-280`) **is**
measured — the oracle draws the labels ij1 draws, and it is PyFiji that gates those 52 cells on
`ImageProcessor.drawString`; what the oracle never calls is `run`'s composite arm (`:37-59`, which
needs `ImagePlus.getImage` and therefore a rendered `java.awt.Image`), no window is built on either
side (`macroRunning` by reflection, `setTempCurrentImage`), and `ChannelSplitter.split`'s hyperstack
arm is reached through `makeHyperstackMontage:250` — which is where this ticket found a PyFiji
refusal that was wider than the absence behind it. Findings in `docs/wayfinder/montage-rows.md`.

*50 → 51 with [#409](https://github.com/aseeber/PyFiji/issues/409)*, a **twenty-second**
consecutive **neither**, and the first whose header had to say what it refuses to *call* rather
than what it opens. Two statements of `ij.plugin.ZAxisProfiler` would have put a window on this
desktop and the oracle steers round both. `run:51` is `plot.show()`, and `ij.gui.PlotWindow` is an
`ImageWindow` subclass with **no macro arm** — `ImagePlus.show()` has one, which is what every
entry above this reaches for, and a `Plot` does not — so `run` is not driven at all and the
door is `getPlot()`, which returns the object without showing it. `getHyperstackProfile:161`'s
`GenericDialog` is the other: every four-dimensional hyperstack opens it on a click, and the thread
rename to `Run$_zaxis` plus `Macro.setOptions` sends `showDialog()` to `dispose(); return;`
(`GenericDialog.java:1509-1512`). #374's entry needed reflection to keep a window off the screen;
this one needed a **different public method**, which is the cheaper answer when the class has one.

`prefs.loaded` is read here as neither hygiene nor pixels but as an **option word**:
`Analyzer.getMeasurements()` is `Prefs.getInt(MEASUREMENTS, AREA+MEAN+MIN_MAX)`, and
`getZAxisProfile:223` hands it to every `ImageStatistics` call on the path, so a JVM that had
loaded `IJ_Prefs.txt` would have measured the team's *Set Measurements* dialog.
`analyzer.measurements` is in the env table at **19** for that reason. What the oracle leaves out
is `run`'s four statements and everything below `:105`; what it leaves *in* is the whole of
`getPlot`, including the profile this port cannot finish. Findings in
`docs/wayfinder/z-axis-profile-rows.md`.

*51 → 52 with [#386](https://github.com/aseeber/PyFiji/issues/386)*, a **twenty-third**
consecutive **neither**, and the first whose reading of `prefs.loaded` is that the run measured
**the wrong side of a fork on purpose**. `tools/slicer_reference.js` drives
`ij.plugin.Slicer.run` itself — the real door, not a public method underneath it — and two of
its statements would otherwise build a peer. `showDialog:314`'s `gd.showDialog()` is answered
the way the entry above answers its dialog, by `Macro.setOptions` on a thread named
`Run$_reslice`; `run:87`'s `imp2.show()` is answered by **planting `IJ.macroRunning`**, because
`ImagePlus.java:496` is `(IJ.isMacro() && ij==null) || Interpreter.isBatchMode()` and the first
arm is `setTempCurrentImage` and a return. That is #374's reflection used for the other half of
a click: #374 kept a window off the screen, this keeps the *result's* window off it while still
reading the result.

`prefs.loaded` is `false` here and the oracle does not want it any other way, which no entry
above has had to say. `Prefs.avoidResliceInterpolation` is bit 29 of `prefs.options`, it is in
ij1's own `defaultOptions` (`Prefs.java:552`), and the static is written **only** by
`loadOptions` — so an unloaded JVM answers Java's `false` where the shipped word answers `true`,
and the two sides of `--compare` would be answering different questions. The oracle therefore
**plants** the static per case and records the unloaded value beside `prefs.loaded` as
`avoidResliceInterpolation.unloaded`. A witness cell that says what the absent file would have
changed is what turns `prefs.loaded=false` from hygiene into a measurement, and this is the
third shape of that after #374's colours and #409's option word. Findings in
`docs/wayfinder/reslice-rows.md`.

*53 → 55 with [#378](https://github.com/aseeber/PyFiji/issues/378)*, a **twenty-fifth**
consecutive **neither** and the first ticket to bring **two** of them at once, because one of
its two oracles does not measure a row at all. `tools/scale_bar_reference.js` is the ordinary
shape — 294 cases of `ij.plugin.ScaleBar` driven through reflection on a bare JVM, no window,
no preference read. `tools/glyph_ink_reference.js` is the other, and what it writes is not a
reference under `docs/wayfinder/` but a **run-time asset** at `src/pyfiji/ij1/glyph_ink.txt`:
the rasterized pixel box of every glyph `ImageProcessor.getStringWidth` can measure a string
with, which is the second shipped font table after `font_advances.txt` and exists for that
one's reason — the numbers come out of a hinting engine and a rasterizer, so they are measured
rather than derived.

**Neither lock, and the second oracle is why that is worth saying twice.** An asset `src/`
imports at run time is the kind of thing a reader expects to have come off a screen; it did
not. `jjs -cp ij-1.54p.jar` builds a `ByteProcessor`, sets a font on it and asks
`getStringBounds` 17,024 times, and the only thing on this desktop it touches is the jar.

`prefs.loaded` is `false` for both. Nothing in `ScaleBar` reads a preference at all — its
configuration is a JVM static rather than a `Prefs` key — so the witness cannot fire here, and
it is recorded anyway because *"this class does not read preferences"* is a reading where
`prefs.loaded` is a measurement. What the scale-bar oracle has instead is `sConfig.restored`:
`private static final ScaleBarConfiguration sConfig` is written **in place** by
`persistConfiguration`, so a case that left it moved would make every case after it measure
the one before. `final` stops an assignment and not a `Field.set`, and restoring it by
`updateFrom` would have run the very defect the `config` group exists to measure — so the
oracle writes its sixteen fields back one at a time. Findings in
`docs/wayfinder/scale-bar-rows.md`.

*52 → 53 with [#376](https://github.com/aseeber/PyFiji/issues/376)*, a **twenty-fourth**
consecutive **neither**, and the first whose oracle lets a driven click **raise** and records the
exception as a cell. `tools/projector_reference.js` drives `ij.plugin.Projector.run` the way the
entry above drives `Slicer.run` — `Macro.setOptions` on a thread named `Run$_project` for the
dialog, a planted `IJ.macroRunning` for the three `show()` calls, one per arm — and one of its
fifty-nine clicks throw `java.lang.ArithmeticException` out of ij1's own depth cue, because
`doOneProjectionZ:704-705` builds its z range from the slice count and a one-slice volume makes
it a point. A run that treated that as a failure would have lost the finding, so the oracle
counts it as `cases.threw` and keeps `rows.threw` for a case that failed for a reason nobody
predicted. **The two numbers are a different question each**, and that distinction is what this
entry adds to the family: every oracle before it had only the second.

`prefs.loaded` is `false` here for the entry above's reason with a different preference.
`doRGBProjections:232-233` clears `Prefs.useInvertingLut` and `:260` puts it back with no
`finally` between them, so the flag is one of the things every case reads afterwards;
`useInvertingLut.unloaded` records what an unloaded JVM answered before any case ran. Findings
in `docs/wayfinder/projector-rows.md`.

*53 → 54 with [#387](https://github.com/aseeber/PyFiji/issues/387)*, a **twenty-fifth**
consecutive **neither**, and the first whose oracle **writes** into a static rather than reading
one. `tools/stack_combiner_reference.js` drives `StackCombiner.combineHorizontally` and
`combineVertically` — not `run`, because `showDialog:140` opens on
`WindowManager.getIDList()` and that list is fed by `addWindow(Window)`, which takes a peer, so
the click is the one member of this family that a headless JVM genuinely cannot reach. What it
does instead is plant `Toolbar.backgroundColor` by reflection for half its cases: the bare JVM's
background is black, the fill under test writes index 0 on a grey ramp, and
`ip.createProcessor` has already written zeros there — so on the default the statement and its
absence are the same pixels.

**That makes the plant part of the measurement rather than part of the setup**, which is the
`prefs.loaded` family's third form after #374's colours and #409's option word and is why the
env table carries *two* cells for it: `toolbar.background.unloaded` says what the machine would
have answered and `toolbar.background.restored` says the oracle put it back, and `--measure`
refuses when the two disagree. The setter is avoided on purpose —
`Toolbar.setBackgroundColor:964-968` also calls `repaintTool` and `ColorPicker.update`, two more
chances for a headless JVM to reach for a peer — so the field is written directly and this
entry's whole claim to *neither* rests on that. Findings in
`docs/wayfinder/stack-combiner-rows.md`.

*54 → 55 with [#410](https://github.com/aseeber/PyFiji/issues/410)*, a **twenty-sixth**
consecutive **neither**, and the first in this bucket whose oracle **writes 34 files to disk**.
`tools/avi_writer_reference.js` calls `AVI_Writer.writeImage(imp, path, compression, quality)`
once per specimen per compression and reads every byte back. It touches no window — the chooser
and the compression dialog are both in `run`, which it never calls — but it is the first entry
here for which *"nothing shared"* has to be a claim about the **filesystem** rather than about
the screen or the preference table. The answer is `build/avi-writer-out/`, which is gitignored,
outside the `build/` path the `fiji-session` lock protects, and named per specimen so two runs
of the same oracle overwrite each other rather than interleaving.

**And the classification would be wrong for two of its three arms if they ran anywhere else.**
The PNG and JPEG cases go through `javax.imageio`, which loads the JDK's image-writer service
providers — a scan of `META-INF/services` on the classpath. Under this launcher that classpath
is one jar, so the providers are the JDK's own and the bytes are reproducible from the JDK
version alone; inside a Fiji they would be whatever the plugin jars register. That is not a lock
question and it is on this list anyway, because it is the same shape as one: *an oracle's answer
depends on what else is loaded.* Findings in `docs/wayfinder/avi-writer-rows.md`.

*55 → 56 with [#429](https://github.com/aseeber/PyFiji/issues/429)*, a **twenty-seventh**
consecutive **neither**, and the first in this bucket that calls a method whose own last
statement **shows a window**. `tools/line_graph_reference.js` drives
`LineGraphAnalyzer.analyze(imp)` end to end, and `:180` is `plot.show()` — there is no
`getPlot()` seam the way `ij.plugin.ZAxisProfiler` has one (#409, the twenty-second entry
above), so every previous answer this bucket has given to *"what about the window"* is
unavailable. It does not suppress the dialog, because there is no dialog; it does not decline
to call the method, because the method is the row.

**What it does instead is take the class's own no-window arm, and then make being wrong about
that arm safe.** `Plot.show():1641` returns without a `PlotWindow` when
`IJ.macroRunning() && IJ.getInstance()==null`, and `IJ.macroRunning()` is a private static that
only `IJ.run`, `IJ.open` and `IJ.newImage` write — so `Macro.setOptions` on a renamed thread,
the fork sixteen entries here use, does **not** move it (`IJ.java:434-436`). The oracle sets the
field by reflection, which is #447's move one class over. And it additionally sets
`java.awt.headless` before any AWT class loads, so that a reading of `:1641` that turned out to
be wrong would throw `HeadlessException` out of the constructor instead of opening a window on
somebody's desktop. `frames.up` and `windows.open` are recorded in the env table and
`--measure` refuses a run where either is non-zero.

That pair — *take the arm, and make the other arm harmless* — is the shape this entry adds to
the list, and it is the honest one for a subject with no seam: every entry above it could
choose not to reach the window, and this one could only choose what happens if it did.
Findings in `docs/wayfinder/line-graph-rows.md`.

*56 → 57 with [#408](https://github.com/aseeber/PyFiji/issues/408)*, a **twenty-eighth**
consecutive **neither**, and it is the entry above with its second guard **taken away**.
`tools/xy_coordinates_reference.js` drives `XYCoordinates.run("")` end to end, and the row
builds a `ij.gui.GenericDialog` at `:57` — which `extends java.awt.Dialog`, whose
`Window.init` opens with `GraphicsEnvironment.checkHeadless()`. So `java.awt.headless`, the
belt #429 wore under its braces, is **unavailable here**: setting it throws out of the
constructor and the row is never measured at all. Every earlier entry in this bucket that set
it could; this is the first subject that forbids it.

**What replaces a guard that cannot be set is a bound on being wrong.** Each of the 26 cases
runs on its own `Run$_…` thread and the driver `join`s it with a twenty-second timeout; a
thread still alive when that expires is a thread sitting inside a modal `setVisible(true)`, so
the driver records `TIMEOUT`, flushes what it has and calls `Runtime.halt(1)`, which takes the
window with it. The thread also refuses to start the row unless `Macro.getOptions()` is
non-null **and** contains `path=` — the reading `ij.io.SaveDialog:57-79` turns on, stated as a
precondition rather than assumed. Being wrong therefore costs twenty seconds of a dialog
nobody is looking at instead of a session somebody has to come and close.

**And the census cell it writes is a different cell from every entry above.**
`java.awt.Window.getWindows()` counts **17** here, because a `GenericDialog` is a `Window` and
each full-image case builds one and `dispose()`s it inside `showDialog` — a disposed window
stays in that list until it is collected. So the raw count is the number of dialogs the run
built and says nothing about the screen. `env.windows.open` is `isShowing()` over the same
list and is **0**; `env.windows.constructed` carries the 17 beside it, and `--measure` refuses
on the first and reports the second. A guard that had counted the wrong one would have been
red on a run where nothing was ever shown, which is the failure this pair is written against.
Findings in `docs/wayfinder/xy-coordinates-rows.md`.

*57 → 58 with [#390](https://github.com/aseeber/PyFiji/issues/390)*, a **twenty-ninth**
consecutive **neither**, and it is the entry above run twice — which is the whole of what it
adds. `tools/stack_reducer_reference.js` drives `StackReducer.run("")` under macro options on
the same terms: no `java.awt.headless`, because `showDialog:44` builds a `GenericDialog` too;
the same per-case `Run$_…` thread with a twenty-second `join` and a `Runtime.halt(1)` on a
survivor; the same `isShowing()` count for `env.windows.open`, and the same 0.

**The second run is what settles the cell the first one guessed at.** #408 recorded
`env.windows.constructed` at **17** and read it as *the number of dialogs the run built*. That
reading is wrong in a way one run could not show: this oracle builds twelve dialogs on every
run, and four runs of it — one of them byte-identical in every other cell — answered **12, 9,
11 and 6**. `java.awt.Window.getWindows()` returns what has not been collected yet, so the
number is the garbage collector's and not the instrument's. There is therefore **no
`windows.constructed` cell here**, only the comment at the count saying what was measured and
why it is not a column, and `--measure` reads two guard rows where #408's reads three. A cell
that changes without the subject changing is not evidence that a window stayed shut; it is a
cell that will one day be the only thing standing between a green `--measure` and a dialog on
somebody's screen. Findings in `docs/wayfinder/stack-reducer-rows.md`.

*58 → 59 with [#450](https://github.com/aseeber/PyFiji/issues/450)*, a **thirtieth**
consecutive **neither**, and it is the first of the three above whose subject builds no
`java.awt.Window` at all. `tools/xy_writer_reference.js` drives
`XYWriter.saveXYCoordinates(imp)` under macro options on the same per-case `Run$_…` thread
with the same twenty-second `join` and the same `Runtime.halt(1)` on a survivor — but
`ij.plugin.filter.XYWriter` has no `GenericDialog` in it, and `ij.io.SaveDialog`'s constructor
returns at `:28-29` before it makes anything, so the run's `Window.getWindows()` is **empty**
rather than a number the collector decides.

**So the three entries together are the argument for keeping the thread guard where the window
count cannot be relied on.** #408 read the count as a measurement, #390 showed it was the
collector's, and this one has nothing to count and keeps the `join` anyway: the bound that
says no dialog reached the screen is the thread that could not survive one, not the list of
windows that have not been collected. `env.windows.open` and `env.frames.up` are both 0 here
and `--measure` still refuses on `threads.timed.out` first. Findings in
`docs/wayfinder/xy-writer-rows.md`.

*59 → 60 with [#430](https://github.com/aseeber/PyFiji/issues/430)*, a **thirty-first**
consecutive **neither**, and the first entry in this bucket that starts a `Run$_…` thread
**twice per case**. `tools/roi_writer_reference.js` drives `RoiWriter.saveRoi(imp)` and then
drives it again over the same file, because the whole finding of that row is that the second
save is not the first — so the run takes 48 threads over 24 cases where every entry above it
takes one apiece, with the same twenty-second `join` and the same `Runtime.halt(1)` on a
survivor.

**That doubling is the reason to say the bucket is about what an instrument *can* touch and
not about how much it does.** Nothing changes: `ij.plugin.filter.RoiWriter` has no
`GenericDialog`, `ij.io.SaveDialog`'s constructor returns at `:28-29`, and the only thing
either drive opens is a `FileOutputStream` under `build/`. A census keyed on *counts* would
have had to think about this entry; one keyed on *resources* does not, and this is the first
arrival that puts the difference on the table. `env.windows.open` and `env.frames.up` are both
0 and `--measure` refuses on `threads.timed.out` first, unchanged.

There is one more thread per run beyond the 48, and it is worth naming because it was the
first place in this bucket where an instrument builds the refused mechanism on purpose — #355
is the second, and calls this one *"the only"* no longer:
`saveDialogName` constructs a real `ij.io.SaveDialog` under macro options, five times, to
record what `getFileName()` answers for each basename the cases drive. It takes the macro arm
like every other `SaveDialog` in this table and returns before it makes a window — which is
exactly the claim `env.sdname.*` exists to hold down. Findings in
`docs/wayfinder/roi-writer-rows.md`.

*60 → 61 with [#373](https://github.com/aseeber/PyFiji/issues/373)*, a **thirty-second**
consecutive **neither**, and the first entry in this bucket that reaches its subject with
`Field.setAccessible(true)`. `tools/measurements_writer_reference.js` opens six private fields
of `ij.measure.ResultsTable` — `title`, `delimiter`, `quoteCommas`, `saveColumnHeaders`,
`precision` and `renameWhenSaving` — because the row's headline finding is about a table
called something other than `"Results"`, and `title` has no setter at all: `show(String)`
writes it at `:1070` and needs an `ij.text.TextWindow`.

**That is the reason this entry belongs in the census and not merely in the tally.** The
public route to the same specimen is `rt.show("My Data")`, which puts a window on the screen
— an instrument that took it would hold `desktop`, and would be the first `neither` ever to
have drifted there by accident. Reflection is what keeps the classification true: it reaches a
window-gated behaviour with no window, and `env.reflect.<field>` records every field it
opened, so the reach is declared rather than assumed. #338 reached a package-private *method*
this way and #432 a package-private *field*; this is the same axis on a private one, and it is
the first time that axis has been what separates the two buckets rather than what made an
oracle possible at all.

Thirty-five threads over thirty-five cases, one apiece, the same twenty-second `join` and the
same `Runtime.halt(1)` on a survivor. Nothing here constructs a `java.awt.Window`: every case
hands a writer a path, so `ij.io.SaveDialog` is never reached, and `IJ.error` with
`IJ.getInstance()` null prints and returns rather than building a `MessageDialog`.
`env.windows.open` and `env.frames.up` are both 0 and `--measure` refuses on
`threads.timed.out` first, unchanged. Findings in
`docs/wayfinder/measurements-writer-rows.md`.

**61 → 62 with [#355](https://github.com/aseeber/PyFiji/issues/355)**,
`tools/circular_roi_maker_reference.js`, a **thirty-third** consecutive **neither** — and the
first
in the bucket that **constructs ten `java.awt.Dialog`s and still belongs in it.** `ij1`'s
`GenericDialog` extends `Dialog`, so the `slider` group builds a real one per case to reach
`addSlider`'s four-argument overload, and the `run` group reaches a second one through
`CircularRoiMaker.showDialog:37`. None of them is *shown*: nothing calls `showDialog()`
outside a thread that has `Macro.setOptions` set, and under options `GenericDialog.showDialog`
disposes at `:1509-1512` instead of going modal.

**A window that exists is not a window that took the screen, and the census cannot tell them
apart by reading the source.** So this instrument's `--measure` refuses on
`env.windows.open != 0` as well as on `prefs.loaded` and `ij.instance` — three post-conditions
where the bucket's other entries carry two, because this is the first one where a peer could
have been realised by a single missing `if`. Findings in
`docs/wayfinder/circular-roi-maker-rows.md`.

**62 → 63 with [#357](https://github.com/aseeber/PyFiji/issues/357)**,
`tools/composite_converter_reference.js`, a **thirty-fourth** consecutive **neither** — and
the first in the bucket whose membership was **bought by one assignment rather than
inherited**. `Image ▸ Color ▸ Make Composite` ends three of its four arms in
`ImagePlus.show()`, and `ImagePlus.java:496` sends that to the headless arm only under
`(IJ.isMacro() && ij==null) || Interpreter.isBatchMode()`. One of the oracle's two doors sets
`macroRunning` **false** on purpose — it is the fork the row dispatches on — so without the
second disjunct thirteen of its twenty-six drives would each have built a real
`ij.gui.ImageWindow` on this desktop. `Interpreter.batchMode = true` is the statement that
makes the bucket true, and the paragraph above is why that is worth a sentence: a window that
exists is not a window that took the screen, and here a window would have been *shown*.

So `env.batchMode` is read back beside `env.windows.open` and `--measure` refuses on both —
the flag as well as its effect, because a reference taken with the flag false would be a
reference taken on a screen and the window count alone cannot say it was not merely closed.
Findings in `docs/wayfinder/composite-converter-rows.md`.

**63 → 64 with [#367](https://github.com/aseeber/PyFiji/issues/367)**,
`tools/grid_reference.js`, a **thirty-fifth** consecutive **neither** — and the first in the
bucket that **writes a preference on purpose**. `Grid.saveSettings` is `Prefs.set("grid.options",
…)` and driving it is one of the seven groups, so the `prefs.loaded` post-condition every other
entry here reads at *exit* would have called this oracle's own write *"this machine's
IJ_Prefs.txt arriving"* — #89's check firing on the thing it exists to distinguish from.

So this one reads `prefs.keysBefore` instead, which is the question that check was always
asking, and adds `prefs.foreign` as the second half: each case removes the key it wrote in its
own `finally`, and a run that left one is refused. Two post-conditions where the entry above
carries three and the rest carry two, and they are not weaker — they are the same question
asked of the moment it can still be answered. Findings in `docs/wayfinder/grid-rows.md`.

**64 → 65 with [#389](https://github.com/aseeber/PyFiji/issues/389)**,
`tools/stack_plotter_reference.js`, a **thirty-sixth** consecutive **neither** — and the first in
the bucket that **shows an image on purpose**. `StackPlotter.run:85` is `output.show()` and the
oracle drives the whole row, so the default path through `ImagePlus.show()` is `:511`'s
`new StackWindow(this)`: a window, on somebody's desktop, from an instrument in the *neither*
bucket.

What keeps it here is one reflected call. `Interpreter.setBatchMode(true)` — package-private at
`Interpreter.java:2182`, so `getDeclaredMethod` plus `setAccessible` — sends `show()` down
`ImagePlus.java:496-503` into the batch image table instead, and the oracle turns it off again
before it writes the env row. So this entry carries **four** post-conditions where the rest carry
two: `windows.open`, `ij.instance`, `prefs.loaded` and `batch.mode`, and the fourth is the one
that is new. A run that left batch mode *on* would pass the window check and then make the next
instrument in a shared JVM silently stop showing windows — a hazard whose only symptom is
success, which is the shape `docs/agents/measuring.md` §1 says to read back rather than assume.
Findings in `docs/wayfinder/stack-plotter-rows.md`.

**65 → 66 with [#445](https://github.com/aseeber/PyFiji/issues/445)**,
`tools/stack_labeler_reference.js`, a **thirty-seventh** consecutive **neither** — and it is in
the bucket for a reason the entry above had to *engineer*. `StackLabeler` is an
`ExtendedPlugInFilter`, so nothing in the row it measures calls `show()` at all: the class
draws into an `ImageProcessor` the filter runner already owns, and the oracle constructs its own
processors and reads pixels back off them. Where #389 needed a reflected
`Interpreter.setBatchMode(true)` to keep a `show()` off the screen, this one needs nothing,
because there is no window in the row to suppress.

That makes it the plainer of the two and worth recording as the contrast rather than as another
tally mark: the *neither* bucket now holds instruments for two different reasons — the row never
had a window, and the row's window was diverted — and only the second kind owes a post-condition
about the diversion.

This entry still carries **four**, and they are not #389's four. `stack_labeler_survey.measure`
reads `windows.open` and `ij.instance` as everything here does, and then `prefs.loaded` and
`prefs.foreign`, which is #367's pair rather than #389's `batch.mode`. It owes that pair for the
reason #367 did and one this row makes sharper: `dialogItemChanged:164` **writes** a preference
key as part of the row under measurement, so a `prefs.loaded` taken from the table's size at exit
would fire on the oracle's own write. It is therefore read off `keysBefore`, and `prefs.foreign`
is the half that still asks the question `keysAfter` would have — each case removes what it wrote
in its own `finally`, and a run that left a key behind is refused. Two instruments in this bucket
can hold four post-conditions and share only two of them; the count is not the reading, the
question each one asks is.

One thing it does share with #389 is that the measurement reaches AWT: `getStringWidth` rasterises
glyphs onto a `BufferedImage`'s `Graphics2D` (`ImageProcessor.java:1615-1620`). That is headless
Java2D and not a desktop — no window is realised and no pointer is taken — which is why a row
whose whole finding is *this measurement is a rasterisation* still books neither lock.
Findings in `docs/wayfinder/stack-labeler-rows.md`.

**66 → 67 with [#369](https://github.com/aseeber/PyFiji/issues/369)**,
`tools/histogram_reference.js`, a **thirty-eighth** consecutive **neither** — and the first in
the bucket that **declines to build a window ij1 would itself have kept off the screen**.
`Histogram.run:80` is `plot.show()` and `HistogramPlot.show():371` is
`new HistogramWindow(this, …)`, a `java.awt.Frame` subclass; `ImageWindow.java:146` is

    if (Interpreter.isBatchMode() || (IJ.getInstance()==null && this instanceof HistogramWindow))

— a branch naming that one class, which under `jjs` with no ImageJ instance sends the image to
the batch table instead of calling `show()`. So the construction would *probably* have been
invisible, and the script does not make it. **`probably` is not a lock an unattended instrument
may spend**, which is the clearest statement this census has of what the bucket is for: every
entry from #328 down has claimed *neither* on an arm it left out, and this is the first where
the arm left out is one ij1 had already written the exemption for. #389 needed a reflected
`Interpreter.setBatchMode(true)` to divert a `show()`; #445 needed nothing because its row had
no window; this one had ij1's own diversion available and still declined, because a reading of
somebody else's guard is not a measurement of what it does on this desktop.

Everything *above* the constructor is driven for real, including `plot.draw(imp, …)` at
`run:79`, whose 300x246 RGB canvas is digested — so the picture the row produces is measured
without the frame that holds it, and the refusal is a frame rather than a plot.

It carries **eight** post-conditions, the most in this file, and the count is not the reading:
three of them are *restorations* rather than checks on the desktop. `rows.threw`,
`prefs.loaded`, `prefs.foreign`, `ij.instance` and `windows.open` are the familiar five; the
other three are `macroRunning`, `altDown` and `HistogramWindow.nBins`, each read before the
drive and again at exit. The first two are ambient statics the `door` group sets on purpose —
`run:34` dispatches on both — and the third is the one no other instrument here has had to
think about: **`showDialog:143` writes a public static of the very class this row waits on**,
so a run that left `nBins` at `64` would have moved a field belonging to the mechanism, in a
JVM the next instrument may share. A reference that mutates its own subject's class state and
does not put it back is the shape `docs/agents/measuring.md` §1 calls a hazard whose only
symptom is success. Findings in `docs/wayfinder/histogram-rows.md`.

**67 → 69 with [#378](https://github.com/aseeber/PyFiji/issues/378)**, and it is the **first
entry here to move this cell by two**. Thirty-eight consecutive landings added one instrument
each; this one adds `tools/scale_bar_reference.js` and `tools/glyph_ink_reference.js`, a
thirty-ninth and a fortieth consecutive **neither**, and the second is why the number is
not one.

`scale_bar_reference.js` is the row's oracle and belongs to the bucket for the plain reason:
`ScaleBar` builds `Roi`s and rectangles, the oracle constructs its own processors and reads
geometry back off them, and no arm of the row it measures calls `show()`. It is #445's shape
rather than #389's — nothing to divert, so nothing to post-condition about a diversion.

`glyph_ink_reference.js` is the new thing, and it is **not an oracle for a row at all**. It
measures `ImageProcessor.getStringWidth`, which is `max(advance sum, rasterized ink box)`, and
what it writes is not a reference table but a **shipped asset**:
`src/pyfiji/ij1/glyph_ink.txt`, the second run-time font table in this package after
`font_advances.txt`. Every entry above this one classifies an instrument that answers *what did
ij1 do to this image*; this one answers *what shape is this glyph*, and the census cannot tell
the two apart because it classifies by what an instrument **takes**, not by what it produces.
Both take neither lock and both are right to.

That is the distinction worth recording rather than the tally. A bucket that has counted
thirty-eight oracles in a row now holds something that is not one, and the thing that kept the
classification correct is that `needs_session()` reads the header's own command line rather than
guessing from the filename or the output path. Had it inferred from *writes a reference table*,
the second of these two would have come back UNMARKED — which is #328's failure, one bucket over
and from the other direction.

**69 -> 70 with [#407](https://github.com/aseeber/PyFiji/issues/407)**, a **forty-first**
consecutive **neither**, and the first in this bucket whose oracle can be checked against a cell
that was taken with **both** locks held.

`tools/surface_plotter_reference.js` measures `ij.plugin.SurfacePlotter` through its one public
method, `makeSurfacePlot`, with the ten statics and three instance fields set by reflection --
the same package-private route #379 and #432 took, applied to a class whose whole product is
pixels. `run` is never called: `:57` is `IJ.setupDialog`, which would show a
`YesNoCancelDialog` on a stack, and `:85` is `new ImagePlus("Surface Plot", plot).show()`, which
would put a window on this desktop. So what is left out is a **dialog and a window**, which is
the ordinary claim in this bucket.

What is new is the check on the other side. `docs/wayfinder/command-effects.tsv:358` recorded this
row driven by a **running** Fiji, which cost both locks and a human, and the cell it wrote is a
SHA-256 of the plot's pixels. This oracle rebuilds that row's two ADR 0014 specimens from
`command_effects.js`' own arithmetic, drives the same arm, and writes the same eight hex
characters -- so a rung-3 instrument reproduces a rung-1 cell exactly, and the classification
above can be read as a measurement rather than as a promise. `docs/agents/measuring.md` section 3's
*"any question about ij1 code that does not touch ij1's session"* has not had that kind of
confirmation before: every entry above this one classifies an instrument nothing independent
can grade.

`prefs.loaded` is `false` and both key counts are **0**, and it is load-bearing here for the
usual reason and one more: `SurfacePlotter.java` names `Prefs` zero times in 468 lines, so the
witness is about the **JVM** and not about the class -- this script resolves `ij.ImagePlus`, which
is one `new ImagePlus(String)` away from loading the file (#84). Findings in
`docs/wayfinder/surface-plotter-rows.md`.

**70 -> 71 with [#371](https://github.com/aseeber/PyFiji/issues/371)**, a **forty-second**
consecutive **neither**, and the first in this bucket whose subject class is package-private
from top to bottom.

`tools/lut_editor_reference.js` measures `ij.plugin.LUT_Editor` through `ColorPanel`
(`LUT_Editor.java:92`), which has no modifier on the class, on its constructor or on six of the
eight methods this table grades — so `Class.forName` plus `setAccessible(true)` reaches the
whole of it, where #379 and #432 needed that route for one member each. What is left out is the
ordinary claim in this bucket and one more: `run` is never called, because three of its
statements would put a modal `ij.gui.MessageDialog` on this desktop (`:22`, `:27`, `:37`), one
would open a `GenericDialog` this thread has no macro options for (`:60`), and
`ColorPanel.setup`'s null arm is `IJ.noImage()` — which with no ImageJ instance is
`System.exit(0)` and would end the run with status **zero** and a table that merely looked
short. The `row` group reproduces `run`'s macro arm statement by statement out of its own
pieces instead.

What that buys is the check #407 introduced, a second time and on different evidence.
`docs/wayfinder/command-effects.tsv:175` recorded this row driven by a **running** Fiji, which
cost both locks and a human, and its after-side is `img.dmin`, `img.dmax` and `img.thr` on two
specimens. This oracle rebuilds those two specimens from `command_effects.js`' own arithmetic,
drives the same arm, and writes the same six values — `60000..65535 -> 61000..62294` on the
16-bit one, `51-199 -> none` on the 8-bit one. So a rung-3 instrument reproduces a rung-1 cell
exactly, for the second landing running, and this one does it on *numbers* where #407 did it on
a digest.

`prefs.loaded` is `false` and `prefs.gained` is empty, which is #426's form of the witness
rather than #89's: the table records the **key set** before and after, so a class that writes a
default back into an empty `ijPrefs` without reading anything (`ij.gui.PointRoi` does) would be
named rather than counted. Findings in `docs/wayfinder/lut-editor-rows.md`.

**71 -> 72 with [#375](https://github.com/aseeber/PyFiji/issues/375)**, a **forty-third**
consecutive **neither**, and the first in this bucket whose oracle has to *reach* a throw rather
than avoid one.

`tools/orthogonal_views_reference.js` measures `ij.plugin.Orthogonal_Views` by reflection --
every field of that class is private and every method that builds a pixel is package-private --
and it never calls `run`, because `run:109` is `canvas = win.getCanvas()` and there is no
window, so it would throw one statement *before* the refusal the table is about. Each case sets
the fields `run:82-119` would have set and invokes the methods by name.

`updateViews` is the exception and is driven whole, into a `NullPointerException` at `:293`.
`:291` is `yz_image.show()`, and `IJ.macroRunning` is set **true** by reflection for the length
of the sweep so that `ImagePlus.show:496` takes ij1's own no-window arm
(`IJ.isMacro() && ij==null`) and returns having opened nothing; the next statement then reads a
canvas off the window it did not make. That is the cheapest honest boundary available: both
`setProcessor` calls and `calibrate()` are above it, so the row's whole product is measured and
its *display* is the one thing left out. 64 `RAISED` rows say where the table stops, and
`--measure` refuses the reference on any `THREW`. The static is put back at the end and
`--measure` asserts that it was, because a private static left set is a state the next
measurement in that JVM would inherit.

The three cells that make this a *neither* rather than a hope: `ij.instance` is `false`,
`windows.open` is **0** -- asserted after the sweep, not assumed, because 64 `show()` calls are
64 chances to put a window on somebody's desktop -- and `prefs.loaded` is `false` with
`prefs.foreign` empty, #426's key-set form of the witness. Findings in
`docs/wayfinder/orthogonal-views-rows.md`.

*61 → 62 with [#494](https://github.com/aseeber/PyFiji/issues/494)*, a **thirty-third**
consecutive **neither**, and the first whose claim about the arm it leaves out is that the arm
is *unreachable from every case it drives*. `tools/plain_writers_reference.js` drives seven
`ij.io.FileSaver` methods over twelve specimens, and every one of the 62 cases hands them a
**path**. `FileSaver`'s no-argument arms are `getPath` first, which is
`new SaveDialog(...)` — a real `java.awt.FileDialog` and the one thing in this family that
would take the screen — so the bucket here is not a claim about a suppression or a guard but
about an overload: the oracle calls the other one, every time, and the dialog arm has no case.

The two arms that *do* answer before writing are the RGB guards on `saveAsLut` and
`saveAsFits`, and both are `IJ.error`, which reaches `showMessage`, whose null-instance arm is
`System.out.println` (`IJ.java:816-817`). So the one thing in this oracle that looks like a
dialog is a line on stdout, and the reference grades it as a `log` cell rather than declining
it — which is the opposite of the four entries above, where an arm was named because it was
left out.

The five that hold both are `menubar_fiji.js`, `menupopup_fiji.js`, `roi_popup_reference.js` and
`menutree.py --drive`, which open a real menu *inside* a running Fiji, and `launch_forms.py`, whose
`measure_held` takes both in as many lines because two Fiji windows are on screen for the duration.
That last one was in the `fiji-session` bucket alone until #203's `undeclared_desktop()` found it —
the desktop half of this census is an authored dict, and it had lost the file that says so loudest.

The set model itself is the correction measuring the census made to the first draft of it, which had
one bucket per instrument: a one-bucket model files those five under `desktop`, and then a reader
asks *"may a Fiji-side sweep run beside a `desktop` instrument?"*, answers yes, and gets exactly the
collision the lock was written to prevent. **A lock model has to be a set the moment one resource
can be held with another.**

The ticket's own figures were one low: `tools/` holds **52** pre-existing `*.js` instruments, not
51, and **25** of them needed a launch, not 24. Both are `--census`' output now, so neither can go
stale again — `CONTEXT.md`'s thirty-second caution.

## 4. The lock is at the launcher, and that is the whole reason it is one implementation

#61's prescription — *"take a lock, put the holder's pid in it, and check whether that process is
alive"* — existed in `tools/native_filedialog.py` and nowhere else. Twenty-seven instruments needed
it. Putting it inside each is 27 copies of the same forty lines in a language with **no
`ProcessHandle`**, and it still would not stop the twenty-eighth.

At the launcher it is one implementation no instrument can bypass. What that leaves uncovered is a
human typing the launcher by hand — and §2 is why that was already the broken path.

**Two defences, deliberately, because they fail differently.** The lock makes a second run
**refuse**, naming the holder's pid. `PYFIJI_RUN_DIR` — a per-run directory at
`build/runs/<lock>-<pid>/` — makes a second run that somehow started **harmless**. `command_effects.js`
reads it, so its TSV, its working directory and its pristine copy are per run; the fallback is the
old constant, which is now the only path two runs could collide on and no docstring names it.

The pid is the discriminator rather than a timestamp on purpose: a timestamp can repeat and cannot
be checked, while a pid is unique among *live* processes — exactly the population that could
collide — and `alive()` can say whether a leftover directory's owner is still there.

A `-D` cannot carry that path: the launcher swallowed one whose value was absolute
(`prefs_reference.js`'s own note) and the script ran to a null filename and blocked. The
environment passes through untouched.

## 5. The same door is a footgun, by the same mechanism

`F:\PyFiji` is the working directory of every `python tools/…` line in this repo and of every
`jjs` line in a docstring. A stray `IJ_Prefs.txt` at the repo root would therefore become the file
**every** instrument reads — and #89's byte-order finding (`intelByteOrder` is bit 13, and a JVM
that never loaded the preferences writes little-endian where a running Fiji writes big-endian)
would move under it with nothing to see. `prefs_isolation.py --check` fails if one appears there.

And **never plant one in the Fiji directory**: that is rung 2, and `loadPreferences()`
(`Prefs.java:463-476`) *deletes* `<ImageJDir>/IJ_Prefs.txt` after reading it whenever the rung that
won was a different directory. A file planted there is a file ij1 may remove.

## 6. Three failures that were mine, and each left a rule

* **`arguments` does not exist under Fiji's `--run`.** Under `jjs` the identifier is defined; through
  the SciJava script framework it is not, so `arguments.length` is a `ReferenceError` on line one —
  before the output file is opened. Guarded with `typeof`. This cost a launch and taught the next
  rule.
* **A thrown error must be a row, not a hang.** A Fiji launched with `--run` does not exit when its
  script dies: it sits there with a window nobody asked for and an empty output directory. The
  probe's body is now inside a `try` whose `catch` writes the message as a cell and whose `finally`
  writes the file regardless — `measuring.md`'s rule that a partial table naming where it died
  beats no table.
* **An empty environment variable is not an unset one.** `RUN_DIR !== null` was true for `""`, so
  the output path became `/prefs-isolation.tsv` — drive-relative — and a complete reading landed at
  `F:\prefs-isolation.tsv` where nothing was looking for it. Truthiness of the *length*.

## 7. The mutation pass found the defect #147 named, three times over

Ten mutants died at once; **three survived, all of the same shape**: `assert findings == []` passes
when the function returns `[]` unconditionally. The raw-launch ratchet, the footgun check and the
carry-forward branch were each asserted only by their negative, and the repo being clean is what a
broken check also reports.

The fix in each case was a **positive control**: `is_raw_launch_line` split out of the walk so a
test can feed it the exact line 26 headers used to carry; a planted file in a `tmp_path` the
footgun check is told to look at; a two-write round trip for the arm carry-forward. Final pass
**14/14 killed**.

This is #147's caution — *an assertion that would pass with the module deleted* — recurring in a
tool rather than a command module, and it is worth saying that a mutation pass is what found it
both times. Reading the tests would not have.

### 7.1 The same shape was in `--check` itself, and it outlived the section naming it

[#214](https://github.com/aseeber/PyFiji/issues/214) found it there. The pass above gave a positive
control to `raw_launch_lines`, to the footgun check and to the carry-forward — **and not to the
three complaints `--check` makes about them**, because those were three `print`s and an `int`
counter inside `main()` rather than a function anything could call. `tools/check_clauses.py` read
**zero** clauses in this file for that reason, so each of the three was deletable with all 29 tests
green, and `UNMEASURED` had no test anywhere at all. The census that every unattended session reads
before refusing the desktop is complete only because `UNMARKED` fires, and nothing could tell
whether `UNMARKED` still existed.

The fix is the same fix, one level out: the complaints moved into `findings()`, each opening with
its own tag, and a test plants a fault only one of them catches. What made that possible is that
all three populations are **arguments with defaults** — every one of the three is silent over the
real tree, so a clause here can only fire from a planted population. And a fourth test plants
through `census`, `raw_launch_lines` and `unmeasured_sessions` themselves and passes nothing,
because a seam that ignored its own readers would satisfy the other three
([#218](https://github.com/aseeber/PyFiji/issues/218)'s wiring trap).

A second pass over the split scored **19/19**, and the four it had to kill on the second attempt
are worth naming because three of them are not in the seam at all. Two were `main()`: replacing
`bad = findings(rows=rows)` with `bad = []`, and `return 1 if bad else 0` with `return 0`. Both
survived every test of the seam, because **a seam nothing consults reports nothing** — which is
precisely the state this file was in before the split, reappearing one layer up. Splitting
complaints out of `main()` moves the wiring into `main()`, and the wiring needs its own end-to-end
assertion in both directions. The third was the report, and the fourth was a pin compared by size
rather than by membership.

The reason to record it here rather than only in `docs/agents/testing-instruments.md`: **§7 above
is the section about this defect, and the defect was in the function §7 is about.** A pass that
mutates the derivation and not the check reports the check as unmutated, not as unprotected.

## 8. Verification

```
python tools/fiji_locks.py --check
python tools/prefs_isolation.py --check
python -m pytest tests/test_fiji_locks.py
```

36 tests at ADR 0017's three tiers — 29 until #214 added the seven that plant a fault in the
check seam, and this figure is a hand count that will go stale; read it off
`pytest tests/test_fiji_locks.py`. **derived** (the census and both ratchets read the repo, so a
new `*.js` file with no recorded command line fails on the day it is added), **fixture** (the lock
against this process's pid and against one that cannot be alive — no Fiji, no desktop), and
**reference** (the committed table; `--compare` re-takes the six `jjs` cells in four seconds, and
the two `launch` cells are asserted rather than re-taken because they cost two Fijis).

Full suite **4322 passed, 5 skipped**. All five check tools exit 0.

What is deliberately **not** tested: that two concurrent Fijis produce a corrupted table. That was
#61's measurement, it took a corrupted committed reference to find, and reproducing it means
launching two Fijis at a shared output path on purpose. The lock's *refusal* is testable without
any of that, and it is what stands between the two.

**73 → 74 with [#526](https://github.com/aseeber/PyFiji/issues/526)**,
`tools/flatten_reference.js`, and it is the first entry in this bucket that **constructs a
`java.awt.Canvas` and paints through a `Graphics2D`**. `ImageCanvas` extends `Canvas`, so
every `flatten()` drive makes one; none of them is ever added to a container, which is both
why no peer is realised and — measured, in the reference's own `canvas` group — why
`createImage` returns null and `ImageCanvas.paint:217`'s double-buffered arm is a
`NullPointerException` that `ImagePlus.flatten` never reaches.

So the entry above's rule generalises one step: *a window that exists is not a window that
took the screen*, and here it is a **component** that exists and cannot even make an
off-screen image. `--measure` keeps that entry's `env.windows.open != 0` post-condition for
the same reason it was invented — a peer is one missing `if` away — and drops the
`prefs.loaded` check, because this oracle resolves no class that loads them (`IJ`,
`ImagePlus`, `ByteProcessor` and `ColorProcessor` are all on #89's clean list and
`ij.io.Opener`, which is not, is never named). Findings in
`docs/wayfinder/flatten-pixels.md`.

**74 → 76 with [#563](https://github.com/aseeber/PyFiji/issues/563)**, two at once —
`tools/glyph_pixels_reference.js` and `tools/surface_plot_axis_reference.js` — and the
first entry in this bucket to add **two instruments on one commit**. Both are `jjs` with
one jar, and what is new is that the two are in this bucket for *different* reasons, which
is worth separating because the bucket's name hides it.

The first resolves `java.awt.Font`, `BufferedImage` and `Graphics2D` and **never names an
ij1 class that touches a session at all** beyond `ij.util.Java2`, which is a static holder
of five rendering-hint setters. It could have been written against a bare JRE with no jar;
the jar is on the classpath so that `Java2.setAntialiasedText` is ij1's own call and not a
transcription of it, which is the whole point of measuring the hint rather than reading it.

The second does the opposite and is the one to look at twice. It resolves
`ij.plugin.SurfacePlotter`, `ij.ImagePlus`, `ij.gui.Roi` and `ij.measure.Calibration`,
sets ten private statics by reflection, and calls a method that paints a 610×536 plot — and
it still takes neither lock, because `makeSurfacePlot` is `docs/agents/measuring.md` §3's
mechanical test passing: grep its transitive calls for `Prefs`, `WindowManager` and
`ImageJ` and none appears. `run` would have failed that test on its *first* statement
(`WindowManager.getCurrentImage`) and its fourth (`showDialog`, a real modal window from a
thread Nashorn names `main`), which is why the reference sets the statics the dialog would
have written and enters at `:84` instead.

So *neither* is not a claim about how little a script does. Both of these measure ij1's own
code; one of them drives a plugin end to end. It is a claim about what that code reads, and
`prefs.keysBefore`/`keysAfter` in both env tables is the witness — `0` and `0` on each.

**76 → 77 with [#572](https://github.com/aseeber/PyFiji/issues/572)**, and
`tools/png_reference.js` is the first instrument in this census with **no `-cp` at all**.
Every other `.js` here loads `ij-1.54p.jar`, because its subject is ij1; this one's subject
is `com.sun.imageio.plugins.png`, which `ij.plugin.PNG_Writer` reaches in five one-line calls
and which the loop could not read the source of — the bundled Java is a JRE with no
`src.zip`, the package is in no ij1 tree, and there is no network.

That makes the classification trivial and the entry worth keeping anyway, because it names a
**fourth** reason to land in this bucket. The three above it are *what the script declines to
call* (#328), *what no script on this classpath can reach* (#426) and *what the subject's own
code does not read* (#563). This one is the degenerate case under all three: a script that
names no ij1 class cannot read a preference, cannot find a window and cannot decline an arm,
so the usual witness — `prefs.keysBefore`/`keysAfter` — has nothing to witness and the `env`
table says so in words rather than in a number (`ij.classes.loaded: none`). A census whose
every row is a judgement about ij1 needs one row that is not, if only to show where its
instrument's own floor is.

**77 → 78 with [#570](https://github.com/aseeber/PyFiji/issues/570)**, and
`tools/plot_reference.js` is the **first instrument in this census to drive a plugin's row
end to end through `IJ.run`** and still take neither lock. #563's `surface_plot_axis_reference.js`
enters a plugin at `:84` precisely *because* `run`'s first statement is
`WindowManager.getCurrentImage` and its fourth is a modal dialog; this one calls
`IJ.run(imp, "Plot Profile", "")` with `Interpreter.batchMode` set, which is the arm
`Plot.show:1641` tests for — so the window is never constructed, `WindowManager` is reached
and answers out of the batch table, and `prefs.keysBefore`/`keysAfter` are `0` and `0`.

That is a **fifth** reason to land here and it is the one that most looks like it should not:
the script reaches `WindowManager` by name, which `docs/agents/measuring.md` §3's mechanical
test greps for. The test is a *sufficient* condition for needing the lock and not a necessary
one, and batch mode is the documented arm that makes the difference — `Interpreter.batchMode`
is ij1's own switch for exactly this, and the env table records it rather than leaving a
reader to infer it from a silence.

**78 → 79 with [#578](https://github.com/aseeber/PyFiji/issues/578)**, and
`tools/macro_reference.js` is the first instrument here that would have **shown something**
had it not said otherwise. Every other `neither` row is an instrument with nothing to show;
this one drives `ij.macro.Interpreter`, whose `error()` ends in a modal `GenericDialog`
(`Interpreter.java:1410-1429`) before it throws, so a corpus case with a typo in it would
have put a dialog on an unattended desktop. The script sets `java.awt.headless` **before
the first AWT class loads** and records `GraphicsEnvironment.isHeadless()` in its env
table, and `tools/macro_survey.py --measure` refuses the reference if that cell is not
`true`.

That is a **sixth** reason to land in this bucket and the first that is a *guard* rather
than a property: the five above are instruments that could not have taken a lock, and this
is one that could and was stopped. `docs/agents/measuring.md` §3's mechanical test —
grep for `WindowManager` — finds this script too, through `Interpreter.error:1370` and
`finishUp:2074`, so the test reads the same here as it does for `plot_reference.js` and the
reason it is safe is a different one. Two instruments, one grep hit each, two unrelated
arms making them harmless.

`prefs.before`/`prefs.after` is `0` and **`1`** rather than `0` and `0`, which no other row
in this census records: the `cell` group runs `ImageMath.applyMacro`, whose `:257` is
`Prefs.set(MACRO_KEY, macro)`. #89's witness is therefore read as *exactly one key arrived*
and not as *none did* — a run that left it at zero would mean the arm never fired.

**79 → 81 with [#629](https://github.com/aseeber/PyFiji/issues/629)**, two at once and the
pair is worth reading together, because one of them is a reference for a row whose own
window this port now opens.

`tools/glyph_grey_reference.js` is the plainest member of this bucket: `BufferedImage`,
`Graphics2D`, `Font` and nothing else, with `ij-1.54p.jar` on the classpath only so the
header matches its sibling's. It is `glyph_pixels_reference.js`'s shape one rasteriser over.

`tools/lut_picture_reference.js` is not plain, and it is the **second** instrument here that
could have reached the toolkit and was stopped by what it declines to call. It draws
`LutViewer.run:23-119` statement for statement, and `:48` is
`IJ.getInstance().createImage(w, h)` — a `Component` method on a realised peer. The script
reads `ij.ImageJ.backgroundColor` instead, a `public static` field, because what that
statement *decides* is one colour; it constructs a bare `java.awt.Frame` for the
`createAcceleratedImage` probe and never calls `addNotify`, `pack` or `setVisible` on it, so
no native window exists at any point. `offscreenProbe` in
`docs/wayfinder/lut-viewer-picture.tsv` is that probe's own account of itself, and it
records `background=null` — an unrealised component — which is the measurement saying the
peer was never made.

**81 → 82 with [#628](https://github.com/aseeber/PyFiji/issues/628)**, and
`tools/jpeg_reference.js` is the **first instrument in this bucket with no `-cp` at all** —
`tools/png_reference.js` is the only other, and that one predates the census entry being
written as a ledger. Its subject is `com.sun.imageio.plugins.jpeg` and the IJG libjpeg 6b the
JDK compiles in under it, so it resolves no ij1 class, which is also why it cannot trip the
preference-load hazard §1 records for `ij.io.Opener`: there is nothing on the classpath that
could read `IJ_Prefs.txt`. The `env` group asserts the absence rather than assuming it
(`ij.classes.loaded` reads `none -- this script resolves no ij1 class`).

It writes 1,366 rows and 72 JPEG files into `build/jpeg-scratch`, and the only toolkit type it
touches is `java.awt.image.BufferedImage` — filled through its own `DataBuffer` rather than
through `setRGB` or `Raster.setSample`, which is a Nashorn-overload precaution rather than a
toolkit one. No `Frame`, no peer, no `Graphics2D` except the two `createGraphics()` calls of
the `blit` group, which draw one `BufferedImage` into another and are exactly the statement
`JpegWriter.java:60` makes.

So the sixth reason to land in this bucket (`macro_reference.js`'s guard) has a seventh
beside it: **an instrument that replaced a toolkit call with a field read**. The digest it
produces is `command-effects.tsv:173`'s own, which is the evidence that the substitution
costs nothing.

**82 -> 83 with [#637](https://github.com/aseeber/PyFiji/issues/637)**, and
`tools/avi_reader_reference.js` is in this bucket for an **eighth** reason, which is the
first that is about a method the instrument deliberately did not call. `AVI_Reader.run` is
the menu door and its failure arm is `IJ.error("AVI Reader", msg)` at `:309` -- an AWT
dialog on a JVM that is not headless, and this one is not. Driving it would have booked the
`desktop` lock for a row whose whole committed cell *is* that failure arm. What the oracle
drives instead is `makeStack(path, first, last, virtual, gray, flip)` at `:397`, which is
`public`, is what `run:315` calls, and routes every exception into `errorText` at `:411`
**through the same `exceptionMessage` the dialog arm uses**. So the strings it measures are
the strings the menu row would have shown and nothing is drawn.

The seven reasons before this one are all about what an instrument *touches*; this one is
about a second public entry point into the same code with the window left out, which is a
property of ij1's own API rather than of the probe. `docs/wayfinder/avi-reader-rows.md` §3.

It writes 64 AVI files into `docs/wayfinder/avi-reader-specimens/` -- the one instrument in
this bucket whose output is **committed specimens** rather than a scratch directory, because
ADR 0012 wanted evidence this repository had none of. Its only toolkit type is
`java.awt.image.IndexColorModel`, read for a palette digest and never realised.

**83 -> 84 with [#643](https://github.com/aseeber/PyFiji/issues/643)**, and
`tools/avi_reader_run_reference.js` is the entry above's **successor and its correction**: it
drives the `AVI_Reader.run` that one declined, on the same specimens, and it is still in this
bucket. The eighth reason -- *a second public entry point with the window left out* -- turns
out to have rested on a premise that is true and is not the one that decides. `IJ.error`
(`IJ.java:834-854`) ends in `showMessage(title2, msg)`, and `IJ.showMessage`
(`IJ.java:804-818`) builds a `MessageDialog` **only inside `if (ij!=null)`**, falling through
to `System.out.println(msg)` otherwise. The guard on that window is `IJ.getInstance()!=null`,
not `GraphicsEnvironment.isHeadless()` -- and `avi-reader-env.tsv` has recorded
`ij.instance false` beside `headless false` since the day the elder entry was written. The
two cells that settle it were in the same table as the sentence that got it wrong.

So this is the **ninth** reason and it is the first that is a claim about a *different class*:
an instrument may call a method whose failure arm is a dialog, when the dialog's own
constructor is behind a guard this JVM cannot satisfy. It does not lean on that. The script
refuses to start unless `IJ.getInstance()` is null, derives its drivable set by running
`run:318`'s and `:329`'s own four tests on a throwaway reader first -- 14 of its 128 rows are
`SKIPPED` that way, and every one of them is an `e-` specimen it holds no list of -- and
records `java.awt.Window.getWindows().length` before and after every row, which
`avi_reader_survey.measure_run` then refuses the table on. Two independent grounds, and the
belt is the one the ticket asked for.

It writes **no specimen at all**, which makes it the first entry in this bucket whose output
is a table and nothing else; the 64 AVI files are the elder instrument's, and this one
records each file's MD5 so that a drifted specimen is a disagreement rather than a quiet
regrading. `docs/wayfinder/avi-reader-rows.md` §12.
