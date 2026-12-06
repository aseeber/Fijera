"""TRANSCRIPTION — ij/plugin/ChannelArranger.java, `Image > Color > Arrange Channels...`.

353 lines over two classes, one row, and **the arm the reference measured is the error.**
`command-effects.tsv:168` records the same thing on both specimens —
`log=Channel Arranger: Image must have more than one channel` and
`threw=java.lang.RuntimeException: Macro canceled`, 53 ms on each — because neither of ADR
0014's specimens has more than one channel. So the cell grades `:27-30` and nothing else.

`run_static` (`:93-138`), `ChannelArranger.run` (`:24-76`), `text_value_changed` /
`filter_order_text` (`:140-163`), and `ThumbnailsCanvas` (`:167-353`) are transcribed here
with a headless-safe `ui/channel_arranger.py` seam.
"""
from __future__ import annotations

from pyfiji.ij1 import (
    channel_splitter,
    composite_image,
    generic_dialog,
    ij as ij_module,
    image_converter,
    image_processor,
    image_window,
    rgb_stack_merge,
)
from pyfiji.ij1.ij import IJ

#: `:35-36`. **Ten characters for at most nine channels** — the trailing `0` is unreachable
#: through `run` and is ij1's own literal.
DIGITS = "1234567890"

#: `:31-32`'s bound.
MAX_CHANNELS = 9

#: `:174`, `:177-179` — `ThumbnailsCanvas` layout constants.
ICON_SIZE = 100
SEPARATOR_Y = 6
MARGIN_Y = 10
MARGIN_X = 44

#: `:277` — LUT popup items on right/left click of a thumbnail.
POPUP_LUTS = (
    "Grays", "-", "Red", "Green", "Blue", "Yellow", "Magenta", "Cyan",
    "-", "Fire", "Ice", "Spectrum", "3-3-2 RGB", "Red/Green",
)

#: Seam installed by `ui/channel_arranger.py` (or a test) to display the interactive
#: `Arrange Channels` dialog with `ThumbnailsCanvasWidget`.
show_listener = None


def pattern_string(n_channels: int) -> str:
    """`"1234567890".substring(0, nChannels)`, ChannelArranger.java:35.

    One line of ij1 given a name because two fields of the refused dialog are made of it
    and because the literal it slices is a character longer than any call can reach — see
    the module docstring. `patternString` and `allowedDigits` are the same string at
    `:35-36` and diverge afterwards: the keystroke filter rewrites the first as the user
    types and tests against the second (`:144`, `:154`).
    """
    return DIGITS[:n_channels]


def run_static(img, new_order):
    """run, ChannelArranger.java:93-138 — the public static, whole.

        ImagePlus[] channels = ChannelSplitter.split(img);
        ...
        img2 = RGBStackMerge.mergeChannels(channels2, false);

    `new_order` is one-based channel numbers in their new order, exactly as the javadoc's
    `{3,2,1}` example. Named `run_static` rather than `run` because `ChannelArranger.run`
    is the `PlugIn` method one name apart in ij1 and a Python class cannot overload.

    An index outside `1..channels.length` is ij1's `IllegalArgumentException` (`:104-105`)
    and a `ValueError` here — the caller-mistake exception ADR 0018 leaves alone.
    """
    channel = img.position[0]                                     # :94
    slice_n = img.position[1]                                     # :95
    frame = img.position[2]                                       # :96
    channels = channel_splitter.split(img)                        # :97
    n_channels2 = len(new_order)                                  # :98
    if n_channels2 > len(channels):                               # :99-100
        n_channels2 = len(channels)
    channels2 = []
    for i in range(n_channels2):                                  # :102
        index = new_order[i] - 1                                  # :103
        if index < 0 or index >= len(channels):                   # :104-105
            raise ValueError(f"value out of range:{new_order[i]}")
        channels2.append(channels[index])                         # :106
    if n_channels2 == 1:                                          # :109-110
        img2 = channels2[0]
    else:                                                         # :111-112
        img2 = rgb_stack_merge.merge_channels(channels2, False)
    mode2 = composite_image.COLOR                                 # :113
    if img.composite:                                             # :114-115
        mode2 = img.display_mode
    if img2.composite:                                            # :116-117
        composite_image.set_mode(img2, mode2)
    if channel <= n_channels2:                                    # :118
        channel2 = new_order[channel - 1]                         # :119
        img2.set_position(channel2, slice_n, frame)               # :120
    overlay = img.overlay                                         # :122
    if overlay:                                                   # :123
        for roi in overlay:                                       # :124-125
            c = roi.c_position()                                  # :126
            z = roi.z_position()                                  # :127
            t = roi.t_position()                                  # :128
            if 1 <= c <= n_channels2:                             # :129
                roi.set_position(new_order[c - 1], z, t)          # :130
        img2.set_overlay(overlay)                                 # :132
    img2.set_property("Info", img.get_property("Info"))           # :134
    img.changes = False                                           # :135
    img.close()                                                   # :136
    return img2                                                   # :137


class ThumbnailsCanvas:
    """`ChannelArranger.ThumbnailsCanvas`, ChannelArranger.java:167-353."""

    def __init__(self, imp) -> None:
        self.icon_size = ICON_SIZE                                # :174
        self.icon_width = ICON_SIZE                               # :175
        self.icon_height = ICON_SIZE
        self.dx = 0                                               # :176
        self.dy = 0
        self.separator_y = SEPARATOR_Y                            # :177
        self.margin_y = MARGIN_Y                                  # :178
        self.margin_x = MARGIN_X                                  # :179
        self.c_imp = None                                         # :173
        self.n_channels = 0                                       # :180
        self.channel_under_cursor = 0                             # :181
        self.seq = DIGITS                                         # :182
        self.current_channel = 1                                  # :183
        self.current_slice = 1
        self.current_frame = 1
        self.preferred_width = ICON_SIZE
        self.preferred_height = 2 * ICON_SIZE + 30
        if imp is None or not imp.composite:                      # :186-187
            return
        self.c_imp = imp                                          # :188
        c, z, t = imp.position                                    # :191-193
        self.current_channel = c
        self.current_slice = z
        self.current_frame = t
        self.channel_under_cursor = self.current_channel          # :194
        ww, hh = imp.width, imp.height                            # :195-196
        if ww > hh:                                               # :197-200
            self.icon_height = (self.icon_width * hh) // ww
            self.dy = (self.icon_width - self.icon_height) // 2
        if ww < hh:                                               # :201-204
            self.icon_width = (self.icon_height * ww) // hh
            self.dx = (self.icon_height - self.icon_width) // 2
        self.n_channels = imp.n_channels                          # :205
        self.seq = self.seq[:self.n_channels]                     # :206
        self.preferred_width = (self.n_channels + 1) * self.icon_size  # :207
        self.preferred_height = 2 * self.icon_size + 30

    def set_sequence(self, seq: str) -> None:
        """setSequence, ChannelArranger.java:214-216."""
        self.seq = seq

    def get_stack_pos(self) -> tuple[int, int, int]:
        """getStackPos, ChannelArranger.java:218-220."""
        return (self.current_channel, self.current_slice, self.current_frame)

    def new_row_slots(self) -> list[tuple[int, int]]:
        """Return `(channel_number_1based, slot_index_0based)` pairs for the New row (`:251-255`)."""
        slots = []
        for chn in range(1, self.n_channels + 1):
            token = str(chn)
            idx = self.seq.find(token)
            if idx >= 0 and self.seq.find(token, idx + 1) != -1:
                idx = -1
            if idx >= 0:
                slots.append((chn, idx))
        return slots

    def render_thumbnails(self) -> list[tuple[int, object]]:
        """Render resized RGB thumbnail planes for channels `1..n_channels` (`:222-271`)."""
        if self.c_imp is None:
            return []
        saved_mode = self.c_imp.display_mode                      # :225
        if saved_mode == composite_image.COMPOSITE:               # :226-227
            composite_image.set_mode(self.c_imp, composite_image.COLOR)
        thumbs = []
        try:
            for chn in range(1, self.n_channels + 1):             # :234
                self.c_imp.set_position(chn, self.current_slice, self.current_frame)  # :235
                ip_plane = self.c_imp.processor()
                from pyfiji.ij1.image_plus import COLOR_RGB
                if ip_plane.image_type != COLOR_RGB:              # non-RGB -> convert RGB display
                    rgb_arr, _ = self.c_imp.display_image()
                    from pyfiji.ij1.image_processor import Plane
                    ip_plane = Plane(rgb_arr, COLOR_RGB)
                resized = image_processor.resize(
                    ip_plane, self.icon_width, self.icon_height,
                    method=image_processor.BILINEAR,
                )                                                 # :237
                thumbs.append((chn, resized))
        finally:
            if saved_mode == composite_image.COMPOSITE:           # :267-268
                composite_image.set_mode(self.c_imp, saved_mode)
            self.c_imp.set_position(self.current_channel, self.current_slice, self.current_frame)  # :269
        return thumbs

    def channel_at(self, x: int, y: int) -> int:
        """Compute `channelUnderCursor` from pointer coordinates (`mouseMoved`, `:303-328`)."""
        rx = x - self.margin_x                                    # :304
        ry = y - self.margin_y                                    # :305
        if (rx < 0 or rx > self.n_channels * self.icon_size
                or ry < 0 or ry > self.icon_size * 2 + self.separator_y):  # :306
            self.channel_under_cursor = 0                         # :308
            return 0
        chn = rx // self.icon_size + 1                            # :310
        if ry > self.icon_size:                                   # :311
            if chn <= len(self.seq):                              # :312
                digit = self.seq[chn - 1]                         # :313
                chn = DIGITS.find(digit) + 1                      # :314
            else:
                chn = 0                                           # :316
        if ry > 2 * self.icon_size + self.separator_y:            # :319
            chn = 0                                               # :320
        self.channel_under_cursor = chn                           # :322
        return chn

    def mouse_moved(self, x: int, y: int) -> int:
        """mouseMoved, ChannelArranger.java:303-328."""
        return self.channel_at(x, y)

    def mouse_pressed(self, x: int, y: int) -> int:
        """mousePressed, ChannelArranger.java:333-339 — selects `currentChannel` if over one."""
        chn = self.channel_at(x, y)
        if chn > 0:                                               # :334
            self.current_channel = chn                            # :335
        return chn

    def mouse_released(self, x: int, y: int) -> int:
        """mouseReleased, ChannelArranger.java:341-343."""
        return self.mouse_moved(x, y)

    def action_performed(self, cmd: str) -> None:
        """actionPerformed, ChannelArranger.java:294-301 — applies a LUT command to `currentChannel`."""
        if self.c_imp is None or not cmd or cmd == "-":
            return
        self.c_imp.set_position(self.current_channel, self.current_slice, self.current_frame)  # :296
        IJ.run(cmd)                                               # :298


class ChannelArranger:
    """ChannelArranger, ChannelArranger.java:17-165. A `PlugIn` and one public static."""

    def __init__(self) -> None:
        self.thumb_nails: ThumbnailsCanvas | None = None          # :18
        self.pattern_string = ""                                  # :19
        self.allowed_digits = ""                                  # :20
        self.n_channels = 0                                       # :22

    def filter_order_text(self, typed: str) -> str:
        """`textValueChanged`, ChannelArranger.java:140-163."""
        if len(typed) > self.n_channels:                          # :143-146
            return self.pattern_string
        for jj, digit in enumerate(typed):                        # :147
            if digit in typed[jj + 1:]:                           # :149-153
                return self.pattern_string
            if digit not in self.allowed_digits:                  # :154-157
                return self.pattern_string
        self.pattern_string = typed                               # :159
        if self.thumb_nails is not None:                          # :160
            self.thumb_nails.set_sequence(self.pattern_string)
        return self.pattern_string

    def parse_order(self, new_order: str) -> list[int] | None:
        """Validate and parse `new_order` digits (`:52-60, 67-69`)."""
        n_channels2 = len(new_order)                              # :52
        if n_channels2 == 0:                                      # :53-54
            return None
        for ch in new_order:                                      # :55-60
            if not ("0" <= ch <= "9"):
                IJ.error("Channel Arranger", f'Non-digit in new order string: "{new_order}"')
                return None
        return [ord(ch) - 48 for ch in new_order]                 # :67-69

    def run(self, arg: str = ""):
        """ChannelArranger.run, ChannelArranger.java:24-76."""
        imp = IJ.get_image()                                      # :25
        if imp is None:
            return None
        self.n_channels = imp.n_channels                          # :26
        if self.n_channels == 1:                                  # :27
            IJ.error("Channel Arranger",                          # :28
                     "Image must have more than one channel")
            return None                                           # :29
        if self.n_channels > MAX_CHANNELS:                        # :31
            IJ.error("Channel Arranger",                          # :32
                     "This command does not work with more than 9 channels.")
            return None                                           # :33
        self.pattern_string = pattern_string(self.n_channels)     # :35
        self.allowed_digits = self.pattern_string                 # :36
        gd = generic_dialog.GenericDialog("Arrange Channels")     # :37
        self.thumb_nails = ThumbnailsCanvas(imp)                  # :38
        gd.add_string_field("New channel order:", self.allowed_digits)  # :43
        gd.add_help(ij_module.URL2 + "/docs/menus/image.html#arrange")  # :47
        if gd.macro:                                              # :48
            gd.show_dialog()
        elif show_listener is not None:
            show_listener(self, gd)
        else:
            gd.show_dialog()
        if gd.was_canceled:                                       # :49-50
            return None
        new_order = gd.get_next_string()                          # :51
        new_order2 = self.parse_order(new_order)                  # :52-60, :67-69
        if new_order2 is None:
            return None
        if len(new_order2) < self.n_channels:                     # :61-65
            msg = f"The number of channels will be reduced from {self.n_channels} to {len(new_order2)}."
            if not IJ.show_message_with_cancel("Reduce Number of Channels?", msg):
                return None
        win = imp.get_window()                                    # :66
        location = image_window.window_location(win) if win is not None else None
        imp2 = run_static(imp, new_order2)                        # :70
        image_converter._copy_attributes(imp2, imp)               # :71
        if location is not None:                                  # :72-73
            image_window.set_next_location(location[0], location[1])
        imp2.changes = True                                       # :74
        imp2.show()                                               # :75
        return imp2


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

#: The one label this class answers. `IJ_Props.txt` `color03="Arrange Channels..."`.
#:
#: **No `BUILT_LABELS`**, which `executer.is_built`'s `label not in rows` fallthrough makes
#: the right declaration for a one-label module: the click `command-effects.tsv:168`
#: recorded is the guard at `:27-30` and it completes here.
MENU_ROWS = {"Arrange Channels...": ""}               # IJ_Props.txt color03
MENU_COMMAND = ChannelArranger
