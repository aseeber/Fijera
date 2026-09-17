# `ij.plugin.ScreenGrabber`'s three rows — one door, two orders, and a discharge that only one arm can honour

[#380](https://github.com/aseeber/PyFiji/issues/380) owns `Plugins ▸ Utilities ▸ Capture Screen`,
`Capture Delayed...` and `Capture Image` — the whole of `ij.plugin.ScreenGrabber`, 89 lines and
the only class in the pinned 1.54p tree that constructs a `java.awt.Robot` — *constructs*, not
*names*, because `ScreenGrabber.java:5` is `import java.awt.*` and the fully-qualified name
appears nowhere in the file.

**No Fiji was launched, no `jjs` was run and no reference was taken.** Every figure below comes
off `docs/wayfinder/command-effects.tsv`, the pinned tree under `build/ij1src/`, and PyFiji's own
arithmetic. The module is `src/pyfiji/ij1/screen_grabber.py`; the evidence is
`tests/test_screen_grabber_rows.py`.

| | before | after |
| --- | --- | --- |
| rows of this class that are answered | 0 of 3 | **3 of 3** — 0 run, 3 `NeedsMechanism` |
| new mechanism names | — | **1** — `java.awt.Robot` |
| purpose-built references taken | — | **0** |
| committed cells read | 0 | **6** — three rows × two specimens, every term but `img.px` |
| backlog rows | 228 | **228** — `NeedsMechanism` is discharged *in place* |
| rows still somebody's to build | 128 | **125** |
| tickets | 80 | **80** |
| mechanism queue, labels | 98 | **101**; `java.awt.Robot` enters at **3** rows |
| `command_survey.MECHANISM_NAMES` | 35 | **36** |
| `mechanism_reach` calibration | 35 × 6 | **36 × 6**, `NARROW` 6 → 7, `NARROW_REACH` 2 → **3** |
| `port_barrier` | 191 / 224 / 64 | **192 / 225 / 65** |

## 1. The finding: two statements in the wrong order decide which row can be asserted

`docs/wayfinder/sampled-cells.tsv:18` discharged `Capture Screen`'s coin-flip tier with a
standing instruction for whoever transcribed the class:

> assert the `Robot.createScreenCapture` call and the bounds it is given, not `img.px`: the row
> digests whatever was on the screen.

That instruction is satisfiable on **one** of the three rows. `captureScreen` constructs the
Robot **first** and reads its rectangle **second**:

    ScreenGrabber.java:48    Robot robot = new Robot();
    :49                      Rectangle r = GUI.getScreenBounds(IJ.getInstance());
    :50                      Image img = robot.createScreenCapture(r);

`captureImage` has them the other way round — the rectangle at `:67-72`, the Robot at `:78`. So
on the two rows that reach `captureScreen` the bounds *do not exist* at the moment the refusal
happens, and there is nothing above the raise to hold a transcription to.
`screen_grabber.capture_image_bounds` is the seam that publishes the one argument that does
exist, and `screen_grabber` deliberately has no `capture_screen_bounds`: a function that
computed `GUI.getScreenBounds` before the refusal would be asserting an order ij1 does not have.

Asserted in `tests/test_screen_grabber_rows.py` §4, in both directions.

## 2. The narrowest door in the tree, and it is a mechanism rather than a ruling

    grep -rnE "new Robot|java[.]awt[.]Robot" build/ij1src/ImageJ-1.54p/ij --include=*.java

answers `ij/plugin/ScreenGrabber.java:48` and `:78` over 352 files and nothing else — the same
352 `tools/outside_jvm.SCANNED_FILES` counts, re-grepped in §5 of the test file rather than read
off `cause-bounds.tsv`. One class holds the whole population and all three of its rows reach it,
so `java.awt.Robot` is a mechanism whose entire reach was known before the walk ran.

`tools/cause_bounds.py` had already committed that population from the other side.
`docs/wayfinder/cause-bounds.tsv:3` records the cause `the desktop` as *"the pinned tree: the
classes reaching java.awt.Robot.createScreenCapture"* — 3 candidates, `keeps 3`, `drops 0`,
*"There is no non-capturing arm, and the predicate drops nothing"*.

**It is a mechanism and not a ruling, for `java.awt.print.PrinterJob`'s reason exactly.** The
rows are buildable — Qt reads the screen, and `tools/capture.py` does it three ways — and what
is absent is a screen read inside `src/pyfiji`, where there is none of any kind.
`src/pyfiji/painter.py:38` is the standing statement of that from the other direction: the
geometry seam exists so a window is asserted *"with no window and no screenshot"*. ADR 0001:52
rules screenshot diffing out as the **fidelity test** and rules nothing about a row whose
product is a screenshot, which is `docs/wayfinder/the-scope-floor.md` §5's distinction applied
to a second subsystem.

**And the two absences in `captureScreen` are two different rectangles of one monitor.** The
cells record a 2560×**1440** capture; `GUI.getMaxWindowBounds` on that desktop is
2560×**1392**, the 48 px difference being the taskbar — and 2560×1392 is the rectangle
`ij1/gui.py` already holds. So `GUI.getScreenBounds`, whose whole family that module's
`NOT TRANSCRIBED` list declares out of scope, is wrong by exactly one taskbar rather than
missing. The family has six call sites in the pinned tree (`IJ.java:2449`, `ImageInfo.java:378`,
`JavaProperties.java:118` and `:119`, `Prefs.java:657`, and `:49` here) and this is the only one
that hands the result to a Robot.

## 3. Everything in these six cells but `img.px` is arithmetic PyFiji already does

Derived in `tests/test_screen_grabber_rows.py` §3 rather than copied, which is the difference
between a transcription and a table:

| row | term | derived by | answer |
| --- | --- | --- | --- |
| `Capture Image` | `img.title=s-1.tif` | `window_manager.get_unique_name("s.tif")`, the one-argument form | `s-1.tif` |
| `Capture Image` | `img.win=…,154,124` | `image_window.frame_size(64,64,1.0)` **and** `frame_size(96,64,1.0)` | `(154,124)` both |
| `Capture Screen`, `Capture Delayed...` | `img.mag=0.75` | `image_window.initial_mag(2560,1440,2560,1392)` | `0.75` |
| `Capture Screen`, `Capture Delayed...` | `img.win=…,1946,1140` | `image_window.frame_size(2560,1440,0.75)` | `(1946,1140)` |

The second row of that table is the one worth reading twice. `Capture Image`'s two cells carry
the *same* window size on two images that are not the same size, and the reason is
`ImageWindow.MIN_WIDTH`: 64 and 96 are both under 128, so `small_image_margins` pads each out to
the same frame. The capture itself is **not** the same on the two specimens — `img.w` and
`img.h` are *absent from the observable* on both arms, which is the harness saying they did not
move, which is the harness saying the captured image is exactly the size of the image it came
from.

So the mechanism buys the picture and nothing else about the window it arrives in. Six readings
of a screen give six different digests and agree on every other term
(`img.bd=24`, `img.lut=direct`, `img.n=1`, `img.dims=1,1,1`, `img.dmin=0`, `img.dmax=255`, the
empty label digest, and `none` for roi, overlay, threshold and file info) — which is
`sampled-cells.tsv`'s *"the tier is a coin"* re-derived over all three rows instead of one.

## 4. The reproducibility split is the rectangle, not the door

`docs/wayfinder/cell-reproducibility.tsv:395-397`:

    Capture Screen       reproduces=no    the desktop
    Capture Delayed...   reproduces=no    the desktop
    Capture Image        reproduces=yes   -

All three construct a Robot, so a census keyed on the **mechanism** grades all three the same —
and `cause_bounds` records that overshoot rather than hiding it: `caught 2`,
`missed_labels=Capture Image`. What separates them is what the rectangle covers: a whole monitor
whose contents no specimen sets, or the canvas of the image the specimen opened. A door is not a
tier, and this class is the cleanest instance of that the reference has.

## 5. A static ij1 declares and never writes

`:12` is `private static int delay = 10;`. `:32` is `int delay = (int)gd.getNextNumber();` — a
**local**, shadowing the field for the rest of `captureDelayed`. So the field is read once (at
`:28`, as the dialog's default) and assigned nowhere but its own initialiser: ij1's delayed
capture does not remember the delay you typed, and the next click offers 10 again.

`docs/wayfinder/static-writers.tsv` has no row for it, and could not have: that table's
population is statics a row *writes*, and this is the opposite case. The module transcribes the
field as a field and the local as a local, and `tests/test_screen_grabber_rows.py` §2 asserts
the static is unmoved after a full countdown — a tidier transcription would have given PyFiji a
row that remembers where ij1's forgets.

## 6. The click refuses at once and the class does not

A `MENU_GAPS` label registers `executer.NeedsMechanism`, so a click is answered **before**
`ScreenGrabber` is constructed. What the class does when something drives it directly —
`IJ.runPlugIn`, or the day the mechanism lands — is priced by the reference:

* `delay` spends **ten seconds**: a dialog (`:27-29`), ten one-second waits with a status line
  each (`:36-37`), and a beep at `i==8` (`:38`). `command-effects.tsv:396` records `ms_a=10216`
  and `ms_b=10231` against `ms_a=122` for the same capture undelayed. The beep's guard at the
  default is the **ninth** of ten iterations, so it sounds one second before the capture; the
  status line counts from `i+1` and reads `Delayed capture: 9/10` on the pass that beeps.
* `image` raises the active window (`:65`) and waits 750 ms in two goes (`:66`, `:76`);
  `ms_a=803` and `ms_b=808` are those two waits and 53 ms of the rest.
  `docs/wayfinder/the-sixth-door.tsv:37` files that raise as *"the raise is incidental"*, a
  verdict about this row that is only true of a row that actually raises — so a refusal placed
  above `:65` would have quietly falsified another committed asset.
* `""` does nothing at all: `:48` is the first statement inside the try, so `captureScreen` is a
  whole-body refusal and `ms_a=122` is the reference agreeing.

Both sentences are asserted — the class does the work, the registry does not — so the ten
seconds cannot be read as what a user pays today.

## 7. The dialog, and which measurer refuses it

`capture_delayed` reaches `show_dialog` at `:29`, nineteen statements above its refusal, so the
dialog is not below the raise and has to work. Measured under `tests/test_printer.py`'s three
measurers, on the **click** arm:

| measurer | verdict |
| --- | --- |
| ij1's own advances, `Dialog 12` | lays out |
| 7 px per character | lays out |
| 0 px for every string | **refuses** — a Panel spanning 2 columns needs 43 px where they give 38 |

Which is `ij1/printer.py`'s finding inverted. There the two real measurers refused and the zero
one rescued the dialog; here the zero one is the only one that refuses, because this dialog's two
columns are *made of* strings — a sixteen-character label and a numeric field — so zeroing every
string leaves the button panel measured against the insets alone. **The verdict depends on the
measurer here too, and it depends on it in the other direction.**

And on the arm the reference actually drove it depends on nothing, because
`GenericDialog.show_dialog` returns on the macro fork **before** `layout()` runs. The test drives
the row with the zero measurer installed and watches the countdown run anyway, which is the sharp
form of the claim: the one measurer that refuses this dialog is in place, and the row still
reaches `:48`. That is why `screen_grabber.NOT_TRANSCRIBED["delay"]` does not spell
`column-growth pass` — a sentence matching two patterns would make the row's queue position
depend on the order of a tuple, which is `printer.NOT_TRANSCRIBED`'s rule.

## 8. `NARROW_REACH` moved, and it is a row count standing in for an arm count

`mechanism_reach.NARROW` is pinned in both directions against a derived set, so a mechanism the
graph pins to few rows has to be declared on the commit that creates it. `java.awt.Robot` fired
that pin and then failed the derivation, because `NARROW_REACH` was 2 and this mechanism reaches
**3** rows.

It reaches **2 arms**. `run` sends `""` and `delay` to `captureScreen` and `image` to
`captureImage` (`:16-21`), so ij1 hangs three labels off two methods — and `NARROW_REACH`'s own
docstring says *"the unit is the arm, not the row"* while the derivation counts rows. #305 raised
the constant from 1 to 2 for exactly this reason at `Hotkeys.java:18`, one branch with two labels;
#308 met the two-arm case with `PrinterJob` and wrote *"one instance is not a reason to raise the
constant again"*. This is the second, the reading is again `partial == guarded` — the completions
buy nothing — and the raise to 3 swept in nothing else, which the two-way pin is what says.

`mechanism_reach --write` moved the asset by exactly `6 0` on `git diff --numstat`: one mechanism
× six readings, and not one existing row changed. That is the evidence the threshold change was
inert everywhere but where it was aimed.

## 9. Six smaller readings, all asserted

* **Four arguments, three arms, three rows.** `:16` is `arg.equals("image") ||
  arg.equals("flatten")`, and `flatten` is on no menu row in the inventory — reachable from
  `IJ.run`'s door and from nowhere on the menu. A transcription keyed on the fork rather than on
  the command table would have invented a row, which is the one direction ADR 0018 §5 cares
  about.
* **`<popup> ▸ Capture Screen `** — with the macro file's own trailing space — is a **different
  label** with no command-table entry (`docs/wayfinder/command-inventory.md:402-406`), answered
  by `macro_installer` through the interpreter gap. `screen_grabber.LABELS` does not claim it.
* **ij1's two `catch(Exception e) {}` blocks make both failure paths silent.** `:52` and `:80`
  swallow everything, `run`'s `if (imp2!=null)` at `:22` then does nothing, and a JVM that
  refuses a Robot produces no dialog, no log and no status line. PyFiji's refusal is ADR 0018
  §3's deliberate divergence, and it is why `_refuse` is called **outside** the transcribed try:
  a `NotTranscribed` caught at `:52` would reproduce the silence exactly.
* **The one path through the class that neither captures nor raises** is `captureImage` with no
  image open. `IJ.get_image()` is PyFiji's declared divergence — ij1 ends the JVM, PyFiji returns
  `None` after the same dialog — so the arm takes `:59-61` and answers `There are no images
  open`.
* **`ImageCanvas.hideZoomIndicator` (`:75`, `:81`) is a named absence and not a second
  mechanism.** Its body is a repaint and a 500 ms spin on the paint queue
  (`ImageCanvas.java:1776-1787`), which `ij1/image_canvas.py` rules out in as many words
  (*"nothing here paints"*). The arm PyFiji takes instead is ij1's own early return at
  `:1778-1779`: both cells are `mag=1` on an unzoomed canvas, so the call is a no-op in ij1 too.
  It is also three statements above `:78`, so paying it would turn no row green — which is why
  the queue position is the Robot's.
* **`capture_screen` takes one parameter ij1's `captureScreen()` does not**, and it is the
  module's only divergence. Two rows stop at `:48` and are owed different sentences — one cost
  ten seconds and one cost nothing — while `captureDelayed` reaches it by a plain call at `:40`.
  `_refuse`'s contract is that the class door and the row door say the same thing, so the
  argument selects which of the two sentences the shared statement raises and does nothing else;
  it defaults to the undelayed row's, so ij1's own public spelling is unchanged. Declared rather
  than hidden, because a transcription that adds a parameter has diverged whatever its reason.
* **One raise answers three rows.** `port_barrier`'s `REFUSING_DEFS` moves by **one** for a
  ticket that discharges three, where #356 moved it by four for two rows and #319 by four for
  two. The block now has an entry on each side of the row count, which bounds #356's reading —
  *neither count is a count of refused rows* — from both directions rather than one.

## Work left

* **`java.awt.Robot` itself**, which is three rows and a mechanism ticket. What it needs is a
  screen read in `src/pyfiji` and `GUI.getScreenBounds(Component)` beside it — the full screen
  rather than the work area, which is the 48 px §2 measures. Everything else the three rows want
  is built.
* **`ImageCanvas.hideZoomIndicator`** arrives with that mechanism and not before: its only caller
  in the pinned tree is `:75`, three statements above the refusal, so transcribing it first would
  be a method no door reaches.
* **`awt_image.AwtImage` has no constructor for a raw screen raster.** It is decoder output
  (ADR 0015), so the mechanism ticket owes the conversion as well as the read;
  `image_plus.ImagePlus.from_awt_image` is the other half and is already built.
* **`src/pyfiji/ij1/__init__.py`'s prose census** is the standing item #351 ruled on. Derived
  with the one-liner `docs/wayfinder/import-rows.md:289` records, `screen_grabber` is among the
  modules it does not name; only the number moves, and it is in this ticket's
  `.claude/ralph/state/progress.md` entry.
