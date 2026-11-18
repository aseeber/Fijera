"""TRANSCRIPTION — ij/plugin/AppearanceOptions.java, `Edit > Options > Appearance...`.

189 lines, one menu row (`Appearance...`, `IJ_Props.txt:98`). Presents the appearance
checkboxes (`Interpolate zoomed images`, `Open images at 100%`, `Black canvas`,
`No image border`, `Use inverting lookup table`, `Auto contrast stacks`,
`IJ window always on top`, and on Linux `Cancel button on right`), `16-bit range:`
choice, `Menu font size:` (non-macOS), and `GUI scale (0.5-3.0):`.

Changes apply live via `DialogListener` and are rolled back on Cancel; `GUI scale` writes
both `prefs.GUI_SCALE` and the dotted `.gui.scale` key (`Prefs.java:730`).
"""
from __future__ import annotations

import math

from pyfiji.ij1.shortfall import NotTranscribed  # noqa: F401 — kept for consistency

#: `Prefs.java:43, 46, 60` — option word bits not declared on `prefs.py`.
INTERPOLATE_MASK = 1 << 2
NO_BORDER_MASK = 1 << 16
CANCEL_BUTTON_ON_RIGHT_MASK = 1 << 10

#: `Prefs.alwaysOnTop` (`Prefs.java:172`) — bare static boolean, never persisted.
always_on_top: bool = False


def _get_option_bit(word_key, mask):
    from pyfiji.ij1 import prefs

    return bool(prefs.get(word_key) & mask)


def _set_option_bit(word_key, mask, value):
    from pyfiji.ij1 import prefs

    word = prefs.get(word_key)
    if value:
        word |= mask
    else:
        word &= ~mask
    prefs.set(word_key, word)


def _set_gui_scale(scale):
    """`Prefs.setGuiScale(double)`, `Prefs.java:727-733`."""
    from pyfiji.ij1 import prefs

    if 0.5 <= scale <= 3.0:                                       # Prefs.java:728
        prefs.set(prefs.GUI_SCALE, float(scale))                  # :729
        prefs.set_string("gui.scale", str(float(scale)))          # :730


def _get_menu_font_size():
    """`Menus.getFontSize()`, `Menus.java:1655-1657`."""
    from pyfiji.ij1 import prefs

    return int(prefs.get(prefs.MENU_SIZE))                        # Menus.java:1656


def _set_menu_font_size(size):
    """`Menus.setFontSize(int)`, `Menus.java:1647-1651`."""
    from pyfiji.ij1 import prefs

    if size < 9 and size != 0:                                    # Menus.java:1648
        size = 9
    if size > 24:                                                 # Menus.java:1649
        size = 24
    prefs.set(prefs.MENU_SIZE, int(size))                         # Menus.java:1650


def _java_int(value):
    """Java `(int)(double)` narrowing cast, turning NaN into 0."""
    if math.isnan(value):
        return 0
    if value >= 2147483647.0:
        return 2147483647
    if value <= -2147483648.0:
        return -2147483648
    return int(value)


class AppearanceOptions:
    """`ij.plugin.AppearanceOptions`, `AppearanceOptions.java:12-189`."""

    def __init__(self):
        from pyfiji.ij1 import contrast_adjuster, prefs

        self.interpolate = _get_option_bit(prefs.OPTIONS, INTERPOLATE_MASK)        # :13
        self.open100 = prefs.bit(prefs.ONE_HUNDRED_PERCENT_BIT)                    # :14
        self.black = prefs.bit(prefs.BLACK_CANVAS_BIT)                             # :15
        self.no_border = _get_option_bit(prefs.OPTIONS, NO_BORDER_MASK)            # :16
        self.inverting = prefs.bit(prefs.USE_INVERTING_LUT_BIT)                    # :17
        self.range_index = contrast_adjuster.get_16bit_range_index(                # :18
            contrast_adjuster.default_16bit_range())
        self.luts = self._get_luts()                                               # :19
        self.menu_font_size = _get_menu_font_size()                                # :20
        self.save_scale = prefs.get(prefs.GUI_SCALE)                               # :21
        self.redrawn = False                                                       # :22
        self.repainted = False                                                     # :22

    def run(self, arg):
        """`AppearanceOptions.run(String)`, `AppearanceOptions.java:24-26`."""
        self.show_dialog()                                                         # :25

    def show_dialog(self):
        """`AppearanceOptions.showDialog()`, `AppearanceOptions.java:28-110`."""
        from pyfiji.ij1 import (
            composite_image,
            contrast_adjuster,
            hyper_stack_converter,
            prefs,
            recorder,
        )
        from pyfiji.ij1.generic_dialog import GenericDialog
        from pyfiji.ij1.ij import IJ, URL2
        from pyfiji.ij1.image_plus import GRAY16
        from pyfiji.ij1.window_manager import WindowManager

        ranges = list(contrast_adjuster.SIXTEEN_BIT_RANGES)                        # :29
        gd = GenericDialog("Appearance")                                           # :30
        gd.add_checkbox("Interpolate zoomed images",                               # :31
                        _get_option_bit(prefs.OPTIONS, INTERPOLATE_MASK))
        gd.add_checkbox("Open images at 100%",                                     # :32
                        prefs.bit(prefs.ONE_HUNDRED_PERCENT_BIT))
        gd.add_checkbox("Black canvas", prefs.bit(prefs.BLACK_CANVAS_BIT))         # :33
        gd.add_checkbox("No image border",                                         # :34
                        _get_option_bit(prefs.OPTIONS, NO_BORDER_MASK))
        gd.add_checkbox("Use inverting lookup table",                              # :35
                        prefs.bit(prefs.USE_INVERTING_LUT_BIT))
        gd.add_checkbox("Auto contrast stacks", prefs.get(prefs.AUTO_CONTRAST))    # :36
        gd.add_checkbox("IJ window always on top", always_on_top)                  # :37
        if IJ.is_linux():                                                          # :38
            gd.add_checkbox("Cancel button on right",                              # :39
                            _get_option_bit(prefs.OPTIONS2, CANCEL_BUTTON_ON_RIGHT_MASK))
        gd.add_choice("16-bit range:", ranges, ranges[self.range_index])           # :40
        font = ("SansSerif", 9)                                                    # :41
        if not IJ.is_mac_osx():                                                    # :42
            gd.set_insets(0, 0, 0)                                                 # :43
            gd.add_numeric_field("Menu font size:", _get_menu_font_size(),         # :44
                                 0, 4, "points")
            if IJ.is_windows():                                                    # :45
                gd.set_insets(2, 30, 5)                                            # :46
                gd.add_message("Setting size>17 may not work on Windows", font)    # :47
        gd.set_insets(0, 0, 0)                                                     # :50
        gd.add_numeric_field("GUI scale (0.5-3.0):", prefs.get(prefs.GUI_SCALE),   # :51
                             2, 5, "")
        gd.set_insets(2, 20, 0)                                                    # :52
        gd.add_message(                                                            # :53
            "Set to 1.5 to double size of tool icons, or 2.5 to triple", font)
        gd.add_help(URL2 + "/docs/menus/edit.html#appearance")                     # :54
        gd.add_dialog_listener(self)                                               # :55
        gd.show_dialog()                                                           # :56
        if gd.was_canceled:                                                        # :57
            _set_option_bit(prefs.OPTIONS, INTERPOLATE_MASK, self.interpolate)     # :58
            _set_option_bit(prefs.OPTIONS, prefs.ONE_HUNDRED_PERCENT_BIT.mask,
                            self.open100)                                          # :59
            _set_option_bit(prefs.OPTIONS, prefs.BLACK_CANVAS_BIT.mask,
                            self.black)                                            # :60
            _set_option_bit(prefs.OPTIONS, NO_BORDER_MASK, self.no_border)         # :61
            _set_option_bit(prefs.OPTIONS, prefs.USE_INVERTING_LUT_BIT.mask,
                            self.inverting)                                        # :62
            _set_gui_scale(self.save_scale)                                        # :63
            if self.redrawn:                                                       # :64
                self.draw()
            if self.repainted:                                                     # :65
                self.repaint_window()
            _set_option_bit(prefs.OPTIONS, prefs.ONE_HUNDRED_PERCENT_BIT.mask,
                            self.open100)                                          # :66
            if self.range_index != contrast_adjuster.get_16bit_range_index(        # :67
                    contrast_adjuster.default_16bit_range()):
                contrast_adjuster.set_16bit_range(self.range_index)                # :68
                imp = WindowManager.current_image                                  # :69
                cal = imp.calibration if imp is not None else None                 # :70
                if (imp is not None and imp.image_type == GRAY16
                        and not cal.is_signed_16bit()):                            # :71
                    imp.reset_display_range()                                      # :72
                    if (self.range_index == 0
                            and hyper_stack_converter.is_composite(imp)
                            and self.luts is not None):                            # :73
                        composite_image.set_luts(imp, self.luts)                   # :74
                    imp.update_and_draw()                                          # :75
            return                                                                 # :78
        message_shown = False                                                      # :80
        scale = prefs.get(prefs.GUI_SCALE)                                         # :81
        if scale != self.save_scale:                                               # :82
            if not IJ.is_mac_osx():                                                # :83
                IJ.show_message("Appearance",                                      # :84
                                'Restart ImageJ to resize "ImageJ" window')
                message_shown = True                                               # :85
            # :86-90 — `IJ.getInstance().resize()` on macOS.
        font_size_changed = self.menu_font_size != _get_menu_font_size()           # :92
        if font_size_changed:                                                      # :93
            _set_menu_font_size(self.menu_font_size)                               # :94
        if not message_shown and font_size_changed and not IJ.is_mac_osx():        # :95
            IJ.show_message("Appearance",                                          # :96
                            "Restart ImageJ to use the new font size")
        if prefs.bit(prefs.USE_INVERTING_LUT_BIT):                                 # :97
            IJ.show_message(                                                       # :98-100
                "Appearance",
                'The "Use inverting lookup table" option is set. Newly opened\n'
                + "8-bit images will use an inverting LUT (white=0, black=255).")
        range_ = contrast_adjuster.default_16bit_range()                           # :102
        if range_ > 0 and recorder.recording:                                      # :103
            if recorder.script_mode():                                             # :104
                recorder.record_call(                                              # :105
                    f"ImagePlus.setDefault16bitRange({range_});")
            else:
                recorder.record_string(                                            # :107
                    f'call("ij.ImagePlus.setDefault16bitRange", {range_});\n')

    def dialog_item_changed(self, gd, e):
        """`AppearanceOptions.dialogItemChanged(GenericDialog, AWTEvent)`, `:112-155`."""
        global always_on_top

        from pyfiji.ij1 import (
            composite_image,
            contrast_adjuster,
            hyper_stack_converter,
            prefs,
        )
        from pyfiji.ij1.ij import IJ
        from pyfiji.ij1.image_plus import GRAY16
        from pyfiji.ij1.window_manager import WindowManager

        if IJ.is_mac_osx():                                                        # :113
            IJ.wait(100)
        interpolate = gd.get_next_boolean()                                        # :114
        _set_option_bit(prefs.OPTIONS, prefs.ONE_HUNDRED_PERCENT_BIT.mask,
                        gd.get_next_boolean())                                     # :115
        black_canvas = gd.get_next_boolean()                                       # :116
        no_border = gd.get_next_boolean()                                          # :117
        _set_option_bit(prefs.OPTIONS, prefs.USE_INVERTING_LUT_BIT.mask,
                        gd.get_next_boolean())                                     # :118
        prev_always_on_top = always_on_top                                         # :119
        prefs.set(prefs.AUTO_CONTRAST, gd.get_next_boolean())                      # :120
        always_on_top = gd.get_next_boolean()                                      # :121
        if IJ.is_linux():                                                          # :122
            _set_option_bit(prefs.OPTIONS2, CANCEL_BUTTON_ON_RIGHT_MASK,
                            gd.get_next_boolean())                                 # :123
        if not IJ.is_mac_osx():                                                    # :124
            self.menu_font_size = _java_int(gd.get_next_number())                  # :125
        _set_gui_scale(gd.get_next_number())                                       # :126
        if interpolate != _get_option_bit(prefs.OPTIONS, INTERPOLATE_MASK):        # :127
            _set_option_bit(prefs.OPTIONS, INTERPOLATE_MASK, interpolate)          # :128
            self.draw()                                                            # :129
        if black_canvas != prefs.bit(prefs.BLACK_CANVAS_BIT):                      # :131
            _set_option_bit(prefs.OPTIONS, prefs.BLACK_CANVAS_BIT.mask,
                            black_canvas)                                          # :132
            self.repaint_window()                                                  # :133
        if no_border != _get_option_bit(prefs.OPTIONS, NO_BORDER_MASK):            # :135
            _set_option_bit(prefs.OPTIONS, NO_BORDER_MASK, no_border)              # :136
            self.repaint_window()                                                  # :137
        if always_on_top != prev_always_on_top:                                    # :139
            pass  # :140-141 — `IJ.getInstance().setAlwaysOnTop(...)`; no AWT ImageJ frame.
        range_index2 = gd.get_next_choice_index()                                  # :143
        range1 = contrast_adjuster.default_16bit_range()                           # :144
        range2 = contrast_adjuster.set_16bit_range(range_index2)                   # :145
        imp = WindowManager.current_image                                          # :146
        cal = imp.calibration if imp is not None else None                         # :147
        if (range1 != range2 and imp is not None and imp.image_type == GRAY16
                and not cal.is_signed_16bit()):                                    # :148
            imp.reset_display_range()                                              # :149
            if (range_index2 == 0 and hyper_stack_converter.is_composite(imp)
                    and self.luts is not None):                                    # :150
                composite_image.set_luts(imp, self.luts)                           # :151
            imp.update_and_draw()                                                  # :152
        return True                                                                # :154

    def _get_luts(self):
        """`AppearanceOptions.getLuts()`, `AppearanceOptions.java:157-162`."""
        from pyfiji.ij1 import hyper_stack_converter
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.current_image                                          # :158
        if (imp is None or imp.bit_depth != 16
                or not hyper_stack_converter.is_composite(imp)):                   # :159
            return None                                                            # :160
        return imp.get_luts()                                                      # :161

    def draw(self):
        """`AppearanceOptions.draw()`, `AppearanceOptions.java:164-169`."""
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.current_image                                          # :165
        if imp is not None:                                                        # :166
            imp.draw()                                                             # :167
        self.redrawn = True                                                        # :168

    def repaint_window(self):
        """`AppearanceOptions.repaintWindow()`, `AppearanceOptions.java:171-187`."""
        from pyfiji.ij1.window_manager import WindowManager

        imp = WindowManager.current_image                                          # :172
        if imp is not None:                                                        # :173
            if imp.win is not None:                                                # :174-175
                imp.repaint_window()                                               # :183
        self.repainted = True                                                      # :186


MENU_ROWS = {"Appearance...": ""}
MENU_COMMAND = AppearanceOptions
