# Every button and menu the team's Fiji has, and what backs each one

Regenerate with `tools/command_inventory.js` inside Fiji, read back with
`tools/command_survey.py`. The five TSVs beside this file are the measurement;
everything below is read off them.

Until now the only figure any document here carried was an aggregate:
`Menus.getCommands().size()` is **914**, against stock ij1's 416
([`fiji-vs-imagej1.md`](fiji-vs-imagej1.md)). A count cannot order work. This walks
the *real* `java.awt.MenuBar`, so a row exists in the reference because it is on
screen, then asks each backing class which jar it is in and what it implements.

**The whole file is now compared row for row, structure included**
([#74](https://github.com/aseeber/PyFiji/issues/74)): `command_survey.compare_trees` diffs all
**1274** rows of it — the 1066 leaves plus 107 submenu titles and 101 separators — against
PyFiji's own walk, in document order. So the columns this document explains are load-bearing in
a way they were not: `kind` decides a row's identity in that comparison, `accel` and
`accel_shift` are rebuilt through `QKeySequence` and compared per row, and the **order of the
lines in the TSV** is itself the assertion about order. See
[`tree-closed.md`](tree-closed.md).

**And PyFiji now shows all 1274 of them** ([#76](https://github.com/aseeber/PyFiji/issues/76)),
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
| a SciJava command or a script, registered under a `command:`/`script:` name | 105 |
| nothing in `Menus.getCommands()` | 138 |
| **total** | **1066** |

### Which mechanism *made* each row

A different question from what backs it, and the one a port of `Menus` turns on. Asked
per row and recorded in `generator`, with `generator_by` saying **oracle** (the running
instance was asked) or **rule** (derived from the command-table value):

| rows | generator | by | how it was established |
| --- | --- | --- | --- |
| 384 | `jar` | oracle | `Menus.getJarFileForMenuEntry` (`Menus.java:727`) names the jar whose `plugins.config` installed it |
| 346 | `props` | oracle | the label is a `Prefs.props` value, so an `IJ_Props.txt` line made it — `props_key` names which |
| 103 | `scijava` | rule | the command-table value is a `command:`/`script:` name, not a class |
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
([ADR 0008](../adr/0008-command-layer.md)). The other **629** have no ij1 source to
transcribe and are a scope question rather than a ticket.

**Read the jar column alone and you undercount by 31.** Fiji patches ij1 through
`ij1-patcher` and reloads it, so `getProtectionDomain().getCodeSource()` has a null
location for those classes — and they are not peripheral ones:
`ij.plugin.Hotkeys` (7 rows), `ij.plugin.NewPlugin` (13),
`ij.plugin.CommandFinder`, `ij.plugin.frame.RoiManager`. The class's **package** is
the signal and the jar is the corroboration, not the other way round; `kind_of` in
`tools/command_survey.py` is that rule.

**And 105 rows have no class at all.** Fiji's legacy bridge registers a SciJava
command or a script under a `command:` or `script:` prefix, so the value in
`Menus.getCommands()` is a *name*, not a class name. The first run reported these as
`NOT_LOADED`, which reads as a measurement failure when it is the answer.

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

## The leverage: 436 rows sit on 155 classes

| | |
| --- | --- |
| top 5 classes | 117 rows (26%) |
| top 10 | 175 (40%) |
| top 20 | 250 (57%) |
| top 50 | 331 (75%) |
| all 155 | 436 (100%) |

**329 of the 436 rows sit on a class that backs more than one row.** The heaviest:

| rows | class | kind |
| --- | --- | --- |
| 38 | `ij.plugin.URLOpener` | `PlugIn` |
| 26 | `ij.plugin.SimpleCommands` | `PlugIn` |
| 20 | `ij.plugin.Selection` | `PlugIn` |
| 19 | `ij.plugin.filter.ImageMath` | `ExtendedPlugInFilter` |
| 14 | `ij.plugin.LutLoader` | `PlugIn` |
| 13 | `ij.plugin.NewPlugin` | `PlugIn` |
| 13 | `ij.plugin.OverlayCommands` | `PlugIn` |
| 11 | `ij.plugin.Commands` | `PlugIn` |
| 11 | `ij.plugin.filter.Writer` | `PlugInFilter` |
| 10 | `ij.plugin.filter.RankFilters` | `ExtendedPlugInFilter` |

And one seam sits under a quarter of it:

| | rows | classes |
| --- | --- | --- |
| behind `PlugInFilterRunner` (`PlugInFilter` + `ExtendedPlugInFilter`) | **105** | 33 |
| plain `PlugIn` | 313 | — |
| a window rather than a command — `PlugInFrame` 12, `PlugInDialog` **6** | **18** | — |

That last row said *"a `PlugInFrame`, i.e. a window rather than a command | 12"*, and the
six were inside the 319 ([#152](https://github.com/aseeber/PyFiji/issues/152)). The next
section is why, and it is a property of the `iface` column rather than of these rows.

PyFiji has no `PlugInFilterRunner`. It is one mechanism — the flags, the preview, the
per-slice loop — and 105 rows across 33 files wait behind it. `ij.plugin.filter.Writer`
alone is 11 rows and every one of them is a save, which is why two of the team's four
hand-bound hotkeys point at nothing.

## What `iface` answers, and the frame row it cannot identify

`iface` is **not** "the base type of this class". It is *the first of five names this class is
assignable to*, and the five are a list in the generator
(`command_inventory.js`'s `IFACE_NAMES`). The order is load-bearing, because `classify` takes
the first `isAssignableFrom` match and stops — `ExtendedPlugInFilter` ahead of `PlugInFilter`
is what keeps the 50 extended rows from collapsing into the 55:

    ij.plugin.filter.ExtendedPlugInFilter
    ij.plugin.filter.PlugInFilter
    ij.plugin.frame.PlugInFrame
    ij.plugin.PlugIn
    ij.plugin.tool.PlugInTool          <- unreachable: every tool is a PlugIn

**The fifth name can never be reported**, and no row of the 1274 has ever carried it: every
`PlugInTool` implements `PlugIn`, and `PlugIn` is checked first. So the column's vocabulary is
four names wide, not five. Nothing is misfiled by it *today* — ij1's six tool classes install
on the toolbar and back no menu row — but a tool that ever reached the menu would read `PlugIn`
for the same reason the six rows below do.

**`ij.plugin.frame.PlugInDialog` is not on that list, and it is a second frame base class.**
Measured out of `ij-1.54p.jar` by `tools/class_census.py`, the two are twins: `PlugInFrame`
extends `java.awt.Frame`, `PlugInDialog` extends `java.awt.Dialog`, and they declare an
**identical** interface list — `ij.plugin.PlugIn`, `WindowListener`, `FocusListener`. So
`PlugInDialog` is genuinely assignable to `PlugIn`, the list's fourth entry catches it, and
all four subclasses file as plain `PlugIn`.

`PlugInDialog` has four subclasses in ij1, backing six menu rows:

| class | rows |
| --- | --- |
| `ij.plugin.frame.ContrastAdjuster` | `Brightness/Contrast...`, `Window/Level...`, `Color Balance...` |
| `ij.plugin.frame.ThresholdAdjuster` | `Threshold...` |
| `ij.plugin.frame.Channels` | `Channels Tool...` |
| `ij.plugin.frame.ColorPicker` | `Color Picker...` |

**The column is not lying, and that is what makes it dangerous.** Every one of those rows
really is a `PlugIn`; the answer is true and narrower than it reads, and a reader who takes
`PlugIn` to mean *"not a window"* has over-read a five-name vocabulary as a taxonomy. The same
trap is live for anything else outside the five: a class assignable to none of them reads
`OTHER`, which is a fact about the list.

**And `super` is not the fix, though it looks like one.** `super` is `getSuperclass()` — one
level, no walk. Two rows prove it: `Sync Measure 3D` and `Sync Measure 3D...` are frame rows
whose `super` is `Sync_Windows`, so a rule *"count frame rows by `super`"* files them as
neither. `iface` **is** transitive and catches them; the defect is the list's contents, not
its mechanism.

So, per question:

* **"is this row a window?"** — ask `super` **and** `iface`, or ask `class_census.assignable`
  against both frame base classes, which is the transitive predicate offline.
* **"which of ij1's five plugin contracts does this class implement?"** — `iface`, as it
  stands, is exactly that and needs nothing.

Moving `PlugInDialog` and `PlugInTool` ahead of `PlugIn` in `IFACE_NAMES` is a one-line change
to the generator and would make the column answer the first question too — the correct order is
`ExtendedPlugInFilter, PlugInFilter, PlugInFrame, PlugInDialog, PlugInTool, PlugIn`. It is not
made here because it needs a Fiji session to regenerate all 1274 rows, and this file's job is to
say what the committed column means. `tools/class_census.py --check` pins the four and the six
so the correction above cannot quietly go stale the way the claim it fixes did, and
`tests/test_class_census.py` pins the ordering property that found the second defect.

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
  own rows, so there is nothing to diff; `macros/` likewise.
- **`startup-line-reference.tsv` still says 843 commands and 913 in the table**, measured in
  the same era and never re-run. Its test compares that asset against itself, so it is green
  and self-consistent — the checksum-table shape `measuring.md` warns about. Named here rather
  than fixed, because it belongs to whichever ticket next re-measures the startup line.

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
