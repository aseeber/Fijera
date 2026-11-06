"""TRANSCRIPTION — ij/plugin/SimpleCommands.java, the 24 rows of #147.

One class, twelve submenu paths, both evidence tiers — the extreme case of
[#142](https://github.com/aseeber/PyFiji/issues/142)'s first clause and the reason the class
is the ticket unit at all. `SimpleCommands` tied **14 backlog groups together and generated 91
of the 147 shared-class group pairs in the whole graph**, which is what a twenty-arm `else if`
chain scattered across `File`, `Edit`, `Image`, `Plugins` and `Help` looks like from the
submenu side.

Its own javadoc claims three commands (`:13-14`). It answers **twenty arguments**, and the
menu reaches all twenty-four rows: `arg.startsWith("showdir")` (`:55-56`) is one arm serving
seven of them.

22 ROWS RUN AND 2 REFUSE BY NAME, AND THE SPLIT IS NOT ABOUT LINE COUNT
=======================================================================
Every arm here is short — the longest is 44 lines and most are under ten. What decides
whether a row runs is not the arm; it is **what the arm reaches for**, and 2 of the 22
arms still reach straight out of this class into a mechanism ADR 0014 counts separately:

    rows  reaches                                          arms
       5  nothing PyFiji lacks                              rename, set, remove, reset, about
       7  `Desktop.open` — `ij1/outside.py`, built by #158   every `showdir*`
       4  `IJ.runMacroFile` — the macro language, by #612    display, invert, search, measure
       4  four statics of two classes, built by #516         import, table, itor, rtoi
       1  `ij.plugin.frame.Editor`, built by #495            interactive
       2  a non-image top-level window                       fonts, opencp
       1  `openFromIJJar` and the tool slots, built by #615  magic

**The macro-language line is the one worth re-reading.** It took four tickets and the
last of them, [#612](https://github.com/aseeber/PyFiji/issues/612), paid a bill of twelve
built-ins and then found `Display LUTs` stopping on something the line cannot express:
`macros/ShowAllLuts.txt:16`'s `run("Select All")`, a **menu row** the macro drives, on a
class in `Edit ▸ Selection`. So *what the arm reaches for* is the right question and this
table answers it one level too shallow for a macro row — the arm reaches `runMacroFile`,
and what the macro reaches is a second list no column here has.

Both figures in that heading are **hand counts**, and the pin they answer to is
`tests/test_simple_commands.py:196`'s `(len(MENU_ROWS), len(gaps))`. They are written in
digits so that a reader can diff them, **not** because that makes them checkable:
[#615](https://github.com/aseeber/PyFiji/issues/615) read `tools/prose_pins.py:158-172`
and found it resolves a symbol only when the symbol is a module-level
`UPPER_CASE = <int literal>` — and these two are `dict`s. So the repair #604 prescribed
and #607 refined is not available for this claim at all, and saying so is the honest end
of the thread below.

**THE TWO NUMBERS IN THAT HEADING WERE WRONG BY THREE LANDINGS AND NOTHING COULD SEE IT.**
It read *"SIXTEEN ROWS RUN AND EIGHT REFUSE"* over a table of nineteen and five, and the
paragraph below it said *"`MENU_GAPS` below carries eight entries"* over the same five.
`tests/test_simple_commands.py:187` has pinned `(len(MENU_ROWS), len(gaps))` exactly, and
`tools/prose_pins.py` exists to catch a claim of the shape `` `SYMBOL` is <n> `` — **and
neither reads a number spelled in words.** #604 found the first half of this and recorded
the repair as *"either to stop stating the number or to make a test read the sentence"*;
[#607](https://github.com/aseeber/PyFiji/issues/607) found the second half and the reason,
which is one measured gate in that tool: its pattern takes digits, because the progression
in its own docstring was measured on digits. A spelled-out count beside a symbol is a claim
with an oracle and no reader, it is **not** fixed by this edit, and it is the kind of thing
`prose_pins --unresolved` would own if anyone priced the sweep.

**The `IJ.showMessage` line is gone too, and it went the other way from the one below it.**
It held `about` alone and the three rows above it emptied a *queue*; this one emptied because
[#509](https://github.com/aseeber/PyFiji/issues/509) found the sentence was about the wrong
unit. `ij.gui.MessageDialog` is still absent — what was wrong was reading `IJ.showMessage` as
that class, when the method's own javadoc (`IJ.java:803`) promises *"Writes to the Java
console if ImageJ is not present"* and `:816-817` is that promise. So `about` joined the top
line rather than another mechanism's, and the unlabelled `missing` arm came with it.

**The `IJ.getDirectory`'s unbuilt arms line is gone** — it held
`showdirHome`/`Image`/`Temp` from #147 to
[#500](https://github.com/aseeber/PyFiji/issues/500), which built the arms. Those three
rows did not move to another mechanism; they joined the four above them, which is the
first time a line of this table has emptied rather than shrunk.

**`opencp` moved onto the window line with
[#321](https://github.com/aseeber/PyFiji/issues/321)**, which transcribed
`ij.plugin.ControlPanel` and so made this row's old sentence — the dotted class name — ADR
0018's lie. It waited on the same thing `fonts` and `interactive` did and said so; the three
sentences still differed, because the *window* differed, and `command_survey.MECHANISM_NAMES`
filed all three under one name. **`interactive` left that line at
[#607](https://github.com/aseeber/PyFiji/issues/607) and the other two did not**, which is
the clearest statement this file can make of what that mechanism name actually is: three
labels sharing a sentence, not a dependency. `Editor` was built at #495 and this row stayed
in the queue for 112 tickets on a reading of where the label stood, not on anything absent.

**The seven `showdir` rows were one line of this table until
[#158](https://github.com/aseeber/PyFiji/issues/158) built the door, were two for 342
tickets, and are one again.** That is the shape #147 predicted for every mechanism it
named — *"the queue behind a mechanism does not empty, it re-forms behind the next one"* —
run to the end: four of the seven ran the moment the launch existed, the other three
stopped one call earlier at an `IJ.getDirectory` arm nobody had built, and
[#500](https://github.com/aseeber/PyFiji/issues/500) built it. **The prediction is about
the next queue, not about a last one**, and this submenu is the first place in the tree
where both have been paid.

**Other mechanisms are refused, never built here** — ADR 0014's own projection separates
*"~60 command tickets plus ~20 mechanisms"*, and #142's addendum makes a class ticket refuse
by naming a mechanism ticket instead. So `MENU_GAPS` below carries four entries and every
one of them names what a user is waiting on rather than the class they are looking at, which
is `executer.NeedsMechanism`'s whole reason for existing. (This said *eight* over a table of
five — see the heading above for why nothing caught it.)

THE ROWS THAT RUN ARE THE ROWS WHOSE WHOLE BEHAVIOUR IS AN `ImagePlus`
=====================================================================
`rename`, `set` and `remove` move a title or a slice label; `reset`'s default choice polls
the image lock. Nothing else in the file stays inside the image, and that is the shape of the
finding: **`SimpleCommands` is not a command, it is a lobby** — a dispatch table whose arms
belong to eight different subsystems, four of which PyFiji has and four of which it does not.

WHAT THE REFERENCE MEASURED, AND THE THREE EMPTY CELLS
=====================================================
`docs/wayfinder/command-effects.tsv` has a cell for every one of the 24. Three of the four
built rows recorded **no observable at all** on either specimen — `Rename...`, `Set Label...`
and `Reset...` are three of the 65 rows
[#148](https://github.com/aseeber/PyFiji/issues/148) is about — and the reason is the same
for all three and is *not* inertness:

> **Every one opens a `GenericDialog` whose default is the value already there.** `Rename...`
> defaults the title field to `imp.getTitle()` (`:109`), `Set Label...` defaults the label
> field to the label of the current slice (`:141-146`), and `Reset...`'s choice defaults to
> `choices[0]`, `Locked Image` (`:73`). `tools/command_effects.js` drove every row with macro
> options set, so `showDialog` disposed without showing and each `getNext*` read its default
> back — and writing a value onto itself is not observable.

That is [#144](https://github.com/aseeber/PyFiji/issues/144)'s finding arriving from the
other direction: an invariant cell is **one arm of two**, and here the arm it proves is the
*identity*. So these three rows are asserted the only way an empty cell can honestly be
asserted — over **all 29 keys the instrument watches**, not over the empty string — and the
non-identity arm is asserted separately against ij1's source rather than against a cell.
`tests/test_simple_commands.py` holds both, and says which is which.

`Remove Slice Labels` is the fourth, and it is the one with pixels behind it: it is
specimen-dependent, its `img.labels` digest differs between the two specimens
(`fd546989` and `a1a43b6f`), and it is reproduced exactly.

TWO ARMS THAT NO PyFiji ROW CAN REACH, AND THEY ARE WHERE THE ROT WAS
=====================================================================
`install` (`:33-34`) and `missing` (`:45-46`) are in the dispatch and in no menu. `install`
is `Help ▸ Installation...` in stock ImageJ and Fiji's `IJ_Props.txt` does not carry it;
`missing` is a macOS Path Randomization notice `ImageJ.java` raises by hand. Both are
reachable from a macro, so the arms are here — dropping them would make `run`'s chain
disagree with ij1's for an argument a script can still pass.

**[#289](https://github.com/aseeber/PyFiji/issues/289) came to check the sixteen rows, found
them all discharged, and found four false claims in this file instead. Two of the four are in
`installation` — the arm below — and it now runs.**

The four are worth reading as a set, because they went past **four different** blind spots and
this repository had already written down every one of them and left it open on purpose:

* `IJ_URL2`'s reason for existing, *"`ij.py` has no other use for it yet"* — a claim about
  another module, in a verb `claim_audit` deliberately does not gate. `the-claim-and-the-row.md`
  `the-claim-and-the-row.md` §8's *"The verbs"* bullet: *"the honest summary is that the gate
  covers the two verbs that name a wait and not the many that imply one."*
* `install`'s refusal, which named `ij.plugin.BrowserLauncher` as absent — **rowless, so
  outside every oracle over a refusal sentence**, all of which are keyed by a label:
  `command_survey.live_refusals()` reads `executer.MECHANISM_GAPS`, which
  `register_menu_rows` fills from `MENU_GAPS`; `claim_audit.owed_by_a_prose_ruling()` — the one
  derivation in the tree that asks whether a ruling names something PyFiji **has** — iterates
  the same two tables (`claim_audit.py:691`); and `claim_audit.audit` exempts any claim about a
  row a live gap table carries (`:965-966`). §8's *"The gate is per row, so a claim about a
  mechanism with no row is invisible"* predicted it and could not bound
  the population; #289 bounded it at **18 such sentences over 7 modules, naming 10 identifiers
  `claim_audit.transcribes` credits, one of which was this defect** — the first real one the
  shape has produced.
* the comment claiming `ij.py` had no `is_linux`, two hundred lines above `show_directory`,
  which **calls it**. `tools/silent_arms.py` exists for exactly this: its one gated clause is
  *"a site names an ij1 call as absent, and the same module CALLS that call, live."* It missed
  this because the site wore neither of that tool's two markers — `silent_arms.BLOCK_MARKER`
  and `silent_arms.INLINE_MARKER`, named here and **never spelled**, because this file is
  inside its `CORPUS` and a site quoting a marker joins the census it is describing — and
  because it spelled the absent calls as `` `isMacintosh` `` and `` `isLinux` `` where
  `silent_arms.NAMED_CALL` requires the argument list its `arity` gate needs.
* *"each of the eleven sites"*, which was fifteen when it was written — a count in a shape
  `prose_pins` does not read, and whose looser form `the-claim-and-the-row.md` §2 measured at
  three widths and **refused**, at 0 real positives.

So the lesson is not about rowless arms. It is that a claim goes unchecked here for the reason
its *sentence* is shaped, not for the reason its subject is — and this class had one specimen
of each. `tests/test_simple_commands.py` closes the second of the four over this module's
tables whole, rowless arms included, which is the derived form of the hand-written
`assert not ca.transcribes(...)`
[#306](https://github.com/aseeber/PyFiji/issues/306) added for one mechanism. The other three
are fixed and not gated.
"""
from __future__ import annotations

import pathlib
import threading

from pyfiji.ij1 import (browser_launcher, executer, generic_dialog, image_plus,
                        opener, outside, prefs, results_table, undo)
from pyfiji.ij1.control_panel import MAIN_PANEL_KEY
from pyfiji.ij1.ij import IJ, URL2, get_directory
from pyfiji.ij1.shortfall import NotTranscribed

#: `SimpleCommands.java:189-190` — the two literals `openControlPanel` writes, and the
#: label it then runs. The geometries are ij1's own and **not** what Fiji leaves behind:
#: `MAIN_PANEL_GEOMETRY` asks for a 92-px-wide window and `command-effects.tsv:420` records
#: 136, because Win32 clamps a decorated frame's tracking width. See `open_control_panel`.
#: `MAIN_PANEL_KEY` comes from `ij1/control_panel.py`, where `recordGeometry:499` and
#: `restoreGeometry:509` both spell it, rather than being a third literal here.
MAIN_PANEL_GEOMETRY = "51 22 92 426"
EXAMPLES_PANEL_KEY = "Control_Panel.Help.Examples"
EXAMPLES_PANEL_GEOMETRY = "144 107 261 373"
CONTROL_PANEL_LABEL = "Control Panel..."

#: `choices`, `SimpleCommands.java:17` — a **static**, so the dialog opens on whatever was
#: picked last. Held at module scope for the same reason `image_math.LAST_MUL_VALUE` is:
#: ij1's statics outlive the command object and a per-instance copy would reset the dialog
#: between clicks.
CHOICES = ("Locked Image", "Clipboard", "Undo Buffer")

#: `choiceIndex`, `:18`. Zero, and `Locked Image` is what the reference's cell measured.
choice_index = 0

#: `searchArg`, `:16` — the previous search string, which `IJ.runMacroFile` returns and this
#: field remembers (`:116`). Kept so the `search` arm's refusal is the *only* thing missing
#: from it: with an interpreter, `search()` is one line and this is its state.
search_arg = None

#: What each unbuilt argument is waiting on, in `run`'s own order. The sentence is read by
#: `NeedsMechanism` for the eighteen of these that are menu rows and raised directly by the
#: arm for the two that are not, so a macro and a click get the same words.
#:
#: **Phrased as the mechanism and never as this class.** `NotBuilt` says *"ij1 answers this
#: row with `<class>`"*, and from today that sentence would be a lie about every row here:
#: the class is transcribed and what is missing is underneath it. That is `MECHANISM_GAPS`'
#: rule from #95, applied to twenty rows at once.
NOT_TRANSCRIBED = {
    # ~~`ij.macro.Interpreter, for IJ.runMacroFile('ij.jar:Search')`~~ --
    # [#578](https://github.com/aseeber/PyFiji/issues/578) built the interpreter's **core**
    # and this row still refuses on the same name, so the sentence has to say which half.
    # All four of this module's `runMacroFile('ij.jar:...')` keys were re-pointed the same
    # way and the macro file's own contents are what re-pointed them.
    #
    # **THREE OF THE FOUR ARE RE-POINTED AGAIN AT
    # [#586](https://github.com/aseeber/PyFiji/issues/586) AND THE FOURTH IS GONE**, and
    # the half that went stale is not the half #578 wrote about. Each of these sentences
    # said the row *"needs `Macro_Runner.runMacroFromIJJar` …, which `ij1/macro_runner.py`
    # names as absent"*, and that ticket built the reader: the transport is no longer
    # missing for any of the four, and `Invert LUTs` turned out to want nothing else at
    # all. So a sentence can be falsified by a ticket that opens neither the module it
    # lives in nor the module it names, and the counts in it are what notices -- which is
    # why they are now **derived**: `tests/test_macro_language.py` tokenizes each
    # `macros/*.txt` out of `ij-1.54p.jar`, partitions its function symbols against
    # `functions.BUILT_IDS`, and asserts each sentence names exactly the difference.
    # **`search` is gone**, removed by
    # [#604](https://github.com/aseeber/PyFiji/issues/604), which built all twelve. Its
    # sentence was
    #
    #     ij.macro.Interpreter's built-in library. IJ.runMacroFile('ij.jar:Search')
    #     (SimpleCommands.java:116) reaches Macro_Runner.runMacroFromIJJar, which is
    #     built -- and then macros/Search.txt's 139 lines call twelve built-ins
    #     ij.macro.Functions does not have here: File, endsWith, getArgument,
    #     getDirectory, getFileList, getString, indexOf, parseInt, print, showProgress,
    #     showStatus and split. Fourteen when #586 wrote this and twelve now, both
    #     figures derived: #596's slice paid two of them without opening this module.
    #     The core -- the tokenizer, the program, the expression grammar and the sixteen
    #     math functions -- is built, and so are this macro's four others
    #
    # and it counted down correctly over three tickets -- sixteen, fourteen, twelve -- with
    # every figure derived by `tests/test_macro_language.py` from the jar's own bytes.
    # **No clause of it was ever found false**, which is what a derived count buys: four of
    # the sentences this table has retired (`about`, `install`, `installation`, `itor`)
    # went stale first and were each a hand-written claim about a class.
    #
    # The twelfth name was `getString`, and no statement of the macro reaches it:
    # `macros/Search.txt:34` is `Dialog.getString()`, the **member**, and the bill lists
    # the top-level built-in because the tokenizer resolves the same symbol for both. Built
    # regardless -- paying eleven and naming the twelfth would have left this sentence true
    # and the row running at the same time, which is the one combination no instrument here
    # can report.
    # **`import` and `table` are gone**, removed by
    # [#516](https://github.com/aseeber/PyFiji/issues/516), which built both statics into
    # `ij1/opener.py`. Their sentences were
    #
    #     Opener.openResultsTable (SimpleCommands.java:24)
    #     Opener.openTable (SimpleCommands.java:26)
    #
    # and they said *"... and a displayed ResultsTable"* until
    # [#493](https://github.com/aseeber/PyFiji/issues/493) built `ResultsTable.show`, which
    # made the second conjunct of each a claim about a thing PyFiji has. What was left was
    # one static apiece, and the two were never the same one: `openResultsTable` forces the
    # title to `"Results"` and the row numbers on (`Opener.java:1260-1261`) while `openTable`
    # takes the file's own name and folds only a leading `Results.` back to `Results`
    # (`Opener.java:1280-1282`) -- so they land on the two different arms of `show`, and the
    # cells say so: `command-effects.tsv:51` moves `rtn`/`rthead`/`rt` and not `wins`, and
    # `:52` moves `wins` and nothing else.
    #
    # The statement under both of them was the same one and it was *not* named here:
    # `ResultsTable.open`'s empty-path arm (`ResultsTable.java:1203-1209`), the chooser
    # [#482](https://github.com/aseeber/PyFiji/issues/482) built and that method's docstring
    # had carried as *window-side* ever since.
    # **`about` was here and its mechanism was built rather than refuted**, removed by
    # [#509](https://github.com/aseeber/PyFiji/issues/509). Its sentence was
    #
    #     a modal message box for IJ.showMessage (SimpleCommands.java:131-134)
    #
    # and it was accurate about the class for four tickets: `ij.gui.MessageDialog` is absent
    # and still is. What it missed is that `IJ.showMessage` is not that class — the method has
    # an `ij==null` arm (`IJ.java:816-817`, javadoc `:803`) and a headless PyFiji takes it, so
    # the row runs and prints. The raise moved to `ij.show_message`, at the one statement that
    # would build the dialog. See `installation` below for the other false refusal this table
    # has carried, and `docs/wayfinder/the-headless-message-box.md` for the four cells.
    # **`install` was here and it was a false refusal**, removed by
    # [#289](https://github.com/aseeber/PyFiji/issues/289). Its sentence was
    #
    #     ij.plugin.BrowserLauncher, which IJ.runPlugIn would reach (SimpleCommands.java:127)
    #
    # and `NotTranscribed` prefixes every one of these with *"PyFiji has no "*, so the arm
    # was telling a macro caller that PyFiji has no `ij.plugin.BrowserLauncher`.
    # `browser_launcher.py:153` transcribes that class in full and four `Help` rows run
    # through it. The arm runs now — see `installation`.

    # Both sentences led with *a system ResultsTable* until
    # [#327](https://github.com/aseeber/PyFiji/issues/327) built one
    # (`analyzer.get_results_table`), which made the first conjunct of each a claim
    # about a thing PyFiji has. What is still absent is a static apiece, and for `itor`
    # the window as well -- so the two rows, which read as one gap, are now two.
    #
    # **And the window went the same way**: `itor`'s second conjunct said *a displayed
    # ResultsTable* until [#493](https://github.com/aseeber/PyFiji/issues/493) built
    # `ResultsTable.show`. Its `show("Results")` now runs -- appending into the window
    # `IJ.getTextPanel` opens -- so what is left is the one static above it, and the two rows
    # are down to one named method each. `rtoi`'s sentence never named the window, because
    # `SimpleCommands.resultsToImage:183-185` shows an *image* and never a table.
    # **`itor` and `rtoi` are gone too**, removed by the same ticket, which built
    # `ResultsTable.createTableFromImage` and `ResultsTable.getTableAsImage`. Their
    # sentences were
    #
    #     ResultsTable.createTableFromImage, the one static between an image and the
    #     table this row hands to show("Results") (SimpleCommands.java:172-174)
    #
    #     ResultsTable.getTableAsImage, the one method between a system ResultsTable --
    #     which analyzer.get_results_table() has been since #327 -- and the image this
    #     row shows (SimpleCommands.java:178-185)
    #
    # and both counted down correctly over four tickets: #327 took *a system ResultsTable*
    # out of each, #493 took *a displayed ResultsTable* out of `itor`'s, and what was left
    # each time was one method. **Four entries of this table left on one ticket, which is
    # the most it has ever lost at once**, and the four are not one mechanism: two statics
    # of `ij.measure.ResultsTable`, two of `ij.io.Opener`, and one shared chooser under
    # both of the second pair.
    # ~~`"display"`~~ — **removed by
    # [#612](https://github.com/aseeber/PyFiji/issues/612)**, which built the row. It read
    #
    #     ij.macro.Interpreter's built-in library. IJ.runMacroFile('ij.jar:ShowAllLuts')
    #     (SimpleCommands.java:44) reaches Macro_Runner.runMacroFromIJJar, which is built
    #     -- and then macros/ShowAllLuts.txt's 37 lines call twelve built-ins
    #     ij.macro.Functions does not have here: drawString, getList, makeRectangle,
    #     newImage, rename, selectWindow, setBackgroundColor, setBatchMode, setColor,
    #     setFont, setForegroundColor and setJustification. Fifteen when #586 wrote this
    #     and twelve now, both figures derived: #596's slice paid three of them from a
    #     different row, and what is left is the drawing. Its floor is built
    #
    # and **every clause of it was true and it was still the wrong size.** The count was
    # derived on every run (`tests/test_macro_language.py`) and went 15 -> 12 -> 0; the
    # twelve are built and graded, and the macro then ran thirteen statements and stopped
    # on its fourteenth — `:16`'s `run("Select All")`, a **menu command**, which no
    # reading of the macro's built-ins could have named. `ij1/selection.py` is what paid
    # it: forty lines around three statements of `ij.plugin.Selection`.
    #
    # Worth keeping beside `"magic"`'s tombstone above, because the two are the dict's
    # cleanest pair. That one's two conjuncts were both true and both paid together, and
    # the sentence gave no hint which was expensive; this one's single conjunct was true,
    # was paid, and **was not the wall** — the thing that stopped the row was in a class
    # the sentence never mentions and a submenu away. A refusal names the first thing
    # missing, and a macro row's first thing missing is only the first thing it *calls*.

    # `"missing"` is **gone** as of
    # [#509](https://github.com/aseeber/PyFiji/issues/509): `show_missing_plugins_message`
    # calls `ij.show_message` now. It had no label, so no queue ever counted it — which is
    # why the entry could sit here for eleven tickets without any instrument naming it.
    # ~~`"fonts"`~~ -- **removed by
    # [#623](https://github.com/aseeber/PyFiji/issues/623)**, and it is the **fifth**
    # sentence of this dict to be deleted and the first whose *lead* was simply wrong about
    # what kind of thing the label needs. It read
    #
    #     a non-image top-level window for ij.plugin.Text, started on its own thread
    #     (SimpleCommands.java:65-68)
    #
    # and the second conjunct was exact -- `:64-68` is the `Thread` and `ij1/text.py` makes
    # one. The first was not: `Text.showDialog:49` is `GUI.newNonBlockingDialog("Fonts")`,
    # an `ij.gui.GenericDialog` subclass this port has had since
    # [#536](https://github.com/aseeber/PyFiji/issues/536), and *not* a window class at all.
    # **The misreading is older than the sentence and is written down twice in this
    # repository as a prediction**: #536's own entry in `docs/map/decisions.md` says
    # `Fonts...` *"is not freed ... paying it costs `Colors.colors2`, `Colors.getColors`,
    # `Colors.colorToString2` and eight `TextRoi` statics before `Text.java:55` stops it
    # anyway on `GenericDialog.addSlider`"*. Three of those four names were right and the
    # fourth had already been paid when that was written -- `generic_dialog.add_slider` is
    # built, so `:55` stops nothing -- which is why the bill came to one new module, seven
    # `TextRoi` statics, one colour table and **no window**.
    #
    # So this entry is the counter-example to `"magic"`'s below: that one left with both
    # conjuncts true and gave no hint which was expensive; this one left with the expensive
    # conjunct **false**, and the thing that made it false was a landing six tickets earlier
    # that explicitly said it had freed nothing.
    # **The dotted class name is gone as of
    # [#321](https://github.com/aseeber/PyFiji/issues/321)**, which transcribed
    # `ij.plugin.ControlPanel` — so *"ij.plugin.ControlPanel's tree window"* became ADR 0018's
    # lie, a sentence sending a reader after a transcription that exists. Reworded to name the
    # window, which is what both rows on this class now wait on:
    # `control_panel.NOT_TRANSCRIBED_SENTENCE` says the same thing at more length, and one
    # spelling of one mechanism is `LADDER_GAPS["macro"]`'s rule.
    # **And the window is built as of
    # [#631](https://github.com/aseeber/PyFiji/issues/631)**, so that rewording became the
    # same lie one mechanism later: `ui/control_panel.TreePanel` is the JFrame the sentence
    # named, `:191`'s `IJ.run("Control Panel...", "")` would now *run*, and this row still
    # cannot be landed. What stops it is the **two lines above** the one that was being
    # pointed at — `:189-190`, one `Prefs.set` each — and they are not decoration: the cell
    # records `Control_Panel.@Main` ending at `51 22 136 426` where `:189` writes
    # `51 22 92 426`, so the row's measured effect is a *file* this port never writes.
    #
    # Third sentence for one row, and the three are a shape worth naming: a class, then the
    # window the class stops at, then the two statements in front of the call that reaches
    # the window. Each was true when written and each was falsified by a landing that paid
    # the thing it named — which is what ADR 0018's lie rule is for, and the only sentence of
    # the three that can survive a landing is the one naming a ruling rather than an absence.
    # ~~`"opencp"`~~ — **removed by
    # [#649](https://github.com/aseeber/PyFiji/issues/649)**, which built the file. It read
    # *"a preference write: :189-190 put Control_Panel.@Main and Control_Panel.Help.Examples
    # into ijPrefs, which Prefs.savePreferences copies to IJ_Prefs.txt at quit, and the two
    # keys in that file are the whole of this row's committed cell"*, and **every clause of
    # it was true at the end as well as at the beginning** — which is what makes it the
    # fifth sentence deleted from this dict and the first that was never wrong about
    # anything. The three before `"magic"` each left because a clause was false; `"magic"`
    # left with both conjuncts true and paid by code. This one left because a **ruling**
    # moved: ADR 0011 said PyFiji writes no preferences, [#646](https://github.com/aseeber/PyFiji/issues/646)'s
    # R3 gave it its own file, and not one word of the sentence had to be re-read first.
    #
    # Worth the lines because `tools/claim_audit.py` cannot see that difference and neither
    # can `mechanism_reach`: a refusal naming a ruling and a refusal naming an absence are
    # the same shape in both instruments, and the fourth sentence this row carried was the
    # only one of the four that could not be falsified by a landing. `ADR 0018`'s lie rule
    # has nothing to say about a sentence that stops applying because the decision under it
    # changed, and this is the first entry in this file to leave that way.
    # ~~`"magic"`~~ -- **removed by
    # [#615](https://github.com/aseeber/PyFiji/issues/615)**, which built both halves of it.
    # It read *"MacroInstaller.installFromIJJar and the toolbar's macro-tool slots
    # (SimpleCommands.java:203-211)"*, and both names were right: that is the fourth
    # sentence of this dict to be deleted and the **first** whose two conjuncts were both
    # true and both paid on the same commit. The three before it each left because a
    # clause was false somewhere (`interactive` named the wrong method, `measure` counted a
    # bill that had shrunk under it, `about` named a class the method does not reach).
    #
    # Worth keeping, because it is the only evidence this file has for what an *accurate*
    # refusal costs to retire: `openFromIJJar` was one method over a resource tree the
    # package already had, and `the toolbar's macro-tool slots` was 280 lines of
    # `ij1/toolbar.py` -- `names`/`icons`/`tools`/`menus`, `addTool`'s slot search,
    # `installMenu`, `resetTools` and `installStartupMacrosTools`. The sentence gave no
    # hint which of its two conjuncts was the expensive one, and `mechanism_reach` has no
    # column for it either.
    # ~~`"interactive"`~~ -- **removed by
    # [#607](https://github.com/aseeber/PyFiji/issues/607)**, which built the row. The key
    # had the longest history of any sentence in this file and every ticket that touched it
    # found the one before it wrong about *where the wall was*, never about whether there was
    # one:
    #
    # * #495 built `ij.plugin.frame.Editor` and moved the key off `a non-image top-level
    #   window` on the reading that `create:346-347` called `enterInteractiveMode`, "which
    #   builds an ij.macro.Interpreter".
    # * #578 read that method and found it builds no interpreter at all -- `:1228-1243` is a
    #   guard, a `GenericDialog` and two assignments -- so the interpreter arrives on the
    #   **Enter key** and not on the open. Right about the key, wrong about the method name:
    #   it wrote `keyPressed:1135`, and `keyPressed` is `:1086-1088` with a commented-out body.
    # * #586 moved the key back to `a non-image top-level window`, because #578's own last
    #   clause said the obstacle was *"a Qt text area that reports a keystroke ... and not the
    #   language"* -- a sentence that had disagreed with the name it was filed under from the
    #   day it was written, which `command_survey.mechanism_named` cannot see because it
    #   matches the first pattern it finds and has no opinion about the rest of the paragraph.
    # * #607 wired the text area and found that **all three of those readings were about a
    #   wall that was one statement thick**. The final sentence read *"What is left is the
    #   text area that reports the keystroke"*, and what that cost was
    #   `self.ta.installEventFilter(self)` -- one line, against `ta.addKeyListener(this)` at
    #   `Editor.java:163`, a statement the constructor's own comment had called "not built"
    #   while naming the wrong method as its reason to exist.
    #
    # The sentence also mis-cited `runMacro` as `:1139-1178`; it is `:1139-1217`, and `:1178`
    # is the middle of the `help` arm. Four tickets copied `keyPressed` forward and none of
    # them opened `:1086`.
    # **`measure` is gone** as of [#596](https://github.com/aseeber/PyFiji/issues/596),
    # which built the ten built-ins it named and left the row running. It is the second of
    # this class's four `IJ.runMacroFile('ij.jar:...')` sentences to be paid and deleted,
    # and it is the one whose figure the three before it got wrong in the same direction:
    # every sentence here counted a bill against `functions.BUILT_IDS` *at the moment it was
    # written*, and two of the four shrank without anyone editing them.
}

#: `IJ.getDir` answers all seven of these, and **that is the whole of the split now**:
#: #158 built the door and [#500](https://github.com/aseeber/PyFiji/issues/500) built the
#: last three arms, so every `File ▸ Show Folder` row runs.
#:
#: `showdirImageJ`, `showdirLuts`, `showdirMacros` and `showdirPlugins` landed on arms
#: `ij.get_directory` had built (#46, #70, #75); `showdirHome`, `showdirImage` and
#: `showdirTemp` landed on three of its ten unbuilt ones. Until #158 **both halves stopped
#: at the same place** and all seven named the launcher, which was true and misleading at
#: once — a reader could not tell that three of them were waiting on two mechanisms rather
#: than one. For 342 tickets after it the four ran and the three named the one thing they
#: were actually short of. `UNBUILT_DIRECTORY_ARMS` and `DIRECTORY_ARM_GAPS` were those two
#: tables and both are gone: with no unbuilt arm there is no sentence for them to hold, and
#: `ij.unbuilt_directory_arm` — the accessor they were the first and second readers of —
#: went with them.
#:
#: The seven are still worth naming as a set, because `run`'s `startswith("showdir")`
#: (`:55-56`) is one arm and this is the only place that says which labels reach it.
SHOW_FOLDER_ARMS = ("imagej", "luts", "macros", "plugins", "home", "image", "temp")


class SimpleCommands:
    """SimpleCommands, SimpleCommands.java:15-276. A `PlugIn`: `run(arg)` and nothing else.

    Registered under four labels that work and twenty that name a mechanism, plus two
    arguments no menu row carries. See the module docstring for the split and `MENU_ROWS`
    for the declaration the registry walk reads.
    """

    def run(self, arg):
        """run(String), SimpleCommands.java:20-62 — the twenty-arm chain, in ij1's order.

        **Order is transcribed even though nothing depends on it**, with one exception that
        does: `startswith("showdir")` sits at `:55`, *after* every `equals`, so an argument
        of exactly `"showdir"` would be dispatched here and `showDirectory("")` would ask
        `IJ.getDir("")`. No row carries it; the arm is placed where ij1 puts it so that a
        later argument added above cannot silently change which of the two matches.

        **And the chain has no `else`** (`:61`), so an unknown argument returns having done
        nothing. Transcribed as that rather than as an error, which is `image_math.run`'s
        precedent and the same argument: `Executer` reaching this class with an argument
        outside the table would mean the *command table* was wrong, and a silent no-op is
        what ij1 would do with it.
        """
        if arg == "search":                                    # :21-22
            self.search()
        elif arg == "import":                                  # :23-24
            opener.open_results_table("")
        elif arg == "table":                                   # :25-26
            opener.open_table("")
        elif arg == "rename":                                  # :27-28
            self.rename()
        elif arg == "reset":                                   # :29-30
            self.reset()
        elif arg == "about":                                   # :31-32
            self.about_plugins_help()
        elif arg == "install":                                 # :33-34
            self.installation()
        elif arg == "set":                                     # :35-36
            self.set_slice_label()
        elif arg == "remove":                                  # :37-38
            self.remove_stack_labels()
        elif arg == "itor":                                    # :39-40
            self.image_to_results()
        elif arg == "rtoi":                                    # :41-42
            self.results_to_image()
        elif arg == "display":                                 # :43-44
            self.display_luts()
        elif arg == "missing":                                 # :45-46
            self.show_missing_plugins_message()
        elif arg == "fonts":                                   # :47-48
            self.show_fonts()
        elif arg == "opencp":                                  # :49-50
            self.open_control_panel()
        elif arg == "magic":                                   # :51-52
            self.install_magic_montage_tools()
        elif arg == "interactive":                             # :53-54
            self.open_interactive_mode_editor()
        elif arg.startswith("showdir"):                        # :55-56
            self.show_directory(arg.replace("showdir", ""))
        elif arg == "measure":                                 # :57-58
            self.measure_stack()
        elif arg == "invert":                                  # :59-60
            IJ.run_macro_file("ij.jar:InvertAllLuts", None)
        # :61 — no `else`.

    @staticmethod
    def refuse(arg):
        """The mechanism sentence for one argument, raised.

        A method rather than an inline `raise` at every call site, because `NOT_TRANSCRIBED`
        is then the single place a mechanism is named and `tests/test_simple_commands.py` can
        walk it. The four arms below that have a body worth transcribing call this at the line
        they stop on, so the citation in the sentence is the line and not the arm.

        **This said *"each of the eleven sites"* and there were fifteen on the commit that
        wrote it** — `beded33`, [#147](https://github.com/aseeber/PyFiji/issues/147). Not
        drift: never true. `docs/wayfinder/the-claim-and-the-row.md` §2 quotes this very
        sentence as a specimen of a number whose **noun** is wrong (*"call sites, not
        entries"*) and reads it as a false positive for a counting rule; the noun was right
        and the number was not, which is the case that measurement did not consider. So the
        number is deleted rather than corrected, which is §2's own prescription — *"write
        'read it off `len()`' and stop"*. Fourteen today, and nothing should have to know
        that.
        """
        raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[arg]} yet")

    # -- the four that run --------------------------------------------------
    def rename(self):
        """rename, SimpleCommands.java:106-113 — `Image ▸ Rename...` and the ROI popup's row.

        Six lines, and the `getTitle()` in the middle is why the reference's cell is empty:

            ImagePlus imp = IJ.getImage();
            GenericDialog gd = new GenericDialog("Rename");
            gd.addStringField("Title:", imp.getTitle(), 30);
            gd.showDialog();
            if (!gd.wasCanceled())
                imp.setTitle(gd.getNextString());

        **`setTitle` is called on cancel-not-taken only**, so the field's default is the
        current title and accepting it writes the title onto itself. `img.title` is one of
        the keys the instrument watches and it did not move, which is the *identity*
        arm — see the module docstring.

        `imp.set_title` is not a plain assignment: it also repaints the window, because
        `Converter.run` calls `setTitle(getTitle())` purely for that side effect
        (`ImagePlus.set_title`). So the identity arm is observable *somewhere* — in the
        `Window` menu's size column — just not in any key this reference records.
        """
        imp = IJ.get_image()                                        # :107
        if imp is None:
            # `IJ.getImage` returns None where ij1 aborts the macro or exits the JVM
            # (`ij.get_image`'s declared divergence). Every caller tests for it.
            return
        gd = generic_dialog.GenericDialog("Rename")                 # :108
        gd.add_string_field("Title:", imp.title, 30)                # :109
        gd.show_dialog()                                            # :110
        if not gd.was_canceled:                                     # :111
            imp.set_title(gd.get_next_string())                     # :112

    def set_slice_label(self):
        """setSliceLabel, SimpleCommands.java:137-158 — `Image ▸ Stacks ▸ Tools  ▸ Set Label...`.

        **Three guards on the write, and the middle one is the reason the cell is empty:**

            if (label2!=null && !label2.equals(label)) {      // :150
                if (label2.length()==0)
                    label2 = null;                            // :152
                stack.setSliceLabel(label2, n);
                imp.setProp("Slice_Label", label2);
                imp.repaintWindow();
            }

        `label2` starts as the current label (`:141-144`), so accepting the default fails
        `!label2.equals(label)` and **none of the three writes happens**. Not the dialog
        being cancelled — the dialog was accepted and the value was unchanged, which is a
        different arm with the same empty cell.

        **The empty string is not the same as no label** (`:151-152`): clearing the field
        stores `null`, so a label can be removed through this row as well as set. That is the
        one place `Set Label...` and `Remove Slice Labels` overlap, and they overlap in
        behaviour rather than in code.

        `n` is `getCurrentSlice()` and the dialog's *title* carries it (`:145`), so two
        clicks on different slices are two different dialogs — worth keeping because the
        title is the only thing telling a user which slice they are about to label.

        ADR 0007 folded `ImageStack` into `ImagePlus`, so `getStack()` is `materialise_stack`
        plus this image: the label store is `slice_labels` and `imp.set_slice_label` is the
        setter beside `imp.slice_label`.
        """
        imp = IJ.get_image()                                        # :138
        if imp is None:
            return
        imp.materialise_stack()                                     # :139, `getStack()`
        n = imp.current_slice                                       # :140
        label = imp.slice_label(n)                                  # :141
        label2 = label                                              # :142
        if label2 is None:                                          # :143-144
            label2 = ""
        gd = generic_dialog.GenericDialog(f"Set Slice Label ({n})")  # :145
        gd.add_string_field("Label:", label2, 30)                   # :146
        gd.show_dialog()                                            # :147
        if not gd.was_canceled:                                     # :148
            label2 = gd.get_next_string()                           # :149
            if label2 is not None and label2 != label:              # :150
                if len(label2) == 0:                                # :151
                    label2 = None                                   # :152
                imp.set_slice_label(label2, n)                      # :153
                imp.set_prop("Slice_Label", label2)                 # :154
                imp.repaint_window()                                # :155

    def remove_stack_labels(self):
        """removeStackLabels, SimpleCommands.java:160-169 — the one specimen-dependent row
        of the four, and the only one with a digest to hit.

            for (int i=1; i<=size; i++)
                stack.setSliceLabel(null, i);
            if (size==1)
                imp.setProp("Slice_Label", null);
            imp.repaintWindow();

        **The `size==1` guard is the whole subtlety.** A one-slice image's label is not
        stored — `getStack()` derives it from the `Slice_Label` prop or from `Info`
        (`ImagePlus.java:1776-1780`, and `imp.slice_label`'s docstring) — so clearing the
        stack's array would leave the derivation to put it straight back. Clearing the prop
        is what actually removes it, and it is done *only* for one slice: on a stack the prop
        is not what the labels come from.

        Reproduced, and the reference is the check: `img.labels` goes `b59b3f49` -> `fd546989`
        on the 17-slice 8-bit specimen and `e223743b` -> `a1a43b6f` on the 16-slice 16-bit
        one. Those two after-values are `dstr` over `"|null"` repeated 17 and 16 times, so
        the digest also confirms `labels_digest`' rule that a null label contributes the four
        characters `null` — the same rule #57 confirmed from `Bat Cochlea Volume`, arriving
        here from the write side rather than the read side.

        No `IJ.getImage()` null guard in ij1 and none here beyond the shared one: `:161` is
        the same call every other arm makes.
        """
        imp = IJ.get_image()                                        # :161
        if imp is None:
            return
        imp.materialise_stack()                                     # :162, `getStack()`
        size = imp.stack_size()                                     # :163
        for i in range(1, size + 1):                                # :164
            imp.set_slice_label(None, i)                            # :165
        if size == 1:                                               # :166
            imp.set_prop("Slice_Label", None)                       # :167
        imp.repaint_window()                                        # :168

    def reset(self):
        """reset, SimpleCommands.java:71-82 — `Plugins ▸ Utilities ▸ Reset...`, three choices.

            gd.addChoice("Reset:", choices, choices[choiceIndex]);
            ...
            switch (choiceIndex) {
                case 0: unlock(); break;
                case 1: resetClipboard(); break;
                case 2: resetUndo(); break;
            }

        **All three arms run as of [#304](https://github.com/aseeber/PyFiji/issues/304).**
        This paragraph used to say *"two of the three are built and the middle one is
        not"* — `Clipboard` refused, because `ImagePlus.clipboard` did not exist — and it is
        rewritten rather than annotated because the sentence was about a state, not about a
        decision. What survives it is the reason the row was in `BUILT_LABELS` all along:
        `choices[0]` is the default, so the arm the reference measured is `unlock()`, and a
        refusing middle arm never cost this row its cell. The measurement the middle arm
        owes is a re-drive with `reset=Clipboard` (`empty-cells.tsv:69`), and it is still
        owed — building the arm does not commit its cell.

        `choiceIndex` is a **static** (`:18`) and `:76` writes it, so the dialog reopens on
        whatever was picked last. Reproduced as a module global: a per-instance copy would
        make every click default to `Locked Image`, which is a different application.
        """
        global choice_index
        gd = generic_dialog.GenericDialog("")                       # :72
        gd.add_choice("Reset:", list(CHOICES), CHOICES[choice_index])  # :73
        gd.show_dialog()                                            # :74
        if gd.was_canceled:                                         # :75
            return
        choice_index = gd.get_next_choice_index()                   # :76
        if choice_index == 0:                                       # :78
            self.unlock()
        elif choice_index == 1:                                     # :79
            self.reset_clipboard()
        elif choice_index == 2:                                     # :80
            self.reset_undo()

    @staticmethod
    def unlock():
        """unlock, SimpleCommands.java:84-94 — the `Locked Image` choice, and it **beeps on
        success**.

            boolean wasUnlocked = imp.lockSilently();
            if (wasUnlocked)
                IJ.showStatus("\\""+imp.getTitle()+"\\" is not locked");
            else {
                IJ.showStatus("\\""+imp.getTitle()+"\\" is now unlocked");
                IJ.beep();
            }
            imp.unlock();

        The naming is inverted from what it looks like: `lockSilently` **takes** the lock and
        returns whether it got it, so `wasUnlocked == true` means *the image was free, there
        was nothing to unlock* — the quiet path. The beep is the loud one, and it fires when
        the poll **failed**, i.e. when a lock really was broken.

        `imp.unlock()` runs on both arms (`:93`), outside the `if`. On the success arm that
        releases the lock this method just took; on the failure arm it releases somebody
        else's, which `ImagePlus.unlock`'s wrong-thread rule allows on purpose and is exactly
        what makes this row work at all.

        The reference's cell is empty because the specimen's image was not locked: the quiet
        arm, `showStatus` only, and the status bar is not one of the watched keys. So the
        *loud* arm is the assertion this row owes off the source, and
        `tests/test_simple_commands.py` takes it with a lock held by another thread.
        """
        imp = IJ.get_image()                                        # :85
        if imp is None:
            return
        was_unlocked = imp.lock_silently()                          # :86
        if was_unlocked:                                            # :87
            IJ.show_status(f'"{imp.title}" is not locked')          # :88
        else:
            IJ.show_status(f'"{imp.title}" is now unlocked')        # :90
            IJ.beep()                                               # :91
        imp.unlock()                                                # :93

    @staticmethod
    def reset_clipboard():
        """resetClipboard, SimpleCommands.java:96-99 — **the choice that used to refuse.**

            ImagePlus.resetClipboard();
            IJ.showStatus("Clipboard reset");

        Two lines, and until [#304](https://github.com/aseeber/PyFiji/issues/304) neither
        could be written: `ImagePlus.clipboard` was a static PyFiji had never had, so this
        raised, naming `Edit ▸ Copy` and `Edit ▸ Paste` as unbuilt and `clip` as one of the
        keys `command_survey.PRODUCED` could not answer. All three of those clauses are now
        false — #304 built the class, `Copy` runs, and `clip` is produced — so the refusal
        goes rather than being narrowed.

        **`Edit ▸ Paste` is still unbuilt and that does not hold this arm up**, which is
        worth saying because the old refusal named it: what this needs is the *slot*, not a
        reader of it, and `Copy`/`Cut`/`Internal Clipboard` are three writers and a reader
        between them. `Paste` refuses at the row for a floating-selection mechanism
        (`clipboard.MENU_GAPS`) that has nothing to do with resetting.

        This is the second of `Reset...`'s three choices; `empty-cells.tsv:69` prescribes
        driving the row again with `reset=Clipboard` to commit the `clip=16x16:...>none`
        cell, and that measurement is still owed — it needs a Fiji session.
        """
        image_plus.reset_clipboard()                                # :97
        IJ.show_status("Clipboard reset")                           # :98

    @staticmethod
    def reset_undo():
        """resetUndo, SimpleCommands.java:101-104 — `Undo.setup(Undo.NOTHING, null)`.

        Built, and `ij1/undo.py`'s `setup` cites this very line as the source of the
        empty-the-slot idiom (`:42-46`): `imp==null` empties the slot whatever `what` says,
        and the order matters because `whatToUndo = NOTHING` happens *before* `reset()`.

        So the third choice of this dialog is the one caller ij1 has for that arm, and it was
        transcribed before any row could reach it.
        """
        undo.Undo.setup(undo.NOTHING, None)                         # :102
        IJ.show_status("Undo reset")                                # :103

    # -- the twenty that refuse, with the four that have a body worth having --
    def show_fonts(self):
        """showFonts, SimpleCommands.java:64-69 — and the `Thread` is why its cell is empty.

            Thread t = new Thread(new Runnable() {
                public void run() {IJ.runPlugIn("ij.plugin.Text", "");}
            });
            t.start();

        `ij.plugin.Text` opens the `Fonts` window. **The instrument can see non-image
        windows** — `wins` is one of its keys and `Table...` and `Interactive Interpreter...`
        both record one appearing — so the empty cell here is not the window being invisible
        to it. It is the `start()`: the arm returns immediately and the reference sampled
        before the new thread had registered anything.

        That is the sharpest of the three reasons a cell in this file is empty, and the only
        one that is an **instrument gap** rather than an identity arm. #148's fifteenth-caution
        argument in one row: an empty cell is absence of evidence, not evidence of inertness.

        **`docs/wayfinder/settle-and-sweep.tsv:17-19` is what grades it instead**, and the
        gap this docstring described is a number there: `ms` of 2, 0 and 0 against
        `latency_ms` of 217, 179 and 190, with `dlg=NonBlockingGenericDialog[Fonts]` on 3
        of 3 drives and `wins_after=Fonts`. So the sentence above was right and the
        measurement that proves it was taken two years later, by the sweep
        [#187](https://github.com/aseeber/PyFiji/issues/187) built for a different reason.
        `ij1/text.py`'s module docstring reads the four columns out.

        `synchronized` on `:64` is on the method, not the thread body, and guards nothing
        this arm touches — recorded because a reader looking for what it protects will not
        find it either. **And neither does the one on `Text.run`**, which is the sharper
        version of the same observation and is the thing this arm makes true: the threads
        started here each construct their own `ij.plugin.Text`, so `synchronized` there locks
        a different object per click and the `gd` static it appears to protect is racy in
        ij1. `text.Text.__init__`'s `_lock` is that monitor transcribed at its real scope;
        `text.Text.run`'s docstring is where the race is written down.

        **The `Thread` is transcribed rather than collapsed**, which is
        `drag_and_drop.start`'s precedent for a `threading.Thread` made inside `ij1/` under
        ADR 0009's decision 2 — and here it is load-bearing twice: the empty cell *is* the
        thread, and a synchronous call would block the click on
        `NonBlockingGenericDialog.show_dialog`'s monitor, which does not return until the
        dialog is dismissed.

        Three things about it, all of them divergences or their absence:

        * **daemon where ij1's is not**, which is `drag_and_drop.start`'s divergence and
          its reason: a Java non-daemon thread keeps the JVM alive and ij1 relies on it; a
          Qt loop exiting should not wait on a dialog nobody can dismiss any more.
        * **unnamed**, because ij1's is. `drag_and_drop` names its thread only because
          `DragAndDrop.java:80` passes a literal; `:64-68` passes none, so Java calls it
          `Thread-N` and anything here that reads a thread name sees a name ij1 did not
          choose either.
        * **returned rather than dropped.** ij1's `t` is a local nothing reads; returning
          it is what lets a test join the thread instead of sleeping, and `show_fonts` has
          no other caller — `run`'s `elif` at `:47-48` discards it exactly as ij1 does.

        `IJ.runPlugIn("ij.plugin.Text", "")` is resolved **by import** rather than by
        reflection, which is `lut_applier.py:157-162`'s precedent and `installation`'s two
        hundred lines below: *"ij1 resolves the class by name through the command table's
        reflection; PyFiji resolves it by import."*
        """
        from pyfiji.ij1 import text

        t = threading.Thread(                                       # :64-68
            target=lambda: text.Text().run(""),                     # :66
            daemon=True)
        t.start()                                                   # :69
        return t

    def installation(self):
        """installation, SimpleCommands.java:119-128 — three platform arms, no menu row, and
        **it runs**.

            String url = IJ.URL2+"/docs/install/";
            if (IJ.isMacintosh()) url += "osx.html";
            else if (IJ.isWindows()) url += "windows.html";
            else if (IJ.isLinux()) url += "linux.html";
            IJ.runPlugIn("ij.plugin.BrowserLauncher", url);

        **Note there is no `else`**: on any fourth platform the URL is the directory and the
        browser gets a listing. The three-arm chain is transcribed rather than reduced to
        Windows, because `IJ.isWindows` is a property of the machine and baking the answer in
        is how a port stops being a transcription.

        No row carries `install` in Fiji's command table. The arm is here because a macro can
        pass the argument — see the module docstring's last section.

        **This arm refused until [#289](https://github.com/aseeber/PyFiji/issues/289), for two
        reasons, and both of them were false when they were written.** It is worth reading them
        together, because the pair is that ticket's whole finding: they sat in the one part of
        this file no instrument reads.

        * Its refusal named `ij.plugin.BrowserLauncher` as the thing PyFiji has not got.
          `browser_launcher.py:153` is the class, `:162` its `run`, and four `Help` rows have
          been running through it since [#158](https://github.com/aseeber/PyFiji/issues/158).
        * The comment on the chain said *"`isMacintosh` and `isLinux` are not transcribed —
          `ij.py` has `is_windows` alone"*. `ij.py` has all three (`:737`, `:755`, `:776`), and
          `is_linux`'s own docstring names **`SimpleCommands.showDirectory`** as its reader —
          which is two hundred lines below the comment denying it exists, in this file.

        `IJ.runPlugIn("ij.plugin.BrowserLauncher", url)` is resolved **by import** rather than
        by reflection, which is `lut_applier.py:157-162`'s precedent for the same line shape:
        *"ij1 resolves the class by name through the command table's reflection; PyFiji
        resolves it by import."* So `IJ.runPlugIn` is not a mechanism this arm waits on, and a
        sharpened refusal naming it would have been a second false sentence rather than a fix.

        **On a Mac it still refuses, and the sentence is the right one.** `open_url` raises
        `browser_launcher.MAC_ARM_GAP` at `BrowserLauncher.java:89-90` — the macro
        interpreter — and `BrowserLauncher.run` catches `OSError` only, so it propagates. That
        is `MECHANISM_GAPS`' #95 narrowing arriving by deletion: the refusal a Mac user reads
        now belongs to the class that owns the arm instead of to the class that called it.
        """
        url = URL2 + "/docs/install/"                               # :120
        # All three platform predicates are `ij.py`'s and all three are transcribed, so the
        # chain is ij1's rather than the one arm this machine takes. On the branch ADR 0001
        # pins, `:123-124` is live and the other two are not — which is a property of the
        # machine and not of the port, and is the difference the deleted comment got wrong.
        if IJ.is_macintosh():                                       # :121-122
            url += "osx.html"
        elif IJ.is_windows():                                       # :123-124
            url += "windows.html"
        elif IJ.is_linux():                                         # :125-126
            url += "linux.html"
        browser_launcher.BrowserLauncher().run(url)                 # :127

    def about_plugins_help(self):
        """aboutPluginsHelp, SimpleCommands.java:130-135 — `Help ▸ About Plugins ▸ About This
        Submenu...`, one `IJ.showMessage` and nothing else.

        The message text is transcribed as `ABOUT_PLUGINS_MESSAGE` below rather than dropped,
        because it is the whole of the row — and the sentence that used to end *"when the
        modal message box exists, this arm is `IJ.showMessage(title, ABOUT_PLUGINS_MESSAGE)`
        and no more work is owed"* was a prediction this method can now be read against: that
        is exactly the line, and no more work was owed.

        **`IJ.error` exists here and `IJ.showMessage` does not** was the argument that queued
        this row, and it was right about the channel and wrong about the method.
        [#509](https://github.com/aseeber/PyFiji/issues/509) built `ij.show_message`, whose
        `ij==null` arm is ij1's own `System.out.println(msg)` (`IJ.java:816-817`, javadoc
        `:803`), so a headless PyFiji does here exactly what a headless ij1 does. The
        asymmetry the old paragraph named is still real and is still the reason `IJ.error` is
        not a substitute for this call: `error` records, logs and **aborts the running macro**
        where `showMessage` does none of the three. What changed is that nothing has to be
        substituted.

        **The title is the one thing a headless run drops.** `"About Plugins" Submenu` — with
        ij1's own escaped quotes, `:131` — reaches `show_message` and is not printed, because
        `:817` prints `msg` alone. `ABOUT_PLUGINS_TITLE` below is where it stays observable.
        """
        IJ.show_message(ABOUT_PLUGINS_TITLE, ABOUT_PLUGINS_MESSAGE)   # :131-134

    def image_to_results(self):
        """imageToResults, SimpleCommands.java:171-175 — `Image ▸ Transform ▸ Image to Results`.

            ResultsTable rt = ResultsTable.createTableFromImage(IJ.getImage());
            if (rt!=null)
                rt.show("Results");

        **Three statements and no error arm**: `createTableFromImage` answers None only for
        a null image, and `IJ.getImage()` has already raised for that — so `:173`'s guard is
        ij1 defending a static against a caller this row is not.

        Specimen-dependent, and the reference proves the interesting half: the two cells
        differ only in the `rt` digest, so the *shape* of the table is the ROI's rectangle
        (16 rows, columns `X32`..`X47`) on both specimens and only the values change. The
        second `" ,"` of the cell's `rthead` is `addLabel(" ", "Y"+y)`'s heading and the
        first is `show("Results")` turning row numbers on — two different columns that
        render as the same two characters, which is why the cell reads `" , ,X32"`.

        **The cell is still not whole-cell assertable through `command_survey.snapshot`**:
        `rtn`, `rthead` and `rt` are three of the thirteen keys `PRODUCED` cannot answer,
        and the reason is no longer *no `ResultsTable`* — it is that `precondition` does not
        seed the system table, so every row's `rt=2` pre-state would compare against an
        empty one. `tests/test_simple_commands.py` computes the three the way
        `tests/test_analyzer.py:111-118` does, off `command_effects.js:1603-1617`.
        """
        rt = results_table.ResultsTable.create_table_from_image(
            IJ.get_image())                                         # :172
        if rt is not None:                                          # :173
            rt.show("Results")                                      # :174

    def results_to_image(self):
        """resultsToImage, SimpleCommands.java:177-186 — the reverse, and its error arm is
        the one PyFiji would always take.

            ResultsTable rt = ResultsTable.getResultsTable();
            if (rt==null || rt.size()==0) {
                IJ.error("Results to Image", "The Results table is empty");
                return;
            }

        **This paragraph said *"PyFiji has no system Results table, so `getResultsTable()` has
        no answer at all — not an empty one"*, and
        [#327](https://github.com/aseeber/PyFiji/issues/327) made it false**:
        `analyzer.get_results_table` (`analyzer.py:316`) is the singleton and `:324` says it
        never returns `None`. The `NOT_TRANSCRIBED` sentence above was rewritten by that
        ticket and this docstring under it was not, which is
        [#153](https://github.com/aseeber/PyFiji/issues/153)'s *copies move apart* at a
        distance of thirty lines — and it survived because `claim_audit`'s row gate exempts
        every claim about a row a live gap table carries (`claim_audit.py:965-966`), which is
        this row exactly.

        What was left after that ticket was the second half of ij1's guard and then the
        image, and [#516](https://github.com/aseeber/PyFiji/issues/516) built
        `getTableAsImage`. Both arms run now, and the error arm is the one PyFiji takes by
        default rather than the one it cannot leave: a table that really is empty gets ij1's
        own `IJ.error`, which records, logs and aborts a running macro.

        **`getTableAsImage` can answer None on a non-empty table** (`:183-184`), which is
        the third outcome and the one neither guard covers: `rt.size()` counts rows and
        `:374`'s test counts *live columns*, so a table with two rows and no column at all
        passes `:179` and returns here with nothing. `results_table.get_table_as_image` has
        the reading.

        The reference measured the *success* arm — a 2x2 32-bit image titled `Results Table`,
        from the two-row table the precondition leaves in front. Its whole cell is inside
        `command_survey.PRODUCED`, which makes this the one row of the five in #516 that can
        be asserted key for key through the serialiser rather than through a local one.
        """
        from pyfiji.ij1 import analyzer

        rt = analyzer.get_results_table()                           # :178
        if rt is None or rt.size() == 0:                            # :179-182
            IJ.error("Results to Image", "The Results table is empty")
            return
        ip = rt.get_table_as_image()                                # :183
        if ip is None:                                              # :184
            return
        image_plus.ImagePlus("Results Table",
                             image_plus.ArrayPlanes(ip)).show()     # :185

    def show_missing_plugins_message(self):
        """showMissingPluginsMessage, SimpleCommands.java:194-200 — macOS Path Randomization.

        No menu row on any platform: `ImageJ.java` raises it by hand when a plugin scan comes
        back empty on macOS. Same mechanism as `about` above, and here for the same reason
        `install` is — the argument is reachable from a macro.

        **Built by [#509](https://github.com/aseeber/PyFiji/issues/509) as a passenger**, and
        it is the clearest evidence that ticket's finding was about the *method* rather than
        about the four queued rows: this arm has **no label at all**, so no queue counted it,
        no `MENU_GAPS` named it, and nothing but `ij.show_message` existing could have moved
        it. `silent_arms.ROW_EXPOSURE` is the instrument that would have seen it — a row
        running past a named absence — and it counts labels, which this arm has none of.

        The four-line message is `PATH_RANDOMIZATION_MESSAGE` below, with ij1's `"\\n \\n"`
        paragraph break and `IJ.URL2` joined live for `ABOUT_PLUGINS_MESSAGE`'s reason.
        """
        IJ.show_message(PATH_RANDOMIZATION_TITLE,
                        PATH_RANDOMIZATION_MESSAGE)                 # :195-199

    def open_control_panel(self):
        """openControlPanel, SimpleCommands.java:188-192 — `Help ▸ Examples ▸ Open as Panel`,
        and its cell is **two preference keys**, which is a trap worth naming.

            Prefs.set("Control_Panel.@Main", "51 22 92 426");
            Prefs.set("Control_Panel.Help.Examples", "144 107 261 373");
            IJ.run("Control Panel...", "");

        `prefs.set` is built, so two of these three lines are one call each and the row looks
        half-done for free. **It is not, and the reference is what says so**: the cell records
        `Control_Panel.@Main` ending at `51 22 136 426` — width **136**, not the 92 this
        method writes. The Control Panel window opened, resized itself and wrote the pref
        back. So reproducing the *cell* means reproducing the window, and writing the two
        literals would produce a value Fiji never leaves behind.

        That is `CONTEXT.md`'s caution about a line credited with a mechanism it does not
        implement, arriving as a *measurement* rather than as a review comment: the two
        `Prefs.set` calls are visible, cheap and wrong on their own.

        **All three statements run as of
        [#649](https://github.com/aseeber/PyFiji/issues/649)**, and the trap above is still
        the whole account of why: `prefs.set_string` writes `51 22 92 426`, `:191` opens the
        window, `ControlPanel.restoreGeometry` hands that rectangle to the frame, Win32
        declines a tracking width below `image_window.MIN_FRAME_WIDTH`, and the
        `componentMoved` adapter writes **136** back over the 92. The row's cell is the
        difference between the literal at `:189` and what the window leaves behind, and
        nothing but the window can produce it.

        `.Control_Panel.Help.Examples` at `:190` is the other half, and it is the statement
        that decides which arm of `load()` a click takes: with that key in the table,
        `loadProperties` finds **two** visible panels and `restoreVisiblePanels` builds a
        child panel for `Help > Examples` as well as restoring the main one. So this row
        drives the arm `ij1/control_panel.py`'s module docstring says the measured install
        took, twice over.
        """
        prefs.set_string(MAIN_PANEL_KEY, MAIN_PANEL_GEOMETRY)       # :189
        prefs.set_string(EXAMPLES_PANEL_KEY, EXAMPLES_PANEL_GEOMETRY)   # :190
        executer.run_with_options(CONTROL_PANEL_LABEL, "")          # :191

    def install_magic_montage_tools(self):
        """installMagicMontageTools, SimpleCommands.java:202-212 — and the shift key picks
        the arm.

            String path = "/macros/MagicMontageTools.txt";
            MacroInstaller mi = new MacroInstaller();
            if (IJ.shiftKeyDown())
                 Toolbar.showCode(name, mi.openFromIJJar(path));
            else
                try { mi.installFromIJJar(path); } catch (Exception e) {}

        **Built by [#615](https://github.com/aseeber/PyFiji/issues/615)**, which paid both
        halves of the sentence this method used to raise: `openFromIJJar` is
        `macro_installer.MacroInstaller.open_from_ij_jar` — the same resource tree
        `IJ.runMacroFile("ij.jar:…")` reads, since PyFiji's jar is that package — and the
        toolbar's macro-tool slots are `toolbar.add_macro_tool`.

        **The shift arm is the one that is still absent**, and it is a different thing from
        what the sentence used to say: `Toolbar.showCode(name, text)` (`Toolbar.java:2085-2090`)
        opens the macro file in the Script Editor, which is `ij.plugin.frame.Editor` and a
        window. `IJ.shift_key_down()` is false on every path this port has — nothing writes
        the key state (`ij.setKeyDown` is named absent in `ij1/ij.py`) — so the arm is
        unreachable rather than merely unbuilt, and it is named rather than raised because a
        raise on a branch nothing can enter is a refusal no test can drive.

        **The `catch (Exception e) {}` at `:211` is empty**, so on the ordinary path a failure
        to install is completely silent. Recorded because the empty cell in the reference is
        consistent with the install succeeding *and* with it failing, and no reading of the
        cell can tell those apart — a second row for #148's argument. That is now this row's
        one honest weakness and the reason `tests/test_simple_commands.py` grades it by the
        slots rather than by the cell: the cell is `-` whether seven tools arrived or none
        did, and only the toolbar can say which.

        **ij1 builds `path` from `name`** (`:203-204`) rather than writing one literal,
        because `Toolbar.showCode` wants the bare file name as the editor's title — so the
        two locals are not redundant and both are kept.
        """
        from pyfiji.ij1 import macro_installer

        name = "MagicMontageTools.txt"                              # :203
        path = "/macros/" + name                                    # :204
        mi = macro_installer.MacroInstaller()                       # :205
        # `:206-207` — `if (IJ.shiftKeyDown()) Toolbar.showCode(name, mi.openFromIJJar(path))`.
        # See this docstring: `name` is what that arm wants and nothing here can enter it.
        try:                                                        # :209
            mi.install_from_ij_jar(path)                            # :210
        except NotTranscribed:
            # ij1's `catch (Exception e) {}` would swallow this, and swallowing a refusal
            # is the one thing a transcription may not do: the row would report `OK`, the
            # cell would match, and nothing would have been installed. `ij.set_auto_threshold`
            # took the same narrowing over the same shape of `catch` (ADR 0018).
            raise
        except Exception:                                           # :211
            pass

    def open_interactive_mode_editor(self):
        """openInteractiveModeEditor, SimpleCommands.java:214-218 — three lines and a whole
        subsystem.

            Editor ed = new Editor();
            ed.setSize(600, 500);
            ed.create(Editor.INTERACTIVE_NAME, "");

        `ij.plugin.frame.Editor` is the Script Editor, which #142 measured as one of exactly
        **three** classes in the hand-off graph wanted by more than one ticket — the other two
        being `BrowserLauncher` and `RoiManager`, and all three mechanisms. It also gates the
        85 `Help ▸ Examples` ladder rows, which is why #150 ranks it at 45 rows rather than at
        one.

        The cell records `wins=Results>Results|Interactive Interpreter`, so what a user is
        waiting on is a titled top-level window in `WindowManager`'s non-image registry —
        `wins` again, and `fonts` above wants the same thing.

        **The three statements are each a different ticket's.** #495 built the `Editor` and
        its `create`; [#607](https://github.com/aseeber/PyFiji/issues/607) built `set_size`
        (one line, and the only `setSize` call in this install) and the interactive arm
        `create:346-350` takes for this name alone. `ed` is discarded, exactly as ij1 discards
        it: the window is in `WindowManager` from `:135` and nothing holds a second reference.

        **`Editor.create` does not return**, so the whole of the window's behaviour after
        this method is the text area's: `enter_interactive_mode` writes a banner and
        `key_released` runs a line of macro per Enter. This method is three statements and
        the row is the rest of the file.
        """
        from pyfiji.ij1 import editor

        ed = editor.open_editor()                                   # :215, new Editor()
        ed.set_size(600, 500)                                       # :216
        ed.create(editor.INTERACTIVE_NAME, "")                      # :217

    def show_directory(self, arg):
        r"""showDirectory, SimpleCommands.java:220-264 — **all seven `File ▸ Show Folder`
        rows**, one arm, and the longest method in the file.

        Everything down to `:245` is path resolution and four error arms; `:247-263` is the
        launch. Both halves are built now:
        [#158](https://github.com/aseeber/PyFiji/issues/158) paid the launcher and
        [#500](https://github.com/aseeber/PyFiji/issues/500) paid the last three
        `IJ.getDirectory` arms, so this method has no mechanism left in it.

        **Two things a reading of the seven labels gets wrong.**

        * `arg.toLowerCase()` at `:221` is applied to the *stripped* argument, so
          `showdirImageJ` asks `IJ.getDir("imagej")` and `showdirLuts` asks for `"luts"`.
          All seven therefore hit arms `ij.get_directory` answers; which of them names a
          folder that exists is a property of the machine, not of the port.
        * `"image"` has two error arms of its own at `:224-228` that are **not** about the
          directory: with no image at all it is `IJ.noImage()`, and with an image that has
          never been saved it is *"No file is associated with front image"*. This module
          could not transcribe them until the `image` arm existed, because
          `get_directory('image')` raised rather than returning `None` and the `if` above
          them could not be entered. They are here now and
          `tests/test_simple_commands.py` drives both.

        **`:238-243` IS UNREACHABLE AND THE REASON WRITTEN HERE WAS THE WRONG ONE.**
        This paragraph used to say *"Then `:238-243` checks the same thing again through a
        second `IJ.getDir("image")`. Two guards on one condition, and the second one is
        unreachable — `path` cannot be non-null at `:238` and null at `:239`."* The
        conclusion holds and the reading does not: `:240` is `if (!imgPath.exists())`, an
        **existence** test, where the guard it duplicates is `:233`'s `if (!dir.exists())`
        five lines above — not `:223`'s null test at all. So the pair is *exists* and
        *exists*, over a path the second `IJ.getDir("image")` recomputes from unchanged
        state, and the error it would raise (`"Image not found"`) is a third message no
        row can ever see. Recorded, not simplified: a port that drops ij1's redundant
        guard has to be able to say *which* guard it was. Found by reading `:238-243`
        while building the arm that makes them live — the sentence had stood since #147
        and nothing in the tree could have told it from the truth, because the arm above
        it raised.

        **And a built `IJ.getDirectory` arm is not the same as a folder that exists.** The
        seven arms now give *four* outcomes in PyFiji's own tree, measured on a launch
        with no `--ijpath`: `imagej` names a directory that is there and reaches the
        launcher; `home` and `temp` likewise; `luts` names `<imagej>/luts/`, which is not,
        and stops at `:233-236`; `macros` and `plugins` return **`None`** — the plugins
        tree was not found — and stop at `:229-231`, a *different* `IJ.error("Folder not
        found: ")` four lines up; and `image` returns `None` with no image in front,
        reaching `:225-226`'s `IJ.noImage()` instead of either. Four spellings of two
        failures, which a reader merges and a caller cannot. **All seven `run`**, because
        an error ij1 would also produce on the same directory is a faithful outcome —
        ADR 0017's *"PyFiji's menu length is now a property of the launch"* reaching a
        row's behaviour rather than its count.

        Until #158 this paragraph ended *"which is why `MENU_GAPS` names the launcher for
        all seven instead of trying to be per-row clever about a folder"*, and that was
        the right call while the door was missing: naming the folder would have made the
        refusal a statement about this machine. With both the door and the arms built the
        per-row difference is an **outcome** rather than a refusal, so nothing has to be
        clever about it.

        **The Linux arm and the fallback are two different doors, not one mechanism.**
        `:247-253` is `Runtime.exec(new String[] {"xdg-open", path})` **inside
        `if (IJ.isLinux())`**, and `:254-263` is `Desktop.open`, whose failure message
        concatenates both errors. #158's body called the pair *"one detached-process
        launcher"*; on the platform ADR 0001 pins the `exec` never runs and `Desktop.open`
        spawns nothing, so what these rows need is the desktop door and `ij1/outside.py`
        is where both doors live with that measured.

        The three `IJ.debugMode` log lines (`:245`, `:248`, `:255`) are **named absences**,
        the way `thresholder.py:404` and `image_writer.py:90` name theirs: `IJ.debugMode`
        has no writer in PyFiji, so a transcribed `if` would be dead code that reads as
        coverage.
        """
        from pyfiji.ij1 import window_manager

        arg = arg.lower()                                           # :221
        path = get_directory(arg)                                   # :222
        if path is None:                                            # :223
            if arg == "image":                                      # :224
                # `WindowManager.getCurrentImage()` and **not** `IJ.getImage()`, which is
                # what `:238` reads nine lines down: this one must be able to answer null
                # without the `noImage`-and-abort the accessor does, because printing that
                # message is the arm's own job on the next line.
                if window_manager.WindowManager.current_image is None:   # :225
                    IJ.no_image()                                   # :226
                else:
                    # `:228` — an image that was never read from a file. One message, no
                    # title, so `IJ.error`'s one-argument overload: it aborts a macro the
                    # way `:230`'s two-argument form does not.
                    IJ.error("No file is associated with front image")
            else:
                IJ.error("Folder not found: " + arg)                # :230
            return                                                  # :231
        # `:232` — `new File(path)`, whose `toString` drops the trailing separator
        # `IJ.getDirectory` guarantees. Built here rather than inlined twice, because both
        # the existence test and the launch take it and ij1 takes them from one object.
        dir_ = pathlib.Path(path)                                   # :232
        # `:233-237` — the directory has to exist on disk as well as be nameable.
        #
        # **`exists()` and not `isDirectory()`, and the difference only became live with
        # #158.** ij1's line is `if (!dir.exists())`, so a *file* at this path passes and
        # gets handed to `Desktop.open`, which opens it in whatever is registered for its
        # extension. This read `is_dir()` while everything below it raised regardless,
        # where the two were indistinguishable; now the test decides whether the door is
        # used, so it is ij1's.
        if not dir_.exists():                                       # :233-234
            IJ.error("Folder not found: " + arg)                    # :235
            return                                                  # :236
        if arg == "image" and IJ.get_image() is not None:           # :238
            # `:239-243`, the second `"image"` guard. Unreachable — see the docstring for
            # which guard it duplicates and why the reason written here was wrong for
            # ninety tickets. Transcribed because ij1's redundancy is a fact about ij1,
            # and `IJ.getDir("image")` really is called twice on this path: a reader
            # counting the calls has to find two.
            img_path = pathlib.Path(get_directory("image"))         # :239
            if not img_path.exists():                               # :240
                IJ.error("Image not found")                         # :241
                return                                              # :242
        msg1 = ""                                                   # :246
        if IJ.is_linux():                                           # :247
            try:
                # `path` and not `dir`: ij1 hands `xdg-open` the string, which still carries the
                # trailing separator `IJ.getDirectory` put on it, and hands `Desktop.open` the
                # `File`, which does not. Two spellings of one folder, one line apart, and the
                # argument is the whole of what these rows can be asserted on.
                outside.runtime_exec(("xdg-open", path),            # :249
                                     "SimpleCommands.java:249")
                return                                              # :250
            except OSError as e2:                                   # :251
                # The *text* diverges and the shape does not: ij1 concatenates a `Throwable`,
                # whose `toString` is `java.io.IOException: Cannot run program "xdg-open"`, and
                # Python's `{e2}` is the message alone. Declared rather than reproduced — an
                # invented Java class name in a PyFiji error would be worse than a short one.
                msg1 = f"xdg-open error: {e2}"                      # :252
        try:
            # `:256` is `Desktop desktop = Desktop.getDesktop()` and `:257` the `open` — one
            # call here, for the reason `outside.desktop_open` gives.
            outside.desktop_open(dir_, "SimpleCommands.java:256-257")
        except OSError as e:                                        # :258
            msg2 = f"Desktop.open error: {e}"                       # :259
            if msg1:                                                # :260
                msg2 = msg1 + "\n" + msg2                           # :261
            IJ.error("Show Folder", msg2)                           # :262

    def measure_stack(self):
        """measureStack, SimpleCommands.java:266-274 — `Image ▸ Stacks ▸ Measure Stack...`,
        **both arms**, since [#596](https://github.com/aseeber/PyFiji/issues/596).

            if (imp.isLocked()) {
                IJ.showStatus("Image is locked: \\""+imp.getTitle()+"\\"");
                IJ.beep();
            } else
                IJ.runMacroFile("ij.jar:MeasureStack", null);

        The locked arm is `showStatus` and `beep` and was built the day the class arrived;
        the else-arm is the macro language, and it waited three slices of `ij.macro.Functions`
        for ten built-ins. #586 built `Macro_Runner.runMacroFromIJJar` and #596 the built-ins,
        so this method is four statements and no refusal.

        **The row's observable is the only one in this class that is not a window.**
        Specimen-dependent, and the cell says why: `rtn` is 17 on the 17-slice specimen and
        16 on the 16-slice one, plus `img.slice` moves to the last slice. One measurement per
        slice, so the row's observable is the stack's depth — and the `rt=` digest grades all
        five columns of all seventeen rows, which is the strongest grade any row of this
        class gets.

        **`null` and not `""` for the argument** (`:273`): `runMacroFile` turns a null into
        the empty string at `Macro_Runner.java:71`, so the two spellings agree here. `search`
        below passes a real argument through the same door, which is where the distinction
        is visible.
        """
        imp = IJ.get_image()                                        # :267
        if imp is None:
            return
        if imp.locked:                                              # :268
            IJ.show_status(f'Image is locked: "{imp.title}"')       # :269
            IJ.beep()                                               # :270
            return
        IJ.run_macro_file("ij.jar:MeasureStack", None)              # :272

    def display_luts(self):
        """`SimpleCommands.java:43-44` — `Image ▸ Color ▸ Display LUTs`, which is **one
        statement on the `case` label and no method of its own**.

            else if (arg.equals("display"))
                IJ.runMacroFile("ij.jar:ShowAllLuts", null);

        A method here where ij1 has none, for `measure_stack`'s reason inverted: there the
        `case` carries a two-arm method and here it carries one call, and the method exists
        so that the docstring has somewhere to live. The call is the row.

        **THE MACRO'S PRODUCT IS A FUNCTION OF THE INSTALL AND THE REFERENCE MEASURED THE
        OTHER ONE.** `macros/ShowAllLuts.txt:5` is `getList("LUTs")`, which is `IJ.getLuts`
        reading the live `Image ▸ Lookup Tables` menu (`IJ.java:2459-2475`); ij1's own
        `IJ_Props.txt` puts twelve `ij.plugin.LutLoader` rows there and `Menus.addLuts`
        adds one per `.lut` file in the install's `luts/` directory — 36 on ADR 0001's. So
        the montage is 12 panels on this port's bar and 48 on the measured one, and
        `command-effects.tsv:174` records the second: `img.w=1032` is `4*258` and holds on
        both, `img.h=600` is `ceil(48/4)*50` where this bar gives 150.

        **It is the only row of this class whose committed cell splits that way**, and the
        split is clean rather than awkward: the width, the bit depth, the title, the window
        count, the clipboard and the undo slot are all independent of how many LUTs there
        are, and the height, the pixel digest, the labels digest, the magnification and the
        window rectangle are not. `tests/test_simple_commands.py` asserts the first group
        against the cell and derives the second from the count.

        **The thirteen statements above `:16` were the last thing anybody priced**:
        [#612](https://github.com/aseeber/PyFiji/issues/612) paid twelve built-ins and then
        found the macro stopping on `run("Select All")` — `ij.plugin.Selection`, a class in
        a different submenu that no count of built-ins could have named. Below it is
        `Executer.loadLut`, which is what the 36 directory LUTs would need and which this
        port's bar never asks for.

        **`null` and not `""`**, as `measure_stack` above explains.
        """
        IJ.run_macro_file("ij.jar:ShowAllLuts", None)               # :44

    def search(self):
        """search, SimpleCommands.java:115-117 — one line, and the return value is the state.

            searchArg = IJ.runMacroFile("ij.jar:Search", searchArg);

        The macro's return value is remembered in the static (`search_arg` here), so the
        search box reopens with the previous term. Nothing else is owed: with an interpreter
        this arm is complete.

        Its cell is empty and its `ms` is 2087 and 3273 — by far the slowest of the 24 — so
        the macro ran, took two to three seconds, and left nothing any watched key can see.
        A third shape for #148: not an identity arm and not a sampling race, but work done
        entirely inside a subsystem the instrument does not observe.

        **TWO ARMS REACH THAT CELL AND THE `ms` BELONGS TO NEITHER OF THEM.**
        `macros/Search.txt:33` is `Dialog.show()`, and what it does depends on whether the
        caller set macro options. `docs/wayfinder/column-growth-rows.md` section 0 is
        [#502](https://github.com/aseeber/PyFiji/issues/502)'s ruling that
        `tools/command_effects.js:2334` drives **every** row through `IJ.run(label,
        options)`, so `showDialog` takes `GenericDialog.java:1509-1512` -- `dispose();
        return;` -- and the macro runs **on**. It then stops four lines later:
        `addStringField("_", ...)` saves the empty label, `Macro.getValue` searches the
        options for a bare `=`, `Macro.java:121-124` rejects the one in `path=` because a
        letter precedes it, the default comes back, and `:38-39` is `exit("Search string
        is empty")`. On the other arm -- a click, with no options -- the dialog is shown
        and a cancel runs `finishUp` and throws `MACRO_CANCELED` at `:33`.

        **Both arms leave every watched key alone, which is why the cell cannot tell them
        apart, and [#604](https://github.com/aseeber/PyFiji/issues/604) drives both.** What
        neither explains is the `ms`: 2087 and 3273 against this class's median of about
        170. Dismissing a dialog would account for it and `:39` would not, and #502's
        ruling says there was no dialog. That is left as an open reading rather than
        resolved, because resolving it needs the reference re-driven and this port's two
        arms already agree with the cell. See `macro-language.md` section 28.

        **And a click does not reach either arm here.** This dialog's two-line
        `addMessage` spans both columns and wants more width than they give, so
        `generic_dialog.arrange_grid` refuses with `GridBagLayout`'s column-growth pass --
        the wall #502 found seven labels behind and gating none of them, for exactly this
        reason. `tests/test_search_row.py` asserts that refusal directly.

        **`search_arg` comes back as the literal `"[aborted]"` and not as `None`**, which
        is `Macro_Runner.runMacro:173`'s answer for a `MACRO_CANCELED` and is the same
        string `:176` gives for any other throw. The macro's own `return` at
        `Search.txt:72` is below the dialog and never runs. So the static this line exists
        to feed is seeded with a word on the first cancel, and `Search.txt:11`'s
        `if (arg!="")` is then **true** on the next click — the macro splits `"[aborted]"`
        on `|`, gets one element, and `:13`'s `args.length==4` is false, so every field
        keeps its default. ij1 reopens the box unchanged by that route rather than by the
        argument being empty, which is a thing only running it says. No committed cell
        reaches a second invocation.
        """
        global search_arg

        search_arg = IJ.run_macro_file("ij.jar:Search", search_arg)  # :116


#: `aboutPluginsHelp`'s caption, `SimpleCommands.java:131` — ij1 writes the quotes into the
#: literal, so the window's title really is `"About Plugins" Submenu` with two of them. Named
#: as of [#509](https://github.com/aseeber/PyFiji/issues/509), which is when the call became
#: live and the caption became a value rather than a line in a docstring: `IJ.java:817` prints
#: the message alone, so this is the one term of the pair a headless run does **not** emit,
#: and the only way a test can assert the row builds it correctly is to name it here.
ABOUT_PLUGINS_TITLE = '"About Plugins" Submenu'

#: `aboutPluginsHelp`'s message body, `SimpleCommands.java:132-134` — the whole of the row,
#: and as of #509 the whole of what it prints. Newlines and the lone space on the third line are ij1's:
#: `"\\n \\n"` is how it spaces a paragraph in an AWT message, and a transcription that
#: normalised it would change what the box looks like.
#:
#: **The stem is `ij.URL2` and this module used to keep its own copy of it**, which is the
#: `IJ_URL2` [#289](https://github.com/aseeber/PyFiji/issues/289) deleted:
#:
#:     IJ_URL2 = "https://imagej.net/ij"    # `IJ.URL2`, `IJ.java:29`
#:
#: Wrong three ways at once, and `gel_analyzer.py:447-453` had already found two of them and
#: named the sweep it was waiting for. `IJ.java:48` is `URL2` and holds
#: `"http://imagej.net/ij"`; `IJ.java:29` is a **blank line**; and the reason the copy gave for
#: existing — *"`ij.py` has no other use for it yet"* — was false when it was written, because
#: `ij.py:75` **is** where `URL2` lives and `browser_launcher.py:72` and
#: `image_calculator.py:62` both import it from there.
#:
#: So the copy is not corrected, it is **removed**: joining the stem live is what
#: `image_calculator.py:198` and `gel_analyzer.py:466` do, and what
#: `folder_opener.HELP_URL`'s own comment gives as the thing to avoid — *"joining it here
#: would put a second spelling of the stem in a second module"*. A scheme cannot drift out
#: of a constant that is not there.
#:
#: **And it was not cosmetic.** This message is declared below as the whole of
#: `About This Submenu...`, one of #289's sixteen rows, so the row's own text was wrong by a
#: scheme for as long as the copy stood.
ABOUT_PLUGINS_MESSAGE = (
    "Plugins packaged as JAR files can add entries\n"
    "to this submenu. There is an example at\n \n"
    + URL2 + "/plugins/jar-demo.html")

#: `showMissingPluginsMessage`'s caption and body, `SimpleCommands.java:195-199`. Reachable
#: from a macro and from `ImageJ.java` alone — there is no menu row — and transcribed as of
#: [#509](https://github.com/aseeber/PyFiji/issues/509) for `ABOUT_PLUGINS_MESSAGE`'s reason:
#: the `"\\n \\n"` break and the stem joined live, never copied.
PATH_RANDOMIZATION_TITLE = "Path Randomization"
PATH_RANDOMIZATION_MESSAGE = (
    "Plugins were not loaded due to macOS Path Randomization.\n"
    "To work around this problem, move ImageJ.app out of the\n"
    "ImageJ folder and then copy it back. More information is at\n \n"
    + URL2 + "/docs/install/osx.html#randomization")

#: The sixteen rows a click **runs**, `label -> argument`. Arguments come from
#: `IJ_Props.txt` except `rename`, which `Menus.addMenuBar` installs by hand
#: (`menus.py:3276`) and which the ROI popup also carries (`popup03`).
MENU_ROWS = {
    "Rename...": "rename",                    # menus.py:3276 + popup03
    "Set Label...": "set",                    # IJ_Props.txt tools_12
    "Remove Slice Labels": "remove",          # IJ_Props.txt tools_10
    "Reset...": "reset",                      # IJ_Props.txt utilities15
    # `File ▸ Show Folder`, **all seven** since #500 paid the last three arms. All seven are
    # hand-installed by `Menus.addMenuBar` (`Menus.java:122-128`) rather than read out of
    # `IJ_Props.txt`, and the argument is the label with `showdir` in front — which
    # `showDirectory` then lowercases and strips (`:221`).
    #
    # The `Menus.java` lines here are the file's and **not** the ones `menus.py:3191` cites for
    # the same seven rows: that comment says `:123-129`, one past each end. It is the head of a
    # drift measured while this ticket transcribed the rows — 55 of `menus.py`'s 58
    # `add_plug_in_item` citations name a line that does not hold the label they pass, 39 off by
    # one and 16 by two — and [#182](https://github.com/aseeber/PyFiji/issues/182) owns the
    # sweep. Not fixed piecemeal here, because half a file agreeing is worse than none of it.
    "ImageJ": "showdirImageJ",                # Menus.java:126
    "LUTs": "showdirLuts",                    # Menus.java:125
    "Macros": "showdirMacros",                # Menus.java:124
    "Plugins": "showdirPlugins",              # Menus.java:123
    "Home": "showdirHome",                    # Menus.java:128
    "Image": "showdirImage",                  # Menus.java:122
    "temp": "showdirTemp",                    # Menus.java:127
    # [#509](https://github.com/aseeber/PyFiji/issues/509) — `ij.show_message`'s `ij==null`
    # arm is `System.out.println(msg)`, so `aboutPluginsHelp` is a complete method and this
    # label left `MENU_GAPS` for `MENU_ROWS`. Its cell is empty on both specimens
    # (`command-effects.tsv:424`), which is what a notice that moves no watched key records.
    "About This Submenu...": "about",         # IJ_Props.txt about01
    # [#516](https://github.com/aseeber/PyFiji/issues/516) — the four rows that were *a live
    # ResultsTable and its window*. The two `File ▸ Import` labels carry a **trailing
    # space**, which is `IJ_Props.txt`'s and not a typo: `import06` and `import07` spell it,
    # and a lookup without it finds nothing.
    "Results... ": "import",                  # IJ_Props.txt import06
    "Table... ": "table",                     # IJ_Props.txt import07
    "Image to Results": "itor",               # IJ_Props.txt transform10
    "Results to Image": "rtoi",               # IJ_Props.txt transform11
    # [#586](https://github.com/aseeber/PyFiji/issues/586) -- the first of this class's
    # four `IJ.runMacroFile('ij.jar:...')` rows to leave `MENU_GAPS`, and the smallest:
    # `macros/InvertAllLuts.txt` names twelve built-ins where `MeasureStack` names
    # thirteen, `ShowAllLuts` sixteen and `Search` sixteen -- every one of those four
    # figures derived by `tests/test_macro_language.py`, which tokenizes the jar's own
    # bytes rather than reading this comment.
    "Invert LUTs": "invert",                  # IJ_Props.txt color04
    # [#615](https://github.com/aseeber/PyFiji/issues/615) -- `MacroInstaller.openFromIJJar`
    # and `Toolbar.addMacroTool`, which between them put seven tools in the strip's seven
    # custom slots and nine rows in `Plugins > Macros`. **It is the only label in the whole
    # measured inventory that ever named the toolbar's macro-tool slots**, so building it
    # retired a `MECHANISM_NAMES` entry on one row -- and it is the only row of this class
    # whose committed cell cannot grade it, because `SimpleCommands.java:211`'s empty
    # `catch` makes a failed install look exactly like a successful one.
    "Magic Montage Tools": "magic",           # IJ_Props.txt tools_05
    # [#596](https://github.com/aseeber/PyFiji/issues/596) -- the second, and the first
    # whose macro does real work: `macros/MeasureStack.txt` measures every slice of the
    # stack in front of it, so `command-effects.tsv:190` grades seventeen measurements and
    # their digest rather than a window.
    "Measure Stack...": "measure",            # IJ_Props.txt stacks13
    # [#604](https://github.com/aseeber/PyFiji/issues/604) -- the third, and the first
    # whose committed cell records **nothing at all**: `command-effects.tsv:392` is `-` on
    # both specimens, because `macros/Search.txt:33` is a modal `Dialog.show()` the
    # reference dismissed. So this row is graded by the dialog it lays out and by the arm a
    # cancel takes, not by an effect -- which is also why its `ms` is the largest in the
    # class and means a person rather than work. One row of the four is left.
    "Search...": "search",                    # IJ_Props.txt utilities04
    # [#607](https://github.com/aseeber/PyFiji/issues/607) -- the twenty-fourth row of this
    # class to run and the one that was never short of anything but a reading. `Editor` has
    # been here since #495; what this label waited on was `ta.addKeyListener(this)`
    # (`Editor.java:163`), one statement, and four documents describing its listener by the
    # wrong method name. The committed cell is `wins=Results>Results|Interactive Interpreter`
    # -- a registered window answering to a title -- and the row's whole behaviour afterwards
    # is `ui/editor.Editor.key_released`, which no cell of this reference can see.
    "Interactive Interpreter...": "interactive",   # IJ_Props.txt macros05
    # [#612](https://github.com/aseeber/PyFiji/issues/612) -- the fourth and last of the
    # macro rows, and **the only one whose product is a function of the install rather
    # than of this port**. `macros/ShowAllLuts.txt:5` is `getList("LUTs")`, which is
    # `IJ.getLuts` walking `Image > Lookup Tables`; the ADR 0001 install contributes 36
    # `.lut` files to that menu and ij1's own `IJ_Props.txt` contributes twelve rows. So
    # the montage is twelve panels four across on this port's bar and 48 on the measured
    # one -- `command-effects.tsv:174`'s `img.w=1032` comes back and its `img.h=600` is
    # `ceil(48/4)*50` where this bar gives 150. Read `tests/test_simple_commands.py` for
    # which of the cell's eighteen keys that makes assertable and which it does not.
    "Display LUTs": "display",                # IJ_Props.txt color08

    # [#623](https://github.com/aseeber/PyFiji/issues/623) -- `ij.plugin.Text`, and the only
    # row of this class whose committed cell is `-` on both specimens **and** has a second
    # reference that grades it. `command-effects.tsv:133` is empty because `show_fonts`
    # returns before the dialog exists; `docs/wayfinder/settle-and-sweep.tsv:17-19` drove the
    # same label three times behind a settle loop and recorded
    # `dlg=NonBlockingGenericDialog[Fonts]` on all three, `wins_after=Fonts`, and a third
    # drive that opened no second window. `Search...` two entries up is the other `-` row and
    # has no such re-take, which is why that one is graded by the dialog it lays out alone.
    "Fonts...": "fonts",                      # IJ_Props.txt options07

    # [#649](https://github.com/aseeber/PyFiji/issues/649) -- the twenty-sixth row of this
    # class to run, and the only one in the whole inventory installed by `Menus.addMenuBar`
    # at `:248` rather than read out of `IJ_Props.txt`. It is also the only row of this
    # class whose committed cell is made of **preference keys and nothing else**
    # (`command-effects.tsv:420`), which is why it was the last label on
    # `a preference write` and why paying it needed an ADR rather than a transcription: the
    # window had been built since #631 and both of the statements in front of it were one
    # call each.
    "Open as Panel": "opencp",                # Menus.java:248
}

MENU_COMMAND = SimpleCommands

#: Every key of `MENU_ROWS`, which is `executer.ROW_DECLARATIONS`' `BUILT_LABELS` paragraph: a module
#: registering more than one label must declare the subset a click actually runs, and
#: `command_survey.is_built` reads it per label.
#:
#: **Equal to `MENU_ROWS` here, and the declaration is still required.** The labels this
#: class does not run are not in `MENU_ROWS` at all — they are `MENU_GAPS`, registered
#: as `NeedsMechanism` by `executer.register_menu_rows` — so this tuple has nothing to
#: exclude. (*"The four labels"*, until
#: [#623](https://github.com/aseeber/PyFiji/issues/623) read it beside a `MENU_GAPS` of
#: three and a heading above it saying *"All twenty"* over twenty-one entries. Both were
#: running totals in prose and both had gone stale on a landing that moved the table and
#: not the sentence, which is this file's own `MENU_GAPS` lesson applied to the paragraph
#: next to it: `tests/test_simple_commands.py` derives all three counts and nothing here
#: should restate one.) Which is the shape #141 wanted: the split between running and refusing is drawn
#: at the *registration*, and `BUILT_LABELS` is the second opinion that says so.
#:
#: **Most of the `Show Folder` rows run and answer with an error, and that is running.** On
#: a launch whose `Prefs.getImageJDir` is the repo root, `LUTs` names a folder that is not
#: there, `Macros` and `Plugins` name nothing at all, and `Image` names nothing with no
#: image in front — so a click reaches ij1's own `IJ.error("Folder not found: …")`, or its
#: `IJ.noImage()`, which is what ij1 does in the same state. `Home`, `temp` and `ImageJ`
#: resolve on any machine and open a window. Under `-ijpath C:\Utility\Fiji.app` six of the
#: seven resolve. Which of them opens one is a property of the launch and of what is on
#: screen, exactly as ADR 0017 says the menu's own length is.
BUILT_LABELS = ("Rename...", "Set Label...", "Remove Slice Labels", "Reset...",
                "ImageJ", "LUTs", "Macros", "Plugins", "Home", "Image", "temp",
                "About This Submenu...",
                "Results... ", "Table... ", "Image to Results", "Results to Image",
                "Invert LUTs", "Measure Stack...", "Search...",
                "Interactive Interpreter...", "Magic Montage Tools", "Fonts...", "Display LUTs",
                "Open as Panel")

#: The rows that refuse, `label -> mechanism` — `executer.MECHANISM_GAPS`' entries for this
#: class, declared beside the arm each one stops on.
#:
#: **20 at once when #147 wrote this, and the table is now empty** —
#: [#649](https://github.com/aseeber/PyFiji/issues/649) took the last entry. The quantity is
#: left unstated for #623's reason, recorded below; *empty* is a shape and not a running
#: total, and it is the one claim about this table that cannot go stale by one. The pin is
#: `tests/test_simple_commands.py:239`.
#: Both of these counts **said seven while the table held six**, from #598 until
#: [#604](https://github.com/aseeber/PyFiji/issues/604) read them. The pin that *is*
#: checked — `tests/test_simple_commands.py`'s `(len(MENU_ROWS), len(MENU_GAPS))` — was
#: moved to `(18, 6)` on the same landing that left these two at seven, because that test
#: went red and these sentences could not. A running total in prose beside the table it
#: counts is the shape `CLAUDE.md`'s own `--check` sentence has spent its history being
#: wrong in, and the lesson here is narrower than *derive it*: a pin and a sentence about
#: the same number went out of step for six tickets **in the same repository that already
#: had the pin**, so what a prose count needs is not an oracle somewhere but a citation to
#: the oracle. These two now carry one.
#: `MECHANISM_GAPS` held a single entry (`writer.py`'s `Tiff...`), so #147 was the first ticket
#: to use the table at the scale ADR 0014 predicted for it — and the twenty carried **fourteen
#: distinct sentences**, which is the prediction's other half: *"the queue behind a mechanism
#: does not empty, it re-forms behind the next one"*.
#:
#: **#147 predicted the size of paying #158 and got it wrong in the safe direction**, which is
#: worth keeping because the reason is general. It said paying the launcher *"would leave
#: thirteen of these twenty exactly where they are"* — seven rows leaving. Four left. The other
#: three moved from one queue to another: they were behind the launcher **and** behind an
#: `IJ.getDirectory` arm, and a row waiting on two mechanisms counts once in a table keyed by
#: label. So a mechanism's rows-gated figure is an **upper** bound on what paying it frees, and
#: #150's ranking metric is the same figure. The correction is one line and the table is where
#: it is visible: three of what were then sixteen entries did not exist an hour ago.
#:
#: Read every count off the table, never off this sentence —
#: `tests/test_simple_commands.py` derives all three.
MENU_GAPS = {
    # `File ▸ Show Folder` is **not here any more.** It held three entries from #147 to
    # https://github.com/aseeber/PyFiji/issues/500 and they left together, because they
    # were one mechanism under three labels: #158 built the door underneath all seven rows
    # and #500 built the three `IJ.getDirectory` arms the other three were short of. The
    # submenu is the first in this class to go from split to whole.
    # The macro language, **three** rows in three submenus since
    # [#586](https://github.com/aseeber/PyFiji/issues/586) moved `Invert LUTs` to
    # `MENU_ROWS`. The group did not empty and it did not split: each is short of
    # built-ins and of nothing else, and each sentence now names which ones.
    # (The class is deliberately not spelled in this comment: `claim_audit` reads the
    # form and not the tense, so a line that named it beside a verb like *want* would be
    # a finding against a module that transcribes it.)
    # The macro language, **one** row in one submenu since
    # [#604](https://github.com/aseeber/PyFiji/issues/604) moved `Search...` to `MENU_ROWS`
    # and [#596](https://github.com/aseeber/PyFiji/issues/596) moved `Measure Stack...`
    # before it. Both bills re-read **shorter than the ticket that raised them read them**,
    # and by the same four names: `run`, `exit`, `saveSettings` and `restoreSettings` were
    # on `MeasureStack`'s list and were on both of theirs, so the third slice paid part of
    # a fourth and a fifth without touching either row.
    #
    # **AND THE TWO BILLS SHARED NOTHING**, which is why `Display LUTs` was still at twelve
    # after a ticket paid twelve: `Search.txt`'s were the file built-ins and
    # `ShowAllLuts.txt`'s were the drawing, and the two lists had no name in common.
    # #596 paid three of this one's and two of the other's from a third macro; #604 paid
    # twelve of one and none of the other. So the overlap between two macros' bills is a
    # property of the macros and not of the slices, and a reader predicting the next
    # payment from the last one has no rule to use.
    #
    # ~~`"Display LUTs": NOT_TRANSCRIBED["display"]`~~ — **moved to `MENU_ROWS` by
    # [#612](https://github.com/aseeber/PyFiji/issues/612)**, which paid the twelve and
    # then found the row stopped on something no count of built-ins could have shown:
    # `macros/ShowAllLuts.txt:16`'s `run("Select All")`, a **menu command** the macro's
    # loop drives. `ij1/selection.py` is forty lines around three statements and the row
    # runs. **This table is empty of macro rows now** — four when #578 wrote the group,
    # none now — and the group's four tickets paid four different things: #586 a bill of
    # built-ins, #596 another, #604 another, and #612 a bill *and* a class in a different
    # submenu. The last one is the shape worth remembering: a macro's bill being empty is
    # not the same as its row running, and nothing in this file could say so until a bill
    # emptied while the row stayed.
    # **A live ResultsTable and its window held four rows here and holds none**, emptied by
    # [#516](https://github.com/aseeber/PyFiji/issues/516) — `Results... `, `Table... `,
    # `Image to Results` and `Results to Image`. It is the **third** line of this table to
    # empty rather than shrink (`File ▸ Show Folder` and `About This Submenu...` are the
    # other two) and the largest of the three, and the way it emptied is worth the sentence:
    # it was never one mechanism. It was four statics of two classes under one English
    # phrase, which is what a group keyed by *what a user is waiting for* looks like when
    # the wait turns out to have four causes.
    # One non-image top-level window each — **one now, and it was three.**
    # `Interactive Interpreter...` left for `MENU_ROWS` at
    # [#607](https://github.com/aseeber/PyFiji/issues/607), and it is the first label of this
    # group to leave by its *window being built* rather than by its sentence turning out to
    # name the wrong thing. `Fonts...` left at
    # [#623](https://github.com/aseeber/PyFiji/issues/623) and is the **second** of the three
    # ways: its sentence named a window and the thing it needed was a dialog, so the phrase
    # that covered three rows was never true of it at all. ~~*"The two that remain want two
    # different windows — `ij.plugin.Text`'s and `ControlPanel`'s `TreePanel` — which is why
    # one English phrase covered three rows and covers two, and why emptying it needs two
    # more tickets rather than one."*~~ One ticket, and the group is one row from empty.
    # One each. `About This Submenu...` was the third entry of this group until
    # [#509](https://github.com/aseeber/PyFiji/issues/509) moved it to `MENU_ROWS`; it is the
    # second line of this table to empty rather than shrink, after `File ▸ Show Folder` above.
    # ~~`"Open as Panel": NOT_TRANSCRIBED["opencp"]`~~ — **moved to `MENU_ROWS` by
    # [#649](https://github.com/aseeber/PyFiji/issues/649)**, which is the **fifth** line of
    # this table to empty rather than shrink and the first to empty on a *ruling* rather
    # than on code: `a preference write` was never an absence, it was ADR 0011 saying no.
    # The group it leaves — *one non-image top-level window each* — was already down to this
    # one row, and the window in question had been built since #631. So the last member of a
    # group named for a missing window left without a window being built, which is the
    # fourth distinct way a line of this table has emptied and the one that says most about
    # the grouping: an English phrase that covers three rows can outlive the thing it
    # describes for every one of them.
    # **`Magic Montage Tools` was the last line of this table and left at
    # [#615](https://github.com/aseeber/PyFiji/issues/615)**, taking
    # `the toolbar's macro-tool slots` out of `command_survey.MECHANISM_NAMES` with it —
    # the fourth line of this table to empty rather than shrink, and the first to empty on
    # a mechanism only one label in the whole inventory ever named. The three before it
    # emptied because a sentence was wrong about what it named; this one emptied because
    # the thing it named was built, which is the cheapest of the four ways and the one
    # that has happened least.
}
