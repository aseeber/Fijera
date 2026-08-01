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
  through a stub at `%TEMP%\ImageJ-<user>-7.stub`. On this machine it fails
  noisily — `Connection refused to host: 172.30.128.1`, a Hyper-V/WSL adapter —
  and Fiji then starts a fresh instance anyway.
- **`--dont-patch-ij1` exists**, which is the launcher admitting that Fiji
  *runtime-patches ImageJ1* by default. §5 is what that patching does.
- `plugins/Scripts/Plugins/AutoRun/Check_Required_Update_Sites.js` plus
  `macros/AutoRun/` run automatically at startup.
- **`ImageJ`'s constructor does not take its `mode!=NO_SHOW` branch**, and that changes a
  user-visible behaviour rather than a detail
  ([#61](https://github.com/aseeber/PyFiji/issues/61)). `ImageJ.java:198-221` is the block
  ij1's own `main` runs after `pack()`: it sets the icon, makes the frame non-resizable,
  applies `Prefs.alwaysOnTop`, shows the window, and — on Windows, at `:208-214` — **forces
  `Prefs.useJFileChooser = true`**, which decides which file dialog `File ▸ Open...`,
  `File ▸ Save As...` and `DirectoryChooser` show.
  Measured inside the running Fiji: **every conjunct of that condition holds and the flag
  reads `false`** at three moments of one launch, including the moment `Commands.java:24`
  tests it. `frame.isResizable()` reads `true` and `setResizable(false)` at `:200` is the
  only such call in the file, so the enclosing branch never ran; `ImageJ.embedded` (`:122`,
  private) reads `true`, which narrows the constructor's `mode` to `EMBEDDED` or `NO_SHOW`.
  So Fiji constructs ij1's frame invisibly and shows it itself.
  Two consequences. **`File ▸ Open...` in Fiji is a native Win32 shell dialog where stock
  ij1 on Windows would show Swing's `JFileChooser`** — measured both ways in
  [`open-dialog.md`](open-dialog.md), which is also where PyFiji's target comes from. And
  `getIconImage()` is non-null although `setIcon()` is inside the same skipped block,
  because `net.imagej.legacy.IJ1Helper` and `net.imagej.patcher.LegacyExtensions` set the
  window icon themselves — so the icon is **not** a witness for this finding, which is
  `CONTEXT.md`'s thirty-seventh caution.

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

~~**Fiji's startup line was not captured**, because `--run` replaces the label with
`Running command: script:…` before any introspection can read it. What *is*
measured is every substitution ij1's format takes: `IJ.getVersion()` is
`2.14.0/1.54p` and `Menus.getCommands().size()` is 913 (against ij1's 416, and
note ij1's status line printed 414, so the status count is not exactly the table
size). The macro count was not obtained — `Menus.getMacroCount` is not a static
method in 1.54p — but Fiji's `Menus.getMacrosPath()` is a real populated
directory (`C:\Utility\Fiji.app\macros\`) where configuration A's was empty, so
Fiji's figure is non-zero where ij1's read `0 macros`.~~

~~So the visible change is that the version reads `2.14.0/1.54p` and the counts
more than double. The assembled string is **reconstruction from measured parts,
not a captured value** — don't quote it as one.~~

**Corrected by [#15](https://github.com/aseeber/PyFiji/issues/15) — the line is
capturable, and the reconstruction above was wrong twice.** The label is gone by the
time a script runs, but the method that builds it is not: `ImageJ.version()` is
*private* (`ImageJ.java:416`), and calling it by reflection gives the real string.
`tools/startup_line.js` does that, and the whole reading is in
[`search-and-tasks.md`](search-and-tasks.md) §5:

```
(Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; 843 commands; 17 macros
```

Two errors in what it replaces. **The count is `Menus.getPluginCount()`, not the
command table's size** — `ImageJ.java:247` reads `m.getPluginCount()`, which is the
whole of the "414 against 416" puzzle above rather than an anomaly, and Fiji's figure
is **843**, not 913. And Fiji patches `version()` bodily, so the line carries the
**`(Fiji Is Just) `** prefix — the same string as the window title — which neither
`ImageJ.VERSION` (`1.54p`) nor `IJ.getVersion()` (`2.14.0/1.54p`) contains. The macro
count is **17**, measured, not merely "non-zero".

Both counts are `private static int` on `Menus` (`:65`) behind *instance* getters
(`:1223,1227`), so the static call this section assumed does not exist — which is why
it was never obtained. Reflection on the statics is how they were read.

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

### 909 pixels of `toolbar-fiji-609x31.png` are not ij1

> Established by [Compare PyFiji's rendered toolbar against Java2D's own pixels](https://github.com/aseeber/PyFiji/issues/14).

**Read this before diffing against the file.** Row 0, column 0 and the 9 px gap are
**black, and that is the capture technique, not ij1's appearance.**
`Toolbar.paint(Graphics g)` is `drawButtons(g)` and nothing else
(`Toolbar.java:739-741`), and there is **no `clearRect` anywhere in the file**, so
every pixel no button covers was never written and kept the fresh `BufferedImage`'s
zero. On screen the AWT peer fills them from `setBackground(ImageJ.backgroundColor)`
(`Toolbar.java:139`), and that is `new Color(237,237,237)` (`ImageJ.java:83`) —
which is what PyFiji draws and what `BACKGROUND` in `pyfiji.ij1.imagej` already
said.

So a naive whole-image diff reports PyFiji's *correct* background as its single
largest error, and "fixing" it would be a regression. Note also that the region
cannot be found by looking for black: black is a legitimate colour here, since the
dropper's swatch is `bcolor=#000000` in the team's prefs. `tools/toolbar_diff.py`
computes it from `fill3DRect`'s geometry instead, and
`tests/test_toolbar_vs_fiji.py` asserts both halves of the fact so it cannot be
quietly relearned.

The asset is deliberately **not** regenerated or retouched — it stays exactly what
Java2D emitted. Anyone who does want a caveat-free version should pre-fill the
`BufferedImage` with `237,237,237` before calling `paint()`.

### The reference carries one install's tool state

Five toolbar icons depend on tool sub-state rather than on slot alone: `rectType`
(3 ways), `ovalType` (3), `arrowMode` (2), which of `LINE`/`POLYLINE`/`FREELINE`
occupies slot 4 — `Toolbar.java:296` draws `lineType`, not `LINE` — and
`multiPointMode` (2). That is 108 possible strips.

Only `multiPointMode` persists: the other four are private statics with fixed
initialisers (`Toolbar.java:106-112`) or are only ever assigned at run time, so they
are back at their defaults every launch. `multiPointMode` is a bit in
`prefs.options`, it is in ij1's own `defaultOptions` (`Prefs.java:552`), and
`prefs.options=549601296` in the team's `IJ_Prefs.txt` has bit 23 set. So the
reference shows the **five-crosshair multi-point icon**, and that is what both a
fresh ij1 and the team's install show.

### Java2D can be run directly — `jjs` is in the bundled JRE

> Established by [Match Java2D's greyscale text antialiasing, or accept the divergence](https://github.com/aseeber/PyFiji/issues/16).

`C:\Utility\Fiji.app\java\win64\…\jre\bin\jjs.exe` exists. Java 8 ships the Nashorn
shell in the **JRE** as well as the JDK, so arbitrary Java2D can be run against the
same JVM Fiji uses — **without launching Fiji**, which means nothing can touch
`~/.imagej/IJ_Prefs.txt` and none of the always-on-top capture problems apply:

```
C:/Utility/Fiji.app/java/win64/zulu8.60.0.21-ca-fx-jdk8.0.322-win_x64/jre/bin/jjs.exe script.js
```

This is the right tool whenever the question is about **Java2D's behaviour** rather
than about ij1's state: which antialiasing a hint resolves to, what `FontMetrics`
returns, how a glyph rasterises. It sits between the two techniques already in
Notes — cheaper and safer than a Fiji launch, and unlike reading the source it
produces numbers. It does **not** replace either: it knows nothing about ij1's
configuration, and it cannot tell you what ij1 *asks for* (that is still a source
read). `tools/java_text_ref.js` is the first use, and it produced the first
reference pixels outside the toolbar.

Note what it cannot reach: the **menu bar** is a native `java.awt.MenuBar`
(`Menus.java:859`), measured and drawn by Windows, so no Java2D probe is evidence
about it. `java.awt.Label` would have the same problem — but the status line is a
Swing `JLabel` (`ImageJ.java:177`), which is lightweight and can be painted into a
`BufferedImage` like `Toolbar` was.

### And a fourth technique, which reaches the menu bar — ask Windows

> Established by [Match Java2D's grid-fitted advance widths, or keep the nine-row chevron](https://github.com/aseeber/PyFiji/issues/17).

The menu bar looked like a permanent dead end: native, so Java has no geometry to
report, and non-client, so neither reference-pixel technique sees it. But the thing
that lays it out is Win32, and Win32 answers questions. `tools/native_menubar.py`
is the worked example; `pyfiji.fiji_menubar` holds what it found.

*This section still said the dead end held for pixels. It does not — see the fifth
technique below, which gets those too.*

Two halves, and the cheap one is cheap indeed:

- **No Fiji, no Java at all.** `GetTextExtentPoint32W` and `GetTextMetricsW` via
  `ctypes` report what GDI makes of a font. This produced the finding the whole
  hinting decision turned on: **GDI's Arial advances at a 15 px em are identical to
  Java2D's** — `23 25 40 55 51 48 53 29` for ij1's eight menu labels, from both. So
  "what ij1 draws" and "what Windows lays out" are one target rather than two.
  Watch `lfHeight`: **negative** is the em size, positive is the cell height, and
  `+15` yields Java2D's *12 px* advances, which is an easy way to measure the wrong
  thing convincingly.
- **With a running Fiji.** `GetMenu(hwnd)` returns the real `HMENU` and
  `GetMenuItemRect` gives each top-level item's laid-out rectangle. Measured:

  ```
  File 37  Edit 39  Image 54  Process 69  Analyze 65  Plugins 62  Window 67  Help 43  = 436
  band height 19 px      client area 609x57  (toolbar 31 + status panel 26)
  ```

  Every item is its label width **+ 14 px**, uniformly — 7 a side. And note the
  client area **excludes** the menu bar, because on Windows a native menu bar lives
  in the non-client region: Fiji's window height and PyFiji's are not measuring the
  same thing.

ij1 does set that font, contrary to what a quick read of `Menus.java:268` suggests —
the call is guarded by `fontSize!=0 || scale>1.0`, but `defaultFontSize =
IJ.isWindows()?15:0` (`Menus.java:80`) makes it unconditional on the target
platform. On a platform where that default is 0 and no `menu.size` preference
exists, `mbar.setFont` is **never called** and the bar uses the desktop's own menu
font (Segoe UI at 12 px here). ADR 0001 pins Windows, so PyFiji never meets that
case — but the 15 px is ij1 asking, not a platform given.

### And a fifth, which gets the menu bar's *pixels* — capture a window you own

> Established by [Match the native menu bar's 19 px row, and decide what the window height should be](https://github.com/aseeber/PyFiji/issues/19).

The section above, and four other places in this repo, said the menu bar could never
have reference pixels. The argument was that it is drawn in the non-client area and
that `PrintWindow` and `java.awt.Robot` both return solid black on this desktop. Both
premises are true. The conclusion is not.

~~The gap is one word: those techniques fail on **another process's** window.~~
**Corrected by #20 — the gap is not the process, it is the renderer.** `GetWindowDC` +
`BitBlt` reads the window's DWM redirection surface, which holds pixels for any window
that draws through **GDI** and is empty for a D3D/DirectComposition one. Chrome and UWP
windows come back black whoever asks; Fiji's own menu popup comes back with real pixels
from another process entirely. AWT is pure GDI, so any AWT window anywhere is
capturable — see `tools/menupopup.py`.

Either way the band can be had by building a window: a Win32 window with a real `HMENU`, and
let Windows lay it out and paint it. `tools/menuband.py` is the worked example;
`docs/wayfinder/menubar-native-609x20.png` is the result.

What makes it Fiji's menu bar rather than merely *a* menu bar is that AWT's drawing
rule is short enough to reproduce exactly. `AwtMenuItem::DrawSelf` owner-draws every
item (jdk8u, `src/windows/native/sun/windows/awt_MenuItem.cpp`):

```
FillRect(rcItem, GetSysColor(COLOR_MENUBAR))
size = GetTextExtentPoint32(hDC, label)        // cx advance, cy tmHeight
x    = (rcItem.left + rcItem.right - size.cx) / 2
y    = (rcItem.top  + rcItem.bottom - size.cy) / 2
TextOut(hDC, x, y, label)                      // TA_TOP: baseline at y + tmAscent
```

with the font built at `lfQuality = DEFAULT_QUALITY` (`awt_Font.cpp:420`). So the
renderer is genuinely the OS and only the *request* is transcribed — which is a
weaker claim than a capture of Fiji itself, and it has to be earned. It is: the same
rule predicts `x = rcItem.left + 7`, which is the padding #17 measured on the running
Fiji, and a baseline at band row 15, which is where the captured labels' ink sits.
Three axes measured independently, three agreements.

**Two findings that needed the pixels.** The band is 19 px but a native menu bar costs
a window **20** — there is a border row below it, and it is the same
`GetSysColor(COLOR_MENUBAR)` grey. Fiji's own `Frame.getInsets().top` of **51** is the
independent confirmation: 31 px of caption and border, plus 19 + 1. And the whole
footprint is **(240,240,240)**, not ij1's window background of (237,237,237) — the
menu bar is Windows' surface, so PyFiji was painting the wrong grey across the row.

**Two traps.** `itemID` is meaningless for an `MF_POPUP` item — it carries the submenu
handle, not a position — so the label has to travel in `dwItemData`; getting it wrong
scrambles which label lands in which slot and still produces a plausible-looking menu
bar. And declare `argtypes` on every GDI call: without them `ctypes` passes handles as
C `int`, and a handle above 2³¹ raises `OverflowError` partway through a run, which
reads as a bug in the drawing rather than in the binding.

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
and `Tasks` (216×304) — which [#15](https://github.com/aseeber/PyFiji/issues/15) opened:
a `JScrollPane` over a **2-column `JTable`**, empty at rest and still empty through a
6-second ij1 filter, because Fiji's task monitor tracks SciJava `Task`s and a legacy
command never creates one ([`search-and-tasks.md`](search-and-tasks.md) §3). Both
windows are FlatLaf-themed, like the search dialog.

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
| **1 shortcut dropped, 1 added** | `Plugins ▸ Utilities ▸ Find Commands…` loses ij1's `L` and gets **none**; Fiji does not reassign it to the search bar but **adds a row that owns it** — `Plugins ▸ Utilities ▸ Focus Search Bar` holds keycode 76, while `Commands…` keeps 276 (Ctrl+Shift+L). Measured in [#15](https://github.com/aseeber/PyFiji/issues/15); the mechanism is §6a, read in [#109](https://github.com/aseeber/PyFiji/issues/109) |
| **1 script overridden at startup** | logged every launch: `Overriding Stack Deflicker; identifier: script:wrmtrck/Stack_Deflicker.java` |

That is the whole set. **416 of 416 ij1 commands survive**, and no menu item is
removed.

### 6a. The one mechanism that takes something away

The row above was a measured *observation* from #15 until #109 read the code, and
the code is in the same class the status-bar row already names:
`net.imagej.legacy.search.SearchBarHacker`, in `jars/imagej-legacy-1.2.0.jar`.
Read with #76's recipe — parse the constant pool for the string literals, then the
method table for which method loads them, no decompiler and no launch. The search
that found it swept **every entry of all 546 jars** for four needles at once
(`MenuShortcut`, `deleteShortcut`, `setShortcut`, `getShortcuts`, plus the two
labels); 41 classes hit and exactly one holds all four.

`addSearchBar(Object ij, IJ1Helper helper)` builds the search field — the
`MigLayout` over the ImageJ window, the `…` and `✕` buttons — and then ends with
two statements behind one flag:

```java
if (overrideShortcut) {
    nullShortcut(ij1Helper, "Plugins", "Utilities", "Find Commands...");
    ij1Helper.getShortcuts().put(Integer.valueOf(76), "Focus Search Bar");
}
```

```java
// nullShortcut(IJ1Helper, String menuLabel, String subLabel, String itemLabel):
//   three nested loops over getMenuBar(), matching each level by label, then
sub.remove(k);
row.deleteShortcut();
sub.insert(row, k);
```

Five things in that are load-bearing, and four of them were not guessable from the
measurement:

- **The remove/insert pair is not a reorder.** Both use the same `k`, so the row
  goes back exactly where it was — which is why the measurement finds
  `Find Commands…` still between its two neighbours. AWT needs the dance because
  `MenuItem.deleteShortcut` writes the field without telling the peer.
- **The two statements are independent, and neither maintains the table.**
  `nullShortcut` never touches `Menus.getShortcuts()`; the `put` never consults the
  row. Fiji's table is right because both happen to name key **76** — `bipush 76`
  is a literal in the method, not read from anywhere. Had Fiji nulled some *other*
  row's accelerator, its table would carry a stale label for a row that draws
  nothing.
- **76 is the only one of the 57 entries with no row drawing it**, and that is
  counted rather than argued: building the whole tree and collecting every drawn
  `MenuShortcut` gives 56 codes, and the table's 57th key is 76. Two ij1 methods
  write the table — `Menus.addItem` (`:422`, `:425`) and `Menus.installPlugin`
  (`:1508`, `:1511`), so it is *not* true that every entry goes through `addItem` —
  but both write it beside a row carrying the same accelerator, and every other
  entry's label is a label some row draws. This one is a raw `put` with nothing
  behind it.
- **`overrideShortcut` is a preference whose default is `true`** —
  `PrefService.getBoolean(SearchOptions.class, "overrideShortcut", true)`, the
  `iconst_1` the local is initialised with. The team's registry has a
  `HKCU\…\JavaSoft\Prefs\net\imagej\legacy\search\/Search/Options` node with **no
  values in it**, so every `SearchOptions` preference here is at its default: the
  drop is stock imagej-legacy, not a local setting. (Read-only; the node was
  enumerated, not written.)
- **The same method returns early when `style` is `"None"`** — before either
  statement, so switching the search bar off leaves ij1's `Ctrl+L` intact.

There is no `break` at any of the three levels, and there is an
`if (item instanceof Menu)` guard before the cast, so a top-level menu holding a
*leaf* of the wanted label is walked past rather than crashed on. Both are
transcribed in `pyfiji.fiji_hooks.null_shortcut`; neither is observable on this
install, where the path is unique, and the reason to carry them is that the
alternative is a claim about the install rather than about Fiji.

`IJ1Helper.initialize()` is the call site, inside a `try`/`catch` that only logs —
so the whole mechanism is best-effort in Fiji too — and it also builds
`TaskMonitorButtonHacker`, which is the other injected widget in §2.

## 7. Which inventory claims Fiji supersedes

Annotated in place in
[`imagej1-ui-inventory.md`](imagej1-ui-inventory.md). In summary:

| Inventory claim | Status |
|---|---|
| `ij.ImageJ` titled `"ImageJ"` | **superseded** — `(Fiji Is Just) ImageJ` |
| status `Panel` = `JLabel` + `ProgressBar` | **superseded** — four children in Fiji, panel 26 px not 20 |
| startup status text `ImageJ <v>; …; N commands; M macros` | **superseded** — the whole line is `(Fiji Is Just) ImageJ 2.14.0/1.54p; Java 1.8.0_322 [64-bit]; 843 commands; 17 macros`, captured by reflection in [#15](https://github.com/aseeber/PyFiji/issues/15). The count is `getPluginCount()`, not the command table's size |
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

**Then #14 diffed the whole strip rather than the triangles, and found three more.**
Two were transcription, one was the adapter, and none of them are visible in a
difference *count* — which is why that ticket reports mass, centroid and ink extent
per region instead:

- **The Point icon was the wrong branch of `Toolbar.java:410`** — one large
  crosshair where ij1 draws five small ones. See the tool-state section above: this
  was wrong against a fresh ij1 *and* against the team's prefs.
- **The `≫` sat a pixel up and left.** It is an icon *string*
  (`icons[getNumTools()-1] = "C900T0d18>T6d18>"`) and `Toolbar.java:351-354` routes
  it through `drawIcon` at `x+1, y+1` like any custom slot. PyFiji special-cased it
  and hand-decoded the glyph positions, losing the `+1,+1`. It now goes through the
  interpreter, which is both correct and less code.
- **Every antialiased stroke was ~40% too thin.** The `STROKE_NORMALIZE` fix above
  turned antialiasing *off* for axis-aligned lines, which is a workaround for the
  symptom. The cause is that Qt's width-1 pen never invokes its geometric stroker:
  a 45° line came out 0.44/0.44 where Java2D gives 0.207/1.000/0.207. Offsetting
  strokes by +0.5 with a 1.001-wide pen reproduces both halves at once, and let the
  special case go. Recorded as a revision to
  [ADR 0002](../adr/0002-gui-toolkit.md).

After those, **93.7% of comparable pixels are exactly equal**; all 2318 bevel
pixels, the pressed slot, the multi-point icon and the empty slot are pixel-identical;
and every non-text slot's ink extent matches exactly. The sheet is
[`toolbar-pyfiji-vs-fiji.png`](toolbar-pyfiji-vs-fiji.png), regenerable with
`python tools/toolbar_diff.py --sheet`.

~~What is left is **text**: Qt antialiases it with subpixel/ClearType where Java2D uses
greyscale, so PyFiji's `Dev`/`Stk`/`LUT`/`≫` carry colour fringes Fiji's do not, and
all four text slots' ink starts a pixel left of Fiji's. That is the one remaining
divergence and it is much bigger than the toolbar — it affects the menu bar, the
status line and the info line too.~~

**#16 inverted that.** ij1 uses subpixel almost everywhere — `Java2.setAntialiasedText`
sets `LCD_HRGB` and twenty files call it — and greyscale at only five sites, the
toolbar among them (see the inventory's *Text antialiasing* section). So Qt's default
was already **correct** for the status line, the info line, plots, dialogs and text
windows, and wrong only in the toolbar. The toolbar now paints through an ARGB32
buffer (`pyfiji.ui.painter.text_antialias_on`): the `≫`'s 91 colour-fringed pixels
go to **none**, its ink mass from +6.2% to −0.3%, the Developer slot's extent becomes
exact, and every non-text pixel is unchanged. Two of the four "one pixel left" slots
were the subpixel filter widening the extent rather than a positioning error.

What #16 left open is **not** antialiasing but **advance widths**:
`PreferFullHinting` reproduces Java2D's exactly, label for label, at 12, 13 and 15 px,
where `PreferNoHinting` was 8 px wide across the menu bar at 15 px and 9 px
narrow at 12 px. Java2D's own glyph pixels are committed at ij1's
four text sizes in both modes ([`text-java2d-*.png`](.), from `tools/java_text_ref.js`)
and diffable with `python tools/text_diff.py --sheet`.

**#17 then closed it, and the fix was a band rather than a setting.** Full hinting is
exact from 7 to 16 px and breaks at 17, so `pyfiji.ui.fonts.hinting_for` uses it below
17 and keeps `PreferNoHinting` above — which is every size ij1 asks for except the
19 px `≫`, the one size where full hinting also costs an ink row. `PreferNoHinting`
turned out not to be the safe default it was taken for: at 10 px it draws `T` eight
ink rows where Java2D draws seven. The text tiles went from 91.2 / 89.5 / 74.2 %
pixel agreement at 12 / 13 / 15 px to 94.2 / 93.4 / 82.1 %, the toolbar from 16844
exactly-equal pixels to 16893, and PyFiji's menu bar now reproduces the native bar's
item widths **item for item** — which needed the padding corrected to 7 px a side in
the same change, because the old 433-against-436 total was two errors cancelling.
Recorded in [ADR 0003](../adr/0003-font-faces.md); swept by `tools/hinting_sweep.py`.

## Fiji calls one ij1 method that ij1 never calls

Found by [#70](https://github.com/aseeber/PyFiji/issues/70), and it is the reason
`Plugins ▸ Macros` has five items on this desktop.

**`Toolbar.restoreTools()` (`Toolbar.java:1597-1604`) is public, static, and has no caller
anywhere in `ij/`.** Grepped over the whole tree. It calls `installStartupMacros`
(`:1606-1620`), whose three rungs are `StartupMacros.txt`, `StartupMacros.ijm` and
`StartupMacros.fiji.ijm` — sequential `if`s, each reassigning `f` before the next tests it, so
the third is reachable.

**`Menus.installStartupMacroSet` (`Menus.java:1595-1621`) is ij1's own startup path for the
same file and it cannot find Fiji's.** Its first two rungs are the same two names; its
`StartupMacros.fiji.ijm` test at `:1610` is **unreachable**, because the `File` it asks was
built from the `.txt` path two lines earlier. Fiji's install holds only `.fiji.ijm`, so on
every launch that ladder falls through to `installFromIJJar("/macros/StartupMacros.txt")` —
ij1's own bundled copy, whose four macros are all `… Built-in Tool` and therefore tools by
`MacroInstaller`'s `isTool` (the hyphen it wants is the one in `Built-in`). No menu row.

So the five items measured in `Plugins ▸ Macros` — `Set Drawing Color...`, a separator from a
macro literally named `-`, `About Startup Macros...`, `Save As JPEG... [j]` and
`Save Inverted FITS` — are **produced by ij1's own code on Fiji's trigger**. That is the
cleanest instance of this document's subject: not a class Fiji replaced, not a jar Fiji added,
but a method ij1 ships and does not use, which Fiji calls to work around a name ij1's own
ladder cannot reach.

PyFiji calls both, each where its caller calls it: `menus.install_startup_macro_set` at
`ImageJ.java:193`'s position and `toolbar.restore_tools` after it, the second declared as
Fiji's. `Commands.openStartupMacros` (`Commands.java:149-166`) is a third copy of the same
three rungs, for `Plugins ▸ Macros ▸ Startup Macros...` — so ij1 spells the ladder three
times, two of them complete, and the incomplete one is the one that runs at startup.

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


## Fiji patches ij1's bytecode, and two of those patches change the menu

[#69](https://github.com/aseeber/PyFiji/issues/69) found the mechanism the
`Toolbar.restoreTools` section below was groping for: `jars/ij1-patcher-1.2.6.jar` rewrites
`ij/Menus.class` and `ij/plugin/MacroInstaller.class` at load time, through Javassist
`replaceCallInMethod` calls whose source snippets are string constants in
`net/imagej/patcher/LegacyExtensions.class`. **Four of them move rows** — two found by #69
and two more by [#71](https://github.com/aseeber/PyFiji/issues/71), which is why this list is
worth reading before concluding that a measurement disagrees with ij1's source:

- **`LegacyExtensions.addExtraPlugins` sorts the plugins listing.** The `java.io.File.list()`
  call *inside* `Menus.getPlugins()` becomes
  `$_ = $proceed($$); if ($_ != null) java.util.Arrays.sort($_);`. So the jar iteration order
  — and with it the position of 379 of the 383 jar rows — is `String.compareTo`'s and not the
  filesystem's. `menus._listing` is where PyFiji spells it, and it is the one line of #69's
  transcription that is not ij1's. `addLuts` reads a listing the same way three hundred lines
  away and is **not** patched, which is why the two scans sort differently.
- **`LegacyExtensions.overrideStartupMacrosForFiji` finds `StartupMacros.fiji.ijm`.** It
  rewrites `new File(...)` inside `Menus.installStartupMacroSet` and `installFile(...)` inside
  `MacroInstaller.installStartupMacros`, so a `StartupMacros.txt` path becomes
  `StartupMacros.fiji.ijm` when that file exists.
- **`LegacyExtensions.suppressIJ1ScriptDiscovery` turns ij1's macro scan off entirely.**
  `insertAtTopOfMethod(ij.Menus, "private static boolean validMacroName(java.lang.String
  name, boolean hasUnderscore)", "return false;")` — so under Fiji `Menus.validMacroName` is
  **unconditionally false**, and `installMacros`, `installSubdirectorMacros` and
  `checkSubdirectory` between them contribute **no** macro rows. SciJava's script service
  claims the same files instead and registers them as `script:` rows, which is #71's 54.
  This is what closes #69's one open question: `menus.install_macros` being transcribed and
  not called is not a divergence PyFiji justifies on four measurements, it is what the patch
  does. And the `nMacros = 17` arithmetic #69 flagged as resting on an unchecked operand
  needs no operand — `installMacros` adds a transcribed **zero**, so the whole 17 is
  `installStartupMacroSet`'s.
- **`LegacyExtensions.addExtraPlugins` also appends jars ij1 never lists — and that loop
  does nothing here.** Besides the sort, it inserts at the bottom of `getPlugins()` a loop
  over `ij.IJ._hooks.handleExtraPluginJars()` that does
  `jarFiles.addElement(file.getAbsolutePath())`, so a jar outside `plugins/` would join the
  Vector `installJarPlugins` walks and its rows would come through **ij1's own**
  `installJarPlugin`. The same method strips `-sources.jar` from `jarFiles`, teaches
  `getConfigurationFile` to accept a **directory** (reading `<dir>/plugins.config`, else
  auto-generating), and makes `getSubmenuName` return null for an extra jar.

  **[#76](https://github.com/aseeber/PyFiji/issues/76) corrected the rest of this entry.**
  #69 and #71 attributed `jars/TrackMate-7.11.1.jar`'s four rows and `jars/n5-ij-3.2.3.jar`'s
  one to this loop. It returns an **empty list** on the team's install: the base
  `LegacyHooks.handleExtraPluginJars` reads the `ij1.plugin.dirs` system property and
  otherwise `$HOME/.plugins`, no class in the install's 546 jars overrides the method, and
  that directory does not exist. `Menus.jarFiles` measures **100**, which is exactly what
  `plugins/` yields alone — and `Menus.menuEntry2jarFile` names no jar for any of the five
  rows, which is the observable that says `installJarPlugin` never saw them. What does build
  them is `imagej-legacy`'s own reader; see the section below and
  `docs/wayfinder/seven-rows.md`.

**That second one half-overturns [#70](https://github.com/aseeber/PyFiji/issues/70)'s
finding**, and the correction belongs here rather than in a docstring nobody rereads. #70
established that `Menus.installStartupMacroSet`'s own `.fiji.ijm` test at `Menus.java:1610` is
unreachable — true, and still true — and concluded that `Toolbar.restoreTools` must therefore
be what puts the macro rows on screen. Under Fiji **both** paths reach the file, because the
patcher fixes `installStartupMacroSet` by rewriting a different line than the one ij1 wrote
for the purpose. `Toolbar.restoreTools` still has no caller anywhere in `ij/`, so PyFiji's
call site is not wrong; the *argument* for it was.

The lesson for later tickets: **when the running Fiji and ij1's source disagree, the patcher
is the first place to look**, and its patches are readable without a decompiler.
`docs/wayfinder/jar-plugins.md` has the bytecode-reading recipe — locate the
`replaceCallInMethod` invocations and read the four `ldc` operands that precede each, rather
than inferring the target from which strings sit next to each other in the constant pool.


## Fiji reads every `plugins.config` on the class path a second time, with its own grammar

Three more Fiji-side mechanisms, all found by
[#76](https://github.com/aseeber/PyFiji/issues/76) and all running **after**
`Menus.addMenuBar` has returned. They are read off `jars/imagej-legacy-1.2.0.jar`,
`jars/fiji-2.14.0.jar` and `plugins/Fiji_Plugins-3.1.3.jar`; the argument and the numbers are
in `docs/wayfinder/seven-rows.md`, and PyFiji spells them in `pyfiji/fiji_hooks.py`.

- **`net.imagej.legacy.DefaultLegacyHooks.addMenuItem`** is told about every row ij1 adds and
  takes **`File>Quit`** — ij1's deliberate last row, `Menus.java:265-267` — as the signal that
  the tree is finished. It then reads `ClassLoader.getResources("plugins.config")` and hands
  each matching line to `IJ1Helper.addCommand`, which appends the row with **no accelerator**
  and skips any label already in the command table. Five rows on the team's install, out of
  the two configs in `jars/`.

  **Its regex is not `Menus.parse_plugin_item`**, and the two disagree in two ways that can
  put a row on the bar twice: a `[shortcut]` bracket is part of the label to the bridge and
  not to ij1, and `getResources` answers only for an entry at a jar's **root** where
  `Menus.getConfigurationFile` takes one at any depth. No line in the install's 96 configs
  carries a bracket, so the collision is latent here; #75's synthetic fixture has one.
- **`sc.fiji.compat.MenuRefresher.overrideCommands`** inserts `Plugins ▸ Install PlugIn...`
  in front of the `Plugins` menu's **first separator** — a search, not an index — and
  retargets two commands `IJ_Props.txt` gave ij1 classes: `Compile and Run...` at
  `sc.fiji.compat.Compile_and_Run` and `Memory & Threads...` at `sc.fiji.compat.Memory`. Both
  overrides have been visible in `command-inventory.tsv`'s `entry` column since #65.
- **`fiji.Main.installRecentCommands`** runs `fiji.util.Recent_Commands` with `"install"`,
  which calls **ij1's own** `Menus.installPlugin` for `Plugins ▸ Shortcuts ▸ *recent commands`
  and its `Ctrl+9`. `installPlugin`'s last statement writes the row into `pluginsPrefs`, which
  `savePlugins` puts in `IJ_Prefs.txt` — so that file's `plugin03` line is this call's
  **receipt** and not the row's source, which is how three tickets came to read it backwards.

`MenuRefresher` reaches the bar through `DefaultLegacyPostRefreshMenus`, a
`LegacyPostRefreshMenus` service that `DefaultLegacyHooks.runAfterRefreshMenus()` iterates —
so both of the last two run again on `Plugins ▸ Utilities ▸ Refresh Menus`, and both are
idempotent for that reason.
