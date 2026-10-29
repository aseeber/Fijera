# `Image ▸ Adjust`'s three brightness rows — one class, three titles, and the field that is not there

[#554](https://github.com/aseeber/PyFiji/issues/554). `Brightness/Contrast...`,
`Window/Level...` and `Color Balance...` (`IJ_Props.txt` `adjust01`-`adjust03`) are
`ij.plugin.frame.ContrastAdjuster` at three arguments, filed since
[#451](https://github.com/aseeber/PyFiji/issues/451) under *a non-image top-level window*.
All three run. **No Fiji was launched, no `jjs` was run and no reference was taken**: every
figure below comes off `docs/wayfinder/command-effects.tsv`, its two per-pass tables,
`tools/run_order_tiers.py` and the pinned 1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ij1/contrast_adjuster.py` and
`src/pyfiji/ui/contrast_adjuster.py`; the evidence is `tests/test_contrast_adjuster.py`.

| | before | after |
| --- | --- | --- |
| rows of this class that are answered | 0 of 3 | **3 of 3**, all running |
| new mechanism names | — | **0** — `a non-image top-level window` keeps thirteen other labels |
| mechanism queue, labels | 60 | **57** |
| purpose-built references taken | — | **0** (§5) |
| committed cells asserted | 0 | **6** — three rows × two specimens |
| backlog rows / groups / tickets | 101 / 36 / 36 | **98 / 35 / 35** |
| `port_barrier` modules / refusing defs / whole-body | 274 / 304 / 86 | **275 / 304 / 86** |
| `silent_arms.ROW_EXPOSURE` | 183 | **186** |
| `docs/wayfinder/mechanism-reach.tsv` | — | **byte-identical** after `--write` |

## 1. #499 predicted this class's singleton door off two lines of Java that are not there

`ij/plugin/frame/PlugInFrame.java:10` declares `String title` and `:15` assigns it;
`PlugInDialog.java` has neither line. [#499](https://github.com/aseeber/PyFiji/issues/499)
built `PlugInDialog`, noticed the absence, and wrote down what it was for:

> `getTitle()` on one of these is `java.awt.Dialog.getTitle()`, which **follows `setTitle`**
> — and `ij.plugin.frame.ContrastAdjuster` depends on exactly that.

`ContrastAdjuster.java:77-86` is the code:

    if (instance!=null) {
        if (!instance.getTitle().equals(getTitle())) {      // :78
            ContrastAdjuster ca = instance;
            Prefs.saveLocation(LOC_KEY, ca.getLocation());  // :80
            ca.close();                                     // :81
        } else {
            instance.toFront();                             // :83
            return;                                         // :84
        }
    }

Give the class `PlugInFrame`'s field and `:78` compares `"B&C"` with `"B&C"` for all three
rows, and `Window/Level...` after `Brightness/Contrast...` raises the B&C window instead of
replacing it. `tests/test_contrast_adjuster.py` drives all **nine** ordered pairs: three
raise and six replace, and which six is decided by a string comparison rather than by the
argument. One window, three labels, and no two of them on screen at once.

That is a prediction written one ticket in advance from an absence, and the landing that
would have been wrong is the one that executes it. The reach table has no column for it —
`mechanism-reach.tsv` came out byte-identical, because a `sealed` walk reads what a method
reaches and not what two missing lines of a superclass decide.

### 1a. The reordering, and why the window is built after the test here and before it in ij1

`IJ.runPlugIn` builds the object and then calls `run`, so `super("B&C")` at `:64` has made a
`java.awt.Dialog` before `:68` reads the argument. `ij1/contrast_adjuster.ContrastAdjuster.run`
puts the singleton test first. The reason is `ij1/color_picker.py`'s: a `show_listener` that
built a window the test then threw away would leave two on screen for however long `close()`
takes. It is available here because the new object's title is `WINDOW_TITLES[arg]` and is
known without a window at all — which is the same absent field read from the third side.

## 2. The committed cell has four terms and one of them found a 140-ticket-old defect

`command-effects.tsv:155-157`, both specimens, four watched terms and no pixel key:

    wins      Results -> Results|B&C      WindowManager.addWindow(this)   :89
    dlg       ContrastAdjuster[B&C]       show()                          :246
    undo      1 -> 0                      Undo.reset(), from setup()      :339
    img.thr   51-199 -> none              setMinAndMax(imp, min2, max2)   :365

The fourth is the finding. `ImagePlus.setDisplayRange` is a one-statement delegation to
`ip.setMinAndMax` (`ImagePlus.java:3124-3126`), and three of that method's four overrides end
on the threshold — `ByteProcessor:472` assigns `NO_THRESHOLD`, `ShortProcessor:276` and
`FloatProcessor:132` call `resetThreshold()` — while `ColorProcessor` does not override the
statement at all. **`ij1/image_plus.set_display_range` did not carry that.**

[#414](https://github.com/aseeber/PyFiji/issues/414) measured that exact partition and wrote
it onto `reset_min_and_max`, after `Bandpass Filter...`'s cell turned out to move `img.thr`.
It was never carried the one method along. Nothing found it for 140 tickets because **every
caller of `set_display_range` until now was on a row whose committed cell has no `img.thr`
term**, which is the general shape worth keeping: a defect in a widely-called method is
invisible until a row arrives whose reference grades the field it gets wrong.

The RGB arm of the fix is transcribed and unreachable: `ImagePlus.set_threshold`'s own first
statement is `if (this instanceof ColorProcessor) return` (`:511-512`), so no public writer in
this port can put a threshold on an RGB image for `set_display_range` to leave alone. That is
the state #414's identical guard has always been in, and it is why both are written as the
pixel-type test rather than as a `try`.

### 2a. The fix immediately broke a second row, and that is the second half of the finding

With `set_display_range` carrying `resetThreshold`, `Edit ▸ Paste` on the 16-bit specimen
started clearing a threshold `command-effects.tsv:95` says it keeps — that cell is the empty
one, `thr=61259-62009` goes in and comes out. The call site is
`ImagePlus.paste` (`image_plus.py:3764`), and it was using `set_display_range` to carry back
a range that `ip.snapshot()` had fixed.

**`findMinAndMax` and `setMinAndMax` are two methods and only one of them is this one.**
`ShortProcessor.snapshot:190-198` reads `getMin()`, which scans and assigns through
`findMinAndMax` — `min`, `max`, `minMaxSet`, and **no** `resetThreshold`. `setMinAndMax` is
the other method and it ends on the threshold. A port-internal propagation of a *found*
range therefore belongs on `_store_range`, the LUT write, and not on `set_display_range`.
Changed, with the citation at the line.

So the fix had a cost and the reference priced it in one run: giving a method the statement
ij1 gives it exposes every caller that was using it for something ij1 does not. **Thirty
call sites of `set_display_range` exist in `src/pyfiji/` and exactly one moved an observable
cell**, which is the honest bound rather than an audit — the other twenty-nine are unchecked
against this distinction, and the oracle that would check them is now in place: a committed
cell with an `img.thr` term on a row the caller is on.

## 3. What the three rows cost, and what they did not

The three labels differ in **widgets** and in nothing else, so the landing is one window with
three `if`s rather than three code paths: `:112`/`:131`/`:146` drop the minimum and maximum
half for `W&L`, `:177` drops the contrast scrollbar for `Color`, `:195` adds the seven-item
channel `Choice`. Four scrollbars, two, and three.

Everything that decides content is in `ij1/contrast_adjuster.py` and everything that is Qt
assembling it is in `ui/contrast_adjuster.py` — `ui/line_width_adjuster.py`'s split, and the
worker thread is on the same side for the same reason. **The window's own pixels have no
reference**: a window's geometry against Fiji's is
[#201](https://github.com/aseeber/PyFiji/issues/201)'s shape, so the seven `GridBagConstraints`
`Insets` are transcribed constants that nothing yet grades, declared as constants so that the
day somebody captures this window the comparison does not start by finding them in a layout
call.

### 3a. Two figures nothing else in the tree derives

* **The slider ladder tops out at 1706, not 1707.** `setupNewImage:370-380` caps
  `newSliderRange` at 1024 and then multiplies by `1.6666` with Java's implicit narrowing
  cast on a compound assignment, so the reachable maximum is `(int)(1024*1.6666)`. The module
  said *"256..1707"* before this ticket and the extra value was never reachable by any image.
  Enumerated over every value range up to a 16-bit image's.
* **`Auto` is a cycle of eleven, not a monotone.** `:821-824` is
  `if (autoThreshold<10) autoThreshold = AUTO_THRESHOLD; else autoThreshold /= 2;`, so the
  ladder is 5000, 2500, … 19, 9 and the eleventh press is back at 5000. A reading of two
  statements does not make that obvious; the user who keeps pressing *Auto* gets a window
  that tightens ten times and then snaps back.

### 3b. `auto_range` was an approximation and what retired it was a caller, not code

The function has been in this port since the bake-off, binning the pixel array with
`np.histogram(img16, bins=256, range=(lo, hi+1))` under a declared shortfall:
*"ij1 derives histMin/binSize from ImageStatistics; … close, but not proven identical."*
`ContrastAdjuster.java:818` is `imp.getRawStatistics()`, and
[#556](https://github.com/aseeber/PyFiji/issues/556) built that method two tickets ago **for
a different row** — `RankFilters.showDialog`, where `stats.stdDev` bounds a slider. So the
approximation's replacement had been sitting in the tree with somebody else's ticket number
on it, and what ended it was this row arriving to call it.

Three spellings were wrong and each is reachable: `histMin` is `stats.min` for a 16-bit plane
and `0.0` for an 8-bit one, not `lo` in both; `binSize` is `(histMax-histMin)/nBins`; and
`stats.pixelCount` counts the **roi** where `img16.size` counted the plane. All three ADR 0014
specimens carry `roi=32,32,16,16`, so the third was wrong on every measured cell.

#451 pinned `_call_sites("auto_range") == []` and named the door that would end it — *"the
`Auto` button inside a window `MENU_GAPS` below refuses"*. The pin is now exactly one site and
it is that button.

## 4. Three refusals inside a running row, and a fourth that `claim_audit` deleted in a line

`ij1/contrast_adjuster.NOT_TRANSCRIBED` holds three sentences. `ij1/channels.py` is the
precedent one submenu over — two `More ▸` items refuse inside a row that opens a window — and
none of the three is on either specimen's path, both specimens being single-slice,
non-composite 8-bit and 16-bit images.

* **`rgb`** — `ColorProcessor.caSnapshot` (`ColorProcessor.java:222-229`, two accessors ij1's
  own javadoc labels *"Used by the ContrastAdjuster"*), a second snapshot flag *on the
  processor*. Placed at `setupNewImage:342`, the first statement a window opened
  over an RGB image reaches, which is #290's *a row names what it reaches first*: behind it
  are `resetRGB`, `doMasking`, `applyRGB`/`applyRGBStack`, `plotHistogram`'s three-channel arm
  and `doUpdate`'s `imp.lock()`, every one of which reads the same flag. Refusing at `:342`
  costs an RGB image its window; refusing at each of the six would let one open and then fail
  on a slider.
* **`stack`** — `ij.gui.YesNoCancelDialog` (`:689-690`), a third modal shape beside
  `GenericDialog` and `IJ.showMessageWithCancel`, with three outcomes where both of those have
  two. `Apply` on a single-slice 8- or 16-bit image is built.
  ([#620](https://github.com/aseeber/PyFiji/issues/620) built the box, so the entry is
  **re-filed one statement on**: what the Yes answer reaches is `:694-712`'s per-slice
  `applyTable` loop, which wants the same `snapshotPixels` storage the `rgb` entry above
  declines. The box was never the wall; it was in front of it.)
* **`propagate`** — `CompositeImage.getChannelLut(c)` per channel over every open image
  (`:962-979`). The non-composite arm (`:980-990`) is built.

**The fourth lasted about an hour.** `plotHistogram:626-629` builds a
`new StackStatistics(imp2, 256, 0, Math.pow(2,range))` when the 16-bit range preference is
set, and the draft refused it as *"`ij1/image_statistics.py` has no stack-wide binner"*.
`claim_audit --check` answered in one line that it has one:
`image_statistics.stack_statistics`, three whole methods
[#358](https://github.com/aseeber/PyFiji/issues/358) built for `ContrastEnhancer` and #392
graded against twelve specimens.

The correction is not that the arm is free. The call is made, and it stops one method further
down in `StackStatistics.doCalculations`'s non-32-bit arm — a refusal `image_statistics.py`
already declares, and whose sentence names this exact caller shape: *ij1 reaches it only
through a custom bin count or a calibrated 16-bit image*. `:629` is a custom bin count. So the
absence moved to the module that owns it, `claim_audit` sees one claim where the draft would
have shipped two, and the sentence a user eventually reads is the one written by whoever knows
what is missing. That is #553's `ij.process.ImageStatistics` finding repeating one class along
with a second half the first one did not have.

## 5. The reference this ticket did not take

`Color Balance...` is at the specimen-dependent tier and therefore owes one purpose-built
reference under ADR 0014:141. It takes none, and `run_order_tiers.KNOWN["Color Balance..."]`
is the ruling: `stands` is `False`, and the cause is the dismisser's poll. The two passes
disagree on exactly one field — `command-effects.a.tsv:157` has
`dlg=ContrastAdjuster[Color]` and `b.tsv:157` has `dlg=-` — and `tools/recorded_defaults.py`
records the same race running the other way on `Brightness/Contrast...`.

What settles it is this landing rather than a measurement: §2's drive opens the window on both
specimens for all three labels, and a window that is there is there however long nobody looks.
A purpose-built reference would have measured the harness.

## 6. The barrier census moved a class this ticket never opened

`port_barrier` is `+1, 0, 0`, and the two refusal pins holding across **56 new `def`s**
(4052 → 4108) is the plainest statement that ledger has of what they count: a module can go
from refusing a whole row to refusing three branches inside a running one without either
number moving, because `NOT_TRANSCRIBED`'s three keys are read by one raiser and
`ui/contrast_adjuster.py` raises nothing at all — it calls that raiser across the layer.

The barrier census is `built` 774 → 773 and `refuses` 805 → 806, by **one flip and no
arrivals**: `arrived: []`, `left: []`,
`flipped: [(('Convolver', 'setup'), 'built', 'refuses')]`.

`ContrastAdjuster.run` does not appear — it reads `refuses` on both sides, a whole-body raise
before and a transcription whose `instance.close()` resolves by bare name into a pool holding
`RoiManager.close` after, which is #546's, #548's, #552's and #556's verdict a fifth time.

**And the method that moved is the one this landing transcribed *because nothing calls it*.**
`ContrastAdjuster.updateAndDraw` (`:1207-1210`) has no caller anywhere in ij1's tree — the
test re-greps for one — so it was written for completeness, and it took the name
`update_and_draw` from a pool that had held exactly one `def` since `ImagePlus`'s.
`Convolver.setup` calls `update_and_draw` as a loose attribute; the pool is two now, the new
member reaches `to_front` and a `marshal()` this walk cannot follow past, and a method in a
file this ticket never opened stopped being a barrier.

That is #538's and #548's cross-class homonym a third time, and the first where the homonym
was added deliberately and with its caller-lessness written down. The sharpening: the risk is
not proportional to how much a landing builds. Fifty-six defs arrived and the one that moved
this census is the one with no caller on either side of the port.

## 7. Declared and not paid

* **The window is not resizable and ij1's is.** `:245`'s `setResizable(false)` is inside
  `if (IJ.isMacOSX())`, so on the desktop ADR 0001 pins the target at, ij1's B&C window can be
  widened and this one cannot. Chrome, rated perceptual, and nothing in `docs/wayfinder/` has
  measured it.
* **`windowActivated` re-reads on every activation where ij1 re-reads on one.** `:1172-1174`
  guards on `e.getOppositeWindow()` being an `ImageWindow` — the window being *left* — and
  Qt's `QEvent.ActivationChange` carries no opposite window. So a user who adjusts, clicks the
  Log window and comes back sees the sliders re-derived here and unchanged in ij1.
* **`Prefs.saveLocation(LOC_KEY, …)` is reached on two paths and taken on neither**, which is
  one more than every other window in this port: `close:1164` is the usual one and `run:80`
  saves the location of a window it is about to replace. `ij1/prefs.py` has no location family.
* **The calibration-bar guard is `False`.** `doUpdate:1123-1127` reads
  `imp.getOverlay().isCalibrationBar()`; `ij1/overlay.py` has no such flag, so an image with a
  calibration bar is adjusted here where ij1 beeps. The flag is set by a row that has never
  run, so no click this port can make reaches the arm.
* **`IJ.shiftKeyDown()` and `IJ.setKeyUp` have no key-state table**, so `doUpdate:1151`'s
  composite branch is taken only through `balance && channels==7`, which is the half a click
  can reach.
