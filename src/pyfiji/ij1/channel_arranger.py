"""TRANSCRIPTION — ij/plugin/ChannelArranger.java, `Image > Color > Arrange Channels...`.

353 lines over two classes, one row, and **the arm the reference measured is the error.**
`command-effects.tsv:168` records the same thing on both specimens —
`log=Channel Arranger: Image must have more than one channel` and
`threw=java.lang.RuntimeException: Macro canceled`, 53 ms on each — because neither of ADR
0014's specimens has more than one channel. So the cell grades `:27-30` and nothing else,
which is [#335](https://github.com/aseeber/PyFiji/issues/335)'s recurring finding: three of
this submenu's four non-window rows are measured reaching a type guard.

TWO GUARDS, AND THE SECOND ONE MAKES A CHARACTER OF THE FIRST UNREACHABLE
=========================================================================
`:27-30` refuses one channel and `:31-34` refuses more than nine. Between them sits

    patternString = "1234567890".substring(0, nChannels);           // :35

— a ten-character literal sliced by a number the line above has just bounded to **2..9**.
So the `0` at the end of that string can never be taken, and the string is never longer
than `"123456789"`. It is ij1's, it is harmless, and it is the kind of thing only reading
the source says: a reader who met `allowedDigits` first would conclude that `0` names a
tenth channel, and `textValueChanged` (`:154`) then tests membership in exactly this
string. `ALLOWED_DIGITS` below is the bounded form with the dead character kept, so the
transcription says what ij1 says rather than what ij1 means.

WHAT IS BUILT, AND WHAT THE DIALOG ARM WAITS ON
===============================================
Both guards, and the public static the class is documented by. What refuses is the dialog
between them (`:37-48`), and it is **not** a `GenericDialog` PyFiji lacks fields for: it is
one `addStringField` plus `addHelp` plus a `Panel` holding a `ThumbnailsCanvas`
(`:38-41`), an AWT `Canvas` subclass that renders every channel as a 100 px icon into an
off-screen `Image` it draws with a `Graphics` of its own (`:167-177`) and lets the user
drag them into a new order. `GenericDialog.addPanel` has no counterpart here and the
canvas behind it is the same rasterisation `ij1/lut_viewer.py` refuses on.

The row is still **built**, because `executer.is_built` asks what the *recorded* click
does: this one reaches `:28` and completes. `gel_analyzer.BUILT_LABELS`' rule and
`Select First Lane`'s precedent — a label whose measured arm runs is built even where
another arm of the same method raises.

THE STATIC IS TRANSCRIBED WHOLE AND STOPS AT ITS THIRD STATEMENT
================================================================
`run(ImagePlus, int[])` (`:93-138`) is the class's documented API — the javadoc's own
example reverses `FluorescentCells`' three channels — and every line of it is here. It
stops where `ChannelSplitter.split` stops, on the three-argument `IJ.run`
(`channel_splitter.SPLIT_GREYS_ABSENT`), because a composite is exactly the input that walks
that arm. Transcribed anyway rather than refused at the top, for
[#388](https://github.com/aseeber/PyFiji/issues/388)'s reason inverted: building the thing
a refusal names moves the refusal one call down, and a static written now is the difference
between one ticket and two on the day that door lands.

**And that is exactly what happened**: this sentence named `ij.plugin.HyperStackReducer` until
[#317](https://github.com/aseeber/PyFiji/issues/317) transcribed the class, at which point the
refusal moved one call down and this static did not have to be written twice. What it did
*not* do is make this arm work — the splitter had a second wall behind the first.

Four things in it are worth the reading:

1. **A shorter order string deletes channels.** `nChannels2 = newOrder.length` (`:98`) and
   the result is built from that many, so `"13"` on a four-channel image is a two-channel
   image. The row asks first (`:61-65`, `IJ.showMessageWithCancel`) and the static does
   not.
2. **A single surviving channel is not merged at all** (`:109-110`) — it is the split
   channel itself, so it comes back as a plain `ImagePlus` and the `isComposite` test below
   it is false. `RGBStackMerge.mergeChannels` is the arm for two or more.
3. **The overlay is re-numbered in place and then installed on the copy** (`:122-133`), so
   the source's own overlay is mutated by a call that was supposed to return a new image.
   It is the source's last act — `:135-136` closes it — which is the only reason nothing
   observes it.
4. **`setProperty("Info", ...)` is unconditional** (`:134`), where `RGBStackConverter` and
   `ChannelSplitter` both guard the same copy on `info!=null`. So this one writes a null
   where the others skip, and `ImagePlus.setProperty(key, null)` is ij1's *delete*.

WHAT IS NOT TRANSCRIBED
=======================
* `GenericDialog.addPanel` and `ThumbnailsCanvas` (`:38-41`, `:167-353`) — the dialog arm
  refuses by name.
* `orderField`/`TextListener` and `textValueChanged` (`:44-46`, `:140-163`) — the
  keystroke filter that rejects a repeated or out-of-range digit by restoring
  `patternString`. Below the refusal, and it has no widget to listen to.
* `IJ.showMessageWithCancel` (`:63`) — the reduce-channels confirmation, a modal message
  box, below the refusal.
* `ImagePlus.copyAttributes` and `ImageWindow.setNextLocation` (`:71-73`) — below the
  refusal.
"""
from __future__ import annotations

from pyfiji.ij1 import channel_splitter, composite_image, rgb_stack_merge
from pyfiji.ij1.ij import IJ
from pyfiji.ij1.shortfall import NotTranscribed

#: `:35-36`. **Ten characters for at most nine channels** — see the module docstring; the
#: trailing `0` is unreachable through `run` and is ij1's own literal.
DIGITS = "1234567890"

#: `:31-32`'s bound, kept as a name because two things read it: the guard, and the slice
#: that builds `allowedDigits`.
MAX_CHANNELS = 9

#: The dialog arm, named where the arm is. Not a `MENU_GAPS` entry and therefore not a
#: `command_survey.MECHANISM_NAMES` name: the row this module registers is built — its
#: measured click is the guard at `:28` — so declaring a mechanism here would put a name in
#: the queue with no refused row behind it. `channel_splitter.SPLIT_GREYS_ABSENT`'s rule.
#:
#: **Narrowed by [#553](https://github.com/aseeber/PyFiji/issues/553)**, which built
#: `addPanel` and left this sentence naming an absence that is not one. Its last clause read
#: *"ij1/generic_dialog.py has every field this dialog asks for and no way to put a
#: component between them"*; there is a way now (`generic_dialog.add_panel`,
#: `new_panel`, `new_button`), and what it cannot make is the component itself — a `Canvas`
#: subclass with a `paint` of its own and a mouse listener, which is a different kind of
#: thing from a `FlowLayout` of `Button`s and is why this sentence survives the landing at
#: all. #549's rule in the narrowing direction rather than the re-aiming one.
PANEL_ABSENT = (
    "ij.plugin.ChannelArranger.ThumbnailsCanvas, which Arrange Channels... builds "
    "before it shows its dialog (ChannelArranger.java:38-41): an AWT Canvas subclass that "
    "paints one 100-pixel icon per channel into an off-screen Image of its own "
    "(:167-177) and reorders them under the pointer. generic_dialog.add_panel is built and "
    "takes a FlowLayout of widgets this module could name; a Canvas that paints itself is "
    "not one of them, and nothing in ui/ draws a dialog component from a paint method")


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


class ChannelArranger:
    """ChannelArranger, ChannelArranger.java:17-165. A `PlugIn` and one public static."""

    def run(self, arg):
        """ChannelArranger.run, ChannelArranger.java:24-76 — two guards, then a dialog.

        `IJ.error` is given a title on both guards (`:28`, `:32`), so both abort through
        the two-argument body rather than through the one-argument wrapper —
        `ij.py`'s `error` has the whole account of that difference, and
        `command-effects.tsv:168`'s `threw=java.lang.RuntimeException: Macro canceled` is
        the first of them measured.
        """
        imp = IJ.get_image()                                      # :25
        n_channels = imp.n_channels                               # :26
        if n_channels == 1:                                       # :27
            IJ.error("Channel Arranger",                          # :28
                     "Image must have more than one channel")
            return                                                # :29
        if n_channels > MAX_CHANNELS:                             # :31
            IJ.error("Channel Arranger",                          # :32
                     "This command does not work with more than 9 channels.")
            return                                                # :33
        # `:35-36` is `pattern_string(n_channels)`, and it is computed here rather than
        # skipped because the refused dialog is seeded with it (`:43`) and its keystroke
        # filter tests membership in it (`:154`) — so a reader pricing the dialog needs the
        # string this line would have made, not the fact that a line was here.
        self.pattern_string = pattern_string(n_channels)          # :35-36
        raise NotTranscribed(f"PyFiji has no {PANEL_ABSENT} yet")  # :37-41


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
