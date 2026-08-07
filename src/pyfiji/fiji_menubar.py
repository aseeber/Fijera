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
included — for any window that draws through GDI, in ~~our own~~ **any** process
(corrected by #20; see `tools/menupopup.py`). So the band can be captured by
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

**The drop-downs are classic Windows menus, and by construction rather than by
accident (#20).** `AwtMenu::AddItem` (awt_Menu.cpp:235) does `flags |=
MF_OWNERDRAW;` with no condition, and an owner-draw item drops Windows out of the
themed menu path entirely. Measured A/B in one process on this desktop, with
`IsAppThemed()` returning 1 both times: a popup of plain string items gets a
(229,229,229) border over (249,249,249), the Windows 11 look; the same popup with
owner-draw items gets (160,160,160) over (240,240,240), the classic one. So Fiji's
drop-downs are 1990s Windows menus on a Windows 11 desktop, and reproducing that
needs no manifest trickery — only the same request.
[ADR 0006](docs/adr/0006-classic-menu-appearance.md) records the decision to
reproduce it rather than write it off as a platform artefact.

Confirmed on the **real Fiji**, not only on a probe: an AWT `PopupMenu` opened
inside Fiji's own process measured a 1 px (160,160,160) border, a (240,240,240)
field, a 3 px client inset, 26 px items and a 9 px separator — every number
identical to the probe's, and square corners with no DWM rounding or shadow.
`PopupMenu` rather than a menu-bar drop-down because nothing on this desktop could
take the foreground; it is the same renderer either way, the same `#32768` window
class through the same `IsTopMenu()`-false branch of `DrawSelf`.

**The popup is where #18's metrics divergence finally reaches the pixels, and it
reaches them from both sides at once.** `MeasureSelf` returns
`FontMetrics.getHeight() + getHeight()/3` — which the menu bar discards and a popup
*honours*. Java reports 20 for Arial at a 15 px em, so items are 20 + 20//3 = 26 px
tall, and every item rect on the real Fiji measured exactly 26. But the same call
measures *width* with GDI's `getMFStringSize`. One item is therefore measured by two
different font systems: **height from Java, width from GDI**. Getting that backwards
is easy and self-consistent, which is why the width formula below is a function with
the provenance in its docstring rather than a bare number.

**The accelerator column splits in two, and #21 settled both halves separately.** Its
*contents* are measured exactly — see `accelerator_text` — because they live in a Java
field and Java can be asked. Its *position* has no Windows contribution at all to
measure: `DrawSelf` sets `textRect = drawInfo.rcItem` verbatim, with no inset, and
draws the string `TA_RIGHT` at `textRect.right - checkWidth`, so the OS supplies only
the item rectangle and `checkWidth`, both already measured. What confirms it is a
probe rather than a real drop-down: no menu-bar drop-down could be opened here, and a
`PopupMenu`'s items never carry a `shortcutLabel` — `WMenuItemPeer.readShortcutLabel`
walks the parent chain for a `WMenuBarPeer` and nulls the field when it finds none,
which is JDK fix 6288578 suppressing them in popups deliberately. So
`tools/menupopup.py` reproduces `MeasureSelf`'s accelerator term and `DrawSelf`'s
eight-line branch, and Windows lays out and photographs the result.

**A submenu's position is Windows' alone, and #23 got it from Fiji itself.** See
`submenu_origin`. `AwtMenu::AddItem` sets `MF_POPUP | MF_OWNERDRAW` and no position
flags, so there is no AWT contribution to separate out — and unlike the accelerator
column, this one did not need a probe of our own. Fiji's popup can be *made* to open
its submenu from outside, with `MN_SELECTITEM` and `MN_OPENHIERARCHY` posted to its own
`#32768` window: undocumented, but the same family as the `MN_GETHMENU` the driver
already used, and a message to one named window rather than input to the desktop, which
is why it works where three kinds of synthetic input failed. So the parent is a real
`java.awt.PopupMenu`, the child a real `java.awt.Menu`, and the numbers are the real
application's. `docs/wayfinder/menupopup-submenu-338x343.png` is the pair.

**And a drop-down's position is Windows' alone too, but the only way in was a human
click (#25).** See `dropdown_origin`. This is the one surface where no message could
reach the real application, and the reason is in AWT rather than in the technique:
`AwtMenu::AddItem` passes `(LPCTSTR) this` as `lpNewItem` under `MF_OWNERDRAW`, so a
Fiji menu item's label is never a *string* in the `HMENU` at all — it is a peer pointer
— and `SC_KEYMENU` has no mnemonic to match. `WM_NCLBUTTONDOWN`/`HTMENU` and
`SC_MOUSEMENU` were tried and return instantly even on our own foreground window;
menu-bar tracking needs real input state, not a message. So `tools/menupopup.py
--dropdown` parks Fiji low on the screen and measures whatever drop-down a person
opens, which got both branches of the rule from one click and re-confirmed
`POPUP_ITEM_H`, `POPUP_SEPARATOR_H` and `POPUP_CLIENT_INSET` besides: the two heights
came out at exactly the 180 and 1168 px their item counts predict.

**And when a popup will not fit on the monitor, Windows shortens it rather than moving
it (#24).** See `scrolled_popup_height`. It keeps two 20 px bands for scroll arrows and
fills what is left with *whole rows*, then places that height by the ordinary rule — so
neither `submenu_origin` nor `dropdown_origin` needed a new branch for it, though
`submenu_origin` did turn out to be missing the monitor-bottom fallback that gets used
the moment a popup is tall enough to want it. The arrows are Windows' own, like the
separator and the submenu arrow, and the disabled one is drawn with exactly the
`EMBOSS_*` rule AWT uses for a disabled label. Rung 1 again, and by #23's route rather
than #25's: a `java.awt.Menu` given 70 items overflows any monitor here, and
`MN_OPENHIERARCHY` opens it with no synthetic input, so the real application's own
clamped popup could be measured and photographed. Its bands are pixel-identical to the
owner-draw probe's.

**And what Windows adds to a popup's width is two terms, not one (#26).** See
`popup_width`. `POPUP_WIDTH_PAD` is 14, and a popup that contains **a row Windows measures
itself** — in AWT always a separator — is given 22 px more. The single 36 this replaced was
measured on two popups that both had a separator, so it was right about them and 22 px too
wide for the ~15 ij1 submenus that have none, `Image ▸ Adjust` and `File ▸ Import` among
them. Nothing here needed a new mechanism: the sweep is the same owner-draw probe with one
thing changed at a time, which is also how the arrow column, the accelerator column, the
row count and the checked item were each ruled out. The one confound Fiji's own evidence
cannot resolve — its two popups differ in *both* separator and submenu-ness — the probe
settles as a 2x2 cross, and each popup turns out to depend only on its own rows.

**And the check mark was in that capture all along (#22).** ~~The exact check-mark
glyph is not claimed here.~~ It is: `POPUP_CHECK_GLYPH`, 21 pixels of a 13x13 box, read
off the checked `16-bit` row of the same popup capture that gave the separator etch and
the emboss. #20 measured only that its ink starts at gutter column 2 and split the glyph
out as a licensing question, which it is — but the question was never *whether the
pattern could be had*, and the answer to that had been committed a ticket earlier.
Four independent routes agree on it exactly, and the one that matters is the cheapest:
diff against the pixels already in the tree. The glyph is Java's rather than Windows'
(`DrawCheck` blits a `CHECK_BITMAP` out of `awt.dll`), and both of the things that
follow from the blit being monochrome are recorded on the constant.

What was **not** measured, and so is not claimed here: the horizontal *offset* of
the first item within the frame (the probe read it at client x=0, but the frame's
non-client border makes that a derived rather than a directly comparable number);
the two horizontal *clamps*
in `dropdown_origin`, which come from a probe rather than from Fiji because reaching them
needs the bar within a drop-down's width of a monitor edge; what a scrolled popup looks
like **part-way down**, where the up arrow turns solid and the down one may emboss, since
every capture so far is of one scrolled to the top; and whether Windows' menu fade
applies.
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


# --------------------------------------------------------------------------
# The state colours both surfaces share (#20)
# --------------------------------------------------------------------------
# `DrawSelf` reads one table for the bar and the drop-downs alike: `IsTopMenu()`
# changes only which *resting* background is read, so everything here applies to both.

#: `COLOR_HIGHLIGHT`. The one value in this module pinned from a **themeable** source:
#: it follows the user's Windows accent colour, so (0,120,215) is the default rather
#: than a constant of the OS. Pinned anyway, because ADR 0001 fixes one appearance
#: rendered identically on every OS and `GetSysColor` does not exist on the other two —
#: querying it would buy per-machine fidelity at the price of machine-dependent tests.
#: A re-measure on a themed desktop is *expected* to disagree with this line, and that
#: is not a regression.
#:
#: Not `COLOR_MENUHILIGHT`, which is a different blue — (51,153,255) here — and which
#: `DrawSelf` never reads.
HIGHLIGHT = (0, 120, 215)
HIGHLIGHT_TEXT = (255, 255, 255)
MENU_TEXT = (0, 0, 0)

#: `COLOR_GRAYTEXT`, reachable in exactly one state: an item that is disabled *and*
#: selected. Line 388 assigns it for a resting disabled item too and the emboss then
#: overwrites it, so grey text never appears on a resting item. Dark grey on the
#: saturated highlight is barely legible; ADR 0005's rule is that Fiji's defects get
#: reproduced rather than improved on, and this is one of them.
GRAY_TEXT = (109, 109, 109)

#: The emboss: a disabled item that is **not** selected has its label drawn twice,
#: `COLOR_BTNHILIGHT` at `EMBOSS_OFFSET` then `COLOR_BTNSHADOW` in place
#: (awt_MenuItem.cpp:441-447). Its measurable fingerprint is that the ink reaches one
#: row lower than the same label enabled — `Edit` runs rows 4..15 disabled against
#: 4..14 enabled, which is how the captured states band confirms it.
#:
#: Unreachable in ij1's main menu bar, which never disables an item, but not unreachable
#: in ij1: `PlotWindow.enableDisableMenuItems` (PlotWindow.java:459) greys items in the
#: plot's `Data>>` and `More>>` popups — `Add from Table...` whenever no Results table
#: is open, which is an everyday state — and `Toolbar` (Toolbar.java:1817) adds a macro
#: tool command prefixed `*` already disabled. Both are `java.awt.PopupMenu`, so both
#: take this exact path.
EMBOSS_HIGHLIGHT = (255, 255, 255)
EMBOSS_SHADOW = (160, 160, 160)
EMBOSS_OFFSET = (1, 1)

#: The highlight fills the whole item rectangle — hard-edged, full-bleed, no inset and
#: no rounding — measured at both edge columns across all 19 band rows, with the
#: footprint's border row below staying `BAND_BACKGROUND`. So a selected top-level item
#: is band-tall, not footprint-tall: 19 px, not 20.
HIGHLIGHT_ROWS = (0, BAND_HEIGHT - 1)


# --------------------------------------------------------------------------
# The drop-downs (#20)
# --------------------------------------------------------------------------
#: The popup's frame, identical on Fiji's own popup and on the probe: 1 px of border
#: then 2 px of padding before the first item, every side. Windows' own, not AWT's.
POPUP_BORDER = (160, 160, 160)
POPUP_BORDER_W = 1
POPUP_CLIENT_INSET = 3
POPUP_PADDING = POPUP_CLIENT_INSET - POPUP_BORDER_W

#: `COLOR_MENU` — *not* `COLOR_MENUBAR`. Equal to `BAND_BACKGROUND` on this desktop and
#: separately sourced: `DrawSelf` line 382 reads MENUBAR only under `IsTopMenu()`. Kept
#: as two constants precisely so the coincidence is recorded rather than relied on.
#: Note it is also not ij1's window background (237,237,237), which is what a Qt
#: stylesheet on the main window will cascade into a popup if nothing stops it.
POPUP_BACKGROUND = (240, 240, 240)

#: 26 — see the module docstring. Java's height, honoured here and discarded by the bar.
POPUP_ITEM_H = 26

#: Windows' own, from a plain `MF_SEPARATOR`: `AwtMenu::AddSeparator` (awt_Menu.cpp:215)
#: adds no owner-draw flag, so this one row of a drop-down is not AWT's at all. Etched
#: rather than a single line, and inset 1 px from each side.
POPUP_SEPARATOR_H = 9
POPUP_SEPARATOR_ETCH = ((3, POPUP_BORDER), (4, (255, 255, 255)))
POPUP_SEPARATOR_INSET_X = 1

#: `SM_CXMENUCHECK` is 15, and `AdjustCheckWidth` maps 15 -> 13 on everything from
#: Vista on (`IS_WINVISTA` is major version >= 6, awt.h:176). So the gutter is 13, and
#: it sets three things at once: the label's x, the accelerator column's right edge, and
#: the measured item width. Using the unadjusted 15 would be wrong in all three places
#: at once, and only by 2 px in each.
SM_CXMENUCHECK = 15
POPUP_CHECK_GUTTER = 13
POPUP_TEXT_X = POPUP_CHECK_GUTTER

#: The check mark itself, 13x13 with 21 pixels of ink, and it is **a measurement of
#: Fiji rather than a resource** (#27). `#` is drawn in the item's text colour; every
#: other cell is left alone, because the blit's white is the item background.
#:
#: Read off the checked `16-bit` row of `docs/wayfinder/menupopup-fiji-169x239.png`, the
#: same capture that gave the separator etch and the emboss — so this constant has the
#: provenance every other number in this module has, and `--check` diffs it back against
#: those pixels. What #20 pinned was only that the ink starts at column 2; the glyph was
#: in the same file all along, unexamined.
#:
#: Windows draws none of it. `AwtMenuItem::DrawCheck` (awt_MenuItem.cpp:645) `StretchBlt`s
#: a 26x26 1-bpp `CHECK_BITMAP` out of `awt.dll` into the squared gutter, so the glyph is
#: Java's. Two things follow from the blit being monochrome with `SetBkMode(OPAQUE)`: the
#: 0 bits take the DC's **text** colour, which is why the mark inverts with the label on a
#: selected row and greys with it on a disabled one; and the 1 bits take the background,
#: which is why nothing of the glyph's own white is visible.
#:
#: Confirmed four ways, all agreeing exactly, in case the pin ever needs re-earning:
#: `awt.rc:36` declares `CHECK_BITMAP BITMAP DISCARDABLE "check.bmp"`; that file is 166
#: bytes of JDK source, 26x26 1-bpp with **84** ink pixels; the resource inside the
#: `awt.dll` Fiji loads is the same bitmap; and GDI's own `StretchBlt`, called the way
#: `DrawCheck` calls it, reproduces Fiji's captured row byte for byte. 84 is 4x21 because
#: the 26x26 is a *doubled* 13x13 — every 2x2 block is uniform — so the 26 -> 13 shrink
#: loses nothing and does not depend on the DC's stretch mode.
POPUP_CHECK_GLYPH = (
    ".............",
    ".............",
    ".............",
    "........#....",
    ".......##....",
    "..#...###....",
    "..##.###.....",
    "..#####......",
    "...###.......",
    "....#........",
    ".............",
    ".............",
    ".............",
)


def check_square(item_h=POPUP_ITEM_H, width=POPUP_CHECK_GUTTER):
    """Where `DrawCheck` puts the glyph in an item, as `(top, height)`.

        int width = rect.right - rect.left;
        int diff = max(rect.bottom - rect.top - width, 0);
        int bottom = diff / 2;
        rect.bottom -= bottom;
        rect.top += diff - bottom;

    awt_MenuItem.cpp:656-661, on a rect that starts as the item's own. The comment
    there says "square the rectangle, so the check is proportional", and the rounding
    is **asymmetric**: `diff` is 13 for a 26 px item, so 6 comes off the bottom and 7
    off the top and the square sits a row below centre. Rows 7..19 of a 26 px item,
    which is what walking the capture lands on.

    Returned rather than folded into a constant because it is the arithmetic that is
    transcribed; a lone 7 would look like a measurement and hide the asymmetry.
    """
    diff = max(item_h - width, 0)
    bottom = diff // 2
    return diff - bottom, item_h - bottom - (diff - bottom)

#: The same centring arithmetic as the band, over a 26 px item instead of a 19 px one:
#: `y = (top + bottom - tmHeight) / 2`, with `TextOut` TA_TOP so the baseline is the
#: cell top plus `tmAscent`. Cap ink therefore runs rows 7..17 and descenders reach 20.
POPUP_TEXT_CELL_TOP_Y = (POPUP_ITEM_H - LABEL_CELL_H) // 2
POPUP_BASELINE_Y = POPUP_TEXT_CELL_TOP_Y + LABEL_ASCENT
POPUP_INK_TOP_Y = 7
POPUP_DESCENDER_Y = 20

#: What Windows adds to the widest item AWT asked for, and it is **two terms** (#26).
#: This one is unconditional; the next applies only to a popup that has a separator in it.
#: Between them they reproduce every popup measured here — Fiji's own 9-item `PopupMenu`
#: at 111 → 147, its 70-row submenu at 175 → 189, the owner-draw probe's accelerator
#: popup at 206 → 242, and Fiji's `Window` drop-down at 248.
#:
#: The single 36 this replaced looked like a constant for a reason worth recording: it was
#: measured on two popups that *both* had a separator, and the test that confirmed it
#: across a second request used arithmetic (`popup_width([185]) == 221`) rather than a
#: second measurement. A pad measured once and re-derived once reads exactly like a pad
#: measured twice.
#:
#: Note this is **not** `ITEM_PADDING_X`, which is also 14 and is the menu *bar*'s padding
#: per item. Separately sourced and separately measured; kept as two names for the same
#: reason `POPUP_BACKGROUND` is kept apart from `BAND_BACKGROUND`.
POPUP_WIDTH_PAD = 14

#: The extra a popup gets for containing **a row Windows measures itself**. Flat: 22 px at
#: every request magnitude, measured from 41 to 206, and the same for one separator or
#: five — so it widens the popup rather than acting as a floor, which is what a separator
#: with a large intrinsic width would have looked like.
#:
#: The predicate is not really "a separator": a plain `MF_STRING` item does it too, and an
#: `MF_SEPARATOR` is simply the only row AWT ever leaves for Windows to measure
#: (`AwtMenu::AddSeparator`, awt_Menu.cpp:215, adds no owner-draw flag where
#: `AwtMenu::AddItem` always does). Every other candidate is ruled out by measurement with
#: the item set held fixed: an `MF_POPUP` item's arrow column, an accelerator column on
#: some items or on all of them, a checked item, the row count, and whether the popup is a
#: submenu or a top-level one — that last as a 2x2 cross, because Fiji's own two popups
#: differ in both respects at once and cannot separate them.
#:
#: **Not derived.** `SM_CXMENUCHECK + SM_CXMENUSIZE + SM_CXEDGE` is 15 + 19 + 2 = 36 on
#: this desktop, which is tempting and unfounded — #19 already found `SM_CYMENU` reporting
#: 20 for a band that is 19. Pinned as measured, like `POPUP_SCROLL_BAND`.
POPUP_SEPARATOR_WIDTH_PAD = 22

#: The submenu arrow, right-aligned. Windows', like the separator: an `MF_POPUP` item's
#: arrow is drawn outside the owner-draw callback. The bounding box is measured — 4
#: columns ending 7 px short of the item's right edge, over rows 8..14 — and the
#: triangle *within* it is inferred from that box rather than read pixel by pixel,
#: which is the one thing in this block softer than the rest.
POPUP_ARROW_W = 4
POPUP_ARROW_ROWS = (8, 14)
POPUP_ARROW_RIGHT_INSET = 7


# --------------------------------------------------------------------------
# The scrolled popup — taller than the monitor (#24)
# --------------------------------------------------------------------------
#: What the client inset becomes, top and bottom, once Windows has to scroll: **20**
#: where `POPUP_CLIENT_INSET` is 3, the extra 17 being the arrow band. The left and right
#: insets stay 3. Measured on Fiji's own 70-item AWT submenu and on the owner-draw probe,
#: which agreed to the pixel.
#:
#: `GetSystemMetrics(SM_CYMENU)` is also 20 on this desktop, and that is *not* treated as
#: a derivation — #19 already found `SM_CYMENU` reporting 20 for a band that is 19, so the
#: equality is a coincidence until something proves otherwise. Kept separate for the same
#: reason `POPUP_BACKGROUND` is kept separate from `BAND_BACKGROUND`.
POPUP_SCROLL_BAND = 20

#: The arrow inside a band: a solid triangle 9 px across the base and 5 rows deep, apex
#: at the band's outer end. The down arrow's base row is 7 rows into its band and the up
#: arrow's apex is 8 rows into its own — the same triangle mirrored about the pair, since
#: a 20 px band with a 5-row glyph leaves 7 above and 8 below or the other way round.
POPUP_SCROLL_ARROW_W = 9
POPUP_SCROLL_ARROW_ROWS = 5
POPUP_SCROLL_ARROW_DOWN_TOP = 7
POPUP_SCROLL_ARROW_UP_TOP = 8

#: The arrow's centre column, **window**-relative — and it does **not** move with the
#: popup's width. Measured at 25 on three popups 135, 143 and 195 px wide, the last of
#: them Fiji's own. So it is a fixed offset and not centred, which is the opposite of what
#: a scroll*bar*'s arrow does and the sort of thing one width alone would have got wrong.
POPUP_SCROLL_ARROW_CENTRE_X = 25

#: An arrow with nothing to scroll to is drawn *embossed*, with no new colour: the
#: triangle in `EMBOSS_SHADOW` over a copy of itself in `EMBOSS_HIGHLIGHT` offset by
#: `EMBOSS_OFFSET` — the identical rule `awt_MenuItem.cpp:441-447` uses for a disabled
#: label, arriving here from Windows' own menu code instead. Worth recording as a
#: finding rather than a convenience: the two surfaces were pinned from different
#: sources and land on the same three constants.


# --------------------------------------------------------------------------
# The accelerator column's *contents* (#21)
# --------------------------------------------------------------------------
# Position and contents come from different places, and only one of them is
# reachable from Windows. `DrawSelf` reads the string out of a **Java field** on the
# peer — `WMenuItemPeer.shortcutLabel` — so it is not in the `HMENU` and no Win32
# query can ever recover it. Java can, exactly: the strings below were measured by
# calling `MenuShortcut.toString()` in Fiji's own bundled JVM through `jjs`, which is
# the same technique that produced the Java2D text references and needs no Fiji
# running. Re-measurable with `tools/menupopup.py --accel`.
#
# `MenuShortcut.toString()` is
#
#     KeyEvent.getKeyModifiersText(modifiers) + "+" + KeyEvent.getKeyText(key)
#
# with `modifiers` = `Toolkit.getMenuShortcutKeyMask()` (2, i.e. CTRL, on Windows)
# plus `Event.SHIFT_MASK` when the shortcut uses shift.
#
# **Qt cannot supply these strings, and not only because of the spelled-out names.**
# `QKeySequence::toString(NativeText)` is per-OS by design — macOS renders it with
# the Command and Shift glyphs — which ADR 0001 rules out outright, one appearance on
# every OS. So PyFiji names the keys itself, from here.
ACCEL_MODIFIER = "Ctrl"
ACCEL_MODIFIER_SHIFT = "Ctrl+Shift"
ACCEL_JOIN = "+"

#: `getKeyText` for every key ij1 can actually put in the column, and no more.
#: `Menus.convertShortcutToCode` (Menus.java:1553) accepts only `a-z`, `A-Z`, `0-9`,
#: `F1`-`F12` and the `N<x>` numeric-keypad forms — and F-keys are zeroed at
#: `Menus.java:539` before a `MenuShortcut` is ever built, so they reach the *label*
#: (the `[F1]` bracket stays on it) and never this column. Letters and digits need no
#: entry: `getKeyText` returns the character itself, upper-cased. That leaves the
#: keypad, plus one hard-coded exception.
#:
#: **`]` is the one spelled-out accelerator in the whole target application.**
#: `Menus.java:234` passes `KeyEvent.VK_CLOSE_BRACKET` for Window > Show All, and
#: `getKeyText` renders it "Close Bracket" — so Fiji draws `Ctrl+Close Bracket`, 124 px
#: of it, where Qt would draw `Ctrl+]` at 36. Nothing else can reach a punctuation key:
#: `convertShortcutToCode` returns 0 for one, so neither `IJ_Props.txt` nor a Fiji
#: plugin's `plugins.config` can introduce another, and the tree's only other
#: `new MenuShortcut` sites are in `Editor.java`, the class Fiji replaces.
#:
#: **A caution of the same class as `HIGHLIGHT`'s.** These names are not constants of
#: AWT: `getKeyText` returns `Toolkit.getProperty("AWT.closeBracket", "Close Bracket")`,
#: so they come from the `sun.awt.resources.awt` bundle and a localised JVM would
#: legitimately contradict every one of them. Pinned anyway, under ADR 0001 — the
#: target is one appearance everywhere, and the team's JVM is the one measured.
ACCEL_KEY_TEXT = {
    "]": "Close Bracket",
    "N0": "NumPad-0", "N1": "NumPad-1", "N2": "NumPad-2", "N3": "NumPad-3",
    "N4": "NumPad-4", "N5": "NumPad-5", "N6": "NumPad-6", "N7": "NumPad-7",
    "N8": "NumPad-8", "N9": "NumPad-9",
    "N/": "NumPad /", "N*": "NumPad *", "N-": "NumPad -", "N+": "NumPad +",
    "N.": "NumPad .",
}

#: Measured advances, for the same reason `LABEL_WIDTHS` is pinned: so a font or
#: hinting regression fails a test instead of quietly agreeing with itself. Java's
#: `stringWidth` at a 15 px em, which #17 established is GDI's advance too. The
#: extremes of the alphanumeric set are here rather than all 72 of them.
ACCEL_ADVANCES = {
    "Ctrl+I": 35, "Ctrl+O": 44, "Ctrl+W": 47,
    "Ctrl+Shift+I": 73, "Ctrl+Shift+W": 85,
    "Ctrl+Close Bracket": 124,
}


def accelerator_text(key, shift=False):
    """The string AWT draws in the accelerator column, from `MenuShortcut.toString()`.

    `key` is ij1's own shortcut token — a single character, or one of the `N<x>`
    keypad forms — as it appears in the bracket at the end of an `IJ_Props.txt`
    command. Case is not the shift flag here: ij1 encodes that separately, by adding
    200 to the key code (`Menus.java:1587`) and unpacking it at `Menus.java:542`.
    """
    name = ACCEL_KEY_TEXT.get(key) or key.upper()
    return (ACCEL_MODIFIER_SHIFT if shift else ACCEL_MODIFIER) + ACCEL_JOIN + name


def popup_item_width(label_advance, shortcut_advance=None):
    """What AWT asks Windows for, from `MeasureSelf` lines 567-580.

    `label_advance` is **GDI's** advance, not Java's `stringWidth`: the same call takes
    its height from Java and its width from GDI. An accelerator adds its own advance
    plus a second gutter — which is what reserves the column, since the accelerator is
    drawn `TA_RIGHT` at `textRect.right - checkWidth`.
    """
    width = label_advance + POPUP_CHECK_GUTTER
    if shortcut_advance:
        width += shortcut_advance + POPUP_CHECK_GUTTER
    return width


def popup_width_pad(separator=False):
    """What Windows adds to the widest request. Its own function because the drop-down
    style has to spell the pad out per item, and one arithmetic is easier to keep true
    than two."""
    return POPUP_WIDTH_PAD + (POPUP_SEPARATOR_WIDTH_PAD if separator else 0)


def popup_width(item_requests, separator=False):
    """The laid-out width of a whole drop-down: the widest request plus Windows' pad.

    Every item then gets that width — the measured item rects all spanned the full
    client — so this is equally the width of any one item in the popup.

    `separator` is whether the popup contains one, which is worth 22 px more (#26). Pass
    the requests of the *items* only: a separator does not ask for a width, it changes
    what the popup does with the widest request it has.

    ============================================  =======  =======  =====
    popup                                         widest   granted    pad
    ============================================  =======  =======  =====
    Fiji's 9-item ``PopupMenu``, one separator         111      147     36
    the probe's accelerator popup, one separator       206      242     36
    the probe on the same nine labels, no separator    111      125     14
    Fiji's 70-row submenu, no separator                175      189     14
    ============================================  =======  =======  =====

    The third row is the one that isolates it — the same nine labels as the first, with
    the separator taken out and nothing else changed.
    """
    return max(item_requests) + popup_width_pad(separator)


def popup_height(row_heights):
    """The height a popup asks Windows for: every row, plus the frame's two insets.

    `row_heights` is one height per row in order — `POPUP_ITEM_H` for an item,
    `POPUP_SEPARATOR_H` for a separator. Re-derives the numbers #25 predicted from item
    counts alone: `Window` (6 items, 2 separators) 180, `Plugins` (44, 2) 1168.
    """
    return sum(row_heights) + 2 * POPUP_CLIENT_INSET


def scrolled_popup_height(row_heights, screen_height):
    """The height Windows *grants*, which is `popup_height` unless it had to scroll (#24).

    `screen_height` is the **monitor's**, not the work area's — the test is against the
    monitor and a scrolled popup covers the taskbar. Measured on this 1440-tall screen
    whose work area is 1392: a 1436 px request was granted whole.

    Once the request will not fit, Windows keeps two `POPUP_SCROLL_BAND` bands for the
    arrows and fills what is left with **whole leading rows** — never a part row:

    ==================================  =========  ==========================  =======
    request                             asked for  granted window / client     rows
    ==================================  =========  ==========================  =======
    55 plain items                      1436       1436 / 1430, inset (3,3)    all 55
    51 items and 12 separators          1440       1440 / 1434, inset (3,3)    all 63
    56 plain items                      1462       1418 / 1378, inset (3,20)   53
    70 rows, a separator every fourth   1537       1432 / 1392, inset (3,20)   64
    Fiji's own 70-item submenu          1826       1418 / 1378, inset (3,20)   53
    ==================================  =========  ==========================  =======

    Three of those five earn their place. The **second** is the boundary itself and the
    only request that can settle which way it falls: 1440 px on a 1440 monitor was granted
    whole, so the test is `<=` and not `<`. The **fourth** is the one that says *rows*
    rather than *pixels* — 1392 is 16 whole 26+26+26+9 groups and the next row would have
    overflowed by 18 px, so a height-in-pixels rule of any kind gets it wrong. The
    **fifth** is rung 1: Fiji's own AWT popup, opened cross-process with
    `MN_OPENHIERARCHY` and no synthetic input, landing on the probe's numbers exactly,
    which is what says AWT contributes nothing here.

    It scrolls exactly when this returns less than `popup_height(row_heights)`, and that
    is the test `pyfiji.ui.menu` uses to decide which of two layouts it is in.
    """
    natural = popup_height(row_heights)
    if natural <= screen_height:
        return natural
    room, used = screen_height - 2 * POPUP_SCROLL_BAND, 0
    for height in row_heights:
        if used + height > room:
            break
        used += height
    return used + 2 * POPUP_SCROLL_BAND


def submenu_origin(parent, item, size, screen):
    """Where Windows puts a submenu popup, in screen coordinates (#23).

    All four rects are `(left, top, right, bottom)` with **right and bottom
    exclusive**: `parent` is the parent popup's *window* rect, `item` is the parent
    item's rect on screen, `size` is the submenu window's `(width, height)`, and
    `screen` is the rect of the monitor the parent sits on. Returns the submenu
    window's `(left, top)`.

    Stated in **client** coordinates the whole thing is one sentence: *the submenu's
    client top-left is the parent item's top-right.* The two client areas abut with
    neither gap nor overlap, and the 6 px overlap between the two *windows* is nothing
    but their two `POPUP_CLIENT_INSET` frames. Both fallbacks are that rule mirrored —
    on the axis that ran out of room, the far edge takes the item's far edge:

    ============================  ==============================================
    branch                        where it puts the popup
    ============================  ==============================================
    room both ways                client top-left = the item's top-right
    no room to the right          submenu window right = parent's client left
    no room below                 submenu client bottom = parent item's bottom
    no room above it either       submenu window bottom = the monitor's bottom
    ============================  ==============================================

    Those are four sentences and **six** branches, because the two `if`s below are
    independent — so the specimen count belongs to the product and not to the list. Distinct
    Fiji submenus per cell, over eight measured rounds:

    ===========  =======  =====  ================
    x arm        `down`   `up`   `monitor-bottom`
    ===========  =======  =====  ================
    `right`           84     12                 4
    `flip-left`       32      6                 2
    ===========  =======  =====  ================

    The **monitor-bottom** column was added by
    [#24](https://github.com/aseeber/PyFiji/issues/24) — named rather than called "the third
    row", which was already one out and is ambiguous now there are two tables — and it is not an
    edge case: it is where `File ▸ Import` lands. #23's cases never reached it,
    so this function used to return a position off the top of the monitor and
    `pyfiji.ui.menu` declined rather than use it — correct by accident, because Qt's own
    answer happens to be the same pixel. Measured twice, both on the mirror failing:
    a 53-item submenu (1384 px, which *fits* a 1440 monitor) whose parent item bottom was
    at y=347 went to y=**56**, and Fiji's own 70-item submenu, clamped to 1418, went to
    y=**22**. Both are `screen[3] - height`.

    **That matrix is what [#111](https://github.com/aseeber/PyFiji/issues/111) and
    [#112](https://github.com/aseeber/PyFiji/issues/112) between them measured: 852 submenu
    origins over eight rounds, every one of them where this function says.** #111 held the rule
    to the 210 origins the two committed references already carried; #112 moved the frame to
    six solved positions in one launch and took 642 more. So the rows above stopped being cases
    and became branches with specimen counts — the monitor-bottom clamp has six now, against
    #24's two. `python tools/menutree.py --origins` is the sweep, and it needs no Fiji.

    **The bottom row's two right-hand cells were empty until the frame was parked**, because
    nothing in Fiji's tree at one position runs out of room to the right *and* below at once. That
    they were worth a launch rather than an assumption is `dropdown_origin`'s doing: its third
    branch turned out to move *both* coordinates
    ([#108](https://github.com/aseeber/PyFiji/issues/108)) — a rule that looked like two
    independent axes right up to the case that needed both. This one is not like that. Each axis
    takes its own fallback and nothing else happens, which is a reading rather than the shape of
    the code. Note the rows are not a partition now that they are filled: the six `flip-left+up`
    and two `flip-left+monitor-bottom` submenus are 39 distinct popups rather than 40, because
    `Help ▸ Examples ▸ JavaScript` reaches both, at different parks.

    **All three comparisons are settled by specimens that land exactly on the boundary**, which
    is what the parks bought and #111 could not: running each of them loosened over all 852
    readings, `x + width >= screen[2]` is killed by **8** submenus whose right edge lands on
    2560 (Windows keeps them where the main rule put them), `y + height >= screen[3]` by
    `Plugins ▸ Labkit ▸ Macro Recordable` in six rounds, and `y <= screen[1]` by **4** whose
    mirror lands exactly on the monitor's top (Windows keeps the mirror rather than clamping).
    `Help ▸ Examples ▸ JavaScript` parked at 1609,539 settles two of the three at once, at
    (2382, 0). `docs/wayfinder/menu-geometry.md` §6c and §6d.

    **And the two `flip-left` cells are now read against a shown `QMenu` as well as against
    Windows** ([#115](https://github.com/aseeber/PyFiji/issues/115)), which is a different
    question and answers it in two directions. `tools/qt_origins.py` parks PyFiji's own window
    — a method call, since the subject is our own process — and reads where Qt actually put
    each popup. All of them landed here. But **Qt's horizontal mirror is this rule's pixel
    exactly**, on all 178 `flip-left` readings, so that arm cannot witness the placement at
    all; what does is `flip-left`+`up`, where Qt goes to the bottom of the *screen* and this
    goes to the bottom of the *item* — 13 readings over nine distinct submenus, 26 to 603 px
    apart, every window on this rule's answer. And `flip-left`+`monitor-bottom` is the
    suspicion two paragraphs up confirmed: six readings over four submenus where Qt wants the
    identical pixel on **both** axes, so PyFiji would be right there with no rule of ours.

    **The horizontal `>` is worth 369 px, and that is what the boundary specimens bought.**
    `Image ▸ Video Editing` at one park is 151 px wide with its parent item's right at 2412,
    so this rule puts it at 2409 with its right edge exactly on the monitor's — and Qt mirrors
    it, to 2040. The eight Fiji submenus landing on 2560 said which way Windows goes; this says
    what a `>=` would cost on screen.

    Note the horizontal test is against the **monitor**, not the desktop: measured at
    x=2380 on a 2560-wide primary screen with a second screen continuing to 5120,
    Windows flipped rather than spilling across the boundary.

    AWT contributes nothing here, which is why this is Windows' rule and not AWT's:
    `AwtMenu::AddItem` (awt_Menu.cpp:238-243) sets `MF_POPUP | MF_OWNERDRAW` and **no
    position flags**, so an `MF_POPUP` item's child window is placed entirely by
    Windows' own menu code. Confirmed rather than assumed — `tools/menupopup.py
    --submenu` opens the submenu of Fiji's *own* AWT popup, cross-process and with no
    synthetic input, and gets these numbers from the real application.

    **The rule holds at any height, including a clamped one.** When the submenu is taller
    than the monitor Windows shortens it — see `scrolled_popup_height` — and then places
    *that* height by this same rule, landing on the third row above. So nothing here
    changes for a scrolling popup; only the `size` it is given does.
    """
    width, height = size
    x = item[2] - POPUP_CLIENT_INSET
    if x + width > screen[2]:
        x = parent[0] + POPUP_CLIENT_INSET - width
    y = item[1] - POPUP_CLIENT_INSET
    if y + height > screen[3]:
        y = item[3] + POPUP_CLIENT_INSET - height
        if y < screen[1]:
            y = screen[3] - height
    return x, y


def dropdown_origin(item, size, screen):
    """Where Windows puts a menu-bar drop-down, in screen coordinates (#25).

    `item` is the menu-bar item's rect on screen, `size` is the drop-down window's
    `(width, height)`, and `screen` is the rect of the monitor it lands on; all rects
    are `(left, top, right, bottom)` with **right and bottom exclusive**. Returns the
    drop-down window's `(left, top)`.

    In one sentence, and stated in **window** coordinates: *the drop-down's window
    top-left is the bar item's bottom-left.* The fallbacks take the axis that ran out —
    except the last, which gives up on the axis it cannot have and moves on the other:

    ============================  ==================================================
    won't fit on the monitor      x clamped into it, at either edge
    won't fit below the item      window bottom = the item's **top**
    won't fit above it either     window bottom = the monitor's bottom, **and**
                                  window left = the item's **right** -- or, when *that*
                                  overruns the monitor, window **right** = the item's
                                  left
    ============================  ==================================================

    That third row is [#108](https://github.com/aseeber/PyFiji/issues/108)'s and it is the
    only one that moves *both* coordinates: with nowhere above or below to hang the
    drop-down, Windows stops trying to keep it under its item and instead slides it clear
    of the item sideways, so the shift is exactly the bar item's own width.

    **And it is the only one that absorbs a horizontal overrun by MIRRORING rather than
    clamping** ([#114](https://github.com/aseeber/PyFiji/issues/114)). Measured, after four
    tickets of standing on symmetry with the first row and being wrong: a clicked `Plugins`
    whose slid position would want x=2375 on a 2560-wide monitor lands at **2097**, its
    right edge exactly on the item's left, not at the 2344 a clamp would give. So the
    sideways move has two sides and takes whichever fits, which is what `rcExclude` does
    everywhere else in Windows. The other two branches clamp at the same park and in the
    same reading -- `Window` overran by 63 px hanging *below* its item and went to
    2560 - 248, `Help` the same *above* its item -- so this is a property of the branch and
    not of the desktop.

    **This is not `submenu_origin` rotated, and the difference is the frame of
    reference.** A submenu is stated in *client* coordinates because its client abuts
    its parent item, which makes the two *windows* overlap by their two
    `POPUP_CLIENT_INSET` frames. Here the *windows* abut instead: the drop-down's window
    top lands on the 1 px border row under the band, so its client starts
    `POPUP_CLIENT_INSET` clear of the band rather than touching it. Same shape of rule,
    one inset apart, and neither can be derived from the other.

    **`item` is the 19 px band row and not the 20 px footprint**, which is the whole of
    Qt's vertical error: `QMenuBarPrivate::popupAction` (qmenubar.cpp:286) offsets from
    `actionRect.bottomLeft()`, and a `QMenuBar` action rect includes the border row that
    `BAND_HEIGHT` excludes — so Qt lands one pixel low. `FOOTPRINT_H` is what the bar
    costs a window; `BAND_HEIGHT` is what a drop-down hangs off.

    MEASURED on **Fiji's own menu bar**, first by a human click: `AwtMenu::AddItem`
    (awt_Menu.cpp:233-242) passes `(LPCTSTR) this` — the peer pointer — as `lpNewItem`
    under `MF_OWNERDRAW`, so no Fiji menu item carries a string in the `HMENU` and there
    is no mnemonic for `SC_KEYMENU` to match — **which is true and does not mean what four
    tickets took it to mean**, since `SC_KEYMENU` needs a mnemonic only when given one. With
    Fiji parked low on the screen, one click gave two branches at once, and each drop-down's
    height was predicted exactly from its item count alone. All eight of Fiji's drop-downs land on this rule; the three
    that name a distinct branch are:

    ============  ===========================  ===========================  ============
    clicked       bar item                     drop-down window             branch
    ============  ===========================  ===========================  ============
    ``Window``    ``(1886,1168)-(1953,1187)``  ``(1886,1187)-(2134,1367)``   below
    ``Plugins``   ``(1824,1168)-(1886,1187)``  ``(1824,0)-(2040,1168)``      above
    ``Plugins``   ``(1824,1168)-(1886,1187)``  ``(1886,246)-(2102,1440)``    **neither**
    ============  ===========================  ===========================  ============

    The same menu twice, one row apart: at 46 rows and 1168 px it fitted above (#25), and
    the 47th row the install added (#105) took it to 1194 px, which fits neither the
    1168 px above the band nor the 253 px below. It is the **only** drop-down in this tree
    that reaches the third branch, and the sentence that used to end this docstring —
    *"Fiji's tallest is `Plugins` at 46 rows and 1168 px, which fits a 1440-tall screen
    whole"* — is why the branch went four tickets without a specimen.

    **Both clamps are Fiji's own**, and used to be `--dropdown-probe`'s because reaching
    them needs the bar within a drop-down's width of a monitor edge. Driving the frame from
    outside with `SetWindowPos` reaches both in one launch: `File` and `Edit` with their bar
    items at a **negative** x both land at x=0, and `Help` — item at 2456, drop-down 210
    wide, so wanting 2666 on a 2560-wide monitor — lands at 2350. Note they are against the
    **monitor** and not the desktop, as `submenu_origin`'s are.

    **The third branch never reaches that clamp at all, and on this monitor it cannot**
    (#114). Its own fallback fires first, and both sides can only fail together when
    `2 * width + item_width > monitor_width` -- 494 against 2560 for `Plugins`, so the
    expression's ends are unreachable in this branch by arithmetic rather than by nobody
    having looked. The clamp stays in the code because it is one expression serving three
    branches and the other two are measured at both ends.

    **How the branch was measured, since the message route cannot reach it.** The sideways
    move is the **mouse's** (below), so the keyboard route that can reach these parks never
    slides and has nothing to fall back from -- posing the question needs a *clicked*
    drop-down whose slid position would overrun the monitor, which is a person at a
    particular park. #112's method supplied the park: the bar items translate with the frame,
    so `park_frame` makes it arithmetic. `menupopup.py --dropdown-park` is the instrument and
    `menubar-fiji-dropdown-clicked-park.tsv` the reading -- three parks in one launch, one
    click each, and **no single park could have answered it**. `clamped` and `slid` agree
    wherever the slide fits, `flipped` and the mirror agree wherever it does not, and the
    two readings of *this function's own `>`* agree everywhere but one pixel. Three parks
    leave exactly one rule standing for every one of the six candidates, which is why the
    round reports an intersection rather than a verdict per park:

    ==================  ================================  ==========================
    park                clicked `Plugins` landed at       leaves standing
    ==================  ================================  ==========================
    ``(1552,1137)``     2097 → no: **1886**, item right    clamped, slid, both mirrors
    ``(2041,1137)``     **2097**, item left less width     flipped, both mirrors
    ``(2010,1137)``     **2344**, slid, fits exactly       clamped, slid, mirror ``>``
    ==================  ================================  ==========================

    The first park is the one `menu-geometry-bar.tsv` was clicked at, so it is the control:
    reproducing 1886 says the sweep measured the desktop #73 did. The third is the boundary
    the answer created -- with the slid right edge landing exactly on the monitor's, a `>`
    slides and a `>=` mirrors, 278 px apart -- so the comparison two lines above is
    **measured** rather than assumed, which is what #111 left open in `submenu_origin` and
    #112 had to spend a ticket closing.

    Two limits, stated because the reading cannot carry them. The frame's right end
    overhangs a second screen at both of the outer parks, and what says Windows still
    measured against the *primary* monitor is `Window` and `Help` clamping to
    `2560 - width` in the same round. And a clamp to the **work area** is not separable from
    a clamp to the monitor here, because the two share their right edge on this desktop --
    the `y` does separate them, landing on the monitor's 246 and not the work area's 198.

    **The below branch's `<=` is measured, eight times.** The above branch's `>=` always
    was: Fiji's 46-row `Plugins` had `item[1] - height` come to exactly 0 on a monitor whose
    top is 0, and it flipped above rather than falling through, which is the row
    `(1824,0)-(2040,1168)`. This one had no specimen for four tickets and rested on symmetry
    with it — which is why a mutation pass found it the one surviving change to this
    function. Parking makes it arithmetic rather than a search: a drop-down `h` tall has its
    bottom on the monitor's bottom when the frame sits at
    `screen[3] - h - BAND_HEIGHT - off_y`. All eight of Fiji's menus were parked there in
    turn and all eight hung **below** their item. A `<` would have flipped every one above.

    **The rule holds at any height, including a clamped one**, and needed no change for
    it: the third row above is already where a drop-down too tall for the monitor goes.
    Confirmed against the probe at 60 and 200 items, both clamped to 1418 px and both
    placed at the bar item's left edge and the monitor's bottom whatever the bar's own
    y was. What a scrolling drop-down changes is the `size` it is handed — see
    `scrolled_popup_height`.

    **A MENU BAR OF OUR OWN IS PLACED DIFFERENTLY IN THAT THIRD BRANCH, AND THAT IS A
    MEASUREMENT RATHER THAN A DOUBT** (#108). `tools/menupopup.py --dropdown-sweep` builds
    an owner-draw bar carrying *this* item rect and *this* 1194 px drop-down, and its
    drop-down keeps the item's **left** edge and covers the item. Ten menu-bar cases say
    what that does not depend on: not the `HMENU`'s shape (row count, separator positions,
    item widths, which bar item), not how the item is created (`MF_POPUP`-then-owner-draw *and*
    `AwtMenu::AddItem`'s one-step `MF_OWNERDRAW | MF_POPUP`), not the height the bar item
    asks for, and not the gesture — a real `SendInput` click lands where `SC_KEYMENU` does.
    The process's DPI awareness matches Fiji's (both unaware) and `SM_MENUDROPALIGNMENT`
    is 0.

    What *does* name the move is Windows' own positioner, driven with no menu bar at all:
    `TrackPopupMenuEx` handed the bar item as `TPMPARAMS.rcExclude` puts the same popup at
    **1886**, and the same call with no exclude rect puts it at **1824**. So the exclusion
    is what slides it, with a control to say so, and Fiji's 1886 is Windows' ordinary "keep
    clear of the excluded rectangle" rather than an oddity.

    Be exact about how far that carries, because it is less than it looks. That call
    excludes *always*: handed a popup that fits above it slides right anyway, where Fiji's
    menu bar keeps the item's left edge — so the two agree on one branch of two. And its
    `y` is the **work area's** where a drop-down's is the **monitor's**, 48 px apart here.
    It says what the sideways move is, not when Windows chooses to make it.

    **AND THE THING THAT DECIDES IT IS THE GESTURE, WHICH IS FIJI'S OWN READING TWICE
    OVER.** #108's second pass opened all eight drop-downs *by message* — `SC_KEYMENU` with
    `wParam == 0` enters the bar's tracking mode with no mnemonic to match, and the keyboard
    walks from there, cross-process, with nobody touching the mouse. Eighteen of its 24 rows
    land on this rule. The six that do not are every one of them the third branch, and they
    take the item's **left** edge:

    ==============  =============================  ==============  ================
    opened by       `Plugins` item (1824,…,1886,…)  lands at        edge
    ==============  =============================  ==============  ================
    a finger (#73)  216x1194, fits neither         ``(1886, 246)``  the item's right
    a message        216x1194, fits neither         ``(1824, 246)``  the item's left
    ==============  =============================  ==============  ================

    Same install, same park, same item rect, same drop-down. So the sideways move is what a
    **mouse-opened** drop-down does, which is exactly what `rcExclude` is for — it keeps a
    popup clear of the thing that was clicked, and a keyboard-opened menu has nothing to keep
    clear of. `Analyze` (190x778, parked into the branch) is the second specimen and agrees,
    so this is a property of the branch under a gesture rather than of the one menu.

    **The rule does not change, and the reason is scope.** A click is map #64's door and
    keyboard dispatch is on its Out-of-scope list, so all eight *clicked* drop-downs landing
    on the rule is the fidelity that matters. What this does retire is the older framing of
    the owner-draw probe as the odd one out: its thirteen cases were every one of them
    keyboard-opened, and they agree with Fiji's keyboard reading exactly. The disagreement
    `test_where_a_menu_bar_of_our_own_and_awts_disagree` pins is real and its *name* is now
    one word wrong — it is where a keyboard-opened drop-down and a clicked one disagree.
    Which leaves open only why our own bar takes the left edge under a real `SendInput`
    click too; `docs/wayfinder/menu-geometry.md` §2b is the list and §2a the numbers.

    **The mirror is the same reading twice over, which is what makes it the branch's rather
    than the park's.** `rcExclude`'s documented shape is *try one side of the excluded
    rectangle, else the other side, else ignore the exclusion*, and #108 had already shown
    `TrackPopupMenuEx` with the bar item as the exclude rect reproducing the slide exactly.
    So the third arm was predicted by the positioner this branch was already attributed to,
    and then found. What the reading rules out is the third rung: Windows does **not** drop
    the exclusion and cover the item, which is `ignored` in
    `menupopup.THIRD_BRANCH_HYPOTHESES` and is 216 px from what happened.

    **And the third branch is the one arm of PyFiji's placement that cannot be wrong**
    ([#115](https://github.com/aseeber/PyFiji/issues/115)). Reading a shown `QMenu` — 56
    drop-downs of PyFiji's own tree over seven parks — puts Qt one pixel **low** in the two
    ordinary branches, 53 readings of it, which is `QMenuBarPrivate::popupAction` offsetting
    from the 20 px footprint where this offsets from the 19 px band. In the third branch Qt
    wants the *identical* pixel on both axes, three readings over two distinct menus: it
    shifts sideways by `actionWidth` (`qmenubar.cpp:309-325`) exactly as this slides to the
    item's right, mirrors when that overruns exactly as this does, and pins to the monitor's
    bottom (`qmenu.cpp:2494-2498`). So the branch that cost #108 and #114 a launch each to
    measure against Windows is the branch where PyFiji would land right with no rule at all —
    worth knowing in that order, because it is the arms that look risky that get the tickets.

    The other seven drop-downs are exact too, measured on Fiji's own bar over all 1053
    menu-bar leaves rather than the four this rule was fitted to.
    """
    width, height = size
    if item[3] + height <= screen[3]:
        x, y = item[0], item[3]
    elif item[1] - height >= screen[1]:
        x, y = item[0], item[1] - height
    else:
        # Nowhere to hang it, so Windows moves it clear of the item sideways instead of
        # covering it: the drop-down's window left takes the item's *right*, and when that
        # would run off the monitor it takes the item's *left* less the width -- the other
        # side of the same exclusion, rather than the clamp the other two branches take.
        x, y = item[2], screen[3] - height
        if x + width > screen[2]:
            x = item[0] - width
    return max(min(x, screen[2] - width), screen[0]), y


def cursor_popup_origin(point, size, screen):
    """Where Windows puts a popup raised **at a point**, in screen coordinates (#72).

    The third placement rule, and the image canvas's:
    `ImageCanvas.handlePopupMenu` ends in `popup.show(this, sx, sy)`
    (`ImageCanvas.java:1333`) with the point in the canvas's own coordinates, which AWT
    turns into a screen point. `point` is that screen point, `size` is the popup window's
    `(width, height)`, `screen` is the monitor it lands on as
    `(left, top, right, bottom)` with right and bottom **exclusive**. Returns the popup
    window's `(left, top)`.

    In one sentence, stated in **window** coordinates like `dropdown_origin` and unlike
    `submenu_origin`: *the popup's window top-left is the point.* The two axes then run
    out differently, which is the finding rather than a detail:

    ==========================  ====================================================
    won't fit to the right      x **clamped** into the monitor: ``right = screen right``
    won't fit below the point   y **flipped**: ``bottom = the point`` — not the monitor's
    ==========================  ====================================================

    So the horizontal overrun is absorbed by sliding the popup and the vertical one by
    mirroring it about the point, where `dropdown_origin` mirrors about the *item* and
    falls back to the monitor's bottom. Getting these the same way round is the easy
    mistake: a clamp and a flip are indistinguishable until the popup is bigger than the
    gap, and only the corner case separates them.

    MEASURED on **Fiji's own popup**, four launches, `tools/menupopup.py --origin`
    against `tools/menupopup_fiji.js`; the rows are `docs/wayfinder/menupopup-origin.tsv`
    and the popup is 153x223 on a 2560x1440 monitor throughout:

    ==========  =================  =================  ==========================
    case        asked for          window landed at   what it pins
    ==========  =================  =================  ==========================
    interior    ``1752,150``       ``1752,150``       delta 0,0
    interior    ``821,470``        ``821,470``        again, other quadrant, ``at`` negative
    ``edge``    ``2540,1420``      ``2407,1197``      x clamp (2560-153), y flip (1420-223)
    ``corner``  ``-8,8``           ``0,8``            x clamp at the other edge; y untouched
    ==========  =================  =================  ==========================

    **The second interior point is what makes the first a rule.** One delta of 0,0 could
    be a coincidence of that point; two, in different quadrants, with the *second* asking
    through a **negative** component-relative x (`at = -731,470` on a frame at x=1552),
    also settles that AWT's conversion is a plain addition rather than anything clamped to
    the origin component's own bounds. That matters here because the canvas is small and
    ij1 hands `handlePopupMenu` a point inside it either way.

    **What is deliberately not claimed.** The y flip is one witness, not a boundary — no
    launch pinned whether the test is `<=` or `<` at the exact monitor edge, so the
    comparison below is written with the same exclusive convention as the other two rules
    rather than measured. And *neither* fits — a popup with no room below the point and
    none above it — is **unreachable on this desktop**: it needs `point - height` above
    the monitor top *and* `point + height` below its bottom, i.e. a popup taller than the
    monitor, which `scrolled_popup_height` has already clamped away by the time this runs.
    Left as the computed value rather than given an invented fallback.
    """
    width, height = size
    x, y = point
    x = max(min(x, screen[2] - width), screen[0])
    if y + height > screen[3]:
        y = y - height
    return x, y
