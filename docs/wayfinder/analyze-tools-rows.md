# `Analyze ▸ Tools`' three remaining rows — three `PlugInFrame`s that stop at `super(title)`, and the one whose mechanism is its own class

[#329](https://github.com/aseeber/PyFiji/issues/329). The three rows this submenu had left at
the invariant tier are `Curve Fitting...`, `ROI Manager...` and `Synchronize Windows`
(`IJ_Props.txt:361`, `:362`, `:365` — `tools04`, `tools05`, `tools08`). All three refuse, by
one mechanism, at one statement. **No Fiji was launched, no `jjs` was run and no reference was
taken**: every figure below comes off `docs/wayfinder/command-effects.tsv`,
`docs/wayfinder/macro-fork.tsv`, `docs/wayfinder/cell-reproducibility.tsv`,
`docs/wayfinder/command-inventory.tsv`, `docs/wayfinder/ij-prefs-fixture.txt` and the pinned
1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ij1/fitter.py`, `ij1/roi_manager.py` and `ij1/sync_windows.py`;
the evidence is `tests/test_analyze_tools_rows.py`.

**All three run now** — #537, #547 and
[#588](https://github.com/aseeber/PyFiji/issues/588), in §9, §10 and §11. Everything from
here to §8 is #329's reading at the time it was taken and the figures in it are that
ticket's; the three sections at the end are what each row cost and what each one turned out
to grade. §3's claim about the missing `instance` field is the one that waited longest for an
oracle, and §11 is where it got one.

| | before | after |
| --- | --- | --- |
| rows of this submenu that are answered | 0 of 3 | **3 of 3** — 0 run, 3 `NeedsMechanism` |
| new mechanism names | — | **0** — `a non-image top-level window` was already the queue's largest |
| purpose-built references taken | — | **0** |
| committed cells asserted | 0 | **6** — three rows × two specimens, all agreeing first run |
| backlog rows | 241 | **241** — every one of the three is discharged *in place* |
| rows still somebody's to build | 149 | **146** |
| tickets | 83 | **83** |
| mechanism queue, labels | 90 | **93**; `a non-image top-level window` 21 → **24** |
| `port_barrier` pins | 176 / 208 / 57 | **179 / 211 / 60** |

## 1. One refusal, three times, under 4,523 lines of Java

`Fitter` is 328 lines, `SyncWindows` 1,208 and `RoiManager` **2,987** — the largest class
backing any row in this tree, nearly twice the second (`ij.plugin.AVI_Reader`, 1,634), measured
over the 155 row-backing ij1 classes whose source the pinned tree holds. Each of the three is a
`ij.plugin.frame.PlugInFrame` subclass that declares no entry method at all, so ij1's framework
call is `PlugInFrame`'s empty `run(String)` (`PlugInFrame.java:27-28`) and the class's
unconditional path is its **constructor**. `macro_fork.no_entry_classes` derives that
population and it has twelve members; three of them are this submenu's.

And each constructor's first statement is `super(title)`:

    Fitter.java:42        super("Curve Fitter");
    RoiManager.java:88    super("ROI Manager");
    SyncWindows.java:92   super(s);            // s == "Synchronize Windows", from :88

`PlugInFrame`'s constructor is `java.awt.Frame` plus `enableEvents`, two listener installs and
a `setIconImage` (`:12-24`) — **no `show()` and no `WindowManager.addWindow`**. So all three
rows stop in the same place, under wildly different amounts of code, and the submenu costs
**one** mechanism name, which the queue has held since before any of these tickets.

[#301](https://github.com/aseeber/PyFiji/issues/301) found that *pricing a row by its class's
size gets the answer upside down*, over four classes of 1244, 486, 209 and 191 lines. This is
that reading's limit case and its cheapest confirmation: the population's biggest file reaches
statement one of statement one, and costs exactly what the smallest does.

**Where the transcription stops is not where `mechanism_reach` stops, and the two are
consistent.** `docs/wayfinder/organizer-rows.md` names `Curve Fitting...` and
`Synchronize Windows` among the ten rows whose ij1-side walk now halts at
`WindowManager.addWindow` — because PyFiji built `window_manager.add_window`. That call is one
line below this one in `Fitter` (`:43`) and thirty-one lines and one method below it in
`RoiManager` (`showWindow:119`). The ij1-side walk asks *where does a walk over ij1 reach
something PyFiji has*; this asks *where does the transcription end*. The second is always at or
above the first, and for these three it is above.

## 2. `ij.plugin.frame.RoiManager` is the one mechanism in the vocabulary that is also a row

`tools/command_survey.py`'s `MECHANISM_NAMES` is the mechanism queue's closed vocabulary — 34
entries, a refusal naming none of them makes the pane red. Measured against
`command-inventory.tsv`'s 609 distinct backing classes, **exactly one of the 34 is itself a
menu row's backing class**, and the row is `Analyze ▸ Tools ▸ ROI Manager...`.

[#288](https://github.com/aseeber/PyFiji/issues/288) made `Image ▸ Overlay ▸ From ROI Manager`
and `To ROI Manager` name that class as the thing they are held up by
(`ij1/overlay_commands.NOT_TRANSCRIBED`). As of this ticket the class's own row is in the same
queue, one entry down, waiting on the window it is. So the queue holds a two-step dependency
and has no way to show one: it ranks mechanisms by rows that refuse today and has no edges.
That is not a defect in the ranking — `the-mechanism-queue.md` §7 already says it cannot see a
row nobody has transcribed — but it is a shape the vocabulary had not held, and the *"one label
here is one label that runs the day that mechanism lands"* floor now has a third way of being
one: paying `a non-image top-level window` is a prerequisite for paying
`ij.plugin.frame.RoiManager`, so two of the queue's entries cannot be taken in either order.

**The consequence for the refusal's text is mechanical and worth stating**, because it looks
like an omission. `roi_manager.NOT_TRANSCRIBED_SENTENCE` does not contain the string
`ij.plugin.frame.RoiManager`. `MECHANISM_NAMES`' patterns are asserted disjoint over every live
refusal and `mechanism_named` takes the first that matches, so a sentence quoting the class
would be filed under the entry its own two customers use. ~~`generic_dialog.SAME_ROW_ABSENT`~~
(deleted by [#525](https://github.com/aseeber/PyFiji/issues/525), which built the widget; the
rule it recorded survives in `generic_dialog.add_to_same_row`'s comment) and
`ij1/calibrator.py` state the same rule from the other side: a refusal's sentence may not quote
another refusal's name.

**And a retired name sharpens it rather than relaxing it.** `mechanism_named` has no pattern
for `addToSameRow` any more, so a refusal sentence quoting it today would be filed under
*nothing at all* — which is worse than being filed under a neighbour, because a row with no
mechanism is a row the queue cannot rank.

## 3. `Fitter` has no `instance` field, and a committed document said every one of them does

`docs/wayfinder/imagej1-ui-inventory.md`'s *Singleton window base classes* said:

> "Singleton window" is not enforced by the framework — each class holds a private `static
> instance` and the constructor does `instance.toFront(); return;` before building any widgets.

Derived over the pinned tree: of the **13** `ij.plugin.frame.*` classes that back a row, **12**
declare a `static instance` field and **one does not** — `ij.plugin.frame.Fitter`. Its statics
are `cf`, `fitType`, `equation` and `USER_DEFINED` (`:36-39`) and there is no fifth. So a
second click on `Curve Fitting...` runs the constructor again, `WindowManager.addWindow(this)`
at `:43` registers a second frame, and two `Curve Fitter` windows stand where every sibling
would have raised the one that is up.

The sentence is corrected in place there and the derivation is in
`tests/test_analyze_tools_rows.py`, so it cannot go false again without a test saying so. The
table it heads has gained the two rows it was missing — `Curve Fitter` and `ROI Manager` — for
the same reason: a generalisation over a table that omits its counterexample is the shape this
one failed in.

### 3a. And in all twelve, the `instance` branch cannot be entered

[#316](https://github.com/aseeber/PyFiji/issues/316) read that for two classes:
`if (instance!=null) { WindowManager.toFront(instance); return; }` is dead where PyFiji stops,
because the static is assigned *below* that point. Derived here over the whole population:
in **every one of the twelve**, the line holding `instance = this;` is below the line holding
the constructor's first `super(`. `RoiManager` is `:99` against `:88` and `SyncWindows` is
`:98` against `:92`, the narrowest is `PasteController`'s `:23` against `:17`, and the widest
is `ContrastAdjuster`'s `:87` against `:64`.

So the finding generalises without exception, and the thirteenth class has no branch to be
unable to enter. `roi_manager.py` and `sync_windows.py` therefore declare no `instance`, where
`color_thresholder.instance` holds `None` — that module had a second reason (its own guard arm
is reachable) and these do not.

## 4. The three cells: one key, one key, two keys — and the second is not a window

`command-effects.tsv:369`, `:370` and `:373`, `after_a` identical to `after_b` in all three:

| | `Curve Fitting...` | `ROI Manager...` | `Synchronize Windows` |
| --- | --- | --- | --- |
| `outcome` | `OK` | `OK` | `OK` |
| `after` | `wins=Results\|Curve Fitter` | `wins=Results\|ROI Manager; roiman=0` | `wins=Results\|Synchronize Windows` |
| `ms_a` / `ms_b` | 69 / 122 | 69 / 77 | 99 / 82 |
| keys moved | `wins` | `wins`, `roiman` | `wins` |
| window title is the row's label | no | no | **yes** |

Three rows, and the name in `wins` is the name that was clicked exactly **once**. `:88`'s
`this("Synchronize Windows")` hands the label straight down to `super`; the other two open
`Curve Fitter` under `Curve Fitting...` and `ROI Manager` under `ROI Manager...`. A reading
that took `wins` for *the row's own name appeared* would be right one time in three, which is
`Line Width... ` against `Line Width` one ticket back and `Monitor Memory...` against `Memory`
two before that.

### 4a. `roiman` is written by a static assignment, and it grades two branches

`command_effects.js:1694-1697` reads the key as `RoiManager.getInstance()`, answering `none`
for null and `getCount()` otherwise. `getInstance:2081-2086` returns the `instance` static
unless that is null *and* a macro is running. So `roiman=none>0` is `:99`'s `instance = this` —
three statements above `showWindow()` and twenty above the `WindowManager.addWindow` inside it.
It is the only term in this submenu's three cells that a window going up did not produce.

It also decides two branches nothing else in the cell mentions. `:99` is reached only if both
early returns are skipped:

    :89   if (instance!=null) { WindowManager.toFront(instance); return; }
    :93   if (IJ.isMacro() && Interpreter.getBatchModeRoiManager()!=null) { …; return; }

The harness drives every row through `IJ.run`, which sets `macroRunning`
(`IJ.java:325-326`), so `IJ.isMacro()` (`:440-442`) is **true** on the measured arm and the
second guard turns entirely on its right conjunct. `Interpreter.getBatchModeRoiManager` answers
non-null only for a running interpreter in batch mode, and the reference is driven from `jjs`
rather than from ij1's macro interpreter. Had that arm been taken, `:99` would not have run and
the key would have stayed `none`. **One key of one cell, discriminating a branch two calls
down.**

PyFiji cannot assert that term and says so rather than answering it: `roiman` is one of the
thirteen keys `command_survey.snapshot` refuses to produce, the list `wins` is on, for
`the-image-census.md`'s reason.

### 4b. The digests are derivable, and none of them is the null one

`cell-reproducibility.tsv:369`, `:370` and `:373` read `reproduces=yes` with
`c43696addb5782d8`, `828c9ee4ef9689a4` and `a9e3842e30b27a40`. Each is
`cell_reproducibility.digest(outcome + NUL + obs)` over the *effects* file's own cell,
reproduced to the character — so the two committed assets agree with each other and the
assertion is a derivation rather than three retyped hexadecimal strings.

The three are distinct, and none is `fb14e6689bfff61a`. #316 found **61** rows of that file
carrying that one value — the null digest, `sha256("OK" + NUL + "-")`, evidence that a whole
observable held still and no evidence at all about which row produced it. These three rows are
the other case: an empty cell would have collapsed them into one another, and a window's name
keeps them apart.

## 5. Three windows, three places to remember where they were, and no cell records any of them

| | remembers its position | where | written by |
| --- | --- | --- | --- |
| `Fitter` | **not at all** | — | nothing; `GUI.centerOnImageJScreen(this)`, `:75` |
| `RoiManager` | across sessions | `IJ_Prefs.txt`, `.manager.loc` | `close:2664`, read at `showWindow:157` |
| `SyncWindows` | within one session | a `static Point` (`:82`) | `close:1022`, read at `:105-108` |

`Fitter` overrides neither `close()` nor holds a location key; `RoiManager.close:2660-2683` and
`SyncWindows.close:1019-1023` both override it and both do something different with the
position.

**And `docs/wayfinder/ij-prefs-fixture.txt:39` carries `.manager.loc=793,443`**, filed as
geometry at `ij-prefs-audit.md:80`. That is #316's evidence inverted: there, `.line.loc`'s
*absence* from the same file was the proof that `LineWidthAdjuster.close` had never run on the
team's desktop. Here the key is present, so this window has been opened and shut there — and
the cell still moves no `prefs` term, for `Line Width... `'s reason and not a different one:
`Prefs.saveLocation` is inside `close()`, these constructors' last statements return at once,
and a sweep records before it dismisses ([#210](https://github.com/aseeber/PyFiji/issues/210)).
The key in the file is residue of an earlier session.

So three rows remember their position in three different places and **none of the three cells
records it**. `Monitor Memory...` (`:394`) is the fourth member of the family and the only one
whose cell holds the preference instead of the window, because its constructor's last statement
is a loop the click never returns from — which is exactly the same rule with the one input that
differs.

## 6. The fork table says 18, 1 and 0, and the biggest count is the least reachable

`macro-fork.tsv:370` gives `ROI Manager...` **18 sites over five families** — `checkbox`,
`macro-running`, `open-dialog`, `save-dialog` and `yes-no-cancel` — which is the largest count
of any row in that file (the next is 12) and 18 of its 28 `class-level` attributions. Every one
of them is a button handler: `delete:562`, `open:804,811`, `saveOne:916`, `saveMultiple:948`,
`multiMeasure:1128-1130`, `multiCrop:1352-1353`, `removePositions:1852-1856`,
`options:1922-1924`, `scale:2411`, `close:2665`. `Curve Fitting...` has one —
`open-dialog@Fitter.open:206`, the *Open* button — and `Synchronize Windows` reads `no fork
site`.

`class-level` is `tools/macro_fork.py` saying *nothing here decides whether this row reaches
these sites*, and this row is the one that whole reading was built around.
[#191](https://github.com/aseeber/PyFiji/issues/191) priced seeding the structural walk at the
constructor and refused, because the entire price fell here and every attribution it would have
bought was false. `macro_fork.CTOR_SEED_PRICE` was 14, then 11, and has been **0** since
[#226](https://github.com/aseeber/PyFiji/issues/226) took the seed: with the constructor seeded,
the walk reaches no fork-site method at all.

**A hand transcription that stops at `super("ROI Manager")` says the same thing from the other
side, and the two readings did not consult each other.** That is worth recording because
`class-level` is a *bound* and a bound is the kind of answer nobody checks: it asserts that the
tool cannot tell, not that the answer is no. Here the answer is no, read a second way.

### 6a. The row with six checkboxes is the row with no fork site

`SyncWindows`' control panel holds six checkboxes and five open ticked — *Sync cursor*
(`:707`), *Sync z-slices* (`:712`), *Sync channels* (`:719`), *Sync t-frames* (`:724`) and
*Image coordinates* (`:729`) are `true`, *Image scaling* (`:735`) is `false`. `macro_fork`'s
`checkbox` family matches `.addCheckbox(` — `ij.gui.GenericDialog`'s call, whose
`getNextBoolean` discards the widget's state under macro options — and every one of these is a
`java.awt.Checkbox` constructed straight into a `Panel`.

So a frame's checkbox is not a dialog's: nothing reads it through an options string, and the
arm [#370](https://github.com/aseeber/PyFiji/issues/370) found inverting a shipped default
cannot arise. The row with the most visible checkboxes in this submenu is the row with no fork
at all, and the two facts have one cause. `RoiManager`'s three `checkbox` sites are in
`options:1918-1959`, which *is* a `GenericDialog`, behind the *More »* menu.

## 7. What this ticket did not add, and one thing it did not chase

* **No mechanism name.** Three rows, one existing entry, and the queue's largest goes 21 → 24.
* **No `_refuse` helper.** `ij1/memory_monitor.py`, `ij1/line_width_adjuster.py`,
  `ij1/profiler.py` and `ij1/thread_lister.py` each route their `run` through one; these three
  raise in place, which is #301's finding applied — `claim_audit.refusing_functions` grades a
  whole `def`, so a `run` whose body is a *call* reads as a transcription and
  `mechanism_reach`'s `sealed` walk seals on it.
* **Two names joined `claim_audit`'s prose residue and neither is about this ticket's gap.**
  `ij.plugin.frame.RoiManager` arrives because `ij1/overlay_commands.py`'s two rulings — #288's,
  unchanged — name a class that is now transcribed, which is
  [#325](https://github.com/aseeber/PyFiji/issues/325)'s property with the module that moved the
  set and the module that wrote the sentence being different files for the first time. `Fitter`
  arrives out of `super("Curve Fitter")`: measured, the citation `Fitter.java:42` in the same
  sentence contributes **nothing**, so the name is lifted from ij1's window title, whose second
  word happens to be the class's. The other two titles this ticket quotes are not class names,
  so one sentence of three costs an entry. `tests/test_claim_audit.py` holds the census.
* **No `prefs.REGISTRY` entry** for `manager.loc` or `multi-crop.dir`. Both are declared in
  `roi_manager.py` and neither joins the audited tuple, which is `prefs.RESIZER_ZERO`'s and
  `ENLARGER_DISTANCE`'s arrangement: a dotted per-window key joins it when a ticket audits it
  there.
* **`origin=null` is not chased.** `ROI Manager...` is `null` in `command-inventory.tsv` where
  its two neighbours are `ij-1.54p.jar`. That is `class_census.null_origin_rows`' known
  population — Fiji reloads a patched ij1 through `ij1-patcher` — and it is recorded in
  `roi_manager.py` rather than investigated, because `command-inventory.md` already rules on
  the column.

---

## 8. The specimen-dependent tier, which this ticket did not touch

This document is `Analyze ▸ Tools` at the **invariant** tier, where all three rows refuse on
one mechanism. The submenu's other six are specimen-dependent and are a class ticket each, and
they have not gone the same way at all — derived from `executer.COMMANDS` rather than listed:

| label | class | today |
| --- | --- | --- |
| `Fractal Box Count...` | `ij.plugin.filter.FractalBoxCounter` | runs ([#428](https://github.com/aseeber/PyFiji/issues/428)) |
| `Analyze Line Graph` | `ij.plugin.filter.LineGraphAnalyzer` | runs ([#429](https://github.com/aseeber/PyFiji/issues/429)) |
| `Save XY Coordinates...` | `ij.plugin.XYCoordinates` | `NeedsMechanism`, `ij.io.SaveDialog` ([#408](https://github.com/aseeber/PyFiji/issues/408)) |
| `Calibration Bar...` | `ij.plugin.CalibrationBar` | `NeedsMechanism`, `GenericDialog.addCheckboxGroup` |
| `Grid...` | `ij.plugin.Grid` | `NeedsMechanism`, `ij.gui.ShapeRoi` ([#367](https://github.com/aseeber/PyFiji/issues/367)) |
| `Scale Bar...` | `ij.plugin.ScaleBar` | `NotBuilt` ([#378](https://github.com/aseeber/PyFiji/issues/378)) |

So this submenu's nine rows reach **five** distinct mechanisms between them and no two of the
refusing six stop in the same place — §1's *one refusal, three times* was true of the invariant
tier and is not true of the submenu. `Grid...` is the newest of them and the only one whose
mechanism is a **selection class**; `docs/wayfinder/grid-rows.md` is its account, and its §3 is
the reason a row that merely refuses is still worth a 5,097-cell reference.

## 9. `ROI Manager...` runs, and the two-step dependency §2 named was paid in one step

[#537](https://github.com/aseeber/PyFiji/issues/537). §2 measured that
`ij.plugin.frame.RoiManager` was *the one mechanism in the vocabulary that is also a row*, and
drew the consequence that **two of the queue's entries could not be paid in either order** —
`a non-image top-level window` first, then the manager. That ordering turned out to be a fact
about the *vocabulary* rather than about the work: #406 built `ij.plugin.frame.PlugInFrame`,
which is the whole of what the first entry owed this row, and once that was there the second
entry was one module and one window. So the dependency was real, it was paid in the order §2
predicted, and what separated the two payments was the queue's own ranking rather than
anything either entry required.

**All three labels run.** `Analyze ▸ Tools ▸ ROI Manager...` opens the window;
`Image ▸ Overlay ▸ To ROI Manager` creates a manager if there is none and hands it the
overlay; `From ROI Manager` reproduces `command-effects.tsv:239`, which is **ij1's own
refusal** — the reference's session had no manager open, so `getInstance2()` answered null and
`OverlayCommands.java:358-361` logged *"ROI Manager is not open"* and aborted the macro. A row
whose committed cell is an error is graded by reproducing the error, and the *other* arm —
what a click with the window open does — is graded against a manager the test opens itself.

The mechanism retires from `command_survey.MECHANISM_NAMES`, 34 entries to **33**, so §2's
first sentence is now false in the only way it could become false: the intersection it
measured is empty because the one member was built. `a non-image top-level window` loses this
submenu's second label and keeps nineteen.

**What the manager still refuses is a table rather than a ladder.** Nine of ij1's hundred-odd
methods are built, and the rest are named at the statement they stop on:
`roi_manager.BUTTON_REFUSALS` is five of the window's nine buttons, `POPUP_METHODS` splits the
twenty-four `More »` items into the six that are a method of this class and the eighteen that
are not, and `_RUN_COMMAND_LADDER` is twenty-two of the thirty verbs `runCommand(String)`
takes. A reader counting what this window cannot do counts three dicts; `tests/test_roi_manager.py`
derives every one of those figures rather than restating it.

## 10. `Synchronize Windows` runs, and the cursor half is not the half that was gated

[#547](https://github.com/aseeber/PyFiji/issues/547). The second of the three, and it needed
nothing this submenu did not already have: #406 built `ij.plugin.frame.PlugInFrame`, #538
built `ImagePlus.addImageListener` and `Executer.addCommandListener` with their emitters, and
what was left between the click and the window was a list, eight widgets and two
subscriptions. `src/pyfiji/ij1/sync_windows.py` is the model and the door,
`src/pyfiji/ui/sync_windows.py` is the window, and `tests/test_sync_windows.py` is the oracle.

| | before | after |
| --- | --- | --- |
| rows of this submenu's three that run | 1 of 3 | **2 of 3** |
| new mechanism names | — | **0** |
| mechanism queue, labels | 64 | **63**; `a non-image top-level window` 17 → **16** |
| `MECHANISM_NAMES` | 31 | **31** |
| backlog rows / groups / tickets | 105 / 37 / 37 | **104** / 37 / 37 |
| `port_barrier` pins | 273 / 306 / 88 | **274** / **305** / **87** — #548's `+1, -2, -2` at one def |
| barrier census, built / refuses | 769 / 802 | 769 / **803** |
| `silent_arms.ROW_EXPOSURE` | 181 | **182** |
| `mechanism-reach.tsv` | 31 × 6 | **31 × 6, byte-identical** |
| purpose-built references taken | — | **0** |
| committed cells asserted | — | **1** — `command-effects.tsv:373`, both specimens |

**§5's reading is the one that needed sharpening and it was right about the wrong thing.**
That section recorded this window's `static Point` as *within one session*, between `Fitter`'s
nowhere and `RoiManager`'s `IJ_Prefs.txt`. True, and incomplete: `SyncWindows.java:105-108` is

    if (location==null) location = getLocation();
    else                setLocation(location);

with **no `GUI.centerOnImageJScreen` in either arm**, where `Channels.java:124-128` — the same
two-arm `static Point` shape, built at #535 — centres in its null arm. So this is the one
window in `Analyze ▸ Tools` that never centres: it opens wherever the window manager put it
and returns there for the rest of the session. Two code shapes a line apart, differing by a
whole behaviour, and §5's table has no column for it.

### What the row does, and what it owes

Six checkboxes, two buttons and a multi-select list of the open images (`:634-755`). Ticking
two stacks and dragging one's z selector moves the other, which is the row's whole point and
needs no mouse event: `ui/stack_window.StackWindow._sync_windows` is
`StackWindow.java:149-166`, the **only** publisher `SyncWindows` has in the 1.54p tree —
`grep -rn "SyncWindows" ij/` outside its own file answers with `StackWindow.java` and nothing
else — and `ui/stack_window.py:42-43` had named that publisher as its own gap since #36.
`imageOpened`/`imageClosed` rebuild the list off #538's registry, and `commandExecuting`
broadcasts `In [+]` and `Out [-]` to the other ticked canvases.

**The cursor half is declared absent and the measurement is why.** Seven mouse methods
(`:225-542`) sit behind two statements, `addWindows`' `addMouseMotionListener` /
`addMouseListener` at `:830-831`, and `ij1/sync_windows.MOUSE_SYNC_ABSENT` names that registry
rather than the seven methods. Three things are missing and only one of them is a mechanism:

1. `ij.gui.ImageCanvas` has no mouse registry here — `ui/canvas.py` handles its own press,
   move, release and leave and offers nothing a third party can join.
2. `roi.Roi` has no `is_cursor` and no `non_scalable` field, which `setCursor` (`:902-924`)
   sets on the cross-hair it adds to each synced image's overlay.
3. **`ui/canvas.py` paints no overlay at all** — `grep -n overlay src/pyfiji/ui/canvas.py`
   answers with nothing, which #549 recorded from `Grid...`'s end.

So building the registry would produce a cross-hair nobody could see, which is the measured
argument for refusing by a sharper name rather than building it. It buys **no vocabulary**:
#535's rule is that a mechanism name is bought by a label, the row runs, and no label rests on
it. What counts it instead is `silent_arms`, whose `ROW_EXPOSURE` rises by one for exactly
this reason — the module goes on naming an absence and stops declaring one.

### Three methods of this class have no caller, in ij1

`boundingRect` (`:761-779`), `getImageTitleFromVector` (`:945-957`) and `getIndexOfImage`
(`:962-976`) each appear exactly once in the whole pinned tree, at their own declaration. So
`RSZ`, `SZ` and `SCALE` — the three constants ij1 comments *"could be changed to tune
performance"* — are read only inside a method nothing calls, and `SyncWindows` grew an API for
a plugin that was never written. All three are transcribed and
`tests/test_sync_windows.py` re-greps the tree rather than restating it.

### The census reads `refuses` for a method whose row runs

`port_barrier`'s barrier census moves `built` by **zero** and `refuses` by **+1**, and the
method that moved is not the ticket's: `StackWindow._sync_windows`, a new publisher, resolves
by bare method name into the common pool of 289 refusals exactly as its neighbours do.
`SyncWindows.run` reads `refuses` on **both sides** of the commit — before because its whole
body was a `raise`, after because `window_manager.to_front` resolves the same way. #546's
`FileSaver.save_as_zip` is the same verdict reached by the opposite route (a transcription that
kept one `raise`), and the pair is the clearest statement available that this census reads what
a static walk can clear and not what a click can do.

`docs/wayfinder/mechanism-reach.tsv` is **byte-identical** across the landing, 31 × 6 with not
one cell moved and `git diff --numstat` reading `0 0`. The two causes meet: the entry this row
leaves keeps sixteen other labels so no `SITES` key retires, and `sealed` — the one reading a
landing normally moves — is taken off the barrier census, where this row's method did not move
either. So the asset's answer to *what does PyFiji still not reach* is unchanged by a row that
now runs, which is that table saying out loud what it measures.

## 11. `Curve Fitting...` runs, and the window that cannot be a singleton proves it by opening twice

[#588](https://github.com/aseeber/PyFiji/issues/588). The third of the three, and the last.
`src/pyfiji/ij1/fitter.py` is the model and the door, `src/pyfiji/ui/fitter.py` is the window,
and `tests/test_fitter.py` is the oracle. **No Fiji was launched, no `jjs` was run and no
reference was taken**; the committed cell was already here and so was the regression this
row's *Fit* button runs.

| | before | after |
| --- | --- | --- |
| rows of this submenu's three that run | 2 of 3 | **3 of 3** |
| new mechanism names | — | **0** |
| mechanism queue, labels | 40 | **39**; `a non-image top-level window` 13 → **12** |
| `MECHANISM_NAMES` | 22 | **22** |
| `port_barrier` pins | 296 / 317 / 82 | **297** / 317 / **81** |
| barrier census, built / refuses / unresolved | 861 / 1086 / 1 | **880 / 1094 / 1** |
| `silent_arms.ROW_EXPOSURE` | 199 | **200** |
| `claim_audit` residue | 40 | **38** |
| `mechanism-reach.tsv` | 22 × 6 | **22 × 6, byte-identical** |
| purpose-built references taken | — | **0** |
| committed cells asserted | — | **1** — `command-effects.tsv:369`, both specimens |

### The one reading in this document that could only ever be measured by running the row twice

§3 derived, from the pinned tree, that `ij.plugin.frame.Fitter` is the one `PlugInFrame` here
with no `static instance` field, and drew the consequence in prose: *a second click on
`Curve Fitting...` runs the constructor again*. That sentence had no oracle for seven tickets
because the row refused at its first statement. It has one now and it is three lines:

    executer.run("Curve Fitting...")
    executer.run("Curve Fitting...")
    WindowManager.get_non_image_titles() == ("Curve Fitter", "Curve Fitter")

No other window class in this tree can produce a registered-window list with a repeat in it,
so this is not an assertion that could have been written against any sibling and happened to
be written here.

### What a click grades and what it cannot

The cell's only key is `wins`, and `wins` is not in `command_survey.PRODUCED` — the
reference's launch had a `Results` window this port cannot have, so the term is compared by
*shape* and the live list is asserted separately. That is §4's arrangement unchanged.

What the cell says **nothing** about is the fit, because no row of `command-effects.tsv`
presses a button. So `doFit` is graded against `ij1/curve_fitter.py`'s straight-line
regression, which `docs/wayfinder/fractal-box-count-reference.tsv` measures against a running
Fiji from the other side: `FractalBoxCounter.plot:194-196` is the same
`new CurveFitter(x, y)` and the same `doFit(STRAIGHT_LINE)` this button runs, reached from a
row whose cell records pixels. A button with no cell, graded through a cell with no button.

### The Log entry is eleven lines and two of ij1's own are skipped by ij1

`getResultString:656-677` has two `!linearRegressionUsed` clauses — the completed-minimization
count (`:662`) and the `(max: n)` beside the iteration count (`:664`) — and a straight-line
fit takes neither. So this port's output for this fit is ij1's output for this fit rather than
a subset of some other one, and the `INITIALIZATION_FAILURE` early return at `:660-661` is
unreachable for the same reason `getStatus:641-643` is: **a regression reports `SUCCESS` by
construction and not by inspection.** It never looks at the residual, the parameters or the
data. That is why `Fitter.doFit:109-113` tests `Double.isNaN(getSumResidualsSqr())`
separately — the status cannot carry that news on this arm — and it is the one reading in this
section that changes which of ij1's own branches a reader should expect to see fire.

### The absence the Fit button reaches is a method, not a class, and the order is ij1's

`Fitter.plot:139-142` is two statements, `cf.getPlot(...)` and `plot.show()`, and **both
exist**. What is missing is `CurveFitter.getPlot:1395-1460`, whose four unbuilt calls are
`Plot.setFrameSize`, `Plot.setLabel` and `Plot.addLabel` — the last of which builds a
`PlotObject.LABEL`, the object type `plot.NOT_TRANSCRIBED["shapes"]` has named since #570 and
which #587 left behind when it built the CIRCLE arms. Everything else the method asks for is
in the tree, including the CIRCLE marker itself.

So the refusal is raised from the method that is absent rather than from the method that calls
it — #301's finding, because `claim_audit.refusing_functions` grades a whole `def` and a `def`
whose body is a call is a transcription. And the sentence names the **method**:
`ij1/curve_fitter.py` transcribes `ij.measure.CurveFitter`, so a bare class name there would
read as a debt the tree had already paid, which is #581's correction one ticket over.

**`:119` is above `:120`**, so a *Fit* press writes the Log entry ij1 writes and then raises on
the plot. One further consequence, and it is ij1's rather than this port's: `:121`'s
`this.fitType = fitType` is *below* the plot, so a fit whose plot throws leaves `cf` set and
`fitType` at `-1` — which makes `applyFunction`'s `cf==null || fitType<0` guard reachable here
after a successful regression. ij1 wraps neither statement, so the same would happen in Fiji.

### Three methods with no caller, derived rather than asserted

`cut`, `copy` and `paste` (`:289-324`) and `actionPerformed`'s `MenuItem` arm (`:235-245`) are
unreachable from the window that defines them, and the evidence is two greps of the pinned
file: `Fitter.java` constructs no `MenuItem` and calls no `setMenuBar`. So nothing can make a
`MenuItem` the source of its own `ActionEvent`. `tests/test_fitter.py` §4 re-greps rather than
restating, which is §6's arrangement for the fork table applied to a dead branch.

`itemStateChanged:230-232` is the same shape one level smaller: it writes `fitTypeStr`, and
`fitTypeStr` is declared at `:29` and read **nowhere** — `actionPerformed:248` goes back to
`fit.getSelectedItem()`. It is transcribed as dead weight because dropping it would drop the
evidence.

### The text area's peer is unmeasured, and the tool that would have answered was not asked

`generic_dialog.text_area_size` is #545's measured AWT `TextArea` peer and it is keyed on a
*pixel size*, swept for the one family `addTextAreas` uses — `SansSerif`. This window's area is
`Monospaced 12` (`Fitter.java:69`), so the table has a row for the size and none for the font,
and a call passing `("Monospaced", 12)` would have come back with SansSerif's 7 px and
presented it as measured. `ui/fitter.FitterWindow._pack` therefore uses Qt's metrics for the
font the area actually has inside AWT's own formula and AWT's own measured `+20` pad, and says
so. The gap is one measurement: `tools/awt_dialog_peers.js` sweeping a second family.

### The fit thread moved across the seam for a reason the two windows before it did not have

`ui/line_width_adjuster.py` put its worker in `ui/` because two of the loop's three statements
were widget calls. This window's thread is in `ui/` for the opposite reason: ij1's fit thread
**touches the text area** — `getData:147-150` is `selectAll()`, `getText()` and `select(0,0)`
— and Qt forbids that from a worker where AWT tolerated it. So the three widget calls are
marshalled back and the arithmetic stays on the thread, which leaves
`ij1/fitter.Fitter.get_data` reading as four statements in ij1's order.

One divergence, named rather than implied: ij1's fit thread has no `UncaughtExceptionHandler`,
so a throw out of `doFit` prints a stack trace to the **console**, and this port has no console
window. `FitterWindow._fit_worker` keeps the exception on the window for a test to read and
writes it to the Log for a user to see. ij1 would not put it there; it is the nearest
observable this port has, it is where `doFit:119` wrote the fit's own result one statement
earlier, and on this port the throw is not hypothetical.

### The census moves nineteen methods into `built` and the flip is the door itself

`port_barrier`'s barrier census goes 861/1086/1 to **880/1094/1**: twenty-seven arrived
(eighteen `built`, nine `refuses`), none left, and **one flipped** — `Fitter.run`, from
`refuses` to `built`, which is the method the row enters and the method the landing paid.
#579 and #587 each recorded the opposite inversion on `ij.gui.Plot`, where the method that
paid the mechanism filed itself under `refuses`; this one does not, because `Fitter.run`'s
body is a call to a module-level listener and the listener is `None` in this package.

`REFUSING_DEFS` is **flat at 317 over an exact cancellation** — `Fitter.run` stopped being a
`raise` and `CurveFitter.get_plot` started being one — while `WHOLE_BODY_REFUSALS` falls
82 → 81, because only the departing one was a whole-body raise: the arriving method imports
`NotTranscribed` on the line above its own. A pin that measures the spelling and a pin that
measures the count, parting again.

`claim_audit`'s residue falls **40 → 38, two names on one deleted sentence**:
`fitter.NOT_TRANSCRIBED_SENTENCE` named `Fitter` and `ij.gui.Plot` in one breath, and nothing
arrived to replace either. `docs/wayfinder/mechanism-reach.tsv` is **byte-identical**, 22 × 6
with `git diff --numstat` empty, for §10's two reasons unchanged: the entry keeps twelve other
labels so no `SITES` key retires, and this row's seed is `PlugInFrame.<init>`, which no
landing here moved.

### What `Record...` and `Fonts...`, this ticket's other two labels, still owe

Both stay on `a non-image top-level window`, and the reasons are different in kind.

`Plugins ▸ Macros ▸ Record...` is `ij.plugin.frame.Recorder`, 1,029 lines, and its cell is
`wins=Results|Recorder` — the same one-key shape this row had. What makes it a larger ticket
than its cell suggests is the sentence in #588's own body: *the recorder must record*. Every
`GenericDialog` in this tree would have to call `Recorder.recordOption` at the points ij1
calls it, which is a change in every dialog rather than one window.

`Edit ▸ Options ▸ Fonts...` is `ij.plugin.Text`, 120 lines, and its cell is `-` on both
specimens. `docs/wayfinder/empty-cells.tsv:23` rules that gap **`instrument gap` /
`sampling race`**: `SimpleCommands.java:64-69` starts a `Thread` and returns in 1–3 ms while
the window arrives 179–298 ms later, so the snapshot fires before it exists. The term that
does arrive on 6 of 6 drives is `dlg=NonBlockingGenericDialog[Fonts]` and not `wins=`. So
building that row would land a window **with no committed cell to assert**, which is
`docs/wayfinder/command-effects.md:418-444`'s rule — `after=-` is never a passing grade — and
it is why this ticket landed the row whose cell is a measurement rather than the row whose
class is smallest.
