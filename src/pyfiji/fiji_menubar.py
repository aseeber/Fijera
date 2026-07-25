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
So this is not readable from ij1's source at any depth, and it is the one surface
of the main window that can never have reference pixels.

Win32 does report it. `GetMenu(hwnd)` on Fiji's frame returns the `HMENU`, and
`GetMenuItemRect` gives each top-level item's laid-out rectangle:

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

What was **not** measured, and so is not claimed here: the horizontal *offset* of
the first item within the frame (the probe read it at client x=0, but the frame's
non-client border makes that a derived rather than a directly comparable number),
and anything about the drop-down menus, which are separate native popups.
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

#: The menu band's height. Note this is *non-client* on Windows, so it is not part
#: of Fiji's 609x57 client area — the client area is the toolbar (31) plus the
#: status panel (26). PyFiji draws its own menu bar inside the window and currently
#: makes the row 21 px; closing that 2 px is
#: https://github.com/aseeber/PyFiji/issues/19.
BAND_HEIGHT = 19

#: Fiji's client area, for the record: toolbar + status panel, menu bar excluded.
CLIENT_SIZE = (609, 57)
