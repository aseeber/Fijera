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
no Fiji launch and no window shown (`tools/message_box_reference.js`). **Eleven rows**, one
arm — the macro arm, which is the arm every reference in this repo is taken on and the arm
PyFiji's own dialog walks. `tests/test_plugin_filter_runner.py` holds PyFiji against every
one of them. Six rows here are #167's; the last five are
[#194](https://github.com/aseeber/PyFiji/issues/194)'s and are §8.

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

**Three of those twenty-one are sites PyFiji has, and all three are multi-line **—** which
[#194](https://github.com/aseeber/PyFiji/issues/194) measured after this paragraph and §5
below sent it looking for a difference that is not there. See §8.

## 5. What this is worth to the queue, measured

`tools/command_survey.py --pane mechanism` ranks the mechanism queue, and *"a modal message
box"* stands at **one** row. That row is `ij.plugin.SimpleCommands`' `IJ.showMessage`, which
builds an `ij.gui.MessageDialog` — a raw modal `java.awt.Dialog` with no macro escape, and
genuinely absent. `IJ.showMessageWithCancel` was never in the queue at all.

> **CORRECTED BY [#509](https://github.com/aseeber/PyFiji/issues/509), 2026-10-02.** The entry
> stands at one row again and it is a different one: `Open Next`, through
> `ij.gui.YesNoCancelDialog`. The sentence above is wrong in one word and this page spent §8
> arguing from it. `ij.gui.MessageDialog` is genuinely absent and `IJ.showMessage` is **not
> that class** — `IJ.java:816-817` is `else System.out.println(msg)` under a javadoc at `:803`
> promising exactly that, so a headless PyFiji writes the line and the three rows filed here
> ran. §8's refusal to split was right and is now right for a second reason; see §8's own
> note. `the-headless-message-box.md` is the whole of it.

So one mechanism name covers two classes, and only one of them is a mechanism.
`tools/mechanism_reach.py` already holds both as separate sites of one name
(`QUESTION_SITES`), which is the vocabulary the split needs.

**29 of `command-effects.tsv`'s 422 rows sit on a class with a `showMessageWithCancel` call
site** — `ij.plugin.Hotkeys` 7, `ij.plugin.Options` 7, `ij.plugin.StackEditor` 3,
`ij.plugin.frame.ContrastAdjuster` 3, and nine classes with one each. Whether any given row
*reaches* its class's site is a per-row judgement and not a query, which is #166's ruling and
unchanged. What changed is that reaching it is no longer a reason to refuse.

Two rows are the immediate consequence and neither is touched here, on #163's grounds:
`z_projector`'s inverting-LUT branch (`ZProjector.java:150-153`) and `lut_applier`'s
`applyRGBStack` (`LutApplier.java:112`) both raise `NotTranscribed` naming this call. They
are [their own ticket](https://github.com/aseeber/PyFiji/issues/194), **and both are paid**
— see §8, which also corrects this sentence: it called `ZProjector.lutMessage` a
*single-line message*, and it is three lines. The ticket was sized on that difference.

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

Eleven measured rows, all of them PyFiji's answers too, plus the tests that go where the
reference cannot: the windowed arm's two named absences, `:880`'s `!wasCanceled` against a
dialog that *was* cancelled, the off-by-one asserted by **label**, and the row's outcome on
both sides of `:171`'s condition. #194 added three more — both arms of `ZProjector.run2`'s
answer (`tests/test_zproject.py`), both arms of `applyRGBStack`'s
(`tests/test_thresholder.py`), and the retirement ratchet in §8. No Fiji launch, and `isShowing` is `0` before and after —
which is the control worth having, because `Window.getWindows()` goes from 0 to 1 and means
nothing: a `GenericDialog` is a `Dialog` whether anybody shows it or not.

## 8. #194: both rows paid, and the difference the ticket was sized on is not there

> **`ZProjector.run2` and `LutApplier.applyRGBStack` call `IJ.show_message_with_cancel` for
> real. What each still owes on the windowed arm is `ij.gui.MultiLineLabel`, refused in
> `GenericDialog.layout` — and it is the same debt at all three sites, including the one
> #167 already paid.**

§4 and §5 above both call `ZProjector.lutMessage` single-line, and
[#194](https://github.com/aseeber/PyFiji/issues/194) inherited the reading and made it the
ticket's shape: *"one row is complete in both arms and one is not"*. It has **two newlines**
(`ZProjector.java:33-36`) and reaches `MultiLineLabel` exactly as the other two do. So there
is no per-row difference to record anywhere, and the two rows this ticket paid owe precisely
what the row #167 paid owes.

The correction is measured rather than re-read, which is the point of the five new rows:

| what | how |
| --- | --- |
| the message | `ZProjector.lutMessage` is `public static final`, so ij1 hands over the real string; `LutApplier:112-115` composes its own and the reference composes it the same way |
| the component | `gd.addMessage(msg)` then `gd.getMessage().getClass().getName()` — `addMessage` picks off `text.indexOf('\n')>=0` alone (`GenericDialog.java:792-796`) and `getMessage()` (`:1651`) hands the choice back |

`ij.gui.MultiLineLabel` in the `answer` column of a `message label` row **is** a refusal
PyFiji still owes; `java.awt.Label` would have meant the site was finished in both arms.
All three read `ij.gui.MultiLineLabel`. Measuring the component rather than counting
newlines is what makes the row a claim about ij1's behaviour instead of about a string, and
it costs no window: this is still §7's `jjs` run with `isShowing 0 -> 0` throughout.

### Same table, not a second one

The two call sites went into `message-box.tsv` rather than into a new file. The schema
(`case / arm / answer / note`) took them unchanged, the arm is the same `macro`, and the
hard part of this harness — the `Run$_167` thread-name gate that makes `Macro.getOptions()`
non-null at all — would have had to be duplicated for two rows measuring the same call.

### The mechanism queue does not split, and §5's caution stands anyway

> **RE-CHECKED BY [#509](https://github.com/aseeber/PyFiji/issues/509), 2026-10-02, and the
> answer held through the one thing that could have broken it.** This section's reason is
> *arithmetic over a one-row queue*, and between #194 and #509 the entry grew to **four**
> labels — so for four tickets the argument below was being quoted while its premise was
> false. #509 took three of the four out by building `IJ.showMessage`, and the entry is at one
> row again. Two things were therefore re-derived rather than assumed: the `SITES` set already
> lists `("ij.gui.YesNoCancelDialog", "<init>")`, so a rename moves no site; and
> `mechanism_reach.DERIVES` pins three labels through `IJ.showMessageWithCancel`, which is
> **built** and is not `YesNoCancelDialog`, so a rename orphans three citations and the clause
> that checks them. The queue did not split, and *the reason to split expired by being paid
> rather than by being argued*.

§5 asks whether *"a modal message box"* should split, since it names two classes and only
one is a mechanism. It should not, and the reason is arithmetic: the queue is a queue of
**rows**, `MECHANISM_GAPS` holds one row under that name (`SimpleCommands`' `IJ.showMessage`
— `ij.gui.MessageDialog`, genuinely absent), and neither row #194 paid was ever in it.
Both were refusals on an *arm* of a row that already runs, which `applyRGBStack`'s own
docstring said was the honest way to count them. Renaming a one-row queue would also break
`tools/mechanism_reach.py`'s two-way check between `SITES` and `MECHANISM_NAMES`, and
`QUESTION_SITES` there is fixed history: it is the site set #150 read by hand, and the
calibration compares against it.

What replaces the split is that the name can no longer be read as one class from inside the
code: `IJ.show_message_with_cancel`'s docstring separates the two, and **no live refusal in
the tree names `showMessageWithCancel` any more** — which is checkable, and is checked.

### What is left

`LutApplier.apply`'s COLOR_RGB arm still refuses, one statement later than it did:
`:52-53`'s `((ColorProcessor)ip).caSnapshot(false)` and `ContrastAdjuster.update()` run
after either branch and are genuinely absent. So `apply_rgb_stack` is a complete method
its caller cannot reach — #147's rule that a built arm and a working row are two
deliverables, showing up as a live example.

## 9. #195: the sentence §6 made false stayed on the page for a ticket

§6 records that `showDialog:122` was not transcribed and that #167 built it. It did not record
that the **docstring three lines above the new call went on saying the opposite**, and nothing
in the tree could have said so:

> ~~*"`ip.resetBinaryThreshold()` (`:122`) is a named absence"*~~

That sentence sat at `maximum_finder.py:565` while `:595` — the first statement of the same
method's body — called `imp.reset_binary_threshold()` under the comment `# :122`, citing the
very line the docstring called missing. Both were written by #167, in the same commit.

**No ratchet here reads a claim in that direction.** `claim_audit` audits *you said you wait on
X and X is built*; `MECHANISM_GAPS` counts refusals; `--pane mechanism` ranks what refuses. An
absence that stops being true simply stops being anything, and the hundred-and-thirteenth
caution's *"an absence named in a docstring owes either a raise that cites it or a sentence
saying which arm the code takes instead"* had no oracle for the third case, where the sentence
is there and has gone false.

[#195](https://github.com/aseeber/PyFiji/issues/195) built one: `tools/silent_arms.py` sweeps
`src/pyfiji` for a call named absent whose snake form the same module calls live. Sixteen raw
candidates, **this one defect**, and the other fifteen sorted by three derivations and two
pinned readings. The ticket's own headline predicate — *does the naming method return normally*
— came back 146 of 146, which is why the finding is the polarity and not the population.

The sequel worth carrying: **the sweep then fired on the fix.** Striking the old wording keeps
it readable and keeps it spelling the claim, so the repair looked exactly like the defect until
the tool learned this tree's correction idiom — a `~~strike~~` carrying a ticket number. That
gate exists because the fix was applied and the tool re-run, which is now a rule in
`docs/agents/testing-instruments.md`.

## 10. #620: the site that was never this mechanism outlived the correction by 286 tickets

[#620](https://github.com/aseeber/PyFiji/issues/620) built `ij.gui.YesNoCancelDialog`,
`File ▸ Open Next` ran, and `a modal message box` retired from
`command_survey.MECHANISM_NAMES` with its last label. What it found on the way out is a
defect in the *other* half of §8's re-check — the half that sentence treated as the safe
one.

§8's 2026-10-02 note re-derived two things before declining the split, and both readings
were correct about what they asserted:

> *"the `SITES` set already lists `("ij.gui.YesNoCancelDialog", "<init>")`, so a rename
> moves no site; and `mechanism_reach.DERIVES` pins three labels through
> `IJ.showMessageWithCancel`, which is **built** and is not `YesNoCancelDialog`."*

The second clause is the finding read one step further than #509 read it. `SITES` listed
**three** nodes for this mechanism:

    ("ij.IJ", "showMessageWithCancel"),       # IJ.java:876
    ("ij.gui.MessageDialog", "<init>"),       # MessageDialog.java:13
    ("ij.gui.YesNoCancelDialog", "<init>"),   # YesNoCancelDialog.java:13,17

The third is what the one surviving label reached and what #620 built. The second is
genuinely absent and genuinely this mechanism, reached only through `IJ.showMessage`'s
`ij!=null` arm, which a headless PyFiji does not take. **The first was never this mechanism
at all.** `IJ.java:876-881` is `new GenericDialog(title)`, `addMessage`, `showDialog`,
`!wasCanceled()` — four statements over a class this port has built since #42 — and this
page's own §2 is where that was established, 286 tickets before the name retired.

So a built method of a different class sat in the mechanism's reach the whole time, and
every `sealed`/`partial`/`name` reading of the entry in `docs/wayfinder/mechanism-reach.tsv`
counted the rows that could get to a `GenericDialog`. The sharpest confirmation is one
column over: all **three** of `mechanism_reach.DERIVES`' citations for this mechanism —
`Reset... `, `Remove Shortcut...` and `Stack to Images` — derived through that one node.
Three witnesses this tree re-grades on every run were each *correct about the hop* and each
wrong about what the hop led to, and nothing went red, because a witness only has to find
**a** path to **a** declared site.

**The kind of defect this is.** Three landings immediately before it each found a different
way to inflate a site set: #613 seeded both overloads where the row reached one, #614 seeded
first callers standing in for a subject ij1's graph has no node for, #615 seeded a base class
the one label never touches. All three were defensible readings of ij1's call graph that
turned out to measure the wrong thing. This one is new in kind — **the site was contradicted
in writing, in this tree, by a docstring that had been correct for 286 tickets**. It was not
unreachable, it was unread.

`--check` cannot see any of the four, because a site set is authored rather than derived. It
grades the *keys* of `SITES` against `MECHANISM_NAMES` and never asks the question the four
share: *does this method still build the class the entry is named after?* That question is
written down here rather than implemented, because answering it needs a reading of ij1's
source per site and this tree has no instrument that does one.
