# `Image ▸ Adjust`'s four remaining rows — two `PlugInFrame`s that answer differently, and a canvas command that does not resize

[#316](https://github.com/aseeber/PyFiji/issues/316). The four rows this submenu had left at
the invariant tier are `Canvas Size...`, `Color Threshold...`, `Coordinates...` and
`Line Width... ` (`IJ_Props.txt:125`, `:127`, `:128`, `:129` — `adjust05`, `adjust07`,
`adjust08`, `adjust09`). Three run; one refuses by a mechanism already in the queue. **No
Fiji was launched, no `jjs` was run and no reference was taken**: every figure below comes
off `docs/wayfinder/command-effects.tsv`, `docs/wayfinder/macro-fork.tsv`,
`docs/wayfinder/cell-reproducibility.tsv`, `docs/wayfinder/ij-prefs-fixture.txt` and the
pinned 1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ij1/canvas_resizer.py`, `ij1/color_thresholder.py`,
`ij1/coordinates.py` and `ij1/line_width_adjuster.py`; the evidence is
`tests/test_adjust_rows.py`.

| | before | after |
| --- | --- | --- |
| rows of this submenu that are answered | 0 of 4 | **4 of 4** — 3 run, 1 `NeedsMechanism` |
| new mechanism names | — | **0** — `a non-image top-level window` was already the queue's largest |
| purpose-built references taken | — | **0** |
| committed cells asserted | 0 | **6** — three rows × two specimens, all agreeing first run |
| backlog rows | 245 | **242** |
| tickets | 83 | **83** — the submenu ticket survives on its three `NeedsMechanism` rows |
| mechanism queue, labels | 83 | **84**; `a non-image top-level window` 20 → **21** |

> **Superseded in one row by [#406](https://github.com/aseeber/PyFiji/issues/406), and in
> nothing else.** That ticket built the mechanism `Line Width... ` was filed under —
> `ui/plug_in_frame.PlugInFrame` — so the submenu is now **4 of 4 running**, the backlog is 237
> and the queue's entry is 24. Everything below stands, including §1's whole argument: the two
> `PlugInFrame`s in this submenu are *still* told apart by their cells rather than by the class
> hierarchy, and what changed is the outcome and not the reason. `Color Threshold...` runs
> because its `IJ.error` guard returns two statements above a frame it never builds;
> `Line Width... ` runs because the frame exists. The table row *PyFiji's answer:
> `NeedsMechanism`* in §1 is that ticket's reading on the day it landed and is kept as such.
> `docs/wayfinder/non-image-windows.md`.

## 1. Two `PlugInFrame`s in one submenu, and the one key their cells share says opposite things

`Color Threshold...` and `Line Width... ` are both `ij.plugin.frame.PlugInFrame` subclasses
whose constructor *is* the command — ij1's `run(String)` for each is `PlugInFrame`'s empty
one (`PlugInFrame.java:27-28`). A reading that stopped at the superclass would file both
under the same refusal. The reference says they are not the same row:

| | `Color Threshold...` (`:159`) | `Line Width... ` (`:162`) |
| --- | --- | --- |
| `outcome` | `THREW` | `OK` |
| `after_a` | `wins=Results\|Log; log=Color Thresholder: … \n ; threw=java.lang.RuntimeException: Macro canceled` | `wins=Results\|Line Width` |
| `after_b` | identical to `after_a` | identical to `after_a` |
| `ms_a` / `ms_b` | 82 / 60 | 54 / 48 |
| keys the cell moves | `wins`, `log`, `threw` | `wins` |
| what `wins` gained | `Log` — opened by the `IJ.error` | `Line Width` — the frame itself |
| PyFiji's answer | **runs** | `NeedsMechanism` |

**The one key both cells move is `wins`, and that is the trap.** A `PlugInFrame` refusal is
*expected* to move `wins`, so a reading that stopped at the key name would see two rows
agreeing. What `wins` gained is the opposite thing in each: the Color Thresholder's `Log`
window is the console its own error opened, two statements above the frame it never built.

The difference is four lines of ij1:

    LineWidthAdjuster.java:29-35   super("Line Width"); if (instance!=null) …; WindowManager.addWindow(this);
    ColorThresholder.java:89-99    super("Threshold Color"); if (instance!=null) …;
                                   ImagePlus imp = WindowManager.getCurrentImage();
                                   if (imp!=null && imp.getBitDepth()!=24) { IJ.error(…); return; }

`super(title)` is `java.awt.Frame` plus `enableEvents`, two listener installs and a
`setIconImage` (`PlugInFrame.java:12-24`) — **no `show()` and no `WindowManager.addWindow`**.
So the Color Thresholder's frame exists as an object and is invisible to every observable the
sweep records; the two statements that would put it on screen are `:101` and `:465`, and on
an 8-bit or a 16-bit image the guard returns before either. The whole of that row's measured
behaviour is an `IJ.error` and the `Macro.abort` its non-null title triggers
(`IJ.java:843,852-853`), and PyFiji has both.

`ij.plugin.StackReverser` is the standing precedent for the shape — a built row with one
refused arm inside it — and this one differs in the direction that matters. There the refused
arm needed a single-channel composite that no `composite_image.wrap` call site can produce.
Here it is reached by **any RGB image, and by no image at all**: `:96`'s test is
`imp!=null && getBitDepth()!=24`, so a click with nothing open falls straight through to the
window. `tests/test_adjust_rows.py` §5 drives both.

### 1a. The `instance` branch cannot be entered, in both classes

Each constructor opens `if (instance!=null) { WindowManager.toFront(instance); return; }`
(`ColorThresholder.java:91-94`, `LineWidthAdjuster.java:31-34`), and in each the static is
assigned exactly once — `ColorThresholder.java:102`, `LineWidthAdjuster.java:36` — **below**
the point PyFiji stops. So neither branch can fire here, by a statement upstream rather than
by a missing feature. `color_thresholder.instance` is declared and holds `None` for that
reason; `flipStack:38`'s composite test is the same shape one ticket back.

### 1b. Which half of the pair a cell records depends on whether the click returns

`Monitor Memory...` (`:394`) records `prefs=(+.memory.loc=1152,318)` and **no window**;
`Line Width... ` records a window and **no preference**. Both are `PlugInFrame`s, and the
whole difference is the last statement of the constructor. `MemoryMonitor`'s is
`while (!done) {…}` (`MemoryMonitor.java:64-70`), so the sweep had to shut the window before
it could read anything — and shutting it ran `PlugInFrame.close`, where `Prefs.saveLocation`
lives. `LineWidthAdjuster`'s are `thread.start()` and `addKeyListener` (`:80-83`), both of
which return at once, so the census read `WindowManager.getNonImageTitles()` with
`Line Width` still in it and `IJ_Prefs.txt` without `.line.loc`. The team's file carries no
`.line.loc` line at all, which is the same fact from the other side: `:158` has never run on
that desktop.

So two rows waiting on one mechanism agree on **one** key and on nothing it means, and a
reading that took either cell for *what a `PlugInFrame` does to the observable* would be
wrong about the other.

### 1c. The label ends in a space, and that is ij1 disambiguating itself

`adjust08` is `"Line Width... ,ij.plugin.frame.LineWidthAdjuster"` and `options09` is
`"Line Width...,ij.plugin.Options("line")"`. Two rows, two classes, two submenus, and the
only thing keeping them apart in `Menus`' command table is the trailing blank
(`IJ_Props.txt:128` against `:106`). `command-inventory.tsv` records `trailing=yes` on one
and nothing on the other. `line_width_adjuster.MENU_GAPS` keys on the label **with** the
space; drop it and the module claims `Edit ▸ Options ▸ Line Width...`, which
`ij1/options.py` already answers and which `executer.MisdeclaredRows` would report.

## 2. `Canvas Size...` — the two keys it moved, and neither of them is a pixel

`command-effects.tsv:161`, identically on both specimens:

    after   prefs=(~.resizer.zero=true>false); img.thr=none

No `img.w`, no `img.h`, no `img.px`, no `img.labels`, no `img.roi`, no `img.ovl`. A command
whose entire subject is the canvas leaves a 64×64×17 stack at 64×64×17 and a 96×64×16 one at
96×64×16, to the byte.

**That is the row doing its work with the numbers the dialog handed it.** `:37-39` seed
*Width* with `wOld`, *Height* with `hOld` and *Position* with `sPositions[4]` — `"Center"`.
`command_effects.js` drives every row through `IJ.run` with an options string nothing
matches, so each `getNextNumber`/`getNextChoiceIndex` reads that default back: `wNew==wOld`,
`hNew==hOld`, `iPos==4`, and `:52-55`'s four offsets are all zero. `expandStack` then
allocates a same-size processor per slice, fills it with the background, and pastes the old
slice at `(0,0)` — every pixel overwritten by the one that was there. The fill is real and it
is invisible, which is why `img.px` is **absent** from the cell rather than present-and-equal.

The two terms that did move are the two things that are not the canvas:

* **`img.thr=none` is `setStack`, not this class.** `:82`'s `imp.setStack(null, stackNew)`
  ends at `setProcessor2` and a freshly built processor carries no threshold
  (`ImagePlus.java:846,852`). `Image ▸ Transform ▸ Bin...` found that line and
  `ij.plugin.StackReverser` is the other row that records it.
* **`~.resizer.zero=true>false` is the macro fork, persisted.** See §3.

`macro-fork.tsv:161` names three sites and reads `one arm of two`:

    structural:checkbox@CanvasResizer.run:40
    structural:macro-running@CanvasResizer.run:84
    structural:macro-running@CanvasResizer.run:91

The two `macro-running` sites are inside the `else` of `if (fIsStack)` and both specimens are
stacks, so the cell says nothing about either. `macro_fork` publishes that family with **no
ruling** (43 sites, `unread`); the reading `canvas_resizer.run` takes is stated rather than
assumed — `IJ.run` sets `macroRunning` (`IJ.java:325-326`), so the reference's arm would have
skipped `Undo.setup` even had it reached those lines.

### 2a. `Java`'s `/` and Python's `//` disagree on a shrinking canvas

`:52` is `int xC = (wNew - wOld)/2`, and on a *shrink* that numerator is negative. Java
truncates toward zero and Python's `//` floors: `-5/2` is `-2` there and `-3` here. Nothing
in the reference reaches it — the measured arm has `dw == dh == 0` — so this is a claim about
the first click that shrinks a canvas by an odd number rather than about a cell.
`canvas_resizer.offsets` spells it `int(dw / 2)`, and `tests/test_adjust_rows.py` §3 grades
all nine anchors on an odd shrink as well as on an odd grow.

## 3. The one preference this row moves is moved by the instrument

`zeroFill = Prefs.get("resizer.zero", false)` is an **instance** field initialiser
(`CanvasResizer.java:14`), so a fresh `CanvasResizer` per click reads the file afresh —
`prefs.CALL_SITE`, the timing `ENLARGER_DISTANCE` already carries and the one that separates
this class from the statics in `ij.plugin.RoiScaler`.

| | value | source |
| --- | --- | --- |
| ij1's default | `false` | `Prefs.get("resizer.zero", false)`, `CanvasResizer.java:14` |
| the team's file | `true` | `docs/wayfinder/ij-prefs-fixture.txt:141`, and `ij-prefs-audit.md:27` |
| the checkbox at `:40` therefore opens | **ticked** | |
| what `getNextBoolean` answered under macro options | `false` | the label is not in the string |
| what `:49` saved | `false` | `command-effects.tsv:161`'s `~.resizer.zero=true>false` |

`ij.plugin.HyperStackMaker` ([#370](https://github.com/aseeber/PyFiji/issues/370)) is the
standing precedent for a shipped default the measured arm inverts. This row adds the half
that one did not have: **the inverted default is written back to the file**, so the next
*click* on this desktop opens with the box clear. A `~` and not a `+` in the cell, because
the key was already there.

`prefs.RESIZER_ZERO` is declared outside `prefs.REGISTRY`, which is `ENLARGER_DISTANCE`'s
arrangement: that tuple is the audited set `tests/test_prefs.py` names key by key, and a
dotted per-click plugin preference joins it only when a ticket audits it there.

## 4. `Coordinates...` — an empty cell is a fixed point, not an absence

`command-effects.tsv:163` records `OK` and an empty `after` on both specimens, 7 ms and
6 ms; `macro-fork.tsv:163` reads `no fork site`. The class writes **six** fields of
`Calibration` on the path it takes and each is written back the value it was read from.

Both specimens are `roi=32,32,16,16`, uncalibrated (`img.cal=1,1,1,pixel,0,0,20`), and 17 and
16 slices deep, so the box is non-degenerate (`mode = ROI_BOUNDS`, `:49`), `isStack` is true,
and the six numeric defaults are `getX(32)=32`, `getX(48)=48`, `getY(32,h)=32`,
`getY(48,h)=48`, `getZ(0)=0`, `getZ(n)=n` — every one the identity. `:111-120` then recompute
`pixelWidth = (48-32)/16 = 1`, `pixelHeight = 1`, `pixelDepth = (n-0)/n = 1`, and each origin
as `coordinate2offset(v, v, 1) = v - v/1 = 0`.

**The arithmetic is not a no-op; its fixed point is.** A transcription that dropped `:113`'s
`bounds.x` term, or divided by `bounds.width` where ij1 divides by `pixelWidth`, would still
produce an empty cell on these two specimens. `tests/test_adjust_rows.py` §4 therefore grades
the six writes on a **calibrated, offset** fixture as well as on the reference's own.

`cell-reproducibility.tsv:163` gives this row `run_one_digest=fb14e6689bfff61a`, which is the
same digest `Edit ▸ Options ▸ Line Width...` carries at `:135` — and **61 of the file's rows
carry it**. It is the null digest, `sha256(outcome + NUL + "-")`: evidence that the whole
observable held still in a second JVM, and no evidence at all about which row produced it.

### 4a. The sentinel is what the empty cell really pins

`Y_unit` and `Z_unit` are seeded with `"<same as x unit>"` whenever they match the default
unit (`:77`, `:79`), and `:130`/`:136` compare the answer against **both** the old unit and
that sentinel before calling a setter. Read the sentinel back and nothing is written. Get
that test wrong in either direction and `img.cal`'s unit field moves — from `pixel` to the
literal eleven-character string — which the cell would have reported.

### 4b. Three findings in the source that no cell can see

* **`getY` here is the two-argument overload** (`:59`, `:65-66`), which honours `invertY` and
  the global *Invert Y Coordinates* measurement bit; the write-back at `:114` uses the plain
  `pixelHeight`. So an inverted image's read and its write disagree by construction. ADR 0005
  reproduces Fiji's defects; `calibration.get_y_with_height` is the overload, added here.
* **The `POINT` test is an `and`** (`:46`): `width==0 && height==0`. A horizontal line
  selection has zero height and non-zero width, so it is `ROI_BOUNDS` — and `:112`'s division
  by `bounds.height` is a division by zero.
* **`:117-118` have no `invalidNumber` check** where the four corner fields at `:103-106` do,
  so a non-numeric *Front* or *Back* reaches `:119` as NaN and lands in `pixelDepth`.

And one absence in ij1 rather than in PyFiji: `:140` assigns `ImageWindow win =
imp.getWindow()` and never reads it.

### 4c. `dialogItemChanged`'s three inequalities are not symmetric

`xr>xl` and `zl>zf` are strict orderings; the vertical test is `yt!=yb`, which **allows a top
below its bottom** (`:176`, `:178`). That is what makes a negative `pixelHeight` reachable at
`:112`, and therefore what `:115`'s `setInvertY` and `:122-123`'s absolute value exist to
catch. Tighten that one test to match its neighbours and two later statements become dead.

### 4d. The listener runs on the measured arm too, and it runs first

`showDialog` under macro options calls `dispose()` and returns
(`GenericDialog.java:1509-1512`), and `dispose` ends at `finalizeRecording`, which calls the
**first** registered listener once with a null event (`:1577-1580`). `Coordinates` registers
itself at `:81` and nothing else registers, so on the reference's own arm
`dialogItemChanged` consumes all six numeric fields *before* `run:103` reads one. The
`reset_counters` either side of that call is what keeps the two readings from interleaving.

The observable consequence is small and it is a good oracle: a non-numeric *Left* produces
**two** identical `Macro Error` log lines for one field. A transcription that skipped
`finalizeRecording`'s call would produce one and look correct.
`ij.plugin.filter.MaximumFinder` is where that second call was found by measurement in the
first place, and `tests/test_adjust_rows.py` §4 is where it is asserted here.

## 5. What this ticket added below the rows

| where | what | why the row needed it |
| --- | --- | --- |
| `calibration.get_unit` | `Calibration.java:139-141` | `Coordinates:72` asks the **default** unit and compares Y and Z against it |
| `calibration.get_y_with_height` | `:217-225`, the two-argument `getY` | `Coordinates:59,65,66`; the first door in the tree to reach `INVERT_Y` through a calibration |
| `calibration.get_z` | `:228-230` | `Coordinates:61,68,69` |
| `calibration.set_invert_y` / `get_invert_y` | `:508-510`, `:513-515` | `Coordinates:115` and `:93` |
| `roi.float_bounds` | `Roi.java:499-504` | `Coordinates:45`, and its width/height decide which of three dialogs a click gets |
| `image_processor.global_background_value` | `ImageProcessor.java:473-479` | `CanvasResizer:111,124` |
| `toolbar.BACKGROUND_VALUE` | `Toolbar.java:105` | the NaN the line above tests |
| `prefs.RESIZER_ZERO` | `.resizer.zero` | §3 |

**And one stale claim corrected.** `calibration.py`'s `invert_y` field note read *"which also
consult a global `Analyzer` measurement flag PyFiji has no `Analyzer` for — so the field is
carried and the *coordinate* rule is not"*. `ij1/analyzer.py` has held `get_measurements` and
`update_y` since [#327](https://github.com/aseeber/PyFiji/issues/327) and
`measurements.INVERT_Y` is `4096`; the sentence had gone false and nothing graded it. The
coordinate rule is transcribed now, at `get_y_with_height`.
