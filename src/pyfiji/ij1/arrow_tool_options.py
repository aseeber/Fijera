"""TRANSCRIPTION — ij/plugin/ArrowToolOptions.java, `Edit > Options > Arrow Tool...`.

84 lines, one menu row (`Arrow Tool...`, `IJ_Props.txt:99`). Switches to the arrow
tool if not already selected (`IJ.setTool("arrow")`), opens a non-blocking dialog
for `Width:`, `Size:`, `Color:`, `Style:`, `Outline`, `Double head`, and
`Keep after adding to overlay`, updates `Arrow` default statics and `Prefs`, and
saves `"arrows.loc"`.

`Arrow Tool...` declares `BUILT_LABELS = ()` (like `avi_writer.py`) because its
first statement (`:20-21`) switches to the arrow tool via `toolbar.set_tool`, which
raises `Toolbar.setTool2`'s `NotTranscribed` refusal in `ij1/toolbar.py` when the
toolbar is not already on the arrow tool. When `arrow_mode` is active (or in tests),
the full dialog and listener run through to the five `.arrow.*` preference writes.
"""
from __future__ import annotations

#: `ArrowToolOptions.LOC_KEY`, `ArrowToolOptions.java:10`.
LOC_KEY = "arrows.loc"

#: `Arrow.*_KEY` (`Arrow.java:10-14`).
STYLE_KEY = "arrow.style"
WIDTH_KEY = "arrow.width"
SIZE_KEY = "arrow.size"
DOUBLE_HEADED_KEY = "arrow.double"
OUTLINE_KEY = "arrow.outline"

#: `ArrowToolOptions.gd` (`ArrowToolOptions.java:9`).
_gd = None

#: `Arrow` default statics (`Arrow.java:17-21`); initialized lazily from `prefs`.
_defaults_loaded = False
_default_style: int = 0
_default_width: float = 2.0
_default_head_size: float = 10.0
_default_double_headed: bool = False
_default_outline: bool = False

#: Mirror of `Toolbar.arrowMode` (`Toolbar.java:112`) for tool-name check at `:20`.
arrow_mode: bool = False


def _ensure_arrow_defaults():
    """`Arrow` static initializer (`Arrow.java:17-21, 31-34`), run lazily."""
    global _defaults_loaded, _default_style, _default_width
    global _default_head_size, _default_double_headed, _default_outline

    if _defaults_loaded:
        return
    from pyfiji.ij1 import arrow as arrow_module, prefs

    _defaults_loaded = True
    raw_style = prefs.file_value("." + STYLE_KEY)
    try:
        _default_style = int(float(raw_style)) if raw_style is not None else arrow_module.FILLED
    except ValueError:
        _default_style = arrow_module.FILLED
    if _default_style < arrow_module.FILLED or _default_style > arrow_module.HEADLESS:
        _default_style = arrow_module.FILLED
    raw_width = prefs.file_value("." + WIDTH_KEY)
    try:
        _default_width = float(raw_width) if raw_width is not None else 2.0
    except ValueError:
        _default_width = 2.0
    raw_size = prefs.file_value("." + SIZE_KEY)
    try:
        _default_head_size = float(int(float(raw_size))) if raw_size is not None else 10.0
    except ValueError:
        _default_head_size = 10.0
    raw_double = prefs.file_value("." + DOUBLE_HEADED_KEY)
    _default_double_headed = (raw_double == "true") if raw_double is not None else False
    raw_outline = prefs.file_value("." + OUTLINE_KEY)
    _default_outline = (raw_outline == "true") if raw_outline is not None else False


def get_default_width() -> float:
    _ensure_arrow_defaults()
    return _default_width


def set_default_width(width: float) -> None:
    global _default_width

    _ensure_arrow_defaults()
    _default_width = float(width)


def get_default_head_size() -> float:
    _ensure_arrow_defaults()
    return _default_head_size


def set_default_head_size(size: float) -> None:
    global _default_head_size

    _ensure_arrow_defaults()
    _default_head_size = float(size)


def get_default_style() -> int:
    _ensure_arrow_defaults()
    return _default_style


def set_default_style(style: int) -> None:
    global _default_style

    _ensure_arrow_defaults()
    _default_style = int(style)


def get_default_outline() -> bool:
    _ensure_arrow_defaults()
    return _default_outline


def set_default_outline(b: bool) -> None:
    global _default_outline

    _ensure_arrow_defaults()
    _default_outline = bool(b)


def get_default_double_headed() -> bool:
    _ensure_arrow_defaults()
    return _default_double_headed


def set_default_double_headed(b: bool) -> None:
    global _default_double_headed

    _ensure_arrow_defaults()
    _default_double_headed = bool(b)


class ArrowToolOptions:
    """`ij.plugin.ArrowToolOptions`, `ArrowToolOptions.java:7-84`."""

    def __init__(self):
        self.color_name = None                                                     # :8

    def run(self, arg):
        """`ArrowToolOptions.run(String)`, `ArrowToolOptions.java:12-17`."""
        if _gd is not None and _gd.visible:                                        # :13
            pass  # :14 — `gd.toFront()`; GenericDialog has no toFront in headless PyFiji.
        else:
            self.arrow_tool_options()                                              # :16

    def arrow_tool_options(self):
        """`ArrowToolOptions.arrowToolOptions()`, `ArrowToolOptions.java:19-43`."""
        global _gd

        from pyfiji.ij1 import arrow as arrow_module, colors, gui, prefs, toolbar

        if not (toolbar.get_tool_id() == toolbar.LINE and arrow_mode):             # :20
            toolbar.set_tool(toolbar.LINE)                                         # :21
        width = get_default_width()                                                # :22
        head_size = get_default_head_size()                                        # :23
        color = toolbar.get_foreground_color()                                     # :24
        self.color_name = colors.color_to_string2(color)                           # :25
        style = get_default_style()                                                # :26
        _gd = gui.new_non_blocking_dialog_without_image("Arrow Tool")              # :27
        _gd.add_slider("Width:", 1, 50, int(width))                                # :28
        _gd.add_slider("Size:", 0, 50, head_size)                                  # :29
        _gd.add_choice("Color:", colors.get_colors(self.color_name),
                       self.color_name)                                            # :30
        _gd.add_choice("Style:", list(arrow_module.STYLES),
                       arrow_module.STYLES[style])                                 # :31
        _gd.add_checkbox("Outline", get_default_outline())                         # :32
        _gd.add_checkbox("Double head", get_default_double_headed())               # :33
        _gd.add_checkbox("Keep after adding to overlay",
                         prefs.keep_arrow_selections)                              # :34
        _gd.add_dialog_listener(self)                                              # :35
        loc = prefs.get_location(LOC_KEY)                                          # :36
        if loc is not None:                                                        # :37
            _gd.center_dialog = False                                              # :38
            _gd.set_location(loc[0], loc[1])                                       # :39
        _gd.show_dialog()                                                          # :41
        save_loc = _gd.location if _gd.location is not None else (0, 0)
        prefs.save_location(LOC_KEY, save_loc)                                     # :42

    def dialog_item_changed(self, gd, e):
        """`ArrowToolOptions.dialogItemChanged(GenericDialog, AWTEvent)`, `:45-82`."""
        from pyfiji.ij1 import colors, prefs, toolbar
        from pyfiji.ij1.shortfall import NotTranscribed
        from pyfiji.ij1.window_manager import WindowManager

        width2 = gd.get_next_number()                                              # :46
        head_size2 = gd.get_next_number()                                          # :47
        color_name2 = gd.get_next_choice()                                         # :48
        style2 = gd.get_next_choice_index()                                        # :49
        outline2 = gd.get_next_boolean()                                           # :50
        double_headed2 = gd.get_next_boolean()                                     # :51
        prefs.keep_arrow_selections = gd.get_next_boolean()                        # :52
        if self.color_name is not None and color_name2 != self.color_name:         # :53
            color = colors.decode(color_name2, None)                               # :54
            toolbar.set_foreground_color(color)                                    # :55
        self.color_name = color_name2                                              # :57
        set_default_width(width2)                                                  # :58
        set_default_head_size(head_size2)                                          # :59
        set_default_style(style2)                                                  # :60
        set_default_outline(outline2)                                              # :61
        set_default_double_headed(double_headed2)                                  # :62
        imp = WindowManager.current_image                                          # :63
        if imp is None:                                                            # :64
            return True
        roi = imp.roi                                                              # :65
        if roi is None:                                                            # :66
            return True
        if getattr(roi, "is_arrow", False):                                        # :67
            raise NotTranscribed(                                                  # :68-75
                "ij.gui.Arrow instance methods (setHeadSize, setStyle, setOutline, "
                "setDoubleHeaded) are not transcribed in ij1/arrow.py yet "
                "(ArrowToolOptions.java:67-75)")
        prefs.set_string(STYLE_KEY, str(int(style2)))                              # :76
        prefs.set_string(WIDTH_KEY, str(float(width2)))                            # :77
        prefs.set_string(SIZE_KEY, str(float(head_size2)))                         # :78
        prefs.set_string(OUTLINE_KEY, "true" if outline2 else "false")             # :79
        prefs.set_string(DOUBLE_HEADED_KEY, "true" if double_headed2 else "false")  # :80
        return True                                                                # :81


MENU_ROWS = {"Arrow Tool...": ""}
MENU_COMMAND = ArrowToolOptions
BUILT_LABELS = ()
