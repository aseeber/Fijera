# The chrome milestone 2 has to draw

What the team's own Fiji puts on screen for the four surfaces this milestone
introduces — the stack window's slider band, the play-pause icon on it, and the two
dialogs `Image Sequence...` and `Z Project...` open — plus the one list no source
file can give, what Fiji injects into `Image ▸ Stacks`. Measured rather than
reasoned about. From [#36](https://github.com/aseeber/PyFiji/issues/36).

Regenerate with:

```
"C:/Utility/Fiji.app/ImageJ-win64.exe" -- --allow-multiple --run tools/stackwindow_reference.js
python tools/stackwindow_survey.py --check
```

`tools/stackwindow_reference.js` needs Fiji once. After that the four TSVs and ten
PNGs are ordinary committed files and `tests/test_stack_window_reference.py` diffs
against them anywhere.

| file | what it holds |
| --- | --- |
| `stackwin-geometry.tsv` | every measured quantity, per window case (`real17`, `small17`, `hyper234`) and per dialog |
| `stackwin-widgets.tsv` | one row per component of each dialog: class, bounds, font, text, and its `GridBagConstraints` |
| `stacks-menu.tsv` | the 27 live `Image ▸ Stacks` rows, each against ij1's own `stacks<nn>` property |
| `stackwin-quirks.tsv` | what/input/result facts the findings rest on |
| `playpause-fiji-12x14.png` | the idle triangle, painted straight out of the component |
| `playpause-box-fiji-12x17.png` | the same, in the box the layout actually gives it |
| `playpause-animating-*.png` | the two-bar branch, both sizes |
| `sliderletter-{z,c}-fiji-12x14.png` | the letter branch, from the hyperstack control |
| `stackband-fiji-1434x17.png` | the band on screen, native scrollbar and all |
| `stackband-disabled-fiji-1434x17.png` | the same band greyed, via `setSlidersEnabled(false)` |
| `zprojection-dialog-fiji-262x187.png` | the dialog, captured off the screen |
| `import-sequence-dialog-fiji-586x435.png` | the same, eleven `add*` calls' worth |

Everything below is this desktop at **`Prefs.getGuiScale() == 1`**. The icon is built
from `(int)(12*SCALE)` and `(int)(14*SCALE)` with a `BasicStroke(2*SCALE)`, read once
into `private final` fields at construction (`ScrollbarWithLabel.java:149-152`), so a
machine with a different scale has a different icon *and* a different band.

## Three kinds of reference pixel, in one script

`docs/agents/measuring.md` names three, and these four surfaces need all three,
because three different things draw them:

- **The band's geometry is not pixels at all.** It is arithmetic AWT does over a
  `java.awt.Scrollbar` whose preferred height is the platform's. Read off the live
  objects.
- **The icon is a *widget* reference**, and the cleanest kind there is: `Icon.paint`
  draws with Java2D into whatever `Graphics` it is handed, so handing it a
  `BufferedImage`'s returns exactly the pixels the screen gets — no capture, no
  occlusion, no always-on-top fight.
- **The dialogs are *platform* references.** `GenericDialog extends java.awt.Dialog`
  and its fields are `TextField`, `Choice`, `Checkbox`, `Button` — AWT components
  with **native Win32 peers**, which draw themselves and paint nothing into an
  offscreen image. Their pixels can only be captured off the screen. Their *layout*,
  though, is Java's, and that is the stronger half: a `GridBagLayout` whose
  constraints per component are readable.

The band capture carries a better validation than a signature colour: its left
12×17 **is** the play-pause icon, and it is byte-identical to the widget-painted
version. So nothing occluded the window, and the widget reference is confirmed
against the screen. `tools/stackwindow_survey.py --check` re-runs that comparison
off the committed files.

## 1. The band is 22 px, and every term of it is measured

```
sliderHeight = Σ over selectors of (selector.getPreferredSize().height + ImageWindow.VGAP)
```

| case | image | selectors | band | frame height |
| --- | --- | --- | --- | --- |
| `real17` | 4302×2862×17 | 1 | **22** = (17+5) | 1036 = 50 + 10 + 954 + 22 |
| `small17` | 64×64×17 | 1 | **22** = (17+5) | 146 = 50 + 10 + 64 + 22 |
| `hyper234` | 64×64, 2c×3z×4t | 3 | **66** = 3×(17+5) | 190 = 50 + 10 + 64 + 66 |

Every frame height closes with **residual 0** — `ImageLayout` has no slack.

The 17 is a **native Win32 scrollbar's preferred height**, not a constant anyone
chose: `bar.getPreferredSize()` is 50×17 and `ScrollbarWithLabel.getPreferredSize`
takes the taller of that and the icon's 14. The 5 is `ImageWindow.VGAP`.

Three things a reimplementation gets wrong from source alone:

- **The band is a sum.** One selector cannot tell a sum from an assignment, which is
  why the hyperstack control is in the reference: three selectors, three terms, 66.
- **The selector's preferred width is never its width.** 80 preferred, **1434** on
  screen — `ImageLayout.layoutContainer` sets it to the canvas's preferred width,
  floored at the selector's own minimum of 80. So the 80 is a floor for a tiny
  image.
- **`getMinimumSize()` returns 80×15 and the 15 is dead.** `getPreferredSize`
  clamps only the *width* against the minimum (`ScrollbarWithLabel.java:38-49`); the
  height is `max(bar, icon)` and the minimum never enters it.

And a plain stack's selector is labelled **`'t'`, not `'z'`** —
`nChannels>1||nFrames>1?'z':'t'` with both 1 (`StackWindow.java:84`) — so the icon
is a play-pause button, `animationSelector` is that same selector, and clicking it
runs `Start Animation [\]`. The letters only exist on a hyperstack.

### A small image widens the insets

`getInsets` pads an image narrower than `MIN_WIDTH=128`:
`extraWidth = (MIN_WIDTH - width*mag)/2` (`ImageWindow.java:271`). So the 64-px
control measures insets `42,40,8,40` where the real stack measures `42,8,8,8`, and
`getInsets(false)` returns the unpadded `42,8,8,8` for both. A PyFiji that hardcodes
either is wrong for the other case.

### The subtitle gains a counter and loses a label

| case | subtitle |
| --- | --- |
| `real17` | `1/17; 4302x2862 pixels; 16-bit; 399MB` |
| `small17` | `1/17 (s1); 64x64 pixels; 16-bit; 136K` |
| `hyper234` | `c:1/2 z:1/3 t:1/4 (h1); 64x64 pixels; 16-bit; 192K` |

The real import has **no `(label)` term**, which is
[#35](https://github.com/aseeber/PyFiji/issues/35)'s empty-slice-labels finding seen
from the other end: `FolderOpener` passes each file's title as the label and it does
not survive to `getSliceLabel`. The synthetic control, whose slices were named,
shows the term the real one lacks. The window *title* carries the zoom —
`zstack_… (33.3%)` — because 4302 px does not fit a 2560-px screen.

## 2. The icon, both branches and both sizes

| | idle | animating | letter `z` |
| --- | --- | --- | --- |
| colour | `Color.darkGray` = (64,64,64) | `Color.black` | black |
| solid px of that colour | 24 | 18 | — |
| non-white px | 46 | 66 | 28 |
| ink extent | 3,2 → 9,11 | 2,2 → 9,12 | 2,4 → 7,11 |

Two rules the pixels pin that a shape assertion would not:

- **The idle triangle is dark gray, and contains no black.** The animating branch
  *is* black (`:194,202`), so the branches are told apart by their darkest pixel. An
  icon drawn in black is right in shape and wrong in weight.
- **`new BasicStroke(2)` defaults to `CAP_SQUARE`.** `drawLine(3,3,3,11)` with a
  butt cap would ink rows 3–11; the square cap extends it to **2–12**, and that is
  what the pixels show. The two bars sit at x=3 and x=8 with a half-covered column
  either side, which is what antialiasing gives a 2-wide line centred on an integer.

### The box is 12×17 and the paint covers 12×14

`Icon.getPreferredSize` returns 12×14 and `paint` fills exactly that white — but
`BorderLayout.WEST` stretches the Canvas to the panel's height, so the box on screen
is 12×**17**. The three rows `paint` never touches show the component's
*background*, which the peer clears before `paint` runs.

On this desktop that background is **white**, the same as the fill, so the
difference is invisible. It stops being invisible under `Prefs.blackCanvas`, which
sets the window background dark and which this team does not set. Both PNGs are
committed for that reason: the 12×14 is what `paint` produces, the 12×17 is what the
screen shows, and the survey asserts the second is the first plus three rows of the
recorded background rather than leaving the coincidence implied.

### The greyed band is a real state, and now has pixels

ADR 0009 has ij1 disabling the sliders for the duration of a locked image, and
PyFiji's `_sliders_enabled` already claims to reproduce that — on no evidence, since
a disabled native scrollbar is drawn by Windows and nothing in this repo had seen
one. Going through `setSlidersEnabled(false)` (ij1's own path, including the
`EventQueue.invokeLater` it wraps itself in) and capturing gives a strip that differs
from the enabled one in **1440 px**: the arrows and the thumb lose their dark ink,
the track keeps its colour.

## 3. The two dialogs

Both are modal, resizable, `SystemColor.control` on the background — so the
background is Windows' choice, not ij1's — and take their font from the ImageJ
frame, which here is **Dialog 12**.

| | ZProjection | Import Image Sequence |
| --- | --- | --- |
| frame | 262×187 | 586×435 |
| client | 226×128 | 550×376 |
| insets | 41,18,18,18 | 41,18,18,18 |
| components | 9 in 5 classes | 27 in 7 classes |
| buttons | OK, Cancel | Browse, OK, Cancel, **Help** |

**Three `add*` calls make nine components.** The ticket called ZProjection "three
widgets in two kinds", which is the call count; what has to be laid out is 3 Labels,
2 TextFields, 1 Choice and a Panel holding two Buttons. Each `addNumericField` makes
a Label *and* a field, in two grid columns: labels `anchor=EAST(13)`, fields
`anchor=WEST(17)`, and the fields' `gridx` is **`RELATIVE` (-1)** rather than 1.
The OK button's label is `"  OK  "` — two spaces each side, and they are load-bearing
for its 43-px width.

**One class is not AWT's.** `ij.gui.TrimmedButton` is the Browse button. The Dir row
is a Panel with `FlowLayout(LEFT, 0, 0)` holding a 444-px TextField and a 56-px
TrimmedButton, so a field and its button are one grid cell — the same shape as
`Scale:`, whose Panel holds a TextField and a `%` Label.

**Two labels are in a different font.** `IJ.font10` (SansSerif 10) for the two grey
`addMessage` hints, `drag and drop target` and `enclose regex in parens`, which are
also the only rows that `fill=HORIZONTAL`.

### What the preferences decide, on screen

- **`Z Project...` opens on `Max Intensity`** — index 1 of 6, because the team's
  `.zproject.method=1`. A PyFiji reading no preferences would offer Average. This is
  ADR 0011's first behaviour key, seen rather than argued.
- **`Import Image Sequence`'s Dir field** is filled from `.import.sequence.dir`, and
  on this machine **that directory no longer exists**. Which is why:
- **the Count field reads `---`.** `showDialog` lists the remembered directory to
  fill Count and falls back to `"---"` when `File.list()` returns null
  (`FolderOpener.java:570-575`); `Tools.parseDouble("---")` is NaN, so `nFiles`
  stays the whole list. [#35](https://github.com/aseeber/PyFiji/issues/35) read that
  out of the source; here it is on screen with its cause beside it.

The Dir field's text is committed as `<path, redacted len=… exists=false …>` —
`ij-prefs-audit.md` already carries that key as `<path, redacted>`, and what is
measurable about it without publishing where the team keeps its data is its length
and whether it still exists.

### How the dialog was measured at all

`ZProjector.buildControlDialog` is `protected` and returns the dialog without
showing it, so that one could have been measured cold. `FolderOpener.showDialog()`
is package-private and *builds and shows* in one method, so the only way to the real
object is to let it appear — and transcribing its eleven `add*` calls into the
measurement script would have measured the script. So both go the way a teammate
goes: `IJ.doCommand(label)` (which runs the command on its own thread, leaving this
one free to poll), find the new `GenericDialog` among `java.awt.Window.getWindows()`,
measure it, capture it, and cancel it by dispatching an `ActionEvent` to the dialog's
own Cancel button — which runs ij1's `actionPerformed`, so the command exits the way
a cancel exits. `dispose()` alone would leave the command believing it had been OK'd.

Cancelling is also why nothing was written: `ZProjector` sets its method preference
only *after* `if (gd.wasCanceled()) return;` (`:157-172`). `IJ_Prefs.txt` was
byte-identical across all three launches of this script.

## 4. `Image ▸ Stacks` has 27 rows where `IJ_Props.txt` has 17

| whose | count | rows |
| --- | --- | --- |
| ij1, from `IJ_Props.txt` | 17 | `stacks01`–`stacks17`, in that order, unbroken |
| ij1, added in code | 2 | `Animation `, `Tools ` |
| Fiji | 8 | a separator, then Radial Reslice, Dynamic Reslice, Series Labeler, Kalman Stack Filter, Time Stamper, Reslice Z, and a `View5D` submenu |

The two code-added submenus are `Menus.java:177-178` asking for
`Image>Stacks>Animation_` and `Image>Stacks>Tools_`; `:522-523` replaces a name's
`_` with a space when the name has none of its own, which is why **both labels end in
a trailing space**. A PyFiji that trims them renders a different menu. Without that
citation the subtraction would credit Fiji with two menus ij1 built.

`Z Project...` is row 12 and carries **no** AWT menu shortcut, even though ADR 0011
parses its hand-bound `u` from `plugin00` — ij1 dispatches those itself.

### One bracket becomes a shortcut and two stay in the label

| props | on screen | shortcut |
| --- | --- | --- |
| `"Orthogonal Views[H]"` | `Orthogonal Views` | `Ctrl+Shift+H` |
| `"Next Slice [>]"` | `Next Slice [>]` | none |
| `"Reslice [/]..."` | `Reslice [/]...` | none |

All three carry the bracket grammar and the menu treats them differently. A PyFiji
that strips brackets uniformly renders two labels wrong; one that never strips
renders the third wrong.

## What this reference does not say

- **It cannot make a Qt dialog byte-identical to these captures.** The dialogs'
  widgets are native Win32 controls; Qt draws its own. What transfers is the
  *layout* — the grid, the insets, the fonts, the field widths, the client size —
  and the two dialog PNGs are review assets for eyes, in the *assert exactly, review
  the residual* sense [#14](https://github.com/aseeber/PyFiji/issues/14)
  established, not diff targets.
- **The icon is a diff target.** It is Java2D into a component, and its pixels are
  reproducible by anything that draws the same path with the same antialiasing.
  [#38](https://github.com/aseeber/PyFiji/issues/38) did the diff, and both branches
  now match Fiji on **every solid pixel, the ink extent and the non-white count** —
  24 of 24 for the triangle, 18 of 18 for the bars — with 14 and 22 pixels of
  antialiasing fringe left over, none off by more than 2 of 255. Those residuals are
  pinned in `tests/test_stack_window_reference.py` rather than tolerated, so a
  regression has to move a number.

  Two things had to be right for that, and neither was obvious from the PNGs alone.
  The bars need Java2D's **`STROKE_NORMALIZE`** — the +0.5 `ui/painter.py` already
  carried for 1-wide strokes, applied to a 2-wide one — without which Qt gives two
  solid columns and one row less, 48 pixels wrong. And the triangle needs a *fill-only*
  path: `Graphics2D.fill(Shape)`, not `Graphics.fillPolygon`, because Qt's
  `drawPolygon` strokes as well as fills and widens the shape by half a pen width.
  `CONTEXT.md`'s twentieth caution.

- **The letters are not a diff target, and #38 measured by how much.** `drawLetter` is
  a `drawString` in `ImageJ.SansSerif14`, so the residual is glyph rasterisation —
  Fiji's `c` has no fully black pixel and PyFiji's has two. That subject has its own
  reference (`tests/test_text_vs_java2d.py`, ADR 0003) and nothing here settles it;
  the numbers are pinned as a *recorded divergence* instead. The letters are also fog:
  a plain stack's selector is `'t'`, so nothing this milestone opens draws one.
- **Every dimension is `guiScale == 1` on a 2560×1440 monitor.** The window landed at
  5,121; the placement is ij1's `ImageWindow` logic on this screen and not a fact
  about the widget.
- **The canvas is still unevidenced.** The map's Notes rule the chrome in and the
  image-pixel canvas out; nothing here changes that.
