# The seven rows were three mechanisms, and none of them the one three tickets named

Findings from [The seven rows that are neither ij1's nor the bridge's, five of them from a
plugins.config in jars/](https://github.com/aseeber/PyFiji/issues/76), on map
[Milestone 3: every menu Fiji has, on screen and answering](https://github.com/aseeber/PyFiji/issues/64).

| | before | after |
| --- | --- | --- |
| rows of `command-inventory.tsv` PyFiji shows | 1267 of 1274 | **1274 of 1274** |
| leaves with the team's install | 1059 | **1066** |
| `MISSING_ROW_RATCHET` | 7 | **0** |
| `Menus.getShortcuts()` entries PyFiji draws | 56 of 57 | **57 of 57** |
| popups matching Fiji row rect for row rect (`menutree.py --check`) | 105 of 111 | **111 of 111** |
| rows a click reaches with nothing at all | 1 | 1 |
| refusal classes with rows behind them | 3 | 3 |

`tools/menutree.py --check --ijpath` exits **0** for the first time — its five named
popups were these five, and **three** of them disagreed on a measured *width* as well as a
row count — which is the sharper check, because a row built into the wrong menu or with the
wrong label would land the count and miss the width.

## The mechanism this ticket was told to build does not run on this install

#68, #71 and this ticket's own body all recorded the five `jars/` rows as arriving through
`ij1-patcher`'s **`LegacyExtensions.addExtraPlugins`**, whose injected loop appends
`ij.IJ._hooks.handleExtraPluginJars()` to the Vector `installJarPlugins` walks. The loop is
real — the javassist source is a string constant in
`net/imagej/patcher/LegacyExtensions.class`:

    for (java.util.Iterator iter = ij.IJ._hooks.handleExtraPluginJars().iterator();
         iter.hasNext(); ) {
        java.io.File file = (java.io.File)iter.next();
        if (jarFiles == null) jarFiles = new java.util.Vector();
        jarFiles.addElement(file.getAbsolutePath());
        _extraJars.add(file.getAbsolutePath());
    }

**And it returns nothing here.** Three readings say so and none of them needs a launch:

- `command-inventory-env.tsv` records **`Menus.jarFiles size` = 100**, and
  `menus.get_plugins()` against `C:\Utility\Fiji.app` fills `_jar_files` with exactly
  **100** jars, every one under `plugins/`. An extra jar would make it 101 or more.
- the base `LegacyHooks.handleExtraPluginJars` reads the `ij1.plugin.dirs` system property
  and otherwise `$HOME/.plugins`. **No class in the install overrides it** — a sweep of all
  546 jars for the method name finds it only in `ij1-patcher-1.2.6.jar` itself — and
  `~/.plugins` does not exist.
- if the five rows had come through `installJarPlugin`, `Menus.menuEntry2jarFile` would name
  their jar. **The inventory's `jar` column is empty for exactly these five**, and
  `getJarFileForMenuEntry` is non-null for exactly the 384 rows a `plugins/` config
  installed. That empty column is the observable that unpicked the whole account: it had
  been in the measurement since #65, saying that whatever built these rows was not
  `installJarPlugin`.

The lesson is `CONTEXT.md`'s forty-ninth: **a patch that would explain a row is not
evidence that it did.** The reading was correct about the code and wrong about the machine,
and the number that would have said so — `Menus.jarFiles size` — was already committed.

## What does build them, read off three class files

### 1. `net.imagej.legacy.DefaultLegacyHooks.addMenuItem` — the five `jars/` rows

The patcher tells the hooks about every row ij1 adds. The override in
`imagej-legacy-1.2.0.jar` waits for one of them:

    @Override public void addMenuItem(String menuPath, String command) {
        super.addMenuItem(menuPath, command);
        if ("File>Quit".equals(menuPath)) {
            Pattern pattern = Pattern.compile("^\\s*([^,]*),\\s*\"([^\"]*)\",\\s*([^\\s]*(\\(.*\\))?)\\s*");
            ClassLoader cl = Context.getClassLoader();
            Enumeration<URL> pluginsConfigs = cl.getResources("plugins.config");
            while (pluginsConfigs.hasMoreElements()) { …
                if (line.startsWith("#")) continue;
                Matcher m = pattern.matcher(line);
                if (!m.matches()) continue;
                helper.addCommand(m.group(1), m.group(2), m.group(3)); }
        }
    }

**`File ▸ Quit` is the signal because ij1 adds it last on purpose.** `Menus.java:265-267`
carries the comment *"make sure Quit is the last item in the File menu"* and the statement
sits after `installPlugins()`, so the hook fires against a finished tree. That is why every
one of the five rows sits immediately after the last jar row of its submenu and before the
separator Fiji's own bridge puts in front of its `command:`/`script:` block — measured, and
now asserted by neighbour rather than by index.

`IJ1Helper.addCommand` is four statements, all by reflection:

    if (getCommands().containsKey(label)) return;
    getCommands().put(label, className);
    Menu menu = (Menu) Menus.getMenu(menuPath);
    Menus.nPlugins = Menus.nPlugins + 1;
    Menus.addItem(menu, label, 0, false);

Three of them are load-bearing. **`containsKey` is what makes the sweep safe over the whole
class path**: 94 of the install's 96 root configs belong to `plugins/` jars whose lines ij1
has already installed, so every label is claimed and every line skipped. **`getMenu`
creates**, so a config naming a submenu nothing else declares brings it into being. And
**`addItem(…, 0, false)`** is a literal zero, which is why none of the five carries an
accelerator and why the shortcut table stayed at 56 until mechanism 3 landed the 57th.

**Two grammars over the same files, and they disagree in two ways.** ij1 reads a config line
with `parse_plugin_item`; the bridge reads it with that regex.

- `ClassLoader.getResources` answers for a resource **name**, so only an entry at the jar's
  root counts. `Menus.getConfigurationFile` uses `endsWith("plugins.config")` and so takes
  one at any depth. `CONTEXT.md`'s forty-third caution again: a data file's grammar belongs
  to its reader.
- **a `[shortcut]` bracket is part of the label to the bridge and not to ij1.** So a
  `plugins.config` line like `Plugins>X, "Label[Q]", x.Y` puts *two* rows on Fiji's bar —
  `Label` from ij1 and `Label[Q]` from the bridge. No line in the install's 96 configs
  carries a bracket, so nobody has seen it; #75's synthetic fixture has one deliberately,
  and PyFiji reproduces the duplicate because Fiji does.
- a **pathless** line (`"Label", class` — `installJarPlugin`'s middle arm, the only one that
  sorts) does not match the regex at all, so those rows are ij1's alone. Four of the
  install's 397 lines.

### 2. `sc.fiji.compat.MenuRefresher.overrideCommands` — `Install PlugIn...`, and two overrides

    if (!commands.containsKey("Install PlugIn...")) {
        commands.put("Install PlugIn...", "sc.fiji.compat.PlugInInstaller");
        Menu plugins = FijiTools.getMenu("Plugins");
        for (int i = 0; i < plugins.getItemCount(); i++)
            if (plugins.getItem(i).getLabel().equals("-")) {
                plugins.insert("Install PlugIn...", i);
                plugins.getItem(i).addActionListener(IJ.getInstance());
                break;
            }
    }
    commands.put("Compile and Run...", "sc.fiji.compat.Compile_and_Run");
    commands.put("Memory & Threads...", "sc.fiji.compat.Memory");
    Prefs.set("bioformats.upgradeCheck", false);

#76's body called this row *"declared nowhere at all"* after searching all 576 jars'
`plugins.config` files. It is declared in **Java**, in `jars/fiji-2.14.0.jar`, and the
string search that finds it is the same one — widened from config entries to every entry.

**The position is a search for the first separator**, which is why the row is at index 6 on
the team's install and holds wherever an install's own plugins land: everything they add
sits *below* that separator, because ij1 puts it in front of the first user plugin. A
`Plugins` menu with no separator at all — a bare checkout, before any install — leaves the
command in the table and no row on screen, because the `break` is inside the `if`.

**The two other `put`s were already measured and nobody had connected them.**
`IJ_Props.txt` declares `plug-in05=Compile and Run...,ij.plugin.Compiler` and
`options10=Memory & Threads...,ij.plugin.Memory`; `command-inventory.tsv`'s `entry` column
— the running instance's own table — holds `sc.fiji.compat.Compile_and_Run` and
`sc.fiji.compat.Memory`. Both facts have been committed since #65. They are this method's,
and porting the insert without them would be half a method: two rows would refuse in ij1's
name where Fiji answers in its own.

### 3. `fiji.Main.installRecentCommands` — `*recent commands`, and its `Ctrl+9`

`MenuRefresher.run()` is `overrideCommands(); Main.installRecentCommands();`, and the second
is one statement: `FijiTools.runPlugInGently("fiji.util.Recent_Commands", "install")`. That
plugin's `"install"` arm, read off `plugins/Fiji_Plugins-3.1.3.jar`, calls **ij1's own**

    Menus.installPlugin("fiji.util.Recent_Commands", 'h', "*recent commands", "9",
                        IJ.getInstance());

So the row, the key code and the `+200` shift encoding are all `Menus.java:1479-1526`, and
the only Fiji part is the call. `Menus.installPlugin` is transcribed for the first time
here, with `commandInUse`, `validShortcut` and `shortcutInUse`.

**And `installPlugin`'s last statement explains the preferences line three tickets read
backwards.** `:1524` is
`pluginsPrefs.addElement(menuCode+",\""+command+shortcut+"\","+plugin)`, which
`Menus.savePlugins` writes to `IJ_Prefs.txt` at shutdown. The team's `plugin03` reads
`h,"*recent commands[9]",fiji.util.Recent_Commands` — **that is this call's receipt, not its
cause.** #68 read it as the row's source, #76 as *"a class the preferences reader cannot
resolve"*. Both are true about the preferences reader and neither explains the row:
`installPlugins`' `:621` `found` test fails for `fiji.util.Recent_Commands` on the full
install as well as on an empty one, because the class is in a jar rather than a loose
`.class` file — computed with PyFiji's own `get_plugins()`, whose stripped list here is
`['Stack_Deflicker', 'wrMTrck_']`. The row would be on a fresh machine with no `plugin03`
at all.

`CONTEXT.md`'s fiftieth caution: **a value ij1 writes back is evidence of what already
happened, not of what makes it happen.** The thirteenth caution said a preferences value can
be an artifact of ij1's own save rather than a setting anyone chose; this is the same trap
one level up, where the artifact was read as a mechanism.

## The cost, and the two-stage scan that made it payable

`getResources` is nearly free in Fiji: the class loader already holds every jar open for
class loading. PyFiji has no class loader, so the same question is a file open per jar over
**546** of them. Measured warm, three runs, best of:

| | jars, count | scan | configs read | total |
| --- | --- | --- | --- | --- |
| `jars/` | 445 | 69 ms | 3 ms (2 configs) | **72 ms** |
| `plugins/` | 101 | 17 ms | 34 ms (94 configs) | **51 ms** |
| both | 546 | 85 ms | 38 ms (96 configs) | **123 ms** |

against `menus.add_menu_bar()` at **46 ms** — which is ADR 0017's budget for the whole tree
to the millisecond. So the sweep roughly triples the read, and ADR 0017 gains an addendum
saying so rather than a number quietly going stale.

**Two earlier shapes cost 6× and 1.5× more for the same answer.** `zipfile.ZipFile` builds a
`ZipInfo` per entry, so opening all of `jars/` with it is **800 ms**; walking the central
directory's records in Python without that is **178 ms**; a `bytes.find` pre-test over the
directory before walking any records is **85 ms**. All three return the identical set — the
same 2 jars in `jars/`, the same 94 in `plugins/` — because a directory that does not
*contain* a name cannot hold it as one.

**The `plugins/` half contributes no row on this install and is swept anyway**, at 51 ms of
the 123. It is what makes *"nothing invented"* a measurement rather than an assumption: it
is the only thing that checks ij1's reader and the bridge's reader agree about every label
the install declares. Dropping it would be the hand-picked jar list this ticket was asked
to avoid.

## What else moved

**`NotIj1`'s test was the jar and should have been the namespace.** #69 wrote
`jar is not None and not entry.startswith("ij.")` while `jar-plugins.md` said *"the branch
is on the entry's namespace, not on the fact that a jar produced the row"* — true then,
because a `plugins.config` was the only way a non-`ij.` class reached the table. This ticket
made it false three times over, and it turned out to have been false all along for
**`Plugins ▸ wrmtrck ▸ wrMTrck `**, a loose-class row that was refusing as `NotBuilt` and so
promising a ticket that will never come. ADR 0018 §2's own words settle it: `NotBuilt` is
*"wait for a ticket"*. The partition moves `366 NotBuilt / 435 NotIj1` where #74 measured
`368 / 427`.

**One of the seven runs.** `File ▸ Open Samples ▸ Tracks for TrackMate (807K)` is
`ij.plugin.URLOpener("http://fiji.sc/samples/FakeTracks.tif")` — an `ij.` class PyFiji has,
reached through the same `("arg")` parse the submenu's other 30 rows take. `--check`'s run
count went 56 → 57 for a row nobody had to build.

## What mutation testing found

ADR 0014 keeps the pass **per batch** over the shared plumbing, and this was the batch: a
central-directory reader, a third-party regex, an insert-before-the-first-separator rule, and
ij1's `installPlugin` with its four guards. **38 mutants over four rounds. 28 killed by the
suite as it stood; 10 survived, and 8 of those were gaps now closed. Two survive by
construction and one more was verified by hand rather than automated.**

**The eight gaps, and every one of them is a boundary or a shape the install has not got.**

| mutant | what nothing had exercised |
| --- | --- |
| `"([^"]*)"` → `"(.*)"` | a line with **two** quoted fields; greedy backtracking gives the same answer on every line with one, and the install has no line with two |
| `fullmatch` → `match` | a line with words *after* the class, driven through the sweep rather than through the pattern alone |
| `265 <=` → `266 <=` | code **265** exactly, which is `"A"` — and `Edit ▸ Selection ▸ Select None` holds it on a bare tree, so `shortcut_in_use` refused the install and the bound went untested |
| `-= 200` → `-= 100` | the shifted arm of `installPlugin` at all: its one caller on any install is `*recent commands` with `"9"` |
| `112 <=` → `113 <=` | `F1` itself; the first test used `F5`, well inside the range |
| `startswith("F") and len in (2, 3)` → `startswith("F")` | `"F1234"`; `"zz"` fails on the `F` and `"F13"` passes both |
| `command == ""` arm dropped | ij1's own uninstall shape, which nothing calls |
| `if not entry.startswith("ij.")` → `if True:` | **the refusal *split*.** The partition asserted its total, and turning every `NotBuilt` row into a `NotIj1` one keeps each row in exactly one bucket |

That last one is the method finding and it is ADR 0018's own point turned back on the test:
`NotBuilt` and `NotIj1` make different **promises**, so a partition that only checks its sum
is checking that every row was classified and not that it was classified *right*. The fix is
one line per bucket at tier 1.

**Two survive because they cannot change an answer, which is #74's rule and not an excuse.**

- **`buf.rfind` → `buf.find`** for the End Of Central Directory signature. A signature can
  occur twice — the record's own comment is arbitrary bytes — but the reader **validates the
  comment length**, so a false candidate falls through to `zipfile` either way. Constructing
  the distinguishing case showed something worth recording: a jar whose comment contains the
  signature is misread by **`zipfile` too**, which returns an empty namelist for it. There is
  no correct reader here to compare against, so the mutation is inert on every jar either
  reader can open. The validation is new and is what makes that true; without it the mutant
  would have been a real defect nobody could see.
- **the `bytes.find` pre-test skipping nothing** (`elif any(...)` → `elif True:`). A pure
  optimisation, so the mutant *is* the answer, 3× slower. It survives by definition and its
  survival is the evidence that the two-stage scan cannot change what the exact walk finds.

**And one mutant kills the harness rather than being killed by it.** Replacing
`override_commands`' `break` with `continue` makes the loop insert into the list it is
enumerating, so it never terminates — killed by non-termination, verified by hand. It cannot
live in the table because `subprocess.run(timeout=)` on Windows kills the shell and not the
orphaned pytest grandchild, so `communicate()` then blocks forever: the first attempt sat on
it for 1366 s and took two concurrent runs down with it, leaving `menus.py` mutated on disk.

**That is the process finding, and it is worth more than the mutant.** Three copies of the
script were alive at once — a background launcher plus a venv shim that re-execs — and they
interleaved their mutate/restore pairs. pytest then failed at *collection* on half-written
files, which reads as `killed` in one second and is indistinguishable from a real kill in the
exit code alone. Every verdict from that run had to be thrown away, and the restore that
should have been guaranteed by a `finally` was not, because the process was killed inside it.
The runner now takes a lock, verifies the restore, bounds each run, and reports a collection
error as *not a verdict*. `CONTEXT.md`'s fifty-first caution.

## What this ticket did not close

- **`Process ▸ Repeat Command`** — still the one silent row, still `SILENT_ROW_RATCHET`'s 1,
  and still needing a mechanism rather than a row.
- **`Find Commands...`' accelerator** — [#109](https://github.com/aseeber/PyFiji/issues/109),
  the one row where PyFiji is faithful to ij1 and Fiji is not.
- **`Plugins`' drop-down placement** — [#108](https://github.com/aseeber/PyFiji/issues/108),
  untouched, and now the only thing `menutree.py` has left to disagree about.
- **the ROI popup** — [#104](https://github.com/aseeber/PyFiji/issues/104), a third surface
  in no inventory here; #74's scope decision stands unchanged.
