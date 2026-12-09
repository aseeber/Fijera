"""TRANSCRIPTION — ij/gui/RoiProperties.java, the ROI and overlay properties dialog.

Constructed by `OverlayCommands.add_selection` (`Add Selection...` with alt held or
under a macro option string, with title `"Add to Overlay"`), `OverlayCommands.options`
(`Overlay Options...`, with title `"Overlay Options"`), and also backing the
`"Properties..."` and `"Image ROI Properties"` dialog forms (`RoiProperties.java:37-61`,
`:64-378`).

`add_selection` hands this dialog a clone of the selection, runs `show_dialog()`, and on
OK copies the resulting `stroke_color`, `stroke_width`, `fill_color`, and slice-position
choice onto `overlay_commands.default_roi`. Under a macro (`IJ.is_macro()`), `:102-105`
resets the initial fill string to `"none"` and clears `set_positions`, and `GenericDialog`
reads `stroke=`, `width=` (or `font=` / `angle=` / `justification=` / `antialiased` /
`text1=` for a text ROI), `fill=`, `show` (`Show on all Slices` when the image is a
stack), and `new` (`New overlay`, which marks `roi.name = "new-overlay"`).

`PointRoi` type and size (`RoiProperties.java:142-145`, `:218-221`), `list_coordinates`
(`:380-413`), and `list_properties` (`:415-420`) are transcribed below.

A text ROI's `updateBounds` (`TextRoi.java:413, 655, 739`) is also omitted when font
size, justification, or text changes here, because `text_roi.update_bounds` relies on the
measured glyph-advance table in `src/pyfiji/ij1/font_advances.txt` and refuses unmeasured
text/size pairs; the ROI fields (`text_font`, `justification`, `anti_alias`, `angle`,
`text`) are updated directly.
"""
from __future__ import annotations

import math
import re

from pyfiji.ij1 import (
    analyzer,
    color_picker,
    image_roi,
    images_to_stack,
    results_table,
    roi as roi_module,
    roi_decoder,
    text_roi,
    text_window,
    undo,
)
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.window_manager import WindowManager

#: `RoiProperties.java:32` — choice labels indexed by `TextRoi` justification (`0..2`).
JUST_NAMES = ("Left", "Center", "Right")

#: `PointRoi.java:23-24` — kept for dialog fidelity on `PointRoi` inspection.
POINT_TYPES = ("Hybrid", "Cross", "Dot", "Circle")
POINT_SIZES = ("Tiny", "Small", "Medium", "Large", "Extra Large", "XXL", "XXXL")

_UNSET = object()


class RoiProperties:
    """`ij.gui.RoiProperties`, `RoiProperties.java:12-456`."""

    def __init__(self, title, imp_or_roi, roi=_UNSET):
        """Constructs a `RoiProperties` dialog controller (`RoiProperties.java:37-61`).

        Accepts both Java overloads: `(title, imp, roi)` and `(title, roi)` (which reads
        `WindowManager.get_current_image()`).
        """
        if roi is _UNSET:                                        # :59-61
            roi = imp_or_roi
            imp = WindowManager.current_image
        else:
            imp = imp_or_roi
        if roi is None:                                          # :38-39
            raise ValueError("ROI is null")
        self.title = title                                       # :40
        self.imp = imp                                           # :41
        self.roi = roi                                           # :42
        self.show_name = title.startswith("Prop")                # :43
        self.show_list_coordinates = self.show_name and title.endswith(" ")  # :44
        if self.show_list_coordinates and roi.properties:        # :45
            self.n_properties = len([ln for ln in roi.properties.splitlines() if ln.strip()])
        else:
            self.n_properties = 0
        self.add_to_overlay = (title == "Add to Overlay")        # :46
        self.overlay_options = (title == "Overlay Options")      # :47
        self.overlay = None
        self.set_positions = False
        self.list_coordinates = False
        self.list_properties = False
        self.show_point_counts = False
        if self.overlay_options:                                 # :48-52
            self.imp = WindowManager.current_image
            self.overlay = self.imp.overlay if self.imp is not None else None
            self.set_positions = (roi.position != 0)

    def show_dialog(self):
        """Displays the properties dialog and applies edits to `self.roi` (`:64-314`).

        Returns `False` if the dialog is canceled, `True` otherwise.
        """
        roi = self.roi
        name = roi.name                                          # :65
        is_range = name is not None and name.startswith("range:")  # :66
        name_label = "Range:" if is_range else "Name:"           # :67
        if is_range:                                             # :68
            name = name[7:]
        if name is None:                                         # :69
            name = ""
        if not is_range and image_roi.is_image_roi(roi) and not self.overlay_options:  # :70
            return self.show_image_dialog(name)                  # :71

        stroke_color = roi.stroke_color                          # :72
        fill_color = roi.fill_color                              # :73
        stroke_width = float(roi.stroke_width)                   # :74
        stroke_width2 = stroke_width                             # :75
        is_text = (roi.subtype == roi_decoder.SUBTYPE_TEXT)      # :76
        is_line = roi.is_line()                                  # :77
        is_point = (roi.type == roi_module.POINT)                # :78
        justification = text_roi.LEFT                            # :79
        angle = 0.0                                              # :80
        antialias = True                                         # :81
        font = None
        if is_text:                                              # :82-89
            font = roi.text_font
            if font is None:
                font = (text_roi.DEFAULT_FAMILY, text_roi.DEFAULT_STYLE, text_roi.DEFAULT_SIZE)
            stroke_width = float(font[2])                        # :85
            angle = float(roi.angle)                             # :86
            justification = int(roi.justification)               # :87
            if justification < 0 or justification > text_roi.RIGHT:
                justification = text_roi.LEFT
            antialias = bool(roi.anti_alias)                     # :88

        position = str(roi.position)                             # :90
        if roi.hyperstack_position:                              # :91-92
            position = f"{roi.channel},{roi.slice},{roi.frame}"
        if position == "0":                                      # :93-94
            position = "none"
        group = str(roi.group)                                   # :97
        if group == "0":                                         # :98-99
            group = "none"

        linec = color_picker.color_to_string(stroke_color)       # :100
        fillc = color_picker.color_to_string(fill_color)         # :101
        if IJ.is_macro():                                        # :102-105
            fillc = "none"
            self.set_positions = False

        digits = 0 if int(stroke_width) == stroke_width else 1   # :106
        gd = GenericDialog(self.title)                           # :107
        if self.show_name:                                       # :108-116
            gd.add_string_field(name_label, name, 20)            # :109
            pos_label = "Position:"                              # :110
            if "," in position or (self.imp is not None and self.imp.is_hyperstack()):
                pos_label = "Position (c,z,t):"                  # :112
            gd.add_string_field(pos_label, position, 20)         # :113
            gd.add_string_field("Group:", group)                 # :114
            gd.add_to_same_row()                                 # :115
            gd.add_message("wwwwwwwwwwww")

        if is_text:                                              # :117-123
            gd.add_string_field("Stroke color:", linec)          # :118
            gd.add_numeric_field("Font size:", stroke_width, digits, 4, "points")  # :119
            angle_digits = 0 if int(angle) == angle else 1       # :120
            gd.add_numeric_field("Angle:", angle, angle_digits, 4, "degrees")  # :121
            gd.set_insets(0, 0, 0)                               # :122
            gd.add_choice("Justification:", JUST_NAMES, JUST_NAMES[justification])  # :123
        elif is_point:                                           # :125-126
            gd.add_string_field("Stroke (point) color:", linec)
        else:                                                    # :127-130
            gd.add_string_field("Stroke color:", linec)          # :128
            gd.add_numeric_field("Width:", stroke_width, digits) # :129

        # `:132-138` (`groupName`, `TextListener` color preview on AWT fields) is UI-only
        # live feedback when editing the `"Group:"` string interactively.

        if not is_line:                                          # :140-150
            if is_point:                                         # :141-145
                ptype = roi.get_point_type()
                gd.add_choice("Point type:", list(POINT_TYPES), POINT_TYPES[ptype])
                psize = roi.get_size()
                gd.add_choice("Size:", list(POINT_SIZES), POINT_SIZES[psize])
            else:
                gd.add_message("")                               # :147
                gd.add_string_field("Fill color:", fillc)        # :148

        ask_show_on_all_slices = (                               # :151
            self.add_to_overlay and self.imp is not None and self.imp.n_slices > 1
        )
        if ask_show_on_all_slices:                               # :152-153
            gd.add_checkbox(
                "Show on all Slices",
                roi.position == 0 and not roi.hyperstack_position,
            )
        if self.add_to_overlay:                                  # :154-155
            gd.add_checkbox("New overlay", False)

        if self.overlay_options:                                 # :156-173
            gd.add_checkbox("Set stack positions", self.set_positions)  # :157
            if self.overlay is not None:                         # :158-171
                size = len(self.overlay)
                gd.set_insets(15, 20, 0)
                if self.imp is not None and self.imp.get_hide_overlay():
                    gd.add_message("Current overlay is hidden")
                else:
                    suffix = "s" if size > 1 else ""
                    gd.add_message(f"Current overlay has {size} element{suffix}")
                gd.set_insets(0, 30, 0)
                gd.add_checkbox("Apply", False)                  # :166
                gd.set_insets(0, 30, 0)
                gd.add_checkbox(                                   # :168
                    "Show labels",
                    self.overlay.get_draw_labels(),
                )
                gd.set_insets(0, 30, 0)
                hide_val = self.imp.get_hide_overlay() if self.imp is not None else False
                gd.add_checkbox("Hide", hide_val)                # :170
            else:
                gd.add_message("No overlay")                     # :172

        if is_text:                                              # :174-175
            gd.add_checkbox("Antialiased text", antialias)

        if self.show_list_coordinates:                           # :176-189
            gd.add_checkbox(f"List coordinates ({len(roi.xs or ())})", self.list_coordinates)
            if self.n_properties > 0:
                gd.add_checkbox(f"List properties ({self.n_properties})", self.list_properties)
            else:
                gd.set_insets(5, 20, 0)
                gd.add_message("No properties")

        if is_text and not is_range:                             # :190-194
            text = text_roi.get_text(roi.text or "")             # :191
            n_lines = len(text_roi.split_lines(text)) + 1        # :192
            gd.add_text_areas(text, None, min(n_lines + 1, 5), 30)  # :193

        if (                                                     # :195-196
            self.show_name
            and name == ""
            and position == "none"
            and group == "none"
            and fillc == "none"
        ):
            gd.set_smart_recording(True)

        gd.show_dialog()                                         # :198
        if gd.was_canceled:                                      # :199-200
            return False

        position2 = ""                                           # :201
        group2 = ""                                              # :202
        if self.show_name:                                       # :203-208
            name = gd.get_next_string()                          # :204
            if not is_range:                                     # :205
                roi.name = name if len(name) > 0 else None
            position2 = gd.get_next_string()                     # :206
            group2 = gd.get_next_string()                        # :207

        linec = gd.get_next_string()                             # :209
        if not is_point:                                         # :210-211
            stroke_width2 = gd.get_next_number()
        if is_text:                                              # :212-215
            angle = gd.get_next_number()                         # :213
            justification = gd.get_next_choice_index()           # :214

        if not is_line:                                          # :216-224
            if is_point:                                         # :217-221
                roi.set_point_type(gd.get_next_choice_index())
                roi.set_size(gd.get_next_choice_index())
            else:
                fillc = gd.get_next_string()                     # :223

        if ask_show_on_all_slices:                               # :225-231
            overlay_on_all_slices = gd.get_next_boolean()        # :226
            if overlay_on_all_slices:                            # :227-228
                roi.set_position(0)
            elif roi.position == 0:                              # :229-230
                roi.set_position_from_image(self.imp)

        apply_to_overlay = False                                 # :232
        new_overlay = gd.get_next_boolean() if self.add_to_overlay else False  # :233
        if self.overlay_options:                                 # :234-254
            self.set_positions = gd.get_next_boolean()           # :235
            if self.overlay is not None:                         # :236-252
                apply_to_overlay = gd.get_next_boolean()         # :237
                labels = gd.get_next_boolean()                   # :238
                hide_overlay = gd.get_next_boolean()             # :239
                if hide_overlay and self.imp is not None:        # :240-242
                    if not self.imp.get_hide_overlay():
                        self.imp.set_hide_overlay(True)
                else:                                            # :243-251
                    self.overlay.draw_labels(labels)             # :244
                    analyzer.draw_labels(labels)                 # :245
                    self.overlay.draw_backgrounds(True)          # :246
                    if self.imp is not None and self.imp.get_hide_overlay():  # :247-248
                        self.imp.set_hide_overlay(False)
                    if not apply_to_overlay and self.imp is not None:  # :249-250
                        self.imp.draw()
            roi.set_position(1 if self.set_positions else 0)     # :253

        if is_text:                                              # :255-256
            antialias = gd.get_next_boolean()
        if self.show_list_coordinates:                           # :257-261
            self.list_coordinates = gd.get_next_boolean()
            if self.n_properties > 0:
                self.list_properties = gd.get_next_boolean()

        stroke_color = images_to_stack.decode(linec, None)       # :262
        fill_color = images_to_stack.decode(fillc, None)         # :263

        if is_text:                                              # :264-275
            if stroke_width2 != stroke_width:                    # :267-269
                roi.text_font = (font[0], font[1], int(stroke_width2))
            roi.angle = float(angle)                             # :271, TextRoi.setAngle
            if angle != 0.0:
                roi.anti_alias = True
            if justification != roi.justification:               # :272-273
                if justification < 0 or justification > text_roi.RIGHT:
                    justification = text_roi.LEFT
                roi.justification = justification
            roi.anti_alias = bool(antialias)                     # :274
            if not is_range:                                     # :275
                new_text = gd.get_next_text()
                if (new_text is not None
                        and text_roi.split_lines(new_text) != text_roi.split_lines(roi.text or "")):
                    roi.text = new_text
        elif stroke_width2 != stroke_width:                      # :276-277
            roi.set_stroke_width(float(stroke_width2))

        roi.set_fill_color(fill_color)                           # :278
        roi.stroke_color = stroke_color                          # :279
        if self.show_name:                                       # :280-283
            self._set_position(roi, position, position2)
            self._set_group(roi, group, group2)
        if new_overlay:                                          # :284
            roi.name = "new-overlay"

        if apply_to_overlay:                                     # :285-304
            if self.imp is None or self.overlay is None:
                return True
            undo.Undo.setup(undo.OVERLAY, self.imp)
            for r in list(self.overlay):
                if stroke_color is not None:
                    r.stroke_color = stroke_color
                if stroke_width2 != stroke_width:
                    r.set_stroke_width(float(stroke_width2))
                r.set_fill_color(fill_color)
                if self.set_positions:
                    if r.position == 0 and not r.hyperstack_position:
                        r.set_position_from_image(self.imp)
                else:
                    r.set_position(0)
            self.imp.update_and_draw()

        if self.list_coordinates:                                # :305-309
            self._list_coordinates(roi)
        if self.list_properties and self.n_properties > 0:       # :311-312
            self._list_properties(roi)
        return True                                              # :313

    def _list_coordinates(self, roi) -> None:
        """`RoiProperties.listCoordinates(Roi)`, `RoiProperties.java:380-413`."""
        if roi is None:                                          # :381
            return
        all_integers = True                                      # :382
        fpx, fpy = roi.float_polygon()                           # :383
        fpx = list(fpx)
        fpy = list(fpy)
        imp = self.imp                                           # :384
        title = "Coordinates"                                    # :385
        if imp is not None:                                      # :386
            cal = imp.calibration                                # :387
            height = imp.height                                  # :388
            for i in range(len(fpx)):                            # :389-392
                fpx[i] = float(cal.get_x(fpx[i]))
                fpy[i] = float(cal.get_y_with_height(fpy[i], height))
            if cal.pixel_width != 1.0 or cal.pixel_height != 1.0:  # :393-394
                all_integers = False
            title = imp.title                                    # :395
        if all_integers:                                         # :397-404
            for xv, yv in zip(fpx, fpy, strict=False):
                if not float(xv).is_integer() or not float(yv).is_integer():
                    all_integers = False
                    break
        rt = results_table.ResultsTable()                        # :405
        rt.set_precision(0 if all_integers else analyzer.precision)  # :406
        for xv, yv in zip(fpx, fpy, strict=False):                             # :407-411
            rt.increment_counter()
            rt.add_value("X", xv)
            rt.add_value("Y", yv)
        rt.show(f"XY_{title}")                                   # :412

    @staticmethod
    def _list_properties(roi) -> None:
        """`RoiProperties.listProperties(Roi)`, `RoiProperties.java:415-420`."""
        props = roi.properties                                   # :416
        if props is None:                                        # :417
            return
        props = props.replace(": ", "\t")                        # :418
        text_window.open_string_window("Properties", "Key\tValue", props, 300, 300)  # :419

    def show_image_dialog(self, name):
        """`RoiProperties.showImageDialog(String)`, `RoiProperties.java:356-378`."""
        roi = self.roi
        zero_transparent = image_roi.get_zero_transparent(roi)   # :358
        gd = GenericDialog("Image ROI Properties")               # :359
        gd.add_string_field("Name:", name, 15)                   # :360
        gd.add_numeric_field("Opacity (0-100%):", image_roi.get_opacity(roi) * 100.0, 0)  # :361
        gd.add_checkbox("Transparent background", zero_transparent)  # :362
        if self.add_to_overlay:                                  # :363-364
            gd.add_checkbox("New Overlay", False)
        gd.show_dialog()                                         # :365
        if gd.was_canceled:                                      # :366-367
            return False
        name = gd.get_next_string()                              # :368
        roi.name = name if len(name) > 0 else None               # :369
        opacity = gd.get_next_number() / 100.0                   # :370
        image_roi.set_opacity(roi, opacity)                      # :371
        zero_transparent2 = gd.get_next_boolean()                # :372
        if zero_transparent != zero_transparent2:                # :373-374
            image_roi.set_zero_transparent(roi, zero_transparent2)
        new_overlay = gd.get_next_boolean() if self.add_to_overlay else False  # :375
        if new_overlay:                                          # :376
            roi.name = "new-overlay"
        return True                                              # :377

    @staticmethod
    def _set_position(roi, pos1, pos2):
        """`RoiProperties.setPosition(Roi, String, String)`, `:316-342`."""
        if pos1 == pos2:                                         # :317-318
            return
        if pos2 in ("none", "0"):                                # :319-321
            roi.set_position(0)
            return
        positions = [p for p in re.split(r"[ ,]+", pos2) if p]   # :323
        if len(positions) == 1:                                  # :324-328
            stack_pos = results_table.parse_double(positions[0])
            if not math.isnan(stack_pos):
                roi.set_position(int(stack_pos))
            return
        if len(positions) == 3:                                  # :330-341
            pos = []
            for p in positions:
                dpos = results_table.parse_double(p)
                if math.isnan(dpos):
                    return
                pos.append(int(dpos))
            roi.set_position(pos[0], pos[1], pos[2])

    @staticmethod
    def _set_group(roi, group1, group2):
        """`RoiProperties.setGroup(Roi, String, String)`, `:344-354`."""
        if group1 == group2:                                     # :345-346
            return
        if group2 in ("none", "0"):                              # :347-349
            roi.group = 0
            return
        group = results_table.parse_double(group2)               # :351
        if not math.isnan(group):                                # :352-353
            roi.group = int(group)
