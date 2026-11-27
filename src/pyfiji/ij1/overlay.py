"""TRANSCRIPTION — ij/gui/Overlay.java, whole class (`Overlay.java:1-572`).

By [ADR 0007](../../../docs/adr/0007-image-data-model.md)'s #650 addendum (Ruling R2, #646),
an image's `overlay` is `Overlay` — a `list` subclass carrying all nine backing fields of
`ij.gui.Overlay` (`Overlay.java:15-23`) and its full method surface. Subclassing `list` keeps
every caller that treats `imp.overlay` as a sequence (indexing, slicing, iteration, truthiness,
and equality against a list of `Roi`) working unchanged while giving `OverlayLabels`,
`ImageCanvas`, and `ui/canvas.py` the real object and its properties.

THREE `crop` OVERLOADS, AND ONE OF THEM IS NOT LIKE THE OTHER TWO
=================================================================

    crop(Rectangle)               :223-240  returns a NEW Overlay (via `create()`); keeps
                                            whatever intersects; translates the survivors
    crop(int, int)                :246-257  MUTATES IN PLACE, returns void; reads only
                                            `getPosition()`
    crop(int,int,int,int,int,int) :263-289  MUTATES IN PLACE, returns void; reads only
                                            the (c,z,t) triple

Same name, same class, three signatures, and the first one is a *function* while the other
two are *procedures*. `Duplicator` relies on that difference in one line — `:281`'s
`imp2.setOverlay(overlay.crop(rect))` installs a copy, while `:340`'s `overlay2.crop(c,c,z,z,
t,t)` edits the copy it has already made. Both the overloaded `Overlay.crop(...)` method and
the explicit `crop_rect` / `crop_slices` / `crop_czt` methods and module-level helpers are
provided so callers cannot mistake one for the other.

**The positions are two mutually exclusive fields**, and that is `ij1/roi.py`'s note: a
`Roi` carries a flat stack index *or* a (c,z,t) triple, never both. `crop_slices` reads the
flat one and `crop_czt` the triple, so an overlay mixing the two is the only input that
distinguishes the overloads — which is why `docs/wayfinder/duplicator-reference.tsv`'s `ovl`
specimen carries one ROI of each kind.

COLLISION-SAFE BACKING FIELDS
=============================

In Java a class can hold a field and a method with the same identifier (`drawNames`,
`drawBackgrounds`, `scalableLabels`, `isCalibrationBar`, `selectable`). In Python an instance
attribute would shadow the method, so those five backing fields carry a leading underscore
(`_draw_names`, `_draw_backgrounds`, `_scalable_labels`, `_is_calibration_bar`, `_selectable`,
plus `_draggable`), matching `ImageCanvas._hide_zoom_indicator` and `Recorder`'s precedent.
"""
from __future__ import annotations

import math

from pyfiji.ij1.shortfall import NotTranscribed

_UNSET = object()


def _line_polygon_contains(roi, x: int, y: int, stroke_width: float) -> bool:
    """`Line.getFloatPolygon(strokeWidth).contains(x, y)` (`Line.java:514-538`)."""
    from pyfiji.ij1 import roi as roi_module                    # noqa: PLC0415

    x1d, y1d, x2d, y2d = roi_module.line_ends(roi)
    dx = x2d - x1d                                              # Line.java:520
    dy = y2d - y1d                                              # Line.java:521
    length = math.hypot(dx, dy)                                 # Line.java:522
    if length == 0.0:
        return False
    dx *= 0.5 / length                                          # Line.java:523
    dy *= 0.5 / length                                          # Line.java:524
    px = (
        x1d + 0.5 - dx + dy * stroke_width,                     # Line.java:525
        x1d + 0.5 - dx - dy * stroke_width,                     # Line.java:527
        x2d + 0.5 + dx - dy * stroke_width,                     # Line.java:529
        x2d + 0.5 + dx + dy * stroke_width,                     # Line.java:531
    )
    py = (
        y1d + 0.5 - dy - dx * stroke_width,                     # Line.java:526
        y1d + 0.5 - dy + dx * stroke_width,                     # Line.java:528
        y2d + 0.5 + dy + dx * stroke_width,                     # Line.java:530
        y2d + 0.5 + dy - dx * stroke_width,                     # Line.java:532
    )
    # `FloatPolygon.contains(float, float)` — ray-casting parity test.
    inside = False
    fx, fy = float(x), float(y)
    j = 3
    for i in range(4):
        yi, yj = py[i], py[j]
        if ((yi > fy) != (yj > fy)) and (
            fx < (px[j] - px[i]) * (fy - yi) / (yj - yi) + px[i]
        ):
            inside = not inside
        j = i
    return inside


def _intersects(a, b) -> bool:
    """`java.awt.Rectangle.intersects(Rectangle)`.

    An empty rectangle on either side is false **before** any coordinate is compared, which
    is what makes `crop_rect`'s zero-size crop keep nothing.
    """
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    if aw <= 0 or ah <= 0 or bw <= 0 or bh <= 0:
        return False
    return ax < bx + bw and ay < by + bh and bx < ax + aw and by < ay + ah


class Overlay(list):
    """`ij.gui.Overlay`, `Overlay.java:13-572` — a `list` of `Roi` plus overlay properties."""

    def __init__(self, roi=None):
        """`Overlay()` (`:26-28`) and `Overlay(Roi)` (`:31-35`), plus Python iterable init."""
        super().__init__()                                      # :27, :32
        if roi is not None:                                     # :33
            if hasattr(roi, "__iter__") and not isinstance(roi, (str, bytes)):
                for item in roi:
                    if item is not None:
                        self.append(item)
            else:
                self.append(roi)                                # :34
        self.label: bool = False                                # :15
        self._draw_names: bool = False                          # :16
        self._draw_backgrounds: bool = False                    # :17
        self.label_color = None                                 # :18
        self.label_font = None                                  # :19
        self._scalable_labels: bool = False                     # :20
        self._is_calibration_bar: bool = False                  # :21
        self._selectable: bool = True                           # :22
        self._draggable: bool = True                            # :23

    def add(self, roi_or_overlay, name=_UNSET):
        """`add(Roi)` (`:38-41`), `add(Roi, String)` (`:44-47`), and `add(Overlay)` (`:50-54`)."""
        if isinstance(roi_or_overlay, Overlay):                 # :50-54
            for i in range(roi_or_overlay.size()):              # :51
                self.add(roi_or_overlay.get(i))                 # :52
            return self                                         # :53
        if name is not _UNSET:                                  # :44-47
            roi_or_overlay.name = name                          # :45
            self.add(roi_or_overlay)                            # :46
            return None
        if roi_or_overlay is not None:                          # :39
            self.append(roi_or_overlay)                         # :40
        return None

    def add_element(self, roi) -> None:
        """`Overlay.addElement(Roi)`, `Overlay.java:57-60`."""
        if roi is not None:                                     # :58
            self.append(roi)                                    # :59

    def set(self, roi, index: int) -> None:
        """`Overlay.set(Roi, int)`, `Overlay.java:63-68`."""
        if index < 0 or index >= len(self):                     # :64
            raise ValueError("set: index out of range")         # :65
        if roi is not None:                                     # :66
            self[index] = roi                                   # :67

    def remove(self, item) -> None:
        """`remove(int)` (`:71-74`), `remove(Roi)` (`:77-79`), and `remove(String)` (`:82-88`)."""
        if item is None:                                        # :83
            return
        if isinstance(item, int) and not isinstance(item, bool):  # :71-74
            if item >= 0:                                       # :72
                del self[item]                                  # :73
            return
        if isinstance(item, str):                               # :82-88
            for i in range(len(self) - 1, -1, -1):              # :84
                if self[i].name == item:                        # :85
                    self.remove(i)                              # :86
            return
        for i, existing in enumerate(self):                     # :77-79
            if existing is item:
                del self[i]
                return
        try:
            super().remove(item)                                # :78
        except ValueError:
            pass

    def clear(self) -> None:
        """`Overlay.clear()`, `Overlay.java:91-93`."""
        super().clear()                                         # :92

    def get(self, index_or_name):
        """`get(int)` (`:96-102`) and `get(String)` (`:105-111`)."""
        if isinstance(index_or_name, str):                      # :105-111
            index = self.get_index(index_or_name)               # :106
            if index == -1:                                     # :107
                return None                                     # :108
            return self.get(index)                              # :110
        if (index_or_name is None
                or not isinstance(index_or_name, int)
                or isinstance(index_or_name, bool)):
            return None
        if index_or_name < 0 or index_or_name >= len(self):     # :97-101
            return None
        return self[index_or_name]                              # :98

    def get_index(self, name) -> int:
        """`Overlay.getIndex(String)`, `Overlay.java:114-122` — searches backwards."""
        if name is None:                                        # :115
            return -1
        rois = self.to_array()                                  # :116
        for i in range(len(rois) - 1, -1, -1):                  # :117
            if rois[i].name == name:                            # :118
                return i                                        # :119
        return -1                                               # :121

    def index_at(self, x: int, y: int) -> int:
        """`Overlay.indexAt(int, int)`, `Overlay.java:126-133`."""
        rois = self.to_array()                                  # :127
        for i in range(len(rois) - 1, -1, -1):                  # :128
            if self._contains_point(rois[i], x, y):             # :129
                return i                                        # :130
        return -1                                               # :132

    @staticmethod
    def _contains_point(roi, x: int, y: int) -> bool:
        """`Overlay.contains(Roi, int, int)`, `Overlay.java:135-141`."""
        from pyfiji.ij1 import roi as roi_module                # noqa: PLC0415

        if roi is None:                                         # :136
            return False
        if roi.type == roi_module.LINE:                         # :137
            return _line_polygon_contains(roi, x, y, 10.0)      # :138
        return roi.contains(x, y)                               # :140

    def contains(self, roi) -> bool:
        """`Overlay.contains(Roi)`, `Overlay.java:144-146`."""
        return roi in self                                      # :145

    def size(self) -> int:
        """`Overlay.size()`, `Overlay.java:149-151`."""
        return len(self)                                        # :150

    def to_array(self, indexes=None) -> list:
        """`toArray()` (`:154-157`) and `toArray(int[])` (`:160-167`)."""
        if indexes is None:                                     # :154-157
            return list(self)
        rois = []                                               # :161
        for idx in indexes:                                     # :162
            if 0 <= idx < self.size():                          # :163
                rois.append(self.get(idx))                      # :164
        return rois                                             # :166

    def set_stroke_color(self, color) -> None:
        """`Overlay.setStrokeColor(Color)`, `Overlay.java:170-173`."""
        for i in range(self.size()):                            # :171
            self.get(i).stroke_color = color                    # :172

    def set_stroke_width(self, width) -> None:
        """`Overlay.setStrokeWidth(Double)`, `Overlay.java:176-179`."""
        for i in range(self.size()):                            # :177
            self.get(i).set_stroke_width(width)                 # :178

    def set_fill_color(self, color) -> None:
        """`Overlay.setFillColor(Color)`, `Overlay.java:182-185`."""
        for i in range(self.size()):                            # :183
            self.get(i).set_fill_color(color)                   # :184

    def translate(self, dx, dy) -> None:
        """`Overlay.translate(int, int)`, `Overlay.java:188-191`."""
        for i in range(self.size()):                            # :189
            self.get(i).translate(dx, dy)                       # :190

    def translate_double(self, dx: float, dy: float) -> None:
        """`Overlay.translate(double, double)`, `Overlay.java:196-199`."""
        for i in range(self.size()):                            # :197
            self.get(i).translate(dx, dy)                       # :198

    def measure(self, imp):
        """`Overlay.measure(ImagePlus)`, `Overlay.java:204-215`."""
        from pyfiji.ij1.analyzer import Analyzer                # noqa: PLC0415
        from pyfiji.ij1.results_table import ResultsTable       # noqa: PLC0415

        rt = ResultsTable()                                     # :205
        rt.show_row_numbers(True)                               # :206
        analyzer = Analyzer(imp, rt=rt)                         # :207
        for i in range(self.size()):                            # :208
            r = self.get(i)                                     # :209
            imp.set_roi(r)                                      # :210
            analyzer.measure()                                  # :211
        imp.delete_roi()                                        # :213
        return rt                                               # :214

    def crop(self, bounds_or_first, *rest):
        """Dispatch the three `Overlay.crop` overloads (`:223-289`)."""
        if not rest:
            return self.crop_rect(bounds_or_first)              # :223-240
        if len(rest) == 1:
            return self.crop_slices(bounds_or_first, rest[0])   # :246-257
        if len(rest) == 5:
            return self.crop_czt(bounds_or_first, *rest)        # :263-289
        raise TypeError(
            f"Overlay.crop expected 1, 2, or 6 arguments; got {1 + len(rest)}")

    def crop_rect(self, bounds) -> Overlay:
        """`Overlay.crop(Rectangle)`, `Overlay.java:223-240` — returns a **new** `Overlay`."""
        if bounds is None:                                      # :224-225
            return self.duplicate()
        bx, by, bw, bh = (int(v) for v in bounds)
        overlay2 = self.create()                                # :226
        for r in self.to_array():                               # :227-228
            rx, ry, rw, rh = r.bounds_rect()                    # :229
            if rw == 0:                                         # :230
                rw = 1
            if rh == 0:                                         # :231
                rh = 1
            if _intersects((bx, by, bw, bh), (rx, ry, rw, rh)):  # :232
                overlay2.add(r.clone())                         # :233
        dx = bx if bx > 0 else 0                                # :235
        dy = by if by > 0 else 0                                # :236
        if dx > 0 or dy > 0:                                    # :237
            overlay2.translate(-dx, -dy)                        # :238
        return overlay2                                         # :239

    def crop_slices(self, first_slice: int, last_slice: int) -> Overlay:
        """`Overlay.crop(int, int)`, `Overlay.java:246-257` — mutates in place."""
        for i in range(self.size() - 1, -1, -1):                # :247
            r = self.get(i)                                     # :248
            position = r.position                               # :249
            if position > 0:                                    # :250
                if position < first_slice or position > last_slice:  # :251
                    self.remove(i)                              # :252
                else:
                    r.set_position(position - first_slice + 1)  # :254
        return self

    def crop_czt(self, first_c: int, last_c: int, first_z: int, last_z: int,
                 first_t: int, last_t: int) -> Overlay:
        """`Overlay.crop(int,int,int,int,int,int)`, `Overlay.java:263-289` — mutates in place."""
        nc = last_c - first_c + 1                               # :264
        nz = last_z - first_z + 1
        nt = last_t - first_t + 1
        to_c_stack = nz == 1 and nt == 1                        # :265
        to_z_stack = nt == 1 and nc == 1                        # :266
        to_t_stack = nc == 1 and nz == 1                        # :267
        for i in range(self.size() - 1, -1, -1):                # :270
            r = self.get(i)                                     # :271
            c = r.c_position()                                  # :272
            z = r.z_position()                                  # :273
            t = r.t_position()                                  # :274
            c2 = c - first_c + 1                                # :275
            z2 = z - first_z + 1                                # :276
            t2 = t - first_t + 1                                # :277
            if to_c_stack:                                      # :278
                r.set_position(c2)                              # :279
            elif to_z_stack:                                    # :280
                r.set_position(z2)                              # :281
            elif to_t_stack:                                    # :282
                r.set_position(t2)                              # :283
            else:                                               # :284
                r.set_position(c2, z2, t2)                      # :285
            if (((c2 < 1 or c2 > nc) and c > 0)                 # :286
                    or ((z2 < 1 or z2 > nz) and z > 0)
                    or ((t2 < 1 or t2 > nt) and t > 0)):
                self.remove(i)                                  # :287
        return self

    def xor(self, indexes):
        """`Overlay.xor(int[])`, `Overlay.java:315-317` — delegates to `Roi.xor`."""
        raise NotTranscribed(
            "Roi.xor (Roi.java:2896-2920) and ShapeRoi.xor (java.awt.geom.Area.exclusiveOr), "
            "which Overlay.xor (Overlay.java:315-317) delegates to; PyFiji's ij1/shape_roi.py "
            "has no boolean area exclusive-or yet")

    def create(self) -> Overlay:
        """`Overlay.create()`, `Overlay.java:320-331` — new empty `Overlay` with same properties."""
        overlay2 = Overlay()                                    # :321
        overlay2.draw_labels(self.label)                        # :322
        overlay2.draw_names(self._draw_names)                   # :323
        overlay2.draw_backgrounds(self._draw_backgrounds)       # :324
        overlay2.set_label_color(self.label_color)              # :325
        overlay2.set_label_font(self.label_font, self._scalable_labels)  # :326
        overlay2.set_is_calibration_bar(self._is_calibration_bar)        # :327
        overlay2.selectable(self._selectable)                   # :328
        overlay2.set_draggable(self._draggable)                 # :329
        return overlay2                                         # :330

    def duplicate(self) -> Overlay:
        """`Overlay.duplicate()`, `Overlay.java:334-340` — cloned ROIs and copied properties."""
        rois = self.to_array()                                  # :335
        overlay2 = self.create()                                # :336
        for r in rois:                                          # :337
            overlay2.add(r.clone())                             # :338
        return overlay2                                         # :339

    def scale(self, xscale: float, yscale: float) -> Overlay:
        """`Overlay.scale(double, double)`, `Overlay.java:343-353` — returns a new `Overlay`."""
        from pyfiji.ij1 import roi_scaler                       # noqa: PLC0415

        overlay2 = self.create()                                # :344
        for i in range(self.size()):                            # :345
            r = self.get(i)                                     # :346
            position = r.position                               # :347
            r = roi_scaler.scale(r, xscale, yscale, False)      # :348
            r.set_position(position)                            # :349
            overlay2.add(r)                                     # :350
        return overlay2                                         # :352

    def rotate(self, angle: float, xcenter: float, ycenter: float) -> Overlay:
        """`Overlay.rotate(double, double, double)`, `Overlay.java:356-368`."""
        from pyfiji.ij1 import roi_rotator, rotator             # noqa: PLC0415

        overlay2 = self.create()                                # :358
        for i in range(self.size()):                            # :359
            r = self.get(i)                                     # :360
            position = r.position                               # :361
            if r.name != rotator.GRID:                          # :362
                r = roi_rotator.rotate(r, angle, xcenter, ycenter)  # :363
            r.set_position(position)                            # :364
            overlay2.add(r)                                     # :365
        return overlay2                                         # :367

    def draw_labels(self, b: bool) -> None:
        """`Overlay.drawLabels(boolean)`, `Overlay.java:370-372`."""
        self.label = bool(b)                                    # :371

    def get_draw_labels(self) -> bool:
        """`Overlay.getDrawLabels()`, `Overlay.java:374-376`."""
        return self.label                                       # :375

    def draw_names(self, b: bool) -> None:
        """`Overlay.drawNames(boolean)`, `Overlay.java:378-383`."""
        self._draw_names = bool(b)                              # :379
        for r in self.to_array():                               # :380-381
            setter = getattr(r, "set_ignore_clip_rect", None)
            if setter is not None:
                setter(self._draw_names)                        # :382

    def get_draw_names(self) -> bool:
        """`Overlay.getDrawNames()`, `Overlay.java:385-387`."""
        return self._draw_names                                 # :386

    def draw_backgrounds(self, b: bool) -> None:
        """`Overlay.drawBackgrounds(boolean)`, `Overlay.java:389-391`."""
        self._draw_backgrounds = bool(b)                        # :390

    def get_draw_backgrounds(self) -> bool:
        """`Overlay.getDrawBackgrounds()`, `Overlay.java:393-395`."""
        return self._draw_backgrounds                           # :394

    def set_label_color(self, c) -> None:
        """`Overlay.setLabelColor(Color)`, `Overlay.java:397-399`."""
        self.label_color = c                                    # :398

    def get_label_color(self):
        """`Overlay.getLabelColor()`, `Overlay.java:401-403`."""
        return self.label_color                                 # :402

    def set_label_font(self, font, scalable: bool = False) -> None:
        """`setLabelFont(Font)` (`:405-407`) and `setLabelFont(Font, boolean)` (`:409-412`)."""
        self.label_font = font                                  # :410
        self._scalable_labels = bool(scalable)                  # :411

    def set_label_font_size(self, size: int, options: str | None = None) -> None:
        """`Overlay.setLabelFontSize(int, String)`, `Overlay.java:419-429`."""
        style = "PLAIN"
        if options is not None:                                 # :421
            self._scalable_labels = "scale" in options          # :422
            if "bold" in options:                               # :423
                style = "BOLD"
            self._draw_backgrounds = "back" in options          # :425
        self.label_font = ("SansSerif", style, int(size))       # :427
        self.draw_labels(True)                                  # :428

    def get_label_font(self):
        """`Overlay.getLabelFont()`, `Overlay.java:431-433`."""
        return self.label_font                                  # :432

    def set_is_calibration_bar(self, b: bool) -> None:
        """`Overlay.setIsCalibrationBar(boolean)`, `Overlay.java:435-437`."""
        self._is_calibration_bar = bool(b)                      # :436

    def is_calibration_bar(self) -> bool:
        """`Overlay.isCalibrationBar()`, `Overlay.java:439-441`."""
        return self._is_calibration_bar                         # :440

    def fill(self, imp, foreground, background) -> None:
        """`Overlay.fill(ImagePlus, Color, Color)`, `Overlay.java:445-459`."""
        from pyfiji.ij1 import image_processor, roi as roi_module  # noqa: PLC0415

        plane = imp.processor()                                 # :446
        if background is not None:                              # :447
            bg_val = image_processor.color_value(plane, background)  # :449
            plane = image_processor.fill_rect(                  # :450
                plane, 0, 0, plane.width, plane.height, bg_val)
        if foreground is not None:                              # :452
            fg_val = image_processor.color_value(plane, foreground)  # :453
            for i in range(self.size()):                        # :454
                r = self.get(i)
                rect = r.bounds_rect()
                mask = image_processor.set_roi_mask(
                    plane, rect, roi_module.get_mask(r))
                plane = image_processor.fill(plane, rect, fg_val, mask)  # :455
        imp.plane()[...] = plane.pixels
        imp.update_and_draw()                                   # :458

    def selectable(self, selectable: bool) -> None:
        """`Overlay.selectable(boolean)`, `Overlay.java:467-469`."""
        self._selectable = bool(selectable)                     # :468

    def is_selectable(self) -> bool:
        """`Overlay.isSelectable()`, `Overlay.java:473-475`."""
        return self._selectable                                 # :474

    def set_draggable(self, draggable: bool) -> None:
        """`Overlay.setDraggable(boolean)`, `Overlay.java:478-480`."""
        self._draggable = bool(draggable)                       # :479

    def is_draggable(self) -> bool:
        """`Overlay.isDraggable()`, `Overlay.java:483-485`."""
        return self._draggable                                  # :484

    def scalable_labels(self) -> bool:
        """`Overlay.scalableLabels()`, `Overlay.java:487-489`."""
        return self._scalable_labels                            # :488

    def to_string(self) -> str:
        """`Overlay.toString()`, `Overlay.java:491-493`."""
        from pyfiji.ij1 import colors                           # noqa: PLC0415

        scale = "scale" if self._scalable_labels else ""
        color = colors.color_to_string(self.get_label_color())
        return f"Overlay[size={self.size()} {scale} {color}]"   # :492

    @staticmethod
    def update_table_overlay(imp, first: int, last: int, table_size: int) -> None:
        """`Overlay.updateTableOverlay(ImagePlus, int, int, int)`, `Overlay.java:497-526`."""
        from pyfiji.ij1.ij import IJ                            # noqa: PLC0415

        if imp is None:                                         # :498
            return                                              # :499
        overlay = imp.overlay                                   # :500
        if overlay is None:                                     # :501
            return                                              # :502
        if overlay.size() != table_size:                        # :503
            return                                              # :504
        if first < 0:                                           # :505
            first = 0                                           # :506
        if last > table_size - 1:                               # :507
            last = table_size - 1                               # :508
        if first > last:                                        # :509
            return                                              # :510
        name1 = overlay.get(0).name                             # :511
        name2 = overlay.get(overlay.size() - 1).name            # :512
        if name1 != "1" or name2 != str(table_size):            # :513
            return                                              # :514
        count = last - first + 1                                # :515
        if overlay.size() == count and not IJ.is_macro():       # :516
            msg = f"Delete {overlay.size()} element overlay?  "
            if count == 1 or IJ.show_message_with_cancel("ImageJ", msg):  # :517
                imp.set_overlay(None)                           # :518
            return                                              # :519
        for _ in range(count):                                  # :521
            overlay.remove(first)                               # :522
        for i in range(first, overlay.size()):                  # :523
            overlay.get(i).name = str(i + 1)                    # :524
        imp.draw()                                              # :525

    @staticmethod
    def create_stack_overlay(rois) -> Overlay:
        """`Overlay.createStackOverlay(Roi[])`, `Overlay.java:528-537`."""
        overlay = Overlay()                                     # :529
        for i, src in enumerate(rois):                          # :530
            r = src.clone()                                     # :531
            r.set_location(0, 0)                                # :532
            r.set_position(i + 1)                               # :533
            overlay.add(r)                                      # :534
        return overlay                                          # :536


# ---------------------------------------------------------------------------
# Module-level helpers — preserved for callers that pass an Overlay or list
# ---------------------------------------------------------------------------

def _as_overlay(overlay) -> Overlay:
    return overlay if isinstance(overlay, Overlay) else Overlay(overlay)


def duplicate(overlay):
    """`Overlay.duplicate()`, `Overlay.java:334-340` — returns a new `Overlay` (or `None`)."""
    if overlay is None:
        return None
    return _as_overlay(overlay).duplicate()


def translate(overlay, dx, dy):
    """`Overlay.translate(int, int)`, `Overlay.java:188-191`, in place."""
    for roi in overlay:
        roi.translate(dx, dy)                                   # :190
    return overlay


def translate_double(overlay, dx, dy):
    """`Overlay.translate(double, double)`, `Overlay.java:196-199`, in place."""
    for roi in overlay:
        roi.translate(dx, dy)                                   # :198
    return overlay


def get_index(overlay, name):
    """`Overlay.getIndex(String)`, `Overlay.java:114-122` — searches backwards."""
    if name is None:                                            # :115
        return -1
    for i in range(len(overlay) - 1, -1, -1):                   # :117-120
        if overlay[i].name == name:                             # :118
            return i                                            # :119
    return -1                                                   # :121


def remove_named(overlay, name):
    """`Overlay.remove(String)`, `Overlay.java:82-88`, in place — removes all matches."""
    if name is None:                                            # :83
        return overlay
    for i in range(len(overlay) - 1, -1, -1):                   # :84
        if overlay[i].name == name:                             # :85
            del overlay[i]                                      # :86
    return overlay


def add_named(overlay, roi, name):
    """`Overlay.add(Roi, String)`, `Overlay.java:44-47` — sets the ROI's name and appends."""
    roi.name = name                                             # :45
    if roi is not None:                                         # :39
        overlay.append(roi)                                     # :40
    return overlay


def crop_rect(overlay, bounds):
    """`Overlay.crop(Rectangle)`, `Overlay.java:223-240` — returns a new `Overlay`."""
    if bounds is None:                                          # :224-225
        return duplicate(overlay)
    return _as_overlay(overlay).crop_rect(bounds)


def scale(overlay, xscale, yscale):
    """`Overlay.scale(double, double)`, `Overlay.java:343-353` — returns a new `Overlay`."""
    return _as_overlay(overlay).scale(xscale, yscale)


def rotate(overlay, angle, xcenter, ycenter):
    """`Overlay.rotate(double, double, double)`, `Overlay.java:356-368` — returns a new `Overlay`."""
    return _as_overlay(overlay).rotate(angle, xcenter, ycenter)


def crop_slices(overlay, first_slice, last_slice):
    """`Overlay.crop(int, int)`, `Overlay.java:246-257` — in place, returns `overlay`."""
    for i in range(len(overlay) - 1, -1, -1):                   # :247
        roi = overlay[i]
        position = roi.position                                 # :249
        if position > 0:                                        # :250
            if position < first_slice or position > last_slice:  # :251-252
                del overlay[i]
            else:
                roi.set_position(position - first_slice + 1)    # :254
    return overlay


def crop_czt(overlay, first_c, last_c, first_z, last_z, first_t, last_t):
    """`Overlay.crop(int,int,int,int,int,int)`, `Overlay.java:263-289` — in place."""
    nc = last_c - first_c + 1                                   # :264
    nz = last_z - first_z + 1
    nt = last_t - first_t + 1
    to_c_stack = nz == 1 and nt == 1                            # :265
    to_z_stack = nt == 1 and nc == 1                            # :266
    to_t_stack = nc == 1 and nz == 1                            # :267
    for i in range(len(overlay) - 1, -1, -1):                   # :270
        roi = overlay[i]
        c = roi.c_position()                                    # :272
        z = roi.z_position()                                    # :273
        t = roi.t_position()                                    # :274
        c2 = c - first_c + 1                                    # :275
        z2 = z - first_z + 1                                    # :276
        t2 = t - first_t + 1                                    # :277
        if to_c_stack:                                          # :278-279
            roi.set_position(c2)
        elif to_z_stack:                                        # :280-281
            roi.set_position(z2)
        elif to_t_stack:                                        # :282-283
            roi.set_position(t2)
        else:                                                   # :284-285
            roi.set_position(c2, z2, t2)
        if (((c2 < 1 or c2 > nc) and c > 0)                     # :286-287
                or ((z2 < 1 or z2 > nz) and z > 0)
                or ((t2 < 1 or t2 > nt) and t > 0)):
            del overlay[i]
    return overlay
