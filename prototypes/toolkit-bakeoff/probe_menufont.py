"""PROTOTYPE — the two probes that decide the toolkit choice.

ij1 on Windows sets a 15 pt font on a *native* AWT menu bar (Menus.java:80,
268-269). Two questions follow, and the recommendation turns on both:

  1. Can Tk / wx set the font on their native Win32 menu bar? If not, they get
     ij1's most-looked-at widget wrong in a way no amount of work fixes.
  2. Can Qt be tuned back to ij1's 609 px main-window width? Qt's own menu-bar
     item padding pushed the window to 723 px. If a stylesheet fixes it, Qt's
     divergence is tunable rather than permanent.

Run: .venv/Scripts/python.exe prototypes/toolkit-bakeoff/probe_menufont.py

Kept runnable after the rest of this directory was frozen, because ADR 0002 cites
this probe as the evidence for its central argument.
"""
import ctypes
import json
import os
import sys
from types import SimpleNamespace

user32 = ctypes.windll.user32
HERE = os.path.dirname(__file__)

# The ij_spec.py this was written against has been absorbed into the package
# (PyFiji issue #11). Rebound so the probe still runs unchanged below.
from pyfiji.ij1 import menus as _menus                           # noqa: E402
from pyfiji.ij1 import toolbar as _toolbar                       # noqa: E402

# NB the family and size below are what the BAKE-OFF used, kept verbatim so the
# archived probe still reproduces its recorded result. ADR 0003 later established
# that both were wrong — the face is Arial, not MS Sans Serif, and 15 is a pixel
# size, not a point size. Do not copy these values into new code.
S = SimpleNamespace(
    MENU_FONT_FAMILY="MS Sans Serif",
    MENU_FONT_SIZE=_menus.MENU_FONT_SIZE,
    MENUS=_menus.MENUS,
    TOOLBAR_W=_toolbar.TOOLBAR_W,
    TOOLBAR_H=_toolbar.TOOLBAR_H,
)

RESULT = {}


def probe_tk():
    """Build the same menu bar twice, with and without an explicit 15 pt font,
    and compare what Windows reports. A native menu bar that honoured the font
    would grow its row height."""
    import tkinter as tk
    out = {}
    for label, use_font in (("default", False), ("font_15pt", True)):
        root = tk.Tk()
        root.title(f"TKMENU-{label}")
        kw = {"tearoff": 0}
        if use_font:
            kw["font"] = (S.MENU_FONT_FAMILY, S.MENU_FONT_SIZE)
        mb = tk.Menu(root, **kw)
        for name, items in S.MENUS:
            m = tk.Menu(mb, **kw)
            for it in items[:6]:
                if it == "-":
                    m.add_separator()
                else:
                    m.add_command(label=it.split(" ^")[0])
            mb.add_cascade(label=name, menu=m)
        root.config(menu=mb)
        tk.Canvas(root, width=S.TOOLBAR_W, height=S.TOOLBAR_H,
                  highlightthickness=0).pack()
        root.update()
        hwnd = int(root.wm_frame(), 16)
        import ctypes.wintypes as wt
        r = wt.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        out[label] = {
            "has_native_menu": bool(user32.GetMenu(root.winfo_id())
                                    or user32.GetMenu(hwnd)),
            "window_w": r.right - r.left,
            "window_h": r.bottom - r.top,
            "client_h": root.winfo_height(),
            "reqheight": root.winfo_reqheight(),
        }
        root.destroy()
    out["font_changes_menu_row"] = (
        out["default"]["window_h"] != out["font_15pt"]["window_h"])
    out["verdict"] = ("Tk CANNOT set the native menu-bar font: identical window "
                      "height with and without a 15 pt font"
                      if not out["font_changes_menu_row"] else
                      "Tk DOES honour the menu font")
    return out


def probe_wx():
    import wx
    app = wx.App()
    f = wx.Frame(None, title="WXMENU")
    mb = wx.MenuBar()
    for name, items in S.MENUS:
        m = wx.Menu()
        for it in items[:6]:
            if it == "-":
                m.AppendSeparator()
            else:
                m.Append(wx.ID_ANY, it.split(" ^")[0])
        mb.Append(m, name)
    f.SetMenuBar(mb)
    f.Show()
    app.Yield()
    h0 = f.GetSize()[1]
    font = wx.Font(S.MENU_FONT_SIZE, wx.FONTFAMILY_SWISS, wx.FONTSTYLE_NORMAL,
                   wx.FONTWEIGHT_NORMAL, faceName=S.MENU_FONT_FAMILY)
    # wxMenuBar exposes no SetFont on MSW; wxMenuItem::SetFont exists but only
    # affects owner-drawn dropdown items, never the menu-bar row itself.
    has_setfont = hasattr(mb, "SetFont")
    applied = False
    if has_setfont:
        try:
            applied = bool(mb.SetFont(font))
        except Exception:
            applied = False
    app.Yield()
    h1 = f.GetSize()[1]
    out = {
        "menubar_has_SetFont_attr": has_setfont,
        "SetFont_returned_true": applied,
        "frame_h_before": h0,
        "frame_h_after": h1,
        "font_changes_menu_row": h0 != h1,
        "has_native_menu": bool(user32.GetMenu(f.GetHandle())),
    }
    out["verdict"] = ("wx CANNOT set the native menu-bar font: frame height "
                      "unchanged after SetFont"
                      if h0 == h1 else "wx DOES honour the menu font")
    f.Destroy()
    app.Yield()
    return out


def probe_qt():
    """Can a stylesheet bring Qt's menu bar down to ij1's 609 px window width?"""
    from PySide6.QtWidgets import QApplication, QWidget, QMenuBar, QVBoxLayout
    from PySide6.QtGui import QFont
    app = QApplication.instance() or QApplication(sys.argv)
    out = {}
    for label, css in (("default", ""),
                       ("tightened",
                        "QMenuBar::item { padding: 2px 6px; margin: 0px; }"
                        "QMenuBar { padding: 0px; margin: 0px; spacing: 0px; }")):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        mb = QMenuBar()
        mb.setFont(QFont(S.MENU_FONT_FAMILY, S.MENU_FONT_SIZE))
        if css:
            mb.setStyleSheet(css)
        for name, items in S.MENUS:
            m = mb.addMenu(name)
            m.setFont(QFont(S.MENU_FONT_FAMILY, S.MENU_FONT_SIZE))
            for it in items[:6]:
                if it == "-":
                    m.addSeparator()
                else:
                    m.addAction(it.split(" ^")[0])
        v.addWidget(mb)
        spacer = QWidget()
        spacer.setFixedSize(S.TOOLBAR_W, S.TOOLBAR_H)
        v.addWidget(spacer)
        w.show()
        app.processEvents()
        out[label] = {
            "menubar_sizehint_w": mb.sizeHint().width(),
            "menubar_h": mb.height(),
            "window_client_w": w.sizeHint().width(),
        }
        w.close()
    fits = out["tightened"]["window_client_w"] <= S.TOOLBAR_W
    out["target_toolbar_w"] = S.TOOLBAR_W
    out["stylesheet_reaches_609"] = fits
    out["verdict"] = (
        f"Qt's menu-bar width IS tunable by stylesheet: "
        f"{out['default']['window_client_w']} -> "
        f"{out['tightened']['window_client_w']} px "
        f"(target {S.TOOLBAR_W}){'; fits' if fits else '; still too wide'}")
    return out


if __name__ == "__main__":
    # Qt must run in its own process: initialising Qt after wx in the same
    # interpreter aborts the process (two GUI event loops, one thread).
    #   python probe_menufont.py            -> tk + wx  -> menufont-probe.json
    #   python probe_menufont.py qt         -> qt        -> menufont-probe-qt.json
    which = sys.argv[1:] or ["tk", "wx"]
    probes = {"tk": probe_tk, "wx": probe_wx, "qt": probe_qt}
    for name in which:
        try:
            RESULT[name] = probes[name]()
        except Exception as e:                                    # noqa: BLE001
            RESULT[name] = {"error": f"{type(e).__name__}: {e}"}
        print(f"\n=== {name} ===")
        print(json.dumps(RESULT[name], indent=2))
    os.makedirs(os.path.join(HERE, "shots"), exist_ok=True)
    suffix = "-qt" if which == ["qt"] else ""
    with open(os.path.join(HERE, "shots", f"menufont-probe{suffix}.json"), "w",
              encoding="utf-8") as fh:
        json.dump(RESULT, fh, indent=2)
