# The four generators with no command table: LUTs, macros, Open Recent, examples

[The four generators left: 36 LUTs, 4 macros, Open Recent, and 85 hard-coded
examples](https://github.com/aseeber/PyFiji/issues/70), on map
[#64](https://github.com/aseeber/PyFiji/issues/64).

Every row here shares one shape: **its existence is a fact about the machine rather than
about a table**, and **none of them is in `Menus.getCommands()`**. That second half is what
the ticket was missing and what shaped the work — `addLuts`, `addOpenRecentSubMenu`,
`addExample` and `MacroInstaller.install` all add a `MenuItem` and nothing else, so a
command-table lookup is the wrong question and `Executer.runCommand`'s `else` branch is
where ij1 asks the right one.

## What moved

| | before | after |
| --- | --- | --- |
| leaves, no install, no preferences | 415 | **501** |
| leaves with the team's preferences | 418 | **519** |
| leaves with the team's install | 418 | **555** (519 + 36 LUTs) |
| rows that answer a click with **nothing** | 1 | **1** |
| `IJ.getDirectory` arms transcribed | 3 of 14 | **4 of 14** |
| checkboxes in the tree | 9 | **10** |

**The silent-row ratchet did not move, and that is the result.** 137 of the new rows have
no command-table entry; the old question — *"is the label in `executer.COMMANDS`?"* —
reported 98 of them silent and failed a ratchet set at 1. The fix was not to raise the
ratchet but to ask ij1's question instead: `executer.answers` tries the table and then the
four `else` rungs, which are written as predicates precisely so they can be asked without
a mechanism behind them.

## Six premises this ticket moved

### 1. The four macro rows are not `installMacros`'

#68's seam table mapped them to `Menus.installMacros` (`:657-663`), and its javadoc is the
refutation: *"Installs macros and scripts located in the **plugins** folder."* `macroFiles`
is filled by `getPlugins()`, so that method is the folder scan's other half — #69's — and
nothing in it can put a row in `Plugins ▸ Macros`, because `installMacro` sends every file
to `pluginsMenu` or a `Plugins ▸ <dir>` submenu named after the folder it sat in.
Enumerating the team's `plugins/` tree the way `getPlugins` does finds **32** files matching
`validMacroName`, so the count was not four either.

The four rows come from `Menus.installStartupMacroSet` (`:1595-1621`), called from
**`ImageJ.java:193`** — outside `addMenuBar` altogether, which is why #68 could not place it
and why #70 gained a fifth seam.

### 2. `Plugins ▸ Macros` gains five items, and the fifth is a macro named `-`

`StartupMacros.fiji.ijm:244` is `macro "-" {} //menu divider`. `MacroInstaller`'s `isTool`
wants a hyphen **and** the word Tool, so `-` is not a tool and takes the row branch — and
`java.awt.Menu.addSeparator()` is itself `add(new MenuItem("-"))`, so AWT draws the row as a
divider. `menus.MenuItem.separator` already modelled that exactly (`label == "-"`), which is
why the measurement at `Plugins ▸ Macros` idx 8 needed no new machinery.

### 3. `Menus.installStartupMacroSet` cannot find the file Fiji ships, and the line that looks like it can is unreachable

The ladder is `StartupMacros.txt`, then `StartupMacros.ijm`, then give up. Its
`StartupMacros.fiji.ijm` test at `:1610` is **dead**: the `File` it asks was built from the
`.txt` path two lines earlier, so `getName()` can never be the Fiji name. Fiji's install
holds only `.fiji.ijm`, so on this desktop the fallback rung runs every launch — and it adds
**no menu row**, because `installFromIJJar` reads ij1's own bundled
`macros/StartupMacros.txt` whose four macros are all `… Built-in Tool`: tools by `isTool`,
since the hyphen it wants is the one in **`Built-in`**.

What does put Fiji's five items there is **`Toolbar.installStartupMacros`**
(`Toolbar.java:1606-1620`), whose three rungs are sequential `if`s rather than nested ones —
and whose caller `Toolbar.restoreTools` (`:1597-1604`) is public, static, and has **no
caller anywhere in `ij/`**. Fiji's legacy layer calls it. So the rows are produced by ij1's
own code on Fiji's trigger, which is ADR 0017's read-the-install rung rather than a measured
table, and PyFiji calls both methods where each is called.

Three copies of the same three-rung ladder exist — `Menus`', `Toolbar`'s, and
`Commands.openStartupMacros` (`Commands.java:149-166`) — and the incomplete one is the one
that runs at startup.

### 4. `Menus.nMacros` is 17, and three different numbers live in one file

`getMacroCount()` is `macroNames.size()` (`MacroInstaller.java:526-528`) — every
declaration, tools and `AutoRun` included — and that is what `nMacros +=` adds. On Fiji's
file: **14** names, **6** counted by `install()`'s own `count`, **5** items in the submenu.
The measured 17 leaves three for #69's plugins-folder scan. `AutoRun` is the only name that
undoes its own `count++`; `Popup Menu` is counted and drawn nowhere.

### 5. ADR 0017's floor is 519, not 520 — and this is the second correction to it

537 → 520 (#68, the popup's 12 were inside the count) → **519**, because #68's arithmetic was
`339 props + 86 source − 7 (really Fiji's) + 1 (Repeat Command)` and `Process ▸ Repeat
Command` is an `addItem` row **in `Menus.java`**, so it was already one of the 86. The `− 7`
result, 418, is exactly what #68 measured. 418 + 85 examples + 1 `Autorun Examples` + 15
recent paths = **519**.

### 6. `Prefs.autoRunExamples` declares `true` and loads `false`

`Prefs.java:166` initialises the field to `true`; `loadOptions` then overwrites it from
`options2` bit 6, whose non-Mac default is `USE_FILE_CHOOSER` alone — bit **1**. The team's
file has no `options2` key at all, so the row measures `checkbox:off` and a reader who
stopped at the declaration would have drawn a check mark.

## Three findings the work produced

### `Autorun Examples` is the one row on the bar whose click is not a command

A `CheckboxMenuItem` fires `ItemEvent`, not `ActionEvent`, so all ten checkboxes arrive at
`ImageJ.itemStateChanged` (`ImageJ.java:343-352`) — and it branches three ways. This label
sets `Prefs.autoRunExamples` and returns; a Window-menu row activates a window; everything
else is `doCommand`. That is how `Image ▸ Type`'s nine reach `Converter` and this one reaches
`Executer` never.

**And building the tenth checkbox exposed a bug in `ui/`.** `_fill` read `item.checkbox` to
answer two questions — *make this checkable* and *put it in the type map* — and until a
checkbox existed outside `Image ▸ Type` the two had the same answer. `_check_type_row` does
`setChecked(name == label)` over that map, so an `Autorun Examples` entry in it would be
unchecked by the next image shown. `updateMenus` (`Menus.java:1234-1290`) touches ij1's
**nine named fields** and nothing else, so `menus.type_items()` is those nine and the map is
built from it.

### A membership check PyFiji invented made ij1's own guard dead

`executer.is_example` had `cmd.endswith(five extensions) and cmd in example_commands()`. The
second half was PyFiji's, argued for on the grounds that a jar row whose command ended `.py`
should not be told PyFiji has no script editor — but ij1 *would* tell it exactly that, and
then error on the fetch from `wsr.imagej.net`. So the check bought a nicety at the cost of
the transcription **and** made the extension test unable to change an answer. The mutant
that deleted the guard survived; that is how it was found. `CONTEXT.md`'s twelfth caution is
about a line credited with a mechanism it does not implement, and this is its inverse: a line
that *would* implement one, defeated by a line above it that nothing asked for.

### A comment is the one place a scan and a lexer disagree, and it was measurable

ij1 finds macro names by tokenising the program; PyFiji has no tokeniser and scans for the
declaration. On Fiji's own file a bare regex finds **15** where the tokeniser finds 14: line
30 is `// macro "AutoRunAndHide"`, commented out. No row moved — the name starts with
`AutoRun`, so `install` decrements and adds nothing — but `Menus.nMacros` came out **one
high**, and that number is on screen in the startup line. `macro_installer.strip_comments`
closes it, and it tracks string literals because `"http://…"` holds a `//` that starts no
comment.

## Two measured references, and why a listing rather than bytes

- **`docs/wayfinder/luts-listing.tsv`** — the team's `luts/` as `File.list()` returns it,
  with the label `addLuts` draws beside each filename. Committed because it is the only way
  to assert that **`addLuts` does not sort**: `Arrays.sort` is guarded by
  `IJ.isLinux() || IJ.isMacOSX()` (`:500-501`), NTFS happens to return entries
  case-insensitively collated, so a reading that sorted agrees with this directory and
  disagrees with the first one holding `a.lut` and `B.lut`.

  It is also where the `_`-rule test had to give up on the measurement: all 36 filenames have
  an underscore or a space and **never both**, so `contains("_") && !contains(" ")` is
  unfalsifiable on this install and a synthetic `Two_Words And.lut` is the only honest
  assertion. Mutation testing said so — the unconditional-replace mutant survived a test that
  replayed all 36.

- **`docs/wayfinder/startup-macros.tsv`** — Fiji's 14 declarations, with which arm of
  `install()`'s five each takes and whether it reaches `nMacros`. The three counts above are
  asserted against it rather than against literals.

## The seams that are left

| seam | ij1 | rows | ticket |
| --- | --- | --- | --- |
| `install_jar_plugins` | `Menus.java:652`, last | 383 | [#69](https://github.com/aseeber/PyFiji/issues/69) |
| `install_macros` | `:657-663`, the **plugins** folder | (32 files) | #69 |
| the legacy bridge | not ij1 | 106 | [#71](https://github.com/aseeber/PyFiji/issues/71), re-measured by [#170](https://github.com/aseeber/PyFiji/issues/170) |
| the right-click popup | `MacroInstaller.installPopupMenu`, not `Menus` | 12 | [#72](https://github.com/aseeber/PyFiji/issues/72) |

`installPopupMenu` is reached from the same `MacroInstaller.install` loop this ticket
transcribed, at `:126` — so #72 has a call site with the macro file already parsed and
`Popup Menu` already recognised and counted.

## Evidence

- **28 mutants over the four generators, the ladder and the checkbox split, all killed.**
  Six survived the first round: two were findings (the membership check above, and
  `install()`'s `count` having no observer at all in PyFiji), and four were real gaps — the
  `_`-rule needing a synthetic filename, `isTool`'s hyphen half being unreachable on Fiji's
  file, `openRecent` needing a `.tif` path that is *not* on the submenu, and the tenth
  checkbox's exclusion from the type map.
- **2104 tests pass.** `tests/test_menus.py` is 61 of them.
- `tools/command_survey.py --check`: *"PyFiji invents nothing, and the effect reference is
  self-consistent"*, with all 519 rows placed and the silent-row ratchet at **1**. The tool
  also had to learn two things: to ask `act.data()` rather than the label, since 85 rows send
  a filename, and to **redact** the recent paths to `<recent N>` by index — the one place it
  must not print what it sees.
- `tools/redaction_sweep.py --check` and `tools/ij_fixture.py --check` both green; the main
  window is still 609 px.
