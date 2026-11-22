# `ij.plugin.frame.PlugInFrame` — the queue's largest entry is seven mechanisms wearing one name

[#406](https://github.com/aseeber/PyFiji/issues/406). `a non-image top-level window` has been
the largest entry of `command_survey`'s mechanism queue since the queue was invented, and when
this ticket was raised it held **25 of the queue's 95 labels** — more than three times the next
name. This ticket builds `ij.plugin.frame.PlugInFrame`, the 59-line `java.awt.Frame` six of
those labels stop at, and turns one row green: `Image ▸ Adjust ▸ Line Width... `. Six and not
twenty-five is §1, and it is the half the ticket body had wrong. **No Fiji was launched, no
`jjs` was run and no reference was taken**: every figure below comes off `docs/wayfinder/command-effects.tsv`,
`docs/wayfinder/ij-prefs-fixture.txt` and the pinned 1.54p tree under `build/ij1src/`.

The modules are `src/pyfiji/ui/plug_in_frame.py`, `src/pyfiji/ui/line_width_adjuster.py`,
`src/pyfiji/ij1/line.py` and `src/pyfiji/ij1/line_width_adjuster.py`, with four methods added
to `ij1/window_manager.py`, one to `ij1/image_plus.py` and one to `ij1/roi.py`; the evidence is
`tests/test_plug_in_frame.py`.

| | before | after |
| --- | --- | --- |
| rows of `Image ▸ Adjust` that run | 3 of 4 | **4 of 4** |
| mechanism queue, labels | 95 | **94**; `a non-image top-level window` 25 → **24** |
| new mechanism names | — | **0** |
| purpose-built references taken | — | **0** |
| committed cells asserted | — | **2** — one row × two specimens, agreeing first run |
| backlog rows | 238 | **237** |
| tickets | 82 | **81** — the *submenu* half, 23 → 22, which no earlier entry has moved |
| `port_barrier` modules / refusing defs / whole-body | 182 / 215 / 62 | **185 / 214 / 61** |

## 1. The entry is one name over seven window classes, and #406's body said otherwise

The ticket body reads the queue's largest entry as *"`ij.plugin.frame.PlugInFrame` **is** the
mechanism for most of the 25"*. Derived off the refusal sentences themselves — one sentence per
label, each naming the window class it stops in front of — the 24 that remain split **seven**
ways:

| window class named | labels |
| --- | --- |
| `ij.plugin.frame.Editor` | 8 |
| `ij.plugin.frame.PlugInFrame` | **6** |
| Fiji's own Script Editor, through ij1-patcher's `createMacro` | 3 |
| `ij.plugin.frame.PlugInDialog` | 2 |
| `ControlPanel`'s `TreePanel` (`javax.swing.JFrame`) | 2 |
| `ij.text.TextWindow` | 2 |
| `ij.plugin.Text` | 1 |

So the class this ticket built is the **second** largest group and answers a quarter of the
entry, and three of the other six are not `PlugInFrame` subclasses at all:
`ij.plugin.frame.PlugInDialog` is a `java.awt.Dialog`, `ij.text.TextWindow` extends `Frame`
directly, and `ControlPanel`'s panel is Swing.

> **ONE OF THE SEVEN GROUPS HAS LANDED AND ITS FALL WAS THE PREDICTED SIZE FOR THE WRONG
> REASON** ([#631](https://github.com/aseeber/PyFiji/issues/631)). `ControlPanel`'s
> `TreePanel` was 2 labels, the entry fell by 2 when it was built, and **one of the two did
> not leave by being paid**: `Control Panel...` ran, and `Open as Panel` re-filed onto
> `a preference write` — the two `Prefs.set` calls at `SimpleCommands.java:189-190` that
> stand *in front of* the call reaching the now-built window. So the operational test below
> — *a fall of a different size means a sentence was pointing at the wrong class* — passed
> while one of its two sentences was pointing at the right class and the wrong **statement**.
> The size cannot see that, and nothing else here can either: a refusal sentence says where
> a reader should look and nothing in this tree asks whether it names the *first* thing in
> the way.
>
> **AND THE RE-FILED LABEL RAN AT [#649](https://github.com/aseeber/PyFiji/issues/649)
> WITHOUT ANYTHING BEING BUILT**, which closes the reading above rather than correcting it.
> `a preference write` was never an absence: `prefs.set` has been in the port since #30, and
> what stood in front of `Open as Panel` was [ADR 0011](../adr/0011-preferences.md) deciding
> PyFiji would write no preferences file.
> [#646](https://github.com/aseeber/PyFiji/issues/646)'s R3 reversed that and
> [ADR 0022](../adr/0022-what-pyfiji-writes.md) records it. So the two labels of this group
> left by three different routes between them — one paid, one re-filed, one ruled — and the
> operational test below can see exactly one of the three.

That is not a defect in `MECHANISM_NAMES`. The vocabulary keys on **what kind of thing is
missing**, and every one of the seven is a top-level window that is not an image — which is
exactly the right granularity for a queue whose job is to rank *what is in the way*, and the
wrong granularity for predicting how many labels a ticket will free. The reading to carry
forward is the second half: the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each
window class lands, and **a fall of a different size means a sentence was pointing at the wrong
class**. `tests/test_command_registry.py` is where that is written down beside the count.

## 2. 59 lines of Java, and the load-bearing two are empty

`PlugInFrame.java` is `extends Frame implements PlugIn, WindowListener, FocusListener` (`:8`)
and four things:

    :12-25   the constructor — super(title), enableEvents, this.title, the two listeners,
             a Linux background colour and the ImageJ icon
    :27-28   public void run(String arg) { }
    :30-43   windowClosing -> close() = dispose() + WindowManager.removeWindow(this)
    :45-51   windowActivated / focusGained -> WindowManager.setWindow(this)

**`:27-28` is the finding.** For every subclass the *constructor* is the command: `IJ.runPlugIn`
builds the object, the constructor draws the window and returns, and then the `PlugIn` entry
point does nothing. That is why a row backed by one of these classes can be entirely below a
`super()` call, and why `ij1/line_width_adjuster.py` and `ij1/color_thresholder.py` both
transcribe a constructor into a method called `run`.

Four constructor statements have no counterpart and each for its own reason, written up in the
module: `enableEvents` is AWT asking to be delivered events Qt delivers unasked; the two
`addXListener(this)` calls are spelled by overriding handlers instead; the Linux background is
a branch ADR 0001 does not take; and **the ImageJ icon is a real gap in `ui/main_window.py`** —
`grep -rn setWindowIcon src/pyfiji/` finds nothing, so PyFiji has no icon image to give a
frame, and ADR 0001's bar for window chrome is perceptual.

**Registration is the subclass's statement, not this class's.** `PlugInFrame`'s constructor
never calls `WindowManager.addWindow`; `LineWidthAdjuster.java:35` does, forty-four lines
before its own `show()`, and `ij.plugin.CommandFinder` registers from `setVisible` instead
(`CommandFinder.java:477-480`). Putting the call in the superclass would have been the easy
simplification and the wrong one — it would register `ij.plugin.frame.ColorThresholder`'s
abandoned frame, the one its `IJ.error` guard walks away from. `tests/test_plug_in_frame.py`
pins that absence, because it is the sort of thing a mechanism ticket can talk itself out of.

## 3. One row, and the argument for stopping at one

#150's landing rule, quoted from the map's index: *a mechanism ticket is not done until at
least one row that refused before it now runs, with its cell asserted.* The row is
`Image ▸ Adjust ▸ Line Width... `, nominated in the ticket body and taken, and the reason it is
the cheapest is §4.

The argument for **not** doing more is §1's table read the other way. Building a second label
from the same group means transcribing a second ij1 class's window in full —
`ij.plugin.frame.Commands`' `java.awt.List` of twenty rows, `ij.plugin.frame.Fitter`'s simplex
plot, `ij.plugin.frame.RoiManager`'s 2,987 lines — and each of those is a row ticket with its
own cells and its own reference. A ticket that did three of them would be three row tickets
wearing one number, which is exactly the shape ADR 0014 and #142's ticket unit exist to
prevent. What this ticket owes the other six is the *frame*, and they have it.

Two of the 24 are unlike the rest and the body said so rather than building them:
`ROI Manager...` is the one entry of `MECHANISM_NAMES` that is itself a menu row's backing
class (#329, and the two-step dependency the queue has no edges to show), and `Record...` is
the most-named absent class in the port — 36 of 182 modules (#320). Both are asserted as
members of the remaining 24, so whichever ticket discharges either comes through this file.

## 4. The cell is a delta, and `wins=` is a method

`command-effects.tsv:162` is the whole of what the reference recorded, identical on both
specimens:

    after_a = after_b = wins=Results|Line Width
    obs_a   = obs_b   = wins=Results>Results|Line Width

`obs` is the change and `after` is the state, so the click's entire observable is **one window
gained, titled `Line Width`, appended after the one already there**. No preference moved, no
image changed, nothing was logged.

That cell is gradeable at tier 1 because `wins=` is not a screenshot: it is
`WindowManager.getNonImageTitles()` (`WindowManager.java:219-230`) joined by `|`, taken before
and after every click by `tools/command_effects.js`. So a window's *existence* was recorded for
527 rows by an instrument that never took a pixel, and this ticket transcribes the method the
recording was made with — `ij1/window_manager.get_non_image_titles`.

**The `Results` half cannot be reproduced and the delta can**, which is what
`tests/test_plug_in_frame.py` asserts. The precondition's `wins=2` is a Results table and the
main window; `Results` is an `ij.text.TextWindow`, which is *another* of §1's seven groups and
is still nobody's ticket. So the test derives the gained titles from the reference's own `obs`
term and compares those, rather than pretending to a set it cannot build.

`WindowManager` gained four methods for this: `get_non_image_titles` (`:219-230`), `set_window`
(`:435-441`), `get_window` (`:524-535`) and `get_frame` (`:536-550`), plus the `frontWindow`
field. The protocol a registered window has to carry is now two methods — `get_title()` and
`to_front()` — and `ui/command_finder.CommandFinderWindow` had been registered since #326 with
**no way to be found**, which nothing noticed because `WindowOrganizer.showAll` walks the list
and asks each member for nothing.

Two of the four are divergences worth stating rather than smoothing:

* `getWindow`'s **`getImageWindow(title)` fallback** (`:534`) is absent. ij1 ends by searching
  the open images for one whose title matches and returning its window; `ImagePlus.win` is
  held opaquely here and `WindowManagerState` keeps images rather than image windows, so there
  is no object to return.
* `getFrame` answers a `Dialog` with **a brand-new empty `Frame` titled `"Proxy"`**
  (`:544-548`) — not the dialog and not null, which is ij1 keeping a declared return type
  honest at the cost of handing back an object that is not the window asked for. No input in
  this tree reaches it: nothing here registers a dialog.

## 5. `ij.gui.Line`'s width is stored on `ij.gui.Roi`, and a named absence had it backwards

`ij1/roi.py`'s `set_default_stroke_width` carried this since it was written:

> `Line.setWidth(1)` for a width above 1 (`:1793-1794`) has no counterpart: PyFiji has no
> `ij.gui.Line` class — a line is a `Roi` with `type == LINE` — so `Line.lineWidth` and
> `Line.widthChanged` (`Line.java`'s statics, set together at `setWidth`'s last two lines) do
> not exist here.

**Half of that is wrong at the source.** `lineWidth` is not `Line`'s static — it is
`Roi.java:73`, `protected static int lineWidth = 1`, declared on the superclass. `Line`
contributes the two *accessors* (`Line.java:605-626`) and `widthChanged` (`:21`). So the
absence was never the field; it was the two methods.

That split is why `Roi.setDefaultStrokeWidth` has to **call** `Line.setWidth(1)` instead of
assigning: a subclass's static method is the only public writer of its superclass's protected
field. `src/pyfiji/ij1/line.py` is those two methods, the statement at `Roi.java:1793-1794` is
now made, and its arm stays dormant — the clamp puts the field at 0 from below and only a value
*above 1* takes the branch, so `docs/wayfinder/empty-cells.tsv`'s ruling for that row is
unmoved.

Two readings fell out of transcribing them:

* **`widthChanged` has no reader in ij1 1.54p at all.** `grep -rn widthChanged build/ij1src/`
  finds exactly two sites, the declaration and `setWidth`'s last line. It is a write-only
  static in the original, not one PyFiji has failed to reach.
* **`Line.setWidth`'s upper clamp is not a constant.** 500 is the floor of the ceiling: above
  it, ij1 asks the front image for its width and height and raises the cap to the larger
  (`:615-622`). So the same call with the same argument answers differently depending on what
  is in front, and it does so without erroring — which is reachable from this row's own text
  field, since that path is unbounded by the slider's 300.

## 6. A live widget over a dead branch, and a stroke colour with nowhere to go

`LineWidthAdjuster`'s window is a scrollbar, a four-column text field and a *Spline fit*
checkbox. Two of the three work; the third cannot be ticked, and the reason is one absence
asked twice.

`isSplineFit` (`:144-151`) and `itemStateChanged` (`:184-209`) both guard on
`roi instanceof PolygonRoi`, and **PyFiji has no `ij.gui.PolygonRoi`**: ADR 0007 §6 makes a
polygon a `Roi` whose vertices are `xs`/`ys`, so there is no subclass for `instanceof` to match
and no `isSplineFit()`, `fitSpline()` or `removeSplineFit()` to delegate to.
`line_width_adjuster.is_polygon_roi` is that one answer written once, so the two callers cannot
drift apart. The observable is one ij1 itself produces — a user with a rectangle selected sees
the box snap back — and the *reason* is this port's, which is why both are stated: they come
apart the day a `PolygonRoi` exists.

`Roi.updateWideLine` (`Roi.java:2045-2054`) is three statements of four. The fourth gives a
selection that has no colour of its own a **translucent** copy of the ROI colour — alpha 77 of
255, so a band twenty pixels wide still shows the pixels beneath it. `Roi.stroke_color` here is
a three-tuple and `ui/painter.py` has no alpha channel for a stroke, so there is nowhere to put
the 77. Assigning the opaque colour instead would hide the pixels the widget exists to let you
see, which is the wrong half of the divergence to take, so the arm assigns **nothing** and the
selection keeps `stroke_color is None` — which `Roi.color()` already answers with the ROI
colour. Same hue, wrong opacity, and no colour written into a blob the user never chose.

## 7. Two orders reversed, and why neither is observable

**ij1 builds the frame before it tests its own singleton.** `LineWidthAdjuster.java:30` is
`super("Line Width")` and `:31-34` is `if (instance!=null) {toFront; return;}`, so a second
click builds a whole `java.awt.Frame` and abandons it. `ij1/line_width_adjuster.run` tests
first. The divergence is checkable rather than arguable: the abandoned frame is never shown,
never registered and never titled on screen, and `command-effects.tsv` drives each row once per
specimen so no cell distinguishes the two orders.

**`show()` moved out of the constructor.** `:79` shows the window; here `ui/main_window.
_build_plug_in_frame` does, because `tests/conftest.py`'s rule is that nothing in the suite
paints on anybody's desktop. What the constructor keeps is everything ij1 does *before* `:79`,
and that includes `WindowManager.addWindow` at `:35` — so a window built and not shown is
already registered, and `get_non_image_titles()` answers with it. That is ij1's own order, and
it is why the committed cell is gradeable with no screen at all.

## 8. What this leaves behind

* **Six refusal sentences now point at a class that is transcribed.** `Commands...`,
  `Curve Fitting...`, `Monitor Memory...`, `ROI Manager...`, `Record...` and
  `Synchronize Windows` each read *"a non-image top-level window for
  `ij.plugin.frame.PlugInFrame`, which this class's constructor is"*, and after this ticket the
  frame is there while the subclass's window is not. `claim_audit` says so by putting
  `ij.plugin.frame.PlugInFrame` into its declared residue, which `tests/test_claim_audit.py`
  records with the reason. Re-pointing the six at their own class is six edits with a real
  blast radius — `test_command_registry.py`'s `sources` set would lose `PlugInFrame.java` and
  gain up to six files — and it is not done here.
* **The frame has no icon**, because the application has none. §2.
* **`Prefs.getLocation` / `Prefs.saveLocation` do not exist in this port**, so the window is
  centred on every open and remembers nothing. It costs this row's cell nothing —
  `docs/wayfinder/ij-prefs-fixture.txt` carries no `.line.loc` line, because Fiji has never
  reached `LineWidthAdjuster.java:158` on that desktop either — and it is where
  `Monitor Memory...`'s cell, which records `prefs=(+.memory.loc=…)` and no window, would
  disagree.
* **`updateRoi`'s second half is unreachable and it is a property of `Roi`.**
  `:133`'s `previousRoi.getImageID()` reads a private `imageID` that only `Roi.clone()` writes
  (`Roi.java:849`); ADR 0007 §6 gives PyFiji's `Roi` no image identity, so `:134`'s
  `if (id>=0) return;` is where every call ends. Building it means giving `Roi` an image
  identity, which is an ADR and not a row.
* **`Menus.insertWindowMenuItem`** (`WindowManager.java:300`) is still named and absent where
  `add_window` names it, so a registered window is reachable by `Window ▸ Show All` and has no
  row of its own — unchanged by this ticket and unchanged since #326.

## Addendum, #451: a group whose labels outnumber its windows

§1's reading to carry forward is *"the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as
each window class lands, and a fall of a different size means a sentence was pointing at the
wrong class"*. [#451](https://github.com/aseeber/PyFiji/issues/451) puts three labels into the
`ij.plugin.frame.PlugInDialog` group at once — `Image ▸ Adjust ▸ Brightness/Contrast...`,
`Window/Level...` and `Color Balance...` — and the prediction needs one qualification rather
than a correction.

**The group is now 5 labels over 3 classes.** All three arriving rows are
`ij.plugin.frame.ContrastAdjuster` at three arguments, and its `run(String)` re-titles a
`java.awt.Dialog` that its own constructor already built (`ContrastAdjuster.java:63-75`), so
they are three menu rows of **one window**. The fall when `PlugInDialog` lands is still the
group's size, which is what §1's test needs; what is no longer true is the implicature that a
group's size is a count of windows PyFiji would have to draw.

**Nothing about the prediction's failure mode changes.** A fall of a different size still means
a sentence pointed at the wrong class — the derivation is `tests/test_plug_in_frame.py`'s
`WINDOW_CLASSES`, and it groups by the class a sentence names, which these three name
identically and correctly.

**Two other numbers move with it, and both are #406's own signature read forwards.** The entry
goes 28 → 31 and `tests/test_macros_rows.py`'s narrower count — labels whose sentence cites a
constructor's `super(` — goes 8 → 11. §1 says building a window class frees the labels that
named it and no others; the pair moving *in step* is the same claim in the arrival direction,
because a sentence that stops at a superclass's call moves both counts and a sentence that
stops at a constructor call moves only the wider one. Every arrival since #406 — #319, #333,
#338, #356 — moved the wider one alone. These three are the first to move both, and
`ij.plugin.frame.PlugInFrame`'s six are unmoved for the fifth landing running.

## Addendum, #330: the class backs nine rows and the refusal census sees six

[#330](https://github.com/aseeber/PyFiji/issues/330) builds `Edit ▸ Paste Control...`,
`ij.plugin.frame.PasteController` — the **second** row in this port to run on
`ui/plug_in_frame.PlugInFrame`, after `Image ▸ Adjust ▸ Line Width... `. It takes no reference,
launches no Fiji and adds no vocabulary; the modules are `src/pyfiji/ij1/paste_controller.py`
and `src/pyfiji/ui/paste_controller.py`, with three declarations added to `ij1/roi.py`, and the
evidence is `tests/test_paste_controller.py`.

| | before | after |
| --- | --- | --- |
| rows under `Edit`, submenus included, that run | 13 of 56 | **14 of 56** |
| mechanism queue, labels | 124 | **124**; `a non-image top-level window` **31, unmoved** |
| ij1-backed `PlugInFrame` rows still `NotBuilt` | 1 | **0** |
| new mechanism names | — | **0** |
| purpose-built references taken | — | **0** |
| committed cells asserted | — | **2** — one row × two specimens, agreeing first run |
| backlog rows | 193 | **192** |
| `port_barrier` modules / refusing defs / whole-body | 220 / 264 / 84 | **222 / 264 / 84** |

### The finding: two censuses of one class, and neither is wrong

§1 derives the queue's largest entry by asking each **refusal sentence** which window class it
names, and puts `ij.plugin.frame.PlugInFrame` at six labels.
`tests/test_paste_controller.py` §6 derives the same class from `command-inventory.tsv`
instead — every row of the team's menu whose backing class is an ij1 class extending
`PlugInFrame` — and gets **nine**:

| the row | what the refusal census sees |
| --- | --- |
| `Commands...`, `Curve Fitting...`, `Monitor Memory...`, `ROI Manager...`, `Record...`, `Synchronize Windows` | six sentences naming the class |
| `Image ▸ Adjust ▸ Line Width... ` | nothing — #406 built it |
| `Image ▸ Adjust ▸ Color Threshold...` | nothing — the row runs, and its sentence fires only on an RGB arm the reference never takes |
| `Edit ▸ Paste Control...` | nothing — **there was no module to write a sentence** |

So the queue's six is the right answer to *how many labels are waiting on this class* and the
wrong one to *how many rows the class backs*, and the difference is three rows invisible for
three different reasons. That is not a defect in `live_refusals`: a census taken off the prose
of the rows that stopped somewhere can only see the rows that stopped. **The correction is to
derive the population from the inventory**, which is what §6 does and what any future *"this
mechanism answers N labels"* should do before quoting the queue.

§1's prediction — *"the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1"* — is untouched,
and this addendum is the reason to read it narrowly: it is a prediction about the **queue** and
it was never a statement about the class. #451's addendum qualified the same sentence from the
window side (5 labels over 3 windows); this one qualifies it from the row side.

### What this row is, above the window

The whole class is 85 lines: a `Label`, a fourteen-item `Choice`, and one assignment to
`ij.gui.Roi`'s paste-mode static. `command-effects.tsv:96` records one window gained, titled
`Paste Control`, on both specimens — the same narrow cell `Line Width... ` has, and gradeable
for the same reason.

**`:46`'s `Roi.setPasteMode(Blitter.COPY)` is the one statement the cell cannot see, and it is
dead on the first open of the window in a session.** `Roi.java:72` starts the field at
`Blitter.COPY` and `Roi.java:2163` is `if (transferMode==pasteMode) return;`, so the
constructor's only statement about the model does nothing at all until a user has picked
*Blend* and closed the window. Two consequences follow from one guard fourteen lines above it:
a second click while the window is up returns at `:20` and **does not** reset the mode, and a
close-then-reopen does. Neither is visible in any committed cell, which is why
`tests/test_paste_controller.py` §4 asserts them against the source and says so.

**The widget is never seeded from the model.** `:43` is `pasteMode.select("Copy")`, a string
literal, where `LineWidthAdjuster.java:56` seeds its text field from `Line.getWidth()`. Two
`PlugInFrame` rows, two directions, and this one silently loses the user's setting on reopen.

### Three smaller readings

* **The mechanism is a window, not a window plus a thread.** `ui/line_width_adjuster.py` spends
  half its length on a `Runnable` worker because a slider dragged across 300 values would run
  300 `updateWideLine`s on the event thread. `PasteController` implements `ItemListener` and
  nothing else (`:10`). So the two rows that now run on this frame are the two ends of what a
  `PlugInFrame` subclass costs, and the second one is what makes that claim measurable.
* **`ij.gui.Roi.pasteMode` is write-only here and that is finished work.** ij1's two readers are
  `Roi.endPaste` (`:1762`) and `ImagePlus.paste` (`ImagePlus.java:2972`), both on the clipboard
  path, and `Edit ▸ Paste` does not run in this port. `ij1/options.py`'s ruling — *writing the
  value ij1 writes is the row's job, and having a reader for it is the other row's job* — is
  the fourth time `ij1/roi.py` has had to make it. The instance `Roi.getPasteMode()` is **not**
  transcribed, because it answers `NOT_PASTING` unless the selection holds a clipboard;
  `ij1/image_plus.trim_processor` already names that absence from the other side.
* **This window is the only menu door to `Blitter.COPY_TRANSPARENT`.**
  `ij1/blitter.MODES_NOT_REACHED` pins `COPY_INVERTED` and `COPY_TRANSPARENT` as the two modes
  `ImageCalculator.getBlitterMode` never returns. Item 3 of this `Choice` returns one of them,
  so that pin is a claim about `Image ▸ Calculator...` and not about the port — and
  `COPY_INVERTED` is the one of `Blitter`'s fifteen modes no menu row in this tree can select.

### What this leaves behind

* **`IJ.register` is reached by two rows now, and `ij1/ij.py` said one.** Its docstring read
  *"`Add Specified Noise...` is the only row in the menu that makes the call"*;
  `PasteController.java:24` is the second. Corrected, and the sites are now derived out of
  `git ls-files` by `tests/test_paste_controller.py` §7 rather than named, so the third row to
  make the call moves a number instead of stranding another sentence.
* **The six refusing labels are unmoved for the sixth landing running.** §1's *"the queue's
  largest entry grows where the built class is not"* holds again — this row was never in the
  entry to leave it.
* **`Prefs`' location family is still absent and this row does not want it.**
  `PasteController` declares no `LOC_KEY` and its `close()` is two statements, so the excuse
  `ij1/line_width_adjuster.py` has to make for an empty `prefs=` cell is one this row does not
  need. `Monitor Memory...`'s cell is still where that absence would show.
* **The frame still has no icon**, because the application has none. §2, unchanged.

## Addendum, #495: the prediction fires, and the wrong sentence was a cell away all along

§1's reading to carry forward is *"the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as
each window class lands, and a fall of a different size means a sentence was pointing at the
wrong class"*. [#495](https://github.com/aseeber/PyFiji/issues/495) builds
`ij.plugin.frame.Editor`, the **8** at the head of that list and the largest group there has
ever been under this entry — 8 when §1 was written, 9 after #356, **10** after #333.

The class's group falls **10 → 1**, the entry falls **31 → 23** and the queue falls
**133 → 126**. Three populations, three numbers, and no landing under this entry has moved them
by three different amounts before:

* **The fall of nine is what #483's corrected rule predicts, exactly.** That rule is *a
  group's size is an upper bound on the fall, and the fall is the number of its sentences that
  name the class and nothing else*, and the one that stays is the only one whose sentence names
  a second **class** — `Text...`, which also names `ij.text.TextWindow` and needed
  `TextPanel.saveAs` and `Editor.saveAs` behind both. This is the rule's first test on a group
  in double figures and it needed no amendment.
* **Two of the nine did not run, and the second of the two is §1's own prediction firing.**
  `Startup Macros...` named `ij.plugin.frame.Editor` and its committed cell
  (`command-effects.tsv:378`) is `OK` with `after = -`: **no window entered the registry at
  all**, because ij1-patcher's `openInEditor` hook diverts `IJ.open` above
  `Opener.java:139-141`. It is re-filed onto Fiji's Script Editor, which this entry's own
  pattern matches, so it leaves the group and stays in the entry.
  `Interactive Interpreter...` named the class too and leaves the **entry**, onto
  `ij.macro.Interpreter`: `SimpleCommands.openInteractiveModeEditor` is three statements and
  all three now run, so what stops the row is `create:346-347` routing `INTERACTIVE_NAME` into
  the interpreter.

So §1's prediction and #483's correction are not competitors: the correction says *which of a
group's members a landing can free*, and the prediction says *what a residual discrepancy
means*. Both were right here and they explain different halves of one landing.

**The operational lesson is cheaper than either, and it comes in two halves because the two
wrong sentences were wrong in two different ways.**

A refusal sentence says what a row is waiting for, and there are two independent things it can
be wrong about. It can name a window the row never opens — nothing in this repo compares a
sentence with its row's cell, and `docs/wayfinder/empty-cells.tsv` is already a list of every
row whose cell moved nothing, which is where that comparison is cheapest. Or it can name
something the port already has — `claim_audit.names_pyfiji_transcribes` asks exactly that, and
`tests/test_simple_commands.py` is the only module in the tree that asks it over its *whole*
table rather than over its row-keyed half.

**Neither instrument could have found the other's case.** `Interactive Interpreter...`' window
really does open, so no cell would have disagreed; `Startup Macros...`' sentence named a class
PyFiji did not have, so no transcription ratchet would have. Whoever builds the fourth of the
seven should run both over their own group before they build, not after.

`docs/wayfinder/editor-window.md` is the write-up.

## Addendum, #547: the group of six is three, and the class never had to be re-pointed

[#547](https://github.com/aseeber/PyFiji/issues/547) builds
`ij.plugin.frame.SyncWindows` — the **fifth** row in this port to run on
`ui/plug_in_frame.PlugInFrame`, after `Line Width... `, `Paste Control...`, `ROI Manager...`
and `Commands...`.

§8's bullet beginning *"Six refusal sentences now point at a class that is transcribed"* is
what this addendum is about. It went on: *"re-pointing the six at their own class is six edits
with a real blast radius … and it is not done here"*. It is three now, and **not one of the six was ever re-pointed**: `ROI Manager...` left with
#537, `Commands...` with #535 and `Synchronize Windows` with #547, each because the row landed
and the sentence went with it. `Curve Fitting...`, `Monitor Memory...` and `Record...` are what
is left.

So the work #406 priced at six edits is being paid at zero edits by the rows arriving, and the
blast radius it priced has shrunk the same way: `test_command_registry.py`'s `sources` set has
lost `RoiManager.java` and `SyncWindows.java` without gaining anything, because a sentence that
leaves takes its citation with it. **A refusal that names a class rather than a statement goes
stale the day the class lands** (#549's rule) — and the complement, which these three landings
measure, is that a refusal naming its own class's `super(title)` is retired by building that
class and by nothing else. It is the one shape of imprecision that fixes itself.

`claim_audit`'s residue keeps `ij.plugin.frame.PlugInFrame` through all three, because a
residue member is held alive by **any** live sentence naming the class. Halving the census
moves nothing in that frozenset, which is the difference between a census and a set and is why
`tests/test_claim_audit.py` carries both.

**#406's own prediction, re-read a fourth time.** It said the entry *"will fall in groups of 8,
6, 3, 2, 2, 2 and 1"*. The `PlugInFrame` group has now fallen by **one, three times running** —
#537, #535 and #547 — and the three bodies were 2,987, 192 and 1,208 lines of Java. So the
prediction's error is settled: it assumed a window *class* would be paid at once, and the group
is coming off one subclass **body** at a time, at a rate that has nothing to do with how large
the body is. `tests/test_paste_controller.py` is where that census lives and it reads 3 now.

## Addendum, #555: the `PlugInDialog` group is empty, and it came off in two pieces

[#555](https://github.com/aseeber/PyFiji/issues/555) builds
`ij.plugin.frame.ThresholdAdjuster` and `Image ▸ Adjust ▸ Threshold...` runs. §1's table
listed `ij.plugin.frame.PlugInDialog` at **2**; by [#451](https://github.com/aseeber/PyFiji/issues/451)
it had grown to 4, [#554](https://github.com/aseeber/PyFiji/issues/554) took three of them and
this takes the fourth. The group is **0** and the entry is six window classes rather than
seven.

**A group here cannot be emptied, only removed**, and that is forced rather than stylistic:
`tests/test_plug_in_frame.py`'s `WINDOW_CLASSES` is checked against a `grouped` dict built
from the sentences that survive, so a class no sentence names has no key and a zero would fail
the comparison. The table is a census of *what is still in the way* and not a ledger of what
ever was.

**The prediction's unit is a class and this class fired twice.** §1 says the entry *"will fall
in groups of 8, 6, 3, 2, 2, 2 and 1 as each window class lands"* and that a different size
means a sentence was wrong. No sentence was wrong on either landing: all four labels named
`PlugInDialog` correctly, `ui/plug_in_dialog.PlugInDialog` is what both landings used, and the
group came off **3 + 1** rather than 4. #554's addendum settled the *class versus label* half
of this; what #555 adds is that a class can be paid in instalments, because what lands is a
**body** (#547's reading) and one `PlugInDialog` subclass is not the next one. The prediction
has no column for a group that fires twice, and `PlugInDialog` is the only member of §1's table
that has ever done it — which is also the only member whose class-unit and label-unit never
coincided.

**The other direction is the one worth watching next.** Three of the six surviving classes have
now each been paid, in whole or in part, by a ticket that named the class in its title. The two
that have not — `ControlPanel`'s Swing `TreePanel` and `ij.plugin.Text` — are one and two
labels, so §1's remaining prediction is a fall of 8, 3, 2, 2 and 1 across five classes, with
`ij.plugin.frame.Editor`'s 8 the only group large enough for the instalment shape to show up
again.
