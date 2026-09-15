# ImageJ1 UI surface inventory

The fidelity target for PyFiji. Produced for [Inventory ImageJ1's UI surface — the classes that define what the user sees](https://github.com/aseeber/PyFiji/issues/3), part of the map [PyFiji: pure-Python ImageJ/Fiji with an identical GUI](https://github.com/aseeber/PyFiji/issues/1).

Fiji's interface is the **specification**, not a starting point for design. Every prototype and implementation ticket measures against this document; where this document and the running Fiji disagree, the running Fiji wins and this document is wrong — record the correction here.

## Provenance

| | |
| --- | --- |
| Source | [`imagej/ImageJ`](https://github.com/imagej/ImageJ) — the ImageJ1 (`ij1`) Java source |
| Version | `1.54u` (`ij/ImageJ.java`, `VERSION`) |
| Commit read | `4c4975d6df7cf89334e7bc7bb56c48f7b204f244`, dated 2026-07-22 |
| Method | Full local clone, read directly. No claim here rests on the ImageJ wiki, documentation, or recollection. |

**Why ImageJ1 and not ImageJ2.** ij1 is the code whose windows the team actually looks at. ImageJ2 wraps ij1 in a different architecture but the familiar windows — the toolbar, the image window, `GenericDialog` — are ij1 classes.

**Citation convention.** Claims cite the ij1 source as a repo-relative path and line, e.g. `ij/gui/ImageCanvas.java:412`. Prefix with `https://github.com/imagej/ImageJ/blob/4c4975d/` to open one. Line numbers are pinned to the commit above; they drift against `master`.

## What this document is not

- **Not Fiji.** Fiji is ij1 plus a launcher, an updater, the Script Editor, and a large plugin set. This inventory covers ij1 only. ~~Fiji-specific UI is unmeasured — see *Known gaps*.~~ **The Fiji delta has now been measured** against the real install at `C:\Utility\Fiji.app` (Fiji 2.14.0 / ij1 1.54p): see [`fiji-vs-imagej1.md`](fiji-vs-imagej1.md). The headline is that Fiji adds **no** top-level menu and removes **nothing**, so this document's structure holds; what it supersedes is flagged inline below with **▸ Fiji:** notes. Note the version skew — this document was read from ij1 **1.54u**, the measured install runs **1.54p**.

  **Read the ▸ Fiji notes as the spec, not as trivia.** When they were written, ij1 was the target and they were asides. [ADR 0005](../adr/0005-fiji-window-target.md) has since made **the Fiji window** the fidelity target and pinned the version at **1.54p**, so where a ▸ Fiji note disagrees with the surrounding ij1 text, the note wins and the ij1 text is background. This document stays an ij1 inventory — that is still what it is for, since ij1's classes draw nearly everything — but it is no longer the last word on the main window.
- **Not a plan.** It records what exists, not what PyFiji should build or in what order.
- **Not numeric behaviour.** Only what the user sees. Whether `scikit-image` reproduces ij1's arithmetic is a separate open question on the map.

## The size of the surface

Line counts at the commit above, as a scale check on the reimplementation:

| Package | Files | Lines | What lives here |
| --- | --- | --- | --- |
| `ij/gui` | 49 | 27,799 | Windows, canvas, ROIs, dialogs, plots — the bulk of the visible surface |
| `ij` | 20 | 12,780 | `ImageJ` main frame, `Menus`, `ImagePlus`, `IJ`, `Prefs`, `Undo` |
| `ij/plugin/frame` | 16 | 12,325 | The non-modal tool windows: ROI Manager, B&C, Threshold, Recorder, Editor |
| `ij/text` | 3 | 1,695 | Log window and Results table |
| **UI subtotal** | **88** | **54,599** | |
| `ij/plugin` | 132 | 43,521 | Commands behind the menu items |
| `ij/process` | 33 | 15,761 | Pixel operations; reaches the UI via display-range mapping |
| `ij/plugin/filter` | 42 | 13,548 | Filters, incl. the dialog-preview mechanism |
| `ij/macro` | 15 | 12,267 | Macro interpreter — the contract the Recorder writes to |
| `ij/io` | 20 | 8,686 | Readers/writers and the open/save dialogs |
| `ij/measure` | 8 | 4,766 | `ResultsTable`, calibration |

Roughly **55k lines define what the user sees**. The ten largest single files, which is where the difficulty concentrates:

| File | Lines |
| --- | --- |
| `ij/gui/Plot.java` | 4,136 |
| `ij/plugin/frame/RoiManager.java` | 2,829 |
| `ij/gui/Roi.java` | 2,820 |
| `ij/gui/Toolbar.java` | 2,077 |
| `ij/gui/GenericDialog.java` | 1,958 |
| `ij/plugin/frame/Editor.java` | 1,779 |
| `ij/gui/ImageCanvas.java` | 1,753 |
| `ij/gui/PolygonRoi.java` | 1,618 |
| `ij/plugin/frame/ColorThresholder.java` | 1,444 |
| `ij/plugin/frame/ContrastAdjuster.java` | 1,379 |

## Contents

| Section | What it covers |
| --- | --- |
| Cross-cutting | GUI scale, fonts, window placement, appearance preferences, platform branching. Read first — it applies to every section below. |
| The main window | Frame, menu bar and `IJ_Props.txt` grammar, toolbar geometry and tools, status line and progress bar, global key dispatch |
| The image window | The frame around a canvas: info line, title bar, sizing and cascade, zoom-at-window-level, stack/hyperstack sliders, closing |
| The canvas | The pixel pipeline: paint order, coordinate systems, interpolation, display-range mapping, mouse behaviour, cursors, status readout |
| ROIs and overlays | The ROI class hierarchy, drawing appearance, handles, interaction and composition, `Overlay`, the ROI Manager |
| Dialogs | `GenericDialog` as an API to reproduce exactly, its layout and macro coupling, preview mechanism, other dialog surfaces |
| Distinctive affordances | Log and Results windows, the Editor, keyboard shortcuts, the Recorder, the non-modal tool windows, small habitual behaviours, preferences |
| Plot and histogram windows | Plot/histogram surface, plus a judgement on which parts are load-bearing |
| Known gaps | What this document deliberately does not cover |

**Zoom is split deliberately.** The image-window section answers "does the window grow or does the image scroll?"; the canvas section owns the zoom-level list, the anchor stickiness and `srcRect` arithmetic. The 23-level list appears in both.

## The twelve things most likely to be got wrong

Synthesised across all sections, ordered roughly by blast radius. Each is a place where the obvious implementation is visibly or behaviourally wrong.

| # | The trap | The reality |
| --- | --- | --- |
| 1 | Animating the selection outline as "marching ants" | **ij1 has no marching ants.** There is no dash array, no timer, no animation anywhere in `ij/` — the only dash-related line copies a user-supplied stroke's dash array (`ij/gui/Roi.java:2178`). The active selection is a static solid 1-px yellow (`Roi.java:71-72`). Animating it *is* the fidelity bug. |
| 2 | Rescaling pixels to apply brightness/contrast | For 8-bit, display range is a **256-entry `IndexColorModel` rewrite**, never a pixel change (`ij/process/ByteProcessor.java:433-473`). The three types use three different formulas — `256.0*(i-min)/(max-min)` for 8-bit, `256.0/(max-min+1)` for 16-bit, `255.0/(max-min)` for 32-bit. Not a typo; preserve per type. |
| 3 | Using `floor`, `//` or Python's `round()` for screen↔image coordinates | Every conversion truncates **toward zero**; `offScreenX` (pixel centre, truncate) and `offScreenX2` (pixel border, `Math.round` = `floor(x+0.5)`) are semantically different and used for different jobs. Python's banker's `round()` is wrong wherever the source says `Math.round`. Get this wrong and every click lands a pixel off. |
| 4 | Treating `GenericDialog` as a widget container with named fields | It is a **positional queue**. `getNextXxx()` reads in strict `addXxx()` order with no name lookup and no bounds check; `addSlider` shares the numeric queue; a preview checkbox consumes a checkbox slot. Because some `addXxx` calls are platform-conditional, the correct read order can differ per platform (`ij/plugin/AppearanceOptions.java:112-126`). |
| 5 | Building the image window's info line as a label or status widget | It is not a widget at all. `getInsets()` is overridden to add `TEXT_GAP` (11 px) to `insets.top`, and `paint()` draws the text into that band. Every window-size calculation is therefore native insets + text gap + small-image padding. |
| 6 | Adding pan scrollbars to image windows | Image windows have **no pan scrollbars**. The only scrollbars are the c/z/t stack sliders; panning is `srcRect` manipulation plus the zoom indicator. Zoom grows the window only while the result still fits the screen; past that the image scrolls inside a fixed window. |
| 7 | Smoothing zoomed-in images | The interpolation switch is at exactly magnification 1.0, and `Prefs.interpolateScaledImages` is **off** by default: zooming *in* is nearest-neighbour, zooming *out* is always quality-rendered, and at exactly 1.0 no hint is set at all (`ij/gui/ImageCanvas.java:249-259`). A port that smooths on zoom-in looks nicer and is wrong. |
| 8 | Reproducing the menu font as SansSerif | `Menus.getFont()` asks for `"SanSerif"` — a **typo** (`ij/Menus.java:1699`). Java silently falls back to the `Dialog` logical font, so the real menu font is not SansSerif. Reproducing the font means reproducing the mistake. |
| 9 | Centring dialogs and windows on screen | `GUI.center()` centres horizontally but places windows at **one quarter** of the available height (`ij/gui/GUI.java:31-33`). Every "centred" ImageJ window sits high. Found independently while reading both `GUI` and `GenericDialog`. |
| 10 | Drawing ROI handles at a fixed size, or scaling them with zoom | Handle size keys off the selection's **apparent on-screen area** — thresholds 7500/1500 px² for area ROIs, 150/50 for lines — giving 7×7 / 5×5 / 3×3 handles (`ij/gui/Roi.java:1444-1486`). Grab tolerance additionally depends on whether the screen is wider than 1280 px. |
| 11 | Deriving menus from a declarative table, and treating labels as display text | The menu bar is built **imperatively** in `Menus.addMenuBar()`; `IJ_Props.txt` supplies only submenu *contents*. Labels are primary keys in one flat table, so they must be globally unique — ImageJ disambiguates with **trailing spaces** (`Text Image... `, `Install... `). Those spaces are load-bearing. Uppercase `[X]` shortcuts mean Ctrl+**Shift**+X via a `keyCode+200` encoding. |
| 12 | Retrofitting the Recorder after the command dispatcher works | The Recorder **is** the macro-visible contract of every command, and `Recorder.saveCommand()` carries roughly twenty hand-tuned special cases (command renames, injected `setForegroundColor`, `saveAs()` collapsing, some commands recorded commented-out). It has to be built alongside the dispatcher. |

Runners-up, each documented in its section: `drawRect(x,y,w,h)` spans `w+1` device pixels; `update(Graphics)` is overridden so the canvas never clears itself; a Plot **is** an `ImagePlus` backed by a real raster, and three behaviours read that raster back; Undo is a single static slot with a 200 MiB cap; the ROI↔slice association is encoded in the ROI Manager's **label text** and parsed back out; and there is a 9-px unclickable gap in the toolbar at x 360–368.

## Cross-cutting: scale, fonts, placement, preferences

Read this before the per-component sections. These five mechanisms cut across every window in ij1, so a decision about any of them propagates everywhere. They were compiled directly rather than by a per-component pass, because no single component owns them.

### The UI font

There is essentially one UI font, declared once and shared:

| Constant | Value | Cite |
| --- | --- | --- |
| `ImageJ.SansSerif12` | `new Font("SansSerif", Font.PLAIN, 12)` | `ij/ImageJ.java:85` |
| `ImageJ.SansSerif14` | `new Font("SansSerif", Font.PLAIN, 14)` | `ij/ImageJ.java:87` |
| `GUI.DEFAULT_FONT` | aliases `ImageJ.SansSerif12` | `ij/gui/GUI.java:11` |

`SansSerif` is a **Java logical font name**, not a real family — the JVM maps it per platform (typically Arial on Windows, Helvetica/Liberation Sans elsewhere). Any reimplementation must choose a concrete family, and that choice changes text metrics, which in turn changes computed widget sizes throughout.

### Text antialiasing: subpixel almost everywhere, greyscale at five sites

**`Java2.setAntialiasedText(g, true)` sets `VALUE_TEXT_ANTIALIAS_LCD_HRGB`, not greyscale** (`ij/util/Java2.java:26`; the greyscale line directly above it is commented out, with a stale `isMacOSX()` guard). **Twenty files call it**, so subpixel is ij1's common case:

`ColorChooser`, `HistogramPlot`, `HistogramWindow`, **`ImageWindow`** (the info line, `:298`), `MultiLineLabel`, `Plot`, `PointRoi`, `TextRoi`, `macro/Functions`, `ParticleAnalyzer`, `StackLabeler`, `ColorPicker`, `HyperStackMaker`, `MontageMaker`, `ScaleBar`, `SurfacePlotter`, `ImageProcessor`, `text/TextCanvas`, `VirtualStack`.

Greyscale `VALUE_TEXT_ANTIALIAS_ON` appears at exactly **five** sites, each naming the constant literally:

| Site | Cite (1.54p) | Note |
| --- | --- | --- |
| Toolbar | `ij/gui/Toolbar.java:294` | unconditional |
| `GenericDialog` message text | `ij/gui/MultiLineLabel.java:105` | via its *own* `setAntialiasedText`, not `Java2`'s; skipped on Linux (`:95`) |
| Canvas overlay labels | `ij/gui/ImageCanvas.java:406` | only when the label font is **over 12 px** |
| LUT viewer plot | `ij/plugin/filter/LutViewer.java:50` | |
| Memory monitor | `ij/plugin/frame/MemoryMonitor.java:50` | |

And one site turns antialiasing **off**: `ij/process/ImageProcessor.java:1477`, which is text burned into pixel data rather than chrome.

Two more text surfaces are not Java2D's at all, and a reimplementation that draws its own widgets has to supply what the platform was supplying:

- **The status line is a Swing `JLabel`** (`ij/ImageJ.java:177`), so it takes `Toolkit.getDesktopProperty("awt.font.desktophints")` — `LCD HRGB, contrast 120` on the measured machine, i.e. subpixel.
- **The menu bar is a native `java.awt.MenuBar`** (`ij/Menus.java:859`), measured *and* drawn by Windows, so no Java2D reference — of either kind — is evidence about it. ~~And therefore no reference at all.~~ **There is one now**, and it is not Java2D's: [#19](https://github.com/aseeber/PyFiji/issues/19) captured a native band by building a Win32 window with a real `HMENU` and reproducing AWT's owner-draw rule, because `GetWindowDC` + `BitBlt` works on a window in our *own* process where `PrintWindow` returns black. See `docs/wayfinder/menubar-native-609x20.png` and `tools/menuband.py`. ~~Neither its glyph rendering nor its item widths are Java2D's.~~ **Half of that is wrong, and it is the useful half.** Its glyph *rendering* is indeed Windows', but its item **widths** are Java2D's to the pixel, because Java2D's grid-fitted advances and GDI's are the same integers: `GetTextExtentPoint32` for Arial at a 15 px em gives `23 25 40 55 51 48 53 29` for the eight labels, which is exactly `FontMetrics.stringWidth` in Fiji's own JVM. Measured on the running bar with `GetMenuItemRect`, every item is its label width **+ 14 px**, uniformly — total 436, band height 19 px, and the band is *outside* the frame's 609×57 client area because Windows puts a native menu bar in the non-client region. **#19 adds the row the band does not include:** a native menu bar costs a window **20** px, the 19 px band plus a 1 px border below it, confirmed by Fiji's own `Frame.getInsets().top` of 51 (= 31 caption and border + 19 + 1). The whole 20 px is `GetSysColor(COLOR_MENUBAR)` = (240,240,240), *not* ij1's window background. Pinned in `pyfiji.fiji_menubar`, re-measurable with `tools/native_menubar.py`, and established by [Match Java2D's grid-fitted advance widths, or keep the nine-row chevron](https://github.com/aseeber/PyFiji/issues/17).

Measured with `jjs` from Fiji's bundled JRE — see [`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §3 for the recipe, which needs no Fiji launch at all, and its fourth subsection for the Win32 route to the menu bar.

One correction to trap #8 and to the AWT note in §"Platform-specific behaviour" below, both of which say the menu font is reproduced by reproducing a typo: that is right, and it is also **not conditional**. `Menus.java:268` only calls `mbar.setFont` when `fontSize!=0 || scale>1.0`, which reads like a branch that might not fire — but `defaultFontSize = IJ.isWindows()?15:0` (`ij/Menus.java:80`) makes it unconditional on Windows, and the measured install names `menu.size=15` in `IJ_Prefs.txt` besides. Off the Windows target, with no such preference, `mbar.setFont` is **never called** and the bar inherits the desktop's menu font.

### GUI scale — a global multiplier on 19 UI classes

`Prefs.getGuiScale()` (default `1.0`, `ij/Prefs.java:216`; key `gui.scale`, `ij/Prefs.java:39`) is consulted by **19 classes** across `ij`, `ij/gui` and `ij/plugin/frame` — including `GenericDialog` (6 sites), `GUI` (6), `Toolbar`, `Roi`, `PolygonRoi`, `ScrollbarWithLabel`, `Plot`, `ContrastAdjuster` and `ThresholdAdjuster`.

Scaling is **font-size-driven, not a geometric transform**. `GUI.scale(Component)` walks a container tree and calls `font.deriveFont(scale*font.getSize())` on each leaf (`ij/gui/GUI.java:174-199`); widget sizes then follow from text metrics. Swing components get extra handling because they may already be scaled by the platform: `GUI.scale(JComponent)` bails out if the component's font is already larger than 12pt, and multiplies `JTable` row height / `JList` fixed cell height by `guiScale * 0.9` (`ij/gui/GUI.java:239-258`).

Exposed as **Edit ▸ Options ▸ Appearance**, field `"GUI scale (0.5-3.0):"` (`ij/plugin/AppearanceOptions.java:51`). The mapping is **not linear** in any obvious way — the dialog's own help text says set 1.5 to *double* tool-icon size and 2.5 to *triple* it (`ij/plugin/AppearanceOptions.java:53`). Changing it requires an ImageJ restart to resize the main window on every platform except macOS (`ij/plugin/AppearanceOptions.java:82-91`).

**Consequence for PyFiji.** Honouring `gui.scale` is not a late polish item: it is threaded through the geometry of every window. Deciding to fix it at 1.0 is legitimate, but must be a recorded decision, because scaled and unscaled code paths differ in more than size — e.g. the image window's info line only sets an explicit `SansSerif 12*SCALE` font when `SCALE>1.0`, and otherwise inherits (`ij/gui/ImageWindow.java:298-299`).

### Window placement — "centered" is one quarter down

`GUI.center()` centres horizontally but places the window at **one quarter** of the available height, not half (`ij/gui/GUI.java:31-33`):

```
left = bounds.x + max(0, (bounds.width  - window.width ) / 2)
top  = bounds.y + max(0, (bounds.height - window.height) / 4)
```

Every "centered" ImageJ window therefore sits noticeably high on screen. This was found independently while inventorying both `GUI` and `GenericDialog`, and it is exactly the sort of detail that reads as "wrong" without anyone being able to say why. `bounds` comes from `getMaxWindowBounds`, which deducts OS taskbar/menu-bar insets via `Toolkit.getScreenInsets` and is multi-monitor aware (`ij/gui/GUI.java:60-122`). Headless returns a zero rectangle (`ij/gui/GUI.java:61-62`).

### Appearance preferences that visibly change the UI

All persisted in `IJ_Prefs.txt` (`ij/Prefs.java:28`), searched for in the working directory then the ImageJ directory (`ij/Prefs.java:411-427`). Set via Edit ▸ Options ▸ Appearance (`ij/plugin/AppearanceOptions.java:31-53`):

| Preference | Default | Visible effect |
| --- | --- | --- |
| `interpolateScaledImages` | off (`ij/Prefs.java:72`) | Smoothing of zoomed images — see the canvas section; interacts with the magnification threshold |
| `open100Percent` | off (`ij/Prefs.java:74`) | Images open at 100% rather than fit-to-screen |
| `blackCanvas` | off (`ij/Prefs.java:82`) | Image window background black instead of grey |
| `noBorder` | off (`ij/Prefs.java:102`) | Removes the image border |
| `useInvertingLut` | off (`ij/Prefs.java:90`) | New 8-bit images get an inverting LUT (white=0) |
| `antialiasedText` | off (`ij/Prefs.java:70`) | Text antialiasing |
| `antialiasedTools` | **vestigial — always `true`** (`ij/Prefs.java:92`) | *Not a live knob.* Declared `true` and included in `defaultOptions` (`:552`), but never decoded from the options bitfield, never saved back, and never read by any drawing code — its only other reference in the tree is a diagnostics dump (`ij/plugin/JavaProperties.java:109`). Toolbar antialiasing is unconditional (`ij/gui/Toolbar.java:293-294`) |
| `alwaysOnTop` | — | Main window floats above others |
| `autoContrast` | — | Auto-contrast when opening stacks |
| `nonBlockingFilterDialogs` | off (`ij/Prefs.java:191`) | Filter dialogs become non-modal — changes dialog *behaviour*, not just looks |
| `noClickToGC` | off (`ij/Prefs.java:138`) | Disables click-status-line-to-garbage-collect |
| `useFileChooser` | off (`ij/Prefs.java:150`) | Java file chooser instead of the native one |
| `dialogCancelButtonOnRight` | — | **Linux only**: swaps OK/Cancel order (`ij/plugin/AppearanceOptions.java:38-39`) |
| Menu font size | — | **Not macOS**; Windows warns above 17pt (`ij/plugin/AppearanceOptions.java:44-48`) |

### There is no single ImageJ appearance — 128 platform conditionals

> **Resolved:** the target is now the **Windows** branch at `gui.scale` 1.0, rendered identically on every OS, judged perceptually. See [`docs/adr/0001-fidelity-target.md`](../adr/0001-fidelity-target.md) for the decision and a table of what the Windows branch means concretely. When this document describes a per-platform fork, read the Windows arm as the specification and the others as background.

`IJ.isWindows()` / `isMacOSX()` / `isLinux()` appear **128 times** in the UI packages (`ij`, `ij/gui`, `ij/plugin/frame`, `ij/text`), concentrated in:

| File | Conditionals |
| --- | --- |
| `ij/plugin/frame/Editor.java` | 22 |
| `ij/gui/GenericDialog.java` | 19 |
| `ij/plugin/frame/RoiManager.java` | 7 |
| `ij/Prefs.java` | 7 |
| `ij/ImageJ.java` | 7 |
| `ij/Menus.java` | 7 |
| `ij/gui/Toolbar.java` | 6 |

They are not all cosmetic. They change button order, field widths (`GenericDialog` subtracts 2 columns from numeric fields on Windows), which widgets exist at all, the menu bar's location on macOS, and scrollbar colours (`GUI.fixScrollbar` sets background `(245,245,245)` on Windows to work around an OpenJDK bug — `ij/gui/GUI.java:264-267`).

**Consequence for PyFiji: "identical" needs a named target platform.** ij1 does not have one appearance to be identical *to*. The team's machines fix this in practice, but it has to be stated, because it decides which of 128 branches is the specification and which are irrelevant. This is an open question, not something this inventory can settle.

### `AppearanceOptions` as a worked example of the dialog contract

Worth reading as a specimen. Its `dialogItemChanged` reads values back in strict add-order, and because several `addCheckbox` calls are platform-conditional, **the correct read sequence differs per platform** (`ij/plugin/AppearanceOptions.java:112-126`). It is the clearest demonstration of the positional `addXxx`/`getNextXxx` coupling described in the dialogs section, and of why that coupling is dangerous to reproduce casually.

## The main window

### Frame identity, layout and widgets

`ij.ImageJ` **is** an AWT `Frame` (not a Swing `JFrame`) titled `"ImageJ"`, `ij/ImageJ.java:77,148`. Version constants: `VERSION="1.54u"`, `BUILD="8"` (`ij/ImageJ.java:81-82`).

| Property | Value | Source |
|---|---|---|
| Layout | `BorderLayout`; toolbar in `Center`, status bar in `South`. No North component — the menu bar is the frame's native menu bar (`setMenuBar`) | `ImageJ.java:165,170,187`; `Menus.java:271` |
| Frame background | `Color(237,237,237)` = `#EDEDED` (`ImageJ.backgroundColor`, public static, reused everywhere) | `ImageJ.java:83,161` |
| Resizable | `false` | `ImageJ.java:200` |
| Sizing | `pack()` only — total size = toolbar 609×31 + status bar + insets + menu bar. Measured on Fiji: frame **625×116**, client 609×57, `insets` top 51 / sides 8 / bottom 8 (#19) | `ImageJ.java:202` |
| Always on top | `setAlwaysOnTop(Prefs.alwaysOnTop)` at startup | `ImageJ.java:201` |
| Icon | `microscope.gif` from the jar root, Windows only | `ImageJ.java:199,289-294` |
| Focus traversal | `setFocusTraversalKeysEnabled(false)` — Tab is a command, not focus movement | `ImageJ.java:192` |
| Fonts | `SansSerif12`/`SansSerif14` public constants; status line `SansSerif PLAIN (int)(13*guiScale)` | `ImageJ.java:85-87,179` |

Widget creation order: `Prefs.load` → `new Menus(...)`/`addMenuBar()` → `installPopupMenu` (image right-click menu) → `BorderLayout` → `Toolbar` → status `Panel` (`BorderLayout`, fg black, bg `#EDEDED`) containing `statusLine` (`javax.swing.JLabel`) in `Center` and `ProgressBar` in `East` → `IJ.init` → key/window listeners → `installStartupMacroSet()` (adds custom tools) → pack/place/show (`ImageJ.java:160-204`). A Windows-specific workaround then calls `pack()` a **second** time after a 10 ms wait when height>108 or Java≥10, and force-enables `Prefs.useJFileChooser` (`ImageJ.java:208-214`).

> **▸ Fiji:** three of these are superseded, measured in
> [`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §2. The **title** is
> `(Fiji Is Just) ImageJ`, not `"ImageJ"`. The **status `Panel` has four children,
> not two** — Fiji injects a 142×26 search field
> (`net.imagej.legacy.search.SearchBarHacker`) and a 20×20 `JProgressBar`
> (`…legacy.task.TaskMonitorButtonHacker`), which also pushes ij1's
> `ProgressBar` from x=479 to x=327 and makes the panel 26 px tall instead of 20.
> The **outer window is therefore 625×116 against ij1's 625×110** — the only
> geometry difference, and all of it status-bar height. Background `#EDEDED`,
> insets `t51 l8 b8 r8`, the `JLabel`, and the toolbar's 609×31 were all
> **confirmed live in both**.

### Placement, close and quit

`getPreferredLocation()` (`ImageJ.java:296-310`): use saved `ij.x`/`ij.y` prefs if both are inside `GUI.getMaxWindowBounds()` and at least 75 px from its right/bottom edge; otherwise `ijWidth = toolbarPreferredWidth+10` (=619), `percent = maxBounds.width>832 ? 0.8 : 0.9`, `x = (int)(percent*(maxBounds.width-ijWidth))` clamped to ≥10, `y = maxBounds.y`. On a 1920-wide screen that is x≈1040 — the window sits toward the top-right. Location is saved to prefs on quit (`ImageJ.java:723-727`).

Clicking anywhere on the frame/status line/progress bar (`mousePressed`, `ImageJ.java:403-410`): `Undo.reset()`, `System.gc()` unless `Prefs.noClickToGC`, then status = `version()+IJ.freeMemory()`, e.g. `ImageJ 1.54u8; Java 1.8.0_322 [64-bit]; 61MB of 12000MB (0%)` (`ImageJ.java:416-418`, `IJ.java:929-939`).

Closing the frame (`windowClosing`, `ImageJ.java:669-676`) runs `Quit` if any command listeners are registered, else `quit()`, which runs on a separate `NORM_PRIORITY` thread (`ImageJ.java:704-710`); `run()` (`ImageJ.java:828-874`) scans for unsaved images and changed `Editor`s; if the user closed via the window button, nothing is dirty, and the Window menu has more than `WINDOW_MENU_ITEMS` (6) entries, it asks in a `GenericDialog` titled `ImageJ`: `Are you sure you want to quit ImageJ?`. Then close all windows → save window locations → `Prefs.savePreferences` → `IJ.cleanup` → `dispose` → `System.exit(0)`.

Drag-and-drop targets are installed by `ij.plugin.DragAndDrop` on the frame, the toolbar and the status bar (`DragAndDrop.java:29-32`). `dragEnter` sets status `<<Drag and Drop>>`; `dragOver` sets `<<Open as virtual stack or text image>>` when the pointer is within `buttonSize + buttonSize/3` = **40 px** of the frame's right edge, which switches TIFF/AVI/txt/folder drops to virtual-stack opening (`DragAndDrop.java:122-140,171-186`). `dragExit` clears the status line.

### Keyboard focus: the main window is the global key dispatcher

`ImageJ` implements `KeyListener` and registers itself on the frame, the toolbar, the status line and the progress bar (`ImageJ.java:169,180,184,190`). Crucially it is *also* added as key listener to every `ImageWindow` (`ij/gui/ImageWindow.java:98`), every `ImageCanvas` (`ij/gui/ImageCanvas.java:107`), stack sliders, and most plugin frames — so one `keyPressed` implementation serves all windows and always acts on `WindowManager.getCurrentImage()`.

`keyPressed` (`ImageJ.java:425-581`) resolution order:
1. Ignore if `e.isConsumed()`; return early for bare Ctrl/Shift; return for Cmd+H on macOS.
2. If the current image has a `TextRoi`, printable chars (32-255, `\b`, `\n`) are typed into the ROI; Alt+`u`/`m` → micron symbol, Alt+`A` → angstrom (`ImageJ.java:447-467`).
3. One-character macro shortcuts from `Menus.getMacroShortcuts()` (uppercase = keyCode+200).
4. Menu shortcuts from `Menus.getShortcuts()`, gated by `!Prefs.requireControlKey || control || meta || F1-F12 || numpad || arrow`, and never for `keyChar=='+'`; Shift adds 200 to the key code.
5. Hard-coded chars: `<`/`,` → `Previous Slice [<]`, `>`/`.`/`;` → `Next Slice [>]` (stacks only), `+`/`=` → `In [+]`, `-` → `Out [-]`, `/` → `Reslice [/]...`. Hard-coded key codes: Tab → `WindowManager.putBehind()`; Backspace/Delete (no modifiers) → delete overlay ROI else `Clear` with `hotkey=true`; arrows → next/previous slice for stacks, else `roi.nudge()` (Alt or Ctrl → `nudgeCorner`); Esc → abort plugin/macro; **Enter → `WindowManager.toFront(this)`**, i.e. Enter always summons the main window. `keyTyped` handles `\` (and chars 171, 223): `Start Animation [\]`, or `Animation Options...` with Alt (`ImageJ.java:631-642`).

Menu `actionPerformed` de-duplicates the AWT accelerator firing twice: a command is ignored if it equals `lastKeyCommand` and less than 200 ms have elapsed since `keyPressedTime` (`ImageJ.java:376-384`).

### Menu bar construction and top-level menus

The menu bar is built imperatively in `Menus.addMenuBar()` (`ij/Menus.java:96-284`), *not* declared in `IJ_Props.txt`. Top-level menus, in creation order:

`File`, `Edit`, `Image`, `Process`, `Analyze`, `Plugins`, `Window`, `Help`

`getMenu(name,…)` creates the `MenuBar` lazily and `mbar.add()`s each top-level menu, except `Help`, which is installed with `mbar.setHelpMenu()` (`Menus.java:876-885`). `Toolbar.addPluginTools` relies on `menuBar.getMenu(5)` being `Plugins`, confirming the index order (`ij/gui/Toolbar.java:1362-1364`).

Menu font: `defaultFontSize = IJ.isWindows()?15:0`; `fontSize = Prefs.getInt(Prefs.MENU_SIZE, default)`; `mbar.setFont(getFont())` only if `fontSize!=0 || guiScale>1` (`Menus.java:80,93,268-269`). `getFont()` = `new Font("SanSerif", PLAIN, round(size*scale))` with size 13 when `fontSize==0`, floor 7, and a Windows cap of 17 pt (`Menus.java:1688-1701`). `setFontSize` clamps to 9…24 (`Menus.java:1672-1676`). Every submenu and item on Windows additionally gets `setFont(getCachedFont())` via `fixFontSize` (`Menus.java:1763-1767`).

### Submenu structure, one level down

| Menu | Items in order (`>` = submenu, `—` = separator) |
|---|---|
| File | `New>`, Open… (^O), Open Next (^⇧O), `Open Samples>`, `Open Recent>`, `Import>`, `Show Folder>`, —, Close (^W), Close All (^⇧W), Save (^S), `Save As>`, Revert (^⇧R), —, Page Setup…, Print… (^P), [plugins], —, Quit |
| Edit | Undo (^Z), —, Cut (^X), Copy (^C), Copy to System, Paste (^V), Paste Control…, —, Clear, Clear Outside, Fill (^F), Draw (^D), Invert (^⇧I), —, `Selection>`, `Options>` |
| Image | `Type>` (9 `CheckboxMenuItem`s and a — after `RGB Color`, so **10 rows**; the "10 `CheckboxMenuItem`s" here was wrong and cost PyFiji that row until #22), —, `Adjust>`, Show Info… (^I), Properties… (^⇧P), `Color>`, `Stacks>`, `Hyperstacks>`, —, Crop (^⇧X), Duplicate… (^⇧D), Rename…, Scale… (^E), `Transform>`, `Zoom>`, `Overlay>`, —, `Lookup Tables>` |
| Process | Smooth (^⇧S), Sharpen, Find Edges, Find Maxima…, Enhance Contrast…, `Noise>`, `Shadows>`, `Binary>`, `Math>`, `FFT>`, `Filters>`, —, `Batch>`, Image Calculator…, Subtract Background…, Repeat Command (^R) |
| Analyze | Measure (^M), Analyze Particles…, Summarize, Distribution…, Label, Clear Results, Set Measurements…, —, Set Scale…, Calibrate…, Histogram (^H), Plot Profile (^K), Surface Plot…, `Gels>`, `Tools>` |
| Plugins | `Macros>`, `Shortcuts>`, `Utilities>`, `New>`, Compile and Run…, `Install… ` (^⇧M), then a separator + user plugins/macros inserted alphabetically |
| Window | Show All (^]), `Main Window [enter]` (`[return]` off Windows), `Put Behind [tab]`, Cascade, Tile, — (=`WINDOW_MENU_ITEMS`=6), non-image windows, image windows as `CheckboxMenuItem`s |
| Help | ImageJ Website…, —, Dev. Resources…, Macro Functions…, `Examples>`, —, Update ImageJ…, Release Notes…, Refresh Menus, —, `About Plugins>`, About ImageJ… |

`Image>Stacks` also carries `Animation>` and `Tools>` submenus, appended after its 17 props items (`Menus.java:176-178`). `Image>Type` items are checkbox items whose state is refreshed by `Menus.updateMenus()`; only the entry matching the current image type is checked, and all are cleared when no image is open (`Menus.java:1252-1306`). The same method rewrites the Window menu's image checkboxes so exactly the current image is checked (`Menus.java:1309-1317`). `Help>Examples` is built in code with submenus Plots, Tools, Macro, JavaScript, BeanShell, Python, Java, Games, then a separator, an `Autorun Examples` checkbox, and `Open as Panel` (`Menus.java:286-419`, `ImageJ.java:395-396`).

### `IJ_Props.txt` format

A `java.util.Properties` file (`#` comments) that declares the **contents** of submenus only. Keys are `<prefix><two digits>` starting at `01`; the loader scans 1…99 and stops at the first missing index (`Menus.java:490-500`). `addSubMenu(parent,name)` derives the prefix from the submenu name: lowercase, truncated at the first space (`Menus.java:484-489`) — hence `Animation_`/`Tools_` are named with a trailing underscore so their prefixes (`animation_`, `tools_`) do not collide with `Analyze>Tools`'s `tools` prefix.

Value grammar (`Menus.addPluginItem`, `Menus.java:532-570`):

```
prefixNN="Label[shortcut]",fully.qualified.ClassName("optionalArg")
prefixNN=-                       →  separator
plug-inNN=>"Submenu"             →  declare a Plugins submenu
```

- The label is everything between the first and last quote; the class name is everything after the **last** comma, with leading spaces stripped.
- Shortcut = trailing `[…]` inside the quotes, decoded by `convertShortcutToCode` (`Menus.java:1571-1618`): lowercase `a`–`z` → `VK_A+…` (plain Ctrl/Cmd); **uppercase `A`–`Z` → code+200, meaning Ctrl+Shift**; `0`–`9`; `F1`–`F12`; `N0`–`N9`, `N/ N* N- N+ N.` numeric keypad; `AL AU AR AD` arrow keys.
- Function-key shortcuts are registered in the `shortcuts` hashtable but the `[F5]` text is **left in the visible label** and no AWT accelerator is set (`Menus.java:544-556`).
- Because there is one flat `pluginsTable` keyed by label, **every command label must be unique**; ImageJ disambiguates with trailing spaces (`Text Image... ` in Import vs `Text Image...` in Save As; also `LUT... `, `Line Width... `, `Scale... `, `Rotate... `, `Set... `, `Reset... `, `Install... `). Preserve these trailing spaces exactly (`Menus.java:18-22`).
- `popup01…popup11` declare the image right-click popup (`Menus.installPopupMenu`, `Menus.java:1207-1227`).

### How plugins reach the menus

1. **`pluginNN=` keys in `IJ_Prefs.txt`** — first char is a menu code: `p` Plugins, `i` File>Import, `s` File>Save As, `h` Plugins>Shortcuts, `a` Help>About Plugins, `f` Process>Filters, `t` Analyze>Tools, `u` Plugins>Utilities (`Menus.java:29-36,617-656`).
2. **`.class` files/folders under `plugins/`** (name must contain `_`) → Plugins menu or a submenu named after the subfolder (`Menus.java:1176-1205`).
3. **JARs containing `plugins.config`**, one entry per line: `Menu>Submenu, "Label[shortcut]", pkg.Class("arg")` (`Menus.java:749-838`).
4. **Macros/scripts in `plugins/`** (`.txt .ijm .js .py .bsh`) — underscores become spaces, extension stripped, ` Macro` appended on label collision (`Menus.java:683-714`).
5. **`Menus.add(menuPath, plugin)`** at runtime (`Menus.java:1751-1761`).

Anything added after startup goes through `addPluginSeparatorIfNeeded` (one automatic separator per menu, remembered in `menuSeparators`) and `addOrdered`, which inserts alphabetically after that separator (`Menus.java:716-740`). `Help>Refresh Menus` rebuilds everything via `updateImageJMenus()` and reports `Menus updated: N commands, M macros` (`Menus.java:1730-1739`).

### Toolbar geometry

`ij.gui.Toolbar` is an AWT `Canvas` (`Toolbar.java:22`). Constants: `BUTTON_WIDTH=30`, `BUTTON_HEIGHT=31`, `GAP_SIZE=9`, `OFFSET=7`, `NUM_BUTTONS=21`, `NUM_TOOLS=23`, `MAX_EXTRA_TOOLS=8` (`Toolbar.java:57-65`).

- Preferred/minimum size = `buttonWidth*NUM_BUTTONS-(buttonWidth-gapSize)` × `buttonHeight` = **609×31** at scale 1 (`Toolbar.java:163`, `1723-1729`).
- `init()` scaling: `dscale = Prefs.getGuiScale()` (snapped to the integer for 1.5–2.0 and 2.5–3.0); if `dscale>1`, `buttonWidth=(int)(28*dscale)`, `buttonHeight=(int)(29*dscale)`, `offset=round(6*dscale)`; **`gapSize` is never scaled** (`Toolbar.java:148-164`).
- Button *n* frame: `fill3DRect(x=index*buttonWidth+scale, y=1, w=buttonWidth, h=buttonHeight-1)` — at scale 1 that is `(30i+1, 1, 30, 30)` (`Toolbar.java:337-341`).
- Icon origin: `(index*buttonWidth+offset, offset)` = `(30i+7, 7)`; `+1,+1` when the button is down; `+1,+1` at dscale 1.3 and `+2,+2` at 1.4 (`Toolbar.java:343-349`).
- Positions 0–11 are fixed tools; **position 12 is a 9 px gap** (`inGap(x)` = `30*12 ≤ x < 30*12+9`, i.e. 360–368); positions 13–19 are the 7 custom slots, position 20 is the `>>` More Tools button. Custom-slot x is shifted left by `buttonWidth-gapSize` (=21) so slot 13 starts at 369 (`Toolbar.java:338-345,1084-1129`).
- Adding a 8th+ custom tool grows `ps` by one `buttonWidth` and calls `IJ.getInstance().pack()` (`Toolbar.java:1755-1764`).
- Painting (`Toolbar.java:289-324`): `ANTIALIASING` and `TEXT_ANTIALIASING` on; stroke = `BasicStroke(scale)` for integer scales, or 1.4f (macOS)/1.25f otherwise when `dscale>1`.

> **▸ Fiji:** every geometry claim in this section was **confirmed live** in both
> stock ij1 1.54p and Fiji 2.14.0 — 609×31, `NUM_TOOLS=23`, the 9 px gap at
> position 12, `≫` at 20, and all six colours including `toolColor=(0,25,45)`
> ([`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §3). The toolbar is one of the very
> few things Fiji leaves alone dimensionally.
>
> Two by-products worth having. The rendered pixels are in
> [`toolbar-fiji-609x31.png`](toolbar-fiji-609x31.png), which **settles the
> crisp-versus-soft question ADR 0002 could only infer**: axis-aligned bevels are
> crisp, diagonal icon strokes are antialiased, exactly as the Java2D contract
> predicted. Diffing PyFiji against that file later showed it was **not**
> reproducing the crisp half: Qt has no equivalent of Java2D's
> `STROKE_NORMALIZE`, so with antialiasing on it centred a 1 px pen on the
> coordinate and smeared every axis-aligned line in the icon pass across two rows
> at ~60% coverage. ~~`QtPainter` now suppresses antialiasing for those~~ — that
> was the first fix and it treated the symptom; `QtPainter` now offsets every
> stroke by +0.5 with a pen wider than 1.0, which reproduces `STROKE_NORMALIZE`
> itself and fixes the diagonals too (they had been ~40% too thin all along). See
> [ADR 0002](../adr/0002-gui-toolkit.md)'s *Revised by #14*. Note also that
> `TEXT_ANTIALIASING` here is the **greyscale** `VALUE_TEXT_ANTIALIAS_ON`, one of
> only five such sites in ij1 — see *Text antialiasing* above.
> And beware a measurement trap — a main window that has not been
> `pack()`ed reports the toolbar as **599×21**, with icons clipped and the red
> popup triangles missing. That is a stale layout, not a real size; one `pack()`
> restores 609×31.

| Colour | RGB | Hex | Use |
|---|---|---|---|
| `gray` | 228,228,228 | `#E4E4E4` | raised button face |
| `brighter` (`gray.brighter()`) | 255,255,255 | `#FFFFFF` | raised top/left bevel; pressed bottom/right bevel |
| `darker` | 180,180,180 | `#B4B4B4` | **pressed** button face |
| `evenDarker` | 110,110,110 | `#6E6E6E` | raised bottom/right bevel; pressed top/left bevel |
| `triangleColor` | 150,0,0 | `#960000` | the little "has more modes" triangle |
| `toolColor` | 0,25,45 | `#00192D` | icon strokes |

**The current tool is indicated by inverting the bevel**: `down[tool]` swaps the face to `#B4B4B4` and swaps the highlight/shadow edges, and the icon is drawn one pixel down-right (`Toolbar.java:311-324,349`). The red triangle marks tools with hidden modes or a drop-down; it is 3 rows (5,3,1 px wide) drawn at icon-relative offsets: rect/oval/line/point `(16,16)`, polyline/freeline `(14,16)`, magnifier `(15,17)`, dropper `(12,21)`, macro "Menu Tool"s `(15,16)` (`Toolbar.java:364-467,478-482,576-579`).

### The tool list, in toolbar order

| Pos | Const (id) | Icon / modes | Status-line text (`showMessage`) |
|---|---|---|---|
| 0 | `RECTANGLE`(0) | rect / rounded rect / rotated rect; active mode starred | `*Rectangle*, rounded rect or rotated rect (alt or long click to switch)` |
| 1 | `OVAL`(1) | oval / elliptical / brush | `*Oval*, elliptical or brush selections (alt or long click to switch)` |
| 2 | `POLYGON`(2) | — | `Polygon selections` |
| 3 | `FREEROI`(3) | — | `Freehand selections` |
| 4 | `LINE`(4)/`POLYLINE`(5)/`FREELINE`(6) | one shared button; `lineType` picks the icon, `arrowMode` swaps line→arrow | `*Straight*, segmented or freehand lines, or arrows (alt or long click to switch)` |
| 5 | `ANGLE`(14) | — | `Angle tool` |
| 6 | `POINT`(7)=`CROSSHAIR` | point / multi-point | `*Point* or multi-point (alt or long click to switch; double click to configure)` |
| 7 | `WAND`(8) | — | `Wand (tracing) tool` |
| 8 | `TEXT`(9) | — | `Text tool (double-click to configure)` |
| 9 | `MAGNIFIER`(11) | — | `Magnifying glass (or "+" and "-" keys; alt or long click for menu)` |
| 10 | `HAND`(12) | — | `Scrolling tool (or press space bar and drag)` |
| 11 | `DROPPER`(13) | fg/bg swatch | `Color picker 255,255,255/0,0,0 (alt or long click for menu)` |
| 12 | `UNUSED`(10) | 9 px gap, no button | hovering shows `""` |
| 13–19 | `CUSTOM1`…`CUSTOM7` (15–21) | macro/plugin tools; icons from the macro icon language | the tool's own name (`Action Tool`→`Tool`, `Menu Tool`→ truncated) |
| 20 | tool 22 | `>>` in `#900000`, icon string `C900T0d18>T6d18>` | `"More Tools" menu (switch toolsets or add tools)` |

**Of the five mode switches in that table, only one can be wrong at startup.**
`rectType`, `ovalType` and `lineType` are private statics with fixed initialisers
(`Toolbar.java:106-112`) and `arrowMode` is only ever assigned at run time, so all
four return to their defaults every launch — nothing persists them.
**`multiPointMode` is the exception**: it is `Prefs.multiPointMode`, bit 23 of
`prefs.options`, and it is in ij1's own `defaultOptions` (`Prefs.java:552`). So
`POINT` draws the **five-crosshair multi-point icon** out of the box, not the single
crosshair, and reproducing the single one is a bug. `drawPoint` (`Toolbar.java:488-494`)
takes the **centre**, so each cross spans `x-3..x+3` — and `drawPoint(9,0)` reaches
three pixels above the icon origin — with **two** `Roi.getColor()` dots, at `(x,y)`
and `(x-1,y-1)`.

**Slot 20 is not a special case.** `Toolbar.java:351-354` sends every tool from
`CUSTOM1` (15) up through `drawIcon(g, tool, x+1, y+1)`, and the More-Tools slot is
tool 22, so its icon string runs through the same interpreter as a macro tool's — at
the same `+1,+1`. Hand-decoding it instead of running it costs a pixel in each axis.

> **▸ Fiji:** slots 0–11 and 20 are **pixel-identical** to ij1's; slots 13–19 are
> not. Fiji fills **six** of the seven custom slots against ij1's four, and uses
> its own icon strings for the two tool names they share
> ([`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §3,
> [side-by-side render](toolbar-ij1-vs-fiji.png)):
>
> | Slot | ij1 (no `macros/`) | Fiji |
> |---|---|---|
> | 13 | `Dev` Developer Menu | `Dev` Developer Menu — *different icon string* |
> | 14 | Paintbrush — *different icon string* | `Stk` Stacks Menu |
> | 15 | Flood Fill — *different icon string* | `LUT` LUT Menu |
> | 16 | **Arrow** | Pencil |
> | 17–18 | empty | Paintbrush, Flood Fill |
> | 19 | empty | empty |
>
> The mechanism is that Fiji ships `macros/StartupMacros.fiji.ijm` in place of
> ij1's `macros/StartupMacros.txt`, declaring exactly these six tools. ~~**This is a
> visible divergence for PyFiji**, which draws slots 13–19 blank.~~ **Closed by
> [ADR 0005](../adr/0005-fiji-window-target.md)**: Fiji's six are the target, and
> PyFiji now draws them from the real icon strings through
> `pyfiji.ij1.toolbar.draw_icon_string` (the mini-language in *Notes* below,
> transcribed) with the measured data in `pyfiji.fiji_toolset`.
>
> Caveat, and it matters more than it looks: the ij1 column is ij1's set measured
> with no `macros/` directory present, so it is ij1's floor rather than a stock
> install's default. That floor is **not** empty, which is the thing to take away —
> the four tools come from resources inside ij1's own jar
> (`/macros/DeveloperMenuTool.txt` and `/macros/FloodFillTool.txt` as macro tools,
> `BrushTool` and `ArrowTool` as `PlugInTool` classes, all named in
> `Toolbar.builtInTools`). So seven blank slots was never ij1's appearance either,
> and this was a PyFiji bug under *both* readings of the target rather than a
> consequence of choosing one.

Notes: an *empty* custom slot shows the fallback `ImageJ 1.54u / Java <v> (64-bit)` (`Toolbar.java:693-695`). Tool ids `SPARE1`–`SPARE9` are obsolete aliases (`Toolbar.java:129-130`). `legacyMode` (triggered only by TrakEM2's `Select and Transform Tool` in slot CUSTOM1) shifts all custom ids by one and hides the unused line variants (`Toolbar.java:328-335,1753-1754`). Icon-string mini-language: `B N R F O V/o C L D P G H T` commands with digits `0`–`9` and letters `a`–`n` encoding 0–23 scaled units; `C123` means "use the current foreground colour" (`Toolbar.java:516-612,947-948`); `icon:name.png` loads a PNG from `macros/toolsets/icons/`.

### Tool interaction

`mousePressed` (`Toolbar.java:1206-1298`): clicks in the gap are ignored; the last button opens the toolset switcher; a macro *Menu Tool* with items shows its `PopupMenu` immediately and returns.

| Gesture | Detection | Effect |
|---|---|---|
| Left click | — | select the tool (`setTool2`), repaint old+new button, update status, record `setTool(name)` |
| Right click | `e.isPopupTrigger() \|\| (!isMacintosh && (flags & Event.META_MASK)!=0)` — note `Event.META_MASK==BUTTON3_MASK==4`, so this is really "button 3" | show that tool's drop-down (see below) *and* still select the tool |
| Double click | same tool, and `now-mouseDownTime <= DOUBLE_CLICK_THRESHOLD` = **650 ms** | open that tool's options (table below) |
| Long press | `java.util.Timer` scheduled at `longClickDelay` = **600 ms** (settable, 0 disables), cancelled on `mouseReleased` | same popup as right-click but does **not** change the current tool |
| Hover | `mouseMoved` | `showMessage(toolID(x))`, or `IJ.showStatus("")` in the gap |

Double-click actions (`Toolbar.java:1229-1282`) —: rectangle → `Rounded Rect Tool...` if in rounded mode else `Roi Defaults...` (and suppresses the long-press timer for that press); oval → the "Selection Brush" dialog (checkbox `Enable selection brush`, numeric `Size` in pixels, default 15); line family → `Arrow Tool...` when arrow mode else `LineWidthAdjuster`; angle → "Angle Tool" dialog (`Measure reflex angle`); point → `Point Tool...`; wand → `Wand Tool...`; text → `Fonts...`; magnifier → `ImageCanvas.unzoom()`; dropper → `Color Picker...` then restores the previous tool. Macro tools get `<name> Options` run; plugin tools get `showOptionsDialog()`.

Drop-down menus (`AWT PopupMenu`, built in `addPopupMenus`, `Toolbar.java:166-244`):

| Tool | Items |
|---|---|
| Rectangle | Rectangle / Rounded Rectangle / Rotated Rectangle (checkbox items) |
| Oval | Oval selections / Elliptical selections / Selection Brush Tool |
| Point | Point Tool / Multi-point Tool |
| Line | Straight Line / Segmented Line / Freehand Line / Arrow tool |
| Magnifier | Reset Zoom, Zoom In, Zoom Out, View 100%, Zoom To Selection, Scale to Fit, Set…, Maximize — then reverts to the previous tool |
| Dropper | White/Black, Black/White, Red, Green, Blue, Yellow, Cyan, Magenta, —, Foreground…, Background…, Colors…, Color Picker… — then reverts to the previous tool |
| `>>` | `Startup Macros` (or `StartupMacros*`), every `.txt`/`.ijm` in `macros/toolsets/` sorted, `Overlay Editing Tools*`, —, the 14 `builtInTools` (Arrow, Brush, Command Finder, Developer Menu, Flood Filler, Label Maker, LUT Menu, Overlay Brush, Pencil, Pixel Inspector, Selection Rotator, Spray Can, Stacks Menu, ROI Menu), —, `* Tool`/`* Menu` entries from `Plugins>Tools`, —, Restore Startup Tools, Remove Custom Tools, Help… (`Toolbar.java:1307-1351`) |

### The foreground/background colour swatch

Drawn inside the dropper button (`Toolbar.java:448-468`): the **background** colour first as `fillRect(x+2s, y+3s, 15s, 16s)` plus `drawRect(x, y+2s, 13s, 13s)`, then the **foreground** colour as `fillRect(x, y+2s, 13s, 13s)` on top — so the background swatch reads as a square peeking out below-right of the foreground square. The dropper glyph is then stroked in `#00192D` and partly filled with `#E4E4E4`. Defaults: foreground `Prefs.getColor("fcolor", Color.white)`, background `Prefs.getColor("bcolor", Color.black)` (`Toolbar.java:102-103`). `setForegroundColor` repaints the dropper *and* every custom tool whose icon string contains `C123`, updates `ColorPicker`, and (outside macros) recolours a drawing-tool ROI (`Toolbar.java:937-955`).

### Status line and progress bar

> **▸ Fiji:** this section describes ij1's two-widget status bar. **Fiji's has
> four widgets and is 6 px taller** — a search field and a second, Swing progress
> bar, which also relocate ij1's `ProgressBar` from x=479 to x=327. It is the most
> visible single thing Fiji adds anywhere. See
> [`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §2. The `ProgressBar` geometry itself,
> `#EDEDED`, and the `SansSerif` 13 status font were all confirmed live in both.
>
> **[ADR 0005](../adr/0005-fiji-window-target.md) makes Fiji's four-widget row the
> target**, so for the main window this section is background and
> `pyfiji.fiji_status_bar` is the spec. Everything below about `ProgressBar` still
> applies unchanged — Fiji relocates that widget without altering it. One Fiji
> defect is reproduced deliberately: its status `JLabel` is 870 px wide inside a
> 609 px panel, where ij1 stops at 479.

`ij.gui.ProgressBar` is a `Canvas` sized `WIDTH=120` × `HEIGHT=20`, instantiated as `(int)(120*guiScale)` × `(int)(20*guiScale)` (`ProgressBar.java:14-15`, `ImageJ.java:183`). Internal bar geometry: `x=3, y=5, width=canvasWidth-8` (=112), `height=canvasHeight-7` (=13) (`ProgressBar.java:39-46`).

| Element | Value |
|---|---|
| Empty state | `fillRect(0,0,canvasWidth,canvasHeight)` in `#EDEDED` — visually blank, so the status text has the row to itself (`ProgressBar.java:136-139`) |
| Trough | `fill3DRect(2,4,113,14)`: interior `fillColor` = `(204,204,255)` `#CCCCFF`; top/left edge `#A5A5A5` (`#EDEDED.darker()`); bottom/right edge `#FFFFFF` (`#EDEDED.brighter()`) (`ProgressBar.java:24-27,48-57,134`) |
| Bar | `fillRect(3,5,112*progress,13)` in `Color.gray` `#808080` — **except** when the angle tool is selected, where the colour becomes `Color.getHSBColor((millis%1000)/1000f, 0.5f, 1.0f)`, i.e. a cycling rainbow (an easter egg) (`ProgressBar.java:142-148`) |
| Sub-progress dot | 7×7 black `fillOval(112*fastX, 8, 7, 7)`, only when `1 < dotPos < 105` (`ProgressBar.java:149-154`) |
| Update throttle | repaints only if >90 ms since the last call, or `progress==1.0` (`ProgressBar.java:103-106`) |

`IJ.showProgress(double)` → `show(progress,false)`: `progress>=1` (or `<=-1`) erases the bar; a **negative** argument arms "dual display", latching the box at `-progress` and showing subsequent positive calls as the moving dot. `IJ.showProgress(int current,int final)` computes `(|current|+1)/|final|`, erases when `final==0`, and negative `current` selects dot mode (`ProgressBar.java:68-126`, `IJ.java:774-791`). Nothing is drawn in batch mode unless `showInBatchMode` is set. Status text: `IJ.showStatus(s)` → `ImageJ.showStatus` → `statusLine.setText(s)` (`ImageJ.java:312-314`, `IJ.java:452-470`). A leading `!` latches "protected" mode: further `showStatus` calls from other threads are dropped until cleared (`IJ.java:456-462`, `IJ.java:2563-2571`) — `Toolbar.showMessage` honours it and stays silent (`Toolbar.java:614-616`). `IJ.showStatus(msg, options)` flashes the whole status `Panel`'s background: default `Color(255,255,245)` for 500 ms, or a named/`#hex` colour, delay capped at 8000 ms, then restored to `#EDEDED` (`IJ.java:476-531`).

### No image open vs. image open

> **▸ Fiji:** the startup status text below is superseded. Measured live, stock
> ij1 1.54p prints `ImageJ 1.54p; Java 1.8.0_322 [64-bit]; 414 commands; 0 macros`
> — so the format is right but note `414`, not the 416 in `Menus.getCommands()`.
> Under Fiji `IJ.getVersion()` returns **`2.14.0/1.54p`** and the command count is
> **913**. Fiji's assembled line was not captured (Fiji's script runner overwrites
> the label first), so treat the composed Fiji string as reconstruction — see
> [`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §2.

The main window's geometry never changes with images — it is fixed-size and holds only the toolbar and status bar. The observable differences are: the startup status text `ImageJ 1.54u8; Java <v> [64-bit]; <N> commands; <M> macros` (`ImageJ.java:247`); all ten `Image>Type` checkboxes cleared when `WindowManager.getCurrentImage()==null`, and exactly one checked otherwise; the Window menu holding only its 6 fixed items versus one checked `CheckboxMenuItem` per open image; and commands that need an image failing at run time rather than being greyed out — **ImageJ never disables menu items based on image state** (`Menus.java:1252-1317`).

### Reimplementation notes

- **AWT menu bar, not Swing.** `MenuBar`/`Menu`/`MenuItem`/`CheckboxMenuItem`/`PopupMenu` are *native* peers. Their look, item height, checkbox glyph, accelerator text rendering ("Ctrl+Shift+I" vs "⇧⌘I"), and separator style come from the OS, not from ImageJ. `Help` is installed with `setHelpMenu()`, whose placement is platform-defined. On macOS the menu bar is at the top of the screen and `windowActivated` re-installs it on every activation (`ImageJ.java:678-688`); Fiji/ImageJ on macOS also swaps in `MacAdapter9` for drag-drop and About (`ImageJ.java:228-235`).
- **`new Font("SanSerif", …)`** in `Menus.getFont` (`Menus.java:1699`) is a typo — Java silently falls back to the `Dialog` logical font, so the real menu font is *not* SansSerif. Reproducing the exact menu font means reproducing this mistake.
- Font sizes route through logical Java font names (`SansSerif`, `Dialog`) whose concrete faces are JDK/platform mappings; the Windows-specific hacks (`defaultFontSize=15`, per-item `fixFontSize`, the 17 pt submenu cap) exist only because of an AWT bug.
- **`Color.brighter()`/`darker()`** are Java-specific (`factor=0.7`, plus a `+1` floor rule for near-black channels): `#EDEDED.brighter()` saturates to white, `#EDEDED.darker()` is `#A5A5A5`. Hard-code the resulting hex values.
- **Bevels are hand-drawn**, not native widgets: `fill3DRect` draws 1 px lines, so at `guiScale>1` the bevel stays 1 px while the button grows — button "3D-ness" does not scale. Likewise `gapSize` is never scaled.
- The `Event.META_MASK == InputEvent.BUTTON3_MASK == 4` collision means the right-click test in `Toolbar.mousePressed` is really a button-3 test; the "alt or long click to switch" hint text does not correspond to any Alt check in 1.54u. Implement button-3 + `isPopupTrigger` (itself platform-defined — press on Unix/macOS, release on Windows, so *when* drop-downs appear differs), and keep the misleading hint strings verbatim.
- Tool icons use `Graphics2D` antialiasing plus non-integer stroke widths (1.25f/1.4f) — pixel-exact matching requires replicating Java2D's antialiased line rasterisation, the hardest fidelity target here. `ProgressBar`/`Toolbar` extend `Canvas` and override `update(Graphics)` to skip clearing, relying on AWT repaint coalescing; the angle-tool rainbow bar is driven by repeated `IJ.showProgress` calls, not a timer.
- `setAlwaysOnTop`, `setIconImage`, `setResizable(false)`, the double `pack()` Windows workaround, and `GUI.getMaxWindowBounds()` (which subtracts OS taskbar insets per `GraphicsConfiguration`) are toolkit-mediated; expect per-platform divergence in the frame's final height (the code itself branches on `size.height>108`).
- Drag-and-drop uses `java.awt.dnd` `DataFlavor` negotiation with a Linux UTF-16 fix-up and a macOS "first drag ignored" error (`DragAndDrop.java:88-101,120-125`). Custom cursors (`crosshair-cursor.gif` via `Toolkit.createCustomCursor`) and `ImageIO`-loaded PNG tool icons are Java-specific asset paths.

## The image window

### Classes and constants

`ij.gui.ImageWindow extends java.awt.Frame` (`ij/gui/ImageWindow.java:16`); `ij.gui.StackWindow extends ImageWindow` for stacks/hyperstacks (`ij/gui/StackWindow.java:10`). `ImagePlus.show()` picks the class: stackSize>1 → `StackWindow`, plot property → `PlotWindow`, else `ImageWindow` (`ij/ImagePlus.java:509-515`).

| Constant | Value | Where | Meaning |
|---|---|---|---|
| `MIN_WIDTH` | 128 | `ImageWindow.java:18` | min canvas-area width; smaller canvases get side padding |
| `MIN_HEIGHT` | 32 | `:19` | min canvas-area height |
| `HGAP` | 5 | `:20` | horizontal gap each side of canvas |
| `VGAP` | 5 | `:21` | vertical gap above/below canvas and between components |
| `TEXT_GAP` | 11 | `:40` | height of the info-line band (×`Prefs.getGuiScale()` if >1, `:70-73`) |
| `XINC`, `YINC` | 12, 16 | `:37-38` | cascade offset for successive windows |
| `LOC_KEY` | `"image.loc"` | `:22` | prefs key for remembered location |

### Frame chrome: colours, border, fonts

- Colours (`:74-83`): if `Prefs.blackCanvas` **and** the class is exactly `ij.gui.ImageWindow` → foreground `Color.white`, background `Color.black`. Otherwise foreground `Color.black` and background = `ImageJ.backgroundColor` = **RGB(237,237,237)** on Linux (`ij/ImageJ.java:83`), `Color.white` elsewhere. Note the exact-class test: a **StackWindow never gets the black background**, even with blackCanvas on.
- Border (`:404-411`): `paint()` draws a 1-px rectangle at `(canvas.x-1, canvas.y-1, canvas.w+1, canvas.h+1)` in the foreground colour — only when the canvas is at least MIN_WIDTH×MIN_HEIGHT (no small-image padding), `!Prefs.noBorder`, and not Linux.
- Info-line font: none is set at scale 1.0, so it inherits the AWT `Frame` default font (platform "Dialog"-family, ~12 pt). Only when `Prefs.getGuiScale()>1.0` is an explicit `Font("SansSerif", Font.PLAIN, (int)(12*SCALE))` installed (`:298-301`). Text is antialiased (`:297`).
- The frame is resizable (`:102`), gets ImageJ's icon image on non-Mac (`:134-139`), and focus traversal keys are disabled (`:99`).

### Insets and layout

`getInsets()` is overridden (`:257-278`) to return `super.getInsets()` (native decoration insets) plus:

```
top    += textGap + extraHeight
left   += extraWidth
bottom += extraHeight
right  += extraWidth
```
where `extraWidth = max(0, (128 - imgW*mag)/2)`, `extraHeight = max(0, (32 - imgH*mag)/2)` (only when `includeSmallImageMargins`), and `textGap` = 11 (scaled) normally, **0** if the window was created after `ImageWindow.centerNextImage()` (`:49`, `:711-713`) — that window has *no* info line at all.

Layout manager is `ij.gui.ImageLayout` (`ImageWindow.java:93`), a vertical, centred flow (`ij/gui/ImageLayout.java`): preferred size = max component width + `insets.left+right + hgap*2`, and Σ(component heights) + (n−1)·vgap + `insets.top+bottom + vgap*2` (`ImageLayout.java:28-43`). The canvas is component 0; scrollbars/sliders are given the canvas's preferred width, floored at their minimum width 80 (`:98-102`). Only component 0 and components taller than 60 px are re-centred horizontally; sliders inherit the canvas x (`:59-70`). `layoutContainer` calls `ic.resizeCanvas(w - (insets.l+r+10), h - (insets.t+b+10+extraHeight))` on every layout pass (`:85-87`).

### The information line (subtitle)

Drawn by `drawInfo()` at `x = super.getInsets().left + 5`, baseline `y = super.getInsets().top + TEXT_GAP` (`ImageWindow.java:302`) — i.e. inside the 11-px band above the canvas. For a `CompositeImage` in `IJ.COMPOSITE` mode the text is drawn in the current channel colour, with pure `Color.green` replaced by **RGB(0,180,0)** (`:287-295`; channel colour from `ij/CompositeImage.java:489-504`).

`createSubtitle()` (`:309-379`) concatenates, in order:

| Part | Format | Source |
|---|---|---|
| stack position (stackSize>1) | `<slice>/<stackSize>` | `:317` |
| slice label, if non-empty | ` (<shortSliceLabel>)`; in a hyperstack `;` in the label → space | `:318-322` |
| separator | `"; "` | `:326` |
| single-image label (stackSize==1) | `"<label>"; ` — from prop `Slice_Label` or slice 1's label; truncated at first newline, 4-char extension stripped when char[len-4]=='.' and last char is not a digit, then truncated to 60 chars + `...` | `:328-341` |
| dimensions, uncalibrated | `<w>x<h> pixels; ` | `:360` |
| dimensions, calibrated, units match | `<cw>x<ch> <units> (<w>x<h>); ` | `:352-353` |
| dimensions, calibrated, units differ | `<cw> <xUnit> x <ch> <yUnit> (<w>x<h>); ` | `:355-357` |
| type | `8-bit` (GRAY8/COLOR_256), `16-bit`, `32-bit`, `RGB`, or `32-bit (int)` | `:361-375` |
| inverting LUT | ` (inverting LUT)` | `:376-377` |
| size | `; ` + `getImageSize(imp)` | `:378` |

Calibrated widths use `IJ.d2s(v, digits)` with `digits = min(2, Tools.getDecimalPlaces(cw, ch))` (`:349-350`; `ij/util/Tools.java:209-240` — 0 if integral, else trailing zeros stripped, capped at 4).

`StackWindow.createSubtitle()` (`ij/gui/StackWindow.java:259-288`) *replaces* the leading `n/N` with hyperstack coordinates when the window is a displayed hyperstack: `c:<c>/<nC> z:<z>/<nZ> t:<t>/<nT>` (space-separated, only the dimensions >1), then splices on the remainder of the base subtitle from the first `;` (or from the first `(` if that comes earlier and isn't `(ch:`).

During animation (`running2` true) the subtitle is truncated to just the position part — `n/N` (`ImageWindow.java:323-325`) or the `c:/z:/t:` string (`StackWindow.java:276`).

The line is repainted by `win.repaint()` from `ImagePlus.updateAndRepaintWindow()`/`repaintWindow()` (`ij/ImagePlus.java:425-441`), which `setSlice()` calls (`:2019-2020`).

### Image size string — `ImageWindow.getImageSize(ImagePlus)` (`:381-396`)

`size = imp.getSizeInBytes()/1024.0` (bytes = w·h·stackSize × 1 / 2 / 4 / 4 for 8-bit / 16-bit / 32-bit / RGB, `ij/ImagePlus.java:1226-1235`). Then:

| Condition (size is in KB) | Output |
|---|---|
| `size < 1024` | `d2s(size,0)` + `"K"` |
| `size < 10000` | `d2s(size/1024,1)` + `"MB"` |
| `size < 1048576` | `d2s(round(size/1024),0)` + `"MB"` |
| else | `d2s(size/1048576,1)` + `"GB"` |

A trailing `".0"` is stripped. Note the asymmetric unit suffixes: **`K`** (no B) but **`MB`**/**`GB`**. Examples: 256×254 8-bit → 63K; 1 MiB → 1MB; 3.5 MiB → 3.5MB.

### Title-bar text

`ImagePlus.setTitle()` composes it as `title + virtual + global + scale` (`ij/ImagePlus.java:1192-1207`):

| Decoration | Condition | Text |
|---|---|---|
| virtual stack | `stack.isVirtual()` | ` (V)` |
| global calibration | `getGlobalCalibration()!=null` | ` (G)` |
| zoom | `magnification != 1.0` | ` (<percent>%)` with `digits = 0` if `percent>100` or integral, else `1` — e.g. ` (50%)`, ` (33.3%)`, ` (1.4%)`, ` (200%)` |

There is **no** "modified"/dirty marker in the title. `ImageCanvas.setMagnification2()` calls `imp.setTitle(imp.getTitle())` (`ij/gui/ImageCanvas.java:742`), so the percentage updates on every zoom change; `WindowManager.repaintImageWindows()` re-runs it to refresh `(G)` (`ij/WindowManager.java:610`).

### Initial size and position, and the cascade

`setLocationAndSize(false)` (`ImageWindow.java:157-247`):

1. Screen rectangle = `GUI.getMaxWindowBounds(...)` — the `GraphicsConfiguration` bounds of the screen containing the reference point/component, shrunk by `Toolkit.getScreenInsets` (taskbar/dock) (`ij/gui/GUI.java:60-122`).
2. A remembered `image.loc` is used as the cascade base unless it is past ⅓ of the screen *and* the image would overflow the screen (`:166-173`).
3. Otherwise, if the main ImageJ window's top is within `screenHeight/8` of the top, base = `(ij.x, ij.y + ij.height + 5)`, clamped so `xbase+width` fits (falling back to `maxWindow.right - width - 10`, then `maxWindow.x + 5`). Else base = horizontally centred, `y = maxWindow.y + (maxWindow.height - height)/4` (`:186-203`).
4. Each new window is placed at `(xloc, yloc)` and then `xloc += 12; yloc += 16`. After **every 6th** window the offsets reset to the base (`count%6==0`, `:212-218`). The base resets (`xbase=-1`) when the window count drops to ≤1, or when a wide image (`width > maxWindow.width/2`) arrives and the cascade has already stepped 6 times (`:177-180`).
5. Initial magnification: starting at 1.0, step **down** the discrete zoom list while `xbase + width*mag > screenWidth` or `ybase + height*mag >= screenHeight`, where `screenWidth/Height` are the right/bottom edges of the max window bounds and `screenHeight` also subtracts `sliderHeight` (`:220-229`). `PlotWindow` is exempt (always 100%). The result is stored as `initialMagnification` and is what `unzoom()` returns to (`:253-255`, `ImageCanvas.java:988-999`).
6. If `Prefs.open100Percent` and mag<1, it zooms back in to 100% and sets the window size to `min(width, screenWidth-x) × min(height, screenHeight-y)` — a 100% view of part of the image (`:238-242`). Otherwise `pack()`.
7. `nextLocation` (set by `setNextLocation`) or `GUI.center(this)` (after `centerNextImage()`) override the computed location (`:140-145`). `GUI.center` puts the window at horizontal centre and **one quarter** down (`GUI.java:31-33`).

Because `StackWindow` adds its sliders *after* `super()` runs, `sliderHeight` is 0 during this computation — the initial fit ignores slider height for a newly opened stack (`StackWindow.java:28-29`).

When a window replaces an existing one for the same image, the new window takes the old window's location, packs, shows, then closes the old one with `changes` temporarily forced false (`ImageWindow.java:107-131`).

`Window>Cascade` / `Window>Tile` (`ij/plugin/WindowOrganizer.java:11-12`) use their own constants: `XSTART=4, YSTART=94, XOFFSET=8, YOFFSET=24, MAXSTEP=200, GAP=2`, assumed titlebar height 40 (Mac) / 20.

### Resize, maximize, minimize

- User resize → `ImageLayout.layoutContainer` → `ImageCanvas.resizeCanvas()`: the canvas is clamped to `imgW*mag × imgH*mag`, and `srcRect.width/height` are recomputed as `dstWidth/mag`, `dstHeight/mag`, clamped inside the image (`ImageCanvas.java:746-772`). So enlarging a window at fixed zoom **reveals more of the image**; it never rescales — unless "Scale to Fit" is on or **Alt** is held, in which case `fitToWindow()` rescales to `min(xmag,ymag)` computed from the window bounds minus insets, `HGAP*2`/`VGAP*2` and `sliderHeight` (`:753-755`, `:774-790`).
- `getMaximumBounds()` (`ImageWindow.java:515-550`): if image aspect / screen aspect > 0.75 it moves the top down by **22 px** and shortens by 22 to uncover the ImageJ menu bar; then it scales the image to fill, using `getExtraSize()` = insets + 10 in each direction plus, per non-canvas component, `height+5` — with the quirk that an `extraHeight` of exactly 20 is replaced by **42** (`:552-565`).
- A native maximize (`MAXIMIZED_BOTH` state change) triggers `maximize()` → `setBounds` + `fitToWindow` + `pack` (`:631-637`, `:727-731`).
- Minimizing calls `ic.unzoom()` unless suppressed (`:583-588`).

### Zoom

Discrete levels (`ImageCanvas.java:811-814`), 23 in total:

`1/72, 1/48, 1/32, 1/24, 1/16, 1/12, 1/8, 1/6, 1/4, 1/3, 1/2, 0.75, 1.0, 1.5, 2, 3, 4, 6, 8, 12, 16, 24, 32`

`getLowerZoomLevel` / `getHigherZoomLevel` return the neighbouring entry, clamped to 1/72 and 32 (`:816-836`); `setMagnification2` clamps to the same range (`:736-741`).

**Zoom in** (`:842-869`) — the window grows if it can: `canEnlarge(newW,newH)` (`:889-915`) computes the window size needed (`newW + insets.l+r + HGAP*2`, `newH + insets.t+b + VGAP*2 + sliderHeight`) and returns non-null only if it still fits inside `GUI.getMaxWindowBounds`; it may return a partially-grown size (one axis kept). Holding **Alt** forces `canEnlarge` to return null. If the window cannot grow, `adjustSourceRect()` shrinks `srcRect` to `round(dstW/newMag)` × `round(dstH/newMag)` (rounded up if it under-covers) centred on the zoom target, clamped inside the image — i.e. **the image scrolls inside a fixed window**. The zoom target is the cursor position, re-sampled only when the mouse has moved more than `MAX_MOUSEMOVE_ZOOM` screen px since the last zoom (`:845-852`), so repeated clicks keep zooming on the same pixel.

**Zoom out** (`:921-981`): if the current `srcRect` aspect differs from the image aspect by >0.05 it grows `srcRect` by `oldMag/newMag` and shrinks the canvas if needed; otherwise, while `imgW*newMag > dstWidth` it enlarges `srcRect` in place (window unchanged), else it sets `srcRect` to the whole image, resizes the canvas to `imgW*newMag × imgH*newMag` and **packs the window smaller**.

`unzoom()` (Image>Zoom>Original Scale) restores `initialMagnification` and the full `srcRect`, then packs (`:988-999`). `zoom100Percent()` unzooms, then repeatedly zooms in/out until magnification is exactly 1.0, then re-centres via `adjustSourceRect(1.0, …)` (`:1003-1028`).

`ij/plugin/Zoom.java` drives the Image>Zoom menu: `in`/`out` zoom about the cursor, or about the `srcRect` centre when the cursor is outside the canvas (`:94-113`); after a zoom that lands at ≤100% it calls `imp.repaintWindow()` so the info line refreshes. `to` (Zoom to Selection) unzooms, then zooms in repeatedly while the ROI still fits the window margins, stopping at 32× (`:132-152`). `set` (Set Zoom…) shows a `GenericDialog` titled **"Set Zoom"** with `Zoom:` prefilled with `magnification*200` and unit `%`, `X center:`, `Y center:`, plus `Width:`/`Height:` for an area selection (`:182-189`) — note the 200 factor, a deliberate default of double the current zoom. `set` can produce **arbitrary, non-list magnifications** and resizes the window to `srcW*mag + insets + HGAP*2` × `srcH*mag + insets + VGAP*2 + sliderHeight` (`:216-223`). `max` maximizes; `scale` toggles scale-to-fit mode with status messages "Resize window to scale (use 'alt' key as shortcut)" / "Exiting scale to fit mode (resize with 'alt' key to scale to fit)" (`:259-272`).

**There are no pan scrollbars.** An image window's only scrollbars are the stack sliders; panning is done by shrinking `srcRect` and using the hand/scroll tool, space-bar drag, or the mouse wheel. `ImageWindow.mouseWheelMoved` (`:646-685`) scrolls `srcRect.y` by `rotation*amount*max(imgH/200,1)`, or `srcRect.x` by `rotation*amount*max(imgW/200,1)` when the space bar is down or the view already shows the full height; Ctrl or Shift + wheel zooms about the cursor instead.

**Zoom indicator** (`ImageCanvas.java:507-534`): drawn only when `srcRect` is smaller than the image (`:242-243`). A rectangle at canvas coordinates (10,10) whose larger side is 64 px (`w1=64`, reduced by the aspect ratio when height>width; each side floored at 4), colour **RGB(128,128,255)**, 1-px stroke, containing the `srcRect` sub-rectangle — *filled* if its area ≤200 px² or either side <10 px, otherwise outlined.

### Stack and hyperstack sliders

`StackWindow.addScrollbars()` (`StackWindow.java:51-114`) decides the slider set. Hyperstack mode is dropped if `nSlices==stackSize`, if `nChannels*nSlices*nFrames != stackSize`, or if ≤3 dimensions and `dim[2]!=stackSize`.

| Image | Sliders (top→bottom) | Icons |
|---|---|---|
| plain stack, n>1 | one `zSelector`, label char `'t'` | **play/pause button** (not a letter) |
| composite with stackSize == nChannels | one `zSelector`, label `'c'` | letter `c` |
| c>1 only | `cSelector` | `c` |
| c>1, z>1 | `cSelector`, `zSelector('z')` | `c`, `z` |
| z>1, t>1 | `zSelector('z')`, `tSelector('t')` | `z`, play/pause |
| c>1, z>1, t>1 | `cSelector`, `zSelector('z')`, `tSelector('t')` | `c`, `z`, play/pause |

Each slider is a `ScrollbarWithLabel` — a `Panel` with `BorderLayout(2,0)`, icon WEST, `Scrollbar(HORIZONTAL, value=1, visible=1, min=1, max=n+1)` CENTER (`ij/gui/ScrollbarWithLabel.java:24-31`). Minimum size **80×15** (`:51-53`); preferred height = max(bar preferred height, icon height 14) (`:38-49`). On Windows the bar background is set to **RGB(245,245,245)** (`GUI.java:14`, `:264-267`). Unit increment 1 for all; block increment 1 for `c`, `max(1, n/10)` for `z` and `t` (`StackWindow.java:80-109`). Sliders are non-focusable ("prevents scroll bar from blinking on Windows", `:79`).

The icon (`ScrollbarWithLabel.java:148-215`) is a 12×14 `Canvas` (×guiScale), filled **white**, antialiased. Letters use `ImageJ.SansSerif14` (`Font("SansSerif", PLAIN, 14)`) in black drawn at (2,12). The `'t'` icon is a play/pause toggle instead: paused/stopped → dark-grey filled triangle through (3,2)→(10,7)→(3,12); animating → two black vertical bars, stroke width 2, at x=3 and x=8 from y=3 to y=11. Clicking it runs **"Start Animation [\\]"**; Alt/Meta/Ctrl-click opens **"Animation Options..."** (`:217-224`).

Window height: `sliderHeight` = Σ over present sliders of `preferredHeight + VGAP(5)`, stored on the window via `setSliderHeight` (`StackWindow.java:76,89,102,111-113`) and consumed by initial sizing, `canEnlarge`, `fitToWindow` and `Zoom.set`. `updateImage()` adds or removes the whole slider row when the stack size crosses 1 (`ImageWindow.java:490-499`).

Slider→image: `adjustmentValueChanged` computes `slice = (t-1)*nC*nZ + (z-1)*nC + c` and notifies a dedicated daemon thread named `"zSelector"` that applies it (`StackWindow.java:129-147`, `:241-257`, `:47-48`); dragging is ignored while animating unless it is a hyperstack (`:130`). `updateSliceSelector()` resizes the z scrollbar maximum to `stackSize+1` and sets its value on the EDT (`:226-239`). `setSlidersEnabled(false)` greys all sliders while the image is locked (`:117-127`); attempting to change a slice on a locked image beeps and shows status "Image is locked" (`:320-326`).

Keyboard stepping (`ij/ImageJ.java:530-548`): `,`/`<` → "Previous Slice [<]", `.`/`>` → "Next Slice [>]"; Left/Right arrows do the same when the image is a stack and there is no ROI (or Shift is held). Mouse wheel over a `StackWindow` steps one slice per notch when `Prefs.mouseWheelStackScrolling` (default true) — for hyperstacks it runs the Next/Previous Slice commands (`StackWindow.java:171-205`).

Animation (`ij/plugin/Animator.java`): default rate **7 fps** (`:12`), clamped to ≥0.1, taken from `Calibration.fps` when set; frame period `1000/rate` ms; optional loop back-and-forth; `Animation Options` dialog is titled "Animation Options" with fields `Speed (0.1-1000 fps):`, `First Frame:`, `Last Frame:`, checkboxes `Loop Back and Forth`, `Start Animation` (`:233-241`). `StackWindow.setAnimate()` repaints the play/pause icon (`:342-346`).

### Window list, ordering, and the active window

`ij/WindowManager.java` keeps three lists: `imageList` (creation order), `activations` (activation order), `nonImageList`. `addWindow` appends to `imageList`, adds a Window-menu item and makes the window current (`:310-317`). Closing a window activates the most recently activated remaining window (`activations` tail), or clears `currentWindow` if it was the last (`:411-433`). The active window is set by `focusGained` and `windowActivated` (`ImageWindow.java:595-617`) → `setCurrentWindow`, which trims the previous image's undo buffers, saves its ROI, resets Undo and updates the menus (`WindowManager.java:31-55`). `Put Behind [tab]` walks `imageList` backwards, skipping histogram and plot windows (`:500-517`).

Window menu: 6 fixed items — `Show All` (shortcut `]`), `Main Window [enter]`/`[return]`, `Put Behind [tab]`, `Cascade`, `Tile`, separator (`ij/Menus.java:38`, `:234-240`). Each image is a `CheckboxMenuItem` labelled **`"<title> <size>"`** using the same `ImageWindow.getImageSize` string, with the image ID as action command (`Menus.java:1399-1409`); the check mark marks the current image (`:1310-1317`). Non-image windows are inserted before the images with their own separator (`:1381-1396`).

### Closing and the `changes` flag

`ImageWindow.close()` (`:415-466`): `imp.changes` is the "unsaved edits" flag — a public boolean on `ImagePlus` (`ij/ImagePlus.java:50-51`) set to true by editing operations (paste, filters via `PlugInFilterRunner`, stack edits, scaling, contrast, …) and cleared by save/revert. It is forced **false** — i.e. no prompt — when the image is a **virtual stack** (stackSize>1 and `stack.isVirtual()`), when ImageJ is quitting via macro, in an applet, in batch mode, or while a macro runs (`:419`, `:426-427`). A `PointRoi` that "prompts before deleting" forces changes true (`:423-425`).

The prompt is a `YesNoCancelDialog` with title **"ImageJ"** and message `Save changes to "<name>"?` — a newline is inserted after `Save changes to` when the title is longer than 22 chars (`:429-438`). If the image is locked, the message gains `\nWARNING: This image is locked.\nProbably, processing is unfinished (slow or still previewing).` Because the message starts with "Save", the buttons are relabelled **`  Save  ` / `Don't Save` / `  Cancel  `**, ordered Save-No-Cancel on Windows and No-Cancel-Save elsewhere; message font `Dialog PLAIN 14`; keys Y/S = save, N/D = don't save, Esc/C = cancel (`ij/gui/YesNoCancelDialog.java:13-113`). Cancel aborts the close and `close()` returns false.

After a successful close: `closed=true`, the window is removed from the manager, and the location is written to prefs `image.loc` — but only if not in a macro and the window sits in the **top third** of the screen and fits entirely on it (`:454-460`). Then `dispose()` and `imp.flush()`. The native close button routes through `windowClosing` → `IJ.doCommand("Close")` (`:619-629`). `StackWindow.close()` also stops its slider thread (`StackWindow.java:207-215`).

### Very small and very large images

- **Very small** (e.g. 16×16 at 100%): the canvas stays 16×16 but `getInsets` pads it to a 128×32 content area — `extraWidth=(128-16)/2=56`, `extraHeight=(32-16)/2=8` per side — plus `HGAP/VGAP` 5, so the content box is ≈138 px wide and ≈53 px tall above/below decorations, with the tiny image floating in the middle. The 1-px canvas border is **not** drawn in this case (`ImageWindow.java:409`).
- **Very large** (larger than the screen): the initial magnification steps down the zoom list until the whole image fits within the screen's usable bounds from the cascade origin, so the window is at most screen-sized and the title shows e.g. ` (25%)`. With `Prefs.open100Percent`, instead the window opens at 100% sized `min(imgW, screenRight-x) × min(imgH, screenBottom-y)` showing a portion, with the zoom indicator visible.

### Reimplementation notes

- **`java.awt.Insets` from native decorations.** Every size computation adds `super.getInsets()`, whose values come from the platform window manager (title-bar height, border thickness). Any Python toolkit must expose an equivalent "content offset" and use the *same* numbers, or every packed window size will differ from ImageJ's. The info line is implemented *as* an inset (`top += 11`), not as a separate widget — so text and canvas share one paint surface.
- **Info-line font is unspecified at scale 1.0.** No `setFont` runs, so the glyphs are whatever the AWT `Frame` default font is on that platform (typically Dialog/12). Pixel-identical text requires pinning a concrete font; the only explicitly named fonts are `SansSerif PLAIN 12*scale` (scaled info line) and `SansSerif PLAIN 14` (slider letter icons).
- **`GUI.getMaxWindowBounds`** wraps `GraphicsConfiguration.getBounds()` minus `Toolkit.getScreenInsets()` — per-monitor bounds with taskbar/dock subtraction, including negative-origin secondary monitors. Multi-monitor behaviour (a point-based screen lookup that returns null when the point is on no screen, `GUI.java:60-71`) must be matched.
- **`setMaximizedBounds` / `MAXIMIZED_BOTH` handling** (`ImageWindow.java:501-503`, `:631-637`; `ImageCanvas.java:792-809`) exists purely to work around AWT bugs, including a 500 ms `setMaxBoundsTime` guard and a `resetMaxBoundsCount` counter. These are unlikely to have direct analogues; the observable behaviour to preserve is "native maximize scales the image to fill the screen, uncovering the ImageJ menu bar by 22 px".
- **Magic numbers born of AWT quirks:** `getExtraSize()`'s `if (extraHeight==20) extraHeight = 42` (`:556`), the hard-coded 22-px menu-bar allowance (`:524-525`), the Mac/Java-8 maximize bailout (`:576-577`), and the per-window `setMenuBar` on macOS with a 2000 ms timeout that permanently disables `Prefs.setIJMenuBar` (`:746-767`). The macOS shared-menu-bar model has no cross-platform equivalent.
- **Platform conditionals to decide deliberately:** Linux gets `ImageJ.backgroundColor` and no canvas border; Windows gets a 245-grey scrollbar background and Save/No/Cancel button order; Mac gets no window icon and different assumed title-bar heights in Cascade/Tile.
- **Threading.** The stack slider is applied by a background thread synchronised with `wait()/notify()` on the `StackWindow` (`StackWindow.java:241-257`), and several updates are posted with `EventQueue.invokeLater`. A Python implementation needs the same coalescing so fast dragging skips intermediate slices rather than queueing them.
- **`ImageCanvas` coupling.** `ImageLayout.layoutContainer` calls `ic.resizeCanvas()` during layout, and `zoomIn/zoomOut/unzoom` call `win.pack()` from inside the canvas. Window sizing and canvas sizing are mutually recursive; a clean separation is likely to change observable behaviour at the edges (e.g. partial `canEnlarge` results).
- **Prefs-dependent variants** that must all be supported: `blackCanvas` (exact-class check excludes StackWindow), `noBorder`, `open100Percent`, `interpolateScaledImages`, `mouseWheelStackScrolling`, `guiScale` (scales TEXT_GAP, info font, and the 12×14 icons).

## The canvas

`ij/gui/ImageCanvas.java` is an AWT `Canvas` subclass that is the sole owner of the image→screen mapping. It implements `MouseListener` and `MouseMotionListener` itself, but delegates all keyboard handling to the main `ImageJ` frame (`addKeyListener(ij)`, `setFocusTraversalKeysEnabled(false)`) — `ij/gui/ImageCanvas.java:105-108`. The mouse *wheel* is **not** handled by the canvas; it is handled by the enclosing `ImageWindow` (`ij/gui/ImageWindow.java:646`).

### Geometry state

| Field | Meaning | Init |
|---|---|---|
| `srcRect` | region of the image (image px) currently displayed | `(0,0,imageWidth,imageHeight)` — `ij/gui/ImageCanvas.java:102` |
| `magnification` | screen px per image px | `1.0` — `ij/gui/ImageCanvas.java:104` |
| `dstWidth/dstHeight` | canvas size in screen px; mirror of `setSize()` | image size — `ij/gui/ImageCanvas.java:188-192` |
| `imageWidth/imageHeight` | full image dimensions | from `ImagePlus` |
| `xMouse/yMouse` | last cursor position in **image** coords | — |

`setSourceRect()` clamps `r` into the image (x,y≥0; w,h≥1; w≤imageWidth, h≤imageHeight; then x+w and y+h pushed back inside) and then **derives** `magnification = dstWidth/srcRect.width` — `ij/gui/ImageCanvas.java:135-171`. So `magnification` is redundant state and can hold non-zoom-level values. `setMagnification2()` clamps to `[1/72, 32]` — `ij/gui/ImageCanvas.java:736-743`.

### The paint path

`update(Graphics)` is overridden to call `paint(g)` directly, so AWT's default clear-then-paint is suppressed — `ij/gui/ImageCanvas.java:208-210`.

`paint()` — `ij/gui/ImageCanvas.java:212-247`:
1. Set `painted = true`. Fetch `roi = imp.getRoi()`, `overlay = imp.getOverlay()`.
2. **Route decision.** If `roi!=null || overlay!=null || showAllOverlay!=null || Prefs.paintDoubleBuffered || (IJ.isLinux() && magnification<0.25)` → `roi.updatePaste()` then, if `imageWidth!=0`, `paintDoubleBuffered(g)`; `setPaintPending(false)`; return.
   **Two of those five terms are dead.** `Prefs.paintDoubleBuffered` is declared (`ij/Prefs.java:160`) and read here, but **never assigned anywhere in the tree** — so it is always `false`. The `DOUBLE_BUFFER` options bit is written from a *different* field, `Prefs.doubleBuffer` (`ij/Prefs.java:96`, saved at `:610`), which is itself never read; setting the preference therefore has no effect. And the `IJ.isLinux()` term never fires on a Windows target. Effectively: **double-buffer exactly when a ROI or overlay exists**, take the direct path otherwise.
3. Otherwise, direct path: if `imageUpdated` → clear flag and `imp.updateImage()` (which does `img = ip.createImage()`, `ij/ImagePlus.java:446-453`).
4. `setInterpolation(g, Prefs.interpolateScaledImages)`.
5. `g.drawImage(img, 0, 0, (int)(srcRect.width*magnification+0.5), (int)(srcRect.height*magnification+0.5), srcRect.x, srcRect.y, srcRect.x+srcRect.width, srcRect.y+srcRect.height, null)` — note the **+0.5 rounding on the destination extent only**; the source rect is exact integers.
6. `drawOverlay(overlay, g)` — image overlay.
7. `drawOverlay(showAllOverlay, g)` — the ROI Manager "Show All" overlay, always **on top of** the image overlay.
8. `drawRoi(roi, g)` — the single active ROI, last, so it wins.
9. If `srcRect.width<imageWidth || srcRect.height<imageHeight` → `drawZoomIndicator(g)`.
10. `OutOfMemoryError` is caught and reported via `IJ.outOfMemory("Paint")`; `setPaintPending(false)` always runs.

`paintDoubleBuffered()` (`ij/gui/ImageCanvas.java:538-571`) performs steps 3-9 in exactly the same order into an offscreen `Image` sized `(int)(srcRect.width*mag+0.5) × (int)(srcRect.height*mag+0.5)`, cached in `offScreenImage` and re-created only when that size changes, then blits it at (0,0). `resetDoubleBuffer()` drops the cache. Nothing in the canvas paints a background — uncovered canvas area is the window's background (white, or `ImageJ.backgroundColor` on Linux, or black if `Prefs.blackCanvas`) — `ij/gui/ImageWindow.java:74-83`. The 1-px border rectangle around the canvas is drawn by the *window*, not the canvas, and only when the canvas is at least `MIN_WIDTH/MIN_HEIGHT` and `!Prefs.noBorder && !IJ.isLinux()` — `ij/gui/ImageWindow.java:404-411`.

`drawRoi(Roi, Graphics)` has a special case: if the ROI is the private `currentRoi`, its stroke colour and fill colour are temporarily nulled and stroke width forced to 1 before `roi.draw(g)`, then restored, and `currentRoi` is cleared — `ij/gui/ImageCanvas.java:261-279`. Overlay ROIs are drawn via `roi.drawOverlay(g)` (or `TextRoi.drawText`) with `Roi.onePixelWide` (`new BasicStroke(1)`, `ij/gui/Roi.java:71`) installed whenever the ROI has no explicit stroke, and `Graphics2D` stroke is reset to `Roi.onePixelWide` at the end of `drawOverlay` — `ij/gui/ImageCanvas.java:375, 414-438`.

### Interpolation / scaling — exact rule

`setInterpolation(g, interpolate)` — `ij/gui/ImageCanvas.java:249-259`:

| magnification | `Prefs.interpolateScaledImages` | Hint set |
|---|---|---|
| `== 1.0` | either | **none** (returns immediately) |
| `< 1.0` | either | `KEY_RENDERING = VALUE_RENDER_QUALITY` |
| `> 1.0` | true | `KEY_RENDERING = VALUE_RENDER_QUALITY` |
| `> 1.0` | false | `KEY_INTERPOLATION = VALUE_INTERPOLATION_NEAREST_NEIGHBOR` |

The threshold is exactly 1.0. Note the `else if` chain: when `interpolateScaledImages` is on and mag>1, **only** `KEY_RENDERING` is set — `KEY_INTERPOLATION` is never explicitly set, so smoothing at high zoom comes from the JDK's interpretation of RENDER_QUALITY (bilinear in practice). `Prefs.interpolateScaledImages` is bit 2 of `prefs.options` and is **off** by default (`defaultOptions` does not include `INTERPOLATE`) — `ij/Prefs.java:44, 552-558`. Down-scaling is therefore *always* quality-rendered; up-scaling is nearest-neighbour by default.

The hints are set on the `Graphics` for that paint only, and they are set on the offscreen `Graphics` in the double-buffered path (`ij/gui/ImageCanvas.java:553`) — never on the final blit of the offscreen image (which is 1:1 anyway).

### Coordinate systems

| Method | Formula | Rounding |
|---|---|---|
| `offScreenX(sx)` | `srcRect.x + (int)(sx/magnification)` | truncate toward zero — nearest **pixel centre** |
| `offScreenY(sy)` | `srcRect.y + (int)(sy/magnification)` | same |
| `offScreenX2(sx)` | `srcRect.x + (int)Math.round(sx/magnification)` | round — nearest **pixel border** (ROI coordinate) |
| `offScreenY2(sy)` | `srcRect.y + (int)Math.round(sy/magnification)` | same |
| `offScreenXD(sx)` | `srcRect.x + sx/magnification` | none (double) |
| `offScreenYD(sy)` | `srcRect.y + sy/magnification` | none |
| `screenX(ox)` | `(int)((ox-srcRect.x)*magnification)` | truncate |
| `screenY(oy)` | `(int)((oy-srcRect.y)*magnification)` | truncate |
| `screenXD(ox)` / `screenYD(oy)` | same, `double` input | truncate |

`ij/gui/ImageCanvas.java:677-726`. Load-bearing consequences: `(int)` truncates **toward zero**, not toward −∞, so `offScreenX(-1) == srcRect.x` at mag 1.0 — same pixel as `sx=0`; Python's `int()` matches but `math.floor`/`//` do not. `screenX(offScreenX(sx)) != sx` in general (at mag 8, screen x 0..7 all round-trip to 0). `offScreenX` (pixel centre) vs `offScreenX2` (pixel border) is a real semantic split: hit-testing and pixel readout use the former, ROI geometry the latter (or `offScreenXD`). There is **no** rounding of `srcRect.x*magnification` — blits start on integer source pixels, so panning is never sub-pixel.

### The pixel pipeline: `ImageProcessor` → AWT `Image`

`imp.getImage()` returns a cached `img`, creating it with `ip.createImage()` if null (`ij/ImagePlus.java:596-600`); `imp.updateImage()` unconditionally regenerates it (`ij/ImagePlus.java:446-453`). `ImageCanvas` only calls `updateImage()` when its `imageUpdated` flag was set by `ImagePlus.updateAndDraw()` → `canvas.setImageUpdated()` (`ij/ImagePlus.java:328-332`).

| Type | `createImage()` | Display-range handling |
|---|---|---|
| 8-bit (`ByteProcessor`) | `BufferedImage(cm, raster, false, null)` over a `DataBufferByte` **aliasing the live `pixels` array**, with an `IndexColorModel`; raster and image cached, image rebuilt only when `cm != cm2` — `ij/process/ByteProcessor.java:104-122` | Display range is baked into the **LUT**, not the pixels: `setMinAndMax` builds a new 256-entry `IndexColorModel` where entries `<min` get LUT[0], `>max` get LUT[255], and in between `index = (int)(256.0*(i-min)/(max-min))` clamped to 0..255 — `ij/process/ByteProcessor.java:433-473`. `create8BitImage()` returns `pixels` unchanged — `ij/process/ByteProcessor.java:1310-1312` |
| 16-bit (`ShortProcessor`) | 8-bit `pixels8` buffer + `IndexColorModel` — `ij/process/ShortProcessor.java:90-165` | `create8BitImage`: `min2=(int)getMin()`, `max2=(int)getMax()`, `scale = 256.0/(max2-min2+1)`; per pixel `value=(px&0xffff)-min2`, clamp `<0`→0, `value=(int)(value*scale+0.5)`, clamp to `maxValue` (255; **254** when thresholding) — `ij/process/ShortProcessor.java:125-145`. Note `256.0/(range+1)`, *not* `255/range`. |
| 32-bit (`FloatProcessor`) | as 16-bit — `ij/process/FloatProcessor.java:157-228` | `scale = 255.0/(max2-min2)` (double, no `+1`); `ivalue=(int)((px-min2)*scale+0.5)`, clamp low to 0.0 and high to 255 (254 when thresholding) — `ij/process/FloatProcessor.java:190-208` |
| RGB (`ColorProcessor`) | `BufferedImage` over `DataBufferInt` aliasing `pixels`, with `DirectColorModel(24, 0xff0000, 0xff00, 0xff)` — `ij/process/ColorProcessor.java:60-87`. `IndexColorModel` is rejected. | none |

Extra rules: 16/32-bit `createImage()` skips regenerating `pixels8` when `lutAnimation` is true and `pixels8` exists, so LUT-only changes reuse the cached 8-bit buffer (`ij/process/ShortProcessor.java:96-97`, `ij/process/FloatProcessor.java:163-164`). Thresholding overwrites `pixels8` *after* scaling: `BLACK_AND_WHITE_LUT` → in-range 255, out-of-range 0; `RED_LUT` → in-range 255 only, scaled 0..254 elsewhere (`ij/process/ShortProcessor.java:100-120`, `ij/process/FloatProcessor.java:167-185`). Default LUT is a 256-entry grayscale `IndexColorModel(8,256,r,g,b)` with `r[i]=g[i]=b[i]=i` (`ij/process/ImageProcessor.java:2667-2681`); the `SampleModel` is `IndexColorModel.createCompatibleWritableRaster(1,1)`'s, resized — 8 bits/pixel byte-interleaved (`ij/process/ImageProcessor.java:2657-2665`). Composite images build an `int[]` RGB buffer by OR-ing per-channel LUT lookups of each channel's 8-bit image via `updateComposite()` (`UPDATE_RED/GREEN/BLUE`, `SET_FIRST_CHANNEL`, `SUM_PROJECTION`) — `ij/process/ImageProcessor.java:2735-2806`.

### Zoom (canvas-owned)

Zoom levels — `ij/gui/ImageCanvas.java:811-814` (23 entries, exact):
`1/72, 1/48, 1/32, 1/24, 1/16, 1/12, 1/8, 1/6, 1/4, 1/3, 1/2, 0.75, 1.0, 1.5, 2, 3, 4, 6, 8, 12, 16, 24, 32`.
`getLowerZoomLevel`/`getHigherZoomLevel` walk this array; the ceiling is 32.0 and the floor is 1/72.

`zoomIn(sx,sy)` — `ij/gui/ImageCanvas.java:842-869`: returns immediately at mag≥32; clears `scaleToFit`. **Zoom anchor stickiness:** if the cursor has moved more than `MAX_MOUSEMOVE_ZOOM = 10` screen px (squared-distance test) since the last zoom, or no target exists, the anchor `zoomTargetOX/OY` is recomputed as `offScreenX/Y(sx)` — or of the canvas centre `dstWidth/2, dstHeight/2` if the cursor is outside `[0,dstWidth)×[0,dstHeight)`. Otherwise successive zooms keep the same image pixel fixed. Then it tries to enlarge the **window** (`canEnlarge`) before shrinking `srcRect`; `IJ.altKeyDown()` forces `canEnlarge` to return null so the window never grows — `ij/gui/ImageCanvas.java:889-891`.

`adjustSourceRect(newMag, x, y)` — `ij/gui/ImageCanvas.java:872-884`: `w = round(dstWidth/newMag)`, and **`if (w*newMag < dstWidth) w++`** (same for h); rect is centred as `(x-w/2, y-h/2, w, h)` then clamped into the image. The `w++` guarantees the blit covers the whole canvas.

`zoomOut(sx,sy)` — `ij/gui/ImageCanvas.java:921-981`: same anchor logic. If `|srcRect aspect − image aspect| > 0.05` it takes a separate branch that scales `srcRect` by `oldMag/newMag` and may shrink the canvas. Otherwise, if `imageWidth*newMag > dstWidth` it enlarges `srcRect` around the anchor (same `w++` correction); else it resets `srcRect` to the full image, resizes the canvas to `imageWidth*newMag × imageHeight*newMag` and packs the window.

`zoom100Percent()` iterates `zoomIn`/`zoomOut` from the window's initial magnification until mag==1.0, then `adjustSourceRect(1.0, screenX(xMouse), screenY(yMouse))` — using canvas centre if the mouse has exited — `ij/gui/ImageCanvas.java:1003-1028`.

**Scroll wheel** (`ij/gui/ImageWindow.java:646-685`): `amount = max(e.getScrollAmount(), 1)`; `rotation==0` returns. If Ctrl **or** Shift is down → `zoomIn`/`zoomOut` at `screenX/Y(ic.getCursorLoc())` (negative rotation = in). Else if space bar is down **or** `srcRect.height == imageHeight` → horizontal pan: `srcRect.x += rotation*amount*max(imageWidth/200, 1)`, clamped. Else vertical pan: `srcRect.y += rotation*amount*max(imageHeight/200, 1)`, clamped. Repaint only if `srcRect` actually moved. Note this mutates the canvas's live `srcRect` object in place.

**Space-bar panning:** `setCursor()` returns `handCursor` whenever `IJ.spaceBarDown()`, before any tool dispatch — `ij/gui/ImageCanvas.java:627-630`. `mousePressed` calls `setupScroll(ox,oy)` (records `xMouseStart/yMouseStart` in image coords and `xSrcStart/ySrcStart`) and returns — `ij/gui/ImageCanvas.java:1130-1134`. `mouseDragged` routes to `scroll(x,y)` when the tool is HAND or space is down — `ij/gui/ImageCanvas.java:1352-1353`. `scroll()` computes `ox = xSrcStart + (int)(sx/magnification)`, `newx = xSrcStart + (xMouseStart - ox)`, clamps to `[0, imageWidth-srcRect.width]`, mutates `srcRect.x/y`, then `imp.draw()` (full canvas repaint) and `Thread.yield()` — `ij/gui/ImageCanvas.java:1030-1043`.

### Zoom indicator thumbnail

`drawZoomIndicator(g)` — `ij/gui/ImageCanvas.java:507-534`. Drawn whenever `srcRect` is smaller than the image in either dimension, unless `hideZoomIndicator` is set (used during `flatten`).

| Property | Value |
|---|---|
| Position | top-left, `x1 = 10`, `y1 = 10` (screen px, unscaled) |
| Outer box | `w1 = 64`; if `aspectRatio = imageHeight/imageWidth > 1.0` then `w1 = (int)(64/aspectRatio)`; `h1 = (int)(w1*aspectRatio)`; both floored to a minimum of 4 |
| Inner box | `w2 = (int)(w1*srcRect.width/imageWidth)`, `h2` likewise; minimum 1. Offset `x2 = (int)(w1*srcRect.x/imageWidth)`, `y2` likewise |
| Colour | `new Color(128, 128, 255)` for both boxes |
| Stroke | `Roi.onePixelWide` (`BasicStroke(1)`) |
| Inner fill | **filled** if `w2*h2 <= 200 || w2 < 10 || h2 < 10`, else outlined |

Note the outer box is drawn with `drawRect(x1,y1,w1,h1)`, so it spans `w1+1` device pixels.

### Overlay labels

`drawRoiLabel` — `ij/gui/ImageCanvas.java:440-505`. Fonts: `smallFont = SansSerif PLAIN 9`, `largeFont = IJ.font12` (`ij/gui/ImageCanvas.java:385-388`); size 12 if the ROI's on-screen `width>40 || height>40` else 9; for `PointRoi`, 9 (point size 0-1), 10 (2-3), 12 (4). Text is the 1-based index, or `roi.getName()` when `drawNames`. Placement `x + width/2 - stringWidth/2`, `y + height/2 + max(size/2,6)`, drawn at `y-2`; background (when `getDrawBackgrounds()`) is `fillRoundRect(x-1, y-h2+2, w+1, h2-2, 5, 5)`. Label colour defaults white; absent an explicit colour it is white when the default colour's mean RGB `<128` else black, with the default colour as background (`ij/gui/ImageCanvas.java:384-412`). Hit rects are cached in `labelRects` so labels are clickable. Default overlay/show-all colour `new Color(0,255,255)` (`ij/gui/ImageCanvas.java:50`); active-ROI colour `Roi.getColor()`, default yellow (`ij/gui/Roi.java:72`). Scalable label fonts are multiplied by `magnification` (`ij/gui/ImageCanvas.java:323-327`).

### Mouse behaviour

`mousePressed` — `ij/gui/ImageCanvas.java:1107-1265`, in order: (1) if the window is animating (`running2`) and the tool isn't MAGNIFIER, stop the animation and return; (2) if the tool isn't MAGNIFIER and the event `isPopupTrigger()` (or, on non-Mac, META is down) → `handlePopupMenu` and return; (3) if space is down → `setupScroll` and return; (4) if over an overlay label, or within 300 ms of the previous press and not a drawing tool → try `activateOverlayRoi`; (5) dispatch to `Toolbar.getPlugInTool().mousePressed` (returns if consumed); (6) tool switch below.

| Tool (`ij/gui/Toolbar.java:24-38`) | Button 1 | Modifier behaviour |
|---|---|---|
| MAGNIFIER (11) | `zoomIn(x,y)`; repaint whole window if mag≤1 | Shift → `zoomToSelection` (a macro that live-drags a rectangle then runs `To Selection`); Alt/Meta/Ctrl → `zoomOut`, repaint window if mag<1 |
| HAND (12) | `setupScroll(ox,oy)` | — |
| DROPPER (13) | `setDrawingColor(ox,oy,false)` → sets foreground | Alt → sets **background** colour |
| WAND (8) | `IJ.doWand(imp, ox, oy, WandToolOptions.getTolerance(), mode)`; `Prefs.smoothWand` appends `" smooth"` | Clicking inside an existing ROI with tolerance 0 (or thresholded) deletes it if it covers the whole image, else (no Alt) falls through to `handleRoiMouseDown` |
| OVAL (1) | if `Toolbar.getBrushSize()>0` → `new RoiBrush()`, else `handleRoiMouseDown` | — |
| ≥ CUSTOM1 (15) | `Toolbar.getInstance().runMacroTool(id)` — unless the plugin tool is named `"Arrow Tool"`, then `handleRoiMouseDown` | — |
| all selection tools | `handleRoiMouseDown(e)` | Shift → `roi.modState = ADD_TO_ROI`; Alt → `SUBTRACT_FROM_ROI`; only for tools `≤ FREEROI` plus WAND and POINT — `ij/gui/ImageCanvas.java:1445-1459` |

`handleRoiMouseDown` (`ij/gui/ImageCanvas.java:1367-1443`): if a handle is hit → `mouseDownInHandle`; a full-image RECTANGLE ROI is deleted on click; clicking inside an existing ROI with `NO_MODS` → `handleMouseDown` (drag-move), with mods → delete and start a new ROI; multi-point mode adds a point (Shift constrains to the first point's row or column by comparing `|dx/dy|` to 1.0); otherwise `imp.createNewRoi(sx,sy)`.

**Long click → context menu:** after dispatch, a `java.util.Timer` fires after `longClickDelay = 1000` ms (settable, 0 disables) and shows the popup if the ROI is unchanged and the cursor has not moved — `ij/gui/ImageCanvas.java:1237-1263, 91`. `mouseReleased` cancels the timer, and separately treats a press >250 ms at the same image pixel, or Alt/Ctrl/Cmd-click with no ROI, as "activate the overlay ROI under the cursor" — `ij/gui/ImageCanvas.java:1589-1636`. Overlay `Line` ROIs get a fattened grab region of `1.1 + 5/magnification` image px — `ij/gui/ImageCanvas.java:1665`.

`mouseReleased` also deletes a zero-width or zero-height ROI still in `CONSTRUCTING` state, except for POLYGON/POLYLINE/ANGLE/LINE/POINT and `TextRoi` — `ij/gui/ImageCanvas.java:1627-1634`. `mouseDragged` sets `flags = InputEvent.BUTTON1_MASK` when `getModifiers()` returns 0 (Mac OS 9 workaround) — `ij/gui/ImageCanvas.java:1350-1351`.

The ROI right-click popup contains exactly: `ROI Properties... `, `Roi Defaults...`, `Add to Overlay`, `Add to ROI Manager`, `Duplicate...`, `Fit Spline`, `Create Mask`, `Measure` — `ij/gui/ImageCanvas.java:1791-1806` (note the trailing spaces in the first label).

### Cursors

`setCursor(sx,sy,ox,oy)` — `ij/gui/ImageCanvas.java:618-657`, evaluated in this order:

| Condition | Cursor |
|---|---|
| `IJ.spaceBarDown()` | `HAND_CURSOR` |
| tool == MAGNIFIER | `MOVE_CURSOR` (not a magnifier glyph) |
| tool == HAND | `HAND_CURSOR` |
| tool ≥ CUSTOM1 and not the Arrow Tool | `DEFAULT_CURSOR` if `Prefs.usePointerCursor` else `CROSSHAIR_CURSOR` |
| over an ROI handle (`roi.isHandle(sx,sy)>=0`, ROI not CONSTRUCTING) | `HAND_CURSOR` |
| over an overlay label (`overOverlayLabel`) | `HAND_CURSOR` |
| `Prefs.usePointerCursor`, or inside a non-constructing ROI | `DEFAULT_CURSOR` |
| otherwise | `CROSSHAIR_CURSOR` |

`mouseExited` sets `DEFAULT_CURSOR` and clears the status line — `ij/gui/ImageCanvas.java:1330-1341`.

### Status-line readout

`mouseMoved` → `win.mouseMoved(ox,oy)` → `imp.mouseMoved(ox,oy)` → `IJ.showStatus(getLocationAsString + getValueAsString + title)` — `ij/gui/ImageCanvas.java:1712-1744`, `ij/ImagePlus.java:2786-2792`. Guards: nothing is shown while an ROI is being constructed/moved (`roi.getState()!=NORMAL`); if `ox>=imageWidth || oy>=imageHeight` the status line is cleared; and text set by `IJ.showStatus()` is not overwritten until the cursor has moved **>12 screen px** (`(sx-sx2)²+(sy-sy2)² > 144`) — `ij/gui/ImageCanvas.java:1737`. `title` is `" (<image title>)"` only while Alt is held.

Location (`ij/ImagePlus.java:2823-2846`): `" x=<X>, y=<Y>"` (leading space). When calibrated, the raw pixel index is appended in parentheses: `" x=1.25 (5), y=2.50 (10)"`. Numbers use `n==(int)n ? str(int) : IJ.d2s(n)` where the default `d2s` is **2 decimals** (`ij/IJ.java:992-994`). For stacks (`stackSize>1`) `", z=<slice-1>"` is appended — **0-based**. For FHT/FFT images the whole location string is replaced by `"r=<n> <unit>/c (<r>), theta= <t>°"` (or `"r=Infinity/c (0)"` at the origin) — `ij/ImagePlus.java:2805-2820`.

Value (`ij/ImagePlus.java:2848-2880`), per type:

| Type | Format |
|---|---|
| 8-bit, 16-bit | `", value=147"`; if density-calibrated `", value=<d2s(cal)> (147)"` |
| 8-bit colour (COLOR_256) | `", index=7, value=255,128,0"` if not calibrated, else falls through to the gray form using the index |
| 32-bit float | `", value=1.0"` when the value is integral (`d2s(v,0)+".0"`), else `IJ.d2s(v, 4, 7)` — 4 significant digits, max 7 digits, switching to exponential for very large/small values (`ij/IJ.java:1038-1050`) |
| RGB, 1 channel | `", value=<raw int>"` |
| RGB | `", value=255,128,000 (#ff8000)"` — each channel zero-padded to **3 digits** by `IJ.pad`, then a colour name if one matches, else `#rrggbb` (`ij/plugin/Colors.java:208-214`) |
| Plot windows | empty string |

`setDrawingColor` (the dropper) uses `imp.getPixel`, and for 16/32-bit maps the value to a LUT index with `index = (int)(255.0*(value-min)/(max-min))` clamped to 0..255, then shows `"(r, g, b)"` in the status line — `ij/gui/ImageCanvas.java:1052-1093`.

### Repaint strategy

- `ImagePlus.draw()` → `canvas.repaint()` (full canvas) — `ij/ImagePlus.java:286-289`. `ImagePlus.draw(x,y,w,h)` converts image coords via `screenX/screenY` and `w*mag`, `h*mag` and calls `repaint(x,y,w,h)` — `ij/ImagePlus.java:292-304`.
- `ImagePlus.updateAndDraw()` sets `canvas.setImageUpdated()` (so the next paint regenerates the AWT image) then `draw()` — `ij/ImagePlus.java:310-333`.
- `paintPending` is an `AtomicBoolean` set by callers and cleared at the end of `paint()`; `hideZoomIndicator(boolean)` sets it, repaints, and spin-waits up to **500 ms** in 10 ms steps for the paint to complete — `ij/gui/ImageCanvas.java:1766-1777`.
- Caching layers: (a) `ImagePlus.img` (the AWT `Image`); (b) `ImageProcessor.pixels8` (the windowed 8-bit buffer for 16/32-bit); (c) `ImageProcessor.raster`/`image`/`sampleModel`; (d) `ImageCanvas.offScreenImage`. Only (d) belongs to the canvas.
- **Large-image handling:** the only explicit accommodation is the `IJ.isLinux() && magnification<0.25` clause forcing the double-buffered path, documented as a workaround for large images not showing at low magnification — `ij/gui/ImageCanvas.java:216-218`. There is no tiling, no LOD pyramid, and no partial decode: `drawImage` always scales the whole `srcRect` in one call.
- `resizeCanvas` (`ij/gui/ImageCanvas.java:746-772`) recomputes `srcRect.width = (int)(dstWidth/magnification)` on window resize; `fitToWindow` sets `magnification = min(xmag, ymag)` using `ImageWindow.HGAP = VGAP = 5` and the window insets and slider height — `ij/gui/ImageCanvas.java:774-790`, `ij/gui/ImageWindow.java:20-21`.

### Reimplementation notes

Java2D/AWT semantics this component depends on, and where a naive Qt/Tk port diverges visibly:

1. **`IndexColorModel` as the display-range mechanism for 8-bit.** ImageJ never rescales 8-bit pixel data for display; brightness/contrast rewrites a 256-entry palette (`ij/process/ByteProcessor.java:433-473`) with `(int)(256.0*index/(max-min))`. A port that instead scales pixels will differ by the exact clamping at LUT[0]/LUT[255] and will lose the "adjust display without touching data" contract. Note the palette uses `256.0` in the numerator (so `index` reaches 255 only via the clamp) — reproducing it as `255.0*` gives a different palette.
2. **The `256.0/(max-min+1)` vs `255.0/(max-min)` split** between 16-bit and 32-bit windowing (`ij/process/ShortProcessor.java:132` vs `ij/process/FloatProcessor.java:198`) is not a typo and must be preserved per type, along with `+0.5` rounding and the 254 cap while thresholding.
3. **`(int)` truncation toward zero in every coordinate conversion.** Python's `int()` matches; `//`, `math.floor`, `round()` and NumPy's `astype(int)` on negatives do not all match. `round()` in Python 3 is banker's rounding and must **not** be used where the source has `Math.round` (which is `floor(x+0.5)`) — `offScreenX2`, `adjustSourceRect`.
4. **`drawImage` with src/dst rectangles plus rendering hints** is the entire scaler. `VALUE_RENDER_QUALITY` is a *hint*, not an algorithm — the JDK typically resolves it to bilinear. A Qt port should use `SmoothPixmapTransform` for mag<1 (and for mag>1 only when the interpolate preference is on) and `FastTransformation`/nearest otherwise, with the switch at exactly mag==1.0 producing *no* hint. Down-scaling by large factors via one bilinear step aliases in a specific way; a port using area-averaging or mipmaps will look visibly cleaner and therefore wrong.
5. **Destination size uses `+0.5` rounding but source does not**, and `adjustSourceRect` adds the `w++` correction. Skipping either leaves a 1-px unpainted strip at the canvas right/bottom edge at fractional magnifications.
6. **Aliased `DataBuffer`s.** `ByteProcessor`/`ColorProcessor` wrap the live `pixels` array with no copy, so pixel edits appear on the next repaint with no explicit invalidation. Ports using immutable image objects must add explicit invalidation or they will show stale pixels.
7. **`Graphics2D` defaults.** Antialiasing is **off** unless explicitly enabled; the canvas only ever enables `KEY_TEXT_ANTIALIASING` for overlay label fonts larger than 12 pt (`ij/gui/ImageCanvas.java:409-410`). Stroke default is `BasicStroke(1)` — a 1.0-width stroke in Java2D on integer coordinates paints exactly one device pixel; Qt's cosmetic vs non-cosmetic pens and half-pixel offsets are a common source of visibly fatter or offset ROI outlines. `drawRect(x,y,w,h)` spans `w+1` pixels — the zoom indicator boxes are 65 px wide for `w1=64`.
8. **Fonts.** `SansSerif PLAIN 9` and `IJ.font12` are logical Java fonts; metrics (`FontMetrics.stringWidth`, `getAscent`, `getDescent`) feed label centring, so any metric difference moves overlay labels.
9. **Colours are exact literals:** zoom indicator `RGB(128,128,255)`; default show-all/overlay `RGB(0,255,255)`; active ROI yellow; overlay label default white. Do not substitute theme colours.
10. **`update(Graphics)` overridden to skip clearing.** The canvas never erases itself; if the image does not cover the canvas the previous content persists until the window repaints. Qt/Tk widgets that auto-clear will produce different (arguably nicer) results at fractional magnifications.
11. **`srcRect` is a mutable shared object** that `ImageWindow.mouseWheelMoved` and `scroll()` mutate in place without going through `setSourceRect()` — so its clamping invariants are enforced ad hoc at each call site. A port with an immutable viewport must replicate each site's clamping exactly.
12. **Timing constants are user-visible:** 1000 ms long-click popup, 300 ms double-press overlay activation, 250 ms long-press overlay activation, 500 ms `hideZoomIndicator` spin, 10-screen-px zoom anchor stickiness, 12-screen-px status-line hold.

## ROIs and overlays

### Class hierarchy, creating tool, type constants

Type constants (`ij/gui/Roi.java:50-51`): `RECTANGLE=0, OVAL=1, POLYGON=2, FREEROI=3, TRACED_ROI=4, LINE=5, POLYLINE=6, FREELINE=7, ANGLE=8, COMPOSITE=9, POINT=10`. States: `CONSTRUCTING=0, MOVING=1, RESIZING=2, NORMAL=3, MOVING_HANDLE=4`. `MAX_ROI_GROUP=65535`.

Interactive creation is dispatched in `ij/ImagePlus.java` `createNewRoi()` from `Toolbar.getToolId()`.

| Class | Tool (Toolbar id) | type | Distinctive |
|---|---|---|---|
| `Roi` | rectangle (0) | RECTANGLE | Base class. `cornerDiameter>0` ⇒ rounded rect (`drawRoundRect`). No sub-pixel for plain rect/oval (`Roi.java:41`). |
| `OvalRoi` | oval (1) | OVAL | `drawOval` in the bounding box; 8 handles, 4 of them inset by 0.14645×W/H (`OvalRoi.java:287-294`). |
| `PolygonRoi` | polygon (2), polyline (5), angle (14) | POLYGON / POLYLINE / ANGLE / TRACED_ROI | Click-per-vertex construction; `boxSize=8` start box; spline fit (`xSpline`). |
| `FreehandRoi` | freehand (3), freeline (6) | FREEROI / FREELINE | Subclass of `PolygonRoi`; appends a point per drag pixel; alt during drag = `wipeBack` (`FreehandRoi.java:34-38`). |
| `Line` | line (4) | LINE | `x1d,y1d,x2d,y2d`; 3 handles (both ends + midpoint). `contains()` returns **false** unless strokeWidth>1 (`Line.java:567-575`). |
| `Arrow` | line tool named "arrow" | LINE | `Line` subclass. Styles `FILLED=0,NOTCHED=1,OPEN=2,HEADLESS=3,BAR=4`; default width 2, head size 10 (0-30) (`Arrow.java:15-28`). |
| `PointRoi` | point / multi-point (7) | POINT | `PolygonRoi` subclass; per-point counter (0-99, `MAX_COUNTERS=100`) and per-point stack position; `POINTWISE_POSITION=-2`. |
| `TextRoi` | text (9) | RECTANGLE | Rect + up to `MAX_LINES=50` lines of text; keystrokes routed via `addChar()`. |
| `EllipseRoi` | oval tool, `ELLIPSE_ROI` variant | FREEROI | 72-vertex polygon approximation, `defaultRatio=0.6` minor/major (`EllipseRoi.java:11-16`). |
| `RotatedRectRoi` | rectangle tool, `ROTATED_RECT_ROI` variant | FREEROI (POLYGON via API ctor) | 4-point polygon, `DefaultRectWidth=50`; handles at edge midpoints. |
| `ShapeRoi` | not a tool — result of boolean ops / `Selection("from")` | COMPOSITE | Wraps `java.awt.Shape`; `FLATNESS=0.1`, `FILL_FLATNESS=0.01`, `MAXERROR=1.0e-3`, `MAXPOLY=10`. |
| `ImageRoi` | Image>Overlay>Image to Selection | RECTANGLE | Draws a bitmap with an `AlphaComposite` (opacity 0-1, default 1.0). |

`ShapeRoi.trySimplify()` reduces a composite back to a simple ROI using `guessType()` (`ShapeRoi.java:534-556`): `longEdges = polygonLength/(n·√n) >= 2`; n<2 ⇒ none; n==2 open ⇒ LINE; n==3 open + forceAngle ⇒ ANGLE; n==4 closed + axis-aligned-integer + longEdges ⇒ RECTANGLE; closed + axis-aligned-integer otherwise ⇒ TRACED_ROI; n≤10 or longEdges ⇒ POLYGON/POLYLINE; else FREEROI/FREELINE.

### Drawing appearance

**There is no "marching ants" in ij1 1.54u.** No dash array, no animation timer, no repaint loop exists for selections — a grep for `dash` across `ij/` finds only `stroke.getDashArray()` being copied in `Roi.getScaledStroke()` (`Roi.java:2178`). The active selection is a **static, solid, 1-pixel** outline. Any dashing is only what a script sets via `Roi.setStroke(BasicStroke)`.

| Property | Value | Source |
|---|---|---|
| Default outline colour | `Prefs.getColor(Prefs.ROICOLOR, Color.yellow)` = `#FFFF00` | `Roi.java:74` |
| Colour precedence in `draw()` | `fillColor` → else `strokeColor` → else `ROIColor` | `Roi.java:1309-1310` |
| Stroke | `stroke==null` ⇒ AWT default 1.0 px; else `getScaledStroke()` (line width × magnification, floor `minStrokeWidth=0.1`) but only if `scaleStrokeWidth` | `Roi.java:2170-2181` |
| Default stroke width | `Roi.defaultStrokeWidth` (0 = plain 1px). If ≤1 and `Prefs.getGuiScale()>1`, becomes guiScale (min 1.5) | `Roi.java:1393-1401` |
| Antialiasing | `KEY_ANTIALIASING` ON unless `setAntiAlias(false)` | `Roi.java:2048-2051` |
| Fill | `fillColor!=null` ⇒ `fillRect`/`fillOval`/`fillPolygon`/`g2d.fill(shape)`; if `strokeColor` also set, outline redrawn on top in `strokeColor`. `TextRoi` is never filled by the base rect draw. | `Roi.java:1335-1360` |
| ROI groups | group>0 forces `strokeColor` from the Glasbey LUT entry `group` | `Roi.java:1928-1952` |
| Rendering path | `ImageCanvas.paint()` switches to `paintDoubleBuffered()` whenever a ROI or any overlay exists | `ij/gui/ImageCanvas.java:216-225` |

**Active vs inactive window: identical.** ImageJ1 has no focus-dependent ROI rendering; `ImageWindow.paint()` only draws a 1-px rectangle 1 px outside the canvas (skipped if `Prefs.noBorder` or Linux) (`ij/gui/ImageWindow.java:404-411`). The **only** state recolour is `isActiveOverlayRoi()` — when the current ROI is *also* a member of the overlay or the ROI Manager show-all list, the outline is forced to `Color.cyan`, or to `Color.magenta` if it was already cyan; and a filled ROI is drawn as a cyan *outline* instead of filled (`Roi.java:1345-1347`, `PolygonRoi.java:200-205`, `Line.java`, `ShapeRoi.java:936-941`, `PointRoi.java:283-300`).

### Handles

Handles are **never drawn** when `overlay` is true (i.e. via `drawOverlay()`) or when `clipboard!=null` (`Roi.java:1361`).

`getDefaultHandleSize()` (`Roi.java:1421-1441`): 7 px at guiScale ≤ 1.5; 9 at >1.5; 11 at ≥3; 13 at ≥4; 15 at ≥5; `(int)guiScale` at ≥11. `setHandleSize()` rounds odd sizes up by 1. Legacy `HANDLE_SIZE=5` is still used by `Line`/`PointRoi` hit tests.

`drawHandle(g,x,y)` (`Roi.java:1444-1486`) picks the *drawn* size from apparent on-screen size: for area ROIs `size = W·H·mag²`, thresholds 7500 / 1500; for `Line` `size = length·mag`, thresholds 150 / 50; while `state==CONSTRUCTING` on a non-rect/oval, size is forced above the top threshold. Result: **7×7** black square with a **5×5** inner square (>threshold1), **5×5** with **3×3** inner (>threshold2), else **3×3** with a **1×1** inner; `width<3` ⇒ a single black pixel. `inc = getHandleSize()-7` is added to the width and half-subtracted from x,y. Outer colour is always `Color.black`; inner colour is `handleColor`, default `Color.white`.

**Distinct handle colour:** the *first / start* handle is drawn with `handleColor = strokeColor!=null ? strokeColor : ROIColor` (yellow by default), then reset to white — `PolygonRoi` point 0 (`PolygonRoi.java:256`), `Line` end 1 (`Line.java:405-409`), `RotatedRectRoi` handle index 3 (`RotatedRectRoi.java:41-45`).

| ROI | Handle count / placement (index order) | Hit box (screen px, square, centred on handle) |
|---|---|---|
| `Roi` rect / `TextRoi` | 8: 0=NW,1=N,2=NE,3=E,4=SE,5=S,6=SW,7=W | `getHandleSize()+margin`, `margin = screenWidth>1280 ? 5 : 3` ⇒ **12** (or 10 on small screens) (`Roi.java:1567-1590`) |
| `OvalRoi` | 8: 0,2,4,6 inset by `0.14645·W`,`0.14645·H` (the inscribed 45° points); 1,3,5,7 at N/E/S/W edge midpoints | `getHandleSize()+3` ⇒ **10** (`OvalRoi.java:377-401`) |
| `PolygonRoi` (POLYGON/POLYLINE/ANGLE/spline) | one per vertex, index = vertex index | `getHandleSize()+5` ⇒ **12** (`PolygonRoi.java:1212-1227`) |
| `Line` / `Arrow` | 3: 0=start, 1=end, 2=midpoint | `HANDLE_SIZE+5` = **10**, `+ (int)log(strokeWidth)` if >1; the midpoint box is `size+2`=12 and offset −1 (`Line.java:585-599`) |
| `PointRoi` | one per point | `HANDLE_SIZE + pointSize` (pointSize 1/3/5/7/11/17/25 for Tiny…XXXL) ⇒ **8** at default Small. Returns −1 for **1000 ms** after the last point was added (`PointRoi.java:893-910`) |
| `EllipseRoi` | 4, at polygon vertices 0, 18, 36, 54 (of 72) — the major/minor axis ends | `getHandleSize()+5` ⇒ **12** |
| `RotatedRectRoi` | 4, at the midpoints of the four edges | `getHandleSize()+5` ⇒ **12** |
| `ShapeRoi`, `ImageRoi` | none (`ShapeRoi.isHandle` always returns −1, `ShapeRoi.java:1105-1107`; `ImageRoi` shows the base rect handles only when it is the active overlay ROI) | — |

`PointRoi` sizes are pixel diameters: `TINY=1, SMALL=3, MEDIUM=5, LARGE=7, EXTRA_LARGE=11, XXL=17, XXXL=25`; types `HYBRID=0, CROSS=1, DOT=2, CIRCLE=3` (`PointRoi.java:23-31`). Hybrid/cross arms run ±(size+2) px; stroke 3 px when size>7, 5 px when size>17; hybrid crosshair arms are always `Color.white` while the dot uses the ROI colour; a black `drawOval` ring is added when size>TINY (`PointRoi.java:283-300`).

Cursor feedback: over a handle (or an overlay label) the cursor becomes the **hand**; inside the ROI (or if `Prefs.usePointerCursor`) the **default** pointer; otherwise a **crosshair** (`ImageCanvas.java:617-656`).

### Interaction

- **Create:** press starts `CONSTRUCTING`; `grow(sx,sy)` on drag. Rect/oval anchor at the press point; `Roi.grow` clamps to the image for RECTANGLE only (`Roi.java:881-923`).
- **Constrain (shift):** `constrain = SHIFT`. For rect/oval, `growConstrained()` makes width=height=`round(√(dx²+dy²))` — i.e. a square/circle whose side is the drag *distance*, anchored at the start corner for a rect and *centred on the drag midpoint* for an oval (`Roi.java:925-946`). For polygon/polyline segments and line-handle drags, shift snaps to 90° steps (whichever of |dx|,|dy| is larger wins) (`PolygonRoi.java:1134-1143`, `Line.java` `moveHandle`).
- **Centred (ctrl, or cmd on macOS):** `center=true` — the ROI grows symmetrically about the press point (`Roi.java:906-911`, handle-drag variants at `Roi.java:996-1040`).
- **Aspect (alt):** `aspect=true`; used by `Line.moveHandle` to preserve length while rotating.
- **Move:** press inside the ROI ⇒ `MOVING`, `move()`. `handleMouseDown` records `previousSX/SY`; `Esc` calls `abortModification()` which moves back to `previousSX/SY` (or restores `previousRoi` while constructing) (`Roi.java:865-879`).
- **Nudge:** un-modified arrow keys move the ROI exactly **1 image pixel**, clamped to the image (`Roi.java:1191-1227`). With **alt or ctrl**, `nudgeCorner()` moves the lower-right corner by 1 px (rect/oval only); `Line`/`EllipseRoi` override it to move end point 2 by `1/magnification` (`ij/ImageJ.java:532-558`, `Line.java:640`, `EllipseRoi.java:102-116`). Nudging is suppressed while the ROI Manager is the active window. With shift (or no ROI) on a stack the arrows change slice instead.
- **ADD / SUBTRACT composites:** on mouse-down `setRoiModState()` sets `previousRoi.modState` to `ADD_TO_ROI` for **shift**, `SUBTRACT_FROM_ROI` for **alt**, else `NO_MODS`; only for tools ≤ FREEROI plus WAND and POINT, and never while constructing (`ImageCanvas.java:1445-1459`). While drawing, `drawPreviousRoi()` keeps the old ROI visible (`Roi.java:1385-1391`). On mouse-up `modifyRoi()` converts both to `ShapeRoi` and calls `or()`/`not()` then `trySimplify()`; the result inherits the previous ROI's attributes and, if the ROI Manager holds exactly that one selected ROI, fires an implicit `"update"` (`Roi.java:1640-1679`). POINT+POINT ⇒ `addPoint()`; area minus POINT ⇒ `subtractPoints()`. Clicking inside a ROI while `modState!=NO_MODS` deletes it and starts a fresh ROI at that point (`ImageCanvas.java:1424-1430`).
- **Vertex editing (PolygonRoi):** **alt or ctrl** on a handle deletes the nearest vertex (blocked when nPoints≤3 for non-point ROIs and for `RotatedRectRoi`); **shift** on a handle inserts a vertex, splitting the neighbouring edges at the 2/3 and 1/3 points (`PolygonRoi.java:790-880`).
- **Finishing a polygon/polyline:** on mouse-up, finish if nPoints>2 **and** (the click is inside a 10×10 screen-px box centred on the start point, **or** the off-screen coords equal the start point, **or** the same point was clicked twice within **300 ms**). A POLYGON with >25 points finished by double-click first shows a "Polygon Tool" / "Complete the selection?" confirm dialog. Otherwise a vertex is appended. An ANGLE finishes automatically at nPoints==3. Freehand finishes on any mouse-up. A POLYLINE also finishes via `exitConstructingMode()` (`PolygonRoi.java:1073-1147`, `602-608`, `FreehandRoi.java:90-96`).
- **Start box:** while constructing, a `drawRect(startX-4, startY-4, 8, 8)` outline marks the start point (not for ANGLE, not for freehand) (`PolygonRoi.java:190-193`).
- **Double-click / long press on the canvas:** a second press within **300 ms**, an alt/ctrl/cmd-click with no ROI, or a press held **>250 ms** all try `activateOverlayRoi()` — i.e. they select the topmost overlay ROI under the cursor. A press held `longClickDelay` = **1000 ms** without moving the cursor or changing the ROI opens the ROI context menu (`ImageCanvas.java:1140-1143`, `1237-1262`, `1596-1612`). The ROI popup lists: ROI Properties…, Roi Defaults…, Add to Overlay, Add to ROI Manager, Duplicate…, Fit Spline, Create Mask, Measure (`ImageCanvas.java:1791-1805`).
- Clicking with a selection tool on a RECTANGLE ROI that covers the whole image deletes it (`ImageCanvas.java:1418-1423`). Multi-point tool: shift-click constrains the new point to the first point's row or column (`ImageCanvas.java:1379-1391`). Deleting points from a plain point selection prompts "Type shift-a … to delete points" (`ImageCanvas.java:1397-1409`).
- Relevant hotkeys (`IJ_Props.txt:70-96, 215`): `a` Select All, `A` (shift-a) Select None, `E` Restore Selection, `y` Properties…, `t` Add to Manager, `b` Add Selection… (to overlay), `F` Flatten.
- ROI brush (oval tool with brush size >0): shift = ADD, alt = SUBTRACT, mode chosen on entry by whether the cursor started inside the ROI; each step ORs/subtracts a circular ROI via `ShapeRoi` (`ij/gui/RoiBrush.java`).

### `Overlay`

An `Overlay` is a plain `Vector<Roi>` (`ij/gui/Overlay.java:14`). Differences from the active ROI: overlay ROIs are drawn through `Roi.drawOverlay()` which sets the internal `overlay` flag, so **no handles and no start box are drawn**, and they are not editable in place. Per-ROI appearance comes from each ROI's own `strokeColor`, `fillColor`, `stroke`/`strokeWidth`, plus `Overlay.setStrokeColor/setStrokeWidth/setFillColor` which simply loop over members (`Overlay.java:169-185`).

Drawing (`ImageCanvas.drawOverlay`, `293-375`): the fallback colour handed to `initGraphics` is **`Roi.getColor()`** (yellow), not the legacy `ImageCanvas.showAllColor` (cyan) — `getShowAllColor()` is marked *Obsolete* and is now used only for macro recording and the "Show All Color…" chooser (`ImageCanvas.java:1487-1499`). ROIs with `getStroke()==null` are drawn with `Roi.onePixelWide`. Positional filtering: hyperstacks match on c/z/t (0 = "all"); plain stacks match `roi.getPosition()`, falling back to a slice number parsed out of the ROI *name*; a ROI Manager show-all overlay with `Prefs.showAllSliceOnly==false` draws every ROI on every slice; composite-mode images ignore position.

Labels (`drawRoiLabel`, `ImageCanvas.java:440-504`): text is `index+1`, or `roi.getName()` when `drawNames`. Font is `SansSerif PLAIN 9` normally, `IJ.font12` when the ROI is wider or taller than 40 screen px; an explicit `Overlay.setLabelFont` wins and is multiplied by magnification when `scalableLabels`. Placement is the bounding-box centre, offset `+6+pointSize`/`+h-6+pointSize` for point ROIs. With `drawBackgrounds`, a `fillRoundRect(x-1, y-h+2, w+1, h-2, 5, 5)` sits behind it; label colour defaults to white and the background is then black (`bgColor = brightness<=85 ? white : black`, with `Color.green` treated as brightness 255) (`ImageCanvas.java:385-400`). Overlay label font sizes offered by Image>Overlay>Labels…: 7,8,9,10,12,14,18,24,28,36,48,72 (`ij/plugin/OverlayLabels.java:12`).

Hit testing: overlays **are** hit-tested, but only through the gestures listed above and only if `Overlay.isSelectable()` (and `isDraggable()` for label hovering). `activateOverlayRoi()` walks the list **back to front**; a `Line` is grabbed within `grabLineWidth = 1.1 + 5/magnification` image px of its axis; the label rectangles cached in `labelRects` are also clickable; a full-image COMPOSITE ROI is skipped unless alt is held. Selecting one makes it the active ROI, calls `handleMouseDown`, selects the matching ROI Manager row and the matching results-table row (`ImageCanvas.java:1638-1700`). `Overlay.indexAt(x,y)` (API) uses `Line.getFloatPolygon(10)` — a 10-px-wide band (`Overlay.java:126-140`).

### `RoiManager`

`ij/plugin/frame/RoiManager.java` — a `PlugInFrame` titled "ROI Manager", `BorderLayout`.

- **Center:** a Swing `JList` (`DefaultListModel`) inside a `JScrollPane` with `VERTICAL_SCROLLBAR_ALWAYS` and `HORIZONTAL_SCROLLBAR_NEVER`; `setPrototypeCellValue("0000-0000-0000 ")` fixes the width. `setSelectionMode` is never called, so the Swing default `MULTIPLE_INTERVAL_SELECTION` applies (shift/ctrl range and toggle selection) (`RoiManager.java:118-128`).
- **East:** a `Panel` with `GridLayout(BUTTONS=11, 1, 5, 0)` holding, in order: **Add [t], Update, Delete, Rename…, Measure, Deselect, Properties…, Flatten [F], "More »"**, then the two checkboxes **Show All** and **Labels** (both initially unchecked) (`RoiManager.java:129-145`).
- `pack()`, then if the packed width >270 the frame is narrowed by 40 px; position from `Prefs "manager.loc"` else centred on the ImageJ screen (`RoiManager.java:147-157`).
- **"More »" popup menu**, in order: Open…, Save…, Fill, Draw, AND, OR (Combine), XOR, Split, Add Particles, Multi Measure, Multi Plot, Multi Crop, Sort, Specify…, Remove Positions…, Labels…, List, Interpolate ROIs, Scale…, Rotate…, Translate…, ROI Manager Action, Help, Options… (`RoiManager.java:169-201`). It pops at the panel's x and the More button's y. The same menu appears on any right-click/meta-click in the frame.
- **Label format** (`getLabel()`, `RoiManager.java:511-534`): zero-padded `YYYY-XXXX` where `YYYY` = bounding-box centre **y**, `XXXX` = centre **x**, each padded to `digits` (4, widened to the longest of the two, or 5 when stackSize ≥ 10000 or height ≥ 10000). On a stack the current slice is prefixed: **`SSSS-YYYY-XXXX`**. So slice association is encoded in the label as its first field, and `getSliceNumber(label)` reads it back: chars 0-3 when `label[4]=='-' && label[9]=='-'`, chars 0-4 when `label[5]=='-' && label[11]=='-'`, chars 0-5 when `label[6]=='-' && label[13]=='-'`, else −1 (`RoiManager.java:774-783`; `ImageCanvas.getSliceNumber` is the same parse but returns 0). `isStandardName()` recognises these forms so a user rename is preserved (`RoiManager.java:487-509`).
- Adding also stores the real position: `roiCopy.setPosition(imp)` when the ROI has none and the image is a stack (`RoiManager.java:415-419`). Selecting a row calls `restore()`, which sets c/z/t (or the slice) from the ROI's position, falling back to the label's slice field (`RoiManager.java:700-761`).
- **Checkbox behaviour** (`itemStateChanged`, `RoiManager.java:299-345`): the *first* time either box is ticked, the other is ticked too. **Show All** builds an `Overlay` of all ROIs and installs it via `ic.setShowAllList()` (not `imp.setOverlay()`), and **deletes the active ROI**. **Labels** toggles `Overlay.drawLabels`; unticking both removes the overlay. The show-all overlay gets `labelColor = white` and `drawBackgrounds(true)` when no label font/colour was configured (`newOverlay()`, `RoiManager.java:2771-2786`).
- **Selection / keyboard:** `list` and every button forward key events to the ImageJ frame (`addKeyListener(ij)`), so all ImageJ hotkeys work while the manager has focus; `t` adds, `F` flattens. Arrow up/down move the list selection (Swing), and each selection change restores that ROI. The mouse wheel moves the selection by ±1 row. A double-click in the window runs the "ROI Manager Action" macro command if one is installed (`RoiManager.java:2703-2830`).
- **Options…**: "Associate \"Show All\" ROIs with slices" (`Prefs.showAllSliceOnly`), "Restore ROIs centered", "Use ROI names as labels" (`RoiManager.java:1916-1957`).

### Persistence visible in the UI

Single ROI ⇒ `.roi`; multiple ⇒ a `.zip` whose entries are `<listLabel>.roi`, with `getUniqueName()` appending `-1`, `-2`… on collision; the default zip name offered is `RoiSet.zip` (`RoiManager.java:900-1020`). Format: 4-byte magic `"Iout"`, big-endian; `VERSION=229` in 1.54u; version at offset 4, one-byte ROI type at 6, bounds at 8-15, nCoordinates at 16, stroke width at 34, stroke colour at 40, fill colour at 44, subtype at 48, options at 50, arrow style/ellipse-ratio/rotated-rect-width at 52, position at 56, header2 offset at 60, coordinates from 64 (`ij/io/RoiEncoder.java:18,155-156`; `ij/io/RoiDecoder.java:14-70`).

### Reimplementation notes

1. **No marching ants, no animation timer.** Do not add one. The visual target is a static solid outline. If PyFiji animates the selection it is a fidelity bug.
2. **`java.awt.geom.Area` boolean algebra is the hard dependency.** `ShapeRoi.unaryOp` (`ShapeRoi.java:215-238`) is literally `Area.add/intersect/exclusiveOr/subtract`, and *every* shift/alt composite selection, the ROI brush, Make Inverse, and the ROI Manager AND/OR/XOR go through it. A Python equivalent needs an exact even-odd/non-zero-winding path booleaner (e.g. `shapely` or `pyclipper`) **plus** the `Area` result being re-wrapped in a `GeneralPath` and re-origined to its integer bounds — the resulting bounds *are* the new ROI x/y, so any difference in how degenerate/self-touching paths are resolved changes the ROI bounding box the user sees. `trySimplify()`'s `guessType()` thresholds then decide whether the user gets handles at all.
3. **`Shape.getPathIterator(flatness)` semantics.** `FLATNESS=0.1` for geometry, `FILL_FLATNESS=0.01` for masks. Any polygon approximation must match AWT's flattening error definition, or curved ROIs will differ by a pixel at the border.
4. **`BasicStroke` semantics.** `getScaledStroke()` reconstructs a stroke preserving `endCap`, `lineJoin`, `miterLimit`, `dashArray`, `dashPhase` and scaling only the width; wide lines use `CAP_BUTT`/`JOIN_BEVEL` (`Roi.java:2117-2119`). If dash support is offered to scripts, note that AWT dash phase is in user space *after* the transform, and ImageJ scales width but not phase.
5. **`java.awt.Area` on `ImageRoi`/`AlphaComposite`.** `ImageRoi` needs `AlphaComposite.SRC_OVER` with a float alpha, plus `ImageProcessor.rotate` with interpolation — an image-compositing path, not a vector one.
6. **ROI Manager list widgets.** It uses Swing `JList` + `DefaultListModel` (the AWT `java.awt.List` is imported but the field is a `JList`; note the stray `list.remove(0)` at `RoiManager.java:150`, a `Container.remove` no-op left over from the AWT version). Behaviours to replicate: Swing's default `MULTIPLE_INTERVAL_SELECTION` shift/ctrl semantics, `getValueIsAdjusting()` suppression during drag-select (`valueChanged` returns early), `setPrototypeCellValue` fixing the column width, and the `ListSelectionEvent`-driven side effect that *selecting a row changes the displayed stack slice*.
7. **Handle size depends on apparent on-screen area, not just zoom.** `drawHandle`'s 7500/1500 (area) and 150/50 (line length) thresholds mean the handle shrinks for small selections; this is very visible and easy to miss.
8. **Screen-size-dependent hit tolerance.** `Roi.isHandle` adds margin 5 when `IJ.getScreenSize().width>1280`, else 3 — a display-dependent behaviour that must be reproduced (or pinned) for tests.
9. **`Prefs.getGuiScale()` feeds handle size, `boxSize`, and default stroke width**, so HiDPI changes several of the numbers above together.
10. **`PointRoi.isHandle` has a 1000 ms dead time** after the last point was added, so a fresh point cannot immediately be grabbed. Purely temporal state — needs an explicit timestamp in the port.

## Dialogs

### `GenericDialog` — identity and construction

`ij/gui/GenericDialog.java:44` — `extends java.awt.Dialog`, modal (`super(parent, title, true)`, `ij/gui/GenericDialog.java:106`), parent is **always `null`** (`getParentFrame()` returns null unconditionally, `ij/gui/GenericDialog.java:100-102`). Layout is `GridBagLayout` with one shared, mutated `GridBagConstraints c` (`ij/gui/GenericDialog.java:117-119`). Font is taken from the ImageJ frame (`setFont(ij.getFont())`, `ij/gui/GenericDialog.java:108`); `setFont` multiplies size by `Prefs.getGuiScale()` once (`ij/gui/GenericDialog.java:1594-1597`). Dialog margin: `getInsets()` is overridden to add **10 px on all four sides** to the peer insets (`ij/gui/GenericDialog.java:1822-1825`). Buttons are created eagerly: OK label `"  OK  "` (2 spaces each side), Cancel label `"Cancel"` (`ij/gui/GenericDialog.java:109-110`). `macroOptions = Macro.getOptions()` is captured **in the constructor**; `macro = macroOptions!=null` (`ij/gui/GenericDialog.java:120-121`).

### The `addXxx()` / `getNextXxx()` contract

Every input widget is appended to one of **six independent queues**, each with its own integer cursor. `getNextXxx()` reads queue[cursor] then `cursor++`. There is no name lookup and no bounds check — `Vector.elementAt()` throws if you read more than you added. Cursors are zeroed by `resetCounters()` (`ij/gui/GenericDialog.java:1600-1608`), which runs before `setVisible` (`:1569`), before *each* `DialogListener` call (`:1856`), and twice around `finalizeRecording()` in `dispose()` (`:1949-1951`).

| Queue (cursor) | Fed by (in call order) | Read by |
|---|---|---|
| `numberField` (`nfIndex`) | `addNumericField` ×3 overloads, **`addSlider` ×3 overloads** | `getNextNumber()` |
| `stringField` (`sfIndex`) | `addStringField` ×2, `addDirectoryField` ×2, `addFileField` ×2 | `getNextString()` |
| `checkbox` (`cbIndex`) | `addCheckbox`, `addCheckboxGroup`, `addPreviewCheckbox` | `getNextBoolean()` |
| `choice` (`choiceIndex`) | `addChoice`, `addImageChoice`, `addEnumChoice` ×2 | `getNextChoice()`, `getNextChoiceIndex()`, `getNextEnumChoice(Class)`, `getNextImage()` |
| `radioButtonGroups` (`radioButtonIndex`) | `addRadioButtonGroup` | `getNextRadioButton()` |
| `textArea1`/`textArea2` (`textAreaIndex`) | `addTextAreas` (adds both at once) | `getNextText()` (call twice for two areas) |

Load-bearing consequences a reimplementation must preserve:
- **Sliders share the numeric queue.** `addSlider` appends its text field to `numberField` (`ij/gui/GenericDialog.java:993`), so `addNumericField` / `addSlider` interleave in one `getNextNumber()` sequence.
- **The preview checkbox occupies a checkbox slot** (`addPreviewCheckbox` → `addCheckbox(label,false,true)`, `:597`), so it shifts `getNextBoolean()` order even though it is never recorded.
- **`addCheckboxGroup` with an empty/null label** adds a spacer `Label` and consumes a label-array slot but adds **no** checkbox to the queue (`ij/gui/GenericDialog.java:659-664`).
- `addDirectoryField`/`addFileField` are `addStringField` plus a Browse button — one string slot each.
- Empty queues return sentinels rather than throwing: `getNextNumber()`→`-1.0`, `getNextString()`→`""`, `getNextBoolean()`→`false`, `getNextChoice()`→`""`, `getNextChoiceIndex()`→`-1`, `getNextRadioButton()`→`null`.
- `addMessage`, `addPanel`, `addImage`, `addButton`, `addHelp`, `setInsets`, `addToSameRow` add **no** queue entry.

Widget/geometry details per add-method:

| Method | Widget(s) | Sizing / notes |
|---|---|---|
| `addNumericField(l,v)` | `Label` + `TextField` | digits = 0 if `v` is integral else 3; columns = 8 if digits==3 else 6 (`:131-135`) |
| `addNumericField(l,v,d)` | same | columns = 6 (`:144`) |
| `addNumericField(l,v,d,cols,units)` | + trailing `Label(" "+units)` inside `Panel(FlowLayout(LEFT,0,0))` when `units` non-empty (`:212-218`) | `d<0` ⇒ scientific-as-needed with `d=-d`; `NaN` default ⇒ empty field; **on Windows `columns -= 2`, floor 1** (`:184-195`) |
| `addStringField(l,t[,cols])` | `Label` + `TextField` | default 8 columns; drop-target installed for file paths (`:308-309`); `setEchoChar` applies to the *next* field only (`:294-295`) |
| `addDirectoryField` / `addFileField` | string field + `TrimmedButton("Browse", macOS?10:0)` in `Panel(FlowLayout(LEFT,0,0))` | columns = `clamp(len(defaultPath), 25, 60)` (`:329-331`); dir variant runs `IJ.addSeparator()` |
| `addButton(l,listener)` | `Button` reusing a throw-away panel's constraints | `:392-405` |
| `addChoice(l,items,def)` | `Label` + `Choice` | `select(def)` or index 0 |
| `addImageChoice` | `Choice` of open image titles (snapshotted once) | `:415-427`; `getNextImage()` maps index → `WindowManager.getImage()` |
| `addEnumChoice` | `Choice` of `Enum.name()` | `:460-513` |
| `addCheckbox(l,v)` | `Checkbox` | `:534` |
| `addCheckboxGroup(r,c,labels,vals[,headings])` | `Panel(GridLayout(nRows,columns,6,0))`; headings row uses `Font("SansSerif",BOLD,12)` | cells filled **row-major**, labels consumed sequentially, but a cell is skipped and the row breaks when `col*rows+row >= labels.length` (`:653-657`); Linux wraps each box in a `BorderLayout` panel at "West" (`:673-678`) |
| `addRadioButtonGroup(l,items,r,c,def)` | `Panel(GridLayout(rows,columns,0,0))` of `Checkbox` sharing one `CheckboxGroup`; group label emitted via `addMessage` | `:698-729` |
| `addMessage(t[,font[,color]])` | `Label`, or `MultiLineLabel` if `t` contains `\n` | font scaled by `Prefs.getGuiScale()` (`:807-811`) |
| `addTextAreas(t1,t2,rows,cols)` | one/two `TextArea` in a `Panel`; suffix `SCROLLBARS_BOTH` / `SCROLLBARS_VERTICAL_ONLY` on `t1` selects scrollbars and is stripped | font `SansSerif PLAIN 14*guiScale` (`:840`); only the first call has effect (`:829`) |
| `addSlider(l,min,max,def)` | `Label` + `Panel{Scrollbar, TextField}` | float mode (scale 50, 2 digits) iff `(max-min)<=5.0` and any of min/max/def non-integral (`:874-880`) |
| `addSlider(...,stepSize)` | same | `scale = 1/|stepSize|`, `digits = digits(stepSize)`; special case: `digits==1 && label.equals("Angle:")` ⇒ `digits=2` (`:889-891`) |
| `addPanel(p[,anchor,insets])` | arbitrary `Panel` | default anchor WEST, insets `(5,0,0,0)`, `gridwidth=2` (`:1037,1050-1052`) |
| `addImage(imp)` | `ImagePanel` via `addPanel` | `:1057-1065` |

### Layout: exact GridBag scheme

One row per add-call: `c.gridx=0; c.gridy++` unless `addToSameRow()` was called, in which case `c.gridx=GridBagConstraints.RELATIVE` and the row-insets are left alone (`addToSameRow` is a one-shot flag, cleared after use). Labels are placed with `anchor=EAST, gridwidth=1`; the value widget follows at `gridx=RELATIVE, anchor=WEST`. So label/field pairs form a right-aligned-label, left-aligned-field two-column grid.

| add-method | insets (top,left,bottom,right) — first of its kind / subsequent | gridwidth of the widget | anchor |
|---|---|---|---|
| `addNumericField` | `5,0,3,0` / `0,0,3,0` | 1 | label EAST, field WEST |
| `addStringField` | `5,0,5,0` / `0,0,5,0` | **1 if `columns<=8`, else `REMAINDER`** (`:302`) | label EAST, field WEST, `insets.left=0` |
| `addChoice` | `5,0,5,0` / `0,0,5,0` | 1 | label EAST, choice WEST |
| `addCheckbox` | `15,20,0,0` / `0,20,0,0` | 2 | WEST; `insets.left` reset to 0 after |
| `addCheckboxGroup` | `10,0,0,0` | REMAINDER | WEST |
| `addRadioButtonGroup` | no group label: `10,10,0,0`; with label: label row `10,10,0` then panel `2,20,0,0` | REMAINDER | WEST |
| `addMessage` | `10,20,0,0`, or `0,20,0,0` when text is `""` | REMAINDER | WEST, `fill=HORIZONTAL` (reset to NONE after) |
| `addTextAreas` | `15,20,0,0` | REMAINDER | WEST |
| `addSlider` | `0,0,3,0` always | 1 | label EAST, panel WEST, `insets.left=0` |
| button panel | `15,0,0,0` | `REMAINDER` if `addToSameRow()` was ever called, else `2` (`:1553`) | EAST |

`addToSameRow` variants: numeric field and checkbox set `c.insets.left=10` for the appended item (`:163,548`); slider does `c.insets.bottom += 3` then `-= 3` (`:937,1022`).

Slider internals (`ij/gui/GenericDialog.java:1002-1023`): inner `GridBagLayout` panel; `Scrollbar(HORIZONTAL, def, 1, min, max+1)` at `(0,0)` with **`ipadx=85`**, anchor WEST; text field at `(1,0)` with insets `(5,5,0,0)`, anchor EAST. Text-field columns = `max(4, 4+digits-2)`, `+1` if `min<0`, plus `len(d2s(max,0))-4` when that exceeds 4 and `digits==0`; then Windows `-2` (`:924-929,984-985`).

`setInsets(top,left,bottom)` overrides the next add-call's insets exactly once (right is forced to 0) — `getInsets(int,int,int,int)` clears the `customInsets` flag on read (`:1152-1158`).

Button panel: `Panel` with `FlowLayout(CENTER, 5, 0)` (`:1517-1518`). Order is platform-dependent (`:1535-1546`):

| Condition | Left → right |
|---|---|
| `IJ.isWindows()` or `Prefs.dialogCancelButtonOnRight` | OK/Yes, No, Cancel, Help |
| otherwise (macOS, Linux default) | Help, No, Cancel, OK/Yes |

`Prefs.dialogCancelButtonOnRight` is force-cleared on non-Linux when preferences are saved (`ij/Prefs.java:509`). `hideCancelButton()` omits Cancel; `enableYesNoCancel()` relabels OK to `" Yes "` and adds a No button labelled `" No "` (`:1121-1145`); `setOKLabel`/`setCancelLabel`/`setHelpLabel` relabel. `addHelp(url)` creates the Help button; if `url` starts with `<html>` the help opens an `HTMLDialog` (modal, or non-modal for `NonBlockingGenericDialog`), else `BrowserLauncher` on a `MacroRunner` thread (`:1919-1930`).

Platform tweaks: macOS appends a trailing space to every field label (`makeLabel`, `:223-227`); Linux uses `TrimmedTextField` (height × 3/4, `:2064-2082`) and white text-field backgrounds.

### Behaviour

- **Modality**: `Dialog` modal with a `null` owner — application-modal. `showDialog()` blocks on `setVisible(true)` until `dispose()` (`:1570`).
- **Show sequence** (`:1508-1571`): add button panel → apply GUI scale to font → `pack()` → if there are *no* input widgets at all, `okay.requestFocusInWindow()` → `setup()` (protected no-op hook) → `GUI.centerOnImageJScreen(this)` → `resetCounters()` → `setVisible(true)`.
- **Position**: `GUI.center(win, IJ.getInstance())` — horizontally centred, but **vertically at one quarter** of the available height: `left = bounds.x + max(0,(bw-w)/2)`, `top = bounds.y + max(0,(bh-h)/4)` (`ij/gui/GUI.java:31-32`). Screen bounds are those of the monitor holding the ImageJ frame. `centerDialog(false)` or any `setLocation(x,y)` suppresses centring (`:1686-1694`).
- **Enter** (`keyPressed`, `:1783-1787`): sets `wasOKed=true` and disposes — *unless* a text area exists (`textArea1!=null`) or OK is disabled. Text fields also carry an `ActionListener`, so Enter in a field additionally fires `notifyListeners`.
- **Escape** (`:1788-1791`): `wasCanceled=true`, dispose, `IJ.resetEscape()`. **Ctrl/Cmd-W** (`:1792-1794`): same as Cancel. Window close box: `wasCanceled=true`, dispose (`:1902-1905`).
- **Arrow keys on a focused slider** step the scrollbar ±1 and rewrite the paired text field (`:1764-1782`); the mouse wheel does the same (`:962-977`). Editing the text field moves the slider (`textValueChanged`, `:1725-1741`). Shift-Ctrl-G runs `ScreenGrabber` (`:1816-1817`).
- **Focus**: `focusGained` on a `TextField` calls `selectAll()`; `focusLost` calls `select(0,0)` (`:1747-1758`). Otherwise AWT's default first-focusable component gets focus.
- **`wasCanceled()` has a side effect**: it calls `Macro.abort()` when canceled and the thread name does not end with `Script_Macro$` (`:1176-1180`), which throws `RuntimeException("Macro canceled")` on threads named `…Macro$` (`ij/Macro.java:71-78`). **`wasOKed()` returns true whenever a macro is running** (`:1183-1185`).
- **Number validation** (`getNextNumber`, `:1189-1235`), in order: text unchanged from the stored default string ⇒ return the stored `double` verbatim (avoids re-parse drift, and with `setSmartRecording(true)` skips recording); `0x…` ⇒ hex; `Double.valueOf`; else strip a leading `&` and look the token up as a macro variable; else `invalidNumber=true`, `errorMessage = "\"<text>\" is an invalid number"`, return `NaN`, and in macro mode raise `IJ.error("Macro Error", …)` naming the dialog title, the lower-cased key, and the value. `invalidNumber()` is read-and-clear (`:1295-1299`); `getErrorMessage()` returns the message.
- `notifyListeners` (`:1850-1877`) resets counters, calls each `DialogListener` in registration order, stops at the first that returns `false`, and then sets `previewCheckbox.setEnabled(ok)` and `okay.setEnabled(ok)` — that is the whole validation UI. Listener exceptions are caught, beeped, and written to the Log window rather than shown in a dialog.

### Macro integration (why the class cannot be swapped casually)

`Macro.getOptions()` returns the calling **thread's** options string, and only when the thread name starts with `Run$_` or `RMI TCP`; a trailing space is appended (`ij/Macro.java:86-94`). Options live in a static `Hashtable<Thread,String>` (`ij/Macro.java:21`).

When `macro` is true, `showDialog()` immediately `dispose()`s and never builds the button panel or shows a window (`ij/gui/GenericDialog.java:1511-1513`); every `getNextXxx()` then substitutes `Macro.getValue(macroOptions, label, currentValue)`. So the *same* plugin code runs headless under a macro. `recorderOn` in macro mode is `Recorder.record && Recorder.recordInMacros`.

Label → macro key mangling, applied at add time by `saveLabel` (`:230-243`) via `Macro.trimKey` (`ij/Macro.java:159-170`): take the substring before the first **space**, then before the first **colon**, then lower-case (`Locale.US`). Underscores are *not* separators, which is why `"Show_Quality"` yields the distinct key `show_quality` while displaying as `Show Quality` (each `addXxx` does `label.replace('_',' ')` for the visible label only). Duplicate keys get `_0`, `_1`, … appended (`:235-241`). The `labels` table is only populated when `IJ.recording() || macro` — otherwise recording silently no-ops (`:1254-1255`).

Value lookup, `Macro.getValue(options,key,default)` (`ij/Macro.java:115-157`): appends `=` to the trimmed key, finds an occurrence not preceded by a letter, then reads the value as `'…'`-quoted, `[…]`-bracket-balanced, or up to the next space. Checkboxes instead use presence-testing: `isMatch(macroOptions, key+" ")` — the bare keyword, not inside `[...]` and not immediately preceded by `=` (`:1342-1383`). Text areas use the fixed keys `text1`/`text2`, never the label (`:1478-1503`).

Recording happens **after** the dialog closes: `dispose()` sets `recorderOn = Recorder.record`, waits 25 ms, then calls `finalizeRecording()` (`:1941-1952`), which — if nothing has been recorded yet and listeners exist — invokes the *first* `DialogListener` with `e=null` so plugins that read only inside `dialogItemChanged` still get recorded (`:1575-1591`). Each `getNextXxx()` then emits `Recorder.recordOption(key, value)`. `Recorder.recordOption` lower-cases/trims the key, and wraps values containing a space in `[...]` (`ij/plugin/frame/Recorder.java:472-482`, `773-780`). A checked box records the bare keyword; an *unchecked* box records a single `" "` when nothing else has been recorded, so the resulting `run()` call still has a non-null options string (`:1261-1271`, `Recorder.java:521-533`). Numbers are recorded with trailing `.0`/`.00` stripped (`:1245-1251`); strings pass through `Recorder.fixString` (escapes `\`, `"`, `\n`, and non-ASCII as octal, `Recorder.java:195-214`) and Windows `C:\…` paths are converted to forward slashes (`:1329-1330`). Duplicate keys pop a `"Recorder"` warning dialog telling the user to add an underscore (`Recorder.java:535-545`). `setSmartRecording(true)` omits parameters left at their defaults.

Macro-side wrapper: `Dialog.create()` / `Dialog.createNonBlocking()` and the `Dialog.addXxx`/`Dialog.getNextXxx` functions are thin pass-throughs to this same class (`ij/macro/Functions.java:4010-4014`).

### `NonBlockingGenericDialog`

`ij/gui/NonBlockingGenericDialog.java:11` — subclass that calls `setModal(false)`, `IJ.protectStatusBar(false)`, and claims `instance` (`:15-20`). `showDialog()` calls `super.showDialog()` (which returns immediately because the dialog is non-modal), then throws `RuntimeException` if invoked on the AWT event queue, registers itself in the Window menu via `EventQueue.invokeLater` when not in a macro, optionally attaches a `WindowListener` to the associated `ImagePlus` window so closing the image cancels the dialog, and finally blocks on `wait()` (`:22-51`). `actionPerformed`/`keyPressed`/`windowClosing` are `synchronized` and `notify()` once the dialog is gone — that monitor pair *is* the modality substitute. `windowActivated` brings the dialog to the front whenever the associated image window is activated (`:97-102`). `notifyListeners` calls `Recorder.resetCommandOptions()` before each listener for this subclass only (`ij/gui/GenericDialog.java:1857-1858`).

Factories: `GUI.newNonBlockingDialog(title)` degrades to `GenericDialog` when headless; `GUI.newNonBlockingDialog(title, imp)` returns a non-blocking dialog only if `Prefs.nonBlockingFilterDialogs` is set **and** `imp` has a window (`ij/gui/GUI.java:273-293`). Users: Arrow Tool, Point Tool, Rounded Rectangle Tool, Brush/Overlay Brush Options, Fonts, Batch Process, Convolver, Gaussian Blur, Rank filters (Median/Mean/…), Background Subtracter, Image Math (Add/Subtract/…/Gamma/Macro…), Expression Evaluator.

### Live preview

`ExtendedPlugInFilter` (`ij/plugin/filter/ExtendedPlugInFilter.java:33`) replaces `PlugInFilter.showDialog` with `showDialog(imp, command, pfr)` and adds `setNPasses(int)` and the `KEEP_PREVIEW = 0x1000000` flag. The plugin calls `gd.addPreviewCheckbox(pfr)` and `gd.addDialogListener(this)`, and must declare `DIALOG|PREVIEW` in its flags.

Mechanism: the preview checkbox is a normal `Checkbox` labelled `" Preview"` (leading space) that is never recorded (`ij/gui/GenericDialog.java:73,568,597`); `previewRunning(true)` swaps its label to `"wait..."` (`:74,1678-1683`). `showDialog()` calls `pfr.setDialog(this)`, which appends the `PlugInFilterRunner` as the **last** `DialogListener` (`ij/plugin/filter/PlugInFilterRunner.java:588-596`) — so the plugin's own listener validates first, and returning `false` prevents preview from running at all. The one-argument `addPreviewCheckbox` silently refuses to add the box when the current image is a composite in COMPOSITE mode (`:593-595`).

Threading (`PlugInFilterRunner.dialogItemChanged`, `:609-631`): first tick starts a daemon-style worker named `"<command> Preview"` at `currentPriority-2` (floored at `MIN_PRIORITY`); every subsequent dialog change `interrupt()`s it to restart with new parameters; unticking calls `killPreview()`. `runPreview()` (`:483-555`) snapshots pixels, loops on `bgPreviewOn`, restores the ROI and pixel snapshot before each pass, calls `setNPasses` then processes, `imp.updateAndDraw()`, and then `wait()`s inside `synchronized(this)` for the next interrupt/notify. On OK, `KEEP_PREVIEW` plus a still-ticked checkbox keeps the previewed result; otherwise the snapshot is restored (`:72-78,545-553`).

### Other dialog surfaces (brief)

| Surface | Notes |
|---|---|
| `IJ.showMessage(msg)` / `(title,msg)` (`ij/IJ.java:795-818`) | `HTMLDialog` if msg starts `<html>`/`<HTML>`, else `MessageDialog`; if a macro is running and Escape was pressed, throws `Macro.MACRO_CANCELED`; then `IJ.wait(25)` |
| `IJ.error(msg)` / `(title,msg)` (`ij/IJ.java:823-854`) | title defaults to `"ImageJ"`; a non-null title **aborts the macro**; honours `redirectErrorMessages` (writes to Log instead) |
| `IJ.showMessageWithCancel(title,msg)` (`ij/IJ.java:876-881`) | a `GenericDialog` with one `addMessage`; returns `!wasCanceled()` |
| `IJ.getNumber` / `IJ.getString` (`ij/IJ.java:888-911`) | `GenericDialog` with empty title; number returns `IJ.CANCELED` (`Integer.MIN_VALUE`) on cancel, the default on an invalid entry; string field is 20 columns |
| `ij/gui/MessageDialog.java:13-49` | modal `Dialog`, `BorderLayout`; `MultiLineLabel` in `FlowLayout(CENTER,15,15)`, font `SansSerif 14` (scaled by guiScale, not on Linux); single `"  OK  "` button in a South `FlowLayout()`; Enter or Escape closes; `pack()` + `centerOnImageJScreen` |
| `ij/gui/YesNoCancelDialog.java:17-66` | modal; message `MultiLineLabel` font `Dialog PLAIN 14` in North `FlowLayout(LEFT,10,10)`; buttons in South `FlowLayout(RIGHT,15,8)`; labels `"  Yes  "`/`"  No  "`/`" Cancel "`, but `"  Save  "`/`"Don't Save"`/`"  Cancel  "` when the message starts with `"Save"`; same platform button ordering as `GenericDialog`; Yes has initial focus; keys Y/S = yes, N/D = no, Esc/C = cancel, Enter = whichever button has focus |
| `ij/gui/WaitForUserDialog.java:23-80` | non-modal, always-on-top, `GridBagLayout` insets `(6,6,0,6)` for the label and `(2,6,6,6)` for the buttons; blocks the caller on `wait()`; adds a Cancel button only when a macro is running; remembers its last location in statics |
| `ij/io/OpenDialog.java` | native AWT `FileDialog` by default; `Prefs.useJFileChooser` (Edit▸Options▸Input/Output, "Use JFileChooser to open/save", `ij/plugin/Options.java:122`) switches to Swing `JFileChooser` with the system look-and-feel, run via `EventQueue.invokeAndWait` when off the EDT (`:94-156`). `useJFileChooser` is force-cleared on macOS when prefs are saved (`ij/Prefs.java:508`). Macro mode: the **dialog title** is the macro key, falling back to `path` (`:37-45`); cancelling calls `Macro.abort()`. Windows path separators are normalised for a `FileDialog.setDirectory()` bug (`:174-175`) |
| `ij/io/SaveDialog.java` | mirrors `OpenDialog`; `JFileChooser` path adds its own `JOptionPane` "Replace?" confirmation (`:124-130`); the AWT path adds an extension via `setExtension()` and, on macOS only, shows a `GenericDialog` titled `"Replace File?"` with OK relabelled `"Replace"` (`:212-227`) |
| `ij/gui/HTMLDialog.java:17` | `JDialog` (Swing) with a `JEditorPane`; modal or not; Enter / Escape / W close; `escapePressed()` feeds macro cancellation |
| Log window, Results tables, script Editor | **Not dialogs**: `ij/text/TextWindow.java:17` extends `Frame`, `ij/plugin/frame/Editor.java:19` extends `PlugInFrame`. Non-modal, menu-bearing windows — detail deferred to the windows section |

### Reimplementation notes

- **`GridBagLayout` semantics are the specification.** Only `gridx`, `gridy`, `gridwidth`, `anchor`, `fill`, `insets`, and `ipadx` are used; `weightx`/`weighty` are never set, so all extra space collects at the container edges and the content block sits centred inside the 10 px override margin. `gridx=RELATIVE` means "next cell to the right"; `gridwidth=REMAINDER` means "to the end of the row". A Python layout engine must reproduce AWT's preferred-size-based column-width calculation, or field widths and label alignment will drift visibly.
- **Text-field width is measured in *character columns*, not pixels**, using the platform font metrics — plus the hardcoded `columns -= 2` on Windows. Matching the Java pixel widths requires matching the font (`ij.getFont()`, effectively `Dialog`/`SansSerif` at 12 × `Prefs.getGuiScale()`) and its metrics.
- **AWT modality with a `null` owner** is application-modal; `NonBlockingGenericDialog` replaces it with an explicit `Object.wait()/notify()` monitor and an event-queue-reentrancy guard. Both blocking styles must exist, because plugin code relies on `showDialog()` returning only after the user has answered.
- **Native file dialogs are per-platform** (`FileDialog` = Win32/Cocoa/GTK common dialog) and are the default; the `JFileChooser` fallback looks entirely different. Both need equivalents, plus the macOS override that forces the native path.
- **API shape is public contract.** Third-party plugins and every recorded macro depend on: exact `addXxx`/`getNextXxx` names and overloads; the six independent, unchecked cursors and their add-order coupling; sliders feeding the numeric queue; the sentinel return values; `wasCanceled()`'s macro-abort side effect and `wasOKed()`'s macro-true; `invalidNumber()` being read-and-clear; the accessors returning live widget vectors (`getNumericFields`, `getStringFields`, `getCheckboxes`, `getChoices`, `getSliders`, `getRadioButtonGroups`, `getTextArea1/2`, `getMessage`, `getPreviewCheckbox`, `getButtons`, `getLabel`) — plugins mutate these directly.
- **Macro key derivation must be byte-identical**: first-word-before-space, then before-colon, lower-cased US, underscores preserved, `_0`/`_1` de-duplication; `[...]` bracketing of values with spaces; `text1`/`text2` for text areas; `" "` recorded for an unchecked lone checkbox. Any deviation silently breaks existing macros.
- **Thread-name-based macro detection** (`Run$_…`, `…Macro$`, `Script_Macro$`, `RMI TCP`) and a thread-keyed options table need a deliberate Python equivalent (thread-local / context-var), since Python thread names are not load-bearing by default.
- Known quirk to preserve: `showDialog()` sets `addToSameRow=false` at its very start (`ij/gui/GenericDialog.java:1510`), so the documented "call `addToSameRow()` before `showDialog()` to put the buttons on the previous row" no longer works in 1.54u — the buttons always start a new row, though `gridwidth` becomes `REMAINDER` if `addToSameRow()` was called anywhere.

## Distinctive affordances

Everything below is traceable to ImageJ 1.54u source. Paths are repo-relative to the `imagej/ImageJ` tree.

### Singleton window base classes

Two shared bases give every auxiliary window its identical "feel": `ij/plugin/frame/PlugInFrame.java` (a `java.awt.Frame`) and `ij/plugin/frame/PlugInDialog.java` (a non-modal `java.awt.Dialog`). Both: enable `WINDOW_EVENT_MASK`; set the ImageJ icon image except on macOS; set `ImageJ.backgroundColor` on Linux only; register themselves with `WindowManager` on activate **and** on focus-gained (`PlugInFrame.java:45-51`, `PlugInDialog.java:47-53`); and on close `dispose()` + `WindowManager.removeWindow(this)` and, if recording, emit `run("Close")` (`PlugInFrame.java:30-43`).

"Singleton window" is not enforced by the framework — **almost** every class holds a private `static instance` and the constructor does `instance.toFront(); return;` before building any widgets. Consequence a reimplementation must copy: re-running the menu command on an open window **raises it, does not reset it**.

**One class does not, and it was missing from the table below when this paragraph said *each*.** Derived over the pinned 1.54p tree by [#329](https://github.com/aseeber/PyFiji/issues/329): of the 13 `ij.plugin.frame.*` classes that back a menu row, 12 declare a `static instance` field and `ij.plugin.frame.Fitter` does not — its statics are `cf`, `fitType`, `equation` and `USER_DEFINED` (`Fitter.java:36-39`). So a second `Analyze ▸ Tools ▸ Curve Fitting...` builds a **second** Curve Fitter window and `WindowManager.addWindow(this)` at `:43` registers it. The derivation is `tests/test_analyze_tools_rows.py`, so the word *almost* now has an oracle; findings, `docs/wayfinder/analyze-tools-rows.md` §3.

| Window | Class | Base | Non-singleton? | Location pref key |
|---|---|---|---|---|
| Recorder | `ij/plugin/frame/Recorder.java:51` | PlugInFrame | no | — (centred) |
| Curve Fitter | `ij/plugin/frame/Fitter.java:42` | PlugInFrame | **yes** (no `instance` field at all) | — (centred) |
| ROI Manager | `ij/plugin/frame/RoiManager.java:88` | PlugInFrame | no | `manager.loc` |
| Brightness/Contrast ("B&C") | `ij/plugin/frame/ContrastAdjuster.java:78-87` | PlugInDialog | no | `b&c.loc` |
| Threshold | `ij/plugin/frame/ThresholdAdjuster.java` | PlugInDialog | no | `threshold.loc` |
| Channels | `ij/plugin/frame/Channels.java:55` | PlugInDialog | no | (static `location`) |
| Color Picker ("CP") | `ij/plugin/frame/ColorPicker.java:26` | PlugInDialog | no | `cp.loc` |
| Line Width | `ij/plugin/frame/LineWidthAdjuster.java:30` | PlugInFrame | no | `line.loc` |
| Synchronize Windows | `ij/plugin/frame/SyncWindows.java:93` | PlugInFrame | no | (static `location`) |
| Commands (recent) | `ij/plugin/frame/Commands.java:34` | PlugInFrame | no | `commands.loc` |
| Paste Control | `ij/plugin/frame/PasteController.java:17` | PlugInFrame | no | — |
| Command Finder | `ij/plugin/CommandFinder.java:441` | `javax.swing.JFrame` | no | — |
| Editor | `ij/plugin/frame/Editor.java:135` | PlugInFrame | **yes** (cascades) | `editor.*` |
| Log / Results / Debug | `ij/text/TextWindow.java` | `Frame` | Log/Results/Debug unique by title | `log.loc`, `results.loc`, `debug.loc` |

Note `ContrastAdjuster`, `ThresholdAdjuster`, `LineWidthAdjuster` each run a **background worker thread** that `wait()`s and is `notify()`d by the AWT listener (`ContrastAdjuster.java:1113-1121`). Sliders therefore never block the UI — this is why B&C feels smooth on huge images. On macOS all three are `setResizable(false)`.

### Log window and Results table (`ij/text/`)

Both are `TextWindow` = a `Frame` containing a `TextPanel` (custom-painted `Canvas` + two AWT `Scrollbar`s), **not** a JTable. Default size 400x250 for both (`ij/IJ.java:549`, `ij/IJ.java:557`); Log's font is forced to SansSerif PLAIN 16 (`IJ.java:559`).

Layout / paint facts (`ij/text/TextCanvas.java`): white cell background; `iRowHeight = fontMetrics.getHeight()+2` (line 45); header row filled `Color.lightGray` with a `darkGray`/`white` 3D divider per column (101-124); selected rows drawn inverted — black fill, white text (68-78); text baseline at `y+iRowHeight-5`. Auto column width = max header/cell width over the **first 20 rows plus the last row**, floor 15 px (`TextCanvas.java:127-149`).

| Behaviour | Source |
|---|---|
| Column dividers are draggable: cursor becomes `E_RESIZE_CURSOR` within ±7 px of a boundary in the header row; dragging sets `columnsManuallyAdjusted` and disables auto-width | `TextPanel.java:428-468`, `:237-239` |
| Selection is **whole-line only**, extended with shift-click or drag; status bar shows `Line N` / `Line N-M` | `TextPanel.java:321-330`, `:737-754` |
| Right-click (or meta-down) popup: Save As…, Table Action, —, Cut, Copy, Clear, Select All | `TextPanel.java:100-111` |
| "Results" tables add: —, Clear Results, Summarize, Distribution…, Set Measurements… | `TextPanel.java:91-97` |
| Once a `ResultsTable` is attached, popup gains: —, Rename…, Duplicate…, Apply Macro…, Sort…, Plot… (and File menu gains Rename/Duplicate, Edit gains Apply Macro) | `TextPanel.java:1174-1190` |
| Menu bar: File(Save As… ^S; +Rename/Duplicate if results), Edit(Cut ^X, Copy ^C, Clear, Select All ^A, —, Find… ^F, Find Next ^G), Font(Make Text Smaller/Larger, —, Monospaced ✓, Antialiased ✓, Save Settings), Results(Clear Results, Summarize, Distribution…, Set Measurements…, Sort…, Plot…, Options…) | `TextWindow.java:156-207` |
| Font sizes cycle a fixed ladder `{9,10,11,12,13,14,16,18,20,24,36,48,60,72}`, default index 6 (=16 pt); size shown in status bar as "`N point`"; persisted only by Font>Save Settings (`tw.font.size`, `tw.font.anti`) | `TextWindow.java:30-31`, `:365-379`, `:401-405` |
| Backspace/Delete deletes selected lines; ↑/↓ scroll one row; mouse wheel scrolls rows | `TextPanel.java:517-528`, `:489-496` |
| Not editable in place — cells cannot be typed into. Mutation is delete-lines, Clear, or macro/`ResultsTable` API | `TextPanel.java:517-528` |
| Double-click a single-column line that looks like a path/URL → opens it on a background thread; 650 ms threshold. In "Overlay Elements of …" tables, double-click selects that overlay ROI and jumps the stack position | `TextPanel.java:28`, `:344-409` |
| Closing "Results" with unsaved lines shows a Yes/No/Cancel "Save N measurements?" dialog; closing Log logs `\Closed` and fires `LOG_WINDOW_CLOSED`; both persist location+size to prefs | `TextWindow.java:314-363` |
| Copy honours `Prefs.copyColumnHeaders` / `Prefs.noRowNumbers`; status shows "N lines copied to clipboard" | `TextPanel.java:768-812` |

**Log escape strings** (`ij/IJ.java:580-616`) — a distinctive API surface: `\Clear`, `\Close`, `\Closed`, `\Update:<text>` (rewrite last line), `\Update<n>:<text>` (rewrite line n, n≤25), `\Heading:<tabbed headings>`. A trailing `\n` is turned into `\n ` so blank lines survive (`IJ.java:565-571`).

**Accumulation model**: measurements append to one process-wide `ResultsTable` (`Analyzer.getResultsTable()`), and `ResultsTable.show("Results")` fast-paths the common case — if the panel already has `size()-1` lines and identical headings it appends only the new row (`ij/measure/ResultsTable.java:1086-1091`). Max 150 columns (`:26`), default precision 3 decimals (`:57`), row numbers on for "Results" (`:1073-1077`), row-label column named `Label` (`:268-269`). A non-"Results" title sizes its new window as `100+chars*10` clamped to 180–700 px wide, height 300/400/500 by row count (`:1107-1115`), and appends `(Results)` to the title when it is a row-numbered results table — `TextWindow` then strips it back off (`TextWindow.java:99-104`).

### Script/macro editor (`ij/plugin/frame/Editor.java`)

> **▸ Fiji: this whole window is REPLACED, and the menu table does not show it.**
> Every editor command still points at ij1 — `Plugins ▸ New ▸ Macro` is
> `ij.plugin.NewPlugin("macro")` in Fiji exactly as in stock ij1 — but *running*
> it opens `net.imagej.legacy.plugin.DefaultLegacyEditor` (Fiji's **Script
> Editor**), not this class. The hook is
> `net.imagej.legacy.plugin.LegacyEditor`; the substitution was verified by
> running the plugin and reading the resulting window's class, not inferred
> ([`fiji-vs-imagej1.md`](fiji-vs-imagej1.md) §5).
>
> This is the one *replaced* window that is known to matter: the registry shows
> the team's Script Editor has 9 recent files and `lastLanguage = ImageJ Macro`.
> So the detail below documents a window the team does not see, while the macro
> *language* it edits remains entirely ij1's. The Recorder below is **not**
> replaced.

Plain AWT `TextArea`, 24 rows x 80 cols default (`:124`), `MAX_SIZE=28000` (`:61`). New editors **cascade**: centred horizontally, top at `screenHeight/6` on Windows, then +10 px x / +18 px y per window, resetting after 8 (`XINC=10, YINC=18`, `:262-277`). Font ladder identical to TextWindow, default 16 pt, prefs `editor.font.size` / `editor.font.mono`.

The menu bar is **content-dependent** (`:188-330`): a Macros menu + Debug menu appear only for `.txt`/`.ijm`/no-extension; Macros-without-Debug for `.js`/`.bsh`/`.py`; otherwise File gains "Compile and Run" (^R). A Run bar (Run button, + Install for `.ijm`, + language `Choice`) appears when the name has a script extension (`:171-184`, `:135-160`).

| Menu | Items (shortcut) |
|---|---|
| File | New… (^⇧N), Open… (^O), Save (^S), Save As…, Revert, Print… |
| Edit | Undo (^Z), Cut (^X), Copy (^C), Paste (^V), Find… (^F), Find Next (^G), Go to Line… (^L), Select All (^A), Balance (^B), Detab…, Tab Key Inserts Spaces ✓, Zap Gremlins, Copy to Image Info |
| Font | Make Text Smaller, Make Text Larger, Monospaced Font ✓, Save Settings |
| Macros | Run Macro (^R), Evaluate Line (^Y), Abort Macro, Install Macros (^I), Macro Functions… (^⇧M), Function Finder… (^⇧F), Enter Interactive Mode, Assign to Repeat Cmd (^⇧A), Evaluate Macro, Evaluate JavaScript (^J), Evaluate BeanShell (^⇧B), Evaluate Python (^P), Show Log Window (^⇧L) |
| Debug | Debug Macro (^D), Step (^E), Trace (^T), Fast Trace (^⇧T), Run, Run to Insertion Point (^⇧E), Abort |

Editor undo is **multi-level** (a growing `ArrayList` of whole-text snapshots, rolled forward once the total exceeds 2 000 000 chars, `:1061-1074`) — unlike the image Undo below. Also present: `insertSpaces` with `tabInc` default 3 (`editor.spaces`, `editor.tab-inc`).

### Keyboard shortcuts

Two registries, both `Hashtable<Integer,String>`: `Menus.shortcuts` (menu commands) and `Menus.macroShortcuts` (installed macros; checked **first**, and only when neither ctrl nor meta is down — `ij/ImageJ.java:470-483`). **Shift is encoded as keyCode+200** in both tables (`ij/Menus.java:446-453`, `ImageJ.java:496-499`). In `IJ_Props.txt` a `[x]` suffix is parsed by `Menus.convertShortcutToCode`: lowercase letter → plain key, **uppercase letter → shift+key** (`+200`, `Menus.java:1609-1617`), digits → plain, `F1`–`F12`, `N0`–`N9`/`N/`,`N*`,`N-`,`N+`,`N.` (numpad), `AL`/`AU`/`AR`/`AD` (arrows).

The distinctive trait: **single letters fire menu commands with no modifier**, unless `Prefs.requireControlKey` (Edit>Options>Misc, "Require control/command key for shortcuts") is set. Exceptions that always work: function keys, numpad keys, arrow keys while a macro interpreter exists; `+` is always excluded (`ImageJ.java:487-500`).

| Key(s) | Command | Source |
|---|---|---|
| `o` / `⇧o` | Open… / Open Next | `Menus.java:112-113` |
| `w` / `⇧w` | Close / Close All | `Menus.java:130-131` |
| `s` / `⇧s` | Save / Smooth | `Menus.java:132`, `:192` |
| `⇧r` / `r` | Revert / Repeat Command | `Menus.java:134`, `:207` |
| `p` / `⇧p` | Print… / Image Properties… | `Menus.java:137`, `:174` |
| `z` | Undo | `Menus.java:140` |
| `x` / `⇧x` | Cut / Crop | `Menus.java:142`, `:181` |
| `c` / `⇧c` | Copy / Brightness-Contrast… | `Menus.java:143`, `IJ_Props.txt:121` |
| `v` / `⇧v` | Paste / System Clipboard | `Menus.java:145`, `IJ_Props.txt:29` |
| `f` / `⇧f` | Fill / Flatten | `Menus.java:150`, `IJ_Props.txt:224` |
| `d` / `⇧d` | Draw / Duplicate… | `Menus.java:151`, `:182` |
| `i` / `⇧i` | Show Info… / Invert | `Menus.java:173`, `:152` |
| `e` | Scale… | `Menus.java:184` |
| `m` / `⇧m` | Measure / Plugins>Install… | `Menus.java:210`, `IJ_Props.txt:376` |
| `h` / `⇧h` | Histogram / Orthogonal Views | `Menus.java:224`, `IJ_Props.txt:157` |
| `k` / `⇧k` | Plot Profile / Color Picker… | `Menus.java:225`, `IJ_Props.txt:144` |
| `]` | Window>Show All | `Menus.java:234` |
| `n` / `⇧n` | New Image… / Text Window | `IJ_Props.txt:25`, `:27` |
| `a` / `⇧a` / `⇧e` | Select All / Select None / Restore Selection | `IJ_Props.txt:70-72` |
| `y` / `⇧y` | Selection Properties… / Overlay Options… | `IJ_Props.txt:83`, `:227` |
| `t` / `b` | ROI Manager Add / Overlay Add Selection… | `IJ_Props.txt:95`, `:215` |
| `⇧t` / `⇧z` | Threshold… / Channels Tool… | `IJ_Props.txt:124`, `:137` |
| `4` / `5` | Original Scale / View 100% | `IJ_Props.txt:207-208` |
| `1` / `2` / `3` | Gels: Select First Lane / Next Lane / Plot Lanes | `IJ_Props.txt:350-352` |
| `u` / `⇧u` | Record… / Control Panel… | `IJ_Props.txt:392`, `:404` |
| `l` / `⇧l` | **Find Commands…** / Commands… (recent) | `IJ_Props.txt:405-406` |
| `j` / `⇧g` / `⇧b` | Interactive Interpreter / Capture Screen / Blobs | `IJ_Props.txt:391`, `:411`, `:448` |

Hard-coded, not in either table (`ImageJ.java:502-567`, `:631-642`):

| Key | Effect |
|---|---|
| `+` / `=` | Zoom In; `-` Zoom Out; `/` Reslice… |
| `<` or `,` / `>` or `.` or `;` | Previous / Next Slice (stacks only) |
| `\` (also chars 171, 223) | Start Animation; **alt+`\`** → Animation Options… |
| Tab | `WindowManager.putBehind()` |
| Enter/Return | bring main ImageJ window to front |
| Esc | abort plugin/macro, or abort an in-progress ROI modification |
| Backspace / Delete (no modifier) | delete the selected overlay ROI if it is one, else `Clear` |
| ← / → | Previous/Next Slice when stack and (no ROI or shift held) |
| ← ↑ → ↓ with an ROI | `roi.nudge()` 1 px; with **alt or ctrl** → `roi.nudgeCorner()` |
| alt+`u`/`m`, alt+`A` while a TextRoi is active | insert µ / Å |
| Space (held) | pan the canvas (`IJ.spaceBarDown()`, `ij/gui/ImageCanvas.java:627, 1130, 1352`) |

Shift/alt held while *clicking a menu item* is forwarded into the command via `IJ.setKeyDown` (`ImageJ.java:379-382`); a repeat of the same command within 200 ms of a hotkey is swallowed (`:377-378`).

### The Recorder (`ij/plugin/frame/Recorder.java`)

Plugins>Macros>Record… (`u`). A `PlugInFrame` with one row of controls — `Label "  Record:"`, `Choice` {Macro, JavaScript, BeanShell, Python, Java}, `Label "  Name:"`, 15-col `TextField`, then buttons **Create / Run / Help** — over a 15x80 `TextArea` in Monospaced PLAIN 12 (`:60-92`). The name field auto-switches with the mode: `Macro.ijm`, `Script.js`, `Script.bsh`, `Script.py`, `My_Plugin.java` (`:900-915`); the mode persists as `recorder.mode`. ctrl+R inside the text area = Run (`:93-104`). Run executes the selection, or the line containing the caret (auto-expanded, `:938-956`). Create opens an `Editor`, and in script mode prepends `imp = IJ.getImage();`, `rm = RoiManager.getRoiManager();`, `overlay = new Overlay();` and appends `imp.show()` / `imp.setOverlay(overlay)` as needed (`:806-841`); Java mode routes through `NewPlugin` and indents into a plugin skeleton (`:846-875`).

Why it matters to a reimplementation: **the Recorder is the specification of every command's macro-visible name and option string.** `Recorder.setCommand()` / `saveCommand()` wrap command execution, so every command must expose the same `name` and the same `key=value` options blob. `saveCommand` also encodes a long list of hand-tuned special cases a faithful port must reproduce, e.g. "Duplicate Image…"→`Duplicate...`, "Make Binary" on a single slice→`Convert to Mask`, Fill/Clear/Draw get `commandOptions="slice"`, an implicit `setForegroundColor`/`setBackgroundColor`/`setOption("BlackBackground", …)` is injected before the first Fill/Draw/Clear/Convert-to-Mask (`:564-583`), `Save As` variants collapse to `saveAs("<Type>", path)` (`:591-598`, `:708-725`), Threshold/Fonts/B&C/Channels-Tool record as a **commented-out** `//run(...)` (`:655-656`), and a non-ASCII options string appends an inline `<<warning: …>>` line (`:646-649`). Recording is per-thread suppressible via `suspendRecording()`/`resumeRecording()` and is off inside macros unless `recordInMacros` (`:120-141`, `:151-157`).

### Non-modal tool windows left open all day

All of these are `WindowManager`-registered, keep a `Prefs` location, forward keystrokes to `IJ.getInstance()` so global shortcuts still work while they have focus, and **re-target themselves to whatever image is active** — that live coupling is the feel.

- **B&C / W&L / Color Balance** (`ContrastAdjuster.java`, one class, three titles: `B&C`, `W&L`, `Color`). Top-to-bottom in a `GridBagLayout`: a 129x65 histogram plot Canvas (`ContrastPlot WIDTH=128 HEIGHT=64`, `:1266`, `:1288`) with min/max labels in Monospaced 11 either side; "Log scale" checkbox; then Minimum, Maximum, Brightness, Contrast sliders each with a centred label (W&L instead shows `Level:`/`Window:` value labels); a 2x2 `GridLayout` of **Auto / Reset / Set / Apply**. Color Balance adds a channel `Choice` (Red…Yellow/All, or Channel 1..N for composites, or "LUT level" for grayscale) and drops the Contrast slider. Slider range 256. **Repeated Auto clicks progressively saturate**: `autoThreshold` starts at 5000 and halves on each press (`:845-849`) — daily users rely on this. Shift-held Auto/slider updates all channels of a composite (`:1177-1180`).
- **Threshold** (`ThresholdAdjuster.java`). 2-col GridBag: plot, a percentiles `Label`, min slider + 4-col editable `TextField`, max slider + `TextField`, a row with method `Choice` (all `AutoThresholder` methods, default first) and mode `Choice` {Red, B&W, Over/Under}, a 3x2 checkbox grid {Dark background, Stack histogram, Don't reset range, Raw values, 16-bit histogram}, then right-aligned **Auto / Apply / Reset / Set**. The two threshold fields accept typing and respond to the mouse wheel (`:150-181`). Registers as an `ImageListener` (`:281`) so it follows image changes. Prefs: `threshold.loc/.mode/.dark/.no-reset/.raw/.16-bit`.
- **Channels** (`Channels.java`). A mode `Choice` — Composite, Color, Grayscale, `---------`, Composite Max, Composite Min, Composite Invert — then one `Checkbox "Channel N"` per channel (capped at `CompositeImage.MAX_CHANNELS`), then right-aligned **Help** and **More »** buttons. "More »" opens a `PopupMenu`: Make Composite, Create RGB Image, Split Channels, Merge Channels…, Show LUT, Invert LUTs, —, Red, Green, Blue, Cyan, Magenta, Yellow, Grays (`:14-15`, `:113-117`). Help is a long inline HTML dialog (`:18-42`).
- **Color Picker** (`ColorPicker.java`, title `CP`). A 5x20 grid of 22x16 swatches (110x322 px at scale 1) drawn by an internal `ColorProcessor`, plus a **read-only** 7-col `TextField` showing the foreground colour as hex. Not resizable. `ColorPicker.update()` repaints when the Toolbar colours change; closing fires `COLOR_PICKER_CLOSED`.
- **Line Width** (`LineWidthAdjuster.java`). One horizontal slider (range 1–300), a 4-col `TextField`, and a "Spline fit" `Checkbox`, in one row. Not resizable.
- **Synchronize Windows** (`SyncWindows.java`, title "Synchronize Windows"). A multi-select `java.awt.List` of open image windows, six checkboxes — Sync cursor ✓, Sync z-slices ✓, Sync channels ✓, Sync t-frames ✓, Image coordinates ✓, Image scaling ✗ — and **Synchronize All / Unsynchronize All** buttons (`:704-750`). Draws a red, width-2, non-scalable cross-hair `Roi` into each synced image's overlay, tagged `isCursor()` so it can be swept out again (`:905-923`). Not resizable; listens on both `ImagePlus` and `Executer` command events.
- **Paste Control** (`PasteController.java`). `Label " Transfer Mode:"` + one `Choice`: Copy, Blend, Difference, Transparent-white, Transparent-zero, AND, OR, XOR, Add, Subtract, Multiply, Divide, Min, Max.
- **Commands** (`Commands.java`, `⇧l`). A 20-row `List` of recently used commands persisted as `commands.cmds`, seeded with a fixed default list and a `---------------` divider.

### Small habitual affordances

| Affordance | Behaviour | Source |
|---|---|---|
| Drag & drop to open | Drop targets are the **main window, the toolbar, and the status bar** (three separate targets). Accepts file lists, plain text, and HTML `href=`/`src=` URLs. Status line shows `<<Drag and Drop>>` on enter. Dropping within `buttonSize*4/3` of the right edge of the main window switches the message to `<<Open as virtual stack or text image>>` and opens as a virtual stack. Opening runs on a lowered-priority thread. | `ij/plugin/DragAndDrop.java:28-34`, `:122-139` |
| Command Finder (`l`) | Swing `JFrame` "Command Finder": ` Search:` + 20-col field over a `JTable` (640 px, 18 rows) with columns **Command / Menu Path / Class / File** (preferred widths 170/150/170/30), then "Close window after running command" and "Apply LUTs" checkboxes and **Run / Source / Close / Commands / Help**. Live substring filter as you type; Enter in the field runs the command if exactly one matches; ↑/↓ moves focus into the table and wraps; type-a-letter in the table jumps to the next row starting with it; Esc or ctrl/cmd+W closes; backspace returns focus to the field. With "Apply LUTs" on, arrowing over a LUT row previews it live. Positioned offset from the main window. `command-finder.close` persists. | `ij/plugin/CommandFinder.java:44-45`, `:270-330`, `:536-557`, `:660-712` |
| Status-line click | Clicking the status line **or the progress bar** calls `Undo.reset()`, runs `System.gc()` unless `Prefs.noClickToGC`, and prints `ImageJ <version><build>; Java <ver> [64-bit]; <inUse> of <max>MB (<pct>%)`. Memory string switches from `K` to `MB` at 10 000 K. | `ij/ImageJ.java:181-186`, `:403-410`, `ij/IJ.java:929-939` |
| Startup status line | `ImageJ <version><build>; Java …; <n> commands; <m> macros` shown after AutoRun macros. | `ij/ImageJ.java:242-247` |
| Double-click a tool | Same 650 ms `DOUBLE_CLICK_THRESHOLD` as the text panel. Double-click opens that tool's options (`Roi Defaults...`, `Rounded Rect Tool...`, brush dialog, …); macro tools get `<name> Options`; plugin tools get `showOptionsDialog()`. A tool with a non-empty menu shows the menu on single click instead. | `ij/gui/Toolbar.java:47`, `:1219-1240` |
| Undo — one level only | `ij/Undo.java` is entirely **static**: a single `whatToUndo` int, one `imageID`, one `ipCopy`/`impCopy`. A second operation overwrites the buffer. Modes: NOTHING, FILTER (via `ImageProcessor.snapshot`), TYPE_CONVERSION, PASTE, COMPOUND_FILTER(_DONE), TRANSFORM (whole-image copy, **only if <209 715 200 bytes** and single-slice or composite), OVERLAY_ADDITION, ROI, MACRO, OVERLAY. Two are *repeatable*: `OVERLAY_ADDITION` pops one overlay ROI per undo and beeps when empty (`:183-195`), and `ROI` sets up its own redo so Undo toggles between two selections (`:172-176`). FILTER undo swaps pixel arrays, so a second Undo redoes (`:134-147`). Undo on a *different* image still swaps that image's own snapshot if one exists (`:124-132`). Off under macros unless `Prefs.supportMacroUndo`; also `Prefs.disableUndo`, `Prefs.keepUndoBuffers`. | `ij/Undo.java` |
| Internal clipboard | `ImagePlus` holds a **static private `ImagePlus clipboard`** — one system-wide slot, independent of the OS clipboard. Copy crops the ROI (whole image if none) and clones the ROI onto the clipboard image; status shows `Copy: <n>k` / `Cut: <n>k`. Cut fills with the *background* colour and registers a FILTER undo. Paste with no matching selection creates a centred ROI on the visible part of the canvas and enters "pasting" mode (`roi.startPaste`), blended per Paste Control mode. Edit>Copy/Paste with **alt held** silently become Copy to System / paste-from-system. | `ij/ImagePlus.java:89`, `:2894-2992`, `ij/plugin/Clipboard.java:21-25` |
| About window | Help>About ImageJ is **not a dialog** — it is a real image window: `about.jpg` from `ij.jar` scaled 600 %, with 7 overlay text ROIs in `Color(255,255,80)` (45 pt title, 20 pt body) giving version, "Wayne Rasband and contributors", NIH, imagej.org, Java version, live memory, "ImageJ is in the public domain". Falls back to a 55x45 blank if the resource is missing. | `ij/plugin/AboutBox.java:13-50` |

### `ij/Prefs.java` — what a reimplementation must decide to honour

Loaded from `IJ_Props.txt` (menu/plugin definitions, shipped) and `IJ_Prefs.txt` (user state). `IJ_Prefs.txt` is searched in cwd, then the ImageJ directory, then `~/.imagej/` (or `~/Library/Preferences` on macOS) (`Prefs.java:411-440`). Most booleans are bit-packed into two ints, `prefs.options` and `prefs.options2` (`:43-63`), so the file is not human-friendly.

Visibly UI-changing prefs and where the user sets them:

| Pref | Effect | Dialog |
|---|---|---|
| `interpolateScaledImages`, `open100Percent`, `blackCanvas`, `noBorder`, `useInvertingLut`, `autoContrast`, `alwaysOnTop`, `dialogCancelButtonOnRight` | canvas rendering, window chrome, dialog button order | Edit>Options>Appearance (`ij/plugin/AppearanceOptions.java:30-51`) |
| `MENU_SIZE` (`menu.size`), `GUI_SCALE` (`gui.scale`, 0.5–3.0) | menu font size; global widget scaling via `GUI.scale()` | Appearance |
| `requireControlKey` | **turns off all single-letter shortcuts** | Edit>Options>Misc (`ij/plugin/Options.java:39`) |
| `usePointerCursor`, `enhancedLineTool`, `reverseNextPreviousOrder`, `nonBlockingFilterDialogs`, `moveToMisc`, `setIJMenuBar`, `doNotSaveWindowLocations` | cursor, tool behaviour, `<`/`>` direction, dialog modality, menu placement, whether window positions persist at all | Edit>Options>Misc |
| `copyColumnHeaders`, `noRowNumbers`, `dontSaveHeaders`, `dontSaveRowNumbers`, `defaultResultsExtension()` (.csv/.tsv/.txt) | Results table copy/save shape | Edit>Options>Input/Output (`ij/plugin/Options.java:116-137`) |
| `blackBackground`, `useJFileChooser`, `showAllSliceOnly`, `noPointLabels`, `multiPointMode`, `subPixelResolution`, `disableUndo`, `keepUndoBuffers`, `noClickToGC`, `mouseWheelStackScrolling` | scattered behavioural switches, each visible | various |
| ~~`antialiasedTools`~~, ~~`paintDoubleBuffered`~~ | **neither is live** — see the preference table above and the canvas route decision; do not implement them as settings | — |
| per-window `*.loc` / `*.width` / `*.height` keys | `results.loc`, `log.loc`, `debug.loc`, `b&c.loc`, `threshold.loc`, `cp.loc`, `line.loc`, `commands.loc`, `tw.font.size`, `editor.font.size`, `recorder.mode`, `command-finder.close` | implicit, saved on window close |

### Reimplementation notes

1. Do **not** back Log/Results with a native table widget. The visual signature (light-gray 3D header, white cells, inverted selected rows, `fontHeight+2` row pitch, draggable dividers that latch off auto-width, whole-line selection) comes from `TextCanvas`'s hand-painted double-buffered image. Reproduce the painter.
2. `ResultsTable` must be a single process-wide accumulator with the `size()-1` append fast path, or long particle-analysis runs will be visibly slower and scroll differently.
3. Build the shortcut dispatcher as two lookup tables keyed by `keyCode` and `keyCode+200`, resolved *before* the hard-coded `switch`, with macro shortcuts winning. Getting the precedence wrong silently breaks user macro tools.
4. The Recorder must be implemented alongside the command dispatcher, not after it: every command's recorded name + options string is a public contract, including all the special cases in `saveCommand`. Retrofitting it later means auditing every command twice.
5. Undo must be *deliberately* single-level and static, including the 200 MB TRANSFORM cap, the two repeatable cases (overlay-addition pop, ROI toggle) and the FILTER pixel-array swap that makes Undo self-inverting. A "better" multi-level undo would be a visible deviation.
6. Give every auxiliary window the `static instance` + `toFront()` guard, and persist location/size on close under the exact `Prefs` keys — users' windows must reappear where they left them.
7. The internal clipboard is separate from the OS clipboard and holds exactly one image; the alt-modifier aliasing of Copy/Paste to the system clipboard is easy to miss.

### Ranked by "noticed if absent"

1. **Single-letter shortcuts (no modifier)** — the single most ImageJ-ish thing about ImageJ; a daily user types `c`, `t`, `m`, `a`, `l` hundreds of times a day and would be stopped dead.
2. **The Results table and how measurements accumulate into it** — `m` then `m` then `m` and rows piling up in one window is the core measurement loop; wrong widget, wrong font, or a fresh table per measurement all read as broken.
3. **The Log window plus `IJ.log` escape strings** — every script's only output channel; `\Clear` and `\Update:` are used by every progress-reporting macro in existence.
4. **Brightness/Contrast, and specifically its four buttons + live sliders + the halving Auto** — opened on essentially every image; the progressive-saturation Auto is muscle memory people would notice within minutes.
5. **The Recorder** — not used by everyone, but it is the only way most users write macros, and it silently defines the macro language surface, so its absence blocks the whole scripting ecosystem rather than just annoying.
6. **Undo's single level and its quirks** — users have internalised "you get one undo"; both a missing Undo and an unexpectedly *better* Undo change how people work (they currently duplicate images defensively).
7. **Threshold window** — the second-most-opened tool window; its editable min/max fields, method dropdown and Red/B&W/Over-Under modes are the standard segmentation entry point.
8. **Drag-and-drop onto the main window / toolbar / status bar** — the default way most users open files; its absence is noticed on the very first action of a session.
9. **Command Finder on `l`** — how experienced users reach anything not in muscle memory; its live filter and Enter-to-run are unusually fast and would be missed immediately by that cohort.
10. **Right-click context menu on Log/Results** — the only path to Save As / Copy / Clear for many users, since they never open the table's menu bar.
11. **Status-line click showing memory and running GC** — a small ritual, but ImageJ users check it constantly when working near their heap limit; nothing else in the UI reports memory.
12. **Channels window** — essential for multichannel work and therefore critical for that audience, but invisible to anyone doing single-channel imaging.
13. **Double-click a tool to open its options** — discovered once and then used forever; there is no other route to some of those dialogs.
14. **The script editor** — heavily used by a minority; its cascade offsets and content-dependent Macros/Debug menus are the parts that feel wrong if flattened.
15. **Synchronize Windows / Paste Control / Color Picker / Line Width / Commands** — each indispensable to a small group and invisible to everyone else; safe to defer, not to omit.
16. **Prefs persistence of window positions and fonts** — noticed only on the second launch, but then noticed every launch thereafter.
17. **The About window being a real image window with an overlay** — pure charm; nobody depends on it, but it is a recognisable signature.

## Plot and histogram windows

### Architectural fact first: a Plot IS an image

A `Plot` renders into an `ImageProcessor` — `ByteProcessor` (8-bit, white 0xff) unless any object carries a non-grayscale colour, in which case `ColorProcessor` filled 0xffffff (`ij/gui/Plot.java:1979-2018`, colour test at `:1898`). `getImagePlus()` wraps that processor in an `ImagePlus` (`:1559`), stores the Plot back on it under property key `"thePlot"` (`:149`, `:292`), and calibrates it so pixel↔data conversion happens through `Calibration.xOrigin/pixelWidth/yOrigin/pixelHeight` with `setInvertY` (`:1611-1626`). `PlotWindow` is therefore a real `ImageWindow` over a real image; `ImageWindow` itself special-cases plots by instantiating `PlotCanvas` instead of `ImageCanvas` (`ij/gui/ImageWindow.java:88`) and by never zooming-to-fit (`:223`). Consequences a reimplementation cannot dodge: plots are saved as TIFF with the serialized plot attached (`Plot.toStream`, `:322`; reload at `ij/io/FileOpener.java:165`), the range-arrow "buttons" are ROI **overlays** on that image (`PlotWindow.java:573-616`), and `autoLegendPosition` picks a corner by *reading pixels back* out of the raster and counting non-background ones (`Plot.java:3702-3714`).

### Commands that produce these windows

| Command | Producer | Notes |
|---|---|---|
| Analyze ▸ Plot Profile (K) | `ij/plugin/Profiler.java:20-28` → `ij/gui/ProfilePlot.java:118-138` | implements `PlotMaker` ⇒ gets a **Live** button |
| Analyze ▸ Histogram (H) | `ij/plugin/Histogram.java:70-80` → `HistogramPlot` | dialog only for 32-bit, alt-key, or macro (`:34`) |
| Analyze ▸ Distribution… | `ij/plugin/Distribution.java:117` | `HistogramWindow(title, imp, stats)` |
| Image ▸ Stacks ▸ Plot Z-axis Profile | `ij/plugin/ZAxisProfiler.java:105`, `:50` | `PlotMaker`; blue curve segments at `:137` |
| Analyze ▸ Tools ▸ Curve Fitting… | `ij/plugin/frame/Fitter.java:141`; plot built in `ij/measure/CurveFitter.java:1438-1459` | red fit line + blue `CIRCLE` data, legend text via `addLabel(0.02,0.1,…)` |
| Analyze ▸ Calibrate… | `ij/plugin/filter/Calibrator.java:302` | "Calibration Function" |
| Analyze ▸ Tools ▸ Fractal Box Count… / Analyze Line Graph | `FractalBoxCounter.java:216`, `LineGraphAnalyzer.java:164` | |
| ROI Manager ▸ More ▸ Multi Plot | `ij/plugin/frame/RoiManager.java:1320` | |
| macro `Plot.create`, `plotHistogram()` | `ij/macro/Functions.java:2436`, `ij/ImagePlus.java:3471` | |

### PlotWindow (`ij/gui/PlotWindow.java`, 929 lines)

Defaults: plot frame 600×340, font size 14, persisted as prefs `pp.width`/`pp.height`/`pp.fontsize` (`:25-27`, `:50-56`, `:103-112`). Bottom `Panel`, `FlowLayout(RIGHT, hgap=1 on macOS else 5, 0)`, built in `draw()` (`:222-243`); `ImageLayout.ignoreNonImageWidths(true)` stops the panel widening the window (`:252-254`).

| Control | Behaviour |
|---|---|
| `" List "` | `showList(useLabels=true)` → `ResultsTable.show("Plot Values")` (`:659-666`) |
| `"Data »"` (`»`) | popup: Save Data…, Copy 1st Data Set, Copy All Data, List (Simple Headings), ─, Add from Table…, Add from Plot…, Add Fit… (`:344-352`) |
| `"More »"` | popup: Set Range…, Previous Range, Reset Range, Set Range to Fit All, Zoom to Selection, ─, Axis Options…, Legend…, Contents Style…, Use Template…, Reset Format, ☑Freeze Plot, High-Resolution Plot…, ─, Plot Defaults… (`:356-370`) |
| `"Live"` | only if `plot.getPlotMaker()!=null` (`:232-236`). On: background thread prio−3, listens to `ImagePlus`+`Roi`; label turns **bold red**, off returns plain black (`:808-843`) |
| Save Data… | `SaveDialog("Save as Text","Values",…)`, writes ResultsTable (`:691-711`) |
| Copy 1st / All | tab-separated to clipboard; per-column digits from `plot.getPrecision` (`:713-750`) |
| status readout | `Label`, **Monospaced PLAIN 12**, background `(220,220,220)`, stretched to window width (`:240-242`, `:314-322`) |

Readout text is `"X=<x>, Y=<y>"`, or `"X=<x>, Y(X)=<y>"` when there is a single curve — then it snaps to the nearest data point within 50 px in x (`Plot.java:3725-3762`); digits from `getDigits(v, 0.001*range, 6, 0)`, `-2` on log axes. Hovering outside the frame (left of `leftMargin` or below the frame) instead shows the range-arrow overlay: 16 ROIs — 8 triangles (arrowH 6 if `topMargin<14` else 8), `TextRoi` "R" and "F" in SansSerif BOLD 13, 4 single-limit boxes, 2 axis-click strips — grey `Color.GRAY`/`0x20404040` normally, red `Color.RED`/`0x18ff0000` when hot, with tooltips "Increase Range"/"Decrease Range"/"Reset Range"/"Full Range (Fit All)"/"Set limit…"/"Axis Range & Options…" (`PlotWindow.java:96-99`, `:483-513`, `:573-616`). `PlotCanvas` remaps zoom to range-setting and drag to data panning unless the plot is frozen (`ij/gui/PlotCanvas.java:10-14`); wheel = scroll, ctrl/shift+wheel = zoom by 2^±0.2 (`PlotWindow.java:544-560`).

### Plot drawing model (`ij/gui/Plot.java`)

| Quantity | Value | Cite |
|---|---|---|
| Nominal margins L/R/T/B | 65 / 18 / 15 / 40 | `:135-147` |
| Actual margins | nominal × `marginScale = clamp(0.1+0.9·fontSize/12, 0.7, 2)`; bottom +2; +`addhspace=`/`addvspace=`; +1.5·(axisLabelSize−numberSize) added to bottom **and left** | `:2020-2043` |
| Min frame | 160×90 | `:145-147` |
| Frame rect | `(leftMargin, topMargin, frameWidth+1, frameHeight+1)`, drawn as 4 `lineTo` calls (not `drawRect`) in black, line width = last curve's width clamped to 1…3 | `:2010`, `:1956-1972` |
| Grid colour | `0xc0c0c0` | `:196` |
| Default font | **Arial PLAIN 14** (`PlotWindow.getDefaultFontSize()`, min 9) | `:188-189`, `PlotWindow.java:920-921` |
| Tick lengths | major 7, minor 3, both drawn inward at *both* opposite edges | `:195`, `:2565-2568` |
| Max intervals | 12; min grid spacing x 45 px, y 30 px | `:194`, `:153-154` |
| Default flags | `X/Y_NUMBERS | X/Y_GRID | X/Y_LOG_TICKS`, plus `X/Y_TICKS | X/Y_MINOR_TICKS` unless `PlotWindow.noTicks` | `:108-110`, `:705-712` |

Auto range: min/max of the **first** XY/ARROWS object only (`getInitialMinAndMax`, `:2151-2160`), then `enlargeRange` pads each end by 1.5 % of the range, but "usually enlarge" ends refuse to cross zero (`:2326-2350`). Tick step: `niceNumber(range × max(1/12, minGridspacing/frameSize + 0.06))` where `niceNumber` snaps to 2·10ⁿ / 5·10ⁿ / 10·10ⁿ only (`:2083-2086`, `:2813-2818`); log axes force step ≥ 1 and silently fall back to linear if max/min ratio < 3 (`:155`, `:2059-2066`). Numbers: `getDigits` chooses decimals, negative return = scientific notation rendered by `drawExpString` as mantissa + superscript exponent in a 9/12-size font, joined by middot `·` (`:2982-3015`, `:2822-2855`, `:163`). If the extreme labels are too wide the axis-number font drops to 10/12 size (`:2537-2543`, `:2653-2659`). x-numbers baseline = `topMargin+frameHeight+fm.getHeight()*5/4+sc(2)`; y-numbers right edge = `leftMargin−sc(2)−width("0")/2` (`:2515`, `:2620`). Axis labels are rasterized into a `ByteProcessor` (supporting `^^super^^`/`!!sub!!`) and the y label is `rotateLeft()`-ed and placed relative to the widest number actually drawn (`:2775-2795`). With no tick/grid flags at all the axis degenerates to just min & max printed at the frame corners, with `" (LOG)"` appended to the label (`:2745-2772`).

Markers/shapes 0–12: CIRCLE, X, LINE, BOX, TRIANGLE, CROSS(+), DOT, CONNECTED_CIRCLES, DIAMOND, CUSTOM (macro code), FILLED, BAR, SEPARATED_BAR — names and menu sort order at `:69-78`. Marker size 5 px for lineWidth ≤ 1, 7 for ≤ 3, else lineWidth+4 (`:4354-4361`); DIAMOND scaled ×1.21; CIRCLE at size < 5.01 is a hand-drawn 5×5 square minus corners rather than an oval; TRIANGLE deliberately made odd-height for symmetry (`:3301-3392`). Curves clip to `frame` via `setClipRect`; draw order per object is bars → fill-below-line → error bars → filled markers → line → markers (`:3025-3077`). Legend: white or transparent box, padding 4, sample line length 20, one `fm.getHeight()` row per labelled dataset, optional bottom-up order; in transparent mode it erases only grid-coloured pixels (`:156-157`, `:3581-3676`); `AUTO_POSITION` scans the four corners for fewest covered pixels (`:3702-3714`). High-resolution export shallow-clones the plot with `scale` factor (default 4.0) so every `sc()`-wrapped length and font scales (`:1757-1775`, `ij/gui/PlotDialog.java:47`).

### HistogramWindow (`ij/gui/HistogramWindow.java`, 651 lines)

Geometry is fixed, all multiplied by `SCALE = Prefs.getGuiScale()` (`ij/gui/HistogramPlot.java:11-18`): HIST_WIDTH 256, HIST_HEIGHT 128, XMARGIN 20, YMARGIN 10, BAR_HEIGHT 12, window **WIN_WIDTH = 256+44 = 300**, **WIN_HEIGHT = 128+118 = 246**, always an RGB image filled white (`HistogramWindow.java:74`). Frame = `Rectangle(20,10,256,128)` (`HistogramPlot.java:363-365`). Below the bars sits the LUT colour bar, drawn aligned to the source image's display range with a 1-px black outline (`HistogramWindow.java:288-330`).

Bars: y = `HIST_HEIGHT·count/maxCount`, bar width 1 px (2 if SCALE>1, 3 if >2); >256 bins are decimated by index scaling (`HistogramPlot.java:215-250`). `maxCount` is the modal count, but if the mode exceeds 2× the second-highest bin it is clipped to 1.5× that second value — so the tallest bar is deliberately allowed to overflow (`HistogramWindow.java:258-267`). **Log** toggle (also triggered by holding shift when not live) draws grey `log(count+0.5)/log(maxCount+0.5)` bars *behind* the linear black ones, minimum 1 px (`:275-277`, `HistogramPlot.java:263-299`); `replot()` repaints only the frame region (`:474-487`).

Statistics block: SansSerif PLAIN 12·SCALE, antialiased; two columns at `col1=XMARGIN+5`, `col2=XMARGIN+HIST_WIDTH/2`; `row1 = y+25·SCALE` (−8·SCALE if the Bins row is shown), rows spaced 15·SCALE (`:53`, `:342-375`). Exact strings, in order (`:386-408`):

`N: <n>` / `Min: <v>` — `Mean: ` / `Max: ` — `StdDev: ` / `Mode: <dmode> (<maxCount>)` (with `*` appended if the modal count is not unique, whole suffix dropped if >12 chars) — optional `Bins: ` / `Bin Width: ` — `Value: ` / `Count: ` (live mouse readout, `---` when off-frame). Number format: 0 decimals if integral, else `IJ.d2s(d, 3, 8)` (`:411-416`). The histogram min/max are printed under the colour bar at its two ends (`:352-354`); RGB mode adds a centred channel caption "Intensity (weighted)" / "R+G+B" / "Red"… (`:355-368`).

Bins: `HistogramWindow.nBins` default **256** (`:54`); 8-bit/RGB/8-bit-colour are fixed-range and effectively locked at 256 — asking for another count silently converts the image to 16-bit (`ij/ImagePlus.java:1139-1140`) — while 16-bit uses `getHistogramSize()` and 32-bit is free (`ij/process/ShortStatistics.java:84`, `FloatStatistics.java:52`). The Bins/Bin Width rows appear only when `binSize != 1.0` or the range is not fixed (`HistogramWindow.java:364`). The Analyze ▸ Histogram dialog (32-bit / alt / macro only) offers Bins, "Use pixel value range", X_min, X_max, Y_max ("Auto"), Stack histogram (`ij/plugin/Histogram.java:105-121`); 16-bit honours `getDefault16bitRange()`, and 8-bit/RGB stack histograms force 0–256 (`:51-58`).

Buttons are `TrimmedButton`s (trim 6 on macOS): **List** (ResultsTable titled after the window; records `Table.showHistogramTable`), **Copy** (tab-separated value/count pairs), **Log**, **Live** (omitted for stack histograms; "on" is detected purely by the label being red), **RGB** (RGB non-stack only, cycles Intensity1→Intensity2→R+G+B→Red→Green→Blue) (`:196-227`, `:489-505`, `:546-548`).

### PlotContentsDialog (`ij/gui/PlotContentsDialog.java`, 670 lines)

One `GenericDialog` serving five modes — headings "Plot Contents Style", "Add From Plot", "Plot From Table", "Add Plot Data", "Add Fit" (`:22-24`). Mode-specific selectors (Item / Select Plot + Item to Add / Select Table + X, Y, X Error, Y Error column choices / Fit Data Set + Fit Function from `CurveFitter.fitList`) are followed by a common style block: Color, Secondary (fill) color, Line width, Symbol (from `Plot.SORTED_SHAPES`), Label, ☑Visible (`:141-190`). It previews live via `DialogListener` and restores the saved range on cancel; new datasets get a colour cycled from `{blue, red, black, #00c0ff, #00e000, gray, #c08060, magenta}` (`:63`).

### Reimplementation notes

- **Everything is integer raster drawing, not vector.** All output goes through `ImageProcessor.drawLine/drawOval/drawDot/drawString/insert/setClipRect` on an 8-bit or RGB buffer with 1-px non-antialiased strokes (text antialiasing is a separate flag, `Plot.java:2007`). PyFiji needs an `ImageProcessor` equivalent with byte-identical primitives *first*; the plot code is then a thin client of it. Java2D enters only through `Font`/`FontMetrics` and `ImageProcessor`'s internal text rendering.
- **Font metrics are load-bearing for layout, not just looks.** `marginScale` derives margins from font size; the axis-number font shrinks to 10/12 when `getStringWidth` of the extreme labels exceeds available space; `xNumberRight` subtracts `getStringWidth("0")/2`; `yNumberOffset` comes from `getStringBounds("0169")`; the y-axis label is positioned from `maxNumWidth` accumulated *during* the drawing loop (`:2620-2622`, `:2789-2793`). Any deviation in Arial advance widths or ascent shifts the frame itself, so glyph metrics must be pinned (bundled Arial metrics table or a rendered-bitmap font), not delegated to whatever the host has.
- **matplotlib is not a viable substitute for the on-screen plot.** Its Agg renderer antialiases, its own locators (`MaxNLocator`) do not reproduce ImageJ's 2/5/10-only `niceNumber`, its tick/label placement is DPI- and text-layout-driven, and it has no notion of the 5×5 corner-clipped "circle" glyph or of grid-colour-selective legend erasure. Worse, three ImageJ behaviours require the raster to exist and be readable: `autoLegendPosition` pixel counting, the ROI-overlay range arrows, and `Calibration`-based coordinate readout/measurement over the plot image. A viable split: implement `Plot`/`HistogramPlot` directly against the PyFiji `ImageProcessor` (numpy + a small line/text rasterizer) for anything the user sees, and allow matplotlib only for an explicitly-different export path if ever wanted. `HistogramWindow` in particular is a trivially exact target — its layout is hard-coded pixel offsets, no autoscaling at all.

### How much of this is load-bearing?

The ~6,250-line count badly overstates the visual surface. Most of `Plot.java` is setters, serialization, template copying, and style plumbing; the pixels are decided by roughly 800–1,000 lines (`makeMarginValues`, `makeRangeGetSteps`, `drawAxesTicksGridNumbers`, `drawPlotObject`, `drawShape`, `drawLegend`). Ranked:

1. **`ImageProcessor`-backed plot + `PlotWindow` shell** (the 4 constants 600/340/14 + margins + button row + status readout). Non-negotiable: everything else — save, overlays, canvas zoom, `Plot.getValues` macros, the arrows — assumes the plot is an image in an `ImageWindow`. Get this wrong and it is not fixable later.
2. **Axis layout engine** — `marginScale`, `niceNumber`, `getDigits`, grid/tick geometry, font-metric-driven number placement. This is what makes a plot instantly recognisable as ImageJ's; a plot with 7 ticks where Fiji draws 5, or a frame 3 px off, is a visible bug on *every* plot in the app.
3. **`HistogramWindow`** in full, including exact statistic strings and row offsets. Cheap (fixed geometry, no autoscale) and high-traffic — Analyze ▸ Histogram is a top-five command — so it is the best effort-to-fidelity ratio in this whole surface. Log toggle and the mode-clipping rule included; both are visible immediately.
4. **The four common producers** (Plot Profile, Z-axis Profile, Histogram, curve-fit plot) plus **List / Copy / Save Data**. Users reach plots through these paths and leave through those buttons.
5. **Marker shapes, LINE/CONNECTED_CIRCLES/FILLED/BAR, legend, and interactive range arrows + wheel zoom/pan.** Needed for parity but each is independently addable; a first release with CIRCLE/LINE/BOX and a static plot is honest-looking.

Long tail, deferrable without users noticing: log axes with `drawExpString` superscripts, `{cat1,cat2}` category axes, box-and-whisker/`SEPARATED_BAR`/arrow-field plots, `CUSTOM` macro-code symbols, `^^super^^`/`!!sub!!` label parsing, `PlotContentsDialog` and all of `PlotDialog` (Set Range, Axis Options, Legend, Use Template, High-Resolution), Freeze, plot virtual stacks (`PlotVirtualStack`), and `.tif`-embedded plot serialization. That is well over half the line count and close to none of the first-impression fidelity — the honest plan is to build tiers 1–3 pixel-exactly and treat the dialogs as a later, mechanical port.

## Known gaps

Stated so that later tickets can rely on this document's silences as well as its claims. A gap here means "not measured", not "not important".

### The commands behind the menu items — the largest gap, deliberately

This inventory covers the **chrome**: windows, canvas, selections, and the dialog *mechanism*. It does not cover what each of ImageJ's several hundred menu commands does, nor the specific parameters of each command's dialog. That is `ij/plugin` (132 files, 43,521 lines) plus `ij/plugin/filter` (42 files, 13,548 lines) — more code than the entire UI surface.

This is the right gap to leave open. Which commands matter is decided by [Enumerate the team's Fiji workflows and choose the first slice](https://github.com/aseeber/PyFiji/issues/2), and a slice's Recorder output names exactly the commands that need this treatment. Inventorying all of them now would mostly produce work for commands nobody on the team runs.

### This is ImageJ1, not Fiji

The team launches **Fiji**, which is ij1 plus a launcher, an updater, the Script Editor, and a large bundled plugin set. Everything here was read from ij1, so the Fiji-specific surface is unmeasured: the launcher's window and splash, the Script Editor (which is Fiji's, not ij1's `Editor`), Fiji's additional menus, and any plugin that replaces an ij1 window. The map already rules third-party plugin *compatibility* out of scope, but the delta between "ij1's UI" and "what the team sees when they open Fiji" is not the same question and is not yet measured.

### "Identical" has no target platform yet

ij1 does not have one appearance to be identical to — there are 128 platform conditionals in the UI packages (see the cross-cutting section). Until a target platform is named, roughly a hundred branches are of unknown relevance. Nothing in the repo currently fixes this.

### Excluded by construction

- **Numeric behaviour.** Whether a reimplementation reproduces ij1's arithmetic is a separate open question on the map. Only display-range mapping is covered here, because it changes visible pixels.
- **Macro language semantics.** The Recorder is inventoried as a UI surface and `GenericDialog`'s macro coupling is documented, but the macro language itself (`ij/macro`, 15 files, 12,267 lines) is not.
- **File formats.** Covered by [Map pure-Python image reading against the formats Bio-Formats covers](https://github.com/aseeber/PyFiji/issues/5).

### Classes not individually examined

Every class in `ij/gui`, `ij/plugin/frame` and `ij/text` above ~250 lines is covered somewhere above, with these exceptions — all small, and several are the parameter dialogs of commands whose *behaviour* is already described:

| Class | Lines | Note |
| --- | --- | --- |
| `ij/gui/NewImage.java` | 447 | The File ▸ New ▸ Image dialog |
| `ij/gui/RoiProperties.java` | 445 | The `ROI Properties...` dialog; the command that opens it is covered |
| `ij/gui/MemoryMonitor.java` | 127 | Plugins ▸ Utilities ▸ Monitor Memory |
| `ij/gui/ColorChooser.java` | 108 | Shared colour-picker dialog |
| `ij/gui/SaveChangesDialog.java` | 93 | The save-changes prompt; its *behaviour* is covered, the class is not |
| `ij/gui/RoiDefaultsDialog.java` | 79 | The `Roi Defaults...` dialog |
| `ij/gui/RoiListener.java` | 16 | Listener interface, no UI |

Two large classes are named and placed but not documented in full, by explicit judgement: `ij/plugin/frame/ColorThresholder.java` (1,444) and `ij/gui/PlotDialog.java` (514) — see the plots section's load-bearing ranking.

### How to correct this document

Where this document and a running Fiji disagree, Fiji is right. Fix the claim in place, keep the citation format, and note the correction — a wrong entry here propagates into every ticket that measures against it.
