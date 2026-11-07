# `Commands`: seven rows, one subsystem — #305

**[7 unbuilt rows backed by ij.plugin.Commands, across 3 submenus](https://github.com/aseeber/PyFiji/issues/305)**,
one of [#142](https://github.com/aseeber/PyFiji/issues/142)'s class tickets and the one that
turns out to be the control for the sizing rule
[#147](https://github.com/aseeber/PyFiji/issues/147) wrote down.

Read `src/pyfiji/ij1/commands.py` and `tests/test_commands.py`; this is the part that does not
belong in either.

## 1. The answer

**No row runs. All seven refuse by naming a mechanism, and not one of the seven is blocked
inside `Commands.java`.**

| | before | after |
| --- | --- | --- |
| `Commands` rows still `NotBuilt` | 7 | **0** |
| the backlog (`--pane backlog`) | 315 | 315 |
| the queue of undischarged rows (`destination_check --undischarged`) | 273 | **266** |
| live refusals (`--pane mechanism`) | 42 | **49** |
| `MECHANISM_NAMES` | 15 | **19** |

The backlog does not move and that is `simple-commands.md` §2's structural fact, not a
disappointment: `command_survey.is_built` returns `False` for every ADR 0018 refusal class, so
a row lifted from `NotBuilt` to `NeedsMechanism` changes *bucket* inside `BACKLOG` rather than
leaving it. What moves is the queue of rows that are **undischarged** — nobody's to answer —
and that is the criterion [#309](https://github.com/aseeber/PyFiji/issues/309) amended the
ticket template to ask for, after #300 went red on the count above.

| row | arg | ij1 arm | lines | what stops it |
| --- | --- | --- | --: | --- |
| `File ▸ Close` | `close` | `close()` `:79-92` | 14 | ~~`ij.gui.ImageWindow.close`~~ — **runs**, [#501](https://github.com/aseeber/PyFiji/issues/501) |
| `File ▸ Close All` | `close-all` | `closeAll()` `:95-131` | 37 | ~~`ij.gui.ImageWindow.close`~~ — **runs**, [#501](https://github.com/aseeber/PyFiji/issues/501) |
| `File ▸ Save` | `save` | `save()` `:58-69` | 12 | ~~`ij.io.SaveDialog`~~, re-aimed onto `IJ.saveAs` by #507 — **runs**, [#517](https://github.com/aseeber/PyFiji/issues/517) |
| `File ▸ Revert` | `revert` | `revert()` `:50-56` | 7 | ~~`ij.io.FileOpener`~~ — **runs**, [#510](https://github.com/aseeber/PyFiji/issues/510) |
| `File ▸ Quit` | `quit` | `:43-46` | 4 | ~~`ImageJ.quit`~~ — **runs**, [#630](https://github.com/aseeber/PyFiji/issues/630) |
| `Plugins ▸ Macros ▸ Startup Macros...` | `startup` | `openStartupMacros()` `:149-169` | 21 | a non-image top-level window |
| `Window ▸ Put Behind [tab]` | `tab` | `:41-42` | 2 | ~~`IJ.selectWindow`~~ — **runs**, [#613](https://github.com/aseeber/PyFiji/issues/613) |

(**Four of these seven strikethroughs were added late and three of them at once**, by #613.
#510 struck its own row and #501 and #517 did not, so this table said *what stops it* about
three rows that had been running for up to a hundred tickets. Nothing could see it: the
strikethrough is prose, the landings that owed it are named in `ij1/commands.py` where the
`MENU_ROWS`/`MENU_GAPS` partition **is** asserted, and no instrument reads a ticket document
for whether its findings have expired. The convention is `revert`'s and the lesson is that a
historical document which strikes some of its own rows is harder to read than one that
strikes none — a reader checking `Close` found a live-looking mechanism name.)

Four of the six mechanisms are new. The fifth, `ij.io.SaveDialog`, has been declared since the
queue existed and had exactly one row (`File ▸ Save As ▸ Tiff...`) until this one joined it. The
sixth, *a non-image top-level window*, was already the largest entry in the queue at twelve rows
and is now thirteen.

> **Three of the seven have since landed and the three readings above held unevenly.**
> [#501](https://github.com/aseeber/PyFiji/issues/501) built `ij.gui.ImageWindow.close` and
> ran `Close` and `Close All`, disproving the split this document drew between them — the
> save prompt `Close` was said to need is unreachable for both, because
> `ImageWindow.java:426`'s leading disjunct is `ij==null`.
> [#510](https://github.com/aseeber/PyFiji/issues/510) built `ij.io.FileOpener` and ran
> `Revert`, and the reading there was right about the class and wrong about the route:
> `FileOpener.revertToSaved:343-344` sends anything whose path does not end `.raw` to
> `IJ.openImage`, so the measured cell is an `ij.io.Opener` re-open plus
> `ImagePlus.setImage(ImagePlus)` — the second half this table's row did name — and the
> `ImageReader` arm underneath is the `.raw` fallback nothing measured. `ij.io.SaveDialog`
> retired separately, paid in full; `File ▸ Save` now waits on `IJ.saveAs`.

## 2. `SimpleCommands` is a lobby; this is a corridor

`simple-commands.md` §3 is the sizing rule this repo has been using since #147:

> **A class ticket's cost is not its line count and not its row count — it is the number of
> distinct subsystems its arms touch.**

That was measured on the class where the number is large: twenty arms, **eight** subsystems,
276 lines. `ij.plugin.Commands` is the same instrument pointed at the other end of the scale.
Seven arms, 97 lines between them, and **one** subsystem — lifecycle. A window coming off the
screen, a file being written, a file being read back, an application ending, a window coming to
the front.

So the rule survives its own control, and gains a corollary the eight-subsystem case could not
show: **the arms converging does not make the ticket cheaper.** Seven rows over one subsystem
still cost four new mechanism names, because the subsystem is absent whole. What converging
buys is not price but *shape*: paying `ij.gui.ImageWindow.close` would turn two of these seven
green on the same day, where `simple-commands.md` §4 measured the largest mechanism on that
class freeing four of twenty.

The reading a ticket author should take from the pair is that **subsystem count predicts the
number of names, and nothing predicts the number of rows a name frees except the name.** ADR
0014's #106 addendum already said the second half; this says the first.

## 3. Five things only reading the source says

**1. `close`'s five-arm ladder is a one-arm ladder, and the redundancy is ij1's own.** `:82`
reads

    if (win==null || (Interpreter.isBatchMode() && win instanceof ImageWindow))
        closeImage(imp);

and the terminal `else` at `:91` is `closeImage(imp)` as well. The batch conjunct can only be
true when `win` is an `ImageWindow`; an `ImageWindow` is not a `PlugInFrame`, a `PlugInDialog`
or a `TextWindow`, so it falls through the three middle arms to that same `else`.
**`Interpreter.isBatchMode()` at `:82` changes the outcome for no window there is** — in ij1,
not merely in PyFiji. Asserted off the transcription in
`test_the_batch_mode_conjunct_at_82_decides_nothing`, which walks the arms rather than
restating the conclusion.

This matters beyond the trivia: `ij.macro.Interpreter` is a declared mechanism with five rows
waiting on it, and a reader pricing `File ▸ Close` off a `grep` for the interpreter's name would
add a sixth. `mechanism_reach`'s `name` reading is exactly that grep, and it is why that column
is called *the sketch*.

**2. `:84` special-cases a class whose only relationship to this one is its name.**

    else if (win instanceof PlugInFrame && !"Commands".equals(((PlugInFrame)win).getTitle()))

`ij.plugin.frame.Commands` is the `Plugins ▸ Utilities ▸ Commands...` window — a `PlugInFrame`
(`frame/Commands.java:9`) with its own row, its own ticket and no import in either direction.
So `ij.plugin.Commands.close` declines to close it, by **title string**, and closes every other
plugin frame. Two classes called `Commands` in one condition, told apart by neither package nor
type.

**3. `closeAll` clears `changes` before every close, so the per-window save prompt is
unreachable from `File ▸ Close All`.** `:124-125` is `imp.changes = false;` then `imp.close();`,
and the confirmation is one `GenericDialog` asked for the whole set before anything closes
(`:104-118`). That dialog is gated on `!IJ.macroRunning()` (`:103`) — which is why
`command-effects.tsv`'s cell for the row reads `nimg=2>0` from a precondition holding
`img.chg=1` and records no dialog at all.

The consequence for the port is a split the row count hides: `File ▸ Close` needs
`ImageWindow.close`'s prompt **and** its teardown, `File ▸ Close All` needs the teardown and
provably never the prompt. One mechanism, two rows, two different halves of one method — which
is why `SITES` names the method and not the class.

**4. `Prefs.closingAll` has exactly one reader in ij1, and it is not in this file.**
`Commands.closeAll` sets it at `:120` and clears it at `:128`, eight lines apart;
`WindowManager.removeImageWindow:420` is the only place it is read, where it decides whether the
next current window comes off the activation stack or is nulled. So the flag is this method
telling the window manager *"stop re-electing a front window while I empty the list"*, written
in one file and obeyed 300 lines into another.

PyFiji's `window_manager.remove_image` implements the `!closingAll` arm and has no reader for
the flag, which is correct today for a reason worth writing down rather than leaving to be
rediscovered: with no row able to close a window, nothing can enter the loop that sets it.

**5. `File ▸ Save`'s measured cell took the one arm that needs no save dialog.**
`FileSaver.save` re-saves in place only when the image's title still equals its original
`FileInfo`'s file name **and** that file still exists (`FileSaver.java:42-52`). The harness
drove the row on `s.tif`, opened from `s.tif`, so it resaved and the cell reads

    files=o.tif:224:ff14f723;s.tif:72223:249b9eb4 > o.tif:224:ff14f723;s.tif:72503:a62a4922

— 280 bytes larger, no dialog, `img.chg=1>0`. A click on an image that has never been saved
takes the `else` at `:68`, which is `saveAsTiff()` and its `SaveDialog`. The reference is not
wrong; it is one arm of two, which is [#144](https://github.com/aseeber/PyFiji/issues/144)'s
fork arriving in a place nobody had looked for it — and the arm it measured is the one a menu
click reaches **least** often, since it needs an image that was opened from a TIFF and not
renamed.

## 4. What the reference could and could not see

Two of the seven have no usable cell, for two different reasons, and both are worth separating
from *"the row does nothing"* — `simple-commands.md` §5's five causes, two of them again:

* **`File ▸ Quit` is the only row of the class the effect reference could not run at all.**
  `command-effects.tsv` marks it `NOT RUN`, tier blank, with the note *"excluded: ends the
  JVM"*. It is therefore the one row here whose evidence is a reading of ij1 and nothing else,
  and the ticket body's tier column says `(not measured)` rather than guessing.

  > **It ran anyway, at [#630](https://github.com/aseeber/PyFiji/issues/630), and the cell is
  > still `NOT RUN`.** The exclusion is permanent rather than pending: `empty_cells.py`'s own
  > entry says the harness dropped the row *"rather than losing the whole launch and the
  > reference's own foundation"*, because `ImageJ.java:864`'s `Prefs.savePreferences` rewrites
  > the file every watched preference is read from and `System.exit(0)` takes the JVM the
  > watcher lives in. So this row is the tree's one worked example of a label leaving the
  > backlog with **no cell ever arriving**, and `tests/test_menus.py`'s
  > `test_no_row_in_the_backlog_reads_as_never_measured` carries the distinction it adds: a
  > row nobody has driven, a row the sweep drove and could not tier, and a row the sweep
  > **must not drive**.
* **`Plugins ▸ Macros ▸ Startup Macros...` ran for 115 ms and 116 ms and moved no watched
  key.** That is `simple-commands.md` §5's fifth cause exactly — work inside a subsystem the
  instrument does not watch. The subsystem is `ij.plugin.frame.Editor`: the row's whole
  observable is a text window opening, and the reference's key set is images, windows counted as
  image windows, the undo slot and the files on disk. Absence of evidence, and the fifteenth
  caution.

`openStartupMacros` also probes three file names in order — `StartupMacros.txt`, then `.ijm`,
then `.fiji.ijm` (`:154-163`) — and stops at the first that exists. On the target install that
is the **third**, which is the file `docs/wayfinder/startup-macros.tsv` reads and #72's popup
menu comes out of. So the two arms above it are misses on this machine and the row's live path
is the last of three, which a reader of the method would not assume.

## 5. The instrument this ticket broke, and why that is the finding

Adding the nineteenth mechanism turned two of `mechanism_reach --check`'s inequalities red
without a single edge in ij1's graph having moved. Both have one cause and it is a property of
the *metric*:

> **A spread taken as `max - min` measures its narrowest member.**

`ij.ImageJ.quit` has one reaching row in the whole 422-row population — `File ▸ Quit` itself —
so `guarded` rules out 421 of 422 and `partial` rules out the same 421. Measured, both
boundaries:

| boundary | narrowest before | narrowest after | widest | spread before | spread after |
| --- | --: | --: | --: | --: | --: |
| `barrier` | 358 | **1** | 362 | 4 | 361 |
| `transcribed` | 0 | 0 | 246 | 246 | 246 |

The `discrimination` clause asserts `barrier < transcribed`, which is #193's ruling that a
correct boundary *flattens* the reading. It held at 4 < 246 and failed at 361 < 246 — and the
barrier reading is **more** flat than before, not less: fifteen of the nineteen mechanisms read
exactly 358 and three more read 359, 361 and 362. Only `min` moved.

The `partial > guarded` clause failed for the same reason and needs the opposite repair. Its
finding — *an incomplete walk looks more discriminating than a complete one* — is about
mechanisms the walk can be blind **about**. A mechanism pinned to a single row has nothing to
be blind about, so the honest assertion for it is not the inequality but an equation:
`partial == guarded`, exactly, because the walk's three completions bought nothing. That is a
**stronger** claim than the one it replaces, which is what makes the exemption safe.

`mechanism_reach.NARROW` names the shape, is derived from the calibration and pinned by hand,
and is checked in both directions — so a second narrow mechanism is a finding rather than a
silent exemption. The generalisation, offered for the next tool that summarises a set with one
number: **a summary statistic over a vocabulary is a claim about the vocabulary's homogeneity,
and it goes wrong on the first heterogeneous member rather than degrading.** Two clauses, one
new datum, no defect anywhere in the thing being measured.

> **The member left at [#630](https://github.com/aseeber/PyFiji/issues/630), and nothing in
> the table moved.** `File ▸ Quit` runs, `ImageJ.quit` leaves `MECHANISM_NAMES`, `SITES` and
> `NARROW` in one commit, and `mechanism-reach.tsv` loses exactly those six lines with every
> other line byte-identical. So the narrowest reading in the file is still **1 of 422** —
> `Menus.uninstallPlugin` ties it, `Hotkeys.java:117` and nothing else — and both exemptions
> are exactly as necessary as they were. The section above is therefore not a story about one
> mechanism: the statistic went wrong on its first heterogeneous member, and removing that
> member buys nothing once a second has arrived, which is the generalisation standing rather
> than being repealed. A set whose first member's departure moves no number is a set that had
> stopped being about that member.

> **And the tie broke at [#655](https://github.com/aseeber/PyFiji/issues/655)**, which built
> `Menus.uninstallPlugin`. The paragraph above holds for the landing it describes and its
> last two sentences do not survive this one: the narrowest `guarded` reading in the table is
> now `java.awt.print.PrinterJob`'s **2 of 422**, because the member that tied the minimum
> was the one that left. So *removing that member buys nothing once a second has arrived* was
> true only while the second was still there, and the honest form is narrower — **a summary
> statistic that is stable across a departure is stable because two members agree, and it is
> a reading about the agreement rather than about the statistic.** `NARROW` is down to one
> member for the first time, which is the state in which a spread taken as `max - min` has
> nothing left to be a spread over.

## 6. Verification

```
python tools/command_survey.py --check
python tools/mechanism_reach.py --check
python .claude/ralph/destination_check.py 305
python -m pytest tests/test_commands.py
```

The destination oracle is the one that cannot be faked by a green ratchet: it re-derives the
seven rows out of PyFiji's own menu, asks the survey which bucket each lands in, and fails if
any is still `NotBuilt` or `an unbuilt arm`. `--check` on the survey asks the other question —
that PyFiji invents no label Fiji lacks and puts no row where Fiji does not — and it is the one
that would catch a `MENU_GAPS` key spelled from memory rather than off `menus.get_commands()`.
