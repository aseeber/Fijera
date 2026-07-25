"""Diff PyFiji's drop-down against Fiji's own, and re-measure the native one.

    python tools/menupopup.py                 # PyFiji against the pinned numbers
    python tools/menupopup.py --reference     # also against the committed capture
    python tools/menupopup.py --capture       # measure a popup Fiji has open now
    python tools/menupopup.py --sheet         # write the review sheet

FIJI'S DROP-DOWNS ARE CLASSIC WINDOWS MENUS
-------------------------------------------
Not themed ones, and not by accident. `AwtMenu::AddItem` (jdk8u,
`src/windows/native/sun/windows/awt_Menu.cpp:235`) does

    UINT flags = MF_STRING | (enabled ? MF_ENABLED : MF_GRAYED);
    flags |= MF_OWNERDRAW;

with no condition, and an owner-draw item takes Windows off the themed menu path
entirely. Measured A/B in one process on this desktop, `IsAppThemed()` returning 1
both times: a popup of plain string items gets a (229,229,229) border over
(249,249,249) — Windows 11 — and the same popup with owner-draw items gets
(160,160,160) over (240,240,240) — classic. So a 1990s menu on a Windows 11
desktop, reproducible from the request alone with no manifest involved.
See `docs/adr/0006-classic-menu-appearance.md` for the decision to reproduce it.

HOW A DROP-DOWN GETS MEASURED AT ALL
------------------------------------
`GetMenuItemRect` on a *closed* popup returns TRUE with a degenerate rect — the
measured values were `(1560,51,1560,51)` and `(988,324,988,324)`, which is worse
than failing because it looks like data. The popup has to be open, and driving one
open is where this gets interesting. Three things that did **not** work on this
desktop: an external `keybd_event` Alt+I, a cross-process
`WM_SYSCOMMAND`/`SC_KEYMENU`, and `java.awt.Robot` from *inside* Fiji. Nothing here
can take the foreground away from an always-on-top window, and `Alt` reaching ij1
as a bare `I` runs Image > Show Info instead, which leaves a stray window behind.

What works is `menupopup_fiji.js`: have Fiji open a `java.awt.PopupMenu` itself,
which needs no focus. It is the same renderer — the same `#32768` window class
through the same `IsTopMenu()`-false branch of `AwtMenuItem::DrawSelf`, the same
font, the same check gutter — so what it measures is what a menu-bar drop-down
would measure. Then, from outside:

  * find the visible `#32768` window with `FindWindowEx`;
  * recover its `HMENU` with **`MN_GETHMENU` (0x01E1)**, which works cross-process
    where `GetMenu` cannot reach a `PopupMenu` at all;
  * `GetMenuItemRect` for every item while it is up;
  * `BitBlt` from the screen DC with a margin, so DWM rounding or a shadow would
    show up. Neither does: the corners are square (160,160,160).

Note `PopupMenu.show()` is modal on Windows — it wraps `TrackPopupMenu` — so
anything after it in the script does not run until the menu closes. That is why
`menupopup_fiji.js` writes its marker file *before* showing.

WHAT THE CAPTURE RULE ACTUALLY IS
---------------------------------
`tools/menuband.py` and `CONTEXT.md` used to say `GetWindowDC` + `BitBlt` works
"for a window in our own process". Ownership is not the gate. Measured across ten
of this desktop's windows: Chrome, UWP `ApplicationFrameWindow` and
`Windows.UI.Core` all come back **solid black** while a screen read of the same
rectangle has content — so it is not a screen read, it reads a per-window surface.
Explorer's `CabinetWClass` returns real pixels except where its XAML parts sit, and
Fiji's `#32768` popup returns real pixels from another process entirely.

The rule is **GDI versus composited rendering**: `GetWindowDC` reads the window's
DWM redirection surface, which only holds pixels for a window that actually draws
through GDI. D3D/DirectComposition renderers leave it empty. AWT is pure GDI, so
*any* AWT window in any process is capturable this way — which is a good deal more
than #19 thought it had.

WHAT THIS IS STILL NOT
----------------------
No accelerator column: AWT never sets `shortcutLabel` on a `PopupMenu` item, so the
one kind of popup that can be opened here is the one kind that cannot show one.
Proved by arithmetic rather than assumed — Fiji's popup was granted 147 px where the
with-accelerators request would have been 185, and Windows never grants less than it
is asked for. No check-mark glyph either; that is a 26x26 1-bpp `CHECK_BITMAP`
resource inside `awt.dll`, `StretchBlt`'d into the gutter, and shipping a glyph
derived from it is a licensing question before it is a measurement. Both have their
own tickets. And nothing about submenu *placement*, or Windows' menu fade.
"""
import ctypes as C
import ctypes.wintypes as W
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

from pyfiji import fiji_menubar

REFERENCE = "docs/wayfinder/menupopup-fiji-169x239.png"
SHEET = "docs/wayfinder/menupopup-pyfiji-vs-fiji.png"
FIJI_TITLE = "(Fiji Is Just) ImageJ"
MARKER = os.path.join(os.environ.get("TEMP", "."), "pyfiji_menupopup_open.txt")

#: How to read `REFERENCE`. It is Fiji's own popup with an 8 px margin around a
#: 153x223 window whose client began 3 px in, so the first item's top-left is at
#: (11, 11). The item list is `menupopup_fiji.js`'s rather than one of ij1's menus —
#: what is being measured is the renderer, not the contents.
REFERENCE_MARGIN = 8
REFERENCE_ITEM_W = 147
REFERENCE_SEPARATOR_INDEX = 4
REFERENCE_ITEMS = ["8-bit", "16-bit", "32-bit", "8-bit Color", "-",
                   "Show Info...", "Properties...", "a disabled item", "Adjust"]

u32 = C.WinDLL("user32", use_last_error=True)
gdi = C.WinDLL("gdi32", use_last_error=True)

# Handles are 64-bit. Without argtypes ctypes passes them as C int and a handle above
# 2^31 raises OverflowError partway through a run, which looks like a bug in the
# measurement rather than in the binding. Same hazard as `tools/menuband.py`.
for _f, _rt, _at in (
    (u32.GetDC, W.HDC, [W.HWND]),
    (u32.GetWindowDC, W.HDC, [W.HWND]),
    (u32.ReleaseDC, C.c_int, [W.HWND, W.HDC]),
    (u32.SendMessageW, C.c_longlong, [W.HWND, W.UINT, C.c_ulonglong, C.c_longlong]),
    (u32.GetMenuItemCount, C.c_int, [W.HMENU]),
    (u32.GetMenuItemRect, W.BOOL, [W.HWND, W.HMENU, W.UINT, C.c_void_p]),
    (u32.GetMenuItemInfoW, W.BOOL, [W.HMENU, W.UINT, W.BOOL, C.c_void_p]),
    (u32.FindWindowExW, W.HWND, [W.HWND, W.HWND, W.LPCWSTR, W.LPCWSTR]),
    (u32.GetWindowRect, W.BOOL, [W.HWND, C.c_void_p]),
    (u32.GetClientRect, W.BOOL, [W.HWND, C.c_void_p]),
    (u32.ClientToScreen, W.BOOL, [W.HWND, C.c_void_p]),
    (u32.IsWindowVisible, W.BOOL, [W.HWND]),
    (u32.GetClassNameW, C.c_int, [W.HWND, W.LPWSTR, C.c_int]),
    (u32.GetWindowTextW, C.c_int, [W.HWND, W.LPWSTR, C.c_int]),
    (u32.EnumWindows, W.BOOL, [C.c_void_p, W.LPARAM]),
    (gdi.CreateCompatibleDC, W.HDC, [W.HDC]),
    (gdi.CreateCompatibleBitmap, W.HBITMAP, [W.HDC, C.c_int, C.c_int]),
    (gdi.SelectObject, W.HGDIOBJ, [W.HDC, W.HGDIOBJ]),
    (gdi.BitBlt, W.BOOL, [W.HDC, C.c_int, C.c_int, C.c_int, C.c_int, W.HDC,
                          C.c_int, C.c_int, W.DWORD]),
    (gdi.GetDIBits, C.c_int, [W.HDC, W.HBITMAP, W.UINT, W.UINT, C.c_void_p,
                              C.c_void_p, W.UINT]),
    (gdi.DeleteObject, W.BOOL, [W.HGDIOBJ]),
    (gdi.DeleteDC, W.BOOL, [W.HDC]),
):
    _f.restype, _f.argtypes = _rt, _at

SRCCOPY = 0x00CC0020
MN_GETHMENU = 0x01E1
MIIM_TYPE, MFT_SEPARATOR = 0x0010, 0x0800
POPUP_CLASS = "#32768"
ENUMPROC = C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)


class BITMAPINFOHEADER(C.Structure):
    _fields_ = [("biSize", W.DWORD), ("biWidth", W.LONG), ("biHeight", W.LONG),
                ("biPlanes", W.WORD), ("biBitCount", W.WORD),
                ("biCompression", W.DWORD), ("biSizeImage", W.DWORD),
                ("biXPelsPerMeter", W.LONG), ("biYPelsPerMeter", W.LONG),
                ("biClrUsed", W.DWORD), ("biClrImportant", W.DWORD)]


class MENUITEMINFOW(C.Structure):
    _fields_ = [("cbSize", W.UINT), ("fMask", W.UINT), ("fType", W.UINT),
                ("fState", W.UINT), ("wID", W.UINT), ("hSubMenu", W.HMENU),
                ("hbmpChecked", W.HBITMAP), ("hbmpUnchecked", W.HBITMAP),
                ("dwItemData", C.c_ulonglong), ("dwTypeData", W.LPWSTR),
                ("cch", W.UINT), ("hbmpItem", W.HBITMAP)]


def blit(src, sx, sy, w, h):
    """A rectangle of `src` as an RGB array, or None if the BitBlt failed."""
    mem = gdi.CreateCompatibleDC(src)
    hbm = gdi.CreateCompatibleBitmap(src, w, h)
    gdi.SelectObject(mem, hbm)
    ok = gdi.BitBlt(mem, 0, 0, w, h, src, sx, sy, SRCCOPY)
    bi = BITMAPINFOHEADER()
    bi.biSize, bi.biWidth, bi.biHeight = C.sizeof(bi), w, -h
    bi.biPlanes, bi.biBitCount = 1, 32
    buf = (C.c_ubyte * (w * h * 4))()
    gdi.GetDIBits(mem, hbm, 0, h, buf, C.byref(bi), 0)
    arr = np.frombuffer(buf, np.uint8).reshape(h, w, 4)[:, :, 2::-1].copy()
    gdi.DeleteObject(hbm)
    gdi.DeleteDC(mem)
    return arr if ok else None


def find_frame(title=FIJI_TITLE):
    """Fiji's main window, matched on its exact title.

    The title match is not fussiness: taking `frames[0]` picked up a leftover "Info"
    window on the first attempt and measured its 3-menu bar instead.
    """
    hits = []

    def cb(hwnd, _):
        cls = C.create_unicode_buffer(64)
        u32.GetClassNameW(hwnd, cls, 64)
        if cls.value == "SunAwtFrame" and u32.IsWindowVisible(hwnd):
            text = C.create_unicode_buffer(256)
            u32.GetWindowTextW(hwnd, text, 256)
            if text.value == title:
                hits.append(hwnd)
        return True

    u32.EnumWindows(ENUMPROC(cb), 0)
    return hits[0] if hits else None


def open_popups(minimum=20):
    """Every visible menu popup window, as (hwnd, screen rect)."""
    out = []
    hwnd = u32.FindWindowExW(None, None, POPUP_CLASS, None)
    while hwnd:
        if u32.IsWindowVisible(hwnd):
            rect = W.RECT()
            u32.GetWindowRect(hwnd, C.byref(rect))
            if rect.right - rect.left > minimum and rect.bottom - rect.top > minimum:
                out.append((hwnd, (rect.left, rect.top, rect.right, rect.bottom)))
        hwnd = u32.FindWindowExW(None, hwnd, POPUP_CLASS, None)
    return out


def measure_open_popup(hwnd, rect):
    """Geometry and pixels for a popup that is open right now.

    Returns a dict. `items` is one (index, kind, x, y, w, h) per entry, in the popup's
    own client coordinates, straight out of `GetMenuItemRect`.
    """
    left, top, right, bottom = rect
    client = W.RECT()
    u32.GetClientRect(hwnd, C.byref(client))
    origin = W.POINT(0, 0)
    u32.ClientToScreen(hwnd, C.byref(origin))
    inset = (origin.x - left, origin.y - top)
    hmenu = u32.SendMessageW(hwnd, MN_GETHMENU, 0, 0)

    items = []
    for index in range(u32.GetMenuItemCount(hmenu)):
        r = W.RECT()
        if not u32.GetMenuItemRect(hwnd, hmenu, index, C.byref(r)):
            continue
        info = MENUITEMINFOW()
        info.cbSize, info.fMask = C.sizeof(info), MIIM_TYPE
        u32.GetMenuItemInfoW(hmenu, index, True, C.byref(info))
        kind = "separator" if info.fType & MFT_SEPARATOR else "item"
        items.append((index, kind, r.left - origin.x, r.top - origin.y,
                      r.right - r.left, r.bottom - r.top))

    margin = REFERENCE_MARGIN
    screen = u32.GetDC(None)
    pixels = blit(screen, left - margin, top - margin,
                  (right - left) + 2 * margin, (bottom - top) + 2 * margin)
    u32.ReleaseDC(None, screen)

    # The same window through its own DC, which is the claim #19 got wrong. Kept as a
    # live check rather than a comment, because it is the technique the whole platform
    # reference rests on.
    wdc = u32.GetWindowDC(hwnd)
    through_window_dc = None
    if wdc:
        through_window_dc = blit(wdc, 0, 0, right - left, bottom - top)
        u32.ReleaseDC(hwnd, wdc)
    return {"hwnd": hwnd, "hmenu": hmenu, "window": (right - left, bottom - top),
            "client": (client.right, client.bottom), "client_inset": inset,
            "items": items, "pixels": pixels, "margin": margin,
            "window_dc": through_window_dc}


def capture(timeout=60.0, out=sys.stdout):
    """Wait for `menupopup_fiji.js` to open a popup, then measure it."""
    print(f"waiting for {MARKER}\n  run tools/menupopup_fiji.js in Fiji's script "
          f"interpreter (see this module's docstring)", file=out)
    deadline = time.time() + timeout
    while time.time() < deadline and not os.path.exists(MARKER):
        time.sleep(0.25)
    if not os.path.exists(MARKER):
        print("  Fiji never reported a popup open", file=out)
        return None
    time.sleep(0.4)
    found = open_popups()
    if not found:
        print("  the marker is there but no popup window is visible", file=out)
        return None
    return measure_open_popup(*found[0])


def report_native(measured, out=sys.stdout):
    """A measured popup against everything `pyfiji.fiji_menubar` pins."""
    def verdict(got, want):
        return "agree" if got == want else f"DISAGREE (pinned {want})"

    inset = measured["client_inset"]
    print("\nNATIVE POPUP -- Windows' own, AWT's owner-draw rule", file=out)
    print(f"  window {measured['window'][0]}x{measured['window'][1]}"
          f"  client {measured['client'][0]}x{measured['client'][1]}"
          f"  client inset {inset}"
          f"   {verdict(inset, (fiji_menubar.POPUP_CLIENT_INSET,) * 2)}", file=out)
    heights = {kind: sorted({h for _, k, _, _, _, h in measured["items"] if k == kind})
               for kind in ("item", "separator")}
    print(f"  item heights {heights['item']}"
          f"   {verdict(heights['item'], [fiji_menubar.POPUP_ITEM_H])}", file=out)
    print(f"  separator heights {heights['separator']}"
          f"   {verdict(heights['separator'], [fiji_menubar.POPUP_SEPARATOR_H])}",
          file=out)
    widths = sorted({w for _, _, _, _, w, _ in measured["items"]})
    print(f"  item widths {widths}   every item spans the client"
          f"   {verdict(widths, [measured['client'][0]])}", file=out)

    pixels, margin = measured["pixels"], measured["margin"]
    if pixels is None or not pixels.any():
        print("  SCREEN CAPTURE FAILED", file=out)
        return
    corner = tuple(int(v) for v in pixels[margin, margin])
    print(f"  border {corner}   {verdict(corner, fiji_menubar.POPUP_BORDER)}"
          f"   -- square corner, no DWM rounding", file=out)
    field = tuple(int(v) for v in pixels[margin + fiji_menubar.POPUP_CLIENT_INSET,
                                         margin + measured["window"][0] // 2])
    print(f"  field  {field}   {verdict(field, fiji_menubar.POPUP_BACKGROUND)}", file=out)
    dc = measured["window_dc"]
    print(f"  GetWindowDC on this other process's popup: "
          f"{'returned pixels' if dc is not None and dc.any() else 'BLACK'}"
          f"   -- ownership is not the gate, GDI-vs-composited is", file=out)


def read_reference(path=REFERENCE):
    """The committed capture of Fiji's own popup, as (array, first item's origin)."""
    if not os.path.exists(path):
        return None, None
    arr = np.asarray(Image.open(path).convert("RGB"))
    origin = (REFERENCE_MARGIN + fiji_menubar.POPUP_CLIENT_INSET,) * 2
    return arr, origin


def reference_rows(index):
    """Where item `index` starts within the reference's client, in rows."""
    y = 0
    for i in range(index):
        y += (fiji_menubar.POPUP_SEPARATOR_H if i == REFERENCE_SEPARATOR_INDEX
              else fiji_menubar.POPUP_ITEM_H)
    return y


def report_reference(out=sys.stdout):
    """The pinned numbers against the committed capture of Fiji's own popup.

    This is the check that keeps the constants honest: they were measured *from* this
    image, so they have to keep agreeing with it. The map's rule that a reference
    nobody diffs against is not evidence, applied to a table of numbers.
    """
    arr, origin = read_reference()
    if arr is None:
        print(f"\nno reference at {REFERENCE}", file=out)
        return
    ox, oy = origin
    print(f"\nAGAINST {REFERENCE} -- Fiji's own popup", file=out)
    print(f"  {arr.shape[1]}x{arr.shape[0]} with a {REFERENCE_MARGIN} px margin", file=out)
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    for index, label in enumerate(REFERENCE_ITEMS):
        y = oy + reference_rows(index)
        height = (fiji_menubar.POPUP_SEPARATOR_H if index == REFERENCE_SEPARATOR_INDEX
                  else fiji_menubar.POPUP_ITEM_H)
        cell = arr[y:y + height, ox:ox + REFERENCE_ITEM_W]
        ink = np.any(cell != background, axis=2)
        if not ink.any():
            print(f"  {index} {label:18s} no ink", file=out)
            continue
        rows, cols = np.nonzero(ink)
        print(f"  {index} {label:18s} ink rows {rows.min():2d}..{rows.max():2d}"
              f"  cols {cols.min():3d}..{cols.max():3d}", file=out)


# --------------------------------------------------------------------------
# PyFiji's side
# --------------------------------------------------------------------------
def render_pyfiji(name="Image"):
    """One of PyFiji's drop-downs through the real widget, so a real paint runs.

    `grab()` rather than `show()`, for the reason `tools/toolbar_diff.py` gives. Do NOT
    reach for QT_QPA_PLATFORM=offscreen, which ships no font database on Windows.
    """
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    win = MainWindow()
    win.ensurePolished()
    win.layout().activate()
    actions = win.menubar.actions()          # keep the wrappers alive; see below
    menu = next(a.menu() for a in actions if a.text() == name)
    menu.ensurePolished()
    menu.resize(menu.sizeHint())
    img = menu.grab().toImage().convertToFormat(QImage.Format_RGB32)
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    geometry = [(a.text(), menu.actionGeometry(a).top(),
                 menu.actionGeometry(a).width(), menu.actionGeometry(a).height())
                for a in menu.actions() if menu.actionGeometry(a).height()]
    # `actions` has to outlive `menu`: PySide deletes a QMenu with the wrapper that
    # handed it over, and the symptom is "Internal C++ object already deleted" from a
    # geometry call rather than anything mentioning ownership.
    return arr, geometry, (win, actions)


def report_pyfiji(out=sys.stdout):
    arr, geometry, _keep = render_pyfiji()
    inset = fiji_menubar.POPUP_CLIENT_INSET
    print("\nPYFIJI'S DROP-DOWN (Image)", file=out)
    print(f"  popup {arr.shape[1]}x{arr.shape[0]}", file=out)
    edges = {
        "left": [tuple(int(v) for v in arr[arr.shape[0] // 2, k]) for k in range(3)],
        "right": [tuple(int(v) for v in arr[arr.shape[0] // 2, -1 - k]) for k in range(3)],
        "top": [tuple(int(v) for v in arr[k, arr.shape[1] // 2]) for k in range(3)],
        "bottom": [tuple(int(v) for v in arr[-1 - k, arr.shape[1] // 2]) for k in range(3)],
    }
    want = [fiji_menubar.POPUP_BORDER, fiji_menubar.POPUP_BACKGROUND,
            fiji_menubar.POPUP_BACKGROUND]
    for side, got in edges.items():
        print(f"  {side:6s} {got}   {'MATCH' if got == want else 'DELTA'}", file=out)
    heights = sorted({h for _, _, _, h in geometry})
    widths = sorted({w for _, _, w, _ in geometry})
    print(f"  heights {heights}   pinned item {fiji_menubar.POPUP_ITEM_H}"
          f" separator {fiji_menubar.POPUP_SEPARATOR_H}", file=out)
    print(f"  widths {widths}   popup {arr.shape[1]} = item + {arr.shape[1] - widths[-1]}"
          f"   pinned frame {2 * inset}", file=out)
    return arr


def sheet(pyfiji, reference=None, path=SHEET, zoom=2):
    """PyFiji's popup beside Fiji's, for the by-eye half of ADR 0001's bar."""
    label_w, pad = 210, 26
    pairs = [(f"PyFiji: {pyfiji.shape[1]}x{pyfiji.shape[0]}", pyfiji)]
    if reference is not None:
        pairs.append((f"Fiji: {reference.shape[1]}x{reference.shape[0]}"
                      f" ({REFERENCE_MARGIN} px margin)", reference))
    width = label_w + max(a.shape[1] for _, a in pairs) * zoom + 20
    height = sum(a.shape[0] * zoom + pad for _, a in pairs) + 20
    out = Image.new("RGB", (width, height), (250, 250, 250))
    draw = ImageDraw.Draw(out)
    y = 10
    for title, arr in pairs:
        im = Image.fromarray(arr).resize(
            (arr.shape[1] * zoom, arr.shape[0] * zoom), Image.NEAREST)
        draw.text((8, y + 4), title, fill=(20, 20, 20))
        out.paste(im, (label_w, y))
        draw.rectangle([label_w - 1, y - 1, label_w + arr.shape[1] * zoom,
                        y + arr.shape[0] * zoom], outline=(160, 160, 160))
        y += arr.shape[0] * zoom + pad
    out.save(path)
    print(f"wrote {path}")


if __name__ == "__main__":
    mine = report_pyfiji()
    if "--reference" in sys.argv or "--sheet" in sys.argv:
        report_reference()
    if "--capture" in sys.argv:
        measured = capture()
        if measured:
            report_native(measured)
    if "--sheet" in sys.argv:
        sheet(mine, read_reference()[0])
