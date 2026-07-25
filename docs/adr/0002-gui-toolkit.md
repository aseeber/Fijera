---
status: accepted
---

# The GUI toolkit is PySide6 / Qt

Four candidates built the same ij1 main window and image window from one shared
instruction stream, and were measured rather than argued about
(`prototypes/toolkit-bakeoff/`, captures in `prototypes/toolkit-bakeoff/shots/`).
**PyFiji uses PySide6 / Qt 6.** The decisive argument is not that Qt scored best
on every axis — it did not — but that **every axis Qt loses is tunable, and the
axis the alternatives lose is not.**

## What the prototypes measured

Windows 11, 96 DPI at 100%, `gui.scale` 1.0 per
[ADR 0001](0001-fidelity-target.md). Raw numbers in `shots/*.json`.

| | PySide6 / Qt 6.11 | Tkinter / Tk 8.6 | wxPython 4.2.5 | Dear PyGui 2.3.1 |
|---|---|---|---|---|
| Native Win32 menu bar (`GetMenu(hwnd)`) | no | **yes** | **yes** | no |
| ij1's 15 pt menu font settable | **yes** | no | no | yes |
| Main-window client width vs ij1's 609 | **609** † | **609** | **609** | n/a |
| Per-primitive antialiasing control ※ | **yes** | no | no on `wx.DC` | no |
| Independent OS top-level image windows | yes | yes | yes | **no** |
| ms/frame, 2048² 16-bit + ROI, mag 1.0 | **3.5** | 34.5 | 17.5 | 6.9 ‡ |
| ms/frame at mag 2.0 / zoomed out | **1.9 / 1.7** | 20.7 / 12.5 | 6.1 / 6.1 | — |
| Licence | LGPLv3 / commercial | stdlib | wxWindows | MIT |
| Wheel weight | ~120 MB ⁂ | 0 | ~16 MB | ~2 MB |

† 723 px with Qt's default `QMenuBar` item padding; a two-line stylesheet brings
it to exactly 609. **Revised by [ADR 0003](0003-font-faces.md):** that 723 was
measured with a 15-*point* menu font, which is 20 px and 4/3 too large — ij1's
sizes are pixels. With the correct Arial at 15 px the untightened menu bar wants
609 px exactly, i.e. it sits precisely at the limit rather than overflowing. The
stylesheet is still kept, because Qt's default padding is genuinely wide (≈34.6 px
per item against a tightened 12.6) and only tightening guarantees the *toolbar*
determines the window width, as `Toolbar.java:163` has it. The conclusion — Qt's
menu bar diverges but is tunable, and the alternatives' font is not settable at
all — is unaffected; only this magnitude was inflated.
‡ Vsync-capped at 144 Hz, not a throughput measure — Dear
PyGui's canvas is the fastest of the four, and its frame cost is independent of
image size because zoom and pan are UV changes on an uploaded texture.
⁂ Download size, not installed size. [ADR 0004](0004-lgpl-compliance.md) measures
the installed tree at **647.6 MB**, reduced to ~206 MB by depending on
`PySide6-Essentials` rather than the metapackage.
※ Measured correctly, but it turned out **not to be the capability the look
requires** — see *Revised by #14* below. Reproducing Java2D means normalising
stroke geometry, which needs float coordinates and a real geometric stroker; the
per-primitive toggle only ever fixed the axis-aligned half. This row therefore
overstates its contribution to the decision. It does not change the outcome: Qt
still wins on the menu font, the 609 px width and the canvas throughput.

## The trade-off actually being made

ij1 on Windows puts a **15 pt font on a native AWT menu bar**
(`Menus.java:80, 268-269`). No Python toolkit does both, and this was verified by
probe rather than assumed (`prototypes/toolkit-bakeoff/probe_menufont.py`):

- **Tk and wx give real Win32 menus and cannot set the font.** Building the
  identical menu bar with and without an explicit 15 pt font yields a
  byte-identical window (Tk: 625×90 either way). wx's `MenuBar.SetFont()` exists,
  **returns `True`, and changes nothing** — frame height 250 px before and after.
- **Qt honours the font and draws its own menus.**

So the choice is *native rendering with the wrong font size* versus *the right
font size with non-native rendering*. We take the latter, because the Qt side of
the divergence can be tuned — padding, height, colours, fonts are all reachable —
while an unsettable native menu font is permanent. Everything else follows the
same pattern: Qt's 120 MB and LGPL are costs to manage, whereas Tk's 34.5 ms
frame time is structural (there is no way to blit a numpy array to a Tk Canvas;
every frame round-trips numpy → PIL → `PhotoImage`) and wx's antialiasing gap
requires a second drawing API with different coordinate semantics.

Dear PyGui is **structurally disqualified** despite the fastest canvas: it has a
single OS viewport, so ij1's independent image windows become child panels inside
one window (`shots/dpg-main.png` shows this directly). Window ▸ Cascade, Tile, Put
Behind and the per-image `CheckboxMenuItem` list all assume real OS windows.

## Consequences

- **PyFiji's menu bar will not be a native Win32 menu.** This is the one knowing,
  permanent perceptual divergence from ij1 introduced by this decision, and it
  sits in the most-looked-at widget in the application. It is therefore the first
  thing to put in front of a teammate when the fidelity review is designed.
  **Its cost is now measured rather than accepted on faith — see
  *Revised by #19* below, which also settles what PyFiji's window height means.**
- **All custom drawing goes through one `QPainter`,** with ~~antialiasing toggled
  per primitive~~ **stroke geometry normalised — see the revision below**. That is
  what reproducing ij1's look requires: `Toolbar.java:293-294`
  turns `KEY_ANTIALIASING` on, but Java2D's default `KEY_STROKE_CONTROL` is
  `STROKE_NORMALIZE`, which snaps thin axis-aligned strokes to pixel centres — so
  ij1 renders **crisp 1 px bevels with smoothed diagonal icon strokes**. ~~Qt is the
  only candidate that can do both in one pass.~~ ~~*This reading is from the Java2D
  contract, not from a running Fiji; there is no Fiji install on this machine.*~~
  **Now measured, and correct.** There *is* a Fiji install
  (`C:\Utility\Fiji.app`, Fiji 2.14.0 / ij1 1.54p); ij1's `Toolbar` was made to
  paint itself into a `BufferedImage` in both stock ij1 and Fiji, and the result
  shows exactly this — crisp axis-aligned bevels, antialiased diagonals. Pixels in
  [`docs/wayfinder/toolbar-fiji-609x31.png`](../wayfinder/toolbar-fiji-609x31.png),
  method in [`fiji-vs-imagej1.md`](../wayfinder/fiji-vs-imagej1.md). The same run
  confirmed 609×31, `#EDEDED`, `toolColor=(0,25,45)` and the 13 px status font
  against the transcription.
- ~~**A 1 px axis-aligned line must be drawn with antialiasing off.** With it on,
  the stroke straddles two pixel rows at 50% each and ij1's `#FFFF00` ROI renders
  olive. This bit the prototype before it was caught.~~ **Superseded by the
  revision below: it is true of Qt's defaults but it is a symptom, not the rule.**

### Revised by [Compare PyFiji's rendered toolbar against Java2D's own pixels](https://github.com/aseeber/PyFiji/issues/14)

The two struck claims above were the right *reading* of Java2D and the wrong
*implementation* of it, and diffing PyFiji's render against
[`toolbar-fiji-609x31.png`](../wayfinder/toolbar-fiji-609x31.png) showed it.
Toggling antialiasing per primitive does produce crisp axis-aligned lines, but it
is a workaround for the cause rather than a reproduction of it, and it leaves
every *diagonal* wrong: Java2D lays a 45° stroke down as 0.207 / 1.000 / 0.207 —
the 1.414 px cross-section of a 1 px pen at that angle — where Qt gave 0.44 / 0.44,
total coverage 0.88. The icons rendered visibly washed out and nobody had noticed,
because the only thing anyone had compared was the bevels.

**The rule, which every drawing surface must follow:**

- **Strokes are offset by +0.5 in both axes when antialiasing is on**, which is
  what `STROKE_NORMALIZE` does — it centres a 1 px stroke on pixel *centres*, and
  that single change produces crisp axis-aligned lines **and** correctly weighted
  diagonals. Qt centres the pen on the coordinate, which is a pixel *corner*.
- **The pen must be wider than 1.0** — `pyfiji.ui.painter.STROKE_WIDTH` is 1.001.
  Qt's raster engine has a fast path for pens of width ≤ 1 that lays down one pixel
  per *scanline* regardless of angle, so it never invokes the real stroker.
- **`SquareCap`, `MiterJoin`** — Java2D's `BasicStroke()` defaults, which ij1 never
  replaces at `gui.scale` 1.0. Qt matches the cap by default but joins with
  `BevelJoin`. The cap is load-bearing twice over: it reproduces the two 4%-coverage
  pixels past the Line tool's endpoint, and the triangle marker's apex is a
  zero-length line (`m(2,2); d(2,2)`) that renders only under a square cap.
- **Fills are never offset.** `fillRect`/`fillPolygon` cover whole pixels in both
  toolkits and already agree.
- ~~**Fonts are built with `PreferNoHinting`.** Qt's default hinting grid-fits Arial
  a pixel taller than Java2D does. Measured to move no advance width, so
  [ADR 0003](0003-font-faces.md)'s geometry is untouched — `PreferFullHinting`
  *would* move it, and is therefore not an option.~~ **Struck entirely. Hinting is
  now [ADR 0003](0003-font-faces.md)'s, in its *Revised by #17* section: full
  hinting at 16 px and below, none above, which is a measured band rather than a
  single setting.** The bullet was wrong in both halves. "Moves no advance width"
  was measured against Qt's own default, never against Java2D — whose advances are
  precisely the ones `PreferFullHinting` reproduces — and `PreferNoHinting` is not
  the safe default either: at 10 px it draws `T` eight ink rows where Java2D draws
  seven, the same defect as the ten-row `≫` it was chosen to avoid. That `≫` is
  real, and is why the band has an upper end.

Qt still wins the bake-off, but not for the reason recorded above: the per-primitive
toggle was never the requirement. What Qt actually needed to provide was float
coordinates and a real geometric stroker, which the alternatives may well also have.
The measured result after the change: **all 2318 bevel pixels, the pressed slot, the
multi-point icon and the empty slot are pixel-identical to Fiji**, 93.7% of
comparable pixels are exactly equal, and every non-text slot's ink extent matches
exactly. ~~What remains is text — Qt antialiases it with subpixel/ClearType where
Java2D uses greyscale — which is its own ticket.~~ **That framing was wrong in an
important way; see *Revised by #16*.** Java2D uses greyscale in the toolbar and
*subpixel almost everywhere else*, so this is not one divergence to close but a
per-surface rule to follow.

### Revised by [Match Java2D's greyscale text antialiasing, or accept the divergence](https://github.com/aseeber/PyFiji/issues/16)

**ij1 renders text with subpixel antialiasing almost everywhere.**
`Java2.setAntialiasedText(g, true)` sets `VALUE_TEXT_ANTIALIAS_LCD_HRGB`
(`Java2.java:26` — the greyscale line above it is commented out), and twenty ij1
files call it. Greyscale appears at exactly five sites, which name it literally:
`Toolbar.java:294`, `MultiLineLabel.java:105` (GenericDialog messages, skipped on
Linux), `ImageCanvas.java:406` (overlay labels, and only above 12 px),
`LutViewer.java:50`, `MemoryMonitor.java:50`. Two more surfaces are not Java2D's at
all: the status line is a Swing `JLabel` (`ImageJ.java:177`) taking the desktop's
hints, which on this machine report `LCD HRGB, contrast 120`, and the menu bar is a
native `java.awt.MenuBar` (`Menus.java:859`) that Windows draws.

**So Qt's default subpixel output is correct for most of PyFiji's text**, and the
greyscale surfaces are the exception. The rule:

- **Greyscale is reached by the paint target, not by a render hint.** In Qt 6's
  raster engine the glyph format comes from the paint device's format:
  `QFont.NoSubpixelAntialias`, `QFont.PreferAntialias` and even
  `setRenderHint(TextAntialiasing, False)` all leave the output *byte-identical*.
  `Format_ARGB32`, `Format_RGB888` and `Format_Grayscale8` give greyscale;
  `Format_RGB32` and `Format_ARGB32_Premultiplied` give subpixel, and a widget's
  backing store is one of those two. `Grayscale8` also loses 23% of the ink on
  every stroke, so `ARGB32` is the one.
- **A surface that ij1 draws greyscale paints through
  `pyfiji.ui.painter.text_antialias_on`** — an ARGB32 buffer blitted to the widget.
  Opt-in per surface, mirroring ij1's own per-call-site structure. Everything else
  keeps Qt's default. Do not reach for a global switch: the FreeType font engine
  (`QT_QPA_PLATFORM=windows:fontengine=freetype`) makes *all* text greyscale, which
  would break the status line, info line, plots, histograms, dialogs and text
  windows to fix the toolbar — and it moves advance widths besides.
- **A glyph's ink extent is only evidence in place.** It depends on the sub-pixel
  phase of the pen: the same `≫` matches Java2D's left edge and 9-row height at the
  toolbar's baseline and matches neither at a different one. Subpixel filtering also
  widens the extent a pixel on each side, which is what made three of the toolbar's
  four text slots look like they started a pixel left of Fiji's — the filter, not
  the geometry.

Measured on the toolbar: the `≫` goes from 91 colour-fringed pixels to **none** and
from +6.2% ink to −0.3%, the Developer slot's extent becomes exact, and every
non-text pixel including all 2318 bevel pixels is unchanged. One repaint of the
609×31 strip goes from 2.07 ms to 2.24 ms. Java2D's own glyph pixels are now
committed at ij1's four text sizes in both modes
([`text-java2d-*.png`](../wayfinder/), regenerable with `tools/java_text_ref.js`),
diffable with `tools/text_diff.py`.

What that reference immediately showed is **not** about antialiasing:
`PreferFullHinting` reproduces Java2D's advance widths *exactly*, label for label,
at 12, 13 and 15 px, where the shipped `PreferNoHinting` is 8 px wide across the
menu bar at 15 px and 9 px narrow at 12 px. ~~Its own open question.~~ **Settled by
[#17](https://github.com/aseeber/PyFiji/issues/17) and recorded in
[ADR 0003](0003-font-faces.md)** — full hinting turned out exact from 7 to 16 px and
broken from 17, so the rule is a band, and the accepted non-native menu bar now
reproduces the real one's item widths item for item.
- **LGPLv3 now sits in the dependency tree,** and the wheel is ~120 MB against
  Tk's zero. Both feed the still-open packaging question; the licence terms are
  raised as their own ticket because an unacceptable answer reopens this ADR.
  **Both figures revised by [ADR 0004](0004-lgpl-compliance.md):** the licence is
  fine and does not reopen this ADR, but ~120 MB was the compressed download, not
  the installed tree, which measures **647.6 MB**. Depending on
  `PySide6-Essentials` instead of the `PySide6` metapackage drops that to ~206 MB
  by removing addons — 436.7 MB that PyFiji never loads, including a 195 MB
  Chromium. ADR 0004 also rules out one-file bundling, which the packaging
  question can no longer consider.
- **HiDPI is delegated to Qt,** which is the strongest of the four here (Qt 6
  scales per-monitor by default and reported `devicePixelRatio` correctly).
  Untested on real hardware: this machine is 96 DPI at 100%.
- **The canvas has ~10x headroom** at the realistic 2048² size, so the
  performance envelope left open on the map is no longer a live risk for single
  images at this scale. Stack depth and much larger images remain unmeasured.
- **The validated appearance spec is now real code and must not be re-derived.**
  The transcribed bevel geometry, all 12 tool-icon vector op-lists, the zoom
  ladder, the truncate-toward-zero coordinate transforms, the 16-bit
  display-range formula and ij1's autoscale live in [`src/pyfiji/ij1/`](../../src/pyfiji/ij1/),
  one module per ij1 source class, with the upstream revision pinned in that
  package's `__init__.py`. Absorbed by
  [Absorb the validated ij1 appearance spec out of the prototype](https://github.com/aseeber/PyFiji/issues/11),
  which also corrected three citations that had drifted. The Painter protocol
  survived the move as [`src/pyfiji/painter.py`](../../src/pyfiji/painter.py):
  its second adapter is now a recording painter in the tests, which is how the
  609 px measurement below and the bevel asymmetry are guarded without a
  screenshot. `prototypes/toolkit-bakeoff/` is frozen as this ADR's evidence.

### Revised by [Match the native menu bar's 19 px row, and decide what the window height should be](https://github.com/aseeber/PyFiji/issues/19)

**The non-native menu bar's cost is one pixel of window height and eight pixels of
glyph shading, and it is now measured rather than assumed.** The consequence above
called it "the one knowing, permanent perceptual divergence"; that is still true of
*how* the bar is built, but the appearance it produces turns out to be reproducible
to 99.9% of the band's pixels.

**What PyFiji's window height means, which had to be defined before it could be
matched.** On Windows a native menu bar is **non-client**: Fiji's client rect is
609×57 — the toolbar's 31 plus the status panel's 26 — with the menu bar *above* it,
in the frame. PyFiji draws its bar as a child widget, so PyFiji's client area
necessarily **includes** what Fiji's excludes. The two numbers were never comparable,
and "match the window height" needed a target:

- **The footprint a native menu bar occupies is 20 px, not 19.** The band Windows
  draws the labels in is 19; there is one further row of border below it before the
  client area begins. Confirmed three ways that share no mechanism: a plain Win32
  probe window measures 19 + 1; Fiji's own `Frame.getInsets().top` is **51**, which
  is 31 px of caption and border plus exactly 19 + 1; and Fiji's `Toolbar` sits at
  frame-relative y 51.
- **So PyFiji's client is 609×77** = 20 + 31 + 26, and its toolbar begins at
  frame-relative y 51 exactly as Fiji's does. Matching the footprint gets the outer
  height, the toolbar offset and the label rows all at once, so the two candidate
  targets — total outer height, or client height below the bar — turned out to
  coincide rather than compete. The map's headline 609×78 is retargeted to 609×77.
- **`GetSystemMetrics(SM_CYMENU)` was right, and so was the correction to it.** It
  returns 20 and counts the footprint; `NONCLIENTMETRICS.iMenuHeight` returns 19 and
  is the band alone. [ADR 0003](0003-font-faces.md) originally cited 20,
  [#17](https://github.com/aseeber/PyFiji/issues/17) struck it for 19, and both were
  describing something real. Both are pinned in `pyfiji.fiji_menubar` now.

**The band is picturable, which four places in this repo said it never could be.**
The reasoning for that claim was sound as far as it went — non-client, and both
`PrintWindow` and `java.awt.Robot` return solid black on this desktop. What it missed
is that `GetWindowDC` + `BitBlt` returns real pixels ~~for a window in **our own**
process~~ — **Revised by [ADR 0006](0006-classic-menu-appearance.md):** ownership was
never the gate. It reads the window's DWM redirection surface, which holds pixels for
any window that draws through **GDI** and is empty for a D3D/DirectComposition one.
Chrome and UWP come back black; Fiji's own menu popup comes back with real pixels from
another process entirely. So `tools/menuband.py` builds a Win32 window with a menu bar, reproduces
AWT's owner-draw rule from `awt_MenuItem.cpp`, and captures what Windows paints:
[`docs/wayfinder/menubar-native-609x20.png`](../wayfinder/menubar-native-609x20.png).
The renderer is genuinely the OS; only the request is transcribed, and the
reconstruction is falsifiable on three axes measured independently of it — the item
widths, the label baseline, and the footprint. This is a **third kind of reference
pixel** alongside widget and renderer references; `CONTEXT.md` names it.

**Two things the geometry rests on, both from source rather than from fitting.**
`AwtMenuItem::DrawSelf` centres the label in its item rect both ways —
`x = (left + right - size.cx) / 2`, `y = (top + bottom - size.cy) / 2` with `size.cy`
GDI's `tmHeight` of 17 — and `TextOut` is TA_TOP, so the baseline falls at the cell
top plus `tmAscent`: band row **15**. That same rule gives `x = left + 7`, which is
the padding #17 measured on the running Fiji, so the vertical prediction arrives
already confirmed on the horizontal axis. And the band height is the *desktop's*
rather than ij1's: `AwtMenuItem::MeasureSelf` asks for
`FontMetrics.getHeight() + getHeight()/3` — 26 px for Arial at 15 — and Windows
ignores it for a menu bar, which is why
[#18](https://github.com/aseeber/PyFiji/issues/18)'s Java2D-vs-GDI divergence reaches
this surface only through a number that is discarded.

**The item's `background-color` is load-bearing, and this is the trap worth
recording.** Without it a styled `QMenuBar::item` takes a different paint path and
rasterises the same font into **250** ink pixels instead of 287 — one row short — and
no padding can then align both edges of a label. It looked for most of #19 like the
cap height was simply unmatchable and a residual would have to be accepted. Setting
the background fixes it. So the colour in `MENUBAR_STYLESHEET` is not decoration, and
`padding: 1px 7px 2px 7px` is not tuning: `padding-top` is AWT's cell top of 1, and
the remainder of the footprint goes below.

**Result.** Menu row 21 → 20 px, client 609×78 → 609×77, background ij1's
(237,237,237) → Windows' (240,240,240), and every label's ink extent equal to the
native band's on **both** edges. **12172 of the band's 12180 pixels are exactly
equal**; the 8 that differ are subpixel fringe shades on `Analyze` and `Edit`,
because Qt's subpixel filter is not ClearType's. No tolerance is asserted on those,
following #14 — they are on the sheet `tools/menuband.py --sheet` writes. 203 tests,
up from 194.

## Considered options

- **wxPython.** The most faithful structural match — native Win32 menus, exactly
  as ij1's AWT menu bar is native. Rejected on the unsettable menu font, a 5x
  slower canvas, and needing `wx.DC` plus `wx.GraphicsContext` to cover what
  `QPainter` does alone.
- **Tkinter.** Zero dependencies and zero licence exposure, which is a real prize
  for an internal tool. Rejected on the canvas: 34.5 ms/frame (~29 fps) at the
  size the team actually works at, structurally rather than fixably, plus no
  antialiasing at all and the same unsettable menu font.
- **Dear PyGui.** Fastest canvas, MIT, 2 MB. Rejected on the single-viewport
  window model, which contradicts ij1's many-independent-windows design.
- **A web-based shell** (pywebview/Electron-style). Not built. Ruled out ahead of
  time as strictly worse on the two axes that decided this — pixel-exact 1 px
  chrome and direct pixel/vector control — while adding a second runtime.
- **A GPU-backed canvas.** Not needed at present sizes given Qt's ~10x headroom.
  If canvas throughput ever binds, the move is a `QOpenGLWidget` canvas *inside*
  the Qt shell, which this decision leaves open rather than foreclosing.
