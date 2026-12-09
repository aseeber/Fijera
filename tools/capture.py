"""Window capture, Win32 probes, and measurement recording.

Kept out of the toolkit bake-off it was written for, because the problem it solves
recurs: ADR 0001 sets a *perceptual* fidelity bar, which rules screenshot diffing
out and leaves human side-by-side review — and that needs reliable captures.

Capture is harder than it looks on this box: the desktop is 6400x2160 across
three monitors with a browser permanently on top, so a plain screen grab
captures the browser, not the window you asked for. Three strategies, tried in
order:

  1. PrintWindow(PW_RENDERFULLCONTENT) — works for GDI-backed toolkits (Tk, wx),
     returns solid black for Qt6 and Dear PyGui, which composite through a
     surface GDI cannot read back.
  2. An in-process toolkit render (Qt's QWidget.grab()) — occlusion-proof, but
     client area only.
  3. Topmost + screen grab — last resort.

Blankness is detected rather than assumed, so a black PNG never gets reported as
a successful capture.

The probes below answer things a screenshot cannot. `GetMenu(hwnd)` is the
decisive one: ij1's menu bar is an AWT *native* menu bar, and a non-zero HMENU
is proof the toolkit gave you a real Win32 menu rather than a drawn imitation.
"""
import ctypes
import ctypes.wintypes as wt
import json
import os

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

# Repo-root shots/, gitignored: this is working output. The bake-off's own
# captures are archived under prototypes/toolkit-bakeoff/shots/ and are cited by
# ADR 0002 — do not write over them.
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "shots")
PW_RENDERFULLCONTENT = 0x00000002
SRCCOPY = 0x00CC0020
HWND_TOPMOST, HWND_NOTOPMOST = -1, -2
SWP_NOMOVE, SWP_NOSIZE, SWP_SHOWWINDOW = 0x0002, 0x0001, 0x0040


def _ensure():
    os.makedirs(OUT, exist_ok=True)


# -- Win32 probes ---------------------------------------------------------
def has_native_menu(hwnd):
    """Non-zero HMENU => a real Win32 menu bar, as AWT gives ij1."""
    return bool(user32.GetMenu(hwnd))


def native_menu_metrics():
    """SM_CYMENU is the OS's own menu-bar row height — what ij1 inherits."""
    return {"SM_CYMENU": user32.GetSystemMetrics(15),
            "SM_CXVIRTUALSCREEN": user32.GetSystemMetrics(78),
            "SM_CYVIRTUALSCREEN": user32.GetSystemMetrics(79),
            "dpi_for_system": user32.GetDpiForSystem()
            if hasattr(user32, "GetDpiForSystem") else None}


def window_rect(hwnd):
    r = wt.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    return r.left, r.top, r.right, r.bottom


def client_size(hwnd):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    return r.right - r.left, r.bottom - r.top


def set_topmost(hwnd, on=True):
    user32.SetWindowPos(hwnd, HWND_TOPMOST if on else HWND_NOTOPMOST,
                        0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)


# -- capture --------------------------------------------------------------
def _blank(img):
    """A capture is blank if one colour covers ~everything."""
    colors = img.convert("RGB").getcolors(maxcolors=1 << 20)
    if not colors:
        return False
    top = max(colors)[0]
    return top / float(img.width * img.height) > 0.995


def _print_window(hwnd):
    from PIL import Image
    left, top, right, bottom = window_rect(hwnd)
    w, h = right - left, bottom - top
    if w <= 0 or h <= 0:
        return None
    hdc = user32.GetWindowDC(hwnd)
    mem_dc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(mem_dc, w, h)
    gdi32.SelectObject(mem_dc, bmp)
    if not user32.PrintWindow(hwnd, mem_dc, PW_RENDERFULLCONTENT):
        gdi32.BitBlt(mem_dc, 0, 0, w, h, hdc, 0, 0, SRCCOPY)

    class BMIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG),
                    ("biHeight", wt.LONG), ("biPlanes", wt.WORD),
                    ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                    ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                    ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                    ("biClrImportant", wt.DWORD)]

    bi = BMIH()
    bi.biSize = ctypes.sizeof(BMIH)
    bi.biWidth, bi.biHeight = w, -h          # negative => top-down rows
    bi.biPlanes, bi.biBitCount = 1, 32
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem_dc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem_dc)
    user32.ReleaseDC(hwnd, hdc)
    return img


def force_foreground(hwnd):
    """No synthetic ALT keypress here, though it is the documented unlock for
    SetForegroundWindow: on a window with a real Win32 menu bar (Tk, wx) ALT
    activates the menu and parks the app in a modal menu loop, which deadlocks
    the capture. Topmost + BringWindowToTop is as far as it is safe to push."""
    user32.ShowWindow(hwnd, 5)                 # SW_SHOW
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)


def _screen_grab(hwnd, pump, settle=0.45):
    import time

    from PIL import ImageGrab
    set_topmost(hwnd, True)
    force_foreground(hwnd)
    if pump:
        pump()
    time.sleep(settle)
    if pump:
        pump()
    left, top, right, bottom = window_rect(hwnd)
    # PIL treats bbox as offsets from the VIRTUAL desktop origin, not absolute
    # coords, so grab the lot and crop with the origin subtracted.
    vx = user32.GetSystemMetrics(76)
    vy = user32.GetSystemMetrics(77)
    img = ImageGrab.grab(all_screens=True).crop(
        (left - vx, top - vy, right - vx, bottom - vy))
    set_topmost(hwnd, False)
    return img


def fraction_of(img, rgb):
    import numpy as np
    a = np.asarray(img.convert("RGB"))
    return float(np.all(a == np.array(rgb, dtype=a.dtype), axis=-1).mean())


def make_validator(rgb, min_fraction):
    """A capture is only trusted if it actually contains the window's signature
    colour. Without this, a grab that caught an occluding browser passes the
    not-blank test and gets reported as a successful screenshot."""
    def ok(img):
        f = fraction_of(img, rgb)
        return f >= min_fraction, f
    return ok


def make_tolerant_validator(rgb, tol, min_fraction):
    """Dear PyGui composites on the GPU, so even a solid fill lands a shade or
    two off the requested RGB and the exact-match validator rejects a perfectly
    good capture. That inexactness is itself a fidelity finding; here it just
    means the validator needs a tolerance."""
    import numpy as np

    def ok(img):
        a = np.asarray(img.convert("RGB")).astype(np.int16)
        d = np.abs(a - np.array(rgb, dtype=np.int16)).max(axis=-1)
        f = float((d <= tol).mean())
        return f >= min_fraction, f
    return ok


TOOLBAR_FACE = (228, 228, 228)     # raised button faces, ~1/3 of the main window
ROI_YELLOW = (255, 255, 0)         # the ROI outline, near-absent in other apps


def save(img, name, how):
    _ensure()
    path = os.path.join(OUT, name + ".png")
    img.save(path)
    print(f"[shot] {path}  {img.width}x{img.height}  via {how}")
    return path


def grab(hwnd, name, pump=None, inprocess=None, validate=None, move=None):
    """Capture the window, verifying the result really is the window.

    inprocess: zero-arg callable returning a PIL image of the client area.
    validate: callable(img) -> (ok, measured_fraction).
    move: callable(x, y) repositioning the window, so an occluded window can be
          retried elsewhere on the 6400x2160 virtual desktop.
    """
    def accept(img, how):
        if img is None or _blank(img):
            return None
        if validate is not None:
            ok, frac = validate(img)
            if not ok:
                print(f"[shot] {name}: {how} rejected, "
                      f"signature colour only {frac:.4%}")
                return None
        return save(img, name, how)

    # Real-window strategies first so every candidate is captured the same way
    # (OS title bar included); the in-process render is a client-area-only
    # fallback and would otherwise make one candidate's shot non-comparable.
    got = accept(_print_window(hwnd), "PrintWindow")
    if got:
        return got
    got = accept(_screen_grab(hwnd, pump), "topmost screen grab")
    if got:
        return got
    if inprocess is not None:
        got = accept(inprocess(), "toolkit render")
        if got:
            return got
    if move is not None:
        for x, y in ((2620, 80), (5180, 80), (60, 1520)):
            move(x, y)
            if pump:
                pump()
            got = accept(_screen_grab(hwnd, pump), f"screen grab at {x},{y}")
            if got:
                return got
    print(f"[shot] {name}: no strategy produced a verified capture")
    return None


def record(toolkit, data):
    _ensure()
    path = os.path.join(OUT, toolkit + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"[measure] {path}")
    for k, v in data.items():
        print(f"    {k}: {v}")
    return path
