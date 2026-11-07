# `ij.plugin.CommandLister`, read row by row

[#338](https://github.com/aseeber/PyFiji/issues/338). The reading behind
`src/pyfiji/ij1/command_lister.py`, `tools/command_lister_reference.js` and every cell of
`docs/wayfinder/command-lister-reference.tsv` — read the cell count off
`command-lister-env.tsv`'s `rows`, which the oracle writes. Every line number is
`build/ij1src/ImageJ-1.54p/ij/plugin/CommandLister.java` unless it says otherwise.

The class backs **one** row — `Plugins ▸ Shortcuts ▸ List Shortcuts`, `IJ_Props.txt`'s
`shortcuts04` — and it is the row [#306](https://github.com/aseeber/PyFiji/issues/306) left
behind when it took the other six of that submenu. `docs/wayfinder/shortcuts-rows.md` is the
submenu's note and §3 of it is where this class was first read, from the other side: its §1
finding is that `Hotkeys.java:156` builds a `CommandLister` and throws the answer away.

## 1. The row is a window, and every line of the window is computable

`command-effects.tsv:384` recorded `wins=Results|Keyboard Shortcuts` on both specimens, 48 ms
and 41 ms, and **no other field at all** — not a pixel, not a preference, not a results row.
So what a user does not get is one window, and what the window would have held is the thing
nothing in this repository had ever stated.

It is now stated, and measured rather than derived. `tools/command_lister_reference.js` runs
under `jjs` with `ij-1.54p.jar` on the classpath and no Fiji anywhere, and its `window` group
is the window's lines as **ij1's own bytecode produced them**. The row still refuses — the
mechanism is `ij.text.TextWindow`, a name the queue already carried for `image_info` and
`thread_lister` — but the refusal now stands in front of a transcription that is graded line
for line, which is the difference between *"PyFiji has no window"* and *"PyFiji has no window
and would not know what to put in it"*.

The split is `showList`'s, at the statement:

    :79   Arrays.sort(list, String.CASE_INSENSITIVE_ORDER)   transcribed
    :83   TextWindow tw = new TextWindow(...)                the mechanism

`hotkeys.list_commands` made the same cut one class over and for the same reason: giving the
content its own name is what lets a test read what a row would show without the widget that
would show it.

## 2. The oracle never calls either public method, and that is the finding it cost most to get

`CommandLister.getShortcuts` (`:43-52`) opens with `Menus.getShortcuts()`. Two lines of
`ij/Menus.java` decide everything about how this class can be measured:

* **`:80`** is `private static int defaultFontSize = IJ.isWindows()?15:0;` — a field
  initialiser, so *asking `Menus` anything at all initialises the class*.
* **`:1350-1352`** is `public static Hashtable getShortcuts() { return shortcuts; }`, and the
  field at `:66` has **no initialiser**. `addMenuBar` fills it. There is no lazy build.

So on a JVM where nothing has built a menu bar, the first statement of the method behind this
row returns `null` and `addShortcutsToVector`'s `shortcuts.keys()` throws
`NullPointerException`. `getMacroShortcuts` (`:1356-1359`) is the lazy one of the pair and
would have handed back an empty table. One accessor of two builds on demand, and the one that
does not is the one this class reaches first.

The reference therefore reaches `addShortcutsToVector` — package-private, `:54` — by
`Method.setAccessible(true)` and hands it `Hashtable`s of its own. `:54-76` is executed for
real: the `+200` decode, `KeyEvent.getKeyText`, the case fold, the leading space. And the env
table records `menus.loaded` out of `ClassLoader.findLoadedClass`, because that is the only
way to ask *"did this run touch `ij.Menus`"* which is not itself a touch. It says `false`, so
the answers in that table are ij1's and not this install's.

**PyFiji cannot reproduce the null**, and the divergence predates this ticket:
`menus.shortcuts()` builds the bar on first ask where ij1's accessor does not. `get_shortcuts`
is therefore total here where ij1's can throw, and the throw is named in the module rather
than reproduced — the state it needs is a live `Menus` class with no bar, and PyFiji has no
such state to be in.

## 3. Four things only reading `addShortcutsToVector` says

1. **The `(macro)` suffix is a test on the COMMAND, and the table it came from is already
   gone.** `:37` is `shortcuts[i].contains("\t^")` over the joined `shortcut\tcommand` entry,
   so what it matches is the command's first character. The provenance was discarded two
   methods earlier: `getShortcuts` pours `Menus.shortcuts` and `Menus.getMacroShortcuts` into
   **one** `Vector` (`:46`, `:48`) and nothing marks which came from which. It works because
   every macro entry's value is `^` plus the macro's name — `MacroInstaller.java:369-370` is
   why the two tables are separate at all — so ij1 recovers by convention what it discarded
   by construction, and a *menu* command beginning with `^` would be labelled a macro.

   It is the cheapest thing in the class to get wrong and the hardest to notice: a mark
   written as `"^"` instead of `"\t^"` moves **two** reference cells, against 21 for a
   missing leading space, 29 for a missing case fold and 59 for a missing decode. Those four
   figures are `tests/test_command_lister.MUTANTS_WORTH`, which deletes each decision and
   counts — not a reading, and not the probe's numbers either: the probe that suggested
   writing this paragraph said 19 and 54, and both were wrong by the time the shipped
   derivation ran. It is why the reference has a `macrotag` group of its own —
   caret-elsewhere, caret-as-shortcut and caret-only cases — rather than leaving the claim
   to the one window line it changes.

2. **The leading space at `:72-73` is a sort key.** `if (shortcut.length()>1) shortcut = " " +
   shortcut;` fires for every multi-character key name — `Close Bracket`, `F1`-`F12`, the
   sixteen `NumPad` ones — and `showList` then sorts the whole line case-insensitively, so a
   space puts those entries above every digit and letter. On the team's install exactly one
   entry has it, and it is the window's first line: ` Close Bracket` and `Show All`,
   `Menus.java:234`'s hand-written `KeyEvent.VK_CLOSE_BRACKET` and the only punctuation
   accelerator in the tree.

3. **The `+200` unpacking is one-way and the fold under it is the other way.** `:59-62` takes
   265-290 down to a letter and sets `upperCase`, so a shifted shortcut keeps its capital;
   `:64-71` lowercases anything else that came back a single `A`-`Z`. So `a` and `A` are two
   distinct lines of this window, which is the visible form of `Menus.shortcutInUse` treating
   them as two shortcuts — `Menus.convertShortcutToCode:1587` adds the 200 and
   `shortcutInUse:1638` asks through it. Twenty-six pairs are asserted, not one.

4. **A function key's command is not the command.** `Menus.installPlugin` appends
   `" [F"+n+"]"` to the label before it puts the entry in `shortcuts`
   (`Menus.java:1507-1508`), because a function key takes no `MenuShortcut` — so such a row's
   line reads ` F1\tFoo [F1]`, the only shape in this table whose command column is not a
   command-table key. Nothing on the team's install has one.

## 4. `getKeyText` is the one line Python cannot compute, and its table is exhaustive by sweep

`:63` is `KeyEvent.getKeyText(keyCode)`, which reads
`Toolkit.getProperty("AWT.numpad", "NumPad")` and its siblings out of the
`sun.awt.resources.awt` bundle. A localised JVM would legitimately contradict every
multi-character answer, which is the caution `fiji_menubar.ACCEL_KEY_TEXT` already carries
over an overlapping set — and the two tables are now **joined**:
`test_the_two_independently_measured_key_text_tables_agree` checks every entry of that one
against `command_lister.KEY_TEXT`. Two techniques, two keyings — #21 read
`MenuShortcut.toString()` in Fiji's own JVM and keyed by ij1's bracket token; this one called
`getKeyText` under `jjs` and keyed by key code — and nothing had put them side by side.

The claim that the table covers everything that can reach it is a sweep and not a reading:
every string `Menus.convertShortcutToCode` accepts is tried — the single characters of the
whole byte range, `F1`-`F24`, the `N<x>` keypad forms — and every non-zero code it returns
must have a measured name. `ij/Menus.java` holds **six** `shortcuts.put` sites — `:222` behind `IJ.isMacOSX()` and so
unreachable here, `:434` and `:437` in `addItem`, `:540` in `addPluginItem`'s function-key
arm, and `:1508`/`:1511` in `installPlugin` — and between them they can put only that
grammar's output plus `VK_CLOSE_BRACKET`. `:540` is the one worth reading twice: it is the
only way an F-key reaches this table at all, and `keyCode` is zeroed two lines later so the
row gets no `MenuShortcut` and keeps its `[F1]` in the label. A code outside
it is refused with `ValueError` rather than named, because ij1's own answer there is
`Unknown keyCode: 0x…` and agreeing with it would mean claiming a name nobody measured — the
reference records that form for the four codes either side of the shift window so the
difference is readable.

## 5. The `else` arm is dead from every row in the bar

`run` (`:13-18`) is one `equals` test and an `else`, and the `else` reaches
`CommandLister.listCommands` (`:20-32`) — `index\tcommand\tplugin` lines in a `TextWindow`
titled *Commands*. **No menu row reaches it.** `docs/wayfinder/command-inventory.tsv:735` is
the one entry in the whole command table naming this class and it passes `"shortcuts"`.

The row a reader would expect to find there — `Plugins ▸ Utilities ▸ List Commands` — belongs
to `ij.plugin.Hotkeys("list")`, and `Hotkeys.listCommands` (`Hotkeys.java:127-137`) builds a
`ResultsTable` and calls `rt.show("Commands")`. So:

| | `CommandLister.listCommands` | `Hotkeys.listCommands` |
| --- | --- | --- |
| window title | `Commands` | `Commands` |
| widget | `ij.text.TextWindow` | a displayed `ResultsTable` |
| columns | index, command, plugin | command, plugin |
| reached by a row | no | `List Commands` |

Two classes, two methods of one name, one window title, different widgets, and the one with a
row is the one whose class is not called `CommandLister`. It is why the two mechanism
sentences differed — `hotkeys.NOT_TRANSCRIBED["list"]` said *a displayed ResultsTable* and this
module said *a non-image top-level window* — and a reader pricing this row off the name
`List Commands` would have put the two under one mechanism and counted one gap twice.

**Both sentences are gone.** #483 paid the second and
[#493](https://github.com/aseeber/PyFiji/issues/493) paid the first, so `List Shortcuts` and
`List Commands` both run and neither module has a `MENU_GAPS` entry. The distinction survives
them and is now asserted on the titles instead: `Keyboard Shortcuts` and `Commands` are two
windows of one Qt class holding two tables that share nothing, which
`tests/test_command_lister.py` pins. Two refusals used to make that visible for free; one
assertion has to make it visible now.

`command_lines()` is transcribed anyway, because `run` reaches it for every argument that is
not `"shortcuts"` and a Python caller can pass one. Its index column is worth one line: `:23`
and `:26-27` number the **enumeration** and `:79` reorders it, so the numbers in the window
are scattered. That is ij1's, and it is visible only because the numbering and the sort are
seventy lines apart.

## 6. What this ticket leaves behind

One row discharged, and `Plugins ▸ Shortcuts` is now answered end to end: six rows by
`ij.plugin.Hotkeys` ([#306](https://github.com/aseeber/PyFiji/issues/306)), three of those
delegating to other labels, and this one. ~~Four of the seven refuse, on three mechanisms — *a
menu bar that gains a row after the build*, *Menus.uninstallPlugin*, *a displayed
ResultsTable*~~ — and this adds a fourth name to the submenu without adding one to the queue,
because *a non-image top-level window* was already in it.

**None of the seven refuses as of [#655](https://github.com/aseeber/PyFiji/issues/655)**, and
the three mechanisms struck above left one per ticket: *a displayed ResultsTable* at #493,
*a menu bar that gains a row after the build* at #515, *Menus.uninstallPlugin* at #655. The
sentence *"answered end to end"* was written here about the **rows existing**, and it is only
now true in the other sense as well: the submenu leaves the backlog query altogether, the
third to do so in three landings (`docs/wayfinder/shortcuts-rows.md` §8.6, where a first
draft of that sentence called it the first of the bar and is struck with the measurement
that says 37 of 50).

The residue is a shape worth naming for whoever builds `ij.text.TextWindow`. Three rows now
wait on that one mechanism with their content **already transcribed and graded**:
`thread_lister`'s (ruled a content divergence, so paying the window would not make it
faithful), `image_info`'s, and this one — where paying the window is the whole of what is
left, because `shortcut_lines()` builds every line it would draw and the whole of ij1's own
output for this class says so.
