---
status: accepted
date: 2026-07-25
deciders: aseeber
supersedes:
superseded-by:
---

# 3. UI text is Arial, sized in pixels, with Liberation Sans as the bundled fallback

## Context

[ADR 0001](0001-fidelity-target.md) fixed the fidelity target as the Windows ij1 appearance at `gui.scale` 1.0, rendered identically on every OS. That decision had a hole in it: **ij1 never names a physical font.** It asks the JDK for logical families, and logical families resolve differently on every platform — so "one appearance everywhere" was unachievable until concrete faces were pinned.

This is not styling. AWT sizes widgets from font metrics: `GenericDialog` text fields are `columns × char-width`, the menu bar's height and every menu's width come from the menu font, and plot axes are laid out from `FontMetrics`. A wrong face makes every derived dimension wrong.

Full evidence, with every citation: [`docs/wayfinder/font-faces.md`](../wayfinder/font-faces.md).

## Decision

**One face for all UI text: Arial. Sizes are pixels, not points. Liberation Sans is bundled as the fallback.**

### 1. The face is Arial

The JDK's own Windows font configuration maps *both* families ij1 asks for to the same physical face, identically in current OpenJDK and in `jdk8u` — the version Fiji bundles:

```properties
sansserif.plain.alphabetic=Arial      # 45 sites in ij1
dialog.plain.alphabetic=Arial         # 2 sites, plus the typo fallback
filename.Arial=ARIAL.TTF
```

`Monospaced` → Courier New and `Serif` → Times New Roman, for the few surfaces that ask (`ColorChooser`, `PlotWindow`'s status label, `ScaleBar`'s serif option).

### 2. Sizes are pixels

Java 2D "adopts the convention that one point is equivalent to one unit in user coordinates", and the screen's default transform makes one user-space unit one device pixel. `new Font("SansSerif", PLAIN, 15)` has a **15-pixel em**.

So PyFiji uses `QFont.setPixelSize(n)` with ij1's nominal `n`, never `setPointSize(n)`. At 96 dpi `setPointSize(15)` produces a 20 px em and inflates every derived dimension by 4/3.

Verified by parsing `arial.ttf` directly: at a 15 px em the TTF gives ascent 13.58, descent 3.18, height 17.25, advance of `n` 8.34. Qt's `setPixelSize(15)` reports 14 / 3 / 17 / 8. `setPointSize(15)` reports 18 / 4 / 22 / 11.

**No correction factor is needed.** Advance widths match the TTF, so `columns × char-width` and every `FontMetrics`-derived layout comes out right without a fudge.

### 3. The `SanSerif` typo is reproduced, because it is a no-op

`Menus.java:1699` asks for `"SanSerif"` — one `s` short. It is not a logical family and not an installed face, so `java.awt.Font` maps it to `Dialog`, and `dialog.plain.alphabetic=Arial`. **The correct spelling would have produced the same physical face.** The question the ticket posed — reproduce the bug or fix it — has no visual stakes on the Windows target.

PyFiji therefore uses one family constant for all UI text and records the typo as historical trivia rather than modelling it. This is *reproducing* ij1's behaviour, not diverging from it: same face, same metrics, less machinery. It would only matter on a platform where `dialog` and `sansserif` differ, and ADR 0001 pins Windows.

### 4. Liberation Sans is bundled; Arial is preferred when present

Arial is proprietary and cannot be redistributed. It ships with Windows and macOS and is typically absent on Linux, which the team also runs.

**Liberation Sans** is metric-compatible with Arial by design, under the **SIL Open Font License 1.1**, so it can be bundled. ij1's own `FontUtil.getSimilarFontsList` already nominates it as the Arial substitute.

The request order is ij1's own, narrowed to metric-compatible faces:

```
Arial  →  Liberation Sans  →  Helvetica
```

Never falling through to a generic family — ij1's author warns in the same file that Java's logical `SansSerif` has "significantly different metrics" from the others.

## Consequences

- **Everything font-derived changes size.** The bake-off used 15-point fonts throughout, so every text dimension in the prototype was 4/3 too large. Absorbed code inherited that, including a `STATUS_FONT_SIZE - 2` fudge that existed only to compensate; the fudge is deleted.
- **The image window's info line is 12 px, not 9.** At scale 1.0 `ImageWindow.drawInfo` sets no font at all and inherits the `Graphics` default, which the JDK fixes at `new Font(Font.DIALOG, Font.PLAIN, 12)` (`SunGraphics2D.java:211`). This was previously wrong in `pyfiji.ui.image_window`.
- **ADR 0002's "723 px" needs re-reading, though its conclusion holds.** That number was measured with the oversized font. With Arial at 15 px, Qt's *default* menu-bar padding gives a bare `sizeHint` of exactly 609 — coincidentally ij1's toolbar width, and therefore exactly at the limit. The tightened stylesheet is kept, now for a better-stated reason: it brings the menu bar under 609 so that **the toolbar always determines the window width**, which is what `Toolbar.java:163` says ij1 does. Qt's padding is genuinely wide (≈34.6 px per item), so the finding that Qt's menu bar needs tuning survives; only the magnitude was inflated. ~~433 px~~ — the tightened figure is **436**, and the padding is 7 px a side rather than ~6.3, both fixed by *Revised by #17* below against the native bar's own measurements.
- **A Linux teammate sees metric-identical but subtly different letterforms** where Arial is absent. Accepted, and strictly better than the alternative: any non-metric-compatible fallback would break the derived dimensions, not just the shapes. This is the same trade ADR 0001 already accepted for chrome.
- **Bundling adds a licence obligation.** SIL OFL 1.1 requires the licence to ship with the font. Small next to the LGPL question in [Confirm PySide6's LGPL terms](https://github.com/aseeber/PyFiji/issues/10), but it lands in the same place — the packaging decision.
- **`MS Sans Serif` is ruled out permanently.** It is a raster font: a request for 15 px snaps to a 16 px strike, an untunable 1 px error. The bake-off's use of it rested on JDK 1.4-era behaviour that no relevant Java version has.
- **Two ij1 size rules are now transcribed** rather than assumed: the Windows-only clamp of the menu font to 17 px, and `setFontSize`'s clamp of user values to `[9, 24]`.
- **The resolution chain is read from JDK source, not measured against Fiji's JRE.** No Fiji install is reachable on this machine. Current OpenJDK and `jdk8u` agree verbatim, which makes the risk small; it is not zero, and it is the kind of claim the map flags as inferred.

## Considered options

**Ship no font and use each platform's default sans.** Rejected outright: it reintroduces exactly the per-platform divergence ADR 0001 was written to eliminate, and because metrics drive layout, the windows would differ in *size*, not merely in appearance.

**Bundle Liberation Sans and use it on every OS, including Windows.** Genuinely tempting — it is the only option giving byte-identical rendering everywhere. Rejected because ADR 0001's target *is* Windows ij1, which renders in Arial: using Liberation on Windows would diverge from the target on the one platform that defines it. Preferring Arial where present keeps Windows exact and confines the substitution to where there is no choice.

**`Microsoft Sans Serif`.** Metrically identical to Arial at the sizes in play (measured: 14 / 3 / 17 / 8 at 15 px, matching Arial exactly) and present on Windows. Rejected because it is not what the JDK names, and choosing a face that merely happens to match is weaker than choosing the one ij1 actually gets.

**Keep point sizes and apply a 0.75 correction factor.** Rejected as strictly worse than pixel sizing: it reintroduces rounding at every call site, and Qt already exposes the exact primitive Java's semantics call for.

## Revised by #17 — hinting, per size, in a measured band

[Match Java2D's grid-fitted advance widths, or keep the nine-row chevron](https://github.com/aseeber/PyFiji/issues/17) added the one property of a font this ADR never named: **which hinting preference it is built with.** It belongs here because `pyfiji.ui.fonts.ij_font` is the single place any font is built, and because it decides *advance widths* — the thing this ADR opens by saying every derived dimension comes from.

### The rule

**`QFont.PreferFullHinting` at 16 px and below; `PreferNoHinting` above.** `ij_font` applies it; `pyfiji.ui.fonts.hinting_for` states it with the evidence.

Java2D grid-fits its advances, and Qt's full hinting reproduces them **exactly** at every em size from 7 to 16 px — all twelve sample strings, bar one pixel on one string at 10 px — then breaks immediately at 17:

```
size:   7  8  9 10 11 12 13 14 15 16 | 17 18 19 20 21 22 23 24
full:   0  0  0  1  0  0  0  0  0  0 |  9  4  6  6  9  7  9  7
none:  10  9 10 10 11 10  9  7 10  9 | 11  5  6  9  9 10 12  9
                                       (mismatches of 12; tools/hinting_sweep.py)
```

Every size ij1 asks for is inside that band — 9, 10, 12, 13, 15 — except the 19 px `≫` in the toolbar, which is also the one size where full hinting costs an ink row, drawing the chevron **ten** rows where Fiji's reference pixels have nine. A size above the band gets the conservative preference and no promise: measure it before assuming the band extends.

### One target, not two — Java2D's grid-fitting *is* Windows'

The finding that made this decidable. GDI's `GetTextExtentPoint32` for Arial at a 15 px em returns `23 25 40 55 51 48 53 29` for ij1's eight menu labels, which is byte-for-byte what `FontMetrics.stringWidth` returns inside Fiji's own JVM. So there is no tension between matching what ij1 *draws* and matching what Windows *lays out* for the native menu bar — and the native bar's item widths become reproducible rather than merely approachable. See `pyfiji.fiji_menubar`.

### What this strikes

- **ADR 0002's `PreferNoHinting` bullet**, already half-struck by #16, is now replaced outright by the rule above. #14 chose it because it "moves no advance width, so it was free" — measured against **Qt's own default, never against Java2D**. It is not free: at 10 px it makes `k` a pixel too wide and `T` a pixel too narrow *and* eight ink rows where Java2D's is seven, which is the same class of defect as the ten-row chevron it was chosen to avoid.
- **"Windows' own 20"**, in the pixel-sizing consequence above. That was `GetSystemMetrics(SM_CYMENU)`. The *band* Fiji draws its labels in measures **19 px** (`GetMenuItemRect`, and `NONCLIENTMETRICS.iMenuHeight` agrees). PyFiji's row is 21, which is [issue 19](https://github.com/aseeber/PyFiji/issues/19). **Half-corrected in turn by [#19](https://github.com/aseeber/PyFiji/issues/19): the original 20 was right about a different thing.** `SM_CYMENU` counts the whole footprint a native menu bar takes from a window — the 19 px band **plus** a 1 px border row below it — and that footprint, not the band, is what PyFiji's own menu row has to be. So this ADR's 20 and #17's 19 are both real measurements of different spans, and both are pinned in `pyfiji.fiji_menubar` (`FOOTPRINT_H`, `BAND_HEIGHT`). PyFiji's row is now 20 and its window 609×77; the reasoning is in [ADR 0002](0002-gui-toolkit.md)'s *Revised by #19*.

### What this does *not* settle, and one thing it qualifies

**"No correction factor is needed" is proved for advances and unproved for vertical metrics.** This ADR verified Qt's `setPixelSize(15)` against `arial.ttf`'s own tables and got 14 / 3 / 17. Java2D reports **16 / 4 / 20** for the same font, and GDI reports 14 / 3 / 17 — so Qt matches the TTF and GDI, and **Java2D is the outlier at every size**:

| em size | GDI `TEXTMETRIC` | Java2D `FontMetrics` | Qt |
|---|---|---|---|
| 12 px | 12/3/15 | **13/3/16** | 11/3/14 |
| 13 px | 13/3/16 | **14/3/18** | 12/3/15 |
| 15 px | 14/3/17 | **16/4/20** | 14/3/17 |
| 19 px | 18/4/22 | **20/5/25** | 17/4/21 |

Hinting moves none of it — Qt's vertical metrics are byte-identical under both preferences — so this is a separate axis, raised as [issue 18](https://github.com/aseeber/PyFiji/issues/18). It is inert for everything PyFiji paints, because every baseline PyFiji draws to is a transcribed ij1 constant rather than something derived from metrics. It will not stay inert: `GenericDialog` sizes text fields as `columns × char-width` and plot axes are laid out from `FontMetrics`, and there Java2D's numbers are the target.

**One surface has now picked a column, and it is GDI's.** [#19](https://github.com/aseeber/PyFiji/issues/19) placed the menu bar's labels, and the menu bar is the case where Java2D's numbers are the wrong ones: AWT owner-draws the items through `GetTextExtentPoint32` and `TextOut` (`awt_MenuItem.cpp`), so the cell height that positions the text is GDI's `tmHeight` of **17**, not Java2D's 20. Qt agrees with GDI, so the baseline lands exactly. Java2D's 20 does reach this surface — `AwtMenuItem::MeasureSelf` asks Windows for `getHeight() + getHeight()/3` = 26 px per item — but Windows discards it for a menu bar and uses the desktop's menu height. So the divergence is present and inert here for a reason worth stating: **which rasteriser's metrics are the target depends on which rasteriser actually draws the surface**, and that is the question #18 has to answer per site rather than once.

Also unchanged: the **glyph masks**. Qt's greyscale coverage is not Java2D's even at identical advances. That is shading, not placement, and ADR 0001 declined to name a tolerance for it — `tools/text_diff.py --sheet` is where it goes.

## Revised by #18 — where Java2D's vertical metrics come from

[Decide where Java2D's font metrics come from, since Qt's are 2–3 px smaller](https://github.com/aseeber/PyFiji/issues/18) answers the question the section above left open, and the answer changes its shape rather than its numbers.

### ~~"unproved for vertical metrics"~~ — proved, and there is no correction factor

The table above is right and the framing around it was wrong. **There is nothing to correct, because the numbers are not Arial's at all.** Two mechanisms, both read from `jdk8u` rather than fitted to the observations:

1. **A logical family is a composite, and only its first slots define metrics.** `new Font("SansSerif", …)` is a `CompositeFont` of fifteen physical faces on the target desktop. `CompositeStrike.getFontMetrics` merges slots `0` through `numMetricsSlots` and `StrikeMetrics.merge` takes the **maximum** of ascent, descent and leading independently; everything past that is a fallback slot and contributes nothing — *"Only the first numMetricsSlots slots are used for font metrics"* (`CompositeFont.java:82-85`). `sequence.allfonts=alphabetic/default,dingbats,symbol` makes those three **Arial, Wingdings and Symbol**, and Symbol is the tallest:

   | face | `hhea` ascender | descender | lineGap | contributes |
   |---|---|---|---|---|
   | Arial | 1854 | −434 | 67 | the line gap |
   | Wingdings | 1841 | −432 | 0 | nothing |
   | **Symbol** | **2059** | **−450** | 0 | **the ascent and the descent** |

   All per 2048 units of em. So **the ascent of every ij1 label comes from a face whose glyphs ij1 never draws** — the glyphs come from slot 0, the metrics from slot 2. `allfonts.symbols=Segoe UI Symbol` is taller still at 2210 and is correctly absent: the plural key belongs to the fallback sequences.

2. **`FontMetrics` rounds up, with a dead zone.** `roundingUpValue = 0.95f`, and each accessor is `(int)(roundingUpValue + value)` (`FontDesignMetrics.java:118,554-588`). That alone puts *Arial's own* descent at 4 where Qt and GDI both say 3 — so even a physical-face target would not have matched Qt. Leading is a residual and height is the sum of two separately rounded terms rather than three, for the reason the JDK's own comment gives: clients pick a baseline from the ascent, so the height must leave whole-pixel room beneath it.

The scaling underneath is plain linear, with no grid-fitting, which is why hinting moves none of it. Reproducing both mechanisms gives **64/64 exact at every size from 1 to 64 px for `SansSerif`, `Dialog`, `Monospaced` and `Serif`**, and for the three physical faces alone. It is arithmetic, so `pyfiji.ij1.fonts.java_font_metrics` derives it rather than tabulating it; `tools/text_diff.py` checks it against Java2D's own answers.

### Which rasteriser's metrics are the target, per site

The previous section said this has to be answered per surface rather than once. It does, and the answer is a property of **who draws the widget**, which is now stateable in full:

| what draws it | metrics that position the text | in ij1 |
|---|---|---|
| Windows, via an AWT peer's owner-draw | GDI's `TEXTMETRIC` | the menu bar and its drop-downs |
| Swing | Java2D's **composite** `FontMetrics` | the status line, which is a `JLabel` |
| ij1 itself, into a `Graphics2D` | Java2D's **composite** `FontMetrics` | plots, `TextRoi`, `TextWindow`, `MultiLineLabel`, `CalibrationBar`, `ImageProcessor.drawString` |

Thirteen ij1 files consume `FontMetrics`; the vertical consumers are the third row. One of them is not chrome at all — `ImageProcessor.drawString` sizes and positions text **burned into the image raster**, so an ascent 2 px out changes pixel data rather than appearance.

**The standing rule that follows: no Qt vertical metric may reach a layout decision.** Qt's ascent and height are correct for the face that draws the glyphs and are the wrong numbers for anything ij1 derives. Advances are the opposite case and are settled — #17 made Qt's exactly Java2D's inside the hinting band — so `QFontMetrics.horizontalAdvance` stays the right instrument for widths and is used as one throughout `pyfiji.ui.menu_style`.

### Two of this ADR's own examples were wrong

- **`GenericDialog` does not lay out from `FontMetrics`.** It is not among the thirteen files. `columns × char-width` is AWT's `TextField` peer sizing itself, which is a different mechanism and not ij1's code — so the example stands as a *consequence* of the metrics and not as a citation. Plot axes, the other example, are genuine (`Plot.java:2511,2892,3607`).
- **The status line was named as a live defect and is not one.** ij1's is a `JLabel` (`ImageJ.java:113,177`), so Swing centres it as `box/2 − height/2 + ascent`, both divisions truncating — 9 − 9 + 14 = **14** in the 18 px box Fiji's own status panel measures at. Qt centres its own smaller line box and adds its own smaller ascent: **two wrong numbers whose errors cancel**, measured to land on the same integer at every box height from 13 to 32 px. `docs/wayfinder/statuslabel-swing-300x18.png` is Swing's own pixels for it — a *widget* reference rather than a pen stroke, obtained by asking a lightweight `JLabel` to `paint()` itself — and PyFiji's label reproduces its ink mask exactly. Pinned by test, because the cancellation is not robust to a change in either number.

### And this makes the Liberation Sans substitution safer, not weaker

The consequence above accepts metric-identical letterforms on Linux because advances drive layout. That is now only half the story, and the other half favours it: since the vertical metrics come from Symbol and Wingdings rather than from the drawing face, **substituting the drawing face cannot move them at all.** PyFiji pins the Windows composite's numbers as constants and never reads them from installed fonts — which is what ADR 0001 requires anyway, and is also the only workable choice, since neither Symbol nor Wingdings exists on a Linux box.
