# What Fiji adds to ImageJ1's UI

Resolves [Measure what Fiji adds to ImageJ1's UI](https://github.com/aseeber/PyFiji/issues/8).

## Provenance

**This was measured, not read.** There *is* a Fiji install on this machine —
`C:\Utility\Fiji.app`, Fiji 2.14.0 wrapping `ij-1.54p.jar`, with a bundled Zulu
JDK 8.0.322 that runs. The map's Notes said there was none; that was wrong, and
this note is the correction. The exact pair matches the registry evidence already
on the ticket (`org.scijava.welcome` → `firstRun-2.14.0\1.54p`), so the install
measured here is the one the team actually launches.

Three configurations were dumped by **one** introspection script
(`dump_menus.js`, Nashorn), so every line is comparable:

| # | Configuration | How |
|---|---|---|
| **A** | **stock ij1 1.54p** | `java -cp ij-1.54p.jar ij.ImageJ` with `plugins.dir` pointed at an empty tree and `user.home` at a throwaway directory — no Fiji jars, no Fiji macros, no team preferences |
| **B** | **the real Fiji** | `ImageJ-win64.exe --run dump_menus.js`, i.e. `net.imagej.Main` with the legacy layer and the team's own `IJ_Prefs.txt` |
| **C** | A, then `pack()` | to settle whether a geometry difference was real (it was not — see below) |

Same JVM, same `ij-1.54p.jar`, same machine, same font database. A difference
between A and B is therefore Fiji's doing and nothing else's.

**Read-only.** `IJ_Prefs.txt` was backed up first (sha256
`a2d5571a…`) and verified unchanged afterwards; the runs exit via
`Runtime.halt(0)`, which bypasses ij1's `quit()` and so never rewrites it. The
Java `Preferences` registry tree was exported as a precaution and not modified.

**Two caveats to carry.** The inventory was written against ij1 **1.54u** from
GitHub; the install is **1.54p**, so a handful of the inventory's line numbers
and its `VERSION="1.54u"` constant are one release ahead of what was measured.
And configuration A has **no `macros/` directory**, so it shows ij1's
*hard-coded* default toolset rather than a stock install's
`macros/StartupMacros.txt` — it is ij1's floor, not ij1-as-shipped.

## The short answer

Fiji **adds no top-level menu**, keeps every one of ij1's commands, and changes
the main window in exactly three visible ways. What it does do is roughly
**double the menu** and **replace the script editor**.

| | stock ij1 | Fiji |
|---|---|---|
| top-level menus | 8 | **8** — identical, `File Edit Image Process Analyze Plugins Window Help` |
| menus + submenus | 49 | **114** |
| menu items | 501 | **1053** |
| commands (`Menus.getCommands()`) | 416 | **913** |
| items **removed** | — | **0** |
| main-window title | `ImageJ` | **`(Fiji Is Just) ImageJ`** |
| `IJ.getVersion()` | `1.54p` | **`2.14.0/1.54p`** |
| toolbar | 609×31 | 609×31 — **same geometry** |
| custom toolbar slots filled | 4 of 7 | **6 of 7** |
| status bar | 609×20 | **609×26**, +2 widgets |
| outer window | 625×110 | **625×116** |

## 1. Launcher and startup

`ImageJ-win64.exe` (150 KB native) is what gets double-clicked. `--dry-run`
prints exactly what it does:

```
javaw -Dpython.cachedir.skip=true -Dplugins.dir=C:\Utility\Fiji.app
  -Xmx98235m -Xincgc -XX:PermSize=128m
  -Djava.class.path=…/jars/imagej-launcher-6.0.2.jar
  -Dimagej.dir=… -Dij.dir=… -Dfiji.dir=…
  -Djava.library.path=…/lib/win64;…/mm/win64
  -Dscijava.context.strict=false
  net.imagej.launcher.ClassLauncher -ijjarpath jars -ijjarpath plugins
  net.imagej.Main
```

- **The entry point is `net.imagej.Main`, not `ij.ImageJ`.** The window on screen
  is still ij1's — `IJ.getInstance()` returns an `ij.ImageJ` — but it is
  constructed by ImageJ2's legacy layer. That is the mechanism behind everything
  in §3 and §5.
- **There is a splash screen**, evidenced by the launcher's own `--no-splash`
  flag. It is the launcher's, drawn before the JVM's UI exists.
- **Two JVM warnings print on every start**: `PermSize=128m` is ignored and
  `-Xincgc` is deprecated. Cosmetic, but they mean stderr is never clean.
- **`-Xmx98235m`** — the launcher sizes the heap from physical RAM, so this is
  machine-specific, and it is the number the status line's memory readout is
  measured against.
- **Single-instance forwarding uses RMI** (`net.imagej.legacy.SingleInstance`)
  through a stub at `%TEMP%\ImageJ-<account>-7.stub`. On this machine it fails
  noisily — `Connection refused to host: 172.30.128.1`, a Hyper-V/WSL adapter —
  and Fiji then starts a fresh instance anyway.
- **`--dont-patch-ij1` exists**, which is the launcher admitting that Fiji
  *runtime-patches ImageJ1* by default. §5 is what that patching does.
- `plugins/Scripts/Plugins/AutoRun/Check_Required_Update_Sites.js` plus
  `macros/AutoRun/` run automatically at startup.

## 2. The main window

Measured, with A re-`pack()`ed so the two are laid out alike:

| | stock ij1 (C) | Fiji (B) |
|---|---|---|
| outer size | 625×110 | **625×116** |
| insets | t51 l8 b8 r8 | t51 l8 b8 r8 |
| toolbar | 609×31 | 609×31 |
| status `Panel` | 609×20 | **609×26** |
| background | `#EDEDED` | `#EDEDED` |
| title | `ImageJ` | `(Fiji Is Just) ImageJ` |

**The whole geometry difference is 6 px of status-bar height.** Everything else
matches to the pixel.

The status bar is where Fiji actually shows up. ij1 has two children; Fiji has
four:

```
stock ij1   Panel 609x20
              JLabel        0,0   479x20   SansSerif 13
              ProgressBar   479,0 120x20

Fiji        Panel 609x26
              JLabel        0,4   870x18   SansSerif 13
              ProgressBar   327,3 120x20
              SearchBarHacker$1LegacySearchBar  447,0 142x26   ← "Click here to search"
              JProgressBar  589,3  20x20                        ← task monitor
```

Two injected widgets, and the class names name their own mechanism:

- **`net.imagej.legacy.search.SearchBarHacker`** — a 142×26 search field reading
  *"Click here to search"*. This is the single most visible thing Fiji adds.
- **`net.imagej.legacy.task.TaskMonitorButtonHacker`** — a 20×20 Swing progress
  bar at the far right.

Both are switchable from `Edit ▸ Options ▸ Search Bar…` and
`Edit ▸ Options ▸ Task Monitor Bar…`. On this machine both option nodes exist in
the registry with **no values**, i.e. untouched defaults — and both widgets were
present in the live run against the team's real preferences, so the team sees
them.

Note the knock-on: ij1's `ProgressBar` moves from x=479 to x=327 and the status
`JLabel` is given 870 px inside a 609 px panel, so **long status text is clipped
in Fiji where ij1 would have shown it**.

### Startup status text

Stock ij1, captured live:

```
ImageJ 1.54p; Java 1.8.0_322 [64-bit]; 414 commands; 0 macros
```

**Fiji's startup line was not captured**, because `--run` replaces the label with
`Running command: script:…` before any introspection can read it. What *is*
measured is every substitution ij1's format takes: `IJ.getVersion()` is
`2.14.0/1.54p` and `Menus.getCommands().size()` is 913 (against ij1's 416, and
note ij1's status line printed 414, so the status count is not exactly the table
size). The macro count was not obtained — `Menus.getMacroCount` is not a static
method in 1.54p — but Fiji's `Menus.getMacrosPath()` is a real populated
directory (`C:\Utility\Fiji.app\macros\`) where configuration A's was empty, so
Fiji's figure is non-zero where ij1's read `0 macros`.

So the visible change is that the version reads `2.14.0/1.54p` and the counts
more than double. The assembled string is **reconstruction from measured parts,
not a captured value** — don't quote it as one.

## 3. The toolbar

**The geometry is identical: 609×31 in both.** This needed care — configuration A
first measured 599×21 against a *preferred* 609×31, and the icons rendered
clipped with the red popup triangles missing. That was a stale layout from the
way this session launched ij1, not a difference: one `pack()` (configuration C)
moved it to exactly 609×31 and the triangles appeared. **PyFiji's
`TOOLBAR_W = 609` and `TOOLBAR_H = 31` are correct.**

What differs is which of the 7 custom slots are filled. Rendered by Java2D
itself — stock ij1 above, Fiji below:

![ij1 vs Fiji toolbar](toolbar-ij1-vs-fiji.png)

| Slot | stock ij1 | Fiji |
|---|---|---|
| 0–11 | the twelve built-in tools | **identical, pixel for pixel** |
| 12 | 9 px gap | 9 px gap |
| 13 | `Dev` Developer Menu | `Dev` Developer Menu |
| 14 | Paintbrush | `Stk` Stacks Menu |
| 15 | Flood Fill | `LUT` LUT Menu |
| 16 | **Arrow** | Pencil |
| 17 | *(empty)* | Paintbrush |
| 18 | *(empty)* | Flood Fill |
| 19 | *(empty)* | *(empty)* |
| 20 | `≫` More Tools | `≫` More Tools |

Read live from `Toolbar.names`/`Toolbar.icons`, and the icon *strings* differ for
tools sharing a name — ij1's Developer Menu is
`C037T0b14DT9b12eTfb12v`, Fiji's is `C037T0b11DT7b09eTcb09v`; ij1's Paintbrush is
a thin double stroke, Fiji's a filled brush. The mechanism is that Fiji ships
**`macros/StartupMacros.fiji.ijm`** in place of ij1's `macros/StartupMacros.txt`,
and that file declares exactly these six tools with exactly these icon strings.

`Toolbar` internals confirmed live in both: `NUM_TOOLS=23`, `MAX_TOOLS=31`,
`SIZE=28`, `GAP_SIZE=9`, `OFFSET=7`, `toolColor=(0,25,45)`, foreground white,
background black, `nExtraTools=0`.

**Two claims the map had flagged as inferred are now measured.** In both
configurations the bevels are **crisp** on axis-aligned edges while diagonal icon
strokes are **antialiased** — exactly what ADR 0002 predicted from the Java2D
contract, and now visible in `toolbar-fiji-609x31.png`. And these are the first
real ij1 chrome pixels this project has: `java.awt.Robot` returns solid black on
this desktop just as `PrintWindow` does, so the images were produced by asking
the component to `paint()` into a `BufferedImage`, which is immune to occlusion.

## 4. Menu additions

No new top-level menu, and **nothing removed**. Per menu, submenus added:

| Menu | submenus | new submenus |
|---|---|---|
| File | 6 → 7 | `Export` |
| Edit | 2 → 2 | — |
| Image | 9 → 13 | `Annotate`, `Axes`, `Drawing`, `Video Editing` |
| Process | 7 → 8 | `Morphology` |
| Analyze | 2 → 10 | `Classification`, `Colocalization`, `Local Thickness`, `Multi Kymograph`, `Optic Flow`, `QuickPALM`, `Skeleton`, `TopoJ` |
| Plugins | 4 → 36 | 32, incl. `Bio-Formats`, `BigDataViewer`, `Image5D`, `Labkit`, `Registration`, `Segmentation`, `Stitching`, `Tracking`, `Transform`, `Process`, `Examples`, `AutoRun`, `Debug` |
| Window | 0 → 0 | — (one item added: `Console`) |
| Help | 2 → 2 | — |

Existing submenus that grow most: `Image ▸ Lookup Tables` 15 → 52,
`File ▸ Import` 12 → 53, `File ▸ Save As` 17 → 42, `File ▸ Open Samples` 32 → 45,
`Image ▸ Color` 12 → 24, `Image ▸ Adjust` 9 → 18.

Items added straight onto a top-level menu, where they are unmissable:

- **Analyze** — 3D Objects Counter, 3D OC Options, 3D Surface Plot,
  Color Histogram, Directionality, Helmholtz Analysis, Shape Index Map
- **Process** — Calculator Plus, Enhance Local Contrast (CLAHE),
  Image Expression Parser (+ Macro variant), Multiple Image Processor
- **Plugins** — 3D Viewer, Color Inspector 3D, Ridge Detection, Volume Viewer,
  Install PlugIn…
- **File** — Fix Funny Filenames, Make Screencast
- **Help** — Report a Bug, Help on Menu Item, **Update…**, Upload Sample Image…
- **Window** — Console
- **File ▸ New** — Script…, TrakEM2 (blank), TrakEM2 (from template)
- **Edit ▸ Options** — Search Bar…, Task Monitor Bar…, Look and Feel…,
  ImageJ2…, Configure TrackMate display settings…

**Fiji's Plugins menu contains two submenus both labelled `Utilities`** — one of
23 items, one of 8 (CPU Meter, `Debugging ▸`, `Fiji ▸`, Make Fiji Package…).
Stock ij1 has no duplicate menu path anywhere. A user-visible Fiji bug, and the
reason a naive path-keyed diff of the two trees reports nonsense for that one
path.

Three sources feed these additions, all enumerable offline: **96 `plugins.config`
files** across 528 jars declaring 402 entries; **217 SciJava
`@Plugin(menuPath=…)`** annotations folded in by `net.imagej.legacy`; and the
**`plugins/Scripts/` tree**, whose directory names are menu paths (15 files).

**Two apparent additions are not Fiji's.** `File ▸ Open Recent` 0 → 15 and
`Plugins ▸ Shortcuts` +4 come from the team's own `IJ_Prefs.txt` (configuration A
had a throwaway home), not from Fiji. One of those four shortcuts does target a
Fiji class — `fiji.util.Recent_Commands`, bound to `9`.

## 5. Windows that replace ij1's

**Fiji replaces ij1's editor, and the menu table does not show it.** Every
editor command still points at ij1: `Plugins ▸ New ▸ Macro` is
`ij.plugin.NewPlugin("macro")` in both configurations. But running that plugin in
Fiji opens

```
net.imagej.legacy.plugin.DefaultLegacyEditor$1        titled "New_.ijm"
org.scijava.ui.swing.script.FindAndReplaceDialog
```

— the **Script Editor**, not `ij.plugin.frame.Editor`. The hook is
`net.imagej.legacy.plugin.LegacyEditor`. This is measured by running it, not
inferred from the class name.

The registry already showed the Script Editor is genuinely used (9 recent files,
sizes 800×569 and 926×1244, `lastLanguage = ImageJ Macro`), so this is the one
replaced window that matters. `File ▸ New ▸ Script…` reaches it directly, as
`command:org.scijava.ui.swing.script.ScriptEditor`.

`ij.plugin.NewPlugin("text")` produced **no** new window on the second call —
consistent with the Script Editor being tabbed and adding a tab rather than a
frame, though that specific reading is inference, not measurement.

Two more Swing frames exist from startup, both **invisible** until asked for, so
they cost nothing perceptually: `Console` (576×478,
`org.scijava.ui.swing.console.ShowConsole`, reachable from `Window ▸ Console`)
and `Tasks` (216×304).

**`Help ▸ About ImageJ…` is *not* replaced** — it opens `ij.gui.ImageWindow`
titled `About ImageJ`, ij1's own about box, which is an image window backed by
`images/about*.tif` (Fiji ships five). Relevant to
[ADR 0004](../adr/0004-lgpl-compliance.md): PyFiji's §4(c) Qt notice has to live
in something shaped like an image window, and Fiji does not give a precedent for
replacing it.

The Swing windows are themed **FlatLaf Light** (`org.scijava.ui.swing.laf` →
`lookAndFeel = FlatLaf Light`), which restyles Fiji's Swing surfaces while
leaving ij1's AWT windows untouched.

## 6. What Fiji overrides rather than adds

The full list, measured:

| Override | Detail |
|---|---|
| **The script editor** | `LegacyEditor` / `DefaultLegacyEditor` — §5 |
| **The status bar** | two widgets injected by `SearchBarHacker` and `TaskMonitorButtonHacker` — §2 |
| **The toolset** | `StartupMacros.fiji.ijm` replaces `StartupMacros.txt` — §3 |
| **`IJ.getVersion()`** | `1.54p` → `2.14.0/1.54p`; visible wherever the version is shown, including the startup status line |
| **The window title** | `ImageJ` → `(Fiji Is Just) ImageJ` |
| **2 commands re-targeted** | `Compile and Run…` → `sc.fiji.compat.Compile_and_Run`; `Memory & Threads…` → `sc.fiji.compat.Memory` |
| **1 shortcut dropped** | `Plugins ▸ Utilities ▸ Find Commands…` loses ij1's `L`, which Fiji's search bar takes |
| **1 script overridden at startup** | logged every launch: `Overriding Stack Deflicker; identifier: script:wrmtrck/Stack_Deflicker.java` |

That is the whole set. **416 of 416 ij1 commands survive**, and no menu item is
removed.

## 7. Which inventory claims Fiji supersedes

Annotated in place in
[`imagej1-ui-inventory.md`](imagej1-ui-inventory.md). In summary:

| Inventory claim | Status |
|---|---|
| `ij.ImageJ` titled `"ImageJ"` | **superseded** — `(Fiji Is Just) ImageJ` |
| status `Panel` = `JLabel` + `ProgressBar` | **superseded** — four children in Fiji, panel 26 px not 20 |
| startup status text `ImageJ <v>; …; N commands; M macros` | **superseded** — version reads `2.14.0/1.54p`, and the counts more than double |
| toolbar 609×31, `NUM_BUTTONS=21`, gap at 12, `≫` at 20 | **confirmed live in both** |
| toolbar colours incl. `toolColor=(0,25,45)` | **confirmed live** |
| frame background `#EDEDED` | **confirmed live** |
| status line `SansSerif` 13 | **confirmed live** |
| `statusLine` is a `javax.swing.JLabel` | **confirmed live** — in both |
| positions 13–19 are 7 custom slots | **confirmed**; Fiji fills 6, ij1's floor fills 4 |
| menu bar's 8 top-level menus | **confirmed** — Fiji adds none |
| `VERSION="1.54u"` | the install is **1.54p** |
| bevels crisp, diagonals antialiased (ADR 0002, inferred) | **now measured** |

## 8. What this means for PyFiji as it stands

> **Resolved by [ADR 0005](../adr/0005-fiji-window-target.md).** The open question
> below — is the target ij1's window or Fiji's? — was decided in favour of **Fiji's**,
> and the two gaps this section deliberately left open are now closed: the status row
> is 26 px with all four widgets, and slots 13–18 carry Fiji's six icons. The
> "PyFiji today" column is kept as it was measured, because it is the before-state
> ADR 0005 argues from. One correction it forced: the claim below that "ADR 0001
> makes PyFiji correct as it stands" was **wrong about the toolbar** — stock ij1
> fills four custom slots from resources in its own jar, so seven blank slots
> matched neither application.

Measured against `python -m pyfiji` on the same machine, before ADR 0005:

| | PyFiji then | PyFiji now | stock ij1 | Fiji |
|---|---|---|---|---|
| toolbar | **609×31** ✓ | 609×31 ✓ | 609×31 | 609×31 |
| status row | **19 px** | **26 px** ✓ | **20 px** | 26 px |
| toolbar + status | **50 px** | **57 px** ✓ | **51 px** | 57 px |
| custom tool slots drawn | **7 blank** | **6 filled** ✓ | 4 filled | **6 filled** |
| status-bar widgets | label + progress | **all four** ✓ | label + progress | **+ search bar, + task bar** |
| background, tool colour, status font | ✓ ✓ ✓ | ✓ ✓ ✓ | — | — |

Everything transcribed into `src/pyfiji/ij1/` that this exercise could check came
out **right**: `TOOLBAR_W=609`, `TOOLBAR_H=31`, `BACKGROUND=(237,237,237)`,
`STATUS_FONT_SIZE=13`, `TB_TOOL=(0,25,45)`, `NUM_BUTTONS=21`, the gap at 12 and
`≫` at 20 all match the live values in both configurations.

Two gaps, both in the status bar and both deliberately left open:

1. **PyFiji's status row is 19 px where ij1's panel is 20.** One pixel, from Qt's
   layout rather than from a transcribed constant — ij1's 20 comes from
   `ProgressBar.HEIGHT` (`ProgressBar.java:14-15`).
2. **PyFiji draws seven blank custom tool slots.** A teammate's Fiji shows six
   icons there.

Neither was fixed here, because both are answered by the same open question: **is
the fidelity target ij1's window or the Fiji window the team actually looks at?**
[ADR 0001](../adr/0001-fidelity-target.md) says Windows ij1, which would make the
search bar, the six tool icons and the 6 px an *accepted* divergence from what the
team sees. That reading is now cheap to revisit precisely because the delta is
small and measured — so it is raised as its own ticket rather than settled by
whoever next touches the layout.

**ADR 0005 took the other horn**, and in doing so corrected this section twice.
Comparing PyFiji's render against `toolbar-fiji-609x31.png` — which this note
produced but never diffed against — turned up two bugs neither reading of ADR 0001
would have caught, because both are *PyFiji* errors rather than target
disagreements:

- ij1's "more modes" triangle is pure `(150,0,0)` here; PyFiji drew it as a
  four-row smear of 170–209, because **Qt has no equivalent of Java2D's
  `STROKE_NORMALIZE`** and was centring a 1 px pen on the coordinate. Every
  axis-aligned line in the antialiased icon pass was soft. The bevels escaped only
  because that pass runs with antialiasing off.
- The **Line tool's triangle sits one pixel up and left of every other tool's**,
  because ij1 leaves `xOffset/yOffset` at `(x-1, y-1)` when it calls
  `drawTriangle` for that icon (`Toolbar.java:392-399`). PyFiji reset the offset.

All 81 triangle pixels across the strip now match this render exactly. That is the
strongest evidence the project has that its chrome geometry is right — and it is
worth noting it came from a file that had been sitting in the repo unused.

## What could not be established

- **No screenshot of the assembled window.** `java.awt.Robot` returns solid
  black on this desktop, exactly as `PrintWindow` does, and painting a
  heavyweight AWT `Frame` into a `BufferedImage` yields a uniform fill. Only
  individual lightweight-painting components (`Toolbar`, the status `Panel`)
  render offscreen. So the *composition* of Fiji's main window — chrome, menu
  bar, search bar in place — is described here but not pictured.
- **The splash screen was not seen.** Its existence follows from `--no-splash`;
  its content and timing were not captured.
- **ij1-as-shipped's default toolset.** Configuration A had no `macros/`
  directory, so slots 13–16 there are ij1's hard-coded fallback. A stock ij1
  install with `macros/StartupMacros.txt` may fill them differently.
- **Whether anyone on the team prefers the Recorder to the Script Editor.** The
  registry proves the Script Editor is used; it cannot say what it is used
  *instead of*. That belongs to
  [the workflow enumeration](https://github.com/aseeber/PyFiji/issues/2).
- **`net.imagej.legacy./Image/J2/Options`** exists in the registry with no
  readable values, so the ImageJ2 Options dialog has been visited but nothing
  about its settings can be asserted.
