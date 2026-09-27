"""TRANSCRIPTION — ij/plugin/filter/StackLabeler.java, and `Image ▸ Stacks ▸ Label...`.

306 lines, eight methods, ten statics — and **the row stops at a measurement, not at the
draw.** For [#445](https://github.com/aseeber/PyFiji/issues/445); findings in
`docs/wayfinder/stack-labeler-rows.md`.

    setup(arg, imp)                 four writes, and DOES_STACKS is conditional     :37-47
    showDialog(imp, cmd, pfr)       the selection seed, the macro reset, ten widgets :49-108
    addRange(gd, label, start, end) one string field spelling `start-end`           :110-112
    getRange(gd, start, end)        `Tools.split(s, " -")` and four repairs         :114-128
    dialogItemChanged(gd, e)        eleven reads, a veto, a font — and the refusal  :130-166
    run(ip)                         the per-slice door, virtual or not              :168-187
    updateIndex(n)                  the hyperstack rescale                          :189-196
    drawLabel(ip, image, n)         the colour, the position, and the ink           :198-251
    getString(index, interval, fmt) six formats                                     :253-289
    pad(n) / zeroFill(n)            two and `fieldWidth` characters wide            :291-302

THE REFUSAL IS `getStringWidth`, AND A READER OF THIS CLASS WOULD EXPECT `drawString`
=====================================================================================

`Filler.drawLabel` and `HyperStackMaker.labelHyperstack` both refuse on
`ImageProcessor.drawString`, and this class has one too, at `:249`. It is **not** where the
row stops. `dialogItemChanged:158` is

    maxWidth = ip.getStringWidth(getString(size, interval, format));

ninety-one lines earlier and in a different method, and `ImageProcessor.getStringWidth`
(`:1602-1610`) is **not** `FontMetrics.stringWidth`:

    Rectangle2D rect = getStringBounds(s);
    return (int)Math.max(fontMetrics.getStringBounds(s, fmGraphics).getWidth(),
                         rect.getX()+rect.getWidth());

The second term comes from `getStringBounds` (`:1615-1620`), which is
`font.createGlyphVector(fmGraphics.getFontRenderContext(), s).getPixelBounds(...)` — the inked
box of the **rasterised** glyphs, off the same `BufferedImage`/`Graphics2D` pair
`setupFontMetrics:1402-1414` builds under `Java2.setAntialiasedText`. So measuring the string
reaches the same rasteriser as drawing it, and
`ij1/filler.py`'s standing sentence — *"Measuring the string is not the missing half:
fonts.java_string_bounds_width already does that"* — is true of `TextRoi.stringWidth`
(`TextRoi.java:544-547`, which *is* `getStringBounds`) and **false of this method**.

**Measured, not argued.** `docs/wayfinder/stack-labeler-reference.tsv`'s `width` group is 208
cases over four processor types, four font sizes and thirteen strings, and the glyph term wins
the `max` on **10** of them: `0`, `00:00`, `00:00:00` and `Text` at 18 px and `Text` at 24 px,
on a `ByteProcessor` and a `ColorProcessor` and on neither of the other two. The split is
`setupFontMetrics:1406-1407`, which clears `antialiasedText` for `ShortProcessor` and
`FloatProcessor`, and `setFont:1572-1573`, which sets it only at size >= 14. So a
transcription built on the advance table would be right on 198 cases and wrong on the four
strings the **default** click produces at the **default** 18 px font on an 8-bit image.

AND THE ROW'S TWO ADR 0014 SPECIMENS ARE ONE OF EACH
=====================================================

`docs/wayfinder/command-effects.tsv:191` is this row driven by a running Fiji:

    specimen a   64x64x17  8-bit    img.px=d3ad2131>0f0eac2f  prefs +.label.format=0
    specimen b   96x64x16  16-bit   img.px=95e1f19c>afe59c8e  prefs +.label.format=0

Both moved pixels, so both took the `ip.drawString` arm at `:249` and not the overlay one —
which is what `IJ.run(command, options)` guarantees, because it sets `IJ.macroRunning` and
`:65` then forces `useOverlay` false. And the two are a `ByteProcessor` and a `ShortProcessor`,
so the `max` at `:1609-1610` is decided differently on each. The reference's `listener` group
measures `maxWidth` on both and they agree at 25 — the strings a 17- and a 16-slice stack
produce are `17 ` and `16 `, and neither is one of the four the glyph term wins.

WHAT IS TRANSCRIBED
===================

Every statement above `:158`, and everything callable beside it. `setup`, `showDialog` down to and
including the ten widgets, `getRange`, `dialogItemChanged:131-157`, `updateIndex`, `getString`
with all six of its formats, `pad` and `zeroFill` are here and are graded cell by cell —
`profiler.plot_defaults_dialog`'s seam and its reason: *"a geometry inside a method that
raises two statements later cannot be measured. Splitting it is what makes the claim
testable."*

**`:149`'s veto is above the refusal, and it is the one path a click can take past it.**
`if (gd.invalidNumber()) return false;` fires when one of the three *numeric* fields
(`X location:`, `Y location:`, `Font size:`) will not parse — `Starting value:` and `Interval:`
are string fields, so `Tools.parseDouble` answers NaN there and `invalidNumber` stays false.
On that path `dialogItemChanged` returns before `:158`, `showDialog` returns its flags, and
the row reaches `drawLabel:201` — which is `ip.getStringWidth` again. Two statements, one
mechanism, and the reference drives both.

NOT TRANSCRIBED
===============

Four sites, all of them at or below `:158`, and `MENU_GAPS` names only the first:

    width    :158, :201   ImageProcessor.getStringWidth   the row's refusal
    draw     :249         ImageProcessor.drawString       the ink, below :201
    overlay  :233         ij.gui.TextRoi's constructor    the other arm of :220, below :201
    font     :151         TextRoi.getDefaultFontName      the *Use text tool font* arm

`ij.gui.TextRoi` is not a mechanism name and `command_survey.py:1187-1192` says why — the name
would price a module that deliberately transcribes one method of a 743-line file. It is named
here as a site and not as a gap, because `:233` is below `:201` and no click reaches it.
"""
from __future__ import annotations

import math

from pyfiji.ij1 import image_stack, macro, plugin_filter, prefs
from pyfiji.ij1.image_plus import java_int_cast
from pyfiji.ij1.generic_dialog import GenericDialog
from pyfiji.ij1.ij import IJ, URL2, d2s
from pyfiji.ij1.shortfall import NotTranscribed

#: `StackLabeler.formats`, `:12` — `private static final String[]`, and it is the **choice's
#: item text**, which is what a macro's `format=` key is matched against. `formats[0]` is the
#: single character `0`, so `format=0` reads as `NUMBER` and looks like an index; the other
#: five are `format=0000`, `format=[00:00]`, `format=[00:00:00]`, `format=Text` and
#: `format=Label`. The reference paid for that reading: `format=1` answered *"1" is not a
#: valid choice for "format"* on `System.err` and `getNextChoiceIndex` returned 0 anyway.
FORMATS = ("0", "0000", "00:00", "00:00:00", "Text", "Label")

#: `:13` — the six format constants, in `formats`' order.
NUMBER = 0
ZERO_PADDED_NUMBER = 1
MIN_SEC = 2
HOUR_MIN_SEC = 3
TEXT = 4
LABEL = 5

#: `:85`'s title and `:99`'s help page. The dialog is called *Label Stacks* where the row is
#: called *Label...*, which is ij1's habit and not a slip.
DIALOG_TITLE = "Label Stacks"
HELP_PATH = "/docs/menus/image.html#label"

#: `:17-27` — nine of the ten statics, at their declared values. `format` is the tenth and is
#: below, because it is a preference read rather than a literal.
#:
#: Module-level rather than per-instance for `circular_roi_maker.save_radius`' reason: ij1's
#: are statics, they survive switching windows, and a per-instance copy would give a second
#: click a dialog ij1 would not have opened.
x = 5                                                        # :17
y = 20                                                       # :18
font_size = 18                                               # :19
start = 0.0                                                  # :22
interval = 1.0                                               # :23
text = ""                                                    # :24
decimal_places = 0                                           # :25
use_overlay = False                                          # :26
use_text_tool_font = False                                   # :27

#: `:14`'s `format`, held as *unread* rather than as a number.
#:
#: `private static int format = (int)Prefs.get("label.format", NUMBER)` is a **static field
#: initialiser**, so in ij1 it runs once, after `ImageJ.java:160` has loaded the file. A Python
#: module body runs at import, which is earlier than ij1's ordering guarantees — hence
#: `particle_analyzer._static_options`' arrangement, one read memoised behind a function, so
#: that nothing here can be served before `prefs.load` and `prefs.PrefsLoadedTooLate` has
#: nothing to say about it.
_format: int | None = None


def label_format() -> int:
    """`StackLabeler.format`'s value, `:14` — read once per process and remembered.

    `(int)Prefs.get("label.format", NUMBER)` is a **double** cast to an int
    (`Prefs.java:753-760`), so a file holding `.label.format=2.9` gives `2` and not `3`.
    `prefs.LABEL_FORMAT` carries the key and `int(...)` is the cast.
    """
    global _format
    if _format is None:
        _format = java_int_cast(prefs.get(prefs.LABEL_FORMAT))   # :14
    return _format


def set_label_format(value: int) -> None:
    """`format = ...`, the assignments at `:60`, `:70`, `:77` and `:131`.

    A setter rather than a bare global so that the lazy read above cannot be bypassed: a
    caller that wrote the module attribute directly would leave `_format` at `None` if it
    wrote `None`, and would work by accident otherwise.
    """
    global _format
    _format = int(value)


def reset() -> None:
    """Not ij1's — `plot_window.reset`'s contract: a class loaded once has no reset and tests
    need one.

    The ten statics outlive the row that wrote them, and `dialogItemChanged` writes **seven**
    of them before the refusal, so a test that drove one case would hand the next one a font
    size and a format it did not ask for. `_format` goes back to *unread* rather than to zero,
    because zero is `NUMBER` and the preference is what decides it.
    """
    global _format, x, y, font_size, start, interval, text, decimal_places
    global use_overlay, use_text_tool_font
    _format = None
    x, y, font_size = 5, 20, 18
    start, interval, text, decimal_places = 0.0, 1.0, "", 0
    use_overlay = use_text_tool_font = False


#: The mechanism each site waits on. `z_axis_profiler.NOT_TRANSCRIBED`'s shape, and `MENU_GAPS`
#: below is derived from it so the class door and the row door cannot say different sentences.
#:
#: **Four keys and one of them is the row's.** Only `width` is in `MENU_GAPS`:
#: `tests/test_command_registry.py`'s
#: `test_the_patterns_are_disjoint_over_every_live_refusal` requires *exactly one* entry of
#: `command_survey.MECHANISM_NAMES` to match each live sentence, and all four of these would
#: match `java.awt.Graphics2D's own rasterisation` if they were all rows. They are not: `draw`,
#: `overlay` and `font` are sites below the one a click stops at, and they are declared for
#: `profile_plot.MIN_WIDTH`'s reason — a reader finding a bare `return None` there would have
#: to guess whether the absence had been read.
NOT_TRANSCRIBED = {
    "width": (
        "ImageProcessor.getStringWidth (ImageProcessor.java:1602-1610), which "
        "StackLabeler.dialogItemChanged:158 calls to size the label column and "
        "drawLabel:201 calls again to place each label in it. It is not a sum of advances: "
        "it returns the larger of FontMetrics.getStringBounds and the inked box of a "
        "GlyphVector taken off a BufferedImage's Graphics2D under Java2.setAntialiasedText "
        "(:1615-1620 into setupFontMetrics :1402-1414), which is java.awt.Graphics2D's own "
        "rasterisation -- the mechanism #335 named for Image > Color > Show LUT. Measured: "
        "the glyph term wins the max on 10 of 208 cells of "
        "docs/wayfinder/stack-labeler-reference.tsv's width group, all of them 8-bit or RGB "
        "at 18 px or more, which is what the default click is"),
    "draw": (
        "ImageProcessor.drawString (ImageProcessor.java:1425-1435 into drawString2 at "
        ":1439-1467), which StackLabeler.drawLabel:249 calls once per slice and which "
        "allocates a BufferedImage, takes a Graphics2D, draws the string and reads the "
        "rasterised pixels back into the processor -- java.awt.Graphics2D's own "
        "rasterisation, the same mechanism the width above names. Filler.drawLabel and "
        "HyperStackMaker.labelHyperstack name the same statement; this row does not reach "
        "it, because :201 measures the same string first"),
    "overlay": (
        "ij.gui.TextRoi's four-argument constructor, which StackLabeler.drawLabel:233 uses "
        "on the arm :220 takes when Use overlay is ticked -- with setNonScalable(true) at "
        ":235, which ij1/roi.py has no field for. ij1/text_roi.py is update_bounds and "
        "nothing else. Below :201 and unreachable from a click"),
    "font": (
        "TextRoi.getDefaultFontName and getDefaultFontStyle (TextRoi.java), which "
        "StackLabeler.dialogItemChanged:151 reads on the Use_text tool font arm. "
        "ij1/text_roi.py carries neither, and the arm is false on every macro-driven click "
        "because :66 forces the static off"),
}


def _refuse(key: str, detail: str = ""):
    """One raiser, so the class door and the row door say the same sentence.

    `z_axis_profiler._refuse`'s contract, repeated for its reason: `MENU_GAPS` hands its value
    to `NeedsMechanism`, which wraps it in *"PyFiji has no ... yet"*, and a second spelling
    inside a method body is how the two drift. `detail` is appended rather than spliced, so
    the mechanism's sentence is a prefix of every message and `mechanism_named` matches it
    wherever it is raised.
    """
    tail = f". {detail}" if detail else ""
    raise NotTranscribed(f"PyFiji has no {NOT_TRANSCRIBED[key]} yet{tail}")


# --------------------------------------------------------------------------- ij.util.Tools
def _split(s: str, delimiters: str) -> tuple[str, ...]:
    """`Tools.split(String, String)`, ij/util/Tools.java:250-263 — a `StringTokenizer`.

    `ij.util.Tools` has no module in this package, and creating one to hold three lines would
    put a file in the registration walk for every row (`ij1/duplicator.py:195-199`), so each
    caller gets its own copy. This is the **fourth**, after `duplicator`, `image_properties`
    and `distribution`.

    **A `StringTokenizer` yields no empty tokens**, which is the whole of `getRange`'s
    tolerance: `" -"` makes space *and* hyphen delimiters in their own right, so `1 - 17` and
    `1-17` are the same two tokens, `-4` is the single token `4`, and `""` is **zero** tokens
    — which is why `:116` indexes past the end and ij1 throws.
    """
    out = []
    token = ""
    for ch in s:                                                      # :253
        if ch in delimiters:
            if token:
                out.append(token)
            token = ""
        else:
            token += ch
    if token:
        out.append(token)
    return tuple(out)


def _java_floor(value: float) -> float:
    """`Math.floor(double)`, which returns a **double** and passes NaN and both infinities
    through — where `math.floor` returns an int and raises on all three.

    Needed because `getString:255` is `(int)Math.floor(time)` and `time` is
    `start + (index+1-firstFrame)*interval`, both of whose terms come from
    `Tools.parseDouble` on a free-text field. The reference's `opt=17` case types `abc` and
    `xyz` into them, `:149`'s veto does not fire (neither is a *numeric* field), and ij1
    reaches `:164` with `itime` at **0** — `java_int_cast`'s NaN arm. A transcription that
    used `int(math.floor(...))` raised `ValueError` there instead, which
    `GenericDialog.finalize_recording` then logged as this class's refusal. Found by the
    test, not by reading.
    """
    if math.isnan(value) or math.isinf(value):
        return value
    return float(math.floor(value))


def _parse_double(s: str) -> float:
    """`Tools.parseDouble(String)`, the one-argument overload — NaN on anything unparseable.

    `image_properties.parse_double`'s copy, for its reason. `getRange:116-117` and
    `dialogItemChanged:132`/`:134` are the three callers, and all three test the answer
    against NaN rather than letting it throw.
    """
    try:
        return float(s)
    except (TypeError, ValueError):
        return math.nan


class StackLabeler:
    """`ij.plugin.filter.StackLabeler`, `StackLabeler.java:11-306`.

    An `ExtendedPlugInFilter` **and** a `DialogListener`, which is the pair
    `ij1/maximum_finder.py` and `ij1/rank_filters.py` already take and
    `plugin_filter_runner._is_extended` tests for by the presence of both `show_dialog` and
    `set_n_passes`.

    ij1's own doc: *"This plugin implements the Image/Stacks/Label command."*
    """

    def __init__(self):
        #: `:15` — `private int flags = DOES_ALL`, and `setup:42` adds `DOES_STACKS` to it.
        #: Measured at **63** for every resident stack and **31** for a virtual one.
        self.flags = plugin_filter.DOES_ALL
        self.imp = None                                          # :16
        #: `:20` — assigned by `dialogItemChanged:158`, which is the refusal, so nothing in
        #: this port ever moves it off `0`. Declared because `drawLabel:232` reads it and a
        #: reader finding it absent would have to guess whether that was a reading.
        self.max_width = 0
        #: `:21` — `(name, style, size)` where ij1 has a `java.awt.Font`. ADR 0007's seam:
        #: `ij1/fonts.py` is keyed on exactly that triple and has no `Font` object, and
        #: `text_roi.update_bounds` takes the same three as arguments.
        self.font = None
        self.field_width = 0                                     # :28
        #: `:29` — `Color`, decided once per run inside `drawLabel:202-210` and cached across
        #: every slice, so the whole stack is labelled in whatever colour **slice 1** asked
        #: for. Below the refusal; see `draw_label`.
        self.color = None
        self.first_frame = 0                                     # :30
        self.last_frame = 0                                      # :30
        self.default_last_frame = 0                              # :30
        self.overlay = None                                      # :31
        self.base_overlay = None                                 # :32
        self.previewing = False                                  # :33
        self.virtual_stack = False                               # :34
        self.yoffset = 0                                         # :35
        #: **Not ij1's.** `showDialog:49` takes a `PlugInFilterRunner` and keeps nothing,
        #: because its `run(ImageProcessor)` reads `ip.getSliceNumber()` off the processor
        #: (`ImageProcessor.java:2896-2901`) and ADR 0007's `Plane` has no such field. The
        #: two are the same number on every path this filter can be driven through:
        #: `PlugInFilterRunner.java:196-197` calls `announceSliceNumber(i)` and
        #: `ip.setSliceNumber(i)` with one `i`, and `:103` announces
        #: `imp.getCurrentSlice()` on the single-image path, which is what
        #: `ImagePlus.getProcessor` has already stamped. `ij1/edm.py:470` is the precedent
        #: for reading it off the runner.
        self.pfr = None

    # ------------------------------------------------------------------ the filter contract
    def setup(self, arg: str, imp):
        """`setup(String, ImagePlus)`, `:37-47` — four writes and a conditional flag.

            if (imp!=null) {
                virtualStack = imp.getStack().isVirtual();
                if (virtualStack) useOverlay = true;
                baseOverlay = imp.getOverlay();
                flags += virtualStack?0:DOES_STACKS;
                firstFrame=1; lastFrame=defaultLastFrame=imp.getStackSize();
            }

        **`flags +=` and not `flags |=`**, which is the same number here and would not be if
        the method ran twice: `PlugInFilterRunner` calls `setup("final", imp)` a second time
        under `FINAL_PROCESSING` (`:161-162`), and this class does not set that bit — so the
        addition is safe by a flag it does not carry rather than by construction. Measured at
        63 for every resident specimen and 31 for the virtual one.

        **`useOverlay` is a static and this is the one place a *file* decides it.** A virtual
        stack forces it true at `:40` and nothing puts it back, so opening a virtual stack,
        labelling it and then labelling a resident one labels the second into an overlay.
        ij1's, reproduced.

        `arg` is `""` — `IJ_Props.txt:162`'s `stacks16` is a bare class name — and is never
        read, exactly as `"final"` would be if the bit were set.
        """
        global use_overlay

        if imp is not None:                                      # :38
            self.virtual_stack = image_stack.stack_of(imp).is_virtual()   # :39
            if self.virtual_stack:                               # :40
                use_overlay = True
            self.base_overlay = getattr(imp, "overlay", None)    # :41
            self.flags += 0 if self.virtual_stack else plugin_filter.DOES_STACKS   # :42
            self.first_frame = 1                                 # :43
            self.last_frame = self.default_last_frame = imp.stack_size()
        self.imp = imp                                           # :45
        return self.flags                                        # :46

    def set_n_passes(self, n_passes: int) -> None:
        """`setNPasses(int)`, `:304` — `{}`, and the empty body is ij1's.

        `ExtendedPlugInFilter` declares it, `PlugInFilterRunner:105` and `:131` call it, and
        this class draws no progress bar. Present rather than absent because
        `plugin_filter_runner._is_extended` tests for the name: a filter with `show_dialog`
        and without this one is not an `ExtendedPlugInFilter` and the runner would take a
        different path.
        """

    # ------------------------------------------------------------------ the dialog
    def show_dialog(self, imp, command: str, pfr):
        """`showDialog(ImagePlus, String, PlugInFilterRunner)`, `:49-108`.

        Three blocks and then ten widgets. **The refusal is not here** — it is inside
        `dialog_item_changed`, which `:102`'s `gd.showDialog()` calls under macro options
        (`GenericDialog.java:1509-1512` disposes, `dispose:1948` calls `finalizeRecording`,
        and that calls the first registered listener once with a null event). So every
        statement of this method runs and the method does not return.

        **`:50-58` seeds three statics off a `Rectangle`, not off the selection.**
        `ip.getRoi()` is the processor's clip rectangle, so an oval or a polygon seeds from
        its bounds, and the test at `:52` is *strictly smaller in either axis* — a selection
        the size of the image leaves the three statics alone. The font size is

            fontSize = (int) ((roi.height - 1.10526)/0.934211);

        two magic constants with no comment and no citation anywhere in ij1, clamped to
        [7, 80]. The reference's `seed` group drives seven rectangles through it, including
        both clamps.

        **`:78`'s `defaultLastFrame` shadows the field of the same name.** `setup:43` set the
        field to `getStackSize()`; this is a *local* `int defaultLastFrame` that `:79-84`
        may set to `getNFrames()` or `getNSlices()` instead, and it is what `addRange:94`
        prints. The field is what `dialogItemChanged:139` and `:157` read. So on a 2/3/4
        hyperstack the dialog offers `1-4` and the width is measured against index **24**.
        Measured: the `listener` group's `hyper` case.
        """
        ip_roi = _processor_roi(imp)                             # :50-51
        self.pfr = pfr                                           # not ij1's; see __init__
        _seed_from_roi(ip_roi, imp)                              # :52-58
        _macro_reset()                                           # :59-76
        if label_format() < 0 or label_format() > LABEL:         # :77
            set_label_format(NUMBER)
        default_last_frame = imp.stack_size()                    # :78
        if imp.is_hyperstack():                                  # :79
            if imp.n_frames > 1:                                 # :80-81
                default_last_frame = imp.n_frames
            elif imp.n_slices > 1:                               # :82-83
                default_last_frame = imp.n_slices
        gd = GenericDialog(DIALOG_TITLE)                         # :85
        gd.set_insets(2, 5, 0)                                   # :86
        gd.add_choice("Format:", list(FORMATS), FORMATS[label_format()])      # :87
        gd.add_string_field("Starting value:", d2s(start, decimal_places))    # :88
        gd.add_string_field("Interval:", "" + d2s(interval, decimal_places))  # :89
        gd.add_numeric_field("X location:", x, 0)                # :90
        gd.add_numeric_field("Y location:", y, 0)                # :91
        gd.add_numeric_field("Font size:", font_size, 0)         # :92
        gd.add_string_field("Text:", text, 10)                   # :93
        self.add_range(gd, "Range:", 1, default_last_frame)      # :94
        gd.set_insets(10, 20, 0)                                 # :95
        gd.add_checkbox(" Use overlay", use_overlay)             # :96
        gd.add_checkbox(" Use_text tool font", use_text_tool_font)            # :97
        gd.add_preview_checkbox(pfr)                             # :98
        gd.add_help(URL2 + HELP_PATH)                         # :99
        gd.add_dialog_listener(self)                             # :100
        self.previewing = True                                   # :101
        gd.show_dialog()                                         # :102 — reaches :158
        self.previewing = False                                  # :103
        if gd.was_canceled:                                      # :104
            return plugin_filter.DONE                            # :105
        return self.flags                                        # :107

    def add_range(self, gd, label: str, start_value: int, end: int) -> None:
        """`addRange`, `:110-112` — one string field spelling `start-end`.

        A method of its own in ij1 for one call, and kept as one here: `getRange` below is its
        pair and the two have to agree about the separator, which is a hyphen written here and
        a *delimiter set* read there.
        """
        gd.add_string_field(label, f"{start_value}-{end}")       # :111

    def get_range(self, gd, start_value: int, end: int) -> tuple[float, float]:
        """`getRange`, `:114-128` — `Tools.split(s, " -")` and four repairs.

            String[] range = Tools.split(gd.getNextString(), " -");
            double d1 = Tools.parseDouble(range[0]);
            double d2 = range.length==2?Tools.parseDouble(range[1]):Double.NaN;
            double[] result = new double[2];
            result[0] = Double.isNaN(d1)?1:(int)d1;
            result[1] = Double.isNaN(d2)?end:(int)d2;
            if (result[0]<start) result[0] = start;
            if (result[1]>end) result[1] = end;
            if (result[0]>result[1]) { result[0] = start; result[1] = end; }

        **The hyphen is a delimiter and not a sign**, so a negative bound cannot be typed:
        `-4` is the one token `4` and `2-5-9` is three tokens, which `:117`'s `length==2` test
        then rejects into `NaN`. Measured, both.

        **`:119-120` casts through `(int)` and the array is `double[]`**, so `2.7-8.9` becomes
        `2.0` and `8.0` — truncation toward zero, and the values stay doubles that
        `dialogItemChanged:143` casts to `int` a second time.

        **An inverted pair is discarded, not swapped** (`:123-126`): `9-3` gives the *whole*
        range and not `3-9`, which is a different answer from the one `Specify...` and
        `Substack Maker` give to the same shape of input.

        **`""` throws, and the throw is ij1's**: `Tools.split` answers a zero-length array and
        `:116` indexes `range[0]`. `ArrayIndexOutOfBoundsException` there is an
        `IndexError` here, which is the same shape of failure at the same statement — and it
        is reachable, because the field is free text.
        """
        parts = _split(gd.get_next_string(), " -")               # :115
        d1 = _parse_double(parts[0])                             # :116 — IndexError on ""
        d2 = _parse_double(parts[1]) if len(parts) == 2 else math.nan         # :117
        result = [1.0 if math.isnan(d1) else float(java_int_cast(d1)),        # :119
                  float(end) if math.isnan(d2) else float(java_int_cast(d2))]  # :120
        if result[0] < start_value:                              # :121-122
            result[0] = float(start_value)
        if result[1] > end:                                      # :121-122
            result[1] = float(end)
        if result[0] > result[1]:                                # :123-126
            result[0] = float(start_value)
            result[1] = float(end)
        return result[0], result[1]                              # :127

    def dialog_item_changed(self, gd, event) -> bool:
        """`dialogItemChanged`, `:130-166` — **eleven reads, a veto, a font, and the refusal.**

        `:131-148` reads every widget back in the order they were added and derives
        `decimalPlaces` from the *typed text* of the interval field rather than from a
        number — `str.indexOf(".")`, so `0.25` gives 2 and `1` gives 0 and `2.50` gives 2.

        **`:142` overrules the checkbox.** `if (virtualStack) useOverlay = true;` runs after
        `:140`'s `getNextBoolean`, so a virtual stack labels into an overlay whatever the box
        says — and the box is still the thing the macro recorder writes.

        **`:149`'s veto is the one path past the refusal.** `gd.invalidNumber()` is set by
        `getNextNumber` and by nothing else, so only `X location:`, `Y location:` and
        `Font size:` can trip it; *Starting value* and *Interval* are string fields whose
        `Tools.parseDouble` answers NaN without complaint. On that path this method returns
        `False` here and the row goes on to `drawLabel:201`, which is the same mechanism two
        methods later.

        **`:154` moves the label down rather than shrinking it**: `if (y<fontSize) y =
        fontSize+5`, a static write, so a user who typed `y=2` gets `fontSize+5` back in the
        field next time the dialog opens. Measured at 14 for a 9 px font.

        **`:158` is the refusal**, and `getString` is its *argument*, so the string is built
        before the width is asked for. It is built from `size = defaultLastFrame` — the
        **field**, which `setup:43` set to the stack size — where the widest label a click
        ever draws is `getString(stackSize-1, ...)`, one interval lower. On a ten-slice stack
        that is `10 ` against `9 `: a maximum measured 10 px wider than any label, and
        `drawLabel:232` right-aligns every one of them against it.
        """
        global x, y, font_size, start, interval, text, decimal_places
        global use_overlay, use_text_tool_font

        set_label_format(gd.get_next_choice_index())             # :131
        start = _parse_double(gd.get_next_string())              # :132
        interval_text = gd.get_next_string()                     # :133
        interval = _parse_double(interval_text)                  # :134
        x = java_int_cast(gd.get_next_number())                  # :135
        y = java_int_cast(gd.get_next_number())                  # :136
        font_size = java_int_cast(gd.get_next_number())          # :137
        text = gd.get_next_string()                              # :138
        rng = self.get_range(gd, 1, self.default_last_frame)     # :139
        use_overlay = gd.get_next_boolean()                      # :140
        use_text_tool_font = gd.get_next_boolean()               # :141
        if self.virtual_stack:                                   # :142
            use_overlay = True
        self.first_frame = java_int_cast(rng[0])                 # :143
        self.last_frame = java_int_cast(rng[1])
        index = interval_text.find(".")                          # :144
        decimal_places = (len(interval_text) - index - 1) if index != -1 else 0   # :145-148
        if gd.invalid_number:                                    # :149
            return False
        if use_text_tool_font:                                   # :150-151
            _refuse("font")
        else:                                                    # :152-153
            self.font = ("SansSerif", 0, font_size)
        if y < font_size:                                        # :154
            y = font_size + 5
        # `:155-156` — `ImageProcessor ip = imp.getProcessor(); ip.setFont(font)`. ADR 0007
        # has no processor to carry a font, so the triple above *is* `setFont`'s whole effect
        # for this class: nothing else in `StackLabeler` reads `ip.getFont()`.
        size = self.default_last_frame                           # :157
        label = self.get_string(size, interval, label_format())  # :158, the argument
        _refuse("width", f"The string it was asked to measure is {label!r} in "
                         f"{self.font[0]} {self.font[2]} px")    # :158
        return True                                              # :165

    # ------------------------------------------------------------------ the per-slice door
    def run(self, plane, *, roi=None, mask=None, snapshot=None):
        """`run(ImageProcessor)`, `:168-187` — once per slice, or once for the whole stack.

        `plugin_filter_runner`'s contract where ij1 mutates the processor; the parameters are
        named and not used, because every statement below decides *where* to draw and the
        drawing is the refusal.

        **The virtual arm is a loop inside the one call** (`:172-179`): a virtual stack gets
        `DOES_STACKS` withheld at `setup:42`, so the runner hands this method one plane and
        the method walks the whole stack itself — and under a preview it walks exactly one.
        That is the only place `previewing` is read for anything but overlay bookkeeping.

        **`:181-184` throws the previous preview's overlay away** by putting `baseOverlay`
        back before drawing, which is how a second preview does not stack labels on top of
        the first. Transcribed; `imp.set_overlay` is the write.

        Reaches `draw_label`, which refuses at `:201`.
        """
        image = self._slice_number()                             # :169
        n = image - 1                                            # :170
        if self.imp.is_hyperstack():                             # :171
            n = self.update_index(n)
        if self.virtual_stack:                                   # :172
            n_slices = self.imp.stack_size()                     # :173
            if self.previewing:                                  # :174
                n_slices = 1
            for i in range(1, n_slices + 1):                     # :175
                image = i                                        # :176
                n = i - 1
                if self.imp.is_hyperstack():                     # :177
                    n = self.update_index(n)
                self.draw_label(plane, image, n)                 # :178
        else:
            if self.previewing and self.overlay is not None:     # :181
                self.imp.set_overlay(self.base_overlay)          # :182
                self.overlay = None                              # :183
            self.draw_label(plane, image, n)                     # :185
        return None

    def _slice_number(self):
        """`ip.getSliceNumber()`, `ImageProcessor.java:2896-2901` — through the runner.

        **One divergence in spelling and none in value.** ij1 reads a field the runner stamped
        on the processor; `self.pfr.get_slice_number()` is the same `i`
        (`PlugInFilterRunner.java:196-197`), and `getSliceNumber`'s own `if (sliceNumber<1)
        return 1` floor is reproduced here because the runner answers `-1` for a thread that
        is not filtering.
        """
        if self.pfr is None:
            return 1                                             # `:2897-2898`'s floor
        n = self.pfr.get_slice_number()
        return 1 if n < 1 else n                                 # :2897-2900

    def update_index(self, n: int) -> int:
        """`updateIndex`, `:189-196` — the hyperstack remap, and it is a **rescale**.

            if (imp.getNFrames()>1)  return (int)(n*((double)(imp.getNFrames())/imp.getStackSize()));
            else if (imp.getNSlices()>1) return (int)(n*((double)(imp.getNSlices())/imp.getStackSize()));
            else return n;

        Not a lookup: the flat index is multiplied by *frames over planes* and truncated, so a
        2/3/4 hyperstack of 24 planes maps indices 0..23 onto 0,0,0,0,0,0,1,1,... — six
        consecutive planes share one label.

        **And on every stack this reference can build it is the frame, exactly.**
        `getStackIndex` walks channel fastest, so plane `n+1` is in frame `n//(c*z) + 1`; and
        `int(n*t/(c*z*t))` is `n//(c*z)` whenever `getStackSize()` is the product. The
        reference records `updateIndex` and `convertIndexToPosition` side by side for every
        specimen and the two agree on **24 of 24** hyperstack cases — which is a measurement
        and not an argument, and is the useful form of it: the rescale looks like it could
        drift from the frame `drawLabel:214-218` reads two statements later, and it cannot
        while the three dimensions multiply out. ij1 permits a stack where they do not
        (`ImagePlus.setDimensions` does not enforce it), and nothing in this tree builds one.

        **`hyperz` is the specimen that shows what `isHyperStack()` costs**: 1 channel, 5
        slices, 1 frame is `getNDimensions()==3` (`ImagePlus.java:1296-1297` counts only axes
        above 1), so it is **not** a hyperstack, `run:171` never calls this method for it and
        `showDialog:82-83`'s `getNSlices()` arm is unreachable through a click. The same
        reading `z_axis_profiler.z_axis_profile_shape` records one class over.

        **`getNFrames()>1` is tested before `getNSlices()>1`**, which is the same order
        `showDialog:80-83` uses and the opposite of the order `drawLabel:215-218` needs — see
        there.
        """
        n_frames = self.imp.n_frames                             # :190
        if n_frames > 1:                                         # :190-191
            return java_int_cast(n * (float(n_frames) / self.imp.stack_size()))
        n_slices = self.imp.n_slices                             # :192
        if n_slices > 1:                                         # :192-193
            return java_int_cast(n * (float(n_slices) / self.imp.stack_size()))
        return n                                                 # :195

    def draw_label(self, plane, image: int, n: int):
        """`drawLabel(ImageProcessor, int, int)`, `:198-251` — **refuses at `:201`.**

            String s = getString(n, interval, format);
            ip.setFont(font);
            int textWidth = ip.getStringWidth(s);        // :201 — the refusal

        Two statements run first and the second is ADR 0007's no-op, so the string this method
        would have drawn is computed and is in the message. Everything below `:201` is named
        in the module docstring rather than reached:

        * `:202-210` — the colour. `Toolbar.getForegroundColor()` is
          `toolbar.FOREGROUND_COLOR` and is here; what is not is the rectangle it measures
          over, `ip.setRoi(x, y-fontSize, maxWidth+textWidth, fontSize)`, whose width is the
          sum of **both** refused measurements. The mean over it decides white-on-dark, and
          `color` is an instance field, so slice 1 decides it for the whole stack.
        * `:211-219` — `frame`, which reads `convertIndexToPosition` and then takes `pos[2]`
          or `pos[1]`. This is the *other* order from `updateIndex` above: both test
          `getNFrames()>1` first, so they agree, and a hyperstack with frames and slices both
          above one is labelled by frame twice over.
        * `:220-243` — the overlay arm, `new TextRoi(...)` and `setNonScalable(true)`.
          `NOT_TRANSCRIBED["overlay"]` names it.
        * `:244-250` — the pixel arm, ending at `ip.drawString(s)`.
          `NOT_TRANSCRIBED["draw"]` names it, and it is the statement
          `command-effects.tsv:191` recorded moving both specimens' pixels.
        """
        s = self.get_string(n, interval, label_format())          # :199
        # `:200` — `ip.setFont(font)`. See `dialog_item_changed`: the triple is the effect.
        _refuse("width", f"drawLabel was placing {s!r} on slice {image}")     # :201
        return None

    # ------------------------------------------------------------------ the strings
    def get_string(self, index: int, interval_value: float, fmt: int) -> str:
        """`getString(int, double, int)`, `:253-289` — six formats over one time.

            double time = start + (index+1-firstFrame)*interval;
            int itime = (int)Math.floor(time);
            int sign = 1;
            if (itime < 0) sign = -1;
            itime = itime*sign;

        **The sign is taken off the floor and then thrown away**, so the two clock formats
        format `|floor(time)|` and prepend a minus. `floor` and not truncation: a time of
        `-0.5` floors to `-1`, is signed to `1`, and comes out `-00:01`.

        **`NUMBER` and `ZERO_PADDED_NUMBER` put the text on opposite sides.** `:261` is
        `IJ.d2s(time, decimalPlaces)+" "+text` and `:267` is `text +" " + str` — so the same
        empty text gives `"0 "` for one and `" 0"` for the other, which is a leading space on
        every zero-padded label and a trailing one on every plain one. Measured, both.

        **`ZERO_PADDED_NUMBER` only pads at zero decimal places** (`:263-266`): with
        `decimalPlaces` non-zero it is `IJ.d2s` and no `zeroFill` at all, so ticking *0000* and
        typing a fractional interval silently turns the padding off.

        **`LABEL`'s range test is `0<=index && index<getStackSize()`** (`:281`), and the two
        failures answer differently: out of range is the literal `"void"`, and a slice with no
        label at all is `"null slice label (n)"` with the **one-based** number in it.
        """
        time = start + (index + 1 - self.first_frame) * interval_value        # :254
        itime = java_int_cast(_java_floor(time))                 # :255
        sign = 1                                                 # :256
        if itime < 0:                                            # :257
            sign = -1
        itime = itime * sign                                     # :258
        if fmt == NUMBER:                                        # :261
            return d2s(time, decimal_places) + " " + text
        if fmt == ZERO_PADDED_NUMBER:                            # :262-268
            if decimal_places == 0:                              # :263-264
                s = self.zero_fill(java_int_cast(time))
            else:                                                # :265-266
                s = d2s(time, decimal_places)
            return text + " " + s                                # :267
        if fmt == MIN_SEC:                                       # :269-272
            s = (self.pad(java_int_cast(_java_floor((itime // 60) % 60))) + ":"
                 + self.pad(itime % 60) + " " + text)            # :270
            return ("-" + s) if sign == -1 else s                # :271
        if fmt == HOUR_MIN_SEC:                                  # :273-276
            s = (self.pad(java_int_cast(_java_floor(itime // 3600))) + ":"
                 + self.pad(java_int_cast(_java_floor((itime // 60) % 60))) + ":"
                 + self.pad(itime % 60) + " " + text)            # :274
            return ("-" + s) if sign == -1 else s                # :275
        if fmt == TEXT:                                          # :277-279
            return text
        if fmt == LABEL:                                         # :280-286
            if 0 <= index < self.imp.stack_size():               # :281
                s = image_stack.stack_of(self.imp).get_short_slice_label(index + 1)   # :282
                return f"null slice label ({index + 1})" if s is None else s          # :283
            return "void"                                        # :285
        return ""                                                # :288, an unreachable format

    def pad(self, n: int) -> str:
        """`pad`, `:291-295` — two characters wide, and **only** two.

            String str = ""+n;
            if (str.length()==1) str="0"+str;

        A length *test*, not a loop, so 100 comes out three characters and `-5` comes out
        two-with-a-minus rather than `-05`. Both are reachable: `itime%60` cannot exceed 59,
        but `itime/3600` can be anything, so `HOUR_MIN_SEC` past 99 hours stops lining up.
        """
        s = str(n)                                               # :292
        return "0" + s if len(s) == 1 else s                     # :293-294

    def zero_fill(self, n: int) -> str:
        """`zeroFill`, `:297-302` — `fieldWidth` characters wide, and **`fieldWidth` is 0**
        on the one call a macro-driven click makes.

            while (str.length()<fieldWidth) str = "0" + str;

        `fieldWidth` is `:28`, a plain `private int` with Java's zero default, and
        `dialogItemChanged` assigns it at `:159-163` — **three statements below** the `:158`
        that calls `getString`. So the width the column is laid out against is measured from
        an *unpadded* spelling.

        **It happens not to matter, and that is a measurement rather than an argument.**
        `zeroFill` only ever inserts digits, and Arial's digits all advance by the same
        amount, so `"001"` and `"120"` are the same number of pixels wide —
        `docs/wayfinder/stack-labeler-reference.tsv`'s `width` group has `0001` at 40 px and
        `1.0 ` at 30 px on the same face. The off-by-three-statements is invisible for this
        reason and for no other, which is worth writing down because a face with
        proportional digits would make it visible immediately.
        """
        s = str(n)                                               # :298
        while len(s) < self.field_width:                         # :299
            s = "0" + s                                          # :300
        return s                                                 # :301


# --------------------------------------------------------------------------- showDialog's
# first two blocks, split out for `profiler.plot_defaults_dialog`'s reason: both are pure
# functions of the image and the session, and both are above a method that raises.

def _processor_roi(imp) -> tuple[int, int, int, int]:
    """`showDialog:50-51` — `imp.getProcessor().getRoi()`, the processor's clip rectangle.

    ij1 reads it off a mutable processor whose roi `ImagePlus.getProcessor` has already set
    from the selection; ADR 0007 has no such processor, so the rectangle goes through
    `image_processor.set_roi`, which is `setRoi(int,int,int,int)` (`:855-880`) and is where
    the interesting half is.

    **The rectangle is clipped to the image and the selection is not**, so the two disagree
    and `:52`'s guard reads the clipped one. A selection two pixels down and ninety tall on a
    64-pixel image has bounds `1,2,20,90` and a clip rectangle of `1,2,20,62`, so
    `fontSize` comes out 65 and not 80 — a whole clamp apart. Measured; the reference's
    `seed` group carries that rectangle for exactly this reason.

    `roi is None` is `resetRoi()`'s answer, the whole plane (`:845-846`).
    """
    from pyfiji.ij1 import image_processor

    roi = getattr(imp, "roi", None)
    if roi is None:
        return (0, 0, imp.width, imp.height)
    return image_processor.set_roi(imp.processor(), roi.bounds_rect())


def _seed_from_roi(rect: tuple[int, int, int, int], imp) -> None:
    """`showDialog:52-58` — three statics from a rectangle, and two undocumented constants.

        if (roi.width<ip.getWidth() || roi.height<ip.getHeight()) {
            x = roi.x;
            y = roi.y+roi.height;
            fontSize = (int) ((roi.height - 1.10526)/0.934211);
            if (fontSize<7) fontSize = 7;
            if (fontSize>80) fontSize = 80;
        }

    **`1.10526` and `0.934211` appear nowhere else in ij1** — no comment, no constant, no
    second caller — and their effect is close to *the font whose ascent fills the selection*:
    the divisor is 1/1.0704, and `fonts.java_font_metrics(n, "SansSerif")` puts a SansSerif
    ascent at about 1.005 times the size, so the pair is a fit and not a derivation. Named
    here rather than folded into the expression, because a reader who found them inline would
    have no way to tell a transcription from an invention.

    **The guard is `<` in either axis**, so a selection exactly the size of the image leaves
    all three statics where they were — which is the arm `:52` takes on an image with no
    selection at all, since `ip.getRoi()` is then the whole plane.

    **`y` is the selection's *bottom*** (`roi.y+roi.height`), which is a baseline and not a
    top: `drawString`'s y is the bottommost position of the string including its descent
    (`ImageProcessor.java:1420-1422`). So the label sits on the bottom edge of the selection.
    """
    global x, y, font_size

    rx, ry, rw, rh = rect
    if rw < imp.width or rh < imp.height:                        # :52
        x = rx                                                   # :53
        y = ry + rh                                              # :54
        font_size = java_int_cast((rh - ROI_FONT_OFFSET) / ROI_FONT_SCALE)    # :55
        if font_size < 7:                                        # :56
            font_size = 7
        if font_size > 80:                                       # :57
            font_size = 80


#: `:55`'s two constants. See `_seed_from_roi`.
ROI_FONT_OFFSET = 1.10526
ROI_FONT_SCALE = 0.934211


def _macro_reset() -> None:
    """`showDialog:59-76` — the `IJ.macroRunning()` arm, and it is the fork
    `docs/wayfinder/macro-fork.tsv:191` asked for a reading of.

        if (IJ.macroRunning()) {
            format = NUMBER; decimalPlaces = 0; interval=1; text = ""; start = 0;
            useOverlay = false; useTextToolFont = false;
            String options = Macro.getOptions();
            if (options!=null) {
                if (options.indexOf("interval=0")!=-1 && options.indexOf("format=")==-1)
                    format = TEXT;
                if (options.indexOf(" slice=")!=-1) {
                    options = options.replaceAll(" slice=", " range=");
                    Macro.setOptions(options);
                }
            }
        }

    **`IJ.macroRunning()` is the bare field** (`IJ.java:69, 434-436`) and not the
    `IJ.isMacro()` that also asks about the interpreter. It is set only by `IJ.run`,
    `IJ.runMacro` and `IJ.open` (`:324`, `:1957`, `:1983`, `:2380`) — so **`Macro.setOptions`
    alone does not set it**, which the reference measured before it relied on it. A
    `GenericDialog` suppresses itself on `Macro.getOptions()!=null` and this block asks a
    different question, so a scripted click that set only the options string gets a silent
    dialog and **no** reset.

    The reading, measured over five options strings on both arms: with a string that names
    every key the two arms are **identical**, because the listener overwrites each static the
    reset touched. They part on the two strings that do not — ` slice=3 interval=1 ` gives
    `firstFrame` 3 on the reset arm and 1 on the other, with the options themselves rewritten
    to ` range=3 `; and ` interval=0 starting=0 ` gives `format` TEXT on one and whatever the
    session held on the other.

    **`:72` is `replaceAll`, a regex**, and ` slice=` has no metacharacter in it, so the
    distinction costs nothing here — reproduced with `str.replace` rather than with a regex
    for the same reason `distribution` does.
    """
    global start, interval, text, decimal_places, use_overlay, use_text_tool_font

    # **`IJ.macro_running` is a method here and `IJ.macroRunning()` is one there**, and the
    # call is load-bearing: `if not IJ.macro_running:` is a bound method, always truthy, and
    # would run this whole block on every click. The reference caught it — five macroarm cases
    # on the `false` arm came back with ij1's `seeded` statics reset.
    if not IJ.macro_running():                                   # :59
        return
    set_label_format(NUMBER)                                     # :60
    decimal_places = 0                                           # :61
    interval = 1.0                                               # :62
    text = ""                                                    # :63
    start = 0.0                                                  # :64
    use_overlay = False                                          # :65
    use_text_tool_font = False                                   # :66
    options = macro.get_options()                                # :67
    if options is None:                                          # :68
        return
    if "interval=0" in options and "format=" not in options:     # :69
        set_label_format(TEXT)                                   # :70
    if " slice=" in options:                                     # :71
        macro.set_options(options.replace(" slice=", " range="))  # :72-73


#: The row, and the mechanism it waits on. One label, so no `BUILT_LABELS` — and no
#: `MENU_ROWS`/`MENU_COMMAND` either, because the click does not finish: a module that
#: registered this class as a command would have `command_survey.classify_row` answer **runs**
#: for a row that raises inside its own dialog listener, which is the one answer this port
#: must never give. `circular_roi_maker.py` is the shape.
#:
#: The value is `NOT_TRANSCRIBED["width"]` itself rather than a copy of its words, so the row
#: door and the four method doors cannot drift apart. Read the number of labels on
#: `java.awt.Graphics2D's own rasterisation` off `command_survey --pane mechanism`, never off
#: a comment.
MENU_GAPS = {
    # IJ_Props.txt:162, stacks16 — and the label carries no trailing space.
    "Label...": NOT_TRANSCRIBED["width"],
}
