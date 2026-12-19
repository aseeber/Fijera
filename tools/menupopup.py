"""Diff PyFiji's drop-down against Fiji's own, and re-measure the native one.

    python tools/menupopup.py                  # PyFiji against the pinned numbers
    python tools/menupopup.py --reference      # also against the committed capture
    python tools/menupopup.py --capture        # measure a popup Fiji has open now
    python tools/menupopup.py --origin         # where Fiji's popup lands at a point (#72)
    python tools/menupopup.py --accel          # owner-draw probe with an accelerator
    python tools/menupopup.py --submenu        # open and measure Fiji's own submenu
    python tools/menupopup.py --submenu-probe  # the same rule, three cases, no Fiji
    python tools/menupopup.py --dropdown       # measure a drop-down a PERSON opens
    python tools/menupopup.py --dropdown-drive # every drop-down, opened by message, AFK
    python tools/menupopup.py --dropdown-park  # a solved park: 8 controls, then 1 CLICK
    python tools/menupopup.py --dropdown-probe # every drop-down branch, no Fiji
    python tools/menupopup.py --scroll         # Fiji's own popup, clamped and scrolling
    python tools/menupopup.py --scroll-probe   # the clamp's four cases, no Fiji
    python tools/menupopup.py --width-probe    # what the width pad is made of, no Fiji
    python tools/menupopup.py --separator-probe # which separators Windows lays out, no Fiji
    python tools/menupopup.py --check          # the check mark against Fiji's own, no Fiji
    python tools/menupopup.py --sheet          # write the review sheet

`--scroll` needs `PYFIJI_SUBMENU_ITEMS=70` on the Fiji side; see `capture_scrolled`.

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

THE ACCELERATOR COLUMN, AND WHY IT NEEDS A PROBE (#21)
------------------------------------------------------
`--accel` builds an owner-draw popup of our own and photographs it, because Fiji's
own popup cannot carry an accelerator and no menu-bar drop-down could be opened.
That is not an accident of this desktop. `WMenuItemPeer.readShortcutLabel` walks the
peer's *parent* chain looking for a `WMenuBarPeer` and sets `shortcutLabel = null`
when it finds none — and `WPopupMenuPeer` never assigns that parent field at all. The
comment beside it names the bug: **6288578, "Shortcuts displayed for the menuitems in
a popup menu"**, so suppressing them in popups was a deliberate fix. The gate is
therefore *ancestry*, not popup-ness, which also means a probe frame with a real
`MenuBar` would show one.

What the probe does and does not establish. Windows supplies the item rectangles and
the popup's granted width, so the width pad gets tested with an accelerator
actually present rather than argued for from arithmetic. The eight lines that place
the string are ours, transcribed from `AwtMenuItem::DrawSelf` lines 449-465 — and
there is nothing of Windows' in them to measure: `textRect` starts as `drawInfo.rcItem`
verbatim with no inset, and the string goes `TA_RIGHT` at `textRect.right -
checkWidth`. Same standing caution as every platform reference, from CONTEXT.md: the
Windows half is real, the AWT half is a transcription.

The *contents* of the column are a separate question with a much stronger answer.
`DrawSelf` reads them from a Java field, so no Win32 call can reach them — but `jjs`
can, and `fiji_menubar.accelerator_text` holds what it returned from Fiji's own JVM.

DRIVING FIJI'S OWN SUBMENU OPEN, WITH NO SYNTHETIC INPUT (#23)
--------------------------------------------------------------
`--submenu` is the strongest thing in this module, and it is stronger than `--accel`
by a whole rung: the popup is Fiji's, the submenu inside it is a real `java.awt.Menu`,
and Windows placed it. Nothing is reproduced.

What makes it possible is that a menu popup answers messages. Alongside `MN_GETHMENU`
there is **`MN_SELECTITEM` (0x01E5)**, which highlights an item, and
**`MN_OPENHIERARCHY` (0x01E3)**, which opens the highlighted item's submenu. Both are
undocumented and both work cross-process. That is categorically different from the
three things that failed on this desktop — `keybd_event`, `WM_SYSCOMMAND`/`SC_KEYMENU`
and `java.awt.Robot` — because it is a message to one named window rather than input to
whatever has the foreground, so nothing has to be taken away from an always-on-top
browser. And it cannot activate anything: activation is `MN_BUTTONUP` (0x01EF) and
`MN_DBLCLK` (0x01F1), which this module never sends. So a menu whose items have real
listeners would still be safe to measure this way.

Two things this had to learn the hard way. A popup is transient, so everything about
*where* it was has to be read while it is up — `measure_open_popup` records `rect`,
`origin` and `monitor` for that reason, and the `MN_CANCELMENUS` that lets the Fiji
script reach its `halt(0)` would otherwise turn a later `GetWindowRect` into a silent
zero. And the marker file is written *before* `popup.show()` and therefore announces an
intention rather than a window, so the driver retries rather than sleeping once.

`--submenu-probe` does the same three cases with an owner-draw popup of our own, no
Fiji involved. Kept because it re-checks `fiji_menubar.submenu_origin` at any screen
position, which is what a future session needs when the rule itself is in doubt.

A MENU-BAR DROP-DOWN, WHERE THE LADDER RUNS OUT OF MESSAGES (#25)
----------------------------------------------------------------
`--dropdown` measures a drop-down on Fiji's own menu bar with a person's index finger,
and `--dropdown-drive` measures every one of them with **nobody at the desk**. This
paragraph used to say the finger was "the only rung there is", and the correction is
worth leaving visible because the four facts it rested on are all still true.

`AwtMenu::AddItem` passes `(LPCTSTR) this` — the peer pointer — as `lpNewItem`, under
`MF_OWNERDRAW`. For an owner-draw item that parameter is opaque application data, so a
Fiji menu item's label is **never a string in the `HMENU` at all**, and there is no
mnemonic for `SC_KEYMENU` to match. `MF_STRING` is 0x0000 and changes nothing.

`WM_NCLBUTTONDOWN` with `HTMENU` and `WM_SYSCOMMAND`/`SC_MOUSEMENU` were both tried and
return instantly even on our own foreground window: menu-bar tracking wants real input
state. And #23's `MN_SELECTITEM`/`MN_OPENHIERARCHY` do not apply, because they address a
`#32768` window that exists only once a menu is *already* open.

**All four say a menu item cannot be NAMED to `SC_KEYMENU`, and none of them says the bar
cannot be ENTERED.** `SC_KEYMENU` with `wParam == 0` matches nothing, activates the menu
bar exactly as F10 does, and leaves the keyboard to walk it — cross-process, without the
foreground, into an application nobody is touching. The gap between "no mnemonic" and "no
route" went unexamined for four tickets because the first three facts are so convincing.

So the ladder is: the real application's pixels under the gesture the product ships
*(--submenu, --dropdown with a human)* → the real application's pixels under a gesture it
also has *(--dropdown-drive)* → the platform's pixels for our reproduction of the request
*(--accel, --submenu-probe, --dropdown-probe)* → the request read from source. The second
rung is new and is **not** interchangeable with the first: #108 measured the two gestures
placing the same drop-down 62 px apart in one of the rule's three branches.

One click measures two branches when Fiji is parked low on the screen, which is what
`menubar_fiji.js` is for: a short drop-down still fits below the band and a tall one has
to flip above it. It also re-confirmed three popup constants for free — `Window` and
`Plugins` came out at exactly the 180 px and 1168 px their item counts predict at the
pinned 26 px item, 9 px separator and 3 px inset.

`--dropdown-probe` covers all four branches without Fiji. Its **two horizontal clamps are
no longer the only ones**: they need the bar within a drop-down's width of a monitor edge,
which cannot be had from a window a person is using — but a driven sweep moves the frame
itself with `SetWindowPos`, so `--dropdown-drive` reaches both on Fiji, along with the
below branch's `<=` boundary and a second menu in the third branch. Three of the four
things #108 was left owing, in one launch, because parking stopped costing a relaunch.

WHAT THIS IS STILL NOT
----------------------
~~No check-mark glyph: that is a 26x26 1-bpp `CHECK_BITMAP` resource inside `awt.dll`,
`StretchBlt`'d into the gutter, and shipping a glyph derived from it is a licensing
question before it is a measurement. It has its own ticket.~~ **`--check` has it (#22),
and it needed nothing from `awt.dll`:** the glyph is 21 pixels of the checked `16-bit`
row of `REFERENCE`, so the pane diffs PyFiji's against those pixels and no JRE is
involved. The licensing question was real and is answered in ADR 0006; it was just never
the obstacle to *knowing the pattern*. Nothing about a popup **too
tall for the screen**, where Windows clamps it and draws scroll arrows — also its own
ticket, and the boundary both placement rules stop at. And nothing about Windows' menu
fade.
"""
import csv
import ctypes as C
import itertools
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw

from pyfiji import fiji_menubar

REFERENCE = "docs/wayfinder/menupopup-fiji-169x239.png"
ACCEL_REFERENCE = "docs/wayfinder/menupopup-accel-264x161.png"
SUBMENU_REFERENCE = "docs/wayfinder/menupopup-submenu-338x343.png"
DROPDOWN_REFERENCE = "docs/wayfinder/menubar-dropdown-641x215.png"
SHEET = "docs/wayfinder/menupopup-pyfiji-vs-fiji.png"
FIJI_TITLE = "(Fiji Is Just) ImageJ"
MARKER = os.path.join(os.environ.get("TEMP", "."), "pyfiji_menupopup_open.txt")

#: What the `--accel` probe puts in its popup, as (label, shortcut key, shift,
#: enabled). Chosen so the widest *item* is not the one with the widest label:
#: `Show All` + `Ctrl+Close Bracket` requests 56 + 13 + 124 + 13 = 206 where
#: `Open Next` + `Ctrl+Shift+O` requests only 177. That is the case Qt's own layout
#: gets wrong — it adds the widest accelerator in the menu to the widest label in the
#: menu, which are different items here — so it is the case worth photographing.
ACCEL_ITEMS = [("Open...", "o", False, True),
               ("Open Next", "o", True, True),
               ("Show Info...", None, False, True),
               ("-", None, False, True),
               ("Show All", "]", False, True),
               ("a disabled item", "w", False, False)]

#: How to read `REFERENCE`. It is Fiji's own popup with an 8 px margin around a
#: 153x223 window whose client began 3 px in, so the first item's top-left is at
#: (11, 11). The item list is `menupopup_fiji.js`'s rather than one of ij1's menus —
#: what is being measured is the renderer, not the contents.
REFERENCE_MARGIN = 8
REFERENCE_ITEM_W = 147
REFERENCE_SEPARATOR_INDEX = 4
REFERENCE_ITEMS = ["8-bit", "16-bit", "32-bit", "8-bit Color", "-",
                   "Show Info...", "Properties...", "a disabled item", "Adjust"]

try:
    import ctypes.wintypes as W
except (ImportError, ValueError, AttributeError):
    class _NoWintypes:
        """Stand-in for ctypes.wintypes off Windows, so the module imports."""

        class RECT(C.Structure):
            _fields_ = [("left", C.c_long), ("top", C.c_long),
                        ("right", C.c_long), ("bottom", C.c_long)]

        class POINT(C.Structure):
            _fields_ = [("x", C.c_long), ("y", C.c_long)]

        class SIZE(C.Structure):
            _fields_ = [("cx", C.c_long), ("cy", C.c_long)]

        BOOL = C.c_int
        BYTE = C.c_ubyte
        WORD = C.c_ushort
        DWORD = C.c_ulong
        LONG = C.c_long
        UINT = C.c_uint
        LPARAM = C.c_longlong
        WPARAM = C.c_ulonglong
        HANDLE = HWND = HDC = HMENU = HBRUSH = HBITMAP = HGDIOBJ = C.c_void_p
        HINSTANCE = LPVOID = LPWSTR = LPCWSTR = C.c_void_p

        def __getattr__(self, name):
            return C.c_void_p

    W = _NoWintypes()


class _NoFn:
    restype = argtypes = None

    def __init__(self, name: str):
        self._name = name

    def __call__(self, *args, **kwargs):
        raise OSError(f"{self._name}: Windows only")


class _NoDll:
    def __init__(self, name: str):
        self._name = name

    def __getattr__(self, fn: str):
        return _NoFn(f"{self._name}.{fn}")


_dll = C.WinDLL if hasattr(C, "WinDLL") else (lambda name, **_kw: _NoDll(name))
u32 = _dll("user32", use_last_error=True)
gdi = _dll("gdi32", use_last_error=True)

# Handles are 64-bit. Without argtypes ctypes passes them as C int and a handle above
# 2^31 raises OverflowError partway through a run, which looks like a bug in the
# measurement rather than in the binding. Same hazard as `tools/menuband.py`.
for _f, _rt, _at in (
    (u32.GetDC, W.HDC, [W.HWND]),
    (u32.GetWindowDC, W.HDC, [W.HWND]),
    (u32.ReleaseDC, C.c_int, [W.HWND, W.HDC]),
    (u32.SendMessageW, C.c_longlong, [W.HWND, W.UINT, C.c_ulonglong, C.c_longlong]),
    # Cross-process into a *modal* menu loop, so timed rather than blocking: if the
    # other process were wedged, a bare SendMessageW would wedge this one too.
    (u32.SendMessageTimeoutW, C.c_longlong,
     [W.HWND, W.UINT, C.c_ulonglong, C.c_longlong, W.UINT, W.UINT, C.c_void_p]),
    (u32.MonitorFromWindow, W.HANDLE, [W.HWND, W.DWORD]),
    (u32.GetMonitorInfoW, W.BOOL, [W.HANDLE, C.c_void_p]),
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
    # The owner-draw probe's own calls. `DefWindowProcW` is the one that actually bit:
    # undeclared, its HWND argument raised OverflowError from inside the callback, where
    # the traceback names the wndproc and says nothing about a handle.
    (u32.DefWindowProcW, C.c_longlong, [W.HWND, W.UINT, C.c_ulonglong, C.c_longlong]),
    (u32.FillRect, C.c_int, [W.HDC, C.c_void_p, W.HBRUSH]),
    (u32.SetTimer, C.c_ulonglong, [W.HWND, C.c_ulonglong, W.UINT, C.c_void_p]),
    (u32.KillTimer, W.BOOL, [W.HWND, C.c_ulonglong]),
    (u32.EndMenu, W.BOOL, []),
    (u32.CreatePopupMenu, W.HMENU, []),
    (u32.AppendMenuW, W.BOOL, [W.HMENU, W.UINT, C.c_ulonglong, W.LPCWSTR]),
    (u32.SetMenuItemInfoW, W.BOOL, [W.HMENU, W.UINT, W.BOOL, C.c_void_p]),
    (u32.TrackPopupMenu, W.BOOL, [W.HMENU, W.UINT, C.c_int, C.c_int, C.c_int,
                                  W.HWND, C.c_void_p]),
    # #108's three extra routes into a menu bar. `WindowFromPoint` takes the POINT by
    # value, and `SendInput`'s third argument is the size of one INPUT rather than of the
    # array -- both silently wrong if left at the default int.
    (u32.TrackPopupMenuEx, W.BOOL, [W.HMENU, W.UINT, C.c_int, C.c_int, W.HWND,
                                    C.c_void_p]),
    (u32.GetSubMenu, W.HMENU, [W.HMENU, C.c_int]),
    (u32.PostMessageW, W.BOOL, [W.HWND, W.UINT, C.c_ulonglong, C.c_longlong]),
    (u32.DispatchMessageW, C.c_longlong, [C.c_void_p]),
    (u32.SendInput, W.UINT, [W.UINT, C.c_void_p, C.c_int]),
    (u32.WindowFromPoint, W.HWND, [W.POINT]),
    (u32.GetCursorPos, W.BOOL, [C.c_void_p]),
    (u32.SetCursorPos, W.BOOL, [C.c_int, C.c_int]),
    (u32.SetWindowPos, W.BOOL, [W.HWND, W.HWND, C.c_int, C.c_int, C.c_int, C.c_int,
                                W.UINT]),
    (u32.DestroyMenu, W.BOOL, [W.HMENU]),
    (u32.DestroyWindow, W.BOOL, [W.HWND]),
    (u32.SetForegroundWindow, W.BOOL, [W.HWND]),
    (u32.GetMenu, W.HMENU, [W.HWND]),
    (u32.CreateMenu, W.HMENU, []),
    (gdi.CreateSolidBrush, W.HBRUSH, [W.DWORD]),
    (gdi.SetBkMode, C.c_int, [W.HDC, C.c_int]),
    (gdi.SetTextColor, W.DWORD, [W.HDC, W.DWORD]),
    (gdi.SetTextAlign, W.UINT, [W.HDC, W.UINT]),
    (gdi.TextOutW, W.BOOL, [W.HDC, C.c_int, C.c_int, W.LPCWSTR, C.c_int]),
    (gdi.GetTextExtentPoint32W, W.BOOL, [W.HDC, W.LPCWSTR, C.c_int, C.c_void_p]),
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
#: The two that open a hierarchy. Same undocumented `MN_*` family as `MN_GETHMENU`,
#: and deliberately *not* `MN_BUTTONUP` (0x01EF) or `MN_DBLCLK` (0x01F1), which are
#: the ones that would activate an item.
MN_OPENHIERARCHY, MN_SELECTITEM, MN_CANCELMENUS = 0x01E3, 0x01E5, 0x01E6
SMTO_ABORTIFHUNG = 0x0002
MONITOR_DEFAULTTONEAREST = 0x0002
MIIM_TYPE, MFT_SEPARATOR, MIIM_SUBMENU = 0x0010, 0x0800, 0x0004
POPUP_CLASS = "#32768"
ENUMPROC = getattr(C, "WINFUNCTYPE", C.CFUNCTYPE)(W.BOOL, W.HWND, W.LPARAM)


class MONITORINFO(C.Structure):
    _fields_ = [("cbSize", W.DWORD), ("rcMonitor", W.RECT), ("rcWork", W.RECT),
                ("dwFlags", W.DWORD)]


def monitor_rect(hwnd):
    """The rect of the monitor `hwnd` sits on, right/bottom exclusive.

    Windows flips a submenu at the *monitor* edge, not the desktop's -- measured at
    x=2380 on a 2560-wide primary with a second screen continuing to 5120, where it
    flipped rather than spilling across. So the fitting test needs this, not
    `SM_CXSCREEN`.
    """
    mi = MONITORINFO()
    mi.cbSize = C.sizeof(mi)
    if not u32.GetMonitorInfoW(u32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST),
                               C.byref(mi)):
        raise RuntimeError(f"GetMonitorInfo failed: {C.get_last_error()}")
    r = mi.rcMonitor
    return (r.left, r.top, r.right, r.bottom)


def work_rect(hwnd):
    """The WORK AREA of the monitor `hwnd` sits on -- the monitor less the taskbar.

    Not what any placement rule here uses, and recorded for exactly that reason. A clamp
    to the work area and a clamp to the monitor are the same reading wherever the two
    edges coincide, and on this desktop they coincide **horizontally** and differ by 48 px
    **vertically** -- so a reading that lands on the monitor's bottom says the positioner
    took the monitor, and no reading of a right-hand clamp here can tell the two apart
    ([#114](https://github.com/aseeber/PyFiji/issues/114)). Measuring it is what turns
    that from an assumption into a stated limit.
    """
    mi = MONITORINFO()
    mi.cbSize = C.sizeof(mi)
    if not u32.GetMonitorInfoW(u32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST),
                               C.byref(mi)):
        raise RuntimeError(f"GetMonitorInfo failed: {C.get_last_error()}")
    r = mi.rcWork
    return (r.left, r.top, r.right, r.bottom)


def open_hierarchy(hwnd, index, timeout=2000):
    """Select item `index` in an open popup and open its submenu. No synthetic input.

    Both messages go to one named `#32768` window rather than to the desktop, which is
    what makes this work cross-process where `keybd_event`, `WM_SYSCOMMAND`/`SC_KEYMENU`
    and `java.awt.Robot` all failed on this machine. `MN_SELECTITEM` highlights and
    `MN_OPENHIERARCHY` opens; neither activates, so a menu whose items have real
    listeners is still safe to measure this way.
    """
    got = C.c_ulonglong()
    for msg, wp in ((MN_SELECTITEM, index), (MN_OPENHIERARCHY, 0)):
        if not u32.SendMessageTimeoutW(hwnd, msg, wp, 0, SMTO_ABORTIFHUNG, timeout,
                                       C.byref(got)):
            return False
    return True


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


def rect_tuple(fn, *args):
    """`fn(*args, &RECT)` as an exclusive `(left, top, right, bottom)`."""
    r = W.RECT()
    fn(*args, C.byref(r))
    return (r.left, r.top, r.right, r.bottom)


def window_rect(hwnd):
    return rect_tuple(u32.GetWindowRect, hwnd)


def client_rect(hwnd):
    """The client area in SCREEN coordinates, which `GetClientRect` alone never gives."""
    org = W.POINT(0, 0)
    u32.ClientToScreen(hwnd, C.byref(org))
    _, _, width, height = rect_tuple(u32.GetClientRect, hwnd)
    return (org.x, org.y, org.x + width, org.y + height)


def painted_window_pixels(hwnd, rect, tries=20, delay=0.05):
    """A window's own `GetWindowDC` pixels, retried until it has actually painted.

    A `#32768` exists and reports its geometry before it has drawn anything, and until
    then the redirection surface is all zero -- which looks exactly like the black
    `PrintWindow` returns for a composited window and is nothing of the kind. Same
    validate-the-capture habit as `tools/capture.py`, for a different reason.
    """
    for _ in range(tries):
        dc = u32.GetWindowDC(hwnd)
        try:
            arr = blit(dc, 0, 0, rect[2] - rect[0], rect[3] - rect[1])
        finally:
            u32.ReleaseDC(hwnd, dc)
        if arr is not None and arr.any():
            return arr
        time.sleep(delay)
    return None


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
    # `rect`, `origin` and `monitor` are recorded rather than re-queried later: a popup
    # is transient, and anything that closes it -- including this module's own
    # `MN_CANCELMENUS` -- turns a later `GetWindowRect` into a silent zero or an invalid
    # handle. Everything a caller needs about *where* it was has to be taken now.
    return {"hwnd": hwnd, "hmenu": hmenu, "window": (right - left, bottom - top),
            "client": (client.right, client.bottom), "client_inset": inset,
            "items": items, "pixels": pixels, "margin": margin,
            "window_dc": through_window_dc, "rect": (left, top, right, bottom),
            "origin": (origin.x, origin.y), "monitor": monitor_rect(hwnd)}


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


def marker_values(path=MARKER):
    """The `key value…` lines `menupopup_fiji.js` writes beside its first line.

    A dict of tuples of ints, except `case`, which stays a string. The first line is
    prose and has no key, so it drops out on the length test — which is also what keeps
    an older marker (one line, no values) readable rather than a crash.
    """
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) < 2:
                continue
            if parts[0] == "case":
                out["case"] = parts[1]
                continue
            try:
                out[parts[0]] = tuple(int(p) for p in parts[1:])
            except ValueError:
                continue
    return out


def capture_origin(timeout=180.0, out=sys.stdout):
    """Where AWT and Windows put a popup raised at a point (#72).

    The third placement rule, beside `dropdown_origin` (#25) and `submenu_origin` (#23),
    and the one the image canvas needs: `ImageCanvas.handlePopupMenu` ends in
    `popup.show(this, sx, sy)` (`ImageCanvas.java:1333`) with the point in the canvas's
    own coordinates. Nothing here has ever measured what becomes of that point.

    Measured on Fiji rather than on a probe of our own because **the question has an AWT
    half**: `WPopupMenuPeer` converts the component-relative point to screen coordinates
    and chooses the `TrackPopupMenu` alignment flags, and only the real thing can be
    asked which. The origin component is Fiji's frame rather than a canvas, which costs
    nothing — `PopupMenu.show` takes any showing component and the conversion is the
    same — and saves opening an image inside a measurement.

    Returns `(measured, values)`, where `values` is the marker's own record of what was
    asked for. Closes the popup afterwards, so `popup.show()` returns and the script
    reaches its `halt(0)`.
    """
    measured = capture(timeout=timeout, out=out)
    if measured is None:
        return None
    values = marker_values()
    if "requested" not in values:
        print("  the marker carries no `requested` line — is the JS up to date?", file=out)
        return None
    u32.SendMessageTimeoutW(measured["hwnd"], MN_CANCELMENUS, 0, 0, SMTO_ABORTIFHUNG,
                            2000, C.byref(C.c_ulonglong()))
    return measured, values


#: One row per case, keyed by the case name so a re-run replaces its own row rather than
#: appending a second. Three cases: two interior points, which is what separates an offset
#: from a coincidence, and one close enough to the monitor's corner that Windows cannot
#: honour it.
ORIGIN_TSV = "docs/wayfinder/menupopup-origin.tsv"
ORIGIN_COLUMNS = ("case", "component_x", "component_y", "at_x", "at_y",
                  "requested_x", "requested_y", "window_l", "window_t",
                  "window_r", "window_b", "delta_x", "delta_y",
                  "client_inset_x", "client_inset_y",
                  "monitor_l", "monitor_t", "monitor_r", "monitor_b", "items")


def report_origin(pair, out=sys.stdout, path=ORIGIN_TSV):
    """Print the delta and keep the row. `delta` is the whole measurement."""
    measured, values = pair
    left, top, right, bottom = measured["rect"]
    rx, ry = values["requested"]
    row = {
        "case": values.get("case", "?"),
        "component_x": values["component"][0], "component_y": values["component"][1],
        "at_x": values["at"][0], "at_y": values["at"][1],
        "requested_x": rx, "requested_y": ry,
        "window_l": left, "window_t": top, "window_r": right, "window_b": bottom,
        "delta_x": left - rx, "delta_y": top - ry,
        "client_inset_x": measured["client_inset"][0],
        "client_inset_y": measured["client_inset"][1],
        "monitor_l": measured["monitor"][0], "monitor_t": measured["monitor"][1],
        "monitor_r": measured["monitor"][2], "monitor_b": measured["monitor"][3],
        "items": len(measured["items"]),
    }
    print(f"\n== popup origin: {row['case']} ==", file=out)
    print(f"  asked for {rx},{ry}  (component at {row['component_x']},"
          f"{row['component_y']} plus {row['at_x']},{row['at_y']})", file=out)
    print(f"  window at {left},{top} .. {right},{bottom}  "
          f"({right - left}x{bottom - top})", file=out)
    print(f"  delta {row['delta_x']},{row['delta_y']}   client inset "
          f"{row['client_inset_x']},{row['client_inset_y']}", file=out)
    print(f"  monitor {row['monitor_l']},{row['monitor_t']} .. "
          f"{row['monitor_r']},{row['monitor_b']}", file=out)

    rows = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            reader = csv.DictReader(f, delimiter="\t")
            for old in reader:
                rows[old["case"]] = old
    rows[row["case"]] = {k: str(v) for k, v in row.items()}
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, ORIGIN_COLUMNS, delimiter="\t",
                               lineterminator="\n")
        writer.writeheader()
        for value in rows.values():
            writer.writerow(value)
    print(f"wrote {path}", file=out)
    return row


def submenu_parent_index(hmenu):
    """The index of the first `MF_POPUP` item in an `HMENU`, or None."""
    for index in range(u32.GetMenuItemCount(hmenu)):
        info = MENUITEMINFOW()
        info.cbSize, info.fMask = C.sizeof(info), MIIM_SUBMENU
        if u32.GetMenuItemInfoW(hmenu, index, True, C.byref(info)) and info.hSubMenu:
            return index
    return None


def capture_scrolled(timeout=240.0, out=sys.stdout):
    """`capture_submenu` again, for a submenu long enough that Windows has to clamp it.

    Not a second mechanism, deliberately: run `menupopup_fiji.js` with
    `PYFIJI_SUBMENU_ITEMS=70` and the same `MN_OPENHIERARCHY` route opens a submenu whose
    natural height is 1826 px on a 1440-tall monitor, so Windows shortens it and puts its
    own scroll arrows on. Nothing Fiji *ships* overflows a 1440 screen — its longest is
    `File ▸ Import` at 53 rows and 1384 px — so asking Fiji for a longer one is the only
    way to reach the surface at rung 1 here. See `report_scrolled`.
    """
    return capture_submenu(timeout=timeout, out=out)


def capture_submenu(timeout=180.0, out=sys.stdout):
    """Open the submenu of Fiji's *own* popup and measure where Windows put it.

    The strongest rung available for this question: the parent popup is a real
    `java.awt.PopupMenu`, its child a real `java.awt.Menu`, both `MF_POPUP |
    MF_OWNERDRAW` exactly as a menu-bar drop-down's would be, and Windows placed the
    child. Nothing here is our reproduction of AWT's request.

    Returns `(parent, child, parent_index)` where the first two are
    `measure_open_popup` dicts.
    """
    print(f"waiting for {MARKER}\n  run tools/menupopup_fiji.js in Fiji "
          f"(PYFIJI_SUBMENU_ITEMS sets the submenu's length)", file=out)
    deadline = time.time() + timeout
    while time.time() < deadline and not os.path.exists(MARKER):
        time.sleep(0.25)
    if not os.path.exists(MARKER):
        print("  Fiji never reported a popup open", file=out)
        return None
    # The marker is written *before* `popup.show()` -- it has to be, since the show is
    # modal -- so it announces an intention, not a window. A single sleep after it is a
    # race, and the losing side looks like "the menu never opened".
    for _ in range(40):
        time.sleep(0.25)
        found = open_popups()
        if found:
            break
    if len(found) != 1:
        print(f"  expected exactly one popup, found {len(found)}", file=out)
        return None
    phwnd, _prect = found[0]
    index = submenu_parent_index(u32.SendMessageW(phwnd, MN_GETHMENU, 0, 0))
    if index is None:
        print("  that popup has no MF_POPUP item to open", file=out)
        return None
    if not open_hierarchy(phwnd, index):
        print("  MN_SELECTITEM/MN_OPENHIERARCHY were not answered", file=out)
        return None
    time.sleep(0.5)
    found = open_popups()
    if len(found) != 2:
        print(f"  expected two popups after opening the hierarchy, found "
              f"{len(found)}", file=out)
        return None
    # FindWindowEx walks the z-order, so identify the parent by its handle rather than
    # by position in the list -- the child is on top and comes first.
    parent = next(r for r in found if r[0] == phwnd)
    child = next(r for r in found if r[0] != phwnd)
    result = measure_open_popup(*parent), measure_open_popup(*child), index
    # A picture of *both*, because the finding is a relationship between them and a crop
    # of either one cannot show it. Composited from the two popups' own `GetWindowDC`
    # surfaces at their measured offsets rather than read off the screen: a screen read
    # of the union does work -- both borders land where the measurement says -- but the
    # gap between the two popups is whatever happened to be behind them, which on this
    # desktop is the always-on-top browser. So each popup's pixels are its own, the
    # space between them is the field colour, and the only thing the composite asserts
    # about that space is the geometry that put the two rectangles there.
    union = (min(parent[1][0], child[1][0]) - REFERENCE_MARGIN,
             min(parent[1][1], child[1][1]) - REFERENCE_MARGIN,
             max(parent[1][2], child[1][2]) + REFERENCE_MARGIN,
             max(parent[1][3], child[1][3]) + REFERENCE_MARGIN)
    canvas = np.full((union[3] - union[1], union[2] - union[0], 3),
                     fiji_menubar.POPUP_BACKGROUND, np.uint8)
    for measured, (_, rect) in zip(result[:2], (parent, child), strict=False):
        dc = measured["window_dc"]
        if dc is None or not dc.any():
            canvas = None
            break
        x, y = rect[0] - union[0], rect[1] - union[1]
        canvas[y:y + dc.shape[0], x:x + dc.shape[1]] = dc
    result[0]["pair_pixels"] = canvas
    result[0]["pair_origin"] = (union[0], union[1])
    # Close it, so `popup.show()` returns and the script reaches its `halt(0)`. Without
    # this Fiji sits on a modal menu forever and has to be killed -- which is safe for
    # IJ_Prefs.txt either way, since nothing writes it until `quit()`, but it leaves a
    # process behind and the next run then finds two popups and gives up.
    u32.SendMessageTimeoutW(phwnd, MN_CANCELMENUS, 0, 0, SMTO_ABORTIFHUNG, 2000,
                            C.byref(C.c_ulonglong()))
    return result


def report_submenu(measured, out=sys.stdout, source="Fiji's own popup"):
    """A parent/child pair against `fiji_menubar.submenu_origin`."""
    parent, child, index = measured
    inset = fiji_menubar.POPUP_CLIENT_INSET
    ox, oy = parent["origin"]
    _, _, ix, iy, iw, ih = parent["items"][index]
    item = (ox + ix, oy + iy, ox + ix + iw, oy + iy + ih)
    prect, crect, screen = parent["rect"], child["rect"], parent["monitor"]
    size = (crect[2] - crect[0], crect[3] - crect[1])
    want = fiji_menubar.submenu_origin(prect, item, size, screen)
    got = (crect[0], crect[1])
    case = ("fits" if got == (item[2] - inset, item[1] - inset)
            else "flipped" if got[0] < prect[0] else "mirrored")
    print(f"\nSUBMENU PLACEMENT -- {source}", file=out)
    print(f"  monitor {screen}", file=out)
    print(f"  parent window {prect}  item {index} on screen {item}", file=out)
    print(f"  child  window {crect}  {size[0]}x{size[1]}", file=out)
    print(f"  client top-left {(got[0] + inset, got[1] + inset)}"
          f"  item top-right {(item[2], item[1])}"
          f"   {'abut' if got[0] + inset == item[2] else 'do NOT abut'}", file=out)
    print(f"  client bottom {got[1] + size[1] - inset}  item bottom {item[3]}"
          f"   {'abut' if got[1] + size[1] - inset == item[3] else 'do not abut'}",
          file=out)
    print(f"  submenu_origin says {want}, Windows did {got}"
          f"   {'agree' if want == got else 'DISAGREE'}   [{case}]", file=out)
    arr, at = parent.get("pair_pixels"), parent.get("pair_origin")
    if arr is not None and arr.any():
        border = fiji_menubar.POPUP_BORDER
        corners = {"parent": (prect[0] - at[0], prect[1] - at[1]),
                   "child": (crect[0] - at[0], crect[1] - at[1])}
        for which, (cx, cy) in corners.items():
            pixel = tuple(int(v) for v in arr[cy, cx])
            print(f"  {which} top-left corner in the capture {pixel}"
                  f"   {'agree' if pixel == border else f'DISAGREE (pinned {border})'}",
                  file=out)
    return want == got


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


# --------------------------------------------------------------------------
# The owner-draw probe, which is the only popup here that can show an accelerator
# --------------------------------------------------------------------------
WM_MEASUREITEM, WM_DRAWITEM, WM_TIMER, ODT_MENU = 0x002C, 0x002B, 0x0113, 1
MF_OWNERDRAW, MF_SEPARATOR, MF_GRAYED = 0x0100, 0x0800, 0x0001
MIIM_DATA = 0x0020
TPM_LEFTALIGN, TPM_TOPALIGN, TPM_RETURNCMD = 0x0000, 0x0000, 0x0100
SM_CXMENUCHECK = 71
COLOR_MENU, COLOR_MENUTEXT, COLOR_BTNHILIGHT, COLOR_BTNSHADOW = 4, 7, 20, 16
TA_RIGHT = 2
PROBE_AT = (240, 240)          # where on screen to open it


def capture_accel_probe(items=ACCEL_ITEMS, margin=REFERENCE_MARGIN):
    """An owner-draw popup with a real accelerator column, as Windows lays it out.

    Reproduces `AwtMenuItem::MeasureSelf` lines 563-583 and `DrawSelf` lines 428-465
    for the `IsTopMenu()`-false branch, then `TrackPopupMenu`s the result and
    photographs it. Returns a dict shaped like `measure_open_popup`'s.

    `TrackPopupMenu` is modal, so the measurement runs from a `WM_TIMER` dispatched
    inside its own message loop and calls `EndMenu` when it is done. Capture goes
    through the popup's `GetWindowDC` rather than the screen, so an always-on-top
    window over the probe cannot corrupt it.
    """
    # Imported here rather than at module scope so the rest of this module keeps
    # working when `tools/` is not on the path -- the tests import neither.
    from menuband import _WNDCLASSW, DRAWITEMSTRUCT, MEASUREITEMSTRUCT, WNDPROC, _arial_hfont
    k32 = C.WinDLL("kernel32", use_last_error=True)
    u32.CreateWindowExW.restype = W.HWND
    u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int,
                                    C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU,
                                    W.HINSTANCE, W.LPVOID]
    hfont = _arial_hfont()
    check = u32.GetSystemMetrics(SM_CXMENUCHECK)
    # awt_MenuItem.cpp:480 -- AdjustCheckWidth maps Vista's 15 back to XP's 13, and it
    # sets the label's x, the accelerator's right edge and the measured width at once.
    if check == 15:
        check = 13
    accel = {i: (fiji_menubar.accelerator_text(key, shift) if key else None)
             for i, (_, key, shift, _) in enumerate(items)}
    result = {}

    def advance(hdc, s):
        size = W.SIZE()
        gdi.GetTextExtentPoint32W(hdc, s, len(s), C.byref(size))
        return size

    def wndproc(hwnd, msg, wp, lp):
        if msg == WM_MEASUREITEM:
            mi = MEASUREITEMSTRUCT.from_address(lp)
            if mi.CtlType == ODT_MENU:
                index = mi.itemData
                label = items[index][0]
                hdc = u32.GetDC(hwnd)
                old = gdi.SelectObject(hdc, hfont)
                width = advance(hdc, label).cx + check
                if accel[index]:
                    # MeasureSelf:578-580 -- the accelerator's own advance *plus a
                    # second gutter*, which is what reserves the column.
                    width += advance(hdc, accel[index]).cx + check
                gdi.SelectObject(hdc, old)
                u32.ReleaseDC(hwnd, hdc)
                mi.itemWidth = width
                # Java's FontMetrics.getHeight(), not GDI's tmHeight: `SanSerif`
                # resolves to Dialog, whose height is 20 where Arial's is 18. A popup
                # honours this where the menu bar discards it.
                mi.itemHeight = 20 + 20 // 3
                return 1
        if msg == WM_DRAWITEM:
            di = DRAWITEMSTRUCT.from_address(lp)
            if di.CtlType == ODT_MENU:
                index = di.itemData
                label, _, _, enabled = items[index]
                selected = bool(di.itemState & 0x0001)          # ODS_SELECTED
                back = 13 if selected else COLOR_MENU           # COLOR_HIGHLIGHT
                brush = gdi.CreateSolidBrush(u32.GetSysColor(back))
                u32.FillRect(di.hDC, C.byref(di.rcItem), brush)
                gdi.DeleteObject(brush)
                old = gdi.SelectObject(di.hDC, hfont)
                gdi.SetBkMode(di.hDC, 1)                        # TRANSPARENT
                size = advance(di.hDC, label)
                # DrawSelf:431-438. textRect starts as rcItem verbatim; only `left`
                # moves, by the check gutter. `right` is untouched, which is what makes
                # the accelerator's edge a function of the item rectangle alone.
                left = di.rcItem.left + check
                y = (di.rcItem.top + di.rcItem.bottom - size.cy) // 2
                if not enabled and not selected:
                    gdi.SetTextColor(di.hDC, u32.GetSysColor(COLOR_BTNHILIGHT))
                    gdi.TextOutW(di.hDC, left + 1, y + 1, label, len(label))
                    gdi.SetTextColor(di.hDC, u32.GetSysColor(COLOR_BTNSHADOW))
                else:
                    gdi.SetTextColor(di.hDC, u32.GetSysColor(COLOR_MENUTEXT))
                gdi.TextOutW(di.hDC, left, y, label, len(label))
                if accel[index]:
                    # DrawSelf:449-465, the whole of it. Note the emboss above does
                    # NOT apply here -- AWT draws the shortcut once, in whatever colour
                    # the label's last SetTextColor left behind. Measured on the
                    # capture: `a disabled item` reaches row 18 and its `Ctrl+W`
                    # stops at 17.
                    #
                    # A latent AWT bug lives one call down and does not reach the
                    # target, recorded so nobody re-derives it. `AwtFont::drawMFString`
                    # (awt_Font.cpp:711-793) loops over the segments of a multi-font
                    # string doing `x += temp.cx` after each -- which under TA_RIGHT
                    # would right-align every segment at a *larger* x than the last.
                    # Harmless here because an accelerator string is ASCII and
                    # converts to a single segment, and every string ij1 can produce
                    # is.
                    text = accel[index]
                    prev = gdi.SetTextAlign(di.hDC, TA_RIGHT)
                    gdi.TextOutW(di.hDC, di.rcItem.right - check, y, text, len(text))
                    gdi.SetTextAlign(di.hDC, prev)
                gdi.SelectObject(di.hDC, old)
                return 1
        if msg == WM_TIMER:
            u32.KillTimer(hwnd, wp)
            found = open_popups()
            if found:
                phwnd, prect = found[0]
                result.update(_measure_probe_popup(phwnd, prect, margin))
            u32.EndMenu()
            return 0
        return u32.DefWindowProcW(hwnd, msg, wp, lp)

    proc = WNDPROC(wndproc)
    cls = "PyFijiMenuPopupProbe"
    wc = _WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.hInstance = k32.GetModuleHandleW(None)
    wc.lpszClassName = cls
    if not u32.RegisterClassW(C.byref(wc)):
        raise RuntimeError(f"RegisterClass failed: {C.get_last_error()}")
    hmenu = u32.CreatePopupMenu()
    for index, (label, _, _, enabled) in enumerate(items):
        if label == "-":
            u32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            continue
        flags = MF_OWNERDRAW | (0 if enabled else MF_GRAYED)
        u32.AppendMenuW(hmenu, flags, index + 1, label)
        # `itemID` is not a position, so the index has to travel in `dwItemData` --
        # the same problem AWT has and the same solution, stashing the peer pointer
        # there. Get it wrong and the labels land in the wrong slots, which still
        # looks like a plausible menu.
        mii = MENUITEMINFOW()
        mii.cbSize, mii.fMask, mii.dwItemData = C.sizeof(mii), MIIM_DATA, index
        u32.SetMenuItemInfoW(hmenu, index, True, C.byref(mii))
    hwnd = u32.CreateWindowExW(0, cls, "menu popup probe", 0x00CF0000,
                               40, 40, 200, 120, None, None, wc.hInstance, None)
    if not hwnd:
        raise RuntimeError(f"CreateWindowEx failed: {C.get_last_error()}")
    try:
        u32.SetForegroundWindow(hwnd)
        u32.SetTimer(hwnd, 1, 250, None)
        u32.TrackPopupMenu(hmenu, TPM_LEFTALIGN | TPM_TOPALIGN | TPM_RETURNCMD,
                           PROBE_AT[0], PROBE_AT[1], 0, hwnd, None)
        return result or None
    finally:
        u32.DestroyMenu(hmenu)
        u32.DestroyWindow(hwnd)
        u32.UnregisterClassW(cls, wc.hInstance)
        gdi.DeleteObject(hfont)


# --------------------------------------------------------------------------
# The same probe with a submenu, so the rule is re-checkable without Fiji (#23)
# --------------------------------------------------------------------------
MF_POPUP = 0x0010

#: The three cases, as (name, where to open the parent, how many items the child gets).
#: The positions are against the monitor the parent lands on, since Windows flips at the
#: monitor edge and not the desktop's; the item count is what makes the child too tall
#: to fit below, which is the only way to reach the mirrored branch.
SUBMENU_CASES = (("fits", (240, 240), 3),
                 ("no room right", (2380, 240), 3),
                 ("no room below", (240, 1000), 40))
SUBMENU_ITEMS = ("Brightness/Contrast...", "Window/Level...", "Color Balance...")


def submenu_labels(count):
    """`count` submenu labels, real ij1 ones first and then numbered repeats."""
    return [SUBMENU_ITEMS[i] if i < len(SUBMENU_ITEMS)
            else f"{SUBMENU_ITEMS[0]} {i}" for i in range(count)]


def probe_submenu(at, sub_items=SUBMENU_ITEMS, out=sys.stdout):
    """Open an owner-draw popup with a real `MF_POPUP` submenu, and measure both.

    Rung 2 for a question Fiji itself answered at rung 1 -- kept because it re-checks
    `fiji_menubar.submenu_origin` at any screen position with no Fiji running, which is
    what a future session needs when the rule is the thing in doubt. Windows still does
    all the positioning; only the request is ours.

    The submenu is opened with `MN_SELECTITEM` + `MN_OPENHIERARCHY` from a `WM_TIMER`
    dispatched inside `TrackPopupMenu`'s own modal loop -- the same messages the Fiji
    driver uses, here going to a window we created.
    """
    from menuband import _WNDCLASSW, DRAWITEMSTRUCT, MEASUREITEMSTRUCT, WNDPROC, _arial_hfont
    k32 = C.WinDLL("kernel32", use_last_error=True)
    u32.CreateWindowExW.restype = W.HWND
    u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int,
                                    C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU,
                                    W.HINSTANCE, W.LPVOID]
    hfont = _arial_hfont()
    check = u32.GetSystemMetrics(SM_CXMENUCHECK)
    if check == 15:
        check = 13
    parent_items = ["8-bit", "16-bit", "32-bit", "Adjust", "-", "Show Info..."]
    sub_at = parent_items.index("Adjust")
    labels = {}
    result = {}

    def advance(hdc, s):
        size = W.SIZE()
        gdi.GetTextExtentPoint32W(hdc, s, len(s), C.byref(size))
        return size

    def wndproc(hwnd, msg, wp, lp):
        if msg == WM_MEASUREITEM:
            mi = MEASUREITEMSTRUCT.from_address(lp)
            if mi.CtlType == ODT_MENU:
                hdc = u32.GetDC(hwnd)
                old = gdi.SelectObject(hdc, hfont)
                mi.itemWidth = advance(hdc, labels[mi.itemData]).cx + check
                gdi.SelectObject(hdc, old)
                u32.ReleaseDC(hwnd, hdc)
                mi.itemHeight = 20 + 20 // 3
                return 1
        if msg == WM_DRAWITEM:
            di = DRAWITEMSTRUCT.from_address(lp)
            if di.CtlType == ODT_MENU:
                label = labels[di.itemData]
                selected = bool(di.itemState & 0x0001)
                brush = gdi.CreateSolidBrush(
                    u32.GetSysColor(13 if selected else COLOR_MENU))
                u32.FillRect(di.hDC, C.byref(di.rcItem), brush)
                gdi.DeleteObject(brush)
                old = gdi.SelectObject(di.hDC, hfont)
                gdi.SetBkMode(di.hDC, 1)
                size = advance(di.hDC, label)
                gdi.SetTextColor(di.hDC, u32.GetSysColor(COLOR_MENUTEXT))
                gdi.TextOutW(di.hDC, di.rcItem.left + check,
                             (di.rcItem.top + di.rcItem.bottom - size.cy) // 2,
                             label, len(label))
                gdi.SelectObject(di.hDC, old)
                return 1
        if msg == WM_TIMER:
            u32.KillTimer(hwnd, wp)
            found = open_popups()
            if wp == 1 and found:
                # Recorded now, while there is exactly one popup: once the child is up,
                # "which is the parent" cannot be told from the rects -- in the flipped
                # case both of them span the anchor point.
                result["parent"] = found[0][0]
                open_hierarchy(found[0][0], sub_at)
                u32.SetTimer(hwnd, 2, 300, None)
                return 0
            if len(found) == 2:
                result["popups"] = found
                # Taken while the window still exists: the monitor decides both
                # fallbacks, and after `EndMenu` there is no handle left to ask.
                result["monitor"] = monitor_rect(found[0][0])
            u32.EndMenu()
            return 0
        return u32.DefWindowProcW(hwnd, msg, wp, lp)

    proc = WNDPROC(wndproc)
    cls = "PyFijiSubmenuProbe"
    wc = _WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.hInstance = k32.GetModuleHandleW(None)
    wc.lpszClassName = cls
    if not u32.RegisterClassW(C.byref(wc)):
        raise RuntimeError(f"RegisterClass failed: {C.get_last_error()}")
    hsub = u32.CreatePopupMenu()
    for i, label in enumerate(sub_items):
        labels[100 + i] = label
        u32.AppendMenuW(hsub, MF_OWNERDRAW, 100 + i, label)
        mii = MENUITEMINFOW()
        mii.cbSize, mii.fMask, mii.dwItemData = C.sizeof(mii), MIIM_DATA, 100 + i
        u32.SetMenuItemInfoW(hsub, i, True, C.byref(mii))
    hmenu = u32.CreatePopupMenu()
    for i, label in enumerate(parent_items):
        if label == "-":
            u32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            continue
        labels[i] = label
        # For an MF_POPUP item the third argument is the child HMENU, not an id -- the
        # trap `fiji-vs-imagej1.md` names, and the reason the index has to ride in
        # dwItemData for these items as much as for the plain ones.
        u32.AppendMenuW(hmenu, MF_OWNERDRAW | (MF_POPUP if i == sub_at else 0),
                        hsub if i == sub_at else i + 1, label)
        mii = MENUITEMINFOW()
        mii.cbSize, mii.fMask, mii.dwItemData = C.sizeof(mii), MIIM_DATA, i
        u32.SetMenuItemInfoW(hmenu, i, True, C.byref(mii))
    hwnd = u32.CreateWindowExW(0, cls, "submenu probe", 0x00CF0000,
                               40, 40, 200, 120, None, None, wc.hInstance, None)
    if not hwnd:
        raise RuntimeError(f"CreateWindowEx failed: {C.get_last_error()}")
    try:
        u32.SetForegroundWindow(hwnd)
        u32.SetTimer(hwnd, 1, 250, None)
        u32.TrackPopupMenu(hmenu, TPM_LEFTALIGN | TPM_TOPALIGN | TPM_RETURNCMD,
                           at[0], at[1], 0, hwnd, None)
    finally:
        u32.DestroyMenu(hmenu)
        u32.DestroyWindow(hwnd)
        u32.UnregisterClassW(cls, wc.hInstance)
        gdi.DeleteObject(hfont)
    found = result.get("popups")
    if not found or len(found) != 2:
        return None
    parent = next((h, r) for h, r in found if h == result["parent"])
    child = next((h, r) for h, r in found if h != result["parent"])
    return parent, child, sub_at, result["monitor"]


def render_pyfiji_submenu(name="Image"):
    """PyFiji's drop-down and its first submenu, composited where the rule puts them.

    The counterpart to `menupopup-submenu-338x343.png`, and the thing that makes the
    placement reviewable by eye rather than only assertable: the same two rectangles in
    the same relationship, from PyFiji instead of from Fiji. Needs no Fiji and shows no
    window -- both menus are `grab()`bed, and `Ij1Menu._windows_origin` supplies the
    offset, so what is drawn is the position the widget would actually take.
    """
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.main_window import MainWindow

    def grab(menu):
        menu.ensurePolished()
        menu.resize(menu.sizeHint())
        img = menu.grab().toImage().convertToFormat(QImage.Format_RGB32)
        return np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
            img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()

    QApplication.instance() or QApplication([])
    win = MainWindow()
    win.ensurePolished()
    win.layout().activate()
    actions = win.menubar.actions()          # keep the wrappers alive; see render_pyfiji
    menu = next(a.menu() for a in actions if a.text() == name)
    parent = grab(menu)
    sub = next((a.menu() for a in menu.actions() if a.menu() is not None), None)
    if sub is None:
        return None, (win, actions)
    child = grab(sub)
    # Somewhere with room on both axes, so the composite shows the ordinary rule rather
    # than one of the two fallbacks.
    menu.move(REFERENCE_MARGIN, REFERENCE_MARGIN)
    origin = sub._windows_origin()
    if origin is None:
        return None, (win, actions)
    width = max(menu.x() + parent.shape[1], origin[0] + child.shape[1])
    height = max(menu.y() + parent.shape[0], origin[1] + child.shape[0])
    canvas = np.full((height + REFERENCE_MARGIN, width + REFERENCE_MARGIN, 3),
                     fiji_menubar.POPUP_BACKGROUND, np.uint8)
    for arr, (x, y) in ((parent, (menu.x(), menu.y())), (child, origin)):
        canvas[y:y + arr.shape[0], x:x + arr.shape[1]] = arr
    return canvas, (win, actions)


def report_submenu_probe(out=sys.stdout):
    """Every case in `SUBMENU_CASES` against the rule, with no Fiji involved."""
    print("\nSUBMENU PLACEMENT -- owner-draw probe, all three cases", file=out)
    for name, at, count in SUBMENU_CASES:
        measured = probe_submenu(at, submenu_labels(count))
        if not measured:
            print(f"  {name:15} the probe did not open two popups", file=out)
            continue
        (_, prect), (_, crect), index, screen = measured
        inset = fiji_menubar.POPUP_CLIENT_INSET
        size = (crect[2] - crect[0], crect[3] - crect[1])
        # The parent item's rect is arithmetic rather than another `GetMenuItemRect`
        # round trip: every item above `Adjust` in the probe's own list is a plain
        # `POPUP_ITEM_H` one, and each spans the client.
        top = prect[1] + inset + index * fiji_menubar.POPUP_ITEM_H
        item = (prect[0] + inset, top, prect[2] - inset,
                top + fiji_menubar.POPUP_ITEM_H)
        want = fiji_menubar.submenu_origin(prect, item, size, screen)
        got = (crect[0], crect[1])
        print(f"  {name:15} parent {prect} child {crect}"
              f"   rule {want}   {'agree' if want == got else f'DISAGREE {got}'}",
              file=out)


def _measure_probe_popup(hwnd, rect, margin):
    """`measure_open_popup` plus a `GetWindowDC` capture with a synthetic margin.

    The margin is drawn rather than read: the popup's own DC covers the window and
    nothing outside it, so the surrounding rows are filled with the field colour so the
    image indexes the same way `REFERENCE` does.
    """
    measured = measure_open_popup(hwnd, rect)
    left, top, right, bottom = rect
    ww, wh = right - left, bottom - top
    dc = measured["window_dc"]
    if dc is None or not dc.any():
        return measured
    framed = np.full((wh + 2 * margin, ww + 2 * margin, 3),
                     fiji_menubar.POPUP_BACKGROUND, np.uint8)
    framed[margin:margin + wh, margin:margin + ww] = dc
    measured["pixels"] = framed
    measured["margin"] = margin
    return measured


def report_accel(measured, out=sys.stdout):
    """The probe against the width formula, with an accelerator actually present."""
    if measured is None:
        print("\nACCEL PROBE -- no popup was captured", file=out)
        return
    from PySide6.QtGui import QFontMetrics
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui.fonts import ij_font
    QApplication.instance() or QApplication([])
    fm = QFontMetrics(ij_font(15))
    requests = []
    for label, key, shift, _ in ACCEL_ITEMS:
        if label == "-":
            continue
        text = fiji_menubar.accelerator_text(key, shift) if key else None
        requests.append(fiji_menubar.popup_item_width(
            fm.horizontalAdvance(label),
            fm.horizontalAdvance(text) if text else None))
    # This popup has a separator in it (index 3), which #26 found is worth 22 px.
    want = fiji_menubar.popup_width(requests, separator=True)
    client = measured["client"][0]
    print("\nACCEL PROBE -- owner-draw popup with a real shortcutLabel", file=out)
    print(f"  window {measured['window'][0]}x{measured['window'][1]}"
          f"  client {measured['client'][0]}x{measured['client'][1]}", file=out)
    print(f"  widest request {max(requests)} + pad "
          f"{fiji_menubar.popup_width_pad(separator=True)}"
          f" = {want}   granted {client}   "
          f"{'agree' if client == want else 'DISAGREE'}", file=out)
    print("  -- so the pad survives an accelerator; #20 measured it on a popup with a "
          "separator too, and --width-probe is where the two terms come from", file=out)
    heights = sorted({h for _, k, _, _, _, h in measured["items"] if k == "item"})
    print(f"  item heights {heights}   "
          f"{'agree' if heights == [fiji_menubar.POPUP_ITEM_H] else 'DISAGREE'}",
          file=out)
    pixels, margin = measured["pixels"], measured["margin"]
    if pixels is None or not pixels.any():
        print("  CAPTURE FAILED", file=out)
        return
    background = np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8)
    ox = margin + fiji_menubar.POPUP_CLIENT_INSET
    y = margin + fiji_menubar.POPUP_CLIENT_INSET
    for label, key, shift, _ in ACCEL_ITEMS:
        height = (fiji_menubar.POPUP_SEPARATOR_H if label == "-"
                  else fiji_menubar.POPUP_ITEM_H)
        cell = pixels[y:y + height, ox:ox + client]
        ink = np.any(cell != background, axis=2)
        if ink.any():
            rows, cols = np.nonzero(ink)
            text = fiji_menubar.accelerator_text(key, shift) if key else ""
            edge = client - fiji_menubar.POPUP_CHECK_GUTTER
            print(f"  {label:16s} ink rows {rows.min():2d}..{rows.max():2d}"
                  f"  cols {cols.min():3d}..{cols.max():3d}"
                  + (f"   accel {text!r} right edge should be < {edge}" if text else ""),
                  file=out)
        y += height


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
# Where a MENU-BAR DROP-DOWN goes: a probe of our own, and Fiji driven by a person (#25)
# --------------------------------------------------------------------------
WM_NCLBUTTONDOWN, HTMENU = 0x00A1, 5
WM_SYSCOMMAND, SC_KEYMENU, SC_MOUSEMENU = 0x0112, 0xF100, 0xF090
MIIM_FTYPE, MFT_OWNERDRAW = 0x0100, 0x0100
WM_KEYDOWN, VK_LEFT, VK_RIGHT, VK_DOWN = 0x0100, 0x25, 0x27, 0x28
HWND_TOPMOST, SWP_NOSIZE, SWP_NOMOVE = W.HWND(-1), 0x0001, 0x0002
SWP_NOZORDER, SWP_NOACTIVATE = 0x0004, 0x0010
INPUT_MOUSE = 0
MOUSEEVENTF_MOVE, MOUSEEVENTF_ABSOLUTE, MOUSEEVENTF_VIRTUALDESK = 0x0001, 0x8000, 0x4000
MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP = 0x0002, 0x0004
SM_XVIRTUALSCREEN, SM_YVIRTUALSCREEN = 76, 77
SM_CXVIRTUALSCREEN, SM_CYVIRTUALSCREEN = 78, 79
#: `TPM_LEFTALIGN` and `TPM_TOPALIGN` are both 0 -- named because the call reads as a
#: choice and it is one, just the default one.
TPM_LEFTALIGN, TPM_TOPALIGN = 0x0000, 0x0000
# COLOR_MENUBAR rather than COLOR_MENU for the band: separate system colours that merely
# happen to be equal here. Same distinction `tools/menuband.py` draws.
COLOR_MENUBAR, COLOR_HIGHLIGHT, COLOR_HIGHLIGHTTEXT = 30, 13, 14
DROPDOWN_MARKER = os.path.join(os.environ.get("TEMP", "."),
                               "pyfiji_dropdown_ready.txt")
DROPDOWN_DONE = os.path.join(os.environ.get("TEMP", "."),
                             "pyfiji_dropdown_done.txt")
BAR_LABELS = ("File", "Edit", "Image", "Process", "Analyze", "Plugins",
              "Window", "Help")
#: Indices 3 and 5 are absent on purpose: `Process` and `Plugins` share the mnemonic
#: `p`, and SC_KEYMENU with a duplicate cycles the bar's selection instead of dropping
#: a menu. Nothing about the rule depends on which item is used.
BAR_UNIQUE = (0, 1, 2, 4, 6, 7)
#: (name, where the probe window goes, which bar item, how many drop-down items).
#: The four cases are the four branches of `fiji_menubar.dropdown_origin`, and the
#: positions are chosen against a 2560x1440 primary: item 7 at x=2080 leaves the bar
#: wholly on the monitor while the drop-down would overflow it, which is the only way to
#: tell "clamped to the monitor" apart from "right-aligned to the item".
DROPDOWN_CASES = (("below", (40, 40), 2, 4),
                  ("clamped right", (2080, 40), 7, 4),
                  ("clamped left", (-100, 40), 0, 4),
                  ("above", (40, 1200), 2, 30),
                  ("fits neither", (40, 500), 2, 50))


def dropdown_items(count):
    """`count` drop-down labels, ij1's own `Image > Type` first."""
    base = ("8-bit", "16-bit", "32-bit", "8-bit Color")
    return tuple(base[i] if i < len(base) else f"{base[0]} {i}" for i in range(count))


class MOUSEINPUT(C.Structure):
    _fields_ = [("dx", C.c_long), ("dy", C.c_long), ("mouseData", W.DWORD),
                ("dwFlags", W.DWORD), ("time", W.DWORD),
                ("dwExtraInfo", C.POINTER(C.c_ulonglong))]


class INPUT(C.Structure):
    class _U(C.Union):
        _fields_ = [("mi", MOUSEINPUT), ("pad", C.c_byte * 32)]
    _anonymous_ = ("u",)
    _fields_ = [("type", W.DWORD), ("u", _U)]


class TPMPARAMS(C.Structure):
    _fields_ = [("cbSize", W.UINT), ("rcExclude", W.RECT)]


def click_bar_item(item, hwnd):
    """Left-click the centre of `item`, refusing unless that point belongs to `hwnd`.

    A real click is the one input a menu bar cannot be talked into by message, and it is
    the variable #108 had to isolate: every earlier probe case opened its drop-down with
    `SC_KEYMENU`, which is a *keyboard* route, where all eight of Fiji's readings were
    somebody's finger.

    **The refusal is the point of the function.** `SendInput` moves the real cursor on a
    real desktop, so a point that is not our own window would deliver a real click to
    whatever is there -- and on this desktop something usually is. The check names the
    window it found, because "refused" without a culprit reads as a bug in the probe.
    """
    x, y = (item[0] + item[2]) // 2, (item[1] + item[3]) // 2
    at_point = u32.WindowFromPoint(W.POINT(x, y))
    if at_point != hwnd:
        name, title = C.create_unicode_buffer(256), C.create_unicode_buffer(256)
        u32.GetClassNameW(at_point, name, 256)
        u32.GetWindowTextW(at_point, title, 256)
        raise RuntimeError(f"({x},{y}) belongs to {name.value!r} {title.value!r} rather "
                           f"than to the probe window -- refusing to click")
    origin = (u32.GetSystemMetrics(SM_XVIRTUALSCREEN),
              u32.GetSystemMetrics(SM_YVIRTUALSCREEN))
    span = (u32.GetSystemMetrics(SM_CXVIRTUALSCREEN),
            u32.GetSystemMetrics(SM_CYVIRTUALSCREEN))
    # Absolute coordinates are 0..65535 over the *virtual desktop* with VIRTUALDESK, which
    # this machine needs: two monitors, so the primary's own span is not the desktop's.
    base = MOUSEEVENTF_ABSOLUTE | MOUSEEVENTF_VIRTUALDESK
    flags = (MOUSEEVENTF_MOVE | base, MOUSEEVENTF_LEFTDOWN | base,
             MOUSEEVENTF_LEFTUP | base)
    buf = (INPUT * len(flags))()
    for slot, flag in zip(buf, flags, strict=False):
        slot.type = INPUT_MOUSE
        slot.mi = MOUSEINPUT(int((x - origin[0]) * 65535 / (span[0] - 1)),
                             int((y - origin[1]) * 65535 / (span[1] - 1)), 0, flag, 0, None)
    keep = W.POINT()
    u32.GetCursorPos(C.byref(keep))
    try:
        sent = u32.SendInput(len(flags), C.byref(buf), C.sizeof(INPUT))
        if sent != len(flags):
            raise RuntimeError(f"SendInput sent {sent} of {len(flags)}")
    finally:
        u32.SetCursorPos(keep.x, keep.y)


def _pump_until(result, key, tries=4000):
    """Drain messages until `key` appears in `result`, or `tries` runs out.

    `SendInput` does not block the way `SendMessageW(SC_KEYMENU)` does, so the timer that
    measures the popup from inside the menu's own modal loop needs somebody to dispatch it.
    """
    msg = C.create_string_buffer(64)
    for _ in range(tries):
        if key in result:
            return True
        while u32.PeekMessageW(msg, None, 0, 0, 1):
            u32.DispatchMessageW(msg)
        time.sleep(0.001)
    return key in result


def _track_beside_item(hmenu, index, item, hwnd, exclude):
    """Windows' positioner alone, with the bar item as `TPMPARAMS.rcExclude` (#108).

    `exclude` False passes no `TPMPARAMS` at all, which is the **control**: the same call
    at the same point, so whatever the exclude rect does is the exclude rect's doing and
    not `TrackPopupMenuEx`'s. It lands on the item's left edge; with the rect, the right.

    This is technique 5 -- drive the rule when the gesture cannot be caused -- and be exact
    about how much of the rule it reaches, because it is less than it first looks:

    * **The `x` in the neither-fits branch, exactly.** Given Fiji's own item rect and its
      1194 px popup it answers 1886, Fiji's pixel. That is what names the sideways move as
      Windows' ordinary "keep clear of the excluded rectangle" rather than an oddity.
    * **Not the branch structure.** Handed a popup that *does* fit above (44 rows, 1116 px)
      it still slides right, where Fiji's menu bar keeps the item's left edge. So this call
      excludes always and menu-bar tracking excludes only when it has run out of room; the
      two agree on one branch of two.
    * **Not the `y` at all.** It clamps to the **work area** (1392 here) where a menu-bar
      drop-down clamps to the **monitor** (1440). Reading its `y` would put a drop-down
      48 px too high.

    So it is evidence about *what* the move is and not about *when* Windows makes it, which
    is the half this cannot reach and the half #108 leaves open.
    """
    tpm = TPMPARAMS()
    tpm.cbSize = C.sizeof(tpm)
    tpm.rcExclude = W.RECT(*item)
    u32.TrackPopupMenuEx(u32.GetSubMenu(hmenu, index), TPM_LEFTALIGN | TPM_TOPALIGN,
                         item[0], item[3], hwnd, C.byref(tpm) if exclude else None)


def capture_dropdown_probe(index=2, at=(40, 40), items=None, bar=None, rows=None,
                           one_step=False, gesture="mnemonic", bar_item_height=None,
                           exclude_rect=None):
    """Open one bar item's drop-down on a probe window we own, and measure both rects.

    Returns a dict with the frame's `window`/`client`, every bar `item` rect, and the
    drop-down's `popup_window`/`popup_client`/`monitor` -- or None if nothing opened.

    Every argument past `items` exists for #108's sweep, and each one is a variable Fiji's
    own drop-down differs from this probe on somewhere. The defaults are #25's four cases,
    unchanged.

    * `bar` -- (label, laid-out width) per bar item, so the sweep can reproduce Fiji's own
      item rects while giving each item a *unique* mnemonic. `Process` and `Plugins` share
      `p`, and `SC_KEYMENU` with a duplicate cycles the bar's selection instead of dropping
      a menu, so Fiji's own labels cannot open Fiji's own sixth item.
    * `rows` -- one entry per drop-down row, None for a separator and an int for an item's
      requested width. Overrides `items` for sizing, which is the only way to ask for a
      popup of a given width *and* a given separator layout; `items` still supplies labels.
    * `one_step`, `gesture`, `bar_item_height`, `exclude_rect` -- see `DROPDOWN_SWEEP_CASES`.

    Two things here are load-bearing and neither is obvious.

    **The bar item is appended with `MF_POPUP` and turned owner-draw afterwards**, with
    `MIIM_FTYPE`/`MFT_OWNERDRAW`. Append it as `MF_OWNERDRAW` in one step, as AWT does,
    and `lpNewItem` becomes opaque item data rather than a string -- so the item has no
    label for Windows to find a mnemonic in, and `SC_KEYMENU` can never open it. Doing it
    in two steps keeps AWT's widths (they come from WM_MEASUREITEM either way) while
    leaving a real string behind for the mnemonic. The `&` never appears on screen.
    `one_step=True` builds it AWT's way instead and opens it by arrow key, which is what
    proved the creation style is not what moves the drop-down.

    **`SC_KEYMENU` is the only message that works.** `WM_NCLBUTTONDOWN` with `HTMENU`
    and `WM_SYSCOMMAND`/`SC_MOUSEMENU` both return instantly even on our own foreground
    window: menu-bar tracking wants real input state, where the `MN_*` family #23 used
    talks to an *already open* popup window. That asymmetry is why Fiji's own drop-down
    needs a human -- see `watch_fiji_dropdown`. `gesture="click"` is the exception that
    proves the rule rather than breaking it: real input *does* work, through `SendInput`,
    and it places the drop-down exactly where the message does.

    Like the accelerator probe, the measurement runs from a `WM_TIMER` dispatched inside
    the menu's own modal loop, and calls `EndMenu` when it is done.
    """
    # (label, the width AWT's `MeasureSelf` asks for) -- the *request*, not the laid-out
    # width, so the default path stays literally #25's and the sweep's Fiji-shaped bar
    # subtracts `ITEM_PADDING_X` itself rather than this instrument re-deriving it.
    bar = bar or tuple((label, fiji_menubar.LABEL_WIDTHS[label]) for label in BAR_LABELS)
    from menuband import _WNDCLASSW, DRAWITEMSTRUCT, MEASUREITEMSTRUCT, WNDPROC, _arial_hfont
    k32 = C.WinDLL("kernel32", use_last_error=True)
    u32.CreateWindowExW.restype = W.HWND
    u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int,
                                    C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU,
                                    W.HINSTANCE, W.LPVOID]
    items = items or dropdown_items(4)
    hfont = _arial_hfont()
    check = u32.GetSystemMetrics(SM_CXMENUCHECK)
    if check == 15:                                  # AdjustCheckWidth; see --accel
        check = 13
    result = {}

    def advance(hdc, s):
        size = W.SIZE()
        gdi.GetTextExtentPoint32W(hdc, s, len(s), C.byref(size))
        return size

    def wndproc(hwnd, msg, wp, lp):
        if msg == WM_MEASUREITEM:
            mi = MEASUREITEMSTRUCT.from_address(lp)
            if mi.CtlType == ODT_MENU:
                if mi.itemData >= 100:               # a drop-down item
                    if rows is not None:
                        mi.itemWidth = rows[mi.itemData - 100]
                    else:
                        hdc = u32.GetDC(hwnd)
                        old = gdi.SelectObject(hdc, hfont)
                        mi.itemWidth = fiji_menubar.popup_item_width(
                            advance(hdc, items[mi.itemData - 100]).cx)
                        gdi.SelectObject(hdc, old)
                        u32.ReleaseDC(hwnd, hdc)
                    mi.itemHeight = 20 + 20 // 3
                else:                                # a bar item; AWT's own request
                    mi.itemWidth = bar[mi.itemData][1]
                    # AWT's `MeasureSelf` gives a top-level item the band's height where
                    # this probe has always asked for a popup row's 26. Windows draws the
                    # band 19 either way, so the request is a difference between the two
                    # applications that no measured rect reveals -- and #108 swept it.
                    mi.itemHeight = bar_item_height or 20 + 20 // 3
                return 1
        if msg == WM_DRAWITEM:
            di = DRAWITEMSTRUCT.from_address(lp)
            if di.CtlType == ODT_MENU:
                top = di.itemData < 100
                at = di.itemData - 100
                label = (bar[di.itemData][0] if top else
                         items[at] if at < len(items) else str(at))
                selected = bool(di.itemState & 0x0001)          # ODS_SELECTED
                back = COLOR_HIGHLIGHT if selected else (
                    COLOR_MENUBAR if top else COLOR_MENU)
                brush = gdi.CreateSolidBrush(u32.GetSysColor(back))
                u32.FillRect(di.hDC, C.byref(di.rcItem), brush)
                gdi.DeleteObject(brush)
                old = gdi.SelectObject(di.hDC, hfont)
                gdi.SetBkMode(di.hDC, 1)                        # TRANSPARENT
                size = advance(di.hDC, label)
                # A bar item centres its label; a popup item indents by the gutter.
                x = ((di.rcItem.left + di.rcItem.right - size.cx) // 2 if top
                     else di.rcItem.left + check)
                y = (di.rcItem.top + di.rcItem.bottom - size.cy) // 2
                gdi.SetTextColor(di.hDC, u32.GetSysColor(
                    COLOR_HIGHLIGHTTEXT if selected else COLOR_MENUTEXT))
                gdi.TextOutW(di.hDC, x, y, label, len(label))
                gdi.SelectObject(di.hDC, old)
                return 1
        if msg == WM_TIMER:
            u32.KillTimer(hwnd, wp)
            found = open_popups(minimum=8)
            if found:
                phwnd, prect = found[0]
                result["popup_window"] = prect
                result["popup_client"] = client_rect(phwnd)
                result["monitor"] = monitor_rect(phwnd)
            u32.EndMenu()
            return 0
        return u32.DefWindowProcW(hwnd, msg, wp, lp)

    proc = WNDPROC(wndproc)
    cls = "PyFijiDropDownProbe"
    wc = _WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.hInstance = k32.GetModuleHandleW(None)
    wc.lpszClassName = cls
    wc.hbrBackground = gdi.CreateSolidBrush(0x00EDEDED)
    if not u32.RegisterClassW(C.byref(wc)):
        raise RuntimeError(f"RegisterClass failed: {C.get_last_error()}")
    hmenu = u32.CreateMenu()
    for i, (label, _request) in enumerate(bar):
        sub = u32.CreatePopupMenu()
        for j in range(len(rows) if rows is not None else len(items)):
            if rows is not None and rows[j] is None:
                # Not owner-draw: a separator Windows measures itself is what earns the
                # popup its second width pad (#26), so the sweep has to build real ones.
                u32.AppendMenuW(sub, MF_SEPARATOR, 0, None)
                continue
            u32.AppendMenuW(sub, MF_OWNERDRAW, 1000 + j,
                            items[j] if j < len(items) else str(j))
            mii = MENUITEMINFOW()
            mii.cbSize, mii.fMask, mii.dwItemData = C.sizeof(mii), MIIM_DATA, 100 + j
            u32.SetMenuItemInfoW(sub, j, True, C.byref(mii))
        if one_step:
            # `AwtMenu::AddItem`'s own call: `MF_OWNERDRAW | MF_POPUP` in one step with the
            # peer pointer as `lpNewItem`. No string, so no mnemonic -- which is why this
            # arm has to be opened by arrow key.
            u32.AppendMenuW(hmenu, MF_OWNERDRAW | MF_POPUP, sub, C.c_wchar_p(None))
            mii = MENUITEMINFOW()
            mii.cbSize, mii.fMask, mii.dwItemData = C.sizeof(mii), MIIM_DATA, i
            u32.SetMenuItemInfoW(hmenu, i, True, C.byref(mii))
            continue
        u32.AppendMenuW(hmenu, MF_POPUP, sub, "&" + label)
        mii = MENUITEMINFOW()
        mii.cbSize = C.sizeof(mii)
        mii.fMask = MIIM_DATA | MIIM_FTYPE
        mii.fType, mii.dwItemData = MFT_OWNERDRAW, i
        u32.SetMenuItemInfoW(hmenu, i, True, C.byref(mii))
    hwnd = u32.CreateWindowExW(0, cls, "drop-down probe", 0x00CF0000,
                               at[0], at[1], fiji_menubar.MENU_BAR_W + 16, 140,
                               None, hmenu, wc.hInstance, None)
    if not hwnd:
        raise RuntimeError(f"CreateWindowEx failed: {C.get_last_error()}")
    try:
        u32.ShowWindow(hwnd, 5)                      # SW_SHOW; needed for a real paint
        u32.UpdateWindow(hwnd)
        msgbuf = C.create_string_buffer(64)
        for _ in range(50):                          # drain, so WM_MEASUREITEM has run
            while u32.PeekMessageW(msgbuf, hwnd, 0, 0, 1):
                pass
        if gesture == "click":
            # The documented hazard: a browser sits permanently on top of this desktop, so
            # `WindowFromPoint` over the bar answers with its window and `click_bar_item`
            # refuses. `tools/capture.py` solves the same problem the same way.
            u32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)
        u32.SetForegroundWindow(hwnd)
        result["window"] = window_rect(hwnd)
        result["client"] = client_rect(hwnd)
        result["items"] = [rect_tuple(u32.GetMenuItemRect, hwnd, hmenu, i)
                           for i in range(len(bar))]
        result["item"] = result["items"][index]
        u32.SetTimer(hwnd, 1, 250, None)
        if exclude_rect is not None:
            _track_beside_item(hmenu, index, result["item"], hwnd, exclude_rect)
        elif gesture == "click":
            click_bar_item(result["item"], hwnd)
            _pump_until(result, "popup_window")
        elif one_step:
            # No mnemonic to match, so walk the bar's own tracking mode instead. The keys
            # are POSTED first: `SC_KEYMENU` enters the modal loop and does not come back
            # until `EndMenu`, so anything sent after it would arrive too late.
            for _ in range(index):
                u32.PostMessageW(hwnd, WM_KEYDOWN, VK_RIGHT, 0)
            u32.PostMessageW(hwnd, WM_KEYDOWN, VK_DOWN, 0)
            u32.SendMessageW(hwnd, WM_SYSCOMMAND, SC_KEYMENU, 0)
        else:
            u32.SendMessageW(hwnd, WM_SYSCOMMAND, SC_KEYMENU,
                             ord(bar[index][0][0].lower()))
        return result if "popup_window" in result else None
    finally:
        u32.DestroyMenu(hmenu)
        u32.DestroyWindow(hwnd)
        u32.UnregisterClassW(cls, wc.hInstance)
        gdi.DeleteObject(hfont)


#: The one case where a menu bar of our own and AWT's are *measured* to differ, so a
#: disagreement here is the finding and not a failure (#108). Reported, never asserted --
#: the same shape as `command_survey.GATED_WITHOUT_AN_INSTALL`, and for the same reason: a
#: known divergence printed as `WRONG` is a line every future reader has to re-litigate.
PROBE_DIVERGES = ("fits neither",)


def dropdown_probe_verdict(name, item, at, rule):
    """`OK`, the named divergence, or `WRONG` -- for one probe case (#108).

    Its own function because the decision was a branch buried in a loop that only runs with
    a desktop under it, so nothing in the suite could reach it. #109 found three mutants
    surviving in exactly that position in `command_survey`'s reporting; this is the same
    shape, lifted out before it could become the same hole.

    The allowance is **narrow on purpose**: it is spent only on `PROBE_DIVERGES`, and only
    when the rule's answer is the item's right edge with the probe's own `y`. A case that
    disagrees for any other reason is still `WRONG`, which is what stops the allowance
    swallowing a real regression in the branch it was granted for.
    """
    if rule == at:
        return "OK   "
    if name in PROBE_DIVERGES and rule == (item[2], at[1]):
        return "DIVERGES-AS-MEASURED"
    return "WRONG"


def report_dropdown_probe(out=sys.stdout):
    """Every branch of `dropdown_origin` against the probe, with no Fiji involved."""
    print("\nDROP-DOWN PLACEMENT -- owner-draw probe, every branch", file=out)
    for name, at, index, count in DROPDOWN_CASES:
        got = capture_dropdown_probe(index, at, dropdown_items(count))
        if not got:
            print(f"  {name:14} nothing opened", file=out)
            continue
        item, pw, mon = got["item"], got["popup_window"], got["monitor"]
        size = (pw[2] - pw[0], pw[3] - pw[1])
        want = fiji_menubar.dropdown_origin(item, size, mon)
        verdict = dropdown_probe_verdict(name, item, pw[:2], want)
        print(f"  {name:14} item {item!s:26} popup {pw!s:26} "
              f"{size[0]}x{size[1]}  rule {want!s:14} {verdict}", file=out)
    print("\n  (the bar item rect Windows reports is the 19 px band, which is what\n"
          "   `dropdown_origin` takes -- not the 20 px footprint Qt measures)", file=out)
    print("  (`fits neither` is EXPECTED to diverge: the rule is Fiji's, whose drop-down\n"
          "   slides clear of its bar item where this probe's covers it. --dropdown-sweep)",
          file=out)


# --------------------------------------------------------------------------
# What the probe's third branch does NOT depend on: thirteen cases (#108)
# --------------------------------------------------------------------------
#: Fiji parked at 1552,1137 puts its band at y 1168..1187 and its `Plugins` item at
#: (1824,1168)-(1886,1187). `FIJI_SHAPED_BAR` reproduces those eight rects while giving each
#: item a *unique* mnemonic: `Process` and `Plugins` both start with `p`, and `SC_KEYMENU`
#: with a duplicate cycles the bar's selection instead of dropping a menu, so Fiji's own
#: labels cannot open Fiji's own sixth item. A bar item's width comes from
#: `WM_MEASUREITEM`, not from the string, so relabelling costs the measurement nothing.
FIJI_SHAPED_BAR = tuple(zip("ABCDEFGH",
                            (w - fiji_menubar.ITEM_PADDING_X
                             for w in fiji_menubar.ITEM_WIDTHS), strict=False))
FIJI_PARKED_AT = (1552, 1137)
#: `Plugins`: bar index 5, 47 rows with separators at 7 and 40, and a 180 px widest request,
#: which is what makes the popup 216 px wide and 1194 px tall -- Fiji's own numbers.
FIJI_PLUGINS = (5, 47, (7, 40), 180)


def fiji_shaped_rows(count=FIJI_PLUGINS[1], separators=FIJI_PLUGINS[2],
                     request=FIJI_PLUGINS[3]):
    """`count` drop-down rows, a separator at each index in `separators`."""
    return tuple(None if i in separators else request for i in range(count))


#: One variable changed per case, and the first is as close to Fiji's `Plugins` as a probe
#: of ours can be built. Every one of the nine menu-bar cases lands on the item's **left**
#: edge; the two `TrackPopupMenuEx` cases with an exclude rect land on its **right**, which
#: is Fiji's pixel, and the twelfth is the control that says the exclude rect is why.
#: `how` is which instrument opened the drop-down, and it is a **column** rather than
#: something a reader infers from the case's prose: the first cut filtered these rows by
#: whether `"TrackPopupMenuEx"` appeared in the name, which silently counted
#: `...and 44 rows` among the menu-bar cases. Same lesson as `which_bar_item`'s own `how`.
DROPDOWN_SWEEP_CASES = (
    ("Fiji's Plugins replicated", "menu-bar", {}),
    ("no separators", "menu-bar", dict(rows=fiji_shaped_rows(separators=()))),
    ("narrow rows", "menu-bar", dict(rows=fiji_shaped_rows(request=64))),
    ("bar item 2, not 5", "menu-bar", dict(index=2)),
    ("one-step MF_OWNERDRAW|MF_POPUP", "menu-bar", dict(one_step=True)),
    ("45 rows: fits above", "menu-bar", dict(rows=fiji_shaped_rows(count=45))),
    ("44 rows: fits above", "menu-bar", dict(rows=fiji_shaped_rows(count=44))),
    ("CLICKED, not keyed", "menu-bar", dict(gesture="click")),
    ("clicked, 44 rows", "menu-bar",
     dict(gesture="click", rows=fiji_shaped_rows(count=44))),
    ("bar item asks for 19", "menu-bar",
     dict(bar_item_height=fiji_menubar.BAND_HEIGHT)),
    ("TrackPopupMenuEx, rcExclude", "positioner", dict(exclude_rect=True)),
    ("...and 44 rows, which FIT above", "positioner",
     dict(exclude_rect=True, rows=fiji_shaped_rows(count=44))),
    ("CONTROL: no rcExclude", "control", dict(exclude_rect=False)),
)

DROPDOWN_SWEEP_TSV = "docs/wayfinder/menupopup-dropdown-sweep.tsv"


def _tsv(value):
    """A tuple as `a,b,c` so one case stays one cell; anything else unchanged."""
    return ",".join(str(v) for v in value) if isinstance(value, tuple) else value


def sweep_dropdown(case, out=sys.stdout):
    """One sweep case, as a row: which edge its drop-down took, and what the rule says."""
    name, how, kw = case
    # The case's own keys win, so a case names only what it changes.
    got = capture_dropdown_probe(**{"index": FIJI_PLUGINS[0], "at": FIJI_PARKED_AT,
                                    "bar": FIJI_SHAPED_BAR, "rows": fiji_shaped_rows(),
                                    **kw})
    if not got:
        print(f"  {name:32} nothing opened", file=out)
        return {"case": name, "how": how, "edge": "NOTHING OPENED"}
    item, pw, mon = got["item"], got["popup_window"], got["monitor"]
    size = (pw[2] - pw[0], pw[3] - pw[1])
    edge = ("left" if pw[0] == item[0] else "right" if pw[0] == item[2] else str(pw[0]))
    row = {"case": name, "how": how, "item": item, "size": size, "at": pw[:2],
           "edge": edge, "rule": fiji_menubar.dropdown_origin(item, size, mon),
           "monitor": mon}
    print(f"  {name:33}{how:11} item {item!s:26} {size[0]}x{size[1]:<5} "
          f"at {pw[:2]!s:13} {edge:5} edge   rule {row['rule']}", file=out)
    return row


def report_dropdown_sweep(out=sys.stdout, path=DROPDOWN_SWEEP_TSV):
    """Thirteen cases bounding the one divergence between AWT's menu bar and ours (#108).

    Ten `menu-bar`, two `positioner`, one `control`. Prints and commits one row per case.
    The value is mostly **negative** -- the ten show what the divergence does not depend on
    -- so the file matters more than the console: an absence nobody wrote down reads to the
    next session as a question nobody asked.
    """
    print("\nDROP-DOWN PLACEMENT SWEEP -- one variable at a time (#108)", file=out)
    print("  Fiji put its 216x1194 `Plugins` drop-down at (1886, 246) off the item\n"
          "  (1824,1168)-(1886,1187): the item's RIGHT edge, and the monitor's bottom.",
          file=out)
    rows = [sweep_dropdown(case, out) for case in DROPDOWN_SWEEP_CASES]
    columns = ("case", "how", "item", "size", "at", "edge", "rule", "monitor")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter="\t", lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            writer.writerow([_tsv(row.get(k)) for k in columns])
    print(f"\nwrote {path}", file=out)
    bar_rows = [r for r in rows if r["how"] == "menu-bar"]
    print(f"  {len(bar_rows)} menu-bar cases, edges taken: "
          f"{sorted({r['edge'] for r in bar_rows})} -- so none of what they vary is what\n"
          f"  moves Fiji's. Only the positioner driven with an exclude rect takes the right\n"
          f"  edge, and the CONTROL row (same call, no rect) takes the left.", file=out)
    print("  TWO THINGS THAT CALL IS NOT EVIDENCE FOR. Its y is the WORK AREA's where a\n"
          "  menu-bar drop-down clamps to the MONITOR -- 48 px apart here. And it slides\n"
          "  right even in the `44 rows` case that FITS ABOVE, where Fiji keeps the left\n"
          "  edge: it excludes always, menu-bar tracking only when out of room.", file=out)
    return rows



#: Where the driven sweep lands. One row per (park position, bar item) pair.
DROPDOWN_DRIVE_TSV = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "docs", "wayfinder",
    "menubar-fiji-dropdown-drive.tsv")

#: Where the clicked round at a solved park lands.
CLICKED_PARK_TSV = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "docs", "wayfinder",
    "menubar-fiji-dropdown-clicked-park.tsv")

#: The parks that pose `dropdown_origin`'s last unmeasured question, and they are ANSWERS
#: rather than hopes ([#114](https://github.com/aseeber/PyFiji/issues/114)).
#:
#: The third branch is the only arm that moves both coordinates, and a *clicked* drop-down
#: there slides clear of its own bar item where a message-opened one keeps the item's left
#: edge (#108). What had never been measured is the slide with nowhere to go: `Plugins`'
#: 216 px drop-down slid to its item's right edge, with that edge inside 216 px of the
#: monitor's own. Four things Windows could do then, and the first park is chosen so that
#: all four land further apart than a window rect can be wrong by -- see
#: `THIRD_BRANCH_HYPOTHESES`. The second park is the boundary the answer created: once
#: Windows is known to *flip* rather than clamp, the test that decides it has an edge, and
#: the edge is a park away.
#:
#: Solved offline against `menu-geometry-bar.tsv`, the **clicked** reference, whose eight
#: origins `dropdown_origin` reproduces exactly; the bar items translate with the frame and
#: `menu-geometry-parked-bar.tsv` says so at six parks, item offsets and drop-down sizes
#: identical at every one. Both parks keep the reference park's own `y`, so `Plugins` is in
#: the same branch it was measured in and the one thing that differs from a taken reading
#: is the frame's `x`. #112's method, one rule over: model first, then check the specimen
#: discriminates, then spend the launch.
#:
#: Every bar item stays on the primary monitor at both, which is what makes the two clamped
#: controls attributable -- the frame's right end overhangs a second screen at 150%.
THIRD_BRANCH_PARKS = (
    ((1552, 1137), "THE CONTROL: the park menu-geometry-bar.tsv was clicked at, so this "
                   "round has to reproduce its eight origins -- Plugins at x=1886, the "
                   "item's right edge, unclamped and nowhere near an edge"),
    ((2041, 1137), "THE READING: Plugins' slid x overruns the monitor by 31 px, and no "
                   "two hypotheses land closer than 31 px apart"),
    ((2010, 1137), "THE BOUNDARY: the slid right edge lands EXACTLY on the monitor's, so "
                   "a `>` slides (x=2344) and a `>=` flips (x=2066) -- 278 px apart"),
)


def _mirror(item, size, mon, tight):
    """Slide clear of the item, and take the exclusion's OTHER side when that will not fit.

    The shape of Windows' own exclude-rect positioner, parameterised on the one comparison
    a reading has to settle: `tight` is the `>=` reading of "will not fit" and `False` the
    `>`. `THIRD_BRANCH_PARKS`' third park is the park where the two differ.
    """
    x = item[2]
    if (x + size[0] >= mon[2]) if tight else (x + size[0] > mon[2]):
        x = item[0] - size[0]
    return max(min(x, mon[2] - size[0]), mon[0])


#: What each answer at a park would MEAN, and the point of having six rather than one is
#: that **no single reading picks one out** -- the parks are chosen so the *intersection*
#: over all three does ([#114](https://github.com/aseeber/PyFiji/issues/114)).
#:
#: `clamped` is the rule as `dropdown_origin` wrote it before this ticket. The rest are arms
#: of Windows' own exclude-rect positioner, which #108 named as the thing doing the sliding
#: -- `TrackPopupMenuEx` handed the bar item as `TPMPARAMS.rcExclude` reproduces the move
#: exactly. Its documented shape is *try one side of the excluded rectangle, else the other
#: side, else ignore the exclusion*, so `flipped` and `ignored` are not idle alternatives:
#: they are what that positioner does when the preferred side will not fit.
#:
#: The two `mirrored` entries are the same rule under the two readings of one comparison, so
#: they are indistinguishable everywhere except the boundary park. Keeping them apart is
#: what stops the `>` being the survivor a mutation pass finds later, which is exactly how
#: [#111](https://github.com/aseeber/PyFiji/issues/111) left `submenu_origin`.
#:
#: One more -- the clamp taken against the WORK AREA rather than the monitor -- is *not*
#: separable here, and saying so is the honest half: the two share their right edge on this
#: desktop. The same reading's `y` does separate them, 48 px apart, which is why `work_rect`
#: is recorded per row.
THIRD_BRANCH_HYPOTHESES = {
    "clamped": lambda item, size, mon: max(min(item[2], mon[2] - size[0]), mon[0]),
    "slid": lambda item, size, mon: item[2],
    "ignored": lambda item, size, mon: max(min(item[0], mon[2] - size[0]), mon[0]),
    "flipped": lambda item, size, mon: max(min(item[0] - size[0], mon[2] - size[0]),
                                           mon[0]),
    "mirrored_gt": lambda item, size, mon: _mirror(item, size, mon, False),
    "mirrored_ge": lambda item, size, mon: _mirror(item, size, mon, True),
}


def cancel_open_menus(timeout=2.0):
    """Close every visible menu popup, and say whether the desktop came back clean.

    `MN_CANCELMENUS` on each `#32768` in turn, which is what `--submenu` already uses to
    put Fiji's own popup away. Timed rather than blocking, because the window being
    addressed belongs to another process sitting in a modal loop.
    """
    deadline = time.time() + timeout
    while True:
        popups = open_popups(minimum=8)
        if not popups:
            return True
        if time.time() > deadline:
            return False
        for phwnd, _ in popups:
            u32.SendMessageTimeoutW(phwnd, MN_CANCELMENUS, 0, 0, SMTO_ABORTIFHUNG,
                                    500, None)
        time.sleep(0.1)


def open_fiji_dropdown(hwnd, index, tries=40, delay=0.05, route="walk"):
    """Open the `index`-th drop-down on Fiji's own menu bar BY MESSAGE. No finger.

    Returns `(popup hwnd, popup rect, note)`, with the hwnd None if nothing opened.

    **This is the rung `watch_fiji_dropdown`'s docstring said did not exist, and the
    reason it looked that way is a narrow reading of one message.** `SC_KEYMENU` does
    need a mnemonic *when you give it one* — `wParam` is the character to match, and
    `AwtMenu::AddItem` (awt_Menu.cpp:233-242) passes the peer pointer as `lpNewItem`
    under `MF_OWNERDRAW`, so no Fiji item carries a string for it to match. With
    **`wParam == 0`** it matches nothing and simply enters the bar's own tracking mode,
    and from there the keyboard walks: `VK_RIGHT` moves along the bar, `VK_DOWN` drops
    the selected item.

    #108 already proved that on a bar item built AWT's own one-step way, with no string
    at all — `capture_dropdown_probe(one_step=True)` opens it exactly like this and the
    sweep row is committed. What was never tried is the same three messages **across a
    process boundary**, which is the whole of the difference between an AFK reading and
    a fifteen-minute launch with somebody's index finger in it.

    The send is `SendMessageTimeoutW`, not `SendMessageW` — menu tracking does not return
    until the menu closes, so a blocking send would park this driver inside Fiji's modal
    loop with nothing left to measure from.

    **The order is SC_KEYMENU, then the arrows, then `VK_DOWN` — and getting it wrong
    produces a submenu that reads as a drop-down.** `SC_KEYMENU` with `wParam == 0`
    *highlights* the first bar item without dropping anything; `VK_RIGHT` then walks the
    bar, and `VK_DOWN` opens whatever is highlighted. Drop the menu first and `VK_RIGHT`
    stops meaning "next bar item": inside an open drop-down it opens the highlighted
    **item's** submenu, and `File`'s first item is `New`, so an attempted walk to bar item
    2 came back with a 263x232 popup that is `File ▸ New` — the right size, the right
    class, the wrong subject entirely.

    **So which drop-down is on screen is read from the `HMENU`, never inferred from where
    it landed.** `MN_GETHMENU` asked of the popup against `GetSubMenu(GetMenu(frame), i)`
    identifies the bar item with no reference to geometry — which matters because geometry
    is the thing under test, and an attribution taken from the rect would be assuming the
    rule this sweep exists to check. `docs/agents/measuring.md`: when a probe infers that
    something ran from a trace, ask who else writes that trace.
    """
    if not cancel_open_menus():
        return None, None, "a menu was already open and would not close"
    foreground = bool(u32.SetForegroundWindow(hwnd))
    note = "ok" if foreground else "SetForegroundWindow refused"
    # Masked because the two calls disagree about signedness: `GetSubMenu`'s restype is
    # a void pointer and comes back unsigned, `SendMessageW`'s is a signed long long.
    want = u32.GetSubMenu(u32.GetMenu(hwnd), index) & 0xFFFFFFFFFFFFFFFF
    u32.SendMessageTimeoutW(hwnd, WM_SYSCOMMAND, SC_KEYMENU, 0, SMTO_ABORTIFHUNG,
                            250, None)
    for _ in range(index):
        u32.PostMessageW(hwnd, WM_KEYDOWN, VK_RIGHT, 0)
        time.sleep(delay)
    if route == "reopen":
        # Step off the item and back on, before dropping it. The walk is the one thing
        # this route has that a click does not, so a placement that survives leaving and
        # re-entering the item is a placement the arrival did not decide.
        for key in (VK_LEFT, VK_RIGHT):
            u32.PostMessageW(hwnd, WM_KEYDOWN, key, 0)
            time.sleep(delay)
    u32.PostMessageW(hwnd, WM_KEYDOWN, VK_DOWN, 0)
    found = _await_popup(want, tries, delay)
    if found is None:
        cancel_open_menus()
        return None, None, f"no drop-down for bar item {index} ({note}, {route})"
    return found[0], found[1], f"{note}, {route}"


def _await_popup(want, tries=40, delay=0.05):
    """Wait for a visible `#32768` whose own `HMENU` is `want`, and return `(hwnd, rect)`.

    Neither the hwnd nor the rect can play this part. The popup **window is recycled**, so
    walking the bar hands the next drop-down the same hwnd; and a rect is the measurement,
    so using it to decide which menu arrived would make the sweep agree with itself. The
    `HMENU` is the one identifier that is neither.
    """
    for _ in range(tries):
        for phwnd, prect in open_popups(minimum=8):
            if u32.SendMessageW(phwnd, MN_GETHMENU, 0, 0) & 0xFFFFFFFFFFFFFFFF == want:
                return phwnd, prect
        time.sleep(delay)
    return None


def park_frame(hwnd, x, y, settle=0.15):
    """Move Fiji's frame to `(x, y)` from outside, without resizing or raising it.

    `PYFIJI_FIJI_AT` parks the frame **once**, at startup, so a sweep over park
    positions used to mean a launch per position — and each launch is another chance to
    lose `IJ_Prefs.txt` (`docs/agents/measuring.md`). `SetWindowPos` on somebody else's
    top-level window is the same move `ij.setLocation` makes and needs no cooperation
    from the JVM: `GetMenuItemRect` reports the new item rects immediately afterwards.
    Nothing persists it, because the script exits through `halt(0)`.
    """
    u32.SetWindowPos(hwnd, None, x, y, 0, 0,
                     SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE)
    time.sleep(settle)
    return window_rect(hwnd)


def drive_dropdown_case(hwnd, hmenu, name, index, park, pixels=False,
                        route="walk"):
    """One row: park the frame, open bar item `index` by message, measure, put it away."""
    frame = park_frame(hwnd, *park) if park else window_rect(hwnd)
    item = rect_tuple(u32.GetMenuItemRect, hwnd, hmenu, index)
    row = {"case": name, "menu": BAR_LABELS[index], "index": index,
           "park": park or frame[:2], "frame": frame, "item": item,
           "monitor": monitor_rect(hwnd), "route": route}
    phwnd, prect, note = open_fiji_dropdown(hwnd, index, route=route)
    row["note"] = note
    if phwnd is None:
        row["popup"] = row["client"] = None
        return row
    row["popup"] = prect
    row["client"] = client_rect(phwnd)
    row["monitor"] = monitor_rect(phwnd)
    if pixels:
        row["pixels"] = painted_window_pixels(phwnd, prect)
    cancel_open_menus()
    return row


def drive_fiji_dropdowns(out=sys.stdout, timeout=900.0):
    """Every drop-down on Fiji's own menu bar, opened by message and swept over parks.

    Three passes, and the second and third are computed from the first — which is the
    point of driving it rather than clicking it. Pass 1 opens all eight items where the
    launcher parked the frame and records each drop-down's size; pass 2 uses those
    heights to park the band where a *named* menu can fit neither below nor above, which
    is `dropdown_origin`'s third branch and had exactly one specimen; pass 3 parks the
    band near the monitor's edges to reach the two horizontal clamps, which no reading of
    Fiji has ever covered.
    """
    deadline = time.time() + timeout
    while not os.path.exists(DROPDOWN_MARKER):
        if time.time() > deadline:
            print("Fiji never wrote its marker", file=out)
            return None
        time.sleep(0.25)
    hwnd = find_frame()
    if not hwnd:
        print("no Fiji frame", file=out)
        return None
    hmenu = u32.GetMenu(hwnd)
    if not hmenu:
        print("Fiji's frame reports no menu", file=out)
        return None
    launched_at = window_rect(hwnd)
    rows = []
    try:
        print(f"Fiji's frame as launched: {launched_at}", file=out, flush=True)
        for i in range(len(BAR_LABELS)):
            row = drive_dropdown_case(hwnd, hmenu, "as launched", i, None)
            rows.append(row)
            _print_drive_row(row, out)
        sizes = {r["menu"]: (r["popup"][2] - r["popup"][0], r["popup"][3] - r["popup"][1])
                 for r in rows if r["popup"]}
        if not sizes:
            print("\nNOTHING OPENED -- the message route does not reach Fiji's bar.",
                  file=out, flush=True)
            return {"frame": launched_at, "rows": rows, "sizes": {}}
        rows.extend(_drive_third_branch(hwnd, hmenu, rows, sizes, out))
        rows.extend(_drive_below_boundary(hwnd, hmenu, rows, sizes, out))
        rows.extend(_drive_clamps(hwnd, hmenu, rows, sizes, out))
    finally:
        cancel_open_menus()
        park_frame(hwnd, launched_at[0], launched_at[1])
        with open(DROPDOWN_DONE, "w", encoding="utf-8") as fh:
            fh.write("done\n")
    return {"frame": launched_at, "rows": rows, "sizes": sizes}


def _print_drive_row(row, out):
    if row["popup"] is None:
        print(f"  {row['case']:16} {row['menu']:9} item {row['item']}  "
              f"NO POPUP: {row['note']}", file=out, flush=True)
        return
    p, mon = row["popup"], row["monitor"]
    size = (p[2] - p[0], p[3] - p[1])
    rule = fiji_menubar.dropdown_origin(row["item"], size, mon)
    print(f"  {row['case']:16} {row['menu']:9} item {row['item']}  "
          f"{size[0]}x{size[1]} at {p[:2]}  rule {rule}  "
          f"{'OK' if rule == p[:2] else 'DIVERGES'}", file=out, flush=True)


def _band_offset(rows, index):
    """The bar item's offset inside the frame, so a park can aim the band."""
    for r in rows:
        if r["index"] == index:
            return r["item"][0] - r["frame"][0], r["item"][1] - r["frame"][1]
    return None


def _drive_third_branch(hwnd, hmenu, rows, sizes, out):
    """Park the band so a named menu fits neither below its item nor above it.

    A drop-down `h` tall reaches the third branch when `item_bottom + h > screen_bottom`
    **and** `item_top - h < screen_top`, so with a 19 px band the reachable heights are
    `h > (screen_height - 19) / 2` and the park that reaches them is the middle of the
    monitor. Which menus qualify is a property of the install, so it is computed here
    rather than listed: whatever is tall enough gets a row.
    """
    mon = next(r["monitor"] for r in rows if r["popup"])
    height = mon[3] - mon[1]
    target_top = mon[1] + (height + fiji_menubar.BAND_HEIGHT) // 2
    print(f"\nTHIRD BRANCH -- band aimed at y={target_top} on monitor {mon}",
          file=out, flush=True)
    out_rows = []
    for index, label in enumerate(BAR_LABELS):
        h = sizes.get(label, (0, 0))[1]
        if h <= (height - fiji_menubar.BAND_HEIGHT) // 2:
            continue
        off = _band_offset(rows, index)
        park = (rows[0]["frame"][0], target_top - off[1])
        for route in ("walk", "reopen"):
            row = drive_dropdown_case(hwnd, hmenu, "fits neither", index, park,
                                      route=route)
            out_rows.append(row)
            _print_drive_row(row, out)
    if not out_rows:
        print("  no menu on this install is tall enough to reach it", file=out)
    return out_rows


def _drive_clamps(hwnd, hmenu, rows, sizes, out):
    """Park the band within a drop-down's width of each monitor edge.

    `dropdown_origin`'s clamp is `max(min(x, screen[2] - width), screen[0])` and **no**
    reading of Fiji has ever reached either end of it -- both are the owner-draw probe's.
    The right one is reachable by parking the frame so the widest drop-down would overrun;
    the left one needs the bar item left of the monitor's own left edge, which on a
    two-monitor desktop moves the window to the *other* monitor instead, so it is
    attempted and its outcome recorded either way rather than assumed.
    """
    mon = next(r["monitor"] for r in rows if r["popup"])
    frame = rows[0]["frame"]
    frame_w = frame[2] - frame[0]
    print(f"\nCLAMPS -- monitor {mon}, frame {frame_w} px wide", file=out, flush=True)
    out_rows = []
    # The last bar item and the first, since those are the ones a park can push over an
    # edge. Which park reaches the clamp is not predicted here: the earlier version gated
    # each case on its own arithmetic and skipped seven of eight, reporting "no bar item
    # reaches either clamp" when `Help` missed the right edge by 14 px. Park, then read.
    for name, park_x, index in (("right edge", mon[2] - frame_w + 120, 7),
                                ("right edge", mon[2] - frame_w + 120, 5),
                                ("left edge", mon[0] - 120, 0),
                                ("left edge", mon[0] - 120, 1)):
        off = _band_offset(rows, index)
        width = sizes.get(BAR_LABELS[index], (0, 0))[0]
        row = drive_dropdown_case(hwnd, hmenu, name, index, (park_x, frame[1]))
        row["unclamped"] = (park_x + off[0], park_x + off[0] + width)
        out_rows.append(row)
        _print_drive_row(row, out)
    return out_rows


def _drive_below_boundary(hwnd, hmenu, rows, sizes, out):
    """Land a drop-down's bottom EXACTLY on the monitor's bottom, hanging below its item.

    `dropdown_origin`'s below branch tests `item[3] + height <= screen[3]` and the `<=` is
    the one change a mutation pass survives, because nothing measured has ever sat on it:
    the *above* branch's `>=` has a specimen (Fiji's 46-row `Plugins` came to exactly 0 and
    flipped above) and this one rests on symmetry with it.

    Parking makes it reachable, and the park is arithmetic rather than a search: with the
    band `BAND_HEIGHT` tall and the item `off_y` below the frame's top, a drop-down `h`
    tall has its bottom on `screen[3]` when the frame sits at
    `screen[3] - h - BAND_HEIGHT - off_y`. If Windows still hangs it below, the operator is
    `<=`; if it flips above, it is `<`.
    """
    mon = next(r["monitor"] for r in rows if r["popup"])
    print(f"\nBELOW BRANCH's BOUNDARY -- bottom aimed at exactly y={mon[3]}",
          file=out, flush=True)
    out_rows = []
    for index, label in enumerate(BAR_LABELS):
        h = sizes.get(label, (0, 0))[1]
        off = _band_offset(rows, index)
        if not h or off is None:
            continue
        park_y = mon[3] - h - fiji_menubar.BAND_HEIGHT - off[1]
        if park_y < mon[1]:
            continue                          # the frame would leave the monitor
        row = drive_dropdown_case(hwnd, hmenu, "bottom exactly", index,
                                  (rows[0]["frame"][0], park_y))
        out_rows.append(row)
        _print_drive_row(row, out)
        if row["popup"]:
            exact = row["item"][3] + h == row["monitor"][3]
            print(f"      item bottom {row['item'][3]} + {h} = "
                  f"{row['item'][3] + h} vs monitor bottom {row['monitor'][3]}"
                  f"{'  EXACT' if exact else '  missed -- not the boundary case'}",
                  file=out, flush=True)
    return out_rows


def report_dropdown_drive(measured, out=sys.stdout, path=DROPDOWN_DRIVE_TSV):
    """Every driven row against `fiji_menubar.dropdown_origin`, and commit the table.

    `edge` is the finding, and it is named rather than left as a number: `left` when the
    drop-down took the bar item's own left edge, `right` when it took the item's right,
    `clamped` when the monitor's edge decided instead. #108's whole question is whether
    `right` belongs to the third **branch** or to the one **menu** that had reached it, so
    the column that answers it is `edge` beside `menu`.
    """
    rows, findings = [], []
    print("\nDROP-DOWN PLACEMENT -- Fiji's own menu bar, opened by message (#108)",
          file=out)
    for r in measured["rows"]:
        p, item, mon = r["popup"], r["item"], r["monitor"]
        if p is None:
            rows.append({**r, "size": None, "edge": "NOTHING OPENED", "rule": None,
                         "verdict": "NO POPUP"})
            continue
        size = (p[2] - p[0], p[3] - p[1])
        rule = fiji_menubar.dropdown_origin(item, size, mon)
        branch = dropdown_branch(item, size, mon)
        edge = ("left" if p[0] == item[0] else "right" if p[0] == item[2] else
                "clamped" if p[0] in (mon[0], mon[2] - size[0]) else str(p[0]))
        verdict = "OK" if rule == p[:2] else "DIVERGES"
        if verdict != "OK":
            findings.append((r["case"], r["menu"], p[:2], rule))
        rows.append({**r, "size": size, "branch": branch, "edge": edge,
                     "rule": rule, "verdict": verdict})
    columns = ("case", "menu", "index", "park", "frame", "item", "monitor", "popup",
               "client", "size", "branch", "edge", "rule", "verdict", "note")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter="\t", lineterminator="\n")
        writer.writerow(columns)
        for row in rows:
            writer.writerow([_tsv(row.get(k)) for k in columns])
    print(f"wrote {path}", file=out)
    # `_await_popup` distinguishes one drop-down from the next by its RECT, so two
    # adjacent menus of identical size would let the walk report an arrival that never
    # happened. That is a property of the install rather than of the code, so it is
    # checked here on every run instead of being argued once.
    launched = [r for r in rows if r["case"] == "as launched" and r.get("size")]
    adjacent = [(a["menu"], b["menu"]) for a, b in itertools.pairwise(launched)
                if a["popup"] == b["popup"]]
    print(f"  {len(launched)} of {len(BAR_LABELS)} bar items opened; adjacent pairs "
          f"sharing a drop-down rect: {adjacent or 'none'}", file=out)
    for branch in ("below", "above", "fits neither"):
        edges = sorted({r["edge"] for r in rows if r.get("branch") == branch})
        n = sum(1 for r in rows if r.get("branch") == branch)
        print(f"  {branch:13} {n:3} rows   edges taken: {edges or ['--']}", file=out)
    print(f"  {len(rows)} rows, {len(rows) - len(findings)} on the rule, "
          f"{len(findings)} diverging", file=out)
    for case, menu, got, rule in findings:
        print(f"    DIVERGES  {case:16} {menu:9} at {got}, rule says {rule}", file=out)
    return rows


def dropdown_branch(item, size, screen):
    """Which of `dropdown_origin`'s three branches this drop-down is in, **by the fit**.

    One function because two reporters needed it and a copy each is how a mutant hides: the
    same three-way expression appeared in `report_dropdown_drive` and in `clicked_park_rows`,
    so a mutation of one matched the other first and survived saying nothing.

    Classified by whether the drop-down *fits*, never by where `dropdown_origin` puts it --
    §3's rule, and here the rule's answer is the thing under test. The `<=` is #110's, measured
    eight times by parking each menu so its drop-down's bottom lands exactly on the monitor's:
    all eight hung **below** their item, where a `<` would have flipped every one above.
    """
    if item[3] + size[1] <= screen[3]:
        return "below"
    return "above" if item[1] - size[1] >= screen[1] else "fits neither"


def bar_index_of(hwnd, phwnd, count=None):
    """Which bar item this open popup belongs to, by `HMENU` and by nothing else.

    Returns the index, or None for a popup that is not one of the frame's own drop-downs --
    a submenu, or somebody else's context menu. **Never by where it landed**: geometry is
    the measurement here, so an attribution taken from the rect would make the round agree
    with itself, and #108 threw two whole passes away for exactly that
    (`docs/wayfinder/menu-geometry.md` §3). The mask is the signedness rule from
    `_await_popup`.
    """
    count = len(BAR_LABELS) if count is None else count
    got = u32.SendMessageW(phwnd, MN_GETHMENU, 0, 0) & 0xFFFFFFFFFFFFFFFF
    bar = u32.GetMenu(hwnd)
    for index in range(count):
        if u32.GetSubMenu(bar, index) & 0xFFFFFFFFFFFFFFFF == got:
            return index
    return None


def clicked_park_round(hwnd, hmenu, park, why, deadline, grace=12.0, out=sys.stdout):
    """One park: the eight drop-downs by message, then whatever a FINGER opens.

    The order is the point, and both halves are controls for each other:

    * **The controls come first and cost nobody anything.** All eight opened by message
      before the operator is asked for a thing. Seven are on branches this repo has already
      measured -- and at both of `THIRD_BRANCH_PARKS` two of those seven, `Window` and
      `Help`, are pushed into the **horizontal clamp**, so the round carries its own witness
      that Windows is measuring against the **primary monitor** at this frame position
      rather than the second screen the frame's right end overhangs. If the controls
      disagree, what follows is a reading of an offset desktop and not of the rule.
    * **Then the click.** The third branch's sideways move is what a *mouse-opened*
      drop-down does and `SC_KEYMENU` never makes it (#108), so the arm is unreachable by
      message on purpose -- the one measurement on map #64 a message cannot take. `Plugins`
      is the only drop-down in Fiji's tree tall enough to reach the branch at all.

    Every popup is identified by `bar_index_of`, so a click that lands on the wrong label
    is a named row rather than a silent mis-attribution, and the operator may click in any
    order.
    """
    frame = park_frame(hwnd, *park)
    # What Windows GAVE, not what was asked for -- the same reason `drive_parks` records
    # the measured top-left. A frame Windows put somewhere else would leave a file
    # describing a desktop that never existed.
    if frame[:2] != tuple(park):
        print(f"\nPARK asked for {tuple(park)} and got {frame[:2]} -- recording what it "
              f"got; the hypotheses were solved for {tuple(park)}", file=out)
    round_ = {"asked": tuple(park), "why": why, "park": frame[:2], "frame": frame,
              "monitor": monitor_rect(hwnd), "work": work_rect(hwnd),
              "items": [rect_tuple(u32.GetMenuItemRect, hwnd, hmenu, i)
                        for i in range(len(BAR_LABELS))],
              "driven": [], "clicked": []}
    print(f"\n=== PARK {frame[:2]}   {why}", file=out)
    print(f"monitor {round_['monitor']}   work area {round_['work']}", file=out)
    for label, r in zip(BAR_LABELS, round_["items"], strict=False):
        print(f"  {label:9} {r}  w={r[2] - r[0]}", file=out)
    print("\nCONTROLS -- all eight by message, nobody at the desk:", file=out, flush=True)
    for index in range(len(BAR_LABELS)):
        row = drive_dropdown_case(hwnd, hmenu, "control", index, None)
        row.update(by="message", park=frame[:2], why=why, work=round_["work"])
        round_["driven"].append(row)
        _print_drive_row(row, out)
    cancel_open_menus()
    want = round_["items"][BAR_LABELS.index("Plugins")]
    print(f"\nNOW A FINGER. Click Plugins on Fiji's menu bar -- it is at "
          f"x={want[0]}..{want[2]}, y={want[1]}..{want[3]} -- then press Escape. "
          f"Any other menu you click is recorded too, and this park ends "
          f"{grace:.0f} s after the last popup.", file=out, flush=True)
    seen, last, puts_back = set(), None, 0
    while time.time() < deadline:
        popups = open_popups(minimum=8)
        # **Put the frame back if it has moved.** A window somebody nudged is the one way
        # this round can produce a reading of a park nobody solved for, and it happened: 68
        # px between one park's controls and its click. Only with nothing open, because
        # moving the frame under an open menu would measure the move rather than the rule.
        if not popups and window_rect(hwnd)[:2] != tuple(park) and puts_back < PARK_RETRIES:
            was = window_rect(hwnd)
            park_frame(hwnd, *park)
            puts_back += 1
            want = round_["items"][BAR_LABELS.index("Plugins")]
            print(f"  the frame had moved to {was[:2]} -- put back at {tuple(park)} "
                  f"({puts_back} of {PARK_RETRIES}). Click Plugins again, at "
                  f"x={want[0]}..{want[2]}", file=out, flush=True)
            continue
        for phwnd, prect in popups:
            if prect in seen:
                continue
            seen.add(prect)
            index = bar_index_of(hwnd, phwnd)
            row = {"case": "clicked", "by": "finger", "index": index,
                   "menu": "NOT A DROP-DOWN" if index is None else BAR_LABELS[index],
                   "park": frame[:2], "why": why, "frame": window_rect(hwnd),
                   "item": None if index is None else
                           rect_tuple(u32.GetMenuItemRect, hwnd, hmenu, index),
                   "monitor": monitor_rect(phwnd), "work": work_rect(phwnd),
                   "popup": prect, "client": client_rect(phwnd),
                   "note": "identified by MN_GETHMENU"}
            round_["clicked"].append(row)
            if row["item"] is None:
                print(f"  clicked          {row['menu']:9} window={prect} -- not one of "
                      f"the frame's own drop-downs, recorded and ignored", file=out,
                      flush=True)
            else:
                _print_drive_row(row, out)
            last = time.time()
        if last is not None and time.time() - last > grace:
            break
        time.sleep(0.2)
    cancel_open_menus()
    return round_


#: How many times a park will put a moved frame back before giving up and letting the row
#: be recorded wherever the frame is. Bounded rather than unbounded because the failure to
#: be avoided is a driver spinning on a `SetWindowPos` that cannot move the window, which
#: would fill the log for fifteen minutes and read like a busy operator.
PARK_RETRIES = 8

#: One row per (park, bar item, gesture). The park is a column of every row for the reason
#: #112 gave: it is the ambient state the row was read at (`docs/agents/measuring.md`).
CLICKED_PARK_COLUMNS = ("park", "case", "by", "menu", "index", "asked", "frame", "item",
                        "monitor", "work", "popup", "client", "size", "branch", "rule",
                        "hypothesis", "verdict", "why", "note")


def write_clicked_park(rows, path=CLICKED_PARK_TSV, append=False, out=sys.stdout):
    """Commit these rows, header only when starting fresh.

    Called once per park as the park finishes, and again over everything by
    `report_clicked_park`. **Per park is the point**: a report that raises -- and one did,
    on a control that never opened -- must not cost the launch that produced the readings.
    Same reason `menutree --parks` writes a park at a time.
    """
    with open(path, "a" if append else "w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh, delimiter="\t", lineterminator="\n")
        if not append:
            writer.writerow(CLICKED_PARK_COLUMNS)
        for row in rows:
            writer.writerow([_tsv(row.get(k)) for k in CLICKED_PARK_COLUMNS])
    print(f"  wrote {len(rows)} rows to {path}", file=out, flush=True)


def watch_clicked_park(parks=THIRD_BRANCH_PARKS, timeout=900.0, grace=12.0,
                       on_round=None, out=sys.stdout):
    """Fiji at each SOLVED park in turn, its eight drop-downs by message, then a FINGER.

    The instrument for `dropdown_origin`'s last unmeasured arm (#114). One launch covers
    every park, because `park_frame` moves somebody else's top-level window from outside
    and each launch is another chance to lose `IJ_Prefs.txt` (`docs/agents/measuring.md`).

    The marker is checked before every park, for the reason `drive_parks` checks it before
    every drop-down: `menubar_fiji.js` gives fifteen minutes and then `halt(0)`s, deleting
    its own marker, and without the check a dead desktop reads exactly like a slow operator.
    A park that never happened is a park missing from the file.

    The frame is put back where the launch left it in the `finally`, and `DROPDOWN_DONE` is
    written there too so `menubar_fiji.js` can reach its `halt(0)` even if this raises.
    """
    deadline = time.time() + timeout
    while not os.path.exists(DROPDOWN_MARKER):
        if time.time() > deadline:
            print("Fiji never wrote its marker", file=out)
            return None
        time.sleep(0.25)
    hwnd = find_frame()
    if not hwnd:
        print("no Fiji frame", file=out)
        return None
    hmenu = u32.GetMenu(hwnd)
    if not hmenu:
        print("Fiji's frame reports no menu", file=out)
        return None
    launched_at = window_rect(hwnd)
    result = {"launched_at": launched_at, "rounds": []}
    try:
        print(f"Fiji's frame as launched: {launched_at}", file=out, flush=True)
        for park, why in parks:
            if not os.path.exists(DROPDOWN_MARKER):
                print(f"\nFiji has gone: {len(result['rounds'])} of {len(parks)} parks "
                      f"measured. Keeping those.", file=out, flush=True)
                break
            round_ = clicked_park_round(hwnd, hmenu, park, why, deadline, grace, out)
            result["rounds"].append(round_)
            if on_round is not None:
                on_round(round_)
    finally:
        cancel_open_menus()
        park_frame(hwnd, launched_at[0], launched_at[1])
        with open(DROPDOWN_DONE, "w", encoding="utf-8") as fh:
            fh.write("done\n")
    return result if any(r["clicked"] for r in result["rounds"]) else None


def run_dropdown_park(parks=THIRD_BRANCH_PARKS, path=CLICKED_PARK_TSV, out=sys.stdout):
    """`--dropdown-park`: take the sweep, and commit each park's rows as it finishes.

    A function rather than four lines inside `__main__` because the **write-a-park-at-a-time**
    decision lives here, and it is the decision a report that raises cannot be allowed to
    undo. It already has: one crashed on a control that never opened, after three clicks.
    """
    written = []

    def keep(round_):
        write_clicked_park(clicked_park_rows(round_), path=path, append=bool(written),
                           out=out)
        written.append(round_["park"])

    parked = watch_clicked_park(parks=parks, on_round=keep, out=out)
    if parked is None:
        print("--dropdown-park: nothing was clicked", file=out)
        return False
    return report_clicked_park(parked, out=out, path=path)


def clicked_park_rows(round_):
    """Every row of one park with its verdict, controls and click alike.

    Split from the printing so the same verdict can be asserted without a Fiji: `branch`
    and `rule` come from `fiji_menubar`, `hypothesis` names which of
    `THIRD_BRANCH_HYPOTHESES` the measured x actually landed on, and `verdict` is the
    comparison map #64 owes fidelity to.
    """
    rows = []
    for row in round_["driven"] + round_["clicked"]:
        p, item, mon = row["popup"], row["item"], row["monitor"]
        if p is None or item is None:
            rows.append({**row, "size": None, "branch": None, "rule": None,
                         "hypothesis": None, "verdict": "NO POPUP"})
            continue
        size = (p[2] - p[0], p[3] - p[1])
        rule = fiji_menubar.dropdown_origin(item, size, mon)
        branch = dropdown_branch(item, size, mon)
        # Named for every row, not only the third branch's: on the other two branches
        # several hypotheses collapse onto the same x, so a name there is a check that the
        # collapse really happens rather than a claim about the arm.
        hit = sorted(name for name, fn in THIRD_BRANCH_HYPOTHESES.items()
                     if fn(item, size, mon) == p[0])
        rows.append({**row, "size": size, "branch": branch, "rule": rule,
                     "hypothesis": "|".join(hit) or "NONE OF THEM",
                     "verdict": "OK" if rule == p[:2] else "DIVERGES"})
    return rows


def asked_item(verdict, menu):
    """The item rect the CONTROLS saw for `menu`, so a drifted click can be shown against
    the park it was solved for rather than only against where it ended up."""
    return next((r["item"] for r in verdict["controls"] if r["menu"] == menu), None)


def clicked_park_verdict(rows, frame=None):
    """One park's judgement, in one place, so the report prints what a test asserts.

    `green` is whether this round is a reading of the rule at all; `explains` is the set of
    `THIRD_BRANCH_HYPOTHESES` consistent with its clicked third-branch rows, which is what
    the sweep intersects.
    """
    controls = [r for r in rows if r["by"] == "message"]
    # A control that never OPENED is a coverage gap, not a disagreement, and the two must
    # not be counted together. Measured the hard way: the operator's Escape leaves the bar's
    # tracking mode unreliable for the first item or two, so `open_fiji_dropdown`'s walk
    # comes back empty for `File` and `Edit` at any park after the first -- and lumping
    # those in with a diverging control marked two good parks NOT GREEN for a reason that
    # says nothing about placement.
    lost = [r for r in controls if r["popup"] is None]
    # A message row in the third branch is EXPECTED to diverge -- that is #108's finding,
    # and treating it as a control failure would make every one of these rounds fail.
    bad = [r for r in controls if r["popup"] is not None and r["verdict"] != "OK"
           and r["branch"] != "fits neither"]
    clamped = [r for r in controls if r.get("size")
               and r["popup"][0] == r["monitor"][2] - r["size"][0]]
    keyboard = [r for r in controls if r["popup"] is not None
                and r["branch"] == "fits neither"]
    third = [r for r in rows if r["by"] == "finger" and r["branch"] == "fits neither"]
    # A clamped control is wanted only where the frame overhangs the monitor, because that
    # is the only place there is a question about which monitor Windows measured against.
    # Demanding one everywhere would fail the control park, whose frame sits wholly on the
    # primary and whose whole job is to reproduce a reading already taken there.
    mon = (controls or third or [{}])[0].get("monitor")
    needs_clamp = bool(frame and mon) and not (mon[0] <= frame[0] and frame[2] <= mon[2])
    # **A reading whose item rect is not the park's is a reading of a DIFFERENT park**, and
    # it is why every click re-reads `GetMenuItemRect` instead of trusting where the frame
    # was put. Measured the hard way too: Fiji's frame moved 68 px between one park's
    # controls and its click -- a window somebody dragged -- and the round recorded the item
    # it actually had, so the row is honest and merely answers a question nobody asked.
    asked = {r["menu"]: r["item"] for r in controls}
    drifted = [r for r in third if asked.get(r["menu"]) not in (None, r["item"])]
    explains = set(THIRD_BRANCH_HYPOTHESES)
    for r in third:
        explains &= {name for name, fn in THIRD_BRANCH_HYPOTHESES.items()
                     if fn(r["item"], r["size"], r["monitor"]) == r["popup"][0]}
    green = (not bad and bool(keyboard)
             and all(r["hypothesis"] == "ignored" for r in keyboard)
             and (bool(clamped) or not needs_clamp))
    return {"controls": controls, "bad": bad, "lost": lost, "clamped": clamped,
            "keyboard": keyboard, "third": third, "drifted": drifted,
            "needs_clamp": needs_clamp, "green": green,
            "explains": explains if third else set()}


def report_clicked_park(measured, out=sys.stdout, path=CLICKED_PARK_TSV):
    """The clicked rounds against `dropdown_origin`, and commit the table (#114).

    Returns True when the sweep names ONE rule: every park green, and the **intersection**
    of the hypotheses each park's reading is consistent with is a single name. No one park
    can do that and the arithmetic says which -- `clamped` and `slid` agree wherever the
    slide fits, `flipped` and `mirrored` agree wherever it does not, and the two `mirrored`
    readings agree everywhere but the boundary. Three parks, one survivor.
    """
    print("\nDROP-DOWN PLACEMENT -- Fiji's own bar at solved parks (#114)", file=out)
    all_rows, green, explains = [], bool(measured["rounds"]), set(THIRD_BRANCH_HYPOTHESES)
    read = drifted = 0
    for round_ in measured["rounds"]:
        rows = clicked_park_rows(round_)
        all_rows.extend(rows)
        v = clicked_park_verdict(rows, round_["frame"])
        print(f"\n  PARK {round_['park']}  (asked {round_['asked']})  {round_['why']}",
              file=out)
        print(f"    CONTROLS: {len(v['controls'])} by message, "
              f"{len(v['controls']) - len(v['bad']) - len(v['lost'])} on the rule, "
              f"{len(v['lost'])} never opened; {len(v['clamped'])} "
              f"pushed into the horizontal clamp "
              f"({', '.join(r['menu'] for r in v['clamped']) or 'none'}"
              f"{'; none needed, the frame is wholly on the monitor' if not v['needs_clamp'] else ''})",
              file=out)
        if v["lost"]:
            print(f"      CONTROLS LOST (a gap, not a disagreement): "
                  f"{', '.join(r['menu'] for r in v['lost'])}", file=out)
        for r in v["bad"]:
            print(f"      CONTROL DIVERGES  {r['menu']:9} at {r['popup'][:2]}, rule says "
                  f"{r['rule']}", file=out)
        for r in v["drifted"]:
            print(f"      FRAME DRIFTED between the controls and the click: {r['menu']} "
                  f"item was {asked_item(v, r['menu'])} and is {r['item']} -- this row is "
                  f"a reading of a park nobody solved for", file=out)
        if v["needs_clamp"] and not v["clamped"]:
            print("      NO CONTROL ON THE CLAMP: the frame overhangs the monitor and "
                  "nothing here says which monitor Windows measured against, so the "
                  "reading is not attributable", file=out)
        # The other control, and the one that says the two gestures are compared at the
        # SAME park rather than across a move: the message route's own third-branch row.
        # #108 measured it keeping the item's left edge, which is `ignored`.
        for r in v["keyboard"]:
            print(f"      by message  {r['menu']:9} at {r['popup'][:2]} -> "
                  f"{r['hypothesis']}   (#108: a keyboard-opened drop-down keeps the "
                  f"item's left edge, so 'ignored' is the expected name)", file=out)
        print(f"    THE READING: {len(v['third'])} clicked drop-down(s) in the third "
              f"branch", file=out)
        for r in v["third"]:
            item, size, mon = r["item"], r["size"], r["monitor"]
            print(f"      {r['menu']:9} item {item}  {size[0]}x{size[1]}  landed at "
                  f"{r['popup'][:2]}  -> {r['hypothesis']}   rule says {r['rule']}",
                  file=out)
            for name, fn in sorted(THIRD_BRANCH_HYPOTHESES.items()):
                x = fn(item, size, mon)
                print(f"        {name:11} would be x={x}"
                      f"{'   <-- consistent' if x == r['popup'][0] else ''}", file=out)
            # The `y` is the other half of the same reading and separates two things the
            # `x` cannot here: the monitor's bottom from the work area's, 48 px apart.
            print(f"        y={r['popup'][1]}: the monitor's bottom would give "
                  f"{mon[3] - size[1]}, the work area's {r['work'][3] - size[1]}",
                  file=out)
        print(f"    consistent with: {sorted(v['explains']) or 'NOTHING'}   controls "
              f"{'green' if v['green'] else 'NOT GREEN'}", file=out)
        green = green and v["green"]
        drifted += len(v["drifted"])
        if v["third"]:
            # A drifted reading still constrains the rule -- the item rect is real and any
            # true rule has to explain it -- but it does not do the job its park was chosen
            # for, so it is counted separately rather than quietly credited.
            explains &= v["explains"]
            read += 1
    write_clicked_park(all_rows, path, out=out)
    survivors = sorted(explains) if read else []
    ok = green and len(survivors) == 1 and not drifted
    print(f"  ACROSS {read} PARKS ({drifted} at a park the frame had drifted to) the third "
          f"branch is consistent with {survivors or 'NOTHING'} -- "
          f"{'SETTLED' if ok else 'NOT SETTLED'}", file=out)
    return ok


def watch_fiji_dropdown(timeout=900.0, grace=10.0, out=sys.stdout):
    """Measure whatever drop-down a PERSON opens on Fiji's own menu bar (#25, rung 1).

    Pairs with `tools/menubar_fiji.js`, which keeps Fiji up and parks its window where
    the caller asks. Returns a dict of the bar's geometry plus a list of every distinct
    popup seen, each with its window and client rects and its own pixels.

    **A person, and this is the SECOND rung rather than the only one** -- see
    `drive_fiji_dropdowns`, which opens all eight by message with nobody at the desk. Kept,
    and kept first, because a **click** is what map #64 is about and the two gestures are
    measured not to agree: in `dropdown_origin`'s third branch a clicked drop-down slides
    clear of its bar item and a keyboard-opened one does not. So this is the instrument for
    the gesture the product cares about, and the driven sweep is the one needing no person.

    The four reasons this docstring gave for "a person, and not a message" are each still
    true, and the conclusion did not follow from them. `AwtMenu::AddItem` passes
    `(LPCTSTR) this` -- the peer pointer -- as `lpNewItem` under `MF_OWNERDRAW`, so a Fiji
    menu item's label is never a string in the `HMENU` and `SC_KEYMENU` has no mnemonic to
    match; `WM_NCLBUTTONDOWN`/`HTMENU` and `SC_MOUSEMENU` do nothing when sent; and #23's
    `MN_SELECTITEM`/`MN_OPENHIERARCHY` address a popup window that only exists once the menu
    is already open. **What nobody checked is that `SC_KEYMENU` needs a mnemonic only when
    you give it one** -- `wParam == 0` matches nothing and enters the bar's tracking mode,
    from where the keyboard walks. Four true facts, one wrong conclusion, four tickets of
    clicking.

    Park Fiji low on the screen and one click measures two branches at once: a short
    drop-down still fits below the band and a tall one has to flip above it.

    Two things read while the popup is up, because a popup is transient: its rectangles,
    and its pixels. The capture is retried, because a `#32768` exists before it has
    painted and `GetWindowDC` returns an all-zero surface until then -- which looks like
    the black `PrintWindow` gives and is nothing of the kind.
    """
    deadline = time.time() + timeout
    while not os.path.exists(DROPDOWN_MARKER):
        if time.time() > deadline:
            print("Fiji never wrote its marker", file=out)
            return None
        time.sleep(0.25)
    hwnd = find_frame()
    if not hwnd:
        print("no Fiji frame", file=out)
        return None
    hmenu = u32.GetMenu(hwnd)
    if not hmenu:
        print("Fiji's frame reports no menu", file=out)
        return None
    frame = window_rect(hwnd)
    result = {"frame": frame, "client": client_rect(hwnd),
              "monitor": monitor_rect(hwnd), "labels": list(BAR_LABELS),
              "items": [rect_tuple(u32.GetMenuItemRect, hwnd, hmenu, i)
                        for i in range(len(BAR_LABELS))],
              "popups": []}
    print("Fiji's own menu bar:", file=out)
    for label, r in zip(BAR_LABELS, result["items"], strict=False):
        print(f"  {label:9} {r}  w={r[2]-r[0]} h={r[3]-r[1]}", file=out)
    print("  pinned ITEM_WIDTHS "
          f"{fiji_menubar.ITEM_WIDTHS}   BAND_HEIGHT {fiji_menubar.BAND_HEIGHT}",
          file=out)
    print("\nOpen a drop-down on it, then press Escape.", file=out, flush=True)

    seen, last = set(), None
    while time.time() < deadline:
        for phwnd, prect in open_popups(minimum=8):
            if prect in seen:
                continue
            seen.add(prect)
            rec = {"window": prect, "client": client_rect(phwnd),
                   "monitor": monitor_rect(phwnd),
                   "pixels": painted_window_pixels(phwnd, prect),
                   "frame_pixels": painted_window_pixels(hwnd, frame)}
            result["popups"].append(rec)
            print(f"  popup {len(result['popups']) - 1}: window={prect} "
                  f"client={rec['client']}", file=out, flush=True)
            last = time.time()
        if last is not None and time.time() - last > grace:
            break
        time.sleep(0.2)
    with open(DROPDOWN_DONE, "w", encoding="utf-8") as fh:    # lets Fiji reach halt(0)
        fh.write("done\n")
    return result if result["popups"] else None


def report_fiji_dropdown(measured, out=sys.stdout):
    """Every drop-down the person opened, against `fiji_menubar.dropdown_origin`."""
    print("\nDROP-DOWN PLACEMENT -- Fiji's own menu bar", file=out)
    items = dict(zip(measured["labels"], measured["items"], strict=False))
    for i, p in enumerate(measured["popups"]):
        pw, mon = p["window"], p["monitor"]
        size = (pw[2] - pw[0], pw[3] - pw[1])
        hits = [name for name, it in items.items()
                if fiji_menubar.dropdown_origin(it, size, mon) == (pw[0], pw[1])]
        below = [name for name in hits if items[name][3] == pw[1]]
        print(f"  popup {i}: {size[0]}x{size[1]} at {pw[:2]}  "
              f"rule holds for {hits or 'NO ITEM'}"
              f"{'  (below)' if below else '  (above or clamped)'}", file=out)


def dropdown_asset(measured, index=0, margin=REFERENCE_MARGIN):
    """Fiji's menu band and one of its drop-downs, composited at the measured offset.

    Both halves are the real application's own `GetWindowDC` pixels; the only thing
    claimed about the space between them is the geometry that put the two rectangles
    there. Same reasoning as `menupopup-submenu-338x343.png`: a screen read of the union
    would contain whatever was behind, which on this desktop is an always-on-top browser.
    """
    p = measured["popups"][index]
    band, pop = p.get("frame_pixels"), p.get("pixels")
    if band is None or pop is None:
        return None
    frame, pw = measured["frame"], p["window"]
    # The frame's own band strip: the caption is neither measured nor interesting here.
    top = fiji_menubar.FRAME_CAPTION_H
    band = band[top:top + fiji_menubar.FOOTPRINT_H]
    xs = [frame[0], pw[0]]
    ys = [frame[1] + top, pw[1]]
    left, topmost = min(xs) - margin, min(ys) - margin
    width = max(frame[0] + band.shape[1], pw[2]) - left + margin
    height = max(frame[1] + top + band.shape[0], pw[3]) - topmost + margin
    canvas = np.full((height, width, 3), fiji_menubar.POPUP_BACKGROUND, np.uint8)
    for arr, (x, y) in ((band, (frame[0], frame[1] + top)), (pop, (pw[0], pw[1]))):
        canvas[y - topmost:y - topmost + arr.shape[0],
               x - left:x - left + arr.shape[1]] = arr
    return canvas


# --------------------------------------------------------------------------
# A POPUP TALLER THAN THE MONITOR (#24)
# --------------------------------------------------------------------------
SCROLL_REFERENCE = "docs/wayfinder/menupopup-scrolled-211x1434.png"

#: How many rows of each end the review sheet shows. The popup is 1418 px of mostly
#: identical item rows; everything this ticket settled is in the first and last 140.
SCROLL_CROP = 140

#: The submenu labels `tools/menupopup_fiji.js` builds, so PyFiji's rendering of the
#: same popup is a like-for-like comparison and not two different strings.
SCROLL_LABELS = ("Brightness/Contrast...", "Window/Level...", "Color Balance...",
                 "Threshold...", "Size...")

#: (name, rows, index of every separator) — the four cases that pin the clamp's grain.
#: 55 fits a 1440 monitor at 1436 px and 56 cannot at 1462; the fourth has rows of two
#: different heights, which is what says the rule counts *rows* and not pixels.
#: The fifth is the boundary itself: 51 items and 12 separators is 1440 px exactly, which
#: is the only request that can tell "fits when it is <= the monitor" apart from "< it".
SCROLL_CASES = (("fits whole", 55, ()),
                ("exactly the monitor", 63, tuple(range(4, 63, 5))),
                ("one row too many", 56, ()),
                ("far too many", 200, ()),
                ("mixed row heights", 70, tuple(range(3, 70, 4))))


def scroll_labels(count, separators=()):
    return tuple("-" if i in separators else
                 (SCROLL_LABELS[i] if i < len(SCROLL_LABELS)
                  else f"{SCROLL_LABELS[0]} {i}")
                 for i in range(count))


def capture_scroll_probe(count, separators=(), at=(240, 40)):
    """A tall owner-draw popup of our own, so the clamp can be measured without Fiji.

    Rung 2, and it exists for the cases Fiji cannot be made to show: a popup whose rows
    are not all the same height, and the boundary either side of a single row. Same
    request AWT makes — `MF_OWNERDRAW`, `MeasureSelf`'s height — so Windows takes the
    same path it takes for Fiji, which `--scroll` then confirms at rung 1.
    """
    from menuband import _WNDCLASSW, DRAWITEMSTRUCT, MEASUREITEMSTRUCT, WNDPROC, _arial_hfont
    k32 = C.WinDLL("kernel32", use_last_error=True)
    u32.CreateWindowExW.restype = W.HWND
    u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int,
                                    C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU,
                                    W.HINSTANCE, W.LPVOID]
    hfont = _arial_hfont()
    check = u32.GetSystemMetrics(SM_CXMENUCHECK)
    if check == 15:
        check = fiji_menubar.POPUP_CHECK_GUTTER
    labels, result = {}, {}
    spec = scroll_labels(count, separators)

    def advance(hdc, text):
        size = W.SIZE()
        gdi.GetTextExtentPoint32W(hdc, text, len(text), C.byref(size))
        return size

    def wndproc(hwnd, msg, wparam, lparam):
        if msg == WM_MEASUREITEM:
            mi = MEASUREITEMSTRUCT.from_address(lparam)
            if mi.CtlType == ODT_MENU:
                hdc = u32.GetDC(hwnd)
                old = gdi.SelectObject(hdc, hfont)
                mi.itemWidth = advance(hdc, labels[mi.itemData]).cx + check
                gdi.SelectObject(hdc, old)
                u32.ReleaseDC(hwnd, hdc)
                mi.itemHeight = fiji_menubar.POPUP_ITEM_H
                return 1
        if msg == WM_DRAWITEM:
            di = DRAWITEMSTRUCT.from_address(lparam)
            if di.CtlType == ODT_MENU:
                label = labels[di.itemData]
                brush = gdi.CreateSolidBrush(u32.GetSysColor(COLOR_MENU))
                u32.FillRect(di.hDC, C.byref(di.rcItem), brush)
                gdi.DeleteObject(brush)
                old = gdi.SelectObject(di.hDC, hfont)
                gdi.SetBkMode(di.hDC, 1)                        # TRANSPARENT
                size = advance(di.hDC, label)
                gdi.SetTextColor(di.hDC, u32.GetSysColor(COLOR_MENUTEXT))
                gdi.TextOutW(di.hDC, di.rcItem.left + check,
                             (di.rcItem.top + di.rcItem.bottom - size.cy) // 2,
                             label, len(label))
                gdi.SelectObject(di.hDC, old)
                return 1
        if msg == WM_TIMER:
            u32.KillTimer(hwnd, wparam)
            for handle, rect in open_popups(minimum=0):
                measured = measure_open_popup(handle, rect)
                measured["window_dc"] = painted_window_pixels(handle, rect)
                result["popup"] = measured
            u32.EndMenu()
            return 0
        return u32.DefWindowProcW(hwnd, msg, wparam, lparam)

    proc = WNDPROC(wndproc)
    cls = f"PyFijiScrollProbe{count}{len(separators)}"
    wc = _WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.hInstance = k32.GetModuleHandleW(None)
    wc.lpszClassName = cls
    if not u32.RegisterClassW(C.byref(wc)):
        raise RuntimeError(f"RegisterClass failed: {C.get_last_error()}")
    hmenu = u32.CreatePopupMenu()
    for index, label in enumerate(spec):
        if label == "-":
            u32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            continue
        labels[index] = label
        u32.AppendMenuW(hmenu, MF_OWNERDRAW, index + 1, label)
        info = MENUITEMINFOW()
        info.cbSize, info.fMask, info.dwItemData = C.sizeof(info), MIIM_DATA, index
        u32.SetMenuItemInfoW(hmenu, index, True, C.byref(info))
    hwnd = u32.CreateWindowExW(0, cls, "scroll probe", 0x00CF0000, 40, 40, 200, 120,
                               None, None, wc.hInstance, None)
    try:
        u32.SetForegroundWindow(hwnd)
        u32.SetTimer(hwnd, 1, 350, None)
        u32.TrackPopupMenu(hmenu, 0x0100, at[0], at[1], 0, hwnd, None)
    finally:
        u32.DestroyMenu(hmenu)
        u32.DestroyWindow(hwnd)
        u32.UnregisterClassW(cls, wc.hInstance)
        gdi.DeleteObject(hfont)
    return result.get("popup")


def report_scroll_probe(out=sys.stdout):
    """Every case of `scrolled_popup_height` against the probe, with no Fiji involved."""
    print("\nA POPUP TALLER THAN THE MONITOR -- owner-draw probe", file=out)
    for name, count, separators in SCROLL_CASES:
        got = capture_scroll_probe(count, separators)
        if not got:
            print(f"  {name:20} nothing opened", file=out)
            continue
        rows = [height for _, _, _, _, _, height in got["items"]]
        screen = got["monitor"][3] - got["monitor"][1]
        want = fiji_menubar.scrolled_popup_height(rows, screen)
        window, client, inset = got["window"], got["client"], got["client_inset"]
        band = fiji_menubar.POPUP_SCROLL_BAND
        scrolled = inset[1] == band
        print(f"  {name:20} asked {fiji_menubar.popup_height(rows):5}  "
              f"granted {window[1]:5}  client {client[1]:5}  inset {inset}  "
              f"{'scrolls' if scrolled else 'fits   '}  rule {want:5} "
              f"{'OK' if want == window[1] else 'WRONG'}", file=out)
        if scrolled:
            print(f"  {'':20} client is {client[1]} = the first "
                  f"{sum(1 for _ in _leading_rows(rows, client[1]))} whole rows; "
                  f"the next would have overflowed", file=out)


def _leading_rows(rows, room):
    used = 0
    for height in rows:
        if used + height > room:
            return
        used += height
        yield height


def report_scrolled(measured, out=sys.stdout):
    """Fiji's own clamped submenu against `scrolled_popup_height` and `submenu_origin`."""
    parent, child, index = measured
    band = fiji_menubar.POPUP_SCROLL_BAND
    rows = [height for _, _, _, _, _, height in child["items"]]
    screen = child["monitor"]
    print("\nFIJI'S OWN POPUP, CLAMPED -- rung 1", file=out)
    print(f"  monitor {screen}   parent {parent['rect']}", file=out)
    print(f"  child window {child['window']} at {child['rect'][:2]}   "
          f"client {child['client']}   inset {child['client_inset']}", file=out)
    print(f"  asked {fiji_menubar.popup_height(rows)}   "
          f"rule says {fiji_menubar.scrolled_popup_height(rows, screen[3] - screen[1])}"
          f"   Windows gave {child['window'][1]}", file=out)
    visible = sum(1 for _ in _leading_rows(rows, child["client"][1]))
    print(f"  {visible} of {len(rows)} rows fit the client, exactly filling it: "
          f"{sum(_leading_rows(rows, child['client'][1])) == child['client'][1]}",
          file=out)
    origin_x, origin_y = parent["origin"]
    _, _, ix, iy, iw, ih = parent["items"][index]
    item = (origin_x + ix, origin_y + iy, origin_x + ix + iw, origin_y + iy + ih)
    want = fiji_menubar.submenu_origin(parent["rect"], item,
                                       (child["window"][0], child["window"][1]), screen)
    print(f"  parent item {item}", file=out)
    print(f"  submenu_origin says {want}, Windows said {child['rect'][:2]}   "
          f"{'OK' if want == child['rect'][:2] else 'WRONG'}", file=out)
    print(f"  the arrow bands are rows 0..{band - 1} and "
          f"{child['window'][1] - band}..{child['window'][1] - 1}", file=out)


def scrolled_asset(child, margin=REFERENCE_MARGIN):
    """The clamped popup's own `GetWindowDC` surface, on a field-coloured margin.

    One window, so unlike the submenu pair there is nothing composited and nothing
    claimed about a gap: every pixel inside the border is that popup's own.
    """
    arr = child.get("window_dc")
    if arr is None or not arr.any():
        return None
    canvas = np.full((arr.shape[0] + 2 * margin, arr.shape[1] + 2 * margin, 3),
                     fiji_menubar.POPUP_BACKGROUND, np.uint8)
    canvas[margin:margin + arr.shape[0], margin:margin + arr.shape[1]] = arr
    return canvas


def scroll_crop(arr, rows=SCROLL_CROP, gap=8):
    """The first and last `rows` of a tall popup, joined by a visible gap.

    The sheet is for eyes and a 1418 px pane is for nothing. Everything #24 settled is
    at the two ends, so the middle is dropped rather than scaled — and the gap is drawn
    in a colour the popup does not contain, so nobody reads the join as a border.
    """
    if arr.shape[0] <= 2 * rows + gap:
        return arr
    spacer = np.full((gap, arr.shape[1], 3), (250, 250, 250), np.uint8)
    return np.concatenate([arr[:rows], spacer, arr[-rows:]])


# --------------------------------------------------------------------------
# WHAT WINDOWS ADDS TO A POPUP'S WIDTH (#26)
# --------------------------------------------------------------------------
#: One case is one popup, as (name, spec, what the case is for). A spec entry is a dict:
#:
#:   label    the item's text
#:   accel    an accelerator, folded into the request the way `MeasureSelf` does
#:   kind     "owner" (the default, what `AwtMenu::AddItem` always produces), "string"
#:            (what it never produces), or "sep"
#:   sub      child labels, which makes the item `MF_POPUP`
#:   checked  `MF_CHECKED`
#:
#: The cases exist to change one thing at a time against a fixed item set. `POPUP_WIDTH_PAD`
#: was measured on two popups that both had a separator in them, so the pair that isolates
#: it is the third and fourth here: the same nine labels, with the separator taken out.
WIDTH_ITEMS = ("8-bit", "16-bit", "32-bit", "8-bit Color", "Show Info...",
               "Properties...", "a disabled item")
WIDTH_WIDE = ("Brightness/Contrast...", "Window/Level...", "Color Balance...")

#: A window class cannot be registered twice, so each probe needs its own name. A counter
#: rather than `id(spec)`, which is reused the moment a spec is collected.
_WIDTH_SEQ = [0]


def _width_spec(labels, **kw):
    return [{"label": lab, "kind": "sep"} if lab == "-" else dict(label=lab, **kw)
            for lab in labels]


def width_cases():
    """The sweep, built rather than spelled out so the item set is visibly held fixed."""
    accel = [dict(label=lab, accel=(fiji_menubar.accelerator_text(key, shift)
                                    if key else None))
             for lab, key, shift, _ in ACCEL_ITEMS if lab != "-"]
    cases = [
        ("nine labels, one separator", _width_spec((*WIDTH_ITEMS[:4], "-", *WIDTH_ITEMS[4:])),
         "what #20 measured: 111 -> 147"),
        ("nine labels, no separator", _width_spec(WIDTH_ITEMS),
         "the same request, 22 px narrower -- the pair that isolates the term"),
        ("nine labels, five separators",
         _width_spec(WIDTH_ITEMS[:1] + ("-",) * 5 + WIDTH_ITEMS[1:]),
         "per popup and not per separator"),
        ("three wide labels", _width_spec(WIDTH_WIDE), "155 -> 169"),
        ("...and a separator", _width_spec((*WIDTH_WIDE, "-",)),
         "the same 22 at a different magnitude, so it widens rather than floors"),
        ("...and a STRING row instead",
         [*_width_spec(WIDTH_WIDE), dict(label="x", kind="string")],
         "the real predicate: any row Windows measures itself"),
        ("...and an MF_POPUP item",
         [*_width_spec(WIDTH_WIDE), dict(label="Adjust", sub=list(WIDTH_WIDE))],
         "the arrow column ruled out"),
        ("...and a checked item",
         [*_width_spec(WIDTH_WIDE), dict(label="Size...", checked=True)],
         "the check column ruled out"),
        ("...and twelve more rows", _width_spec(WIDTH_WIDE + WIDTH_ITEMS + WIDTH_ITEMS[:5]),
         "the row count ruled out"),
        ("accelerators on some items", accel, "#21's items with its separator removed"),
        ("accelerators on every item",
         [dict(label=lab, accel="Ctrl+W") for lab in WIDTH_WIDE],
         "the accelerator column ruled out"),
    ]
    for text in ("A", "Adjust", "a disabled item", "Brightness/Contrast..."):
        cases.append((f"one item {text!r}, no separator", _width_spec(("8-bit", text)),
                      "the magnitude sweep"))
        cases.append((f"one item {text!r}, separator", _width_spec(("8-bit", "-", text)),
                      "the same, 22 px wider"))
    return tuple(cases)


def capture_width_probe(spec, at=(240, 240), sub_at=None):
    """One popup from `spec`, measured. Returns (measured, requests) or None.

    Generalises `capture_scroll_probe` in the one direction #26 needs -- the *contents* of
    the request rather than the number of them -- and records what `WM_MEASUREITEM`
    actually returned, so the granted width is compared against a measurement of the
    request rather than a recomputation of it.

    With `sub_at` the item at that index is opened as a real submenu (`MN_SELECTITEM` +
    `MN_OPENHIERARCHY`, #23's route) and both popups come back, which is what crosses "has
    a separator" against "is a submenu" -- the one confound Fiji's own two popups cannot
    separate, since they differ in both at once.
    """
    from menuband import _WNDCLASSW, DRAWITEMSTRUCT, MEASUREITEMSTRUCT, WNDPROC, _arial_hfont
    k32 = C.WinDLL("kernel32", use_last_error=True)
    u32.CreateWindowExW.restype = W.HWND
    u32.CreateWindowExW.argtypes = [W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD, C.c_int,
                                    C.c_int, C.c_int, C.c_int, W.HWND, W.HMENU,
                                    W.HINSTANCE, W.LPVOID]
    hfont = _arial_hfont()
    check = fiji_menubar.POPUP_CHECK_GUTTER
    labels = {i: item.get("label", "") for i, item in enumerate(spec)}
    for i, item in enumerate(spec):
        for j, name in enumerate(item.get("sub") or ()):
            labels[1000 * (i + 1) + j] = name
    requests, result, children = {}, {}, []

    def advance(hdc, text):
        size = W.SIZE()
        gdi.GetTextExtentPoint32W(hdc, text, len(text), C.byref(size))
        return size

    def wndproc(hwnd, msg, wp, lp):
        if msg == WM_MEASUREITEM:
            mi = MEASUREITEMSTRUCT.from_address(lp)
            if mi.CtlType == ODT_MENU:
                key = mi.itemData
                item = (spec[key] if key < 1000 else {})
                hdc = u32.GetDC(hwnd)
                old = gdi.SelectObject(hdc, hfont)
                width = advance(hdc, labels[key]).cx + check
                if item.get("accel"):
                    width += advance(hdc, item["accel"]).cx + check
                gdi.SelectObject(hdc, old)
                u32.ReleaseDC(hwnd, hdc)
                mi.itemWidth, mi.itemHeight = width, fiji_menubar.POPUP_ITEM_H
                requests[key] = width
                return 1
        if msg == WM_DRAWITEM:
            di = DRAWITEMSTRUCT.from_address(lp)
            if di.CtlType == ODT_MENU:
                label = labels[di.itemData]
                brush = gdi.CreateSolidBrush(u32.GetSysColor(COLOR_MENU))
                u32.FillRect(di.hDC, C.byref(di.rcItem), brush)
                gdi.DeleteObject(brush)
                old = gdi.SelectObject(di.hDC, hfont)
                gdi.SetBkMode(di.hDC, 1)                        # TRANSPARENT
                size = advance(di.hDC, label)
                gdi.SetTextColor(di.hDC, u32.GetSysColor(COLOR_MENUTEXT))
                gdi.TextOutW(di.hDC, di.rcItem.left + check,
                             (di.rcItem.top + di.rcItem.bottom - size.cy) // 2,
                             label, len(label))
                gdi.SelectObject(di.hDC, old)
                return 1
        if msg == WM_TIMER:
            u32.KillTimer(hwnd, wp)
            found = open_popups(minimum=0)
            if wp == 1 and sub_at is not None and found:
                # Recorded while there is exactly one popup, for the reason
                # `probe_submenu` gives: once the child is up the rects cannot say which
                # is which.
                result["parent"] = found[0][0]
                open_hierarchy(found[0][0], sub_at)
                u32.SetTimer(hwnd, 2, 300, None)
                return 0
            result["popups"] = [(h, measure_open_popup(h, r)) for h, r in found]
            u32.EndMenu()
            return 0
        return u32.DefWindowProcW(hwnd, msg, wp, lp)

    proc = WNDPROC(wndproc)
    _WIDTH_SEQ[0] += 1
    cls = f"PyFijiWidthProbe{_WIDTH_SEQ[0]}"
    wc = _WNDCLASSW()
    wc.lpfnWndProc = proc
    wc.hInstance = k32.GetModuleHandleW(None)
    wc.lpszClassName = cls
    if not u32.RegisterClassW(C.byref(wc)):
        raise RuntimeError(f"RegisterClass failed: {C.get_last_error()}")
    hmenu = u32.CreatePopupMenu()
    for index, item in enumerate(spec):
        kind = item.get("kind", "owner")
        if kind == "sep":
            u32.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
            continue
        flags = MF_OWNERDRAW if kind == "owner" else 0
        if item.get("checked"):
            flags |= 0x0008                                     # MF_CHECKED
        if item.get("sub"):
            child = u32.CreatePopupMenu()
            children.append(child)
            for j, name in enumerate(item["sub"]):
                if name == "-":
                    u32.AppendMenuW(child, MF_SEPARATOR, 0, None)
                    continue
                key = 1000 * (index + 1) + j
                u32.AppendMenuW(child, flags, key, name)
                info = MENUITEMINFOW()
                info.cbSize, info.fMask = C.sizeof(info), MIIM_DATA
                info.dwItemData = key
                u32.SetMenuItemInfoW(child, j, True, C.byref(info))
            u32.AppendMenuW(hmenu, flags | MF_POPUP, child, item["label"])
        else:
            u32.AppendMenuW(hmenu, flags, index + 1, item["label"])
        info = MENUITEMINFOW()
        info.cbSize, info.fMask, info.dwItemData = C.sizeof(info), MIIM_DATA, index
        u32.SetMenuItemInfoW(hmenu, index, True, C.byref(info))
    hwnd = u32.CreateWindowExW(0, cls, "width probe", 0x00CF0000, 40, 40, 200, 120,
                               None, None, wc.hInstance, None)
    try:
        u32.SetForegroundWindow(hwnd)
        u32.SetTimer(hwnd, 1, 300, None)
        u32.TrackPopupMenu(hmenu, TPM_LEFTALIGN | TPM_TOPALIGN | TPM_RETURNCMD,
                           at[0], at[1], 0, hwnd, None)
    finally:
        for child in children:
            u32.DestroyMenu(child)
        u32.DestroyMenu(hmenu)
        u32.DestroyWindow(hwnd)
        u32.UnregisterClassW(cls, wc.hInstance)
        gdi.DeleteObject(hfont)
    found = result.get("popups")
    if not found:
        return None
    if sub_at is None:
        return found[0][1], requests
    if len(found) != 2:
        return None
    which = [h for h, _ in found].index(result["parent"])
    return found[which][1], found[1 - which][1], requests


def report_width_probe(out=sys.stdout):
    """The whole sweep against `fiji_menubar.popup_width`, with no Fiji involved."""
    print("\nWHAT WINDOWS ADDS TO A POPUP'S WIDTH -- owner-draw probe", file=out)
    for name, spec, why in width_cases():
        got = capture_width_probe(spec)
        if not got:
            print(f"  {name:34} nothing opened", file=out)
            continue
        measured, requests = got
        separator = any(item.get("kind") == "sep" or item.get("kind") == "string"
                        for item in spec)
        items = [w for key, w in requests.items() if key < 1000]
        want = fiji_menubar.popup_width(items, separator)
        client = measured["client"][0]
        print(f"  {name:34} request {max(items):4}  granted {client:4}  "
              f"pad {client - max(items):3}  rule {want:4} "
              f"{'OK   ' if want == client else 'WRONG'}  {why}", file=out)
    print("\n  and the cross, because Fiji's own two popups differ in both at once",
          file=out)
    for parent_sep in (False, True):
        for child_sep in (False, True):
            parent = ([*_width_spec(WIDTH_ITEMS + (("-",) if parent_sep else ())), dict(label="Adjust",
                              sub=list(WIDTH_WIDE) + (["-"] if child_sep else []))])
            got = capture_width_probe(parent, sub_at=len(parent) - 1)
            name = (f"parent {'sep' if parent_sep else '---'}, "
                    f"child {'sep' if child_sep else '---'}")
            if not got:
                print(f"  {name:34} nothing opened", file=out)
                continue
            top, child, requests = got
            pitems = [w for key, w in requests.items() if key < 1000]
            citems = [w for key, w in requests.items() if key >= 1000]
            print(f"  {name:34} parent {max(pitems):4} -> {top['client'][0]:4} "
                  f"(rule {fiji_menubar.popup_width(pitems, parent_sep):4})"
                  f"   child {max(citems):4} -> {child['client'][0]:4} "
                  f"(rule {fiji_menubar.popup_width(citems, child_sep):4})", file=out)


# --------------------------------------------------------------------------
# WHICH SEPARATORS WINDOWS LAYS OUT (#27)
# --------------------------------------------------------------------------
#: Qt drops a leading, trailing or repeated separator and Windows draws every one of
#: them, which is a *row count* difference rather than a paint. The cases are stated as
#: positions rather than as contents, because position is the whole variable: the same
#: separator is kept or dropped by Qt depending only on where in the list it sits.
#:
#: Rung 2 -- Windows lays the popup out and `GetMenuItemRect` reports it, and only the
#: request is ours. Rung 1 is `docs/wayfinder/menubar-dropdown-641x215.png`, which is
#: Fiji's own `Window` drop-down with two adjacent etches in it; see the test suite's
#: `FIJI_WINDOW_ROWS`. This exists so the claim is re-runnable rather than archaeology.
SEPARATOR_CASES = (
    ("three items then a separator", ("8-bit", "16-bit", "32-bit", "-")),
    ("an item, two separators, an item", ("8-bit", "-", "-", "16-bit")),
    ("a separator then two items", ("-", "8-bit", "16-bit")),
    ("three trailing separators", ("8-bit", "-", "-", "-")),
    ("Fiji's own Window rows", ("Show All", "Main Window [enter]", "Put Behind [tab]",
                                "Cascade", "Tile", "-", "-", "Console")),
)


def report_separator_probe(out=sys.stdout):
    """Every case's laid-out rows, against `fiji_menubar.popup_height` over all of them.

    The check is deliberately "Windows laid out as many rows as were appended", because
    that is the whole finding: Windows has no collapsing rule, so the row list and the
    item list are the same list. Qt's answer is printed beside it for the size of the gap.
    """
    print("\nWHICH SEPARATORS WINDOWS LAYS OUT -- owner-draw probe", file=out)
    for name, labels in SEPARATOR_CASES:
        got = capture_width_probe(_width_spec(labels))
        if not got:
            print(f"  {name:34} nothing opened", file=out)
            continue
        measured, _requests = got
        rows = [(kind, h) for _i, kind, _x, _y, _w, h in measured["items"]]
        want = fiji_menubar.popup_height(
            [fiji_menubar.POPUP_SEPARATOR_H if lab == "-" else fiji_menubar.POPUP_ITEM_H
             for lab in labels])
        # The *window*, because `popup_height` includes the frame's two insets where
        # `client` is the rows alone. Both are printed so the 6 px is visible.
        window, client = measured["window"][1], measured["client"][1]
        # What Qt would have laid out, from `QMenuPrivate::getLastVisibleAction` and
        # `updateActionRects` -- trailing separators dropped, then any that follows another.
        last = len(labels) - 1
        while last >= 0 and labels[last] == "-":
            last -= 1
        kept, previous_was_separator = [], True
        for lab in labels[:last + 1]:
            if previous_was_separator and lab == "-":
                continue
            previous_was_separator = (lab == "-")
            kept.append(lab)
        qt = fiji_menubar.popup_height(
            [fiji_menubar.POPUP_SEPARATOR_H if lab == "-" else fiji_menubar.POPUP_ITEM_H
             for lab in kept])
        print(f"  {name:34} {len(labels)} appended, {len(rows)} laid out  "
              f"window {window:5} (client {client:4})  rule {want:5} "
              f"{'OK   ' if want == window and len(rows) == len(labels) else 'WRONG'}  "
              f"Qt would give {len(kept)} rows / {qt} px", file=out)
        print(f"     {'  '.join(f'{k[:3]}{h}' for k, h in rows)}", file=out)


#: Fiji's own `Window` drop-down, row for row, from the menu dump #8 took out of the
#: running application with nothing open. `Show All` carries the accelerator #21 pinned.
FIJI_WINDOW_ROWS = ("Show All\tCtrl+Close Bracket", "Main Window [enter]",
                    "Put Behind [tab]", "Cascade", "Tile", "-", "-", "Console")


def render_fiji_window_rows():
    """PyFiji's popup for Fiji's own `Window` rows, so the two can be looked at together.

    Fiji's rows rather than one of PyFiji's menus, because `pyfiji.ij1.menus` is
    scaffolding without a window list — `Console` and the second separator are runtime
    entries. Feeding the measured rows straight in is the only way to put the same popup
    on both sides, and it stays here in the tool rather than in the table for that reason.

    The style has to be installed on the menu, not the application: see
    `render_pyfiji_scrolled`, whose first pane came out as the wrong widget for exactly
    that reason.
    """
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from pyfiji.ij1 import menus as ij1_menus
    from pyfiji.ui.fonts import ij_font
    from pyfiji.ui.menu import Ij1Menu
    from pyfiji.ui.menu_style import Ij1MenuStyle
    QApplication.instance() or QApplication([])
    style = Ij1MenuStyle()
    menu = Ij1Menu("Window")
    menu.setStyle(style)
    menu.setFont(ij_font(ij1_menus.MENU_FONT_SIZE))
    for label in FIJI_WINDOW_ROWS:
        menu.addSeparator() if label == "-" else menu.addAction(label)
    menu.ensurePolished()
    menu.resize(menu.sizeHint())
    img = menu.grab().toImage().convertToFormat(QImage.Format_RGB32)
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    return arr, (menu, style)


# --------------------------------------------------------------------------
# PyFiji's side
# --------------------------------------------------------------------------
def render_pyfiji_scrolled(count=70):
    """PyFiji's own popup of the same 70 rows, so the two ends can be compared by eye.

    A synthetic menu rather than one of PyFiji's own, for the same reason the Fiji side
    is synthetic: nothing Fiji ships overflows a 1440-tall monitor, so the only way to
    photograph this surface here is to ask both applications for the same long popup.

    The style has to be installed on each menu, because `pyfiji.ui.main_window` installs
    it that way rather than on the application — and without it none of the four metrics
    #24 depends on apply, so the popup comes back in two columns with Qt's own chevrons on
    it. That is exactly the pane this function first produced, which is worth a sentence
    here: an output that looks like a menu and is not the one under test.

    `WA_DontShowOnScreen` then `show()` runs the real `showEvent` — which is where the
    clamp and the placement live — without mapping a window. `popup()` also works and also
    makes Windows raise 0x8001010d on this desktop.
    """
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from pyfiji.ui import fonts
    from pyfiji.ui.menu import Ij1Menu
    from pyfiji.ui.menu_style import Ij1MenuStyle
    QApplication.instance() or QApplication([])
    font = fonts.ij_font(15)          # ij1's menu font; see pyfiji.ij1.fonts
    style = Ij1MenuStyle()            # setStyle does not take ownership; see the return
    parent = Ij1Menu("Image")
    parent.setStyle(style)
    parent.setFont(font)
    for label in ("8-bit", "16-bit", "32-bit", "Adjust"):
        parent.addAction(label)
    parent.resize(parent.sizeHint())
    parent.move(1556, 4)
    child = Ij1Menu("Adjust", parent_menu=parent)
    child.setStyle(style)
    child.setFont(font)
    for label in scroll_labels(count):
        child.addAction(label)
    parent.addMenu(child)
    child.resize(child.sizeHint())
    child.setAttribute(Qt.WA_DontShowOnScreen, True)
    child.show()
    img = child.grab().toImage().convertToFormat(QImage.Format_RGB32)
    arr = np.frombuffer(img.constBits(), np.uint8).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    return arr, (parent, child, style)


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


# --------------------------------------------------------------------------
# THE CHECK MARK (#22)
# --------------------------------------------------------------------------
# No probe and no JRE. The glyph is a measurement of `REFERENCE` — 21 pixels of the
# checked `16-bit` row — so the way to check it is to diff PyFiji's against those same
# pixels. The four-point chain behind the pin (`check.bmp` -> the `CHECK_BITMAP` in the
# `awt.dll` Fiji loads -> GDI's own `StretchBlt` -> this capture, all agreeing byte for
# byte) was walked once and is written up in ADR 0006; it is deliberately not a tool
# here, because ADR 0005 pins the Fiji install and therefore its bundled JRE, so there
# is no version for a re-run to catch drifting — and a script in the tree that loads
# `awt.dll` would misrepresent where this constant comes from.
def render_pyfiji_reference_rows(checked="16-bit"):
    """PyFiji's popup of `REFERENCE_ITEMS`, with the same row checked Fiji's has.

    The sheet's own `Image` pane cannot show this: nothing in `pyfiji.ij1.menus` is
    checkable yet, because which of `Image ▸ Type`'s nine is checked comes from the
    current image and there is no image model. So this feeds the reference's rows in
    directly, the same move `render_fiji_window_rows` makes and for the same reason.

    Style on the menu, not the application — see `render_pyfiji_scrolled`, whose first
    pane came out as the wrong widget for exactly that reason.
    """
    from PySide6.QtGui import QImage
    from PySide6.QtWidgets import QApplication

    from pyfiji.ij1 import menus as ij1_menus
    from pyfiji.ui.fonts import ij_font
    from pyfiji.ui.menu import Ij1Menu
    from pyfiji.ui.menu_style import Ij1MenuStyle
    QApplication.instance() or QApplication([])
    style = Ij1MenuStyle()
    menu = Ij1Menu("Image")
    menu.setStyle(style)
    menu.setFont(ij_font(ij1_menus.MENU_FONT_SIZE))
    keep = []
    for label in REFERENCE_ITEMS:
        if label == "-":
            menu.addSeparator()
        elif label == "Adjust":                  # a submenu in the reference, arrow and all
            sub = Ij1Menu(label, menu)
            sub.setStyle(style)
            sub.setFont(menu.font())
            sub.addAction("Brightness/Contrast...")
            menu.addMenu(sub)
            keep.append(sub)
        else:
            action = menu.addAction(label)
            if label in ("8-bit", "16-bit", "32-bit", "8-bit Color") or label == checked:
                action.setCheckable(True)
                action.setChecked(label == checked)
            if label == "a disabled item":
                action.setEnabled(False)
    menu.ensurePolished()
    menu.resize(menu.sizeHint())
    img = menu.grab().toImage().convertToFormat(QImage.Format_RGB32)
    arr = np.frombuffer(img.constBits(), np.uint8, img.sizeInBytes()).reshape(
        img.height(), img.bytesPerLine() // 4, 4)[:, :img.width(), 2::-1].copy()
    return arr, (menu, style, keep)


def _gutter(arr, origin, index):
    """The `POPUP_CHECK_GUTTER`-wide column of item `index`, whole item height."""
    return arr[origin[0] + reference_rows(index):
               origin[0] + reference_rows(index) + fiji_menubar.POPUP_ITEM_H,
               origin[1]:origin[1] + fiji_menubar.POPUP_CHECK_GUTTER]


_UNSET = object()


def _check_details(reference=_UNSET, ref_origin=_UNSET, mine=_UNSET, disabled=_UNSET):
    if reference is _UNSET:
        reference, loaded_origin = read_reference()
        if ref_origin is _UNSET:
            ref_origin = loaded_origin
    elif reference is None:
        return None
    elif ref_origin is _UNSET:
        ref_origin = (REFERENCE_MARGIN + fiji_menubar.POPUP_CLIENT_INSET,) * 2
    if reference is None:
        return None
    if mine is _UNSET:
        mine, _keep = render_pyfiji_reference_rows()
    if disabled is _UNSET:
        disabled, _k = render_pyfiji_reference_rows(checked="a disabled item")
    mine_origin = (fiji_menubar.POPUP_CLIENT_INSET,) * 2
    glyph = sum(row.count("#") for row in fiji_menubar.POPUP_CHECK_GLYPH)
    gutters = {}
    for label in ("16-bit", "32-bit"):
        index = REFERENCE_ITEMS.index(label)
        theirs = _gutter(reference, ref_origin, index)
        ours = _gutter(mine, mine_origin, index)
        same = int((theirs == ours).all(axis=2).sum())
        total = theirs.shape[0] * theirs.shape[1]
        ink = int(np.any(theirs != np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8),
                         axis=2).sum())
        gutters[label] = (same, total, ink)
    cell = _gutter(disabled, mine_origin, REFERENCE_ITEMS.index("a disabled item"))
    disabled_ink = np.any(cell != np.array(fiji_menubar.POPUP_BACKGROUND, np.uint8), axis=2)
    seen = sorted({tuple(int(v) for v in p) for p in cell[disabled_ink]})
    return mine, glyph, gutters, int(disabled_ink.sum()), seen


def findings(reference=_UNSET, ref_origin=_UNSET, mine=_UNSET, disabled=_UNSET) -> list[str]:
    """Tagged findings for the offline check-mark comparison."""
    bad: list[str] = []
    details = _check_details(reference=reference, ref_origin=ref_origin,
                             mine=mine, disabled=disabled)
    if details is None:
        bad.append(f"missing-reference: {REFERENCE} missing -- nothing to diff against")
        return bad
    _mine, glyph, gutters, disabled_px, seen = details
    same, total, _ink = gutters["16-bit"]
    if same != total:
        bad.append(f"checked-gutter: 16-bit gutter {same}/{total} identical")
    same, total, _ink = gutters["32-bit"]
    if same != total:
        bad.append(f"unchecked-gutter: 32-bit gutter {same}/{total} identical")
    if seen != [fiji_menubar.GRAY_TEXT] or disabled_px != glyph:
        bad.append(
            f"disabled-glyph: checked + disabled {disabled_px} px in {seen} "
            f"(expected {glyph} px in {[fiji_menubar.GRAY_TEXT]})"
        )
    return bad


def report_check(out=sys.stdout):
    """PyFiji's check mark against Fiji's own, and the two states that are not black."""
    print("\nTHE CHECK MARK -- against Fiji's own captured pixels", file=out)
    details = _check_details()
    if details is None:
        print(f"  {REFERENCE} missing -- nothing to diff against", file=out)
        return None
    mine, glyph, gutters, disabled_px, seen = details
    top, height = fiji_menubar.check_square()
    print(f"  pinned glyph {glyph} px in {len(fiji_menubar.POPUP_CHECK_GLYPH)}x"
          f"{len(fiji_menubar.POPUP_CHECK_GLYPH[0])}, square rows {top}..{top + height - 1}"
          f" of a {fiji_menubar.POPUP_ITEM_H} px item", file=out)
    for label in ("16-bit", "32-bit"):
        same, total, ink = gutters[label]
        print(f"  {label:8s} {'checked' if ink else 'unchecked':9s} gutter: "
              f"{same}/{total} identical, {ink} px of ink   "
              f"{'OK' if same == total else 'DELTA'}", file=out)
    # `DrawCheck` runs before the emboss and the emboss only re-draws the string, so a
    # disabled checked row's mark is plain `GRAY_TEXT` — one colour, drawn once. The
    # tempting symmetry (emboss the glyph too) is the thing this line exists to catch.
    print(f"  checked + disabled: {disabled_px} px in {seen}   "
          f"{'OK' if seen == [fiji_menubar.GRAY_TEXT] and disabled_px == glyph else 'DELTA'}"
          f"   (GRAY_TEXT, and not embossed)", file=out)
    return mine


def check(out=None) -> int:
    """Print findings from the offline check-mark comparison; return 1 if any failed."""
    stream = sys.stdout if out is None else out
    issues = findings()
    for item in issues:
        print(f"  ! {item}", file=stream)
    return 1 if issues else 0


def check_pair(reference, mine, index=1, zoom=10):
    """The one row, both sides, magnified enough that 21 pixels are countable."""
    _, ref_origin = read_reference()
    rows = []
    for arr, origin in ((mine, (fiji_menubar.POPUP_CLIENT_INSET,) * 2),
                        (reference, ref_origin)):
        y = origin[0] + reference_rows(index)
        rows.append(arr[y:y + fiji_menubar.POPUP_ITEM_H,
                        origin[1]:origin[1] + 2 * fiji_menubar.POPUP_CHECK_GUTTER])
    return [(f"PyFiji's check mark, x{zoom}", np.repeat(np.repeat(rows[0], zoom, 0),
                                                        zoom, 1)),
            (f"Fiji's own, x{zoom}", np.repeat(np.repeat(rows[1], zoom, 0), zoom, 1))]


def sheet(pyfiji, reference=None, extra=(), path=SHEET, zoom=2):
    """PyFiji's popup beside Fiji's, for the by-eye half of ADR 0001's bar.

    `extra` is further (title, array) pairs appended below — the accelerator pair,
    when `--accel` ran, since neither of the first two can show that column.
    """
    label_w, pad = 210, 26
    pairs = [(f"PyFiji: {pyfiji.shape[1]}x{pyfiji.shape[0]}", pyfiji)]
    if reference is not None:
        pairs.append((f"Fiji: {reference.shape[1]}x{reference.shape[0]}"
                      f" ({REFERENCE_MARGIN} px margin)", reference))
    pairs.extend(extra)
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
    extra = []
    if "--reference" in sys.argv or "--sheet" in sys.argv:
        report_reference()
    if "--capture" in sys.argv:
        measured = capture()
        if measured:
            report_native(measured)
    if "--origin" in sys.argv:
        pair = capture_origin()
        if pair:
            report_origin(pair)
    if "--submenu-probe" in sys.argv:
        report_submenu_probe()
    if "--separator-probe" in sys.argv:
        report_separator_probe()
    if "--check" in sys.argv or "--sheet" in sys.argv:
        checked = report_check()
        if checked is not None:
            extra.extend(check_pair(read_reference()[0], checked))
        if "--check" in sys.argv and "--sheet" not in sys.argv:
            raise SystemExit(check())
    if "--dropdown-probe" in sys.argv:
        report_dropdown_probe()
    if "--dropdown-sweep" in sys.argv:
        report_dropdown_sweep()
    if "--dropdown-drive" in sys.argv:
        driven = drive_fiji_dropdowns()
        if driven:
            report_dropdown_drive(driven)
    if "--dropdown-park" in sys.argv:
        run_dropdown_park()
    if "--dropdown" in sys.argv:
        measured = watch_fiji_dropdown()
        if measured:
            report_fiji_dropdown(measured)
            arr = dropdown_asset(measured)
            if arr is not None:
                path = (f"docs/wayfinder/menubar-dropdown-"
                        f"{arr.shape[1]}x{arr.shape[0]}.png")
                Image.fromarray(arr).save(path)
                print(f"wrote {path}")
                extra.append((f"Fiji's band and drop-down: "
                              f"{arr.shape[1]}x{arr.shape[0]}", arr))
    if "--accel" not in sys.argv and "--sheet" in sys.argv:
        # From the committed capture rather than from a fresh probe, so `--sheet` alone
        # rebuilds the WHOLE sheet. It used to rebuild a shorter one, silently dropping
        # these two panes -- an output that looks like a sheet and is missing evidence.
        if os.path.exists(ACCEL_REFERENCE):
            arr = np.asarray(Image.open(ACCEL_REFERENCE).convert("RGB"))
            extra.append((f"native, accelerators: {arr.shape[1]}x{arr.shape[0]}"
                          f" ({REFERENCE_MARGIN} px margin)", arr))
            window = render_pyfiji("Window")[0]
            extra.append((f"PyFiji Window: {window.shape[1]}x{window.shape[0]}",
                          window))
    if "--submenu" in sys.argv or "--sheet" in sys.argv:
        # Fiji's pair from the committed capture rather than from a fresh one, so
        # `--sheet` alone rebuilds the whole sheet without launching anything.
        if os.path.exists(SUBMENU_REFERENCE):
            fiji_pair = np.asarray(Image.open(SUBMENU_REFERENCE).convert("RGB"))
            extra.append((f"Fiji's popup and submenu: {fiji_pair.shape[1]}x"
                          f"{fiji_pair.shape[0]}", fiji_pair))
        pair, _keep = render_pyfiji_submenu()
        if pair is not None:
            extra.append((f"PyFiji, placed by the rule: "
                          f"{pair.shape[1]}x{pair.shape[0]}", pair))
    if "--dropdown" not in sys.argv and "--sheet" in sys.argv:
        if os.path.exists(DROPDOWN_REFERENCE):
            arr = np.asarray(Image.open(DROPDOWN_REFERENCE).convert("RGB"))
            extra.append((f"Fiji's band and drop-down: "
                          f"{arr.shape[1]}x{arr.shape[0]}", arr))
    if "--sheet" in sys.argv:
        # The pane this ticket is about: the two adjacent separators in the capture above,
        # against PyFiji drawing the same rows. #27 -- Qt collapsed the second one until
        # `Ij1Menu` stopped it, which took 9 px off the popup and moved `Console` up a row.
        rows, _keep_rows = render_fiji_window_rows()
        extra.append((f"PyFiji, Fiji's own Window rows: "
                      f"{rows.shape[1]}x{rows.shape[0]}", rows))
    if "--width-probe" in sys.argv:
        report_width_probe()
    if "--scroll-probe" in sys.argv:
        report_scroll_probe()
    if "--scroll" in sys.argv or "--sheet" in sys.argv:
        # Crops, and the label says so: the popup is 1418 px of largely identical rows
        # and everything #24 settled is at the two ends. From the committed capture
        # unless `--scroll` is asking for a fresh one, so `--sheet` alone rebuilds all
        # of the sheet -- the bug #25 found in this very block.
        fresh = None
        if "--scroll" in sys.argv:
            fresh = capture_scrolled()
            if fresh:
                report_scrolled(fresh)
                arr = scrolled_asset(fresh[1])
                if arr is not None:
                    path = (f"docs/wayfinder/menupopup-scrolled-"
                            f"{arr.shape[1]}x{arr.shape[0]}.png")
                    Image.fromarray(arr).save(path)
                    print(f"wrote {path}")
        if fresh is None and os.path.exists(SCROLL_REFERENCE):
            arr = np.asarray(Image.open(SCROLL_REFERENCE).convert("RGB"))
        elif fresh is not None:
            arr = scrolled_asset(fresh[1])
        else:
            arr = None
        if arr is not None:
            margin = 2 * REFERENCE_MARGIN
            extra.append((f"Fiji, clamped: first and last {SCROLL_CROP} rows of a "
                          f"{arr.shape[1] - margin}x{arr.shape[0] - margin} popup",
                          scroll_crop(arr)))
        mine_scrolled, _keep_scroll = render_pyfiji_scrolled()
        # This pane used to be 22 px wider than Fiji's and said so, because the width pad
        # was one constant measured on popups that all had a separator. #26 split it, and
        # these 70 rows have no separator, so the two are now the same width.
        extra.append((f"PyFiji, clamped: first and last {SCROLL_CROP} rows of a "
                      f"{mine_scrolled.shape[1]}x{mine_scrolled.shape[0]} popup",
                      scroll_crop(mine_scrolled)))
    if "--submenu" in sys.argv:
        pair = capture_submenu()
        if pair:
            report_submenu(pair)
            arr = pair[0].get("pair_pixels")
            if arr is not None and arr.any():
                path = (f"docs/wayfinder/menupopup-submenu-"
                        f"{arr.shape[1]}x{arr.shape[0]}.png")
                Image.fromarray(arr).save(path)
                print(f"wrote {path}")
                extra.append((f"Fiji's popup and submenu: "
                              f"{arr.shape[1]}x{arr.shape[0]}"
                              f" ({REFERENCE_MARGIN} px margin)", arr))
    if "--accel" in sys.argv:
        probe = capture_accel_probe()
        report_accel(probe)
        if probe and probe["pixels"] is not None and probe["pixels"].any():
            arr = probe["pixels"]
            path = f"docs/wayfinder/menupopup-accel-{arr.shape[1]}x{arr.shape[0]}.png"
            Image.fromarray(arr).save(path)
            print(f"wrote {path}")
            extra.append((f"native, accelerators: {arr.shape[1]}x{arr.shape[0]}"
                          f" ({REFERENCE_MARGIN} px margin)", arr))
            window = render_pyfiji("Window")[0]
            extra.append((f"PyFiji Window: {window.shape[1]}x{window.shape[0]}", window))
    if "--sheet" in sys.argv:
        sheet(mine, read_reference()[0], extra)
