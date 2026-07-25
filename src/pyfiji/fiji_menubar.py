"""MEASURED — the geometry Windows gives ij1's menu bar, which Java cannot report.

Same provenance as `pyfiji.fiji_toolset` and `pyfiji.fiji_status_bar`: read live
from the running Fiji 2.14.0 / ij1 1.54p install. Read while resolving
[#17](https://github.com/aseeber/PyFiji/issues/17); re-measurable with
`tools/native_menubar.py`.

**Why this needs its own module rather than a transcription.** ij1's menu bar is a
`java.awt.MenuBar` (`Menus.java:859`), which on Windows is a *native* menu: AWT
creates a real `HMENU` and hands it to the frame, so **Windows** lays the items
out. Nothing on the Java side reports the result — `MenuBar` exposes no geometry
at all — and neither of the reference-pixel techniques reaches it either, because
a native menu bar is drawn by the OS and lives in the window's *non-client* area.
So this is not readable from ij1's source at any depth.

~~And it is the one surface of the main window that can never have reference
pixels.~~ **Wrong, and #19 found the way in.** `PrintWindow` and `java.awt.Robot`
both return black here, but `GetWindowDC` + `BitBlt` returns real pixels — frame
included — for a window in *our own* process. So the band can be captured by
building a Win32 window with a menu bar and asking Windows to draw it, with AWT's
owner-draw rule reproduced from `awt_MenuItem.cpp`. See `tools/menuband.py`, which
regenerates `docs/wayfinder/menubar-native-609x20.png`.

Win32 reports the geometry too. `GetMenu(hwnd)` on Fiji's frame returns the
`HMENU`, and `GetMenuItemRect` gives each top-level item's laid-out rectangle:

    File 37  Edit 39  Image 54  Process 69  Analyze 65  Plugins 62  Window 67  Help 43
    band height 19 px, first item at client x=0, total item width 436

**The one thing that makes this tractable: the label widths are Java2D's.** ij1
does set the font — `Menus.java:268` calls `mbar.setFont(getFont())` whenever
`fontSize!=0`, and `defaultFontSize = IJ.isWindows()?15:0` (`Menus.java:80`) makes
that unconditional on the target platform, with `IJ_Prefs.txt` naming
`menu.size=15` besides. AWT owner-draws the items in that font, and GDI's
`GetTextExtentPoint32` for Arial at a 15 px em returns

    File 23  Edit 25  Image 40  Process 55  Analyze 51  Plugins 48  Window 53  Help 29

which is *exactly* what `FontMetrics.stringWidth` returns inside Fiji's own JVM.
Java2D's grid-fitting is Windows' grid-fitting, so `stringWidth` is not a proxy
for this surface — it is the same number. Every item is its label width **+ 14 px**,
uniformly, which is where `ITEM_PADDING_X` comes from.

Note what does *not* follow: on a platform where `defaultFontSize` is 0 and no
`menu.size` preference exists, `mbar.setFont` is never called and the bar uses the
desktop's own menu font. ADR 0001 pins Windows, so PyFiji never meets that case,
but the 15 px is ij1 asking rather than a platform given.

**The vertical geometry, from #19.** A native menu bar occupies **20 px** above the
client area, not 19: the band Windows draws the labels in is 19, and there is one
more row of border below it before the client begins. Confirmed three ways that do
not share a mechanism — a plain Win32 probe window measures 19 + 1; Fiji's own
`Frame.getInsets().top` is **51**, which is the 31 px of caption and border a probe
measures plus exactly 19 + 1; and Fiji's `Toolbar` sits at frame-relative y 51.

So `GetSystemMetrics(SM_CYMENU)`, which returns **20** here, was counting the
footprint and was right. `NONCLIENTMETRICS.iMenuHeight` returns 19 and is the band
alone. ADR 0003 originally cited 20, #17 struck it in favour of 19, and both were
describing something real — which is why both numbers are pinned below.

The band height is the *desktop's*, not ij1's: a plain probe window with the
desktop's own Segoe UI menu font measures 19 as well. AWT asks for something else
entirely — `AwtMenuItem::MeasureSelf` returns `FontMetrics.getHeight() +
getHeight()/3`, which is 26 for Arial at 15 px — and Windows ignores it for a menu
bar. That is worth knowing because it means #18's Java2D-vs-GDI metrics divergence
reaches this surface only through a number Windows discards.

What was **not** measured, and so is not claimed here: the horizontal *offset* of
the first item within the frame (the probe read it at client x=0, but the frame's
non-client border makes that a derived rather than a directly comparable number),
anything about the drop-down menus, which are separate native popups, and the
item hover and pressed states, which no probe here opens a menu to see.
"""

# GDI and Java2D agree on these to the pixel; see the module docstring. Kept here
# rather than derived at run time so a change in either shows up as a test failure
# rather than as silently agreeing with whatever the local font happens to give.
LABEL_WIDTHS = {"File": 23, "Edit": 25, "Image": 40, "Process": 55,
                "Analyze": 51, "Plugins": 48, "Window": 53, "Help": 29}

#: Every native item measured exactly its label width plus this, so 7 px a side.
#: PyFiji's stylesheet uses `padding: 2px 7px` to reproduce it.
ITEM_PADDING_X = 14

#: Laid-out width of each top-level item, in ij1's menu order.
ITEM_WIDTHS = (37, 39, 54, 69, 65, 62, 67, 43)

#: 436. Comfortably under the toolbar's 609, which is what makes the toolbar
#: determine the window width the way `Toolbar.java:163` says ij1 does.
TOTAL_ITEM_WIDTH = sum(ITEM_WIDTHS)

#: The band Windows draws the labels in. *Non-client* on Windows, so it is not part
#: of Fiji's 609x57 client area. `NONCLIENTMETRICS.iMenuHeight`, and the desktop's
#: rather than ij1's — a plain probe window in the desktop's own menu font measures
#: the same 19.
BAND_HEIGHT = 19

#: One more row below the band before the client area begins. Windows' own, drawn as
#: part of the frame, and reported by no Java API — which is why Fiji's insets.top of
#: 51 looked unaccountable until it was measured.
BORDER_HEIGHT = 1

#: 20. What a native menu bar actually costs a window, and therefore the height
#: PyFiji's own menu row has to be: at 20 px PyFiji's toolbar sits at frame-relative
#: y 51 exactly as Fiji's does. This is what `GetSystemMetrics(SM_CYMENU)` returns.
FOOTPRINT_H = BAND_HEIGHT + BORDER_HEIGHT

#: The whole footprint is this one colour, border row included — measured across all
#: 609 px of a captured band. `GetSysColor(COLOR_MENUBAR)` on the target desktop, and
#: `AwtMenuItem::DrawSelf` fills every item rect with exactly that.
#:
#: Pinned rather than read from `GetSysColor` at run time, because ADR 0001 fixes one
#: appearance rendered identically on every OS. Note it is *not* ij1's window
#: background (237,237,237): the menu bar is Windows' surface, not ij1's.
BAND_BACKGROUND = (240, 240, 240)

#: GDI's `tmHeight` for Arial at ij1's 15 px menu em: the height of the character
#: cell AWT centres in the band. Note Java2D reports **20** for the same font — see
#: [#18](https://github.com/aseeber/PyFiji/issues/18) — but the menu bar is drawn by
#: GDI through `TextOut`, not by Java2D, so 17 is the number that positions the text.
#: Qt agrees with GDI here.
LABEL_CELL_H = 17

#: The cell's top row within the band. `AwtMenuItem::DrawSelf` centres it:
#: `y = (rcItem.top + rcItem.bottom - size.cy) / 2` = (0 + 19 - 17) / 2.
LABEL_CELL_TOP_Y = (BAND_HEIGHT - LABEL_CELL_H) // 2

#: Where a label's baseline sits within the band. `TextOut` is TA_TOP, so the
#: baseline falls at the cell top plus GDI's `tmAscent` of 14. Cap ink therefore runs
#: rows 4..14 and descenders reach row 17 — both confirmed against a captured band.
LABEL_ASCENT = 14
LABEL_BASELINE_Y = LABEL_CELL_TOP_Y + LABEL_ASCENT
LABEL_DESCENDER_Y = 17

#: Ink extent per label within the band, from `docs/wayfinder/menubar-native-609x20.png`.
#: The four labels with a descender (`g`, `y`, `g`, `p`) reach row 17; the rest stop at
#: the row above the baseline. PyFiji matches this label for label, both edges.
LABEL_INK_ROWS = {"File": (4, 14), "Edit": (4, 14), "Image": (4, 17),
                  "Process": (4, 14), "Analyze": (4, 17), "Plugins": (4, 17),
                  "Window": (4, 14), "Help": (4, 17)}

#: The width the menu bar is laid out across: the toolbar's, since that is what
#: determines the window width. The items fill only the first 436 px of it.
MENU_BAR_W = 609

#: Fiji's client area, for the record: toolbar + status panel, menu bar excluded.
CLIENT_SIZE = (609, 57)

#: Caption plus border above the menu band, measured on a plain Win32 probe window.
#: Not ij1's and not PyFiji's — Windows'. Both frames get the same 31.
FRAME_CAPTION_H = 31

#: Fiji's own `Frame.getInsets().top`. Caption and border (31) + the footprint (20).
#: Recorded because it is the single number that confirms the footprint from Java's
#: side, independently of any Win32 call: `getInsets()` knows nothing about menu
#: bands or border rows, and still comes to 51.
FRAME_INSET_TOP = 51

#: Fiji's whole outer window, from `Frame.getWidth()`/`getHeight()` after `pack()`.
#: Wider than the client's 609 by AWT's 8 px side insets, which on Windows 11 are the
#: *invisible* resize border — PyFiji's window is fixed-size so Windows gives it none,
#: and the two windows' visible edges still coincide. Recorded so the difference is
#: known rather than discovered as a surprise.
FRAME_SIZE = (625, 116)
