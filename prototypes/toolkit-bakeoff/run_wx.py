"""PROTOTYPE — wxPython candidate for the toolkit bake-off (PyFiji issue #4).

Run:  .venv/Scripts/python.exe prototypes/toolkit-bakeoff/run_wx.py
Keys: +/-  zoom      arrows pan      r  toggle ROI      p  perf benchmark

wxPython is the third candidate because it wraps *native* Win32 controls, which
is the closest structural match to ij1: AWT's MenuBar/Menu/MenuItem are native
peers too, so their look, item height, checkbox glyph and accelerator text come
from the OS rather than from the app. If matching a native AWT menu bar is what
fidelity requires, a native-widget toolkit is the honest candidate to test.
"""
import sys
import time

import numpy as np
import wx

import ij_spec as S


class WxPainter:
    """Painter-protocol adapter over a wx.DC.

    wx's primitives are off-by-one against java.awt in two places, both of which
    silently shrink every bevel and outline by a pixel if taken at face value:
    * DrawLine excludes its end point, so it needs +1 along the run.
    * DrawRectangle(x,y,w,h) spans w pixels, where java.awt's drawRect spans
      w+1, so draw_rect needs w+1/h+1.
    """

    def __init__(self, dc):
        self.dc = dc
        self._c = wx.Colour(0, 0, 0)

    def set_color(self, rgb):
        self._c = wx.Colour(*rgb)
        self.dc.SetPen(wx.Pen(self._c, 1))
        self.dc.SetBrush(wx.Brush(self._c))

    def fill_rect(self, x, y, w, h):
        self.dc.SetPen(wx.Pen(self._c, 1))
        self.dc.SetBrush(wx.Brush(self._c))
        self.dc.DrawRectangle(x, y, w, h)

    def draw_line(self, x1, y1, x2, y2):
        if y1 == y2 and x2 >= x1:
            x2 += 1
        elif x1 == x2 and y2 >= y1:
            y2 += 1
        self.dc.DrawLine(x1, y1, x2, y2)

    def draw_rect(self, x, y, w, h):
        self.dc.SetBrush(wx.TRANSPARENT_BRUSH)
        self.dc.DrawRectangle(x, y, w + 1, h + 1)

    def draw_oval(self, x, y, w, h):
        self.dc.SetBrush(wx.TRANSPARENT_BRUSH)
        self.dc.DrawEllipse(x, y, w + 1, h + 1)

    def draw_polyline(self, pts):
        self.dc.SetBrush(wx.TRANSPARENT_BRUSH)
        self.dc.DrawLines([wx.Point(x, y) for x, y in pts])

    def fill_polygon(self, pts):
        self.dc.SetBrush(wx.Brush(self._c))
        self.dc.DrawPolygon([wx.Point(x, y) for x, y in pts])

    def draw_string(self, s, x, y):
        self.dc.SetTextForeground(self._c)
        # wx draws from the text's TOP-left; java.awt from the BASELINE.
        self.dc.DrawText(s, x, y - self.dc.GetCharHeight())


class Toolbar(wx.Panel):
    def __init__(self, parent, app_win):
        super().__init__(parent, size=(S.TOOLBAR_W, S.TOOLBAR_H))
        self.app_win = app_win
        self.current = 0
        self.SetMinSize((S.TOOLBAR_W, S.TOOLBAR_H))
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_click)
        self.Bind(wx.EVT_MOTION, self.on_move)

    def on_paint(self, _):
        dc = wx.PaintDC(self)
        dc.SetFont(wx.Font(11, wx.FONTFAMILY_SWISS, wx.FONTSTYLE_NORMAL,
                           wx.FONTWEIGHT_NORMAL, faceName=S.UI_FONT_FAMILY))
        S.draw_toolbar(WxPainter(dc), self.current)

    def on_click(self, e):
        t = S.tool_at(e.GetX())
        if t is not None and t in S.TOOL_ICONS:
            self.current = t
            self.Refresh()
            self.app_win.set_status(S.TOOL_STATUS[t])

    def on_move(self, e):
        t = S.tool_at(e.GetX())
        if t is not None and t < len(S.TOOL_NAMES):
            self.app_win.set_status(S.TOOL_STATUS[t])


class ProgressBar(wx.Panel):
    def __init__(self, parent):
        super().__init__(parent, size=(S.PROGRESS_W, S.PROGRESS_H))
        self.progress = None
        self.Bind(wx.EVT_PAINT, self.on_paint)

    def on_paint(self, _):
        S.draw_progress_bar(WxPainter(wx.PaintDC(self)), self.progress)


class MainWindow(wx.Frame):
    def __init__(self):
        super().__init__(None, title="ImageJ",
                         style=wx.DEFAULT_FRAME_STYLE & ~wx.RESIZE_BORDER
                         & ~wx.MAXIMIZE_BOX)
        self.SetBackgroundColour(wx.Colour(*S.BACKGROUND))

        # wx.MenuBar wraps a real Win32 menu (verified via GetMenu(hwnd)). Like
        # AWT, the OS owns the rendering; unlike AWT, wx offers no way to set the
        # menu-bar font, so ij1's 15 pt menu.size cannot be honoured.
        mb = wx.MenuBar()
        for name, items in S.MENUS:
            m = wx.Menu()
            for label in items:
                if label == "-":
                    m.AppendSeparator()
                elif label.endswith(">"):
                    sub = wx.Menu()
                    for si in S.SUBMENU_ITEMS.get(label, ["(contents)"]):
                        sub.Append(wx.ID_ANY, si)
                    m.AppendSubMenu(sub, label[:-1])
                else:
                    txt, _, sc = label.rpartition(" ^")
                    if txt:
                        mods = "Ctrl+Shift+" if sc.startswith("^") else "Ctrl+"
                        m.Append(wx.ID_ANY, f"{txt}\t{mods}{sc.lstrip('^')}")
                    else:
                        m.Append(wx.ID_ANY, label)
            mb.Append(m, name)
        self.SetMenuBar(mb)

        v = wx.BoxSizer(wx.VERTICAL)
        self.toolbar = Toolbar(self, self)
        v.Add(self.toolbar, 0)
        row = wx.BoxSizer(wx.HORIZONTAL)
        self.status = wx.StaticText(
            self, label="ImageJ 1.54u8; Java 1.8.0_322 [64-bit]; 638 commands; "
                        "92 macros")
        self.status.SetFont(wx.Font(9, wx.FONTFAMILY_SWISS, wx.FONTSTYLE_NORMAL,
                                    wx.FONTWEIGHT_NORMAL,
                                    faceName=S.UI_FONT_FAMILY))
        row.Add(self.status, 1, wx.ALIGN_CENTER_VERTICAL)
        self.pbar = ProgressBar(self)
        row.Add(self.pbar, 0)
        v.Add(row, 0, wx.EXPAND)
        self.SetSizerAndFit(v)
        self.image_windows = []

    def set_status(self, s):
        self.status.SetLabel(s)

    def open_image(self, img16, name):
        w = ImageWindow(self, img16, name)
        self.image_windows.append(w)
        w.Show()
        return w


class Canvas(wx.Panel):
    def __init__(self, parent, win, img16):
        super().__init__(parent)
        self.win = win
        self.img16 = img16
        self.ih, self.iw = img16.shape
        self.dmin, self.dmax = S.auto_range(img16)
        self.disp = np.ascontiguousarray(S.to_display(img16, self.dmin, self.dmax))
        rgb = np.repeat(self.disp[:, :, None], 3, axis=2)
        self.wximg = wx.Image(self.iw, self.ih)
        self.wximg.SetData(rgb.tobytes())
        self.mag = 1.0
        self.src = [0, 0, self.iw, self.ih]
        self.roi = None
        self._drag = None
        self._bmp = None
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_LEFT_DOWN, self.on_press)
        self.Bind(wx.EVT_MOTION, self.on_motion)
        self.Bind(wx.EVT_MOUSEWHEEL, self.on_wheel)

    def rescale(self):
        sx, sy, sw, sh = self.src
        dw = int(sw * self.mag + 0.5)
        dh = int(sh * self.mag + 0.5)
        sub = self.wximg.GetSubImage(wx.Rect(sx, sy, sw, sh))
        # wx.IMAGE_QUALITY_NEAREST zooming in, BILINEAR out — ImageCanvas:249-259.
        q = wx.IMAGE_QUALITY_NEAREST if self.mag >= 1.0 else wx.IMAGE_QUALITY_BILINEAR
        self._bmp = wx.Bitmap(sub.Scale(dw, dh, q))

    def on_paint(self, _):
        dc = wx.PaintDC(self)
        if self._bmp is None:
            self.rescale()
        dc.DrawBitmap(self._bmp, 0, 0, False)
        if self.roi:
            rx, ry, rw, rh = self.roi
            S.draw_roi(WxPainter(dc),
                       S.screen_x(self.src[0], rx, self.mag),
                       S.screen_x(self.src[1], ry, self.mag),
                       int(rw * self.mag), int(rh * self.mag), self.mag)

    def zoom(self, up, cx=None, cy=None):
        new = S.higher_zoom(self.mag) if up else S.lower_zoom(self.mag)
        if new == self.mag:
            return
        w, h = self.GetSize()
        cx = w // 2 if cx is None else cx
        cy = h // 2 if cy is None else cy
        ox = S.off_screen_x(self.src[0], cx, self.mag)
        oy = S.off_screen_x(self.src[1], cy, self.mag)
        self.mag = new
        self.src = list(S.adjust_source_rect(new, ox, oy, w, h, self.iw, self.ih))
        self.rescale()
        self.win.refresh()
        self.Refresh()

    def pan(self, dx, dy):
        self.src[0] = max(0, min(self.src[0] + dx, self.iw - self.src[2]))
        self.src[1] = max(0, min(self.src[1] + dy, self.ih - self.src[3]))
        self.rescale()
        self.Refresh()

    def on_wheel(self, e):
        rot = -1 if e.GetWheelRotation() > 0 else 1
        if e.ControlDown() or e.ShiftDown():
            self.zoom(rot < 0, e.GetX(), e.GetY())
        else:
            self.pan(0, rot * max(self.ih // 200, 1))

    def on_press(self, e):
        self._drag = (S.off_screen_x2(self.src[0], e.GetX(), self.mag),
                      S.off_screen_x2(self.src[1], e.GetY(), self.mag))

    def on_motion(self, e):
        ox = S.off_screen_x(self.src[0], e.GetX(), self.mag)
        oy = S.off_screen_x(self.src[1], e.GetY(), self.mag)
        if 0 <= ox < self.iw and 0 <= oy < self.ih:
            self.win.app.set_status(f"x={ox}, y={oy}, value={self.img16[oy, ox]}")
        if self._drag and e.Dragging():
            x0, y0 = self._drag
            x1 = S.off_screen_x2(self.src[0], e.GetX(), self.mag)
            y1 = S.off_screen_x2(self.src[1], e.GetY(), self.mag)
            self.roi = (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
            self.Refresh()

    def benchmark(self, frames=60):
        had = self.roi
        if not self.roi:
            self.roi = (self.src[0] + 20, self.src[1] + 20, 300, 200)
        t0 = time.perf_counter()
        for i in range(frames):
            self.pan(1 if i % 2 == 0 else -1, 0)
            self.Update()
        dt = (time.perf_counter() - t0) / frames * 1000
        self.roi = had
        return dt


class ImageWindow(wx.Frame):
    """The info line is painted into the frame's own top band, not added as a
    StaticText, because ij1 overrides getInsets() rather than using a widget."""

    def __init__(self, app, img16, name):
        super().__init__(app, title=name)
        self.app = app
        self.name = name
        self.SetBackgroundColour(wx.Colour(*S.IMAGE_WINDOW_BG))
        self.canvas = Canvas(self, self, img16)
        ih, iw = img16.shape
        sw, sh = wx.DisplaySize()
        mag = S.initial_mag(iw, ih, sw, sh)
        self.canvas.mag = mag
        cw, ch = int(iw * mag), int(ih * mag)
        self.canvas.SetSize(S.HGAP, S.TEXT_GAP + S.VGAP, cw, ch)
        self.canvas.rescale()
        self.SetClientSize(cw + 2 * S.HGAP, ch + S.TEXT_GAP + 2 * S.VGAP)
        self.Bind(wx.EVT_PAINT, self.on_paint)
        self.Bind(wx.EVT_CHAR_HOOK, self.on_key)
        self.refresh()

    def refresh(self):
        self.SetTitle(S.title_bar(self.name, self.canvas.mag))
        self.Refresh()

    def on_paint(self, _):
        dc = wx.PaintDC(self)
        dc.SetBrush(wx.Brush(wx.Colour(*S.IMAGE_WINDOW_BG)))
        dc.SetPen(wx.Pen(wx.Colour(*S.IMAGE_WINDOW_BG)))
        w, h = self.GetClientSize()
        dc.DrawRectangle(0, 0, w, h)
        dc.SetFont(wx.Font(8, wx.FONTFAMILY_SWISS, wx.FONTSTYLE_NORMAL,
                           wx.FONTWEIGHT_NORMAL, faceName=S.MENU_FONT_FAMILY))
        p = WxPainter(dc)
        p.set_color(S.IMAGE_WINDOW_FG)
        ih, iw = self.canvas.img16.shape
        p.draw_string(S.subtitle(iw, ih, 16), 5, S.TEXT_GAP)
        cx, cy = self.canvas.GetPosition()
        cw, ch = self.canvas.GetSize()
        p.draw_rect(cx - 1, cy - 1, cw + 1, ch + 1)

    def on_key(self, e):
        k = chr(e.GetUnicodeKey()) if e.GetUnicodeKey() else ""
        if k in "+=":
            self.canvas.zoom(True)
        elif k == "-":
            self.canvas.zoom(False)
        elif k.lower() == "r":
            self.canvas.roi = None if self.canvas.roi else (100, 100, 400, 260)
            self.canvas.Refresh()
        elif k.lower() == "p":
            ms = self.canvas.benchmark()
            self.app.set_status(f"wx: {ms:.2f} ms/frame at "
                                f"{self.canvas.mag:.3g}x ({1000/ms:.0f} fps)")
            print(f"[wx] {ms:.2f} ms/frame  mag={self.canvas.mag:.3g}")
        elif e.GetKeyCode() == wx.WXK_LEFT:
            self.canvas.pan(-10, 0)
        elif e.GetKeyCode() == wx.WXK_RIGHT:
            self.canvas.pan(10, 0)
        elif e.GetKeyCode() == wx.WXK_UP:
            self.canvas.pan(0, -10)
        elif e.GetKeyCode() == wx.WXK_DOWN:
            self.canvas.pan(0, 10)
        else:
            e.Skip()


def main():
    shot = "--shot" in sys.argv
    app = wx.App()
    win = MainWindow()
    win.SetPosition((60, 60))
    win.Show()
    img = S.make_test_image(2048, 2048)
    iw = win.open_image(img, "cam0_green_z35250.tif")
    iw.SetPosition((60, 60 + win.GetSize()[1] + 40))
    iw.canvas.roi = (60, 40, 300, 190)
    iw.canvas.Refresh()

    if not shot:
        app.MainLoop()
        return

    import shots

    def capture(_evt):
        ms1 = iw.canvas.benchmark(40)
        iw.canvas.zoom(True)
        iw.canvas.zoom(True)
        ms2 = iw.canvas.benchmark(40)
        for _ in range(6):
            iw.canvas.zoom(False)
        ms3 = iw.canvas.benchmark(40)
        for _ in range(4):
            iw.canvas.zoom(True)
        iw.canvas.roi = (60, 40, 300, 190)
        iw.refresh()
        iw.canvas.Refresh()
        # wx's own STAY_ON_TOP, applied last so it wins z-order against other
        # topmost windows. SetWindowPos from outside was not enough.
        for f in (win, iw):
            f.SetWindowStyle(f.GetWindowStyle() | wx.STAY_ON_TOP)
            f.Raise()
        app.Yield()

        hmain, himg = win.GetHandle(), iw.GetHandle()
        shots.grab(hmain, "wx-main", app.Yield,
                   validate=shots.make_validator(shots.TOOLBAR_FACE, 0.01),
                   move=lambda x, y: win.SetPosition((x, y)))
        shots.grab(himg, "wx-image", app.Yield,
                   validate=shots.make_validator(shots.ROI_YELLOW, 0.0001),
                   move=lambda x, y: iw.SetPosition((x, y)))
        dc = wx.ScreenDC()
        dc.SetFont(wx.Font(S.MENU_FONT_SIZE, wx.FONTFAMILY_SWISS,
                           wx.FONTSTYLE_NORMAL, wx.FONTWEIGHT_NORMAL,
                           faceName=S.MENU_FONT_FAMILY))
        shots.record("wx", {
            "toolkit": f"wxPython {wx.version()}",
            "license": "wxWindows Library Licence (LGPL-like, static linking OK)",
            "toolbar_size": "x".join(map(str, win.toolbar.GetSize())),
            "toolbar_target": f"{S.TOOLBAR_W}x{S.TOOLBAR_H}",
            "main_window_client": "x".join(map(str, win.GetClientSize())),
            "menu_native_win32": shots.has_native_menu(hmain),
            "win32_menu_row_height": shots.native_menu_metrics()["SM_CYMENU"],
            "menu_font_settable": False,
            "menu_15pt_advance_n": dc.GetTextExtent("n")[0],
            "menu_15pt_height": dc.GetTextExtent("n")[1],
            "content_scale_factor": win.GetContentScaleFactor(),
            "ms_per_frame_mag1": round(ms1, 2),
            "ms_per_frame_mag2": round(ms2, 2),
            "ms_per_frame_zoomed_out": round(ms3, 2),
            "image": "2048x2048 16-bit, ROI overlay present",
        })
        app.ExitMainLoop()

    timer = wx.Timer(win)
    win.Bind(wx.EVT_TIMER, capture)
    timer.StartOnce(1400)
    app.MainLoop()


if __name__ == "__main__":
    main()
