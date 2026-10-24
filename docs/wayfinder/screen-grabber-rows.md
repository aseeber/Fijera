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

---

# The three rows run — [#599](https://github.com/aseeber/PyFiji/issues/599)

Everything in §*Work left* above is paid, on one commit, and the mechanism retires in full.
`java.awt.Robot` is the eleventh `command_survey.MECHANISM_NAMES` entry retired for being built
and the **only one this project ever had whose absence was a capability of this desktop rather
than a line somebody could add** — which is what made it the last of its kind and, as it turned
out, the wrong way to think about it.

**No Fiji was launched, no screen was captured, and no test in this tree reads one.**
`docs/agents/measuring.md`'s `desktop` lock was never taken. Every figure below comes off
`docs/wayfinder/command-effects.tsv`, the pinned tree, and PyFiji's own arithmetic.

| | #380 left it | #599 leaves it |
| --- | --- | --- |
| rows of this class that **run** | 0 of 3 | **3 of 3** |
| mechanism queue, labels | 35 | **32** |
| `command_survey.MECHANISM_NAMES` | 20 | **19** |
| `mechanism_reach` calibration | 20 x 6 | **19 x 6**, `0 6` on `--numstat`, `NARROW_REACH` left at **3** |
| seams in `ui/` | 7 | **8** — `ui/screen_grabber`, the second that opens no window |
| `ij1/gui.py`'s `getScreenBounds` family | 0 of 6 overloads | **1 of 6** — `(Component)`, the one `:49` calls |
| PyFiji-only parameters in this module | 1 | **0** |

## 10. The finding: the statement order was right about the refusal and wrong about the work

§1 above read the asymmetry between the two arms off the order of two statements —
`captureScreen` constructs the Robot at `:48` *before* it reads its rectangle at `:49`, and
`captureImage` reads its rectangle at `:67-72` *before* it constructs one at `:78` — and
concluded that `sampled-cells.tsv:18`'s discharge was satisfiable on `Capture Image` and on
neither of the other two.

**It is satisfiable on all three, and what was missing on the screen arm was never the order.**
It was the *rectangle*. `captureImage`'s bounds are arithmetic this package already did;
`captureScreen`'s are a screen measurement, `GUI.getScreenBounds(Component)`, and nothing in
`ij1/` could take one. So the two arms of one class needed a seam each:

    captureImage     screen_grabber.capture_image_bounds    arithmetic, built since #380
    captureScreen    gui.screen_bounds                      a measurement, built here

The statement order is why the two arms *looked* different from in front of the refusal — on one
of them there was something above the raise to read — and the seam count is what they actually
cost. A refusal flattens the thing behind it into "absent", and the shape of the absence is only
legible once somebody pays it.

§2's last paragraph is the half that was right and was not read as a bill: *"the two absences in
`captureScreen` are two different rectangles of one monitor"*. That sentence named the second
seam and filed it under a note about the taskbar.

## 11. `getScreenBounds` and `getMaxWindowBounds` are one ij1 method and two seams here

`GUI.getScreenBounds(Component)` is `getScreenBounds(component, false)` (`GUI.java:94-96`) and
`getMaxWindowBounds(Component)` is the same body with the flag **true** (`:106-108`), with
`shrinkByInsets` returning its argument unchanged when the insets are null (`:116`). One method,
one boolean, two names.

PyFiji has two seams, and the reason is the caller's toolkit rather than a preference: Qt spells
them as `QScreen.geometry()` and `QScreen.availableGeometry()` — two calls, not one call with a
flag — so the flag has nowhere to live on this side. `ui/main_window._screen_bounds` and
`._max_window_bounds` are the two far ends and differ by exactly that one method call.

On ADR 0001's desktop they answer `0,0 2560x1440` and `0,0 2560x1392`. **The 48 px between them
is the Windows taskbar and it is inside the picture**: `command-effects.tsv:395` records the
screenshot as `img.w=2560 img.h=1440`, so a row built on the work area PyFiji has held since
#326 would have cropped the taskbar off and been wrong by exactly one bar.

`ij1/gui.py`'s `NOT TRANSCRIBED` list loses the `getScreenBounds` family as a line and keeps
four of its six overloads as an absence: the two that take a `Point` and the two that shrink by
insets. `ij1/image_info.py`'s entry for `ImageInfo.java:378` carries what that costs the one
other caller in this tree — it passes the **image** window where `:49` passes the main one, and
the seam takes no component.

## 12. The divergence that existed only because the row refused

§9's last-but-one bullet declared `capture_screen(arg="")` as this module's only divergence: one
PyFiji-only parameter, so that the two rows stopping at `:48` could be owed two different refusal
sentences — one of them had spent ten seconds getting there and one had spent nothing.

**With the mechanism paid there are no sentences, and the parameter goes with them.** The
signature is ij1's again, asserted off `inspect.signature` on this side and off
`public ImagePlus captureScreen() {` on ij1's, so re-adding a parameter later means saying why
in writing.

It is the first divergence in this tree whose whole cause was a refusal, and it is worth saying
out loud as an argument about cost: a `NotTranscribed` is not free even when it is honest. This
one bought a parameter in a public signature, carried it for 219 tickets, and outlived nothing.

## 13. `hideZoomIndicator` stops being a named absence, and ij1's own early return is why

§9's `ImageCanvas.hideZoomIndicator` bullet said paying it *"would turn no row green"*. That was
true, and the converse is what this ticket found: **turning the row green made paying it
compulsory.** `:75` hides the zoom indicator and `:81` restores it, and a row that runs and takes
only the first half strands a canvas hiding its indicator for ever.

`image_canvas.ImageCanvas.hide_zoom_indicator` is the transcription, and what makes it possible
in a module whose docstring says *"nothing here paints"* is ij1's own guard:

    ImageCanvas.java:1778    if (!(srcRect.width<imageWidth||srcRect.height<imageHeight))
    :1779                        return hidden;

The indicator is only drawn on a zoomed-in canvas, so an unzoomed one returns the flag without
touching anything. Both committed cells of `Capture Image` are `mag=1` on a canvas showing the
whole image, so on the measured arm `:75` and `:81` are a pair of no-ops in ij1 too. The
repaint-and-spin arm — `setPaintPending`, `repaint()`, and up to 500 ms of polling the paint
queue — refuses by name inside the method, which is `clipboard.MENU_GAPS`' rule about declining
a mechanism where the absence is rather than in front of the row.

**And it costs a rename, which is #597's rule applied a fourth time.** `hideZoomIndicator` is a
field *and* a method on `ImageCanvas`; Python has one namespace for both, so an attribute
assignment of that name would shadow the method on the instance. The method keeps ij1's name and
the field becomes `_hide_zoom_indicator`, with the pair derived from the pinned source so a
version bump that renamed either side turns the test red rather than leaving the rename
unexplained.

## 14. DPI scaling is declined rather than guessed, and multiple monitors are one subtraction

`ij1/screen_grabber` hands the seam a rectangle in **screen coordinates** — AWT's virtual desktop
space, which is where `Robot.createScreenCapture` takes its argument and where both of ij1's
callers compute one. Qt's `QScreen.grabWindow(0, x, y, w, h)` does not take that space: with a
null window id the Windows backend grabs the desktop and adds the `QScreen`'s own origin to
`(x, y)`. So the translation is one subtraction, and the screen is chosen by
`QGuiApplication.screenAt` on the rectangle's origin — the nearest thing Qt has to AWT's *"the
`GraphicsConfiguration` that contains this point"*. `ij1/gui.py` records that the second monitor
on this desktop sits at `x=2560`, which is the offset the test drives the subtraction with.

A rectangle spanning two monitors is the case neither toolkit makes easy, and **neither of ij1's
two callers can produce one**: `getScreenBounds` returns one configuration's bounds and a canvas
rectangle is inside one window.

DPI is the one fork this ticket refuses. `Robot.createScreenCapture` is specified in **user
space** — the returned image is exactly the requested rectangle's size whatever the scale factor
is — and `grabWindow` returns a `QPixmap` carrying a `devicePixelRatio`, so on a 150% display a
2560x1440 request comes back as a 3840x2160 raster. Which of the two a Fiji on a scaled display
actually produces is unmeasured here, so `ui/screen_grabber._do_capture` refuses by name on a
size mismatch rather than resampling inside a row that is graded on its bounds. ADR 0001's target
reports a ratio of 1, and `img.w=2560 img.h=1440` is the reference agreeing.

**What would overturn it**: driving `Plugins > Utilities > Capture Screen` in the real Fiji on a
display set to anything but 100% and reading `img.w` off the result. That is `desktop`-lock work
and this ticket did not take the lock.

## 15. The pixels are still not asserted, and the row running does not change that

`sampled-cells.tsv:18` ruled the tier of these cells *a coin* and
`cell-reproducibility.tsv:395-397` records two of the three as `reproduces=no` under the class of
difference `the desktop`. **Both still stand after the landing**, and the test file asserts them
after it: a port that can now take the picture has not made the picture predictable. What is
asserted is the call, the bounds it is given, and the terms of the image the capture becomes —
`img.bd=24` and `img.lut=direct` driven off the `ImagePlus` the row actually builds, which is
`awt_image.from_screen_capture`'s `TYPE_INT_RGB` arriving at `ImagePlus.from_awt_image`'s
`:657-661`.

`cause_bounds`' overshoot is unchanged too: `keeps 3`, `missed_labels=Capture Image`. A predicate
over the class still keeps a row the reference reproduces, because what separates them is the
rectangle and not the door.

## 16. No test reads the screen, and that is a mechanism rather than a sentence

`tests/test_screen_grabber_rows.py` installs a `_Recorder` as `ij1/screen_grabber.robot` — it
writes down the rectangle it was handed and answers a blank raster of that size — so what the
suite asserts is the argument at the boundary and the pixels are known zeros rather than unknown
desktop. `ui/screen_grabber` is reached by three tests and only to build `QImage`s and a stand-in
screen by hand.

Two things hold that rule up, and only the second is a mechanism:

* a sweep over `tests/*.py` asserting that nothing installs the real reader, with its search term
  spelled in halves so the file is not its own first hit (`tools/redaction_sweep`'s rule, and the
  way #241 and #235 were each caught by their own corpus);
* **`conftest._no_leaked_screen_door`**, autouse, which sets `screen_grabber.robot` and
  `gui.screen_bounds_listener` back to `None` after every test. Any module that builds a
  `MainWindow` leaves both installed for the rest of the session, and the next test to drive
  `Capture Screen` would photograph whoever ran the suite. `docs/agents/measuring.md` says a
  hazard you have written down is not a hazard you have prevented; this is the one seam in the
  tree where the leak is a privacy failure rather than a hang.

## 17. `NARROW_REACH` is left at 3, deliberately

`java.awt.Robot` is the member `NARROW_REACH` was raised for: #380 moved it from 2 to 3 because
this mechanism reached three rows where every other member reached one or two. With the member
gone, lowering it back would pass — no survivor reaches three, and `mechanism_reach.NARROW` is
pinned against the derived set in both directions, so the suite stays green either way.

It is left at 3 and the test says so. What lowering would cost is the reading the constant exists
to make: `of_rows - guarded` is a row count standing in for an arm count, ij1 decides how many
labels hang off an arm, and the argument for admitting a three-row mechanism is already written
in `NARROW_REACH`'s own docstring. A bound that tracks the largest surviving member measures the
members rather than the property.

## 18. The retiring entry's last six readings, and why five of them agreed

`mechanism-reach.tsv` moved `0 6` on `git diff --numstat` — six rows out, not one surviving row
rewritten — which is the **sixth consecutive** landing to read that, and the first from an entry
with three labels rather than one or two. The shape survives the group size, which none of the
five before it could show.

    name 3/419   class 422/0   method 3/419   guarded 3/419   partial 3/419   sealed 3/419

Five of six agreed on 3 against three labels. #598's retirement had the same five-of-six shape
one number lower and for a different reason: there the boundary was correct, and here
`ij.plugin.ScreenGrabber` is a **leaf**, so every reading that asks *which rows reach these two
methods* answers *this class's own three* and there is nothing downstream to disagree about.
`class` at 422 is the control that says so — a class reading is a reading of the
strongly-connected component, and every site in that table is inside it.

And `name` agreeing is the detail worth keeping, because it is the opposite of #598's. There the
word was commoner than the call (nine files naming `HistogramWindow`, two constructing one). Here
`java.awt.Robot` is spelled **nowhere** in the pinned tree — `ScreenGrabber.java:5` is
`import java.awt.*` — so `name` was matching `Robot` in the two `new Robot()` lines and nowhere
else. A name reading agreed with a call reading because the name was rarer than usual, not
because it was more accurate.

## 19. The two-method seed was right, and it is the mirror of #598's

`mechanism_reach.SITES` seeded this entry on **two** methods, `captureScreen` and `captureImage`,
and the comment at the time justified it against `PrinterJob`'s two overloads. What the payment
shows is the sharper reading: #598 retired `ij.gui.HistogramWindow` on a single `<init>` seed
that collapsed *seven* constructors and stayed correct across two tickets twenty-nine apart, and
this one deliberately did not collapse, because `run`'s three arms fork two ways
(`ScreenGrabber.java:16-21`) and a single seed would have left a row unreached by a walk asked
whether the mechanism was hit.

Both seeds answer the same question — *which node does every row that needs this pass through* —
and the answers went opposite ways on two classes one directory apart. **The seed is a reading of
the fork, not of the class.**

## Work left, after #599

* **The four `GUI.getScreenBounds` overloads this package does not hold** — the two taking a
  `Point` and the two shrinking by insets. `ij1/gui.py` keeps the list and
  `ij1/image_info.py`'s entry for `ImageInfo.java:378` is the one live caller that wants a
  different one.
* **`IJ.getScreenSize()`** (`IJ.java:2448-2451`), which `batch_processor.SCREEN_SIZE_ABSENT`
  names. Its stated reason — *"the reading would have to arrive through a listener as the work
  area's does"* — is now a description of a listener that exists, so what is left is the method
  on `IJ` and the fact that the no-argument overload answers for the **default** screen rather
  than the main window's. Below a refusal either way.
* **A scaled display**, §14. One drive of `Capture Screen` at anything but 100% settles it, and
  it needs the `desktop` lock.
