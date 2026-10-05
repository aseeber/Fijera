# `Plugins ▸ Install... `, and the eleven lines between a call graph and a click

[#339](https://github.com/aseeber/PyFiji/issues/339). The reading behind
`src/pyfiji/ij1/plugin_installer.py`'s `run` and `install`, and the correction it makes to a
row that had been pre-answered in writing.

Every line number is `build/ij1src/ImageJ-1.54p/ij/plugin/PluginInstaller.java` unless it
says otherwise.

## 1. The ruling

> **`Plugins ▸ Install... ` waited on `ij.io.SaveDialog`, not on the menu rebuild.**
> `install`'s destination fork (`:61-91`) has a **second chooser** as its fall-through
> (`:86`), and two arms that skip it — both selected by the file name the user picked out of
> the *first* chooser. So the `Menus.updateImageJMenus()` at `:97` is the row's **second**
> gap, eleven lines further down, and a click that takes the fall-through never arrives.

The row was `executer.MECHANISM_GAPS`' thirteenth label on that mechanism, joining the twelve
`File ▸ Save As` already there. No vocabulary was added: `command_survey.MECHANISM_NAMES`
had declared `ij.io.SaveDialog` since [#106](https://github.com/aseeber/PyFiji/issues/106)
and `mechanism_reach.SITES` sited it on `SaveDialog.<init>`, which is the node
`PluginInstaller.install:86` reaches.

### 1a. Addendum, [#482](https://github.com/aseeber/PyFiji/issues/482): the ruling was half right

`ij1/save_dialog.py` built the chooser, and this row did **not** turn green. The ruling above
read `:86` as one gap when it is two: the chooser is the statement's subject and
`Menus.getPlugInsPath()` is its **second argument** — the same read `:67` and `:76` refuse at
on the two arms that skip the chooser. So the row's gap was never *behind* the chooser, it was
*beside* it, and all three arms of the destination fork now stop on one absence where they
stopped on two.

What survives of §1 is the correction it was written for. #315's hand-off had the row
pre-assigned to `:97` by a call graph, and that is still wrong: `:97` is not what a click
reaches first. What §1 got wrong was the second half of its own sentence — *not on the menu
rebuild* — because the mechanism named for the rebuild is exactly where the row landed when
the chooser was paid. A reading that is right about the statement and wrong about the argument
looks identical to a right one until somebody builds the thing it named.

### 1b. Addendum, [#515](https://github.com/aseeber/PyFiji/issues/515): the name moved and the row did not

The mechanism §1 argued this row must *not* be filed under, and §1a then filed it under, has
been **retired**. `a menu bar that gains a row after the build` covered both of ij1's
run-time writers of a menu row; #515 built one of them — `ui/main_window` is now the tree's
peer, so `Menus.installPlugin`'s `menu.add(item)` draws — and the two `Plugins ▸ Shortcuts`
rows that reached ij1 through it ran. The half `:97` is on got spelled on its own, as
`a menu bar rebuilt and replaced after the build`, and this row carried that for one ticket —
see §1c for where it went next.

**Nothing about the row changed.** Three tickets have now re-read its refusal — #482 moved
the *reason* at `:86`, #500 left it there, #515 changed only the name of the thing behind
`:97` — and none has moved the statement it stops at. §2's lesson survives all three
intact: the walk reports that a path exists, and a row's gap is the first absence on the
path a click takes.

### 1c. Addendum, [#529](https://github.com/aseeber/PyFiji/issues/529): the last absence is gone and a ruling is what is left

That ticket built `Menus.updateImageJMenus`, so the name §1b re-filed this row onto is
retired too, one ticket after it was created. **And this time the row's refusal is not an
absence at all.** Every statement of `install` now has a counterpart in this package:
`ij1/save_dialog.py` is `:86`'s subject (#482), `menus.plugins_path` is the read it takes as
its second argument, `plugin_installer.save_plugin` is `:93`, and `menus.update_imagej_menus`
is `:97`.

What stops the row is that a faithful `Install... ` writes a file into the **measured
install's** `plugins/` folder and then rebuilds the bar over it, and nobody has decided that
PyFiji may. [ADR 0017](../adr/0017-install-tiers.md) is *read* the install;
[ADR 0020](../adr/0020-python-plugin-contract.md) says where PyFiji's own plugin rows come
from and not where an installed file lands; and `tools/write_census.py` exists because a
write PyFiji makes is a thing somebody has to have decided — it records this class as one
whose single row does **not** reach a write, since the harness drives it with
`path=<tmp>/o.tif` and `.tif` fails `validExtension` three statements into `run`.

So the mechanism is `a plugins directory PyFiji may write into`, the first
`MECHANISM_NAMES` entry whose subject is a decision rather than a thing, and the two
directory arms stay above their `mkdir` for a new reason: that `mkdir` is itself a write
under the same folder, so it is on the far side of the same question as the file below it.

**Four tickets, four accounts of what is in front of `:86`, and `:86` every time.** That is
the clearest specimen this tree has of ADR 0018 §3's rule — a refusal names the *first*
absence on a path, and being right about which statement stops a row says nothing at all
about being right about why.

## 2. What it corrects, and the shape of the mistake

[#315](https://github.com/aseeber/PyFiji/issues/315) is the ticket that declared
`Menus.updateImageJMenus` as the second ij1 door into
`a menu bar that gains a row after the build`, because `mechanism_reach --check`'s
`second-reading` clause refused `Help ▸ Refresh Menus`' sentence until it was declared. That
widening reached `PluginInstaller.java:97` as a third caller, and #315's own hand-off said so:

> **`PluginInstaller.java:97` IS THE THIRD CALLER OF `Menus.updateImageJMenus`**, so #339
> (`Plugins > Install...`, 1 unbuilt row) is already sited and will land on `a menu bar that
> gains a row after the build` through the door this ticket declared.

**Every word of the premise is true and the conclusion is wrong.** `:97` is a real call, the
mechanism really is sited on it, and the row really does reach that statement — on two of its
five shapes. What a call graph cannot see is a `SaveDialog` eleven lines above, inside an
`if (dir==null)` whose `dir` was decided by a string test on the file's name. The walk reports
*a path exists*; a row's gap is *the first absence on the path a click takes*, and those are
two different questions.

`mechanism_reach.py`'s own `--check` note says the same thing from the other side —
*"NOT checked, and not checkable by any query: whether a row is gated"* — and #150 is where
that note came from. This is the first time the ungated half has produced a **mis-assignment
of one row to one mechanism** rather than an over-count of a mechanism's reach, and the only
instrument that could tell was driving the fork once per filename.

## 3. The fork, driven per shape

`install` classifies the path three ways before it does anything (`:31-37`) and renames it
twice (`:52-60`), and only then chooses a directory:

| statement | test | destination |
| --- | --- | --- |
| `:63` | `isLibrary` — `.jar` and no `_` in the name (`:62`) | `plugins/jars` (`:64`) |
| `:72` | `isTool` — the lower-cased **path** ends `tool.ijm`, `tool.txt`, `tool.class` or `tool.jar` (`:35-36`) | `plugins/Tools` (`:73`) |
| `:85` | neither | **a `SaveDialog`** (`:86`) |

`plugin_installer.DESTINATION_SHAPES` spells one file name per shape those tests
distinguish, and `tests/test_plugin_installer.py` runs `install` on every one of them and
reads the arm back off the refusal it gets. Counted off that table:

| arm | shapes | the gap it meets first |
| --- | --- | --- |
| the chooser (`:85-91`) | 10 | `ij.io.SaveDialog` at `:86` |
| `plugins/Tools`, macro (`:72` then `:79`) | 2 | `getToolName` at `:80` |
| `plugins/Tools`, not macro (`:72`) | 3 | `Menus.getPlugInsPath()` at `:73` |
| `plugins/jars` (`:63`) | 1 | `Menus.getPlugInsPath()` at `:64` |
| refused above the fork (`:55-57`) | 1 | **nothing — it is complete** |

Read the ratio and not the figures: the table is a spelled corpus, so a shape added to it
moves them, and the claim the refusal sentence makes is the strict inequality
*the fall-through holds more shapes than the four named arms together*, asserted as such.

**Three details of the fork are worth having written down.**

* **`isTool` is tested against the path and `isLibrary` against the name**, and the rename at
  `:52-59` sits between them — so a `.zip` becomes a `.jar` and a `_`-less `.txt` becomes a
  `.ijm` before `:62` looks at either. Neither rename changes the arm; both change the file
  that would be written.
* **`:72` overwrites `:63`.** They are two `if`s and no `else`, so a name that is both a
  library jar and a tool — `Arrowtool.jar` — goes to `plugins/Tools` by statement order
  alone. That is the one shape in the corpus whose destination is decided by neither test
  on its own.
* **`isMacro` splits the tool arm.** `:79` guards `getToolName`, so `Arrow_Tool.ijm` meets
  `ij.macro.Tokenizer` one statement before `Arrow_Tool.class` meets the directory. One flag
  read in one place, and it is the difference between two of the five arms.

## 4. The committed cell grades the one arm that needed nothing

`docs/wayfinder/command-effects.tsv:410` records `THREW` on both specimens, with

    log=Plugin Installer: File name must end in ".txt", ".ijm", ".js", ".bsh", ".class",
        ".jar", ".zip", ".java" or ".py". \n ; threw=java.lang.RuntimeException: Macro canceled

That is `run`'s `:22-24` and **it never enters `install`**. `tools/command_effects.js:245`
drives every row as `IJ.run(label, "path=<tmp>/o.tif")`
(`docs/wayfinder/the-macro-fork.md` §2), so `OpenDialog`'s macro arm decoded `o.tif`
(`OpenDialog.java:37-45`), `.tif` is in none of ij1's nine extensions, and `IJ.error` logged
`errorMessage()` and aborted.

**All three statements were already in this port**, which is what makes the cell reproducible
and what makes it silent about the gap:

| the cell's statement | what answers it here |
| --- | --- |
| `:17`'s `OpenDialog(title, arg)`, macro arm | `ij1/open_dialog.py`, built by [#61](https://github.com/aseeber/PyFiji/issues/61) |
| `:22`'s `validExtension` | `plugin_installer.valid_extension` |
| `:23`'s `IJ.error("Plugin Installer", errorMessage())` | `plugin_installer.error_message`, and `IJ.error` |

`error_message()` reproduces the recorded string **byte for byte**, and the test asserts it
against the cell rather than against a second spelling of ij1's loop — which is the whole of
what this row's invariant cell proves, and it proves it of a string.

This is [#318](https://github.com/aseeber/PyFiji/issues/318) inverted. There the only arm the
reference measured was the arm an absence decided; here the only arm it measured is the arm
that was never missing. **An invariant cell can be green on arrival and say nothing at all
about the row**, and `the-macro-fork.md`'s ruling is why: it proves the behaviour under a
click that accepts every dialog default, and the *default* this row's first dialog takes under
macro options is a path the harness supplied for something else.

Two terms of the cell stay ij1's:

* **`wins=Results|Log`** is the `Log` window `IJ.log` opens. No PyFiji command draws one;
  `ij1/ij.py` records the line and a listener seam is where `ui/` would.
* **`threw=…Macro canceled`** is `Macro.abort()` **unwinding**, which it does only on a
  thread whose name ends `Macro$` (`Macro.java:71-78`). PyFiji names a command thread after
  its command, so `ij1/macro.abort` sets the flag and nothing raises — its own docstring is
  where that divergence is argued.

## 5. Where each arm refuses, and the one declared divergence

The chooser arm refuses at `:86` with nothing written above it, which is ij1's own order. The
two directory arms refuse at `:64` and `:73` — **above** their `mkdir` at `:67` and `:76`
rather than below it — and that is a divergence rather than a transcription:

`tools/write_census.py:281` already records those two sites as this class's writes under
`Menus.getPlugInsPath()`. Neither arm can reach the `savePlugin` at `:93` the directory exists
for, because `:97` stops them. So a port that created `plugins/jars` and then refused would
leave a directory behind for a row that installed nothing — a write with no read, which is the
one shape that census exists to make visible. ij1 writes and then stops; this stops and would
then have written.

`getToolName` (`:110-138`) is named and not stubbed. It wants `ij.macro.Tokenizer`,
`ij.macro.Program`, `ij.macro.Symbol` and `ij.macro.MacroConstants`, and `ij1/macro.py` is
this package's whole of `ij.macro`: two static fields and no parser. It is unreachable from
`install` — the arm that would call it refuses at `:73` — so `install` calls it on that shape
anyway, which is how the tool-macro arm reports the gap it meets first instead of the one
behind it.

Everything below `savePlugin` is below every refusal here: the `.java` arm's
`IJ.runPlugIn("ij.plugin.Compiler", …)` (`:95-96`), the tool autorun's `Macro_Runner` and
`IJ.run(name)` (`:98-106`). `savePlugin` itself is transcribed although nothing reaches it,
which is `imagej_updater.menus_updated_status`' reason: the assertable part of a class that
stops early is its shape.

## 6. A hand-written sentence in another file named the wrong gap

`Opener.open` sends a `.jar` or a `.class` to this class (`Opener.java:92-95`), and
`ij1/opener.py` had a `NotTranscribed` of its own there, reading *"a jar or class goes to
PluginInstaller.install (Opener.java:93), which copies it into the plugins folder and calls
Menus.updateImageJMenus"*. Measured against the fork, that is right for **one** of the three
shapes it covers:

| the path handed to `Opener.open` | the arm | the sentence was |
| --- | --- | --- |
| `My_Plugin.class` | the chooser | wrong |
| `My_Plugin.jar` | the chooser | wrong |
| `commons-math.jar` | `plugins/jars` | right |

The fix is the call ij1 makes: `ij1/opener.py` now constructs a `PluginInstaller` and calls
`install`, exactly as `:93` does, and the refusal a caller sees is the one their own path
reaches. This is the same defect ADR 0018 §3 names — *a refusal naming the wrong gap sends a
reader somewhere the click does not go* — arriving in a sentence a **caller** wrote about
somebody else's class, which is the case that section's rule had not covered: the row's own
refusal was fine, because the row had none.

## 7. What this leaves

* **`ij.io.SaveDialog` is now thirteen labels and two shapes.** Twelve reach it through
  `FileSaver.getPath` on rows whose *argument* picks the encoder; this one reaches it as a
  fork's fall-through on a row whose *user* picks the arm. A chooser peer turns twelve of the
  thirteen into a second refusal naming a writer, and this one into a third dialog.
* **The row does not run the day the chooser lands.** Past `:86` it needs `savePlugin` (here),
  and then `Menus.updateImageJMenus` (not here) — so its queue entry is two deep, which is
  what `command_survey.report_mechanism_queue` already says the number means.
* **The tool arms are a third mechanism away.** `getToolName` is `ij.macro`'s parser, and the
  autorun at `:100` is `Macro_Runner`. Neither is named in the row's registered sentence,
  because a click on this row reaches them only for a file whose name ends `tool.ijm`.
* **The URL arm has no menu row.** `install`'s `:40-44` is reached from
  `Macro_Runner.downloadJar` (`Macro_Runner.java:338`) and from nothing on the bar, so
  `plugin_installer.download`'s two status lines are still only
  `Cache Sample Images `'s business.
