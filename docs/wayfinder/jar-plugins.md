# The plugin jars' own `plugins.config` — 383 rows, and a sort that is Fiji's

Findings from [Install the plugin jars from their own plugins.config, as ij1
does](https://github.com/aseeber/PyFiji/issues/69), on map [Milestone 3: every menu Fiji
has, on screen and answering](https://github.com/aseeber/PyFiji/issues/64).

| | before | after |
| --- | --- | --- |
| leaves, no install, no preferences | 501 | 501 |
| leaves with the team's install | 537 | **922** |
| jars scanned / configs read / rows | — | **99 / 94 / 383** |
| rows a click reaches with nothing at all | 1 | **1** |
| refusal classes with rows behind them | 2 | **3** |

The install-independent floor does not move, and that is correct: with no `plugins/`
directory these 383 rows are simply **absent**, which is ij1's own `pluginsPath == null`
branch and [ADR 0017](../adr/0017-menu-row-sources.md)'s third tier.

## The order question had a third answer

The ticket offered two: *"either ij1 sorts or the filesystem is doing the sorting for it."*
Neither is true.

- **ij1 does not sort.** `Menus.getPlugins` (`Menus.java:1067`) takes `File.list()` as it
  comes; `StringSorter.sort` at `:1093` sorts the *class* list it returns, not `jarFiles`.
- **The filesystem's order is not what Fiji shows.** `File.list()` on this NTFS volume
  collates case-**insensitively** — `bigdataviewer_fiji-6.2.4.jar` comes back tenth, between
  `BalloonSegmentation_` and `bigwarp_fiji`.
- **Fiji patches the call site.** Read off the bytecode of `jars/ij1-patcher-1.2.6.jar`:

      net.imagej.patcher.LegacyExtensions.addExtraPlugins:
        replaceCallInMethod(ij.Menus,
          "public static synchronized java.lang.String[] getPlugins()",
          java.io.File, "list",
          "$_ = $proceed($$); if ($_ != null) java.util.Arrays.sort($_);")

  So the array `getPlugins` walks arrives sorted by `String.compareTo` — uppercase before
  lowercase — and `jarFiles`, `macroFiles` and the class list are all filled from it in that
  order.

**The two orders are distinguishable on the measurement and the sorted one wins.** 31 of the
32 menus that jar rows land in match `String.compareTo` order; 4 are wrong under the
filesystem's. `File ▸ Import` is the visible one: Bio-Formats' three rows are **last** there,
after a separator at idx 45, where the filesystem's order would put them first.

**And it is the opposite resolution to `addLuts`**, three hundred lines away in the same
file, where ij1's own `Arrays.sort` is guarded by `IJ.isLinux() || IJ.isMacOSX()` and the
filesystem's collation only *looks* sorted. Two folder scans, two answers, neither inferable
from the other. `Menus.checkSubdirectory`'s `f.list()` is a **third** case: the patch names
the enclosing method, so a jar in a subdirectory arrives unsorted. Nothing on this install
is affected — all 99 jars are in `plugins/` itself — and it is left as Fiji has it rather
than made consistent.

This is the second Fiji-side divergence this map has found, after `Toolbar.restoreTools`; see
[`fiji-vs-imagej1.md`](fiji-vs-imagej1.md).

## 397 config lines reconcile to 383 rows, exactly

`docs/wayfinder/jar-plugins.tsv` is the measured input and the counts close with nothing left
over:

| | count |
| --- | --- |
| jars passing `getPlugins`' `_`-and-`.jar` test (`Menus.jarFiles`) | 99 |
| ... yielding a `plugins.config` | 94 |
| ... yielding none, and synthesising none either | 5 |
| lines passing `s.length()>=3 && !s.startsWith("#")` | 397 |
| ... declaring `"-"` | 14 |
| **named rows** — `command-inventory.tsv`'s jar column to the row | **383** |
| jars contributing at least one row | 93 |

Every one of the oracle's 383 labels is produced and nothing else is. The `menuEntry2jarFile`
table holds **384** keys, because `"-"` is a `menuEntry` like any other and the last jar to
declare one wins.

### Two counts that were not the same claim

**94 configs, 93 contributing jars.** `TrakEM2_Archipelago-2.0.4.jar` ships a
`plugins.config` that is a GPL header — every line begins with `#` bar the blank ones, which
are shorter than three characters. So `getConfigurationFile` returns a stream,
`installJarPlugins`' `if (is==null) continue` is **not** taken, and the filter drops all of
it. *"A jar carries a config"* and *"a jar contributes rows"* differ by one, and the oracle
counted the second.

**The ticket's "6 jars with no `plugins.config`" is 5, and the reason is two steps further
down than the question assumed.** `getConfigurationFile` **falls through** to
`autoGenerateConfigFile` (`:947`), which manufactures a config from the jar's own
`_`-bearing class names. A config-less jar does not contribute nothing by default. All five
here yield nothing anyway — four are `-STUB` jars, the fifth is `bigdataviewer_fiji` whose
classes all fail the underscore rule — so `:742`'s `continue` is reached five times, for a
reason ij1's source states and the ticket did not.

## The three arms, and only the middle one sorts

| arm | shape | lines | insert |
| --- | --- | --- | --- |
| 1 (`:768-775`) | `Plugins>Name, "Label", class` | 215 | appended |
| 2 (`:776-782`) | `"Label", class` or bare `Plugins…` | **4** | **sorted** |
| 3 (`:783-792`) | `Menu>Sub, "Label", class` | 178 | appended |

`addSorted` is set by arm 2 alone, immediately before `addPluginItem` and cleared
immediately after — so it is live for exactly one `addItem` call. That makes those four rows
the only jar rows inserted alphabetically and 379 appended, which is why the jar *order* is
what decides the other 379.

Arm 2 also gives `getPluginsSubmenu` its first real caller, and with it the two lines
[#68](https://github.com/aseeber/PyFiji/issues/68) exercised directly and reported as
callerless: `getMenu`'s trailing-`>` strip and its `Plugins`-parent `addItemSorted` arm.

**Nesting goes five levels deep**, not three:
`Plugins>Multiview Reconstruction>Batch Processing>Tools>Cluster`. **No config line carries a
bracket accelerator** — the mechanism supports one (`parse_plugin_item` is shared with the
props rows) and the install's data has none, so no jar row contributes to
`Menus.getShortcuts()`.

## `installMacros` is transcribed and not called

`Menus.installMacros` reads the **plugins** folder, and ij1's scan finds **32** files there
that pass `validMacroName`. Four measured facts decide that PyFiji must not run it:

1. `command-inventory.tsv` has **no `ij.plugin.Macro_Runner` entry anywhere** — not one row
   on Fiji's bar was installed by `installMacro`.
2. **22** of the 32 labels *are* on Fiji's bar at the path `installMacro` would use, every
   one a `script:` row from Fiji's own bridge — same file, same label, different command.
   Those are [#71](https://github.com/aseeber/PyFiji/issues/71)'s.
3. ~~The other **10** are on Fiji's bar nowhere at all.~~ **The other 8, and all eight are
   `.txt`** — a macro extension to ij1 and not a scripting language to SciJava.
   [#71](https://github.com/aseeber/PyFiji/issues/71) corrected this: `Examples/chess_.py`
   and `Examples/downsample_.js` *are* on the bar, as `chess ` and `downsample `, and this
   ticket could not see them because it compared against the label `installMacro` computes
   and SciJava does **not** `.trim()`. So it is 24 present and 8 absent, and the difference
   between 22 and 24 is exactly the two labels ending in a space.
4. So calling it would put 22 rows on with the wrong command and 8 rows Fiji does not have
   — which `tools/command_survey.py --check` fails on by design.

**What suppresses those rows is `Menus.validMacroName`, and #71 found it.**
~~Not established, and this ticket says so rather than guessing.~~
`LegacyExtensions.suppressIJ1ScriptDiscovery` does `insertAtTopOfMethod(ij.Menus, "private
static boolean validMacroName(java.lang.String name, boolean hasUnderscore)", "return
false;")`, so under Fiji the gate this very method consults is unconditionally false and ij1's
macro scan contributes **nothing**. The search that missed it is worth recording: this ticket
looked for the strings `installMacros`, `macroFiles` and `Macro_Runner` and found none, which
was true — **the patch names the gate, not the caller**, and a bytecode search for a patch has
to include the predicates a method calls and not only the method itself.

That also disposes of the residue rather than resolving it: with `installMacros` adding a
transcribed **zero**, `Menus.nMacros = 17` is entirely `installStartupMacroSet`'s, so
`17 − 14 = 3` has nothing to explain and its unchecked operand is not needed. Whether
`MacroInstaller.macroNames` really holds 17 for a file `startup-macros.tsv` records 14
`macro "..."` declarations in is a question about `MacroInstaller` and not about `Menus`. The method and its label rule are transcribed in full
regardless, because #71 has to *differ* from that rule and cannot compare against an absence.

## `NotIj1` arrives, and the axis is the namespace

[ADR 0018](../adr/0018-refusal-classes.md)'s third refusal class, held back until it had rows
so it would not be inert coverage. *"PyFiji does not build `ini.trakem2.New_Project`, which
Fiji answers this row from `TrakEM2_-1.3.8.jar`"* — the class **and the jar's file name, never
the path**, because a refusal gets pasted into an issue and `--ijpath` can put the install
under somebody's home directory.

**The branch is on the entry's namespace, not on the fact that a jar produced the row.** Six
of the 383 name an `ij.*` class — five `ij.plugin.URLOpener` out of `Samples_-2.0.3.jar`, one
`ij.plugin.BrowserLauncher` — and PyFiji already **runs** four of them. Branching on *"a jar
installed this"* would tell a reader four working rows are permanently out of scope.

ij1's own words are not reused, and this is the class where that matters most: `runUserPlugIn`
reports `Plugin or class not found` only `if (className.contains("_"))`, and **50 of the 383
have no underscore** — all four Bio-Formats importers, all five `mpicbg.ij.plugin.*`,
`bdv.ij.BigWarpImagePlusPlugIn`, `fiji.ffmpeg.Importer`. Transcribing that gate would put 50
silent rows on the bar. ADR 0018 §3 has the argument.

## What mutation testing found

12 mutants, **9 killed and 3 survived — and all three survivors are the same finding**: an
ij1 line that cannot change an answer.

- **`install_jar_plugin`'s third `addSorted = false`** (`:800`). `:765` runs at the top of
  every call and nothing reads the flag between the two.
- **`auto_generate_config_file`'s `indexOf("_") > 0`**. A name starting with `_` has
  `indexOf("_") == 0`, and `!startsWith("_")` two conditions later rejects it anyway.
- **`installJarPlugins`' `s.length() >= 3`**. A line that produces a row needs a quote *and*
  a comma, and the shortest such line is `"",` at three characters — so no one- or
  two-character line can be decided by the floor.

Each is transcribed, named as redundant in its docstring, and **not** asserted — which is
`CONTEXT.md`'s thirty-ninth caution, now with three more instances and a pattern: ij1's
folder-scanning code carries redundant guards, and a mutant is the only thing that finds
them.

The other four first-round survivors were real gaps and are closed: the two-character line
had no jar to exercise it, `installMacro`'s `" Macro"` suffix had no second call, and the
`.js`/`.py` three-character strip was tested only on `chess_.py`, whose trailing underscore
makes `[:-3]` and `[:-4]` agree.

## Corrections to earlier tickets

- **[#75](https://github.com/aseeber/PyFiji/issues/75)'s fixture table.** The bare
  `"Label", class` line was described as landing *"in the jar's own submenu"*; it lands in
  `Plugins` itself, because `getSubmenuName` needs the jar one directory **below**
  `plugins/`. And `Fixture_Gamma-0.3.jar` reaching `:742`'s `continue` needs *both* no config
  **and** no class `autoGenerateConfigFile` would accept — a second condition that table did
  not name.
- **[#70](https://github.com/aseeber/PyFiji/issues/70)'s startup-macro finding is half
  overturned.** #70 concluded that `Menus.installStartupMacroSet` cannot find
  `StartupMacros.fiji.ijm` because its `:1610` test is unreachable, and that
  `Toolbar.restoreTools` is therefore what puts those rows on screen. The first half holds
  for unpatched ij1. But the same patcher method that sorts the listing has a sibling,
  `overrideStartupMacrosForFiji`, which rewrites `new File(...)` **inside**
  `installStartupMacroSet` so a `StartupMacros.txt` path becomes `StartupMacros.fiji.ijm`
  when that file exists. So under Fiji **both** paths reach the file, and #70's rows are
  right for a reason it did not have. `Toolbar.restoreTools` still has no caller anywhere in
  `ij/`.
- **[#68](https://github.com/aseeber/PyFiji/issues/68)'s two callerless lines** now have one,
  as that ticket predicted.
- **[#76](https://github.com/aseeber/PyFiji/issues/76) made two of this ticket's sentences
  literal.** *"The branch is on the entry's namespace, not on the fact that a jar produced the
  row"* was true of the prose and not of the code, which read
  `jar is not None and not entry.startswith("ij.")`; the conjunct is gone, and it had been
  mis-filing `Plugins ▸ wrmtrck ▸ wrMTrck ` as `NotBuilt` since this ticket landed. And
  *"no config line carries a bracket accelerator"* turned out to be load-bearing rather than
  incidental: Fiji's bridge re-reads every one of these 96 configs with **its own** regex, in
  which a `[shortcut]` bracket is part of the label, so a bracket anywhere in the install would
  put a second row on the bar. `docs/wayfinder/seven-rows.md`.
