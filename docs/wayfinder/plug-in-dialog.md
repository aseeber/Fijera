# `ij.plugin.frame.PlugInDialog` — the fourth window class, and the two lines it does not have

[#499](https://github.com/aseeber/PyFiji/issues/499). `a non-image top-level window` is one
vocabulary name over **seven** window classes
([#406](https://github.com/aseeber/PyFiji/issues/406) §1); #406 built `PlugInFrame`,
[#483](https://github.com/aseeber/PyFiji/issues/483) `ij.text.TextWindow`,
[#495](https://github.com/aseeber/PyFiji/issues/495) `ij.plugin.frame.Editor`, and this
ticket builds the fourth. One row turns green:
`Image ▸ Color ▸ Color Picker...`. **No Fiji was launched, no `jjs` was run and no reference
was taken**: every figure below comes off `docs/wayfinder/command-effects.tsv` and the pinned
1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ui/plug_in_dialog.py` and `src/pyfiji/ui/color_picker.py`, with
`src/pyfiji/ij1/color_picker.py` rewritten from a refusal into a transcription and one method
of `src/pyfiji/ij1/window_manager.py` corrected; the evidence is
`tests/test_plug_in_dialog.py`.

| | before | after |
| --- | --- | --- |
| rows of `Image ▸ Color` that run | 3 of 6 | **4 of 6** |
| mechanism queue, labels | 120 | **119**; `a non-image top-level window` 23 → **22** |
| `ij.plugin.frame.PlugInDialog`'s group | 6 labels | **5** |
| new mechanism names | — | **0** |
| purpose-built references taken | — | **0** |
| committed cells asserted | — | **2** — one row × two specimens, agreeing |
| backlog rows | 161 | **160** |
| `port_barrier` modules / refusing defs / whole-body | 259 / 295 / 98 | **261 / 295 / 97** |
| `silent_arms.ROW_EXPOSURE` | 134 | **135** |
| `mechanism-reach.tsv` | — | **byte-identical** |

## 1. The group is six and the fall is one, which #483's rule says should have been zero

#406 predicted that this queue entry *"will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each
window class lands, and a fall of a different size means a sentence was pointing at the wrong
class"*. #483 corrected it, after building `TextWindow` and freeing one of five: **a group's
size is an upper bound, and the fall is the number of its sentences that name the class and
nothing else.**

By that rule this ticket's fall is **zero**. All six `PlugInDialog` sentences name something
besides the window:

| label | what the sentence names besides the dialog |
| --- | --- |
| `Brightness/Contrast...` | the `ContrastPlot` canvas, four `java.awt.Scrollbar`s, four buttons, a worker thread |
| `Window/Level...` | the same canvas, two scrollbars, two `TrimmedLabel`s, four buttons, the thread |
| `Color Balance...` | the same canvas, three scrollbars, a seven-item `Choice`, four buttons, the thread |
| `Channels Tool...` | a `GridBagLayout` sized from the front image's channel count, a fourteen-item popup |
| `Threshold...` | a `ThresholdPlot` histogram canvas, two scrollbars, two fields, two choices, five checkboxes, four buttons, a thread |
| `Color Picker...` | a 110x322 `ColorGenerator` and the `ColorCanvas` over it |

And the fall is **one**. So the rule is wrong here, and it is wrong in the ticket's favour —
the first time it has been, because every earlier instance of it over-predicted.

**What the rule cannot see is that those six enumerations are not comparable.**
`ColorPicker`'s is 326 `fill`s, 11 `drawLine`s and one whole-array ramp store, and every one
of them is a function `src/pyfiji/ij1/image_processor.py` already has — the picture is
`ImageProcessor` arithmetic wearing a window's clothes. The other five name *widgets* and a
*worker thread*, which this port has no form for at all.

So the correction to the correction is: **a sentence that names a second thing tells you the
row has a price, not that it is out of reach.** The rule's useful half survives unchanged —
the group's size is still an upper bound, and a fall *larger* than the count of bare sentences
still means somebody paid the extras, which is what happened here. `tests/test_plug_in_frame.py`'s
`WINDOW_CLASSES` is where that is written down beside the count.

Read beside `PlugInFrame` the pair is the tidiest arithmetic this table has had: two sibling
AWT classes, 59 and 61 lines of Java, **six labels each, one freed each**.

## 2. Diff the two Java files and four statements move — one of them is a field that is not there

`PlugInDialog.java` and `PlugInFrame.java` are the same file twice. `windowClosing`, `close`,
`windowActivated`, `focusGained`, the five empty `WindowListener` stubs, `focusLost` and
`run(String) {}` are identical. The constructors differ in four places:

    PlugInFrame.java                         PlugInDialog.java
    :13  super(title)                        :12  super(IJ.isMacOSX()?IJ.getInstance():null,
                                                        title)
    :10  String title;                       ----      absent
    :15  this.title = title;                 ----      absent
    ----                                     :15-18  if (IJ.isMacOSX() && ij!=null)
                                                        {ij.toFront(); IJ.wait(250);}

**The missing field is the finding and it is load-bearing two classes away.** `PlugInFrame`
keeps a second copy of its title because `Frame.getTitle()` goes to the native peer and a
disposed frame still has to answer; `ui/plug_in_frame.PlugInFrame.get_title` returns that copy
and has carried a warning since #406 that *a subclass that renames its window with `setTitle`
moves Qt's title and leaves ij1's*. #495 is where that came due — `ui/editor.Editor` had to
override the method.

`PlugInDialog` has no copy to leave behind, so `getTitle()` on one of these **follows
`setTitle`** — and `ij.plugin.frame.ContrastAdjuster` depends on exactly that. Its three menu
rows are one object at three arguments; `run` calls `setTitle("W&L")` (`:71`) or
`setTitle("Color")` (`:73`) on a dialog `super("B&C")` has already built, and `:79` then asks
`instance.getTitle().equals(getTitle())` to decide whether a second click raises the live
window or **closes it and builds another**. Give this class the frame's field and that test
compares `"B&C"` with `"B&C"` for all three rows, and `Window/Level...` after
`Brightness/Contrast...` raises the B&C window instead of replacing it.

So `ui/plug_in_dialog.PlugInDialog.get_title` reads `windowTitle()` where
`ui/plug_in_frame.PlugInFrame.get_title` reads a field, and #495's *override* is this class's
*default*. Three window classes, two answers, and the line between them is whether ij1
declared a field. `tests/test_plug_in_dialog.py` §1 asserts it by renaming one of each.

The other two: `super(owner, title)` passes **null** off macOS, so ij1's B&C window is a
top-level dialog owned by nothing, where `ui/main_window._build_plug_in_frame` calls every
factory as `factory(self)` — a stated divergence, because a parented `Qt.Dialog` stays above
its parent and a null-owner AWT `Dialog` does not. And `:15-18` is a quarter-second sleep with
ij1's own comment, *"needed for keyboard shortcuts to work"*; ADR 0001 pins the target at
Windows so the branch is not taken, and it is named because a mac reference taken against
these rows would time them 250 ms slower than the committed cells.

## 3. Where the other five stand, one at a time

Every one of the five keeps `a non-image top-level window`, and this section is the check that
#495 found nobody had run: *a census of refusals cannot tell a live one from one whose
mechanism arrived while nobody looked*.

* **`Brightness/Contrast...`, `Window/Level...`, `Color Balance...`** — `ContrastAdjuster`,
  1,362 lines, one object at three arguments. The dialog exists now and `:100-246` does not:
  the `ContrastPlot` canvas (a field initialiser at `:27`, a `java.awt.Canvas` whose `paint`
  draws a display-range ramp over a 256-bin histogram), the min/max `Label` pair, four
  `java.awt.Scrollbar`s, the channel `Choice`, four `TrimmedButton`s, and the worker thread
  `:248-250` starts for them. **The cell's two non-window terms are below `show()` as well**:
  `undo=1>0` and `img.thr=…>none` come from `:251`'s `setup()`, one statement past `:246`.
  This is also the only one of the four subclasses that overrides `run(String)`.
* **`Threshold...`** — `ThresholdAdjuster`, 1,224 lines. Everything from `:95` is the window,
  and the class stops at a **second** declared mechanism as well: `:288` is
  `ImagePlus.addImageListener(this)`, which `ij1/event_listener.py` refuses under *a listener
  registry*. Its cell is also the only one of the six that changes a pixel-adjacent key —
  `img.thr=51-199>98-255` on specimen a — and that comes from `setup(imp, true)` at `:289`,
  below `show()` at `:279`.
* **`Channels Tool...`** — `Channels`, 309 lines, and **the cheapest of the five**. What is
  left above its cell is widgets: the seven-item mode `Choice` (`:74-80`), a checkbox column
  whose length is `CompositeImage.getNChannels()` capped at `MAX_CHANNELS` (`:82-94`), two
  `TrimmedButton`s (`:96-111`) and a fourteen-item `PopupMenu` whose items are fourteen other
  rows' `IJ.doCommand` (`:114-118`). The one thing it needs that is not a widget is
  `CompositeImage.getActiveChannels()` (`:145`), which this port has no reader for —
  `grep -n "get_active_channels" src/pyfiji/ij1/composite_image.py` answers with nothing. On
  ADR 0014's two specimens `getImage()` is null, so `update()` returns at `:134` and that
  array is never read; the method is still the class's subject, which is why the row is
  *cheap* and not *free*.

Nothing in those five was rewritten, and that is the honest shape rather than a convenience:
each sentence already enumerated what hangs in its window, so each is still true about
something absent. What they are now imprecise about is the *subject* — `a non-image top-level
window for ij.plugin.frame.PlugInDialog` names a class PyFiji has — and that imprecision is
#406's six `PlugInFrame` sentences again, recorded in `tests/test_claim_audit.py`'s residue
beside them rather than repaired in passing.

## 4. The `dlg=` term and the `wins=` term are the same window, which no earlier cell has had

`command-effects.tsv:176` is

    after_a = after_b = wins=Results|CP; dlg=ColorPicker[CP]
    obs_a   = obs_b   = wins=Results>Results|CP; dlg=ColorPicker[CP]

`command_effects.js` runs an always-on dismisser that polls `java.awt.Window.getWindows()` for
a **showing `Dialog`**, records it as `class[title]`, and then cancels it — through a button
whose label is in `CANCEL_ORDER` if it finds one, and otherwise by `setVisible(false);
dispose()`. This window has no button at all (`:36-49` is a canvas and a read-only field), so
the reference took the `hideDialog` arm.

Two things follow and both are readings nothing in the tree had written down:

1. **`dispose()` is not `close()`.** `ColorPicker.close` is `:60-65` and is reached only from
   `windowClosing`. `wins=` is `WindowManager.getNonImageTitles()`, a list, and nothing the
   dismisser did touches it — which is why one cell says *a dialog was seen and dismissed* and
   *a window named `CP` is still registered* at the same time.
2. **`cp.loc` could not have been recorded however long the sweep waited.** `close:63` is the
   only writer of that preference and the reference never reached it. `ij1/color_picker.LOC_KEY`
   had already observed that the cell carries no preference where `Monitor Memory...`'s does
   and filed it under #210's ordering; this is the mechanism behind the ordering, and
   `docs/wayfinder/ij-prefs-fixture.txt` agrees from the other side by carrying no `.cp.loc`
   line.

`Line Width... `'s cell (`command-effects.tsv:162`) carries no `dlg=` term for the
complementary reason: a `PlugInFrame` is a `java.awt.Frame` and the dismisser only looks at
`Dialog`s. So the two sibling classes' cells differ in exactly the field their AWT superclasses
differ in, and that is measured rather than argued.

## 5. The registry holds a `Dialog` now, and `getFrame`'s proxy arm woke up

`ij1/window_manager.get_frame`'s docstring has said since #406 that PyFiji reaches neither arm
of `WindowManager.getFrame:544-549` because *"every member of `_non_image` is a top-level frame
(nothing here registers a dialog — `ui/generic_dialog` is modal and unregistered)"*. This
ticket registers one.

ij1's method is not an alias for `getWindow`. Its walk asks
`win instanceof Frame ? ((Frame)win).getTitle() : null` (`:540`), so a registered `Dialog` can
never match the title it was asked for; the method then falls through to
`frame = new Frame("Proxy")` and answers the caller with **a brand-new empty frame that is not
the window they named**. `getWindow`'s ternary (`:528`) asks a `Frame` *or* a `Dialog`, so it
is unaffected, and so is `getNonImageTitles` (`:224`).

PyFiji now reproduces the walk's skip and **refuses** the proxy:
`window_manager.is_frame` is the protocol test (a class attribute, not an `isinstance` — ij1's
`Frame` is the default and only the dialog has to say so, which is the same asymmetry ij1's
ternary has), and a caller naming a registered dialog gets a `NotTranscribed` naming the
`Frame("Proxy")` there is no class for. Every caller in this tree asks for `"Results"`
(`ij.py:1105`, `measurements_writer.py:185`, `results_table.py:1265`), which is a
`ui/text_window.TextWindow` and therefore a frame, so the refusal is reachable today only from
a test.

**That raise is why `port_barrier`'s two refusal figures disagree across one commit.**
`REFUSING_DEFS` holds at 295 because `color_picker._refuse` left as this one arrived;
`WHOLE_BODY_REFUSALS` falls 98 → 97 because only the departing one was a whole body — this
one sits below a walk and below an `if`. One exchange, two counts, and the difference is
exactly the property the second constant exists to hold apart.

## 6. What `ij1/color_picker.py` gained, and the one half it did not

The palette is 110x322 and every pixel of it is `ColorPicker.java:89-233` transcribed into
`ij1/image_processor` calls: a white fill, a 22×256 grey ramp, the reset and flipper icons, the
two `Toolbar`-coloured swatches in their two-tone frames, a 8×32 hue/saturation sweep through
`Color.getHSBColor`, and `drawSpectrum`'s two repainted columns and six literal swatches.
`tests/test_plug_in_dialog.py` §4 grades **24 named pixels**, each chosen because it is the
first pixel some statement is responsible for and four of them because two statements overlap
there and the later one wins — a picture drawn in the wrong order fails that table where it
would pass a digest.

Three readings came out of writing it:

* **`setColor(int)` and `setColor(Color)` store different alpha bytes.**
  `ColorProcessor.java:124-126` assigns `fgColor` raw, so every literal-int fill in this class
  stores `0x00……`; `:113-116` assigns `color.getRGB()`, so the two `Toolbar` swatches and the
  256 HSB swatches store `0xff……`. `QImage.Format_RGB32` ignores that byte, so the difference
  is invisible on screen and present in the pixels — the kind of fact a transcription loses
  silently if nothing asserts it.
* **The hue strip starts magenta.** `:108`'s `hue = (float)(y/(2*h)-.15)` is **negative** at
  `y==0`, and `Color.HSBtoRGB` wraps it with `h - floor(h)` to 0.85.
* **One expected value in §4 cannot be read off a constant and is a `float` rounding.**
  `getHSBColor(-0.15f, 1f, 1f)`'s blue byte is 229 and not 230, because
  `-0.15f - floor(-0.15f)` is `0.85000002f`, `q` is `0.89999962f` and `q*255f+0.5f` is
  `229.9999f`. A transcription that rounded in `double` would have written 230.
  `java_color.hsb_to_rgb`'s whole contract is that it does not.

**The half that is not here is `ColorCanvas`'s mouse family**, and the absence is one name:
`Toolbar.setForegroundColor` (`Toolbar.java:937-952`). `toolbar.FOREGROUND_COLOR` and
`BACKGROUND_COLOR` are module constants read once out of `IJ_Prefs.txt` and there is no setter
in the file, because ij1's setter's tail is a toolbar repaint over every icon whose string
contains `C123`, a `ColorPicker.update()` call back into this window, `setRoiColor` and two
`IJEventListener` notifications — a family `ij1/event_listener.py` already refuses under *a
listener registry*. A handler that read the pixel under the pointer and could not store it
would be a click that does nothing, which is what ADR 0018 §3 is about, so the family is named
rather than half-built. `editColor()` (`:372-380`) is the double-click arm and stops one class
earlier, at the `ij.gui.ColorChooser` `ij1/lut_editor.py` already records.

`silent_arms.ROW_EXPOSURE` moves 134 → 135 for exactly that reason: the module now names five
absences and declares no gap, so its one row joins the bound. **And it joins it carrying five
absences none of which its own reference could witness** — four are below a click or below a
`close()` the sweep never reached, and the fifth is the mouse family, which
`command_effects.js` could not drive because it runs `IJ.run` and never moves a pointer.

## 7. Two imports that had to be deferred, and the test file that would have caught it

`ij1/color_picker.py` now reads `Toolbar`'s two colours and `Colors.colorToString`. Both of
those modules read preferences at **import** time — `ij1/toolbar.py` takes `bcolor`, `fcolor`
and `prefs.options`, and `ij1/roi_defaults_dialog.py` takes `roicolor` and `.group.names` —
and `Executer`'s walk imports every module that declares a row. So a module-level
`from pyfiji.ij1 import toolbar` at the top of this file serves five keys from their defaults
before `prefs.load()` can run, and `prefs.PrefsLoadedTooLate` fires in
`tests/test_command_registry.py`, a file that does not mention this module at all.

That is `stack_combiner._background_color`'s rule, written down four tickets ago with four
other readers named; this is the fifth, and the first to find it by breaking rather than by
reading. The four imports are inside their functions and the comment at the top of the file
says which keys and which test.

`Colors.colorToString` itself is a three-line composition over
`roi_defaults_dialog.get_color_name`, which #302 transcribed for `Edit ▸ Options ▸ Roi
Defaults...` and hosted *at the site that reads it* rather than in a `colors.py`. That ruling
now has a second reader, and the answer is still not a module: what the two share is **one
function**, and `ij1/images_to_stack.py`'s `Colors.decode` is a third fragment of the same
324-line file hosted the same way.

## 8. What did not move, and why each one is a reading

* **`MECHANISM_NAMES` is unmoved at 43** — nothing declared and nothing retired. That is the
  *ordinary* case and it has not happened since #406: #493 grew the alphabet by four while
  freeing one row, #495 freed seven and moved it by none, #494 freed six and shrank it by
  five. A queue can fall without the alphabet moving at all, and this is the specimen.
* **`docs/wayfinder/mechanism-reach.tsv` is byte-identical.** The walk is over ij1's own class
  graph and `ij.plugin.frame.ColorPicker` is a **leaf nothing in ij1 calls** — unlike
  `ij.plugin.frame.Editor`, which `ij.plugin.Compiler` and `ij.plugin.NewPlugin` both reach,
  so #495 moved the `sealed` reading and this does not. That is the same clause
  `mechanism_reach --check` used to refuse `StackEditor.convertStackToImages` as a mechanism
  name one ticket ago, read here as an arithmetic instead of as a refusal.
* **`claim_audit`'s `TRIAGE_CEILING` is unmoved at 62** and its residue gains exactly one
  member, `ij.plugin.frame.PlugInDialog` — #406's `PlugInFrame` entry happening a second time
  to the sibling class, with **five** sentences naming it where that one has six. The one-label
  difference between the two entries is this ticket's whole output, and the residue is the one
  instrument in the tree that states it as a difference rather than as two numbers.
