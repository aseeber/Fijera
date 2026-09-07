# The third menu surface: eight rows that act on the wrong image, and ij1 means it

[#104](https://github.com/aseeber/PyFiji/issues/104) asked what
`ImageCanvas.addRoiPopupMenu`'s eight hard-coded rows are, whether the Destination's count
should include them, and — *"worth checking against a running Fiji before transcribing"* —
whether the fact that they act on the front image rather than on the canvas that was
right-clicked is an oversight in ij1 or a decision.

The answers, in one AFK launch and no clicks: eight rows, **yes it should**, and it is
measured behaviour whichever it is. All eight are built, all eight answer, and the surface
is under both ratchets.

> **"Built" in that sentence is the map's sense and not `executer.is_built`'s**, and the two
> read the same word differently — noted by
> [#302](https://github.com/aseeber/PyFiji/issues/302), which discharged one of these rows
> and had to tell them apart. Here it means what §4 says: every one of the eight is a second
> door onto a bar row PyFiji already draws, so the surface adds no commands and the
> missing-row ratchet stays at 0. `is_built` asks whether a *click* runs something, and by
> that reading most of these rows are in the backlog — six of the eight as this is written,
> which is a reading off `--pane backlog`'s two `<roipopup>` groups rather than a pin, and
> which falls as tickets discharge them. Both sentences are true of different questions;
> only the second one moves.

## 1. The eight rows

`docs/wayfinder/roi-popup.tsv`, written by `tools/roi_popup_reference.js` off the real
`PopupMenu` the real method built — reflection onto the package-private
`addRoiPopupMenu()` and the private `roiPopupMenu` field, so what was walked is ij1's
object and not eight `addPopupItem` calls retyped into a script.

| idx | label | sends | reachable from |
| --- | --- | --- | --- |
| 0 | `` `ROI Properties... ` `` | `` `Properties... ` `` | `Edit ▸ Selection ▸ Properties... ` |
| 1 | `Roi Defaults...` | — | `Edit ▸ Options ▸ Roi Defaults...` |
| 2 | `Add to Overlay` | `Add Selection...` | `Image ▸ Overlay ▸ Add Selection...` |
| 3 | `Add to ROI Manager` | `Add to Manager` | `Edit ▸ Selection ▸ Add to Manager` |
| 4 | `Duplicate...` | — | `Image ▸ Duplicate...` |
| 5 | `Fit Spline` | — | `Edit ▸ Selection ▸ Fit Spline` |
| 6 | `Create Mask` | — | `Edit ▸ Selection ▸ Create Mask` |
| 7 | `Measure` | — | `Analyze ▸ Measure` |

No separator, no accelerator, no submenu, every row enabled. `—` in the `sends` column is a
literal `null` third argument to `addPopupItem`, which leaves `getActionCommand()` at AWT's
fallback: the label. So the measurement's `action` column is the oracle for all eight rows
at once, which is the same reading `command_inventory.js` uses to find a `Help ▸ Examples`
row.

**The trailing space on row 0 is load-bearing, and this is where that stops being a
generality.** `Edit ▸ Selection ▸ Properties... ` carries it and `Image ▸ Properties...`
does not — two different commands, one space apart — so the space is the only thing that
picks the *selection* properties dialog. `tests/test_menus.py` pins fifteen such pairs on
the menu bar, all of them consequences of `IJ_Props.txt` lines; this one is in ij1's own
Java source, twice, on a surface with no props line to blame.

Two corrections to the ticket's own reading of this:

- **`ROI Properties... ` is the 39th trailing-space label in the tree, not the 38th.** The
  38th is `Spirals `, which the image popup repeats;
  `test_the_38_trailing_spaces_survive_and_two_labels_carry_two` already counts it.
- **`IJ.convert`'s `"Add to Manager "` entry is not this popup's.** The ticket read it as
  evidence *"the trailing spaces here have been edited at least once"*. This popup sends
  `Add to Manager` with **no** space; the rename table maps the *spaced* form to the
  unspaced one, for old macros, and `Executer` never calls `convert` (#72). A plausible
  inference, and the row it rests on says the opposite.

**No row here is new work, and none of them is dead.** Every one of the eight commands is
already on the bar at a path of its own — the `at_path` column, built from the live menu bar
rather than from the command table, so a command with no row would not have counted. So the
surface is **eight leaves and zero commands**, and `executer.answers` is true for all eight
the day they arrive. Contrast the image popup, which has a row naming a command Fiji has
nowhere: `Duplicate Image...`, renamed in ij1 and never edited out of `IJ_Props.txt`.

## 2. Which image a click acts on — measured, with a control

`ImageJ.actionPerformed` decides whether a command gets the canvas's image by asking which
popup the row hangs off:

```java
} else if (item.getParent()==Menus.getPopupMenu()) {          // ImageJ.java:369
    Object parent = Menus.getPopupMenu().getParent();
    if (parent instanceof ImageCanvas) imp = ((ImageCanvas)parent).getImage();
}
```

`Menus.popup` is one static object every canvas shows in turn; `roiPopupMenu` is an
**instance** field, built lazily per canvas (`ImageCanvas.java:90`, `:1322-1323`). So the
test is false for all eight rows, `imp` stays null, and `Executer` falls back to
`WindowManager.getCurrentImage()` — the **front** image.

That was a source deduction. `docs/wayfinder/roi-popup-witness.tsv` is the measurement:

```
case      popup                   row              sends       acted on       expected
subject   roiPopupMenu            Measure          Measure     roi-popup-B    the front image
control   Menus.getPopupMenu()    Rename...        Rename...   roi-popup-A    the canvas's image
```

The instrument is an `ij.CommandListener`, which runs at the top of `Executer.run`
(`:57-62`) — on the very thread `new Executer(cmd, imp)` put `imp` on through
`setTempCurrentImage(thread, imp)`. So reading `WindowManager.getCurrentImage()` from
inside it reads exactly the image the command would have used, and **returning null aborts
the command**, so nothing runs and no dialog opens. Technique 5, on a listener ij1 exposes
on purpose.

**The control is what makes it evidence.** The second row is the *image* popup's
`Rename...`, dispatched through the same canvas after `canvas.add(popup)` — which is
literally what `handlePopupMenu` does at `:1331`. Same canvas, same dispatch, same thread;
the only difference is which popup the row hangs from, which is the whole claim. Without it
the subject row says only *"this command used image B"*, and image B was also the front
window.

**Is it an oversight?** It reads like one and nothing in ij1 says either way, so PyFiji
reproduces the *test* rather than the outcome (`ui/main_window._popup_imp`) — special-casing
the ROI popup would give the same answer today and stop giving it the day
`addRoiPopupMenu` starts re-parenting. Worth knowing how nearly invisible it is: clicking a
canvas activates its window, which makes that image the front one, so the two answers
coincide for every ordinary click. A focus-follows-mouse desktop or a scripted dispatch is
where they part.

## 3. The four arms, and the two PyFiji has no tool to reach

`image_canvas.popup_for` is `handlePopupMenu`'s body as a verdict. Four outcomes, because
two of them are *"no popup"* for different reasons and one of those two has work to do:

| verdict | gate | PyFiji can reach it |
| --- | --- | --- |
| `BRUSH_TOOL` | composite ROI **and** the oval tool **and** brush size > 0 (`:1315`) | no tool |
| `FINALISE_POLYGON` | polygon/polyline/angle **and** state `CONSTRUCTING` (`:1317`) | no tool |
| `ROI_POPUP` | a selection, no Alt or Shift, and the point inside it (`:1320-1321`) | yes |
| `IMAGE_POPUP` | everything else (`:1329`) | yes |

A function returning `popup or None` would collapse the first two into one answer and lose
the only arm with a side effect — `FINALISE_POLYGON`'s two `handleMouseUp` calls.

**The two arms PyFiji cannot reach are transcribed and asserted rather than named as
absences, and that is a narrower claim than it looks.** The rule takes the state as
parameters, so every arm is reachable *through the function* and mutation testing kills all
of them; what is missing is the **tool** that would put a composite ROI or a half-drawn
polygon in front of it. That is a different thing from `CONTEXT.md`'s twelfth caution, which
is about a field nothing can ever write — and this document says which is which because a
write-up that called both "not built" would be hiding the difference.

Three things at `:1305-1306` are genuinely not transcribed: `disablePopupMenu` (an instance
field whose only writer in all of ij1 is `Functions.java:4717`'s macro function — measured
`false`), an `IJ.debugMode` log line, and `IJ.isMacOSX()`'s two `IJ.wait(10)`s.

**The gate is a half-open box**, measured at all eight neighbours of a `Roi(8,8,20,16)`
(`roi-popup-env.tsv`). A right click on the selection outline's *right or bottom* edge gets
the **image** popup and one on its left or top edge gets the ROI popup — a one-pixel
asymmetry nobody would find by eye.

## 4. The fourth door: the long press

`mousePressed`'s own tail schedules a `java.util.Timer` and `mouseReleased` cancels it,
which is what makes it a *long* click. **The ticket and #72's docstring both attributed it
to `mouseReleased` at `:1231-1270`** — a sentence at odds with itself, since a timer
"started on press" cannot live in the release handler. It is `mousePressed` at
`:1243-1269`; the cancel is `mouseReleased` at `:1600-1602`. Corrected in place.

`long_click_outcome` returns `(delete_selection, raise_popup)` — **two answers decided by
two different tests**, which a single boolean loses: a press that left a stray degenerate
ROI tidies it away whether or not the cursor moved, and only the popup depends on the cursor
and the tool.

Four things in it are easy to collapse and each has a case of its own:

- **`size2==size1` and `!(size2>1 && state==CONSTRUCTING)` are two clauses.** The first
  catches a polygon that gained a vertex *outside* the old bounds; the second one still
  being clicked out *inside* them, where the box did not move.
- **`empty` needs both dimensions zero.** A drag along a line is a selection ij1 keeps.
- **`size2<=1` means *a click, not a drag***, so the boundary is one vertex. A line has two.
- **The excluded tool is the hand**, where `raises_popup_menu` excludes the **magnifier**.
  Two tools, two reasons, and neither list is the other's — so a magnifier long-press *does*
  raise a popup in ij1, which is what `test_the_magnifier_is_the_one_tool_with_no_popup`
  now says out loud.

ij1 snapshots `r1` and `size1` at the press because its `Roi` mutates in place. PyFiji's is
a value object (ADR 0007), so the snapshot **is** the value and there is no copying step to
get wrong.

## 5. The scope decision: the Destination's count includes them

The map left this open — *"whether the Destination should include them is #104's"*. It
should, and the arithmetic is now:

|  | before | after |
| --- | --- | --- |
| Fiji's leaves, all surfaces | 1066 | **1074** |
| every row including structure | 1274 | **1282** |
| PyFiji, no install | 519 | **527** |
| PyFiji, the team's install | 1066 | **1074** |
| missing-row ratchet | 0 | **0** |

**Three of those five rows moved with [#170](https://github.com/aseeber/PyFiji/issues/170)**,
whose launch found four rows this walk predates: the two leaf rows and the whole-file row are
1069/1077 and 1278/1286 now. The table is left as #104 measured it because the **scope
decision** is what it exists to record, and that is unchanged; read the live figures off
`LEAVES_WITH_TEAM_PREFS` and `ROWS_WITH_INSTALL`, which own them.
[#241](https://github.com/aseeber/PyFiji/issues/241).

The reason is the one #74's scope comment gave for *excluding* them: *"a completeness
assertion cannot be extended over a surface nobody has measured"*. It is measured now, so
the objection is spent — and the alternative is worse than a wrong number, because a count
that silently omits a surface reads as complete.

Two things stay deliberately apart:

- **`command_survey.leaves()` is still the two walked surfaces**, and `reference_leaves()`
  is the union. The provenance panes read `generator`, `entry`, `klass`, `iface` and
  `origin`; `roi-popup.tsv` carries none of them because there is nothing to carry — eight
  literal `addPopupItem` calls, so `generator` would be `ij1-source` eight times and the
  rest would be blanks reading as *"asked and got nothing"* rather than *"no such
  question"*.
- **`menus.menu_bar().leaves()` and `MEASURED_BAR_ROWS` are untouched**, so the 519 floor
  and the 1053 + 12 split mean what they always meant. `ROI_POPUP_LEAVES` is a term in
  `tests/test_menus.py` rather than eight folded into those numbers, so one can move
  without the other silently following.

**A second reference file rather than eight more rows in `command-inventory.tsv`.** That
walk's own header says it *"touches no image"*, and this surface cannot be reached without
one: `addRoiPopupMenu` is an instance method on an `ImageCanvas`, and an `ImageCanvas` is
constructed around an `ImagePlus`. Adding an image to that script would break a hygiene
claim it makes about itself.

**And no asymmetry, unlike the image popup.** These eight rows are hard-coded ij1 source
with no props line, no `newMenu` declaration and therefore no fallback, so they are the same
eight at every ADR 0017 tier and graded on every run — where the image popup is graded only
when the install has supplied Fiji's own. One constant, not two, and no `roipopup_kind`
beside `popup_kind`.

## 6. Two things the launch measured that a source read would have got wrong

- **`Menus.getFontSize()` is 15 on this install, not 0**, so `GUI.scalePopupMenu`'s branch
  *does* fire and the ROI popup gets a font: `Menus.getFont(false)`, which is the same font
  `getCachedFont()` gives the image popup (`Menus.java:1195`). One font for both popups by
  two different routes. A draft of the reference script's own header claimed the opposite
  before the numbers came back.
- **That font is `Dialog`, not `SansSerif`**, because `Menus.java:1673` says
  `new Font("SanSerif", ...)` — one `s` short of the logical family name, so Java falls back
  to `Dialog`. Measured as `family=Dialog,name=SanSerif,style=plain,size=15`. It changes
  nothing here, since `fiji_menubar`'s popup metrics came off Fiji's real popup and so
  already embody it, but it is the kind of thing a transcription "fixes" and thereby breaks.

## 7. What this leaves open

- **No photograph of Fiji's ROI popup.** Its placement is `popup.show(this, sx, sy)`, the
  same call §"Where Windows puts a popup raised at a point" in
  [`image-popup.md`](image-popup.md) measured, and its width follows
  `fiji_menubar.popup_width` from its own rows — so the geometry is covered by rules already
  measured on this exact widget class rather than by a reading of this popup. Confirming it
  needs a person to right-click inside a selection while a Win32 probe watches, which is
  #73's harness and a HITL sitting.
- **The two arms with no tool.** A brush-size option on the oval tool and a polygon tool
  would make `BRUSH_TOOL` and `FINALISE_POLYGON` reachable by gesture, and
  `FINALISE_POLYGON` would then need `Roi.handleMouseUp`. Both are tool tickets.
- **`Roi.size()` is transcribed for three families and not for `PointRoi`'s own
  override.** `xs` covers the polygon family (a point ROI included, since `PointRoi extends
  PolygonRoi`), `LINE` answers 2, and everything else answers the base `Roi`'s four
  corners — measured for a rectangle. Nothing here makes an oval or a rotated rectangle
  whose float polygon is not four points.
- **The long click has no end-to-end test through a real 1000 ms wait.** The timer's
  scheduling and its cancel are asserted, and its body is driven directly; what is not
  asserted is that Qt delivers the timeout. A test that slept a second per case would cost
  more than it proves.
