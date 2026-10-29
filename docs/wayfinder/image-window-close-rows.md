# `ij.gui.ImageWindow.close` — four rows, three landed, and a lock that was called inert

[#501](https://github.com/aseeber/PyFiji/issues/501). `File ▸ Close`, `File ▸ Close All`,
`Image ▸ Stacks ▸ Stack to Images` and `Image ▸ Hyperstacks ▸ Stack to Hyperstack...` were
the four labels behind one mechanism-queue entry, filed there by three different tickets
(#305, #317, #388) from three different files without knowing about each other. Building the
method freed **two**; the third needed seventy more lines of its own class, which this ticket
also wrote; the fourth needs a different member of the same class and is re-filed.

No Fiji was launched, no lock was taken, no reference was recorded. Every figure below comes
off `docs/wayfinder/command-effects.tsv`, the pinned 1.54p tree, or a tool in `tools/`.

The modules are `src/pyfiji/ij1/image_window.py`, `src/pyfiji/ui/image_window.py`,
`src/pyfiji/ij1/image_plus.py`, `src/pyfiji/ij1/commands.py` and
`src/pyfiji/ij1/stack_editor.py`; the evidence is `tests/test_image_window_close.py`.

---

## 1. The save prompt is dead in this port, and ij1's own first disjunct is why

`ImageWindow.close`'s decision is six disjuncts on one line (`ImageWindow.java:426`):

    if (ij==null || ij.quittingViaMacro() || IJ.getApplet()!=null
            || Interpreter.isBatchMode() || IJ.macroRunning() || virtual)
        changes = false;

`IJ.getInstance()` is null in PyFiji — `ij1/commands.py` gives that reading for `File ▸ Quit`
— and [#493](https://github.com/aseeber/PyFiji/issues/493) ruled that `ij!=null` read as one
conjunct of a **save prompt** is the reading this port answers in the negative, because it
has no `YesNoCancelDialog` form to draw. So the leading disjunct is true at every call site
and the `YesNoCancelDialog` at `:438` is **unreachable rather than unbuilt** —
`ij1/analyzer.reset_counter`'s arrangement, one class over, on the same dialog.

> **THE REASON WENT STALE AND THE RULING DID NOT**
> ([#620](https://github.com/aseeber/PyFiji/issues/620), 2026-10-29). The form is built.
> #493's ruling stands unchanged, because what `ij!=null` asks at `:426` is whether there
> is an `ij.ImageJ` instance and this port has none whatever it can draw — `ij.get_directory`'s
> case, where the constant is the ruling and the sentence under it is the reason. What is
> still absent at `:438-445` is the **cancel**: ij1's `close()` returns `false` and every
> caller up the stack tests it, where `ui/image_window`'s Qt `closeEvent` has no return
> value and nothing here reads one. `image_window.raise_save_prompt` is re-filed onto that.

That is not a convenience. It is the difference between asking a user and discarding their
work, so the arm is written as a refusal (`image_window.raise_save_prompt`) rather than as a
silence, and the constant that decides it has a name (`image_window.HAS_APPLICATION`) so the
day an `ij.ImageJ` object exists it is one edit and the refusal fires.

**And #305's reading of the same line survived the landing inverted.** That ticket said
`File ▸ Close` *needs* the save prompt and `File ▸ Close All` provably cannot reach it
(`Commands.java:124-125` clears `changes` before every close). The second half is still true
and is asserted from ij1's source. The first half is not: neither row reaches the prompt,
because the disjunct above fires for both. Two sentences that were right about the method and
wrong about which of its statements each row stops at — #495's *"a refusal sentence is
evidence about the sentence"* arriving on an entry whose rows both landed.

## 2. The preference write never happens on a reference row, and the guard says so

`:455-460` writes the window's origin back to `image.loc`, which is the other half of the
round trip `docs/agents/measuring.md` §1 describes — `setLocationAndSize` reads that key at
`:164`, so the last window to close becomes the next one's origin *through the preferences
file*. PyFiji writes no preferences, so `Prefs.saveLocation` is a named absence.

What is transcribed is the **predicate**, `image_window.save_location_reached`, and it is
transcribed because it is the one thing about the absence a test can check:

    if (!IJ.isMacro() && bounds.y<screenHeight/3
        && (bounds.y+bounds.height)<=screenHeight && (bounds.x+bounds.width)<=screenWidth)

`tools/command_effects.js` drives every row through `IJ.run(command, options)`, which sets
`macroRunning` (`IJ.java:324-327`), so `!IJ.isMacro()` is **false for all 424 rows of
`command-effects.tsv`**. The arm PyFiji cannot take is an arm the table never took either,
which is why `File ▸ Close` can land with the write absent rather than refused. Asserted on
the reference's own rectangle — `img.win=1552,121,154,92` passes all three geometric
conjuncts on the 2560x1392 screen the cells were taken on, so the macro flag is the only
thing stopping it.

## 3. The lock in `ImagePlus.hide` was called inert and was not

`ij1/image_plus.hide` had carried this since it was written:

> The lock is transcribed rather than skipped even though nothing here observes it:
> `lockSilently` is the *poll* form (`:193-195`), so the pair is a no-op net of itself.

It came due the moment `ImagePlus.flush` existed. `ImageWindow.close` ends in `imp.flush()`
(`ImageWindow.java:462-463`) and `flush` returns on its first line when the image is
**locked** (`ImagePlus.java:2488`). So `hide()`'s `lockSilently` at `:462` is the whole
reason a hidden image survives being hidden — without it, `hide()` and `close()` would be the
same destruction and `Concatenator.createHypervol`'s `:187` would empty every source it
consumed. The pair *is* a no-op net of itself for the lock, and not for what happens between
the two halves, which is what a poll-form lock is for.

**`StackEditor.convertStackToImages` is the same span from the other side**, and it has a
consequence nobody had written down. It locks at `:250` and unlocks at `:309`, *after* the
`win.close()` at `:306` — so the flush that close reaches finds a locked image and returns.
The source is therefore **never flushed at all**: the method ends with an `ImagePlus` that is
off `WindowManager`'s list, holding a *closed* window, and still carrying its overlay, its
ROI and its pixels. `File ▸ Close` is the contrast, since an unlocked image reaching the same
statement is emptied by it. One method's lock span is the whole difference between two rows
that call the same close.

A port that unlocked before closing — the natural Python ordering — would have run the flush.
In ij1 that nulls the stack's slice slots the seventeen new images were handed
(`ImagePlus.java:2492-2497`); ADR 0007 gives each of them its own array, so the consequence
here is smaller and the statement order is ij1's regardless.

## 4. What `flush` can and cannot be under ADR 0007

`ImagePlus.flush` (`:2486-2510`) nulls nine fields. Five have counterparts and are
transcribed: `roi`, `properties`, `overlay`, `win`, and `stack` through `setStackNull`. Four
do not, and they are **four names for two things this port has one of**: `ip`, `img`, the
stack's slice arrays and `stack` itself are all the plane source here. ij1 can null the
pixels and keep `getWidth()` answering because width and height are separate `int` fields
(`ImagePlus.java:70-71`); nulling `planes` would take the dimensions with it, which is *more*
destruction than ij1 performs. So the plane source stands and the divergence is stated: a
flushed `ImagePlus` still answers `processor()` here and throws in ij1. Nothing observes it —
every caller of `close()` in this tree drops the image on the next statement.

`ignoreFlush` is the other half of `:2488`'s guard and is **not** transcribed, for a reason
`ij1/channel_splitter.py` already ruled on: ADR 0007 gives every plane its own array, so the
two statements `setIgnoreFlush` exists to defend are exactly the two with no counterpart.
Its two writers in ij1 are `ChannelSplitter.java:20` and `Commands.save:62-64`; neither has
anything to protect here.

## 5. `Commands.close`'s five arms are three in Java and one in Python

    if (win==null || (Interpreter.isBatchMode() && win instanceof ImageWindow))
        closeImage(imp);
    else if (win instanceof PlugInFrame && !"Commands".equals(((PlugInFrame)win).getTitle()))
        ((PlugInFrame)win).close();
    else if (win instanceof PlugInDialog)  ((PlugInDialog)win).close();
    else if (win instanceof TextWindow)    ((TextWindow)win).close();
    else                                   closeImage(imp);

`PlugInFrame.close()`, `PlugInDialog.close()` and `TextWindow.close()` are three unrelated
methods on three classes with no common supertype that declares one — `PlugInFrame extends
Frame`, `PlugInDialog extends Dialog`, `TextWindow extends Frame` — so ij1 needs an
`instanceof` per class purely to have something to cast to. Every registered non-image window
in this port carries `close()` as part of `window_manager.add_window`'s protocol, so **one
call answers all three**. `ij1/text_window.is_text_window`'s ruling generalised.

`:84`'s exception survives the collapse because it is a **title** and not a type: the
`Plugins ▸ Utilities ▸ Commands...` window is `ij.plugin.frame.Commands`, a different class
with the same name, and `File ▸ Close` declines to close that one and closes every other
plugin frame. A window it declines falls past the two arms below to the terminal `else` and
the front **image** goes instead.

**`getActiveWindow` is this field's first reader in the port.** `WindowManager._front_window`
has had writers since [#406](https://github.com/aseeber/PyFiji/issues/406) and its property
said *"nothing in this port reads it yet"*; `Commands.java:81` is what reads it. Two things
followed:

* `WindowManager.java:403`'s `setWindow(null)` had been a named absence and came due —
  without it a closed `Results` window stays the front window and the next `File ▸ Close`
  closes it a second time instead of closing an image.
* **No PyFiji gesture makes an image window the front window**, because
  `ui/image_window.ImageWindow` has no `windowActivated` where ij1's reaches
  `setCurrentWindow` (`ImageWindow.java:600-608`). So `win==null` at `:82` means *no
  non-image window is in front* here where in ij1 it means *nothing is*. Both take
  `closeImage`, so the row's answer is the same and the state that would tell them apart is
  one this port cannot enter — a pre-existing gap this method is the first thing to depend
  on, named rather than left to be rediscovered. It is also what keeps #305's finding true
  that `Interpreter.isBatchMode() && win instanceof ImageWindow` at `:82` decides nothing.

## 6. Three cells, both specimens, whole

| label | line | keys | specimens |
| --- | --- | --- | --- |
| `File ▸ Close` | `command-effects.tsv:67` | 21 | a, b |
| `File ▸ Close All` | `:68` | 28 | a, b |
| `Image ▸ Stacks ▸ Stack to Images` | `:183` | 16 | a, b |

Each compared through `command_survey.observable(...)` against the reference's own
`after_a`/`after_b` string, in the reference's own key order. `Close`'s cell is the sharpest
of the three: twenty-one keys, of which fifteen are the *other* image's — `second` becomes
the front image and every `img.` term switches to it, so a port that removed the window and
left the current image pointing at the closed one would fail fifteen keys at once.

`Close`'s `front=second` arrives here by a different route from ij1's, and the two agree.
ij1's `removeImageWindow` sets `currentWindow = null` when the list is down to one
(`WindowManager.java:420-424`), `removeWindow` then nulls `frontWindow` at `:403`, and
`getActiveImage` falls through to `imageList.get(size-1)` at `:109`. PyFiji's `remove_image`
assigns `_images[-1]` directly, which is that fall-through written once. `Prefs.closingAll`
is a named absence for the same arithmetic: its one reader in ij1 is the branch this port
answers a third way.

## 7. What moved

    runs                   261 -> 264
    backlog                161 -> 158
    mechanism queue        120 -> 117 labels
    MECHANISM_NAMES         43 -> 43   (one retired, one declared)
    mechanism-reach.tsv     43 x 6 both sides, 6 rows out and 6 rows in
    port_barrier       259/295/98 unmoved; built 713 -> 717, refuses 687 -> 693
    silent_arms ROW_EXPOSURE 134 -> 140

`MECHANISM_NAMES` reading the same on both sides is a **one-for-one exchange** and the first
this ledger has had: `ij.gui.ImageWindow.close` left because it was built and
`ij.gui.ImageWindow's replacing constructor` arrived in its place — the same class, a
different member, and the one row of the four the method landing did not free. A landing that
leaves the count unmoved while replacing a name says the mechanism was **mis-scoped** rather
than hiding anything.

`port_barrier`'s three pins are unmoved and that is an **exchange** too, which is #495's
caution (*a census figure that did not move is not evidence that nothing moved*) firing on
the next landing: `ij1/image_window.raise_save_prompt` is a new whole-body refusal and
`stack_editor.convert_stack_to_images` stopped being one, so 295 and 98 each read the same
across a commit that moved a refusal from one module to another.

`silent_arms`' +6 against three freed rows is the *informative* case that ledger had been
waiting for, and it is uninformative for a third reason: five of the six are `ij1/commands.py`
joining the population at all, on **one sentence** — `close_all`'s docstring naming
`Prefs.closingAll` — which brings all ten of that module's rows into the scan, and three of
the five newly exposed have run since #15, #43 and #93. The bound moved because a sentence was
written, not because a row changed state.

## 8. One entry was proposed, derived, and withdrawn by an instrument

`Image ▸ Stacks ▸ Stack to Images` was going to be re-filed under
`StackEditor.convertStackToImages` — the refusing class's own method, which is
`ResultsTable.setDefaultHeadings`' accepted shape. `mechanism_reach --check` refused it. Its
calibration asserts that the **class-level** reading rules *nothing* out, because every site
that table has ever named lives in ij1's giant strongly-connected component; `ij.plugin.
StackEditor` is a leaf plugin nothing calls, so the reading ruled out 419 of 424 rows and the
clause fired.

That is a real property of the vocabulary and it had never been tested from outside the blob:
**a mechanism is something other code reaches, and a row's own plugin class is not one.**
`NeedsMechanism`'s rule against naming the class the reader can see is here has a second
reading in it, one level down — and the row was built instead, which was the better answer
anyway.

## 9. `SEALED_KEEPS` moved for the third time, and for the first time as its clause predicted

The pin's stated clause was *"either `port_barrier` comes to call `ImagePlus.close` a
barrier — which happens the day `ij.gui.ImageWindow.close` is built — or the row runs. Both
retire this pair."* Both happened at once, which the sentence had offered as alternatives.

The successor is `Image ▸ Overlay ▸ Add Selection...` and `ij.gui.RoiProperties`: the witness
is `OverlayCommands.run > OverlayCommands.addSelection:28 > RoiProperties.showDialog:139`,
`addSelection` is transcribed and still refuses, and the site is one hop past it inside a
class this port has no line of. `Overlay Options...` — the label the *queue* files under that
mechanism — was tried first and rejected, which is a fourth rejection reason after `Gif...`'s
dispatcher node and `Close`'s second route: its witness runs through a method `transcribed`
does not seal on, so the fixture would be green under the defect. **Being the mechanism's own
row is not the property.**

## 10. Loose ends

* ~~`Image ▸ Hyperstacks ▸ Stack to Hyperstack...` is the one label left~~ — **it ran at
  [#580](https://github.com/aseeber/PyFiji/issues/580)**, one ticket later, and the entry it
  was re-filed onto retired with it as the shortest-lived member `MECHANISM_NAMES` has had.
  What it waited on was twenty-five statements of `ImageWindow.java:107-131` of which the
  close is one: a second window built over a live `ImagePlus`, inheriting the canvas or
  re-fitting it, taking the outgoing window's location, packing and showing *before*
  registering, and saving and restoring `changes` around the close so the window being
  destroyed cannot prompt.

  **Twenty-five was two too many as a price on this port, and that is the correction worth
  keeping.** `:110-111` — the arm that inherits the canvas — is selected by a caller passing
  an `ImageCanvas`, and ij1's only four are `ij.plugin.Converter`'s (`:62`, `:65`, `:68`,
  `:71`), named absent since #353. Neither of this row's call sites is one of them, so the
  arm has no door here and is named rather than built: twenty-three paid, two named. A
  refusal's statement *count* is no better a price than #571 found its statement *number* to
  be, and this entry is where the count was written down. `docs/wayfinder/hyperstack-rows.md`
  §10 is the landing.
* `ui/image_window.ImageWindow.closeEvent` takes ij1's `if (ij!=null)` arm where ij1 running
  headless takes the `else`, and the reason is the other reading of the same test: PyFiji has
  a `File ▸ Close` row that runs, so routing the title-bar X through it is what keeps one
  close rather than two. It is the only place in this ticket where `ij!=null` means something
  other than what it means at `:426`.
* `ImageWindow.close`'s `:447-450` zeroes the cascade's `xloc`/`yloc` when the window count
  reaches zero. `image_window.WindowCascade` holds those two here and is not reachable from a
  window, so the statement is named rather than wired — a window that reset a cascade it does
  not hold would be reaching past the seam #295 drew.
