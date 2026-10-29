# `Put Behind [tab]`: a correct refusal sentence that priced the row wrong — #613

**[Put Behind [tab] and Open Next: WindowManager.setCurrentWindow and a YesNoCancelDialog the
port has never drawn](https://github.com/aseeber/PyFiji/issues/613)**, two independent labels
of [#140](https://github.com/aseeber/PyFiji/issues/140)'s mechanism queue.

Read `src/pyfiji/ij1/window_manager.py` and `tests/test_commands.py`; this is the part that
belongs in neither.

## 1. The answer

**(a) `Window ▸ Put Behind [tab]` runs on both ADR 0014 specimens.** `command-effects.tsv:414`
— eighteen keys, the widest cell `ij.plugin.Commands` owns — comes back from
`executer.run("Put Behind [tab]")` on the first comparison, both specimens, with no launch,
no `jjs`, no capture and no lock.

**(b) `File ▸ Open Next` still refuses on `a modal message box`**, by the same sentence, and
§5 is the measurement that says why it was not attempted in the same iteration.

| | before | after |
| --- | --- | --- |
| mechanism queue (`--pane mechanism`) | 26 labels | **25** |
| `MECHANISM_NAMES` | 17 | **16** |
| `commands.MENU_GAPS` | 3 | **2** |
| `commands.MENU_ROWS` | 7 | **8** |
| `mechanism-reach.tsv` | 17 entries | **16**, `0 6` |
| `port_barrier` | 876/1219/1 over 2096 | **877/1220/1 over 2098** |
| `silent_arms.ROW_EXPOSURE` | 211 | **212** |

## 2. The sentence was true in every clause and the row was still mispriced

`commands.NOT_TRANSCRIBED["tab"]`, written at
[#305](https://github.com/aseeber/PyFiji/issues/305) and unchanged until this commit:

> `WindowManager.setCurrentWindow`, which makes a window other than the front one current
> (`WindowManager.java:31-55`) — the `trimProcessor`, the `saveRoi` and the Window-menu
> checkmark. `WindowManager.putBehind` walks the image list backwards and hands the result to
> `IJ.selectWindow` (`:516`), whose poll then waits for the manager to agree and falls to this
> call when it does not (`IJ.java:1609-1611`). `ij1/window_manager` holds that list's image
> half and no windows.

Every line citation checks out against ij1 1.54p. Every clause is true. **That is what makes
it worth writing down**, because the five mechanism entries `ij.plugin.Commands` has lost
before this one each left for a different reason and none of them was *the sentence was
right*:

| entry | why it left |
| --- | --- |
| `ij.gui.ImageWindow.close` (×2) | #501 built it — and disproved the split that had put two rows under one name |
| `ij.io.FileOpener` | #510 built it; the sentence **understated** the reach |
| `ij.io.SaveDialog` → `IJ.saveAs` | #482 built the chooser, #507 re-aimed the name, #517 built that |
| `IJ.selectWindow` | #613 built it. The sentence was exact |

The last clause is where the mispricing is, and it is one word wide. *"holds that list's image
half and no windows"* reads as **a second list is missing**. What was missing was a
**derivation**: `ImagePlus.win` is ij1's own window↔image bijection — `ImageWindow`'s
constructor is its only writer — so `WindowManager.current_window` is

```python
imp = self._current
return None if imp is None else imp.get_window()
```

and the four members the row needed (`current_window`, `get_current_index`,
`set_current_window`, `put_behind`) are that read plus two transcriptions. ij1 stores the
window and derives the image (`getActiveImage:101-102` is `currentWindow.getImagePlus()`);
this port stores the image, so the derivation runs the other way and there is no second slot
to keep in step.

**The reading to carry forward**: a refusal clause of the form *"this port holds only the X
half"* states a fact about storage and is read as an estimate of work. Those are different
claims, and this tree has no instrument that can tell them apart — `claim_audit` asks whether
a named class is absent, `mechanism_reach` asks what reaches it, and the queue ranks a name by
the rows it gates. None of them has a column for *what paying it costs*, which is the same
blind spot `TiffDecoder.getTiffInfo`'s tombstone records in the opposite direction: there a
one-label entry hid four hundred lines, here one hid forty.

## 3. The measurement was already in the tree, and it was exact

`tests/test_commands.py` has carried a test called
`test_put_behinds_whole_cell_is_a_call_this_port_already_has` since
[#518](https://github.com/aseeber/PyFiji/issues/518). It set up the precondition, called
`WindowManager.set_current_image(behind[0])` **by hand**, and asserted the whole eighteen-key
cell — with the row's refusal still standing, so it could not be mistaken for a landing.

The diff that makes the row run replaces that one hand-written call with
`executer.run("Put Behind [tab]")` and **changes nothing else about the assertion**. So #518's
measurement was exact: the image half really was the whole cell, `undo=1>0` included, because
`Undo.reset()` (`WindowManager.java:48`) is the statement that moves that key.

What #518 could not do was reach the statement from a click, and the three things between a
click and it are the three bullets that section left behind — all three paid here. One of
those bullets was wrong, and §4 is it.

## 4. Four findings in ij1 that only a transcription could reach

**`putBehind:511`'s counter is checked after the fetch and before the type test, and that is
the loop's only exit for a short list.** `if (++count==imageList.size()) return;` counts the
current window itself, so a **one-image** list returns on the first iteration rather than
re-selecting the image already in front, and a **two-image** list whose other member is a plot
returns rather than cycling. Read the counter as a safety net and the single-image case looks
like a no-op for a different reason — `index` wrapping back to itself — which is a reading
that stops being right the moment a `HistogramWindow` is in the list. `tests/test_commands.py`
drives **three** windows at the skip for exactly that reason.

**`putBehind:513`'s `if (win==null) return` is dead in ij1 and live here, and it is this
method's one divergence.** ij1's `imageList` holds `ImageWindow`s, so `:510`'s fetch is never
null. This port's list is that list's *image* half, and an image in it has a window only if
something showed it — so a headless list walks to an image whose `get_window()` is `None` and
leaves by a statement ij1 cannot reach. The alternative, skipping windowless images the way
the type test skips plots, would be a **fourth** `while` condition ij1 does not have, and
would make `Put Behind` behave differently from `IJ.selectWindow`, which declines the same
images one statement later.

**`IJ.selectWindow(int)`'s `while(true)` has no exit for an image with no window, and that is
a hang in 1.54p.** `:1607` wants the current image to become the requested one and `:1609`
wants `win!=null`; with no window both stay false for ever and the loop has no third arm.
`docs/wayfinder/stack-editor-rows.md` §5 called this method *"a loop whose condition is
loop-invariant has two outcomes and both are reachable in one pass"* — it has **three**, and
the third is the one ij1 cannot reach the end of. The unrolled transcription returns.

**`IJ.selectWindow:1596`'s `WindowManager.setWindow(win)` had been a named absence that was
already built, and nothing could tell.** The sentence said *"`frontWindow`/`frontFrame` are
the two fields `window_manager`'s own docstring names as absent, and nothing here reads
them"*. `_front_window` arrived with [#406](https://github.com/aseeber/PyFiji/issues/406),
`window_manager.set_window` with it, and `get_active_window` has had a reader
(`Commands.close`) since [#501](https://github.com/aseeber/PyFiji/issues/501). The citation
named a field the port had and a reader the port had.

That one is #598's rule — *a row that refuses past a defect is a row whose statements above
the refusal are unchecked* — read one level in: here the unchecked statement is a **declared
absence** rather than a defect, and the refusal three lines below it is the only reason nobody
ever reached the line that would have falsified it. A named absence inside an arm that ends in
a raise is unfalsifiable by construction.

## 5. (b) `Open Next` — why `YesNoCancelDialog` was not built in the same iteration

> **(b) LANDED AS [#620](https://github.com/aseeber/PyFiji/issues/620), 2026-10-29, and the
> table below was the ticket body.** Every row of it was re-read and either wired or
> re-filed; the write-up is on that issue and the mechanism's own finding is in
> `docs/wayfinder/the-message-box.md` §10. Three readings from here survived the landing
> unchanged and one did not. **The `startsWith("Save")` warning was exactly right** and
> `tests/test_file_rows.py` now asserts the word *Yes* appears on none of this row's three
> buttons. **`IJ.setupDialog` was the biggest of them** and wiring it moved **no committed
> cell**, because `:1262`'s macro-options test is above `:1271`'s box and all 424 reference
> rows were driven through `IJ.run(label, options)` — nine rows of `command-effects.tsv`
> carry a `dlg=` term and not one is a *Process Stack?*. What was wrong is the row for
> `ij1/analyzer.py` and `ij1/text_window.py`: those two really are unreachable, and so the
> landing re-filed them rather than paying them, which the column *what it names absent*
> had no way to distinguish from the eight that were paid.

The ticket prices it as *"build it **once, as a class**"* and lists five modules that name it:
`analyzer.py`, `contrast_adjuster.py`, `filters.py`, `frame_commands.py` and `functions.py`.
Measured over the tree, **two of those five are wrong and about a dozen others are missing**.

`frame_commands.py` and `functions.py` do not name `ij.gui.YesNoCancelDialog` at all — they
name `GenericDialog.enableYesNoCancel` and the macro-language `Dialog.getYesNoCancel`, which
are a different thing, and `frame_commands.py:109-114` records its own as **built since #378**.
What the sweep does find is roughly **175 mentions across about 80 files**, of which these are
refusal or absence sentences in shipped modules:

| module | what it names absent |
| --- | --- |
| `ij1/ij.py:783-789` | `IJ.setupDialog`'s *"Process all N images?"* — **the canonical raiser** |
| `ij1/next_image_opener.py` | this row, at four sites |
| `ij1/histogram.py` | `NOT_TRANSCRIBED["modal"]`, `Histogram.java:170` |
| `ij1/contrast_adjuster.py` | `NOT_TRANSCRIBED["stack"]`, `:689-690` |
| `ij1/roi_manager.py` | `delete:562`'s *"Delete all items on the list?"* |
| `ij1/threshold_adjuster.py` | `NOT_TRANSCRIBED["nan"]`, `:844-845` |
| `ij1/image_window.py` | the close prompt at `:438`, four sites |
| `ij1/analyzer.py`, `ij1/text_window.py` | the `resetCounter` save prompt — **unreachable**, guard false |
| `ij1/multi_line_label.py`, `ij1/gui.py` | the class as a non-caller / a non-built `ij.gui` member |
| `ui/editor.py`, `ui/text_window.py` | two more |
| `tests/test_plugin_filter_runner.py:1465` | `absent = "ij.gui." + "YesNoCancelDialog"` — a test that **asserts the absence**, with the string deliberately split |

So building the class is not a 142-line transcription with one caller. It is a 142-line
transcription that makes **ten `ij1/` refusal sentences and two `ui/` ones false on the same
commit**, because every one of them says, in its own words, *nothing here can draw it*. Each
then has to be re-read and either paid or re-filed onto what the arm actually still owes —
and `IJ.setupDialog` is not a small one: it is what every `PlugInFilter` clicked on a stack
reaches, its *"Process all N images?"* arm also decides Undo, refuses a virtual stack with a
size estimate (`IJ.java:1276-1285`) and records the `stack`/`slice` options.

**Landing (a) and declaring (b) is the one-ticket-per-iteration rule applied to a ticket whose
two halves are not the same size.** The ticket's own instruction — *"list the other sites that
now reach it"* — assumes the class lands first; the list above is that work done in the other
order, so whoever takes (b) starts from the real count rather than from five module names.

One thing (b) should know before starting, and it is cheap: `YesNoCancelDialog.java:33` tests
`msg.startsWith("Save")` and silently relabels all three buttons `Save` / `Don't Save` /
`Cancel`. `NextImageOpener`'s message is `"Save changes to ..."` on both arms of
`save_changes_message`, so **this row never shows a button saying Yes or No**, in a class
called `YesNoCancelDialog`. `IJ.setupDialog`'s *"Process all N images?"* does not start with
`Save` and takes the other arm.

## 6. Declared and not paid

* **`imp.trimProcessor()`** (`WindowManager.java:44`) is called under its real preference
  (`prefs.KEEP_UNDO_BUFFERS_BIT`, clear on the team's install) into a whole-body named
  absence. There is no processor-level snapshot here to drop.
* **`saveRoi`'s `PointRoi` arm** (`ImagePlus.java:2254-2257`). ADR 0007 §6 gives this port one
  `Roi` discriminated by `type`, so `instanceof PointRoi` is spellable and the second conjunct
  — `promptBeforeDeleting()` — reads a field no class here declares, and `PointRoi.savedPoints`
  has no reader in the tree.
* **`roi.previous_roi` still has no reader.** `set_current_window` writes it, as ij1 does;
  `Edit ▸ Selection ▸ Restore Selection` is `ij.plugin.Selection`'s ticket.
* **`WindowManager.activations`** is written and read by nothing, exactly as in 1.54p outside
  `getRecentWindows:188-197`, which backs an ordering `ij.plugin.WindowOrganizer` does not ask
  for here.
* **`ij.gui.PlotWindow`** has no counterpart, so `is_histogram_or_plot_window`'s second
  disjunct has no writer.
* **`Menus.updateMenus`' Window-menu half.** `menus.update_menus` answers the type checkmark;
  `WindowManager.getCurrentIndex` is now here and the menu that would read it is not.
* **`Recorder.record("selectImage", ...)`** (`:53-54`) is transcribed with both conjuncts and
  is unreachable from this suite, because nothing opens a recorder window.
* **`window_manager`'s four new methods are invisible to `port_barrier`**, because
  `WindowManagerState` is not a name `claim_audit.transcribed_classes` credits — the class ij1
  declares and the class this port writes do not share a name, on purpose. `undo` and `prefs`
  are the same shape. That is a real blind spot in a census over *"where transcription ends"*
  and it is declared here rather than worked around.
