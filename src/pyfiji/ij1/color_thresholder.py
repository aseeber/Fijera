"""TRANSCRIPTION — ij/plugin/frame/ColorThresholder.java, `Image ▸ Adjust ▸ Color Threshold...`.

1572 lines, one row, and the full HSB / RGB / Lab / YUV color-space thresholder is
transcribed here with a headless-safe `ui/color_thresholder.py` window/panel seam.

    Image ▸ Adjust ▸ Color Threshold...    ij.plugin.frame.ColorThresholder
                                           IJ_Props.txt:125 adjust05

`run` checks `instance` (`:91-94`), reads `WindowManager.current_image` (`:95`), rejects
non-RGB images via `IJ.error(ERROR_TITLE, ERROR_MESSAGE)` (`:96-98`), and otherwise opens
or runs the Color Thresholder session (`:100-471`).
"""
from __future__ import annotations

import numpy as np

from pyfiji.ij1 import (
    auto_thresholder,
    color_processor,
    color_space_converter,
    image_processor,
    java_color,
    prefs,
    recorder,
    roi as roi_module,
    threshold_to_selection,
    type_converter,
    undo,
    window_manager,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import COLOR_RGB, GRAY8, ImagePlus
from pyfiji.ij1.image_processor import Plane
from pyfiji.ij1.window_manager import WindowManager

#: `:90`'s `super("Threshold Color")`. **Not the row's label**, which is
#: `Color Threshold...`.
WINDOW_TITLE = "Threshold Color"

#: `:97`'s `IJ.error(title, ...)`.
ERROR_TITLE = "Color Thresholder"

#: `:97`'s message, with ij1's own newline.
ERROR_MESSAGE = ("The Color Thresholder only works with RGB images.\n"
                 "Use Image>Type>RGB Color to convert to RGB.")

#: `:50`, the four color space indices.
HSB, RGB, LAB, YUV = 0, 1, 2, 3

#: `:51`, the four colour spaces the `Choice` at `:398` offers.
COLOR_SPACES = ("HSB", "RGB", "Lab", "YUV")

#: `:96`'s `getBitDepth()!=24` — the one bit depth this class accepts.
RGB_BIT_DEPTH = 24

#: `:60`, `sliderRange = 256` (`Scrollbar` 0..255).
SLIDER_RANGE = 256

#: `:77-79`, auto-thresholding methods from `ij1/auto_thresholder.py`.
DEFAULT = 0
METHOD_NAMES = auto_thresholder.get_methods()
method = METHOD_NAMES[DEFAULT]

#: `:81-83`, threshold display colors.
RED, WHITE, BLACK, BLACK_AND_WHITE = 0, 1, 2, 3
MODES = ("Red", "White", "Black", "B&W")
mode = RED

#: `:402`, `:1288` — Dark background session preference key (`Prefs.get("cthresholder.dark", true)`).
DARK_BACKGROUND_KEY = "cthresholder.dark"
_dark_background = True

#: `:417-452`, action buttons in the frame.
BUTTONS = ("Original", "Filtered", "Select", "Sample", "Stack", "Macro", "Help")

#: `:1044-1062`, band label triples per color space.
BAND_LABELS = {
    HSB: ("Hue", "Saturation", "Brightness"),
    RGB: ("Red", "Green", "Blue"),
    LAB: ("L*", "a*", "b*"),
    YUV: ("Y", "U", "V"),
}

#: `:55`, `private static Frame instance`.
instance = None

#: Seam installed by `ui/` (`MainWindow` or tests) to build and return the Qt window.
#: When `None`, `ColorThresholder.run` operates headless on the model itself.
show_listener = None


def threshold_color(display_mode: int) -> tuple[int, int, int]:
    """`thresholdColor()`, ColorThresholder.java:1229-1238."""
    if display_mode == RED:
        return (255, 0, 0)
    if display_mode == WHITE:
        return (255, 255, 255)
    return (0, 0, 0)


def _pack_opaque_rgb(rgb: tuple[int, int, int]) -> int:
    r, g, b = rgb
    return 0xFF000000 | ((int(r) & 0xFF) << 16) | ((int(g) & 0xFF) << 8) | (int(b) & 0xFF)


def get_rgb(plane: Plane) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`cp.getRGB(hSource, sSource, bSource)` via `ij1/color_processor.py`."""
    return color_processor.get_rgb(plane)


def get_hsb(plane: Plane) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`cp.getHSB(hSource, sSource, bSource)` via `ij1/color_processor.py`."""
    return color_processor.get_hsb(plane)


def get_lab(plane: Plane) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`ColorThresholder.getLab(ImageProcessor, byte[], byte[], byte[])`, `:1295-1307`.

        double[] values = converter.RGBtoLAB(pixels[i]);
        int L1 = (int) (values[0] * 2.55);
        int a1 = (int) (Math.floor((1.0625 * values[1] + 128) + 0.5));
        int b1 = (int) (Math.floor((1.0625 * values[2] + 128) + 0.5));
    """
    converter = color_space_converter.ColorSpaceConverter()
    packed = np.asarray(plane.pixels, dtype=np.int64)
    l_val, a_val, b_val = converter.rgb_to_lab(packed)
    l1 = np.trunc(l_val * 2.55).astype(np.int64)
    a1 = np.floor((1.0625 * a_val + 128.0) + 0.5).astype(np.int64)
    b1 = np.floor((1.0625 * b_val + 128.0) + 0.5).astype(np.int64)
    return (
        np.clip(l1, 0, 255).astype(np.uint8),
        np.clip(a1, 0, 255).astype(np.uint8),
        np.clip(b1, 0, 255).astype(np.uint8),
    )


def get_yuv(plane: Plane) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """`ColorThresholder.getYUV(ImageProcessor, byte[], byte[], byte[])`, `:1309-1348`.

        yf = (0.299 * r + 0.587 * g + 0.114 * b);
        Y[i] = (byte)((int)Math.floor(yf + 0.5));
        U[i] = (byte)(128 + (int)Math.floor((0.493 * (b - yf)) + 0.5));
        V[i] = (byte)(128 + (int)Math.floor((0.877 * (r - yf)) + 0.5));
    """
    r_u8, g_u8, b_u8 = color_processor.get_rgb(plane)
    r = r_u8.astype(np.float64)
    g = g_u8.astype(np.float64)
    b = b_u8.astype(np.float64)
    yf = 0.299 * r + 0.587 * g + 0.114 * b
    y_arr = (np.floor(yf + 0.5).astype(np.int64) & 0xFF).astype(np.uint8)
    u_arr = ((128 + np.floor(0.493 * (b - yf) + 0.5).astype(np.int64)) & 0xFF).astype(np.uint8)
    v_arr = ((128 + np.floor(0.877 * (r - yf) + 0.5).astype(np.int64)) & 0xFF).astype(np.uint8)
    return y_arr, u_arr, v_arr


def convert_plane_bands(plane: Plane, space: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Decompose an RGB `Plane` into three `uint8` band arrays for `space` (`:909-916`)."""
    if space == RGB:
        return get_rgb(plane)
    if space == HSB:
        return get_hsb(plane)
    if space == LAB:
        return get_lab(plane)
    if space == YUV:
        return get_yuv(plane)
    raise ValueError(f"Unknown color space index: {space}")


def rgb_to_lab(imp: ImagePlus | None = None) -> None:
    """`ColorThresholder.RGBtoLab()`, `:1353-1368`."""
    if imp is None:
        imp = IJ.get_image()
        if imp is None:
            return
    if imp.bit_depth() == RGB_BIT_DEPTH:
        l_arr, a_arr, b_arr = get_lab(imp.processor())
        arr = color_processor.set_rgb(l_arr, a_arr, b_arr)
        if imp.stack_size() == 1:
            imp.set_processor(None, arr, COLOR_RGB)
        else:
            imp.plane()[:] = arr


def rgb_to_yuv(imp: ImagePlus | None = None) -> None:
    """`ColorThresholder.RGBtoYUV()`, `:1374-1411`."""
    if imp is None:
        imp = IJ.get_image()
        if imp is None:
            return
    if imp.bit_depth() == RGB_BIT_DEPTH:
        y_arr, u_arr, v_arr = get_yuv(imp.processor())
        arr = (
            (y_arr.astype(np.uint32) << 16)
            | (u_arr.astype(np.uint32) << 8)
            | v_arr.astype(np.uint32)
        )
        imp.plane()[:] = arr
        imp.update_and_draw()


def _spectrum_colors() -> list[tuple[int, int, int]]:
    """Hue spectrum palette (`:921-931`)."""
    colors = []
    for i in range(256):
        packed = int(np.asarray(java_color.hsb_to_rgb(np.float32(i / 255.0),
                                                      np.float32(1.0),
                                                      np.float32(1.0))).reshape(-1)[0])
        colors.append(((packed >> 16) & 0xFF, (packed >> 8) & 0xFF, packed & 0xFF))
    return colors


class BandPlotModel:
    """Headless model for `ColorThresholder.BandPlot`, `:1415-1566`."""

    WIDTH = 256
    HEIGHT = 64

    def __init__(self) -> None:
        self.min_hue = 0
        self.max_hue = 255
        self.histogram: np.ndarray | None = None
        self.h_colors: list[tuple[int, int, int]] | None = None
        self.hmax = 0

    def set_histogram(self, band_pixels: np.ndarray, space: int, band_index: int,
                      spectrum: list[tuple[int, int, int]] | None = None) -> None:
        """`BandPlot.setHistogram(ImagePlus, int)`, `:1437-1522`."""
        hist = np.bincount(np.asarray(band_pixels, dtype=np.uint8).ravel(), minlength=256)
        self.histogram = hist.astype(np.int64)
        max_count = int(hist.max()) if hist.size else 0
        self.hmax = int(max_count * 1.15)
        if space == RGB:
            if band_index == 0:
                self.h_colors = [(i, 0, 0) for i in range(256)]
            elif band_index == 1:
                self.h_colors = [(0, i, 0) for i in range(256)]
            else:
                self.h_colors = [(0, 0, i) for i in range(256)]
        elif space == HSB:
            if band_index == 0:
                self.h_colors = list(spectrum) if spectrum is not None else _spectrum_colors()
            elif band_index == 1:
                self.h_colors = [(255, 255 - i, 255 - i) for i in range(256)]
            else:
                self.h_colors = [(i, i, i) for i in range(256)]
        elif space == LAB:
            if band_index == 0:
                self.h_colors = [(i, i, i) for i in range(256)]
            elif band_index == 1:
                self.h_colors = [(i, 255 - i, 0) for i in range(256)]
            else:
                self.h_colors = [(i, i, 255 - i) for i in range(256)]
        elif space == YUV:
            if band_index == 0:
                self.h_colors = [(i, i, i) for i in range(256)]
            elif band_index == 1:
                self.h_colors = [
                    (int(36 + (255 - i) / 1.4) & 255, 255 - i, i) for i in range(256)
                ]
            else:
                self.h_colors = [
                    (i, 255 - i, int(83 + (255 - i) / 2.87) & 255) for i in range(256)
                ]

    def get_histogram(self) -> np.ndarray | None:
        return self.histogram


class ColorThresholder:
    """ColorThresholder, ColorThresholder.java:47-1568."""

    def __init__(self) -> None:
        self.color_space = HSB                                   # :53
        self.flag = False                                        # :52
        self.min_hue = 0                                         # :69
        self.min_sat = 0
        self.min_bri = 0
        self.max_hue = 255                                       # :70
        self.max_sat = 255
        self.max_bri = 255
        self.band_pass_h = True                                  # :139
        self.band_pass_s = True                                  # :212
        self.band_pass_b = True                                  # :282
        self.dark_background = _dark_background                  # :402
        self.filtered_enabled = False                            # :424
        self.previous_image_id = -1                              # :66
        self.previous_slice = -1                                 # :67
        self.h_source: np.ndarray | None = None                  # :74
        self.s_source: np.ndarray | None = None
        self.b_source: np.ndarray | None = None
        self.applying_stack = False                              # :75
        self.num_slices = 0                                      # :85
        self.width = 0                                           # :87
        self.height = 0
        self.num_pixels = 0
        self.plot = BandPlotModel()                              # :57
        self.splot = BandPlotModel()                             # :58
        self.bplot = BandPlotModel()                             # :59

    def get_title(self) -> str:
        return WINDOW_TITLE

    def to_front(self) -> None:
        return None

    def run(self, arg: str = ""):
        """The constructor / PlugIn entry, ColorThresholder.java:89-472."""
        global instance

        if instance is not None:                                 # :91-94
            window_manager.to_front(instance)
            return instance
        imp = WindowManager.current_image                        # :95
        if imp is not None and imp.bit_depth() != RGB_BIT_DEPTH: # :96
            IJ.error(ERROR_TITLE, ERROR_MESSAGE)                 # :97
            return None                                          # :98
        if show_listener is not None:
            instance = show_listener(self)
            return instance
        # Headless / no-listener session: register and run initial thresholding.
        instance = self                                          # :102
        WindowManager.add_window(self)                           # :101
        if self.check_image():                                   # :468
            cur = WindowManager.current_image                    # :480-485
            if cur is not None:
                self.reset(cur)
                self.apply(cur)
                cur.update_and_draw()
        return self

    def check_image(self) -> bool:
        """`checkImage()`, ColorThresholder.java:868-879."""
        imp = WindowManager.current_image                        # :870
        if imp is None or imp.bit_depth() != RGB_BIT_DEPTH:      # :871-875
            IJ.beep()
            IJ.show_status("No RGB image")
            return False
        imp.delete_roi()                                         # :876
        return self.setup_image(imp)                             # :877-878

    def setup_image(self, imp: ImagePlus) -> bool:
        """`setup(ImagePlus)`, ColorThresholder.java:881-959.

        Named `setup_image` rather than `setup` because `executer.is_filter`
        discriminates `PlugInFilter` (`setup(arg, imp)`) from `PlugIn` (`run(arg)`)
        by `hasattr(plugin, "setup")`.
        """
        if imp is None or imp.image_type != COLOR_RGB:           # :884-886
            return False
        ip = imp.processor()                                     # :887
        img_id = imp.id                                          # :888
        slc = imp.current_slice                                  # :889
        if img_id != self.previous_image_id or slc != self.previous_slice or self.flag:  # :890
            undo.Undo.setup(undo.NOTHING, None)                  # :891, Undo.reset()
            self.flag = False                                    # :892
            self.num_slices = imp.stack_size()                   # :893
            self.width = imp.width                               # :895
            self.height = imp.height                             # :896
            self.num_pixels = self.width * self.height           # :897
            mask = Plane(np.zeros((self.height, self.width), dtype=np.uint8), GRAY8)  # :903
            imp.set_property("Mask", mask)                       # :904
            IJ.show_status("Converting colour space...")         # :908
            self.h_source, self.s_source, self.b_source = convert_plane_bands(
                ip, self.color_space)                            # :909-916
            IJ.show_status("")                                   # :918
            spectrum = _spectrum_colors() if self.color_space == HSB else None
            self.plot.set_histogram(self.h_source, self.color_space, 0, spectrum)   # :948
            self.splot.set_histogram(self.s_source, self.color_space, 1, spectrum)  # :949
            self.bplot.set_histogram(self.b_source, self.color_space, 2, spectrum)  # :950
            if not self.applying_stack:                          # :952
                self.auto_set_threshold()                        # :953
            imp.update_and_draw()                                # :954
        self.previous_image_id = img_id                          # :956
        self.previous_slice = slc                                # :957
        return ip is not None                                    # :958

    def auto_set_threshold(self) -> None:
        """`autoSetThreshold()`, ColorThresholder.java:961-1021."""
        darkb = bool(self.dark_background)                       # :963
        if self.color_space == HSB:                              # :965-976
            hist = self.bplot.get_histogram()
            if hist is None:
                return
            thr = auto_thresholder.get_threshold(method, hist)
            if darkb:
                self.min_bri = thr + 1
                self.max_bri = 255
            else:
                self.min_bri = 0
                self.max_bri = thr
        elif self.color_space == RGB:                            # :977-1005
            r_hist = self.plot.get_histogram()
            g_hist = self.splot.get_histogram()
            b_hist = self.bplot.get_histogram()
            if r_hist is None or g_hist is None or b_hist is None:
                return
            thr_r = auto_thresholder.get_threshold(method, r_hist)
            thr_g = auto_thresholder.get_threshold(method, g_hist)
            thr_b = auto_thresholder.get_threshold(method, b_hist)
            if darkb:
                self.min_hue, self.max_hue = thr_r + 1, 255
                self.min_sat, self.max_sat = thr_g + 1, 255
                self.min_bri, self.max_bri = thr_b + 1, 255
            else:
                self.min_hue, self.max_hue = 0, thr_r
                self.min_sat, self.max_sat = 0, thr_g
                self.min_bri, self.max_bri = 0, thr_b
        elif self.color_space in (LAB, YUV):                     # :1006-1016
            hist = self.plot.get_histogram()
            if hist is None:
                return
            thr = auto_thresholder.get_threshold(method, hist)
            if darkb:
                self.min_hue = thr + 1
                self.max_hue = 255
            else:
                self.min_hue = 0
                self.max_hue = thr
        self.update_plot()

    def update_plot(self) -> None:
        """`updatePlot()`, ColorThresholder.java:1023-1033."""
        self.plot.min_hue, self.plot.max_hue = self.min_hue, self.max_hue
        self.splot.min_hue, self.splot.max_hue = self.min_sat, self.max_sat
        self.bplot.min_hue, self.bplot.max_hue = self.min_bri, self.max_bri

    def update_names(self) -> tuple[str, str, str]:
        """`updateNames()`, ColorThresholder.java:1044-1062."""
        return BAND_LABELS[self.color_space]

    # -- slider adjustments, :1073-1119 ------------------------------------
    def adjust_min_hue(self, value: int) -> None:
        self.min_hue = int(value)
        if self.max_hue < self.min_hue:
            self.max_hue = self.min_hue

    def adjust_max_hue(self, value: int) -> None:
        self.max_hue = int(value)
        if self.min_hue > self.max_hue:
            self.min_hue = self.max_hue

    def adjust_min_sat(self, value: int) -> None:
        self.min_sat = int(value)
        if self.max_sat < self.min_sat:
            self.max_sat = self.min_sat

    def adjust_max_sat(self, value: int) -> None:
        self.max_sat = int(value)
        if self.min_sat > self.max_sat:
            self.min_sat = self.max_sat

    def adjust_min_bri(self, value: int) -> None:
        self.min_bri = int(value)
        if self.max_bri < self.min_bri:
            self.max_bri = self.min_bri

    def adjust_max_bri(self, value: int) -> None:
        self.max_bri = int(value)
        if self.min_bri > self.max_bri:
            self.min_bri = self.max_bri

    # -- itemStateChanged helpers, :512-539 --------------------------------
    def set_method(self, method_name: str, imp: ImagePlus | None = None,
                   apply_now: bool = False) -> None:
        global method
        method = method_name                                     # :518
        target = imp if imp is not None else WindowManager.current_image
        if target is None:
            return
        self.reset(target)                                       # :533
        self.auto_set_threshold()                                # :534-535
        self.check_image()                                       # :536
        if apply_now:
            self.reset(target)
            self.apply(target)
            target.update_and_draw()

    def set_mode(self, mode_index: int, imp: ImagePlus | None = None,
                 apply_now: bool = False) -> None:
        global mode
        mode = int(mode_index)                                   # :520
        target = imp if imp is not None else WindowManager.current_image
        if target is None:
            return
        self.reset(target)                                       # :533
        self.check_image()                                       # :536
        if apply_now:
            self.reset(target)
            self.apply(target)
            target.update_and_draw()

    def set_color_space(self, space: int, imp: ImagePlus | None = None,
                        apply_now: bool = False) -> None:
        self.color_space = int(space)                            # :522
        self.flag = True                                         # :523
        self.filtered_enabled = False                            # :525
        self.min_hue = self.min_sat = self.min_bri = 0           # :526
        self.max_hue = self.max_sat = self.max_bri = 255         # :527
        self.band_pass_h = True                                  # :528
        self.band_pass_s = True                                  # :529
        self.band_pass_b = True                                  # :530
        target = imp if imp is not None else WindowManager.current_image
        if target is None:
            return
        self.reset(target)                                       # :533
        self.check_image()                                       # :536 (calls setup + autoSetThreshold)
        if apply_now:
            self.reset(target)
            self.apply(target)
            target.update_and_draw()

    def set_dark_background(self, dark: bool, imp: ImagePlus | None = None,
                            apply_now: bool = False) -> None:
        self.dark_background = bool(dark)                        # :531
        target = imp if imp is not None else WindowManager.current_image
        if target is None:
            return
        self.reset(target)                                       # :533
        self.auto_set_threshold()                                # :534-535
        self.check_image()                                       # :536
        if apply_now:
            self.reset(target)
            self.apply(target)
            target.update_and_draw()

    def set_band_pass(self, band_index: int, pass_flag: bool, imp: ImagePlus | None = None,
                      apply_now: bool = False) -> None:
        if band_index == 0:
            self.band_pass_h = bool(pass_flag)
        elif band_index == 1:
            self.band_pass_s = bool(pass_flag)
        elif band_index == 2:
            self.band_pass_b = bool(pass_flag)
        else:
            raise ValueError(f"band_index must be 0, 1, or 2, got {band_index}")
        target = imp if imp is not None else WindowManager.current_image
        if target is None:
            return
        self.reset(target)                                       # :533
        self.check_image()                                       # :536
        if apply_now:
            self.reset(target)
            self.apply(target)
            target.update_and_draw()

    # -- core thresholding, :1121-1269 -------------------------------------
    def compute_mask(self) -> np.ndarray | None:
        """Evaluate the 8 pass/stop combinations (`:1129-1209`) into a `uint8` 0/255 mask."""
        if self.h_source is None or self.s_source is None or self.b_source is None:
            return None

        def _band(arr: np.ndarray, lo: int, hi: int, is_pass: bool) -> np.ndarray:
            inside = (arr >= lo) & (arr <= hi)
            return inside if is_pass else ~inside

        passed = (
            _band(self.h_source, self.min_hue, self.max_hue, self.band_pass_h)
            & _band(self.s_source, self.min_sat, self.max_sat, self.band_pass_s)
            & _band(self.b_source, self.min_bri, self.max_bri, self.band_pass_b)
        )
        return np.where(passed, np.uint8(255), np.uint8(0))

    def apply(self, imp: ImagePlus | None = None) -> np.ndarray | None:
        """`apply(ImagePlus)`, ColorThresholder.java:1121-1227."""
        if imp is None:
            imp = WindowManager.current_image
        if imp is None:
            return None
        fill_mask_ip = imp.get_property("Mask")                  # :1123
        if fill_mask_ip is None:                                 # :1124
            return None
        mask_arr = self.compute_mask()                           # :1129-1209
        if mask_arr is None:
            return None
        fill_mask_ip.pixels[:] = mask_arr
        plane_arr = imp.plane()                                  # :1211
        if mode == BLACK_AND_WHITE:                              # :1213-1222
            black_bg = prefs.black_background()
            fcolor = np.uint32(0xFFFFFFFF if black_bg else 0xFF000000)
            bcolor = np.uint32(0xFF000000 if black_bg else 0xFFFFFFFF)
            plane_arr[:] = np.where(mask_arr != 0, fcolor, bcolor)
        else:                                                    # :1223-1226
            packed = np.uint32(_pack_opaque_rgb(threshold_color(mode)))
            plane_arr[mask_arr != 0] = packed
        return mask_arr

    def reset(self, imp: ImagePlus | None = None) -> None:
        """`reset(ImagePlus)`, ColorThresholder.java:1253-1269."""
        if imp is None:
            imp = WindowManager.current_image
        if imp is None:
            return
        original_image = imp.get_property("OriginalImage")       # :1255
        if original_image is None:                               # :1257-1262
            original_image = ImagePlus(
                f"{imp.title} (Original)",
                imp.plane().copy(),
                image_type=COLOR_RGB,
            )
            imp.set_property("OriginalImage", original_image)
        if original_image.bit_depth() == RGB_BIT_DEPTH:          # :1263-1268
            imp.plane()[:] = original_image.plane()

    def show_original(self, imp: ImagePlus | None = None) -> None:
        """`originalB` action, `:557-559`."""
        target = imp if imp is not None else WindowManager.current_image
        if target is None:
            return
        self.reset(target)                                       # :558
        self.filtered_enabled = True                             # :559
        self.update_plot()
        target.update_and_draw()

    def show_filtered(self, imp: ImagePlus | None = None) -> None:
        """`filteredB` action, `:560-562`."""
        target = imp if imp is not None else WindowManager.current_image
        if target is None:
            return
        self.reset(target)                                       # :561
        self.apply(target)                                       # :562
        self.update_plot()
        target.update_and_draw()

    def create_selection(self, imp: ImagePlus | None = None):
        """`createSelection()`, ColorThresholder.java:588-601."""
        global mode
        target = imp if imp is not None else WindowManager.current_image  # :589
        if target is None:                                       # :590
            return None
        save_mode = mode                                         # :591
        mode = BLACK_AND_WHITE                                   # :592
        self.apply(target)                                       # :593
        mode = save_mode                                         # :594
        byte_ip = type_converter.convert_to_byte(target.processor(), False)  # :595
        fg = 255 if prefs.black_background() else 0              # :596
        roi = threshold_to_selection.ThresholdToSelection().convert(byte_ip, fg, fg)  # :598
        self.reset(target)                                       # :599
        target.set_roi(roi)                                      # :600
        target.update_and_draw()
        return roi

    def sample(self, imp: ImagePlus | None = None) -> None:
        """`sample()`, ColorThresholder.java:707-865."""
        target = imp if imp is not None else WindowManager.current_image  # :708
        if target is None or target.bit_depth() != RGB_BIT_DEPTH:  # :709-710
            return
        self.reset(target)                                       # :711
        roi = target.roi                                         # :718
        if roi is None:                                          # :719-722
            IJ.error("Selection required")
            return
        mask = roi_module.get_mask(roi)                          # :724
        rx, ry, rw, rh = roi.bounds_rect()                       # :726
        plane_arr = target.plane()                               # :729
        if mask is None:                                         # :732-734, :752-758
            roi_pixels = plane_arr[ry:ry + rh, rx:rx + rw].reshape(-1)
        else:                                                    # :735-744, :759-767
            mask_bool = np.asarray(mask.pixels) != 0
            roi_pixels = plane_arr[ry:ry + rh, rx:rx + rw][mask_bool]
        target.delete_roi()                                      # :768
        if roi_pixels.size == 0:
            return
        cp2 = Plane(roi_pixels.reshape(roi_pixels.size, 1), COLOR_RGB)  # :772
        hs_src, ss_src, bs_src = convert_plane_bands(cp2, self.color_space)  # :777-784
        hs_flat = hs_src.ravel().astype(np.int64)
        ss_flat = ss_src.ravel().astype(np.int64)
        bs_flat = bs_src.ravel().astype(np.int64)
        iminhue = int(hs_flat.min())                             # :787-796
        imaxhue = int(hs_flat.max())
        iminsat = int(ss_flat.min())
        imaxsat = int(ss_flat.max())
        iminbri = int(bs_flat.min())
        imaxbri = int(bs_flat.max())
        if self.color_space == HSB:                              # :798-846
            has_bin = np.zeros(256, dtype=np.int64)
            has_bin[hs_flat] = 1
            gap = 0
            maxgap = 0
            maxgapst = -1
            maxgapen = -1
            gapst = 0
            if has_bin[0] == 0:                                  # :801-804
                gapst = 0
                gap = 1
            for i in range(1, 256):                              # :806-822
                if has_bin[i] == 0:
                    if has_bin[i - 1] > 0:
                        gap = 1
                        gapst = i
                    else:
                        gap += 1
                    if gap > maxgap:
                        maxgap = gap
                        maxgapst = gapst
                        maxgapen = i
            nonzero = np.flatnonzero(has_bin > 0)
            range_pass_l = int(nonzero[0])                       # :824-829
            range_pass_h = int(nonzero[-1])                      # :830-835
            if (range_pass_h - range_pass_l) < maxgap:           # :836-845
                self.band_pass_h = True
                iminhue = range_pass_l
                imaxhue = range_pass_h
            else:
                self.band_pass_h = False
                iminhue = maxgapst
                imaxhue = maxgapen
        else:                                                    # :847-849
            self.band_pass_h = True
        self.adjust_min_hue(iminhue)                             # :851-862
        self.adjust_max_hue(imaxhue)
        self.adjust_min_sat(iminsat)
        self.adjust_max_sat(imaxsat)
        self.adjust_min_bri(iminbri)
        self.adjust_max_bri(imaxbri)
        self.update_plot()

    def apply_stack(self, imp: ImagePlus | None = None) -> None:
        """`applyStack()`, ColorThresholder.java:1240-1250."""
        target = imp if imp is not None else WindowManager.current_image  # :1241
        if target is None:                                       # :1242
            return
        self.applying_stack = True                               # :1243
        try:
            for i in range(1, self.num_slices + 1):              # :1244
                target.set_slice(i)                              # :1245
                if not self.check_image():                       # :1246
                    return
                self.apply(target)                               # :1247
        finally:
            self.applying_stack = False                          # :1249

    def generate_macro(self) -> None:
        """`generateMacro()`, ColorThresholder.java:603-680."""
        if not recorder.recording:                               # :604-607
            IJ.error("Threshold Color", "Command recorder is not running")
            return
        from pyfiji.ij1 import ij as ij_mod

        lines = [
            f"// Color Thresholder {ij_mod.VERSION}\n",
            "// Autogenerated macro, single images only!\n",
            "min=newArray(3);\n",
            "max=newArray(3);\n",
            "filter=newArray(3);\n",
            "a=getTitle();\n",
        ]
        if self.color_space == HSB:                              # :614-622
            lines.extend([
                'run("HSB Stack");\n',
                'run("Convert Stack to Images");\n',
                'selectWindow("Hue");\n',
                'rename("0");\n',
                'selectWindow("Saturation");\n',
                'rename("1");\n',
                'selectWindow("Brightness");\n',
                'rename("2");\n',
            ])
        else:                                                    # :623-636
            if self.color_space == LAB:
                lines.append('call("ij.plugin.frame.ColorThresholder.RGBtoLab");\n')
            if self.color_space == YUV:
                lines.append('call("ij.plugin.frame.ColorThresholder.RGBtoYUV");\n')
            lines.extend([
                'run("RGB Stack");\n',
                'run("Convert Stack to Images");\n',
                'selectWindow("Red");\n',
                'rename("0");\n',
                'selectWindow("Green");\n',
                'rename("1");\n',
                'selectWindow("Blue");\n',
                'rename("2");\n',
            ])
        lines.extend([
            f"min[0]={self.min_hue};\n",
            f"max[0]={self.max_hue};\n",
            f'filter[0]="{"pass" if self.band_pass_h else "stop"}";\n',
            f"min[1]={self.min_sat};\n",
            f"max[1]={self.max_sat};\n",
            f'filter[1]="{"pass" if self.band_pass_s else "stop"}";\n',
            f"min[2]={self.min_bri};\n",
            f"max[2]={self.max_bri};\n",
            f'filter[2]="{"pass" if self.band_pass_b else "stop"}";\n',
            "for (i=0;i<3;i++){\n",
            '  selectWindow(""+i);\n',
            "  setThreshold(min[i], max[i]);\n",
            '  run("Convert to Mask");\n',
            '  if (filter[i]=="stop")  run("Invert");\n',
            "}\n",
            'imageCalculator("AND create", "0","1");\n',
            'imageCalculator("AND create", "Result of 0","2");\n',
            "for (i=0;i<3;i++){\n",
            '  selectWindow(""+i);\n',
            "  close();\n",
            "}\n",
            'selectWindow("Result of 0");\n',
            "close();\n",
            'selectWindow("Result of Result of 0");\n',
            "rename(a);\n",
            "// Colour Thresholding-------------\n",
        ])
        for line in lines:
            recorder.record_string(line)

    def show_help(self) -> None:
        """`showHelp()`, ColorThresholder.java:682-705."""
        IJ.show_message(
            "Help",
            "Color Thresholder\n \n"
            "Modification of Bob Dougherty's BandPass2 plugin by G.Landini\n"
            "to threshold 24 bit RGB images based on HSB, RGB, CIE Lab \n"
            "or YUV components.\n \n"
            "[Pass]: Everything within range is thresholded, otherwise,\n"
            "everything outside range is thresholded.\n \n"
            "[Default] [Huang] [Intermodes] [etc.]: Selects the automatic\n"
            "thresholding method.\n \n"
            "[Red] [White] [Black] [B&W]: Selects the threshold color.\n \n"
            "[Dark background]: Auto-thresholding methods assume\n"
            "light features and dark background.\n \n"
            "[Original]: Shows the original image and updates the buffer\n"
            "when switching to another image.\n \n"
            "[Filtered]: Shows the filtered image.\n \n"
            "[Stack]: Processes the rest of the slices in the stack (if any)\n"
            "using the current settings.\n \n"
            "[Macro]: Creates a macro based on the current settings which\n"
            "is sent to the macro Recorder window, if open.\n \n"
            "[Sample]: (experimental) Sets the ranges of the filters based\n"
            "on the pixel value components in a user-defined ROI.\n \n"
            "[HSB] [RGB] [CIE Lab] [YUV]: Selects the color space.\n \n",
        )

    def close(self) -> None:
        """Statics cleanup half of `close()`, ColorThresholder.java:1284-1292."""
        global instance, _dark_background

        WindowManager.remove_window(self)
        instance = None                                          # :1286
        _dark_background = bool(self.dark_background)            # :1288


def reset_statics() -> None:
    """Restore module-level statics for test isolation."""
    global method, mode, _dark_background, instance
    method = METHOD_NAMES[DEFAULT]
    mode = RED
    _dark_background = True
    instance = None


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

MENU_ROWS = {
    "Color Threshold...": "",                         # IJ_Props.txt:125 adjust05
}
MENU_COMMAND = ColorThresholder
