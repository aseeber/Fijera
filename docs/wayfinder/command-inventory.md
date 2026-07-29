# Every button and menu the team's Fiji has, and what backs each one

Regenerate with `tools/command_inventory.js` inside Fiji, read back with
`tools/command_survey.py`. The four TSVs beside this file are the measurement;
everything below is read off them.

Until now the only figure any document here carried was an aggregate:
`Menus.getCommands().size()` is **913**, against stock ij1's 416
([`fiji-vs-imagej1.md`](fiji-vs-imagej1.md)). A count cannot order work. This walks
the *real* `java.awt.MenuBar`, so a row exists in the reference because it is on
screen, then asks each backing class which jar it is in and what it implements.

## What is actually there

**1065 leaves**, 107 submenus and 101 separators, plus the 13-item image right-click
popup. Not 913: the command table is keyed by label and 138 rows have no entry in it
at all.

> **`command-inventory.tsv` holds no separator rows, and that is a limit on what it can
> be asked** ([#47](https://github.com/aseeber/PyFiji/issues/47)). The walk does
> `if (label === "-") { separators++; continue; }`, so all 101 land in the env table as a
> single total and none of them as a row. **A submenu's shape is therefore unmeasured
> here**, and a table with no separator rows in it looks exactly like a menu with no
> separators — which is how #45's spec and #47's ticket both came to assert that
> `File ▸ Open Samples` has none, when it has three. When the question is *where* a
> submenu's separators fall, walk it with a tool that emits them:
> [`open-samples.md`](open-samples.md) explains the cost of finding that out late, and
> `open-samples-menu.tsv`, `import-menu.tsv` and `stacks-menu.tsv` are the three
> submenus so measured.

| what backs the row | rows |
| --- | --- |
| an `ij.*` class in `ij-1.54p.jar` | 405 |
| an `ij.*` class Fiji reloaded, so its `CodeSource` location is null | 31 |
| a class in one of 98 Fiji plugin jars | 386 |
| a SciJava command or a script, registered under a `command:`/`script:` name | 105 |
| nothing in `Menus.getCommands()` | 138 |
| **total** | **1065** |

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

### The 138 rows with no command-table entry

Almost all of them are **file**-driven, and so uniform:

| where | rows | what they are |
| --- | --- | --- |
| `Help ▸ Examples` and below | 80 | one per bundled script, in seven languages |
| `Image ▸ Lookup Tables` | 36 | one per `.lut` file in `<fiji>/luts/` |
| `File ▸ Open Recent` | 15 | **redacted** — see below |
| `Plugins ▸ Macros` | 4 | |
| `<popup>` (2) and `Process` (1) | 3 | |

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
| plain `PlugIn` | 319 | — |
| a `PlugInFrame`, i.e. a window rather than a command | 12 | — |

PyFiji has no `PlugInFilterRunner`. It is one mechanism — the flags, the preview, the
per-slice loop — and 105 rows across 33 files wait behind it. `ij.plugin.filter.Writer`
alone is 11 rows and every one of them is a save, which is why two of the team's four
hand-bound hotkeys point at nothing.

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

## Where PyFiji stands

`tools/command_survey.py` walks PyFiji's own `QMenuBar` — constructed, never shown —
the same way the JS walks Fiji's:

| | |
| --- | --- |
| leaves on screen | 205, of which 29 are a `(contents)` placeholder |
| …so real rows | **176** of Fiji's 1065 |
| Fiji rows behind those 29 placeholder titles | 491 |
| commands registered | 53 |
| commands that run | **18** |
| rows that answer a click with nothing at all | 152 |
| accelerators bound | 31 — **1** runs (`Ctrl+Z`), 1 refuses by name, 29 reach nothing |
| Fiji's `Menus.getShortcuts()` | 57, every one naming a row on the menu bar |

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
- **98 plugin jars are named but not judged.** Whether any of the 629 non-ij1 rows
  belongs in PyFiji at all is a scope decision, and this file deliberately does not
  make it. What it does is stop the question being about 913 undifferentiated rows.
