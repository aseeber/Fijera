"""TRANSCRIPTION — ij/plugin/Straightener.java, `Edit ▸ Selection ▸ Straighten...`.

Full transcription of `Straightener.java:9-260`:

    run                     :12-88    selection guard, dialog, stack/composite/single dispatch
    straighten              :90-104   RGB / composite / straight-line / polyline dispatch
    straighten_stack        :106-120  slice loop over 1..stackSize
    straighten_line         :122-202  2- and 3-arg overloads, spline resampling & bilinear gather
    rotate_line             :204-210  straight-line RGB or float dispatch
    straighten_rgb          :212-241  per-channel byte split -> float straighten -> ColorProcessor
    straighten_composite    :243-250  CompositeImage.getImage() RGB -> straighten_rgb
    rotate_composite_line   :252-258  CompositeImage.getImage() RGB -> rotate_line

`SPLINE_ABSENT` was retired in B27-4 now that `PolygonRoi.fit_spline_for_straightening`
and `Straightener` are transcribed. `run:20-23` keeps the `RotatedRectRoi` refusal
naming `Duplicator.straightenRotatedRect` (`Duplicator.java:152-225`).
"""
from __future__ import annotations

import math
import struct

import numpy as np

from pyfiji.ij1 import (
    color_processor,
    composite_image,
    generic_dialog,
    image_converter,
    image_plus,
    image_processor,
    image_stack,
    macro,
    roi as roi_module,
    roi_decoder,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed
from pyfiji.ij1.stack_converter import StackConverter
from pyfiji.ij1.window_manager import WindowManager

#: `static boolean processStack` (`:10`) — **one static for the whole application**.
#: `:28-31` overwrites it from the image rather than from the user: a single-slice image
#: forces it false and a composite forces it true, both *before* the dialog that offers it.
process_stack = False


def _f32(value: float) -> float:
    return struct.unpack("f", struct.pack("f", value))[0]


def _image_plus_from_plane(title: str, plane: image_processor.Plane):
    """`new ImagePlus(String, ImageProcessor)` over ADR 0007's `Plane`."""
    from pyfiji.ij1.lut import Lut

    luts = None if plane.palette is None else [Lut(plane.palette, plane.dmin, plane.dmax)]
    imp = image_plus.ImagePlus.from_array(
        title, plane.pixels, image_type=plane.image_type, luts=luts
    )
    if luts is None and plane.dmin is not None and plane.dmax is not None:
        imp.set_display_range(plane.dmin, plane.dmax)
    return imp


class Straightener:
    """Straightener, Straightener.java:9-260 — a `PlugIn` and seven public methods."""

    def run(self, arg: str = "") -> None:
        """`Straightener.run`, `Straightener.java:12-88`."""
        global process_stack

        imp = IJ.get_image()                                      # :13
        if imp is None:
            return
        roi = imp.roi                                             # :14
        rotated_rectangle = (
            roi is not None and roi.subtype == roi_decoder.SUBTYPE_ROTATED_RECT
        )                                                         # :15
        if roi is None or not (roi.is_line() or rotated_rectangle):  # :16
            IJ.error(
                "Straightener",
                "Line, or rotated rectangle, selection required",
            )                                                     # :17
            return                                                # :18
        if rotated_rectangle:                                     # :20
            raise NotTranscribed(
                "Straightener.run:21 hands a RotatedRectRoi to ij.plugin.Duplicator, whose "
                "straightenRotatedRect (Duplicator.java:152-225) ij1/duplicator.py already "
                "refuses by name"
            )                                                     # :21-22
        if not imp.lock():                                        # :24
            return
        width = image_plus.java_round_to_int(roi.stroke_width)    # :25
        is_macro = IJ.macro_running() and macro.get_options() is not None  # :26
        stack_size = imp.stack_size()                             # :27
        if stack_size == 1:                                       # :28
            process_stack = False                                 # :29
        if imp.composite:                                         # :30
            process_stack = True                                  # :31
        new_title = WindowManager.get_unique_name(imp.title)      # :32
        if width <= 1 or is_macro or stack_size > 1:              # :33
            if width <= 1:                                        # :34
                width = 20
            gd = generic_dialog.GenericDialog("Straightener")     # :35
            gd.add_string_field("Title:", new_title, 15)          # :36
            gd.add_numeric_field("Line Width:", width, 0, 3, "pixels")  # :37
            if stack_size > 1:                                    # :38
                gd.add_checkbox("Process Entire Stack", process_stack)  # :39
            gd.show_dialog()                                      # :40
            if gd.was_canceled:                                   # :41
                imp.unlock()
                return
            new_title = gd.get_next_string()                      # :42
            width = int(gd.get_next_number())                     # :43
            roi.set_stroke_width(width)                           # :44
            if stack_size > 1:                                    # :45
                process_stack = gd.get_next_boolean()             # :46
        roi = imp.roi.clone()                                     # :48
        roi_type = roi.type                                       # :49
        if roi_type == roi_module.FREELINE:                       # :50
            from pyfiji.ij1 import executer

            executer.run_with_options("Fit Spline", "", imp)      # :51
        imp2 = None                                               # :53
        if process_stack:                                         # :54
            composite_mode = (
                imp.composite
                and imp.display_mode == composite_image.COMPOSITE
            )                                                     # :55
            if composite_mode:                                    # :56
                composite_image.set_mode(imp, composite_image.COLOR)  # :57
            stack2 = self.straighten_stack(imp, roi, width)       # :58
            if stack2 is not None:
                imp2 = image_stack.image_of(new_title, stack2)    # :59
            if composite_mode:                                    # :60
                composite_image.set_mode(imp, composite_image.COMPOSITE)  # :61
            if imp.composite and imp2 is not None:                # :62
                image_converter.set_do_scaling(False)             # :63
                if imp.bit_depth() == 8:                          # :64
                    StackConverter(imp2).convert_to_gray8()       # :65
                elif imp.bit_depth() == 16:                       # :66
                    StackConverter(imp2).convert_to_gray16()      # :67
                image_converter.set_do_scaling(True)              # :68
        else:                                                     # :70
            ip2 = self.straighten(imp, roi, width)                # :71
            if ip2 is not None:
                imp2 = _image_plus_from_plane(new_title, ip2)     # :72
        imp.unlock()                                              # :74
        if imp2 is None:                                          # :75
            return                                                # :76
        cal = imp.calibration                                     # :77
        if cal.pixel_width == cal.pixel_height:                   # :78
            imp2.set_calibration(cal)                             # :79
        if imp.composite:                                         # :80
            luts = imp.get_luts()                                 # :81
            c_imp = composite_image.wrap(imp2)                    # :82
            composite_image.set_luts(c_imp, luts)                 # :83
            composite_image.set_mode(c_imp, imp.display_mode)     # :84
            c_imp.show()                                          # :85
        else:
            imp2.show()                                           # :87

    def straighten(self, imp, roi, width: int):
        """`Straightener.straighten(ImagePlus, Roi, int)`, `Straightener.java:90-104`."""
        width = int(width)
        if imp.bit_depth() == 24 and roi.type != roi_module.LINE:  # :92
            ip2 = self.straighten_rgb(imp, width)                  # :93
        elif (
            imp.composite
            and imp.display_mode == composite_image.COMPOSITE
        ):                                                         # :94
            if roi.type == roi_module.LINE:                        # :95
                ip2 = self.rotate_composite_line(imp, width)       # :96
            else:
                ip2 = self.straighten_composite(imp, width)        # :98
        elif roi.type == roi_module.LINE:                          # :99
            ip2 = self.rotate_line(imp, width)                     # :100
        else:
            ip2 = self.straighten_line(imp, width)                 # :102
        return ip2                                                 # :103

    def straighten_stack(self, imp, roi, width: int):
        """`Straightener.straightenStack(ImagePlus, Roi, int)`, `Straightener.java:106-120`."""
        width = int(width)
        current = imp.current_slice                                # :107
        n = imp.stack_size()                                       # :108
        stack2 = None                                              # :109
        for i in range(1, n + 1):                                  # :110
            IJ.show_progress_index(i, n)                           # :111
            imp.set_slice(i)                                       # :112
            ip2 = self.straighten(imp, roi, width)                 # :113
            if ip2 is None:
                imp.set_slice(current)
                return None
            if stack2 is None:                                     # :114
                stack2 = image_stack.Stack(
                    ip2.width, ip2.height, ip2.image_type
                )                                                  # :115
            stack2.add_slice_processor(ip2, None)                  # :116
        imp.set_slice(current)                                     # :118
        return stack2                                              # :119

    def straighten_line(self, imp, line_or_width=None, width: int | None = None):
        """`Straightener.straightenLine(ImagePlus, int)` (`:122-124`) and
        `Straightener.straightenLine(ImagePlus, Line, int)` (`:126-202`).
        """
        if width is None and not isinstance(line_or_width, roi_module.Roi):
            line = None
            w = int(line_or_width) if line_or_width is not None else 0
        else:
            line = line_or_width
            w = int(width) if width is not None else 0

        temp_roi = imp.roi                                         # :127
        if line is not None:                                       # :128
            temp_roi = line                                        # :129
            w = int(line.stroke_width)                             # :130
        if temp_roi is None:                                       # :132
            return None                                            # :133
        if temp_roi.type == roi_module.LINE:                       # :134
            x1d, y1d, x2d, y2d = roi_module.line_ends(temp_roi)    # :135
            roi = roi_module.polygon_roi_from_points(
                [x1d, x2d], [y1d, y2d], roi_module.POLYLINE, sub_pixel=True
            )                                                      # :136
        elif temp_roi.type in (
            roi_module.POLYGON,
            roi_module.FREEROI,
            roi_module.TRACED_ROI,
            roi_module.POLYLINE,
            roi_module.FREELINE,
            roi_module.ANGLE,
            roi_module.POINT,
        ):                                                         # :137-139
            roi = temp_roi
        else:
            return None                                            # :138
        if roi.state == roi_module.CONSTRUCTING:                   # :142
            roi.exit_constructing_mode()                           # :143
        if roi.is_spline_fit():                                    # :144
            roi.remove_spline_fit()                                # :145
        roi_type = roi.type                                        # :146
        _ = roi.size()                                             # :147
        _ = roi.get_length(cal=None)                               # :148
        roi.fit_spline_for_straightening()                         # :149
        if roi.size() < 2:                                         # :150
            return None                                            # :151
        px, py = roi.float_polygon()                               # :152
        n = len(px)                                                # :153
        ip = imp.processor()                                       # :154
        if w <= 0:
            return image_processor.Plane(
                np.empty((0, n), dtype=np.float32), image_plus.GRAY32
            )
        if w == 1:                                                 # :163-174
            for i in range(0, n, 10):
                if not process_stack:                              # :166
                    IJ.show_progress_index(i, n)
            xs_sample = np.asarray(px, dtype=np.float64).reshape(1, n)
            ys_sample = np.asarray(py, dtype=np.float64).reshape(1, n)
        else:
            xs_sample = np.empty((w, n), dtype=np.float64)
            ys_sample = np.empty((w, n), dtype=np.float64)
            # :161-162 — extrapolate back one pixel for the first tangent
            x2 = float(px[0]) - (float(px[1]) - float(px[0]))
            y2 = float(py[0]) - (float(py[1]) - float(py[0]))
            for i in range(n):                                     # :165
                if not process_stack and (i % 10) == 0:            # :166
                    IJ.show_progress_index(i, n)
                x1, y1 = x2, y2                                    # :167
                x2 = float(px[i])                                  # :168
                y2 = float(py[i])                                  # :169
                dx = x2 - x1                                       # :175
                dy = y1 - y2                                       # :176
                length = _f32(math.sqrt(dx * dx + dy * dy))        # :177
                if length != 0.0:                                  # :178-179
                    dx /= length
                    dy /= length
                else:
                    dx = float("nan")
                    dy = float("nan")
                x = x2 - dy * (w - 1) / 2.0                        # :181
                y = y2 - dx * (w - 1) / 2.0                        # :182
                for j in range(w):                                 # :185-190
                    xs_sample[j, i] = x                            # :186
                    ys_sample[j, i] = y
                    x += dy                                        # :188
                    y += dx                                        # :189
        vals = image_processor.get_interpolated_value(ip, xs_sample, ys_sample)
        out_pixels = np.asarray(vals, dtype=np.float32).reshape(w, n)  # :155, :186
        if not process_stack:                                      # :192
            IJ.show_progress_index(n, n)
        if roi_type == roi_module.FREELINE:                        # :193
            roi.remove_spline_fit()                                # :194
        else:
            imp.draw()                                             # :196
        palette = None if imp.bit_depth() == 24 else ip.palette    # :197-198
        ip2 = image_processor.Plane(
            out_pixels, image_plus.GRAY32, palette=palette
        )
        if imp.bit_depth() != 24:                                  # :197, :199
            ip2 = image_processor.reset_min_and_max(ip2)
        return ip2                                                 # :201

    def rotate_line(self, imp, width: int):
        """`Straightener.rotateLine(ImagePlus, int)`, `Straightener.java:204-210`."""
        roi = imp.roi                                              # :205
        if roi is None or roi.type != roi_module.LINE:             # :206
            raise ValueError("Straight line selection expected")   # :207
        if imp.bit_depth() == 24:                                  # :208
            return self.straighten_rgb(imp, int(width))
        return self.straighten_line(imp, int(width))               # :208-209

    def straighten_rgb(self, imp, width: int):
        """`Straightener.straightenRGB(ImagePlus, int)`, `Straightener.java:212-241`."""
        cp = imp.processor()                                       # :218
        r, g, b = color_processor.get_rgb(cp)                      # :219
        roi = imp.roi                                              # :220
        if roi is None:                                            # :221
            return None
        w_int = int(width)
        imp2 = image_plus.ImagePlus.from_array("red", r, image_type=image_plus.GRAY8)  # :222
        imp2.set_roi(roi.clone(), update_display=False)            # :223
        red = self.straighten_line(imp2, w_int)                    # :224
        if red is None:                                            # :225
            return None
        imp2 = image_plus.ImagePlus.from_array("green", g, image_type=image_plus.GRAY8)  # :226
        imp2.set_roi(roi.clone(), update_display=False)            # :227
        green = self.straighten_line(imp2, w_int)                  # :228
        if green is None:                                          # :229
            return None
        imp2 = image_plus.ImagePlus.from_array("blue", b, image_type=image_plus.GRAY8)  # :230
        imp2.set_roi(roi.clone(), update_display=False)            # :231
        blue = self.straighten_line(imp2, w_int)                   # :232
        if blue is None:                                           # :233
            return None
        red8 = image_processor.convert_to_byte(red, False)         # :235
        green8 = image_processor.convert_to_byte(green, False)     # :236
        blue8 = image_processor.convert_to_byte(blue, False)       # :237
        packed = color_processor.set_rgb(
            red8.pixels, green8.pixels, blue8.pixels
        )                                                          # :238
        imp.set_roi(imp2.roi)                                      # :239
        return image_processor.Plane(packed, image_plus.COLOR_RGB)  # :240

    def straighten_composite(self, imp, width: int):
        """`Straightener.straightenComposite(ImagePlus, int)`, `Straightener.java:243-250`."""
        rgb_pixels = composite_image.get_image_rgb(imp)            # :244
        imp2 = image_plus.ImagePlus.from_array(
            "temp", rgb_pixels, image_type=image_plus.COLOR_RGB
        )                                                          # :245
        if imp.roi is not None:
            imp2.set_roi(imp.roi.clone(), update_display=False)    # :246
        ip2 = self.straighten_rgb(imp2, int(width))                # :247
        imp.set_roi(imp2.roi)                                      # :248
        return ip2                                                 # :249

    def rotate_composite_line(self, imp, width: int):
        """`Straightener.rotateCompositeLine(ImagePlus, int)`, `Straightener.java:252-258`."""
        rgb_pixels = composite_image.get_image_rgb(imp)            # :253
        imp2 = image_plus.ImagePlus.from_array(
            "temp", rgb_pixels, image_type=image_plus.COLOR_RGB
        )                                                          # :254
        if imp.roi is not None:
            imp2.set_roi(imp.roi.clone(), update_display=False)    # :255
        return self.rotate_line(imp2, int(width))                  # :256-257


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

MENU_ROWS = {"Straighten...": ""}                 # IJ_Props.txt:90 selection21
MENU_COMMAND = Straightener
