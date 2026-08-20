# The mechanism that was four lines: `IJ.showMessageWithCancel` — #167

**[The silent divergence #150 found in `Find Maxima...`](https://github.com/aseeber/PyFiji/issues/167).**
[#150](https://github.com/aseeber/PyFiji/issues/150) swept 27 rows for the modal
message-box host and found exactly one gap that was not a refusal: `maximum_finder` cleared
`use_min_threshold` where ij1 asks the user first, and defended it as *"ij1's own outcome
once the warning has been shown once"*.

The sentence is true. **Its reason is wrong, and correcting the reason removed the
mechanism.** `IJ.showMessageWithCancel` is not a modal dialog PyFiji has no equivalent of;
it is four lines over a `GenericDialog`, which PyFiji has had since #86.

```java
public static boolean showMessageWithCancel(String title, String msg) {
    GenericDialog gd = new GenericDialog(title);
    gd.addMessage(msg);
    gd.showDialog();
    return !gd.wasCanceled();
}                                                             // IJ.java:876-881
```

## 1. The decision

> **The threshold warning is transcribed whole — the box, `thresholdWarningShown`, and the
> `return false` at `:179`. Nothing is refused, because nothing is missing. What is left
> over is a *window*, which every dialog row shares, and one `java.awt.Canvas`.**

`docs/wayfinder/message-box.tsv` is the measurement, taken off ij1 1.54p under `jjs` with
no Fiji launch and no window shown (`tools/message_box_reference.js`). Six rows, one arm —
the macro arm, which is the arm every reference in this repo is taken on and the arm
PyFiji's own dialog walks. `tests/test_plugin_filter_runner.py` holds PyFiji against every
one of them.

## 2. Three things the ticket had wrong, and the third is the answer

**`thresholdWarningShown` is not a static.** It is `private boolean` at `:82`, sitting among
six `private static` parameters (`:47-74`) that *are* the remembered dialog settings —
PyFiji spells those six as module globals and this one, correctly, as an attribute. So it
does not mean *"the user has been warned once this session"*. It means **once per dialog**,
and `dialogItemChanged` runs at least twice per dialog: `dispose()` calls
`finalizeRecording`, which calls the first listener (`GenericDialog.java:1573-1590`), and
`showDialog:151` calls it again.

**So the `:179` veto is unreachable, in both arms, for two different reasons.** Under macro
options the box is a `GenericDialog` that shows nothing and answers **OK**, so `!answer` is
false whatever `previewing` says — measured, row `flag cleared, previewing false`, which
puts ij1 in the exact state `:179` needs and still gets `true`. Outside a macro, the first
call is `finalizeRecording`'s and runs with `previewing` still true (`:145` precedes
`:147`), and `&& !previewing` **discards** that answer — so the flag is set before the only
call that would act on a cancel. A user's Cancel cannot reach the line written for it.

**And the outcome PyFiji already produced was ij1's, on the first invocation as much as the
second.** `showDialog` on the provoking specimen returns `415` — `DOES_ALL|NO_CHANGES|NO_UNDO`,
not `DONE` — with `useMinThreshold` false. The row runs. What was missing was never the
outcome; it was the reason, and a reason nobody could check.

## 3. `:182` unticks the wrong checkbox, and that is what makes the flag load-bearing

`showDialog` adds Strict (`:134`), Exclude edge maxima (`:135`), Above lower threshold
(`:136-137`) and Light background (`:138`). So `checkboxes.elementAt(1)` — the box `:182`
clears with the comment *"reset 'Above Lower Threshold' checkbox"* — is **Exclude edge
maxima**. Measured off ij1's own `getCheckboxes()`, row `checkbox order`.

The consequence is not cosmetic. The provoking box survives the warning, so the condition is
still true at `:151`, and only `thresholdWarningShown` stops a second warning about one
tick. Under macro options the untick could not have helped in any case: `getNextBoolean`
reads the options string and discards the widget (`GenericDialog.java:1347-1351`), which is
also why the flag's absence was invisible in every reference this repo has taken.

Transcribed as ij1 wrote it. It is visible on screen: after the warning, *Exclude edge
maxima* silently clears and *Above lower threshold* stays ticked with `useMinThreshold` false
underneath it.

## 4. What is still absent is a `Canvas`, and it is refused where it is *used*

A window needs the one component ij1 builds for a message with a newline in it:
`ij.gui.MultiLineLabel` (`GenericDialog.java:794-795`), a `Canvas` whose height is its own
line count rather than the peer's. That was already a named absence of `generic_dialog`, and
it still is.

**What moved is where PyFiji notices.** The refusal was in `add_message`, so a *geometry*
absence fired at *build* time — and under macro options `showDialog` returns at `:1509-1512`,
before `_add_buttons` and before `layout`, so nothing is ever measured. Every one of ij1's
three multi-line `showMessageWithCancel` messages was therefore refused on the arm where ij1
shows nothing at all. The check is now the first thing `layout` does, above the measurer,
because the component is missing whether or not a toolkit is installed.

Twelve of ij1's twenty-one `showMessageWithCancel` sites pass a single-line message and
nine pass a multi-line one. Under macro options all twenty-one work.

## 5. What this is worth to the queue, measured

`tools/command_survey.py --pane mechanism` ranks the mechanism queue, and *"a modal message
box"* stands at **one** row. That row is `ij.plugin.SimpleCommands`' `IJ.showMessage`, which
builds an `ij.gui.MessageDialog` — a raw modal `java.awt.Dialog` with no macro escape, and
genuinely absent. `IJ.showMessageWithCancel` was never in the queue at all.

So one mechanism name covers two classes, and only one of them is a mechanism.
`tools/mechanism_reach.py` already holds both as separate sites of one name
(`QUESTION_SITES`), which is the vocabulary the split needs.

**29 of `command-effects.tsv`'s 422 rows sit on a class with a `showMessageWithCancel` call
site** — `ij.plugin.Hotkeys` 7, `ij.plugin.Options` 7, `ij.plugin.StackEditor` 3,
`ij.plugin.frame.ContrastAdjuster` 3, and nine classes with one each. Whether any given row
*reaches* its class's site is a per-row judgement and not a query, which is #166's ruling and
unchanged. What changed is that reaching it is no longer a reason to refuse.

Two rows are the immediate consequence and neither is touched here, on #163's grounds:
`z_projector`'s inverting-LUT branch (`ZProjector.java:150-153`, single-line message) and
`lut_applier`'s `applyRGBStack` (`LutApplier.java:112`, three lines) both raise
`NotTranscribed` naming this call. They are
[their own ticket](https://github.com/aseeber/PyFiji/issues/194).

## 6. And a third caller of `reset_binary_threshold`

`showDialog:122` is `ip.resetBinaryThreshold()` and was not transcribed, so an image left
binary by `Make Binary` or `Convert to Mask` — a degenerate `min==max` pair under
`NO_LUT_UPDATE` — read as thresholded here and got an *Above lower threshold* checkbox ij1
does not show. One line, and it is the line that decides whether this whole branch exists.
Found while building the specimen: the reference's threshold is `100..255` **so that this
call leaves it alone**, and getting that wrong would have measured a dialog with no
checkbox on it.

## 7. Verification

```
"C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe" \
    -cp C:/Utility/Fiji.app/jars/ij-1.54p.jar tools/message_box_reference.js
python -m pytest tests/test_plugin_filter_runner.py
```

Six measured rows, all of them PyFiji's answers too, plus five tests that go where the
reference cannot: the windowed arm's two named absences, `:880`'s `!wasCanceled` against a
dialog that *was* cancelled, the off-by-one asserted by **label**, and the row's outcome on
both sides of `:171`'s condition. No Fiji launch, and `isShowing` is `0` before and after —
which is the control worth having, because `Window.getWindows()` goes from 0 to 1 and means
nothing: a `GenericDialog` is a `Dialog` whether anybody shows it or not.
