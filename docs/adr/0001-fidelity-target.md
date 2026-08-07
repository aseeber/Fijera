---
status: accepted
---

# The fidelity target is Windows ImageJ1 at scale 1.0, judged by eye

> **Narrowed by [ADR 0005](0005-fiji-window-target.md).** Everything below stands —
> the Windows choice, `gui.scale` 1.0, the perceptual bar, and the whole
> Windows-branch table. What ADR 0005 changes is the reading of "ImageJ1" in this
> title: the target application is the **Fiji window a teammate sees**, at Fiji
> 2.14.0 / ij1 1.54p, not stock ij1. That was never decided here — this ADR asked
> *which OS*, and at the time the Fiji delta was unmeasured and believed
> unmeasurable. It has since been measured. The version pin also moves from 1.54u
> to **1.54p**, so the line references below run one release ahead of the spec
> until each is re-cited.

ImageJ1's UI contains **128 platform conditionals**, so there is no single "ImageJ appearance" to be identical to, and the team runs both Windows and Linux. We reproduce the **Windows** appearance, render it identically on every OS PyFiji runs on, pin `gui.scale` at **1.0**, and set the fidelity bar at **perceptual** — "no teammate notices" — for window chrome and image pixels alike.

Evidence for the target configuration is empirical, not assumed: `~/.imagej/IJ_Prefs.txt` on the development machine (ImageJ 1.54p, Bio-Formats keys present, 2026-07-17) has **no `gui.scale` key**, so scaling sits at its 1.0 default; both displays are 2560×1440 at 96 DPI with Windows scaling at 100%; and `menu.size=15` is exactly the Windows default (`Menus.java:80`), not a customisation.

## What "the Windows branch" means concretely

All line references are ij1 **1.54u** at commit `4c4975d`.

| Aspect | Windows target | Where |
|---|---|---|
| Menu bar | In-window, not screen-top | `Menus.java` |
| Menu font size | **15**, clamped to ≤17, floor 7 | `Menus.java:80, 1690, 1697` |
| Image window background | **White** (grey only on Linux) | `ImageWindow.java:79-82` |
| Image border | **Drawn** (suppressed on Linux) | `ImageWindow.java:409` |
| Dialog button order | `OK, [No], Cancel, [Help]`, EAST-anchored | `GenericDialog.java:1535-1546` |
| Numeric/string field width | `columns -= 2` | `GenericDialog.java:184, 984` |
| Checkboxes | Added directly, **not** wrapped in a `BorderLayout` panel | `GenericDialog.java:673-679` |
| Text fields | Plain `TextField`, not `TrimmedTextField` | `GenericDialog.java:1029-1032` |
| Field backgrounds | **Not** force-set to white (that is Linux-only) | `GenericDialog.java:197, 293` |
| Label text antialiasing | **On** (skipped only on Linux) | `MultiLineLabel.java:95` |
| `MessageDialog` label font | `SansSerif14` | `MessageDialog.java:30-31` |
| LUT submenu order | Filesystem order, **not** sorted | `Menus.java:515` |
| Scrollbar background | `(245,245,245)`, an OpenJDK workaround | `GUI.java:264-267` |
| Toolbar icon stroke | Antialiasing **on**; **no custom stroke** at scale 1.0, so Java2D's default `BasicStroke(1.0f)` | `Toolbar.java:293-295, 303-309` |
| Canvas double-buffering | Only when a ROI or overlay exists | `ImageCanvas.java:216` |

Pinning at 1.0 also *removes* work rather than adding it: `GenericDialog` skips its font derivation entirely when `getGuiScale()==1.0` (`GenericDialog.java:1558`), and `Toolbar` skips button-metric scaling (`Toolbar.java:153-156`). ij1's scaling is non-linear — `dscale` snaps to `scale` in `[1.5,2.0)` and `[2.5,3.0)`, so 1.5 doubles icon size and 2.5 triples it (`Toolbar.java:149-152`) — and none of that path executes at 1.0.

Two preferences an implementer would otherwise reproduce are **dead in 1.54u**, verified across the whole tree:

- **`Prefs.antialiasedTools`** — declared `true` (`Prefs.java:92`) and listed in `defaultOptions` (`:552`), but never decoded from the options bitfield, never saved back, and never read by any drawing code; its only other reference is a diagnostics dump (`JavaProperties.java:109`). Toolbar antialiasing is unconditional.
- **`Prefs.paintDoubleBuffered`** — read at `ImageCanvas.java:216` but **never assigned anywhere**, so always `false`. The `DOUBLE_BUFFER` bit is written from a *different* field, `Prefs.doubleBuffer` (`:96`, saved at `:610`), which is itself never read.

## Consequences

- **Screenshot diffing is not available as the fidelity test.** A perceptual bar means fidelity is established by human side-by-side review. How that review is run stays open on the map.
- **This decides appearance only.** The accuracy of *measured numbers* — Results-table values, thresholds, conversions — is a separate axis and remains in the map's fog as *Numeric fidelity of algorithms*. Nothing here licenses numeric drift; `IJ_Prefs.txt` shows `measurements=19` and `precision=3`, so the question is live.

  > **This bullet is load-bearing and was read past twice.** [#83](https://github.com/aseeber/PyFiji/issues/83) asked whether a window holding numbers a *Python library* computed should say so, and framed it as a dilemma — a badge violates this ADR, no badge leaves its promise quietly not applying. The second horn does not exist: the promise was never about the numbers, which is what this bullet says. So a ported plugin's output carries **no mark on any surface**, and the numeric axis is answered where it lives — see [ADR 0015](0015-evidence-for-another-implementation.md)'s #83 addendum. Generally: read a decision record's Consequences before pricing a dilemma against its title.
- **A Linux teammate will see Windows-ij1 chrome** — white image-window background, drawn border, 15pt menu font — rather than the Linux-ij1 they use today. Accepted deliberately.
- **The UI font is not yet pinned, and "one look everywhere" is unachievable until it is.** ij1 uses two JDK *logical* font families, both of which map to different physical faces per OS: the menu bar gets `Dialog`, because `Menus.java:1699` constructs `new Font("SanSerif", ...)` — one `s` short of `SansSerif`, so Java falls back — while all other UI text uses `SansSerif` (`ImageJ.java:85, 87`). Tracked separately.

## Considered options

- **Per-OS branches — each OS matches its own ij1.** Rejected: it doubles the fiddliest surface (dialog metrics), and most Linux branches are *convergence hacks* working around Java's Linux AWT peers — forcing text fields white, forcing frame backgrounds to ImageJ grey `(237,237,237)`, skipping antialiasing. Reproducing them faithfully would mean reproducing AWT's Linux deficiencies on purpose.
- **Pixel-exact fidelity.** Rejected: tool icons are antialiased arbitrary curves and all layout derives from Java font metrics, so pixel-exactness means shipping a Java2D rasteriser clone.
- **Pixel-exact image pixels with perceptual chrome.** Considered and not taken; the perceptual bar applies to both.
