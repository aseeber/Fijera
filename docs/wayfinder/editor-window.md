# `ij.plugin.frame.Editor` — the largest group falls by nine, and two sentences were wrong

[#495](https://github.com/aseeber/PyFiji/issues/495). `a non-image top-level window` is
`command_survey`'s largest mechanism entry and has been since the queue was invented;
[#406](https://github.com/aseeber/PyFiji/issues/406) built the first of the **seven window
classes** that one name covers and derived the other six,
[#483](https://github.com/aseeber/PyFiji/issues/483) built the second. This ticket builds the
third and biggest — ten of the entry's thirty-one labels named it — and turns **seven** rows
green, re-files two more and leaves one:

    Plugins ▸ New  ▸ JavaScript          ij.plugin.NewPlugin("javascript")    runs
    Plugins ▸ New  ▸ Plugin              ij.plugin.NewPlugin("plugin")        runs
    Plugins ▸ New  ▸ Plugin Filter       ij.plugin.NewPlugin("filter")        runs
    Plugins ▸ New  ▸ Plugin Frame        ij.plugin.NewPlugin("frame")         runs
    Plugins ▸ New  ▸ Plugin Tool         ij.plugin.NewPlugin("plugin-tool")   runs
    Plugins ▸ New  ▸ Text Window...      ij.plugin.NewPlugin("text+dialog")   runs
    Plugins ▸ Macros ▸ Edit...           ij.plugin.Compiler("edit")           runs

**No Fiji was launched, no `jjs` was run and no reference was taken**: every figure below
comes off `docs/wayfinder/command-effects.tsv`, `docs/wayfinder/empty-cells.tsv` and the
pinned 1.54p tree under `build/ij1src/`, including the four `/macros/*.src` resources this
ticket ships.

The modules are `src/pyfiji/ij1/editor.py` and `src/pyfiji/ui/editor.py`, with one method
added to `ui/main_window.py`, a door added to `tests/conftest.py` and three callers re-pointed
(`ij1/new_plugin.py`, `ij1/compiler.py`, `ij1/commands.py`); the evidence is
`tests/test_editor.py`.

| | before | after |
| --- | --- | --- |
| mechanism queue, labels | 133 | **126**; `a non-image top-level window` 31 → **23** |
| `ij.plugin.frame.Editor`'s group of the entry | 10 labels | **1** |
| `ij.macro.Interpreter` | 6 | **7** — `Interactive Interpreter...`, re-filed |
| rows that run | 248 | **255** |
| backlog rows | 174 | **167** |
| new mechanism names | — | **0**; none retired either |
| purpose-built references taken | — | **0** |
| committed cells asserted | — | **14** — seven rows x two specimens, agreeing first run |
| ij1 resources shipped | 4 | **8** |
| `port_barrier` modules / refusing defs / whole-body | 253 / 297 / 98 | **255 / 295 / 98** |
| `port_barrier` `barrier` verdicts, refuses / built / unresolved | 688 / 713 / 4 | **687 / 714 / 4** |
| `docs/wayfinder/mechanism-reach.tsv` | — | **byte-identical; nothing to re-derive** |
| `silent_arms` `ROW_EXPOSURE` | 133 | **134** |
| `claim_audit` `TRIAGE_CEILING` | 62 | **62, unmoved** |

No launch, no lock.

## 1. The entry falls by eight and the class's group by nine, and the difference is two sentences that were wrong

#406 predicted the shape of every landing under this entry:

> the entry will fall in groups of 8, 6, 3, 2, 2, 2 and 1 as each window class lands, and a
> fall of a different size means a sentence was pointing at the wrong class

`ij.plugin.frame.Editor`'s group was the **8** of that list. By the time it landed it was
**10** — [#356](https://github.com/aseeber/PyFiji/issues/356) added `Plugins ▸ Macros ▸ Edit...`
and [#333](https://github.com/aseeber/PyFiji/issues/333) added `File ▸ Save As ▸ Text...` —
and the fall is nine. So the prediction's own test fires, and this is the first time it has
fired on a group in double figures.

**Three numbers move by three different amounts**, which no landing under this entry has done
before:

    the class's group   10 → 1    nine leave
    the entry           31 → 23   eight leave
    the queue          133 → 126  seven leave

**One of the ten stays, and #483's corrected rule explains it without amendment.** That rule
is *a group's size is an upper bound on the fall, and the fall is the number of its sentences
that name the class and nothing else*. `File ▸ Save As ▸ Text...` is `ij.plugin.TextWriter`,
whose `saveText:19-24` is one three-armed question over `ij.text.TextWindow` and this class.
#483 built the first, #495 the second, and the row still refuses — because what each arm then
calls is `TextPanel.saveAs` and `Editor.saveAs`, and neither writer is here. **The label that
made this entry's groups stop being a partition is the one label two consecutive window
landings could not move**, which is the sharpest test the rule has had.

**Two of the nine departures are not rows that ran, and they are the finding.** Neither #483
nor #406 described either:

* `Startup Macros...` left the class's group by being **re-filed inside the entry**: its
  sentence named `ij.plugin.frame.Editor` and its own committed cell says the window it opens
  is not ij1's at all (§3). `MECHANISM_NAMES`' pattern for this entry is an alternation
  covering Fiji's Script Editor too, so it leaves the group and stays in the queue.
* `Interactive Interpreter...` left the **entry**: `SimpleCommands.openInteractiveModeEditor`
  is three statements and all three now run, so its old sentence — which named this class —
  became ADR 0018's lie, and what actually stops the row is `create:346-347` routing
  `INTERACTIVE_NAME` into `ij.macro.Interpreter`. That was found by
  `tests/test_simple_commands.py`'s *"no sentence this module raises names something PyFiji
  transcribes"*, which is the ratchet for exactly this and had never fired on a window before.

So **two** sentences were pointing at the wrong thing, which is the diagnosis #406's prediction
prescribes for a mismatched fall — and #483, one ticket earlier, concluded from five labels
that no sentence was wrong. Two consecutive landings, two opposite answers. The difference is
that this one had a cell and a ratchet to check the sentences against.

## 2. `getTitle()` is not `PlugInFrame.title`, and all six of `NewPlugin`'s cells depend on it

`ui/plug_in_frame.PlugInFrame.get_title` returns ij1's `:15` field and its docstring has said
since #406:

> a subclass that renames its window with `setTitle` moves Qt's and leaves ij1's, which is a
> divergence worth being able to see rather than one to smooth over. **No subclass here
> renames.**

`Editor.setWindowTitle:279-282` renames on every `create`. In AWT, `getTitle()` is
`java.awt.Frame`'s and follows `setTitle`; `PlugInFrame.title` is a plain field nothing
rewrites, so after `create("Script.js", …)` ij1's two disagree — `getTitle()` says `Script.js`
and `this.title` still says `Editor`, the string `:134`'s `super("Editor")` passed up.

`wins=` is `WindowManager.getNonImageTitles()`, which asks each registered window for
`getTitle()`. So `ui/editor.Editor` overrides `get_title` to read Qt's window title and leaves
the field alone. Inheriting it would have produced `Results|Editor` six times where the
reference recorded six different file names, and the rows would have looked landed.

This is what a prediction written into a docstring is for. The divergence had been stated for
89 tickets and the first subclass to trip it found the sentence waiting.

## 3. `Startup Macros...` names a window `WindowManager` never held, and its own cell said so

`Commands.java:46-47` dispatches `startup` to `openStartupMacros()`, which probes three names
(`:154-163`) and calls `IJ.open(path)` (`:167`). In bare ij1 that lands on
`Opener.java:139-141` — `new Editor(path); ed.open(...)` — and `Editor.java:135` would put a
term in `wins=`.

`docs/wayfinder/command-effects.tsv:378` records `OK` in 115 ms and 116 ms with `after = -` on
both specimens. **No window entered the registry.** `docs/wayfinder/empty-cells.tsv:64`
discharges it with the measurement
[#172](https://github.com/aseeber/PyFiji/issues/172) took:
`...DefaultLegacyEditor$1[New_.ijm]>...[StartupMacros.fiji.ijm]` — a *title change* on a
window that was already open, because ij1-patcher inserts

    if (isText($1) && IJ._hooks.openInEditor($1)) return;

above `Opener`'s `new Editor`.

So building ij1's `Editor` would have made this row **worse**: PyFiji would gain a `wins=` term
the reference does not have. The label is re-filed onto Fiji's Script Editor, where
`new_plugin.py`'s `text`, `macro` and `macro-tool` already sit — a fourth label under the same
hook at a **different call site**, `IJ.open` rather than `NewPlugin.createMacro`, which is why
it was filed apart from them in the first place and why nobody had noticed.

**And `Interactive Interpreter...` is the same failure caught by a different instrument.** Its
sentence named this class too and was equally false the moment the class arrived, but no cell
could have said so — the row's whole observable is a window that *does* open. What said so is
`tests/test_simple_commands.py`'s ratchet over `claim_audit.names_pyfiji_transcribes`, which
asks whether a refusal names something the port has. Two wrong sentences, two instruments, and
neither instrument could have found the other's.

**The general shape**: a refusal sentence names what a row is waiting for, and the row's
committed cell says what the row actually did. Those are two independent claims and the second
can falsify the first. Nothing in this repo cross-checks them, and a label whose cell moved
*nothing* is where the two are cheapest to compare — `docs/wayfinder/empty-cells.tsv` is
already a list of exactly those rows. Whoever builds the fourth window class should read that
file against their own group before they build.

## 4. The template decision changed because the window arrived, and it had been priced as free

`ij1/new_plugin._template` returned `None` for every name, over a paragraph that priced
shipping the four `/macros/*.src` resources against ADR 0018's #151 addendum and closed:

> Not taken here because it moves no row's outcome; the row would still refuse.

That was true and it stopped being true in this commit. `NewPlugin.java:99` is
`if (text!=null) ed.create(name, text)`, so a null template skips `create` and **no window
opens at all** — the four `Plugin*` rows would have run, registered nothing and reported `OK`,
which is the exact shape of a false green. With the window built, the resource is the whole of
the difference between four rows reproducing their cells and four rows doing nothing
observable.

The four files are shipped beside `IJ_Props.txt`, `dicom_dictionary.txt`, `font_advances.txt`
and `glyph_ink.txt`, byte for byte, and `tests/test_editor.py` §1 compares them against
`build/ij1src/` when that tree is present. `Circle_Tool.txt` is **not** shipped: `Macro Tool`
is one of the three rows the patcher diverts, so its resource sits below a window this port
does not owe.

**A decision priced as costless is a decision that has to be re-priced when the thing it was
conditional on lands.** The paragraph naming the condition is what made that cheap here; a
ruling that had merely said *no* would have been re-argued from scratch.

## 5. `createMacro`'s statement order stopped being unobservable

`ij1/new_plugin.create_macro` computed first and refused last, over a paragraph saying the
inversion *"changes nothing observable, because the only thing between the two in ij1 is a
resource read and three string tests, none of which touches the editor."* True without a
window. With one, `:88` is above the resource read and `:99`'s null test only skips
`ed.create` — so a name whose resource is missing leaves a **registered window titled
`Editor`** behind. That is a `wins=` term, and it is the term the inversion would have hidden.

The order is ij1's again and `tests/test_editor.py` §4 drives a `TEMPLATE` name that is not
shipped, to assert the window the null arm leaves.

## 6. The patcher's predicate is about `.ijm`, and `Untitled` has no extension

Nine rows of `ij.plugin.NewPlugin`, split by the **install** rather than by the port:
ij1-patcher replaces `createMacro`'s body and returns above `:88` for a name ending `.txt` or
`.ijm` (`.txt` is rewritten on the way in). So the test this port makes is on the *incoming*
name, above `:91-92`'s `.src` → `.java` rewrite, because that is where the patcher makes it.

    Untitled.txt / Untitled.ijm   Text Window      diverted
    Macro.ijm                     Macro            diverted
    Circle_Tool.txt               Macro Tool       diverted
    Script.js                     JavaScript       ij1's Editor
    My_Plugin.src   → .java       Plugin           ij1's Editor
    Filter_Plugin.src → .java     Plugin Filter    ij1's Editor
    Plugin_Frame.src  → .java     Plugin Frame     ij1's Editor
    Prototype_Tool.src → .java    Plugin Tool      ij1's Editor
    Untitled                      Text Window...   ij1's Editor

`Text Window...` is on the ij1 side of a predicate about `.ijm` because the `New Text Window`
dialog's Name field has no extension at all. The same absence of a dot is what earns it a
Macros menu **and** a Debug menu from `create:288-289` and `:311` — the only one of the six
that gets both — because `:289`'s last disjunct is `name.indexOf(".")==-1` and ij1 reads *no
dot* as *a macro*.

## 7. What the committed cells can and cannot see

All six `NewPlugin` cells are one `wins=` term and nothing else:

    JavaScript       wins=Results|Script.js            57 / 54 ms
    Plugin           wins=Results|My_Plugin.java       64 / 56 ms
    Plugin Filter    wins=Results|Filter_Plugin.java   60 / 56 ms
    Plugin Frame     wins=Results|Plugin_Frame.java    59 / 49 ms
    Plugin Tool      wins=Results|Prototype_Tool.java  57 / 54 ms
    Text Window...   wins=Results|Untitled             45 / 40 ms

A window with the right name and an empty buffer satisfies every one of them, which is exactly
the shape the no-placeholder rule exists to catch. So `tests/test_editor.py` §4 asserts the
**text** of the four template rows against `ij1/editor.template`, and §1 asserts that against
the pinned tree — a two-step chain, because the cell cannot carry the middle.

`Edit...`'s cell is different in kind and worth stating plainly: it is `THREW`
`java.lang.RuntimeException: Macro canceled` on both specimens, 1,639 ms and 2,120 ms, because
`OpenDialog`'s three-argument constructor at `Compiler.java:219` is title-keyed with no
`path=` fallback and the sweep's dismisser cancelled a real dialog. **So this label leaves the
mechanism queue on the strength of an arm its own reference never entered.** The arm is driven
separately, through a substituted `open_dialog.show_listener`, which is that module's own
instruction for a test that wants no window.

## 8. Seven named absences, and not one of them is a row

`ij1/editor.NOT_TRANSCRIBED` holds `ij.macro.Interpreter`, `ij.plugin.JavaScriptEvaluator`,
`ij.plugin.MacroInstaller`, `ij.plugin.frame.Functions`, `java.awt.PrintJob`, the clipboard's
text half and `ij.io.SaveDialog`'s editor arm. A 1,817-line class, and every one of its
absences is below a **menu item** rather than below a row.

That is why `tools/silent_arms.py`'s `ROW_EXPOSURE` moves by one against a seven-row landing.
Six of the seven rows land on `ij1/new_plugin.py`, which was already inside that bound because
its other three rows still refuse; the seventh lands on `ij1/compiler.py`, which is the same
shape. What moves the number is the new module itself. **A bound that counts rows per exposed
module is insensitive to a landing that frees rows inside modules it was already counting** —
the opposite of the uninformative case that ledger already names, and worth having written
down before the next reader of that ledger takes a `+1` as evidence the landing was small.

The menu bar is a census (`ij1/editor.MENU_CENSUS`, 45 items over six menus) rather than
widgets, which is `ui/text_window._add_menu_bar`'s ruling quoted. `MACROS_MENU_ITEMS = 15` is
a count ij1 asks a reader to keep by hand — its own comment at `:305` says *"MACROS_MENU_ITEMS
must be updated if items are added to this menu"* — and here the constant and the census are
one assertion apart, with the difference of two being the separators `java.awt.Menu` counts
and a census of clickable things does not.

## 9. What this leaves behind

* **`File ▸ Save As ▸ Text...` is the obvious next one and it is small.** Both classes its
  three-armed question asks about now exist; what it needs is `TextPanel.saveAs` and
  `Editor.saveAs`, which are the same file-writing mechanism from two directions. #493 left
  `MeasurementsWriter.save`'s two window arms diverging on the same missing `TextPanel.saveAs`
  — so one writer closes a stated divergence and a queue label together. It is also the **only**
  label left under this class, and the only one of the entry's members that two consecutive
  window landings have failed to move.
* **A refusal sentence has two independent ways of being wrong and this ticket tripped both.**
  `Startup Macros...` was caught by its own committed cell (`after = -`, §3);
  `Interactive Interpreter...` was caught by `tests/test_simple_commands.py`'s ratchet over
  `claim_audit.names_pyfiji_transcribes`, which asks whether a sentence names something the
  port already has. **Neither instrument could have found the other's case** — the interpreter
  row's window really does open, so no cell would have disagreed, and the startup row's
  sentence named a class PyFiji did not have, so no transcription ratchet would have. A ticket
  that builds a class should run both checks over its own group, and only one of the two is
  automated tree-wide today.
* **`create_table` refused for a whole ticket after its mechanism landed.** #483 built
  `ij.text.TextWindow`; `NewPlugin.createTable` is one line over it and went on raising until
  this ticket read the file for an unrelated reason, because no row presses it.
  `tools/port_barrier.py`'s census counts such a refusal and cannot tell it from a live one.
  **A landing should grep the tree for its own class name before it closes**, and this is the
  second time that would have paid (the first is #493's `ResultsTable.setDefaultHeadings`).
* **`ij.macro.Interpreter` is now the mechanism behind the Macros and Debug menus, thirteen
  items and seven.** Nothing in the queue moves on it from here — this class adds no label to
  that entry — but a reader pricing it should know the editor's menu bar is where most of its
  surface is.
* **The `Window` menu item rename is a gap in `ij1/menus.py`, not in this class.**
  `setWindowTitle:280` is `Menus.updateWindowMenuItem(getTitle(), title)` and PyFiji builds
  that menu from `WindowManager` at open time, so there is no live item to rename. Named at
  the call site.
* **The preferences are six defaults, and the read is the divergence.** `editor.font.size`,
  `editor.font.mono`, `editor.case-sensitive`, `editor.dir`, `editor.spaces` and
  `editor.tab-inc` are static initialisers with no entry in `prefs.REGISTRY` and no line in
  `docs/wayfinder/ij-prefs-fixture.txt`, so every reference this repo holds was taken against
  their defaults. A user whose file says `editor.font.size=0` gets a 9-point editor from ij1
  and a 16-point one from here.
* **`QWidget.screen()` is an access violation on an unshown top-level widget** in this
  PySide6, not a null — the interpreter dies with no traceback. `ui/editor.position_window`
  uses `QGuiApplication.primaryScreen()`, which is also the closer reading of
  `IJ.getScreenSize()`. This is the third distinct way a Qt call has killed a suite run in
  this repo's notes and the first that is not about the `app` fixture.
* **The tenth seam is installed and `Marshal.plug_in_frame` now carries four users over three
  classes.** The slot's name has been wider than its one class since #330; with this class it
  is right about two of the four.

## 10. The keystroke door, and the method name four documents got wrong — #607

`Plugins ▸ Macros ▸ Interactive Interpreter...` is the one row of this install that
`ij.plugin.frame.Editor` answers on its own, and it ran 112 tickets after the class was
built. What stood between them was one statement and four sentences describing it by the
wrong name.

**The door is `keyReleased`.** `Editor.java:1135-1136` is

    if (interactiveMode && e.getKeyChar()=='\n')
        runMacro(e);

and it sits inside `keyReleased:1126-1137`. `keyPressed` is `:1086-1088`:

    public void keyPressed(KeyEvent e) {
        //IJ.setKeyDown(e.getKeyCode());
    }

— an empty body. Every account in this port named `keyPressed:1135`: #578 wrote it,
#586 carried it forward, and `ij1/simple_commands.py`, `ij1/editor.py` (twice) and
`ui/editor.py` each held a copy.

**It is not a citation slip.** AWT runs `keyReleased` *after* the `TextArea` has handled the
key, so when `runMacro` reads `ta.getCaretPosition()-2` the newline the Enter inserted is
already in the document and the caret is already past it. That `-2` steps back over the
newline onto the last character of the line just typed. On `keyPressed` the newline would
not be there, `pos2` would point one character earlier, and every line evaluated would have
lost its last character — `log(2` for `log(2)`. A port that had wired the name the prose
gave would have produced a window that looked right and answered wrong.

**The label had also been declared unreachable twice, from a menu nobody has.**
`ij1/editor.INTERACTIVE_NAME` said *"Fiji's `Plugins ▸ Scripting ▸ Interactive
Interpreter...` does not reach it"* and `ui/editor.Editor.create` said the arm was
*"likewise unreachable from a row"*. `command-inventory.tsv` has exactly one row named
`Interactive Interpreter...` — `:723`, `Plugins ▸ Macros`, `ij.plugin.SimpleCommands("interactive")` —
and `Plugins ▸ Scripting`'s console is `Script Interpreter` (`:1127`), a SciJava command.
The claim was about a label that does not exist, and three files carried it in three
wordings, so no sweep over spellings would have found it. The only instrument for it is
opening the inventory, which `tests/test_editor.py` now does.

### What `Interpreter.eval` cost, and what graded it

`eval(String)` (`:114-132`) and `reuseSymbolTable` (`:134-142`) were `interpreter.py`'s
first `NOT TRANSCRIBED` entry. #578 had already written **five** arms that only
`evaluating` reaches — `log:366-367`, `doAssignment:840`, `doStatement:343-345`,
`toString:1566`, `error:1372` — so the flag had readers and no writer for 29 tickets.

**Two of the five were wrong and had never run.** `:345` and `:840` are `log(""+value)`,
Java's `Double.toString`; both were transcribed with Python's `str()`, which agrees on
`3.5` and disagrees on every NaN, infinity and exponent (`str(1e16)` is `1e+16` where Java
writes `1.0E16`). Nothing could execute either arm before `eval` existed.

The oracle is `docs/wayfinder/macro-reference.tsv`'s `expr` group, whose `d` field is each
value rendered by `Double.toString` — the same rendering `doAssignment:840` produces under
`evaluating`. So `eval(src)` must equal `d` for every single-statement `v=<expr>` case, and
it does, 98 of 98. The exclusions are properties of the *question*: a case with a binding
needs variables set between two `run` calls, and a case with a `;` is more than one
statement, where `eval` returns what the **last** one printed rather than the value of `v`.

### What is reachable from this window and still refuses

`run_macro` has nine arms. `:1151-1155` builds the `JavaScriptEvaluator` **before** any arm
is tested, so a `js` typed into this window makes every later Enter — including a blank
one, including `help`, including the `macro` command that would switch back — reach
`ij1/editor.NOT_TRANSCRIBED["javascript"]`. Four arms are therefore below one absence
rather than four, and `JS_EXAMPLES` is shipped with a test diffing it against
`Editor.java:45-58` because it is a literal nothing can reach and something can grade.

### The other three windows of #607, each still refusing and each on a different one

* **`Monitor Memory...`** — `ij.plugin.frame.MemoryMonitor`, whose constructor *is* its
  `run` and whose last statement is a `while (!done)` loop the click never returns from
  (`:63-69`). Its committed cell is `prefs=(+.memory.loc=1152,318)`, which is what `close`
  saves; this port writes no preferences at all, and
  `ui/plug_in_frame`'s note records `Prefs.saveLocation` as a named absence at seven sites.
  So the row needs a second ruling — ADR 0007 §7 on preference writes — before its cell is
  gradeable, not just a window.
* **`Control Panel...`** — `ij.plugin.ControlPanel`'s `TreePanel`, a `javax.swing.JFrame`
  with a `JTree`. Its cell is `-` on both specimens because `WindowManager` never hears of
  it: the class's only `WindowManager` call is `setWindow(getFrame())` at `:953`, which
  fills no list. Three of `load()`'s six statements already run.
* **`Open as Panel`** — the same `TreePanel` through `IJ.run` (`SimpleCommands.java:191`),
  and its cell is the panel geometry keyed by tree path, which is the preference writing
  `Monitor Memory...` also needs. Two labels, one window, one unbuilt mechanism and one
  unruled question.
