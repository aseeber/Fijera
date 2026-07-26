# The concrete font faces ij1's UI is measured from

Research asset for [Pin the concrete font faces the UI is measured from](https://github.com/aseeber/PyFiji/issues/9).

| | |
| --- | --- |
| Question | ij1 never names a physical font. What do its logical families actually resolve to on the fidelity target, and what should PyFiji use? |
| Method | ij1 1.54u source read directly; the JDK's own `fontconfig.properties` and `SunGraphics2D.java` read from `openjdk/jdk` and `openjdk/jdk8u`; `arial.ttf` parsed byte-wise on the target machine; Qt metrics measured against it. No claim here rests on the ImageJ wiki or on recollection. |
| Sources pinned | ij1 `4c4975d` (1.54u). JDK files read from `openjdk/jdk` `master` and `openjdk/jdk8u` `master`, July 2026. |

## The short answer

**Everything is Arial.** On Windows the JDK maps *both* logical families ij1 asks for — `Dialog` and `SansSerif` — to the same physical face, `Arial` / `ARIAL.TTF`. So does Java 8, which is what Fiji bundles.

**And ij1's sizes are pixels, not points.** Java 2D treats one point as one user-space unit, and the screen's default transform makes one user-space unit one device pixel. `new Font("SansSerif", PLAIN, 15)` therefore has a **15-pixel em**, not a 15-point em. Reproducing it in Qt requires `setPixelSize(15)`; `setPointSize(15)` yields 20 px at 96 dpi and inflates every derived dimension by 4/3.

## 1. What the logical families resolve to

From the JDK's own Windows font configuration — `src/java.desktop/windows/data/fontconfig/fontconfig.properties` in current OpenJDK, and `jdk/src/windows/classes/sun/awt/windows/fontconfig.properties` in `jdk8u`. **Both files agree, verbatim:**

```properties
serif.plain.alphabetic=Times New Roman
sansserif.plain.alphabetic=Arial
monospaced.plain.alphabetic=Courier New
dialog.plain.alphabetic=Arial
dialoginput.plain.alphabetic=Courier New
```

and the physical file each resolves to:

```properties
filename.Arial=ARIAL.TTF
filename.Courier_New=COUR.TTF
filename.Times_New_Roman=TIMES.TTF
```

| ij1 asks for | Resolves to | File | Used by |
|---|---|---|---|
| `SansSerif` (45 sites) | **Arial** | `ARIAL.TTF` | almost everything |
| `Dialog` (2 sites) | **Arial** | `ARIAL.TTF` | `YesNoCancelDialog`, `SaveChangesDialog` |
| `SanSerif` — typo (4 sites) | **Arial**, via the Dialog fallback | `ARIAL.TTF` | the menu bar, `Printer`, `ScaleBar` |
| `Monospaced` (7 sites) | Courier New | `COUR.TTF` | `ColorChooser`, `PlotWindow` status |
| `Helvetica` (2 sites) | **Arial** | `ARIAL.TTF` | `VirtualStack`, `GelAnalyzer` |
| `Serif` (via `ScaleBar`) | Times New Roman | `TIMES.TTF` | scale-bar labels |

Two of those rows need their reasoning stated.

**The `SanSerif` typo lands on Arial anyway.** `java.awt.Font`'s constructor documentation is explicit about the fallback:

> "If the `name` parameter represents something other than a logical font, i.e. is interpreted as a physical font face or family, and this cannot be mapped by the implementation to a physical font or a compatible alternative, then the font system will map the Font instance to "Dialog""

`SanSerif` is not one of the five logical families and is not an installed face, so it becomes `Dialog`, and `dialog.plain.alphabetic=Arial`. **The typo is a no-op on Windows** — the correct spelling would have produced the same physical face.

**`Helvetica` lands on Arial by two independent routes.** Java's own fallback sends the unknown name to `Dialog` → Arial. Independently, Windows' GDI font-substitution table does the same:

```
HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\FontSubstitutes
  Helvetica -> Arial
  Helv      -> MS Sans Serif
```

## 2. `MS Sans Serif` was the wrong guess, twice over

The toolkit bake-off used `MS Sans Serif` for the menu bar, reasoning that logical `Dialog` maps to it. That was true of JDK 1.4 and earlier, under the old `font.properties` scheme. It has not been true since `fontconfig.properties`, and it is not true in either JDK version that matters here.

It is also unusable as a face:

| face | `setPixelSize(15)` gives | exact match? |
|---|---|---|
| `MS Sans Serif` | pixelSize **16** | no |
| `Arial` | pixelSize 15 | yes |
| `Microsoft Sans Serif` | pixelSize 15 | yes |

`MS Sans Serif` is a **raster** font. It exists only at fixed strikes, so Qt snaps a request for 15 px to the nearest available 16 px — an arbitrary 1 px error that cannot be tuned away.

## 3. Sizes are pixels

`java.awt.Font`'s class documentation:

> "The Java(tm)2D API adopts the convention that one point is equivalent to one unit in user coordinates."

On screen the default transform is the identity, so one user-space unit is one device pixel and a size-*n* font has an *n*-pixel em. Verified numerically by parsing `C:\Windows\Fonts\arial.ttf` and comparing against Qt:

`arial.ttf`: `unitsPerEm=2048`, `hhea.ascender=1854`, `hhea.descender=434`, `lineGap=67`, advance of `n` = 1139 units.

| At a 15 px em | from the TTF | Qt `setPixelSize(15)` | Qt `setPointSize(15)` |
|---|---|---|---|
| ascent | 13.58 | **14** | 18 |
| descent | 3.18 | **3** | 4 |
| height | 17.25 | **17** | 22 |
| advance of `n` | 8.34 | **8** | 11 |
| em size | 15 | **15 px** | 20 px |

`setPixelSize` reproduces the TTF exactly. `setPointSize` is 4/3 too large — the 96/72 dpi conversion. **No correction factor is needed once pixel sizing is used**, which answers the ticket's metric-compatibility question: advance widths match, so every dimension ij1 derives from `columns × char-width` or from `FontMetrics` comes out right.

Corroboration: with Arial at 15 px the Qt menu bar is **21 px** tall against Windows' own `SM_CYMENU` of **20 px**. The bake-off's 15-point font gave **29 px**.

![Point sizing versus pixel sizing, same window](font-sizing-before-after.png)

Rendered in-process from `pyfiji.ui.main_window` so there is no screen-grab uncertainty. The main window loses 8 px of height, the menu text stops looking oversized against the toolbar, and nothing else about the window changes.

## 4. Every size ij1 uses on the Windows target

At `gui.scale` 1.0, per [ADR 0001](../adr/0001-fidelity-target.md). All families resolve to Arial unless noted.

| Surface | ij1 source | Asks for | Size (px) |
|---|---|---|---|
| **Menu bar** | `Menus.java:1699` | `SanSerif` | **15** |
| Status line | `ImageJ.java:179`, `:913` | `SansSerif` | 13 |
| **Image-window info line** | `ImageWindow.java:298-302` | *nothing* — see below | **12** |
| `ImageJ.SansSerif12` | `ImageJ.java:85` | `SansSerif` | 12 |
| `ImageJ.SansSerif14` | `ImageJ.java:87` | `SansSerif` | 14 |
| `IJ.font10` | `IJ.java:35` | `SansSerif` | 10 |
| Log window | `IJ.java:559` | `SansSerif` | 16 |
| `GenericDialog` headings | `GenericDialog.java:640` | `SansSerif` **bold** | 12 |
| `GenericDialog` | `GenericDialog.java:840` | `SansSerif` | 14 |
| Overlay / ROI labels, small | `ImageCanvas.java:386` | `SansSerif` | 9 |
| Histogram | `HistogramPlot.java:35` | `SansSerif` | 12 |
| Plot labels | `PlotWindow.java:596` | `SansSerif` **bold** | 13 |
| Plot status | `PlotWindow.java:244` | `Monospaced` | 12 → Courier New |
| `ColorChooser` | `ColorChooser.java:92` | `Monospaced` | 18 → Courier New |
| `YesNoCancelDialog` | `YesNoCancelDialog.java:27` | `Dialog` | 14 |
| `SaveChangesDialog` | `SaveChangesDialog.java:26` | `Dialog` **bold** | 12 |
| Toolbar custom-icon text | `Toolbar.java:568` | `SansSerif` | from the icon string (18 for `>>`) |

**The info line's 12 px is not a transcription of a size literal — it is an absence.** `ImageWindow.drawInfo` only sets a font when scaling is active:

```java
if (SCALE>1.0) {
    Font font = new Font("SansSerif", Font.PLAIN, (int)(12*SCALE));
    g.setFont(font);
}
g.drawString(createSubtitle(), insets.left+5, insets.top+TEXT_GAP);
```

At `SCALE == 1.0` the branch is skipped and the text inherits the `Graphics` default, which the JDK fixes at — in both current OpenJDK and `jdk8u`, `sun/java2d/SunGraphics2D.java:211`:

```java
private static final Font defaultFont =
    new Font(Font.DIALOG, Font.PLAIN, 12);
```

So: Dialog 12 → **Arial at 12 px**.

### The menu size, confirmed against the real install

`Menus.getFont`, `Menus.java:1688-1701`:

```java
int size = fontSize==0?13:fontSize;
if (size<7) size = 7;
if (scale>1.0 && !checkSize) size = 13;
size = (int)Math.round(size*scale);
if (checkSize && IJ.isWindows() && size>17)
    size = 17; // On Windows, the menu bar font size is set 12 if you set it to >17
Font menuFont = new Font("SanSerif", Font.PLAIN, size);
```

`fontSize` comes from the `menu.size` preference, defaulting to 15 on Windows and 0 elsewhere (`Menus.java:80, 93`). The team's own `~/.imagej/IJ_Prefs.txt` contains **`menu.size=15`** and no `gui.scale` key, so 15 px and scale 1.0 are measured facts about the target install, not platform defaults assumed.

Two behaviours worth keeping: the **Windows-only clamp at 17**, and `setFontSize`'s clamp of any user-supplied value to `[9, 24]` (`Menus.java:1672-1676`). Also `Menus.java:268` — `if (fontSize!=0 || scale>1.0) mbar.setFont(getFont())` — means that off Windows, at scale 1.0, ij1 never sets the menu font at all. That is the mechanism behind ADR 0001's platform fork, now located precisely.

## 5. Redistribution, and the Linux problem

**Arial cannot be bundled.** It is a Microsoft core font under a proprietary licence. It is present on Windows (core since Windows 3.1) and on macOS, and typically **absent on Linux** — which matters because the team runs Linux and ADR 0001 requires one appearance on every OS.

**Liberation Sans is the substitute, and ij1 already says so.** `FontUtil.getSimilarFontsList` (`ij/util/FontUtil.java:47-48`) is ij1's own answer to a missing face:

```java
return new String[]{"Arial", "Helvetica", "Helvetica Neue", "Liberation Sans", "SansSerif"};
```

The Liberation project states its purpose directly: *"The Liberation(tm) Fonts is a font family which aims at metric compatibility with Arial, Times New Roman, and Courier New"*, under the **SIL Open Font License 1.1** — so it is redistributable, and metric compatibility means identical advance widths. Every dimension ij1 derives from font metrics survives the substitution; only letterform details differ.

The same file carries a warning worth heeding, from ij1's author:

> "Note that java's 'SansSerif' has wider characters (significantly different metrics) than the other sans-serif fonts in the list; thus it should be considered a fallback option only."

On Windows that is not the case — logical `SansSerif` *is* Arial — but it is a reason never to let a request fall through to a generic family.

Neither Liberation Sans nor any metric-compatible alternative (DejaVu Sans, Arimo, Helvetica) is installed on the development machine; Arial and `micross.ttf` are. So the Linux path is **unverified by measurement here** and rests on the Liberation project's compatibility claim.

## 6. And resolution is only half of it: `FontMetrics` reports a *different* face (#18)

Everything above answers "which face draws the glyphs". It does not answer "which face's numbers does `FontMetrics` report", and those turn out to be different questions — which is why section 4's Qt column matches `arial.ttf` and Java2D's does not.

Measured against Fiji's own bundled JRE this time rather than read from source: `jjs` out of `C:\Utility\Fiji.app\java\win64\…\jre\bin` prints the composite's slots by name and file.

```
** Composite Font: Family=SansSerif Name=SansSerif.plain
    Slot[0]=** TrueType Font: Family=Arial       fileName=C:\WINDOWS\Fonts\ARIAL.TTF
    Slot[1]=** TrueType Font: Family=Wingdings   fileName=C:\WINDOWS\Fonts\WINGDING.TTF
    Slot[2]=** TrueType Font: Family=Symbol      fileName=C:\WINDOWS\Fonts\SYMBOL.TTF
    Slot[3..14]  Arial, Segoe UI Symbol, SimSun, MS Gothic, MingLiU-ExtB,
                 SimSun-ExtB, Sylfaen
```

Fifteen slots, and **only the first three define metrics** — `numMetricsSlots`, from `sequence.allfonts=alphabetic/default,dingbats,symbol` (`fontconfig.properties:189`, with `allfonts.dingbats=Wingdings` at line 40 and `allfonts.symbol=Symbol` at line 42). `CompositeStrike.getFontMetrics` merges exactly those, and `StrikeMetrics.merge` takes the maximum of each term independently:

| face | `hhea` ascender | descender | lineGap |
|---|---|---|---|
| Arial | 1854 | −434 | **67** |
| Wingdings | 1841 | −432 | 0 |
| **Symbol** | **2059** | **−450** | 0 |
| *merged* | **2059** | **−450** | **67** |

per 2048 units of em. Two consequences worth stating plainly:

- **Symbol supplies the ascent of every label ij1 draws**, and its glyphs are never on screen. Slot 0 covers Latin, so the letterforms are Arial's and the vertical box is Symbol's.
- **`Segoe UI Symbol` is taller still** — 2210/2048, which would give 17 px of ascent at a 15 px em rather than 16 — and does not participate, because `allfonts.symbols` (plural) is a *fallback* key. The two keys differ by one letter and by 151 units.

On top of that, `FontMetrics` rounds **up**, with a 0.05 dead zone: `roundingUpValue = 0.95f`, and each accessor is `(int)(roundingUpValue + value)` (`FontDesignMetrics.java:118,554-588`). That is why 9 px reports an ascent of 9 — the float is 9.0483 and a true ceiling would say 10 — while 10 px reports 11 from 10.0537. Leading is the residual of two rounded sums, and height is their sum rather than the sum of three rounded terms.

The scaling underneath is plain linear: value × size ÷ 2048, no grid-fitting, which is why hinting moves none of it. So the whole thing is exact arithmetic, transcribed in `pyfiji.ij1.fonts.java_font_metrics` and checked against Java2D's own answers at every size from 1 to 64 px for all four logical families.

### Section 4's comparison, completed

| em size | GDI `TEXTMETRIC` | Qt (`Arial`) | Java2D `Arial` | Java2D `SansSerif` |
|---|---|---|---|---|
| 12 px | 12/3/15 | 11/3/14 | 11/3/14 | **13/3/16** |
| 13 px | 13/3/16 | 12/3/15 | 12/3/16 | **14/3/18** |
| 15 px | 14/3/17 | 14/3/17 | 14/4/18 | **16/4/20** |
| 19 px | 18/4/22 | 17/4/21 | 18/4/23 | **20/5/25** |

ascent/descent/height throughout. The last column is the one ij1's own layout arithmetic uses. Note the third: asking Java2D for *Arial itself* still does not reproduce Qt, because of the 0.95 round-up — so the divergence was never one thing, and no single correction factor could have closed it.

## What could not be established

- ~~**No Fiji install is reachable.**~~ **There is one, and the resolution chain has now been measured against its own JRE** — see section 6, which runs `jjs` out of `C:\Utility\Fiji.app` and gets the composite by name and by file. The rest of this bullet is left as written, because its reasoning was sound on what it knew:
- **No Fiji install is reachable.** No `Fiji*` or `ImageJ*` directory on any mounted drive (C, D, E, F, G) and no JRE registered under `HKLM\SOFTWARE\JavaSoft`. The registry proves Fiji *ran* here, but its bundled JRE is gone, so the resolution chain above is read from the JDK sources rather than measured against the JRE that actually rendered those windows. Both JDK versions agree, which makes the risk small but not zero.
- **Rendered pixels.** Everything here concerns face selection and metrics. Whether Qt's rasteriser puts the same ink on the screen as Java2D's at 15 px is a separate question, and it is the kind of claim the map already flags as needing a live Fiji.
