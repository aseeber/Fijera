"""Measure the native menu bar Windows lays out for ij1 — and PyFiji's beside it.

    python tools/native_menubar.py            # GDI metrics + PyFiji's own bar
    python tools/native_menubar.py --fiji      # also probe a running Fiji

This is the tool behind `pyfiji.fiji_menubar`, whose numbers are otherwise
un-rederivable: ij1's menu bar is a `java.awt.MenuBar` (`Menus.java:859`), so on
Windows AWT creates a real `HMENU` and the **OS** lays it out. `MenuBar` exposes no
geometry, and a native menu bar is drawn by Windows in the window's *non-client*
area, so neither reference-pixel technique reaches it either — not the widget kind
(`docs/wayfinder/toolbar-fiji-609x31.png`) and not the renderer kind
(`docs/wayfinder/text-java2d-*.png`). Win32 is the only way in.

A THIRD MEASUREMENT SURFACE, ALONGSIDE THE THREE IN THE MAP'S NOTES

The map records three techniques: launch Fiji and ask it; read the pinned source;
run Java2D through `jjs`. This is a fourth, and it reaches something none of them
can — what **Windows** did with what ij1 asked for. Two of its three sections need
no Fiji and no Java at all:

  * `GetTextExtentPoint32` / `GetTextMetricsW` — what GDI makes of a font. Pure
    ctypes, instant, and the finding that made this ticket tractable: GDI's Arial
    advances at a 15 px em are *identical* to Java2D's.
  * PyFiji's own `QMenuBar`, for the side-by-side.
  * `--fiji`: `GetMenu` / `GetMenuItemRect` against a running Fiji. Needs a launch,
    so follow the map's recipe — back up `~/.imagej/IJ_Prefs.txt` and exit with
    `Runtime.getRuntime().halt(0)`, which bypasses ij1's `quit()` so prefs are
    never rewritten.

WHAT THIS CANNOT TELL YOU

Nothing about the drop-down menus, which are separate native popups, and nothing
about *pixels* — item rectangles are geometry, not appearance.

~~The menu bar remains the one main-window surface with no reference pixels of either
kind, permanently.~~ **Not permanently: see `tools/menuband.py`.** `GetWindowDC` plus
`BitBlt` returns real pixels for any GDI-drawn window — in ~~our own~~ **any** process,
which is #20's correction — so a menu bar we build can be captured and AWT's
owner-draw rule reproduced into it. This module still owns
the *horizontal* axis and the numbers read off the running Fiji; that one owns the
band's pixels and the vertical axis.
"""
import ctypes as C
import ctypes.wintypes as W
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "src"))

from pyfiji import fiji_menubar                                   # noqa: E402
from pyfiji.ij1 import menus                                      # noqa: E402

u32 = C.WinDLL("user32", use_last_error=True)
gdi = C.WinDLL("gdi32", use_last_error=True)

LABELS = list(fiji_menubar.LABEL_WIDTHS)


class LOGFONT(C.Structure):
    _fields_ = [("lfHeight", W.LONG), ("lfWidth", W.LONG), ("lfEscapement", W.LONG),
                ("lfOrientation", W.LONG), ("lfWeight", W.LONG), ("lfItalic", W.BYTE),
                ("lfUnderline", W.BYTE), ("lfStrikeOut", W.BYTE), ("lfCharSet", W.BYTE),
                ("lfOutPrecision", W.BYTE), ("lfClipPrecision", W.BYTE),
                ("lfQuality", W.BYTE), ("lfPitchAndFamily", W.BYTE),
                ("lfFaceName", W.WCHAR * 32)]


class TEXTMETRIC(C.Structure):
    _fields_ = [("tmHeight", W.LONG), ("tmAscent", W.LONG), ("tmDescent", W.LONG),
                ("tmInternalLeading", W.LONG), ("tmExternalLeading", W.LONG),
                ("tmAveCharWidth", W.LONG), ("tmMaxCharWidth", W.LONG),
                ("tmWeight", W.LONG), ("tmOverhang", W.LONG),
                ("tmDigitizedAspectX", W.LONG), ("tmDigitizedAspectY", W.LONG),
                ("tmFirstChar", W.WCHAR), ("tmLastChar", W.WCHAR),
                ("tmDefaultChar", W.WCHAR), ("tmBreakChar", W.WCHAR),
                ("tmItalic", W.BYTE), ("tmUnderlined", W.BYTE), ("tmStruckOut", W.BYTE),
                ("tmPitchAndFamily", W.BYTE), ("tmCharSet", W.BYTE)]


def _hfont(face, px):
    """An HFONT at a `px`-pixel em. lfHeight NEGATIVE is the em size; positive is
    the cell height, which at 15 gives Java2D's *12 px* advances and is the easiest
    way to measure the wrong thing here."""
    lf = LOGFONT()
    lf.lfHeight = -px
    lf.lfWeight = 400
    lf.lfCharSet = 1
    lf.lfQuality = 5          # CLEARTYPE_QUALITY
    lf.lfFaceName = face
    return gdi.CreateFontIndirectW(C.byref(lf))


def gdi_metrics(face="Arial", px=None):
    px = px or menus.MENU_FONT_SIZE
    hdc = u32.GetDC(0)
    hf = _hfont(face, px)
    old = gdi.SelectObject(hdc, hf)
    widths = {}
    for s in LABELS:
        sz = W.SIZE()
        gdi.GetTextExtentPoint32W(hdc, s, len(s), C.byref(sz))
        widths[s] = sz.cx
    tm = TEXTMETRIC()
    gdi.GetTextMetricsW(hdc, C.byref(tm))
    gdi.SelectObject(hdc, old)
    gdi.DeleteObject(hf)
    u32.ReleaseDC(0, hdc)
    return widths, (tm.tmAscent, tm.tmDescent, tm.tmHeight)


def native_items(fragment="Fiji Is Just"):
    """Each top-level item's laid-out width, from the real HMENU. None if no window."""
    hits = []

    @C.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def cb(hwnd, _):
        n = u32.GetWindowTextLengthW(hwnd)
        if n:
            buf = C.create_unicode_buffer(n + 1)
            u32.GetWindowTextW(hwnd, buf, n + 1)
            if fragment.lower() in buf.value.lower() and u32.IsWindowVisible(hwnd):
                hits.append(hwnd)
        return True

    u32.EnumWindows(cb, 0)
    if not hits:
        return None
    hwnd = hits[0]
    hmenu = u32.GetMenu(hwnd)
    if not hmenu:
        return None
    client, out = W.RECT(), []
    u32.GetClientRect(hwnd, C.byref(client))
    for i in range(u32.GetMenuItemCount(hmenu)):
        r = W.RECT()
        if u32.GetMenuItemRect(hwnd, hmenu, i, C.byref(r)):
            out.append((r.right - r.left, r.bottom - r.top))
    return out, (client.right, client.bottom)


def pyfiji_items():
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    w.ensurePolished()
    w.menubar.adjustSize()
    return ([w.menubar.actionGeometry(a).width() for a in w.menubar.actions()],
            w.menubar.height(), (w.sizeHint().width(), w.sizeHint().height()))


def report(out=sys.stdout):
    px = menus.MENU_FONT_SIZE
    widths, (asc, desc, height) = gdi_metrics(px=px)
    print(f"GDI, Arial at a {px} px em", file=out)
    print(f"  label widths  {' '.join(f'{widths[s]:2d}' for s in LABELS)}"
          f"  total {sum(widths.values())}", file=out)
    print(f"  pinned        {' '.join(f'{fiji_menubar.LABEL_WIDTHS[s]:2d}' for s in LABELS)}"
          f"  {'agree' if widths == fiji_menubar.LABEL_WIDTHS else 'DISAGREE'}"
          f"  (= Java2D stringWidth)", file=out)
    print(f"  TEXTMETRIC    ascent {asc} descent {desc} height {height}"
          f"   -- Java2D reports 16/4/20 for the same font; see issue 18", file=out)

    items, mh, win = pyfiji_items()
    exp = list(fiji_menubar.ITEM_WIDTHS)
    print(f"\nPyFiji's QMenuBar", file=out)
    print(f"  item widths   {' '.join(f'{v:2d}' for v in items)}  total {sum(items)}", file=out)
    print(f"  native        {' '.join(f'{v:2d}' for v in exp)}  total "
          f"{fiji_menubar.TOTAL_ITEM_WIDTH}  "
          f"{'MATCH' if items == exp else 'delta ' + str([a - b for a, b in zip(items, exp)])}",
          file=out)
    print(f"  row height    {mh} px against the native footprint's "
          f"{fiji_menubar.FOOTPRINT_H} (band {fiji_menubar.BAND_HEIGHT} + border "
          f"{fiji_menubar.BORDER_HEIGHT})  "
          f"{'MATCH' if mh == fiji_menubar.FOOTPRINT_H else 'DELTA'}", file=out)
    print(f"  window        {win[0]}x{win[1]}; the menu bar must stay under the "
          f"toolbar's 609 so the toolbar keeps determining the width", file=out)

    if "--fiji" in sys.argv:
        got = native_items()
        print("\nRunning Fiji (native HMENU)", file=out)
        if got is None:
            print("  no visible Fiji window with a native menu bar -- launch it first,"
                  "\n  and back up ~/.imagej/IJ_Prefs.txt before you do", file=out)
        else:
            rects, client = got
            print(f"  item widths   {' '.join(f'{w:2d}' for w, _ in rects)}"
                  f"  total {sum(w for w, _ in rects)}", file=out)
            print(f"  band height   {rects[0][1]} px", file=out)
            print(f"  client area   {client[0]}x{client[1]}  -- menu bar EXCLUDED, it is"
                  f" non-client on Windows", file=out)


if __name__ == "__main__":
    report()
