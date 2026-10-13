# `GenericDialog.addTextAreas`: four labels, four outcomes, and no two for the same reason

[#562](https://github.com/aseeber/PyFiji/issues/562). No Fiji was launched, no lock was
taken, no `jjs` was run and no reference was measured. Everything graded here was already in
the tree: `docs/wayfinder/awt-peer-metrics.tsv` (#545), `convolver-reference.tsv` (#413) and
`command-effects.tsv:325` and `:355`.

The ticket asked for two labels and the queue held **four**. What landed is the ninth
`MECHANISM_NAMES` entry retired for being paid in full, and the four labels came apart:

| label | before | after |
| --- | --- | --- |
| `Process ▸ Filters ▸ Convolve...` | `NeedsMechanism` | **runs**, `command-effects.tsv:325` reproduced on both specimens |
| `Analyze ▸ Calibrate...` | `NeedsMechanism` | **runs**, `:355` reproduced on both specimens |
| `Process ▸ Batch ▸ Macro... ` | `NeedsMechanism` | re-files onto `ij.macro.Interpreter` |
| `Process ▸ Batch ▸ Virtual Stack...` | `NeedsMechanism` | re-files onto `ij.macro.Interpreter` |

---

## 0. The ruling, in one paragraph

`addTextAreas` is twenty statements and was never the obstacle its own refusal said it was.
#545 measured the `java.awt.TextArea` peer and the bare `new Panel()` around it; #553 made a
caller able to hand a panel over; #561 gave a `Button` in that panel a listener seam. What
was left when this ticket opened was the twenty statements, `getNextText`, and the two
`Open...`/`Save...` buttons that every one of the four labels reaches two statements later.
The sentence said *building this frees no row* — and that was a statement about where a
**ticket** stops, not about the mechanism, because one ticket can take both.

---

## 1. The sentence was rewritten three times for the same rule and was right every time

`TEXT_AREAS_ABSENT` obeyed #549's rule — *a refusal whose stated obstacle has been removed is
a false red, and the cure is to state the obstacle that is left* — at #545, at #553 and at
#558. Each rewrite was correct and each named something real. What the retirement shows is
that the rule has a failure mode nobody had hit: **the third obstacle a refusal names can be
a method one ticket away**, and a refusal cannot outlive that, because the next ticket pays
both halves and the sentence was never wrong, only short-lived.

The three obstacles, in order:

1. *a `java.awt.TextArea` PyFiji has no peer metric for, inside a container `arrange_grid`
   has no cell kind for* (#307-#545) — a measurement, one `jjs` run, taken at #545.
2. *both labels then ask for `addPanel` as well* (#545-#553) — a container, built at #553.
3. *both labels go on two statements later to a pair of `Button`s whose own listeners are
   absent too* (#553-#562) — **four methods of two plugin classes**, paid here.

Only the first was expensive. `ij1/convolver.py`'s module docstring was still carrying the
**first** sentence on the day the row landed, seventeen tickets after #545 struck it in
`generic_dialog.py` and in `ij1/calibrator.py` — so a reader of the row's own file was told
the obstacle was a measurement nobody had taken. A refusal sentence and the prose around it
are two things and only one of them is swept.

---

## 2. `Convolve...` runs, and its picture reaches the column-growth raise

`command-effects.tsv:325` is `specimen-dependent` and both cells are driven whole:

    specimen a   img.px=d3ad2131>50156b45; img.thr=51-199>none
    specimen b   img.px=95e1f19c>79ddcc9d; img.thr=61259-62009>none

First run, with nothing between the digests and the cell that could have moved to fit. The
arithmetic under the dialog has been graded against ij1 since #413 (235 reference rows, 1,410
cells); what this landing added is the eight statements of `showDialog` above it and the four
methods beside it.

**The dialog's picture is a declared divergence**, and #502's ruling is why that is compatible
with *the row runs*: every cell in `command-effects.tsv` was taken under macro options, where
`showDialog` is `dispose(); return;` (`GenericDialog.java:1509-1512`) and nothing is laid out.
A **click** reaches `arrange_grid`'s column-growth raise, and this dialog reaches it in the
widest possible way — *every* row spans both columns (the message, the text-area panel, the
button panel, `Normalize Kernel`, the preview checkbox), so no single-span cell sizes a column
at all and the first spanning cell overflows a grid of zero width. `column-growth-rows.md` is
where that wall is read; this is the tenth dialog behind it.

---

## 3. `Calibrate...` runs too, and what is left of its refusal is a checkbox nobody ticks

The ticket named `Calibrate...` as a re-read and it landed instead, because the first wall
below the dialog turned out to be on an arm the row does not take.

`Calibrator.calibrate:199` is `imp.setGlobalCalibration(global2?cal:null)`. ADR 0007 §7 ruled
ij1's `private static Calibration globalCalibration` into **application state rather than class
state**, nothing has built that state, and writing a module global here would be the class
state the ADR declined — so the ticket's own instruction applies: *state the conflict, keep the
label refusing by name, leave the ruling to the human.* What makes the row run anyway is that
the `null` arm is faithfully nothing, which is `ij1/scale_dialog.py`'s ruling two rows over,
and `:101`'s `IJ.isMacro()?false:global1` clears the box for **every macro**. So:

* a scripted click never ticks it, `command-effects.tsv:355` reads `-` on both specimens, and
  the row reproduces it;
* a hand click that ticks it raises, by name, with the ADR section in the sentence.

`calibrate`'s other four arms are `CALIBRATE_ABSENT`, and that sentence was **re-pointed** on
this commit for a reason only the landing could expose — see §5.

---

## 4. The two batch labels re-file onto a sentence their own module has carried since #340

`BatchProcessor.showDialog:135` is `addButtons(gd)`, and `generic_dialog.new_button` will not
build a button whose listener has no door. Two of the three buttons have doors (`Open...` is
`IJ.openAsString`, `Save...` is `IJ.saveString`); the **Test** button's listener
(`:379-382`) starts a thread that re-enters `run` and therefore `process`, which is
`PROCESSING_ABSENT` — `ij.macro.Interpreter`, declared at #70.

So these two rows have carried **four** mechanism names in four tickets
(`ij.gui.NonBlockingGenericDialog` → `GenericDialog.addPanel` → `GenericDialog.addTextAreas` →
`ij.macro.Interpreter`) without one statement of `BatchProcessor` moving, and the fourth is the
one their own module declared first. #561's write-up read the submenu's vocabulary falling to
zero as *the submenu that converged on a mechanism of its own has left it entirely*; it had
converged on one all along, and the queue could not see it. **A refusal is only in the queue if
something can execute it** — `PROCESSING_ABSENT` sat on a tail fifteen statements below a wall.

---

## 5. Three stale sentences, three different shields, one commit

The landing turned up three prose claims that were false before it started, and each had been
protected by a different mechanism:

| where | the claim | what hid it |
| --- | --- | --- |
| `ij1/convolver.py`'s docstring | *"`java.awt.TextArea` is in no row of `awt-peer-metrics.tsv`"* | the sweep that checks refusal sentences does not read module prose |
| `frame_commands.BUTTON_REFUSALS` | *"`addTextAreas` … and `enableYesNoCancel`"*, both built (the second since #378) | a `BUTTON_REFUSALS` entry is not in `MECHANISM_GAPS`, so `claim_audit` never reads it |
| `calibrator.CALIBRATE_ABSENT` | *"`ij.measure.CurveFitter.doFit` … which this tree has not"* | `claim_audit` **suppresses** a claim whose row is in `MECHANISM_GAPS` |

The third is the sharpest and it fired the moment the row stopped refusing. `curve_fitter.do_fit`
has existed since #363 and really does fit a `STRAIGHT_LINE` (`:214-218`'s `doRegression`); what
is missing is one statement lower and on **every** fit type — `doCurveFitting:262`'s
`cf.getStatus() == Minimizer.INITIALIZATION_FAILURE`, and `ij.measure.Minimizer` has no line in
this tree, so there is no `getStatus`, no `getStatusString` and no `getRSquared`. The refusal is
re-pointed at that, which is smaller and truer than what it replaced.

**A tool that exempts refusing rows from its own rule cannot see a stale claim until the row
stops refusing.** That is `claim_audit`'s trade and it is a good one — a row waiting on
something else is not evidence about this — but it means a landing inherits every sentence the
exemption was covering, and should expect to pay for them.

---

## 6. What the two text areas are not: an asymmetry one statement wide

`GenericDialog.java:844` attaches a `TextListener` to `textArea1` and `:847-850` attaches none
to `textArea2`. So typing in `Calibrate...`'s **left** column notifies the dialog's listeners
and typing in the right column notifies nobody. Nothing in this port delivers a text event
(`notify_listeners` is transcribed and no widget in `ui/` calls it — `scale_dialog.apply_scale`
declares the same absence from the other end), so the asymmetry costs nothing today and is
recorded where the method is, in `generic_dialog.add_text_areas`' docstring, because
whoever wires text events has to wire exactly one of the two. That docstring is the
deferral `claim_audit`'s triage ceiling moved 62 → 63 for, admitted rather than
reworded because the fact it carries exists nowhere else; this paragraph points at it
and is not a second copy, which is that tool's own advice about restatements.

Two more things the method hides from its signature:

* **the scrollbar request is a suffix on the content** (`:832-839`), so `addTextAreas` can be
  handed `"…SCROLLBARS_BOTH"` and must strip fifteen characters off the text. `grep -rn
  SCROLLBARS ij/` answers with this class's three lines and two `new TextArea(...)`
  constructions that do not come through here (`Fitter.java:68`, `Recorder.java:89`) — so
  **no caller of `addTextAreas` anywhere in ImageJ passes a suffix** and the two branches have
  never run. They are transcribed because the stripping is observable on the content, and the
  flag they set raises by name because no row can ask for it.
* **`getNextText` is the only `getNext*` with a literal macro key.** It spells `"text1"` and
  `"text2"` (`:1482`, `:1486`) where the other five look the field's label up in the dialog's
  own table. That is why `Convolver.decode_from_options` could be written at all — a widget-free
  stand-in for one reader — and why no equivalent could have been written for `getNextString`,
  which would have had to reproduce `_save_label`'s trimming and its `_0` uniquifier, i.e. the
  dialog. The method is deleted here and its two callers drive the real chain:
  `GenericDialog.dispose` → `finalizeRecording` → the first listener, which is ij1's own path.
* **`getNextText` is also the only one that can return `null`.** Its two arms are both guarded
  and `textAreaIndex++` is outside them (`:1489`), so a third call answers `None` where
  `getNextString` would answer `""`. No reachable caller takes it; transcribed because the
  obvious repair would be a divergence invisible from every caller that exists.

---

## 7. What the census could not see

`port_barrier`'s barrier census reads `flipped: []` for a second consecutive landing, and it
is sharper here than at #561: **four methods went from a bare `raise` to a full transcription
and the census did not notice.** `Convolver.make_button_panel`, `save`, `open` and
`action_performed` read `refuses` on both sides, because what they now reach is
`ij.io.OpenDialog` and `ij.io.SaveDialog`, whose `show_listener` seam is a raise until `ui/`
installs it at run time. A census of reachability cannot grade a transcription whose last call
is a seam — the modal-seam verdict an eighth time, and the first on methods a landing *built*.

`REFUSING_DEFS` and `WHOLE_BODY_REFUSALS` move by **different amounts** for the first time
(-3 against -5), and `add_text_areas` is the whole of the difference: it was a whole-body
refusal and is now a transcription with one guarded, unreachable raise left in it.

---

## 8. Declared and not paid

* **`ImagePlus.setGlobalCalibration`** — ADR 0007 §7's relocation, and therefore a human's
  ruling. `ij1/scale_dialog.py` and `ij1/image_properties.py` are the other two writers.
* **`arrange_grid`'s column-growth pass** — `Convolve...` is the tenth dialog behind it.
  `Calibrate...` is the eleventh: its text-area panel is 279 px wide against two columns the
  choice and the unit field make narrower.
* **`ij.measure.Minimizer`** — eleven of `Calibrate...`'s fourteen fitted functions, and now
  also the three the fitter could do, because the status protocol is shared.
* **`selectAll()` / `select(0, 0)`** — the flash both `save()`s make. A `Cell` carries text
  and no caret, so the highlight is in ij1 and not here. Three statements in `Convolver`,
  six in `Calibrator`.
* **`Recorder.disablePathRecording()`** (`Convolver.java:454`) — a *suppression* of a
  recording this port does not make, which is the one shape of absence that cannot be
  observed from outside. `Calibrator`'s listener does not have it, and the asymmetry is ij1's.
* **Text-event delivery** — `textValueChanged` on `textArea1` and not on `textArea2`. See §6.
* **`BatchProcessor.addButtons`** — the three-button panel, behind the *Test* button alone.
* **`java.awt.List.replaceItem`** (`Commands.java:107-108`) — `frame_commands`' `Edit` button
  can now open and lay out its dialog and cannot land its answers.
