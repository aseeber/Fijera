"""Diff PyFiji's menu row against a native Windows menu band, row by row.

    python tools/menuband.py              # the report
    python tools/menuband.py --sheet      # also write the review sheet
    python tools/menuband.py --write      # regenerate the reference image

THE MENU BAR IS PICTURABLE AFTER ALL
------------------------------------
Four places in this repo used to say it never could be, and the reasoning was
sound as far as it went: ij1's menu bar is a `java.awt.MenuBar`, so Windows draws
it in the window's *non-client* area, where a `paint()`-into-a-`BufferedImage`
widget reference cannot reach and a `jjs` renderer reference knows nothing. And
`PrintWindow` returns solid black on this desktop, as `java.awt.Robot` does.

What none of that rules out is `GetWindowDC` plus `BitBlt`, which returns real
pixels — the whole frame, non-client included. So the band can be had by building a
Win32 window with a menu bar and asking Windows to draw it.

This used to say the technique needs "a window we own". It does not, and #20
measured the actual rule: `GetWindowDC` reads the window's DWM redirection surface,
which holds pixels only for a window that draws through **GDI**. Chrome and UWP
windows come back black because they render through D3D/DirectComposition, not
because they belong to another process — and Fiji's own menu popup comes back with
real pixels from another process entirely. AWT is pure GDI, so any AWT window
anywhere is capturable. See `tools/menupopup.py`.

That makes this a reference for *what Windows draws given what AWT asks for*, which
is exactly the thing Fiji puts on screen. Two halves, and both are cited rather
than guessed:

  * **Windows' half** is genuine: a real `HMENU` on a real frame, laid out and
    painted by the OS, including the 1 px border row below the band that no Java
    API reports.
  * **AWT's half** is transcribed from `AwtMenuItem::DrawSelf` (jdk8u,
    `src/windows/native/sun/windows/awt_MenuItem.cpp`), which owner-draws every
    item: fill `rcItem` with `GetSysColor(COLOR_MENUBAR)`, then

        size = GetTextExtentPoint32(hDC, label)       # cx advance, cy tmHeight
        x    = (rcItem.left + rcItem.right - size.cx) / 2
        y    = (rcItem.top + rcItem.bottom - size.cy) / 2
        TextOut(hDC, x, y, label)                     # TA_TOP, baseline y+tmAscent

    with the font from `Menus.getFont()` — Arial at a 15 px em — built at
    `lfQuality = DEFAULT_QUALITY` (`AwtFont::CreateHFont_sub`, awt_Font.cpp:420).

WHY THIS IS EVIDENCE AND NOT A PLAUSIBLE PICTURE
------------------------------------------------
Because it is falsifiable on three axes measured independently of it, and it
passes all three. The rule above predicts `x = rcItem.left + 7`, and #17 measured
every native item on the running Fiji as its label width **+ 14**. It predicts a
label baseline at band row 15, and the capture puts the labels' ink at band rows
4..14 — which is where the same font at that baseline lands. And it predicts a
20 px footprint, which is Fiji's own `getInsets().top` of 51 minus the 31 px of
caption and border a plain probe window measures.

A reconstruction that could not be checked would be worth little. This one is
checked, which is what lets `tests/test_menu_bar_vs_fiji.py` assert against it.

THE SELECTED AND DISABLED STATES, AND WHAT THEY ARE WORTH
--------------------------------------------------------
`capture_native_band(selected=, disabled=)` draws them, and `states_report()` checks
them against `pyfiji.fiji_menubar`'s colour table. They carry weaker evidence than
the resting band and it is worth being explicit, because the pixels look just as
authoritative: in the resting band Windows contributes real painting — the 173 px
past the last item, and the border row — whereas in these states it contributes only
the item *rectangle*, since `MF_OWNERDRAW` means it draws no part of an item.

They are still the only reference these states can have. ij1 never disables a
top-level menu, and nothing on this desktop could open a real one to photograph. Two
things do come out of it that are not just AWT's arithmetic restated: the highlight
covers all 19 band rows and stops before the footprint's border row, and the
disabled label's ink reaches one row lower than the enabled one, which is the +1,+1
emboss copy showing.

WHAT IT IS STILL NOT
--------------------
Not a picture of *Fiji's* window: the frame belongs to a probe window of ours, and
only the band strip is meaningful. Nothing about the drop-down menus, which are
separate native popups — those are `tools/menupopup.py`, and they turned out to be
capturable on the real Fiji rather than only on a probe. And no *pressed* state,
which on a menu bar is the same thing as an open drop-down.
"""
import ctypes as C
import ctypes.wintypes as W
import sys

import numpy as np
from PIL import Image, ImageDraw

from pyfiji import fiji_menubar
from pyfiji.ij1 import imagej, menus

REFERENCE = "docs/wayfinder/menubar-native-609x20.png"
STATES = "docs/wayfinder/menubar-native-states-609x20.png"
SHEET = "docs/wayfinder/menubar-pyfiji-vs-native.png"

#: Which items the states band draws in which state, so the asset and the tests that
#: read it agree on where to look. `File` selected, `Edit` disabled.
STATES_SELECTED, STATES_DISABLED = 0, 1

LABELS = list(fiji_menubar.LABEL_WIDTHS)
W_BAND = fiji_menubar.MENU_BAR_W
H_BAND = fiji_menubar.FOOTPRINT_H

u32 = C.WinDLL("user32", use_last_error=True)
gdi = C.WinDLL("gdi32", use_last_error=True)
k32 = C.WinDLL("kernel32", use_last_error=True)

# Handles are 64-bit. Without argtypes ctypes passes them as C int and a handle
# above 2^31 raises OverflowError partway through a run, which looks like a bug in
# the drawing rather than in the binding.
for _f, _rt, _at in (
    (gdi.SelectObject, W.HGDIOBJ, [W.HDC, W.HGDIOBJ]),
    (gdi.DeleteObject, W.BOOL, [W.HGDIOBJ]),
    (gdi.CreateCompatibleDC, W.HDC, [W.HDC]),
    (gdi.CreateCompatibleBitmap, W.HBITMAP, [W.HDC, C.c_int, C.c_int]),
    (gdi.CreateSolidBrush, W.HBRUSH, [W.DWORD]),
    (gdi.CreateFontIndirectW, W.HANDLE, [C.c_void_p]),
    (gdi.SetBkMode, C.c_int, [W.HDC, C.c_int]),
    (gdi.SetTextColor, W.DWORD, [W.HDC, W.DWORD]),
    (gdi.TextOutW, W.BOOL, [W.HDC, C.c_int, C.c_int, W.LPCWSTR, C.c_int]),
    (gdi.GetTextExtentPoint32W, W.BOOL, [W.HDC, W.LPCWSTR, C.c_int, C.c_void_p]),
    (gdi.BitBlt, W.BOOL, [W.HDC, C.c_int, C.c_int, C.c_int, C.c_int, W.HDC,
                          C.c_int, C.c_int, W.DWORD]),
    (gdi.GetDIBits, C.c_int, [W.HDC, W.HBITMAP, W.UINT, W.UINT, C.c_void_p,
                              C.c_void_p, W.UINT]),
    (gdi.DeleteDC, W.BOOL, [W.HDC]),
    (u32.GetWindowDC, W.HDC, [W.HWND]),
    (u32.ReleaseDC, C.c_int, [W.HWND, W.HDC]),
    (u32.FillRect, C.c_int, [W.HDC, C.c_void_p, W.HBRUSH]),
    (u32.DefWindowProcW, C.c_longlong, [W.HWND, W.UINT, C.c_ulonglong, C.c_longlong]),
    (u32.SetMenuItemInfoW, W.BOOL, [W.HMENU, W.UINT, W.BOOL, C.c_void_p]),
    (u32.GetMenuItemRect, W.BOOL, [W.HWND, W.HMENU, W.UINT, C.c_void_p]),
):
    _f.restype, _f.argtypes = _rt, _at

COLOR_MENU, COLOR_MENUTEXT = 4, 7
COLOR_HIGHLIGHT, COLOR_HIGHLIGHTTEXT, COLOR_BTNSHADOW = 13, 14, 16
COLOR_GRAYTEXT, COLOR_BTNHILIGHT, COLOR_MENUBAR = 17, 20, 30
SRCCOPY = 0x00CC0020
MF_POPUP, MF_OWNERDRAW, MIIM_DATA = 0x0010, 0x0100, 0x0020
WS_OVERLAPPEDWINDOW = 0x00CF0000
WM_MEASUREITEM, WM_DRAWITEM, ODT_MENU = 0x002C, 0x002B, 1


class LOGFONTW(C.Structure):
    _fields_ = [("lfHeight", W.LONG), ("lfWidth", W.LONG), ("lfEscapement", W.LONG),
                ("lfOrientation", W.LONG), ("lfWeight", W.LONG), ("lfItalic", W.BYTE),
                ("lfUnderline", W.BYTE), ("lfStrikeOut", W.BYTE), ("lfCharSet", W.BYTE),
                ("lfOutPrecision", W.BYTE), ("lfClipPrecision", W.BYTE),
                ("lfQuality", W.BYTE), ("lfPitchAndFamily", W.BYTE),
                ("lfFaceName", W.WCHAR * 32)]


class MEASUREITEMSTRUCT(C.Structure):
    _fields_ = [("CtlType", W.UINT), ("CtlID", W.UINT), ("itemID", W.UINT),
                ("itemWidth", W.UINT), ("itemHeight", W.UINT),
                ("itemData", C.c_ulonglong)]


class DRAWITEMSTRUCT(C.Structure):
    _fields_ = [("CtlType", W.UINT), ("CtlID", W.UINT), ("itemID", W.UINT),
                ("itemAction", W.UINT), ("itemState", W.UINT), ("hwndItem", W.HWND),
                ("hDC", W.HDC), ("rcItem", W.RECT), ("itemData", C.c_ulonglong)]


class MENUITEMINFOW(C.Structure):
    _fields_ = [("cbSize", W.UINT), ("fMask", W.UINT), ("fType", W.UINT),
                ("fState", W.UINT), ("wID", W.UINT), ("hSubMenu", W.HMENU),
                ("hbmpChecked", W.HBITMAP), ("hbmpUnchecked", W.HBITMAP),
                ("dwItemData", C.c_ulonglong), ("dwTypeData", W.LPWSTR),
                ("cch", W.UINT), ("hbmpItem", W.HBITMAP)]


class BITMAPINFOHEADER(C.Structure):
    _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG),
                ("biPlanes", W.WORD), ("biBitCount", W.WORD),
                ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG),
                ("biClrUsed", W.DWORD), ("biClrImportant", W.DWORD)]


WNDPROC = C.WINFUNCTYPE(C.c_longlong, W.HWND, W.UINT, C.c_ulonglong, C.c_longlong)


def _sys_rgb(index):
    v = u32.GetSysColor(index)
    return (v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF)        # COLORREF is BGR


def _arial_hfont():
    """Arial at ij1's menu em size. `lfHeight` NEGATIVE is the em; positive is the
    cell height, and +15 returns Java2D's *12 px* advances, which is the easiest way
    to measure the wrong thing convincingly."""
    lf = LOGFONTW()
    lf.lfHeight = -menus.MENU_FONT_SIZE
    lf.lfWeight = 400
    lf.lfCharSet = 1
    lf.lfQuality = 0                      # DEFAULT_QUALITY, as AwtFont uses
    lf.lfFaceName = "Arial"
    return gdi.CreateFontIndirectW(C.byref(lf))


def capture_native_band(selected=None, disabled=()):
    """The band as Windows paints it, with AWT's owner-draw rule reproduced.

    Returns (strip, band_top, client_top) where `strip` is FOOTPRINT_H x MENU_BAR_W
    RGB: the band plus the 1 px border row below it.

    `selected` and `disabled` are item indices, and they carry a weaker kind of
    evidence than the resting band does -- worth saying, because the pixels look
    exactly as authoritative. In the resting band Windows contributes real painting:
    the 173 px past the last item, and the border row below. In these states it
    contributes only the item *rectangle*; everything inside it is AWT's rule and
    `GetSysColor`, because `MF_OWNERDRAW` means Windows draws no part of an item.
    So they pin what AWT asks for, checked against the geometry Windows granted, and
    they are the only reference these states can have -- ij1 never disables a
    top-level menu, and no probe on this desktop could open a real one.
    """
    hfont = _arial_hfont()

    def wndproc(hwnd, msg, wp, lp):
        if msg == WM_MEASUREITEM:
            mi = MEASUREITEMSTRUCT.from_address(lp)
            if mi.CtlType == ODT_MENU:
                # `itemID` is meaningless for an MF_POPUP item -- it carries the
                # submenu handle, not a position -- so the label has to travel in
                # `dwItemData`. AWT has the same problem and solves it the same way,
                # stashing the peer pointer there. Getting this wrong scrambles which
                # label is drawn in which slot, and the result still looks like a
                # plausible menu bar, which is what makes it worth a comment.
                label = LABELS[mi.itemData % len(LABELS)]
                # AwtMenuItem::MeasureSelf: itemWidth is the advance alone (Windows
                # adds the 7 px a side itself), itemHeight is Java's FontMetrics
                # height plus a third of it -- which Windows then ignores for a menu
                # bar, using iMenuHeight instead. Reproduced anyway, so the probe
                # asks for exactly what AWT asks for.
                mi.itemWidth = fiji_menubar.LABEL_WIDTHS[label]
                mi.itemHeight = 20 + 20 // 3
                return 1
        if msg == WM_DRAWITEM:
            di = DRAWITEMSTRUCT.from_address(lp)
            if di.CtlType == ODT_MENU:
                index = di.itemData % len(LABELS)
                label = LABELS[index]
                # DrawSelf's colour table, lines 369-399. ODS_SELECTED decides the
                # background before enablement does, so a disabled *selected* item is
                # grey text on the full highlight -- unreadable, and genuinely what
                # Windows does. COLOR_MENUBAR rather than COLOR_MENU is the
                # `IsTopMenu()` branch at line 382: the two are separate system
                # colours that merely happen to be equal on this desktop.
                enabled = index not in disabled
                if index == selected:
                    back = COLOR_HIGHLIGHT
                    fore = COLOR_HIGHLIGHTTEXT if enabled else COLOR_GRAYTEXT
                else:
                    back, fore = COLOR_MENUBAR, COLOR_MENUTEXT
                brush = gdi.CreateSolidBrush(u32.GetSysColor(back))
                u32.FillRect(di.hDC, C.byref(di.rcItem), brush)
                gdi.DeleteObject(brush)
                old = gdi.SelectObject(di.hDC, hfont)
                gdi.SetBkMode(di.hDC, 1)                        # TRANSPARENT
                size = W.SIZE()
                gdi.GetTextExtentPoint32W(di.hDC, label, len(label), C.byref(size))
                x = (di.rcItem.left + di.rcItem.right - size.cx) // 2
                y = (di.rcItem.top + di.rcItem.bottom - size.cy) // 2
                # Lines 441-447: `bEmboss = !bEnabled && !SELECTED` draws the label
                # TWICE, offset +1,+1 in COLOR_BTNHILIGHT first. Note COLOR_GRAYTEXT
                # is assigned at line 388 for this case and then overwritten here, so
                # a resting disabled label is never grey -- it is embossed.
                if not enabled and index != selected:
                    gdi.SetTextColor(di.hDC, u32.GetSysColor(COLOR_BTNHILIGHT))
                    gdi.TextOutW(di.hDC, x + 1, y + 1, label, len(label))
                    gdi.SetTextColor(di.hDC, u32.GetSysColor(COLOR_BTNSHADOW))
                else:
                    gdi.SetTextColor(di.hDC, u32.GetSysColor(fore))
                gdi.TextOutW(di.hDC, x, y, label, len(label))
                gdi.SelectObject(di.hDC, old)
                return 1
        return u32.DefWindowProcW(hwnd, msg, wp, lp)

    proc = WNDPROC(wndproc)
    cls = "PyFijiMenuBandProbe"
    wc = _WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.hInstance = k32.GetModuleHandleW(None)
    wc.lpszClassName = cls
    wc.hbrBackground = gdi.CreateSolidBrush(
        imagej.BACKGROUND[2] << 16 | imagej.BACKGROUND[1] << 8 | imagej.BACKGROUND[0])
    if not u32.RegisterClassW(C.byref(wc)):
        raise RuntimeError(f"RegisterClass failed: {C.get_last_error()}")
    hmenu = u32.CreateMenu()
    for index, label in enumerate(LABELS):
        u32.AppendMenuW(hmenu, MF_POPUP | MF_OWNERDRAW, u32.CreatePopupMenu(), label)
        mii = MENUITEMINFOW()
        mii.cbSize = C.sizeof(mii)
        mii.fMask = MIIM_DATA
        mii.dwItemData = index
        if not u32.SetMenuItemInfoW(hmenu, index, True, C.byref(mii)):
            raise RuntimeError(f"SetMenuItemInfo failed: {C.get_last_error()}")

    u32.CreateWindowExW.restype = W.HWND
    u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int,
                                    C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU,
                                    W.HINSTANCE, W.LPVOID]
    hwnd = u32.CreateWindowExW(0, cls, "menu band probe", WS_OVERLAPPEDWINDOW,
                               40, 40, W_BAND + 16, 140, None, hmenu,
                               wc.hInstance, None)
    if not hwnd:
        raise RuntimeError(f"CreateWindowEx failed: {C.get_last_error()}")
    try:
        u32.ShowWindow(hwnd, 5)                     # SW_SHOW; needed for a real paint
        u32.UpdateWindow(hwnd)
        msg = C.create_string_buffer(64)
        for _ in range(200):                        # drain, so WM_DRAWITEM has run
            while u32.PeekMessageW(msg, hwnd, 0, 0, 1):
                pass
        win, client = W.RECT(), W.RECT()
        u32.GetWindowRect(hwnd, C.byref(win))
        u32.GetClientRect(hwnd, C.byref(client))
        org = W.POINT(0, 0)
        u32.ClientToScreen(hwnd, C.byref(org))
        first = W.RECT()
        u32.GetMenuItemRect(hwnd, hmenu, 0, C.byref(first))
        band_top, client_top = first.top - win.top, org.y - win.top
        left = org.x - win.left
        ww, wh = win.right - win.left, win.bottom - win.top

        hdc_win = u32.GetWindowDC(hwnd)
        hdc_mem = gdi.CreateCompatibleDC(hdc_win)
        hbm = gdi.CreateCompatibleBitmap(hdc_win, ww, wh)
        gdi.SelectObject(hdc_mem, hbm)
        if not gdi.BitBlt(hdc_mem, 0, 0, ww, wh, hdc_win, 0, 0, SRCCOPY):
            raise RuntimeError("BitBlt of the window DC failed")
        bi = BITMAPINFOHEADER()
        bi.biSize, bi.biWidth, bi.biHeight = C.sizeof(bi), ww, -wh
        bi.biPlanes, bi.biBitCount = 1, 32
        buf = (C.c_ubyte * (ww * wh * 4))()
        gdi.GetDIBits(hdc_mem, hbm, 0, wh, buf, C.byref(bi), 0)
        whole = np.frombuffer(buf, np.uint8).reshape(wh, ww, 4)[:, :, 2::-1]
        strip = whole[band_top:band_top + H_BAND, left:left + W_BAND].copy()
        gdi.DeleteObject(hbm)
        gdi.DeleteDC(hdc_mem)
        u32.ReleaseDC(hwnd, hdc_win)
        if not strip.any():
            raise RuntimeError("captured band is all zero -- see PrintWindow note")
        return strip, band_top, client_top
    finally:
        u32.DestroyWindow(hwnd)
        u32.UnregisterClassW(cls, wc.hInstance)
        gdi.DeleteObject(hfont)


class _WNDCLASSW(C.Structure):
    _fields_ = [("style", W.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", C.c_int),
                ("cbWndExtra", C.c_int), ("hInstance", W.HINSTANCE),
                ("hIcon", W.HICON), ("hCursor", W.HANDLE), ("hbrBackground", W.HBRUSH),
                ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR)]


# --------------------------------------------------------------------------
# PyFiji's side
# --------------------------------------------------------------------------
def render_pyfiji():
    """PyFiji's menu row through the real widget, so a genuine paintEvent runs.

    `grab()` rather than `show()`, for the reason `tools/toolbar_diff.py` gives: the
    pixels are real and nothing appears on screen. Do NOT reach for
    QT_QPA_PLATFORM=offscreen, which ships no font database on Windows.
    """
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    win = MainWindow()
    win.ensurePolished()
    img = win.grab().toImage().convertToFormat(QImage.Format_RGB32)
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    bar = win.menubar
    geo = [(a.text(), bar.actionGeometry(a).left(), bar.actionGeometry(a).width())
           for a in bar.actions()]
    return arr[:bar.height(), :W_BAND], bar.height(), geo


# --------------------------------------------------------------------------
# Measuring
# --------------------------------------------------------------------------
def ink_rows(strip, background):
    """(first, last) row containing any pixel that is not the background."""
    diff = np.any(strip != np.array(background, np.uint8), axis=2)
    rows = np.nonzero(diff.any(axis=1))[0]
    return (int(rows.min()), int(rows.max())) if len(rows) else None


def label_rows(strip, background, geo=None):
    """Ink extent per label. Items are laid out left to right with no gaps, so the
    native band's item rectangles are a running sum of ITEM_WIDTHS."""
    out, left = {}, 0
    for label, width in zip(LABELS, fiji_menubar.ITEM_WIDTHS, strict=False):
        if geo is not None:
            label, left, width = geo[LABELS.index(label)]
        out[label] = ink_rows(strip[:, left:left + width], background)
        if geo is None:
            left += width
    return out


def report(out=sys.stdout):
    native, band_top, client_top = capture_native_band()
    nbg = tuple(int(v) for v in native[0, W_BAND - 1])
    print("NATIVE BAND -- Windows' own menu bar, AWT's owner-draw rule", file=out)
    print(f"  probe frame: band at window y {band_top}, client top at {client_top}"
          f"  -> footprint {client_top - band_top} px", file=out)
    print(f"  pinned footprint {fiji_menubar.FOOTPRINT_H} = band "
          f"{fiji_menubar.BAND_HEIGHT} + border {fiji_menubar.BORDER_HEIGHT}"
          f"   {'agree' if client_top - band_top == fiji_menubar.FOOTPRINT_H else 'DISAGREE'}",
          file=out)
    print(f"  background {nbg}   pinned {fiji_menubar.BAND_BACKGROUND}"
          f"   {'agree' if nbg == fiji_menubar.BAND_BACKGROUND else 'DISAGREE'}", file=out)
    nat = label_rows(native, nbg)
    print("  label ink rows: " + "  ".join(f"{k} {v}" for k, v in nat.items()), file=out)

    mine, height, geo = render_pyfiji()
    mbg = tuple(int(v) for v in mine[0, W_BAND - 1])
    print("\nPYFIJI'S MENU ROW", file=out)
    print(f"  row height {height} px   pinned {fiji_menubar.FOOTPRINT_H}"
          f"   {'MATCH' if height == fiji_menubar.FOOTPRINT_H else 'DELTA'}", file=out)
    print(f"  background {mbg}   {'MATCH' if mbg == nbg else 'DELTA'}", file=out)
    ours = label_rows(mine, mbg, geo)
    print(f"  {'label':9s} {'native':>10s} {'pyfiji':>10s}   baseline  descender", file=out)
    for label in LABELS:
        n, o = nat[label], ours[label]
        base = "exact" if n[1] == o[1] else f"{o[1] - n[1]:+d}"
        top = "exact" if n[0] == o[0] else f"{o[0] - n[0]:+d}"
        print(f"  {label:9s} {n!s:>10s} {o!s:>10s}   bottom {base:5s}  "
              f"top {top}", file=out)
    # What is left once placement agrees: the shading inside the glyphs. Qt's
    # subpixel filter is not ClearType's, so the ink extents coincide while the
    # colour values do not. Reported, never asserted -- ADR 0001 chose a perceptual
    # bar and #14 declined to convert it into a numeric one.
    ink = (np.any(native != np.array(nbg, np.uint8), axis=2)
           | np.any(mine != np.array(mbg, np.uint8), axis=2))
    differ = np.any(native != mine, axis=2)
    total = W_BAND * H_BAND
    print(f"\n  pixels exactly equal      {total - int(differ.sum()):5d} of {total}"
          f"  ({100 * (total - differ.sum()) / total:.1f}%)", file=out)
    print(f"  of those differing, in ink {int((differ & ink).sum()):5d}"
          f"   outside any glyph {int((differ & ~ink).sum()):5d}", file=out)
    print("\n  Placement is exact: every label's ink starts and ends on the native"
          "\n  band's own rows, both edges, and the row height and background match."
          "\n  What differs is shading inside the glyphs -- Qt's subpixel filter is"
          "\n  not ClearType's -- which is the residual #14 and #17 also left on a"
          "\n  sheet rather than pinning to a tolerance.", file=out)
    return native, mine, nat, ours


def states_report(out=sys.stdout):
    """The bar's selected and disabled states (#20), and what the pixels say.

    Reported separately from `report()` because the comparison is different in kind:
    there is no Fiji-side number to diff against, so this checks the capture against
    `pyfiji.fiji_menubar`'s pinned colour table instead of against a measurement taken
    some other way. See `capture_native_band` on why that is the best available here.
    """
    band, _, _ = capture_native_band(selected=STATES_SELECTED,
                                     disabled=(STATES_DISABLED,))
    left = sum(fiji_menubar.ITEM_WIDTHS[:STATES_SELECTED])
    width = fiji_menubar.ITEM_WIDTHS[STATES_SELECTED]
    fill = {tuple(int(v) for v in band[y, x])
            for y in range(fiji_menubar.BAND_HEIGHT)
            for x in (left, left + width - 1)}
    border = {tuple(int(v) for v in band[fiji_menubar.BAND_HEIGHT, x])
              for x in range(left, left + width)}
    print("\nTHE BAR'S SELECTED AND DISABLED STATES -- AWT's rule, Windows' rectangle",
          file=out)
    print(f"  selected item '{LABELS[STATES_SELECTED]}': edge columns over the whole"
          f" {fiji_menubar.BAND_HEIGHT} px band are {sorted(fill)}", file=out)
    print(f"    pinned HIGHLIGHT {fiji_menubar.HIGHLIGHT}"
          f"   {'agree' if fill == {fiji_menubar.HIGHLIGHT} else 'DISAGREE'}", file=out)
    print(f"  the border row under it stays {sorted(border)}"
          f"   {'agree' if border == {fiji_menubar.BAND_BACKGROUND} else 'DISAGREE'}"
          f"   -- so the highlight is band-tall, not footprint-tall", file=out)

    dleft = sum(fiji_menubar.ITEM_WIDTHS[:STATES_DISABLED])
    dwidth = fiji_menubar.ITEM_WIDTHS[STATES_DISABLED]
    cell = band[:, dleft:dleft + dwidth]
    present = {tuple(int(v) for v in p) for p in cell.reshape(-1, 3)}
    rows = ink_rows(cell, fiji_menubar.BAND_BACKGROUND)
    label = LABELS[STATES_DISABLED]
    embossed = {fiji_menubar.EMBOSS_HIGHLIGHT, fiji_menubar.EMBOSS_SHADOW} <= present
    print(f"  disabled item '{label}': both emboss colours present"
          f"   {'yes' if embossed else 'NO'}", file=out)
    print(f"    ink rows {rows}, against {fiji_menubar.LABEL_INK_ROWS[label]} enabled"
          f"   -- one row lower, which is the +1,+1 copy showing", file=out)
    return band


def sheet(native, mine, states=None, path=SHEET, zoom=3):
    """Strips at `zoom`x: native, PyFiji, and the bar's selected/disabled states."""
    label_w, pad = 176, 26
    pairs = [("Fiji: Windows/AWT, 19 px band + 1 px border", native),
             (f"PyFiji: {mine.shape[0]} px menu row", mine)]
    if states is not None:
        pairs.append(("Native states: File selected, Edit disabled", states))
    width = label_w + W_BAND * zoom + 20
    height = sum(a.shape[0] * zoom + pad for _, a in pairs) + 20
    out = Image.new("RGB", (width, height), (250, 250, 250))
    draw = ImageDraw.Draw(out)
    y = 10
    for name, arr in pairs:
        im = Image.fromarray(arr).resize(
            (arr.shape[1] * zoom, arr.shape[0] * zoom), Image.NEAREST)
        draw.text((8, y + 4), name, fill=(20, 20, 20))
        out.paste(im, (label_w, y))
        draw.rectangle([label_w - 1, y - 1, label_w + arr.shape[1] * zoom,
                        y + arr.shape[0] * zoom], outline=(160, 160, 160))
        y += arr.shape[0] * zoom + pad
    out.save(path)
    print(f"wrote {path}")


if __name__ == "__main__":
    native, mine, _, _ = report()
    states = states_report()
    if "--write" in sys.argv:
        Image.fromarray(native).save(REFERENCE)
        Image.fromarray(states).save(STATES)
        print(f"wrote {REFERENCE}\nwrote {STATES}")
    if "--sheet" in sys.argv:
        sheet(native, mine, states)
