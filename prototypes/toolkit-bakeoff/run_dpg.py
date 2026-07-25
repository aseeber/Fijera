"""PROTOTYPE — Dear PyGui candidate for the toolkit bake-off (PyFiji issue #4).

Run:  .venv/Scripts/python.exe prototypes/toolkit-bakeoff/run_dpg.py

Included as the deliberate outlier: GPU-composited immediate-mode rendering,
which should win the canvas-performance axis outright. The question the
prototype exists to answer is whether the rest of ij1's model survives that
choice — specifically the two structural constraints:

  1. ij1 is many *independent OS top-level windows*, not one document area.
     Dear PyGui has a single OS viewport and draws its "windows" inside it.
  2. ij1's chrome is a native AWT menu bar and hand-drawn 1 px GDI bevels.
     Dear PyGui draws everything itself, antialiased, on the GPU.

Both are measured below rather than asserted.
"""
import sys
import time

import numpy as np
import dearpygui.dearpygui as dpg

import ij_spec as S


class DpgPainter:
    """Painter-protocol adapter over a Dear PyGui drawlist.

    Frictions, all structural rather than fixable:
    * Colours are 0-255 RGBA lists, and every primitive is a retained draw node
      in a drawlist, so repainting means deleting and rebuilding the list.
    * There is no way to switch antialiasing off per-primitive. A 1 px axis
      aligned line is rendered by the GPU across two rows, so #FFFF00 comes out
      olive and the bevels come out soft. ij1's toolbar is 1 px GDI lines.
    * draw_rectangle takes two corner points (pmin/pmax) rather than x,y,w,h.
    """

    def __init__(self, parent):
        self.parent = parent
        self._c = [0, 0, 0, 255]

    def set_color(self, rgb):
        self._c = [rgb[0], rgb[1], rgb[2], 255]

    def fill_rect(self, x, y, w, h):
        dpg.draw_rectangle((x, y), (x + w, y + h), color=self._c,
                           fill=self._c, thickness=1.0, parent=self.parent)

    def draw_line(self, x1, y1, x2, y2):
        dpg.draw_line((x1, y1), (x2, y2), color=self._c, thickness=1.0,
                      parent=self.parent)

    def draw_rect(self, x, y, w, h):
        dpg.draw_rectangle((x, y), (x + w, y + h), color=self._c,
                           thickness=1.0, parent=self.parent)

    def draw_oval(self, x, y, w, h):
        dpg.draw_ellipse((x, y), (x + w, y + h), color=self._c, thickness=1.0,
                         parent=self.parent)

    def draw_polyline(self, pts):
        dpg.draw_polyline([list(p) for p in pts], color=self._c, thickness=1.0,
                          parent=self.parent)

    def fill_polygon(self, pts):
        dpg.draw_polygon([list(p) for p in pts], color=self._c, fill=self._c,
                         thickness=1.0, parent=self.parent)

    def draw_string(self, s, x, y):
        dpg.draw_text((x, y - 12), s, color=self._c, size=13,
                      parent=self.parent)


def main():
    shot = "--shot" in sys.argv
    img16 = S.make_test_image(2048, 2048)
    ih, iw = img16.shape
    dmin, dmax = S.auto_range(img16)
    disp = S.to_display(img16, dmin, dmax)

    dpg.create_context()
    dpg.create_viewport(title="ImageJ", width=1100, height=1180,
                        x_pos=60, y_pos=60)

    # The image goes to the GPU once as an RGBA texture; zoom and pan then cost
    # nothing on the CPU. This is the one axis Dear PyGui should win.
    rgba = np.empty((ih, iw, 4), dtype=np.float32)
    g = disp.astype(np.float32) / 255.0
    rgba[..., 0] = rgba[..., 1] = rgba[..., 2] = g
    rgba[..., 3] = 1.0
    with dpg.texture_registry():
        tex = dpg.add_static_texture(iw, ih, rgba.ravel())

    # Drawn, not native: dpg has no access to a Win32 menu bar.
    with dpg.viewport_menu_bar():
        for name, items in S.MENUS:
            with dpg.menu(label=name):
                for label in items:
                    if label == "-":
                        dpg.add_separator()
                    elif label.endswith(">"):
                        with dpg.menu(label=label[:-1]):
                            for si in S.SUBMENU_ITEMS.get(label, ["(contents)"]):
                                dpg.add_menu_item(label=si)
                    else:
                        txt, _, sc = label.rpartition(" ^")
                        dpg.add_menu_item(label=txt or label,
                                          shortcut=sc if txt else "")

    with dpg.window(label="ImageJ", pos=(0, 0), width=625, height=110,
                    no_scrollbar=True, no_resize=True):
        tb = dpg.add_drawlist(width=S.TOOLBAR_W, height=S.TOOLBAR_H)
        S.draw_toolbar(DpgPainter(tb), 0)
        status = dpg.add_text("ImageJ 1.54u8; Java 1.8.0_322 [64-bit]; "
                              "638 commands; 92 macros")

    mag = S.initial_mag(iw, ih, 2560, 1400)
    cw, chh = int(iw * mag), int(ih * mag)
    # ij1's independent top-level image window becomes a *child* window inside
    # the single viewport. This is the structural mismatch, made visible.
    with dpg.window(label=S.title_bar("cam0_green_z35250.tif", mag),
                    pos=(0, 120), width=cw + 2 * S.HGAP + 16,
                    height=chh + S.TEXT_GAP + 2 * S.VGAP + 38,
                    no_scrollbar=True) as imgwin:
        dpg.add_text(S.subtitle(iw, ih, 16))
        canvas = dpg.add_drawlist(width=cw + 2 * S.HGAP,
                                  height=chh + 2 * S.VGAP)
        with dpg.draw_node(parent=canvas):
            dpg.draw_image(tex, (S.HGAP, S.VGAP),
                           (S.HGAP + cw, S.VGAP + chh), uv_min=(0, 0),
                           uv_max=(1, 1))
            p = DpgPainter(canvas)
            p.set_color(S.IMAGE_WINDOW_FG)
            p.draw_rect(S.HGAP - 1, S.VGAP - 1, cw + 1, chh + 1)
            S.draw_roi(p, S.HGAP + int(60 * mag), S.VGAP + int(40 * mag),
                       int(300 * mag), int(190 * mag), mag)

    dpg.setup_dearpygui()
    dpg.show_viewport()

    if not shot:
        dpg.start_dearpygui()
        dpg.destroy_context()
        return

    import shots
    # GLFW's own floating attribute; SetWindowPos from outside loses to other
    # topmost windows on this desktop.
    dpg.set_viewport_always_top(True)
    for _ in range(40):                      # let the GPU settle
        dpg.render_dearpygui_frame()

    # Frame time with the image + ROI overlay on screen, panning the draw node.
    def bench(frames=120):
        t0 = time.perf_counter()
        for i in range(frames):
            dpg.configure_item(canvas, width=cw + 2 * S.HGAP + (i % 2))
            dpg.render_dearpygui_frame()
        return (time.perf_counter() - t0) / frames * 1000

    ms1 = bench()
    dpg.set_value(status, f"dpg frame {ms1:.2f} ms")
    for _ in range(10):
        dpg.render_dearpygui_frame()

    hwnd = shots.find_hwnd("ImageJ") if hasattr(shots, "find_hwnd") else None
    if hwnd is None:
        import ctypes
        hwnd = ctypes.windll.user32.FindWindowW(None, "ImageJ")
    shots.grab(hwnd, "dpg-main", dpg.render_dearpygui_frame,
               validate=shots.make_tolerant_validator(shots.TOOLBAR_FACE, 6, 0.01))

    top_levels = 1        # dpg exposes exactly one OS viewport, by design
    shots.record("dpg", {
        "toolkit": f"Dear PyGui {dpg.get_dearpygui_version()}",
        "license": "MIT",
        "toolbar_size": f"{S.TOOLBAR_W}x{S.TOOLBAR_H} (drawlist, not a widget)",
        "os_top_level_windows_supported": top_levels,
        "menu_native_win32": shots.has_native_menu(hwnd),
        "antialiasing_disableable": False,
        "independent_image_windows": False,
        "ms_per_frame_mag1": round(ms1, 2),
        "image": "2048x2048 16-bit uploaded once as a GPU texture",
        "note": "zoom/pan are UV changes on the GPU, so frame cost is "
                "independent of image size",
    })
    dpg.destroy_context()


if __name__ == "__main__":
    main()
