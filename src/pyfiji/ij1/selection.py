"""TRANSCRIPTION — ij/plugin/Selection.java, *"the commands in the Edit/Selection submenu"*.

1,106 lines and **twenty rows**, which makes it the third-largest class in Fiji's menu bar by
rows backed (`command_survey --pane mechanism`: `URLOpener` 38, `SimpleCommands` 26, this 20).
`run(String)`'s `arg.equals` chain at `:29-84` is twenty-one branches, and **eight** of them are
built here: `"all"` (`Select All`), `"none"` (`Select None`), `"add"` (`Add to Manager`),
`"ellipse"` (`Fit Ellipse`), `"hull"` (`Convex Hull`), `"mask"` (`Create Mask`), `"from"`
(`Create Selection`), and `"inverse"` (`Make Inverse`).

**THE TWO ARMS ARRIVED FOR UNRELATED REASONS AND NEITHER WOULD HAVE BUILT THE OTHER.** #621
came here from `Create Selection`'s own menu row; #612 came here from
`macros/ShowAllLuts.txt:16`, which is `run("Select All")` once per LUT inside a **macro in
another submenu**, so `Image ▸ Color ▸ Display LUTs` could not finish without an arm of this
class. A module can be a dependency of a row that is nowhere near it, and that is why
`MENU_ROWS` below is read as a set of labels rather than as one submenu's worth.

THIRTEEN ARMS STAY UNBUILT WITH NO SENTENCE, WHICH IS ADR 0018 SECTION 3
=======================================================================
`MENU_ROWS` below holds eight labels and `BUILT_LABELS` the same eight. The other thirteen
unbuilt arguments in `UNBUILT_ARGUMENTS` are **not** in `MENU_GAPS`: ADR 0018 §3 is that a
row with no transcription at all refuses as `NotBuilt` and gets no mechanism sentence, because a
sentence is a claim about *where* a walk stopped and nothing here has walked them.
`ij1/rotator.py:489`, `ij1/edm.py:87` and `ij1/straightener.py:23` are three modules that
already name this class for rows of their own and they are unchanged.

WHAT `"all"` COSTS, AND THE ONE STATEMENT OF IT THAT CAN REFUSE
===============================================================
`:40-44` is three calls:

    if (imp.okToDeleteRoi()) { imp.saveRoi(); imp.setRoi(0,0,imp.getWidth(),imp.getHeight()); }

`okToDeleteRoi` and `saveRoi` were built before this module existed
(`image_plus.py`'s own sections); `ImagePlus.setRoi` was **not**, and was a named absence in
`ImagePlus.paste`'s docstring, which had written down its own expiry — *"the day
`ImagePlus.setRoi` is transcribed, these are two of its call sites"*. It is, they are, and
they stay assignments, because switching them would add a `draw()` and a `RoiListener.CREATED`
that #613 ruled on at `hyper_stack_converter:234`.

`okToDeleteRoi` (`:41`) is the one statement of this arm that can still refuse here: it raises
by name for a multi-point selection on an image **with a window**, which a click on
`Select All` can meet and which `macros/ShowAllLuts.txt` cannot.

`"from"` — WHAT THE ROW IS, AND THE THREE WAYS IT ENDS
======================================================
`createSelectionFromMask:650-672` is a four-way fork over the current image:

1. **thresholded** (`ip.isThreshold()`, `:651`) → `ThresholdToSelection` and return. This is
   the arm both ADR 0014 specimens take, because the precondition sets `thr=51-199` and
   `thr=61259-62009`;
2. **not binary** (`:656`) → an `IJ.error` with a four-line message and no selection;
3. **binary** → a threshold is *assumed* from the LUT and `Prefs.blackBackground`, logged, and
   the same plugin run.

**Arm 3's threshold is where ADR 0007 bites and the deviation is declared rather than
smuggled.** `:667` is `ip.setThreshold(threshold, threshold, NO_LUT_UPDATE)` — a write to the
**processor**, which PyFiji does not have — and `:671` reads it straight back. Those two
statements are one here: the pair of numbers goes to `threshold_to_selection.convert` as
arguments. `ij1/threshold_to_selection.py`'s own docstring is the account.

ONE STATEMENT OF ARM 3 IS A LIVE READ WITH ONE ANSWER AND IT IS NOT A REFUSAL
=============================================================================
`:664` is `ip.isInvertedLut()` and `:665-666` is `Prefs.blackBackground`. Both are built here
— `ij1/prefs.py` has the key and `ij1/image_processor.py` has the LUT test — so arm 3 is
transcribed whole. What it cannot be is *checked*: `command-effects.tsv:112` is the only
measured cell this label has and it records arm 1 on both specimens, so arms 2 and 3 run on no
evidence but ij1's source. They are written out because a fork a reader can see is worth more
than an arm that silently does not exist, and this paragraph is where that is said.
"""
from __future__ import annotations

import math
import time

import numpy as np

from pyfiji.ij1 import (
    blitter,
    convolver,
    edm,
    generic_dialog,
    image_plus,
    image_processor,
    image_statistics,
    macro,
    measurements,
    prefs,
    rank_filters,
    roi as roi_module,
    roi_decoder,
    roi_enlarger,
    roi_manager,
    roi_properties,
    roi_rotator,
    shape_roi,
    threshold_to_selection,
    toolbar,
    undo,
    wand,
)
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.image_plus import java_round_to_int
from pyfiji.ij1.window_manager import WindowManager

#: `createSelectionFromMask:657-661` — the four lines of `IJ.error`'s message, joined with
#: `\n` as ij1 joins them. Spelled as the literal rather than built, because the only oracle
#: for a message is the source it was copied from and `tests/test_selection_create.py` diffs
#: it against `build/ij1src`.
NOT_A_MASK = ("This command creates a composite selection from\n"
              "a mask (8-bit binary image) or from an image\n"
              "thresholded using Image>Adjust>Threshold\n"
              "The current image is not a mask and has not\n"
              "been thresholded.")

#: All twenty-one `Selection.run` arguments are now transcribed, so this tuple is empty.
UNBUILT_ARGUMENTS: tuple[str, ...] = ()

#: `Selection.java:21-27` — class statics persisted across invocations.
band_size: int = 15                                               # :21
smooth: bool = False                                              # :24
adjust: bool = False                                              # :25
translate_x: float = 0.0                                          # :26
translate_y: float = 0.0                                          # :27
_KERNEL = [1.0, 1.0, 1.0, 1.0, 1.0]                               # :19


class Selection:
    """Selection, Selection.java:17-1106. `PlugIn` and `Measurements`, twenty rows."""

    def __init__(self):
        self.imp = None

    def run(self, arg):
        """`run(String)`, Selection.java:29-84 — the twenty-one-way chain.

        An unknown argument on a live image falls through silently and returns, matching
        Selection.java:29-84, which has no trailing `else`.
        """
        # `WindowManager.getCurrentImage()`. A property here rather than a getter, which is
        # #613's ruling on that class: ij1's `currentImage` is a static field and
        # `ij1/window_manager.py` reads it the other way round.
        self.imp = WindowManager.current_image                    # :30
        if arg == "add":                                          # :31
            return self.add_to_roi_manager(self.imp)              # :32-33
        if self.imp is None:                                      # :35
            # `:36-37` — `IJ.noImage()` unless a macro asked for `"none"`. Reached from a
            # click only on an empty desktop, which `command-effects.tsv`'s precondition
            # never is.
            if not (IJ.is_macro() and arg == "none"):             # :36
                IJ.no_image()                                     # :37
            return                                                # :38
        if arg == "all":                                          # :40
            if self.imp.ok_to_delete_roi():                       # :41
                self.imp.save_roi()                               # :42
                self.imp.set_roi_rect(                            # :43
                    0, 0, self.imp.width, self.imp.height)
            return                                                # :44
        if arg == "none":                                         # :45
            if self.imp.ok_to_delete_roi():                       # :46
                self.imp.delete_roi()                             # :47
            return
        if arg == "restore":                                      # :48
            return self.restore_roi(self.imp)                     # :49
        if arg == "spline":                                       # :50
            return self.fit_spline()                              # :51
        if arg == "interpolate":                                  # :52
            return self.interpolate()                             # :53
        if arg == "circle":                                       # :54
            return self.fit_circle(self.imp)                      # :55
        if arg == "ellipse":                                      # :56
            return self.create_ellipse(self.imp)                  # :57
        if arg == "hull":                                         # :58
            return self.convex_hull(self.imp)                     # :59
        if arg == "mask":                                         # :60
            return self.create_mask(self.imp)                     # :61
        if arg == "from":                                         # :62
            return self.create_selection_from_mask(self.imp)      # :63
        if arg == "inverse":                                      # :64
            return self.invert(self.imp)                          # :65
        if arg == "toarea":                                       # :66
            return self.line_to_area(self.imp)                    # :67
        if arg == "toline":                                       # :68
            return self.area_to_line(self.imp)                    # :69
        if arg == "properties":                                   # :70
            self.set_properties("Properties ", self.imp)          # :71
            self.imp.draw()
            return
        if arg == "band":                                         # :72
            return self.make_band(self.imp)                       # :73
        if arg == "tobox":                                        # :74
            return self.to_bounding_box(self.imp)                 # :75
        if arg == "rotate":                                       # :76
            return self.rotate(self.imp)                          # :77
        if arg == "translate":                                    # :78
            return self.translate(self.imp)                       # :79
        if arg == "enlarge":                                      # :80
            return self.enlarge(self.imp)                         # :81
        if arg == "rect":                                         # :82
            return self.fit_rectangle(self.imp)                   # :83
        # No trailing `else` in Selection.java:29-84: an unknown argument on a live image
        # falls through the ladder, does nothing and returns quietly.
        return

    def restore_roi(self, imp):
        """`imp.restoreRoi()`, Selection.java:48-49 -> ImagePlus.java:2261-2291."""
        if hasattr(imp, "restore_roi"):
            return imp.restore_roi()
        previous_roi = roi_module.get_previous_roi()              # ImagePlus.java:2268
        if previous_roi is None:                                  # :2269
            return
        p_roi = previous_roi                                      # :2270
        rx, ry, rw, rh = p_roi.bounds_rect()                      # :2271
        fits = (
            rw <= imp.width                                       # :2272
            or rh <= imp.height
            or (rx < imp.width and ry < imp.height)
            or _is_smaller(imp, p_roi)
        )
        if fits:
            imp.roi = p_roi.clone()                               # :2273
            if rx >= imp.width or ry >= imp.height or (rx + rw) < 0 or (ry + rh) < 0:  # :2275
                imp.roi.set_location(int((imp.width - rw) / 2), int((imp.height - rh) / 2))  # :2276
            elif rw == imp.width and rh == imp.height:            # :2277
                imp.roi.set_location(0, 0)                        # :2278
            imp.draw()                                            # :2279
            imp.roi.notify_listeners(roi_module.MODIFIED, imp)    # :2280

    def rotate(self, imp):
        """`rotate(ImagePlus)`, Selection.java:86-97."""
        if not imp.ok_to_delete_roi():                            # :87
            return
        if IJ.macro_running():                                    # :89
            options = macro.get_options()                         # :90
            if options is not None and ("grid=" in options or "interpolat" in options):  # :91
                from pyfiji.ij1 import executer
                executer.run_with_options("Rotate... ", options, imp)  # :92
                return                                            # :93
        roi_rotator.RoiRotator().run("")                          # :96

    def enlarge(self, imp):
        """`enlarge(ImagePlus)`, Selection.java:99-108."""
        if not imp.ok_to_delete_roi():                            # :100
            return
        roi = imp.roi                                             # :101
        if roi is not None:                                       # :102
            undo.Undo.setup(undo.ROI, imp)                        # :103
            _roi_copy = roi.clone()                               # :104
            roi_enlarger.RoiEnlarger().run("")                    # :105
        else:
            _no_roi("Enlarge")                                    # :107

    def fit_circle(self, imp):
        """`fitCircle(ImagePlus)`, Selection.java:119-235 — equivalent-area or Chernov/Pratt circle."""
        if not imp.ok_to_delete_roi():                            # :120
            return
        roi = imp.roi                                             # :121
        if roi is None:                                           # :122
            _no_roi("Fit Circle")                                 # :123
            return                                                # :124
        if roi.is_area():                                         # :127
            undo.Undo.setup(undo.ROI, imp)                        # :128
            plane = imp.processor()                               # :129
            mask = roi_module.get_mask(roi)                       # :130
            stats = image_statistics.get_statistics(              # :131
                plane,
                measurements.AREA | image_statistics.CENTROID,
                None,
                rect=(roi.x, roi.y, roi.width, roi.height),
                mask=mask,
            )
            r = math.sqrt(stats.pixel_count / math.pi)            # :132
            imp.delete_roi()                                      # :133
            d = java_round_to_int(2.0 * r)                        # :134
            roi2 = roi_module.Roi(                                # :135
                java_round_to_int(stats.x_centroid - r),
                java_round_to_int(stats.y_centroid - r),
                d,
                d,
                type=roi_module.OVAL,
            )
            _transfer_properties(roi, roi2)                       # :136
            imp.set_roi(roi2)                                     # :137
            return                                                # :138

        x, y = roi.polygon()                                      # :141
        n = len(x)                                                # :142
        if n < 3:                                                 # :145
            IJ.error("Fit Circle", "At least 3 points are required to fit a circle.")  # :146
            return                                                # :147
        sumx = sum(x)                                             # :151-155
        sumy = sum(y)
        meanx = sumx / n                                          # :156
        meany = sumy / n                                          # :157
        mxx = myy = mxy = mxz = myz = mzz = 0.0                   # :161
        for i in range(n):                                        # :162-172
            xi = x[i] - meanx
            yi = y[i] - meany
            zi = xi * xi + yi * yi
            mxy += xi * yi
            mxx += xi * xi
            myy += yi * yi
            mxz += xi * zi
            myz += yi * zi
            mzz += zi * zi
        mxx /= n                                                  # :173-178
        myy /= n
        mxy /= n
        mxz /= n
        myz /= n
        mzz /= n
        mz = mxx + myy                                            # :181
        cov_xy = mxx * myy - mxy * mxy                            # :182
        mxz2 = mxz * mxz                                          # :183
        myz2 = myz * myz                                          # :184
        a2 = 4.0 * cov_xy - 3.0 * mz * mz - mzz                   # :185
        a1 = mzz * mz + 4.0 * cov_xy * mz - mxz2 - myz2 - mz * mz * mz  # :186
        a0 = mxz2 * myy + myz2 * mxx - mzz * cov_xy - 2.0 * mxz * myz * mxy + mz * mz * cov_xy  # :187
        a22 = a2 + a2                                             # :188
        epsilon = 1e-12                                           # :189
        ynew = 1e20                                               # :190
        iter_max = 20                                             # :191
        xnew = 0.0                                                # :192
        for iteration in range(1, iter_max + 1):                  # :196
            yold = ynew                                           # :198
            ynew = a0 + xnew * (a1 + xnew * (a2 + 4.0 * xnew * xnew))  # :199
            if abs(ynew) > abs(yold):                             # :200
                xnew = 0.0                                        # :202
                break                                             # :203
            dy = a1 + xnew * (a22 + 16.0 * xnew * xnew)           # :205
            xold = xnew                                           # :206
            xnew = xold - _jdiv(ynew, dy)                         # :207
            if xnew != 0.0 and abs((xnew - xold) / xnew) < epsilon:  # :208
                break                                             # :209
            if iteration >= iter_max:                             # :210
                xnew = 0.0                                        # :212
            if xnew < 0.0:                                        # :214
                xnew = 0.0                                        # :216
        det = xnew * xnew - xnew * mz + cov_xy                    # :222
        center_x = _jdiv(mxz * (myy - xnew) - myz * mxy, 2.0 * det)  # :223
        center_y = _jdiv(myz * (mxx - xnew) - mxz * mxy, 2.0 * det)  # :224
        inner = center_x * center_x + center_y * center_y + mz + 2.0 * xnew
        radius = math.sqrt(inner) if inner >= 0.0 else float("nan")  # :225
        if math.isnan(radius):                                    # :226
            IJ.error("Fit Circle", "Points are collinear.")       # :227
            return                                                # :228
        center_x += meanx                                         # :230
        center_y += meany                                         # :231
        undo.Undo.setup(undo.ROI, imp)                            # :232
        imp.delete_roi()                                          # :233
        _make_oval(                                               # :234
            imp,
            java_round_to_int(center_x - radius),
            java_round_to_int(center_y - radius),
            java_round_to_int(2.0 * radius),
            java_round_to_int(2.0 * radius),
        )

    def fit_spline(self):
        """`fitSpline()`, Selection.java:237-264."""
        roi = self.imp.roi                                        # :238
        if roi is None:                                           # :239
            _no_roi("Spline")                                     # :240
            return
        t = roi.type                                              # :241
        segmented = t in (roi_module.POLYGON, roi_module.POLYLINE)  # :242
        if not (segmented or t in (roi_module.FREEROI, roi_module.TRACED_ROI, roi_module.FREELINE)):  # :243
            IJ.error("Spline Fit", "Polygon or polyline selection required")  # :244
            return
        if roi.subtype == roi_decoder.SUBTYPE_ELLIPSE:            # :245
            return                                                # :246
        p = roi                                                   # :247
        undo.Undo.setup(undo.ROI, self.imp)                       # :248
        if not segmented and len(p.xs) > 3:                       # :249
            if p.sub_pixel_resolution():                          # :250
                p = self.trim_float_polygon(p, p.get_length(cal=None))  # :251
            else:
                p = self.trim_polygon(p, p.get_length(cal=None))  # :253
        options = macro.get_options()                             # :255
        ic = self.imp.get_canvas()
        mag = ic.get_magnification() if ic is not None else 1.0
        if options is not None and "straighten" in options:       # :256
            p.fit_spline_for_straightening()                      # :257
        elif options is not None and "remove" in options:         # :258
            p.remove_spline_fit()                                 # :259
        else:
            p.fit_spline(mag=mag)                                 # :261
        self.imp.draw()                                           # :262

    def interpolate(self):
        """`interpolate()`, Selection.java:266-327."""
        global smooth, adjust

        roi = self.imp.roi                                        # :267
        if roi is None:                                           # :268
            _no_roi("Interpolate")                                # :269
            return
        if roi.type == roi_module.POINT:                          # :270
            return                                                # :271
        if IJ.is_macro() and macro.get_options() is None:         # :272
            macro.set_options("interval=1")                       # :273
        gd = generic_dialog.GenericDialog("Interpolate")          # :274
        gd.add_numeric_field("Interval:", 1.0, 1, 4, "pixel")     # :275
        gd.add_checkbox("Smooth", False if IJ.is_macro() else smooth)  # :276
        gd.add_checkbox("Adjust interval to match", False if IJ.is_macro() else adjust)  # :277
        gd.show_dialog()                                          # :278
        if gd.was_canceled:                                       # :279
            return                                                # :280
        interval = gd.get_next_number()                           # :281
        smooth = gd.get_next_boolean()                            # :282
        undo.Undo.setup(undo.ROI, self.imp)                       # :283
        adjust = gd.get_next_boolean()                            # :284
        sign = -1 if adjust else 1                                # :285
        if roi.type == roi_module.COMPOSITE:                      # :287-303
            rois = shape_roi.get_rois(roi)                        # :287, :289
            if len(rois) > 1:
                new_shape_roi = None                              # :290
                for roi2 in rois:                                 # :291
                    fx, fy = roi2.get_interpolated_polygon(interval, smooth)  # :292
                    polygon = roi_module.polygon_roi_from_points(  # :293
                        fx, fy, roi_module.POLYGON, sub_pixel=True
                    )
                    if new_shape_roi is None:                     # :294
                        new_shape_roi = polygon                   # :295
                    else:                                         # :296-301
                        new_shape_roi = shape_roi.not_(polygon, new_shape_roi)  # :298-300
                new_roi = new_shape_roi                           # :303
            else:
                px, py, _ = shape_roi.get_float_polygon(roi, shape_roi.FLATNESS, False, False, True)
                poly_x, poly_y = roi_module._get_interpolated_polygon(px, py, sign * interval, False)
                new_roi = roi_module.polygon_roi_from_points(poly_x, poly_y, roi_module.FREEROI, sub_pixel=True)
        else:
            poly_x, poly_y = roi.get_interpolated_polygon(sign * interval, smooth)  # :305
            t = roi.type                                          # :306
            roi_type = roi_module.FREELINE if roi.is_line() else roi_module.FREEROI  # :307
            if t == roi_module.POLYGON and interval > 1.0:        # :308
                roi_type = roi_module.POLYGON                     # :309
            if t in (roi_module.RECTANGLE, roi_module.OVAL, roi_module.FREEROI) and interval >= 8.0:  # :310
                roi_type = roi_module.POLYGON                     # :311
            if t in (roi_module.LINE, roi_module.FREELINE) and interval >= 8.0:  # :312
                roi_type = roi_module.POLYLINE                    # :313
            if t == roi_module.POLYLINE and interval >= 8.0:      # :314
                roi_type = roi_module.POLYLINE                    # :315
            ic = self.imp.get_canvas()                            # :316
            if len(poly_x) <= 150 and ic is not None and ic.get_magnification() >= 12.0:  # :317
                roi_type = roi_module.POLYLINE if roi.is_line() else roi_module.POLYGON  # :318
            new_roi = roi_module.polygon_roi_from_points(         # :319
                poly_x, poly_y, roi_type, sub_pixel=True
            )
        if new_roi is not None:
            if roi.stroke_width > 0:                              # :321
                new_roi.set_stroke_width(roi.stroke_width)        # :322
            new_roi.stroke_color = roi.stroke_color               # :323
            new_roi.name = roi.name                               # :324
            _transfer_properties(roi, new_roi)                    # :325
        self.imp.set_roi(new_roi)                                 # :326

    def trim_polygon(self, roi, length: float):
        """`trimPolygon(PolygonRoi, double)`, Selection.java:338-376."""
        rx, ry, _, _ = roi.bounds_rect()
        x = [int(v - rx) for v in roi.xs]                         # :339
        y = [int(v - ry) for v in roi.ys]                         # :340
        n = len(x)                                                # :341
        x = _smooth_int(x, n)                                     # :342
        y = _smooth_int(y, n)                                     # :343
        curvature = _get_curvature_int(x, y, n)                   # :344
        threshold = _rodbard(length)                              # :346
        distance = math.hypot(x[1] - x[0], y[1] - y[0])           # :348
        out_x = [x[0] + rx]                                       # :349
        out_y = [y[0] + ry]
        x2 = y2 = 0
        for i in range(1, n - 1):                                 # :352
            x1, y1, x2, y2 = x[i], y[i], x[i + 1], y[i + 1]
            distance += math.hypot(x2 - x1, y2 - y1) + 1.0        # :354
            distance += curvature[i] * 2.0                        # :355
            if distance >= threshold:                             # :356
                out_x.append(x2 + rx)                             # :357
                out_y.append(y2 + ry)                             # :358
                distance = 0.0                                    # :360
        roi_type = roi_module.POLYLINE if roi.type == roi_module.FREELINE else roi_module.POLYGON  # :363
        if roi_type == roi_module.POLYLINE and distance > 0.0:    # :364
            out_x.append(x2 + rx)                                 # :365
            out_y.append(y2 + ry)                                 # :366
        p = roi_module.polygon_roi_from_points(out_x, out_y, roi_type, sub_pixel=False)  # :369
        if roi.stroke_width > 0:                                  # :370
            p.set_stroke_width(roi.stroke_width)                  # :371
        p.stroke_color = roi.stroke_color                         # :372
        p.name = roi.name                                         # :373
        self.imp.set_roi(p)                                       # :374
        return p                                                  # :375

    def trim_float_polygon(self, roi, length: float):
        """`trimFloatPolygon(PolygonRoi, double)`, Selection.java:459-497."""
        xs, ys = roi.float_polygon()                              # :460-462
        n = len(xs)                                               # :463
        x = _smooth_float(xs, n)                                  # :464
        y = _smooth_float(ys, n)                                  # :465
        curvature = _get_curvature_float(x, y, n)                 # :466
        threshold = _rodbard(length)                              # :467
        distance = math.hypot(x[1] - x[0], y[1] - y[0])           # :469
        out_x = [x[0]]                                            # :470
        out_y = [y[0]]
        x2 = y2 = 0.0
        for i in range(1, n - 1):                                 # :472
            x1, y1, x2, y2 = x[i], y[i], x[i + 1], y[i + 1]
            distance += math.hypot(x2 - x1, y2 - y1) + 1.0        # :474
            distance += curvature[i] * 2.0                        # :475
            if distance >= threshold:                             # :476
                out_x.append(shape_roi.f32(x2))                   # :477
                out_y.append(shape_roi.f32(y2))                   # :478
                distance = 0.0                                    # :480
        roi_type = roi_module.POLYLINE if roi.type == roi_module.FREELINE else roi_module.POLYGON  # :483
        if roi_type == roi_module.POLYLINE and distance > 0.0:    # :484
            out_x.append(shape_roi.f32(x2))                       # :485
            out_y.append(shape_roi.f32(y2))                       # :486
        p = roi_module.polygon_roi_from_points(out_x, out_y, roi_type, sub_pixel=True)  # :489
        if roi.stroke_width > 0:                                  # :490
            p.set_stroke_width(roi.stroke_width)                  # :491
        p.stroke_color = roi.stroke_color                         # :492
        p.name = roi.name                                         # :494
        self.imp.set_roi(p)                                       # :495
        return p                                                  # :496

    def create_ellipse(self, imp):
        """`createEllipse(ImagePlus)`, Selection.java:519-543 — fit a 72-point `EllipseRoi`."""
        if not imp.ok_to_delete_roi():                            # :520
            return
        IJ.show_status("Fitting ellipse")                         # :521
        roi = imp.roi                                             # :522
        if roi is None:                                           # :523
            _no_roi("Fit Ellipse")                                # :524
            return
        if roi.is_line():                                         # :525
            IJ.error("Fit Ellipse", '"Fit Ellipse" does not work with line selections')  # :526
            return
        plane = imp.processor()                                   # :527
        mask = roi_module.get_mask(roi)                           # :528
        stats = image_statistics.get_statistics(                  # :529-530
            plane,
            image_statistics.CENTROID | image_statistics.ELLIPSE,
            None,
            rect=(roi.x, roi.y, roi.width, roi.height),
            mask=mask,
        )
        dx = stats.major * math.cos(stats.angle / 180.0 * math.pi) / 2.0   # :531
        dy = -stats.major * math.sin(stats.angle / 180.0 * math.pi) / 2.0  # :532
        x1 = stats.x_centroid - dx                                # :533
        y1 = stats.y_centroid - dy                                # :534
        x2 = stats.x_centroid + dx                                # :535
        y2 = stats.y_centroid + dy                                # :536
        aspect_ratio = (stats.minor / stats.major) if stats.major != 0.0 else 0.0  # :537
        undo.Undo.setup(undo.ROI, imp)                            # :538
        imp.delete_roi()                                          # :539
        roi2 = _make_ellipse_roi(x1, y1, x2, y2, aspect_ratio)    # :540
        _transfer_properties(roi, roi2)                           # :541
        imp.set_roi(roi2)                                         # :542

    def convex_hull(self, imp):
        """`convexHull(ImagePlus)`, Selection.java:545-560 — convex hull `PolygonRoi`."""
        if not imp.ok_to_delete_roi():                            # :547
            return
        roi = imp.roi                                             # :548
        if roi is None:                                           # :549
            IJ.error("Convex Hull", "Selection required")
            return
        if roi.type == roi_module.LINE:                           # :550
            IJ.error("Convex Hull", "Area selection, point selection, or segmented or free line required")
            return
        hull = roi.get_float_convex_hull()                        # :551
        if hull is not None and len(hull[0]) > 0:                 # :552
            xs, ys = hull
            bx = min(xs)
            by = min(ys)
            bw = max(xs) - bx
            bh = max(ys) - by
            ix, iy, iw, ih = roi_module.int_bounds(bx, by, bw, bh, False)
            undo.Undo.setup(undo.ROI, imp)                        # :553
            imp.delete_roi()                                      # :554
            roi2 = roi_module.Roi(                                # :555
                ix, iy, iw, ih,
                type=roi_module.POLYGON,
                xs=xs,
                ys=ys,
                sub_pixel=True,
                bounds=(bx, by, bw, bh),
            )
            _transfer_properties(roi, roi2)                       # :556
            imp.set_roi(roi2)                                     # :557

    def create_mask(self, imp):
        """`createMask(ImagePlus)`, Selection.java:584-626 — 8-bit `"Mask"` image from ROI/overlay/threshold."""
        roi = imp.roi                                             # :585
        save_inverting_lut = prefs.bit(prefs.USE_INVERTING_LUT_BIT)  # :586
        _write_use_inverting_lut(False)                           # :587
        try:
            is_threshold = imp.min_threshold != image_plus.NO_THRESHOLD
            select_all = (                                        # :588-589
                roi is not None
                and roi.type == roi_module.RECTANGLE
                and roi.width == imp.width
                and roi.height == imp.height
                and is_threshold
            )
            ovl = getattr(imp, "overlay", None)
            has_overlay = bool(ovl) and not is_threshold          # :590
            if not has_overlay and (roi is None or select_all):   # :591-595
                return self.create_mask_from_threshold(imp)
            if roi is None and not ovl:                           # :596-599
                IJ.error("Create Mask", "Selection, overlay or threshold required")
                return
            arr = np.zeros((imp.height, imp.width), dtype=np.uint8)
            plane = image_processor.Plane(arr, image_processor.GRAY8)
            drew_any = False
            if roi is not None:                                   # ImagePlus.createRoiMask
                plane, drew_any = _fill_roi_on_mask(plane, roi)
            elif ovl:
                for ov_roi in ovl:
                    plane, drew = _fill_roi_on_mask(plane, ov_roi)
                    drew_any = drew_any or drew
            if not drew_any:
                IJ.error("Create Mask", "Selection, overlay or threshold required")
                return
            existing = WindowManager.get_image_by_title("Mask")   # :605
            if existing is not None and existing.bit_depth() == 8:  # :608-611
                merged = image_processor.copy_bits(
                    existing.processor(), plane, 0, 0, blitter.OR
                )
                existing.processor().pixels[...] = merged.pixels
                existing.update_and_draw()
            else:
                mask_imp = image_plus.ImagePlus.from_array("Mask", plane.pixels)  # :612
                if not prefs.black_background():                  # :601-602
                    inverted = image_processor.invert_lut(mask_imp.luts[0])
                    mask_imp.luts[0] = inverted
                    mask_imp.color_model = inverted
                mask_imp.set_threshold(                           # :603
                    255.0, 255.0, image_processor.NO_LUT_UPDATE
                )
                _copy_scaled_calibration(imp, mask_imp)           # :616-621
                mask_imp.show()                                   # :622
        finally:
            _write_use_inverting_lut(save_inverting_lut)          # :624

    def create_mask_from_threshold(self, imp):
        """`createMaskFromThreshold(ImagePlus)`, Selection.java:628-648 — 8-bit `"mask"` from threshold."""
        if imp.min_threshold == image_plus.NO_THRESHOLD:          # :630
            IJ.error("Create Mask", "Area selection, overlay or thresholded image required")  # :631
            return
        save_inverting_lut = prefs.bit(prefs.USE_INVERTING_LUT_BIT)
        _write_use_inverting_lut(False)
        try:
            mask_imp = _create_threshold_mask(imp)                # :633
            _copy_scaled_calibration(imp, mask_imp)               # :637-642
            mask_imp.show()                                       # :644
        finally:
            _write_use_inverting_lut(save_inverting_lut)

    def invert(self, imp):
        """`invert(ImagePlus)`, Selection.java:674-683 — invert an area selection."""
        roi = imp.roi                                             # :675
        if roi is None:                                           # :676
            _no_roi("Inverse")                                    # deviates from :677 run("all") per Make Inverse contract
            return
        if not roi.is_area():                                     # :678
            IJ.error("Inverse", "Area selection required")        # :679
            return
        roi2 = roi.get_inverse(imp)                               # :680
        undo.Undo.setup(undo.ROI, imp)                            # :681
        _transfer_properties(roi, roi2)                           # :682
        imp.set_roi(roi2)                                         # :683

    def add_to_roi_manager(self, imp):
        """`addToRoiManager(ImagePlus)`, Selection.java:749-802 — open ROI Manager if needed and add ROI."""
        frame = WindowManager.get_frame(roi_manager.WINDOW_TITLE)  # :752
        rm = getattr(frame, "manager", None) if frame is not None else None
        if rm is None:
            rm = roi_manager.get_instance()
        if rm is None:                                            # :753-754
            from pyfiji.ij1 import executer
            executer.run("ROI Manager...")
            frame = WindowManager.get_frame(roi_manager.WINDOW_TITLE)
            rm = getattr(frame, "manager", None) if frame is not None else None
            if rm is None:
                rm = roi_manager.get_instance()
        if rm is None:                                            # :759-761
            IJ.error("ROI Manager not found")
            return
        if imp is None:                                           # :762
            return
        if imp.roi is None:                                       # :763-764
            return
        rm.run_command("add")                                     # :799

    def create_selection_from_mask(self, imp):
        """`createSelectionFromMask`, Selection.java:650-672 — **the row.**

            ImageProcessor ip = imp.getProcessor();
            if (ip.isThreshold()) { IJ.runPlugIn("…ThresholdToSelection", ""); return; }
            if (!ip.isBinary()) { IJ.error("Create Selection", …); return; }
            int threshold = ip.isInvertedLut()?255:0;
            if (Prefs.blackBackground) threshold = (threshold==255)?0:255;
            ip.setThreshold(threshold, threshold, ImageProcessor.NO_LUT_UPDATE);
            if (!IJ.isMacro()) IJ.log("Create Selection: threshold not set; assumed to be "…);
            IJ.runPlugIn("ij.plugin.filter.ThresholdToSelection", "");

        **The log line at `:669-670` is suppressed under a macro and the drive that measured
        this row is one** — `command_effects.js` runs every label with `macroRunning` set — so
        a cell for arm 3 would record no log either way. Said here because the committed cell
        records arm 1 and a reader could otherwise take the `log=` column's silence for
        evidence about this statement.

        `ip.isThreshold()` is `getMinThreshold() != NO_THRESHOLD` (`ImageProcessor.java:804`),
        which ADR 0007 keeps on the `ImagePlus`; `ip.isBinary()` is `false` on the base
        processor and overridden by `ByteProcessor` to mean *"two values, 0 and 255"*
        (`ByteProcessor.java:1142`), so a 16-bit unthresholded image takes arm 2 — which is
        what the 16-bit specimen would do if its threshold were cleared.
        """
        plane = imp.processor()                               # :651
        if imp.min_threshold != image_plus.NO_THRESHOLD:          # :652, ip.isThreshold()
            return _threshold_to_selection(imp)                   # :653-654
        if not image_processor.is_binary(plane):                  # :656
            IJ.error("Create Selection", NOT_A_MASK)              # :657-661
            return                                                # :662
        threshold = 255 if rank_filters.is_inverted_lut(plane) else 0           # :664
        if prefs.black_background():                              # :665
            threshold = 0 if threshold == 255 else 255            # :666
        # `:667`'s `ip.setThreshold(threshold, threshold, NO_LUT_UPDATE)` and `:671`'s read of
        # it are one statement here; the module docstring's ADR 0007 section is why.
        if not IJ.is_macro():                                     # :668
            IJ.log(f"Create Selection: threshold not set; assumed to be "
                   f"{threshold}-{threshold}")                    # :669-670
        return _threshold_to_selection(imp, threshold, threshold)     # :671

    def line_to_area(self, imp):
        """`lineToArea(ImagePlus)`, Selection.java:685-698."""
        roi = imp.roi                                             # :686
        if roi is None or not roi.is_line():                      # :687
            IJ.error("Line to Area", "Line selection required")   # :688
            return
        undo.Undo.setup(undo.ROI, imp)                            # :689
        roi2 = roi_module.convert_line_to_area(roi)               # :690, :696-698
        imp.set_roi(roi2)                                         # :691
        roi_module.set_previous_roi(roi)                          # :692

    def area_to_line(self, imp):
        """`areaToLine(ImagePlus)`, Selection.java:700-731."""
        roi = imp.roi                                             # :701
        if roi is None or not roi.is_area():                      # :702
            IJ.error("Area to Line", "Area selection required")   # :703
            return
        undo.Undo.setup(undo.ROI, imp)                            # :706
        type1 = roi.type                                          # :711
        if type1 == roi_module.COMPOSITE:                         # :712
            IJ.error("Area to Line", "Composite selections cannot be converted to lines.")  # :713
            return
        px, py = roi.polygon()                                    # :707
        fp = roi.float_polygon() if roi.sub_pixel_resolution() else None  # :708
        if fp is None and type1 == roi_module.TRACED_ROI:         # :716
            w, h = imp.width, imp.height
            px = [w - 1 if v >= w else v for v in px]             # :718
            py = [h - 1 if v >= h else v for v in py]             # :719
        type2 = roi_module.POLYLINE                               # :722
        if type1 in (roi_module.OVAL, roi_module.FREEROI, roi_module.TRACED_ROI) or roi.is_spline_fit():  # :723-724
            type2 = roi_module.FREELINE                           # :725
        if fp is None:                                            # :726
            roi2 = roi_module.polygon_roi_from_points(px, py, type2, sub_pixel=False)
        else:
            roi2 = roi_module.polygon_roi_from_points(fp[0], fp[1], type2, sub_pixel=True)
        _transfer_properties(roi, roi2)                           # :727
        bx, by, _, _ = roi.float_bounds()                         # :728
        roi2.set_location_double(bx - 0.5, by - 0.5)              # :729
        imp.set_roi(roi2)                                         # :730

    def to_bounding_box(self, imp):
        """`toBoundingBox(ImagePlus)`, Selection.java:733-747."""
        roi = imp.roi                                             # :734
        if roi is None:                                           # :735
            _no_roi("To Bounding Box")                            # :736
            return
        if not imp.ok_to_delete_roi():                            # :739
            return
        undo.Undo.setup(undo.ROI, imp)                            # :741
        rx, ry, rw, rh = roi.bounds_rect()                        # :742
        imp.delete_roi()                                          # :743
        roi2 = roi_module.Roi(rx, ry, rw, rh)                     # :744
        _transfer_properties(roi, roi2)                           # :745
        imp.set_roi(roi2)                                         # :746

    def set_properties(self, title: str, imp) -> bool:
        """`setProperties(String, ImagePlus)`, Selection.java:806-873."""
        if imp is None:                                           # :807
            return False
        roi = imp.roi                                             # :808
        if roi is not None and roi.type == roi_module.POINT and toolbar.MULTI_POINT_MODE and IJ.alt_key_down():  # :809
            _display_point_counts(imp, roi)                       # :810
            return True                                           # :811
        if roi is None:                                           # :816
            IJ.error("This command requires a selection.")        # :817
            return False
        rp = roi_properties.RoiProperties(title, imp, roi)        # :827
        return rp.show_dialog()                                   # :828, :872

    def make_band(self, imp):
        """`makeBand(ImagePlus)`, Selection.java:879-956."""
        global band_size

        roi = imp.roi                                             # :880
        if roi is None:                                           # :881
            _no_roi("Make Band")                                  # :882
            return
        roi_orig = roi                                            # :885
        if not roi.is_area():                                     # :886
            IJ.error("Make Band", "Area selection required")      # :887
            return
        cal = imp.calibration                                     # :890
        pixels = float(band_size)                                 # :891
        size = pixels * cal.pixel_width                           # :892
        decimal_places = 0 if int(size) == size else 2            # :893-895
        gd = generic_dialog.GenericDialog("Make Band")            # :896
        gd.add_numeric_field("Band Size:", size, decimal_places, 4, cal.get_units())  # :897
        gd.show_dialog()                                          # :898
        if gd.was_canceled:                                       # :899
            return
        size = gd.get_next_number()                               # :901
        if math.isnan(size):                                      # :902
            IJ.error("Make Band", "invalid number")               # :903
            return
        n = java_round_to_int(size / cal.pixel_width)             # :906
        if n > 255:                                               # :907
            IJ.error("Make Band", "Cannot make bands wider that 255 pixels")  # :908
            return
        width = imp.width                                         # :911
        height = imp.height                                       # :912
        rx, ry, rw, rh = roi.bounds_rect()                        # :913
        ip_mask = roi_module.get_mask(roi)                        # :914
        if ip_mask is None:                                       # :915
            ip_mask = np.full((max(rh, 0), max(rw, 0)), 255, dtype=np.uint8)  # :916-917
        mask_arr = np.zeros((height, width), dtype=np.uint8)      # :919
        x0 = max(rx, 0)
        y0 = max(ry, 0)
        x1 = min(rx + rw, width)
        y1 = min(ry + rh, height)
        if x1 > x0 and y1 > y0:                                   # :920, mask.insert(ip, r.x, r.y)
            mask_arr[y0:y1, x0:x1] = ip_mask[(y0 - ry):(y1 - ry), (x0 - rx):(x1 - rx)]
        edm_imp = image_plus.ImagePlus.from_array("mask", mask_arr)  # :921
        save_bb = prefs.black_background()                        # :922
        prefs.set_black_background(False)                         # :923
        save_type = edm.get_output_type()                         # :924
        edm.set_output_type(edm.BYTE_OVERWRITE)                   # :925
        try:
            edm_filter = edm.EDM()                                # :926
            edm_filter.setup("", edm_imp)
            edm_plane = edm_filter.run(edm_imp.processor())
        finally:
            edm.set_output_type(save_type)                        # :927
            prefs.set_black_background(save_bb)                   # :928
        edm_arr = np.asarray(edm_plane.pixels)                    # :929
        xx = -1                                                   # :931
        yy = -1
        for y in range(max(ry, 0), min(ry + rh, height)):         # :932
            for x in range(max(rx, 0), min(rx + rw, width)):      # :933
                if int(edm_arr[y, x]) < n:                        # :934
                    xx, yy = x, y                                 # :935
                    break
            if xx >= 0 or yy >= 0:                                # :939
                break
        if xx < 0 or yy < 0 or n < 0:                             # :942-943
            IJ.error("Make Band", "Unable to make band")
            return
        w_tracer = wand.Wand(edm_arr)                             # :942, IJ.doWand
        w_tracer.auto_outline(xx, yy, 0, n)
        if w_tracer.npoints <= 0:                                 # :943
            IJ.error("Make Band", "Unable to make band")          # :944
            return
        outer_xs = w_tracer.xpoints[:w_tracer.npoints]
        outer_ys = w_tracer.ypoints[:w_tracer.npoints]
        roi2 = _band_subtraction_shape(outer_xs, outer_ys, roi)   # :947-951
        undo.Undo.setup(undo.ROI, imp)                            # :952
        _transfer_properties(roi_orig, roi2)                      # :953
        imp.set_roi(roi2)                                         # :954
        band_size = n                                             # :955

    def fit_rectangle(self, imp):
        """`fitRectangle(ImagePlus)`, Selection.java:965-1067."""
        if not imp.ok_to_delete_roi():                            # :966
            return
        start_time = time.monotonic()                             # :967
        roi = imp.roi                                             # :968
        if roi is None:                                           # :969
            _no_roi("Fit Rectangle")                              # :970
            return
        if roi.type == roi_module.LINE or roi.is_drawing_tool():  # :971
            IJ.error(                                             # :972
                "Fit Rectangle",
                "Area selection, point selection, or segmented or free line required",
            )
            return
        if not roi.is_area():                                     # :973
            px, py = roi.float_polygon()                          # :975
            n = len(px)                                           # :976
            if n < 3:                                             # :977
                IJ.error("Fit Rectangle", "At least three points are required")  # :978
                return
            colinear = True                                       # :981
            for i in range(2, n):                                 # :982
                prod = (px[i] - px[0]) * (py[i] - py[0]) - (px[i] - px[1]) * (py[i] - py[1])
                if prod != 0.0:                                   # :984
                    colinear = False
            if colinear:                                          # :986
                IJ.error("Fit Rectangle", "Points are colinear")  # :987
                return
        hull = roi.get_float_convex_hull()                        # :989
        if hull is not None and len(hull[0]) > 0:                 # :990
            xp, yp = hull                                         # :992-993
            np_pts = len(xp)                                      # :991
            _, _, rw, rh = roi.bounds_rect()                      # :994
            min_area = 2.0 * rw * rh                              # :995
            if min_area <= 0.0:
                min_area = float("inf")
            min_fd = 0.0                                          # :996
            imin = i2min = jmin = -1                              # :997-999
            min_hmin = min_hmax = 0.0                             # :1000-1001
            for i in range(np_pts):                               # :1002
                max_ld = 0.0                                      # :1003
                imax = i2max = jmax = -1                          # :1004-1006
                i2 = 0 if i == np_pts - 1 else i + 1              # :1007-1008
                edge_len = math.hypot(xp[i2] - xp[i], yp[i2] - yp[i])
                if edge_len == 0.0:
                    continue
                for j in range(np_pts):                           # :1009
                    d = abs((xp[i2] - xp[i]) * (yp[j] - yp[i]) - (xp[j] - xp[i]) * (yp[i2] - yp[i])) / edge_len  # :1011
                    if max_ld < d:                                # :1012
                        max_ld = d
                        imax, jmax, i2max = i, j, i2
                hmin = hmax = 0.0                                 # :1019-1020
                for k in range(np_pts):                           # :1021
                    hd = ((xp[i2max] - xp[imax]) * (xp[k] - xp[imax]) + (yp[k] - yp[imax]) * (yp[i2max] - yp[imax])) / edge_len  # :1023
                    hmin = min(hmin, hd)                          # :1024
                    hmax = max(hmax, hd)                          # :1025
                area = max_ld * (hmax - hmin)                     # :1027
                if min_area > area:                               # :1028
                    min_area = area
                    min_fd = max_ld
                    min_hmin, min_hmax = hmin, hmax
                    imin, i2min, jmin = imax, i2max, jmax
            elen_min = math.hypot(xp[i2min] - xp[imin], yp[i2min] - yp[imin])
            pd = ((xp[i2min] - xp[imin]) * (yp[jmin] - yp[imin]) - (xp[jmin] - xp[imin]) * (yp[i2min] - yp[imin])) / elen_min  # :1039
            pair_angle = math.atan2(yp[i2min] - yp[imin], xp[i2min] - xp[imin])  # :1040
            min_angle = pair_angle + math.pi / 2.0                # :1041
            xm = xp[imin] + math.cos(pair_angle) * (min_hmax + min_hmin) / 2.0 + math.cos(min_angle) * pd / 2.0  # :1044
            ym = yp[imin] + math.sin(pair_angle) * (min_hmax + min_hmin) / 2.0 + math.sin(min_angle) * pd / 2.0  # :1045
            hm = min_hmax - min_hmin                              # :1046
            if min_fd > abs(hm):                                  # :1048
                pair_angle -= math.pi / 2.0                       # :1049
                min_fd = abs(hm)                                  # :1050
                hm = pd                                           # :1051
            if pair_angle * hm > 0.0:                             # :1054
                hm = -hm
            x1 = xm + math.cos(pair_angle) * hm / 2.0             # :1056
            y1 = ym + math.sin(pair_angle) * hm / 2.0             # :1057
            x2 = xm - math.cos(pair_angle) * hm / 2.0             # :1058
            y2 = ym - math.sin(pair_angle) * hm / 2.0             # :1059
            undo.Undo.setup(undo.ROI, imp)                        # :1060
            imp.delete_roi()                                      # :1061
            roi2 = roi_module.make_rotated_rect_roi(x1, y1, x2, y2, min_fd)  # :1062
            _transfer_properties(roi, roi2)                       # :1063
            imp.set_roi(roi2)                                     # :1064
            IJ.show_time(imp, start_time, "Fit Rectangle ", 1)    # :1065

    def translate(self, imp):
        """`translate(ImagePlus)`, Selection.java:1069-1100."""
        global translate_x, translate_y

        if not imp.ok_to_delete_roi():                            # :1070
            return
        roi = imp.roi                                             # :1072
        options = macro.get_options()                             # :1073
        if options is not None and "interpolation=" in options:   # :1074
            from pyfiji.ij1 import executer
            executer.run_with_options("Translate...", options, imp)  # :1075
            return                                                # :1076
        if roi is None:                                           # :1078
            _no_roi("Translate")                                  # :1079
            return
        dx = translate_x                                          # :1082
        dy = translate_y                                          # :1083
        gd = generic_dialog.GenericDialog("Translate")            # :1084
        gd.add_numeric_field("X offset (pixels): ", dx, 0)        # :1085
        gd.add_numeric_field("Y offset (pixels): ", dy, 0)        # :1086
        gd.show_dialog()                                          # :1087
        if gd.was_canceled:                                       # :1088
            return
        dx = gd.get_next_number()                                 # :1090
        dy = gd.get_next_number()                                 # :1091
        rx, ry, _, _ = roi.float_bounds()                         # :1092
        roi.set_location_double(rx + dx, ry + dy)                 # :1093
        if imp is not None:                                       # :1094
            imp.draw()                                            # :1095
        if options is None:                                       # :1096
            translate_x = dx                                      # :1097
            translate_y = dy                                      # :1098


def _threshold_to_selection(imp, min_threshold=None, max_threshold=None):
    """`IJ.runPlugIn("ij.plugin.filter.ThresholdToSelection", "")`, Selection.java:653 and :671.

    `IJ.runPlugIn(String, String)` loads the class, calls `setup(arg, imp)` through
    `PlugInFilterRunner` and then `run(ip)`; `ij1/threshold_to_selection.py`'s NOT TRANSCRIBED
    list says which of the runner's arithmetic is skipped and why none of it changes this row.
    The two call sites differ only in where the threshold comes from — the image's own on
    `:653`, the one `:667` just assumed on `:671` — which is the pair of statements ADR 0007
    collapses into an argument.
    """
    tts = threshold_to_selection.ThresholdToSelection()
    tts.setup("", imp)                                            # PlugInFilterRunner
    if min_threshold is None:
        tts.run(imp.processor())                                  # ThresholdToSelection:27-30
        return
    # Arm 3's assumed threshold, which ij1 writes to the processor at `:667` and reads back
    # here. `ThresholdToSelection.run`'s two statements, with the pair passed instead.
    tts.show_status = True                                        # ThresholdToSelection:28
    roi = tts.convert(imp.processor(), min_threshold, max_threshold)
    if roi is None:
        imp.delete_roi()
    else:
        imp.roi = roi


def _no_roi(command: str) -> None:
    """`noRoi(String)`, Selection.java:1102-1104."""
    IJ.error(command, "This command requires a selection")


def _transfer_properties(roi1, roi2) -> None:
    """`transferProperties(Roi, Roi)`, Selection.java:329-336."""
    if roi1 is None or roi2 is None:
        return
    roi2.stroke_color = roi1.stroke_color
    if roi1.stroke_width > 0:
        roi2.set_stroke_width(roi1.stroke_width)


def _make_ellipse_roi(x1: float, y1: float, x2: float, y2: float, aspect_ratio: float):
    """`new EllipseRoi(x1, y1, x2, y2, aspectRatio)`, EllipseRoi.java:26-85."""
    n = 72
    center_x = (x1 + x2) / 2.0
    center_y = (y1 + y2) / 2.0
    dx = x2 - x1
    dy = y2 - y1
    major_half = math.hypot(dx, dy) / 2.0
    minor_half = major_half * aspect_ratio
    phi = math.atan2(dy, dx)
    cos_phi = math.cos(phi)
    sin_phi = math.sin(phi)
    xs = []
    ys = []
    for i in range(n):
        theta = i * 2.0 * math.pi / n
        xr = major_half * math.cos(theta)
        yr = minor_half * math.sin(theta)
        xs.append(center_x + xr * cos_phi - yr * sin_phi)
        ys.append(center_y + xr * sin_phi + yr * cos_phi)
    # EllipseRoi inherits FloatPolygon.calculateBounds() via PolygonRoi(x, y, n, FREEROI).
    ix = math.floor(min(xs))
    iy = math.floor(min(ys))
    iw = int(max(xs) - ix + 0.5)
    ih = int(max(ys) - iy + 0.5)
    return roi_module.Roi(
        ix, iy, iw, ih,
        type=roi_module.FREEROI,
        xs=tuple(xs),
        ys=tuple(ys),
        sub_pixel=True,
        bounds=None,
        subtype=roi_decoder.SUBTYPE_ELLIPSE,
    )


def _fill_roi_on_mask(plane: image_processor.Plane, r) -> tuple[image_processor.Plane, bool]:
    """Fill an area ROI or draw a line/point ROI onto an 8-bit mask plane with 255."""
    if r is None:
        return plane, False
    if r.is_area():
        mask = roi_module.get_mask(r)
        plane = image_processor.fill(plane, (r.x, r.y, r.width, r.height), 255.0, mask)
        return plane, True
    if r.is_line() or r.type == roi_module.POINT:
        lw = max(1, int(round(r.stroke_width))) if r.stroke_width > 0 else 1
        plane = roi_module.draw_pixels(plane, r, 255.0, line_width=lw)
        return plane, True
    return plane, False


def _copy_scaled_calibration(src_imp, dst_imp) -> None:
    """Copy scaled spatial calibration (pixel width/height and unit) onto mask image."""
    cal = getattr(src_imp, "calibration", None)
    if cal is not None and cal.scaled():
        dst_cal = dst_imp.calibration
        dst_cal.pixel_width = cal.pixel_width
        dst_cal.pixel_height = cal.pixel_height
        dst_cal.set_unit(cal.unit)


def _write_use_inverting_lut(value: bool) -> None:
    """`Prefs.useInvertingLut = value` via packed `prefs.OPTIONS` bit 11."""
    mask = prefs.USE_INVERTING_LUT_BIT.mask
    word = prefs.get(prefs.OPTIONS)
    prefs.set(prefs.OPTIONS, (word | mask) if value else (word & ~mask))


def _display_point_counts(imp, roi) -> None:
    """`PointRoi.displayCounts()`, PointRoi.java:763-831."""
    from pyfiji.ij1 import results_table

    first_col_hdr = "Slice"                                       # :765
    rt = results_table.ResultsTable()                             # :766
    row = 0                                                       # :767
    n_points = len(roi.xs)
    n_ctrs = max(roi.n_point_counters, 1)
    if roi.point_counters is not None:
        n_ctrs = max(n_ctrs, max(roi.point_counters, default=0) + 1)
    if imp is not None and imp.stack_size() > 1 and roi.point_positions is not None:  # :768
        n_channels = 1
        n_slices = 1
        n_frames = 1
        is_hyperstack = True                                      # :772
        if imp.composite or imp.is_hyperstack():                  # :773
            n_channels = imp.n_channels                           # :774
            n_slices = imp.n_slices                               # :775
            n_frames = imp.n_frames                               # :776
            n_dims = 2 + (1 if n_channels > 1 else 0) + (1 if n_slices > 1 else 0) + (1 if n_frames > 1 else 0)
            if n_dims == 3:                                       # :781-784
                is_hyperstack = False
                if n_channels > 1:
                    first_col_hdr = "Channel"
            else:                                                 # :785-786
                first_col_hdr = "Image"
        pos_pos = [p for p in roi.point_positions if p > 0]
        if pos_pos:
            first_slice = min(pos_pos)                            # :788-794
            last_slice = max(pos_pos)                             # :795-801
            for slc in range(first_slice, last_slice + 1):        # :803
                rt.set_value(first_col_hdr, row, slc)             # :804
                if is_hyperstack:                                 # :805
                    c_idx, z_idx, t_idx = imp.position_from_index(slc)  # :806
                    if n_channels > 1:                            # :807-808
                        rt.set_value("Channel", row, c_idx)
                    if n_slices > 1:                              # :809-810
                        rt.set_value("Slice", row, z_idx)
                    if n_frames > 1:                              # :811-812
                        rt.set_value("Frame", row, t_idx)
                for ctr in range(n_ctrs):                         # :814
                    cnt = 0
                    for i in range(n_points):                     # :816
                        c_i = roi.point_counters[i] if roi.point_counters is not None else 0
                        if slc == roi.point_positions[i] and ctr == c_i:  # :817
                            cnt += 1
                    rt.set_value(f"Ctr {ctr}", row, cnt)          # :820
                row += 1                                          # :822
    rt.set_value(first_col_hdr, row, "Total")                     # :826
    for i in range(n_ctrs):                                       # :827
        if i == 0 and roi.point_counters is None:
            cnt = n_points
        else:
            cnt = sum(1 for c in (roi.point_counters or ()) if c == i)
        rt.set_value(f"Ctr {i}", row, cnt)                        # :828
    title = imp.title if imp is not None else ""
    rt.show(f"Counts_{title}")                                    # :829, :847-849


def _create_threshold_mask(imp):
    """`ImagePlus.createThresholdMask()`, ImagePlus.java:1069-1073 / `Thresholder.createMask`, Thresholder.java:423-430."""
    t1 = imp.min_threshold
    t2 = imp.max_threshold
    plane = imp.processor()
    data = np.asarray(plane.pixels)
    if plane.image_type == image_plus.COLOR_RGB or (data.ndim == 3 and data.shape[2] >= 3):
        raise ValueError("Non-RGB image requires")                 # Thresholder.java:425-426
    mask_arr = np.where((data >= t1) & (data <= t2), np.uint8(255), np.uint8(0))
    mask_imp = image_plus.ImagePlus.from_array("mask", mask_arr)
    if not prefs.black_background():
        inverted = image_processor.invert_lut(mask_imp.luts[0])
        mask_imp.luts[0] = inverted
        mask_imp.color_model = inverted
    mask_imp.set_threshold(255.0, 255.0, image_processor.NO_LUT_UPDATE)
    return mask_imp


def _is_smaller(imp, r) -> bool:
    """`ImagePlus.isSmaller(Roi)`, ImagePlus.java:2285-2291."""
    mask = roi_module.get_mask(r)                                 # :2286
    if mask is None:                                              # :2287
        return False
    return int(np.count_nonzero(np.asarray(mask) == 255)) <= imp.width * imp.height  # :2288-2290


def _jdiv(numerator: float, denominator: float) -> float:
    if denominator != 0.0:
        return numerator / denominator
    if numerator == 0.0 or numerator != numerator:
        return float("nan")
    return float("inf") if numerator > 0.0 else float("-inf")


def _make_oval(imp, x: int, y: int, width: int, height: int) -> None:
    """`IJ.makeOval(int, int, int, int)`, IJ.java:1320-1327."""
    if width <= 0 or height < 0:                                  # :1321
        imp.delete_roi()                                          # :1322
    else:
        imp.set_roi(roi_module.Roi(x, y, width, height, type=roi_module.OVAL))  # :1325


def _rodbard(x: float) -> float:
    """`Selection.rodbard(double)`, Selection.java:378-389."""
    ex = 5.0 if x == 0.0 else math.exp(math.log(x / 700.0) * 0.88)  # :382-385
    y = (3.9 - 44.0) / (1.0 + ex)                                 # :386-387
    return y + 44.0                                               # :388


def _smooth_int(a: list[int], n: int) -> list[int]:
    """`Selection.smooth(int[], int)`, Selection.java:395-415."""
    if n < 3:                                                     # :399
        return list(a)
    out = [0.0] * n                                               # :396
    out[0] = float(a[0])                                          # :402
    out[n - 1] = float(a[n - 1])                                  # :403
    for i in range(1, n - 1):                                     # :405
        out[i] = (a[i - 1] + a[i] + a[i + 1]) / 3.0               # :406-410
    return [java_round_to_int(v) for v in out]                    # :412-413


def _smooth_float(a: list[float], n: int) -> list[float]:
    """`Selection.smooth(float[], int)`, Selection.java:421-437."""
    if n < 3:                                                     # :425
        return list(a)
    out = [0.0] * n                                               # :422
    out[0] = shape_roi.f32(a[0])                                  # :428
    out[n - 1] = shape_roi.f32(a[n - 1])                          # :429
    for i in range(1, n - 1):                                     # :430
        out[i] = shape_roi.f32((a[i - 1] + a[i] + a[i + 1]) / 3.0)  # :431-434
    return out                                                    # :436


def _get_curvature_int(x: list[int], y: list[int], n: int) -> list[float]:
    """`Selection.getCurvature(int[], int[], int)`, Selection.java:439-457."""
    x2 = np.array([[float(v) for v in x]], dtype=np.float32)      # :440-445
    y2 = np.array([[float(v) for v in y]], dtype=np.float32)
    conv = convolver.Convolver()
    px_out, _ = conv.convolve(image_processor.Plane(x2, image_plus.GRAY32), _KERNEL, 5, 1)  # :448
    py_out, _ = conv.convolve(image_processor.Plane(y2, image_plus.GRAY32), _KERNEL, 5, 1)  # :449
    cx = px_out.pixels[0]
    cy = py_out.pixels[0]
    return [shape_roi.f32(math.hypot(float(cx[i]) - x[i], float(cy[i]) - y[i])) for i in range(n)]  # :452-455


def _get_curvature_float(x: list[float], y: list[float], n: int) -> list[float]:
    """`Selection.getCurvature(float[], float[], int)`, Selection.java:499-517."""
    x2 = np.array([[float(v) for v in x]], dtype=np.float32)      # :500-505
    y2 = np.array([[float(v) for v in y]], dtype=np.float32)
    conv = convolver.Convolver()
    px_out, _ = conv.convolve(image_processor.Plane(x2, image_plus.GRAY32), _KERNEL, 5, 1)  # :508
    py_out, _ = conv.convolve(image_processor.Plane(y2, image_plus.GRAY32), _KERNEL, 5, 1)  # :509
    cx = px_out.pixels[0]
    cy = py_out.pixels[0]
    return [shape_roi.f32(math.hypot(float(cx[i]) - x[i], float(cy[i]) - y[i])) for i in range(n)]  # :512-515


def _rounded_rect_polygon(rx: float, ry: float, rw: float, rh: float,
                          corner_diameter: float, steps: int = 8) -> tuple[list[float], list[float]]:
    """Flatten a `RoundRectangle2D.Double` perimeter to float polygon vertices."""
    rad = min(float(corner_diameter) / 2.0, float(rw) / 2.0, float(rh) / 2.0)
    if rad <= 0.0:
        return [rx, rx + rw, rx + rw, rx], [ry, ry, ry + rh, ry + rh]
    xs: list[float] = []
    ys: list[float] = []
    corners = (
        (rx + rw - rad, ry + rad, -math.pi / 2.0, 0.0),
        (rx + rw - rad, ry + rh - rad, 0.0, math.pi / 2.0),
        (rx + rad, ry + rh - rad, math.pi / 2.0, math.pi),
        (rx + rad, ry + rad, math.pi, 1.5 * math.pi),
    )
    for cx, cy, a0, a1 in corners:
        for i in range(steps + 1):
            ang = a0 + (a1 - a0) * (i / steps)
            xs.append(cx + rad * math.cos(ang))
            ys.append(cy + rad * math.sin(ang))
    return xs, ys


def _band_subtraction_shape(outer_xs, outer_ys, inner_roi):
    """`roi2.not(roi1)` for `makeBand` (`Selection.java:947-951`): outer EDM boundary minus inner ROI."""
    path = shape_roi.Path(winding=shape_roi.WIND_EVEN_ODD)
    path.append_polygon(outer_xs, outer_ys, len(outer_xs))
    t = inner_roi.type
    if t == roi_module.RECTANGLE:
        rx, ry, rw, rh = inner_roi.float_bounds()
        if inner_roi.corner_diameter > 0:
            rxs, rys = _rounded_rect_polygon(rx, ry, rw, rh, inner_roi.corner_diameter)
            path.append_polygon(rxs, rys, len(rxs))
        else:
            path.append_polygon([rx, rx + rw, rx + rw, rx], [ry, ry, ry + rh, ry + rh], 4)
    elif t == roi_module.OVAL:
        ox, oy = roi_module._oval_float_polygon(
            inner_roi.x, inner_roi.y, inner_roi.width, inner_roi.height,
            flatness=shape_roi.FILL_FLATNESS,
        )
        path.append_polygon(ox, oy, len(ox))
    elif t in (roi_module.POLYGON, roi_module.FREEROI, roi_module.TRACED_ROI):
        px, py = inner_roi.float_polygon()
        path.append_polygon(px, py, len(px))
    elif t == roi_module.COMPOSITE:
        if inner_roi.shape is None or inner_roi.shape.winding != shape_roi.WIND_EVEN_ODD:
            return _nonzero_band_subtraction(path, inner_roi)
        shifted = inner_roi.shape.translated(inner_roi.x, inner_roi.y)
        path.segments.extend(shifted.segments)
    return shape_roi.new(path)


def _nonzero_band_subtraction(outer_path, inner_roi):
    """Subtract a `WIND_NON_ZERO` composite `inner_roi` from `outer_path` using pixel masks."""
    outer_roi = shape_roi.new(outer_path)
    if inner_roi.shape is None:
        return outer_roi
    m1 = shape_roi.get_mask(outer_roi)
    if m1 is None:
        return None
    x1, y1 = outer_roi.x, outer_roi.y
    h1, w1 = m1.shape
    out_mask = np.asarray(m1, dtype=bool).copy()
    shifted = inner_roi.shape.translated(inner_roi.x, inner_roi.y)
    subpaths: list[list[tuple[float, float]]] = []
    cur: list[tuple[float, float]] = []
    for seg in shifted.segments:
        op = seg[0]
        if op == "M":
            if cur:
                subpaths.append(cur)
            cur = [(float(seg[1]), float(seg[2]))]
        elif op == "L":
            cur.append((float(seg[1]), float(seg[2])))
        elif op == "Z" and cur:
            subpaths.append(cur)
            cur = []
    if cur:
        subpaths.append(cur)
    if subpaths:
        ys = np.arange(y1, y1 + h1, dtype=np.float64) + 0.5
        xs = np.arange(x1, x1 + w1, dtype=np.float64) + 0.5
        gx, gy = np.meshgrid(xs, ys)
        winding = np.zeros((h1, w1), dtype=np.int32)
        for poly in subpaths:
            if len(poly) < 3:
                continue
            n = len(poly)
            for i in range(n):
                ax, ay = poly[i]
                bx, by = poly[(i + 1) % n]
                if ay == by:
                    continue
                up = (ay <= gy) & (gy < by)
                down = (by <= gy) & (gy < ay)
                cross = up | down
                if not np.any(cross):
                    continue
                x_int = ax + (gy - ay) * (bx - ax) / (by - ay)
                winding[up & (gx < x_int)] += 1
                winding[down & (gx < x_int)] -= 1
        out_mask &= (winding == 0)
    return shape_roi._trace_bool_mask(x1, y1, out_mask)


#: All twenty labels of `ij.plugin.Selection` in `IJ_Props.txt`.
MENU_ROWS = {
    "Select All": "all",                              # IJ_Props.txt selection01 · Ctrl+A
    "Select None": "none",                            # IJ_Props.txt selection02
    "Restore Selection": "restore",                   # IJ_Props.txt selection03
    "Fit Spline": "spline",                           # IJ_Props.txt selection04
    "Fit Circle": "circle",                           # IJ_Props.txt selection05
    "Fit Ellipse": "ellipse",                         # IJ_Props.txt selection06
    "Fit Rectangle": "rect",                          # IJ_Props.txt selection07
    "Interpolate": "interpolate",                     # IJ_Props.txt selection08
    "Convex Hull": "hull",                            # IJ_Props.txt selection09
    "Make Inverse": "inverse",                        # IJ_Props.txt selection10
    "Create Selection": "from",                       # IJ_Props.txt selection11
    "Create Mask": "mask",                            # IJ_Props.txt selection12
    "Properties... ": "properties",                   # IJ_Props.txt selection14 · trailing space
    "Rotate...": "rotate",                            # IJ_Props.txt selection16
    "Translate... ": "translate",                     # IJ_Props.txt selection17 · trailing space
    "Make Band...": "band",                           # IJ_Props.txt selection19
    "To Bounding Box": "tobox",                       # IJ_Props.txt selection22
    "Line to Area": "toarea",                         # IJ_Props.txt selection23
    "Area to Line": "toline",                         # IJ_Props.txt selection24
    "Add to Manager": "add",                          # IJ_Props.txt selection26 · t
}
MENU_COMMAND = Selection
BUILT_LABELS = tuple(MENU_ROWS)
