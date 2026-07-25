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
- **ADR 0002's "723 px" needs re-reading, though its conclusion holds.** That number was measured with the oversized font. With Arial at 15 px, Qt's *default* menu-bar padding gives a bare `sizeHint` of exactly 609 — coincidentally ij1's toolbar width, and therefore exactly at the limit. The tightened stylesheet is kept, now for a better-stated reason: it brings the menu bar to 433 px so that **the toolbar always determines the window width**, which is what `Toolbar.java:163` says ij1 does. Qt's padding is genuinely wide (≈34.6 px per item against a tightened 12.6), so the finding that Qt's menu bar needs tuning survives; only the magnitude was inflated.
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
