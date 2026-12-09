"""TRANSCRIPTION — ij/plugin/RoiRotator.java, `Edit ▸ Selection ▸ Rotate...`."""
from __future__ import annotations

import math

from pyfiji.ij1 import (
    generic_dialog,
    image_roi,
    macro,
    roi as roi_module,
    roi_decoder,
    shape_roi,
    undo,
)
from pyfiji.ij1.ij import IJ

#: `RoiRotator.defaultAngle` (`RoiRotator.java:10`) — persisted across non-macro invocations.
default_angle: float = 15.0
#: `RoiRotator.rotateAroundImageCenter` (`RoiRotator.java:11`).
rotate_around_image_center: bool = False


class RoiRotator:
    """`RoiRotator`, `RoiRotator.java:9-138`."""

    def run(self, arg: str = "") -> None:
        """`RoiRotator.run(String)`, `RoiRotator.java:13-41`."""
        global default_angle

        imp = IJ.get_image()                                      # :14
        roi = imp.roi                                             # :15
        if roi is None:                                           # :16
            IJ.error("Rotate", "This command requires a selection")  # :17
            return                                                # :18
        angle = self.show_dialog(default_angle)                   # :20
        if math.isnan(angle):                                     # :21
            return                                                # :22
        if not IJ.macro_running():                                # :23
            default_angle = angle                                 # :24
        xcenter, ycenter = roi.get_rotation_center()              # :25-27
        if rotate_around_image_center:                            # :28
            xcenter = imp.width / 2.0                             # :29
            ycenter = imp.height / 2.0                            # :30
        roi2 = rotate(roi, angle, xcenter, ycenter)               # :32
        if roi2 is None and image_roi.is_image_roi(roi):          # :33
            return                                                # :34
        if not rotate_around_image_center and roi2 is not None:   # :35
            roi2.set_rotation_center(xcenter, ycenter)            # :36
        undo.Undo.setup(undo.ROI, imp)                            # :37
        roi = roi.clone()                                         # :38
        imp.set_roi(roi2)                                         # :39
        roi_module.set_previous_roi(roi)                          # :40

    def show_dialog(self, angle: float) -> float:
        """`RoiRotator.showDialog(double)`, `RoiRotator.java:43-59`."""
        global rotate_around_image_center

        gd = generic_dialog.GenericDialog("Rotate Selection")     # :44
        decimal_places = 0 if int(angle) == angle else 2          # :45-47
        if macro.get_options() is not None:                       # :48
            rotate_around_image_center = False                    # :49
        gd.add_numeric_field("Angle:", angle, decimal_places, 3, "degrees")  # :50
        gd.add_checkbox("Rotate around image center", rotate_around_image_center)  # :51
        gd.set_insets(5, 0, 0)                                    # :52
        gd.add_message(                                           # :53
            "Enter negative angle to \nrotate counter-clockwise",
            None,
            generic_dialog.DARK_GRAY,
        )
        gd.show_dialog()                                          # :54
        if gd.was_canceled:                                       # :55
            return float("nan")                                   # :56
        rotate_around_image_center = gd.get_next_boolean()        # :57
        return gd.get_next_number()                               # :58


def rotate(roi, angle: float, xcenter: float | None = None, ycenter: float | None = None):
    """`RoiRotator.rotate(Roi, double)` (`:61-72`) and
    `RoiRotator.rotate(Roi, double, double, double)` (`:74-124`).
    """
    if xcenter is None or ycenter is None:                        # :61-72
        if image_roi.is_image_roi(roi):                           # :62
            image_roi.rotate(roi, angle)                          # :63
            return roi                                            # :64
        xc, yc = roi.get_rotation_center()                        # :66-68
        roi2 = rotate(roi, angle, xc, yc)                         # :69
        if roi2 is not None:
            roi2.set_rotation_center(xc, yc)                      # :70
        return roi2                                               # :71

    theta = -angle * math.pi / 180.0                              # :75
    if roi.type == roi_module.COMPOSITE:                          # :76
        return _rotate_shape(roi, -theta, xcenter, ycenter)       # :77
    roi_type = roi.type                                           # :79
    rotated_rect = roi.subtype == roi_decoder.SUBTYPE_ROTATED_RECT  # :80
    rotated_rect_width = 0.0                                      # :81
    if roi_type == roi_module.LINE:                               # :82
        x1d, y1d, x2d, y2d = roi_module.line_ends(roi)            # :84-87
        px = [shape_roi.f32(x1d), shape_roi.f32(x2d)]             # :88-90
        py = [shape_roi.f32(y1d), shape_roi.f32(y2d)]
    elif rotated_rect:                                            # :91
        p = roi_module.get_rotated_rect_params(roi)               # :92
        px = [shape_roi.f32(p[0]), shape_roi.f32(p[2])]           # :93-95
        py = [shape_roi.f32(p[1]), shape_roi.f32(p[3])]
        rotated_rect_width = p[4]                                 # :96
    elif roi_type == roi_module.OVAL:                             # OvalRoi.getFloatPolygon
        px, py = roi_module._oval_float_polygon(roi.x, roi.y, roi.width, roi.height)
    else:
        px, py = roi.float_polygon()                              # :78
        px = [shape_roi.f32(v) for v in px]
        py = [shape_roi.f32(v) for v in py]

    rxs = []
    rys = []
    for x_pt, y_pt in zip(px, py, strict=False):                                # :98-105
        dx = x_pt - xcenter                                       # :99
        dy = ycenter - y_pt                                       # :100
        radius = math.sqrt(dx * dx + dy * dy)                     # :101
        a = math.atan2(dy, dx)                                    # :102
        rxs.append(shape_roi.f32(xcenter + radius * math.cos(a + theta)))  # :103
        rys.append(shape_roi.f32(ycenter - radius * math.sin(a + theta)))  # :104

    if roi_type == roi_module.LINE:                               # :107
        bx = min(rxs[0], rxs[1])
        by = min(rys[0], rys[1])
        bw = abs(rxs[1] - rxs[0])
        bh = abs(rys[1] - rys[0])
        ix, iy, iw, ih = roi_module.int_bounds(bx, by, bw, bh, True)
        roi2 = roi_module.Roi(
            ix, iy, iw, ih,
            type=roi_module.LINE,
            bounds=(float(rxs[0]), float(rys[0]), float(rxs[1]), float(rys[1])),
            sub_pixel=False,
        )                                                         # :108
    elif rotated_rect:                                            # :109
        roi2 = roi_module.make_rotated_rect_roi(
            rxs[0], rys[0], rxs[1], rys[1], rotated_rect_width
        )                                                         # :110
    elif roi_type == roi_module.POINT:                            # :111
        roi2 = roi_module.polygon_roi_from_points(rxs, rys, roi_module.POINT, sub_pixel=True)  # :112
    else:                                                         # :113
        if roi_type == roi_module.RECTANGLE:                      # :114
            roi_type = roi_module.POLYGON                         # :115
        if roi_type == roi_module.RECTANGLE and len(rxs) > 4:     # :116
            roi_type = roi_module.FREEROI                         # :117
        if roi_type in (roi_module.OVAL, roi_module.TRACED_ROI):  # :118
            roi_type = roi_module.FREEROI                         # :119
        roi2 = roi_module.polygon_roi_from_points(rxs, rys, roi_type, sub_pixel=True)  # :120
    roi2.copy_attributes(roi)                                     # :122
    return roi2                                                   # :123


def _rotate_shape(roi, angle: float, xcenter: float, ycenter: float):
    """`RoiRotator.rotateShape(ShapeRoi, double, double, double)`, `RoiRotator.java:126-136`."""
    shape = roi.shape                                             # :127
    if shape is None:
        return None
    rx, ry, _, _ = roi.bounds_rect()                              # :130
    shifted = shape.translated(rx, ry)                            # :131
    cos_a = math.cos(angle)                                       # :129
    sin_a = math.sin(angle)
    out = shape_roi.Path(shifted.winding)
    for seg in shifted.segments:                                  # :132
        if seg[0] == "Z":
            out.close_path()
            continue
        coords = []
        for i in range(1, len(seg), 2):
            dx = seg[i] - xcenter
            dy = seg[i + 1] - ycenter
            coords.append(shape_roi.f32(xcenter + dx * cos_a - dy * sin_a))
            coords.append(shape_roi.f32(ycenter + dx * sin_a + dy * cos_a))
        out.segments.append((seg[0], *coords))
    roi2 = shape_roi.new(out)                                     # :133
    roi2.copy_attributes(roi)                                     # :134
    return roi2                                                   # :135
