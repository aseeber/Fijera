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
- **Fonts are built with `PreferNoHinting`.** Qt's default hinting grid-fits Arial
  a pixel taller than Java2D does. Measured to move no advance width, so
  [ADR 0003](0003-font-faces.md)'s geometry is untouched — `PreferFullHinting`
  *would* move it, and is therefore not an option.

Qt still wins the bake-off, but not for the reason recorded above: the per-primitive
toggle was never the requirement. What Qt actually needed to provide was float
coordinates and a real geometric stroker, which the alternatives may well also have.
The measured result after the change: **all 2318 bevel pixels, the pressed slot, the
multi-point icon and the empty slot are pixel-identical to Fiji**, 93.7% of
comparable pixels are exactly equal, and every non-text slot's ink extent matches
exactly. What remains is text — Qt antialiases it with subpixel/ClearType where
Java2D uses greyscale — which is its own ticket.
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
