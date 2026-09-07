# The reference for `Window ▸ Cascade` and `Window ▸ Tile` was already committed

[#326](https://github.com/aseeber/PyFiji/issues/326): the four rows `ij.plugin.WindowOrganizer`
backs, and what it cost to build them. The transcription and its reasoning live in
`src/pyfiji/ij1/window_organizer.py`, which owns them. This document is the part the module
cannot hold — **what the ticket owed, where the payment came from, and the one thing the join
says that neither asset said alone.**

Four rows, four run, no mechanism named, and no residue. Backlog 297 → 293, undischarged
240 → 236, tickets 92 → 91.

## 1. What was owed, and why no launch was taken

The generated body says it plainly:

> **1 purpose-built reference.** At the specimen-dependent tier a row's evidence is a
> measurement, and ADR 0014:141 makes that reference per class.

`Cascade` and `Tile` are that tier. `Show All` and `Main Window [enter]` are invariant and owe
nothing. So the ticket owed one measurement of *where two windows end up*, and the ten
row-building tickets [#86](https://github.com/aseeber/PyFiji/issues/86)–[#95](https://github.com/aseeber/PyFiji/issues/95)
took theirs under `jjs -cp ij-1.54p.jar` with no launch and no human.

**This class's reference cannot be taken that way**, and the reason is in its own first line: it
moves `java.awt.Window`s. A `jjs` script that measured `tileWindows` would have to open real
frames on somebody's screen, which is the `desktop` lock by `tools/fiji_locks.py --census`'s own
definition and not a thing an unattended loop may take. That is not true of any of the ten rows
#86–#95 measured, every one of which is pixels or a file; whether it is true of any *other*
unbuilt class is not claimed here, because nothing in the tree derives it.

It did not have to. **The measurement exists and has since [#43](https://github.com/aseeber/PyFiji/issues/43).**

## 2. The two assets, and the field neither of them carries

`docs/wayfinder/command-effects.tsv:415-416`, both specimen arms, `img.win` before and after:

| row | arm a (64x64x17, 8-bit) | arm b (96x64x16, 16-bit) |
| --- | --- | --- |
| `Cascade` | `1564,137,170,146` → `12,118,170,146` | `1564,137,154,146` → `12,118,154,146` |
| `Tile` | `1564,137,170,146` → `168,94,170,146` | `1564,137,154,146` → `160,94,154,146` |

`img.win` is the **current** image's window and there is no key for any other. The harness had
two windows open (`nimg=2; titles=second|s.tif`), and `tileWindows` divides by `nPics` — so the
tile width depends on a frame the reference never recorded, and the cell alone cannot be
reproduced.

`tools/command_effects.js:2197-2199` names the missing window:

```js
// The second window first, so the specimen ends up frontmost and current.
var second = new ImagePlus("second", new ByteProcessor(16, 16));
second.show();
```

and `image_window.frame_size` — #43's derivation, built so `img.win` could be checked against
arithmetic rather than against a copied string — answers `frame_size(16, 16, 1.0) == (154, 92)`.

## 3. The join, and why it is a measurement rather than a fit

Two windows, `second` first: 154 wide and 170 (arm a) or 154 (arm b).

**Cascade.** `x` starts at `XSTART=4`, `y` at `YSTART=94`, and each window steps by
`(XOFFSET, YOFFSET) = (8, 24)`. The second window lands at `(12, 118)`. Both arms, and the
specimen's own width never enters — which is why the two arms record the same origin over
different frames.

**Tile.** `tileWidth` is the truncated *average* frame width and `hloc` steps by
`tileWidth + GAP`:

| arm | frames | average | `XSTART + average + GAP` | recorded |
| --- | --- | --- | --- | --- |
| a | 154, 170 | 162 | **168** | `168,94` |
| b | 154, 154 | 154 | **160** | `160,94` |

Both exact. And the derivation is not fitted to the answer, which is the half worth stating:
`154` comes out of a function written for a different ticket, against a window this table never
measured, and it lands two different recorded x-coordinates from two different averages. A
single arm could be a coincidence of one addition; two arms whose specimens differ by 16 px and
whose answers differ by 8 cannot be.

The zoom-out loop is measured too, by *not* firing: `170*0.85` is 144.5 against a tile of 162,
and the cells record `img.mag=1` after both rows. **A window is only shrunk when it is more than
18% wider than its share**, and neither of these was.

`tests/test_window_organizer.py::test_the_measured_cell_is_where_the_arithmetic_puts_the_window`
is the join, parameterised over the four cells.

## 4. `toFront` is outside the JVM, and three of the four rows moved a key anyway

`docs/wayfinder/empty-cells.tsv`'s row for `Main Window [enter]` is
[#172](https://github.com/aseeber/PyFiji/issues/172)'s and its `sub` is `outside the JVM`: the
whole body of `showImageJ` is `ij.toFront()` (`WindowOrganizer.java:165-169`), the row was
driven twice per arm with the main window genuinely behind the specimen, and every in-JVM
accessor read identically before and after — `getActiveWindow()`, `getFocusedWindow()`,
per-window `isVisible`/`isShowing`/`isActive`/`isFocused`, and the `getWindows()` array's length
*and its order*.

The three sibling rows call the same method and their cells are not empty. **The difference is
the target, not the call.**

| row | what it raises | recorded |
| --- | --- | --- |
| `Main Window [enter]` | the `ImageJ` frame | nothing |
| `Show All` | every image window, then registered windows, then the frame | `undo=1>0` |
| `Cascade` | each image window it moves | `undo=1>0`, `img.win` |
| `Tile` | each image window it moves | `undo=1>0`, `img.win` |

An image window that gains focus runs `ImageWindow.windowActivated` into
`WindowManager.setCurrentWindow` (`ImageWindow.java:602-610`), whose `WindowManager.java:48`
is `Undo.reset()`.
So `Show All`'s **only** observable is the undo slot emptying, and it is not the raise: it is
AWT's focus event rebounding into ij1 through a listener `WindowOrganizer` never mentions. The
one row whose `toFront` targets a frame with no such listener is the one row that recorded
nothing.

**PyFiji does not reproduce that key**, and the module says why in as many words: closing it
means a `focusInEvent` on the image window with `setCurrentWindow`'s whole guard list behind it,
which every row that raises a window would inherit at once. It is a window-activation seam and
not this class's behaviour.

## 5. What the class cost: two seams, three protocol methods, one `Vector`

Nothing here is a mechanism name and nothing here is new architecture.

* **`gui.max_window_bounds`** — `GUI.getMaxWindowBounds(IJ.getInstance())`, installed by
  `ui/main_window`. `Cascade` and `Tile` are the first rows that need the work area **before**
  they have a window to ask; every earlier reader had one.
* **`imagej.to_front`** — `IJ.getInstance().toFront()`, collapsed into the one call anybody
  makes of it. The `ij!=null` arm is the unset listener.
* **`set_location`, `to_front`, `set_extended_state`** on both implementations of #295's window
  protocol, taking it from nine methods to twelve. All three are `java.awt` and not
  `ImageWindow`, which is why none has a line number in ij1's own file.
* **`WindowManager`'s `nonImageList`** — `add_window`, `remove_window`,
  `get_all_non_image_windows`. This is the half of ij1's `addWindow(Window)` that is a `Vector`;
  the other half is `Menus.insertWindowMenuItem`, and behind *that* is **a non-image top-level
  window**, the mechanism thirteen rows wait on. Building a list does not build a window class,
  and none of those thirteen moved.

`ui/command_finder.CommandFinderWindow` is the one window this port registers, from `showEvent`
and not from its constructor — which is ij1's own distinction: the anonymous `JFrame` at
`CommandFinder.java:476-481` overrides `setVisible` for exactly that line.

### The `Vector` moved ten rows in `mechanism-reach.tsv`, and every one of them is a frame

`docs/wayfinder/mechanism-reach.tsv` was re-derived and **every `sealed` row moved by exactly
ten in the same direction**, for all twenty mechanisms: 357 reaching and 65 ruled out becomes
347 and 75, against an unchanged population of 422. `calibrate`'s own docstring says this is the
reading that does that — *"it asks what PyFiji has built, so its number moves every time the
port lands a module"* — and it is computed rather than pinned for exactly this reason.

The ten are named, and the uniformity is the reason they are worth naming: they are the same ten
for every mechanism, because they now stop before reaching any of them.

| the ten rows that stopped reaching | class |
| --- | --- |
| `Channels Tool...` | `ij.plugin.frame.Channels` |
| `Color Picker...` | `ij.plugin.frame.ColorPicker` |
| `Color Threshold...` | `ij.plugin.frame.ColorThresholder` |
| `Commands...` | `ij.plugin.frame.Commands` |
| `Curve Fitting...` | `ij.plugin.frame.Fitter` |
| `Line Width... ` | `ij.plugin.frame.LineWidthAdjuster` |
| `Monitor Memory...` | `ij.plugin.frame.MemoryMonitor` |
| `Paste Control...` | `ij.plugin.frame.PasteController` |
| `Synchronize Windows` | `ij.plugin.frame.SyncWindows` |
| `Threads` | `ij.plugin.ThreadLister` |

Nine of the ten are `PlugInFrame` subclasses and each calls `WindowManager.addWindow(this)`
**in its own constructor** — `Channels.java:59` is one, and all nine have exactly one such call.
`PlugInFrame` itself does not: its constructor adds listeners and an icon (`:12-25`) and leaves
registration to the subclass, which is why this is nine separate call sites rather than one
inherited one. The tenth, `ThreadLister`, is not a `PlugInFrame` at all — its whole body is
`new TextWindow("Threads", …)` (`ThreadLister.java:22`), and `ij.text.TextWindow` registers in
both of its constructors (`TextWindow.java:107`, `:148`). So `WindowManager.add_window` is the first thing all ten walks meet, PyFiji now has
it, and the walk stops there.

**That is the barrier reading working and it is also its sharpest limit.**
`tools/port_barrier.py`'s rule is *transcribed, and no refusal reachable from it inside PyFiji* —
and `add_window` omits `Menus.insertWindowMenuItem` in a **comment**, not a raise. A graph that
looks for `NotTranscribed` cannot see an omission written in prose, so a method that does half of
ij1's two statements reads as a barrier. Every one of these ten rows still refuses, on **a
non-image top-level window**, one call further in than the walk now goes. The verdict is
unchanged and only the citation moved, which is the thing that file's own ruling says a query
derives.


## 6. One defect found on the way: `Image ▸ Zoom ▸ Maximize` resized without moving

`ui/image_window.ImageWindow.set_bounds` wrote `frame_origin`, `_geometry_changed` never called
Qt's `move`, and `_place` overwrote the field from `self.pos()` on the next layout. So the window
stayed where it was and `bounds()` agreed with it — nothing *read* wrong, which is why nothing
caught it.

It has two callers and only one of them makes the omission harmless.

| caller | origin it passes | effect of the missing move |
| --- | --- | --- |
| `set_size` | `*self.frame_origin` — the current one | none; this is `Zoom.setZoom`'s area branch, and `Zoom.java:222` is `win.setSize`, not `setBounds` |
| `maximize` | `maximum_bounds`' `xloc, maxWindow.y` | **the window is never moved there** |

So `Image ▸ Zoom ▸ Maximize` resized this window and left it where it was, where ij1's
`setLocationAndSize(rect.x, rect.y, rect.width, rect.height)` (`ImageWindow.java:727-731`) does
both. And the other implementation of #295's protocol — `image_window.ImageWindow`, the twin the
measured cells are asserted against — moved correctly the whole time, because its `set_bounds` is
an assignment to `self.x`. **A divergence between two implementations of one protocol, on a row
that runs**, found by a third caller wanting the same primitive.

`set_location` needed a real move, all three callers now share one, and
`tests/test_window_organizer_qt.py`'s `test_set_bounds_now_moves_where_it_used_to_only_claim_to`
and `test_maximize_moves_the_window_where_it_used_to_only_resize_it` are what say so.

## 7. Four lines of `tileWindows` compute nothing

`nColumns` (`:95-97`) is read only by `nRows` (`:98-100`), and `nRows` is read nowhere. The
placement loop wraps on `hloc+tileWidth>screen.width` and consults neither. So the
`nColumns<=0` guard is decoration over a division that cannot happen — with `GAP=2` the divisor
has a floor of 2 — and a reader who reconstructs the layout from a column count reconstructs a
rule ij1 does not use. `minWidth`, `minHeight` and `allSameSize` (`:32-34`, `:53-58`) are three
more of the same: computed on the measuring pass and never read.

The `do`/`while` above them (`:75-94`) looks like the same thing and is not. Its `hloc`/`vloc`
are discarded at `:101-102`, but its *loop condition* shrinks `tileWidth`/`tileHeight` by 2% a
pass until one row fits. It is a sizing search written as a layout walk, and the step is
`(int)(w*0.98+0.5)` — it rounds, and
`tests/test_window_organizer.py::test_the_sizing_search_shrinks_the_tile_by_two_percent_a_pass`
asserts the sequence rather than the inequality, because a truncating step satisfies the
inequality too and lands a pixel lower per window.

## 8. What this hands to [#281](https://github.com/aseeber/PyFiji/issues/281), and what it does not

#281 is *"Ask Windows for the z-order: the four Window rows a raise leaves empty, as a second
table rather than a 43rd key"* — #172's discharge for `Main Window [enter]` writing down the one
reading it declined, *one desktop-locked launch reaching this row, Show All, Cascade and Tile
together*. Those are these four rows.

**Building them changes nothing about that ticket's premise.** `empty-cells.tsv`'s cell for
`Main Window [enter]` stays empty when #281 lands, because the emptiness is a fact about what
the JVM can see and not about what PyFiji has. What this commit adds to #281 is the other side
of the comparison: PyFiji now raises windows on those four rows, so a native z-order reading
taken against Fiji has something to be compared *to*.

The one thing here that will move on somebody else's ticket without an edit to
`window_organizer.py` is `Show All`'s middle loop. It fronts registered non-image windows and
PyFiji registers exactly one; the day **a non-image top-level window** lands — the Results
window, the ROI Manager, the Editor — those windows join `WindowManager.add_window` and this
row starts raising them. That is the property `*Tile` demonstrated one class over on this very
commit: [#306](https://github.com/aseeber/PyFiji/issues/306) declared it refusing through
`Window ▸ Tile`'s ruling, and it started running without a line of `ij1/hotkeys.py` being
touched.
