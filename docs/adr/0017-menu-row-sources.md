---
status: accepted
date: 2026-07-30
deciders: aseeber
supersedes:
superseded-by:
---

# 17. PyFiji reads the install for the tree, ships only `IJ_Props.txt`, and names the install with ij1's own `-ijpath`

## Context

[Decide where PyFiji's menu rows come from at run time - the install, or bytes it
ships](https://github.com/aseeber/PyFiji/issues/66) asked whether the menu tree's
inputs are read out of a Fiji install or vendored into PyFiji, and it named five data
sources. [Measure the whole menu tree, separators and
all](https://github.com/aseeber/PyFiji/issues/65) added a sixth and the per-row
generator table the answer is drawn against.

Four facts constrain it, and three were not in the ticket.

**PyFiji cannot read an install today, and not because nobody wrote the reader.**
`prefs.imagej_dir()` is `os.getcwd()` — the repo root, which has no `plugins/`. Fed to
ij1's own `Menus.setupPluginsAndMacrosPaths` (`Menus.java:1000-1058`) that yields
`ImageJPath = pluginsPath = null`, so no jar row, no LUT row and no macro row is built.
That is not a shortfall in the read-live option: **ij1 locates an install by being
launched from inside one and by nothing else**, except the documented `-ijpath` argument
(`ImageJ.java:741-743` → `Prefs.setHomeDir`) and the `plugins.dir` system property.
Every rung of `Prefs.getImageJDir`'s ladder resolves to `user.dir` or to one of those
two overrides.

**`IJ_Props.txt` already has a live-file rung, and its fallback is a copy inside the
running artifact.** `Prefs.load` (`Prefs.java:307-315`) tries
`<imagej dir>/IJ_Props.txt` first and only then
`getResourceAsStream("/IJ_Props.txt")` — the copy shipped inside `ij.jar`. So ij1 itself
answers the vendor-versus-install question for this one source, in that order, and
"vendored" is its *second* rung rather than an alternative to reading the install.

**Reading everything live costs 46 ms, warm cache**, against PyFiji's existing ~209 ms
startup (`PySide6.QtWidgets` 159 ms, `QApplication()` 38 ms, `pyfiji` 12 ms):

| source | cost | yield |
| --- | --- | --- |
| 100 jars in `plugins/` → `plugins.config` | 38.2 ms | 94 have one, 70 KB total |
| `jars/ij-1.54p.jar` → `IJ_Props.txt` | 2.0 ms | 21.8 KB, 472 lines |
| `plugins/` tree listing | 5.7 ms | 151 entries |
| `luts/` · `macros/` listing | 0.2 ms | 36 · 5 |

So affordability is not the axis the decision turns on, and there is nothing to cache.

**Without `IJ_Props.txt` there is barely a menu.** Counting the inventory by
`generator`, what survives with no install data at all is 174 source-authored rows (89
`Menus.java` calls + 85 `Help ▸ Examples`), `Process ▸ Repeat Command`,
`Autorun Examples`, and the 15 `Open Recent` rows out of the preferences file PyFiji
already reads: **191 rows**. That one file is worth **+346**.

## Decision

**Read the install for the tree. Ship exactly one of its inputs — `IJ_Props.txt` — and
ship it as ij1's own fallback rung, not as an alternative to reading.**

### 1. `--ijpath`, transcribed from ij1's own argument

PyFiji gains `--ijpath <path>`, setting the same `ImageJDir` slot rung 2 of
`Prefs.getImageJDir` reads, exactly as `ImageJ.java:741-743` does through
`Prefs.setHomeDir`. The default stays `user.dir`, so a launch that passes nothing
behaves as it does today. #46 already made the preferences reader and
`IJ.getDirectory("imagej")` one function, so the flag moves both notions at once — which
is the whole reason that ticket was a prefactor.

Rung 3, the `plugins.dir` system property, stays a comment for the reason `prefs.py`
already gives: writing it as live code would claim a reachability Python has not got.

### 2. `IJ_Props.txt` is vendored whole, with both of ij1's rungs

All **378 entries**, parsed by the `prefs.parse_properties` reader that already exists,
replacing `menus.IJ_PROPS`'s 76 hand-copied keys. An install's loose
`<imagej dir>/IJ_Props.txt` still wins, because that is `Prefs.load`'s first rung.

This is **not a divergence dressed up as one**. ij1's fallback reads the file out of the
artifact it is running from; PyFiji's wheel *is* that artifact. The same rung, with the
wheel playing ij.jar's part.

Nothing new attaches licence-wise: the repo already commits all 378 entries as
`docs/wayfinder/command-inventory-props.tsv` and 76 of them as live code, and neither
`ij-1.54p.jar` nor the install's ~400-file `licenses/` directory carries an ImageJ 1.x
licence document.

### 3. Everything else is read live, and absent without an install

The 94 `plugins.config` files, the 36 `.lut` files, the `macros/` listing, and
`macros/StartupMacros.fiji.ijm`'s `newMenu` declarations. **No vendored snapshot of any
of them.** Three reasons, in order of weight:

- **The map already rules out copying a snapshot for the tree**, so doing it for the
  tree's *input* would need a stated reason and there isn't one.
- [ADR 0001](0001-fidelity-target.md) already makes the fidelity target a **running**
  Fiji on this machine. Needing an install for the full tree is that target restated,
  not a concession to it.
- These are 93 third-party projects' data, one Fiji version deep, and every one of the
  383 rows names a class the map rules out of scope to build. A snapshot would freeze
  another project's bytes into the wheel to produce rows that refuse.

**The macro file is the sharpest case and it decides the same way.** It is the one
source a *user* edits rather than an install ships — ij1's own `Help...` row in that
popup says so, answering with *"To customize this menu, edit the line that starts with
`var pmCmds`"* — so vendoring it would freeze one person's customisation into PyFiji.
Its rows are parsed from the teammate's own file, and each **refuses by naming the
missing macro interpreter**, which is the Destination's "answer by refusing by name"
applied to a source rather than to a class. Whether PyFiji builds a right-click popup at
all is [The image right-click popup, a surface PyFiji has none
of](https://github.com/aseeber/PyFiji/issues/72)'s question, not this one's.

### 4. With no install, the menu is short — and that is ij1's behaviour, not a refusal

191 rows plus the vendored file's 346 = **537**. PyFiji does not refuse at startup,
because ij1 under `ImageJPath == null` does not: it shows the short menu. Inventing a
failure ij1 has not got would be a divergence in the one direction
[ADR 0005](0005-fiji-window-target.md) does not license.

### 5. Nothing is cached

46 ms against a 209 ms startup. A cache would need an invalidation rule, and an
invalidation rule that is wrong is a menu that disagrees with the install it was read
from — which is the exact failure vendoring was rejected for.

### 6. Three tiers of assertion, because they are three different claims

The row count is now a function of the machine, so one number cannot carry the suite:

- **The vendored floor**, 537 rows, asserted unconditionally on every checkout.
- **The reader**, against a *synthetic* fixture install the repo builds itself — a few
  zips holding known `plugins.config` text, a couple of `.lut` files, a macro file. Exact
  counts against bytes the repo owns, and **no third-party binary committed**.
- **This desktop**, `--ijpath C:\Utility\Fiji.app` reproducing Fiji's own 1065, which
  **skips and says why** when the install is absent — `tools/fixture.py`'s rule, whose
  own argument is that a green tick which measured nothing is worse than a skip.

## Consequences

**PyFiji's menu length is now a property of the launch.** Stated out loud here for the
same reason `prefs.imagej_dir`'s docstring states its consequence: the effect is
invisible until a row someone expected is not there.

**`menus.IJ_PROPS` stops being scaffolding and starts being data.** Its 76 keys carried
per-key comments citing their line in the file — that reading was the value, and it moved
into `menus.py`'s own prose rather than being deleted with the table.

## Three numbers this ADR got wrong, corrected by the ticket that implemented it

[Port Menus for real](https://github.com/aseeber/PyFiji/issues/68) landed the decision and
three counts above are one row-set out. **All three were taken over the inventory's 1065
leaves, which include the right-click popup's 12** — and porting `Menus` does not supply
that surface, because `MacroInstaller` rebuilds it from `macros/StartupMacros.fiji.ijm`
(#65's finding, restated in this ADR's own §3 and then not applied to the arithmetic).

Over the **menu bar** alone, which is what `addMenuBar` builds:

| this ADR says | over the menu bar | why |
| --- | --- | --- |
| props is worth **+346** | **+339** | 7 props rows are popup rows |
| **89** `Menus.java` rows | **86** | 3 source rows are popup rows |
| the floor is **537** | **519** | the two above, 7 more below, and one double-count |

And a fourth correction the generator column cannot make on its own: **7 of those 86
"`Menus.java`" rows are really Fiji's**, filed as source by a *rule* (no props key, class
name starts with `ij.`) rather than by an oracle — `File ▸ Import ▸ N5`,
`File ▸ Open Samples ▸ Tracks for TrackMate (807K)`, `Plugins ▸ Install PlugIn...`, three
under `Plugins ▸ Tracking` and `Plugins ▸ wrmtrck ▸ wrMTrck `. They need an install.

So the honest floor is **519**, which
[#70](https://github.com/aseeber/PyFiji/issues/70) has now reached: 418 + 85
`Help ▸ Examples` rows + `Autorun Examples` + `Open Recent`'s 15.

**520 was one too many, and the arithmetic above is why.** #68 wrote
`339 + 86 - 7 + 1 (Repeat Command)`, and `Process ▸ Repeat Command` is an `addItem` row *in
`Menus.java`* — so it was already inside the 86. `339 + 86 - 7` is **418**, which is exactly
what #68 measured with the team's preferences, so the `+ 1` had nothing left to add. This is
the second correction to the number and both were arithmetic over the same three columns,
which is the argument for reading it off `len()` in a test rather than out of a sentence:
`tests/test_menus.py` asserts 501 with no preferences file, 519 with the team's, and
**501 + 36 + 385 = 922** with the team's install — the LUT rows and, as of
[#69](https://github.com/aseeber/PyFiji/issues/69), the plugin jars' 383 config rows plus the
two loose class files `installUserPlugin` picks up from the same walk. The floor itself does
not move, and that is the point of §6's tiers: with no `plugins/` directory those 385 rows are
**absent**, which is ij1's own `pluginsPath == null` branch.

**And the jar rows arrive in an order that is neither ij1's nor the filesystem's.**
`ij1-patcher` rewrites the `File.list()` call inside `Menus.getPlugins` to sort — so a *read*
of the install is not enough on its own to reproduce Fiji's tree, and reading it the way ij1
reads it would put Bio-Formats' rows at the top of `File ▸ Import` instead of the bottom. That
does not change this ADR's decision — the rows still come from the install rather than from
bytes PyFiji ships — but it adds a rule to it: **what is read must be read the way the
*running* Fiji reads it, patches included.**
`docs/wayfinder/jar-plugins.md` has the evidence and `CONTEXT.md`'s forty-first caution the
generalisation.

Neither number weakens §4: the point stands that a bare launch shows ij1's own short menu
rather than an error, and `tests/test_menus.py` asserts both the count and every row of it.

**§2's read-the-install rung now has three readers, not one.** `luts/*.lut` through
`addLuts`, `macros/StartupMacros.fiji.ijm` through `MacroInstaller`, and the `plugins/` tree
still waiting for #69. The macro file is the one §4 predicted would need care and it needed a
different kind: it is read by `Toolbar.installStartupMacros` rather than by `Menus`, because
`Menus.installStartupMacroSet`'s ladder cannot find a name ending `.fiji.ijm` — see
`docs/wayfinder/menus-generators.md`.

**§6's three tiers are built and all three hold.** Tier 1 is most of `tests/test_menus.py`;
tier 2 exercises rung 1 against a loose file the test writes and confirms #75's committed
install moves no row; tier 3 points at `C:\Utility\Fiji.app` and **skips and says why** when
it is absent. Its finding through #68 was that an install moves **no row**; since
[#70](https://github.com/aseeber/PyFiji/issues/70) it moves **36**, one per `.lut` file, and
`IJ_Props.txt` still comes from the wheel because Fiji keeps it inside `ij-1.54p.jar` rather
than loose beside it. What an install adds now is those 36 plus `macros/`'s five items; the
rest belongs to #69 and #71.

**One thing this ADR does not answer.** The SciJava rows come from neither side: the
install's own annotation indexes carry `menuPath` on none of them (60 index files, 23
plugin entries, measured while charting the map), so they are not derivable live, and
they are not ij1 data to vendor. **The parenthesis is wrong and the clause it supports is
wrong with it** — see the #71 addendum's #170 correction and #199 note below. 220 entries
across 61 index files carry a menu path, all 52 of these classes are among them, and
`tools/scijava_index.py` reads them. What survives is the *decision*, on the order argument
alone: the rows still come from a table. [The 105 rows no ij1 mechanism
generates](https://github.com/aseeber/PyFiji/issues/71) owns that, and this decision
narrows it to "a table, because there is no mechanism" rather than leaving it open.
**There are 103 of them, not 105** — the 105 was the charting estimate and #65's
`generator` column is the measurement. (**106 since
[#170](https://github.com/aseeber/PyFiji/issues/170)**, which re-measured the install and found
three `command:` rows a locally-installed jar had added; read the live figure off
`tools/bridge_rows.py --check`.)

## Addendum, #71: read the install harder, and the SciJava rows still need a table

[#71](https://github.com/aseeber/PyFiji/issues/71) resolved the section above, and it
resolved it **against** the sentence *"a table, because there is no mechanism"* for half the
rows and **for** it on the whole — which is worth spelling out, because the reason changed.

**54 of the 103 are derivable from the install after all**, and the sweep that says the other
49 are not is bigger than the one this ADR cites. The `script:` rows' entries are *paths*, and
every one resolves to a real file under `plugins/`, `plugins/Scripts/` or a jar's own
`scripts/` — so `tools/bridge_rows.py --check --ijpath` regenerates 53 of them from the
directories alone. The `command:` rows are the ones with nothing: **131 annotation index files
and 2418 entries across the whole install, and not one of the 49 classes in any of them**,
against this ADR's *"60 index files, 23 plugin entries"*. The route is deader than measured.

> **CORRECTED BY [#170](https://github.com/aseeber/PyFiji/issues/170): the route is alive, and
> both sweeps were reading nothing.** The bigger sweep matched `{[^{}]*}` — a brace group with
> no nested brace — and a SciJava index entry is `{"class": ..., "values": {...}}`, so every one
> of its 2421 matches was an inner `values` object and **0 carried a `class` key at all**. Its
> assertion was `cm is None or cm.group(1) not in want`, which never once evaluated the second
> half; the two numbers that made it look thorough, 131 files and 2418 entries, were not about
> what it claimed. This ADR's own *"`menuPath` on none of them"* is the same reading at a tenth
> the size.
>
> Read with a JSON parser, `META-INF/json/org.scijava.plugin.Plugin` names **all 52**
> `command:` classes and carries the menu path in two spellings: a flat `menuPath` string on 37
> and a `menu` array of `{label, weight}` objects on 15. Read the jar and entry counts off
> `python tools/scijava_index.py --ijpath <install>`, which owns them — this addendum said *"61
> of the install's 548 jars"* and the live figures are 61 of 531 on the class path, because 548
> was neither the class path nor `rglob`.
>
> **The decision below does not move, and the reason for it does.** *"A table, because there is
> no mechanism"* becomes *"a table, because the mechanism is an instrument rather than a
> source"* — and the order argument in the next paragraph was always the load-bearing half.
> What the correction cost is a blind spot with a price: three of these rows arrived on
> 2026-08-01 and no check reported them for three weeks, because a jar with no `plugins.config`
> is invisible to `install_drift.py` too.

> **BUILT BY [#199](https://github.com/aseeber/PyFiji/issues/199), so the third source is now
> read rather than named as missing**, and one figure above is wrong in a way worth keeping.
> `tools/scijava_index.py` is the reader; `install_drift.py`'s third mechanism names a direction
> per row, and `bridge_rows.py --check --ijpath` covers 105 of its 106 leaves — 53 script rows
> from the install's directories and all 52 command rows from its index — against 53 of 106
> before.
>
> **106 of 106 since [#238](https://github.com/aseeber/PyFiji/issues/238), and this ADR's own
> #76 addendum is why.** That addendum measured a `bytes.find` pre-test against `zipfile` for
> `plugins.config` — 85 ms against 800 ms on an identical answer — and `scijava_index` applied
> it to the annotation index. #238 is the third application: `derive`'s jar root now reads both
> class-path jar roots for **about 240 ms** instead of the 1323 ms that had kept
> `Image ▸ Adjust ▸ Manual Threshold...` out of reach, so the script half reads 54 of 54. The
> pre-test has one live false positive on this install — `plugins/bigwarp_fiji-7.0.7.jar` holds
> a directory member named `bigwarp/scripts/` — and it costs the zip open that disproves it.
>
> **There is no whitespace normalisation, and *"all 52 match once runs of whitespace are
> collapsed"* is the sentence that hid the real finding.** The nine rows that needed collapsing
> were an artifact of the measurement's own `path.replace(">", " > ")` applied to a flat
> `menuPath` that **already** writes `" > "` — `'Window > Console'` became `'Window  >  Console'`
> and read as a disagreement. `org.scijava.MenuPath`'s constant pool carries `split`, `>`,
> `trim` and `PATH_SEPARATOR` = `" > "`, so the rule is SciJava's own and transcribing it lands
> **49 of 52 character for character** with nothing to normalise. TrackMate's genuinely irregular
> `Edit >  Options` is absorbed by `trim` with no special case.
>
> **The residue is 3 rows and it is ij1's flat command table, not drift.** `File ▸ Import ▸
> Image... ` and the two `File ▸ Export` rows carry a disambiguating trailing space, because
> `Menus.getCommands()` is keyed by exact menu text and `Image...` is already `File ▸ New`'s.
> The annotation is the *input* to that mechanism and cannot carry its output, so those three
> are a named population (`scijava_index.DISAMBIGUATED`) rather than a `strip()` — trimming
> would merge five distinct commands into two, which is `command-inventory.md`'s own trap.
>
> **And §3's *"read the way the running Fiji reads it"* rule takes the index too.** The class
> path is `jars/` + `plugins/`, which is #76's population below, and the index declares **220**
> classes over it against the 52 the bridge draws: 81 sit at a path an ij1 row already owns and
> 87 are suppressed entirely. So a *drift* diff is scoped to `plugins/` — where all 15 declared
> classes are measured rows, exactly — and an unscoped one would report 168 phantom gains every
> run.

**But the rows still come from a committed table, and the reason is order rather than
derivability.** Of the 20 bridge blocks holding two or more rows, 16 are in `String.compareTo`
order and 4 are not. A live read would get 54 labels right and put them in wrong places, which
is worse than a table because it would look generated. So the derivation became the
**instrument** instead of the source — and that is the better outcome for §"one thing this
does not answer", because it is the only check that can see the state where the table and
PyFiji agree while both disagree with the install.

**A fourth source arrives, and it is a directory ij1 never lists.** `ij1-patcher`'s
`addExtraPlugins` appends `IJ._hooks.handleExtraPluginJars()` to `Menus.jarFiles`, so a
`plugins.config` inside `jars/` reaches ij1's own `installJarPlugin`. Five rows on the team's
install. This ADR's rule from #69 — *"what is read must be read the way the running Fiji reads
it, patches included"* — now covers **which directories** and not only which order, and the
five rows are their own ticket rather than absorbed here.

**Tier 3's contribution grows again**: 36 LUT rows and five macro items through #70, 385 jar
rows through #69, and 102 bridge rows through #71 — **1024 leaves** on the team's install
against the vendored floor's 501. Tier 2, the committed synthetic install, is where the bridge
first shows a row it must *not* invent: it has a `plugins/` folder, so the gate opens, but not
the jars whose submenus 20-odd of these rows hang from, and §4's rule makes those simply
absent.

## Addendum, #76: the fourth source was not a directory, and reading the class path costs 123 ms

[The seven rows that are neither ij1's nor the bridge's](https://github.com/aseeber/PyFiji/issues/76)
**overturns the paragraph above.** `addExtraPlugins`' loop is real and it is **inert on the
team's install**: `command-inventory-env.tsv` records `Menus.jarFiles size` as **100**, which
is exactly what `plugins/` yields on its own, the base `LegacyHooks` reads `ij1.plugin.dirs`
and otherwise `$HOME/.plugins`, nothing overrides it, and that directory does not exist. So
there is no fourth *directory* and the rule this ADR gained from #69 was not the one under
test.

**The fourth source is the class path, and its reader is `imagej-legacy`.**
`net.imagej.legacy.DefaultLegacyHooks.addMenuItem` waits until ij1 reports `File>Quit` — ij1's
deliberate last row — and then reads `ClassLoader.getResources("plugins.config")`, handing each
line to `IJ1Helper.addCommand`. Two more mechanisms follow from
`sc.fiji.compat.MenuRefresher`, which `runAfterRefreshMenus` calls. All three are read off
bytecode in `docs/wayfinder/seven-rows.md`; `pyfiji.fiji_hooks` carries them.

**Two consequences for this ADR.**

**1. §2's rule widens again, and this time to a *question* rather than a directory.** *"What
is read must be read the way the running Fiji reads it"* now includes **who reads it**: the
same 96 `plugins.config` files are parsed by ij1's `parse_plugin_item` and by the bridge's own
regex, which disagree about a `[shortcut]` bracket and about whether a nested entry counts.
Both readings are Fiji's, so PyFiji runs both — including where they produce a duplicate row,
which they do on #75's fixture and on no jar in the install.

**2. The 46 ms budget in §5 stands, and the class path is not inside it.** Measured warm,
best of three, on the team's install:

| | jars | scan | configs read | total |
| --- | --- | --- | --- | --- |
| `menus.add_menu_bar()`, the whole tree | — | — | — | **46 ms** |
| `jars/` | 445 | 69 ms | 3 ms (2 configs) | 72 ms |
| `plugins/` | 101 | 17 ms | 34 ms (94 configs) | 51 ms |
| the class path, both roots | 546 | 85 ms | 38 ms (96 configs) | **123 ms** |

So reading the class path costs **2.7× the whole rest of the tree**, and it is accepted rather
than optimised away, for three reasons. **Fiji pays nothing for it** — its class loader already
holds every jar open — so this is a cost of not being a JVM and not a cost of fidelity.
**Nothing is cached**, which §5 already decided: a cache would have to be invalidated by
`Help ▸ Update...` and nothing can watch that. And **the alternative is seven missing rows**,
which the Destination does not allow.

Two shapes were rejected on measurement. Opening every jar with `zipfile` is **800 ms** for
`jars/` alone, because it builds an object per entry; walking the central directory's records
in Python is **178 ms**; a `bytes.find` pre-test before walking any record is **85 ms**, on the
identical answer. And **sweeping only `jars/` would save 51 of the 123 ms and cost the check**:
the `plugins/` half contributes no row here, and it is the only thing that verifies the two
readers agree about every label the install declares. A sweep restricted to where the rows
turned out to be is the hand-picked list #76 was asked to avoid.

**Tier 3's contribution is complete**: every leaf and every row of
`command-inventory.tsv` on the team's install, against the vendored floor's 501. **The two
figures here read 1066 and 1274 until [#170](https://github.com/aseeber/PyFiji/issues/170)**,
whose launch found four rows the walk predated; they are `LEAVES_WITH_TEAM_PREFS`' and
`ROWS_WITH_INSTALL`' business rather than this ADR's, and
[#241](https://github.com/aseeber/PyFiji/issues/241) deleted them here for that reason. The
completeness is the claim and it is unchanged.

## Addendum, #109: a fourth mechanism, and it removes rather than adds

[Find Commands... keeps ij1's Ctrl+L where Fiji drops
it](https://github.com/aseeber/PyFiji/issues/109) adds
`net.imagej.legacy.search.SearchBarHacker` to `pyfiji.fiji_hooks`. It is the first of the four
that **takes something away** — `Plugins ▸ Utilities ▸ Find Commands...`' `Ctrl+L`, plus an
overwrite of key 76 in `Menus.getShortcuts()`. `docs/wayfinder/fiji-vs-imagej1.md` §6a has the
disassembly.

**Three things for this ADR, and none of them is a cost.**

**1. §4's per-mechanism gate now has a fourth entry, and gating is what keeps tier 1 honest.**
The class ships in `jars/imagej-legacy-1.2.0.jar`, so a bare checkout keeps ij1's accelerator
and a 56-entry shortcut table — correctly, because that is what an ImageJ1 without the legacy
bridge draws. The two tables PyFiji is asserted against therefore differ *by tier*, and
`tools/command_survey.py` says so in the report rather than asserting it: see
`GATED_WITHOUT_AN_INSTALL`, which exists because this is the one gated mechanism that edits a
row instead of adding one, so a shut gate shows up as a **mismatch** rather than as a missing
row.

**2. The 123 ms above does not move.** The gate is a fourth entry in `WANTED_CLASSES`, checked
in the same single pass over the same 546 jars, and `null_shortcut` is a label search over one
submenu. Measured warm, best of three: the class-path scan is unchanged at **90 ms** and
`add_menu_bar()` at **47 ms**, and `add_search_bar` itself is **0.006 ms** — four orders of
magnitude under the tree it edits, because it walks nine top-level menus and one submenu's
items and stops. So the fourth source is free, which is worth recording because §5's budget
argument was the reason #76 needed an addendum at all.

**3. §2's rule takes one more clause: *"read the way Fiji reads it"* includes reading what Fiji
**un**-writes.** An absent attribute measures as absent whichever way it got there, so a tier-3
comparison cannot distinguish *"never set"* from *"set and then cleared"* — and the two need
different ports. `CONTEXT.md`'s fifty-second caution is the general form.

## Addendum, Wave 63: §5's objection is answered by the cache key, not by dropping the cache

§5 rejected a cache because *"an invalidation rule that is wrong is a menu that disagrees with
the install it was read from."* Wave 63 caches each jar's answer in `src/pyfiji/fiji_hooks.py`,
and the rule that makes that safe is the key: `(path, mtime_ns, size)`, read from the file's
stat on every lookup. A jar rewritten in place changes its `mtime_ns` or its `size`, so the old
answer stops matching and the jar is read again, and a jar that cannot be stat'ed is never
cached. Two limits are stated rather than assumed away. The key is the jar's stat, not its
bytes, so an edit that leaves both the size and the modification time unchanged would still
return the old answer; `clear_caches()` is the forced re-read for that case and for tests. And
the cache is bounded: it clears itself whole when it reaches its cap, so it cannot grow with
the install.

Every hit returns a fresh container, so a caller that mutates its answer cannot poison the next
menu build. The directory walk that decides which jars to ask is not cached; only the per-jar
answer is. §5's uncached cost still stands as the reference for the path that has no hit, and
this addendum does not restate a timing for it.
