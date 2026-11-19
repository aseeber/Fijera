"""TRANSCRIPTION — ij/plugin/RectToolOptions.java, `Edit > Options > Rounded Rect Tool...`.

85 lines, one menu row (`Rounded Rect Tool...`, `IJ_Props.txt:113`). Builds a
non-blocking dialog for `Stroke width:`, `Corner diameter:`, `Color: `, and
`Fill color: `, updating the active rectangle selection (if any), the default
stroke width/color statics, and `Toolbar.setRoundRectArcSize`.

When `corner_diameter > 0`, `dialog_item_changed` writes `".toolbar.arc.size"`
and calls `toolbar.set_tool(toolbar.RECTANGLE)` (`IJ.setTool("roundrect")`),
which reaches `Toolbar.setTool2`'s `NotTranscribed` refusal in `ij1/toolbar.py`.
"""
from __future__ import annotations

#: `Toolbar.CORNER_DIAMETER` (`Toolbar.java:67`).
CORNER_DIAMETER_KEY = "toolbar.arc.size"

#: Static state (`RectToolOptions.java:9-11`).
_gd = None
_default_stroke_width: float = 0.0
_default_stroke_color = None
_arc_size: int | None = None


def get_default_stroke_color():
    """`RectToolOptions.getDefaultStrokeColor()`, `RectToolOptions.java:77-79`."""
    return _default_stroke_color                                                   # :78


def get_default_stroke_width() -> float:
    """`RectToolOptions.getDefaultStrokeWidth()`, `RectToolOptions.java:81-83`."""
    return float(_default_stroke_width)                                            # :82


def _set_round_rect_arc_size(size: int) -> None:
    """`Toolbar.setRoundRectArcSize(int)`, `Toolbar.java:1035-1047`."""
    global _arc_size

    from pyfiji.ij1 import prefs, roi as roi_module, toolbar
    from pyfiji.ij1.window_manager import WindowManager

    if size <= 0:                                                   # Toolbar.java:1036
        rounded = False                                             # Toolbar.java:1037
    else:
        rounded = True
        _arc_size = int(size)                                       # Toolbar.java:1039
        prefs.set_string(CORNER_DIAMETER_KEY, str(_arc_size))       # Toolbar.java:1040
    toolbar.repaint_tool(toolbar.RECTANGLE)                         # Toolbar.java:1042
    imp = WindowManager.current_image                               # Toolbar.java:1043
    roi = imp.roi if imp is not None else None                      # Toolbar.java:1044
    if roi is not None and roi.type == roi_module.RECTANGLE:        # Toolbar.java:1045
        roi.corner_diameter = _arc_size if rounded else 0           # Toolbar.java:1046


class RectToolOptions:
    """`ij.plugin.RectToolOptions`, `RectToolOptions.java:7-85`."""

    def __init__(self):
        self.stroke_color_name = None                                              # :8
        self.fill_color_name = None                                                # :8

    def run(self, arg):
        """`RectToolOptions.run(String)`, `RectToolOptions.java:13-18`."""
        if _gd is not None and _gd.visible:                                        # :14
            pass  # :15 — `gd.toFront()`; GenericDialog has no toFront in headless PyFiji.
        else:
            self.rect_tool_options()                                               # :17

    def rect_tool_options(self):
        """`RectToolOptions.rectToolOptions()`, `RectToolOptions.java:20-49`."""
        global _gd, _default_stroke_color, _default_stroke_width

        from pyfiji.ij1 import colors, gui, prefs, roi as roi_module
        from pyfiji.ij1.window_manager import WindowManager

        if _default_stroke_color is None:                                          # :21
            _default_stroke_color = roi_module.get_color()                         # :22
        stroke_color = _default_stroke_color                                       # :23
        fill_color = None                                                          # :24
        if _default_stroke_width == 0.0:                                           # :25
            _default_stroke_width = 1.0                                            # :26
        stroke_width = _default_stroke_width                                       # :27
        raw_arc = prefs.file_value("." + CORNER_DIAMETER_KEY)                      # :28
        try:
            corner_diameter = int(float(raw_arc)) if raw_arc is not None else 20
        except ValueError:
            corner_diameter = 20
        imp = WindowManager.current_image                                          # :29
        roi = imp.roi if imp is not None else None                                 # :30
        if roi is not None and roi.type == roi_module.RECTANGLE:                   # :31
            stroke_color = roi.stroke_color                                        # :32
            if stroke_color is None:                                               # :33
                stroke_color = roi_module.get_color()                              # :34
            fill_color = roi.fill_color                                            # :35
            stroke_width = roi.stroke_width                                        # :36
            corner_diameter = roi.corner_diameter                                  # :37
        strokec = colors.color_to_string(stroke_color)                             # :39
        fillc = colors.color_to_string(fill_color)                                 # :40

        _gd = gui.new_non_blocking_dialog_without_image("Rounded Rectangle Tool")  # :42
        _gd.add_slider("Stroke width:", 1, 25, int(stroke_width))                  # :43
        _gd.add_slider("Corner diameter:", 0, 200, corner_diameter)                # :44
        _gd.add_string_field("Color: ", strokec)                                   # :45
        _gd.add_string_field("Fill color: ", fillc)                                # :46
        _gd.add_dialog_listener(self)                                              # :47
        _gd.show_dialog()                                                          # :48

    def dialog_item_changed(self, gd, e):
        """`RectToolOptions.dialogItemChanged(GenericDialog, AWTEvent)`, `:51-75`."""
        global _default_stroke_width, _default_stroke_color

        from pyfiji.ij1 import colors, roi as roi_module, toolbar
        from pyfiji.ij1.window_manager import WindowManager

        stroke_width2 = gd.get_next_number()                                       # :52
        corner_diameter2 = int(gd.get_next_number())                               # :53
        strokec2 = gd.get_next_string()                                            # :54
        fillc2 = gd.get_next_string()                                              # :55
        imp = WindowManager.current_image                                          # :56
        roi = imp.roi if imp is not None else None                                 # :57
        stroke_color2 = colors.decode(strokec2, _default_stroke_color)             # :58
        if roi is not None and roi.type == roi_module.RECTANGLE:                   # :59
            roi.set_stroke_width(int(stroke_width2))                               # :60
            roi.corner_diameter = int(corner_diameter2)                            # :61
            stroke_color2 = colors.decode(strokec2, roi.stroke_color)              # :62
            fill_color = colors.decode(fillc2, roi.fill_color)                     # :63
            roi.stroke_color = stroke_color2                                       # :64
            roi.fill_color = fill_color                                            # :65
        _default_stroke_width = stroke_width2                                      # :67
        _default_stroke_color = stroke_color2                                      # :68
        _set_round_rect_arc_size(corner_diameter2)                                 # :69
        if corner_diameter2 > 0:                                                   # :70
            toolbar.set_tool(toolbar.RECTANGLE)                                    # :72
        return True                                                                # :74


MENU_ROWS = {"Rounded Rect Tool...": ""}
MENU_COMMAND = RectToolOptions
