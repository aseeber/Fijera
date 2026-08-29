# Every button and menu the team's Fiji has, and what backs each one

Regenerate with `tools/command_inventory.js` inside Fiji, read back with
`tools/command_survey.py`. The five TSVs beside this file are the measurement;
everything below is read off them.

Until now the only figure any document here carried was an aggregate:
`Menus.getCommands().size()` is **917**, against stock ij1's 416
([`fiji-vs-imagej1.md`](fiji-vs-imagej1.md)). A count cannot order work. This walks
the *real* `java.awt.MenuBar`, so a row exists in the reference because it is on
screen, then asks each backing class which jar it is in and what it implements.

**The whole file is now compared row for row, structure included**
([#74](https://github.com/aseeber/PyFiji/issues/74)): `command_survey.compare_trees` diffs all
**1278** rows of it — the 1069 leaves plus 108 submenu titles and 101 separators — against
PyFiji's own walk, in document order. So the columns this document explains are load-bearing in
a way they were not: `kind` decides a row's identity in that comparison, `accel` and
`accel_shift` are rebuilt through `QKeySequence` and compared per row, and the **order of the
lines in the TSV** is itself the assertion about order. See
[`tree-closed.md`](tree-closed.md).

**And PyFiji now shows all 1278 of them** ([#76](https://github.com/aseeber/PyFiji/issues/76),
re-measured at 1278 by [#170](https://github.com/aseeber/PyFiji/issues/170) — see *A second
re-measurement* below),
so the diff's ratchet is **0** in both directions and every column above is under test on every
row rather than on all but seven. Two columns did more work than anybody had asked of them
while that ticket ran: the **empty `jar`** on five rows is what proved
`Menus.installJarPlugin` never installed them, and the `entry`-versus-`props_value`
disagreement on `Compile and Run...` and `Memory & Threads...` is a Fiji mechanism nobody had
connected to a name. Both had been committed since #65. See
[`seven-rows.md`](seven-rows.md).

## What is actually there

**1066 leaves**, 107 submenus and 101 separators. Not 914: the command table is keyed by
label and 138 rows have no entry in it at all.

**The image right-click popup is *inside* that 1066, not additional to it.** The menu
bar holds **1054** leaves and the popup's 13 items are 12 leaves and a separator; the
walk has always covered both, and every "1066 menu leaves" in this repo has silently
included the popup. Worth stating because the two surfaces are built by different code
and reached by different gestures — a claim about "the menu bar" is a claim about 1054
rows.

**All 101 separators are rows now**
([#65](https://github.com/aseeber/PyFiji/issues/65)). They were not, and the shape of
that mistake is worth keeping: the walk did
`if (label === "-") { separators++; continue; }`, so every separator landed in the env
table as one total and none of them as a row — and a table with no separator rows in it
looks exactly like a menu with no separators. That is how #45's spec and #47's ticket
both came to assert `File ▸ Open Samples` has none when it has three
([`open-samples.md`](open-samples.md)). A filter in the walk became a silence in the
output, and the counter-evidence was already committed and agreeing:
`fiji-vs-imagej1.md` had that submenu at 32 items against 42 measured leaves.

Every structural item is a row, `kind` is one of `item`, `checkbox:on`, `checkbox:off`,
`separator` or `submenu`, and **`idx` is the row's 0-based position inside its own
menu** — which is what makes a separator's *position* a measurement rather than an
absence. Nesting is recoverable without open/close markers: `path` names the containing
menu, `depth` how deep it sits, `idx` where in its parent, and `n_items` on a `submenu`
row how many items it holds. `open-samples-menu.tsv`, `import-menu.tsv` and
`stacks-menu.tsv` remain as three independent per-submenu walks, and
`tests/test_open_samples.py` now cross-checks all **45** rows of that submenu against
both — kinds and indices, not only labels.

| what backs the row | rows |
| --- | --- |
| an `ij.*` class in `ij-1.54p.jar` | 405 |
| an `ij.*` class Fiji reloaded, so its `CodeSource` location is null | 31 |
| a class in one of 99 Fiji plugin jars | 387 |
| a SciJava command or a script, registered under a `command:`/`script:` name | 108 |
| nothing in `Menus.getCommands()` | 138 |
| **total** | **1069** |

### Which mechanism *made* each row

A different question from what backs it, and the one a port of `Menus` turns on. Asked
per row and recorded in `generator`, with `generator_by` saying **oracle** (the running
instance was asked) or **rule** (derived from the command-table value):

| rows | generator | by | how it was established |
| --- | --- | --- | --- |
| 384 | `jar` | oracle | `Menus.getJarFileForMenuEntry` (`Menus.java:727`) names the jar whose `plugins.config` installed it |
| 346 | `props` | oracle | the label is a `Prefs.props` value, so an `IJ_Props.txt` line made it — `props_key` names which |
| 106 | `scijava` | rule | the command-table value is a `command:`/`script:` name, not a class |
| 89 | `ij1-source` | rule | nothing else claims it, which leaves an `addPlugInItem`/`addSubMenu` call in `Menus.java` |
| 85 | `examples` | oracle | `getActionCommand()` differs from the label, which only `addExample` does (`:406-411`) |
| 44 | `none` | rule | no command-table entry and no other signal — see the ladder below |
| 15 | `recent` | rule | the `File ▸ Open Recent` path, **redacted** |

**346 rows come from `IJ_Props.txt`** — a third of the whole tree, and the single
largest thing porting `Menus` buys. `command-inventory-props.tsv` is that file as the
running instance holds it: **378 entries**, read out of `Prefs.props` by reflection.
Read them with `keys()` and not `propertyNames()`: `Prefs.props` is
`new Properties(ijPrefs)` (`Prefs.java:208`), so the enumerator that walks defaults
walks the user's preferences too, and this file is committed.

**436 rows are backed by an `ij.*` class.** That is the number the goal turns on,
because transcribing ij1 source is the only method this project has
([ADR 0008](../adr/0008-command-layer.md)). The other **633** have no ij1 source to
transcribe and are a scope question rather than a ticket.

**Two readings of that sentence now differ by four, and the difference is the point.**
436 is this table's own arithmetic: 405 + 31, a join on the `entry` column, which is
`Menus.getCommands().get(label)`. `command_survey.kind_of` asks instead what a *click*
sends — `getActionCommand()`, not the label — and answers **432**, because four
`Help ▸ Examples ▸ Java` rows carry `ij.plugin.NewPlugin`'s entry off a label they share
with `Plugins ▸ New` and are answered by `Editor.openExample` like their 81 siblings
([#169](https://github.com/aseeber/PyFiji/issues/169)). **Quote 432 from
`tools/command_survey.py --pane origin`, which owns it, and read 436 here as what a
label join sees.** Neither is wrong; they answer different questions, and the four rows
between them are the whole of why the label is not the key.

**Read the jar column alone and you undercount by 31.** Fiji patches ij1 through
`ij1-patcher` and reloads it, so `getProtectionDomain().getCodeSource()` has a null
location for those classes — and they are not peripheral ones:
`ij.plugin.Hotkeys` (7 rows), `ij.plugin.NewPlugin` (13),
`ij.plugin.CommandFinder`, `ij.plugin.frame.RoiManager`. The class's **package** is
the signal and the jar is the corroboration, not the other way round; `kind_of` in
`tools/command_survey.py` is that rule.

**And a further population of rows has no class at all** — read the count off
`class_census.resolved_rows`, which owns this partition since
[#200](https://github.com/aseeber/PyFiji/issues/200). Fiji's legacy bridge registers a SciJava
command or a script under a `command:` or `script:` prefix, so the value in
`Menus.getCommands()` is a *name*, not a class name. The first run reported these as
`NOT_LOADED`, which reads as a measurement failure when it is the answer.

*This sentence read "105 rows" from #75 until
[#241](https://github.com/aseeber/PyFiji/issues/241).* [#170](https://github.com/aseeber/PyFiji/issues/170)'s
re-measurement took it to 108 and nothing was red, because a count with no symbol beside it
has no oracle — which is why the figure is gone rather than corrected.

### The 138 rows with no command-table entry, and the ladder that answers them

| where | rows | what they are |
| --- | --- | --- |
| `Help ▸ Examples` and below | 85 | one per `addExample` call in `Menus.java:288-392` |
| `Image ▸ Lookup Tables` | 36 | one per `.lut` file in `<fiji>/luts/` |
| `File ▸ Open Recent` | 15 | **redacted** — see below |
| `Plugins ▸ Macros` | 4 | macros from `StartupMacros.fiji.ijm` |
| `<popup>` (2), `Process` (1) and `Help ▸ Examples`'s checkbox (1) | 4 | |

**They are not a hole: `Executer.runCommand`'s `else` branch is a five-rung ladder**
(`Executer.java:154-170`), tried in this order when the label is not in the table —
`MacroInstaller.runMacroCommand`, then `loadLut`, then `openRecent`, then
`Editor.openExample`, then the `Auto Threshold`/`CLAHE `/`Table...` special cases, then
`repeatingCommand` → `IJ.runMacro(previousCommand)` (which is `Process ▸ Repeat
Command`), then `extraCommand` (`Duplicate Image...`), and last
**`IJ.error("Unrecognized command: \"" + cmd + "\"")`**. That final sentence is ij1's
own refusal for a row it cannot place, which is a fact
[#67](https://github.com/aseeber/PyFiji/issues/67) should weigh before inventing one.

**`Help ▸ Examples` is 85 rows, not ~81, and it is source rather than a folder scan.**
`getExamplesMenu` (`Menus.java:286`) makes them with **85 `addExample` calls** across
seven submenus — Plots 14, Tools 6, Macro 19, JavaScript 30, BeanShell 5, Python 4,
Java 7 — and each sets the action command to a *filename*, which is why none of them
has a command-table entry. The figure of 86 that circulated was
`grep -c 'addExample('` counting the method's own declaration. Two further rows sit
directly under `Examples` and are neither: `Open as Panel`, added by `addPlugInItem` at
`:248` immediately after `getExamplesMenu` returns and therefore the one row there that
*does* have a table entry, and the `Autorun Examples` `CheckboxMenuItem` at `:399-403`,
whose state comes from `Prefs.autoRunExamples`. 87 leaves, 7 submenus, 1 separator.

**`Image ▸ Lookup Tables` is 52 items and only 15 of them are props rows.** `addLuts`
(`:492-515`) scans `<fiji>/luts/`, adds its own `addSeparator()` and then one row per
`.lut`, replacing `_` with a space *only if the name has no space already*. It
**sorts only on Linux and macOS** — on Windows the order is `File.list()`'s, i.e. the
filesystem's, which is the concrete answer to the "does ij1 sort or does the
filesystem" question [#69](https://github.com/aseeber/PyFiji/issues/69) raises.

`File ▸ Open Recent`'s rows are the absolute paths of the last fifteen files this
person opened, and on this machine they included a company drive with project and
colleague names in it. They are **user state wearing a menu row's clothing** —
nothing about them is a fidelity target — so `command_inventory.js` writes each as
`<recent N>` and puts the count in the env table. That was worth a second launch: the
first run's TSV was clean everywhere else and carried 15 private paths here.

## The leverage: 432 rows sit on 155 classes

Over `kind_of`'s 432 rather than the label join's 436, for the reason above — a row whose
entry is another row's is not on that class. **These five figures read 117/26%, 175/40%,
250/57%, 331/75% and 436 until [#169](https://github.com/aseeber/PyFiji/issues/169)**, and
the class that moved is `ij.plugin.NewPlugin`, 13 rows to 9.

| | |
| --- | --- |
| top 5 classes | 117 rows (27%) |
| top 10 | 171 (40%) |
| top 20 | 246 (57%) |
| top 50 | 327 (76%) |
| all 155 | 432 (100%) |

**325 of the 432 rows sit on a class that backs more than one row.** The heaviest:

| rows | class | kind |
| --- | --- | --- |
| 38 | `ij.plugin.URLOpener` | `PlugIn` |
| 26 | `ij.plugin.SimpleCommands` | `PlugIn` |
| 20 | `ij.plugin.Selection` | `PlugIn` |
| 19 | `ij.plugin.filter.ImageMath` | `ExtendedPlugInFilter` |
| 14 | `ij.plugin.LutLoader` | `PlugIn` |
| 13 | `ij.plugin.OverlayCommands` | `PlugIn` |
| 11 | `ij.plugin.Commands` | `PlugIn` |
| 11 | `ij.plugin.filter.Writer` | `PlugInFilter` |
| 10 | `ij.plugin.filter.RankFilters` | `ExtendedPlugInFilter` |
| 9 | `ij.plugin.NewPlugin` | `PlugIn` |

And one seam sits under a quarter of it:

| | rows | classes |
| --- | --- | --- |
| behind `PlugInFilterRunner` (`PlugInFilter` + `ExtendedPlugInFilter`) | **105** | 33 |
| plain `PlugIn` | 309 | — |
| a window rather than a command — `PlugInFrame` 12, `PlugInDialog` **6** | **18** | — |

That last row said *"a `PlugInFrame`, i.e. a window rather than a command | 12"*, and the
six were inside the 319 ([#152](https://github.com/aseeber/PyFiji/issues/152)); the plain
figure then read 313 over a 436-row denominator, and 309 over 432 is the same correction
against #169's. **The 18 is now a reading of the `iface` column and no longer a
hand-correction of it** — that is
[#170](https://github.com/aseeber/PyFiji/issues/170), and the next section is what it
changed.

PyFiji has no `PlugInFilterRunner`. It is one mechanism — the flags, the preview, the
per-slice loop — and 105 rows across 33 files wait behind it. `ij.plugin.filter.Writer`
alone is 11 rows and every one of them is a save, which is why two of the team's four
hand-bound hotkeys point at nothing.

## What `iface` answers, and the frame row it could not identify

`iface` is **not** "the base type of this class". It is *the first of six names this class is
assignable to*, and the six are a list in the generator
(`command_inventory.js`'s `IFACE_NAMES`). The order is load-bearing, because `classify` takes
the first `isAssignableFrom` match and stops — `ExtendedPlugInFilter` ahead of `PlugInFilter`
is what keeps the 50 extended rows from collapsing into the 55:

    ij.plugin.filter.ExtendedPlugInFilter
    ij.plugin.filter.PlugInFilter
    ij.plugin.frame.PlugInFrame
    ij.plugin.frame.PlugInDialog
    ij.plugin.tool.PlugInTool
    ij.plugin.PlugIn

**That is two chains and not one ladder**, which is worth knowing before reading the order as a
taxonomy: measured, `ij.plugin.filter.PlugInFilter` is *not* assignable to `ij.plugin.PlugIn`
and declares no interfaces at all. ij1 has **two** plugin contracts, run by two mechanisms —
`Executer`/`IJ.runPlugIn` takes one and `PlugInFilterRunner` the other — and the list
interleaves them.

**The six names are derived rather than chosen.** A base type is a jar type under one of those
two contract roots that something else in the jar is assignable to — a type nothing extends or
implements is a plugin, not a contract — and over `ij-1.54p.jar` that one predicate answers
exactly these **six names**, with no threshold and nothing to judge:

| name | descendants in the jar |
| --- | --- |
| `ij.plugin.PlugIn` | 156 |
| `ij.plugin.frame.PlugInFrame` | 11 |
| `ij.plugin.tool.PlugInTool` | 6 |
| `ij.plugin.frame.PlugInDialog` | 4 |
| `ij.plugin.filter.PlugInFilter` | 39 |
| `ij.plugin.filter.ExtendedPlugInFilter` | 12 |

`tools/class_census.py --check` asserts the generator's list against that set
(`derive_bases`), in membership **and** in order. An omitted name and a name sitting above a
type of its own are the two ways this column can answer a narrower question than it reads, and
both were live here until [#170](https://github.com/aseeber/PyFiji/issues/170). Descendant
count ascending is always a valid most-specific-first order, so the check compares against a
derived order rather than an authored one.

**Until #170 the list read five names and both defects were in it**, and they are
[#152](https://github.com/aseeber/PyFiji/issues/152)'s claim 6:

* **`ij.plugin.frame.PlugInDialog` was absent, and it is a second frame base class.** Measured
  out of `ij-1.54p.jar` by `tools/class_census.py`, the two are twins: `PlugInFrame` extends
  `java.awt.Frame`, `PlugInDialog` extends `java.awt.Dialog`, and they declare an **identical**
  interface list — `ij.plugin.PlugIn`, `WindowListener`, `FocusListener`. So `PlugInDialog` is
  genuinely assignable to `PlugIn`, the list's fourth entry caught it, and all four subclasses
  filed as plain `PlugIn` on six menu rows. That was live, and those six cells are what #170
  moved.
* **`ij.plugin.tool.PlugInTool` sat *after* `ij.plugin.PlugIn`, which every tool implements**,
  so the fifth entry was unreachable and no row of the 1274 ever carried it — the column's
  vocabulary was four names wide rather than five. That one was latent: ij1's six tool classes
  install on the toolbar and back no menu row, so fixing the order moved no cell. What it moved
  is whether a tool reaching the menu would ever be filed as one.

**Neither was found by a check.** The first was found by reading the jar, the second by a test
written to assert the property already held — which is the argument for `derive_bases`, and an
instance of `CONTEXT.md`'s hundred-and-fifteenth caution: the generator's list and the reader's
mirror of it were two readings sharing a key, so their agreement said nothing.

`PlugInDialog` has four subclasses in ij1, backing six menu rows, and since #170 the `iface`
column files all four as `PlugInDialog`:

| class | rows |
| --- | --- |
| `ij.plugin.frame.ContrastAdjuster` | `Brightness/Contrast...`, `Window/Level...`, `Color Balance...` |
| `ij.plugin.frame.ThresholdAdjuster` | `Threshold...` |
| `ij.plugin.frame.Channels` | `Channels Tool...` |
| `ij.plugin.frame.ColorPicker` | `Color Picker...` |

**The column was not lying, and that is what made it dangerous.** Every one of those rows
really is a `PlugIn`; the answer was true and narrower than it read, and a reader who took
`PlugIn` to mean *"not a window"* had over-read a five-name vocabulary as a taxonomy. **The
trap survives #170 in a narrower form and is worth stating on its own**: a class assignable to
none of the six reads `OTHER`, which is a fact about the list and not about the class. What
changed is that the list is now checked against the jar, so `OTHER` means *"under neither of
ij1's two contracts"* rather than *"under nothing anybody thought to name"*.

**And `super` is not the fix, though it looks like one.** `super` is `getSuperclass()` — one
level, no walk. Two rows prove it: `Sync Measure 3D` and `Sync Measure 3D...` are frame rows
whose `super` is `Sync_Windows`, so a rule *"count frame rows by `super`"* files them as
neither. `iface` **is** transitive and catches them; the defect is the list's contents, not
its mechanism.

So, per question:

* **"is this row a window?"** — `iface`, since #170: `PlugInFrame` or `PlugInDialog` and
  nothing else. Before it, the answer was *ask `super` **and** `iface`, or ask
  `class_census.assignable` against both frame base classes*, which was the transitive
  predicate offline and is still what `class_census` uses to check the column.
* **"which of ij1's plugin contracts does this class implement?"** — `iface`, and there are
  **two** contracts rather than one hierarchy; see the two chains above.

**#170 made the one-line change and regenerated the reference**, which is what this section
used to say was not being done here. It is a Fiji-side run: `tools/fiji_locks.py --launch
tools/command_inventory.js`, exactly **six** `iface` cells moved, and the reference gained four
rows that had nothing to do with it — see *A second re-measurement* below.
`tools/class_census.py --check` pins the four and the six, and now also asserts the list itself
against `derive_bases`, so an omitted or misordered name is a red exit rather than something a
reader has to notice.

## The two columns that are functions of the bytes, and the one that is not (#200)

`iface` and `super` are computed in a running Fiji and both answers are sitting in the jars on
disk: `iface` is the first `IFACE_NAMES` entry `isAssignableFrom` accepts, `super` is one
`getSuperclass()`. So both can be rebuilt with no session at all — and until
[#200](https://github.com/aseeber/PyFiji/issues/200) **nothing asserted a single cell of
either.** The six `iface` cells #170 moved were pinned as a *count*, and a count is not a cell:
an asset regenerated with a different list, or an install whose plugin hierarchy moved under a
committed column, would both have passed everything this repo ran.

`python tools/class_census.py --check --ijpath <install>` rebuilds them now, off every jar under
`jars/` and `plugins/`. Read the populations off `install_jars`, `scan_install` and
`resolved_rows`; on this desktop the parse is about twenty seconds and every cell reproduces.
Three things it can say, each with its own tag so a test can plant a fault only one of them
catches:

* **`INVENTORY`** — a cell disagrees. Named with **both readings** rather than counted, because
  the committed value and the rebuilt one are what tell a regenerated asset from a moved
  install.
* **`ABSENT`** — a row names a class no jar on the classpath holds.
* **`AMBIGUOUS`** — a class backing a row sits in two jars with *different* hierarchies, so the
  rebuilt cell would be a choice rather than a reading. Four classpath classes are in that
  state on this desktop (`jnr-ffi` against `jruby-core`, `regexp` against `xalan`) and **none
  of them backs a row**, which is why the clause fires on the conjunction and not on the
  conflict alone. A clause that fired on all four would be switched off within a week.

**It is a provenance and staleness proof, not a correctness one**, and `CONTEXT.md`'s
hundred-and-fifteenth caution is why those must not be conflated. It reads the same
`INVENTORY_BASES` the generator does, so it answers *"is this column this install's own?"* and
**a wrong list still passes it**. `derive_bases` answers the other question — *"is the list
right?"* — and **it cannot be asked here**: the same predicate returns twenty-six names over
the whole classpath rather than six, because a third-party plugin base class satisfies it too
(`fiji.tool.AbstractTool`, `mpicbg.ij.InteractiveMapping`, `Sync_Windows`). Two questions, two
keys, two checks — which is the shape #170 already chose and this is the measurement that says
it was necessary rather than tidy.

**Why the whole classpath and not `ij-1.54p.jar`.** This inventory covers Fiji's whole bar and
not just the 432 ij1-labelled rows *The leverage* above is about, so **most of the classes it
resolves are not ij1's** — read the split off `resolved_rows` against `load(ASSET)`, and
`tests/test_class_census.py` asserts the majority rather than the figure. A jar-only oracle
would therefore have answered for a minority and skipped the rest without a word. That is the
failure this check exists to make impossible, and the `ABSENT` tag is what makes it loud.

**`origin` is the third column `classify` computes off the same class object, and it is
excluded.** `getProtectionDomain().getCodeSource()` is a fact about the running JVM's
classloaders and not about disk: a population of rows answers with a **null location** because
Fiji reloads a patched ij1 through `ij1-patcher`. Read it off `class_census.null_origin_rows`.
Every class in that population **is** in `ij-1.54p.jar`'s own committed census, and *that* is
the proof rather than the excuse — the bytes are right there and the column still says null. So
the exclusion is measured: if `null_origin_rows` ever comes back empty, `origin` has become
derivable and this paragraph has expired. `command_survey.kind_of` reads the package instead of
the jar for exactly this reason.

## The right-click popup is declared in a macro file, not in `IJ_Props.txt`

`IJ_Props.txt` has a `popup` family of 11 lines and `Menus.installPopupMenu`
(`:1188-1207`) builds the popup from them — and **in this install that output is thrown
away before anyone sees it.** `macros/StartupMacros.fiji.ijm:63-66` declares
`var pmCmds = newMenu("Popup Menu", newArray(...))` with thirteen labels, and
`MacroInstaller.installPopupMenu` (`:306-320`) does `popup.removeAll()` and rebuilds it.
The evidence is in the listeners: **every one of the 13 items has
`ij.plugin.MacroInstaller` as its `ActionListener`**, where a props-built item would
have `ij.ImageJ`. A click runs the file's `macro "Popup Menu"` block, which does
`run(cmd)` — except for `Help...`, which the macro answers with a `showMessage` of its
own.

| | |
| --- | --- |
| props' `popup01`-`popup11` | `Show Info...`, `Properties...`, `Rename...`, `Measure`, `Histogram`, `Duplicate Image...`, `Original Scale`, `-`, `Record...`, `Find Commands...`, `Capture Screen` |
| what is on screen | `Help...`, `Rename...`, `Duplicate...`, `Original Scale`, `Paste Control...`, `-`, `Record...`, `Capture Screen `, `Monitor Memory...`, `Find Commands...`, `Control Panel...`, `Startup Macros...`, `Search...` |

Neither list contains the other. Note `Capture Screen ` — the macro file's own trailing
space, which makes it a **different label** from `Plugins ▸ Utilities ▸ Capture Screen`
and gives it no command-table entry at all; `run(cmd)` re-enters the ladder above with
the space still on it. So a port of `Menus` alone does *not* supply this menu's rows,
and the eleven props lines are dead data on this machine.

## Two fidelity traps, now measured rather than noted

**15 labels appear at more than one path**, and the command table is keyed by label,
so they are the *same* command reached from two places. Eleven are the image
right-click popup repeating a menu row (`Duplicate...`, `Rename...`,
`Find Commands...`); `Plasma Cloud` appears three times.

**37 labels end in a space**, ij1's own disambiguator for a flat table
(`imagej1-ui-inventory.md:301`). **Two of them end in two spaces** —
`File ▸ Export ▸ Image...  ` and `File ▸ Export ▸ Table...  ` — because one trailing
space is already taken: `Image...` is `File ▸ New`'s and `Image... ` is
`File ▸ Import`'s. A *submenu* title carries one as well, `Plugins ▸ New `. Nothing
in the reference is stripped and `trailing` is a column, so the space survives any
parser — but a reader who trims will silently merge five distinct commands into two.

## This measurement expires, and the first time it did it blamed PyFiji

`plugins/` is not this repo's folder. Somebody dropped `TurboReg_-2.0.1.jar` into the team's
install after the walk above, and **five tests went red saying PyFiji had invented a row**
([#105](https://github.com/aseeber/PyFiji/issues/105)):

```
923 == 922
1 row(s) PyFiji shows with a label no Fiji menu has
      Plugins > TurboReg
1 registered command(s) with a label Fiji does not have
      TurboReg
```

Every one of those exists to catch PyFiji adding a row Fiji has not got. The truth was the
exact reverse — **Fiji's bar had a row the measurement had not** — and nothing in the output
could tell the two apart, because the stale measurement was the only reference any of the
checks had. A reference with one source cannot report on its own staleness.

**The repair was to re-measure, and what the re-measurement proves is the cheap part.** One
launch of `tools/command_inventory.js`, and the fresh TSVs are byte-identical to the committed
ones bar the one row: `command-inventory-props.tsv`, `-orphans.tsv` and `-keys.tsv` unchanged
entirely, `IJ_Prefs.txt` unchanged (`7156fe2837fcb0b651db96e59072aa59`, 6751 bytes), and in
`-env.tsv` **eight numbers moved, all of them by one**:

| | was | now |
| --- | --- | --- |
| `Menus.getCommands().size()` | 913 | 914 |
| `Plugins` items | 46 | 47 |
| menu leaves | 1065 | 1066 |
| classes resolved | 820 | 821 |
| `getJarFileForMenuEntry` non-null | 383 | 384 |
| `generator jar` | 383 | 384 |
| `Menus.nPlugins` | 843 | 844 |
| `Menus.jarFiles` | 99 | 100 |

That is what makes it a re-measurement of the *same* install rather than a new reference: one
plugin, one row, eight consequences, nothing else touched.

**And the second source is now committed**, so the next jar reads correctly without a launch:

```bash
python tools/install_drift.py --ijpath C:/Utility/Fiji.app
```

It compares the **measurement's own `jar` column** and `luts-listing.tsv` against the
install's `plugins.config` lines and `luts/` — two sources, neither of them PyFiji's tree, so
a row PyFiji invents still fails every check. It names each drifted row, which direction it
went, and the file that carries it. `tests/test_menus.py`'s tier-3 counts carry that as a
named per-row allowance; `test_the_committed_measurement_is_this_installs` is the single test
whose job is to say the measurement has expired, so the allowance is never spent in silence.

Two limits, stated because an unstated one becomes a silence:

- **Only mechanisms with a committed manifest of names.** A loose `plugins/**/*.class` through
  `installUserPlugin` is recorded with an **empty** `jar` column, indistinguishable from ij1's
  own rows, so there is nothing to diff; `macros/` likewise. **And a third door, measured by
  [#170](https://github.com/aseeber/PyFiji/issues/170): a jar that registers through the
  SciJava annotation index and carries no `plugins.config` at all.** That one was not a limit of
  the manifest idea but of which manifests this tool reads, and
  [#199](https://github.com/aseeber/PyFiji/issues/199) closed it: `install_drift.py` reads the
  index as a third mechanism through `tools/scijava_index.py`. So this bullet is two doors now,
  not three — see below.
- **`startup-line-reference.tsv` still says 843 commands and 913 in the table**, measured in
  the same era and never re-run. Its test compares that asset against itself, so it is green
  and self-consistent — the checksum-table shape `measuring.md` warns about. Named here rather
  than fixed, because it belongs to whichever ticket next re-measures the startup line.

## A second re-measurement, and the drift no check reported (#170)

[#170](https://github.com/aseeber/PyFiji/issues/170) went to Fiji for six `iface` cells and
came back with **ten** changes. Six were the ones it went for. The other four are a jar:
`smFRETAnalyzer-1.0.0-SNAPSHOT.jar` entered `plugins/` on **2026-08-01 at 22:01**, ten hours
after the walk this file's TSVs were taken from, and #170's launch is the first that saw it.

| | was | now |
| --- | --- | --- |
| `Menus.getCommands().size()` | 914 | 917 |
| `Plugins` items | 47 | 48 |
| menu leaves | 1066 | 1069 |
| submenus | 107 | 108 |
| `generator scijava` | 103 | 106 |
| whole-file rows | 1274 | 1278 |
| `iface` cells reading `PlugInDialog` | 0 | 6 |
| `base types resolved` | 5 of 5 | 6 of 6 |

`command-inventory-props.tsv`, `-orphans.tsv` and `-keys.tsv` are **unchanged entirely**, and
`IJ_Prefs.txt` came back byte-identical (`6b4b5abcf248a090837f2ebe6e7d97be`, 6498 bytes). So
this is a re-measurement of the same install plus one jar, in the shape #105 established: one
plugin, four rows, six consequences, nothing else touched.

**The interesting half is that nothing reported it for three weeks, and three separate things
had to be blind at once.** `install_drift.py --check --ijpath` was green throughout, because it
reads `plugins.config` lines and this jar has none — it registers through
`META-INF/json/org.scijava.plugin.Plugin`. `tools/jar_plugins.py` reads the same manifest and
is blind for the same reason. And PyFiji does not read the SciJava index either, so **both
sides of every tree comparison were missing the same four rows and agreed with each other** —
the exact third state `tools/bridge_rows.py` was written to catch, arriving in the one class of
row that tool said had no second opinion.

**It has one, and #199 built the check.** The index carries the class *and* its menu path, in two
spellings — a flat `menuPath` string on 37 entries and a `menu` array of `{label, weight}`
objects on 15 — and read with a JSON parser it names **all 52** `command:` rows.
`tools/scijava_index.py` is the reader; `install_drift.py` names a direction per row and
`bridge_rows.py --check --ijpath` now covers 105 of its 106 leaves against 53 before.

> **106 of 106 since [#238](https://github.com/aseeber/PyFiji/issues/238)**, which took the
> last row by the same trick this section is about. The 106th was
> `Image ▸ Adjust ▸ Manual Threshold...`, a script inside `jars/imagej-legacy-1.2.0.jar`, and
> the reason it stayed table-only was a 1323 ms price on sweeping the install's jars with
> `zipfile`. A `bytes.find` pre-test over the same class path costs about 240 ms, so both
> halves of the install-side check now speak for every leaf they address.

**And *"all 52 once runs of whitespace are collapsed"* over-reported its own residue.** That
reading needed nine rows normalised; all nine were the measurement's own
`replace(">", " > ")` over a flat `menuPath` that **already** writes `" > "`. Under
`org.scijava.MenuPath`'s own rule — `split` on `>`, `trim` each component, join with `" > "`,
all four strings read off its constant pool — **49 of 52** match this file exactly and nothing
needs collapsing. The residue is **3**, and it is this file's own *37 labels end in a space*
trap rather than whitespace: `File ▸ Import ▸ Image... ` and the two `File ▸ Export` rows carry
a disambiguating trailing space, because the annotation is the input to ij1's flat command table
and cannot carry its output. Trimming them would merge five distinct commands into two. The
sweep that concluded otherwise matched `\{[^{}]*\}`, which cannot span the inner `values`
object, so **0 of its 2421 matches carried a `class` key** and the assertion it was built
around never ran. `tests/test_bridge_rows.py`'s
`test_the_52_command_rows_are_named_by_the_installs_own_annotation_index` pins both directions
now; the derivation over it is
[#199](https://github.com/aseeber/PyFiji/issues/199).

**Two references still carry the old walk, and they are red on `main` rather than quietly 
adjusted**: `docs/wayfinder/menu-geometry-driven.tsv` reads 115 popups against 116 and 
`Plugins` 47 rows against 48 at 26 px shorter, and `qt-origins` has a new reading for 
`Plugins ▸ smFRET` with every Plugins submenu below it shifted. Both were taken by 
**driving** a real Fiji menu, so re-taking them holds the desktop lock and is a session of its 
own — [#201](https://github.com/aseeber/PyFiji/issues/201), which is also where the question 
of whether a driven reference should carry #105's drift allowance gets decided.

## Where PyFiji stands

`tools/command_survey.py` walks PyFiji's own `QMenuBar` — constructed, never shown —
the same way the JS walks Fiji's:

| | |
| --- | --- |
| leaves on screen | 246, of which 28 are a `(contents)` placeholder |
| …so real rows | **218** of Fiji's 1066 |
| Fiji rows behind those 28 placeholder titles | 449 |
| commands registered | 91 |
| commands that run | **57** |
| rows that answer a click with nothing at all | 155 |
| accelerators bound | 32 — **3** run, 1 refuses by name, 28 reach nothing |
| Fiji's `Menus.getShortcuts()` | 57, every one naming a row on the menu bar |

`command-inventory-keys.tsv` is that shortcut table in full, and `menus.py` has **25**
hand-written against those 57 — which is why no drop-down's width in PyFiji is a
measurement yet ([#73](https://github.com/aseeber/PyFiji/issues/73)): a popup is as wide
as its widest item and an accelerator sits inside that width.
`Menus.getMacroShortcuts()` holds exactly **one** entry, `74 -> ^Save As JPEG... [j]`,
installed by the same macro file as the popup.

**The check is asymmetric on purpose.** A row Fiji has and PyFiji lacks is the plan,
not a defect, so `--check` does not fail on it. A row PyFiji shows that Fiji does not
is a different thing — `ij1/menus.py` is hand-written from a source read, and until
now nothing compared it to a running Fiji. Three assertions carry the exit status:
every label PyFiji shows exists in Fiji's menu bar, every row sits where Fiji shows
it, and every registered command names a label Fiji has. **All three pass**, so the
hand-written table invents nothing — which is a result, not a formality, and it is
the first time it has been checked.

## What this measurement does not settle

- **`PlugInFilter` flags are read by interface, not by call.** Classifying needed
  only `Class.forName(name, false, loader)` and `isAssignableFrom`, so no static
  initialiser ran and nothing was instantiated. The *flags* a filter returns come
  from `setup()`, which needs an instance and an `ImagePlus` and can open a dialog or
  call `IJ.error` — 400 of those in one launch is not a measurement, it is a
  liability. Whichever ticket builds the runner measures flags for the filters it
  covers.

  **And the distinction turned out to matter.** [ADR 0014](../adr/0014-evidence-tiers.md)
  treated the interface as proof that a row writes pixels; the effect reference measured
  **22 `PlugInFilter` rows whose effect is identical on an 8-bit and a 16-bit stack**,
  because `Printer.setup` returns `DONE` and `LutViewer.setup` returns
  `DOES_ALL+NO_UNDO+NO_CHANGES`. What every row *does* is now measured directly, in
  [`command-effects.md`](command-effects.md), and that is what orders the work — this file
  says which rows exist and what backs them.
- **The toolbar's own popups are not here.** `Toolbar` builds a `PopupMenu` per tool
  and holds each in a private field; the menu bar and `Menus.getPopupMenu()` are what
  this walks. The toolbar is measured elsewhere (`toolbar-fiji-609x31.png`).
- **`enabled` is a snapshot with no image open.** `Menus.updateMenus` enables and
  disables rows from the current image, so every `enabled` value in the reference is
  the no-image state. A row that is disabled here is not necessarily ever disabled.
- **99 plugin jars are named but not judged.** Whether any of the 630 non-ij1 rows
  belongs in PyFiji at all is a scope decision, and this file deliberately does not
  make it. What it does is stop the question being about 914 undifferentiated rows.
- **Three of the seven `generator` values are a rule, not an oracle**, and
  `generator_by` says which. `scijava`, `luts` and `macros` are read off the
  command-table value; `ij1-source` is what is left when nothing else claims the row,
  so it is the weakest of the seven by construction — a row misfiled there would look
  like a `Menus.java` call that does not exist. The two oracles are worth more than
  their count suggests: `getJarFileForMenuEntry` answered for 384 rows and
  `Prefs.props` for 346, which is 68% of the tree established by asking rather than by
  inferring.
- **`generator` says which mechanism *made* the row, never what a click does.** The
  popup above is the case in point: props claims eleven labels the popup does not have,
  and the ladder in `Executer` answers rows no generator column can explain.
- **Drop-down and submenu geometry is not here.** `enabled`, `accel` and `n_items` are
  AWT's; a menu's *pixels* on this desktop are Win32's, read with `GetMenuItemRect`
  (`tools/native_menubar.py`, `docs/agents/measuring.md` technique 4).
