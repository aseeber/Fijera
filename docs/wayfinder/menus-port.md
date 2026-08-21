# Porting `ij/Menus.java`: what the mechanism produces, and what it corrects

[Port Menus for real: IJ_Props.txt's 378 entries, and the scaffolding table
deleted](https://github.com/aseeber/PyFiji/issues/68), on map
[#64](https://github.com/aseeber/PyFiji/issues/64).

For nine tickets `src/pyfiji/ij1/menus.py` opened with the word **SCAFFOLDING** and said of
its own `MENUS` table *"do not cite this table as ij1 behaviour"* and *"porting the real
mechanism is its own piece of work"*. That sentence was map #64's spine. This is the ticket
it named.

## What moved

| | before | after |
| --- | --- | --- |
| leaves on screen | 218 | **418** |
| `(contents)` placeholder submenus | 28, standing in for 449 rows | **0** |
| registered commands | 91 | **422** |
| commands that run | 57 | 57 |
| rows that answer a click with **nothing** | 155 | **1** |
| `Menus.getShortcuts()` entries | 25, hand-written | **54**, all derived |
| labels ending in a space, on screen | 5 | **20**, and 15 pairs differing only by one |

The one silent row is `Process ▸ Repeat Command`, the only row in the whole tree ij1 adds
with `addItem` rather than `addPlugInItem` (`Menus.java:208`) — so it has no command-table
entry at all, and `Executer.runCommand`'s `repeatingCommand` rung is what answers it there.
`tools/command_survey.py` now ratchets that count in **both** directions.

## The mechanism, in four ingredients

- **`getMenu(path)`** (`:850-889`) creates a `Menu` per path segment, caches it in a
  `Properties` keyed by the **full path**, and hangs it off its parent. The whole tree is
  that one function plus a cache.
- **`getMenu(path, true)`** routes the new submenu through **`addSubMenu`** (`:467-489`),
  which derives a props prefix **from the submenu's own name** and reads `<prefix>01`,
  `<prefix>02`, … until one is missing. **26 call sites, 339 of the menu bar's 1053
  leaves** — a third of Fiji's menu, from one loop.
- **`addPlugInItem` / `addItem` / `addCheckboxItem`** (`:415-461`) add the rows ij1 writes
  longhand: `File ▸ Open...`, the ten `Image ▸ Type` rows, `Show Folder`'s seven.
- **`installPlugins`** (`:594-652`) reads `plugin00`-`plugin99` out of the *user's*
  `IJ_Prefs.txt` and routes each into one of **eight** menus by a leading character code —
  the only ingredient that varies per teammate.

## Six premises the port moved

1. **`IJ_Props.txt` is 378 entries, not 379 lines.** The file is 472 lines; the ticket's
   "379 non-comment lines" counts one too many. Its own title says 378, which is right.
2. **The ticket's family list omits `about` (2).** `Help ▸ About Plugins` is props-driven
   too — `about01` and `about02=-`.
3. **`menus.IJ_PROPS` held five families, not three** — `open`, `import`, `stacks`,
   `animation_`, `tools_`, plus `images.location` twice: 76 keys.
4. **Three submenu titles end in a space, not one.** All three arrive from
   `name.replace('_', ' ')` (`:470`): `Animation `, `Tools ` and `Plugins ▸ New `. The
   ticket named only the last.
5. **`docs/wayfinder/command-inventory-props.tsv` is wrong about one value.**
   `animation_01` is `"Start Animation [\]"` in the file and reads `[/]` in the dump,
   because `command_inventory.js`' `path()` normalises backslashes for redaction and was
   applied to the value column. The **same file's** `label` column in
   `command-inventory.tsv` has it right, so one reference contradicts itself one column
   over. Vendoring the file removes the question; the hand-copied literal that preceded it
   happened to be right by luck.
6. **ADR 0017's floor of 537 is 520.** That count, and the `+346` and `89` it is built
   from, were taken over the inventory's 1065 leaves — which include the right-click
   popup's 12, a surface `MacroInstaller` rebuilds from a macro file so porting `Menus`
   does not supply it. Over the menu bar: props 339, source 86, of which 7 are really
   Fiji's. The ADR carries the correction.

## Three findings the port produced

### Qt eats an ampersand, and exactly one row has one

`options13` is `"Memory & Threads..."`. A `QAction` given that verbatim renders
`Memory  Threads...` with the T underlined, because Qt reads `&` as a mnemonic marker and
AWT does not — and `QMenu` has no way to turn the interpretation off. `&&` is the escape.

**#68 could not avoid producing this bug and could not fail to notice it**: no label in the
hand-written table had an ampersand, and the moment the tree came out of the props file
`tools/command_survey.py --check` reported *"1 row PyFiji shows with a label no Fiji menu
has"*. That is the shape a good `--check` is for. `ui/main_window.qt_label` doubles it at
the last possible moment, so `Menus.getCommands()` keeps ij1's text — a doubled ampersand
reaching `executer` would be a command nothing can find. The survey's own `replace("&", "")`
had to become `replace("&&", "&")`, which was harmless while no label had one and wrong the
moment the tree did.

### `java.awt.Menu.add` moves, and two lines are redundant because of it

AWT's javadoc: *"Adds the specified menu item to this menu. If the menu item has been part
of another menu, removes it from that menu."* `addMenuBar` relies on it once —
`getMenu("Image>Type")` attaches the submenu at `:879` and `:170` says
`image.add(imageType)` again — and in ij1 the second add is **invisible**, because `Image`
holds nothing else yet so `Type` stays at index 0. A reading that appended shows
`Image ▸ Type` twice, and passes a casual read.

Two mutants survived because of the same semantics, and both are lines that do nothing in
ij1 either:

- `addSubMenu`'s **`if (count==1) menu.add(submenu)`** is unreachable on the path it looks
  like it guards — the `break` at `:476-477` fires first when the first props key is
  missing — and on every other path the repeated add is a move to the position it already
  holds. What keeps an empty submenu unattached is the `break`.
- `addOpenRecentSubMenu`'s **`menu.add(openRecentMenu)`** at `:422` re-attaches what
  `getMenu` attached at `:879`.

Both are transcribed, both are **named as redundant in their docstrings**, and both
mutants were replaced by ones that break the line that does the work: the attach moved
above the `break`, and `getMenu("File>Open Recent", true)` — which takes the `open` prefix
collision and reads thirty sample rows into `Open Recent`, proving the safety comes from
the caller passing `false` and not from the key being distinct. `CONTEXT.md`'s
thirty-ninth caution is the general lesson.

### `Plugins ▸ Shortcuts` loses a row, and that is ij1's behaviour

`installPlugins` installs a `plugin<NN>` row only if its class starts with `ij.`, or if the
`plugins/` folder listing confirms it (`:621-631`). The team's `plugin03` is
`*recent commands[9]` on `fiji.util.Recent_Commands`. With no install `getPlugins()` returns
null, the confirming loop never runs, and ij1 drops the row — so the submenu has **nine**
rows where #30's `hotkey_rows` drew ten by filtering on the menu code alone and believing
every row. The tenth comes back with
[#69](https://github.com/aseeber/PyFiji/issues/69), from the listing.

## The seams, and where each one's call sits

Every one is a call in ij1's own position with a docstring saying whose ticket it is —
not an omission:

| seam | ij1 | rows | ticket |
| --- | --- | --- | --- |
| `install_jar_plugins` | `:652`, last | 383 | [#69](https://github.com/aseeber/PyFiji/issues/69) |
| ~~`install_macros`~~ | `:657-663`, the **plugins** folder | — | #69, not #70 |
| ~~`add_luts`~~ | inside `addSubMenu`, `:486` | 36 | built by #70 |
| ~~`add_open_recent_sub_menu`'s loop~~ | `:415-421` | 15 | built by #70 |
| ~~`get_examples_menu`'s 85~~ | `:285-378` | 85 + `Autorun` | built by #70 |
| the legacy bridge | not ij1 | 106 | [#71](https://github.com/aseeber/PyFiji/issues/71), re-measured by [#170](https://github.com/aseeber/PyFiji/issues/170) |
| the right-click popup | `MacroInstaller`, not `Menus` | 12 | [#72](https://github.com/aseeber/PyFiji/issues/72) |

> **Three of #70's four rows in this table were right and the fourth was not**
> ([#70](https://github.com/aseeber/PyFiji/issues/70)). `install_macros` is
> `Menus.installMacros`, whose javadoc says *"macros and scripts located in the **plugins**
> folder"* — the folder scan's other half, and #69's. The four `Plugins ▸ Macros` rows come
> from `Menus.installStartupMacroSet` (`:1595-1621`), called from **`ImageJ.java:193`**,
> outside `addMenuBar` altogether — which is why this table could not have held it. There are
> five items, not four: one is a macro named `-`. See
> `docs/wayfinder/menus-generators.md`.

`add_luts` is called from inside `add_sub_menu` rather than left out, because **where** it
is called is this ticket's business: the separator lands between `Image ▸ Lookup Tables`'
fifteen props rows and the folder's, and a later ticket adding the call would have to
re-derive that. `IJ.getDirectory("luts")` is still refused by name, so the call returns
having done nothing and the refusal's stated reason — one line, not taken — stays true.

## Where Fiji's measured rows went

`menus.FIJI_SUBMENU_ITEMS` listed 62 rows read off the running window — 41 in
`File ▸ Import`, 13 in `File ▸ Open Samples`, 8 in `Image ▸ Stacks`. Every one comes from a
jar's own `plugins.config` or a script in an install, so **with no install ij1 does not show
them either** (ADR 0017 §4). Keeping a hand-listed 62 inside a module whose new claim is
*"the tree is generated"* would reintroduce the one lie the port exists to remove.

They live in `tests/fiji_rows.py` now, and two things improved:

- **They are read from the measurement rather than retyped.** The old table was typed out of
  `docs/wayfinder/*-menu.tsv` by hand, which is how `FIB-SEM ...`'s space landed on the wrong
  side of the ellipsis at the first attempt.
- **The seam is where #69's is.** `install` appends after everything the props loop and
  `installPlugins` built, which is exactly where `installJarPlugins` runs. When #69 lands,
  the assertions do not move — their *source* does, from a TSV to a jar.

The one thing that did **not** move out is six `File ▸ Open Samples` rows PyFiji has *built*:
their `ij.plugin.URLOpener("<absolute url>")` arguments are command-table entries rather than
menu rows, so they sit in `executer.FIJI_SAMPLE_ROWS` beside ij1's own two rowless
registrations — `Lena (68K)` and `Bridge (174K)` at `Menus.java:275-277`, which
`command-inventory-orphans.tsv` measures as exactly the two labels Fiji's command table has
and its menu does not.

## Evidence

- **20 mutants over the new arithmetic, all killed.** Six survived the first round; two were
  the redundant-line finding above, and four were real test gaps — a prefs row bound for the
  Plugins menu, `getMenu`'s trailing-`>` strip, the two files' precedence on a shared key,
  and the `Quit` ordering (pinned as source order, because nothing appends to `File` until
  #69).
- **2072 tests pass.** `tests/test_menus.py` is 36 of them, in ADR 0017 §6's three tiers.
- `tools/command_survey.py --check`: *"PyFiji invents nothing, and the effect reference is
  self-consistent"*, with the placeholder count asserted at **0** and the silent-row ratchet
  at **1**.
- `tools/redaction_sweep.py --check` and `tools/ij_fixture.py --check` both green.
