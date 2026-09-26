# The row refuses at the second statement of its dialog, and the first statement has already thrown the user's selection away

[#355](https://github.com/aseeber/PyFiji/issues/355), `Process ▸ FFT ▸ Make Circular
Selection...`, `ij.plugin.CircularRoiMaker`. The code is `src/pyfiji/ij1/circular_roi_maker.py`,
with corrections in `src/pyfiji/ij1/ij.py`, `src/pyfiji/ij1/generic_dialog.py` and
`tools/command_survey.py`; the evidence is `docs/wayfinder/circular-roi-maker-reference.tsv`
(1,261 cells over 155 cases, built by `tools/circular_roi_maker_reference.js` and diffed by
`tools/circular_roi_maker_survey.py --compare`) and `docs/wayfinder/command-effects.tsv:324`,
which a running Fiji recorded long before this ticket; the assertions are
`tests/test_circular_roi_maker.py`.

The row is a **`NeedsMechanism`** row on `GenericDialog.addSlider`, the third label on
`generic_dialog.GenericDialog.SLIDER_ABSENT` and the fifth on the mechanism. Everything on
both sides of the refused statement is transcribed and measured.

---

## 1. Two statements run before the refusal and the second of them is the whole row

`CircularRoiMaker.showDialog:34-40`:

```java
Roi roi = imp.getRoi();
drawRoi();
GenericDialog gd = new GenericDialog("Circular ROI");
gd.addSlider("Radius:", 0, imp.getWidth()/2, radius);
```

`:38` is the refusal. `:36` is an **unguarded** `drawRoi()`, and `drawRoi:61` is
`imp.setRoi(roi)` — so ij1 has replaced whatever selection was on the image *before* it asks
for the widget PyFiji has no peer for, and `:41-46`'s cancel arm exists precisely to put the
old one back.

The three rows already on this mechanism do not do that. `Image ▸ Transform ▸ Rotate... `
rewrites a macro options string and builds a dialog object; `Image ▸ Transform ▸ Translate...`
reads two statics; `Process ▸ Math ▸ Gamma...` and `Process ▸ Noise ▸ Remove Outliers...` wait
on the same mechanism through sentences of their own. Every one of them leaves the image
exactly as it found it.

**So this is the first `MENU_GAPS` row in the tree whose refusal is a *smaller* effect than
ij1's at the same point, rather than the same effect stopped earlier.** A `MENU_GAPS` entry is
answered by `Executer` before the class is built, so PyFiji's click is a no-op; ij1's click at
the same statement has already cost the user a selection. The asymmetry is in the user's
favour and it is still worth writing down, because the mechanism queue's standing promise is
that *a queued row turns green the day its mechanism lands* — and on the day this one turns
green, the row starts destroying selections. That is not a reason to build it differently. It
is a reason for the sentence to say what the row does.

### `ij.plugin.SpecifyROI` is the near miss and one word is the difference

`SpecifyROI.java:98-100` reads the selection and then draws **`if (roi==null)`** — *Specify*
only draws when there is nothing to lose. `CircularRoiMaker` is not guarded at all.
`tests/test_circular_roi_maker.py::test_draw_roi_is_unguarded_here_and_guarded_in_specify_roi`
asserts both `.java` fragments, so an ij1 upgrade that added the guard would fail here rather
than quietly make this section wrong.

### And neither class arms anything that could reverse it

No `Undo.setup`, no `Roi.setPreviousRoi`. *Cancel* is the only way back, and `:35` captures the
`Roi` **object** so `:45` restores it by identity rather than by value.
`docs/wayfinder/selection-rows.md` is where that claim was first made, about `SpecifyROI`; this
is the second class it is true of, and the pair is now the shape rather than the incident.
`ij.plugin.RoiScaler` makes both calls and is one submenu over.

---

## 2. The selection the refusal leaves is the selection a running Fiji left

`docs/wayfinder/command-effects.tsv:324`, both ADR 0014 specimens:

| specimen | `obs` | `after` |
| --- | --- | --- |
| a — 64×64×17 8-bit | `img.roi=0:32,32,16,16>1:16,16,32,32:71889522` | `1:16,16,32,32:71889522` |
| b — 96×64×16 16-bit | `img.roi=0:32,32,16,16>1:24,8,48,48:b164b938` | `1:24,8,48,48:b164b938` |

The arrow is the proof of §1: a rectangle went in and an oval came out, on both.

**PyFiji reproduces both `after` terms at the moment it refuses**, mask digest included.
`run` computes `radius = width/4` on the macro arm, `drawRoi` builds
`new OvalRoi(xcenter-radius, ycenter-radius, radius*2, radius*2)`, and then `add_slider`
raises. ij1 goes one statement further, into the dialog, and under macro options
`GenericDialog.showDialog:1509-1512` disposes rather than showing; `dispose:1948` calls
`finalizeRecording:1573`, which calls the listener once with a null event; and
`dialogItemChanged:50` reads `getNextNumber`, which with no `radius` key in the options string
returns the slider's own printed text — the radius `run` already computed. So the second
`drawRoi` draws the same circle and the two states are the same state.

That is the strongest join this landing has, because the two readings share nothing: one is a
Java plugin driven by a real Fiji through a real menu on somebody's desktop, the other is
Python arithmetic stopped three statements earlier by a refusal.

---

## 3. Three integer divisions, two clamps, and only one of the clamps can fire

`run:20-27`, with `xcenter`, `ycenter` and `radius` all declared `double` at `:10`:

```java
xcenter = width/2;
ycenter = height/2;
boolean macro = Macro.getOptions()!=null;
radius = !macro&&saveRadius!=0.0?saveRadius:width/4;
if (radius>width/2) radius = width/2;
if (radius>height/2) radius = height/2;
```

Seven `int/int` divisions over four distinct expressions — `width/2` at `:20`, `:24` and
`:25`, `height/2` at `:21`, `:26` and `:27`, `width/4` at `:23` — every one of them widened
into a `double`. `specify_roi`'s
`TWO DIVISIONS ON ADJACENT LINES AND ONLY ONE OF THEM IS INTEGER` is the same trap one submenu
over, with three more instances.

**It is invisible on the images this row exists for and it is not gated on one.** A power
spectrum is `2^n` on a side, so every division above is exact; `run:16` is `IJ.getImage()` and
takes whatever image is in front. The `odd` specimen — 101×51 — is what the difference looks
like:

| | ij1 | float arithmetic |
| --- | --- | --- |
| `xcenter` | 50.0 | 50.5 |
| `ycenter` | 25.0 | 25.5 |
| `radius` | 25.0 | 25.25 |
| box | `25,0,50,50` | — |

The circle touches the top edge and stops a pixel short of the bottom. The row calls it centred
and it is not.

**The `height/2` clamp fires and the `width/2` clamp cannot.** `width/4 > width/2` is false for
every non-negative width, so `:24-25` is unreachable on any click whose radius came from the
ternary's second arm — which is every click of a fresh session and every scripted one. It is
reachable only through `saveRadius`, which is the arm §6 says the reference could not drive.
The `flat` specimen (64×20) is the other clamp: `width/4` asks for 16 and `height/2` gives 10,
box `22,0,20,20`. `tests/…::test_the_height_clamp_fires_and_the_width_clamp_cannot` asserts the
first over four thousand widths.

### A two-pixel image asks for a zero radius and gets a one-pixel oval

`width/4` is **0** on any image three pixels wide or narrower, so `radius*2.0` is `0.0`, and
`Roi(double,double,double,double)` truncates the origin, ceilings the size and floors both at 1
(`Roi.java:147-148, 183-188`). The box is `1,1,1,1` and the float bounds are `1.0,1.0,0.0,0.0`
— the one specimen in the set where the two disagree.

---

## 4. The reading `macro-fork.tsv` asked for, and it is about the *second* click

`docs/wayfinder/macro-fork.tsv:324` records this row as
`structural:get-options@CircularRoiMaker.run:22`, both arms `get-options=unread`, verdict
**needs a reading**. Here it is.

`saveRadius` is the class's one `private static double` (`:9`). `:23` reads it only when
`Macro.getOptions()` is null and `:30` writes it only then. So:

* **a scripted click can neither see nor move the radius a hand-driven one left behind**, which
  is `roi_scaler`'s intent spelled with a different predicate and the opposite of `rotator`'s
  statics, which a macro run does leave behind;
* **the two arms of `:23` agree on the first click of a session and on no later one**, because
  `saveRadius` starts at `0.0` and `saveRadius!=0.0` is the ternary's other conjunct.

That second point is why the cell reads `unread` on both arms rather than *different*: a
harness that drives each row **once**, from a fresh JVM, cannot separate them, and
`command_effects.js` drives each row once. The fork is real, it is reachable, and the
instrument that recorded it is structurally blind to it. Measured here by presetting
`saveRadius` to `7.5` and driving: `radius` comes back `16.0` and the static comes back `7.5`,
on every one of the twelve specimens.

**`:30` is below `showDialog()` and outside every guard it has.** So a user who drags the
slider and then presses *Cancel* gets the old selection back and the new radius kept: the
dialog's cancel arm restores the image and not the memory.

And `dialogItemChanged:50-52` assigns before it vetoes, so a field the user has made
unparseable leaves `radius` holding `NaN` — which `:30` then writes into the static, where
`saveRadius!=0.0` is true of it forever after. The next click of that session reads `NaN` as
its radius. Reproduced rather than smoothed over; it is why `:51`'s early return is transcribed
as a statement of its own.

---

## 5. `showRadius` has four arms and two of them disagree about what "calibrated" means

`:65-81` builds one status string:

| arm | condition | example |
| --- | --- | --- |
| `plain` | no `FHT` property | ` radius = 4.00 mm` |
| `infinity` | `FHT` and `radius<1.0` | ` radius = Infinity/c` |
| `scaled/c` | `FHT` and `cal.scaled()` | ` radius = 1.00 mm/c` |
| `p/c` | `FHT` and not scaled | ` radius = 4.00 p/c` |

**The `FHT` arms became reachable when [#352](https://github.com/aseeber/PyFiji/issues/352)
built the transform.** `FFT.doForwardTransform:290` is the only writer of that property in all
of ij1 (`fft-invariant-rows.md` §6), `Process ▸ FFT ▸ FFT` is built, and this row is the one
the submenu puts underneath it. *Transform, then select* is the workflow these three arms exist
for and none of them is dead code in this port.

**`:77`'s `digits` tests `cal.pixelWidth==1.0` where `:72` one arm up tests `cal.scaled()`, and
they disagree.** An image calibrated by unit name alone — `setUnit("mm")` with both pixel sizes
left at 1.0 — is `scaled()` true, because `Calibration.scaled()` tests the spatial unit as well
as the three sizes, and this expression still writes zero decimals. Measured, on the `unit` and
`fhtunit` specimens: ` radius = 16 mm` through one arm and ` radius = 4.00 mm/c` through the
other, same image.

**`units` is computed at `:66`, before the fork, and two of the four arms never name it.** So a
calibrated power spectrum with a sub-pixel radius reports no unit at all.

### `radius<1.0` is a threshold, not a zero-guard, and the distinction is load-bearing here

It is the only thing standing between `:73`/`:75` and a division by zero, and `radius` is
`0.0` on any image three pixels wide or narrower. But it also swallows every radius in
`(0, 1)`, for which `width/radius` is finite: at `0.5` on a 64-wide spectrum the true answer is
128 pixels per cycle and ij1 prints `Infinity`.

**Java does not throw on a `double` division by zero and Python does**, so the guard that is a
rounding in ij1 is a `ZeroDivisionError` away from being a crash here. The reference invokes
`showRadius` reflectively at a radius of zero on all twelve specimens for exactly that reason;
the test asserts the `ZeroDivisionError` beside the string, so a transcription that reordered
the arms would fail rather than diverge.

---

## 6. What the reference could not drive, and what stands in for it

Two things, and both are boundaries rather than omissions.

**The `!macro` arm of `:23`.** Reaching it means `Macro.getOptions()` is null, and a
`GenericDialog` with no options *shows* — a modal window, which is the `desktop` lock this
loop refuses. So every drive in the `run` and `divisions` groups takes `macro == true`, and
`save.after` is a **column** rather than a sentence: it is `0.0` on half the group and `7.5` on
the other half, exactly what the case set, on all twenty-four drives. The arithmetic on the
unreachable arm is the two clamps at `:24-27`, and those are measured through the arm that is
reachable; the branch is not. What that costs precisely: `:24-25` is the clamp nothing here can
fire, and §3 says why it needs that arm to be reachable at all.

**The status string as `IJ.showStatus` receives it.** `IJ.java:462-464` hands `s` to the
`ij.ImageJ` instance and keeps no copy, and there is no instance without a main window. So the
reference measures every *term* — `cal.getUnits()`, `cal.scaled()`, `cal.pixelWidth`,
`imp.getProperty("FHT")!=null` and each of the three `IJ.d2s` calls with the arguments the Java
builds — and concatenates them itself. The concatenation is then graded from the other side:
`tests/…::test_the_status_string_is_built_from_the_literals_ij1_spells` reads `showRadius`'s
**source text** out of `build/ij1src/` and asserts the five literals, and asserts the same
literals in the Python. Between the two, every character of the string is answerable to ij1 —
the numbers by measurement and the literals by the source.

PyFiji's side has the whole string, because `IJ.show_status` appends to a list where ij1's
hands it to a window. That asymmetry is the reason a `status` cell exists at all.

**A `jjs` run that shows the dialog is not owed and never will be.** It needs the screen, and
`docs/agents/measuring.md` is the standing rule. What *would* settle the `!macro` arm without
it is a peer metric for `java.awt.Scrollbar` — which is the mechanism this row is queued on, so
the day the row turns green is the day the arm becomes measurable. The two are the same
ticket's worth of work and that is a tidy coincidence rather than a plan.

---

## 7. Two refusals this ticket discharged, and neither of them was a mechanism

Both were sentences that named an absence, and both had been false for some time. The pattern
is [#319](https://github.com/aseeber/PyFiji/issues/319)'s and `fft-invariant-rows.md` §6's: **a
refusal that names a reason goes stale silently, because nothing checks the reason a raise
gives.**

**`command_survey.roi_string` said an oval mask had no measured cell to check it against.**
Its words were *"`OVAL` has `ij1/oval_mask.py` and no measured cell to check it against"*, and
`command-effects.tsv:324` — this row — is that cell, on two specimens, and had been in the
repository the whole time. `oval_mask.get_mask(32,32)` and `(48,48)` digest to `71889522` and
`b164b938` exactly. The arm is transcribed now and the line and point types still raise, for a
reason that is about ij1 rather than about evidence: they have no mask in ij1 at all. Twelve
rows above it, the polygon arm's own paragraph records the *same* mistake being corrected by
#314.

**`IJ.d2s` transcribed half of one statement.** `IJ.java:1001-1002` is a single `if` over
`Double.isNaN` **and** `Double.isInfinite`, returning `""+n`. This port returned `"NaN"` and
let an infinity fall through to Python's `f"{n:.2f}"`, which spells it `inf`. Nothing in the
tree had ever handed it one; what did was this reference's `status` group, which measures
`width/radius` at a radius of zero because that term sits beside the arm `:70` discards. **A
term a reference measures beside the arm it belongs to is how a half-transcribed statement gets
found.** `:1003-1004`'s `Float.MAX_VALUE` sentinel came with it.

**And `GenericDialog.slider_parameters`' four-argument arm got its first caller and its first
measurement.** It has carried `addSlider(String,double,double,double)`'s rule since
[#307](https://github.com/aseeber/PyFiji/issues/307) with the note *"no caller in this tree
takes it"*; `showDialog:38` is the caller. What the `slider` group settles is which of `:874`'s
three disjuncts that caller can reach: `minValue` is the literal `0` and `maxValue` is an
integer division, so both are whole on every image and the floating-point arm is `defaultValue`
alone — which needs a span of `<=5.0`, meaning an image **eleven pixels wide or narrower**, and
a fractional radius, which only `saveRadius` supplies. Measured both ways: `max=5, default=2.5`
gives `scale 50.0, digits 2, "2.50"` and `max=5, default=2` gives `scale 1.0, digits 0, "2"`.
`:870-871` clamps before `:874` reads, so a `saveRadius` past the ceiling comes back on the
whole-number arm.

---

## 8. What `--compare` costs and what it grades

```
.venv/Scripts/python.exe tools/circular_roi_maker_survey.py --measure
.venv/Scripts/python.exe tools/circular_roi_maker_survey.py --compare
```

**1,261 cells over 155 cases, 1,261 compared, 0 disagree, 0 gated**, across six groups:
`statics` 7, `run` 240, `draw` 180, `status` 720, `slider` 30, `divisions` 84. Twelve
specimens, twelve `ImagePlus`es, and not one pixel read by the row under test — a specimen here
is a width, a height and a calibration.

`GATED` is empty and `--compare` prints the fact rather than the absence. That is not the same
claim as *the row runs*: every case drives a door **below** `showDialog:38`, and a click still
answers `NeedsMechanism`. What the empty gate says is that the mechanism gates the *widget* and
nothing behind it, which is the opposite of `translator`'s table, where 488 of 1,994 cells are
recorded and not compared.

The instrument is in `fiji-locks`' **neither** bucket, a thirty-third consecutive — and the
first entry in that bucket that constructs ten `java.awt.Dialog`s and still belongs in it.
`GenericDialog` extends `Dialog`, so the `slider` group builds a real one per case; a peer is
realised only by `setVisible`, which nothing here calls, and under macro options
`GenericDialog.showDialog` disposes instead of going modal. The distance between *a dialog
exists* and *a dialog is on somebody's screen* is one statement, so `--measure` refuses the run
on `env.windows.open != 0` as well as on `prefs.loaded` and `ij.instance` — three
post-conditions where the bucket's other entries carry two.

### What is still owed

**`Process ▸ FFT` now has nine rows, seven of them running and two in the mechanism queue.**
`FFT`, `Inverse FFT`, `Redisplay Power Spectrum` and `Swap Quadrants` are `ij.plugin.FFT`'s
(#324 and #352), `Custom Filter...` and `FD Math...` are #352's, `Bandpass Filter...` is
#414's. What is left is `FFT Options...`, which `fft.MENU_GAPS` has held since #324, and this
row — **so the submenu's last `NotBuilt` row is gone and neither survivor is anybody's to
build.** This one turns green with a `java.awt.Scrollbar` peer, along with `Rotate... ` and
`Translate...` in one commit, and `docs/wayfinder/awt-peer-metrics.tsv` is the table that would
have to grow a seventh widget for that to happen.

**The `!macro` arm, §6.** Not owed to a `jjs` run; owed to the same peer.

**Nothing of `CircularRoiMaker` itself.** All five methods are transcribed, the module's
`NOT TRANSCRIBED` section is empty, and the only `raise` on any path through the class is
`generic_dialog.add_slider`'s own.
