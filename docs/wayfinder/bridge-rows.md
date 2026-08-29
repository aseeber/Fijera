# The 106 rows Fiji's legacy bridge adds

Findings from [The 103 rows no ij1 mechanism generates, as a measured table that says
so](https://github.com/aseeber/PyFiji/issues/71), on
[map #64](https://github.com/aseeber/PyFiji/issues/64). **The title's 103 is #71's own
count and the table holds 106**, re-measured by
[#170](https://github.com/aseeber/PyFiji/issues/170): three `command:` rows and a
`Plugins ▸ smFRET` submenu arrived with a jar installed on 2026-08-01, ten hours after the
walk. Read the live figures off `tools/bridge_rows.py --check`, which owns them; the
counts in this document are #71's day unless a sentence says otherwise.

**923 leaves become 1028** on the team's install. The rows travel as
`src/pyfiji/fiji_bridge_rows.tsv`, 143 lines carrying 106 rows, 24 separators and 13
submenu titles; `pyfiji/fiji_bridge.py` reads it and `tools/bridge_rows.py --check` keeps
it honest in two directions.

**And #170 found what the second direction was missing.** The `command:` half was said to
have no install-side oracle at all — this document's own *"the `command:` rows are the ones
with nothing"* — and the sweep behind that claim matched `{[^{}]*}` over nested JSON, so 0
of its 2421 matches carried a `class` key and its assertion never ran. Read with a parser,
`META-INF/json/org.scijava.plugin.Plugin` names all 52 `command:` classes and their menu
paths. That is why three rows sat unreported for three weeks, and it is
[#199](https://github.com/aseeber/PyFiji/issues/199).

## The ticket's premise was half wrong, and the half that held is about order

The ticket said these rows can only be measured because *"there is nothing to transcribe
and, measured in the charting session, nothing to derive either"*. Both halves moved.

**54 of the 103 are derivable, label and path both.** They are the `script:` rows, whose
entry is a path, and every one of those paths resolves to a real file:

| where | rows | menu path |
| --- | --- | --- |
| `plugins/<Dir>/<Name>.ext` | 38 | `Plugins > <Dir> > <label>` |
| `plugins/Scripts/<A>/<B>/<Name>.ext` | 15 | `<A> > <B> > <label>` |
| `plugins/Correct_3D_Drift-1.0.6.jar!/scripts/<A>/<B>/<Name>.ext` | 1 | `<A> > <B> > <label>` |
| `jars/imagej-legacy-1.2.0.jar!/scripts/<A>/<B>/<Name>.ext` | 1 | `<A> > <B> > <label>` |

with `_` → space on **every** path component and the real extension stripped. The rule is
exact on all 54.

**The 49 `command:` rows are derivable from nothing**, and the sweep that says so is
larger than the one the map recorded. The charting session found *"60 index files, 23
plugin entries, `menuPath` on none of them"*; the whole install holds **131 annotation
index files and 2418 entries**, and **not one of the 49 classes appears in any of them**.
So the route the map called measurably dead is deader than measured, on a sweep 100×
bigger, and `tests/test_bridge_rows.py` walks all 576 jars to keep saying so.

**But the rows come from the table anyway, including the 54, because the order is not
derivable.** Within a submenu the bridge's block is a contiguous suffix, and of the 20
blocks holding two or more rows, **16 are in `String.compareTo` order and 4 are not**:

- `Edit ▸ Options` — `Look and Feel...` before `ImageJ2...`
- `Plugins ▸ Utilities` — `Find Ops...` before `Create Desktop Icon`
- `File ▸ Import` — `Image... ` before `BigDataViewer...`
- `Plugins ▸ Sandbox` — `Mandelbrot Set` before `Dialog Prompt Demo`

Four counterexamples kill an ordering rule. A generator that got 54 labels right and put
them in the wrong places would be **worse** than a table, because it would look generated.
So the derivation is not the source of the rows — it is the instrument that checks them,
which is the better job for it and the one thing that can see the state the ticket named as
interesting: *the table and PyFiji agreeing with each other while both disagree with the
install.* `tools/bridge_rows.py --check --ijpath <install>` is that check, and it reports
**all 54**.

It reported 53 until [#238](https://github.com/aseeber/PyFiji/issues/238). The 54th lives
inside `jars/imagej-legacy-1.2.0.jar` and was excluded by a measured trade — *1323 ms to
sweep all 576 jars against 13 ms for the two directory roots, for one row* — and **the trade
was real, the price was not the question's.** 1323 ms is what `zipfile` costs, because it
builds an object per entry of every archive; reading each jar's raw bytes and testing for the
literal `scripts/` before opening any of them answers the same question over both class-path
jar roots in **about 240 ms**, of which the confirming zip opens are 2 ms. The same trick had
already been measured twice on this repo — ADR 0017's #76 addendum for `plugins.config`, and
`tools/scijava_index.py::index_jars` for the annotation index — so this is its third
application and the first one to retire an exemption rather than avoid creating one.
`bridge_rows.py --jar-sweep --ijpath <install>` re-takes the measurement, which is what a
timing gets instead of an oracle.

The trade's own cost is one false positive, and it is a real jar:
`plugins/bigwarp_fiji-7.0.7.jar` holds a directory member named `bigwarp/scripts/`, whose
bytes answer a substring test and whose name is not a prefix match. Three candidates, two
carrying, one disproved — and the zip opens that confirm all three are 2 ms of the walk, so
the false positive costs less than the measurement can resolve.

## Two differences from `Menus.installMacro`, both load-bearing

[#69](https://github.com/aseeber/PyFiji/issues/69) transcribed `Menus.installMacro`
(`:685-692`) and observed that it computes the label 22 of these rows carry. It is not the
same rule, and either difference alone puts wrong labels on the bar:

- **the real extension, not fixed arithmetic.** ij1 takes three characters off a `.js`/`.py`
  and four off anything else. That is wrong for `.rb` (`Blobs Demo in Rub`) and for
  `.java` (`Stack Deflicker.`).
- **no trim.** `Spirals_.ijm` is **`Spirals `** on Fiji's bar, `chess_.py` is **`chess `**
  and `downsample_.js` is **`downsample `**.

That trailing space corrects one of #69's four facts. #69 reported `Examples/chess_.py` and
`Examples/downsample_.js` as *"on Fiji's bar nowhere"* and wondered what excluded them —
**nothing does.** Both are on the bar, as `chess ` and `downsample `, and #69 was looking
for the trimmed label. The 32 files ij1's `plugins/` scan finds give **24** rows on Fiji's
bar, not 22, and the 8 that are absent are all `.txt`.

## What suppresses the macro rows: `Menus.validMacroName` returns false

**#69's one open question is closed**, by the technique #69 established — reading
`ij1-patcher`'s bytecode rather than inferring. `LegacyExtensions` has a method whose name
is the answer:

```
net.imagej.patcher.LegacyExtensions.suppressIJ1ScriptDiscovery @9 ->
  insertAtTopOfMethod(ij.Menus,
    "private static boolean validMacroName(java.lang.String name, boolean hasUnderscore)",
    "return false;")
```

**Under Fiji, `Menus.validMacroName` is unconditionally false.** It is the gate
`installMacros`, `installSubdirectorMacros` and `checkSubdirectory` all consult, so ij1's
own macro scan contributes **zero** rows and SciJava's script service claims the same files
itself. So:

- `menus.install_macros` being *transcribed and not called* is no longer a divergence
  PyFiji justifies on four measurements — it is **what the patch does**, and PyFiji can
  cite it. Same shape as `_listing`'s sort.
- **the `17 − 14 = 3` residue is gone.** `Menus.nMacros` is 17 and `installMacros` adds
  nothing to it, so the whole 17 comes from `installStartupMacroSet`. #69 recorded that
  arithmetic as resting on an unchecked operand; the operand is not needed, because the
  subtrahend is a transcribed zero. Whether `MacroInstaller.macroNames` really holds 17 for
  a file `docs/wayfinder/startup-macros.tsv` records 14 `macro "..."` declarations in is a
  question about `MacroInstaller`, not about `Menus`, and it stays open with a smaller scope.

**This is the third patcher rewrite of `Menus` this map has found**, after `getPlugins`'
sort (#69) and `installStartupMacroSet`'s path (#69's correction to #70). See
`fiji-vs-imagej1.md`.

## Seven rows the map filed as `Menus.java`'s are neither ij1's nor the bridge's

[#68](https://github.com/aseeber/PyFiji/issues/68) found seven rows over-attributed to
`generator=ij1-source` — the residue generator, filed by a *rule* — and asked whoever got
here to check whether they were the bridge's. **They are not, and the split is not the one
#68 guessed.** #68 said *"five of the seven are #69's jars"*; exactly **one** is
(`Plugins ▸ wrmtrck ▸ wrMTrck `, and via a loose `.class` file rather than a jar config).
The other six:

**Five come from a `plugins.config` inside a jar in `jars/`** — `TrackMate-7.11.1.jar`
(4 rows) and `n5-ij-3.2.3.jar` (1). `Menus.getPlugins()` lists `plugins/` and nothing else,
and both jars would fail its `hasUnderscore` test anyway. ~~They arrive through a **fourth**
patcher rewrite, `LegacyExtensions.addExtraPlugins`, which appends
`IJ._hooks.handleExtraPluginJars()` to `Menus.jarFiles` at the bottom of `getPlugins()`.~~
**[#76](https://github.com/aseeber/PyFiji/issues/76) corrected that**: the loop exists and
returns an **empty list** here, and the rows come from `imagej-legacy`'s own re-reading of
every `plugins.config` on the class path — `DefaultLegacyHooks.addMenuItem` firing on
`File>Quit`, then `IJ1Helper.addCommand`. The tell was already in this repo:
`Menus.menuEntry2jarFile` names no jar for any of the five, which is a fact about
`installJarPlugin` never having seen them. See `docs/wayfinder/seven-rows.md`.

**One is declared nowhere at all**: `Plugins ▸ Install PlugIn...`, class
`sc.fiji.compat.PlugInInstaller`, which sits at index 6 immediately after ij1's own
`Install...` (`IJ_Props.txt`'s `plug-in06`, `ij.plugin.PluginInstaller`) and before the
separator. Two rows, two classes, two mechanisms. **#76 found the declaration**: it is in
Java, not in a config — `sc.fiji.compat.MenuRefresher.overrideCommands` inserts it in front
of the `Plugins` menu's first separator. *"Declared nowhere"* was a conclusion from searching
one kind of place, and the search that finds it is the same one widened from `plugins.config`
entries to every entry in every jar.

None of the six is this ticket's, and ~~all six have the same shape — a jar scan of a
directory ij1 never lists~~ **they turned out to be three mechanisms rather than one** — so
they left together as one ticket, which is still the right unit even though the reason given
for it was wrong.

## The underscore rule, and a jar the committed listing does not have

Reconciling the six turned up something #69's numbers depend on: **`plugins/` holds 100
jars and `Menus.jarFiles` holds 99.** The missing one is
`KymographBuilder-3.0.0.jar`, and what excludes it is `getPlugins()`' own
`hasUnderscore && (name.endsWith(".jar") || ...)` — a jar file name with no `_` is not a
plugin jar to ij1. `Multi_Kymograph-3.0.1.jar` has one and is included.
`docs/wayfinder/jar-plugins.tsv` is right and so is `--check`; the 99 was never 100.

`Plugins ▸ Kymograph ▸ KymographBuilder` is on Fiji's bar all the same, as a `command:` row
— one of this ticket's 49.

## One of the 103 is not the bridge's alone

`Plugins ▸ wrmtrck ▸ Stack Deflicker` is on PyFiji's bar **before** the bridge runs:
`Menus.installUserPlugin` builds it from `plugins/wrmtrck/Stack_Deflicker.class`, one of
#69's two loose-class rows. Fiji's bridge then overwrites its command-table entry with
`script:wrmtrck/Stack_Deflicker.java`, the sibling source file.

So the row is ij1's and the target is the bridge's, and **the ticket's title is false for
exactly this one row**. The table carries it with `ij1=yes` and `install` skips it, because
a table that simply omitted it would be indistinguishable from a table that had missed it.
It is also the one exception to the contiguous-suffix rule — index 0 of a two-row submenu,
a prefix — which is what makes that property exact: *every row the bridge adds* is in a
suffix.

## What a click says

ADR 0018's table already assigned both shapes and this is where they get rows.

| rows | entry | class | sentence |
| --- | --- | --- | --- |
| 49 | `command:<a SciJava class>` | `NotIj1` | *"PyFiji does not build `org.scijava.ui.swing.laf.OptionsLookAndFeel`"* |
| 54 | `script:<a path in the install>` | `NeedsMechanism` | *"PyFiji has no Ruby (JRuby) interpreter for `Examples/Blobs_Demo_in_Ruby.rb` yet"* |

**`NotIj1` names the target alone on all 49**, because `Menus.getJarFileForMenuEntry`
returns null for every one — measured, since none came through a `plugins.config`. ADR 0018
§4 anticipated the shape and this is where it arrives.

**The `script:` gap names the language, not "a macro interpreter".** Seven languages appear
across the 54, so one sentence would name the wrong gap on 45 of them —
[#70](https://github.com/aseeber/PyFiji/issues/70)'s rule that a mechanism refusal names its
*source*. `.ijm` deliberately reuses `LADDER_GAPS["macro"]`'s own wording, because one
interpreter serves both and two spellings would read as two gaps. The whole relative path
goes in the message, which is safe where a jar's would not be: a `script:` entry is already
relative to the install, so it carries no home directory into an issue.

`executer.register_menu_rows` is **callable twice** and that is the point — the bridge
installs after `executer` is imported, so without a second pass all 103 rows would be
labelled, enabled and silent.

## Which kind of measured this is

`CONTEXT.md` calls measured *"the strongest of the three, because it is what the documents
get corrected against"*. That is true of `fiji_menubar`, `fiji_toolset` and
`fiji_status_bar`, which measure a **rule** — the popup's insets, the check glyph — and it
is **not** true of this file, which measures an **inventory**: which rows one install had on
one day. `Help ▸ Update...` can change it without anything here being wrong. It is the
weakest of the measured things in this repo rather than the strongest, and it is not
scaffolding either, because there is no ij1 class it waits for. See
`pyfiji/fiji_bridge.py`'s docstring, which says all of this where a reader of the module
will find it.
