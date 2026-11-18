"""TRANSCRIPTION — ij/plugin/PointToolOptions.java, `Edit > Options > Point Tool...`.

223 lines, one menu row (`Point Tool...`, `IJ_Props.txt:110`). Configures point ROI
type (`Hybrid`, `Cross`, `Dot`, `Circle`), selection colour, marker size
(`Tiny`..`XXXL`), auto-measure / auto-next-slice / overlay / ROI-manager options
(when not in multi-point mode), `Label points`, `Show on all slices`, and counter
selection (in multi-point mode).

Initializes `".point.type"` (`0`) and `".point.size"` (`1`) lazily matching
`PointRoi`'s static initializer (`PointRoi.java:61-64`). When a `POINT` ROI is active
under macro mode or label update, mutating `PointRoi`-specific attributes raises
`NotTranscribed` naming `PointRoi` (as `roi_properties.py` does).
"""
from __future__ import annotations

#: `PointRoi.types` / `PointRoi.sizes` (`PointRoi.java:23-24`).
POINT_TYPES = ("Hybrid", "Cross", "Dot", "Circle")
POINT_SIZES = ("Tiny", "Small", "Medium", "Large", "Extra Large", "XXL", "XXXL")

#: `PointRoi.TYPE_KEY` / `SIZE_KEY` (`PointRoi.java:28-29`) and `MAX_COUNTERS` (`:40`).
TYPE_KEY = "point.type"
SIZE_KEY = "point.size"
MAX_COUNTERS = 100

#: `Prefs.SHOW_ALL_POINTS` (`Prefs.java:58`), bit 7 of `prefs.options2`.
SHOW_ALL_POINTS_MASK = 1 << 7

#: `PointRoi` static defaults (`PointRoi.java:35-36, 46`), initialized lazily.
_defaults_loaded = False
_default_type: int = 0
_default_size: int = 1
_default_counter: int = 0

#: `Prefs.pointAddToManager` / `Prefs.pointAddToOverlay` (`Prefs.java:112, 114`).
point_add_to_manager: bool = False
point_add_to_overlay: bool = False

#: `PointToolOptions.gd` (`PointToolOptions.java:14`).
_gd = None

#: `PointToolOptions.help` (`PointToolOptions.java:18-35`).
HELP = (
    "<html>"
    + "<h1>Point Tool</h1>"
    + "<font size=+1>"
    + "<ul>"
    + "<li> Click on a point and drag to move it.<br>"
    + "<li> Alt-click, or control-click, on a point to delete it.<br>"
    + "<li> To delete multiple points, create an area<br>selection while holding down the alt key.<br>"
    + "<li> Press 'alt+y' (<i>Edit&gt;Selection&gt;Properties</i> plus<br>alt key) to display the counts in a results table.<br>"
    + "<li> Press 'm' (<i>Analyze&gt;Measure</i>) to list the counter<br>and stack position associated with each point.<br>"
    + "<li> To measure a subset of the points, move them<br>to an overlay, create a selection and then use<br><i>Image&gt;Overlay&gt;Measure Overlay</i>.<br>"
    + "<li> Use <i>File&gt;Save As&gt;Tiff</i> or <i>File&gt;Save As&gt;Selection</i><br>to save the points and counts.<br>"
    + "<li> Press 'F' (<i>Image&gt;Overlay</i>&gt;Flatten</i>) to create an<br>RGB image with embedded markers for export.<br>"
    + "<li> Hold the shift key down and points will be<br>constrained to a horizontal or vertical line.<br>"
    + "<li> Use <i>Edit&gt;Selection&gt;Select None</i> to delete a<br>multi-point selection.<br>"
    + "<li> Switch to the multi-point tool and use<br><i>Edit&gt;Selection&gt;Restore Selection</i> to restore<br>a deleted multi-point selection.<br>"
    + "</ul>"
    + " <br>"
    + "</font>"
)


def _ensure_point_defaults():
    """`PointRoi` static initializer (`PointRoi.java:61-64`), run lazily."""
    global _defaults_loaded

    if _defaults_loaded:
        return
    from pyfiji.ij1 import prefs

    _defaults_loaded = True
    raw_type = prefs.file_value("." + TYPE_KEY)
    try:
        t = int(float(raw_type)) if raw_type is not None else 0
    except ValueError:
        t = 0
    set_default_type(t)
    raw_size = prefs.file_value("." + SIZE_KEY)
    try:
        s = int(float(raw_size)) if raw_size is not None else 1
    except ValueError:
        s = 1
    set_default_size(s)


def get_default_type() -> int:
    """`PointRoi.getDefaultType()`, `PointRoi.java:544-546`."""
    _ensure_point_defaults()
    return _default_type


def set_default_type(point_type: int) -> None:
    """`PointRoi.setDefaultType(int)`, `PointRoi.java:534-542`."""
    global _default_type

    from pyfiji.ij1 import prefs

    _ensure_point_defaults()
    if 0 <= point_type < len(POINT_TYPES):                                         # PointRoi.java:535
        _default_type = int(point_type)                                            # :536
        prefs.set_string(TYPE_KEY, str(_default_type))                             # :540


def get_default_size() -> int:
    """`PointRoi.getDefaultSize()`, `PointRoi.java:573-575`."""
    _ensure_point_defaults()
    return _default_size


def set_default_size(size: int) -> None:
    """`PointRoi.setDefaultSize(int)`, `PointRoi.java:561-570`."""
    global _default_size

    from pyfiji.ij1 import prefs

    _ensure_point_defaults()
    if 0 <= size < len(POINT_SIZES):                                               # PointRoi.java:563
        _default_size = int(size)                                                  # :564
        prefs.set_string(SIZE_KEY, str(_default_size))                             # :568


def get_counter_choices() -> list[str]:
    """`PointRoi.getCounterChoices()`, `PointRoi.java:851-858`."""
    return [str(i) for i in range(MAX_COUNTERS)]


def _get_no_point_labels() -> bool:
    from pyfiji.ij1 import prefs

    word = prefs.get(prefs.OPTIONS)
    return bool(word & prefs.NO_POINT_LABELS_BIT.mask)


def _set_no_point_labels(value: bool) -> None:
    from pyfiji.ij1 import prefs

    word = prefs.get(prefs.OPTIONS)
    if value:
        word |= prefs.NO_POINT_LABELS_BIT.mask
    else:
        word &= ~prefs.NO_POINT_LABELS_BIT.mask
    prefs.set(prefs.OPTIONS, word)


def _get_show_all_points() -> bool:
    from pyfiji.ij1 import prefs

    return bool(prefs.get(prefs.OPTIONS2) & SHOW_ALL_POINTS_MASK)


def _set_show_all_points(value: bool) -> None:
    from pyfiji.ij1 import prefs

    word = prefs.get(prefs.OPTIONS2)
    if value:
        word |= SHOW_ALL_POINTS_MASK
    else:
        word &= ~SHOW_ALL_POINTS_MASK
    prefs.set(prefs.OPTIONS2, word)


class PointToolOptions:
    """`ij.plugin.PointToolOptions`, `PointToolOptions.java:13-223`."""

    def __init__(self):
        self.multipoint_tool = False                                               # :15
        self.is_macro = False                                                      # :16

    def run(self, arg):
        """`PointToolOptions.run(String)`, `PointToolOptions.java:37-43`."""
        from pyfiji.ij1.ij import IJ

        if _gd is not None and _gd.visible and not IJ.is_macro():                  # :38
            self.update()                                                          # :40
        else:
            self.show_dialog()                                                     # :42

    def show_dialog(self):
        """`PointToolOptions.showDialog()`, `PointToolOptions.java:45-89`."""
        global _gd

        from pyfiji.ij1 import (
            colors,
            gui,
            macro,
            prefs,
            roi as roi_module,
            toolbar,
        )
        from pyfiji.ij1.ij import IJ

        options = macro.get_options() if IJ.is_macro() else None                   # :46
        self.is_macro = options is not None                                        # :47
        legacy_macro = False                                                       # :48
        if self.is_macro:                                                          # :49
            options = options.replace("selection=", "color=")                      # :50
            options = options.replace("marker=", "size=")                          # :51
            options = options.replace("type=Crosshair", "type=Cross")              # :52
            macro.set_options(options)                                             # :53
            legacy_macro = ("auto-" in options) or ("add" in options)              # :54
        self.multipoint_tool = toolbar.MULTI_POINT_MODE and not legacy_macro       # :56
        if self.is_macro and not legacy_macro:                                     # :57
            self.multipoint_tool = True                                            # :58
        sc = roi_module.get_color()                                                # :59
        sname = colors.get_color_name(sc, "Yellow")                                # :60
        point_type = POINT_TYPES[get_default_type()]                               # :63
        size = POINT_SIZES[get_default_size()]                                     # :64
        _gd = gui.new_non_blocking_dialog_without_image("Point Tool")              # :65
        _gd.set_insets(5, 0, 2)                                                    # :66
        _gd.add_choice("Type:", list(POINT_TYPES), point_type)                     # :67
        _gd.add_choice("Color:", colors.get_colors(), sname)                       # :68
        _gd.add_choice("Size:", list(POINT_SIZES), size)                           # :69
        if not self.multipoint_tool:                                               # :70
            _gd.add_checkbox("Auto-measure", prefs.point_auto_measure)             # :71
            _gd.add_checkbox("Auto-next slice", prefs.point_auto_next_slice)       # :72
            _gd.add_checkbox("Add_to overlay", point_add_to_overlay)               # :73
            _gd.add_checkbox("Add to ROI Manager", point_add_to_manager)           # :74
        _gd.set_insets(5, 20, 0)                                                   # :76
        _gd.add_checkbox("Label points", not _get_no_point_labels())               # :77
        _gd.add_checkbox("Show on all slices", _get_show_all_points())             # :78
        if self.multipoint_tool:                                                   # :79
            _gd.set_insets(15, 0, 5)                                               # :80
            choices = get_counter_choices()                                        # :81
            _gd.add_choice("Counter:", choices, choices[self._get_counter()])      # :82
            _gd.set_insets(2, 75, 0)                                               # :83
            _gd.add_message(str(self._get_count(self._get_counter())) + "    ")    # :84
        _gd.add_help(HELP)                                                         # :86
        _gd.add_dialog_listener(self)                                              # :87
        _gd.show_dialog()                                                          # :88

    def dialog_item_changed(self, gd, e):
        """`PointToolOptions.dialogItemChanged(GenericDialog, AWTEvent)`, `:91-178`."""
        global point_add_to_overlay, point_add_to_manager

        from pyfiji.ij1 import colors, prefs, roi as roi_module, toolbar
        from pyfiji.ij1.shortfall import NotTranscribed
        from pyfiji.ij1.window_manager import WindowManager

        redraw = False                                                             # :92
        type_index = gd.get_next_choice_index()                                    # :94
        if type_index != get_default_type():                                       # :95
            set_default_type(type_index)                                           # :96
            redraw = True                                                          # :97
        selection_color = gd.get_next_choice()                                     # :100
        sc = colors.get_color(selection_color, colors.YELLOW)                      # :101
        if sc != roi_module.get_color():                                           # :102
            roi_module.set_color(sc)                                               # :103
            redraw = True                                                          # :104
            if toolbar.get_instance() is not None:                                 # :105-106
                toolbar.repaint_toolbar()
        size_index = gd.get_next_choice_index()                                    # :109
        if size_index != get_default_size():                                       # :110
            set_default_size(size_index)                                           # :111
            redraw = True                                                          # :112
        if not self.multipoint_tool:                                               # :114
            prefs.point_auto_measure = gd.get_next_boolean()                       # :115
            prefs.point_auto_next_slice = gd.get_next_boolean()                    # :116
            point_add_to_overlay = gd.get_next_boolean()                           # :117
            point_add_to_manager = gd.get_next_boolean()                           # :118
            if point_add_to_overlay:                                               # :119
                point_add_to_manager = False                                       # :120
            if prefs.point_auto_next_slice and not point_add_to_manager:           # :121
                prefs.point_auto_measure = True                                    # :122
        update_labels = False                                                      # :124
        no_point_labels = not gd.get_next_boolean()                                # :125
        if no_point_labels != _get_no_point_labels():                              # :126
            redraw = True                                                          # :127
            update_labels = True                                                   # :128
        _set_no_point_labels(no_point_labels)                                      # :130
        show_all_points = gd.get_next_boolean()                                    # :131
        if show_all_points != _get_show_all_points():                              # :132
            redraw = True                                                          # :133
        _set_show_all_points(show_all_points)                                      # :134
        if self.multipoint_tool:                                                   # :135
            counter = gd.get_next_choice_index()                                   # :136
            if counter == 0 or counter != self._get_counter():                     # :137
                self._set_counter(counter)                                         # :138
                redraw = True                                                      # :139
        if self.is_macro:                                                          # :142
            roi = self._get_point_roi()                                            # :143
            if roi is not None:                                                    # :144
                raise NotTranscribed(                                              # :145-148
                    "PointRoi.setPointType/setSize is not transcribed on ij1/roi.py "
                    "(PointToolOptions.java:145-148)")
        if redraw:                                                                 # :151
            imp = None                                                             # :152
            imp_has_point_roi = False                                              # :153
            roi = self._get_point_roi()                                            # :154
            if roi is not None:                                                    # :155
                raise NotTranscribed(                                              # :156-158
                    "PointRoi.setShowLabels is not transcribed on ij1/roi.py "
                    "(PointToolOptions.java:156)")
            if update_labels:                                                      # :160
                imp = WindowManager.current_image                                  # :161
                overlay = imp.overlay if imp is not None else None                 # :162
                if overlay is not None:                                            # :163
                    for r in overlay:                                              # :164-165
                        if r is not None and r.type == roi_module.POINT:           # :166
                            raise NotTranscribed(                                  # :167-169
                                "PointRoi.setShowLabels is not transcribed on "
                                "ij1/roi.py (PointToolOptions.java:168)")
            if imp is not None and imp_has_point_roi:                              # :174
                imp.draw()                                                         # :175
        return True                                                                # :177

    @staticmethod
    def _get_counter() -> int:
        """`PointToolOptions.getCounter()`, `PointToolOptions.java:180-183`."""
        roi = PointToolOptions._get_point_roi()                                    # :181
        return getattr(roi, "counter", 0) if roi is not None else 0                # :182

    @staticmethod
    def _set_counter(counter: int) -> None:
        """`PointToolOptions.setCounter(int)`, `PointToolOptions.java:185-190`."""
        global _default_counter

        roi = PointToolOptions._get_point_roi()                                    # :186
        if roi is not None:                                                        # :187
            roi.counter = int(counter)                                             # :188
        _default_counter = int(counter)                                            # :189

    @staticmethod
    def _get_point_roi():
        """`PointToolOptions.getPointRoi()`, `PointToolOptions.java:192-203`."""
        from pyfiji.ij1 import roi as roi_module
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.current_image                                          # :193
        if imp is None:                                                            # :194
            return None                                                            # :195
        roi = imp.roi                                                              # :196
        if roi is None:                                                            # :197
            return None                                                            # :198
        if roi.type == roi_module.POINT:                                           # :199
            return roi                                                             # :200
        return None                                                                # :202

    @staticmethod
    def _get_count(counter: int) -> int:
        """`PointToolOptions.getCount(int)`, `PointToolOptions.java:205-208`."""
        roi = PointToolOptions._get_point_roi()                                    # :206
        if roi is None:                                                            # :207
            return 0
        counts = getattr(roi, "counts", None)
        return counts[counter] if counts is not None and counter < len(counts) else 0

    @staticmethod
    def update() -> None:
        """`PointToolOptions.update()`, `PointToolOptions.java:210-221`."""
        if _gd is not None and _gd.visible:                                        # :211
            choices = _gd.get_choices()                                            # :212
            if choices is None or len(choices) < 4:                                # :213
                return                                                             # :214
            counter_choice = choices[3]                                            # :215
            counter = PointToolOptions._get_counter()                              # :216
            count = PointToolOptions._get_count(counter)                           # :217
            counter_choice.selected = counter                                      # :218
            label = _gd.get_message()                                              # :219
            if label is not None:
                label.text = str(count)


MENU_ROWS = {"Point Tool...": ""}
MENU_COMMAND = PointToolOptions
