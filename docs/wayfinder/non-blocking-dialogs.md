# The else-arm — #145's findings, and the arm #536 built

[#145](https://github.com/aseeber/PyFiji/issues/145) lifted `Process ▸ Filters ▸ Gaussian
Blur...`, `Process ▸ Math ▸ Multiply...` and `Process ▸ Math ▸ Divide...` out of
`executer.MECHANISM_GAPS`. It built no mechanism.

Those three rows had their arithmetic asserted against thousands of committed reference cells
by [#87](https://github.com/aseeber/PyFiji/issues/87) and
[#95](https://github.com/aseeber/PyFiji/issues/95), then sat refusing for two tickets each.
The sentence a user read said `PlugInFilterRunner` until #106 built it, and *"a non-blocking
GenericDialog"* after that.

## 1. The finding: a gap named an `if` and nobody read the `else`

`ij/gui/GUI.java:286-293`, whole:

```java
public static GenericDialog newNonBlockingDialog(String title, ImagePlus imp) {
    if (Prefs.nonBlockingFilterDialogs && imp!=null && imp.getWindow()!=null) {
        NonBlockingGenericDialog gd = new NonBlockingGenericDialog(title);
        gd.imp = imp;
        return gd;
    } else
        return new GenericDialog(title);
}
```

Two lines of body. The else-arm returns the dialog PyFiji has built since
[#86](https://github.com/aseeber/PyFiji/issues/86), and the guard's **first** conjunct is a
preference that is clear three ways over:

| source | value | where |
| --- | --- | --- |
| the field's declaration | `false` | `Prefs.java:191`, no initialiser |
| ij1's own `defaultOptions` | clear | `Prefs.java:584` sets `USE_FILE_CHOOSER` (bit 1) alone; this is bit 12 |
| the team's `IJ_Prefs.txt` | clear | `prefs.options2=2`, which is bit 1 |
| the running Fiji | `false` | `prefs-reference.txt:46`, read off the install |

So the mechanism was never owed by these rows. **The gap was a reading, and the thing that
makes that worth writing down is that nothing could have caught it.** `tools/claim_audit.py`
checks that no row waits on a mechanism PyFiji has *built*; it cannot check a gap that names a
branch ij1 never takes. Until a ticket tries to lift the row, a `MENU_GAPS` sentence is an
unasserted claim — which is `CONTEXT.md`'s *prefer measuring to reading* with a two-line
subject.

## 2. The guard is asserted in three terms, and the third is the one a reading misses

`gui.new_non_blocking_dialog` transcribes all three conjuncts and
`tests/test_non_blocking_dialogs.py` asserts the preference, the arm, and the **class** of the
object the arm returns.

`imp.getWindow()!=null` is the term worth naming: an `ImagePlus` nobody showed takes the
else-arm however the bit is set — ij1's javadoc says *"if … and 'imp' is displayed"*. So a
transcription that read the preference alone would be right about this install and wrong about
the mechanism. The non-blocking arm is a named absence, so a session that ticks
*Edit ▸ Options ▸ Misc ▸ Non-blocking filter dialogs* is told the row moved rather than handed
the wrong dialog.

## 3. What the two arms differ by, and why none of it can reach a cell

Six differences, **all on the non-blocking arm** — so the else-arm is not an approximation of
the subclass, it is the superclass ij1 itself hands back.

| # | difference | site |
| --- | --- | --- |
| 1 | `setModal(false)`, replaced by a `wait()`/`notify()` monitor | `NonBlockingGenericDialog.java:17`, `:47`, `:59`, `:65`, `:71` |
| 2 | `WindowManager.addWindow(this)` on the event queue — a Window-menu row | `:26-33` |
| 3 | a `WindowListener` on the image window, so closing the image cancels | `:34-45`, removed at `:77-81` |
| 4 | `windowActivated` → `toFront()` + `WindowManager.setWindow(this)` | `:96-100` |
| 5 | `IJ.protectStatusBar(false)` in the constructor | `:18` |
| 6 | `Recorder.resetCommandOptions()` before each listener, **for the subclass only** | `GenericDialog.java:1855-1856` |

**Both arms block the calling thread until OK or Cancel**, which is what makes the swap safe:
a filter's `showDialog` resumes at the same statement with the same fields read. The
difference is whether the *rest of the UI* stays live while it waits.

> **[#536](https://github.com/aseeber/PyFiji/issues/536) built five of the six.** 1 is
> `generic_dialog.GenericDialog.modal` and `ui/generic_dialog.run_modeless`; 2 is
> `NonBlockingGenericDialog.add_to_window_menu`, called from `ui/generic_dialog._open` on the
> GUI thread because that is the far side of ij1's `EventQueue.invokeLater`; 4 is
> `window_activated`, of which **only `:99` is live** — `toFront()` at `:98` is guarded by
> `e.getWindow() instanceof ImageWindow` and `GenericDialog` registers itself as a listener of
> nothing but itself (`GenericDialog.java:123`), so the javadoc above the method describes
> behaviour the method cannot produce. 5 is a sentence, because `IJ.protectStatusBar` has no
> writer in this port. 3 is the one that is still refused, and it is now the **whole** of the
> two-argument factory's refusal: `imp` is written by `GUI.java:289` alone, and
> `ui/image_window.ImageWindow` has no `addWindowListener`. 6 stays absent with the rest of
> `ij.plugin.frame.Recorder`.

Numbers 2, 3 and 5 are **structurally unreachable from a filter**, which is stronger than "no
cell records them": `imp` and `windowListener` are package-private fields of
`ij.gui.NonBlockingGenericDialog` (`:12-13`) and all four caller classes are in
`ij.plugin.filter`. `gd.imp = imp` at `GUI.java:289` is written by the factory and readable
only from `ij.gui`.

Number 6 is the only one that could move a reference key — `log` is one of the 41 — and it
moves it on the arm this factory does not return here. Number 7, `showHelp`'s
modal-versus-not `HTMLDialog` (`GenericDialog.java:1918-1923`), is conditional on the URL
starting with `<html>`; of the four callers only `RankFilters` calls `addHelp` at all, with an
`http` URL, so all 27 rows take the identical `MacroRunner` branch.

The construction difference is one line, not two: `NonBlockingGenericDialog`'s constructor is
`super(title, null)` (`:16`) and `GenericDialog(String)` is `this(title, null)` (`:96-98`), so
both reach `Dialog(null, title, true)` and the subclass then clears the modality.

## 4. The over-claim the ticket warned about, checked

#145's body said a separate reading had put `GUI.newNonBlockingDialog` behind 49 rows by
equating the inventory's `iface` column with the mechanism, and that the real count is **27 at
most, and 3 that land**. Both halves hold. Exactly four files under `ij/plugin/filter/` name
the factory — `Convolver`, `GaussianBlur`, `ImageMath`, `RankFilters` — and six more name it
outside that package (`PointToolOptions`, `RectToolOptions`, `Text`, `BrushTool`,
`OverlayBrushTool`, and the two obsolete `NonBlockingGenericDialog.newDialog` wrappers), every
one of them a tool-options dialog rather than a menu row.

The three that land are the three whose arithmetic was already built. The other 24 are rows
inside those four classes that PyFiji has not transcribed, and they still answer `NotBuilt`
with the class name, which is true of them.

## 5. What replaced the mechanism, and it is smaller

All three rows end `showDialog` with `return IJ.setupDialog(imp, flags)` — the *Process all N
images?* box. `ij.setup_dialog` transcribes it, and the shape is
`ij1/image_calculator.py`'s: a working row with one arm named.

Five ways out of `IJ.java:1250-1293`, and only one is a dialog:

| arm | site | PyFiji |
| --- | --- | --- |
| `imp==null` or the hotkey flag | `:1251-1254` | returns `flags`; `ij.hotkey` is a named absence |
| a composite in `COMPOSITE` mode | `:1258-1261` | transcribed with the mode test intact; no built row reaches it |
| macro options with `stack ` | `:1263` | `flags\|DOES_STACKS` |
| macro options **without** `stack ` | `:1266` | returns `flags` — **the arm the whole reference recorded** |
| no options, `stackSize>1` | `:1271-1292` | `NotTranscribed`, naming the box and the stack's own slice count |
| `stackSize==1` | `:1293` | returns `flags` — **the arm a single-plane click takes** |

Two consequences worth carrying forward:

* **A single-plane click works end to end.** `:1256`'s `stackSize>1` is the whole guard, so
  the commonest case needs nothing.
* **The reference's 90 `setupDialog` rows were all recorded on the `:1266` arm**, which is
  [#144](https://github.com/aseeber/PyFiji/issues/144)'s subject. That arm is transcribed, so
  the committed digests are reproducible — and two of #144's 19 candidate classes,
  `GaussianBlur` and `ImageMath`, get their answer from this transcription rather than from a
  probe.

## 6. `img.thr=none`, and the controlled comparison that settles it

`Gaussian Blur...`'s cell has two keys and one of them is `img.thr=none`, on **both**
specimens. It does not come from the runner. The precondition sets `thr=51-199` and
`61259-62009`, min never equals max, and `PlugInFilterRunner:123`'s `resetBinaryThreshold`
resets only when `minThreshold==maxThreshold && lutUpdateMode==NO_LUT_UPDATE`
(`ImageProcessor.java:835-838`). It is a no-op on both.

It comes from `setPixels(int, FloatProcessor)`, which `blurGaussian:187` calls once per
channel and which ends `setMinAndMax(...)` in three of its four overrides — and each of those
three clears the threshold:

```
ByteProcessor.java:471     minThreshold = NO_THRESHOLD;    inline, the method's last line
ShortProcessor.java:276    resetThreshold();
FloatProcessor.java:132    resetThreshold();               and :141, via resetMinAndMax
ColorProcessor             no setMinAndMax at all
```

**`Multiply...` and `Divide...` are the control, and it is a controlled comparison already
sitting inside the committed reference**: same runner, same precondition, flags differing only
in `PARALLELIZE_STACKS`, `ip.multiply()` writing in place instead of through `setPixels` — and
their cells carry no `img.thr` term at all. One path difference, one key.

**It lands on the `ImagePlus` because [ADR 0007](../adr/0007-image-data-model.md) put the
threshold there.** `Plane` is frozen and carries no threshold, so the assignment cannot live
in `image_processor.set_pixels` where ij1's does; it lives in `GaussianBlur.run`, the method
that holds the `ImagePlus`. `plugin_filter_runner.py`'s named absence for `:123` stays true:
the two are different lines with the same effect and only one of them fires on this data.

This is the **easy** instance of the ADR 0007 question
[#154](https://github.com/aseeber/PyFiji/issues/154) opens. There the reset lands on a
*detached* processor on one specimen and the image's own on the other, so which object holds
the threshold is the whole answer. Here the processor is the image's either way, so clearing
`imp.min_threshold` is unambiguously faithful — which is one data point for ADR 0007 keeping
the threshold on the `ImagePlus` rather than growing a processor object.

## 7. Two transcription gaps the lift exposed

Neither was visible while the rows refused, and both are the shape of gap only a click finds.

* **`ImageMath` had no `set_n_passes`.** ij1's is empty (`ImageMath.java:512-513`), so it read
  as nothing to transcribe. But `plugin_filter_runner._is_extended` tests for `show_dialog`
  **and** `set_n_passes` — Python cannot see `implements ExtendedPlugInFilter` — so without it
  the runner skipped `showDialog` entirely and ran `run(ip)` straight off `setup`'s flags. No
  dialog, no `IJ.setupDialog`, and a 17-slice stack quietly filtered on one plane **with the
  right answer for the wrong reason**: the cell matched. An empty method is what ij1 has; a
  missing one changes the interface.
* **`ImageMath.run` ignored the roi.** `image_processor.multiply` has no roi parameter by
  design — its docstring argues that slicing the caller's array is exact for MULT and would
  not be for `INVERT`/`GAMMA`/`LOG`/`EXP` — and #95 drove the `roi` group that way from
  `tools/image_math_survey.py`. The *row* had no such slicing, so it multiplied whole planes
  where ADR 0014's precondition sets `roi=32,32,16,16`. The trap inside the fix is the display
  range: ij1 reads `getMin()`/`getMax()` over the **whole** array before the switch, so the
  roi decides which pixels change and nothing else.

## 8. What each row costs, since the ticket asked

The ticket asked for the discounted bar's cost per row and #146 declined to answer it on a row
whose subject turned out to be another class. This one can, because all three rows are
genuinely one class each.

| what | size |
| --- | --- |
| `prefs.NON_BLOCKING_DIALOGS_BIT` | one `Bit`, one tuple entry |
| `gui.new_non_blocking_dialog` | 3-line body, 60-line docstring |
| `ij.setup_dialog` | 20-line body, five arms, one refusal |
| `calibration.get_units` | 7 lines, `pluralForm` inlined |
| `GaussianBlur.show_dialog` + `dialog_item_changed` | ~30 lines |
| `ImageMath.show_dialog` + `_get_value` + `dialog_item_changed` + `set_n_passes` | ~40 lines |
| `ImageMath._multiply`, the roi slice | 7 lines |
| the threshold clear in `GaussianBlur.run` | 2 lines |
| registration | two `MENU_ROWS`/`MENU_COMMAND` pairs, zero shared lines (#143) |

**Three rows, no new reference, no Fiji launch.** Every one of the six cells was already
committed, and the whole verification is `cs.precondition` plus `executer.run` plus
`cs.observable` — the instrument #49 built. That is the invariant tier's fan-out argument
arriving on specimen-dependent rows: what fans out is not the *tier*, it is whether the row's
evidence is already in the repository.

## 9. What #536 found, and why it is the opposite of what #145 found

#145's finding was *a gap named an `if` and nobody read the `else`*: three rows were waiting on
a mechanism their own branch never reached. #536's is one statement further on and runs the
other way — the two rows that really did reach `GUI.newNonBlockingDialog(String)` were stopped
by the statement **after** it, and so is the third caller nobody had checked.

| label | builds the dialog at | stops at | distance |
| --- | --- | --- | --- |
| `Process ▸ Batch ▸ Macro... ` | `BatchProcessor.java:124` | `:125`'s `addPanels`, reaching `gd.addPanel` at `:282` | 1 statement |
| `Process ▸ Batch ▸ Virtual Stack...` | the same line | the same method at `:291`, because `:276` tests `virtualStack==null` | 1 statement |
| `Edit ▸ Options ▸ Fonts...` | `Text.java:49` | `:55`'s `gd.addSlider("Size:", 9, 200, fontSize)` | 6 statements |

`gd.showDialog()` is at `BatchProcessor.java:142` and `Text.java:70`. **So no menu row in ij1
reaches `NonBlockingGenericDialog.showDialog` at all**, and the monitor, the `Window`-menu
registration and the `windowActivated` that make this class what it is are unreachable from
every label that waited on it. `tests/test_non_blocking_generic_dialog.py` counts those
distances off `build/ij1src` rather than restating them.

Three consequences, and the third is the one that outlives this ticket — [#291](https://github.com/aseeber/PyFiji/issues/291) is where `Fonts...` is grouped with the other seven unbuilt `Edit ▸ Options` rows:

* The mechanism retired from `command_survey.MECHANISM_NAMES` **freeing no label** — the first
  of the seven retirements in that table to do so. The queue is the same length; two labels
  re-filed onto `GenericDialog.addPanel` and one did not move.
* `Fonts...` stays filed under `a non-image top-level window` for `ij.plugin.Text`, and that is
  still the right name: the port has no line of `ij.plugin.Text`. What #536 adds is where it
  *would* stop if it had one, and that paying it costs `Colors.colors2`
  (`roi_defaults_dialog.get_color_name` names it absent), `Colors.getColors`,
  `Colors.colorToString2` and eight `TextRoi` statics before `addSlider` is even reached.
* **`GenericDialog.addSlider` is the mechanism `Fonts...` is really behind**, and it needs a
  measurement this repository does not have: `docs/wayfinder/awt-peer-metrics.tsv` has
  `Button`, `Checkbox`, `Choice`, `Label`, `TextField` and `Panel`, and no `Scrollbar`.
  `addSlider`'s widget is a `java.awt.Scrollbar` and a `TextField` inside a *nested*
  `GridBagLayout` (`GenericDialog.java:1002-1016`), which is the pair `addTextAreas`' refusal
  already says `arrange_grid` has never been shown. Taking that measurement is a JVM probe,
  which is a ticket with a desktop on it.

**All three consequences were graded by [#623](https://github.com/aseeber/PyFiji/issues/623),
which built `ij.plugin.Text` and made the row run. Two held and one was already false when it
was written.**

* The first holds exactly. The mechanism really did free no label at #536, and the label it
  did not free took 87 further tickets to leave.
* The second is **false in its first clause and right in its bill**. *"That is still the right
  name: the port has no line of `ij.plugin.Text`"* — the second half was true and the first did
  not follow from it. `Text.showDialog:49` builds a `GUI.newNonBlockingDialog`, which is a
  `GenericDialog` subclass and not a window, so `a non-image top-level window` was never the
  right name for this row however much of `ij.plugin.Text` was missing. The bill underneath it
  was right in three of four names — `Colors.colors2`, `Colors.getColors` and
  `Colors.colorToString2` all had to be written, and the `TextRoi` statics came to **seven**
  rather than eight (`defaultFont` has no reader on this path).
* The third is **false and was false on the day it was written**: `addSlider` was built at
  [#545](https://github.com/aseeber/PyFiji/issues/545), eight tickets before this document
  said `Fonts...` was *"really behind"* it, and `docs/wayfinder/awt-peer-metrics.tsv` grew its
  `SliderPanel` rows on the same landing. The JVM probe this bullet called for had already been
  taken. So the row spent 78 tickets filed behind a mechanism of the wrong kind and described
  as waiting on a second one that existed — which is the sharpest thing this page has to say
  about queue entries: **a name and a bill both go stale silently, and only transcribing the
  class reads them.**
