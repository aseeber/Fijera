"""TRANSCRIPTION — ij/plugin/OverlayLabels.java, `Image > Overlay > Labels...` (`:11-120`).

Landed by #650 under [ADR 0007](../../../docs/adr/0007-image-data-model.md)'s #650 addendum
(Ruling R2, #646): `ImagePlus.overlay` is now `ij1.overlay.Overlay`, carrying all five label
properties (`label`, `drawNames`, `drawBackgrounds`, `labelColor`, `labelFont`), and both
`ij1/image_canvas.py` and `ui/canvas.py` read and paint them.

THE DIALOG OFFERS ONE FONT SIZE FOR A QUANTITY THAT HAS NONE
============================================================
`:51` sets `fontSize = 12` *before* reading the overlay's font, and `:52-56` only overwrites
it when there is one. So an overlay that has never been through this dialog shows **12** in
the Choice, even though `ImageCanvas.drawRoiLabel` (`ImageCanvas.java:446`) picks 9 or 12 per
ROI when `labelFont` is null. `:99` guards `setLabelFont` on `sizeChanged || bold ||
bold!=bold2`, so opening and accepting unchanged preserves the null font.

THREE WAYS `showLabels` GOES TRUE AND ONLY ONE OF THEM IS ITS OWN CHECKBOX
=========================================================================
`:88-92`:

    if ((showNames&&!showNames2) || colorChanged || sizeChanged) {
        showLabels = true;
        Vector checkboxes = gd.getCheckboxes();
        ((Checkbox)checkboxes.elementAt(0)).setState(true);
    }

Changing the colour, changing the font size, or ticking *Use names as labels* turns labels on
and ticks checkbox 0 in the dialog. Un-ticking *Use names as labels* does not turn labels off:
`showNames && !showNames2` is one-directional.

`Analyzer.drawLabels` AND `Overlay.drawLabels` SYNC INSIDE `changes`
====================================================================
`:93-94` writes the same boolean to both `overlay.drawLabels` and `Analyzer.drawLabels`
(`analyzer._draw_labels`), which start out disagreeing (`Overlay.java:15` is `false`,
`Analyzer.java:19` is `true`). Under unchanged macro options (`command-effects.tsv:245`),
`changes` at `:84-86` is false so neither is written and the committed invariant cell holds.
"""
from __future__ import annotations

from pyfiji.ij1.overlay import Overlay

#: `:12`, `private static final String[] fontSizes` — the twelve sizes the *Font size:*
#: Choice offers, in ij1's exact order.
FONT_SIZES = ("7", "8", "9", "10", "12", "14", "18", "24", "28", "36", "48", "72")  # :12

#: `:13`, `private static Overlay defaultOverlay = new Overlay()` — process-wide default
#: label settings copied back on OK (`:37-43`) and duplicated by `create_overlay()` (`:117`).
default_overlay = Overlay()                                     # :13


def _unpack_font(font):
    """Extract `(family, style, size)` from a 3-tuple, 2-tuple, or font-like object."""
    if isinstance(font, tuple):
        if len(font) == 3:
            return font[0], font[1], font[2]
        if len(font) == 2:
            return font[0], "PLAIN", font[1]
    size = font.get_size() if hasattr(font, "get_size") else getattr(font, "size", 12)
    style = font.get_style() if hasattr(font, "get_style") else getattr(font, "style", "PLAIN")
    family = getattr(font, "family", "SansSerif")
    return family, style, size


def create_overlay() -> Overlay:
    """`OverlayLabels.createOverlay()`, `OverlayLabels.java:116-118` — `defaultOverlay.duplicate()`."""
    return default_overlay.duplicate()                          # :117


class OverlayLabels:
    """`ij.plugin.OverlayLabels`, `PlugIn` and `DialogListener` — `OverlayLabels.java:11-120`."""

    def __init__(self):
        self.imp = None                                         # :14
        self.overlay = None                                     # :15
        self.gd = None                                          # :16
        self.show_labels = False                                # :17
        self.show_names = False                                 # :18
        self.draw_backgrounds = False                           # :19
        self.color_name = None                                  # :20
        self.font_size = 0                                      # :21
        self.bold = False                                       # :22

    def run(self, arg):
        """`run(String)`, `OverlayLabels.java:24-44` — bind overlay, show dialog, copy defaults."""
        from pyfiji.ij1.window_manager import WindowManager     # noqa: PLC0415

        self.imp = WindowManager.current_image                  # :25
        self.overlay = None                                     # :26
        if self.imp is not None:                                # :27
            ic = self.imp.get_canvas()                          # :28
            if ic is not None:                                  # :29
                self.overlay = ic.show_all_list                 # :30
            if self.overlay is None:                            # :31
                self.overlay = self.imp.overlay                 # :32
        if self.overlay is None:                                # :34
            self.overlay = default_overlay                      # :35
        self.show_dialog()                                      # :36
        if not self.gd.was_canceled:                            # :37
            default_overlay.draw_labels(self.overlay.get_draw_labels())            # :38
            default_overlay.draw_names(self.overlay.get_draw_names())              # :39
            default_overlay.draw_backgrounds(self.overlay.get_draw_backgrounds())  # :40
            default_overlay.set_label_color(self.overlay.get_label_color())        # :41
            default_overlay.set_label_font(self.overlay.get_label_font())          # :42

    def show_dialog(self):
        """`showDialog()`, `OverlayLabels.java:46-66`."""
        from pyfiji.ij1 import colors                           # noqa: PLC0415
        from pyfiji.ij1.generic_dialog import GenericDialog     # noqa: PLC0415

        self.show_labels = self.overlay.get_draw_labels()       # :47
        self.show_names = self.overlay.get_draw_names()         # :48
        self.draw_backgrounds = self.overlay.get_draw_backgrounds()  # :49
        self.color_name = colors.get_color_name(                # :50
            self.overlay.get_label_color(), "white")
        self.font_size = 12                                     # :51
        self.bold = False
        font = self.overlay.get_label_font()                    # :52
        if font is not None:                                    # :53
            _, style, size = _unpack_font(font)
            self.font_size = int(size)                          # :54
            self.bold = style in ("BOLD", 1)                    # :55
        self.gd = GenericDialog("Labels")                       # :57
        self.gd.add_choice("Color:", colors.COLORS, self.color_name)       # :58
        self.gd.add_choice("Font size:", FONT_SIZES, str(self.font_size))  # :59
        self.gd.add_checkbox("Show labels", self.show_labels)              # :60
        self.gd.add_checkbox("Use names as labels", self.show_names)       # :61
        self.gd.add_checkbox("Draw backgrounds", self.draw_backgrounds)    # :62
        self.gd.add_checkbox("Bold", self.bold)                 # :63
        self.gd.add_dialog_listener(self)                       # :64
        self.gd.show_dialog()                                   # :65

    def dialog_item_changed(self, gd, event):
        """`dialogItemChanged(GenericDialog, AWTEvent)`, `OverlayLabels.java:68-113`."""
        from pyfiji.ij1 import analyzer, colors                 # noqa: PLC0415
        from pyfiji.ij1.results_table import parse_double       # noqa: PLC0415

        if gd.was_canceled:                                     # :69
            return False
        color_name2 = self.color_name                           # :70
        show_labels2 = self.show_labels                         # :71
        show_names2 = self.show_names                           # :72
        draw_backgrounds2 = self.draw_backgrounds               # :73
        bold2 = self.bold                                       # :74
        font_size2 = self.font_size                             # :75
        self.color_name = gd.get_next_choice()                  # :76
        self.font_size = int(parse_double(gd.get_next_choice(), 12))  # :77
        self.show_labels = gd.get_next_boolean()                # :78
        self.show_names = gd.get_next_boolean()                 # :79
        self.draw_backgrounds = gd.get_next_boolean()           # :80
        self.bold = gd.get_next_boolean()                       # :81
        color_changed = self.color_name != color_name2          # :82
        size_changed = self.font_size != font_size2             # :83
        changes = (self.show_labels != show_labels2             # :84-86
                   or self.show_names != show_names2
                   or self.draw_backgrounds != draw_backgrounds2
                   or color_changed or size_changed
                   or self.bold != bold2)
        if changes:                                             # :87
            if (self.show_names and not show_names2) or color_changed or size_changed:  # :88
                self.show_labels = True                         # :89
                checkboxes = gd.get_checkboxes()                # :90
                checkboxes[0].state = True                      # :91
            self.overlay.draw_labels(self.show_labels)          # :93
            analyzer.draw_labels(self.show_labels)              # :94
            self.overlay.draw_names(self.show_names)            # :95
            self.overlay.draw_backgrounds(self.draw_backgrounds)  # :96
            color = colors.get_color(self.color_name, colors.WHITE)  # :97
            self.overlay.set_label_color(color)                 # :98
            if size_changed or self.bold or self.bold != bold2:  # :99
                style = "BOLD" if self.bold else "PLAIN"
                self.overlay.set_label_font(("SansSerif", style, self.font_size))  # :100
            if self.imp is not None:                            # :101
                o = self.imp.overlay                            # :102
                if o is None:                                   # :103
                    ic = self.imp.get_canvas()                  # :104
                    if ic is not None:                          # :105
                        o = ic.show_all_list                    # :106
                if o is not None:                               # :108
                    self.imp.draw()                             # :109
        return True                                             # :112


# ---------------------------------------------------------------------------
# Row declarations — executer.ROW_DECLARATIONS
# ---------------------------------------------------------------------------

MENU_ROWS = {"Labels...": ""}
MENU_COMMAND = OverlayLabels
MENU_GAPS = {}
