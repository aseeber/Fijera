"""PROTOTYPE — Tkinter candidate for the toolkit bake-off (PyFiji issue #4).

Run:  .venv/Scripts/python.exe prototypes/toolkit-bakeoff/run_tk.py
Keys: +/-  zoom      arrows pan      r  toggle ROI      p  perf benchmark

Tkinter is in the standard library, so it is the only candidate with no wheel,
no licence question and no packaging weight. Its menus are real Win32 menus.
The open question is the canvas: Tk's Canvas is a retained *display list* of
items, not an immediate-mode surface, so every bevel line and icon stroke
becomes a persistent object the widget must keep and re-render.
"""
import sys
import time
import tkinter as tk

import numpy as np
from PIL import Image, ImageTk

import ij_spec as S


class TkPainter:
    """Painter-protocol adapter over a Tk Canvas.

    Two frictions worth recording:
    * Tk has no immediate-mode drawing. Every primitive creates a *retained
      canvas item*; a full toolbar is ~250 live objects that Tk keeps forever
      unless explicitly deleted. Repainting means delete-all + recreate.
    * Tk's rectangle/line coordinates are corner-to-corner and it fills the
      outline *on* the boundary, so a 1 px `fill_rect` needs x2 = x+w-1 while
      `draw_rect` needs x2 = x+w to match java.awt's w+1 span.
    """

    def __init__(self, canvas, tag="ij"):
        self.c = canvas
        self.tag = tag
        self._c = "#000000"

    def set_color(self, rgb):
        self._c = "#%02x%02x%02x" % tuple(rgb)

    def fill_rect(self, x, y, w, h):
        self.c.create_rectangle(x, y, x + w - 1, y + h - 1, fill=self._c,
                                outline=self._c, width=1, tags=self.tag)

    def draw_line(self, x1, y1, x2, y2):
        # Tk's line stops one short of the final point on axis-aligned runs.
        if y1 == y2 and x2 >= x1:
            x2 += 1
        elif x1 == x2 and y2 >= y1:
            y2 += 1
        self.c.create_line(x1, y1, x2, y2, fill=self._c, width=1, tags=self.tag)

    def draw_rect(self, x, y, w, h):
        self.c.create_rectangle(x, y, x + w, y + h, outline=self._c, width=1,
                                tags=self.tag)

    def draw_oval(self, x, y, w, h):
        self.c.create_oval(x, y, x + w, y + h, outline=self._c, width=1,
                           tags=self.tag)

    def draw_polyline(self, pts):
        flat = [v for p in pts for v in p]
        self.c.create_line(*flat, fill=self._c, width=1, tags=self.tag)

    def fill_polygon(self, pts):
        flat = [v for p in pts for v in p]
        self.c.create_polygon(*flat, fill=self._c, outline=self._c, tags=self.tag)

    def draw_string(self, s, x, y):
        self.c.create_text(x, y, text=s, anchor="sw", fill=self._c,
                           font=(S.UI_FONT_FAMILY, 9), tags=self.tag)


class MainWindow:
    def __init__(self, root):
        self.root = root
        root.title("ImageJ")
        root.configure(bg="#%02x%02x%02x" % S.BACKGROUND)
        root.resizable(False, False)

        # Tk's menubar IS a native Win32 menu bar (verified via GetMenu(hwnd)).
        # The cost: Windows owns its font and row height, so ij1's 15 pt
        # menu.size is not settable from Tk at all.
        self.menubar = tk.Menu(root, tearoff=0)
        for name, items in S.MENUS:
            m = tk.Menu(self.menubar, tearoff=0)
            for label in items:
                if label == "-":
                    m.add_separator()
                elif label.endswith(">"):
                    sub = tk.Menu(m, tearoff=0)
                    for si in S.SUBMENU_ITEMS.get(label, ["(contents)"]):
                        sub.add_command(label=si)
                    m.add_cascade(label=label[:-1], menu=sub)
                else:
                    txt, _, sc = label.rpartition(" ^")
                    acc = None
                    if txt:
                        acc = ("Ctrl+Shift+" if sc.startswith("^") else "Ctrl+") \
                            + sc.lstrip("^").upper()
                    m.add_command(label=txt or label, accelerator=acc)
            self.menubar.add_cascade(label=name, menu=m)
        root.config(menu=self.menubar)

        self.tb = tk.Canvas(root, width=S.TOOLBAR_W, height=S.TOOLBAR_H,
                            highlightthickness=0, bd=0,
                            bg="#%02x%02x%02x" % S.BACKGROUND)
        self.tb.pack()
        self.current = 0
        self.draw_toolbar()
        self.tb.bind("<Button-1>", self._click)
        self.tb.bind("<Motion>", self._hover)

        bar = tk.Frame(root, bg="#%02x%02x%02x" % S.BACKGROUND)
        bar.pack(fill="x")
        self.status = tk.Label(
            bar, text="ImageJ 1.54u8; Java 1.8.0_322 [64-bit]; 638 commands; "
                      "92 macros", anchor="w",
            bg="#%02x%02x%02x" % S.BACKGROUND,
            font=(S.UI_FONT_FAMILY, S.STATUS_FONT_SIZE - 3))
        self.status.pack(side="left", fill="x", expand=True)
        self.pb = tk.Canvas(bar, width=S.PROGRESS_W, height=S.PROGRESS_H,
                            highlightthickness=0, bd=0,
                            bg="#%02x%02x%02x" % S.BACKGROUND)
        self.pb.pack(side="right")
        S.draw_progress_bar(TkPainter(self.pb), None)
        self.image_windows = []

    def draw_toolbar(self):
        self.tb.delete("ij")            # retained display list: clear first
        S.draw_toolbar(TkPainter(self.tb), self.current)

    def _click(self, e):
        t = S.tool_at(e.x)
        if t is not None and t in S.TOOL_ICONS:
            self.current = t
            self.draw_toolbar()
            self.set_status(S.TOOL_STATUS[t])

    def _hover(self, e):
        t = S.tool_at(e.x)
        if t is not None and t < len(S.TOOL_NAMES):
            self.set_status(S.TOOL_STATUS[t])

    def set_status(self, s):
        self.status.config(text=s)

    def open_image(self, img16, name):
        w = ImageWindow(self, img16, name)
        self.image_windows.append(w)
        return w


class ImageWindow:
    """A tk.Toplevel — Tk's multi-window model is genuinely independent
    top-levels, which is what ij1 needs (no MDI, no shared document area)."""

    def __init__(self, app, img16, name):
        self.app = app
        self.name = name
        self.img16 = img16
        self.ih, self.iw = img16.shape
        self.dmin, self.dmax = S.auto_range(img16)
        self.disp = S.to_display(img16, self.dmin, self.dmax)
        self.pil = Image.fromarray(self.disp, mode="L")

        self.top = tk.Toplevel(app.root)
        self.top.configure(bg="#%02x%02x%02x" % S.IMAGE_WINDOW_BG)
        sw = self.top.winfo_screenwidth()
        sh = self.top.winfo_screenheight()
        self.mag = S.initial_mag(self.iw, self.ih, sw, sh)
        self.src = [0, 0, self.iw, self.ih]
        self.roi = None
        self._drag = None
        self._tkimg = None

        cw, ch = int(self.iw * self.mag), int(self.ih * self.mag)
        # One Canvas holds the info line, the border and the image, because the
        # info line is not a widget in ij1 (trap #5).
        self.c = tk.Canvas(self.top, width=cw + 2 * S.HGAP,
                           height=ch + S.TEXT_GAP + 2 * S.VGAP,
                           highlightthickness=0, bd=0,
                           bg="#%02x%02x%02x" % S.IMAGE_WINDOW_BG)
        self.c.pack()
        self.cx, self.cy = S.HGAP, S.TEXT_GAP + S.VGAP
        self.cw, self.chh = cw, ch
        self.refresh()
        for seq, fn in (("<Key>", self._key), ("<Button-1>", self._press),
                        ("<B1-Motion>", self._drag_move),
                        ("<MouseWheel>", self._wheel)):
            self.top.bind(seq, fn)
            self.c.bind(seq, fn)
        self.c.focus_set()

    def _blit(self):
        sx, sy, sw, sh = self.src
        dw = int(sw * self.mag + 0.5)
        dh = int(sh * self.mag + 0.5)
        crop = self.pil.crop((sx, sy, sx + sw, sy + sh))
        # ImageCanvas.setInterpolation: nearest zooming IN, quality zooming OUT.
        resample = Image.NEAREST if self.mag >= 1.0 else Image.BILINEAR
        self._tkimg = ImageTk.PhotoImage(crop.resize((dw, dh), resample))

    def refresh(self):
        self.c.delete("all")
        self._blit()
        self.c.create_image(self.cx, self.cy, image=self._tkimg, anchor="nw")
        fg = "#%02x%02x%02x" % S.IMAGE_WINDOW_FG
        self.c.create_text(5, S.TEXT_GAP, anchor="sw",
                           text=S.subtitle(self.iw, self.ih, 16), fill=fg,
                           font=(S.MENU_FONT_FAMILY, 8))
        # ImageWindow.java:404-411 — border drawn by the window, Windows branch.
        self.c.create_rectangle(self.cx - 1, self.cy - 1,
                                self.cx + self.cw, self.cy + self.chh,
                                outline=fg, width=1)
        if self.roi:
            p = TkPainter(self.c, "roi")
            rx, ry, rw, rh = self.roi
            S.draw_roi(p, self.cx + S.screen_x(self.src[0], rx, self.mag),
                       self.cy + S.screen_x(self.src[1], ry, self.mag),
                       int(rw * self.mag), int(rh * self.mag), self.mag)
        self.top.title(S.title_bar(self.name, self.mag))

    def zoom(self, up, cx=None, cy=None):
        new = S.higher_zoom(self.mag) if up else S.lower_zoom(self.mag)
        if new == self.mag:
            return
        cx = self.cw // 2 if cx is None else cx
        cy = self.chh // 2 if cy is None else cy
        ox = S.off_screen_x(self.src[0], cx, self.mag)
        oy = S.off_screen_x(self.src[1], cy, self.mag)
        self.mag = new
        self.src = list(S.adjust_source_rect(new, ox, oy, self.cw, self.chh,
                                             self.iw, self.ih))
        self.refresh()

    def pan(self, dx, dy):
        self.src[0] = max(0, min(self.src[0] + dx, self.iw - self.src[2]))
        self.src[1] = max(0, min(self.src[1] + dy, self.ih - self.src[3]))
        self.refresh()

    def _wheel(self, e):
        rot = -1 if e.delta > 0 else 1
        if e.state & 0x4:                # Control
            self.zoom(rot < 0, e.x - self.cx, e.y - self.cy)
        else:
            self.pan(0, rot * max(self.ih // 200, 1))

    def _press(self, e):
        self._drag = (S.off_screen_x2(self.src[0], e.x - self.cx, self.mag),
                      S.off_screen_x2(self.src[1], e.y - self.cy, self.mag))

    def _drag_move(self, e):
        if not self._drag:
            return
        x0, y0 = self._drag
        x1 = S.off_screen_x2(self.src[0], e.x - self.cx, self.mag)
        y1 = S.off_screen_x2(self.src[1], e.y - self.cy, self.mag)
        self.roi = (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
        self.refresh()

    def _key(self, e):
        if e.char in "+=":
            self.zoom(True)
        elif e.char == "-":
            self.zoom(False)
        elif e.char == "r":
            self.roi = None if self.roi else (100, 100, 400, 260)
            self.refresh()
        elif e.char == "p":
            ms = self.benchmark()
            self.app.set_status(f"Tk: {ms:.2f} ms/frame at {self.mag:.3g}x "
                                f"({1000/ms:.0f} fps)")
            print(f"[tk] {ms:.2f} ms/frame  mag={self.mag:.3g}")
        elif e.keysym == "Left":
            self.pan(-10, 0)
        elif e.keysym == "Right":
            self.pan(10, 0)
        elif e.keysym == "Up":
            self.pan(0, -10)
        elif e.keysym == "Down":
            self.pan(0, 10)

    def benchmark(self, frames=60):
        had = self.roi
        if not self.roi:
            self.roi = (self.src[0] + 20, self.src[1] + 20, 300, 200)
        t0 = time.perf_counter()
        for i in range(frames):
            self.pan(1 if i % 2 == 0 else -1, 0)
            self.top.update()
        dt = (time.perf_counter() - t0) / frames * 1000
        self.roi = had
        return dt


def main():
    shot = "--shot" in sys.argv
    root = tk.Tk()
    win = MainWindow(root)
    root.geometry("+60+60")
    root.update()
    img = S.make_test_image(2048, 2048)
    iw = win.open_image(img, "cam0_green_z35250.tif")
    iw.top.geometry(f"+60+{root.winfo_y() + root.winfo_height() + 40}")
    iw.roi = (60, 40, 300, 190)
    iw.refresh()
    root.update()

    if not shot:
        root.mainloop()
        return

    import shots

    def capture():
        ms1 = iw.benchmark(40)
        iw.zoom(True)
        iw.zoom(True)
        root.update()
        ms2 = iw.benchmark(40)
        for _ in range(6):
            iw.zoom(False)
        root.update()
        ms3 = iw.benchmark(40)
        for _ in range(4):
            iw.zoom(True)
        iw.roi = (60, 40, 300, 190)
        iw.refresh()
        root.update()
        hmain = int(root.wm_frame(), 16)
        himg = int(iw.top.wm_frame(), 16)
        for w in (root, iw.top):     # Tk's own topmost, set last => wins z-order
            w.attributes("-topmost", True)
            w.lift()
        root.update()
        shots.grab(hmain, "tk-main", root.update,
                   validate=shots.make_validator(shots.TOOLBAR_FACE, 0.01),
                   move=lambda x, y: root.geometry(f"+{x}+{y}"))
        shots.grab(himg, "tk-image", root.update,
                   validate=shots.make_validator(shots.ROI_YELLOW, 0.0001),
                   move=lambda x, y: iw.top.geometry(f"+{x}+{y}"))
        f = ("MS Sans Serif", S.MENU_FONT_SIZE)
        import tkinter.font as tkfont
        fnt = tkfont.Font(family=f[0], size=f[1])
        shots.record("tk", {
            "toolkit": f"Tkinter / Tk {tk.TkVersion} (stdlib)",
            "license": "Python/Tcl-Tk — no separate licence, no wheel",
            "toolbar_size": f"{win.tb.winfo_width()}x{win.tb.winfo_height()}",
            "toolbar_target": f"{S.TOOLBAR_W}x{S.TOOLBAR_H}",
            "main_window_client": f"{root.winfo_width()}x{root.winfo_height()}",
            "menu_native_win32": shots.has_native_menu(hmain),
            "win32_menu_row_height": shots.native_menu_metrics()["SM_CYMENU"],
            "menu_font_settable": False,
            "menu_15pt_advance_n": fnt.measure("n"),
            "menu_15pt_linespace": fnt.metrics("linespace"),
            "toolbar_canvas_items": len(win.tb.find_all()),
            "ms_per_frame_mag1": round(ms1, 2),
            "ms_per_frame_mag2": round(ms2, 2),
            "ms_per_frame_zoomed_out": round(ms3, 2),
            "image": "2048x2048 16-bit, ROI overlay present",
        })
        root.quit()

    root.after(1200, capture)
    root.mainloop()


if __name__ == "__main__":
    main()
