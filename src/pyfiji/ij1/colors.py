"""TRANSCRIPTION — ij/plugin/Colors.java, `Edit > Options > Colors...` and its helpers.

Transcribes the full 324-line class: the two colour-name tables (`COLORS`, `COLORS2`),
`Colors` (`PlugIn` + `ItemListener` for `Edit > Options > Colors...`), and every static
colour converter (`get_color_name`, `get_color`, `decode`, `get_red`/`get_green`/`get_blue`,
`hex_to_color`/`hex_to_color2`, `color_to_string`/`color_to_string2`, `to_color`,
`get_colors`, `wavelength_to_color`).

`toolbar`, `roi`, `window_manager` and `generic_dialog` are imported lazily inside
`Colors.show_dialog` and `Colors.item_state_changed`: `executer` imports this module at
registry build time (because it declares `MENU_ROWS`), and importing `toolbar` or `roi`
at module top level would serve `fcolor`/`bcolor`/`roicolor`/`prefs.options` before
`prefs.load()` can run (`PrefsLoadedTooLate`).
"""
from __future__ import annotations

import math

_UNSET = object()

#: `Colors.colors`, `Colors.java:14` — the thirteen choice names in ij1's order.
COLORS = (
    "red", "green", "blue", "magenta", "cyan", "yellow", "orange",
    "black", "white", "gray", "lightgray", "darkgray", "pink",
)

#: `Colors.colors2`, `Colors.java:15` — capitalized table (note `lightGray`/`darkGray`).
COLORS2 = (
    "Red", "Green", "Blue", "Magenta", "Cyan", "Yellow", "Orange",
    "Black", "White", "Gray", "lightGray", "darkGray", "Pink",
)

#: `java.awt.Color` constants matching `COLORS` / `COLORS2` in order (`Colors.java:90-102`).
AWT_COLORS = (
    (255, 0, 0),      # red
    (0, 255, 0),      # green
    (0, 0, 255),      # blue
    (255, 0, 255),    # magenta
    (0, 255, 255),    # cyan
    (255, 255, 0),    # yellow
    (255, 200, 0),    # orange
    (0, 0, 0),        # black
    (255, 255, 255),  # white
    (128, 128, 128),  # gray
    (192, 192, 192),  # lightGray
    (64, 64, 64),     # darkGray
    (255, 175, 175),  # pink
)

RED, GREEN, BLUE, MAGENTA, CYAN, YELLOW, ORANGE, BLACK, WHITE, GRAY, LIGHT_GRAY, DARK_GRAY, PINK = AWT_COLORS

#: `Colors.gamma`, `Colors.java:18`.
GAMMA = 0.8


def get_color_name(color, default_name, capitalized=None):
    """`Colors.getColorName(Color, String)` (`:80-84`) and
    `getColorName(Color, String, boolean)` (`:88-104`).
    """
    if color is None:                                             # :81
        return default_name
    if capitalized is None:                                       # :82
        capitalized = bool(default_name) and default_name[0].isupper()
    color_names = COLORS2 if capitalized else COLORS              # :89
    c = tuple(color)
    if len(c) == 4:
        if c[3] != 255:
            return default_name
        c = c[:3]
    for name, rgb in zip(color_names, AWT_COLORS):                # :90-102
        if c == rgb:
            return name
    return default_name                                           # :103


def get_color(name, default_color):
    """`Colors.getColor(String, Color)`, `Colors.java:109-130`."""
    if name is None or len(name) < 2:                             # :110-111
        return default_color
    name = name.lower()                                           # :112
    c = default_color                                             # :113
    if COLORS[7] in name:                                         # :114, black
        c = BLACK
    elif COLORS[8] in name:                                       # :115, white
        c = WHITE
    elif COLORS[0] in name:                                       # :116, red
        c = RED
    elif COLORS[2] in name:                                       # :117, blue
        c = BLUE
    elif COLORS[5] in name:                                       # :118, yellow
        c = YELLOW
    elif COLORS[1] in name:                                       # :119, green
        c = GREEN
    elif COLORS[3] in name:                                       # :120, magenta
        c = MAGENTA
    elif COLORS[4] in name:                                       # :121, cyan
        c = CYAN
    elif COLORS[6] in name:                                       # :122, orange
        c = ORANGE
    elif COLORS[12] in name:                                      # :123, pink
        c = PINK
    elif COLORS[9] in name or "grey" in name:                     # :124
        if "light" in name:                                       # :125
            c = LIGHT_GRAY
        elif "dark" in name:                                      # :126
            c = DARK_GRAY
        else:                                                     # :127
            c = GRAY
    return c                                                      # :129


def decode(hex_color, default_color=_UNSET):
    """`Colors.decode(String)` (`:139-141`) and `decode(String, Color)` (`:150-171`)."""
    if default_color is _UNSET:                                   # :139-141
        default_color = GRAY
    if hex_color is None or len(hex_color) < 2:                   # :151-152
        return default_color
    color = get_color(hex_color, None)                            # :153
    if color is None:                                             # :154
        if hex_color.startswith("#"):                             # :155
            hex_color = hex_color[1:]                             # :156
        elif hex_color.startswith("0x"):                          # :157
            hex_color = hex_color[2:]                             # :158
        length = len(hex_color)                                   # :159
        if length not in (6, 8):                                  # :160
            return default_color                                  # :161
        if any(ch not in "0123456789abcdefABCDEF" for ch in hex_color):
            return default_color
        rgba = int(hex_color, 16) & 0xFFFFFFFF                    # :164
        color = ((rgba >> 16) & 0xFF, (rgba >> 8) & 0xFF, rgba & 0xFF)  # :165
    return color                                                  # :170


def get_red(hex_color):
    """`Colors.getRed(String)`, `Colors.java:173-175`."""
    return decode(hex_color, BLACK)[0]                            # :174


def get_green(hex_color):
    """`Colors.getGreen(String)`, `Colors.java:177-179`."""
    return decode(hex_color, BLACK)[1]                            # :178


def get_blue(hex_color):
    """`Colors.getBlue(String)`, `Colors.java:181-183`."""
    return decode(hex_color, BLACK)[2]                            # :182


def hex_to_color(hex_str):
    """`Colors.hexToColor(String)`, `Colors.java:188-193`."""
    if hex_str is None:                                           # :189
        return None
    color = decode(hex_str, None)                                 # :190
    if color is None:                                             # :191
        return None
    return get_color_name(color, None, False)                     # :192


def hex_to_color2(hex_str):
    """`Colors.hexToColor2(String)`, `Colors.java:199-204`."""
    if hex_str is None:                                           # :200
        return None
    color = decode(hex_str, None)                                 # :201
    if color is None:                                             # :202
        return None
    return get_color_name(color, None, True)                      # :203


def _get_hex_string(color):
    """`Colors.getHexString(Color)`, `Colors.java:229-236`."""
    vals = tuple(int(v) for v in color)
    if len(vals) == 4:
        r, g, b, a = vals
        rgb = ((a & 0xFF) << 24) | ((r & 0xFF) << 16) | ((g & 0xFF) << 8) | (b & 0xFF)
    else:
        r, g, b = vals
        rgb = 0xFF000000 | ((r & 0xFF) << 16) | ((g & 0xFF) << 8) | (b & 0xFF)
    is_opaque = (rgb & 0xFF000000) == 0xFF000000                  # :231
    if is_opaque:                                                 # :232
        rgb &= 0x00FFFFFF                                         # :233
    fmt = "%06x" if is_opaque else "%08x"                         # :234
    return fmt % rgb                                              # :235


def color_to_string(color):
    """`Colors.colorToString(Color)`, `Colors.java:208-214`."""
    if color is None:                                             # :209
        return "none"
    s = get_color_name(color, None, False)                        # :210
    if s is None:                                                 # :211
        s = "#" + _get_hex_string(color)                          # :212
    return s                                                      # :213


def color_to_string2(color):
    """`Colors.colorToString2(Color)`, `Colors.java:218-224`."""
    if color is None:                                             # :219
        return "None"
    s = get_color_name(color, None, True)                         # :220
    if s is None:                                                 # :221
        s = "#" + _get_hex_string(color)                          # :222
    return s                                                      # :223


def to_color(red, green, blue):
    """`Colors.toColor(int,int,int)`, `Colors.java:241-245`.

        if (red<0) red=0; if (green<0) green=0; if (blue<0) blue=0;
        if (red>255) red=255; if (green>255) green=255; if (blue>255) blue=255;
        return new Color(red, green, blue);

    **Six `if`s on three lines and no `else`**, so each channel is clamped twice and
    independently; a channel is never wrapped and never errors. `new Color(int,int,int)`
    would have thrown `IllegalArgumentException` on any of the six values this method
    exists to prevent, which is the whole of why it exists.

    A `(r, g, b)` tuple rather than a `java.awt.Color`, because that is what every colour
    in `ij1/` is — `prefs.FCOLOR`'s `parse_color`, `toolbar.FOREGROUND_COLOR` and
    `roi.stroke_color` all carry the triple.
    """
    if red < 0:                                                   # :242
        red = 0
    if green < 0:                                                 # :242
        green = 0
    if blue < 0:                                                  # :242
        blue = 0
    if red > 255:                                                 # :243
        red = 255
    if green > 255:                                               # :243
        green = 255
    if blue > 255:                                                # :243
        blue = 255
    return (red, green, blue)                                     # :244


def get_colors(*more_colors):
    """`Colors.getColors(String...)`, `Colors.java:268-277`."""
    names = []                                                    # :269
    for arg in more_colors:                                       # :270
        if arg is not None and len(arg) > 0 and (not arg[0].isalpha() or arg == "None"):  # :271
            names.append(arg)                                     # :272
    names.extend(COLORS2)                                         # :274-275
    return names                                                  # :276


def wavelength_to_color(wl):
    """`Colors.wavelengthToColor(double)`, `Colors.java:285-322`."""
    if 380 <= wl <= 440:                                          # :287
        attenuation = 0.3 + 0.7 * (wl - 380) / (440 - 380)        # :288
        r = (-(wl - 440) / (440 - 380) * attenuation) ** GAMMA    # :289
        g = 0.0                                                   # :290
        b = (1.0 * attenuation) ** GAMMA                          # :291
    elif 440 <= wl <= 490:                                        # :292
        r = 0.0                                                   # :293
        g = ((wl - 440) / (490 - 440)) ** GAMMA                   # :294
        b = 1.0                                                   # :295
    elif 490 <= wl <= 510:                                        # :296
        r = 0.0                                                   # :297
        g = 1.0                                                   # :298
        b = (-(wl - 510) / (510 - 490)) ** GAMMA                  # :299
    elif 510 <= wl <= 580:                                        # :300
        r = ((wl - 510) / (580 - 510)) ** GAMMA                   # :301
        g = 1.0                                                   # :302
        b = 0.0                                                   # :303
    elif 580 <= wl <= 645:                                        # :304
        r = 1.0                                                   # :305
        g = (-(wl - 645) / (645 - 580)) ** GAMMA                  # :306
        b = 0.0                                                   # :307
    elif 645 <= wl <= 750:                                        # :308
        attenuation = 0.3 + 0.7 * (750 - wl) / (750 - 645)        # :309
        r = (1.0 * attenuation) ** GAMMA                          # :310
        g = 0.0                                                   # :311
        b = 0.0                                                   # :312
    else:                                                         # :313
        r = 0.0                                                   # :314
        g = 0.0                                                   # :315
        b = 0.0                                                   # :316
    r = math.floor(r * 255)                                       # :318
    g = math.floor(g * 255)                                       # :319
    b = math.floor(b * 255)                                       # :320
    return (int(r), int(g), int(b))                               # :321


class Colors:
    """`ij.plugin.Colors`, `Colors.java:13-73, :248-262` (`PlugIn`, `ItemListener`)."""

    def __init__(self):
        self.fchoice = None                                       # :16
        self.bchoice = None                                       # :16
        self.schoice = None                                       # :16
        self.fc2 = None                                           # :17
        self.bc2 = None                                           # :17
        self.sc2 = None                                           # :17

    def run(self, arg):
        """`Colors.run(String)`, `Colors.java:21-23`."""
        self.show_dialog()                                        # :22

    def show_dialog(self):
        """`Colors.showDialog()`, `Colors.java:26-73`."""
        from pyfiji.ij1 import roi as roi_module, toolbar         # noqa: PLC0415
        from pyfiji.ij1.generic_dialog import GenericDialog       # noqa: PLC0415
        from pyfiji.ij1.window_manager import WindowManager       # noqa: PLC0415

        fc = toolbar.get_foreground_color()                       # :27
        fname = get_color_name(fc, "black")                       # :28
        bc = toolbar.get_background_color()                       # :29
        bname = get_color_name(bc, "white")                       # :30
        sc = roi_module.get_color()                               # :31
        sname = get_color_name(sc, "yellow")                      # :32
        gd = GenericDialog("Colors")                              # :33
        gd.add_choice("Foreground:", list(COLORS), fname)         # :34
        gd.add_choice("Background:", list(COLORS), bname)         # :35
        gd.add_choice("Selection:", list(COLORS), sname)          # :36
        choices = gd.get_choices()                                # :37
        if choices is not None:                                   # :38
            self.fchoice = choices[0]                             # :39
            self.bchoice = choices[1]                             # :40
            self.schoice = choices[2]                             # :41
            self.fchoice.item_listener = lambda: self.item_state_changed(self.fchoice)  # :42
            self.bchoice.item_listener = lambda: self.item_state_changed(self.bchoice)  # :43
            self.schoice.item_listener = lambda: self.item_state_changed(self.schoice)  # :44

        gd.show_dialog()                                          # :47
        if gd.was_canceled:                                       # :48
            if self.fc2 != fc:                                    # :49
                toolbar.set_foreground_color(fc)
            if self.bc2 != bc:                                    # :50
                toolbar.set_background_color(bc)
            if self.sc2 != sc:                                    # :51
                roi_module.set_color(sc)                          # :52
                imp = WindowManager.current_image                 # :53
                if imp is not None and imp.roi is not None:       # :54
                    imp.draw()
            return                                                # :56
        fname = gd.get_next_choice()                              # :58
        bname = gd.get_next_choice()                              # :59
        sname = gd.get_next_choice()                              # :60
        self.fc2 = get_color(fname, BLACK)                        # :61
        self.bc2 = get_color(bname, WHITE)                        # :62
        self.sc2 = get_color(sname, YELLOW)                       # :63
        if self.fc2 != fc:                                        # :64
            toolbar.set_foreground_color(self.fc2)
        if self.bc2 != bc:                                        # :65
            toolbar.set_background_color(self.bc2)
        if self.sc2 != sc:                                        # :66
            roi_module.set_color(self.sc2)                        # :67
            imp = WindowManager.current_image                     # :68
            if imp is not None:                                   # :69
                imp.draw()
            if toolbar.get_instance() is not None:                # :70-71
                toolbar.repaint_toolbar()

    def item_state_changed(self, choice):
        """`Colors.itemStateChanged(ItemEvent)`, `Colors.java:248-262`."""
        from pyfiji.ij1 import roi as roi_module, toolbar         # noqa: PLC0415
        from pyfiji.ij1.window_manager import WindowManager       # noqa: PLC0415

        item = choice.items[choice.selected]                      # :250
        color = get_color(item, BLACK)                            # :251
        if choice is self.fchoice:                                # :252
            toolbar.set_foreground_color(color)                   # :253
        elif choice is self.bchoice:                              # :254
            toolbar.set_background_color(color)                   # :255
        elif choice is self.schoice:                              # :256
            roi_module.set_color(color)                           # :257
            imp = WindowManager.current_image                     # :258
            if imp is not None and imp.roi is not None:           # :259
                imp.draw()
            if toolbar.get_instance() is not None:                # :260
                toolbar.repaint_toolbar()


MENU_ROWS = {"Colors...": ""}
MENU_COMMAND = Colors
